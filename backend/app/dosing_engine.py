"""
Dosing Simulation Engine - DEVELOPMENT/PLACEHOLDER
SIMULASI DOSING - BUKAN KONTROL POMPA AKTUAL
"""
from app.config import PH_MIN, PH_MAX, TDS_MAX

# DEVELOPMENT/PLACEHOLDER DOSING FORMULA CONFIGURATION
# Adjust parameters below as per real plant calibrations.
DOSING_CONFIG = {
    "FORMULA_TYPE": "DEVELOPMENT/PLACEHOLDER",
    "PAC": {
        "base_dose_ml": 10.0,
        "ph_multiplier": 5.0,      # ml per unit ph deviation
        "tds_multiplier": 0.05,    # ml per unit tds deviation
        "concentration_mg_l_per_ml": 0.8,
        "pump_flow_rate_ml_sec": 2.0, # 2.0 ml/sec flow rate
    },
    "KAPORIT": {
        "base_dose_ml": 5.0,
        "tds_multiplier": 0.02,    # ml per unit tds deviation
        "concentration_mg_l_per_ml": 0.5,
        "pump_flow_rate_ml_sec": 1.0, # 1.0 ml/sec flow rate
    }
}


def assess_quality(ph: float, tds: float) -> dict:
    """Return quality status and which parameters are out of range."""
    if ph is None or tds is None:
        return {"is_standard": None, "ph_ok": None, "tds_ok": None, "status": "UNKNOWN"}
    ph_ok = PH_MIN <= ph <= PH_MAX
    tds_ok = tds <= TDS_MAX
    is_standard = ph_ok and tds_ok
    return {
        "is_standard": is_standard,
        "ph_ok": ph_ok,
        "tds_ok": tds_ok,
        "status": "STANDAR" if is_standard else "TIDAK_STANDAR",
    }


def calculate_simulation(
    current_ph: float,
    current_tds: float,
    predicted_ph: float = None,
    predicted_tds: float = None,
    target_ph: float = 7.0,
    target_tds: float = 200.0,
    water_volume: float = 1000.0,
    source: str = "ACTUAL SENSOR"
) -> list[dict]:
    """
    Simulate dosing calculations using existing formula parameters.
    Outputs: chemical, trigger_reason, dose_ml, dose_mg_l, duration_sec, simulation_status='SIMULATED'
    """
    # Evaluate based on decision source
    if source == "LSTM PREDICTION" and predicted_ph is not None and predicted_tds is not None:
        eval_ph = predicted_ph
        eval_tds = predicted_tds
        reason_prefix = "Predicted"
    else:
        eval_ph = current_ph
        eval_tds = current_tds
        reason_prefix = "Current"

    if eval_ph is None or eval_tds is None:
        return []

    quality = assess_quality(eval_ph, eval_tds)
    if quality["is_standard"]:
        return []

    simulations = []

    # PAC dosing (neutralization, pH or TDS correction)
    if not quality["ph_ok"] or not quality["tds_ok"]:
        cfg = DOSING_CONFIG["PAC"]
        ph_dev = 0.0
        if eval_ph < PH_MIN:
            ph_dev = PH_MIN - eval_ph
        elif eval_ph > PH_MAX:
            ph_dev = eval_ph - PH_MAX
            
        tds_dev = max(0.0, eval_tds - TDS_MAX)

        dose_ml = cfg["base_dose_ml"] + (ph_dev * cfg["ph_multiplier"]) + (tds_dev * cfg["tds_multiplier"])
        volume_factor = water_volume / 1000.0 if water_volume and water_volume > 0 else 1.0
        dose_ml = dose_ml * volume_factor
        
        dose_mg_l = dose_ml * cfg["concentration_mg_l_per_ml"]
        duration_sec = dose_ml / cfg["pump_flow_rate_ml_sec"]

        reasons = []
        if not quality["ph_ok"]:
            if eval_ph < PH_MIN:
                reasons.append(f"{reason_prefix} pH {eval_ph} below standard limit ({PH_MIN})")
            else:
                reasons.append(f"{reason_prefix} pH {eval_ph} above standard limit ({PH_MAX})")
        if not quality["tds_ok"]:
            reasons.append(f"{reason_prefix} TDS {eval_tds} above threshold ({TDS_MAX})")

        simulations.append({
            "chemical": "PAC",
            "trigger_reason": f"[{source}] " + "; ".join(reasons),
            "predicted_ph": predicted_ph,
            "predicted_tds": predicted_tds,
            "actual_ph": current_ph,
            "actual_tds": current_tds,
            "target_ph": target_ph,
            "target_tds": target_tds,
            "dose_ml": round(dose_ml, 2),
            "dose_mg_l": round(dose_mg_l, 2),
            "duration_sec": round(duration_sec, 2),
            "simulation_status": "SIMULATED",
            "source": source
        })

    # KAPORIT dosing (disinfection, TDS triggered)
    if not quality["tds_ok"]:
        cfg = DOSING_CONFIG["KAPORIT"]
        tds_dev = eval_tds - TDS_MAX
        
        dose_ml = cfg["base_dose_ml"] + (tds_dev * cfg["tds_multiplier"])
        volume_factor = water_volume / 1000.0 if water_volume and water_volume > 0 else 1.0
        dose_ml = dose_ml * volume_factor
        
        dose_mg_l = dose_ml * cfg["concentration_mg_l_per_ml"]
        duration_sec = dose_ml / cfg["pump_flow_rate_ml_sec"]

        simulations.append({
            "chemical": "KAPORIT",
            "trigger_reason": f"[{source}] {reason_prefix} TDS {eval_tds} above threshold ({TDS_MAX}) - disinfection",
            "predicted_ph": predicted_ph,
            "predicted_tds": predicted_tds,
            "actual_ph": current_ph,
            "actual_tds": current_tds,
            "target_ph": target_ph,
            "target_tds": target_tds,
            "dose_ml": round(dose_ml, 2),
            "dose_mg_l": round(dose_mg_l, 2),
            "duration_sec": round(duration_sec, 2),
            "simulation_status": "SIMULATED",
            "source": source
        })

    return simulations

