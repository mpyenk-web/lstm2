import logging
import sys
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers.api import router
from app.config import DB_HOST, DB_PORT, DB_NAME, DB_USER

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Water IoT LSTM API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")

from app.scheduler import WaterIotScheduler
scheduler_instance = None


@app.on_event("startup")
async def startup():
    logger.info("=== Water IoT LSTM Backend Starting ===")
    logger.info(f"DB Host: {DB_HOST}:{DB_PORT} | DB: {DB_NAME} | User: {DB_USER}")
    from app.database import test_connection, init_db_if_needed
    
    # Initialize and check tables
    init_db_if_needed()
    
    result = test_connection()
    if result["success"]:
        logger.info(f"[OK] Database connected. Mode: {result.get('mode')}. sensor_readings table: {result.get('has_sensor_table')}")
    else:
        logger.error(f"[FAIL] Database connection FAILED: {result}")

    from app.lstm_engine import is_model_ready, MODEL_PATH
    if is_model_ready():
        logger.info("[OK] LSTM model loaded and ready")
    else:
        logger.warning(f"[WARN] LSTM model not found at {MODEL_PATH}. Train via POST /api/lstm/train")


    # Start background scheduler
    global scheduler_instance
    scheduler_instance = WaterIotScheduler()
    scheduler_instance.start()


@app.on_event("shutdown")
async def shutdown():
    global scheduler_instance
    if scheduler_instance:
        logger.info("=== Stopping Water IoT LSTM Backend Scheduler ===")
        scheduler_instance.stop()


@app.get("/")
def root():
    return {"message": "Water IoT LSTM Backend v2", "docs": "/docs", "debug_db": "/api/debug/db"}

