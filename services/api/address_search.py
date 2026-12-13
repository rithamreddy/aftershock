"""AFTERSHOCK address search — DataSF Socrata-backed address resolution.

Queries public San Francisco datasets to resolve a street address to block/lot
and soft-story program status. All results carry provenance and source URLs;
nothing is silently inferred. Results are cached on-disk so repeated searches
do not hit the network.

Datasets used:
  - wv5m-vpq2: Assessor roll (address → block/lot/stories/year built)
  - beah-shgi: Soft-story program status (block/lot → tier/status)
  - ynuv-fyni: LiDAR footprints (mblr → geometry/height)
  - i98e-djp9 / tyz3-vt28: Building permits (block/lot → permit history)

Never scrapes listing sites. Never presents a matched stand-in as a real plan.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any, Dict, List, Optional

import httpx

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SOCRATA_BASE = "https://data.sf.gov/resource"
REQUEST_TIMEOUT = 4.0  # seconds
CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "address_cache")
CACHE_TTL_SECONDS = 24 * 60 * 60  # 24 hours

# Dataset IDs
DS_ASSESSOR = "wv5m-vpq2"
DS_SOFT_STORY = "beah-shgi"
DS_FOOTPRINTS = "ynuv-fyni"
DS_PERMITS_CURRENT = "i98e-djp9"
DS_PERMITS_ALT = "tyz3-vt28"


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


# ---------------------------------------------------------------------------
# Socrata client
# ---------------------------------------------------------------------------

class SocrataClient:
    """Thin client for data.sf.gov Socrata API with timeout and error handling."""

    def __init__(self, timeout: float = REQUEST_TIMEOUT):
        self.timeout = timeout
        self._client: Optional[httpx.Client] = None

    def _client_instance(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=self.timeout)
        return self._client

    def get(
        self, dataset_id: str, where: Optional[str] = None, limit: int = 10,
        select: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {"$limit": limit}
        if where:
            params["$where"] = where
        if select:
            params["$select"] = select
        try:
            resp = self._client_instance().get(
                f"{SOCRATA_BASE}/{dataset_id}.json", params=params,
            )
            if resp.status_code != 200:
                return []
            return resp.json()
        except (httpx.TimeoutException, httpx.RequestError, ValueError):
            return []

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None


_client: Optional[SocrataClient] = None


def _get_client() -> SocrataClient:
    global _client
    if _client is None:
        _client = SocrataClient()
    return _client


# ---------------------------------------------------------------------------
# Block/lot normalization
# ---------------------------------------------------------------------------

def normalize_block_lot(block: Any, lot: Any) -> tuple[str, str]:
    """Normalize block/lot to zero-padded strings matching DataSF conventions."""
    b = str(block).strip().zfill(4) if block not in (None, "") else ""
    l = str(lot).strip().zfill(3) if lot not in (None, "") else ""
    return b, l


def parcel_from_block_lot(block: str, lot: str) -> str:
    return f"{block}{lot}" if block and lot else ""


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

def search_address(q: str) -> Dict[str, Any]:
    """Search San Francisco addresses by query string.

    Returns a dict with:
      - query: the original search string
      - results: list of address matches, each with address, block, lot,
        parcel_number, year_built, stories, neighborhood, source info
      - source_urls: DataSF dataset URLs used
      - cached: whether the result came from cache
    """
    cached = _cache_get(q)
    if cached is not None:
        return {k: v for k, v in cached.items() if k != "_cached_at"}

    client = _get_client()
    results: List[Dict[str, Any]] = []

    # (1) Local prepared index first — instant, offline
    local = _search_local_index(q)
    if local:
        results.extend(local)

    # (2) DataSF assessor roll — address → block/lot
    # Use $q full-text search ($where ILIKE with % wildcards is rejected by Socrata)
    # Strip common street suffixes — Socrata $q matches better without them.
    q_for_search = q.upper()
    for suffix in (" ST", " STREET", " AVE", " AVENUE", " DR", " DRIVE", " BLVD", " WAY", " CT", " COURT", " PL", " PLACE", " SQ", " SQUARE"):
        if q_for_search.endswith(suffix):
            q_for_search = q_for_search[: -len(suffix)].strip()
            break
    try:
        resp = client._client_instance().get(
            f"{SOCRATA_BASE}/{DS_ASSESSOR}.json",
            params={"$q": q_for_search, "$limit": 10},
        )
        if resp.status_code == 200:
            assessor_rows = resp.json()
        else:
            assessor_rows = []
    except (httpx.TimeoutException, httpx.RequestError, ValueError):
        assessor_rows = []
    for row in assessor_rows:
        block, lot = normalize_block_lot(row.get("block"), row.get("lot"))
        parcel = parcel_from_block_lot(block, lot)
        results.append({
            "address": row.get("property_location", "").strip().title(),
            "block": block,
            "lot": lot,
            "parcel_number": row.get("parcel_number") or parcel,
            "year_built": row.get("year_property_built"),
            "stories": row.get("number_of_stories"),
            "units": row.get("number_of_units"),
            "neighborhood": row.get("assessor_neighborhood"),
            "source": "assessor_roll",
            "source_title": "San Francisco Assessor Roll",
            "source_url": "https://data.sf.gov/resource/wv5m-vpq2.json",
            "match_type": "assessor",
        })

    # Deduplicate by parcel_number
    seen: set[str] = set()
    deduped: List[Dict[str, Any]] = []
    for r in results:
        key = r.get("parcel_number") or r.get("address", "")
        if key in seen:
            continue
        seen.add(key)
        deduped.append(r)

    # Enrich each result with soft-story and permit info
    enriched: List[Dict[str, Any]] = []
    for r in deduped[:10]:
        block, lot = r.get("block", ""), r.get("lot", "")
        ss = _soft_story_for(block, lot, client)
        permits = _permits_for(block, lot, client)
        r["soft_story"] = ss
        r["permits"] = permits
        enriched.append(r)

    output = {
        "query": q,
        "results": enriched,
        "source_urls": [
            "https://data.sf.gov/resource/wv5m-vpq2.json",
            "https://data.sf.gov/resource/beah-shgi.json",
            "https://data.sf.gov/resource/i98e-djp9.json",
        ],
        "cached": False,
    }
    _cache_set(q, output)
    return output


def _search_local_index(q: str) -> List[Dict[str, Any]]:
    """Search the local prepared buildings index (offline, instant)."""
    index_path = os.path.join(
        os.path.dirname(__file__), "..", "..", "apps", "web", "data", "buildings", "index.json"
    )
    if not os.path.exists(index_path):
        return []
    try:
        with open(index_path, "r") as f:
            index = json.load(f)
    except (json.JSONDecodeError, OSError):
        return []
    q_lower = q.lower()
    matches: List[Dict[str, Any]] = []
    # index.json may be a list of buildings or a dict with a "buildings" key
    buildings = index.get("buildings", []) if isinstance(index, dict) else index
    for b in buildings:
        addr = b.get("address", "").lower()
        if q_lower in addr:
            matches.append({
                "address": b.get("address", ""),
                "block": b.get("block", "") or "",
                "lot": b.get("lot", "") or "",
                "parcel_number": b.get("parcel_number", "") or "",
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
    return matches


def _soft_story_for(block: str, lot: str, client: SocrataClient) -> Optional[Dict[str, Any]]:
    if not block or not lot:
        return None
    rows = client.get(
        DS_SOFT_STORY,
        where=f"block = '{block}' AND lot = '{lot}'",
        limit=1,
        select="parcel_number,property_address,address,tier,status,data_as_of",
    )
    if not rows:
        return None
    row = rows[0]
    return {
        "status": row.get("status"),
        "tier": row.get("tier"),
        "address": row.get("address") or row.get("property_address"),
        "source_title": "San Francisco Soft-Story Properties",
        "source_url": "https://data.sf.gov/resource/beah-shgi.json",
        "data_as_of": row.get("data_as_of"),
    }


def _permits_for(block: str, lot: str, client: SocrataClient) -> List[Dict[str, Any]]:
    if not block or not lot:
        return []
    rows = client.get(
        DS_PERMITS_CURRENT,
        where=f"block = '{block}' AND lot = '{lot}'",
        limit=5,
        select="permit_number,description,status,permit_creation_date,completed_date",
    )
    out: List[Dict[str, Any]] = []
    for row in rows:
        out.append({
            "permit_number": row.get("permit_number"),
            "description": row.get("description"),
            "status": row.get("status"),
            "created": row.get("permit_creation_date"),
            "completed": row.get("completed_date"),
            "source_title": "San Francisco Building Permits (DBI)",
            "source_url": "https://data.sf.gov/resource/i98e-djp9.json",
        })
    return out


def search_address_clear_cache() -> int:
    """Clear the on-disk address cache. Returns number of files removed."""
    if not os.path.exists(CACHE_DIR):
        return 0
    removed = 0
    for name in os.listdir(CACHE_DIR):
        if name.endswith(".json"):
            os.remove(os.path.join(CACHE_DIR, name))
            removed += 1
    return removed
