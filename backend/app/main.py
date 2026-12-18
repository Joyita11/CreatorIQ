import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text
from starlette.responses import JSONResponse

from app.config import API_PREFIX, APP_NAME, CORS_ORIGINS
from app.database import SessionLocal
from app.models import SyncRun
from app.automations import process_automations_once
from app.routers import analytics, auth, campaigns, collaborations, dashboard, integrations, multiplatform, notifications, reports, revenue, users, workspaces
from app.retention import purge_expired_workspace_activity, purge_expired_youtube_data


logger = logging.getLogger(__name__)


async def _retention_loop():
    while True:
        await asyncio.sleep(6 * 60 * 60)
        try:
            with SessionLocal() as db:
                purge_expired_youtube_data(db)
                purge_expired_workspace_activity(db)
                db.commit()
        except Exception:
            logger.exception("CreatorIQ data-retention cleanup failed.")


async def _automation_loop():
    while True:
        await asyncio.sleep(30)
        try:
            await asyncio.to_thread(process_automations_once)
        except Exception:
            logger.exception("CreatorIQ scheduled-report or alert processing failed.")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    with SessionLocal() as db:
        interrupted = db.scalars(select(SyncRun).where(SyncRun.status == "running")).all()
        for run in interrupted:
            run.status = "failed"
            run.error_message = "Sync was interrupted when the API stopped. Start a new sync."
            run.finished_at = datetime.now(timezone.utc)
        purge_expired_youtube_data(db)
        purge_expired_workspace_activity(db)
        db.commit()
    cleanup_task = asyncio.create_task(_retention_loop())
    automation_task = asyncio.create_task(_automation_loop())
    try:
        yield
    finally:
        cleanup_task.cancel()
        automation_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        try:
            await automation_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title=APP_NAME,
    description="CreatorIQ analytics, creator revenue, workspace notifications, and report exports API.",
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Workspace-ID"],
)

app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(users.router, prefix=API_PREFIX)
app.include_router(users.admin_router, prefix=API_PREFIX)
app.include_router(workspaces.router, prefix=API_PREFIX)
app.include_router(dashboard.router, prefix=API_PREFIX)
app.include_router(analytics.router, prefix=API_PREFIX)
app.include_router(campaigns.router, prefix=API_PREFIX)
app.include_router(collaborations.router, prefix=API_PREFIX)
app.include_router(revenue.router, prefix=API_PREFIX)
app.include_router(notifications.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)
app.include_router(integrations.router, prefix=API_PREFIX)
app.include_router(multiplatform.router, prefix=API_PREFIX)


@app.get("/health", tags=["system"])
def health_check():
    return {"status": "ok", "service": "creatoriq-api"}


@app.get("/health/ready", tags=["system"])
def readiness_check():
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("CreatorIQ readiness check could not reach the database.")
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "service": "creatoriq-api", "database": "unavailable"},
        )
    return {"status": "ready", "service": "creatoriq-api", "database": "ok"}
