"""Representative floor plans (spec v2 section 4.5).

Three parts:

1. ``parse_svg``: CubiCasa5K ``model.svg`` -> walls in metres.
   Walls are ``<g class="Wall">`` / ``<g class="Wall External">`` groups holding one polygon
   (a rectangle, or a trapezoid where corners are mitred). Doors and windows are child
   groups of their wall. The metric scale comes from the plan's own room dimension labels
   ("4.21 m x 2.06 m" or 13'10" x 6'9"), each paired with the pixel extent of its
   dimension marks; the median ratio is used. Wall length = polygon area / thickness,
   which is the centreline length for both rectangles and mitred trapezoids.
2. ``match_plan``: picks the subset plan whose area is closest to the per-story floor area and
   whose aspect ratio is closest to the footprint's minimum rectangle, then scales it
   uniformly to fit inside that rectangle in the building's local frame.
3. ``garage_ground_floor``: the typology rule for soft-story buildings: walls on the back and
   both sides, a front wall that is 80 % open, and one stair core.

All outputs are labelled ``representative``: they are stand-ins, never the building's plan.
"""

from __future__ import annotations

import math
import re
import statistics
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from shapely.geometry import Polygon
from shapely.ops import unary_union

SVG_NS = "{http://www.w3.org/2000/svg}"
FT = 0.3048
IN = 0.0254

# Typology constants (assumptions, recorded in every generated plan's ``rule``)
GARAGE_FRONT_OPENING_RATIO = 0.8  # spec 4.5 step 2
STAIR_CORE_W_M = 2.5  # along x; assumption: two 1.1 m flights plus walls
STAIR_CORE_D_M = 5.0  # along y; assumption: one straight run per story


@dataclass
class Wall:
    x1: float
    y1: float
    x2: float
    y2: float
    thickness_m: float
    external: bool = False
    openings_m: float = 0.0  # total door + window length along this wall

    @property
    def length(self) -> float:
        return math.hypot(self.x2 - self.x1, self.y2 - self.y1)

    @property
    def net_length(self) -> float:
        return max(0.0, self.length - self.openings_m)

    def to_json(self) -> dict[str, float]:
        return {"x1": round(self.x1, 3), "y1": round(self.y1, 3), "x2": round(self.x2, 3), "y2": round(self.y2, 3),
                "thickness_m": round(self.thickness_m, 3), "external": self.external,
                "openings_m": round(self.openings_m, 3)}


@dataclass
class Plan:
    plan_id: str
    scale_m_per_px: float
    scale_samples: int
    walls: list[Wall]
    area_m2: float  # floor area enclosed by the plan (spaces + walls, outdoor spaces excluded)
    width_m: float
    depth_m: float
    notes: list[str] = field(default_factory=list)

    @property
    def aspect(self) -> float:
        return max(self.width_m, self.depth_m) / max(min(self.width_m, self.depth_m), 1e-9)


# ---------------------------------------------------------------- SVG parsing

_MATRIX = re.compile(r"matrix\(([^)]*)\)")
_METRIC = re.compile(r"([\d.]+)\s*m\s*x\s*([\d.]+)\s*m")
_IMPERIAL = re.compile(r"(\d+)'(\d+)\"\s*x\s*(\d+)'(\d+)\"")


def _parse_matrix(text: str | None) -> tuple[float, ...]:
    if not text:
        return (1, 0, 0, 1, 0, 0)
    m = _MATRIX.search(text)
    if not m:
        return (1, 0, 0, 1, 0, 0)
    vals = tuple(float(v) for v in re.split(r"[\s,]+", m.group(1).strip()) if v)
    return vals if len(vals) == 6 else (1, 0, 0, 1, 0, 0)


def _compose(p: tuple[float, ...], c: tuple[float, ...]) -> tuple[float, ...]:
    a, b, cc, d, e, f = p
    a2, b2, c2, d2, e2, f2 = c
    return (a * a2 + cc * b2, b * a2 + d * b2, a * c2 + cc * d2, b * c2 + d * d2, a * e2 + cc * f2 + e, b * e2 + d * f2 + f)


def _apply(m: tuple[float, ...], x: float, y: float) -> tuple[float, float]:
    a, b, c, d, e, f = m
    return a * x + c * y + e, b * x + d * y + f


def _points(poly: ET.Element, m: tuple[float, ...]) -> list[tuple[float, float]]:
    raw = [v for v in re.split(r"[\s,]+", (poly.get("points") or "").strip()) if v]
    pts = [_apply(m, float(raw[i]), float(raw[i + 1])) for i in range(0, len(raw) - 1, 2)]
    # drop the repeated closing points CubiCasa sometimes writes
    while len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-6:
        pts.pop()
    return pts


def _classes(el: ET.Element) -> list[str]:
    return (el.get("class") or "").split()


def _iter_with_matrix(el: ET.Element, m: tuple[float, ...]) -> Iterable[tuple[ET.Element, tuple[float, ...]]]:
    m2 = _compose(m, _parse_matrix(el.get("transform")))
    yield el, m2
    for child in el:
        yield from _iter_with_matrix(child, m2)


def _rect_axis(pts: list[tuple[float, float]]) -> tuple[tuple[float, float], tuple[float, float], float, float]:
    """Centreline endpoints, thickness and area of a wall polygon."""
    poly = Polygon(pts).buffer(0)
    mrr = poly.minimum_rotated_rectangle
    corners = list(mrr.exterior.coords)[:4]
    e1 = math.dist(corners[0], corners[1])
    e2 = math.dist(corners[1], corners[2])
    thickness = min(e1, e2)
    length = poly.area / thickness if thickness > 0 else max(e1, e2)
    # direction of the long side, through the polygon centroid
    if e1 >= e2:
        dx, dy = corners[1][0] - corners[0][0], corners[1][1] - corners[0][1]
    else:
        dx, dy = corners[2][0] - corners[1][0], corners[2][1] - corners[1][1]
    norm = math.hypot(dx, dy) or 1.0
    ux, uy = dx / norm, dy / norm
    cx, cy = poly.centroid.x, poly.centroid.y
    half = length / 2
    return (cx - ux * half, cy - uy * half), (cx + ux * half, cy + uy * half), thickness, poly.area


def _opening_length(pts: list[tuple[float, float]]) -> float:
    mrr = Polygon(pts).buffer(0).minimum_rotated_rectangle
    c = list(mrr.exterior.coords)[:4]
    return max(math.dist(c[0], c[1]), math.dist(c[1], c[2]))


def _label_scale(root: ET.Element) -> tuple[float | None, int]:
    """Median metres-per-pixel from room dimension labels paired with their dimension marks."""
    ratios: list[float] = []
    for el, _ in _iter_with_matrix(root, (1, 0, 0, 1, 0, 0)):
        if "Dimension" not in _classes(el) or "DimensionMark" in _classes(el):
            continue
        marks = [_parse_matrix(g.get("transform")) for g in el.iter() if "DimensionMark" in _classes(g)]
        texts = [t.text or "" for t in el.iter(f"{SVG_NS}text")]
        if len(marks) < 4:
            continue
        w_px = max(abs(mk[4]) for mk in marks)
        h_px = max(abs(mk[5]) for mk in marks)
        metres = None
        for text in texts:
            mm = _METRIC.search(text)
            if mm:
                metres = (float(mm.group(1)), float(mm.group(2)))
                break
            mi = _IMPERIAL.search(text)
            if mi:
                a, b, c, d = (int(v) for v in mi.groups())
                metres = (a * FT + b * IN, c * FT + d * IN)
        if not metres or w_px < 20 or h_px < 20:
            continue
        ratios.extend([metres[0] / w_px, metres[1] / h_px])
    if not ratios:
        return None, 0
    return statistics.median(ratios), len(ratios)


def parse_svg(path: Path, plan_id: str | None = None) -> Plan:
    root = ET.parse(path).getroot()
    n_floors = sum(1 for el in root.iter() if _classes(el)[:1] == ["Floor"])
    if n_floors > 1:
        raise ValueError(f"{path}: {n_floors} floors in one file; only single-floor plans are used")
    scale, samples = _label_scale(root)
    notes: list[str] = []
    if scale is None:
        raise ValueError(f"{path}: no dimension labels, so no metric scale")
    walls: list[Wall] = []
    spaces: list[Polygon] = []
    for el, m in _iter_with_matrix(root, (1, 0, 0, 1, 0, 0)):
        cls = _classes(el)
        if cls[:1] == ["Wall"]:
            poly = next((c for c in el if c.tag == f"{SVG_NS}polygon"), None)
            if poly is None:
                continue
            pts = _points(poly, m)
            if len(pts) < 3:
                continue
            (x1, y1), (x2, y2), thick, area = _rect_axis(pts)
            openings = 0.0
            for child, mc in (pair for sub in el for pair in _iter_with_matrix(sub, m)):
                ccls = _classes(child)
                if not ccls or ccls[0] not in ("Door", "Window"):
                    continue
                cpoly = next((c for c in child if c.tag == f"{SVG_NS}polygon"), None)
                if cpoly is not None:
                    openings += _opening_length(_points(cpoly, mc))
            walls.append(Wall(x1 * scale, y1 * scale, x2 * scale, y2 * scale, thick * scale,
                              external="External" in cls, openings_m=openings * scale))
            walls[-1].openings_m = min(walls[-1].openings_m, walls[-1].length)
        elif cls[:1] == ["Space"] and "Outdoor" not in cls:
            poly = next((c for c in el if c.tag == f"{SVG_NS}polygon"), None)
            if poly is not None:
                pts = _points(poly, m)
                if len(pts) >= 3:
                    spaces.append(Polygon([(x * scale, y * scale) for x, y in pts]).buffer(0))
    if not walls:
        raise ValueError(f"{path}: no walls")
    outline = unary_union(spaces + [_wall_band(w) for w in walls]).buffer(0.05).buffer(-0.05)
    area = outline.area
    xs = [v for w in walls for v in (w.x1, w.x2)]
    ys = [v for w in walls for v in (w.y1, w.y2)]
    width, depth = max(xs) - min(xs), max(ys) - min(ys)
    # normalise so the wall extents start at the origin
    x0, y0 = min(xs), min(ys)
    for w in walls:
        w.x1 -= x0; w.x2 -= x0; w.y1 -= y0; w.y2 -= y0
    return Plan(plan_id or path.parent.name, scale, samples, walls, area, width, depth, notes)


def _wall_band(w: Wall) -> Polygon:
    dx, dy = w.x2 - w.x1, w.y2 - w.y1
    n = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / n * w.thickness_m / 2, dx / n * w.thickness_m / 2
    return Polygon([(w.x1 + nx, w.y1 + ny), (w.x2 + nx, w.y2 + ny), (w.x2 - nx, w.y2 - ny), (w.x1 - nx, w.y1 - ny)])


# ---------------------------------------------------------------- wall statistics

def wall_stats(walls: list[Wall], floor_area_m2: float, front_opening_ratio: float | None) -> dict[str, Any]:
    """Directional wall lengths (net of door and window openings) and wall-area densities.

    A wall at angle t contributes L*|cos t| to the x direction and L*|sin t| to y.
    density = sum(L_dir * thickness) / floor area   (spec 4.5 step 3)
    """
    lx = ly = ax = ay = 0.0
    gx = gy = 0.0
    for w in walls:
        t = math.atan2(w.y2 - w.y1, w.x2 - w.x1)
        cx, sy = abs(math.cos(t)), abs(math.sin(t))
        lx += w.net_length * cx
        ly += w.net_length * sy
        gx += w.length * cx
        gy += w.length * sy
        ax += w.net_length * cx * w.thickness_m
        ay += w.net_length * sy * w.thickness_m
    return {
        "wall_length_x_m": round(lx, 3),
        "wall_length_y_m": round(ly, 3),
        "wall_density_x": round(ax / floor_area_m2, 6),
        "wall_density_y": round(ay / floor_area_m2, 6),
        "openings_front_ratio": None if front_opening_ratio is None else round(front_opening_ratio, 3),
        "gross_wall_length_x_m": round(gx, 3),
        "gross_wall_length_y_m": round(gy, 3),
    }


# ---------------------------------------------------------------- matching

def match_score(plan: Plan, target_area_m2: float, target_aspect: float) -> float:
    return abs(math.log(plan.area_m2 / target_area_m2)) + abs(math.log(plan.aspect / target_aspect))


def match_plan(plans: list[Plan], target_area_m2: float, width_m: float, depth_m: float) -> tuple[Plan, float]:
    aspect = max(width_m, depth_m) / max(min(width_m, depth_m), 1e-9)
    best = min(plans, key=lambda p: (match_score(p, target_area_m2, aspect), p.plan_id))
    return best, match_score(best, target_area_m2, aspect)


def place_plan(plan: Plan, width_m: float, depth_m: float) -> tuple[list[Wall], float, bool]:
    """Rotate the plan so its long side follows the footprint's long side, scale it uniformly to
    fit inside the width x depth rectangle centred on the origin (front edge at y = -depth/2),
    and return the placed walls, the fit scale and whether it was rotated. Thickness keeps the
    plan's metric value: a stretched plan does not get thicker walls."""
    rotate = (plan.width_m >= plan.depth_m) != (width_m >= depth_m)
    pw, pd = (plan.depth_m, plan.width_m) if rotate else (plan.width_m, plan.depth_m)
    s = min(width_m / pw, depth_m / pd)
    placed: list[Wall] = []
    for w in plan.walls:
        x1, y1, x2, y2 = (w.y1, w.x1, w.y2, w.x2) if rotate else (w.x1, w.y1, w.x2, w.y2)
        placed.append(Wall(x1 * s - pw * s / 2, y1 * s - pd * s / 2, x2 * s - pw * s / 2, y2 * s - pd * s / 2,
                           w.thickness_m, w.external, w.openings_m * s))
    return placed, s, rotate


# ---------------------------------------------------------------- typology

def garage_ground_floor(width_m: float, depth_m: float, ext_thickness_m: float, int_thickness_m: float) -> list[Wall]:
    """Soft-story ground floor: back and side walls, a front wall with 80 % openings (two end
    piers of 10 % each), and one stair core at the back centre. Frame: x along the street,
    street side at y = -depth/2."""
    hw, hd = width_m / 2, depth_m / 2
    pier = width_m * (1 - GARAGE_FRONT_OPENING_RATIO) / 2
    walls = [
        Wall(-hw, hd, hw, hd, ext_thickness_m, True),  # back
        Wall(-hw, -hd, -hw, hd, ext_thickness_m, True),  # left side
        Wall(hw, -hd, hw, hd, ext_thickness_m, True),  # right side
        Wall(-hw, -hd, -hw + pier, -hd, ext_thickness_m, True),  # front pier
        Wall(hw - pier, -hd, hw, -hd, ext_thickness_m, True),  # front pier
    ]
    cw, cd = min(STAIR_CORE_W_M, width_m * 0.5), min(STAIR_CORE_D_M, depth_m * 0.5)
    x0, y1 = -cw / 2, hd
    y0 = hd - cd
    walls += [
        Wall(x0, y0, x0 + cw, y0, int_thickness_m),
        Wall(x0, y0, x0, y1, int_thickness_m),
        Wall(x0 + cw, y0, x0 + cw, y1, int_thickness_m),
    ]
    return walls


# ---------------------------------------------------------------- multi-unit floors

def grids(k: int) -> list[tuple[int, int]]:
    """All (columns, rows) layouts with exactly k cells."""
    return [(c, k // c) for c in range(1, k + 1) if k % c == 0]


def tile_floor(pool: list[Plan], unit_area_m2: float, width_m: float, depth_m: float, k: int) -> dict[str, Any]:
    """Fill a width x depth floor with k matched unit plans.

    For every (columns, rows) layout with columns * rows = k, the best plan is matched to the
    unit area and to that cell's aspect ratio; the layout with the lowest match score wins.
    Odd columns are mirrored, the way flats mirror across a party wall. Each unit is scaled
    uniformly to fit its cell (spec 4.5 step 1 applied per unit)."""
    best: tuple[float, tuple[int, int], Plan] | None = None
    for cols, rows in grids(k):
        cw, cd = width_m / cols, depth_m / rows
        plan, score = match_plan(pool, unit_area_m2, cw, cd)
        if best is None or score < best[0] - 1e-12:
            best = (score, (cols, rows), plan)
    assert best is not None
    score, (cols, rows), plan = best
    cw, cd = width_m / cols, depth_m / rows
    unit_walls, fit, rotated = place_plan(plan, cw, cd)
    walls: list[Wall] = []
    for ci in range(cols):
        for ri in range(rows):
            ox = -width_m / 2 + cw * (ci + 0.5)
            oy = -depth_m / 2 + cd * (ri + 0.5)
            sign = -1.0 if ci % 2 else 1.0
            for w in unit_walls:
                walls.append(Wall(ox + sign * w.x1, oy + w.y1, ox + sign * w.x2, oy + w.y2,
                                  w.thickness_m, w.external, w.openings_m))
    return {"plan": plan, "walls": walls, "fit_scale": fit, "rotated": rotated, "score": score,
            "cols": cols, "rows": rows, "cell_w": cw, "cell_d": cd}
