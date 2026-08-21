import logging
import sys
import unittest
from unittest.mock import MagicMock, patch

# Configure logging
logging.basicConfig(level=logging.INFO)

class TestSchedulerImports(unittest.TestCase):
    def test_imports(self):
        """Verify that scheduler module and its dependencies can be imported successfully."""
        try:
            from app.scheduler import WaterIotScheduler
            self.assertTrue(True)
        except Exception as e:
            self.fail(f"Failed to import WaterIotScheduler: {e}")

    @patch("app.scheduler.get_sensor_conn")
    @patch("app.scheduler.get_lstm_conn")
    @patch("app.scheduler.lstm_engine")
    def test_check_and_predict_mock(self, mock_lstm_engine, mock_get_lstm_conn, mock_get_sensor_conn):
        """Test the check_and_predict logic with mocked database connections and engine."""
        from app.scheduler import WaterIotScheduler
        
        # Setup mocks
        mock_sensor_cur = MagicMock()
        mock_sensor_cur.fetchone.side_effect = [
            {"id": 42, "ph": 7.2, "tds": 150.0, "created_at": "2026-08-18T12:00:00"}
        ]
        mock_get_sensor_conn.return_value.cursor.return_value.__enter__.return_value = mock_sensor_cur

        mock_lstm_cur = MagicMock()
        mock_lstm_cur.fetchone.side_effect = [
            None  # No prediction exists yet
        ]
        mock_get_lstm_conn.return_value.cursor.return_value.__enter__.return_value = mock_lstm_cur

        mock_lstm_engine.is_model_ready.return_value = True
        mock_lstm_engine.SEQUENCE_LEN = 10
        mock_lstm_engine.predict.return_value = {
            "predicted_ph": 7.1,
            "predicted_tds": 140.0,
            "model_version": "LSTM-v1"
        }

        # Instantiate scheduler
        sched = WaterIotScheduler()
        
        # Mock database sequence query
        mock_sensor_cur.fetchall.return_value = [
            {"id": i, "ph": 7.0 + (i/10.0), "tds": 100 + i, "temperature": 25.0, "turbidity": 1.0, 
             "water_level_cm": 80.0, "water_volume_liter": 100.0, "created_at": "2026-08-18"}
            for i in range(10)
        ]

        # Call the check and predict method
        sched._check_and_predict()

        # Assert correct methods were called
        mock_lstm_engine.predict.assert_called_once()
        mock_lstm_cur.execute.assert_any_call(
            "SELECT id FROM lstm_predictions WHERE sensor_reading_id = %s LIMIT 1",
            (42,)
        )


if __name__ == "__main__":
    unittest.main()
