"""
Script diagnostik koneksi database.
Jalankan: python check_db.py
Berguna untuk troubleshooting sebelum deploy.
"""
import os
import sys
import sqlite3
from dotenv import load_dotenv

load_dotenv()

# Support both env var formats
def _env(*keys, default=""):
    for k in keys:
        v = os.getenv(k)
        if v:
            return v
    return default

DATA_MODE = os.getenv("DATA_MODE", "SIMULATION")

print("=" * 50)
print("DATABASE DIAGNOSTICS")
print("=" * 50)
print(f"Data Mode: {DATA_MODE}")

if DATA_MODE == "SIMULATION":
    SIM_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "water_iot_simulation.db")
    print(f"SQLite Path: {SIM_DB_PATH}")
    print()
    print("Testing SQLite connection...")
    try:
        conn = sqlite3.connect(SIM_DB_PATH)
        conn.row_factory = sqlite3.Row
        print("[OK] SQLite Connection successful!")
        
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r["name"] for r in cur.fetchall()]
        print(f"[OK] Tables found: {tables}")
        
        for table in ("sensor_readings", "dosing_events", "lstm_predictions", "dosing_simulations", "notifications"):
            if table in tables:
                cur.execute(f"SELECT COUNT(*) as cnt FROM {table}")
                cnt = cur.fetchone()["cnt"]
                print(f"[OK] {table}: {cnt} rows")
            else:
                print(f"[FAIL] {table} table NOT FOUND")
                
        conn.close()
        print("\n[OK] All SQLite diagnostics passed!")
        sys.exit(0)
    except Exception as e:
        print(f"\n✗ SQLite Connection FAILED: {e}")
        sys.exit(1)

# LIVE MySQL mode
DB_HOST = _env("MYSQL_HOST", "DB_HOST", default="localhost")
DB_PORT = int(_env("MYSQL_PORT", "DB_PORT", default="3306"))
DB_NAME = _env("MYSQL_DATABASE", "DB_NAME", default="water_iot_angga")
DB_USER = _env("MYSQL_USERNAME", "MYSQL_USER", "DB_USER", default="root")
DB_PASSWORD = _env("MYSQL_PASSWORD", "DB_PASSWORD", default="")

print(f"Host    : {DB_HOST}")
print(f"Port    : {DB_PORT}")
print(f"Database: {DB_NAME}")
print(f"User    : {DB_USER}")
print(f"Password: {'*' * len(DB_PASSWORD) if DB_PASSWORD else '(empty)'}")
print()

try:
    import pymysql
    print("[OK] pymysql installed")
except ImportError:
    print("[FAIL] pymysql not installed. Run: pip install pymysql")
    sys.exit(1)

print("\nTesting connection...")
try:
    conn = pymysql.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER,
        password=DB_PASSWORD, database=DB_NAME,
        charset="utf8mb4", connect_timeout=10,
        cursorclass=pymysql.cursors.DictCursor,
    )
    print("[OK] Connection successful!")

    with conn.cursor() as cur:
        cur.execute("SELECT VERSION() as v")
        ver = cur.fetchone()
        print(f"[OK] MySQL version: {ver['v']}")

        cur.execute("SHOW TABLES")
        tables = [list(r.values())[0] for r in cur.fetchall()]
        print(f"[OK] Tables found: {tables}")

        for table in ("sensor_readings", "dosing_events", "lstm_predictions", "dosing_simulations", "notifications"):
            if table in tables:
                cur.execute(f"SELECT COUNT(*) as cnt FROM {table}")
                cnt = cur.fetchone()["cnt"]
                print(f"[OK] {table}: {cnt} rows")
            else:
                print(f"[FAIL] {table} table NOT FOUND")

    conn.close()
    print("\n[OK] All MySQL checks passed!")

except pymysql.err.OperationalError as e:
    code = e.args[0]
    msg = e.args[1] if len(e.args) > 1 else str(e)
    print(f"\n✗ Connection FAILED (MySQL error {code})")
    if code == 1045:
        print("  → Access denied. Check DB_USER and DB_PASSWORD")
    elif code == 1049:
        print(f"  → Database '{DB_NAME}' not found. Check DB_NAME")
    elif code == 2003:
        print(f"  → Can't connect to host '{DB_HOST}:{DB_PORT}'. Check DB_HOST and DB_PORT")
    elif code == 2005:
        print(f"  → Unknown host '{DB_HOST}'. Check DB_HOST")
    else:
        print(f"  → {msg}")
    sys.exit(1)
except Exception as e:
    print(f"\n✗ Unexpected error: {type(e).__name__}: {e}")
    sys.exit(1)
