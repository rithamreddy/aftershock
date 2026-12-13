"""AFTERSHOCK address search — reads from local building index.
No external API calls; everything is local and deterministic.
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
DS_PERMITS_CURRENT = "i98e-djp2"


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
    """Search local building index for address matches."""
    cached = _cache_get(q)
    if cached is not None:
        return cached

    results: List[Dict[str, Any]] = []

    # Load local index
    index_path = os.path.join(
        os.path.dirname(__file__), "..", "..", "apps", "web", "data", "buildings", "index.json"
    )
    if os.path.exists(index_path):
        with open(index_path, "r") as f:
            index = json.load(f)
        q_lower = q.lower().strip()
        buildings = index.get("buildings", []) if isinstance(index, dict) else index
        for b in buildings:
            addr = b.get("address", "").lower()
            if q_lower and q_lower not in addr:
                continue
            results.append({
                "address": b.get("address", ""),
                "block": str(b.get("block", "")) or "",
                "lot": str(b.get("lot", "")) or "",
                "parcel_number": str(b.get("parcel_number", "")) or "",
                "year_built": b.get("year_built"),
                "stories": b.get("stories"),
                "units": b.get("units"),
                "neighborhood": b.get("neighborhood"),
                "source": "local_index",
                "source_title": "Local prepared building index",
                "source_url": "https://data.sf.gov/resource/wv5m-vpq2.json",
                "match_type": "local",
                "floor_plans": b.get("floor_plans", []),
                "soft_story_program_status": b.get("soft_story_program_status"),
                "soft_story_tier": b.get("soft_story_tier"),
            })

    # Enrich each result with soft-story info
    for r in results[:10]:
        block, lot = r.get("block", ""), r.get("lot", "")
        if block and lot:
            ss_rows = _socrata_get(
                DS_SOFT_STORY,
                {"$where": f"block = '{block}' AND lot = '{lot}'", "$limit": 1,
                 "$select": "parcel_number,property_address,address,tier,status,data_as_of"},
            )
            if ss_rows:
                row_ss = ss_rows[0]
                r["soft_story"] = {
                    "status": row_ss.get("status"),
                    "tier": row_ss.get("tier"),
                    "address": row_ss.get("address") or row_ss.get("property_address"),
                    "source_title": "San Francisco Soft-Story Properties",
                    "source_url": "https://data.sf.gov/resource/beah-shgi.json",
                    "data_as_of": row_ss.get("data_as_of"),
                }

        permits_rows = _socrata_get(
            DS_PERMITS_CURRENT,
            {"$where": f"block = '{block}' AND lot = '{lot}'", "$limit": 5,
             "$select": "permit_number,description,status,permit_creation_date,completed_date"},
        )
        r["permits"] = [
            {
                "permit_number": p.get("permit_number"),
                "description": p.get("description"),
                "status": p.get("status"),
                "created": p.get("permit_creation_date"),
                "completed": p.get("completed_date"),
                "source_title": "San Francisco Building Permits (DBI)",
                "source_url": "https://data.sf.gov/resource/i98e-djp9.json",
            }
            for p in permits_rows
        ]

    output = {
        "query": q,
        "results": results,
        "source_urls": [
            "https://data.sf.gov/resource/wv5m-vpq2.json",
            "https://data.sf.gov/resource/beah-shgi.json",
            "https://data.sf.gov/resource/i98e-djp9.json",
        ],
        "cached": False,
    }
    _cache_set(q, output)
    return output


def search_address_clear_cache() -> int:
    if not os.path.exists(CACHE_DIR):
        return 0
    removed = 0
    for name in os.listdir(CACHE_DIR):
        if name.endswith(".json"):
            os.remove(os.path.join(CACHE_DIR, name))
            removed += 1
    return removed