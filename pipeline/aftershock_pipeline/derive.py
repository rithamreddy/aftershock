"""Derivation rules (spec v2 section 4.4), plus the P-154 seismicity region.

Each function is pure and returns ``(value, rule)`` where ``rule`` is the text
recorded in the building file. Tests in ``tests/test_derive.py`` cover each rule.
"""

from __future__ import annotations

from typing import Any

SQFT_TO_M2 = 0.092903
W1_MAX_AREA_M2 = 279.0  # 3,000 ft2 (spec 4.4 rule 2)
DEFAULT_STORY_HEIGHT_M = 3.0

# Assessor "Construction Type Key" (2026-27 roll workbook, sheet "Construction Type Key"):
# A Structural Steel, B Reinforced Concrete, C Masonry or Concrete (load-bearing walls),
# D Wood or Steel Frame (primarily combustible), S Special (unfireproofed metal).
# Some rows carry truncated words instead of letters ("WOO" = WOOD FRAME, "STE", "REI").
CONSTRUCTION_MATERIAL = {
    "A": "steel", "STE": "steel", "S": "steel",
    "B": "concrete", "REI": "concrete",
    "C": "masonry",
    "D": "wood", "WOO": "wood",
}
CONSTRUCTION_LABEL = {
    "A": "Structural Steel", "B": "Reinforced Concrete", "C": "Masonry or Concrete (load-bearing walls)",
    "D": "Wood or Steel Frame", "S": "Special (unfireproofed metal)",
    "WOO": "Wood Frame", "STE": "Steel", "REI": "Reinforced Concrete",
}

COMPLETE_SOFT_STORY = "work complete"
PERMIT_COMPLETE = {"complete", "completed", "finaled", "final", "cfc issued"}
PERMIT_ACTIVE = {"filed", "issued", "approved", "plancheck", "reinstated", "triage", "submitted",
                 "in review", "under review", "permit issued", "incomplete", "appeal", "active"}


# ------------------------------------------------------------------ rule 1

def retrofit_status(soft_story_status: str | None, seismic_permits: list[dict[str, Any]]) -> tuple[str, str]:
    rule = ("Rule 4.4-1: 'completed' if the soft-story status says the work is complete or any seismic "
            "permit is complete; 'in_progress' if a seismic permit is filed or issued but not complete; "
            "otherwise 'none_found'. Seismic = description matches "
            "/soft.?story|seismic|retrofit|ordinance 66-13|shear wall|moment frame|foundation bolt/i.")
    if soft_story_status and COMPLETE_SOFT_STORY in soft_story_status.lower():
        return "completed", rule
    statuses = [(p.get("status") or "").strip().lower() for p in seismic_permits]
    if any(s in PERMIT_COMPLETE or p.get("completed_date") for s, p in zip(statuses, seismic_permits)):
        return "completed", rule
    if any(s in PERMIT_ACTIVE for s in statuses):
        return "in_progress", rule
    return "none_found", rule


# ------------------------------------------------------------------ rule 2

def material(construction_type: str | None) -> str | None:
    if not construction_type:
        return None
    return CONSTRUCTION_MATERIAL.get(construction_type.strip().upper())


def is_residential(use: str | None) -> bool:
    return bool(use) and "resid" in use.lower()


def structural_system(construction_type: str | None, use: str | None, stories: int | None, units: int | None,
                      floor_area_m2: float | None, soft_story_listed: bool | None,
                      year_built: int | None) -> tuple[str | None, str]:
    mat = material(construction_type)
    if mat == "wood":
        if soft_story_listed or (is_residential(use) and (stories or 0) >= 3 and (units or 0) >= 5):
            return "W1A", ("Rule 4.4-2: wood and (on the soft-story list, or residential with >= 3 stories "
                           "and >= 5 units) -> W1A")
        if floor_area_m2 is not None and floor_area_m2 <= W1_MAX_AREA_M2:
            return "W1", "Rule 4.4-2: wood, floor area <= 279 m2 (3,000 ft2) -> W1"
        if floor_area_m2 is not None:
            return "W2", "Rule 4.4-2: wood, floor area > 279 m2 (3,000 ft2) -> W2"
        return None, "Rule 4.4-2: wood but floor area unknown; W1 vs W2 undetermined"
    if mat == "concrete":
        # The roll has no masonry-infill flag, so the C3 branch of rule 2 cannot fire from this source.
        return "C1", ("Rule 4.4-2: assessor class B (reinforced concrete) -> C1. The C3 branch needs a "
                      "masonry-infill record, which the assessor roll does not carry.")
    if mat == "masonry":
        return "URM", ("Rule 4.4-2: assessor class C (masonry or concrete load-bearing walls) -> URM. "
                       "Class C also covers reinforced masonry and concrete bearing walls; check on site.")
    if mat == "steel":
        return "S1", "Rule 4.4-2: assessor steel class -> S1"
    return None, "Rule 4.4-2: construction type unknown -> null (engine assumes W1A, the most common soft-story type)"


# ------------------------------------------------------------------ rule 3

def hazus_type(system: str | None, stories: int | None) -> tuple[str | None, str]:
    """Hazus 6.1 Table 5-1 height bands: L 1-3, M 4-7, H 8+ (URM: L 1-2, M 3+)."""
    n = stories or 1
    base = "Rule 4.4-3 with Hazus 6.1 Table 5-1 height bands"
    if system in ("W1A", "W1"):
        note = " (W1A maps to Hazus W1: Hazus has no multi-unit wood type)" if system == "W1A" else ""
        return "W1", f"{base}: {system} -> W1{note}"
    if system == "W2":
        return "W2", f"{base}: W2 -> W2"
    if system in ("C1", "C3", "S1"):
        band = "L" if n <= 3 else "M" if n <= 7 else "H"
        return f"{system}{band}", f"{base}: {system} with {n} stories -> {system}{band}"
    if system == "URM":
        band = "L" if n <= 2 else "M"
        return f"URM{band}", f"{base}: URM with {n} stories -> URM{band}"
    return None, f"{base}: no Hazus type for structural system {system!r}"


# ------------------------------------------------------------------ rule 4

_RAISE = {"pre": "moderate", "moderate": "high", "high": "high"}


def code_level(year_built: int | None, retrofit: str | None) -> tuple[str | None, str]:
    rule = ("Rule 4.4-4 (Hazus convention, high seismicity California): built before 1941 -> pre; "
            "1941-1975 -> moderate; after 1975 -> high; a completed retrofit raises one level")
    if year_built is None:
        return None, rule
    level = "pre" if year_built < 1941 else "moderate" if year_built <= 1975 else "high"
    if retrofit == "completed":
        level = _RAISE[level]
    return level, rule


# ------------------------------------------------------------------ rule 5

def site_class(vs30_mps: float | None) -> tuple[str | None, str]:
    rule = "Rule 4.4-5 (ASCE 7 Table 20.3-1, SI): >1500 A; 760-1500 B; 360-760 C; 180-360 D; <180 E"
    if vs30_mps is None:
        return None, rule
    if vs30_mps > 1500:
        return "A", rule
    if vs30_mps > 760:
        return "B", rule
    if vs30_mps > 360:
        return "C", rule
    if vs30_mps >= 180:
        return "D", rule
    return "E", rule


# ------------------------------------------------------------------ rules 6 and 7

def height_m(footprint_height_m: float | None, stories: int | None) -> tuple[float | None, str, str]:
    """Returns (value, provenance, rule)."""
    if footprint_height_m is not None and footprint_height_m > 0:
        return round(footprint_height_m, 2), "documented", "Rule 4.4-6: footprint dataset height (hgt_median_m)"
    if stories:
        return round(stories * DEFAULT_STORY_HEIGHT_M, 2), "default", "Rule 4.4-6: no footprint height; stories x 3.0 m"
    return None, "default", "Rule 4.4-6: no footprint height and no story count"


def floor_area_m2(assessor_sqft: float | None) -> tuple[float | None, str]:
    rule = "Rule 4.4-7: assessor property_area (ft2) x 0.092903"
    if assessor_sqft is None or assessor_sqft <= 0:
        return None, rule
    return round(assessor_sqft * SQFT_TO_M2, 2), rule


# ------------------------------------------------------------------ P-154 seismicity region

REGIONS = ["low", "moderate", "moderately_high", "high", "very_high"]
_SS_BOUNDS = [0.25, 0.5, 1.0, 1.5]
_S1_BOUNDS = [0.1, 0.2, 0.4, 0.6]


def seismicity_region(ss_g: float | None, s1_g: float | None) -> tuple[str | None, str]:
    rule = ("FEMA P-154 (2015) Table 2-2, p. 2-16, using ASCE 41-13 BSE-2N Site Class B values "
            "(section 2.6.1, p. 2-15); the higher of the SS and S1 regions governs")
    if ss_g is None or s1_g is None:
        return None, rule
    by_ss = sum(ss_g >= b for b in _SS_BOUNDS)
    by_s1 = sum(s1_g >= b for b in _S1_BOUNDS)
    return REGIONS[max(by_ss, by_s1)], rule
