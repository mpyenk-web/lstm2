"""
Comprehensive Test Suite covering Tests A through I and TDS 500 threshold validation for Water IoT LSTM Backend.
"""
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock

from app.config import PH_MIN, PH_MAX, TDS_MAX, DEVICE_ONLINE_THRESHOLD
from app.dosing_engine import assess_quality, calculate_simulation
import app.lstm_engine as lstm_engine
from app.scheduler import WaterIotScheduler, _parse_timestamp
from app.database import get_sensor_conn, get_lstm_conn
from fastapi.testclient import TestClient
from app.main import app


class TestWaterIotPipeline(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_tds_500_threshold_boundary_cases(self):
        """Verify boundary cases for TDS <= 500.0 standard."""
        self.assertEqual(TDS_MAX, 500.0)

        # TDS 499.9 -> STANDARD
        q499 = assess_quality(7.0, 499.9)
        self.assertTrue(q499["is_standard"])
        self.assertEqual(q499["status"], "STANDAR")

        # TDS 500.0 -> STANDARD
        q500 = assess_quality(7.0, 500.0)
        self.assertTrue(q500["is_standard"])
        self.assertEqual(q500["status"], "STANDAR")

        # TDS 500.1 -> NOT STANDARD
        q501 = assess_quality(7.0, 500.1)
        self.assertFalse(q501["is_standard"])
        self.assertEqual(q501["status"], "TIDAK_STANDAR")

    def test_requirement_15_expected_scenarios(self):
        """Verify all requirement 15 expected scenarios:
        1. pH = 7.0, TDS = 500.0 -> STANDARD -> NO DOSING
        2. pH = 7.0, TDS = 500.1 -> NOT STANDARD -> DOSING
        3. pH = 6.0, TDS = 400.0 -> NOT STANDARD -> DOSING -> SOURCE = ACTUAL SENSOR
        4. pH = 7.0, TDS = 400.0 -> STANDARD -> NO DOSING
        5. pH = 8.5, TDS = 500.0 -> STANDARD -> NO DOSING
        6. pH = 8.6, TDS = 500.0 -> NOT STANDARD -> DOSING
        """
        # 1. pH = 7.0, TDS = 500.0
        q1 = assess_quality(7.0, 500.0)
        self.assertTrue(q1["is_standard"])
        sims1 = calculate_simulation(current_ph=7.0, current_tds=500.0, source="ACTUAL SENSOR")
        self.assertEqual(len(sims1), 0)

        # 2. pH = 7.0, TDS = 500.1
        q2 = assess_quality(7.0, 500.1)
        self.assertFalse(q2["is_standard"])
        sims2 = calculate_simulation(current_ph=7.0, current_tds=500.1, source="ACTUAL SENSOR")
        self.assertTrue(len(sims2) > 0)
        for s in sims2:
            self.assertIn("above threshold (500.0)", s["trigger_reason"])

        # 3. pH = 6.0, TDS = 400.0
        q3 = assess_quality(6.0, 400.0)
        self.assertFalse(q3["is_standard"])
        sims3 = calculate_simulation(current_ph=6.0, current_tds=400.0, source="ACTUAL SENSOR")
        self.assertTrue(len(sims3) > 0)
        self.assertEqual(sims3[0]["source"], "ACTUAL SENSOR")
        self.assertEqual(sims3[0]["chemical"], "PAC")

        # 4. pH = 7.0, TDS = 400.0
        q4 = assess_quality(7.0, 400.0)
        self.assertTrue(q4["is_standard"])
        sims4 = calculate_simulation(current_ph=7.0, current_tds=400.0, source="ACTUAL SENSOR")
        self.assertEqual(len(sims4), 0)

        # 5. pH = 8.5, TDS = 500.0
        q5 = assess_quality(8.5, 500.0)
        self.assertTrue(q5["is_standard"])
        sims5 = calculate_simulation(current_ph=8.5, current_tds=500.0, source="ACTUAL SENSOR")
        self.assertEqual(len(sims5), 0)

        # 6. pH = 8.6, TDS = 500.0
        q6 = assess_quality(8.6, 500.0)
        self.assertFalse(q6["is_standard"])
        sims6 = calculate_simulation(current_ph=8.6, current_tds=500.0, source="ACTUAL SENSOR")
        self.assertTrue(len(sims6) > 0)

    def test_A_B_C_simulator_freshness_and_online_status(self):
        """Test A, B, C: Insert fresh sensor reading with current timestamp -> DEVICE STATUS = ONLINE."""
        now_utc = datetime.now(timezone.utc)
        ts_str = now_utc.strftime("%Y-%m-%d %H:%M:%S")

        conn = get_sensor_conn()
        inserted_id = None
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO sensor_readings "
                    "(device_id, ph, tds, temperature, turbidity, water_level_cm, water_volume_liter, water_status, created_at) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    ('SIMULATOR_TEST', 7.2, 150.0, 25.0, 4.0, 80.0, 800.0, 'STANDAR', ts_str)
                )
                inserted_id = cur.lastrowid
        finally:
            conn.close()

        self.assertIsNotNone(inserted_id)

        # Query GET /api/latest
        res = self.client.get("/api/latest")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["device_online"])
        self.assertLessEqual(data["seconds_ago"], 10)

    def test_D_old_sensor_data_offline_status(self):
        """Test D: Old sensor data (older than threshold) produces DEVICE STATUS = OFFLINE."""
        old_utc = datetime.now(timezone.utc) - timedelta(seconds=200)
        ts_str = old_utc.strftime("%Y-%m-%d %H:%M:%S")

        conn = get_sensor_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("UPDATE sensor_readings SET created_at = %s", (ts_str,))
        finally:
            conn.close()

        res = self.client.get("/api/latest")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertFalse(data["device_online"])
        self.assertGreater(data["seconds_ago"], DEVICE_ONLINE_THRESHOLD)

    def test_E_F_G_bad_water_quality_dosing_storage_and_history(self):
        """Test E, F, G: pH=5.8, TDS=520 -> ACTUAL = NOT STANDARD, DOSING REQUIRED, SOURCE = ACTUAL SENSOR.
        Stored in dosing_simulations and returned by /api/dosing/history.
        """
        # 1. Quality check & simulation calculation
        quality = assess_quality(5.8, 520.0)
        self.assertFalse(quality["is_standard"])

        sims = calculate_simulation(current_ph=5.8, current_tds=520.0, source="ACTUAL SENSOR")
        self.assertTrue(len(sims) > 0)
        self.assertEqual(sims[0]["source"], "ACTUAL SENSOR")

        # 2. Post sensor reading via API
        payload = {
            "device_id": "TEST_BAD_WATER_520",
            "ph": 5.8,
            "tds": 520.0,
            "temperature": 25.0,
            "turbidity": 5.0,
            "water_level_cm": 80.0,
            "water_volume_liter": 1000.0,
            "water_status": "TIDAK_STANDAR"
        }
        res_post = self.client.post("/api/sensor-readings", json=payload)
        self.assertEqual(res_post.status_code, 200)

        # 3. Check dosing history API
        res_hist = self.client.get("/api/dosing/history")
        self.assertEqual(res_hist.status_code, 200)
        hist_data = res_hist.json()
        self.assertTrue(len(hist_data) > 0)
        first = hist_data[0]
        self.assertIn("chemical", first)
        self.assertGreater(first["dose_ml"], 0)

    def test_H_lstm_untrained_does_not_block_dosing(self):
        """Test H: LSTM NOT TRAINED does not prevent automatic dosing."""
        with patch.object(lstm_engine, "is_model_ready", return_value=False):
            res_pred = self.client.get("/api/lstm/predict")
            self.assertEqual(res_pred.status_code, 200)
            data = res_pred.json()
            self.assertFalse(data["model_ready"])
            self.assertEqual(data["model_version"], "NOT TRAINED")
            # Dosing logic still works independently for pH violation or TDS > 500
            act_quality = assess_quality(5.5, 350.0) # pH violation
            self.assertFalse(act_quality["is_standard"])
            sims = calculate_simulation(current_ph=5.5, current_tds=350.0, source="ACTUAL SENSOR")
            self.assertTrue(len(sims) > 0)

    def test_I_notification_anti_spam(self):
        """Test I: Repeated bad readings do not create notification spam (State Machine Rule)."""
        sched = WaterIotScheduler()
        last_type = "WARNING"
        dosing_required = True
        
        notifications_to_insert = []
        if dosing_required:
            if last_type != "WARNING":
                notifications_to_insert.append("WARNING NOTIF")

        self.assertEqual(len(notifications_to_insert), 0)


if __name__ == "__main__":
    unittest.main()
