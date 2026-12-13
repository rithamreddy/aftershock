"""Parse every CubiCasa5K model.svg in a folder and write one JSON line of quality stats per plan.

    uv run python scripts/survey_plans.py <folder of <set>__<id>.svg> <out.jsonl>
"""

import json
import re
import statistics
import sys
from pathlib import Path

from aftershock_pipeline.sources.floorplans import parse_svg

src, out = Path(sys.argv[1]), Path(sys.argv[2])
floors = re.compile(r'class="Floor"')
with out.open("w") as fh:
    for i, svg in enumerate(sorted(src.glob("*.svg"))):
        text = svg.read_text(errors="replace")
        rec = {"file": svg.name, "floors": len(floors.findall(text))}
        try:
            p = parse_svg(svg, svg.stem)
            thick = [w.thickness_m for w in p.walls]
            rec.update(ok=True, scale=p.scale_m_per_px, samples=p.scale_samples, walls=len(p.walls),
                       external=sum(w.external for w in p.walls), area=round(p.area_m2, 2),
                       width=round(p.width_m, 3), depth=round(p.depth_m, 3), aspect=round(p.aspect, 3),
                       thick_min=round(min(thick), 3), thick_max=round(max(thick), 3),
                       thick_med=round(statistics.median(thick), 3))
        except Exception as error:  # noqa: BLE001 - survey records every failure
            rec.update(ok=False, error=str(error)[:200])
        fh.write(json.dumps(rec) + "\n")
        if i % 500 == 0:
            print(i, file=sys.stderr)
