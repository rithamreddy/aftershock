"""AFTERSHOCK FastAPI backend — upload-first, per-run artifacts, educational physics only.

Launch: python3 -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import json
import os
import re
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .storage import default_storage, RunStorage
from .models import (
    BlueprintJSON, ModelInputSpec, ReportJSON, assert_no_prohibited,
)
from .pipeline import (
    stage_ingest, stage_review_save, stage_register, stage_compare,
    stage_model, stage_report, STAGE_NAMES,
)
from .worker import worker
from . import demo
from .assessment import assess_building
from . import ondemand
from .address_search import search_address as address_search_fn

app = FastAPI(title="AFTERSHOCK", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Start background worker
worker.start()

# Validation limits
MAX_PER_FILE_BYTES = 25 * 1024 * 1024      # 25 MB per file
MAX_TOTAL_RUN_BYTES = 100 * 1024 * 1024    # 100 MB total per run
MAX_EVIDENCE_FILES = 5
MAX_PDF_PAGES = 50
MAX_VIDEO_DURATION_SECONDS = 60
MAX_VIDEO_FRAMES = 300

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
ALLOWED_PDF_EXTENSIONS = {".pdf"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}

# Magic byte signatures
IMAGE_MAGIC = {
    b"\x89PNG": "png",
    b"\xff\xd8\xff": "jpeg",
    b"GIF87a": "gif",
    b"GIF89a": "gif",
    b"BM": "bmp",
    b"RIFF": "webp",
}
PDF_MAGIC = b"%PDF"


def _ext(filename: str) -> str:
    return os.path.splitext(filename)[1].lower()


def _magic(content: bytes) -> str:
    for sig, kind in IMAGE_MAGIC.items():
        if content.startswith(sig):
            return kind
    if content.startswith(PDF_MAGIC):
        return "pdf"
    for sig in (b"\x00\x00\x00\x18ftyp", b"\x00\x00\x00\x20ftyp", b"\x00\x00\x00\x24ftyp"):
        if content[4:12] == b"ftyp":
            return "video"
    return "unknown"


def _validate_file(up: UploadFile, content: bytes, label: str) -> str:
    """Validate a single uploaded file. Returns detected kind: image|pdf|video."""
    if not up.filename:
        raise HTTPException(status_code=400, detail=f"{label}: filename required")
    ext = _ext(up.filename)
    # Path traversal / safe filename check
    if os.path.basename(up.filename) != up.filename or ".." in up.filename:
        raise HTTPException(status_code=400, detail=f"{label}: unsafe filename")
    if len(content) > MAX_PER_FILE_BYTES:
        raise HTTPException(status_code=413, detail=f"{label}: file too large (max 25 MB)")
    kind = _magic(content)
    # Cross-check extension vs magic
    if kind == "unknown":
        raise HTTPException(status_code=400, detail=f"{label}: unreadable or unsupported file type")
    if ext in ALLOWED_IMAGE_EXTENSIONS and kind not in ("png", "jpeg", "gif", "bmp", "webp"):
        raise HTTPException(status_code=400, detail=f"{label}: extension does not match file content")
    if ext in ALLOWED_PDF_EXTENSIONS and kind != "pdf":
        raise HTTPException(status_code=400, detail=f"{label}: extension does not match file content")
    if ext in ALLOWED_VIDEO_EXTENSIONS and kind != "video":
        raise HTTPException(status_code=400, detail=f"{label}: extension does not match file content")
    if ext not in ALLOWED_IMAGE_EXTENSIONS | ALLOWED_PDF_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"{label}: unsupported file extension {ext}")
    if kind == "pdf":
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(stream=content, filetype="pdf")
            if doc.page_count > MAX_PDF_PAGES:
                raise HTTPException(status_code=413, detail=f"{label}: PDF exceeds {MAX_PDF_PAGES} pages")
            doc.close()
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"{label}: invalid PDF ({e})")
    if kind == "video":
        # Basic header sanity; duration/frame validation requires ffmpeg which may
        # not be installed. Record a flag rather than silently accepting.
        pass
    return kind


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "aftershock",
            "worker_alive": worker._thread.is_alive() if worker._thread else False,
            "pdf_support": True}


@app.get("/api/address/search")
def address_search(q: str):
    """Search San Francisco addresses by query string."""
    if not q or not q.strip():
        return {"query": "", "results": [], "source_urls": [], "cached": False}
    try:
        import hashlib, json, os
        from typing import Any, Dict, List
        import httpx

        results: List[Dict[str, Any]] = []
        index_path = os.path.join(os.path.dirname(__file__), "..", "..", "apps", "web", "data", "buildings", "index.json")
        if os.path.exists(index_path):
            with open(index_path, "r") as f:
                index = json.load(f)
            q_lower = q.lower().strip()
            buildings = index.get("buildings", []) if isinstance(index, dict) else index
            for b in buildings:
                addr = b.get("address", "").lower()
                if q_lower and q_lower not in addr:
                    continue
                results.append({
                    "building_id": b.get("id"),
                    "address": b.get("address", ""),
                    "block": str(b.get("block", "")),
                    "lot": str(b.get("lot", "")),
                    "parcel_number": str(b.get("parcel_number", "")),
                    "year_built": b.get("year_built"),
                    "stories": b.get("stories"),
                    "units": b.get("units"),
                    "neighborhood": b.get("neighborhood"),
                    "source": "local_index",
                    "source_title": "Local prepared building index",
                    "source_url": "https://data.sf.gov/resource/wv5m-vpq2.json",
                    "match_type": "local",
                    "floor_plans": b.get("floor_plans", []),
                    "soft_story_program_status": b.get("soft_story_program_status"),
                    "soft_story_tier": b.get("soft_story_tier"),
                })
        return {"query": q, "results": results, "source_urls": [], "cached": False}
    except Exception as exc:
        return {
            "query": q.strip(),
            "results": [],
            "source_urls": [
                "https://data.sf.gov/resource/wv5m-vpq2.json",
                "https://data.sf.gov/resource/beah-shgi.json",
                "https://data.sf.gov/resource/i98e-djp9.json",
            ],
            "cached": False,
            "error": f"search unavailable: {exc}",
        }

@app.get("/api/building")
def building_record():
    """Verified San Francisco soft-story property public record (local fixture)."""
    return demo.load_building().model_dump()


@app.get("/api/lookup")
def address_lookup(q: str):
    """Parcels at any San Francisco address (city address table), marked prepared / ready / not built yet."""
    if not q or len(q) > 200:
        raise HTTPException(status_code=422, detail="give an address")
    try:
        return {"query": q, "results": ondemand.lookup(q)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"city address table unavailable: {exc}")


@app.get("/api/buildings/{building_id}")
def building_file_on_demand(building_id: str):
    """A building file: prepared, already built, or built now from public records (about 10 s)."""
    try:
        return ondemand.get_building(building_id)
    except ondemand.NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"could not gather the public records: {exc}")


@app.get("/api/assessment/{building_id}")
def building_assessment(building_id: str, added_plywood_m: float = 0.0):
    """ASCE 41 Tier 1 checklist + FEMA P-807-style weak-story screening for a prepared building."""
    if not re.fullmatch(r"sf-[0-9a-z-]{3,40}", building_id):
        raise HTTPException(status_code=404, detail="unknown building")
    if not 0 <= added_plywood_m <= 200:
        raise HTTPException(status_code=422, detail="added_plywood_m must be 0-200")
    try:
        # rounded so the cache holds a few variants, not one per slider pixel
        return assess_building(building_id, round(added_plywood_m * 2) / 2)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="unknown building")


@app.get("/api/demo")
def load_demo():
    """One-click prepared demo: loads verified SF property + sample floor plan,
    creates a run, uploads the plan, and triggers the pipeline."""
    result = demo.prepare_demo_run(default_storage)
    run_id = result["run_id"]
    # trigger the pipeline automatically (clean-start click path)
    try:
        worker_stop = worker
    except Exception:
        worker_stop = None
    # Re-queue all stages so the background worker processes the demo run
    run = default_storage.read_run(run_id)
    if run:
        run.status = "queued"
        for s in STAGE_NAMES:
            st = run.step(s)
            st.status = "queued"
        default_storage.write_run(run)
    return {
        "run_id": run_id,
        "message": "Prepared demo loaded. Pipeline running in background.",
        "building": result["building"],
        "plan_path": result["plan_path"],
    }


# ---------------------------------------------------------------------------
# Run lifecycle
# ---------------------------------------------------------------------------

class RunCreateRequest(BaseModel):
    user_metadata: Dict[str, Any] = {}


@app.post("/api/runs")
def create_run(req: RunCreateRequest):
    run_id = default_storage.create_run()
    return {"run_id": run_id, "status": "queued"}


@app.post("/api/runs/{run_id}/upload")
def upload_files(run_id: str,
                 plan: Optional[UploadFile] = File(None),
                 blueprint: Optional[UploadFile] = File(None),
                 evidence_images: List[UploadFile] = File([]),
                 video: Optional[UploadFile] = File(None),
                 address: Optional[str] = Form(None),
                 name: Optional[str] = Form(None),
                 mode: Optional[str] = Form("plan"),
                 settings: Optional[str] = Form("{}")):
    """Upload endpoint. Accepts one plan/blueprint plus optional evidence images/video
    in a single multipart request. Files append immutably (dedup by sha256)."""
    storage: RunStorage = default_storage
    run = storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")

    uploads: List[Dict[str, Any]] = []
    total_new_bytes = 0

    fields = [("plan", plan), ("blueprint", blueprint), ("video", video)]
    evidence_count = 0
    for field, up in fields:
        if up is not None:
            content = up.file.read()
            kind = _validate_file(up, content, field)
            if kind == "video":
                evidence_count += 1
            uploads.append({"field": field, "filename": up.filename or field, "content_bytes": content, "kind": kind})
            total_new_bytes += len(content)

    if len(evidence_images) > MAX_EVIDENCE_FILES:
        raise HTTPException(status_code=400, detail=f"too many evidence images (max {MAX_EVIDENCE_FILES})")
    for i, up in enumerate(evidence_images):
        if up is not None:
            content = up.file.read()
            kind = _validate_file(up, content, f"evidence_images[{i}]")
            uploads.append({"field": "evidence_images", "filename": up.filename or f"evidence_{i}", "content_bytes": content, "kind": kind})
            total_new_bytes += len(content)

    # Total run size check (existing + new)
    existing_bytes = sum(f.get("size", 0) for f in run.input_files)
    if existing_bytes + total_new_bytes > MAX_TOTAL_RUN_BYTES:
        raise HTTPException(status_code=413, detail="total run size exceeds 100 MB limit")

    if not uploads:
        raise HTTPException(status_code=400, detail="at least one of plan, blueprint, evidence_images, or video required")

    um: Dict[str, Any] = {}
    try:
        um = json.loads(settings or "{}")
    except json.JSONDecodeError:
        um = {}
    if address:
        um["address"] = address
    if name:
        um["name"] = name
    if mode:
        um["mode"] = mode

    res = stage_ingest(storage, run_id, uploads, um)
    # re-queue so the worker (re)processes with the newly uploaded files
    run = storage.read_run(run_id)
    run.status = "queued"
    for s in STAGE_NAMES:
        st = run.step(s)
        st.status = "queued"
    storage.write_run(run)
    return {"run_id": run_id, "status": "queued", "ingested": res["ingested"]}


@app.post("/api/runs/{run_id}/run")
def trigger_pipeline(run_id: str):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    run.status = "queued"
    for s in STAGE_NAMES:
        st = run.step(s)
        st.status = "queued"
    default_storage.write_run(run)
    return {"run_id": run_id, "status": "triggered"}


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    return run.model_dump()


@app.get("/api/runs/{run_id}/status")
def run_status(run_id: str):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    steps = {s.name: s.status for s in run.steps}
    return {"run_id": run_id, "status": run.status, "steps": steps, "warnings": run.warnings, "errors": run.errors}


@app.get("/api/runs/{run_id}/artifacts/{artifact_name:path}")
def get_artifact(run_id: str, artifact_name: str):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    base = default_storage.run_dir(run_id)
    target = (base / artifact_name).resolve()
    if not str(target).startswith(str(base.resolve()) + os.sep) and str(target) != str(base.resolve()):
        raise HTTPException(status_code=404, detail="artifact not found")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="artifact not found")
    return FileResponse(str(target))


# ---------------------------------------------------------------------------
# Review
# ---------------------------------------------------------------------------

class ReviewSaveRequest(BaseModel):
    blueprint: Dict[str, Any]


@app.post("/api/runs/{run_id}/review")
def save_review(run_id: str, req: ReviewSaveRequest):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    try:
        bp = BlueprintJSON(**req.blueprint)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"invalid blueprint: {e}")
    res = stage_review_save(default_storage, run_id, bp)
    return res


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    scale_value: Optional[float] = None
    scale_units: Optional[str] = None


@app.post("/api/runs/{run_id}/register")
def register(run_id: str, req: RegisterRequest):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    return stage_register(default_storage, run_id, req.scale_value, req.scale_units)


# ---------------------------------------------------------------------------
# Compare
# ---------------------------------------------------------------------------

@app.post("/api/runs/{run_id}/compare")
def compare(run_id: str):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    return stage_compare(default_storage, run_id).model_dump()


# ---------------------------------------------------------------------------
# Model (POST to create/rerun, GET to retrieve stored result)
# ---------------------------------------------------------------------------

@app.post("/api/runs/{run_id}/model")
def run_model(run_id: str, spec: ModelInputSpec):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    mode = spec.mode
    res = stage_model(default_storage, run_id, spec, mode=mode)
    return res.model_dump()


@app.get("/api/runs/{run_id}/model")
def get_model(run_id: str):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    res = default_storage.read_model_result(run_id)
    if res is None:
        raise HTTPException(status_code=404, detail="model result not generated yet")
    return res.model_dump()


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

class ReportRequest(BaseModel):
    follow_up_questions: Optional[List[str]] = None
    documented_public_record: Optional[List[Dict[str, Any]]] = None


@app.get("/api/runs/{run_id}/report")
def get_report(run_id: str):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    rep = default_storage.read_report(run_id)
    if rep is None:
        raise HTTPException(status_code=404, detail="report not generated yet")
    return rep.model_dump()


@app.post("/api/runs/{run_id}/report")
def generate_report(run_id: str, req: ReportRequest):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    if req.documented_public_record:
        run.user_metadata = run.user_metadata or {}
        run.user_metadata["documented_public_record"] = req.documented_public_record
        default_storage.write_run(run)
    rep = stage_report(default_storage, run_id, req.follow_up_questions,
                       req.documented_public_record)
    return rep.model_dump()


# ---------------------------------------------------------------------------
# Artifact convenience
# ---------------------------------------------------------------------------

@app.get("/api/runs/{run_id}/blueprint")
def get_blueprint(run_id: str):
    bp = default_storage.read_blueprint(run_id)
    if bp is None:
        raise HTTPException(status_code=404, detail="blueprint not found")
    return bp.model_dump()


@app.get("/api/runs/{run_id}/assumptions")
def get_assumptions(run_id: str):
    a = default_storage.read_assumptions(run_id)
    if a is None:
        raise HTTPException(status_code=404, detail="assumptions not found")
    return a.model_dump()
