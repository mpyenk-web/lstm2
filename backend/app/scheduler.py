import time
import logging
import threading
from datetime import datetime, timezone, timedelta
from app.database import get_sensor_conn, get_lstm_conn
from app.config import (
    AUTO_PREDICT_INTERVAL_SECS, AUTO_RETRAIN_INTERVAL_MINS,
    PH_MIN, PH_MAX, TDS_MAX, MIN_DOSING_INTERVAL_SECS, DATA_MODE
)
import app.lstm_engine as lstm_engine
from app.dosing_engine import assess_quality, calculate_simulation

logger = logging.getLogger(__name__)

# JKT timezone
JKT = timezone(timedelta(hours=7))

def _now_jkt():
    return datetime.now(JKT)

def _serialize(row: dict) -> dict:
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

def _parse_timestamp(val):
    if not val:
        return datetime.now(timezone.utc)
    if isinstance(val, datetime):
        if val.tzinfo is None:
            return val.replace(tzinfo=timezone.utc)
        return val.convert(timezone.utc) if hasattr(val, "convert") else val.astimezone(timezone.utc)
    # If string, try to parse
    val_str = str(val).split("+")[0].split(".")[0] # remove tz and microsecs for simpler parse
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M"):
        try:
            dt = datetime.strptime(val_str, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return datetime.now(timezone.utc)

class WaterIotScheduler:
    def __init__(self):
        self._predict_thread = None
        self._train_thread = None
        self._sim_thread = None
        self._running = False
        self.last_retrain_time = None

    def start(self):
        if self._running:
            return
        self._running = True
        logger.info("[Scheduler] Starting background scheduler tasks...")
        
        # Start background simulator thread when in SIMULATION mode
        if DATA_MODE == "SIMULATION":
            self._sim_thread = threading.Thread(target=self._auto_simulate_loop, daemon=True)
            self._sim_thread.start()
            logger.info("[SIMULATOR] Background simulation worker thread started.")

        self._predict_thread = threading.Thread(target=self._auto_predict_loop, daemon=True)
        self._predict_thread.start()
        
        self._train_thread = threading.Thread(target=self._auto_retrain_loop, daemon=True)
        self._train_thread.start()

    def stop(self):
        self._running = False
        logger.info("[Scheduler] Stopping background scheduler tasks...")

    def _auto_simulate_loop(self):
        logger.info("[SIMULATOR] Continuous simulation loop active (Interval: 5s)...")
        sim_ph = 5.8       # Start with bad quality (acidic + high TDS) to test initial dosing
        sim_tds = 320.0
        sim_temp = 25.5
        sim_turb = 4.5
        sim_level = 80.0
        sim_state = 1      # 0: NORMAL, 1: ANOMALOUS DRIFT, 2: RECOVERY
        ticks = 0

        import random

        while self._running:
            if DATA_MODE != "SIMULATION":
                time.sleep(5)
                continue

            try:
                ticks += 1
                now_utc = datetime.now(timezone.utc)
                ts_str = now_utc.strftime("%Y-%m-%d %H:%M:%S")

                # Check recent simulations to handle closed-loop recovery transition
                conn_lstm = get_lstm_conn()
                latest_sim = None
                try:
                    with conn_lstm.cursor() as cur:
                        cur.execute("SELECT * FROM dosing_simulations ORDER BY created_at DESC, id DESC LIMIT 1")
                        latest_sim = cur.fetchone()
                except Exception:
                    pass
                finally:
                    conn_lstm.close()

                if sim_state == 1: # ANOMALOUS DRIFT
                    sim_ph = max(5.0, round(sim_ph + random.uniform(-0.05, 0.02), 2))
                    sim_tds = min(450.0, round(sim_tds + random.uniform(1.0, 5.0), 1))
                    if latest_sim and latest_sim.get("simulation_status") == "SIMULATED":
                        sim_state = 2
                        ticks = 0
                        logger.info(f"[SIMULATOR] Dosing simulation detected (ID: {latest_sim.get('id')}). Entering RECOVERY state.")
                elif sim_state == 2: # RECOVERY
                    if sim_ph < 6.5:
                        sim_ph = min(7.2, round(sim_ph + random.uniform(0.15, 0.3), 2))
                    elif sim_ph > 8.5:
                        sim_ph = max(7.2, round(sim_ph - random.uniform(0.15, 0.3), 2))

                    if sim_tds > 200:
                        sim_tds = max(150.0, round(sim_tds - random.uniform(25.0, 45.0), 1))

                    if 6.5 <= sim_ph <= 8.5 and sim_tds <= TDS_MAX:
                        sim_state = 0
                        ticks = 0
                        logger.info("[SIMULATOR] Water parameters restored to standard. Returning to NORMAL state.")
                else: # NORMAL
                    sim_ph = max(6.8, min(7.5, round(sim_ph + random.uniform(-0.03, 0.03), 2)))
                    sim_tds = max(130.0, min(170.0, round(sim_tds + random.uniform(-1.5, 1.5), 1)))
                    if ticks >= 8: # After ~40s normal, drift again
                        sim_state = 1
                        sim_ph = 5.8
                        sim_tds = 520.0
                        ticks = 0
                        logger.info("[SIMULATOR] Triggering next contamination drift cycle.")

                status_label = "STANDAR" if (6.5 <= sim_ph <= 8.5 and sim_tds <= TDS_MAX) else "TIDAK_STANDAR"
                dist_cm = round(100.0 - sim_level, 2)
                vol_liter = round(sim_level * 10.0, 2)

                conn = get_sensor_conn()
                inserted_id = None
                try:
                    with conn.cursor() as cur:
                        cur.execute(
                            "INSERT INTO sensor_readings "
                            "(device_id, ph, tds, temperature, turbidity, distance_cm, water_level_cm, water_volume_liter, water_status, created_at) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                            ('SIMULATOR_ESP32', sim_ph, sim_tds, sim_temp, sim_turb, dist_cm, sim_level, vol_liter, status_label, ts_str)
                        )
                        inserted_id = cur.lastrowid
                    logger.info(f"[SIMULATOR] Generated sensor reading ID={inserted_id} Timestamp={ts_str} | pH={sim_ph} | TDS={sim_tds}")
                except Exception as ie:
                    logger.error(f"[SIMULATOR] DB insert error: {ie}")
                finally:
                    conn.close()

                if inserted_id:
                    self.process_reading(inserted_id)

            except Exception as e:
                logger.error(f"[SIMULATOR] Error in background simulation loop: {e}", exc_info=True)

            time.sleep(5)

    def _auto_predict_loop(self):
        logger.info(f"[Scheduler] Auto-prediction loop started. Interval: {AUTO_PREDICT_INTERVAL_SECS}s")
        while self._running:
            try:
                self._check_and_predict()
            except Exception as e:
                logger.error(f"[Scheduler] Error in auto-prediction loop: {e}", exc_info=True)
            time.sleep(AUTO_PREDICT_INTERVAL_SECS)

    def process_reading(self, reading_id: int = None):
        """Process a specific sensor reading or the latest reading from DB."""
        conn = get_sensor_conn()
        latest_row = None
        try:
            with conn.cursor() as cur:
                if reading_id:
                    cur.execute(
                        "SELECT id, ph, tds, temperature, turbidity, water_level_cm, water_volume_liter, created_at, device_id "
                        "FROM sensor_readings WHERE id = %s LIMIT 1",
                        (reading_id,)
                    )
                else:
                    cur.execute(
                        "SELECT id, ph, tds, temperature, turbidity, water_level_cm, water_volume_liter, created_at, device_id "
                        "FROM sensor_readings ORDER BY created_at DESC, id DESC LIMIT 1"
                    )
                latest_row = cur.fetchone()
        except Exception as e:
            logger.error(f"[Scheduler] DB error fetching reading: {e}")
            return
        finally:
            conn.close()

        if not latest_row:
            return

        latest_id = latest_row["id"]
        latest_ph = float(latest_row["ph"]) if latest_row["ph"] is not None else None
        latest_tds = float(latest_row["tds"]) if latest_row["tds"] is not None else None
        latest_vol = float(latest_row["water_volume_liter"]) if latest_row.get("water_volume_liter") is not None else 1000.0

        # Calculate device status and log age
        sensor_dt = _parse_timestamp(latest_row.get("created_at"))
        now_utc = datetime.now(timezone.utc)
        age_secs = (now_utc - sensor_dt).total_seconds()
        device_status = "ONLINE" if age_secs <= 90 else "OFFLINE"
        logger.info(f"[DEVICE] Latest sensor age={age_secs:.1f} seconds | Status={device_status}")

        # 2. Check if prediction/evaluation already exists for this sensor reading
        conn_lstm = get_lstm_conn()
        has_pred = False
        try:
            with conn_lstm.cursor() as cur:
                cur.execute(
                    "SELECT id FROM lstm_predictions WHERE sensor_reading_id = %s LIMIT 1",
                    (latest_id,)
                )
                has_pred = cur.fetchone() is not None
        except Exception as e:
            logger.error(f"[Scheduler] DB error checking existing prediction: {e}")
            return
        finally:
            conn_lstm.close()

        if has_pred:
            return

        logger.info(f"[Scheduler] New sensor reading detected (ID: {latest_id}). Processing...")

        # 3. Retrieve sequence window for LSTM prediction (if LSTM is trained)
        conn = get_sensor_conn()
        rows = []
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, ph, tds, temperature, turbidity, water_level_cm, water_volume_liter, created_at "
                    "FROM ( "
                    "  SELECT id, ph, tds, temperature, turbidity, water_level_cm, water_volume_liter, created_at "
                    "  FROM sensor_readings "
                    "  WHERE ph IS NOT NULL AND tds IS NOT NULL "
                    "  ORDER BY created_at DESC LIMIT %s "
                    ") sub "
                    "ORDER BY created_at ASC",
                    (lstm_engine.SEQUENCE_LEN * 2,)
                )
                rows = cur.fetchall()
        except Exception as e:
            logger.error(f"[Scheduler] DB error fetching sequence for prediction: {e}")
            return
        finally:
            conn.close()

        predicted_ph = None
        predicted_tds = None
        model_version = "NOT TRAINED"
        prediction_available = False

        if lstm_engine.is_model_ready() and len(rows) >= lstm_engine.SEQUENCE_LEN:
            row_dicts = [_serialize(r) for r in rows]
            result = lstm_engine.predict(row_dicts)
            if result:
                predicted_ph = result.get("predicted_ph")
                predicted_tds = result.get("predicted_tds")
                model_version = result.get("model_version", lstm_engine.MODEL_VERSION)
                prediction_available = True

        # 4. Save prediction record to database (even if NOT TRAINED, to prevent duplicate processing)
        pred_id = None
        conn_lstm = get_lstm_conn()
        try:
            with conn_lstm.cursor() as cur:
                cur.execute(
                    "INSERT INTO lstm_predictions "
                    "(sensor_reading_id, predicted_ph, predicted_tds, actual_ph, actual_tds, model_version) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (latest_id, predicted_ph, predicted_tds, latest_ph, latest_tds, model_version),
                )
                pred_id = cur.lastrowid
            logger.info(f"[Scheduler] Recorded evaluation (Pred ID: {pred_id}) for sensor ID {latest_id}")
        except Exception as e:
            logger.error(f"[Scheduler] DB error saving prediction: {e}")
            return
        finally:
            conn_lstm.close()

        # 5. Assess water quality (Standard: 6.5 <= pH <= 8.5, TDS <= TDS_MAX)
        actual_quality = assess_quality(latest_ph, latest_tds) if latest_ph is not None and latest_tds is not None else {"is_standard": True}
        predicted_quality = assess_quality(predicted_ph, predicted_tds) if (predicted_ph is not None and predicted_tds is not None) else {"is_standard": True}

        logger.info(f"[QUALITY] pH={latest_ph} TDS={latest_tds} status={actual_quality.get('status')}")

        actual_bad = (actual_quality.get("is_standard") is False)
        predicted_bad = (predicted_quality.get("is_standard") is False)

        dosing_required = False
        trigger_source = None
        reason = ""

        # Priority 1: Actual sensor violation (Highest Priority)
        if actual_bad:
            dosing_required = True
            trigger_source = "ACTUAL SENSOR"
            if latest_ph is not None and latest_ph < PH_MIN:
                reason = f"Current pH {latest_ph} below standard limit ({PH_MIN})"
            elif latest_ph is not None and latest_ph > PH_MAX:
                reason = f"Current pH {latest_ph} above standard limit ({PH_MAX})"
            elif latest_tds is not None and latest_tds > TDS_MAX:
                reason = f"Current TDS {latest_tds} above standard threshold ({TDS_MAX})"
        # Priority 2: Predictive violation from LSTM
        elif predicted_bad:
            dosing_required = True
            trigger_source = "LSTM PREDICTION"
            if predicted_ph is not None and predicted_ph < PH_MIN:
                reason = f"Predicted pH {predicted_ph} below standard limit ({PH_MIN})"
            elif predicted_ph is not None and predicted_ph > PH_MAX:
                reason = f"Predicted pH {predicted_ph} above standard limit ({PH_MAX})"
            elif predicted_tds is not None and predicted_tds > TDS_MAX:
                reason = f"Predicted TDS {predicted_tds} above standard threshold ({TDS_MAX})"

        logger.info(f"[DOSING] Required={dosing_required} | Source={trigger_source}")

        # 6. Check last notification state for state transitions
        last_notif_type = None
        conn_lstm = get_lstm_conn()
        try:
            with conn_lstm.cursor() as cur:
                cur.execute("SELECT type FROM notifications ORDER BY created_at DESC, id DESC LIMIT 1")
                row = cur.fetchone()
                if row:
                    last_notif_type = row["type"]
        except Exception as e:
            logger.error(f"[Scheduler] DB error fetching last notification: {e}")
        finally:
            conn_lstm.close()

        # State transition: NORMAL vs WARNING
        if not dosing_required:
            # WARNING -> NORMAL: create 1 recovery notification
            if last_notif_type == "WARNING":
                conn_lstm = get_lstm_conn()
                try:
                    with conn_lstm.cursor() as cur:
                        cur.execute(
                            "INSERT INTO notifications (sensor_reading_id, prediction_id, type, title, message) "
                            "VALUES (%s, %s, 'NORMAL', %s, %s)",
                            (
                                latest_id, pred_id,
                                "✅ KUALITAS AIR KEMBALI NORMAL",
                                f"Kualitas air telah kembali memenuhi standar (pH {PH_MIN}–{PH_MAX}, TDS ≤ {TDS_MAX} ppm)."
                            )
                        )
                    logger.info("[Scheduler] State transition: WARNING -> NORMAL. Saved recovery notification.")
                except Exception as e:
                    logger.error(f"[Scheduler] DB error saving recovery notification: {e}")
                finally:
                    conn_lstm.close()
            # NORMAL -> NORMAL: do nothing
            return

        # Dosing required case: Check 30-second cooldown interval
        last_sim_time = None
        conn_lstm = get_lstm_conn()
        try:
            with conn_lstm.cursor() as cur:
                cur.execute("SELECT created_at FROM dosing_simulations ORDER BY created_at DESC, id DESC LIMIT 1")
                row = cur.fetchone()
                if row:
                    last_sim_time = _parse_timestamp(row["created_at"])
        except Exception as e:
            logger.error(f"[DOSING] DB error fetching last simulation time: {e}")
        finally:
            conn_lstm.close()

        cooldown_elapsed = True
        if last_sim_time:
            elapsed_secs = (now_utc - last_sim_time).total_seconds()
            if elapsed_secs < MIN_DOSING_INTERVAL_SECS:
                cooldown_elapsed = False
                logger.info(f"[DOSING] Cooldown active (elapsed {elapsed_secs:.1f}s / {MIN_DOSING_INTERVAL_SECS}s). Skipping duplicate dosing simulation.")

        if cooldown_elapsed:
            # Calculate simulations using centralized existing dosing formulas
            simulations = calculate_simulation(
                current_ph=latest_ph,
                current_tds=latest_tds,
                predicted_ph=predicted_ph,
                predicted_tds=predicted_tds,
                target_ph=7.0,
                target_tds=200.0,
                water_volume=latest_vol,
                source=trigger_source
            )

            conn_lstm = get_lstm_conn()
            try:
                with conn_lstm.cursor() as cur:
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
                        inserted_sim_id = cur.lastrowid
                        logger.info(f"[DOSING] Simulation inserted ID={inserted_sim_id} | Chemical={sim['chemical']} | Dose={sim['dose_ml']}mL")

                    # State transition for notification:
                    # NORMAL -> WARNING: create 1 warning notification
                    # WARNING -> WARNING: DO NOT create duplicate notification
                    if last_notif_type != "WARNING":
                        title = "⚠ AUTOMATIC DOSING REQUIRED" if trigger_source == "LSTM PREDICTION" else "⚠ WATER QUALITY OUT OF STANDARD"
                        message = f"{reason}. Source: {trigger_source}."
                        cur.execute(
                            "INSERT INTO notifications (sensor_reading_id, prediction_id, type, title, message) "
                            "VALUES (%s, %s, 'WARNING', %s, %s)",
                            (latest_id, pred_id, title, message)
                        )
                        logger.info(f"[Scheduler] State transition: NORMAL -> WARNING. Saved notification for prediction ID {pred_id}")
                    else:
                        logger.info("[Scheduler] State remains WARNING. Skipped duplicate notification (state transition rule).")
            except Exception as e:
                logger.error(f"[Scheduler] DB error saving dosing/notification entries: {e}")
            finally:
                conn_lstm.close()

    def _check_and_predict(self):
        self.process_reading()

    def _auto_retrain_loop(self):
        logger.info(f"[Scheduler] Auto-retraining loop started. Interval: {AUTO_RETRAIN_INTERVAL_MINS}m")
        self.last_retrain_time = time.time()
        
        while self._running:
            # sleep in 5s increments to respond to stop quickly
            sleep_ticks = int(AUTO_RETRAIN_INTERVAL_MINS * 60 / 5)
            for _ in range(max(1, sleep_ticks)):
                if not self._running:
                    return
                time.sleep(5)
            
            logger.info("[Scheduler] Triggering periodic model retraining...")
            try:
                self._run_training()
                self.last_retrain_time = time.time()
            except Exception as e:
                logger.error(f"[Scheduler] Error during auto-retraining: {e}", exc_info=True)

    def _run_training(self) -> bool:
        # ===== LSTM CODE: DATA INPUT DARI DATABASE (UNTUK AUTO-RETRAINING) =====
        # Mengambil hingga 5000 baris dari sensor_readings, kolom ph dan tds saja
        # Filter: ph IS NOT NULL AND tds IS NOT NULL
        # Diurutkan ASC (oldest→newest) agar urutan time-series benar
        conn = get_sensor_conn()
        rows = []
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT ph, tds FROM sensor_readings "
                    "WHERE ph IS NOT NULL AND tds IS NOT NULL "
                    "ORDER BY created_at ASC LIMIT 5000"
                )
                rows = cur.fetchall()
        except Exception as e:
            logger.error(f"[Scheduler] DB error fetching data for training: {e}")
            return False
        finally:
            conn.close()

        if len(rows) < lstm_engine.SEQUENCE_LEN + 5:
            logger.warning(f"[Scheduler] Not enough sensor data for training. Found: {len(rows)}")
            return False

        logger.info(f"[Scheduler] Starting training with {len(rows)} data points...")
        try:
            # ===== LSTM CODE: TRAINING MODEL (DIPANGGIL DARI SCHEDULER AUTO-RETRAIN) =====
            # Memanggil lstm_engine.train() dengan data yang sudah di-serialize
            result = lstm_engine.train([_serialize(r) for r in rows])
            logger.info(f"[Scheduler] Training result: {result}")
            return result.get("success", False)
        except Exception as e:
            logger.error(f"[Scheduler] Exception during training: {e}")
            return False
