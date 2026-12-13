"""Cached HTTP access.

Every raw response is stored under ``pipeline/.cache/`` together with the date
it was first retrieved, so reruns are offline, byte-identical, and keep the
original ``retrieved_at`` date instead of silently moving it forward.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from datetime import date
from typing import Any
from urllib.parse import urlencode

import httpx

from . import CACHE_DIR

USER_AGENT = "aftershock-pipeline/0.2 (public-records research prototype)"
_client: httpx.Client | None = None


def _http() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(timeout=120, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    return _client


@dataclass(frozen=True)
class Fetched:
    url: str
    retrieved_at: str  # ISO date of the first successful retrieval
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body)


def full_url(url: str, params: dict[str, Any] | None = None) -> str:
    if not params:
        return url
    return f"{url}?{urlencode(params)}"


def fetch(url: str, params: dict[str, Any] | None = None, *, refresh: bool = False, retries: int = 4) -> Fetched:
    """GET ``url`` with ``params``, served from the cache when present."""
    target = full_url(url, params)
    key = hashlib.sha1(target.encode()).hexdigest()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    body_path = CACHE_DIR / f"{key}.body"
    meta_path = CACHE_DIR / f"{key}.json"
    if not refresh and body_path.exists() and meta_path.exists():
        meta = json.loads(meta_path.read_text())
        return Fetched(url=target, retrieved_at=meta["retrieved_at"], body=body_path.read_bytes())

    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            response = _http().get(target)
            if response.status_code in (429, 500, 502, 503, 504):
                raise httpx.HTTPStatusError(f"HTTP {response.status_code}", request=response.request, response=response)
            response.raise_for_status()
            body_path.write_bytes(response.content)
            meta_path.write_text(json.dumps({"url": target, "retrieved_at": date.today().isoformat()}))
            return Fetched(url=target, retrieved_at=date.today().isoformat(), body=response.content)
        except (httpx.HTTPError, httpx.TransportError) as error:  # pragma: no cover - network path
            last_error = error
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET failed after {retries} tries: {target}") from last_error
