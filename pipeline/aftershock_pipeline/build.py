"""Build the prepared building files.

    uv run python -m aftershock_pipeline.build --ids-file demo_ids.txt

Writes ``apps/web/data/buildings/<id>.json`` and ``index.json`` and exits non-zero if any
file breaks ``shared/schema/building.schema.json`` (spec 4.1).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import sys
from datetime import date
from pathlib import Path
from typing import Any

import jsonschema
from shapely.geometry import mapping

from . import BUILDINGS_DIR, CUBICASA_DIR, REPO_ROOT, SCHEMA_DIR, derive
from .geometry import Frame, build_frame, largest_polygon, polygon_area_m2
from .ids import BlockLot
from .sources import floorplans, hazards, records, socrata

PIPELINE_VERSION = "0.2.0"
ROLE_ORDER = {"hero_unretrofitted": 0, "hero_retrofitted": 1, "hero_modern": 2, "extra": 3}
STREET_TYPES = {"ST": "St", "AV": "Ave", "BL": "Blvd", "DR": "Dr", "WY": "Way", "TE": "Ter", "PL": "Pl",
                "CT": "Ct", "LN": "Ln", "RD": "Rd", "HY": "Hwy", "AL": "Aly", "CR": "Cir", "PZ": "Plz"}

SOURCES: dict[str, dict[str, str]] = {
    "assessor_roll": {"title": "Assessor Historical Secured Property Tax Rolls (DataSF)", "dataset_id": records.ASSESSOR,
                      "url": socrata.dataset_page(records.ASSESSOR), "license": "ODC PDDL"},
    "assessor_codes": {"title": "SF Assessor-Recorder Secured Roll Data 2026-2027, sheet 'Construction Type Key'",
                       "dataset_id": "sf.gov document 63537",
                       "url": "https://api.sf.gov/documents/63537/2026.09.15_SF_ASR_Secured_Roll_Data_2026-2027.xlsx",
                       "license": "Public record"},
    "soft_story": {"title": "Soft-Story Properties (DataSF)", "dataset_id": records.SOFT_STORY,
                   "url": socrata.dataset_page(records.SOFT_STORY), "license": "ODC PDDL"},
    "permits": {"title": "Building Permits, DBI legacy system (DataSF) and PermitSF Permitting Data (DataSF)",
                "dataset_id": f"{records.PERMITS_DBI} + {records.PERMITS_SF}",
                "url": socrata.dataset_page(records.PERMITS_DBI), "license": "ODC PDDL"},
    "footprints": {"title": "Building Footprints (DataSF; 2010 LiDAR-derived city 3D model)", "dataset_id": records.FOOTPRINTS,
                   "url": socrata.dataset_page(records.FOOTPRINTS), "license": "ODC PDDL"},
    "streets": {"title": "Streets - Active and Retired (DataSF)", "dataset_id": records.STREETS,
                "url": socrata.dataset_page(records.STREETS), "license": "ODC PDDL"},
    "vs30": {"title": "USGS California Vs30 map, Thompson (2018) v2.0 2022, doi:10.5066/F7JQ108S (served by CGS)",
             "dataset_id": "CGS/MS48_Vs30_ShearWaveVelocity2022", "url": hazards.VS30_IMAGE, "license": "Public domain (USGS)"},
    "cgs_zones": {"title": "California Geological Survey Seismic Hazard Zones: liquefaction and landslide",
                  "dataset_id": "CGS_Liquefaction_Zones + CGS_Landslide_Zones",
                  "url": "https://maps.conservation.ca.gov/cgs/informationwarehouse/eqzapp/", "license": "Public (State of California)"},
    "faults": {"title": "USGS 2023 NSHM fault sections, Hatem et al. (2022) Western U.S. geologic deformation model, doi:10.5066/P9W63WOZ (served by CGS)",
               "dataset_id": "CGS/MS48_NSHM2023_Faults", "url": hazards.FAULTS, "license": "Public domain (USGS)"},
    "usgs_design_maps": {"title": "USGS Seismic Design Web Service, ASCE 41-13 BSE-2N, Site Class B",
                         "dataset_id": "designmaps/asce41-13", "url": "https://earthquake.usgs.gov/ws/designmaps/asce41-13.html",
                         "license": "Public domain (USGS)"},
    "floor_plans": {"title": "CubiCasa5K (Kalervo et al. 2019), Zenodo record 2613548",
                    "dataset_id": "zenodo:2613548", "url": "https://zenodo.org/records/2613548",
                    "license": "CC BY-NC-SA 4.0"},
}


def field(value: Any, provenance: str, source_id: str | None, url: str | None, retrieved: str | None,
          rule: str | None = None, note: str | None = None) -> dict[str, Any]:
    return {"value": value, "provenance": provenance, "source_id": source_id, "source_record_url": url,
            "retrieved_at": retrieved, "rule": rule, "note": note}


def _int(v: Any) -> int | None:
    try:
        return int(float(v)) if v not in (None, "") else None
    except ValueError:
        return None


def _float(v: Any) -> float | None:
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def pretty_address(street_part: str, zip_code: str | None) -> str:
    words = street_part.split()
    if words and words[-1] in STREET_TYPES:
        words[-1] = STREET_TYPES[words[-1]]
    def cap(w: str) -> str:
        if re.match(r"^\d+(-\d+)?$", w):
            return w
        if re.match(r"^\d+(ST|ND|RD|TH)$", w):
            return w.lstrip("0").lower()
        return w.capitalize() if w.isupper() else w
    text = " ".join(cap(w) for w in words)
    return f"{text}, San Francisco, CA {zip_code}" if zip_code else f"{text}, San Francisco, CA"


def load_plan_pool(directory: Path) -> list[floorplans.Plan]:
    pool = []
    for svg in sorted(directory.glob("*/model.svg")):
        try:
            pool.append(floorplans.parse_svg(svg, svg.parent.name))
        except ValueError as error:
            print(f"  skip plan {svg.parent.name}: {error}", file=sys.stderr)
    if not pool:
        raise SystemExit(f"no CubiCasa plans found under {directory}")
    return pool


UNITS_PER_FLOOR_MAX = 8


def floor_plan_entries(n_stories: int, units: int | None, soft_story_listed: bool, area_per_story: float, frame: Frame,
                       pool: list[floorplans.Plan]) -> tuple[list[dict[str, Any]], str]:
    k = max(1, min(UNITS_PER_FLOOR_MAX, round((units or n_stories) / n_stories)))
    tiled = floorplans.tile_floor(pool, area_per_story / k, frame.width_m, frame.depth_m, k)
    plan: floorplans.Plan = tiled["plan"]
    placed = tiled["walls"]
    ext = [w.thickness_m for w in plan.walls if w.external] or [w.thickness_m for w in plan.walls]
    inner = [w.thickness_m for w in plan.walls if not w.external] or ext
    match = {"plan_area_m2": round(plan.area_m2, 2), "target_area_m2": round(area_per_story / k, 2),
             "plan_aspect": round(plan.aspect, 3),
             "target_aspect": round(max(tiled["cell_w"], tiled["cell_d"]) / min(tiled["cell_w"], tiled["cell_d"]), 3),
             "label_scale_m_per_px": round(plan.scale_m_per_px, 6), "fit_scale": round(tiled["fit_scale"], 4),
             "rotated_90": tiled["rotated"], "score": round(tiled["score"], 4),
             "units_per_floor": k, "grid": f"{tiled['cols']}x{tiled['rows']}"}
    upper_stats = floorplans.wall_stats(placed, area_per_story, None)
    layout = f"{k} unit(s) in a {tiled['cols']} x {tiled['rows']} grid" if k > 1 else "one unit"
    upper = {"plan_id": f"cubicasa5k-{plan.plan_id}-x{k}", "source": f"cubicasa5k:{plan.plan_id}",
             "description": (f"CubiCasa5K plan {plan.plan_id} ({plan.area_m2:.0f} m2 by its own dimension labels) as {layout}, "
                             f"each scaled x{tiled['fit_scale']:.2f} to fit the {frame.width_m:.1f} x {frame.depth_m:.1f} m "
                             "footprint rectangle. Representative, not this building's plan."),
             "walls": [w.to_json() for w in placed], **upper_stats, "match": match}
    entries = []
    for story in range(1, n_stories + 1):
        if story == 1 and soft_story_listed:
            walls = floorplans.garage_ground_floor(frame.width_m, frame.depth_m, statistics.median(ext), statistics.median(inner))
            stats = floorplans.wall_stats(walls, area_per_story, floorplans.GARAGE_FRONT_OPENING_RATIO)
            entries.append({"story": 1, "plan_id": "typology-garage-ground-floor", "source": "typology:garage_ground_floor",
                            "description": ("Soft-story typology: back and side walls, street wall 80% open, one "
                                            f"{floorplans.STAIR_CORE_W_M} x {floorplans.STAIR_CORE_D_M} m stair core; wall "
                                            "thickness from the matched plan. Representative, not this building's plan."),
                            "walls": [w.to_json() for w in walls], **stats})
        else:
            entries.append({"story": story, **upper})
    rule = ("Spec 4.5, adapted for multi-unit floors: units per floor k = round(units / stories) (1-8); every "
            "columns x rows = k layout is tried and the CubiCasa5K plan with the closest area to "
            "(floor_area_m2 / stories) / k and the closest aspect ratio to the cell is chosen "
            "(score = |ln(area ratio)| + |ln(aspect ratio)|); metric scale from the plan's own dimension labels; "
            "each unit scaled uniformly to fit its cell, odd columns mirrored. Ground floor of a soft-story-listed "
            "building uses the garage typology, otherwise the upper plan. Wall lengths are net of door and window "
            "openings; density = sum(length x thickness) / (floor_area_m2 / stories).")
    return entries, rule


def build_one(bl: BlockLot, role: str, reason: str, pool: list[floorplans.Plan]) -> tuple[dict[str, Any], list[str]]:
    today = date.today().isoformat()
    used: set[str] = set()
    warnings: list[str] = []

    a_rec = records.assessor(bl)
    a = a_rec.row
    if a is None:
        raise SystemExit(f"{bl}: no assessor roll row for roll year {records.latest_roll_year()}")
    used |= {"assessor_roll", "assessor_codes"}
    s_rec = records.soft_story(bl)
    s = s_rec.row
    used.add("soft_story")
    dbi = records.permits_dbi(bl)
    psf = records.permits_permitsf(bl)
    used.add("permits")
    fp_rec = records.footprints(bl)
    used.add("footprints")

    year = _int(a.get("year_property_built"))
    stories = _int(a.get("number_of_stories"))
    units = _int(a.get("number_of_units"))
    use = a.get("use_definition")
    ctype = (a.get("construction_type") or "").strip().upper() or None
    sqft = _float(a.get("property_area"))
    roll_note = f"Closed roll year {a.get('closed_roll_year')} (latest in {records.ASSESSOR})."
    A = lambda v, note=None: field(v, "documented" if v is not None else "default", "assessor_roll", a_rec.url,
                                   a_rec.retrieved_at, None if v is not None else "No value in the assessor roll row",
                                   note or roll_note)
    F: dict[str, Any] = {}
    F["block_lot"] = A(str(bl))
    F["year_built"] = A(year, roll_note + " The assessor notes the year 'can be blend of original and newer construction'.")
    F["stories"] = A(stories)
    F["units"] = A(units)
    F["use"] = A(use)
    label = derive.CONSTRUCTION_LABEL.get(ctype or "")
    F["construction_class"] = field(f"{ctype}: {label}" if ctype and label else ctype, "documented" if ctype else "default",
                                    "assessor_roll", a_rec.url, a_rec.retrieved_at,
                                    None if ctype else "No construction type in the roll row",
                                    "Code meaning from the Assessor's Construction Type Key (2026-27 roll workbook).")
    area, area_rule = derive.floor_area_m2(sqft)
    F["floor_area_m2"] = field(area, "derived" if area else "default", "assessor_roll", a_rec.url, a_rec.retrieved_at, area_rule,
                               f"Assessor property_area {sqft:.0f} ft2." if sqft else "Assessor area missing or zero.")

    # footprint (largest polygon on the lot)
    frame: Frame | None = None
    fp_height = None
    if fp_rec.rows:
        best = max(fp_rec.rows, key=lambda r: polygon_area_m2(largest_polygon(r["shape"])))
        poly = largest_polygon(best["shape"])
        fp_height = _float(best.get("hgt_median_m"))
        note = f"{len(fp_rec.rows)} footprint(s) on the lot; the largest is used." if len(fp_rec.rows) > 1 else None
        geo = mapping(poly)
        geo = {"type": "Polygon", "coordinates": [[[round(x, 7), round(y, 7)] for x, y in ring] for ring in geo["coordinates"]]}
        F["footprint"] = field(geo, "documented", "footprints", fp_rec.url, fp_rec.retrieved_at, None,
                               ((note + " ") if note else "") + "Footprints come from the city's 2010 LiDAR-based 3D model.")
        street_part = records.parse_property_location(a.get("property_location", "")) or ""
        base = re.sub(r"^\d+(-\d+)?\s+", "", street_part)
        streets = records.streets_near(*_centroid(poly))
        used.add("streets")
        frame = build_frame(poly, streets.rows, base)
    else:
        F["footprint"] = field(None, "default", "footprints", fp_rec.url, fp_rec.retrieved_at,
                               "No footprint in ynuv-fyni for this block/lot", None)
        warnings.append("no footprint")
    h, h_prov, h_rule = derive.height_m(fp_height, stories)
    F["height_m"] = field(h, h_prov, "footprints" if h_prov == "documented" else None,
                          fp_rec.url if h_prov == "documented" else None, fp_rec.retrieved_at if h_prov == "documented" else None,
                          h_rule if h_prov != "documented" else None,
                          "Median LiDAR height of the roof above ground (2010)." if h_prov == "documented" else None)

    # soft-story program
    listed = s is not None
    s_note = f"Program data as of {s.get('data_as_of', '')[:10]}." if s else "No row for this block/lot in the program list."
    F["soft_story_listed"] = field(listed, "documented", "soft_story", s_rec.url, s_rec.retrieved_at, None, s_note)
    F["soft_story_tier"] = field(_int(s.get("tier")) if s else None, "documented" if s else "default", "soft_story", s_rec.url,
                                 s_rec.retrieved_at, None if s else "Not listed, so no tier", s_note if s else None)
    F["soft_story_status"] = field(s.get("status") if s else None, "documented" if s else "default", "soft_story", s_rec.url,
                                   s_rec.retrieved_at, None if s else "Not listed, so no program status", s_note if s else None)

    # permits
    permits = [records.normalize_permit_dbi(r) for r in dbi.rows] + [records.normalize_permit_permitsf(r) for r in psf.rows]
    seismic = [p for p in permits if records.is_seismic(p)]
    F["seismic_permits"] = field(seismic, "documented", "permits", dbi.url, dbi.retrieved_at, None,
                                 f"{len(permits)} permits on file ({len(dbi.rows)} DBI, {len(psf.rows)} PermitSF); "
                                 f"{len(seismic)} match the seismic pattern of rule 4.4-1. PermitSF query: {psf.url}")
    retro, retro_rule = derive.retrofit_status(s.get("status") if s else None, seismic)
    F["retrofit_status"] = field(retro, "derived", "permits", dbi.url, dbi.retrieved_at, retro_rule, None)

    system, sys_rule = derive.structural_system(ctype, use, stories, units, area, listed, year)
    F["structural_system"] = field(system, "derived" if system else "default", "assessor_roll", a_rec.url, a_rec.retrieved_at, sys_rule, None)
    hz, hz_rule = derive.hazus_type(system, stories)
    F["hazus_type"] = field(hz, "derived" if hz else "default", "assessor_roll", a_rec.url, a_rec.retrieved_at, hz_rule, None)
    level, level_rule = derive.code_level(year, retro)
    F["code_level"] = field(level, "derived" if level else "default", "assessor_roll", a_rec.url, a_rec.retrieved_at, level_rule, None)

    # site hazards at the footprint centroid
    if frame is not None:
        lon, lat = frame.origin_lon, frame.origin_lat
        v = hazards.vs30(lon, lat)
        liq = hazards.liquefaction_zone(lon, lat)
        land = hazards.landslide_zone(lon, lat)
        fault = hazards.nearest_fault(lon, lat)
        mce = hazards.mcer_bse2n(lon, lat)
        used |= {"vs30", "cgs_zones", "faults", "usgs_design_maps"}
        F["vs30_mps"] = field(v.value, "documented" if v.value else "default", "vs30", v.record_url, v.retrieved_at,
                              None if v.value else "No Vs30 at the centroid", v.note)
        sc, sc_rule = derive.site_class(v.value)
        F["site_class"] = field(sc, "derived" if sc else "default", "vs30", v.record_url, v.retrieved_at, sc_rule, None)
        F["liquefaction_zone"] = field(liq.value, "documented", "cgs_zones", liq.record_url, liq.retrieved_at, None, liq.note)
        F["landslide_zone"] = field(land.value, "documented", "cgs_zones", land.record_url, land.retrieved_at, None, land.note)
        F["nearest_fault"] = field(fault.value, "derived", "faults", fault.record_url, fault.retrieved_at,
                                   "Shortest horizontal distance from the footprint centroid to a USGS 2023 NSHM fault-section trace (searched within 80 km)",
                                   fault.note)
        F["mcer_bse2n"] = field(mce.value, "documented" if mce.value else "default", "usgs_design_maps", mce.record_url, mce.retrieved_at,
                                None if mce.value else "Design-maps service returned no BSE-2N values", mce.note)
        reg, reg_rule = derive.seismicity_region(*(mce.value["ss_g"], mce.value["s1_g"]) if mce.value else (None, None))
        F["seismicity_region"] = field(reg, "derived" if reg else "default", "usgs_design_maps", mce.record_url, mce.retrieved_at, reg_rule, None)
        F["local_frame"] = field(frame.to_value(), "derived", "footprints", fp_rec.url, fp_rec.retrieved_at,
                                 "Equirectangular projection about the footprint centroid; x along the street-facing edge of the minimum rotated rectangle",
                                 None)
        area_per_story = (area / stories) if (area and stories) else frame.footprint_area_m2
        plans, plan_rule = floor_plan_entries(stories or 1, units, listed, area_per_story, frame, pool)
        used.add("floor_plans")
        F["floor_plans"] = field(plans, "representative", "floor_plans", SOURCES["floor_plans"]["url"], today, plan_rule,
                                 "Real permit plans cannot be copied without owner and architect consent (CA Health & Safety Code 19851); these are stand-ins.")
    else:
        for key in ("vs30_mps", "site_class", "liquefaction_zone", "landslide_zone", "nearest_fault", "mcer_bse2n",
                    "seismicity_region", "local_frame", "floor_plans"):
            F[key] = field(None, "default", None, None, None, "Needs a footprint centroid, and none was found", None)

    zip_code = next((r.get("zipcode") for r in dbi.rows if r.get("zipcode")), None)
    street_part = records.parse_property_location(a.get("property_location", "")) or (s.get("property_address") if s else str(bl))
    retrieved = {k: v for k, v in [("assessor_roll", a_rec.retrieved_at), ("soft_story", s_rec.retrieved_at), ("permits", dbi.retrieved_at),
                                   ("footprints", fp_rec.retrieved_at)]}
    sources = {k: {**{kk: vv for kk, vv in SOURCES[k].items()}, "retrieved_at": retrieved.get(k, today)} for k in sorted(used)}
    building = {
        "schema_version": 1,
        "id": bl.building_id,
        "address": pretty_address(street_part, zip_code),
        "demo_role": role,
        "generated_by": {"pipeline_version": PIPELINE_VERSION, "built_at": today, "selection_reason": reason},
        "fields": {k: F[k] for k in sorted(F)},
        "sources": sources,
    }
    return building, warnings


def _centroid(poly) -> tuple[float, float]:
    from .geometry import centroid_lonlat
    return centroid_lonlat(poly)


def read_ids(path: Path) -> list[tuple[BlockLot, str, str]]:
    out = []
    for line in path.read_text().splitlines():
        body, _, comment = line.partition("#")
        parts = body.split()
        if not parts:
            continue
        role = parts[1] if len(parts) > 1 else "extra"
        out.append((BlockLot.from_text(parts[0]), role, comment.strip()))
    return out


def validator() -> jsonschema.Validator:
    schema = json.loads((SCHEMA_DIR / "building.schema.json").read_text())
    cls = jsonschema.validators.validator_for(schema)
    cls.check_schema(schema)
    return cls(schema, format_checker=cls.FORMAT_CHECKER)


def index_entry(b: dict[str, Any]) -> dict[str, Any]:
    f = b["fields"]
    return {"id": b["id"], "address": b["address"], "demo_role": b["demo_role"], "year_built": f["year_built"]["value"],
            "stories": f["stories"]["value"], "structural_system": f["structural_system"]["value"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids-file", required=True)
    parser.add_argument("--out", default=str(BUILDINGS_DIR))
    parser.add_argument("--plans", default=os.environ.get("AFTERSHOCK_PLANS_DIR", str(CUBICASA_DIR)))
    args = parser.parse_args(argv)
    ids_path = Path(args.ids_file)
    if not ids_path.exists():
        ids_path = REPO_ROOT / args.ids_file
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pool = load_plan_pool(Path(args.plans))
    check = validator()
    built, failures = [], 0
    for bl, role, reason in read_ids(ids_path):
        building, warnings = build_one(bl, role, reason, pool)
        errors = sorted(check.iter_errors(building), key=lambda e: list(e.path))
        for e in errors:
            print(f"SCHEMA {building['id']}: {'/'.join(map(str, e.path))}: {e.message[:200]}", file=sys.stderr)
        failures += bool(errors)
        (out / f"{building['id']}.json").write_text(json.dumps(building, indent=1, ensure_ascii=False) + "\n")
        documented = sum(1 for f in building["fields"].values() if f["provenance"] == "documented")
        print(f"{building['id']:<16} {building['demo_role']:<19} {building['address']:<45} documented={documented:>2} "
              f"system={building['fields']['structural_system']['value']} retrofit={building['fields']['retrofit_status']['value']}"
              + (f" WARN {warnings}" if warnings else ""))
        built.append(building)
    index = sorted((index_entry(b) for b in built), key=lambda e: (ROLE_ORDER[e["demo_role"]], e["id"]))
    (out / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    if failures:
        print(f"{failures} building file(s) failed schema validation", file=sys.stderr)
        return 1
    print(f"wrote {len(built)} building files + index.json to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
