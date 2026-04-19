from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class EntryBase(BaseModel):
    url: str = Field(..., max_length=2048)
    method: str = Field(default="GET", max_length=10)
    headers: dict[str, Any] | None = None
    query_params: dict[str, Any] | None = None
    tags: list[str] | None = None
    notes: str | None = ""
    request_body: str | None = None
    response_status: int | None = None
    response_headers: dict[str, Any] | None = None
    response_body: str | None = None
    response_time_ms: float | None = None


class EntryCreate(EntryBase):
    id: str | None = None


class EntryUpdate(BaseModel):
    url: str | None = Field(None, max_length=2048)
    method: str | None = Field(None, max_length=10)
    headers: dict[str, Any] | None = None
    query_params: dict[str, Any] | None = None
    tags: list[str] | None = None
    notes: str | None = None
    request_body: str | None = None
    response_status: int | None = None
    response_headers: dict[str, Any] | None = None
    response_body: str | None = None
    response_time_ms: float | None = None


class EntryResponse(EntryBase):
    id: str
    created_at: datetime
    updated_at: datetime
    synced_at: datetime | None = None

    class Config:
        from_attributes = True


class EntryBulkCreate(BaseModel):
    entries: list[EntryCreate]


class SyncRequest(BaseModel):
    entries: list[EntryCreate]
    last_sync: datetime | None = None


class SyncResponse(BaseModel):
    entries: list[EntryResponse]
    added: int = 0
    updated: int = 0
    conflicts: int = 0
