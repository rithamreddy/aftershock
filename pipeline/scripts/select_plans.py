"""Choose the committed CubiCasa5K subset (spec 4.5: at most 40 model.svg files).

    uv run python scripts/select_plans.py --svgs <folder of <set>__<id>.svg> \
        --survey <survey.jsonl from survey_plans.py> --buildings ../apps/web/data/buildings

1. Quality filter: one floor per file; metric scale from at least 8 dimension labels and within
   0.5 % of 1 cm/px (the scale every good plan has); wall thickness 0.05-0.8 m; at least 3
   external walls; 20-250 m2.
2. For every building and every units-per-floor grid the matcher tries, the best match in the
   whole filtered set is kept. So matching against the subset returns the same plan as matching
   against all of CubiCasa5K.
3. The three plans hand-checked in tests/test_floorplans.py are kept.
4. The rest, up to 40, are spread over area and aspect bins (most dimension labels first) so an
   engineer-chosen building or a story-count override still finds a close plan.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path

from aftershock_pipeline import CUBICASA_DIR
from aftershock_pipeline.build import UNITS_PER_FLOOR_MAX
from aftershock_pipeline.sources.floorplans import grids

HAND_CHECKED = ["1245", "1318", "3858"]
LIMIT = 40


def good(r: dict) -> bool:
    return (r.get("ok") and r["floors"] == 1 and abs(r["scale"] - 0.01) <= 0.00005 and r["samples"] >= 8
            and r["thick_min"] >= 0.05 and r["thick_max"] <= 0.8 and r["external"] >= 3 and 20 <= r["area"] <= 250)


def score(r: dict, area: float, aspect: float) -> float:
    return abs(math.log(r["area"] / area)) + abs(math.log(r["aspect"] / aspect))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--svgs", required=True)
    ap.add_argument("--survey", required=True)
    ap.add_argument("--buildings", required=True)
    args = ap.parse_args()

    pool = [r for r in map(json.loads, Path(args.survey).read_text().splitlines()) if good(r)]
    by_id = {r["file"].split("__")[1].removesuffix(".svg"): r for r in pool}
    chosen: dict[str, str] = {}
    for pid in HAND_CHECKED:
        chosen[pid] = "hand-checked parser fixture (tests/test_floorplans.py)"

    for path in sorted(Path(args.buildings).glob("sf-*.json")):
        b = json.loads(path.read_text())
        f = b["fields"]
        frame = f["local_frame"]["value"]
        stories = f["stories"]["value"] or 1
        area = (f["floor_area_m2"]["value"] / stories) if f["floor_area_m2"]["value"] else frame["footprint_area_m2"]
        k = max(1, min(UNITS_PER_FLOOR_MAX, round((f["units"]["value"] or stories) / stories)))
        for cols, rows in grids(k):
            cw, cd = frame["width_m"] / cols, frame["depth_m"] / rows
            aspect = max(cw, cd) / min(cw, cd)
            best = min(pool, key=lambda r: (score(r, area / k, aspect), r["file"]))
            pid = best["file"].split("__")[1].removesuffix(".svg")
            chosen.setdefault(pid, f"best match for {b['id']} ({cols}x{rows} grid, unit {area / k:.0f} m2, aspect {aspect:.2f})")

    # spread the remainder over area x aspect bins
    area_bins = [20, 40, 60, 80, 100, 130, 170, 250]
    aspect_bins = [1.0, 1.3, 1.7, 2.5, 99]
    cells: dict[tuple[int, int], list[dict]] = {}
    for r in pool:
        ai = next(i for i in range(len(area_bins) - 1) if r["area"] < area_bins[i + 1])
        si = next(i for i in range(len(aspect_bins) - 1) if r["aspect"] < aspect_bins[i + 1])
        cells.setdefault((ai, si), []).append(r)
    for cell in cells.values():
        cell.sort(key=lambda r: (-r["samples"], r["file"]))
    depth = 0
    while len(chosen) < LIMIT and any(len(c) > depth for c in cells.values()):
        for key in sorted(cells):
            if len(chosen) >= LIMIT:
                break
            if len(cells[key]) > depth:
                r = cells[key][depth]
                pid = r["file"].split("__")[1].removesuffix(".svg")
                chosen.setdefault(pid, f"coverage: area {area_bins[key[0]]}-{area_bins[key[0] + 1]} m2, "
                                       f"aspect {aspect_bins[key[1]]}-{aspect_bins[key[1] + 1]}")
        depth += 1

    out = CUBICASA_DIR
    for old in out.glob("*/model.svg"):
        shutil.rmtree(old.parent)
    manifest = []
    for pid, why in sorted(chosen.items(), key=lambda kv: int(kv[0])):
        r = by_id[pid]
        subset, _ = r["file"].split("__")
        (out / pid).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(args.svgs) / r["file"], out / pid / "model.svg")
        manifest.append({"plan_id": pid, "original_path": f"cubicasa5k/{subset}/{pid}/model.svg", "area_m2": r["area"],
                         "aspect": r["aspect"], "scale_m_per_px": round(r["scale"], 7), "scale_labels": r["samples"],
                         "walls": r["walls"], "selected_because": why})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"{len(manifest)} plans from {len(pool)} that pass the quality filter")
    for m in manifest:
        print(f"  {m['plan_id']:>5} {m['area_m2']:6.1f} m2 aspect {m['aspect']:.2f}  {m['selected_because']}")


if __name__ == "__main__":
    main()
