from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import config
from .models import Base, Entry

_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        db_path = Path(config.database_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(f"sqlite:///{db_path}", echo=False)
    return _engine


def get_session_local():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine())
    return _SessionLocal


def init_db():
    engine = get_engine()
    Base.metadata.create_all(bind=engine)


def get_session() -> Session:
    SessionLocal = get_session_local()
    return SessionLocal()


def add_entry(
    url: str,
    method: str = "GET",
    headers: dict | None = None,
    query_params: dict | None = None,
    tags: list[str] | None = None,
    notes: str | None = None,
    request_body: str | None = None,
    response_status: int | None = None,
    response_headers: dict | None = None,
    response_body: str | None = None,
    response_time_ms: float | None = None,
    probe_result: str | None = None,
    working_methods: list[str] | None = None,
    severity: str | None = None,
    force: bool = False,
) -> Entry | None:
    session = get_session()
    try:
        existing = session.query(Entry).filter(Entry.url == url).first()
        if existing:
            if not force:
                return None
            existing.method = method
            existing.headers = headers
            existing.query_params = query_params
            existing.tags = tags
            existing.notes = notes or ""
            existing.request_body = request_body
            existing.response_status = response_status
            existing.response_headers = response_headers
            existing.response_body = response_body
            existing.response_time_ms = response_time_ms
            existing.probe_result = probe_result
            existing.working_methods = working_methods
            existing.severity = severity
            existing.updated_at = datetime.now(timezone.utc)
            existing.synced_at = None
            session.commit()
            session.refresh(existing)
            return existing

        entry = Entry(
            url=url,
            method=method,
            headers=headers,
            query_params=query_params,
            tags=tags,
            notes=notes or "",
            request_body=request_body,
            response_status=response_status,
            response_headers=response_headers,
            response_body=response_body,
            response_time_ms=response_time_ms,
            probe_result=probe_result,
            working_methods=working_methods,
            severity=severity,
        )
        session.add(entry)
        session.commit()
        session.refresh(entry)
        return entry
    finally:
        session.close()


def list_entries(
    tag: str | None = None,
    search: str | None = None,
    probe: str | None = None,
    status: int | None = None,
    method: str | None = None,
) -> list[Entry]:
    session = get_session()
    try:
        query = session.query(Entry)
        if tag:
            query = query.filter(Entry.tags.contains(tag))
        if search:
            search_lower = f"%{search.lower()}%"
            query = query.filter(
                (Entry.url.ilike(search_lower)) | (Entry.notes.ilike(search_lower))
            )
        if probe:
            query = query.filter(Entry.probe_result == probe.upper())
        if status:
            query = query.filter(Entry.response_status == status)
        if method:
            query = query.filter(Entry.working_methods.contains(method.upper()))
        return query.order_by(Entry.created_at.desc()).all()
    finally:
        session.close()


def get_entry(entry_id: str) -> Entry | None:
    session = get_session()
    try:
        return session.query(Entry).filter(Entry.id == entry_id).first()
    finally:
        session.close()


def delete_entry(entry_id: str) -> bool:
    session = get_session()
    try:
        entry = session.query(Entry).filter(Entry.id == entry_id).first()
        if entry:
            session.delete(entry)
            session.commit()
            return True
        return False
    finally:
        session.close()


def get_entry_by_url(url: str) -> Entry | None:
    session = get_session()
    try:
        return session.query(Entry).filter(Entry.url == url).first()
    finally:
        session.close()


def get_entries_by_url(url: str) -> list[Entry]:
    """Get all entries matching URL (returns list for duplicates)."""
    session = get_session()
    try:
        return session.query(Entry).filter(Entry.url == url).all()
    finally:
        session.close()


def wipe_database() -> bool:
    """Delete the entire database file."""
    from .config import config
    db_path = Path(config.database_path)
    if db_path.exists():
        db_path.unlink()
        return True
    return False


def list_entries_since(since: datetime) -> list[Entry]:
    """Get entries modified since a specific timestamp."""
    session = get_session()
    try:
        return (
            session.query(Entry)
            .filter(Entry.updated_at > since)
            .order_by(Entry.updated_at.desc())
            .all()
        )
    finally:
        session.close()


def get_last_sync() -> datetime | None:
    """Get the last sync timestamp from config."""
    from .config import config
    last_sync_str = config.get("last_sync", "sync")
    if last_sync_str:
        dt = datetime.fromisoformat(last_sync_str)
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    return None


def set_last_sync(since: datetime) -> None:
    """Set the last sync timestamp in config."""
    from .config import config
    if "sync" not in config._config:
        config._config["sync"] = {}
    config._config["sync"]["last_sync"] = since.isoformat()
    config._save()