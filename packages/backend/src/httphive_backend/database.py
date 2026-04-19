import os
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class Entry(Base):
    __tablename__ = "entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    method: Mapped[str] = mapped_column(String(10), default="GET")
    headers: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)
    query_params: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)
    tags: Mapped[list[str] | None] = mapped_column(JSON, default=None)
    notes: Mapped[str | None] = mapped_column(Text, default="")
    request_body: Mapped[str | None] = mapped_column(Text, default=None)
    response_status: Mapped[int | None] = mapped_column(Integer, default=None)
    response_headers: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)
    response_body: Mapped[str | None] = mapped_column(Text, default=None)
    response_time_ms: Mapped[float | None] = mapped_column(Float, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    synced_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    key_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)


_engine = None
_SessionLocal = None


def get_database_url() -> str:
    """Get database URL from environment variables or config.
    
    Priority:
    1. DATABASE_URL env var (full connection string)
    2. Individual PG* env vars (for PostgreSQL)
    3. SQLite default
    """
    url = os.environ.get("DATABASE_URL")
    if url:
        return url

    pghost = os.environ.get("PGHOST")
    if pghost:
        pgport = os.environ.get("PGPORT", "5432")
        pgdb = os.environ.get("PGDATABASE", "httphive")
        pguser = os.environ.get("PGUSER", "httphive")
        pgpassword = os.environ.get("PGPASSWORD", "")
        if pgpassword:
            return f"postgresql://{pguser}:{pgpassword}@{pghost}:{pgport}/{pgdb}"
        return f"postgresql://{pguser}@{pghost}:{pgport}/{pgdb}"

    return "sqlite:///./httphive.db"


def get_engine():
    global _engine
    if _engine is None:
        database_url = get_database_url()
        _engine = create_engine(database_url, echo=False)
    return _engine


def get_session_local():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine())
    return _SessionLocal


def init_db():
    """Create all tables (for SQLite or initial setup)."""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)


def get_session():
    """Get a new database session."""
    SessionLocal = get_session_local()
    return SessionLocal()