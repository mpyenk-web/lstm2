"""
API End-to-End Test for Water IoT LSTM Backend.
Verifies all REST API routes and data formats.
"""
import unittest
from fastapi.testclient import TestClient
from app.main import app

class TestApiEndpoints(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_root_endpoint(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("message", data)

    def test_health_endpoint(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("app", data)
        self.assertIn("database", data)
        self.assertIn("mode", data)

    def test_status_endpoint(self):
        res = self.client.get("/api/status")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("standards", data)
        self.assertEqual(data["standards"]["ph_min"], 6.5)
        self.assertEqual(data["standards"]["ph_max"], 8.5)
        self.assertEqual(data["standards"]["tds_max"], 500.0)

    def test_latest_sensor_endpoint(self):
        res = self.client.get("/api/latest")
        self.assertIn(res.status_code, [200, 404])
        if res.status_code == 200:
            data = res.json()
            self.assertIn("ph", data)
            self.assertIn("tds", data)
            self.assertIn("current_quality", data)

    def test_lstm_predict_endpoint(self):
        res = self.client.get("/api/lstm/predict")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("dosing_required", data)
        self.assertIn("quality", data)

    def test_notifications_endpoint(self):
        res = self.client.get("/api/notifications")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIsInstance(data, list)

    def test_dosing_history_endpoint(self):
        res = self.client.get("/api/dosing/history")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIsInstance(data, list)

    def test_post_sensor_reading_and_auto_evaluation(self):
        payload = {
            "device_id": "TEST_POST_DEVICE",
            "ph": 5.8,
            "tds": 320.0,
            "temperature": 25.5,
            "turbidity": 5.0,
            "water_level_cm": 80.0,
            "water_volume_liter": 1000.0,
            "water_status": "TIDAK_STANDAR"
        }
        res = self.client.post("/api/sensor-readings", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data.get("success"))
        self.assertIn("id", data)

        res_latest = self.client.get("/api/latest")
        self.assertEqual(res_latest.status_code, 200)
        latest_data = res_latest.json()
        self.assertEqual(latest_data["current_quality"]["status"], "TIDAK_STANDAR")


if __name__ == "__main__":
    unittest.main()
