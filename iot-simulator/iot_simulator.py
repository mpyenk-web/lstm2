"""
IoT Closed-Loop Simulator - Water Treatment System
Simulates sensor drifts and closed-loop dosing chemical recovery.
Sends readings to FastAPI Backend every 3 seconds.
"""
import time
import json
import urllib.request
import urllib.error
import random
from datetime import datetime

# API Configuration
API_URL = "http://127.0.0.1:8000/api"

# Simulation State Tracker
# 0: NORMAL, 1: ANOMALOUS DRIFT, 2: RECOVERY (ACTIVE DOSING)
state = 0
state_counter = 0
state_names = {
    0: "NORMAL",
    1: "ANOMALOUS DRIFT",
    2: "RECOVERY (ACTIVE DOSING)"
}

# Active dosing variables
last_applied_dosing_id = None
active_dosing_info = None

# Initial sensor state
sensor_data = {
    "device_id": "SIMULATOR_ESP32",
    "ph": 7.2,
    "tds": 150.0,
    "temperature": 26.0,
    "turbidity": 4.0,
    "distance_cm": 20.0,
    "water_level_cm": 80.0,
    "water_volume_liter": 800.0,
    "pac_pump_status": 0,
    "kaporit_pump_status": 0,
    "pac_pump_duration_sec": 0.0,
    "kaporit_pump_duration_sec": 0.0,
    "pac_dose_ml": 0.0,
    "kaporit_dose_ml": 0.0,
    "pac_dose_mg_l": 0.0,
    "kaporit_dose_mg_l": 0.0,
    "water_status": "STANDAR"
}


def get_latest_dosing_simulation():
    """Poll the backend for the latest dosing simulation event."""
    try:
        url = f"{API_URL}/dosing-simulations/latest"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=2) as response:
            if response.status == 200:
                data = json.loads(response.read().decode('utf-8'))
                return data
    except Exception:
        # Silently ignore api lookup errors (if backend is restarting)
        pass
    return None


def send_sensor_readings(data):
    """POST telemetry data to the backend API."""
    try:
        url = f"{API_URL}/sensor-readings"
        req_data = json.dumps(data).encode('utf-8')
        req = urllib.request.Request(
            url,
            data=req_data,
            headers={'Content-Type': 'application/json'},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=2) as response:
            if response.status == 200:
                res = json.loads(response.read().decode('utf-8'))
                return res.get("success", False)
    except urllib.error.URLError:
        print("[Simulator ERROR] Cannot connect to Backend API. Is the server running on localhost:8000?")
    except Exception as e:
        print(f"[Simulator ERROR] Failed to send data: {e}")
    return False


def update_simulation():
    """Process one tick of the time-series state-machine."""
    global state, state_counter, last_applied_dosing_id, active_dosing_info

    state_counter += 1

    # Quality checking
    ph_ok = 6.5 <= sensor_data["ph"] <= 8.5
    tds_ok = sensor_data["tds"] <= 500.0
    is_standard = ph_ok and tds_ok
    sensor_data["water_status"] = "STANDAR" if is_standard else "TIDAK_STANDAR"

    # 1. State 0: Normal Operation
    if state == 0:
        # Subtle, natural fluctuations
        sensor_data["ph"] += random.uniform(-0.02, 0.02)
        sensor_data["ph"] = max(6.9, min(7.5, round(sensor_data["ph"], 2)))

        sensor_data["tds"] += random.uniform(-1.0, 1.0)
        sensor_data["tds"] = max(130.0, min(170.0, round(sensor_data["tds"], 1)))

        sensor_data["temperature"] += random.uniform(-0.05, 0.05)
        sensor_data["temperature"] = max(25.0, min(27.0, round(sensor_data["temperature"], 2)))

        sensor_data["turbidity"] += random.uniform(-0.1, 0.1)
        sensor_data["turbidity"] = max(3.0, min(6.0, round(sensor_data["turbidity"], 2)))

        # Level sits around 80 cm
        sensor_data["water_level_cm"] += random.uniform(-0.1, 0.1)
        sensor_data["water_level_cm"] = max(78.0, min(82.0, round(sensor_data["water_level_cm"], 2)))
        sensor_data["distance_cm"] = round(100.0 - sensor_data["water_level_cm"], 2)
        sensor_data["water_volume_liter"] = round(sensor_data["water_level_cm"] * 10.0, 2)

        # Clear active dosing pump values
        sensor_data["pac_pump_status"] = 0
        sensor_data["kaporit_pump_status"] = 0
        sensor_data["pac_pump_duration_sec"] = 0.0
        sensor_data["kaporit_pump_duration_sec"] = 0.0
        sensor_data["pac_dose_ml"] = 0.0
        sensor_data["kaporit_dose_ml"] = 0.0
        sensor_data["pac_dose_mg_l"] = 0.0
        sensor_data["kaporit_dose_mg_l"] = 0.0

        # After 12 ticks (~36 seconds), trigger drift contamination
        if state_counter >= 12:
            state = 1
            state_counter = 0
            print("\n[Simulator Event] Water quality contamination started! Transitioning to ANOMALOUS DRIFT state.")

    # 2. State 1: Anomalous Contamination Drift
    elif state == 1:
        # pH drops slowly
        sensor_data["ph"] -= random.uniform(0.06, 0.12)
        sensor_data["ph"] = max(4.5, round(sensor_data["ph"], 2))

        # TDS rises rapidly
        sensor_data["tds"] += random.uniform(15.0, 25.0)
        sensor_data["tds"] = min(500.0, round(sensor_data["tds"], 1))

        # Turbidity increases
        sensor_data["turbidity"] += random.uniform(0.6, 1.4)
        sensor_data["turbidity"] = min(30.0, round(sensor_data["turbidity"], 2))

        # Fluid dynamics drift slightly
        sensor_data["water_level_cm"] += random.uniform(-0.05, 0.05)
        sensor_data["water_level_cm"] = round(sensor_data["water_level_cm"], 2)
        sensor_data["distance_cm"] = round(100.0 - sensor_data["water_level_cm"], 2)
        sensor_data["water_volume_liter"] = round(sensor_data["water_level_cm"] * 10.0, 2)

        # Poll database for new dosing trigger
        sim = get_latest_dosing_simulation()
        if sim and sim.get("simulation_status") == "SIMULATED":
            sim_id = sim.get("id")
            if sim_id != last_applied_dosing_id:
                # Found new simulation to apply
                last_applied_dosing_id = sim_id
                active_dosing_info = sim
                state = 2
                state_counter = 0
                print(f"\n[Simulator Event] Dosing simulation detected! (ID: {sim_id}, Chemical: {sim.get('chemical')})")
                print(f"                  Dose: {sim.get('dose_ml')} mL, Duration: {sim.get('duration_sec')} sec. Entering RECOVERY state.")

    # 3. State 2: Active Dosing Recovery (Closed-Loop feedback)
    elif state == 2:
        if active_dosing_info:
            chem = active_dosing_info.get("chemical")
            dose = float(active_dosing_info.get("dose_ml", 0.0))
            dur = float(active_dosing_info.get("duration_sec", 0.0))
            mg_l = float(active_dosing_info.get("dose_mg_l", 0.0))

            if chem == "PAC":
                sensor_data["pac_pump_status"] = 1
                sensor_data["pac_pump_duration_sec"] = dur
                sensor_data["pac_dose_ml"] = dose
                sensor_data["pac_dose_mg_l"] = mg_l

                # PAC adjusts pH upwards & clarifies TDS/Turbidity
                sensor_data["ph"] += random.uniform(0.18, 0.28)
                sensor_data["ph"] = min(7.2, round(sensor_data["ph"], 2))

                sensor_data["tds"] -= random.uniform(25.0, 45.0)
                sensor_data["tds"] = max(150.0, round(sensor_data["tds"], 1))

                sensor_data["turbidity"] -= random.uniform(3.0, 6.0)
                sensor_data["turbidity"] = max(4.0, round(sensor_data["turbidity"], 2))

            elif chem == "KAPORIT":
                sensor_data["kaporit_pump_status"] = 1
                sensor_data["kaporit_pump_duration_sec"] = dur
                sensor_data["kaporit_dose_ml"] = dose
                sensor_data["kaporit_dose_mg_l"] = mg_l

                # Kaporit cleans TDS
                sensor_data["tds"] -= random.uniform(35.0, 60.0)
                sensor_data["tds"] = max(150.0, round(sensor_data["tds"], 1))

                # Kaporit slightly increases pH
                sensor_data["ph"] += random.uniform(-0.01, 0.04)
                sensor_data["ph"] = round(sensor_data["ph"], 2)

            # If water quality parameters returned to normal standards, return to normal state
            if 6.5 <= sensor_data["ph"] <= 8.5 and sensor_data["tds"] <= 500.0:
                state = 0
                state_counter = 0
                active_dosing_info = None
                print("\n[Simulator Event] Water parameters restored to standard. Transitioning to NORMAL state.")


def main():
    print("=" * 60)
    print("           WATER TREATMENT IOT CLOSED-LOOP SIMULATOR")
    print("=" * 60)
    print(f"Backend Target  : {API_URL}")
    print("Update Interval : 3 seconds")
    print("Press Ctrl+C to terminate.")
    print("-" * 60)

    try:
        while True:
            # Update values
            update_simulation()

            # Print status summary
            time_str = datetime.now().strftime("%H:%M:%S")
            pumps = []
            if sensor_data["pac_pump_status"]:
                pumps.append(f"PAC Pump (ON, {sensor_data['pac_dose_ml']}mL)")
            if sensor_data["kaporit_pump_status"]:
                pumps.append(f"Kaporit Pump (ON, {sensor_data['kaporit_dose_ml']}mL)")
            pump_str = " | ".join(pumps) if pumps else "Pumps: IDLE"

            print(f"[{time_str}] State: {state_names[state]} | pH: {sensor_data['ph']:.2f} | "
                  f"TDS: {sensor_data['tds']:.1f} ppm | Turb: {sensor_data['turbidity']:.1f} NTU | "
                  f"{pump_str} | Status: {sensor_data['water_status']}")

            # Post data to api
            send_sensor_readings(sensor_data)

            # Sleep
            time.sleep(3.0)

    except KeyboardInterrupt:
        print("\nSimulator stopped by user.")


if __name__ == "__main__":
    main()
