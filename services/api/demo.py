"""AFTERSHOCK demo loader — prepares a one-click demo run without network.

Creates a synthetic illustrative floor-plan image, loads the verified San
Francisco property record (data/samples/building.json), and stages a prepared demo run.
"""

from __future__ import annotations

import json
import os
from PIL import Image, ImageDraw
from typing import Dict, Any, List

from .storage import RunStorage, default_storage
from .models import PropertyRecord, PropertyFact, RunJSON
from .pipeline import stage_ingest

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "samples")
BUILDING_JSON = os.path.join(DATA_DIR, "building.json")
DEMO_PNG = os.path.join(DATA_DIR, "demo_plan.png")


def load_building() -> PropertyRecord:
    with open(BUILDING_JSON, "r") as f:
        raw = json.load(f)
    b = raw["building"]
    facts = [
        PropertyFact(
            key=f["key"], value=f["value"], status=f["status"],
            source_title=f["source_title"], source_url=f.get("source_url", ""),
            source_api=f.get("source_api", ""),
            source_published_at=f.get("source_published_at"),
            source_checked_at=f["source_checked_at"], notes=f.get("notes", ""),
        ) for f in b.get("facts", [])
    ]
    return PropertyRecord(
        id=b.get("id", "demo-sf-001"), address=b.get("address", ""),
        parcel_id=b.get("parcel_id"), neighborhood=b.get("neighborhood"),
        board_of_supervisors_district=b.get("board_of_supervisors_district"),
        facts=facts,
        scenario=raw.get("scenario", {}),
    )


def generate_demo_plan_png(path: str = DEMO_PNG) -> str:
    """Draw a small illustrative 3-story-ish floor plan (line drawing). Not a
    real blueprint; labeled illustrative dataset example."""
    w, h = 900, 700
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    # outer walls
    d.rectangle([100, 100, w - 100, h - 100], outline="black", width=6)
    # interior walls
    d.line([400, 100, 400, 400], fill="black", width=6)
    d.line([700, 300, 700, h - 100], fill="black", width=6)
    d.line([100, 400, 400, 400], fill="black", width=6)
    # door gaps (white breaks) - draw white door swings
    d.line([400, 380, 420, 380], fill="white", width=10)
    d.line([380, 400, 380, 360], fill="white", width=10)
    # room labels
    d.text((220, 220), "Unit A", fill="gray")
    d.text((560, 200), "Unit B", fill="gray")
    d.text((220, 560), "Unit C", fill="gray")
    d.text((800, 560), "Unit D", fill="gray")
    # scale bar (documented scale: 100 px = 1 m illustrative)
    d.line([100, h - 60, 200, h - 60], fill="black", width=4)
    d.text((110, h - 80), "1 m (illustrative scale)", fill="gray")
    img.save(path)
    return path


def prepare_demo_run(storage: RunStorage = default_storage) -> Dict[str, Any]:
    """Create a prepared demo run: plan image uploaded as prepared_demo, plus the
    verified SF property record. Returns {run_id, building, plan_path}."""
    generate_demo_plan_png()
    run_id = storage.create_run()
    with open(DEMO_PNG, "rb") as f:
        content = f.read()
    storage.save_upload(run_id, "plan", "demo_plan.png", content)
    # mark the file as demo
    run = storage.read_run(run_id)
    for ff in run.input_files:
        ff["demo"] = True
    storage.write_run(run)

    building = load_building()
    # attach the verified public record to run metadata so the report includes it
    run.user_metadata = run.user_metadata or {}
    run.user_metadata["documented_public_record"] = building_to_report_sections(building)
    storage.write_run(run)

    return {
        "run_id": run_id,
        "plan_path": DEMO_PNG,
        "building": building.model_dump(),
    }


def building_to_report_sections(building: PropertyRecord) -> List[Dict[str, Any]]:
    """Convert the verified property record into report 'documented public record' entries."""
    sections = []
    for f in building.facts:
        sections.append({
            "key": f.key, "value": f.value, "status": f.status,
            "source_title": f.source_title, "source_url": f.source_url,
            "source_checked_at": f.source_checked_at, "notes": f.notes,
        })
    return sections
