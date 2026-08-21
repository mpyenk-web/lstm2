import os
from dotenv import load_dotenv

load_dotenv()

# Support both Zeabur MYSQL_* and custom DB_* env vars
def _env(*keys, default=""):
    for k in keys:
        v = os.getenv(k)
        if v:
            return v
    return default

# Database credentials - prioritize MYSQL_* (Zeabur default), fallback DB_*
DB_HOST = _env("MYSQL_HOST", "DB_HOST", default="localhost")
DB_PORT = int(_env("MYSQL_PORT", "DB_PORT", default="3306"))
DB_NAME = _env("MYSQL_DATABASE", "DB_NAME", default="water_iot_angga")
DB_USER = _env("MYSQL_USERNAME", "MYSQL_USER", "DB_USER", default="root")
DB_PASSWORD = _env("MYSQL_PASSWORD", "DB_PASSWORD", default="")

# LSTM tables database (same DB or separate)
DB_NAME_LSTM = _env("DB_NAME_LSTM", "MYSQL_DATABASE", "DB_NAME", default="water_iot_angga")

# Water quality standards (Website 2)
PH_MIN = float(os.getenv("PH_MIN_STANDARD", "6.5"))
PH_MAX = float(os.getenv("PH_MAX_STANDARD", "8.5"))
TDS_MAX = float(os.getenv("TDS_MAX_STANDARD", "500.0"))

# Device online threshold (seconds)
DEVICE_ONLINE_THRESHOLD = int(os.getenv("DEVICE_ONLINE_THRESHOLD", "90"))

# LSTM model path - support custom MODEL_DIR env for cloud deployments
_default_model_dir = os.path.join(os.path.dirname(__file__), "..", "..", "ml", "saved_model")
MODEL_DIR = os.getenv("MODEL_DIR", _default_model_dir)
MODEL_PATH = os.path.join(MODEL_DIR, "lstm_model.keras")
SCALER_PATH = os.path.join(MODEL_DIR, "scaler.pkl")

# LSTM Sequence Length
SEQUENCE_LEN = int(os.getenv("LSTM_SEQUENCE_LENGTH", "10"))

TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Jakarta")

# Background Scheduler Configuration
AUTO_PREDICT_INTERVAL_SECS = int(os.getenv("AUTO_PREDICT_INTERVAL_SECS", "5"))
AUTO_RETRAIN_INTERVAL_MINS = int(os.getenv("AUTO_RETRAIN_INTERVAL_MINS", "60"))

# Dual Simulation/Live Data Mode
DATA_MODE = os.getenv("DATA_MODE", "SIMULATION")

# Minimum interval between dosing simulation triggers to prevent spam (in seconds)
MIN_DOSING_INTERVAL_SECS = int(os.getenv("MIN_DOSING_INTERVAL_SECS", "30"))



