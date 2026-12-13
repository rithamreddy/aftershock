"""Any San Francisco address, on demand.

1. ``lookup(text)``: the city's address table (EAS, DataSF ``3mea-di5p``) turns a typed
   address into parcel numbers (block/lot) and a map point.
2. ``get_building(building_id)``: a prepared building file if there is one; otherwise
   the data pipeline (``pipeline/aftershock_pipeline``, unchanged) builds the file live
   from public records, checks it against the building schema and keeps it in
   ``ONDEMAND_DIR`` so the next request is instant.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
from typing import Dict, List, Optional

from .assessment import ONDEMAND_DIR, building_file

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EAS_PARCELS = "3mea-di5p"  # Addresses with parcels (Enterprise Addressing System)

STREET_TYPES = {
    "ST": "ST", "STREET": "ST", "AVE": "AVE", "AV": "AVE", "AVENUE": "AVE", "BLVD": "BLVD", "BOULEVARD": "BLVD",
    "DR": "DR", "DRIVE": "DR", "WAY": "WAY", "WY": "WAY", "TER": "TER", "TERRACE": "TER", "PL": "PL", "PLACE": "PL",
    "CT": "CT", "COURT": "CT", "LN": "LN", "LANE": "LN", "RD": "RD", "ROAD": "RD", "HWY": "HWY", "ALY": "ALY",
    "ALLEY": "ALY", "CIR": "CIR", "CIRCLE": "CIR", "PLZ": "PLZ", "PLAZA": "PLZ",
}
_ADDR = re.compile(r"^\s*(\d+)[A-Z]?(?:-\d+)?\s+(.+?)\s*$")
_PARCEL = re.compile(r"^(\d{4}[A-Z]?)(\d{3}[A-Z]?)$")
_ID = re.compile(r"^sf-(\d{4}[a-z]?)-(\d{3}[a-z]?)$")


def parse_address(text: str) -> Optional[Dict[str, str]]:
    """``'4950 California Street, San Francisco, CA'`` -> number 4950, street CALIFORNIA, type ST."""
    first = re.sub(r"[.#]", " ", (text or "").split(",")[0]).upper()
    first = re.sub(r"\b(SAN FRANCISCO|SF|CA)\b.*$", "", first)
    m = _ADDR.match(first)
    if not m:
        return None
    number, rest = m.groups()
    words = rest.split()
    st_type = STREET_TYPES.get(words[-1]) if len(words) > 1 else None
    if st_type:
        words = words[:-1]
    street = re.sub(r"^(\d)(ST|ND|RD|TH)$", r"0\1\2", " ".join(words))  # city tables write 8th as 08TH
    return {"number": number, "street": street, "type": st_type or ""}


def _title(addr: str) -> str:
    """'1205 10TH AVE' -> '1205 10th Ave' (str.title would give '10Th')."""
    return re.sub(r"(\d)(St|Nd|Rd|Th)\b", lambda m: m.group(1) + m.group(2).lower(), addr.title())


def parcel_to_id(parcel: str) -> Optional[str]:
    m = _PARCEL.match((parcel or "").strip().upper())
    return f"sf-{m.group(1).lower()}-{m.group(2).lower()}" if m else None


def _pipeline():
    """The pipeline package lives in pipeline/ and is imported only when a live build is needed."""
    path = os.path.join(REPO_ROOT, "pipeline")
    if path not in sys.path:
        sys.path.insert(0, path)
    from aftershock_pipeline import build, CUBICASA_DIR  # noqa: E402
    from aftershock_pipeline.ids import BlockLot  # noqa: E402
    from aftershock_pipeline.sources import socrata  # noqa: E402
    return build, CUBICASA_DIR, BlockLot, socrata


def lookup(text: str) -> List[Dict]:
    """Parcels at a typed San Francisco address, one entry per parcel."""
    a = parse_address(text)
    if not a:
        return []
    _, _, _, socrata = _pipeline()
    q = socrata.quote
    where = f"address_number={q(a['number'])} AND street_name={q(a['street'])}"
    if a["type"]:
        where += f" AND street_type={q(a['type'])}"
    rows, _ = socrata.query(EAS_PARCELS, where=where, limit=50)
    out, seen = [], set()
    for r in rows:
        bid = parcel_to_id(r.get("parcel_number", ""))
        if not bid or bid in seen:
            continue
        seen.add(bid)
        path = building_file(bid)
        out.append({
            "building_id": bid,
            "address": f"{_title(r.get('address', ''))}, San Francisco, CA {r.get('zip_code', '')}".strip(),
            "block_lot": "/".join(_ID.match(bid).groups()).upper(),
            "lat": float(r["latitude"]) if r.get("latitude") else None,
            "lon": float(r["longitude"]) if r.get("longitude") else None,
            "prepared": bool(path) and not path.startswith(ONDEMAND_DIR),
            "ready": bool(path),
        })
    return out


_locks: Dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()
_pool = None


class NotFound(Exception):
    """No public record to build from."""


def get_building(building_id: str) -> Dict:
    """The building file for ``building_id``, built from public records on first request."""
    m = _ID.match(building_id)
    if not m:
        raise NotFound("not a San Francisco block/lot id")
    path = building_file(building_id)
    if path:
        with open(path) as fh:
            return json.load(fh)
    with _locks_guard:
        lock = _locks.setdefault(building_id, threading.Lock())
    with lock:  # one live build per parcel; later callers wait for it and read the file
        path = building_file(building_id)
        if path:
            with open(path) as fh:
                return json.load(fh)
        build, cubicasa, BlockLot, _ = _pipeline()
        global _pool
        if _pool is None:
            _pool = build.load_plan_pool(cubicasa)
        try:
            b, _warnings = build.build_one(BlockLot.parse(*m.groups()), "extra",
                                           "Built on request from public records; not hand-checked.", _pool)
        except SystemExit as exc:  # the pipeline exits when the assessor roll has no row for the parcel
            raise NotFound(str(exc)) from None
        errors = list(build.validator().iter_errors(b))
        if errors:
            raise RuntimeError(f"building file failed the schema: {errors[0].message[:200]}")
        os.makedirs(ONDEMAND_DIR, exist_ok=True)
        tmp = os.path.join(ONDEMAND_DIR, f".{building_id}.json.tmp")
        with open(tmp, "w") as fh:
            json.dump(b, fh, indent=1, ensure_ascii=False)
        os.replace(tmp, os.path.join(ONDEMAND_DIR, f"{building_id}.json"))
        return b
