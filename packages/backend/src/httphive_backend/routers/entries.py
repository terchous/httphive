from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import get_api_key
from ..database import Base, Entry, get_session
from ..models.schemas import (
    EntryCreate,
    EntryResponse,
    EntryUpdate,
    SyncRequest,
    SyncResponse,
)

router = APIRouter(prefix="/entries", tags=["entries"])


def get_db():
    db = get_session()
    try:
        yield db
    finally:
        db.close()


@router.get("", response_model=list[EntryResponse])
def get_entries(
    since: datetime | None = None,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_api_key),
):
    """Fetch all entries, optionally filtered by modified since timestamp."""
    query = db.query(Entry)
    if since:
        query = query.filter(Entry.updated_at > since)
    return query.order_by(Entry.updated_at.desc()).all()


@router.post("/bulk", response_model=SyncResponse)
def bulk_create_entries(
    entries: list[EntryCreate],
    db: Session = Depends(get_db),
    api_key: str = Depends(get_api_key),
):
    """Push multiple entries to the server. Updates existing by URL (last-write-wins)."""
    added = 0
    updated = 0

    for entry_data in entries:
        existing = db.query(Entry).filter(Entry.url == entry_data.url).first()

        if existing:
            existing.updated_at = datetime.now(timezone.utc)
            if entry_data.method is not None:
                existing.method = entry_data.method
            if entry_data.headers is not None:
                existing.headers = entry_data.headers
            if entry_data.query_params is not None:
                existing.query_params = entry_data.query_params
            if entry_data.tags is not None:
                existing.tags = entry_data.tags
            if entry_data.notes is not None:
                existing.notes = entry_data.notes
            if entry_data.request_body is not None:
                existing.request_body = entry_data.request_body
            if entry_data.response_status is not None:
                existing.response_status = entry_data.response_status
            if entry_data.response_headers is not None:
                existing.response_headers = entry_data.response_headers
            if entry_data.response_body is not None:
                existing.response_body = entry_data.response_body
            if entry_data.response_time_ms is not None:
                existing.response_time_ms = entry_data.response_time_ms
            db.commit()
            updated += 1
        else:
            new_entry = Entry(
                id=entry_data.id,
                url=entry_data.url,
                method=entry_data.method,
                headers=entry_data.headers,
                query_params=entry_data.query_params,
                tags=entry_data.tags,
                notes=entry_data.notes or "",
                request_body=entry_data.request_body,
                response_status=entry_data.response_status,
                response_headers=entry_data.response_headers,
                response_body=entry_data.response_body,
                response_time_ms=entry_data.response_time_ms,
            )
            db.add(new_entry)
            db.commit()
            db.refresh(new_entry)
            added += 1

    return SyncResponse(
        entries=[],
        added=added,
        updated=updated,
        conflicts=0,
    )


@router.post("/sync", response_model=SyncResponse)
def sync_entries(
    request: SyncRequest,
    db: Session = Depends(get_db),
    api_key: str = Depends(get_api_key),
):
    """Bidirectional sync with last-write-wins conflict resolution."""
    added = 0
    updated = 0
    conflicts = 0

    for entry_data in request.entries:
        existing = db.query(Entry).filter(Entry.url == entry_data.url).first()

        if existing:
            local_updated = entry_data.updated_at or datetime.min
            remote_updated = existing.updated_at or datetime.min

            if local_updated > remote_updated:
                existing.method = entry_data.method
                existing.headers = entry_data.headers
                existing.query_params = entry_data.query_params
                existing.tags = entry_data.tags
                existing.notes = entry_data.notes or ""
                existing.request_body = entry_data.request_body
                existing.response_status = entry_data.response_status
                existing.response_headers = entry_data.response_headers
                existing.response_body = entry_data.response_body
                existing.response_time_ms = entry_data.response_time_ms
                existing.updated_at = datetime.now(timezone.utc)
                existing.synced_at = datetime.now(timezone.utc)
                db.commit()
                updated += 1
            else:
                conflicts += 1
        else:
            new_entry = Entry(
                id=entry_data.id,
                url=entry_data.url,
                method=entry_data.method,
                headers=entry_data.headers,
                query_params=entry_data.query_params,
                tags=entry_data.tags,
                notes=entry_data.notes or "",
                request_body=entry_data.request_body,
                response_status=entry_data.response_status,
                response_headers=entry_data.response_headers,
                response_body=entry_data.response_body,
                response_time_ms=entry_data.response_time_ms,
                synced_at=datetime.now(timezone.utc),
            )
            db.add(new_entry)
            db.commit()
            db.refresh(new_entry)
            added += 1

    all_entries = db.query(Entry).all()

    return SyncResponse(
        entries=all_entries,
        added=added,
        updated=updated,
        conflicts=conflicts,
    )
