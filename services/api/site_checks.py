"""Three ASCE 41 Tier 1 items that public data can settle without a site visit.

- Adjacent buildings: gap to neighboring footprints (DataSF ``ynuv-fyni``, 2010 LiDAR outlines and roof heights).
- Hillside site: ground elevation at the footprint corners (USGS 3DEP 1 m, Elevation Point Query Service).
- Wood sills / cripple walls: a completed permit whose description names the work (already in the building file).

Each returns ``(status, evidence, basis)`` or None when its data is missing or unreachable, so the item
stays "Unknown". Network responses go through the pipeline's disk cache, so a repeat run is offline.
"""

from __future__ import annotations

import os
import re
import sys
from typing import Dict, List, Optional, Tuple

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FOOTPRINTS = "ynuv-fyni"
EPQS = "https://epqs.nationalmap.gov/v1/json"
OUTLINE_TOLERANCE_M = 0.5   # LiDAR outlines are not survey-grade: gaps this close to the limit stay Unknown
HILLSIDE_FALL_M = 1.5        # about half a story of grade change across the footprint
Result = Optional[Tuple[str, str, str]]


def _pipeline():
    path = os.path.join(REPO_ROOT, "pipeline")
    if path not in sys.path:
        sys.path.insert(0, path)
    from aftershock_pipeline import geometry  # noqa: E402
    from aftershock_pipeline.http import fetch  # noqa: E402
    from aftershock_pipeline.sources import socrata  # noqa: E402
    return geometry, fetch, socrata


def _ring(footprint: Optional[Dict]) -> List[List[float]]:
    return ((footprint or {}).get("coordinates") or [[]])[0]


def adjacent_buildings(footprint: Optional[Dict], height_m: Optional[float], block_lot: Optional[str]) -> Result:
    ring = _ring(footprint)
    if not ring or not height_m:
        return None
    try:
        geometry, _, socrata = _pipeline()
        from shapely.geometry import Polygon, shape
        from shapely.ops import transform
        lon0 = sum(p[0] for p in ring) / len(ring)
        lat0 = sum(p[1] for p in ring) / len(ring)
        local = lambda g: transform(lambda x, y, z=None: geometry.to_local_en(x, y, lon0, lat0), g)
        me = Polygon([geometry.to_local_en(x, y, lon0, lat0) for x, y in ring])
        pad = 15 / 111_320
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        box = (f"POLYGON (({min(xs) - pad} {min(ys) - pad}, {max(xs) + pad} {min(ys) - pad}, {max(xs) + pad} {max(ys) + pad}, "
               f"{min(xs) - pad} {max(ys) + pad}, {min(xs) - pad} {min(ys) - pad}))")
        rows, _ = socrata.query(FOOTPRINTS, where=f"intersects(shape, '{box}')", select="mblr,hgt_median_m,shape")
    except Exception:
        return None
    own = "SF" + (block_lot or "").replace("/", "")
    gaps = []
    for r in rows:
        if not r.get("shape") or (r.get("mblr") or "").startswith(own):
            continue  # this lot's own outlines
        other = local(shape(r["shape"]))
        h = float(r["hgt_median_m"]) if r.get("hgt_median_m") else height_m
        gaps.append((me.distance(other), 0.04 * min(height_m, h), h))
    if not gaps:
        return "C", "derived", "No other building outline within 15 m (DataSF footprints)"
    gap, need, h = min(gaps, key=lambda g: g[0] - g[1])
    seen = f"{len(gaps)} neighboring outline{'s' if len(gaps) > 1 else ''} within 15 m"
    if gap <= max(0.05, need - OUTLINE_TOLERANCE_M):  # touching, or short by more than the outline error
        what = "touches its neighbor" if gap < 0.05 else f"is {gap:.1f} m from its neighbor"
        return "NC", "derived", f"Building {what} ({h:.0f} m tall); needs {need:.2f} m. {seen} (DataSF footprints)"
    if gap >= need + OUTLINE_TOLERANCE_M:
        return "C", "derived", f"Closest neighbor {gap:.1f} m away; needs {need:.2f} m. {seen} (DataSF footprints)"
    return None


def hillside_site(footprint: Optional[Dict]) -> Result:
    ring = _ring(footprint)
    if len(ring) < 3:
        return None
    # the outline's extreme points plus its center, enough to see a slope across the lot
    pts = {tuple(min(ring, key=lambda p: p[0])), tuple(max(ring, key=lambda p: p[0])),
           tuple(min(ring, key=lambda p: p[1])), tuple(max(ring, key=lambda p: p[1])),
           (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))}
    try:
        _, fetch, _ = _pipeline()
        from concurrent.futures import ThreadPoolExecutor
        one = lambda p: fetch(EPQS, {"x": round(p[0], 7), "y": round(p[1], 7), "units": "Meters", "wkid": 4326,
                                     "includeDate": "false"}).json().get("value")
        with ThreadPoolExecutor(max_workers=5) as ex:  # USGS answers one point per request
            values = list(ex.map(one, pts))
        if any(v is None or float(v) < -1000 for v in values):  # EPQS answers -1000000 outside coverage
            return None
        elev = [float(v) for v in values]
    except Exception:
        return None
    fall = max(elev) - min(elev)
    if fall < HILLSIDE_FALL_M:
        return "C", "derived", f"Not a hillside site: ground falls {fall:.1f} m across the footprint (USGS 3DEP 1 m)"
    return "U", "needs_site_check", (f"Hillside: ground falls {fall:.1f} m across the footprint (USGS 3DEP 1 m); "
                                     "whether the downhill walls are braced needs a site visit")


_SILLS = re.compile(r"\bbolt|anchor bolt|sill plate|foundation anchor|brace\s*(?:and|&|\+|n)\s*bolt", re.I)
_CRIPPLE = re.compile(r"cripple", re.I)


def _permit(permits: List[Dict], pattern) -> Optional[Dict]:
    done = [p for p in permits or [] if pattern.search(p.get("description") or "")
            and ((p.get("status") or "").lower() in ("complete", "completed") or p.get("completed_date"))]
    return max(done, key=lambda p: p.get("completed_date") or "") if done else None


def wood_sills(permits: List[Dict]) -> Result:
    p = _permit(permits, _SILLS)
    if not p:
        return None
    return "C", "documented", f"Permit {p['permit_number']} for foundation bolting completed {(p.get('completed_date') or '')[:10]}"


def cripple_walls(permits: List[Dict]) -> Result:
    p = _permit(permits, _CRIPPLE)
    if not p:
        return None
    return "C", "documented", f"Permit {p['permit_number']} for cripple-wall bracing completed {(p.get('completed_date') or '')[:10]}"


COMPLAINTS = "gm2e-bten"   # DBI complaints
VIOLATIONS = "nbtm-fbw5"   # DBI notices of violation, one row per cited item


def _recent(rows: List[Dict], text_keys: Tuple[str, ...], n: int = 3) -> List[Dict]:
    out = []
    for r in rows[:n]:
        text = next((r[k] for k in text_keys if r.get(k)), "")
        out.append({"date": (r.get("date_filed") or "")[:10], "text": text[:80],
                    "open": (r.get("status") or "").lower() == "active"})
    return out


def building_history(block_lot: Optional[str]) -> Optional[Dict]:
    """DBI complaints and notices of violation filed against this lot. Shown as context; not part of the score.

    Only dates, statuses and the city's own categories are returned: complaint free text can name people.

    Returns None when the lot is missing or DataSF is unreachable, so the report leaves the section out.
    """
    if not block_lot or "/" not in block_lot:
        return None
    block, lot = block_lot.split("/", 1)
    try:
        _, _, socrata = _pipeline()
        where = f"block={socrata.quote(block)} AND lot={socrata.quote(lot)}"
        complaints, _ = socrata.query(COMPLAINTS, where=where, order="date_filed DESC", limit=1000,
                                      select="complaint_number,date_filed,receiving_division,status")
        items, _ = socrata.query(VIOLATIONS, where=where, order="date_filed DESC", limit=1000,
                                 select="complaint_number,date_filed,nov_category_description,status")
    except Exception:
        return None
    is_open = lambda r: (r.get("status") or "").lower() == "active"
    first_year = lambda rows: min((r["date_filed"][:4] for r in rows if r.get("date_filed")), default=None)
    return {
        "complaints": {"total": len(complaints), "open": sum(map(is_open, complaints)),
                       "since": first_year(complaints),
                       "recent": _recent(complaints, ("receiving_division",))},
        "violations": {"notices": len({r.get("complaint_number") for r in items}), "items": len(items),
                       "open_items": sum(map(is_open, items)), "since": first_year(items),
                       "recent": _recent(items, ("nov_category_description",))},
        "sources": [socrata.dataset_page(COMPLAINTS), socrata.dataset_page(VIOLATIONS)],
    }
