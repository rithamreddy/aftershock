"""City record sources joined on block/lot: assessor roll, soft-story list, permits, footprints, streets.

Every function returns plain dicts plus the request URL and retrieval date so the
builder can cite the exact record a value came from.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from ..ids import BlockLot
from . import socrata
from .socrata import quote

ASSESSOR = "wv5m-vpq2"
SOFT_STORY = "beah-shgi"
PERMITS_DBI = "i98e-djp9"
PERMITS_SF = "tyz3-vt28"
FOOTPRINTS = "ynuv-fyni"
STREETS = "3psu-pn9h"


@dataclass
class Record:
    """One looked-up record (or the evidence that there is none)."""

    source_id: str
    url: str
    retrieved_at: str
    rows: list[dict[str, Any]] = field(default_factory=list)

    @property
    def row(self) -> dict[str, Any] | None:
        return self.rows[0] if self.rows else None


# ---------------------------------------------------------------- assessor roll

_latest_roll_year: int | None = None


def latest_roll_year() -> int:
    """Latest closed roll year present in the DataSF assessor table (spec 4.2: latest roll only)."""
    global _latest_roll_year
    if _latest_roll_year is None:
        rows, _ = socrata.query(ASSESSOR, select="max(closed_roll_year) as y")
        _latest_roll_year = int(rows[0]["y"])
    return _latest_roll_year


def assessor(bl: BlockLot) -> Record:
    year = latest_roll_year()
    rows, fetched = socrata.query(
        ASSESSOR,
        where=f"block={quote(bl.block)} AND lot={quote(bl.lot)} AND closed_roll_year={quote(str(year))}",
    )
    return Record("assessor_roll", fetched.url, fetched.retrieved_at, rows)


_LOCATION = re.compile(r"^(\d{4})\s(\d{4})\s(.+?)\s*([A-Z]{2})?(\d{4}[A-Z]?)?\s*$")


def parse_property_location(text: str) -> str | None:
    """``'0000 1380 GREENWICH           ST0207'`` -> ``'1380 GREENWICH ST'``.

    The roll stores from-number, to-number, street name, two-letter street type and
    a unit number in fixed columns. A from/to pair becomes a range ``'120-124'``.
    """
    match = _LOCATION.match(text or "")
    if not match:
        return None
    lo, hi, street, st_type, _unit = match.groups()
    lo_n, hi_n = int(lo), int(hi)
    if hi_n == 0 and lo_n == 0:
        return None
    number = str(hi_n or lo_n) if (lo_n == 0 or lo_n == hi_n or hi_n == 0) else f"{lo_n}-{hi_n}"
    street = re.sub(r"\s+", " ", street).strip()
    return f"{number} {street} {st_type}".strip() if st_type else f"{number} {street}"


# ---------------------------------------------------------------- soft-story list

def _block_lot_where(bl: BlockLot) -> str:
    """The soft-story table mixes padded and unpadded block/lot values."""
    blocks = {bl.block, bl.block.lstrip("0") or "0"}
    lots = {bl.lot, bl.lot.lstrip("0") or "0"}
    b = " OR ".join(f"block={quote(v)}" for v in sorted(blocks))
    lt = " OR ".join(f"lot={quote(v)}" for v in sorted(lots))
    return f"({b}) AND ({lt})"


def soft_story(bl: BlockLot) -> Record:
    rows, fetched = socrata.query(SOFT_STORY, where=_block_lot_where(bl))
    return Record("soft_story", fetched.url, fetched.retrieved_at, rows)


def soft_story_all() -> Record:
    rows, fetched = socrata.query(SOFT_STORY, limit=20000)
    return Record("soft_story", fetched.url, fetched.retrieved_at, rows)


# ---------------------------------------------------------------- permits

SEISMIC_PATTERN = re.compile(r"soft.?story|seismic|retrofit|ordinance 66-13|shear wall|moment frame|foundation bolt", re.I)

DBI_PERMIT_PAGE = "https://dbiweb02.sfgov.org/dbipts/default.aspx?page=Permit&PermitNumber={}"


def permits_dbi(bl: BlockLot) -> Record:
    rows, fetched = socrata.query(
        PERMITS_DBI,
        where=f"block={quote(bl.block)} AND lot={quote(bl.lot)}",
        order="filed_date DESC",
    )
    return Record("permits_dbi", fetched.url, fetched.retrieved_at, rows)


def permits_permitsf(bl: BlockLot) -> Record:
    rows, fetched = socrata.query(
        PERMITS_SF,
        where=f"parcel_number={quote(bl.parcel_number)}",
        order="submitted_date DESC",
    )
    return Record("permits_permitsf", fetched.url, fetched.retrieved_at, rows)


def _date(value: str | None) -> str | None:
    return value[:10] if value else None


def normalize_permit_dbi(row: dict[str, Any]) -> dict[str, Any]:
    number = row.get("permit_number")
    return {
        "permit_number": number,
        "system": "DBI (i98e-djp9)",
        "type": row.get("permit_type_definition"),
        "description": row.get("description"),
        "status": row.get("status"),
        "filed_date": _date(row.get("filed_date")),
        "issued_date": _date(row.get("issued_date")),
        "completed_date": _date(row.get("completed_date")),
        "url": DBI_PERMIT_PAGE.format(number) if number else None,
    }


def normalize_permit_permitsf(row: dict[str, Any]) -> dict[str, Any]:
    url = row.get("url")
    if isinstance(url, dict):
        url = url.get("url")
    return {
        "permit_number": row.get("recordno"),
        "system": "PermitSF (tyz3-vt28)",
        "type": row.get("recordtype") or row.get("application_type"),
        "description": row.get("description"),
        "status": row.get("status_detail"),
        "filed_date": _date(row.get("submitted_date")),
        "issued_date": _date(row.get("permit_issued_date")),
        "completed_date": _date(row.get("completed_date")),
        "url": url,
    }


def is_seismic(permit: dict[str, Any]) -> bool:
    return bool(SEISMIC_PATTERN.search(permit.get("description") or ""))


# ---------------------------------------------------------------- footprints

def footprints(bl: BlockLot) -> Record:
    rows, fetched = socrata.query(FOOTPRINTS, where=f"mblr={quote(bl.mblr)}")
    return Record("footprints", fetched.url, fetched.retrieved_at, rows)


# ---------------------------------------------------------------- streets

def streets_near(lon: float, lat: float, radius_m: float = 120) -> Record:
    """Street centerlines that intersect a square of half-side ``radius_m`` around the point.

    SoQL ``within_circle`` on line geometry only returns segments lying wholly inside the
    circle, which drops the long block-face segment a corner lot actually fronts."""
    import math
    dlat = radius_m / 111_320
    dlon = radius_m / (111_320 * math.cos(math.radians(lat)))
    box = (f"POLYGON (({lon - dlon:.7f} {lat - dlat:.7f}, {lon + dlon:.7f} {lat - dlat:.7f}, "
           f"{lon + dlon:.7f} {lat + dlat:.7f}, {lon - dlon:.7f} {lat + dlat:.7f}, {lon - dlon:.7f} {lat - dlat:.7f}))")
    rows, fetched = socrata.query(
        STREETS,
        where=f"intersects(line, '{box}') AND active='True'",
        select="cnn,streetname,street,st_type,zip_code,line,layer",
    )
    return Record("streets", fetched.url, fetched.retrieved_at, rows)
