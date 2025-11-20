from apitally.fastapi import ApitallyMiddleware
from fastapi import FastAPI, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import ConnectionFailure
from starlette import status
from starlette.responses import JSONResponse
from src.api.routers.base_router import base_router
from src.api.routers.kpi_compute_router import router as kpi_compute_router
from src.core.middleware.logging import register_middleware
from src.core.database import get_db, close_mongo_connection, connect_to_mongo
from src.core.config import config
from src.core.middleware.logging import logger
from src.database.duckdb_raw_data import duckdb_raw_data_manager

async def initialize_duckdb():
    # Initialize DuckDB raw data manager
    # The manager is already initialized on import, but we can verify the connection
    try:
        stats = duckdb_raw_data_manager.get_data_statistics()
        print(f"DuckDB raw data manager initialized. Total records: {stats.get('total_records', 0)}")
    except Exception as e:
        print(f"Error initializing DuckDB: {e}")
        raise

app = FastAPI(title="command-wall")

app.add_event_handler("startup", connect_to_mongo)
app.add_event_handler("startup", initialize_duckdb)
# Note: We no longer initialize SQLModel tables since we removed MariaDB
app.add_event_handler("shutdown", close_mongo_connection)
app.include_router(router=base_router)
register_middleware(app)

@app.get("/")
async def root():
    return {"message": "Hello from the command wall"}

@app.get("/health", tags=["Health"])
async def health_check(db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Checks the health of the service and db connection.
    """
    try:
        await db.command('ping')
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ok", "database_connection": "ok"}
        )
    except ConnectionFailure as e:
        logger.error(f"Health check failed, could not connect to MongoDB: {e}")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "error", "database_connection": f"failed: {e}"}
        )
app.add_middleware(
    ApitallyMiddleware,
    client_id="cb0e33c3-79f8-4452-aba5-3f4a51800306",
    env="staging",  # or "dev", "prod"

    # Optionally enable and configure request logging
    enable_request_logging=True,
    log_request_headers=True,
    log_request_body=True,
    log_response_body=True,
    capture_logs=True,
)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.main:app",
        host="127.0.0.1",
        port=3010,
        # reload=True,
    )
