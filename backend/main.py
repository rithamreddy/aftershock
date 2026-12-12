"""AFTERSHOCK FastAPI backend — upload-first, per-run artifacts, educational physics only."""

from __future__ import annotations

import json
import os
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from storage import default_storage
from models import (
    BlueprintJSON, ModelInputSpec, ReportJSON, assert_no_prohibited,
)
from pipeline import (
    stage_ingest, stage_review_save, stage_register, stage_compare,
    stage_model, stage_report, STAGE_NAMES,
)
from worker import worker
import demo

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

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_PDF_PAGES = 50


# ---------------------------------------------------------------------------
# Health / demo
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "aftershock", "worker_alive": worker._thread.is_alive() if worker._thread else False}


@app.get("/api/demo")
def load_demo():
    """One-click prepared demo: loads verified SF property + sample floor plan."""
    result = demo.prepare_demo_run(default_storage)
    run_id = result["run_id"]
    # trigger pipeline in background (worker picks it up)
    return {
        "run_id": run_id,
        "message": "Prepared demo loaded. Run the pipeline via POST /api/runs/{run_id}/run.",
        "building": result["building"],
        "plan_path": result["plan_path"],
    }


@app.get("/api/building")
def building_record():
    """Verified San Francisco soft-story property public record (local fixture)."""
    return demo.load_building().dict()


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
    """Upload endpoint. At least one of plan/blueprint/evidence/video required."""
    storage = default_storage
    run = storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")

    uploads: List[Dict[str, Any]] = []
    fields = [("plan", plan), ("blueprint", blueprint), ("video", video)]
    for field, up in fields:
        if up is not None:
            data = up.file.read()
            if len(data) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail=f"{field} too large")
            uploads.append({"field": field, "filename": up.filename or field, "content_bytes": data})
    for i, up in enumerate(evidence_images):
        if up is not None:
            data = up.file.read()
            if len(data) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail=f"evidence_images[{i}] too large")
            uploads.append({"field": "evidence_images", "filename": up.filename or f"evidence_{i}", "content_bytes": data})

    if not uploads:
        raise HTTPException(status_code=400, detail="at least one of plan, blueprint, evidence_images, or video required")

    um = {}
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
    # manual re-trigger: re-queue all stages so the worker (re)processes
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
    return run.dict()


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
    # resolve under runs/<run_id>/
    base = default_storage.run_dir(run_id)
    target = (base / artifact_name).resolve()
    if not str(target).startswith(str(base.resolve())) or not target.exists():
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
    return stage_compare(default_storage, run_id).dict()


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

@app.post("/api/runs/{run_id}/model")
def run_model(run_id: str, spec: ModelInputSpec):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    res = stage_model(default_storage, run_id, spec, run_if_incomplete=True)
    return res.dict()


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
    return rep.dict()


@app.post("/api/runs/{run_id}/report")
def generate_report(run_id: str, req: ReportRequest):
    run = default_storage.read_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    # attach documented public record if provided (demo property)
    if req.documented_public_record:
        # store in run metadata for report stage to use
        run.user_metadata = run.user_metadata or {}
        run.user_metadata["documented_public_record"] = req.documented_public_record
        default_storage.write_run(run)
    rep = stage_report(default_storage, run_id, req.follow_up_questions)
    return rep.dict()


# ---------------------------------------------------------------------------
# Artifact convenience: blueprint, assumptions, comparison, model
# ---------------------------------------------------------------------------

@app.get("/api/runs/{run_id}/blueprint")
def get_blueprint(run_id: str):
    bp = default_storage.read_blueprint(run_id)
    if bp is None:
        raise HTTPException(status_code=404, detail="blueprint not found")
    return bp.dict()


@app.get("/api/runs/{run_id}/assumptions")
def get_assumptions(run_id: str):
    a = default_storage.read_assumptions(run_id)
    if a is None:
        raise HTTPException(status_code=404, detail="assumptions not found")
    return a.dict()

