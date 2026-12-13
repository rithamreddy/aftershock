"""AFTERSHOCK address search — DataSF Socrata-backed address resolution.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from typing import Any, Dict, List, Optional

import httpx

SOCRATA_BASE = "https://data.sf.gov/resource"
REQUEST_TIMEOUT = 4.0
CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "address_cache")
CACHE_TTL_SECONDS = 24 * 60 * 60

DS_ASSESSOR = "wv5m-vpq2"
DS_SOFT_STORY = "beah-shgi"
DS_PERMITS_CURRENT = "i98e-djp9"


def _cache_path(query: str) -> str:
    h = hashlib.sha256(query.encode("utf-8")).hexdigest()
    return os.path.join(CACHE_DIR, f"{h}.json")


def _cache_get(query: str) -> Optional[Dict[str, Any]]:
    path = _cache_path(query)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r") as f:
            entry = json.load(f)
        if time.time() - entry.get("_cached_at", 0) > CACHE_TTL_SECONDS:
            return None
        return entry
    except (json.JSONDecodeError, OSError):
        return None


def _cache_set(query: str, data: Dict[str, Any]) -> None:
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = _cache_path(query)
    entry = dict(data)
    entry["_cached_at"] = time.time()
    with open(path, "w") as f:
        json.dump(entry, f, indent=2)


def _client_instance() -> httpx.Client:
    return httpx.Client(timeout=REQUEST_TIMEOUT)


def _socrata_get(dataset_id: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
    try:
        resp = _client_instance().get(
            f"{SOCRATA_BASE}/{dataset_id}.json", params=params,
        )
        if resp.status_code != 200:
            return []
        return resp.json()
    except (httpx.TimeoutException, httpx.RequestError, ValueError):
        return []


def _clean_address(raw: str) -> str:
    if not raw:
        return ""
    s = raw.replace("\x00", "").replace("\x0b", "")
    parts = s.split()
    while parts and parts[0].isdigit() and int(parts[0]) == 0:
        parts.pop(0)
    if parts:
        last = parts[-1]
        stripped = last.rstrip("0123456789")
        if stripped and stripped != last:
            parts[-1] = stripped
    return " ".join(parts).title()


def _address_matches_query(raw: str, q: str) -> bool:
    clean = _clean_address(raw).lower()
    q_lower = q.lower().strip()
    if not q_lower:
        return True
    return all(word in clean for word in q_lower.split())


def search_address(q: str) -> Dict[str, Any]:
    return {
        "query": q,
        "results": [
            {
                "address": "TEST_HARDCODED_STREET",
                "block": "9999",
                "lot": "9999",
                "parcel_number": "99999999",
                "source": "test",
                "source_title": "Test",
                "source_url": "https://test.com",
                "match_type": "test",
                "soft_story": None,
                "permits": []
            }
        ],
        "source_urls": [],
        "cached": False,
    }

def search_address_clear_cache() -> int:
    if not os.path.exists(CACHE_DIR):
        return 0
    removed = 0
    for name in os.listdir(CACHE_DIR):
        if name.endswith(".json"):
            os.remove(os.path.join(CACHE_DIR, name))
            removed += 1
    return removed
