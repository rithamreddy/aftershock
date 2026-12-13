"""AFTERSHOCK screening: ASCE 41 Tier 1 checklist + FEMA P-807-style weak-story analysis.

Built only from public records (assessor, LiDAR footprint, USGS design maps, CGS zones,
permits) and representative floor plans. It is a screening an engineer can check line by
line. It is not a structural safety assessment, not an engineer's evaluation and not a
retrofit design.

Units: SI inside, except P-807 wall strengths, which are lb per ft of wall as published.
"""

from __future__ import annotations

import json
import math
import os
from functools import lru_cache
from typing import Dict, List, Optional

from . import site_checks
from .physics import build_mass_matrix, build_stiffness_matrix, natural_periods_s

G = 9.80665
FT_PER_M = 3.28084
N_PER_LB = 4.44822
DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "apps", "web", "data")
# buildings built on request from public records (services/api/ondemand.py); not in git
ONDEMAND_DIR = os.path.abspath(os.environ.get("AFTERSHOCK_ONDEMAND_DIR") or
                               os.path.join(os.path.dirname(__file__), "..", "..", "data", "ondemand"))


def building_file(building_id: str) -> Optional[str]:
    """Path of a prepared building file, else of an on-demand one, else None."""
    for folder in (os.path.join(DATA_DIR, "buildings"), ONDEMAND_DIR):
        path = os.path.join(folder, f"{building_id}.json")
        if os.path.exists(path):
            return path
    return None

SEISMIC_WEIGHT_KPA = 2.0  # assumed, ~42 psf of floor area incl. walls and finishes
DRIFT_LIMIT_PCT = 4.0  # P-807 load-drift curves reach zero strength by 4% drift
MODEL_BETA = 0.5  # added dispersion: plans are representative, finishes assumed


def _interp(x: float, xs: List[float], ys: List[float]) -> float:
    if x <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return ys[-1]


# ---------------------------------------------------------------------------
# 1. Site demand (ASCE 41-13 sec. 2.4.1, site coefficients from ASCE 7-10 tables 11.4-1/2)
# ---------------------------------------------------------------------------

_SS_PTS = [0.25, 0.5, 0.75, 1.0, 1.25]
_S1_PTS = [0.1, 0.2, 0.3, 0.4, 0.5]
_FA = {"A": [0.8] * 5, "B": [1.0] * 5, "C": [1.2, 1.2, 1.1, 1.0, 1.0],
       "D": [1.6, 1.4, 1.2, 1.1, 1.0], "E": [2.5, 1.7, 1.2, 0.9, 0.9]}
_FV = {"A": [0.8] * 5, "B": [1.0] * 5, "C": [1.7, 1.6, 1.5, 1.4, 1.3],
       "D": [2.4, 2.0, 1.8, 1.6, 1.5], "E": [3.5, 3.2, 2.8, 2.4, 2.4]}


def site_demand(ss: float, s1: float, site_class: Optional[str]) -> Dict:
    """Mapped Ss/S1 (reference Site Class B) -> BSE-2N and BSE-1N spectra for the site."""
    assumed = site_class not in _FA
    sc = "D" if assumed else site_class  # ASCE 7 default when the class is not known
    fa, fv = _interp(ss, _SS_PTS, _FA[sc]), _interp(s1, _S1_PTS, _FV[sc])
    sxs, sx1 = fa * ss, fv * s1
    return {"ss_g": ss, "s1_g": s1, "site_class": sc, "site_class_assumed": assumed,
            "fa": round(fa, 3), "fv": round(fv, 3),
            "bse2n": {"sxs_g": sxs, "sx1_g": sx1},
            "bse1n": {"sxs_g": sxs * 2 / 3, "sx1_g": sx1 * 2 / 3}}


def spectral_accel(level: Dict, period_s: float) -> float:
    """ASCE 41-13 general response spectrum, 5% damping (long-period branch ignored)."""
    sxs, sx1 = level["sxs_g"], level["sx1_g"]
    ts = sx1 / sxs
    t0 = 0.2 * ts
    if period_s < t0:
        return sxs * (0.4 + 0.6 * period_s / t0)
    return sxs if period_s <= ts else sx1 / period_s


# ---------------------------------------------------------------------------
# 2. FEMA P-807 wall materials: load-drift curves (drift %, lb per ft of wall)
# ---------------------------------------------------------------------------

DRIFTS = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0]
MATERIALS = {
    "stucco": {"label": "Exterior stucco", "pts": [(0, 0), (0.5, 330), (1.0, 260), (1.5, 0)],
               "tier1_limit_plf": 100, "note": "FEMA P-807 load-drift table"},
    "horizontal_sheathing": {"label": "Horizontal wood sheathing",
                             "pts": [(0, 0), (1.0, 115), (2.0, 170), (4.0, 0)],
                             "tier1_limit_plf": 100, "note": "FEMA P-807 load-drift table"},
    "diagonal_sheathing": {"label": "Diagonal wood sheathing",
                           "pts": [(0, 0), (0.5, 430), (1.0, 685), (1.5, 910), (4.0, 0)],
                           "tier1_limit_plf": 700,
                           "note": "FEMA P-807 table to 1.5%; drop to zero at 4% assumed"},
    "plaster_wood_lath": {"label": "Plaster on wood lath",
                          "pts": [(0, 0), (0.5, 440), (1.0, 415), (1.5, 390), (4.0, 0)],
                          "tier1_limit_plf": 100,
                          "note": "FEMA P-807 table to 1.5%; drop to zero at 4% assumed"},
    "plaster_gypsum_lath": {"label": "Plaster on gypsum lath",
                            "pts": [(0, 0), (0.5, 400), (1.0, 300), (4.0, 0)],
                            "tier1_limit_plf": 100,
                            "note": "FEMA P-807 table to 1.0%; drop to zero at 4% assumed"},
    "gypsum_wallboard": {"label": "Gypsum wallboard", "pts": [(0, 0), (0.5, 210), (4.0, 0)],
                         "tier1_limit_plf": 100,
                         "note": "FEMA P-807 simplified strength 210 plf; curve shape assumed"},
    "plywood": {"label": "Plywood panel siding",
                "pts": [(0, 0), (0.5, 350), (1.0, 495), (2.0, 565), (3.0, 450), (4.0, 0)],
                "tier1_limit_plf": 1000, "note": "FEMA P-807 load-drift table"},
}


def plf(material: str, drift_pct: float) -> float:
    pts = MATERIALS[material]["pts"]
    return _interp(drift_pct, [p[0] for p in pts], [p[1] for p in pts])


def assumed_finishes(year_built: Optional[int]) -> Dict[str, str]:
    """Typical SF wall finishes by era (assumption until a site visit confirms them)."""
    y = year_built or 1920
    if y < 1950:
        return {"exterior": "stucco", "interior": "plaster_wood_lath"}
    if y < 1980:
        return {"exterior": "stucco", "interior": "gypsum_wallboard"}
    return {"exterior": "plywood", "interior": "gypsum_wallboard"}


def wall_direction(w: Dict) -> str:
    return "x" if abs(w["x2"] - w["x1"]) >= abs(w["y2"] - w["y1"]) else "y"


def wall_net_m(w: Dict) -> float:
    length = math.hypot(w["x2"] - w["x1"], w["y2"] - w["y1"])
    return max(0.0, length - (w.get("openings_m") or 0.0))


def wall_plf(w: Dict, finishes: Dict[str, str], drift_pct: float) -> float:
    """Both faces: exterior wall = exterior + interior finish; interior wall = 2 x interior."""
    inner = plf(finishes["interior"], drift_pct)
    return (plf(finishes["exterior"], drift_pct) if w.get("external") else inner) + inner


def story_backbone(walls: List[Dict], direction: str, finishes: Dict[str, str],
                   added_plywood_m: float = 0.0) -> List[float]:
    """Story shear strength (N) at each drift in DRIFTS, P-807 style: sum of wall length x plf."""
    out = []
    for d in DRIFTS:
        lb = sum(wall_net_m(w) * FT_PER_M * wall_plf(w, finishes, d)
                 for w in walls if wall_direction(w) == direction)
        lb += added_plywood_m * FT_PER_M * plf("plywood", d)
        out.append(lb * N_PER_LB)
    return out


# ---------------------------------------------------------------------------
# 3. Nonlinear shear-building response with degrading walls
# ---------------------------------------------------------------------------

def peak_story_drift_pct(masses: List[float], heights: List[float], backbones: List[List[float]],
                         ag_g: List[float], dt_rec: float, scale: float, omega1: float,
                         stop_pct: float = DRIFT_LIMIT_PCT) -> float:
    """Peak story drift (%) under scale x record. Stops once any story passes stop_pct.

    shortcut: origin-oriented pinched hysteresis + P-delta, not the SAWS model P-807 used;
    upgrade to a SAWS/CASHEW spring if results go to an engineer for design.
    """
    n = len(masses)
    xs = [[d / 100.0 * h for d in DRIFTS] for h in heights]
    k0 = [bb[1] / x[1] for bb, x in zip(backbones, xs)]
    peak_x = [x[bb.index(max(bb))] for bb, x in zip(backbones, xs)]
    w_above = [G * sum(masses[i:]) for i in range(n)]
    c = [2 * 0.05 * omega1 * m for m in masses]  # 5% mass-proportional damping
    sub = max(1, int(math.ceil(dt_rec / 0.004)))
    dt = dt_rec / sub
    u, v = [0.0] * n, [0.0] * n
    f, umax = [0.0] * n, [0.0] * n
    du_prev = [0.0] * n
    peak = 0.0
    for a0, a1 in zip(ag_g, ag_g[1:] + ag_g[-1:]):
        for s in range(sub):
            ag = (a0 + (a1 - a0) * s / sub) * scale * G  # linear between samples
            story = []
            for i in range(n):
                du = u[i] - (u[i - 1] if i else 0.0)
                umax[i] = max(umax[i], abs(du))
                cap = _interp(abs(du), xs[i], backbones[i])
                if umax[i] > peak_x[i]:
                    cap = min(cap, _interp(umax[i], xs[i], backbones[i]))
                f[i] = max(-cap, min(cap, f[i] + k0[i] * (du - du_prev[i])))
                du_prev[i] = du
                story.append(f[i] - w_above[i] * du / heights[i])  # P-delta
                peak = max(peak, abs(du) / heights[i] * 100.0)
            if peak > stop_pct:
                return peak
            for j in range(n):
                r = story[j] - (story[j + 1] if j + 1 < n else 0.0)
                v[j] += (-masses[j] * ag - c[j] * v[j] - r) / masses[j] * dt
            for j in range(n):
                u[j] += v[j] * dt
    return peak


def elastic_sa_g(ag_g: List[float], dt_rec: float, period_s: float, zeta: float = 0.05) -> float:
    """Pseudo-spectral acceleration (g) of a 5%-damped elastic oscillator."""
    w = 2 * math.pi / period_s
    sub = max(1, int(math.ceil(dt_rec / (period_s / 50))))
    dt = dt_rec / sub
    u = v = peak = 0.0
    for a0, a1 in zip(ag_g, ag_g[1:] + ag_g[-1:]):
        for s in range(sub):
            a = a0 + (a1 - a0) * s / sub  # linear between samples
            v += (-a - 2 * zeta * w * v - w * w * u) * dt
            u += v * dt
            peak = max(peak, abs(u))
    return w * w * peak


def capacity_sa_g(model: Dict, rec: Dict, sa_max: float = 6.0) -> Optional[float]:
    """Lowest Sa(T1) at which the record pushes a story past the drift limit (IDA hunt + bisection)."""
    def exceeds(sa: float) -> bool:
        return peak_story_drift_pct(model["masses"], model["heights"], model["backbones"],
                                    rec["accel"], rec["dt"], sa / rec["sa_t1"],
                                    model["omega1"]) > DRIFT_LIMIT_PCT
    lo, sa = 0.0, 0.1
    while sa <= sa_max:
        if exceeds(sa):
            hi = sa
            for _ in range(5):
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if exceeds(mid) else (mid, hi)
            return hi
        lo, sa = sa, sa * 1.4
    return None


def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


@lru_cache(maxsize=1)
def load_records() -> tuple:
    folder = os.path.join(DATA_DIR, "ground_motions")
    out = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".json"):
            with open(os.path.join(folder, name)) as fh:
                g = json.load(fh)
            out.append({"id": g["id"], "event": g["event"], "station": g["station"],
                        "source_url": g["source_url"], "dt": float(g["dt_s"]),
                        "accel": [float(a) for a in g["accel"]]})
    return tuple(out)


def weak_story_analysis(walls_by_story: List[List[Dict]], masses: List[float],
                        heights: List[float], finishes: Dict[str, str], demand: Dict,
                        added_plywood_m: float = 0.0) -> Dict:
    """P-807-style analysis in both plan directions; the governing one has the higher P."""
    dirs = {}
    for d in ("x", "y"):
        bbs = [story_backbone(w, d, finishes, added_plywood_m if i == 0 else 0.0)
               for i, w in enumerate(walls_by_story)]
        if any(bb[1] <= 0 for bb in bbs):
            dirs[d] = {"direction": d, "note": "a story has no walls in this direction"}
            continue
        k0 = [bb[1] / (0.005 * h) for bb, h in zip(bbs, heights)]
        t1 = max(natural_periods_s(build_mass_matrix(masses),
                                   build_stiffness_matrix(len(masses), k0)))
        model = {"masses": masses, "heights": heights, "backbones": bbs,
                 "omega1": 2 * math.pi / t1}
        recs = []
        for r in load_records():
            r = dict(r, sa_t1=elastic_sa_g(r["accel"], r["dt"], t1))
            cap = capacity_sa_g(model, r)
            recs.append({"id": r["id"], "event": r["event"], "station": r["station"],
                         "source_url": r["source_url"],
                         "capacity_sa_g": round(cap, 3) if cap else None,
                         "censored": cap is None})
        caps = [math.log(r["capacity_sa_g"] or 6.0) for r in recs]
        mu = sum(caps) / len(caps)
        b_rec = math.sqrt(sum((c - mu) ** 2 for c in caps) / (len(caps) - 1)) if len(caps) > 1 else 0.0
        beta = math.sqrt(b_rec ** 2 + MODEL_BETA ** 2)
        median = math.exp(mu)
        weight = G * sum(masses)
        levels = {}
        for lvl in ("bse1n", "bse2n"):
            sa = spectral_accel(demand[lvl], t1)
            levels[lvl] = {"sa_g": round(sa, 3),
                           "p_exceed": round(_phi(math.log(sa / median) / beta), 3),
                           "capacity_ratio": round(median / sa, 2)}
        dirs[d] = {
            "direction": d, "period_s": round(t1, 3),
            "stories": [{"story": i + 1,
                         "peak_strength_kN": round(max(bb) / 1000, 1),
                         "peak_strength_over_weight": round(max(bb) / weight, 3),
                         "drift_at_peak_pct": DRIFTS[bb.index(max(bb))],
                         "initial_stiffness_kN_per_mm": round(k / 1e6, 2)}
                        for i, (bb, k) in enumerate(zip(bbs, k0))],
            "records": recs, "median_capacity_sa_g": round(median, 3),
            "beta_records": round(b_rec, 3), "beta_total": round(beta, 3),
            "levels": levels,
        }
    scored = [v for v in dirs.values() if "levels" in v]
    gov = max(scored, key=lambda v: v["levels"]["bse2n"]["p_exceed"]) if scored else None
    return {"governing_direction": gov["direction"] if gov else None,
            "directions": dirs, "drift_limit_pct": DRIFT_LIMIT_PCT,
            "added_plywood_m": added_plywood_m}


# ---------------------------------------------------------------------------
# 4. ASCE 41 Tier 1 checklist (W1a: multi-unit, multi-story wood frame; Life Safety)
# ---------------------------------------------------------------------------

def _item(group, item, requirement, status, evidence, basis):
    return {"group": group, "item": item, "requirement": requirement,
            "status": status, "evidence": evidence, "basis": basis}


def _mid(w: Dict, direction: str) -> float:
    """Plan position of a wall line: y for x-direction walls, x for y-direction walls."""
    return (w["y1"] + w["y2"]) / 2 if direction == "x" else (w["x1"] + w["x2"]) / 2


def _cr_offset(walls: List[Dict], direction: str, finishes: Dict, span_m: float) -> float:
    """Offset of the center of rigidity from the footprint centroid, as a share of the plan span."""
    k = [(wall_net_m(w) * wall_plf(w, finishes, 0.5), _mid(w, direction))
         for w in walls if wall_direction(w) == direction]
    total = sum(a for a, _ in k)
    return abs(sum(a * p for a, p in k) / total) / span_m if total else 1.0


def _wall_lines(walls: List[Dict], direction: str) -> int:
    pos = {round(_mid(w, direction)) for w in walls
           if wall_direction(w) == direction and wall_net_m(w) >= 1.0}
    return len(pos)


def tier1_checklist(f: Dict, walls_by_story: List[List[Dict]], heights: List[float],
                    weights_N: List[float], finishes: Dict, demand: Dict,
                    added_plywood_m: float) -> Dict:
    stories = len(walls_by_story)
    hn_ft = sum(heights) * FT_PER_M
    t_emp = 0.020 * hn_ft ** 0.75  # ASCE 41 empirical period, wood
    sa = spectral_accel(demand["bse1n"], t_emp)
    c_factor = 1.0 if stories >= 3 else (1.1 if stories == 2 else 1.3)
    base_shear = c_factor * sa * sum(weights_N)
    z = [sum(heights[:i + 1]) for i in range(stories)]
    wz = [w * zi for w, zi in zip(weights_N, z)]
    story_shear = [base_shear * sum(wz[i:]) / sum(wz) for i in range(stories)]
    plans = "representative floor plan (not this building's drawings)"
    items = []

    def bb(i, d):
        return story_backbone(walls_by_story[i], d, finishes, added_plywood_m if i == 0 else 0.0)

    # Weak story / soft story (strength and stiffness from the P-807 curves)
    for name, metric, rule in (
        ("Weak story", lambda i, d: max(bb(i, d)), "strength >= 80% of the story above"),
        ("Soft story", lambda i, d: bb(i, d)[1] / heights[i],
         "stiffness >= 70% of the story above and >= 80% of the average of the 3 above"),
    ):
        worst = (1e9, 0.0, "")  # (score, ratio to story above, where); score >= 1 passes
        for d in ("x", "y"):
            vals = [metric(i, d) for i in range(stories)]
            for i in range(stories - 1):
                ratio = vals[i] / vals[i + 1] if vals[i + 1] else 1e9
                if name == "Weak story":
                    score = ratio / 0.8
                else:
                    avg3 = sum(vals[i + 1:i + 4]) / len(vals[i + 1:i + 4])
                    score = min(ratio / 0.7, vals[i] / avg3 / 0.8 if avg3 else 1e9)
                worst = min(worst, (score, ratio, f"story {i + 1}, {d}-direction"))
        items.append(_item("Basic configuration", name, rule, "C" if worst[0] >= 1 else "NC",
                           "representative" if stories > 1 else "derived",
                           (f"{worst[2]} has {worst[1]:.0%} of the story above" if stories > 1
                            else "Single story") + f"; walls from {plans}"))

    items.append(_item("Basic configuration", "Geometry",
                       "No change in horizontal dimension > 30% between stories", "C", "derived",
                       "One LiDAR footprint for all floors; setbacks would need a site check"))
    items.append(_item("Basic configuration", "Mass",
                       "No change in effective mass > 50% between stories", "U",
                       "needs_site_check", "Floor weights assumed equal"))

    lf = f.get("local_frame", {}).get("value") or {}
    span = {"x": lf.get("depth_m"), "y": lf.get("width_m")}
    torsion = None
    if span["x"] and span["y"]:
        worst = max((_cr_offset(walls_by_story[i], d, finishes, span[d]), i, d)
                    for i in range(stories) for d in ("x", "y"))
        items.append(_item("Basic configuration", "Torsion",
                           "Center of rigidity within 20% of the plan dimension from the center of mass",
                           "C" if worst[0] <= 0.2 else "NC", "representative",
                           f"Largest offset {worst[0]:.0%} at story {worst[1] + 1} "
                           f"({worst[2]}-direction walls); mass center taken at the footprint centroid"))
        torsion = {"offset": worst[0], "story": worst[1] + 1, "direction": worst[2]}

    def zone(field, name, rule):
        v = (f.get(field) or {}).get("value")
        status = "U" if v is None else ("NC" if v else "C")
        items.append(_item("Geologic site hazards", name, rule, status,
                           "documented" if v is not None else "needs_site_check",
                           "CGS mapped hazard zone screen, not a geotechnical study"
                           if v is not None else "No zone data"))

    zone("liquefaction_zone", "Liquefaction", "No liquefaction-susceptible soils under the building")
    zone("landslide_zone", "Slope failure", "Site not at risk of slope failure")
    fault = (f.get("nearest_fault") or {}).get("value") or {}
    if fault.get("distance_km") is not None:
        items.append(_item("Geologic site hazards", "Surface fault rupture",
                           "No surface fault rupture expected at the site",
                           "C" if fault["distance_km"] > 1.0 else "U", "derived",
                           f"{fault['distance_km']} km to the {fault.get('name', 'nearest')} fault "
                           "trace (USGS 2023 NSHM); not an Alquist-Priolo study"))
    if lf.get("width_m") and lf.get("depth_m"):
        ratio = min(lf["width_m"], lf["depth_m"]) / sum(heights)
        items.append(_item("Foundation", "Overturning",
                           "Least base dimension / height > 0.6 Sa",
                           "C" if ratio > 0.6 * sa else "NC", "derived",
                           f"{ratio:.2f} vs {0.6 * sa:.2f} (Sa {sa:.2f} g)"))

    lines = min(_wall_lines(walls_by_story[i], d) for i in range(stories) for d in ("x", "y"))
    items.append(_item("Seismic-force-resisting system", "Redundancy",
                       "At least 2 lines of shear walls in each direction",
                       "C" if lines >= 2 else "NC", "representative",
                       f"Fewest wall lines in any story and direction: {lines}"))

    worst_v, where_v = 0.0, ""
    for i in range(stories):
        for d in ("x", "y"):
            length_ft = sum(wall_net_m(w) for w in walls_by_story[i] if wall_direction(w) == d) * FT_PER_M
            length_ft += (added_plywood_m * FT_PER_M) if i == 0 else 0.0
            v = story_shear[i] / N_PER_LB / (2.0 * length_ft) if length_ft else 1e9  # Ms = 2.0 (LS)
            if v > worst_v:
                worst_v, where_v = v, f"story {i + 1}, {d}-direction"
    # the strongest finish is the lateral system the limit applies to (plywood over gypsum, etc.)
    limit = max(MATERIALS[finishes["exterior"]]["tier1_limit_plf"],
                MATERIALS[finishes["interior"]]["tier1_limit_plf"])
    items.append(_item("Seismic-force-resisting system", "Shear stress check",
                       f"Quick-check wall shear below {limit} lb/ft for the wall finishes",
                       "C" if worst_v < limit else "NC", "representative",
                       f"{worst_v:.0f} lb/ft at {where_v}: V = C Sa W = {c_factor} x {sa:.2f} g x "
                       f"{sum(weights_N) / 1000:.0f} kN, Ms = 2.0, BSE-1N used as an upper bound for BSE-1E"))

    era = f"finishes assumed from year built ({(f.get('year_built') or {}).get('value')})"
    items.append(_item("Seismic-force-resisting system", "Stucco (exterior plaster) shear walls",
                       "Multi-story buildings do not rely on exterior stucco as the main lateral system",
                       "NC" if stories > 1 and finishes["exterior"] == "stucco" else "C", "assumed", era))
    items.append(_item("Seismic-force-resisting system", "Gypsum wallboard or plaster shear walls",
                       "Interior plaster or gypsum not used as shear walls above one story",
                       "NC" if stories > 1 and finishes["exterior"] != "plywood" else "C", "assumed", era))

    h1 = heights[0]
    narrow = sum(wall_net_m(w) for w in walls_by_story[0] if 0 < wall_net_m(w) < h1 / 2)
    items.append(_item("Seismic-force-resisting system", "Narrow wood shear walls",
                       "No shear walls taller than twice their length",
                       "NC" if narrow > 0 else "C", "representative",
                       f"Story 1: {narrow:.1f} m of wall in piers shorter than {h1 / 2:.1f} m"))

    retro = (f.get("retrofit_status") or {}).get("value")
    plans1 = (f.get("floor_plans") or {}).get("value") or [{}]
    open_ratio = plans1[0].get("openings_front_ratio") or 0.0
    if retro == "completed":
        status, ev, basis = "C", "documented", "Permit records show completed soft-story work; design not reviewed"
    elif added_plywood_m:
        status, ev, basis = "C", "assumed", f"What-if: {added_plywood_m:g} m of plywood wall added at story 1"
    else:
        status = "NC" if open_ratio >= 0.5 else "C"
        ev, basis = "representative", f"Street wall {open_ratio:.0%} open at story 1, no seismic permit found"
    items.append(_item("Seismic-force-resisting system", "Openings",
                       "Walls with garage doors or large openings are braced with plywood or tied to adjacent walls",
                       status, ev, basis))

    # items public data can settle (services/api/site_checks.py); None leaves the item Unknown
    fv = lambda k: (f.get(k) or {}).get("value")
    permits = fv("seismic_permits") or []
    public = {"Adjacent buildings": site_checks.adjacent_buildings(fv("footprint"), fv("height_m"), fv("block_lot")),
              "Hillside site": site_checks.hillside_site(fv("footprint")),
              "Wood sills": site_checks.wood_sills(permits),
              "Cripple walls": site_checks.cripple_walls(permits)}
    for group, name, rule in (
        ("Basic configuration", "Load path", "Complete load path from roof to foundation"),
        ("Basic configuration", "Adjacent buildings", "Gap to neighbors > 4% of height (pounding)"),
        ("Basic configuration", "Mezzanines", "Mezzanines braced independently or tied in"),
        ("Basic configuration", "Vertical irregularities", "Shear walls continuous to the foundation"),
        ("Basic configuration", "Deterioration of wood", "No decay, splitting or insect damage"),
        ("Seismic-force-resisting system", "Walls connected through floors",
         "Shear walls tied together between stories"),
        ("Seismic-force-resisting system", "Hillside site", "Short-side walls on a hillside are braced"),
        ("Seismic-force-resisting system", "Cripple walls", "Cripple walls are sheathed"),
        ("Connections", "Wood sills", "Sills bolted to the foundation"),
        ("Connections", "Wood posts", "Posts positively tied to the foundation"),
        ("Connections", "Girder/column connection", "Positive connection between girders and posts"),
    ):
        found = public.get(name)
        items.append(_item(group, name, rule, *(found or ("U", "needs_site_check", "Not visible in public records"))))

    # only items public data can settle are shown; site-visit-only items are left out entirely
    items = [i for i in items if i["status"] != "U"]
    counts = {s: sum(1 for i in items if i["status"] == s) for s in ("C", "NC", "U")}
    return {"standard": "ASCE 41-17 Tier 1 checklist, W1a building type, Life Safety (screening)",
            "period_s": round(t_emp, 3), "sa_g": round(sa, 3), "c_factor": c_factor,
            "base_shear_kN": round(base_shear / 1000, 1), "counts": counts, "items": items,
            "shear_check": {"v_plf": round(worst_v), "limit_plf": limit, "where": where_v},
            "torsion": torsion}


# ---------------------------------------------------------------------------
# 5. Plain-language weaknesses and next steps
# ---------------------------------------------------------------------------

WHAT_IF_PLYWOOD_M = 40.0


def _story1_ratio(ws: Dict) -> Optional[Dict]:
    """Weakest story-1 / story-2 strength ratio over both directions."""
    best = None
    for d in ws["directions"].values():
        st = d.get("stories") or []
        if len(st) > 1 and st[1]["peak_strength_kN"]:
            r = st[0]["peak_strength_kN"] / st[1]["peak_strength_kN"]
            if best is None or r < best["ratio"]:
                best = {"ratio": r, "direction": d["direction"]}
    return best


def findings(out: Dict, f: Dict, what_if: Optional[Dict]) -> Dict:
    """Weaknesses (worst first) and next steps, each traceable to a check above."""
    val = lambda k: (f.get(k) or {}).get("value")
    nc = {i["item"]: i for i in out["tier1"]["items"] if i["status"] == "NC"}
    unknown = [i["item"] for i in out["tier1"]["items"] if i["status"] == "U"]
    ws = out["weak_story"]
    gov = ws["directions"].get(ws["governing_direction"] or "", {})
    ratio = _story1_ratio(ws)
    year = val("year_built")
    weak = []

    def add(key, title, detail, severity, check, figure=""):  # figure: the one number shown beside the title
        weak.append({"id": key, "title": title, "detail": detail, "severity": severity, "check": check, "figure": figure})

    if "Weak story" in nc or "Soft story" in nc:
        add("weak_ground_floor", "Weak, flexible ground floor",
            f"The ground floor has {ratio['ratio']:.0%} of the wall strength of the floor above "
            f"({ratio['direction']}-direction). ASCE 41 asks for at least 80%.", "major",
            "ASCE 41 Tier 1: weak story, soft story", f"{ratio['ratio']:.0%}")
    if "Openings" in nc:
        opening = ((val("floor_plans") or [{}])[0].get("openings_front_ratio") or 0)
        add("open_front", "Open garage front",
            f"The street wall is {opening:.0%} open at the ground floor and no seismic permit is on file.",
            "major", "ASCE 41 Tier 1: openings", f"{opening:.0%}")
    lv = gov.get("levels", {}).get("bse1n")
    retrofitted = val("retrofit_status") == "completed"
    if lv and lv["p_exceed"] >= 0.5 and (year or 0) < 1978 and not retrofitted:  # P-807 scope
        add("large_drift", "Large sway expected in design-level shaking",
            f"Scaled to this site's design shaking ({lv['sa_g']:.2f} g), three recorded earthquakes give a "
            f"{lv['p_exceed']:.0%} chance that a story leans past {ws['drift_limit_pct']:g}% "
            f"(about {ws['drift_limit_pct'] / 100 * out['inputs']['story_height_m'] * 100:.0f} cm).",
            "major" if lv["p_exceed"] >= 0.8 else "moderate", "FEMA P-807 weak-story analysis",
            f"{lv['p_exceed']:.0%}")
    if "Shear stress check" in nc:
        sc = out["tier1"]["shear_check"]
        add("overloaded_walls", "Walls carry far more force than they are rated for",
            f"The ASCE 41 quick check puts {sc['v_plf']:,} lb on each foot of wall ({sc['where']}). "
            f"The limit for these wall finishes is {sc['limit_plf']:,} lb/ft.", "moderate",
            "ASCE 41 Tier 1: shear stress check", f"{sc['v_plf']:,}")
    if "Torsion" in nc:
        tq = out["tier1"]["torsion"]
        add("twist", "Building can twist as it sways",
            f"On story {tq['story']} the walls' center of stiffness sits {tq['offset']:.0%} of the plan "
            "away from the center of the floor (limit 20%), so the floor rotates as it sways.",
            "moderate", "ASCE 41 Tier 1: torsion", f"{tq['offset']:.0%}")
    if "Stucco (exterior plaster) shear walls" in nc or "Gypsum wallboard or plaster shear walls" in nc:
        add("brittle_finishes", "Old wall finishes hold the building up",
            f"Built in {year}, the walls are likely {out['inputs']['finishes']['exterior'].lower()} and "
            f"{out['inputs']['finishes']['interior'].lower()}. FEMA P-807 tests show these lose most "
            "of their strength past 1-2% drift.", "moderate", "ASCE 41 Tier 1: stucco, plaster walls",
            str(year or ""))
    for item, title in (("Liquefaction", "Liquefaction hazard zone"), ("Slope failure", "Landslide hazard zone")):
        if item in nc:
            add(item.lower().replace(" ", "_"), title,
                f"The site is inside a state-mapped {item.lower()} zone (CGS).", "major", f"ASCE 41 Tier 1: {item.lower()}")
    if "Narrow wood shear walls" in nc:
        add("narrow_walls", "Narrow wall piers", nc["Narrow wood shear walls"]["basis"] + ".", "minor",
            "ASCE 41 Tier 1: narrow wood shear walls")
    if "Overturning" in nc:
        add("overturning", "Tall for its footprint", nc["Overturning"]["basis"] + ".", "moderate",
            "ASCE 41 Tier 1: overturning")
    if "Redundancy" in nc:
        add("redundancy", "Few lines of walls", nc["Redundancy"]["basis"] + ".", "moderate",
            "ASCE 41 Tier 1: redundancy")
    if retrofitted:
        for w in weak:
            if w["id"] == "weak_ground_floor":
                w.update(title="Retrofit not counted in the wall model", severity="moderate",
                         detail=f"Without the permitted retrofit, the ground floor has {ratio['ratio']:.0%} of the "
                                "wall strength of the floor above. Its drawings would show how much the retrofit added.")
    rank = {"major": 0, "moderate": 1, "minor": 2}
    weak.sort(key=lambda w: rank[w["severity"]])

    ids = {w["id"] for w in weak}
    act = []

    def step(who, title, detail, because):
        act.append({"who": who, "title": title, "detail": detail, "because": because})

    if ids:
        step("Engineer", "Get an ASCE 41 evaluation, starting with the ground floor",
             "A licensed structural engineer can confirm or rule out each weakness listed here.",
             [w["id"] for w in weak if w["severity"] == "major"] or [weak[0]["id"]])
    if val("soft_story_listed") and val("retrofit_status") != "completed":
        step("Owner", "Check the city soft-story program status",
             f"San Francisco lists this building in its Mandatory Soft Story Program as "
             f"\"{val('soft_story_status') or 'listed'}\" (tier {val('soft_story_tier') or '?'}).",
             ["weak_ground_floor"] if "weak_ground_floor" in ids else [])
    if what_if and ratio and val("retrofit_status") != "completed" and ("weak_ground_floor" in ids or "open_front" in ids):
        r2 = _story1_ratio(what_if)
        g2 = what_if["directions"].get(what_if["governing_direction"] or "", {}).get("levels", {}).get("bse1n")
        step("Engineer", "Price out strengthening the ground floor",
             f"In this model, {WHAT_IF_PLYWOOD_M:g} m of added plywood wall raises the ground floor from "
             f"{ratio['ratio']:.0%} to {r2['ratio']:.0%} of the floor above"
             + (f" and lowers the chance of passing {ws['drift_limit_pct']:g}% drift at design shaking "
                f"from {lv['p_exceed']:.0%} to {g2['p_exceed']:.0%}" if lv and g2 else "")
             + ". An engineer sizes the real design.", ["weak_ground_floor", "open_front"])
    if val("retrofit_status") == "completed":
        step("Owner", "Pull the retrofit drawings from the permit file",
             "The completed retrofit is not in this model. Its drawings would let the model include the new walls.",
             [])
    if "liquefaction" in ids or "slope_failure" in ids:
        step("Engineer", "Order a geotechnical report",
             "A soil study shows how the ground under the building would behave.", [w for w in ("liquefaction", "slope_failure") if w in ids])
    step("Owner", "Request the building's drawings from SF DBI",
         "The wall layout here is a representative stand-in. Real drawings would replace it and firm up every number.",
         [])
    if unknown:
        step("Inspector", f"Site visit to settle {len(unknown)} unknown checklist items",
             "Public records cannot show: " + ", ".join(i.lower() for i in unknown[:6])
             + (f" and {len(unknown) - 6} more" if len(unknown) > 6 else "") + ".", [])
    return {"weaknesses": weak, "actions": act}


# ---------------------------------------------------------------------------
# 6. Building entry point
# ---------------------------------------------------------------------------

WOOD_TYPES = {"W1", "W1A", "W2"}


@lru_cache(maxsize=64)
def assess_building(building_id: str, added_plywood_m: float = 0.0) -> Dict:
    path = building_file(building_id)
    if not path:
        raise FileNotFoundError(building_id)
    with open(path) as fh:
        b = json.load(fh)
    f = b["fields"]
    val = lambda k: (f.get(k) or {}).get("value")
    mce = val("mcer_bse2n") or {}
    demand = site_demand(mce["ss_g"], mce["s1_g"], val("site_class"))
    out = {"building_id": building_id, "address": b.get("address"),
           "scope": ("Screening from public records and representative floor plans. "
                     "It is not a structural safety assessment and does not replace "
                     "an engineer's evaluation of the actual building."),
           "demand": {**demand, "source": "USGS design maps (ASCE 41-13 BSE-2N), "
                      "site coefficients from ASCE 7-10 tables 11.4-1 and 11.4-2"}}
    system = (val("structural_system") or "").upper()
    out["facts"] = {k: val(k) for k in ("stories", "year_built", "structural_system",
                                         "soft_story_status", "retrofit_status")}
    out["history"] = site_checks.building_history(val("block_lot"))  # context only, not scored
    if system not in WOOD_TYPES:
        out["applicable"] = False
        out["note"] = f"Structural system {system or 'unknown'}: FEMA P-807 and the W1a checklist cover wood frames only."
        out["weaknesses"] = []
        out["actions"] = [
            {"who": "Engineer", "title": "Get an ASCE 41 evaluation for this building type",
             "detail": f"An engineer can run the ASCE 41 Tier 1 checklist for {system or 'this'} buildings, "
                       "which this screening does not cover.", "because": []},
            {"who": "Owner", "title": "Request the building's drawings from SF DBI",
             "detail": "Drawings let an engineer check the actual structure.", "because": []},
        ]
        return out

    plans = val("floor_plans") or []
    walls_by_story = [p["walls"] for p in sorted(plans, key=lambda p: p["story"])]
    stories = len(walls_by_story)
    height = val("height_m") or 3.0 * stories
    heights = [height / stories] * stories
    lf = val("local_frame") or {}
    area = (val("floor_area_m2") or 0) / stories or lf.get("footprint_area_m2") or 100.0
    masses = [area * SEISMIC_WEIGHT_KPA * 1000 / G] * stories
    finishes = assumed_finishes(val("year_built"))

    out["applicable"] = True
    out["inputs"] = {
        "stories": stories, "story_height_m": round(heights[0], 2),
        "floor_area_per_story_m2": round(area, 1),
        "seismic_weight_kN_per_story": round(masses[0] * G / 1000, 1),
        "finishes": {k: MATERIALS[v]["label"] for k, v in finishes.items()},
        "evidence": {"story_height": "derived (LiDAR height / stories)",
                     "floor_area": "derived (assessor area / stories)",
                     "seismic_weight": f"assumed ({SEISMIC_WEIGHT_KPA} kPa)",
                     "finishes": "assumed from year built",
                     "walls": "representative floor plans"},
        "materials": {k: {"label": m["label"], "curve_pct_plf": m["pts"], "source": m["note"]}
                      for k, m in MATERIALS.items() if k in finishes.values() or
                      (k == "plywood" and added_plywood_m)},
    }
    out["weak_story"] = weak_story_analysis(walls_by_story, masses, heights, finishes, demand,
                                            added_plywood_m)
    if (val("year_built") or 0) >= 1978:
        out["weak_story"]["note"] = ("FEMA P-807 is written for pre-1978 wood buildings. This result "
                                     "is for comparison only: it uses P-807 plywood siding strengths, "
                                     "which are lower than engineered shear walls.")
    out["tier1"] = tier1_checklist(f, walls_by_story, heights, [m * G for m in masses], finishes,
                                   demand, added_plywood_m)
    what_if = None
    if not added_plywood_m:
        what_if = weak_story_analysis(walls_by_story, masses, heights, finishes, demand, WHAT_IF_PLYWOOD_M)
    out.update(findings(out, f, what_if))
    if val("retrofit_status") == "completed":
        out["retrofit_note"] = ("Permit records show completed soft-story work. Its design is not in "
                                "the data, so the walls above do not include it; use the added-plywood "
                                "input to approximate it.")
    return out
