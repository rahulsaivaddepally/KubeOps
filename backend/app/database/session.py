"""SQLAlchemy engine and session management.

Supports PostgreSQL (recommended for Docker Compose and AWS EKS) and SQLite
(convenient for zero-setup unit tests).
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def _build_engine(database_url: str | None = None):
    settings = get_settings()
    url = database_url or settings.database_url
    connect_args = {}
    engine_kwargs = {"pool_pre_ping": True}

    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        engine_kwargs.pop("pool_pre_ping", None)

    return create_engine(url, connect_args=connect_args, **engine_kwargs)


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def reconfigure_engine(database_url: str) -> None:
    """Rebind engine and SessionLocal (used by isolated API integration tests)."""
    global engine
    engine.dispose()
    engine = _build_engine(database_url)
    SessionLocal.configure(bind=engine)


def init_db() -> None:
    """Create database tables if they do not exist (use Alembic in production)."""
    # Import models so SQLAlchemy registers metadata before create_all.
    from app.database import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
