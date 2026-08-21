import pymysql
import pymysql.cursors
import logging
import sqlite3
import re
import os
from app.config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME, DB_NAME_LSTM, DATA_MODE

logger = logging.getLogger(__name__)

# File path for simulated SQLite database
SIM_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "water_iot_simulation.db")

class SQLiteCursor:
    def __init__(self, sqlite_conn):
        sqlite_conn.row_factory = sqlite3.Row
        self.cur = sqlite_conn.cursor()
        self.lastrowid = None

    def execute(self, sql, params=None):
        # Convert %s placeholder format (MySQL) to ? format (SQLite)
        sql_translated = re.sub(r'%s', '?', sql)
        
        # Parse params
        if params is not None:
            if not isinstance(params, (list, tuple)):
                params = (params,)
            else:
                params = tuple(params)
        else:
            params = ()
            
        self.cur.execute(sql_translated, params)
        self.lastrowid = self.cur.lastrowid
        return self

    def fetchone(self):
        row = self.cur.fetchone()
        if row is None:
            return None
        return dict(row)

    def fetchall(self):
        rows = self.cur.fetchall()
        return [dict(r) for r in rows]

    def close(self):
        self.cur.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


class SQLiteConnectionWrapper:
    def __init__(self, db_path):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.isolation_level = None # autocommit mode
        self._init_db()

    def _init_db(self):
        cursor = self.conn.cursor()
        # sensor_readings
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS sensor_readings (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          device_id TEXT DEFAULT 'ESP32',
          ph REAL DEFAULT NULL,
          tds REAL DEFAULT NULL,
          temperature REAL DEFAULT NULL,
          turbidity REAL DEFAULT NULL,
          distance_cm REAL DEFAULT NULL,
          water_level_cm REAL DEFAULT NULL,
          water_volume_liter REAL DEFAULT NULL,
          pac_pump_status INTEGER DEFAULT 0,
          kaporit_pump_status INTEGER DEFAULT 0,
          pac_pump_duration_sec REAL DEFAULT 0.00,
          kaporit_pump_duration_sec REAL DEFAULT 0.00,
          pac_dose_ml REAL DEFAULT 0.00,
          kaporit_dose_ml REAL DEFAULT 0.00,
          pac_dose_mg_l REAL DEFAULT 0.00,
          kaporit_dose_mg_l REAL DEFAULT 0.00,
          water_status TEXT DEFAULT 'STANDAR',
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # dosing_events
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS dosing_events (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          event_uid TEXT DEFAULT NULL,
          device_id TEXT DEFAULT 'ESP32',
          chemical TEXT DEFAULT NULL,
          duration_sec REAL DEFAULT NULL,
          dose_ml REAL DEFAULT NULL,
          dose_mg_l REAL DEFAULT NULL,
          ph_at_event REAL DEFAULT NULL,
          tds_at_event REAL DEFAULT NULL,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # lstm_predictions
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS lstm_predictions (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          sensor_reading_id INTEGER DEFAULT NULL,
          predicted_ph REAL DEFAULT NULL,
          predicted_tds REAL DEFAULT NULL,
          actual_ph REAL DEFAULT NULL,
          actual_tds REAL DEFAULT NULL,
          model_version TEXT DEFAULT 'LSTM-v1',
          predicted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        
        # dosing_simulations
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS dosing_simulations (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          prediction_id INTEGER DEFAULT NULL,
          chemical TEXT NOT NULL,
          trigger_reason TEXT NOT NULL,
          predicted_ph REAL DEFAULT NULL,
          predicted_tds REAL DEFAULT NULL,
          target_ph REAL DEFAULT NULL,
          target_tds REAL DEFAULT NULL,
          dose_ml REAL DEFAULT 0.00,
          dose_mg_l REAL DEFAULT 0.00,
          duration_sec REAL DEFAULT 0.00,
          simulation_status TEXT DEFAULT 'SIMULATED',
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # notifications
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          sensor_reading_id INTEGER DEFAULT NULL,
          prediction_id INTEGER DEFAULT NULL,
          type TEXT DEFAULT 'WARNING',
          title TEXT DEFAULT NULL,
          message TEXT DEFAULT NULL,
          created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # Check if sensor_readings is empty, insert one initial record
        cursor.execute("SELECT COUNT(*) FROM sensor_readings")
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
            INSERT INTO sensor_readings 
            (device_id, ph, tds, temperature, turbidity, distance_cm, water_level_cm, water_volume_liter, water_status)
            VALUES 
            ('SIMULATOR_ESP32', 7.2, 150.0, 26.0, 4.0, 20.0, 80.0, 800.0, 'STANDAR')
            """)
            
        cursor.close()

    def cursor(self):
        return SQLiteCursor(self.conn)

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def close(self):
        self.conn.close()


def get_conn(db_name: str = None):
    """Return a new DB connection (MySQL if LIVE, SQLite wrapper if SIMULATION)."""
    if DATA_MODE == "SIMULATION":
        return SQLiteConnectionWrapper(SIM_DB_PATH)
        
    target_db = db_name or DB_NAME
    try:
        conn = pymysql.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=target_db,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
            connect_timeout=10,
            read_timeout=30,
            write_timeout=30,
        )
        return conn
    except pymysql.err.OperationalError as e:
        logger.error(f"DB connection failed to {DB_HOST}:{DB_PORT}/{target_db} - {e}")
        raise


def get_sensor_conn():
    return get_conn(DB_NAME)


def get_lstm_conn():
    return get_conn(DB_NAME_LSTM)


def init_db_if_needed():
    """Ensure all required tables (including new notifications table) are created."""
    if DATA_MODE == "SIMULATION":
        # SQLite wrapper init_db handles this
        return
        
    logger.info("Checking and migrating MySQL database tables...")
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            # Create notifications table if missing
            cur.execute("""
            CREATE TABLE IF NOT EXISTS `notifications` (
              `id` bigint UNSIGNED NOT NULL AUTO_INCREMENT,
              `sensor_reading_id` bigint UNSIGNED DEFAULT NULL,
              `prediction_id` bigint UNSIGNED DEFAULT NULL,
              `type` varchar(50) DEFAULT 'WARNING',
              `title` varchar(100) DEFAULT NULL,
              `message` varchar(255) DEFAULT NULL,
              `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
              PRIMARY KEY (`id`),
              KEY `idx_created_at` (`created_at`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            
            # Ensure lstm_predictions table exists
            cur.execute("""
            CREATE TABLE IF NOT EXISTS `lstm_predictions` (
              `id` bigint UNSIGNED NOT NULL AUTO_INCREMENT,
              `sensor_reading_id` bigint UNSIGNED DEFAULT NULL,
              `predicted_ph` decimal(5,2) DEFAULT NULL,
              `predicted_tds` decimal(8,2) DEFAULT NULL,
              `actual_ph` decimal(5,2) DEFAULT NULL,
              `actual_tds` decimal(8,2) DEFAULT NULL,
              `model_version` varchar(50) DEFAULT 'LSTM-v1',
              `predicted_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
              `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
              PRIMARY KEY (`id`),
              KEY `idx_sensor_reading_id` (`sensor_reading_id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            
            # Ensure dosing_simulations table exists
            cur.execute("""
            CREATE TABLE IF NOT EXISTS `dosing_simulations` (
              `id` bigint UNSIGNED NOT NULL AUTO_INCREMENT,
              `prediction_id` bigint UNSIGNED DEFAULT NULL,
              `chemical` enum('PAC','KAPORIT') NOT NULL,
              `trigger_reason` varchar(255) NOT NULL,
              `predicted_ph` decimal(5,2) DEFAULT NULL,
              `predicted_tds` decimal(8,2) DEFAULT NULL,
              `target_ph` decimal(5,2) DEFAULT NULL,
              `target_tds` decimal(8,2) DEFAULT NULL,
              `dose_ml` decimal(10,2) DEFAULT 0.00,
              `dose_mg_l` decimal(10,2) DEFAULT 0.00,
              `duration_sec` decimal(8,2) DEFAULT 0.00,
              `simulation_status` enum('SIMULATED','NO_DOSING','CANCELLED') DEFAULT 'SIMULATED',
              `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
              PRIMARY KEY (`id`),
              KEY `idx_prediction_id` (`prediction_id`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
        conn.close()
        logger.info("[OK] MySQL tables verified.")
    except Exception as e:
        logger.error(f"[WARN] MySQL auto-migration warning/failed: {e}")


def test_connection() -> dict:
    """Test DB connectivity, return status dict (no credentials exposed)."""
    if DATA_MODE == "SIMULATION":
        try:
            conn = get_sensor_conn()
            conn.close()
            return {"success": True, "has_sensor_table": True, "mode": "SIMULATION"}
        except Exception as e:
            return {"success": False, "error_code": "SQLITE_ERROR", "detail": str(e)}
            
    try:
        conn = get_sensor_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
            cur.execute("SHOW TABLES LIKE 'sensor_readings'")
            has_table = cur.fetchone() is not None
        conn.close()
        return {"success": True, "has_sensor_table": has_table, "mode": "LIVE"}
    except pymysql.err.OperationalError as e:
        code = e.args[0] if e.args else 0
        msgs = {
            1045: "DB_AUTH_FAILED",
            1049: "DB_NOT_FOUND",
            2003: "DB_HOST_UNREACHABLE",
            2005: "DB_HOST_UNKNOWN",
        }
        return {"success": False, "error_code": msgs.get(code, "DB_CONNECTION_FAILED"), "mysql_code": code}
    except Exception as e:
        return {"success": False, "error_code": "DB_CONNECTION_FAILED", "detail": str(type(e).__name__)}

