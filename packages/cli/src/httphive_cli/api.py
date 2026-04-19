from datetime import datetime
from typing import Any

import httpx

from .config import config
from .models import Entry


class ApiClient:
    def __init__(self):
        self.base_url = config.server_url
        self.api_key = config.api_key
        self._client: httpx.Client | None = None

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                base_url=self.base_url,
                headers={"x-api-key": self.api_key},
                timeout=30.0,
            )
        return self._client

    def close(self):
        if self._client:
            self._client.close()
            self._client = None

    def get_entries(self, since: datetime | None = None) -> list[dict[str, Any]]:
        params = {}
        if since:
            params["since"] = since.isoformat()
        resp = self.client.get("/entries", params=params)
        resp.raise_for_status()
        return resp.json()

    def push_entries(self, entries: list[Entry]) -> dict[str, Any]:
        data = [
            {
                "id": e.id,
                "url": e.url,
                "method": e.method,
                "headers": e.headers,
                "query_params": e.query_params,
                "tags": e.tags,
                "notes": e.notes,
                "request_body": e.request_body,
                "response_status": e.response_status,
                "response_headers": e.response_headers,
                "response_body": e.response_body,
                "response_time_ms": e.response_time_ms,
            }
            for e in entries
        ]
        resp = self.client.post("/entries/bulk", json=data)
        resp.raise_for_status()
        return resp.json()

    def sync_entries(
        self,
        entries: list[Entry],
        last_sync: datetime | None = None,
    ) -> dict[str, Any]:
        data = {
            "entries": [
                {
                    "id": e.id,
                    "url": e.url,
                    "method": e.method,
                    "headers": e.headers,
                    "query_params": e.query_params,
                    "tags": e.tags,
                    "notes": e.notes,
                    "request_body": e.request_body,
                    "response_status": e.response_status,
                    "response_headers": e.response_headers,
                    "response_body": e.response_body,
                    "response_time_ms": e.response_time_ms,
                }
                for e in entries
            ],
            "last_sync": last_sync.isoformat() if last_sync else None,
        }
        resp = self.client.post("/entries/sync", json=data)
        resp.raise_for_status()
        return resp.json()


api_client = ApiClient()