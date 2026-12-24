"""FastAPI application entry point for LOK App."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import settings
from app.db.session import SessionLocal
from app.services.sla import run_sla_evaluation_cycle

logger = logging.getLogger("lokapp.sla_worker")


async def _sla_background_loop() -> None:
    """Periodically checks active complaints for approaching SLA deadlines & breaches."""
    interval = max(10, settings.SLA_WORKER_INTERVAL_SECONDS)
    while True:
        try:
            with SessionLocal() as db:
                report = run_sla_evaluation_cycle(db)
                if (
                    report.approaching_flagged
                    or report.level1_escalations
                    or report.level2_escalations
                ):
                    logger.info(
                        "SLA cycle: evaluated=%d approaching=%d L1=%d L2=%d",
                        report.evaluated_count,
                        report.approaching_flagged,
                        report.level1_escalations,
                        report.level2_escalations,
                    )
        except Exception as exc:
            logger.exception("Background SLA evaluation failed: %s", exc)
        await asyncio.sleep(interval)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    worker_task: asyncio.Task | None = None
    if settings.SLA_WORKER_ENABLED and settings.APP_ENV != "test":
        worker_task = asyncio.create_task(_sla_background_loop())
    try:
        yield
    finally:
        if worker_task is not None:
            worker_task.cancel()
            try:
                await worker_task
            except asyncio.CancelledError:
                pass


def create_application() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.2.0",
        description=(
            "LOK App REST API — Crowdsourced Civic Issue Reporting and Resolution System."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Serve locally stored development photos when STORAGE_PROVIDER == "local"
    if settings.STORAGE_PROVIDER == "local":
        uploads_dir = settings.local_uploads_path
        uploads_dir.mkdir(parents=True, exist_ok=True)
        app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get(f"{settings.API_V1_PREFIX}/health", tags=["Health"])
    def health_check() -> dict[str, str]:
        return {
            "status": "ok",
            "service": settings.APP_NAME,
            "version": "0.2.0",
            "storage_provider": settings.STORAGE_PROVIDER,
            "email_provider": settings.EMAIL_PROVIDER,
        }

    return app


app = create_application()
