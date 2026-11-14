import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import text
from sqlalchemy.orm import Session

from . import config
from .alerting import delete_old_logs, evaluate_rules
from .database import SessionLocal, get_db, init_db
from .routes import alerts, logs, stats

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("logflarex")


def run_background_checks():
    db = SessionLocal()
    try:
        evaluate_rules(db)
        removed = delete_old_logs(db, config.RETENTION_DAYS)
        if removed:
            logger.info("Retention: deleted %d logs older than %d days", removed, config.RETENTION_DAYS)
    finally:
        db.close()


async def background_worker():
    while True:
        try:
            # The DB code is synchronous, so run it in a thread to keep the event loop free.
            await asyncio.to_thread(run_background_checks)
        except Exception:
            logger.exception("Background check failed")
        await asyncio.sleep(config.ALERT_CHECK_INTERVAL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    worker = asyncio.create_task(background_worker()) if config.ENABLE_WORKER else None
    yield
    if worker:
        worker.cancel()


app = FastAPI(
    title="LogFlareX API",
    description="Ingest logs, explore them, and get alerted when things go wrong.",
    version="1.0.0",
    lifespan=lifespan,
)

Instrumentator().instrument(app).expose(app, include_in_schema=False)

app.include_router(logs.router)
app.include_router(alerts.router)
app.include_router(stats.router)


@app.get("/health", tags=["health"])
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Health check could not reach the database")
        return JSONResponse(status_code=503, content={"status": "error", "database": "unreachable"})
    return {"status": "ok", "database": "ok"}


@app.get("/", include_in_schema=False)
def root():
    return {"message": "LogFlareX API is running", "docs": "/docs"}
