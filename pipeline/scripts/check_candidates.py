"""Hand-check candidates: every permit, footprint, zones and Vs30 for a list of block/lots.

Usage (from pipeline/):  uv run python scripts/check_candidates.py 0220/034 0537/001B ...
"""

from __future__ import annotations

import sys

from aftershock_pipeline import derive
from aftershock_pipeline.geometry import centroid_lonlat, largest_polygon, polygon_area_m2
from aftershock_pipeline.ids import BlockLot
from aftershock_pipeline.sources import hazards, records


def check(text: str) -> None:
    bl = BlockLot.from_text(text)
    a = records.assessor(bl).row or {}
    s = records.soft_story(bl).row
    print(f"\n=== {bl}  {records.parse_property_location(a.get('property_location', ''))}")
    print(f"  assessor: built {a.get('year_property_built')} stories {a.get('number_of_stories')} units "
          f"{a.get('number_of_units')} area {a.get('property_area')} ft2 type {a.get('construction_type')} use {a.get('use_definition')}")
    print(f"  soft-story: {s and (s.get('status'), 'tier', s.get('tier'))}")
    permits = [records.normalize_permit_dbi(r) for r in records.permits_dbi(bl).rows]
    permits += [records.normalize_permit_permitsf(r) for r in records.permits_permitsf(bl).rows]
    seismic = [p for p in permits if records.is_seismic(p)]
    print(f"  permits: {len(permits)} total, {len(seismic)} seismic-matched")
    for p in seismic:
        print(f"    - {p['permit_number']} [{p['status']}] filed {p['filed_date']} done {p['completed_date']}: {(p['description'] or '')[:150]}")
    status, _ = derive.retrofit_status(s.get("status") if s else None, seismic)
    print(f"  retrofit_status -> {status}")
    fps = records.footprints(bl).rows
    if not fps:
        print("  footprint: NONE")
        return
    best = max(fps, key=lambda r: polygon_area_m2(largest_polygon(r["shape"])))
    poly = largest_polygon(best["shape"])
    lon, lat = centroid_lonlat(poly)
    print(f"  footprints: {len(fps)}; largest {polygon_area_m2(poly):.0f} m2, height {best.get('hgt_median_m')} m")
    v = hazards.vs30(lon, lat).value
    print(f"  vs30 {v} -> site class {derive.site_class(v)[0]}; liquefaction {hazards.liquefaction_zone(lon, lat).value}; "
          f"landslide {hazards.landslide_zone(lon, lat).value}")
    f = hazards.nearest_fault(lon, lat).value
    m = hazards.mcer_bse2n(lon, lat).value
    print(f"  fault {f}; BSE-2N {m} -> region {derive.seismicity_region(m['ss_g'], m['s1_g'])[0] if m else None}")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        check(arg)
