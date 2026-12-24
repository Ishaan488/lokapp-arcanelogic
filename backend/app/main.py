"""FastAPI application entry point for LOK App."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import settings


def create_application() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        description=(
            "LOK App REST API — Crowdsourced Civic Issue Reporting and Resolution System."
        ),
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
            "version": "0.1.0",
            "storage_provider": settings.STORAGE_PROVIDER,
        }

    return app


app = create_application()
