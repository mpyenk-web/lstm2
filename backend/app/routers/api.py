"""
API Router - Water IoT LSTM Backend
Semua endpoint frontend menggunakan router ini.
"""
import logging
from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone, timedelta
import pymysql
from pydantic import BaseModel

from app.database import get_sensor_conn, get_lstm_conn, test_connection
from app.config import DEVICE_ONLINE_THRESHOLD, PH_MIN, PH_MAX, TDS_MAX, DB_HOST, DB_PORT, DB_NAME, DATA_MODE
import app.lstm_engine as lstm_engine
from app.dosing_engine import assess_quality, calculate_simulation

class SensorReadingInput(BaseModel):
    device_id: str = "ESP32"
    ph: float = None
    tds: float = None
    temperature: float = None
    turbidity: float = None
    distance_cm: float = None
    water_level_cm: float = None
    water_volume_liter: float = None
    pac_pump_status: int = 0
    kaporit_pump_status: int = 0
    pac_pump_duration_sec: float = 0.0
    kaporit_pump_duration_sec: float = 0.0
    pac_dose_ml: float = 0.0
    kaporit_dose_ml: float = 0.0
    pac_dose_mg_l: float = 0.0
    kaporit_dose_mg_l: float = 0.0
    water_status: str = "STANDAR"


router = APIRouter()
logger = logging.getLogger(__name__)
JKT = timezone(timedelta(hours=7))


def _now_jkt():
    return datetime.now(JKT)


def _serialize(row: dict) -> dict:
    """Convert datetime/Decimal to JSON-serializable types."""
    from decimal import Decimal
    result = {}
    for k, v in row.items():
        if isinstance(v, datetime):
            result[k] = v.isoformat()
        elif isinstance(v, Decimal):
            result[k] = float(v)
        elif isinstance(v, bytes):
            result[k] = v.decode("utf-8", errors="replace")
        else:
            result[k] = v
    return result


# ── /api/debug/db ─────────────────────────────────────────────
@router.get("/debug/db")
def debug_db():
    """Diagnostik koneksi database. Tidak menampilkan credential."""
    result = test_connection()
    result["host_masked"] = f"{DB_HOST[:4]}***" if DB_HOST and len(DB_HOST) > 4 else "***"
    result["port"] = DB_PORT
    result["database"] = DB_NAME
    return result


# ── /api/status ───────────────────────────────────────────────
@router.get("/status")
def get_status():
    db_result = test_connection()
    db_ok = db_result.get("success", False)

    # Count sensor data
    sensor_count = 0
    if db_ok:
        try:
            conn = get_sensor_conn()
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) as cnt FROM sensor_readings")
                sensor_count = cur.fetchone()["cnt"]
            conn.close()
        except Exception:
            pass

    return {
        "database": "ok" if db_ok else "unavailable",
        "db_detail": db_result if not db_ok else None,
        "model_ready": lstm_engine.is_model_ready(),
        "model_version": lstm_engine.MODEL_VERSION,
        "sensor_count": sensor_count,
        "standards": {"ph_min": PH_MIN, "ph_max": PH_MAX, "tds_max": TDS_MAX},
    }


# ── /api/sensor-readings ─────────────────────────────────────
@router.post("/sensor-readings")
def post_sensor_readings(data: SensorReadingInput):
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO sensor_readings ("
                "  device_id, ph, tds, temperature, turbidity, distance_cm, "
                "  water_level_cm, water_volume_liter, pac_pump_status, kaporit_pump_status, "
                "  pac_pump_duration_sec, kaporit_pump_duration_sec, pac_dose_ml, kaporit_dose_ml, "
                "  pac_dose_mg_l, kaporit_dose_mg_l, water_status"
                ") VALUES ("
                "  %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s"
                ")",
                (
                    data.device_id, data.ph, data.tds, data.temperature, data.turbidity,
                    data.distance_cm, data.water_level_cm, data.water_volume_liter,
                    data.pac_pump_status, data.kaporit_pump_status,
                    data.pac_pump_duration_sec, data.kaporit_pump_duration_sec,
                    data.pac_dose_ml, data.kaporit_dose_ml,
                    data.pac_dose_mg_l, data.kaporit_dose_mg_l,
                    data.water_status
                )
            )
            inserted_id = cur.lastrowid
        conn.close()

        # Trigger scheduler evaluation immediately for newly received reading
        try:
            from app.main import scheduler_instance
            if scheduler_instance:
                scheduler_instance.process_reading(inserted_id)
        except Exception as se:
            logger.warning(f"Scheduler immediate process warning: {se}")

        return {"success": True, "id": inserted_id, "message": "Sensor reading saved successfully"}
    except Exception as e:
        logger.error(f"Error in post_sensor_readings: {e}")
        raise HTTPException(500, detail=f"Database error: {str(e)}")


# ── /api/latest ──────────────────────────────────────────────
@router.get("/latest")
def get_latest():
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, device_id, ph, tds, temperature, turbidity, "
                "distance_cm, water_level_cm, water_volume_liter, "
                "pac_pump_status, kaporit_pump_status, "
                "pac_pump_duration_sec, kaporit_pump_duration_sec, "
                "pac_dose_ml, kaporit_dose_ml, pac_dose_mg_l, kaporit_dose_mg_l, "
                "water_status, created_at "
                "FROM sensor_readings ORDER BY created_at DESC LIMIT 1"
            )
            row = cur.fetchone()
        conn.close()
    except pymysql.err.OperationalError as e:
        code = e.args[0] if e.args else 0
        logger.error(f"DB error in get_latest: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED", "mysql_code": code})
    except Exception as e:
        logger.error(f"Unexpected error in get_latest: {e}")
        raise HTTPException(503, detail={"error_code": "DB_ERROR", "message": str(type(e).__name__)})

    if not row:
        raise HTTPException(404, detail={"error_code": "NO_DATA", "message": "Belum ada data sensor"})

    row = _serialize(row)

    # Device online check based on latest sensor timestamp freshness
    created_str = row.get("created_at", "")
    try:
        from app.scheduler import _parse_timestamp
        created_utc = _parse_timestamp(created_str)
        now_utc = datetime.now(timezone.utc)
        diff = (now_utc - created_utc).total_seconds()
        row["device_online"] = (diff >= 0 and diff <= DEVICE_ONLINE_THRESHOLD)
        row["seconds_ago"] = max(0, int(diff))
        logger.info(f"[DEVICE] Latest sensor age={diff:.1f} seconds | Status={'ONLINE' if row['device_online'] else 'OFFLINE'}")
    except Exception as e:
        logger.error(f"[DEVICE] Timestamp parse error: {e}")
        row["device_online"] = False
        row["seconds_ago"] = -1

    # Current water status based on standard limits
    ph_val = float(row["ph"]) if row.get("ph") is not None else None
    tds_val = float(row["tds"]) if row.get("tds") is not None else None
    if ph_val is not None and tds_val is not None:
        q = assess_quality(ph_val, tds_val)
        row["current_quality"] = q
    else:
        row["current_quality"] = {"is_standard": None, "status": "SENSOR_ERROR"}

    return row


# ── /api/history ─────────────────────────────────────────────
@router.get("/history")
def get_history(limit: int = 100):
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, ph, tds, temperature, turbidity, water_level_cm, "
                "water_volume_liter, water_status, created_at "
                "FROM sensor_readings "
                "WHERE ph IS NOT NULL AND tds IS NOT NULL "
                "ORDER BY created_at DESC LIMIT %s",
                (min(limit, 500),),
            )
            rows = cur.fetchall()
        conn.close()
    except Exception as e:
        logger.error(f"DB error in get_history: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED"})

    return [_serialize(r) for r in rows]


# ── /api/dosing-events ────────────────────────────────────────
@router.get("/dosing-events")
def get_dosing_events(limit: int = 10):
    """Baca dosing_events dari Website 1 (read-only)."""
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, event_uid, device_id, chemical, duration_sec, dose_ml, "
                "dose_mg_l, ph_at_event, tds_at_event, created_at "
                "FROM dosing_events ORDER BY created_at DESC LIMIT %s",
                (min(limit, 50),),
            )
            rows = cur.fetchall()
        conn.close()
    except Exception as e:
        logger.error(f"DB error in get_dosing_events: {e}")
        return []
    return [_serialize(r) for r in rows]


# ── /api/summary ──────────────────────────────────────────────
@router.get("/summary")
def get_summary():
    """Summary stats: total dosing, avg pH/TDS, dll."""
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) as total_readings, AVG(ph) as avg_ph, AVG(tds) as avg_tds, AVG(temperature) as avg_temp "
                "FROM sensor_readings WHERE ph IS NOT NULL AND tds IS NOT NULL"
            )
            hourly = cur.fetchone()
        conn.close()

        pac_count = 0
        pac_total_ml = 0.0
        kaporit_count = 0
        kaporit_total_ml = 0.0

        conn_lstm = get_lstm_conn()
        with conn_lstm.cursor() as cur:
            cur.execute("SELECT COUNT(*) as cnt, SUM(dose_ml) as total_ml FROM dosing_simulations WHERE chemical = 'PAC'")
            r_pac = cur.fetchone()
            if r_pac:
                pac_count += r_pac["cnt"] or 0
                pac_total_ml += float(r_pac["total_ml"] or 0)

            cur.execute("SELECT COUNT(*) as cnt, SUM(dose_ml) as total_ml FROM dosing_simulations WHERE chemical = 'KAPORIT'")
            r_kap = cur.fetchone()
            if r_kap:
                kaporit_count += r_kap["cnt"] or 0
                kaporit_total_ml += float(r_kap["total_ml"] or 0)
        conn_lstm.close()

        total_dose_ml = pac_total_ml + kaporit_total_ml

        return {
            "hourly_avg": _serialize(hourly) if hourly else {},
            "today_dosing": {
                "total_dosing": pac_count + kaporit_count,
                "pac_total_ml": round(pac_total_ml, 1),
                "kaporit_total_ml": round(kaporit_total_ml, 1),
            },
            "pac_count": pac_count,
            "kaporit_count": kaporit_count,
            "total_dose_ml": round(total_dose_ml, 1),
        }
    except Exception as e:
        logger.error(f"Error in get_summary: {e}")
        return {}


# ── /api/lstm/predict ─────────────────────────────────────────
@router.get("/lstm/predict")
def lstm_predict():
    """
    Jalankan prediksi LSTM menggunakan data historis terbaru jika model ready.
    Tetap mengembalikan status kualitas sensor aktual dan dosing simulations walaupun LSTM belum dilatih.
    """
    # Ambil baris sensor terbaru
    latest_row = None
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, ph, tds, temperature, turbidity, water_level_cm, water_volume_liter, created_at "
                "FROM sensor_readings "
                "ORDER BY created_at DESC, id DESC LIMIT 1"
            )
            latest_row = cur.fetchone()
        conn.close()
    except Exception as e:
        logger.error(f"DB error fetching latest reading: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED"})

    if not latest_row:
        return {
            "model_ready": lstm_engine.is_model_ready(),
            "prediction_available": False,
            "message": "Belum ada data sensor untuk evaluasi.",
            "actual_ph": None,
            "actual_tds": None,
            "quality": {"is_standard": None, "status": "UNKNOWN"},
            "dosing_required": False,
            "dosing_simulations": [],
            "model_version": "NOT TRAINED" if not lstm_engine.is_model_ready() else lstm_engine.MODEL_VERSION,
        }

    latest_id = latest_row["id"]
    latest_ph = float(latest_row["ph"]) if latest_row["ph"] is not None else None
    latest_tds = float(latest_row["tds"]) if latest_row["tds"] is not None else None
    latest_vol = float(latest_row["water_volume_liter"]) if latest_row.get("water_volume_liter") is not None else 1000.0
    actual_quality = assess_quality(latest_ph, latest_tds)

    # Check if model is NOT ready
    if not lstm_engine.is_model_ready():
        # Fetch latest existing dosing simulations (if any)
        dosing_sims = _get_latest_dosing_simulations()
        actual_bad = (actual_quality.get("is_standard") is False)
        return {
            "model_ready": False,
            "prediction_available": False,
            "prediction_id": None,
            "predicted_ph": None,
            "predicted_tds": None,
            "actual_ph": latest_ph,
            "actual_tds": latest_tds,
            "quality": actual_quality,
            "dosing_required": actual_bad,
            "dosing_simulations": dosing_sims,
            "model_version": "NOT TRAINED",
            "predicted_at": _now_jkt().isoformat(),
            "message": "Model LSTM belum dilatih. Automatic dosing tetap berjalan berdasarkan data sensor aktual.",
        }

    # Fetch sequence for prediction
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, ph, tds, temperature, turbidity, water_level_cm, water_volume_liter, created_at "
                "FROM ( "
                "  SELECT id, ph, tds, temperature, turbidity, water_level_cm, water_volume_liter, created_at "
                "  FROM sensor_readings "
                "  WHERE ph IS NOT NULL AND tds IS NOT NULL "
                "  ORDER BY created_at DESC LIMIT 200"
                ") sub "
                "ORDER BY created_at ASC"
            )
            rows = cur.fetchall()
        conn.close()
    except Exception as e:
        logger.error(f"DB error fetching history for prediction: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED"})

    if len(rows) < lstm_engine.SEQUENCE_LEN:
        dosing_sims = _get_latest_dosing_simulations()
        return {
            "model_ready": True,
            "prediction_available": False,
            "actual_ph": latest_ph,
            "actual_tds": latest_tds,
            "quality": actual_quality,
            "dosing_required": actual_quality.get("is_standard") is False,
            "dosing_simulations": dosing_sims,
            "model_version": lstm_engine.MODEL_VERSION,
            "message": f"Data historis belum mencukupi untuk sequence LSTM ({len(rows)}/{lstm_engine.SEQUENCE_LEN}).",
        }

    # Check if prediction already exists for this sensor reading
    existing_pred = _get_existing_prediction(latest_id)
    if existing_pred:
        pred_ph = float(existing_pred["predicted_ph"]) if existing_pred["predicted_ph"] is not None else None
        pred_tds = float(existing_pred["predicted_tds"]) if existing_pred["predicted_tds"] is not None else None
        pred_quality = assess_quality(pred_ph, pred_tds) if (pred_ph is not None and pred_tds is not None) else actual_quality
        dosing_sims = _get_dosing_for_prediction(existing_pred["id"])
        
        actual_bad = (actual_quality.get("is_standard") is False)
        pred_bad = (pred_quality.get("is_standard") is False) if pred_ph is not None else False
        dosing_needed = actual_bad or pred_bad

        return {
            "model_ready": True,
            "prediction_available": (pred_ph is not None and pred_tds is not None),
            "prediction_id": existing_pred["id"],
            "predicted_ph": pred_ph,
            "predicted_tds": pred_tds,
            "actual_ph": latest_ph,
            "actual_tds": latest_tds,
            "quality": pred_quality if pred_ph is not None else actual_quality,
            "actual_quality": actual_quality,
            "dosing_required": dosing_needed,
            "dosing_simulations": dosing_sims,
            "model_version": existing_pred.get("model_version", lstm_engine.MODEL_VERSION),
            "predicted_at": existing_pred.get("created_at", ""),
            "cached": True,
        }

    # Run LSTM prediction inference
    row_dicts = [_serialize(r) for r in rows]
    result = lstm_engine.predict(row_dicts)
    if result is None:
        return {
            "model_ready": True,
            "prediction_available": False,
            "actual_ph": latest_ph,
            "actual_tds": latest_tds,
            "quality": actual_quality,
            "dosing_required": actual_quality.get("is_standard") is False,
            "dosing_simulations": _get_latest_dosing_simulations(),
            "model_version": lstm_engine.MODEL_VERSION,
        }

    predicted_ph = result["predicted_ph"]
    predicted_tds = result["predicted_tds"]
    pred_quality = assess_quality(predicted_ph, predicted_tds)

    # Save prediction
    pred_id = _save_prediction(latest_id, predicted_ph, predicted_tds, latest_ph, latest_tds, result["model_version"])

    # Decision priority
    actual_bad = (actual_quality.get("is_standard") is False)
    pred_bad = (pred_quality.get("is_standard") is False)

    dosing_needed = actual_bad or pred_bad
    trigger_source = "ACTUAL SENSOR" if actual_bad else ("LSTM PREDICTION" if pred_bad else None)

    dosing_records = []
    if dosing_needed and pred_id and trigger_source:
        dosing_records = _save_dosing_simulation(
            pred_id=pred_id,
            pred_ph=predicted_ph,
            pred_tds=predicted_tds,
            current_ph=latest_ph,
            current_tds=latest_tds,
            water_volume=latest_vol,
            source=trigger_source
        )

    return {
        "model_ready": True,
        "prediction_available": True,
        "prediction_id": pred_id,
        "predicted_ph": predicted_ph,
        "predicted_tds": predicted_tds,
        "actual_ph": latest_ph,
        "actual_tds": latest_tds,
        "quality": pred_quality,
        "actual_quality": actual_quality,
        "dosing_required": dosing_needed,
        "dosing_simulations": dosing_records,
        "model_version": result["model_version"],
        "predicted_at": _now_jkt().isoformat(),
        "cached": False,
    }


def _get_existing_prediction(sensor_reading_id: int) -> dict | None:
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM lstm_predictions WHERE sensor_reading_id = %s ORDER BY id DESC LIMIT 1",
                (sensor_reading_id,),
            )
            row = cur.fetchone()
        conn.close()
        return _serialize(row) if row else None
    except Exception:
        return None


def _get_dosing_for_prediction(pred_id: int) -> list:
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM dosing_simulations WHERE prediction_id = %s",
                (pred_id,),
            )
            rows = cur.fetchall()
        conn.close()
        return [_serialize(r) for r in rows]
    except Exception:
        return []


# ===== LSTM CODE: PENYIMPANAN HASIL PREDIKSI KE DATABASE (HELPER FUNCTION) =====
# INSERT ke tabel lstm_predictions dengan kolom:
# sensor_reading_id (FK ke sensor_readings.id), predicted_ph, predicted_tds,
# actual_ph, actual_tds (nilai aktual saat prediksi dibuat), model_version
def _save_prediction(sensor_id, pred_ph, pred_tds, act_ph, act_tds, version) -> int | None:
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO lstm_predictions "
                "(sensor_reading_id, predicted_ph, predicted_tds, actual_ph, actual_tds, model_version) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (sensor_id, pred_ph, pred_tds, act_ph, act_tds, version),
            )
            pred_id = cur.lastrowid
        conn.close()
        return pred_id
    except Exception as e:
        logger.error(f"Failed to save prediction: {e}")
        return None


def _get_latest_dosing_simulations(limit: int = 5) -> list:
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM dosing_simulations ORDER BY created_at DESC, id DESC LIMIT %s",
                (limit,)
            )
            rows = cur.fetchall()
        conn.close()
        return [_serialize(r) for r in rows]
    except Exception:
        return []


def _save_dosing_simulation(pred_id, pred_ph, pred_tds, current_ph, current_tds, water_volume, source="ACTUAL SENSOR") -> list:
    simulations = calculate_simulation(
        current_ph=current_ph,
        current_tds=current_tds,
        predicted_ph=pred_ph,
        predicted_tds=pred_tds,
        target_ph=7.0,
        target_tds=200.0,
        water_volume=water_volume,
        source=source
    )
    saved = []
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            # Anti-duplicate: cek apakah prediction_id ini sudah ada
            cur.execute(
                "SELECT COUNT(*) as cnt FROM dosing_simulations WHERE prediction_id = %s",
                (pred_id,),
            )
            if cur.fetchone()["cnt"] > 0:
                conn.close()
                return _get_dosing_for_prediction(pred_id)

            for sim in simulations:
                cur.execute(
                    "INSERT INTO dosing_simulations "
                    "(prediction_id, chemical, trigger_reason, predicted_ph, predicted_tds, "
                    "target_ph, target_tds, dose_ml, dose_mg_l, duration_sec, simulation_status) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        pred_id, sim["chemical"], sim["trigger_reason"],
                        sim["predicted_ph"], sim["predicted_tds"],
                        sim["target_ph"], sim["target_tds"],
                        sim["dose_ml"], sim["dose_mg_l"], sim["duration_sec"],
                        sim["simulation_status"],
                    ),
                )
                sim["id"] = cur.lastrowid
                saved.append(sim)
        conn.close()
    except Exception as e:
        logger.error(f"Failed to save dosing simulation: {e}")
    return saved


# ── /api/lstm/train ───────────────────────────────────────────
@router.post("/lstm/train")
def lstm_train():
    # ===== LSTM CODE: DATA INPUT DARI DATABASE (UNTUK TRAINING VIA ENDPOINT) =====
    # Mengambil hingga 5000 baris dari sensor_readings, kolom ph dan tds saja
    # Filter: ph IS NOT NULL AND tds IS NOT NULL, ORDER BY created_at ASC (oldest→newest)
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT ph, tds FROM sensor_readings "
                "WHERE ph IS NOT NULL AND tds IS NOT NULL "
                "ORDER BY created_at ASC LIMIT 5000"
            )
            rows = cur.fetchall()
        conn.close()
    except Exception as e:
        logger.error(f"DB error in lstm_train: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED"})

    # ===== LSTM CODE: TRAINING MODEL (DIPANGGIL VIA ENDPOINT POST /api/lstm/train) =====
    # Memanggil lstm_engine.train() yang menjalankan seluruh pipeline:
    # preprocessing → scaling → sequence → build model → fit → save model & scaler
    result = lstm_engine.train([_serialize(r) for r in rows])
    return result


# ── /api/dosing/latest ────────────────────────────────────────
@router.get("/dosing/latest")
def dosing_latest():
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM dosing_simulations ORDER BY created_at DESC LIMIT 10"
            )
            rows = cur.fetchall()
        conn.close()
    except Exception as e:
        logger.error(f"DB error in dosing_latest: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED"})
    return [_serialize(r) for r in rows]


# ── /api/dosing/history ───────────────────────────────────────
@router.get("/dosing/history")
def dosing_history(limit: int = 50):
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT ds.*, lp.actual_ph, lp.actual_tds "
                "FROM dosing_simulations ds "
                "LEFT JOIN lstm_predictions lp ON ds.prediction_id = lp.id "
                "ORDER BY ds.created_at DESC LIMIT %s",
                (min(limit, 200),),
            )
            rows = cur.fetchall()
        conn.close()
    except Exception as e:
        logger.error(f"DB error in dosing_history: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED"})
    return [_serialize(r) for r in rows]


# ── /api/predictions/history ──────────────────────────────────
@router.get("/predictions/history")
def predictions_history(limit: int = 50):
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM lstm_predictions ORDER BY created_at DESC LIMIT %s",
                (min(limit, 200),),
            )
            rows = cur.fetchall()
        conn.close()
    except Exception as e:
        logger.error(f"DB error in predictions_history: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED"})
    return [_serialize(r) for r in rows]


# ── /api/health ───────────────────────────────────────────────
@router.get("/health")
def get_health():
    db_result = test_connection()
    db_ok = db_result.get("success", False)
    
    return {
        "success": db_ok,
        "app": "water-iot-lstm",
        "database": "connected" if db_ok else "disconnected",
        "model": "trained" if lstm_engine.is_model_ready() else "not_trained",
        "mode": DATA_MODE
    }


# ── /api/notifications ────────────────────────────────────────
@router.get("/notifications")
def get_notifications(limit: int = 20):
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, sensor_reading_id, prediction_id, type, title, message, created_at "
                "FROM notifications "
                "ORDER BY created_at DESC, id DESC LIMIT %s",
                (min(limit, 50),),
            )
            rows = cur.fetchall()
        conn.close()
    except Exception as e:
        logger.error(f"DB error in get_notifications: {e}")
        return []

    res = []
    for r in [_serialize(x) for x in rows]:
        predicted_ph = None
        predicted_tds = None
        chemical = None
        trigger_reason = None

        if r.get("prediction_id"):
            try:
                conn = get_lstm_conn()
                with conn.cursor() as cur:
                    cur.execute("SELECT predicted_ph, predicted_tds FROM lstm_predictions WHERE id = %s", (r["prediction_id"],))
                    pred_row = cur.fetchone()
                    if pred_row:
                        predicted_ph = float(pred_row["predicted_ph"]) if pred_row["predicted_ph"] is not None else None
                        predicted_tds = float(pred_row["predicted_tds"]) if pred_row["predicted_tds"] is not None else None

                    cur.execute("SELECT chemical, trigger_reason FROM dosing_simulations WHERE prediction_id = %s LIMIT 1", (r["prediction_id"],))
                    sim_row = cur.fetchone()
                    if sim_row:
                        chemical = sim_row["chemical"]
                        trigger_reason = sim_row["trigger_reason"]
                conn.close()
            except Exception:
                pass

        res.append({
            "id": r["id"],
            "prediction_id": r.get("prediction_id"),
            "type": r["type"],
            "title": r["title"],
            "message": r["message"],
            "predicted_ph": predicted_ph,
            "predicted_tds": predicted_tds,
            "chemical": chemical or "PAC/KAPORIT",
            "trigger_reason": trigger_reason or r["message"],
            "created_at": r["created_at"],
        })
    return res


# ── Additional Task 2 Endpoints ──────────────────────────────
@router.get("/sensor/latest")
def get_sensor_latest():
    return get_latest()


@router.get("/sensor/history")
def get_sensor_history(limit: int = 100):
    return get_history(limit=limit)


@router.get("/predictions/latest")
def get_predictions_latest():
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM lstm_predictions ORDER BY created_at DESC LIMIT 1")
            row = cur.fetchone()
        conn.close()
        return _serialize(row) if row else {}
    except Exception as e:
        logger.error(f"DB error in get_predictions_latest: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED"})


@router.get("/dosing-simulations/latest")
def get_dosing_simulations_latest():
    try:
        conn = get_lstm_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM dosing_simulations ORDER BY created_at DESC LIMIT 1")
            row = cur.fetchone()
        conn.close()
        return _serialize(row) if row else {}
    except Exception as e:
        logger.error(f"DB error in get_dosing_simulations_latest: {e}")
        raise HTTPException(503, detail={"error_code": "DB_CONNECTION_FAILED"})


@router.get("/dosing-simulations/history")
def get_dosing_simulations_history(limit: int = 50):
    return dosing_history(limit=limit)

