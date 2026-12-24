"""Database connection engine and per-request database session helper.

Note for cloud PostgreSQL (Neon / Supabase):
`pool_pre_ping=True` tests idle connections before using them so serverless
database sleep/wake cycles do not cause sudden dropped-connection errors.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a clean DB session per HTTP request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
