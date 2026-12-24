"""Central configuration loaded from environment variables or `backend/.env`.

In plain words:
- Reads settings like DATABASE_URL, JWT secrets, and photo storage settings.
- Automatically converts `postgres://` or `postgresql://` connection strings
  copied from Neon or Supabase into `postgresql+psycopg://` so SQLAlchemy
  connects cleanly without manual URL editing.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "LOK App API"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # PostgreSQL + PostGIS connection string
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/lokapp"

    # JWT Bearer authentication
    JWT_SECRET_KEY: str = "dev-only-change-me-to-a-long-random-secret"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    # Browser CORS origins (comma-separated string in .env)
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Media Storage Adapter (`local` or `cloudinary`)
    STORAGE_PROVIDER: Literal["local", "cloudinary"] = "local"
    LOCAL_UPLOADS_DIR: str = "uploads"
    PUBLIC_BASE_URL: str = "http://localhost:8000"
    MAX_UPLOAD_SIZE_MB: int = 8

    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""
    CLOUDINARY_FOLDER: str = "lok-app"

    # SLA Evaluation Background Worker (v0.2, FR-07)
    SLA_WORKER_ENABLED: bool = True
    SLA_WORKER_INTERVAL_SECONDS: int = 60

    # Email Notification Adapter (`console` for dev/tests or `smtp` for live delivery, FR-09)
    EMAIL_PROVIDER: Literal["console", "smtp"] = "console"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@lokapp.in"
    SMTP_USE_TLS: bool = True

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Ensure Neon/Supabase PostgreSQL URLs use the `psycopg` v3 driver."""
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if cleaned.startswith("postgres://"):
            return "postgresql+psycopg://" + cleaned[len("postgres://") :]
        if cleaned.startswith("postgresql://"):
            return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
        return cleaned

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def local_uploads_path(self) -> Path:
        path = Path(self.LOCAL_UPLOADS_DIR)
        if not path.is_absolute():
            path = BACKEND_ROOT / path
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
