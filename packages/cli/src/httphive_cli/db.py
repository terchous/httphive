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
) -> Entry:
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
    )
    session = get_session()
    try:
        session.add(entry)
        session.commit()
        session.refresh(entry)
        return entry
    finally:
        session.close()


def list_entries(tag: str | None = None, search: str | None = None) -> list[Entry]:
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