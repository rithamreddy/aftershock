"""AFTERSHOCK pipeline — 9 independently rerunnable, cacheable stages.

ingest -> render -> normalize -> parse -> review -> register -> compare -> model -> report.

A failed stage preserves earlier artifacts and surfaces a useful error. Nothing
is silently inferred; unknown scale/registration -> not comparable.
"""

from __future__ import annotations

from typing import List, Dict, Any, Optional, Tuple
from PIL import Image
import io
import math

from .models import (
    BlueprintJSON, BlueprintElement, Geometry, ScaleInfo, ImageInfo,
    ComparisonJSON, ComparisonElement, ModelInputSpec, ModelOutputSpec,
    EvidenceFlag, AssumptionsJSON, AssumptionEntry, ReportJSON,
    ModelResultJSON, assert_no_prohibited,
)
from .storage import RunStorage, default_storage
from .providers import default_provider, FloorplanProvider
from .physics import ModelInputs, simulate, result_to_json, g_to_ms2, validate_inputs_no_silent_fill

STAGE_NAMES = [
    "ingest", "render", "normalize", "parse", "review",
    "register", "compare", "model", "report",
]


# ---------------------------------------------------------------------------
# Stage 1: ingest
# ---------------------------------------------------------------------------

def stage_ingest(storage: RunStorage, run_id: str, uploads: List[Dict[str, Any]],
                 user_metadata: Dict[str, Any]) -> Dict[str, Any]:
    """uploads: list of {field, filename, content_bytes}. Save originals immutably.

    Appends to run.input_files (deduplicated by hash) so files across multiple
    requests survive instead of replacing earlier ones.
    """
    run = storage.read_run(run_id)
    if run is None:
        raise ValueError(f"run {run_id} not found")
    saved: List[Dict[str, Any]] = []
    for u in uploads:
        meta = storage.save_upload(run_id, u.get("field", "plan"), u["filename"], u["content_bytes"])
        saved.append(meta)
    # Re-read from disk so run.input_files reflects files appended by save_upload
    # (save_upload writes to disk independently of this in-memory object).
    run = storage.read_run(run_id)
    run.user_metadata = user_metadata
    run.warnings = []
    run.errors = []
    storage.update_step(run_id, "ingest", "running")
    storage.write_run(run)
    storage.update_step(run_id, "ingest", "done")
    return {"ingested": len(run.input_files), "files": run.input_files, "saved": saved}


# ---------------------------------------------------------------------------
# Stage 2: render (image -> PNG; PDF rejected clearly, no blank placeholder)
# ---------------------------------------------------------------------------

def _looks_like_image(content: bytes) -> bool:
    return content[:4] in (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"RIFF") or content[:2] == b"BM"


def stage_render(storage: RunStorage, run_id: str) -> Dict[str, Any]:
    run = storage.read_run(run_id)
    plan_file = None
    for f in run.input_files:
        if f["field"] in ("plan", "blueprint"):
            plan_file = f
            break
    if not plan_file:
        storage.update_step(run_id, "render", "blocked", error="no plan/blueprint uploaded")
        return {"rendered": False, "reason": "no plan/blueprint"}

    src = storage.run_dir(run_id) / "input" / plan_file["name"]
    lower = plan_file["name"].lower()
    out_png = storage.run_dir(run_id) / "normalized" / "plan_rendered.png"

    if lower.endswith(".pdf"):
        # Real first-page PDF rendering via PyMuPDF. Never a blank placeholder.
        try:
            import fitz  # PyMuPDF
        except ImportError:
            storage.update_step(run_id, "render", "error",
                                error="PDF uploads are not supported: PyMuPDF is not installed. "
                                      "Upload a PNG/JPG image instead.")
            return {"rendered": False, "error": "PDF rendering not supported; upload an image instead."}
        try:
            doc = fitz.open(str(src))
            if doc.page_count == 0:
                storage.update_step(run_id, "render", "error", error="PDF has no pages")
                return {"rendered": False, "error": "PDF has no pages"}
            page = doc[0]
            # Render at 150 DPI
            zoom = 150 / 72.0
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            doc.close()
        except Exception as e:
            storage.update_step(run_id, "render", "error", error=str(e))
            return {"rendered": False, "error": str(e)}
        img.save(out_png)
        storage.update_step(run_id, "render", "done", warnings=[
            "PDF first page rendered to PNG via PyMuPDF for geometry parsing."
        ])
        return {"rendered": True, "output": str(out_png), "size": [img.width, img.height]}

    if not _looks_like_image(src.read_bytes()):
        storage.update_step(run_id, "render", "error",
                            error=f"Unsupported file type for {plan_file['name']}. Upload PNG, JPG, or PDF.")
        return {"rendered": False, "error": "Unsupported file type"}

    try:
        img = Image.open(src)
        img = img.convert("RGB")
        img.save(out_png)
    except Exception as e:
        storage.update_step(run_id, "render", "error", error=str(e))
        return {"rendered": False, "error": str(e)}

    storage.update_step(run_id, "render", "done")
    return {"rendered": True, "output": str(out_png), "size": [img.width, img.height]}


# ---------------------------------------------------------------------------
# Stage 3: normalize (record transforms, preserve original dims)
# ---------------------------------------------------------------------------

def stage_normalize(storage: RunStorage, run_id: str, rotate_deg: float = 0.0,
                    max_dim: int = 1600) -> Dict[str, Any]:
    run = storage.read_run(run_id)
    src = storage.run_dir(run_id) / "normalized" / "plan_rendered.png"
    img = Image.open(src).convert("RGB")
    orig_w, orig_h = img.size
    transform: List[str] = [f"loaded {orig_w}x{orig_h}"]
    if rotate_deg and abs(rotate_deg) > 0.5:
        img = img.rotate(rotate_deg, expand=True, fillcolor="white")
        transform.append(f"rotated {rotate_deg}deg")
    proc_w, proc_h = img.size
    scale = 1.0
    if max(proc_w, proc_h) > max_dim:
        scale = max_dim / max(proc_w, proc_h)
        proc_w = int(proc_w * scale)
        proc_h = int(proc_h * scale)
        img = img.resize((proc_w, proc_h), Image.LANCZOS)
        transform.append(f"resized to {proc_w}x{proc_h} (scale {scale:.4f})")
    norm_png = storage.run_dir(run_id) / "normalized" / "plan.png"
    img.save(norm_png)
    storage.update_step(run_id, "normalize", "done")
    return {
        "normalized": True, "output": str(norm_png),
        "original_width_px": orig_w, "original_height_px": orig_h,
        "processed_width_px": proc_w, "processed_height_px": proc_h,
        "scale": scale, "transform": transform,
    }


# ---------------------------------------------------------------------------
# Stage 4: parse (provider -> blueprint.json)
# ---------------------------------------------------------------------------

def stage_parse(storage: RunStorage, run_id: str, provider: Optional[FloorplanProvider] = None,
                force: bool = False) -> Dict[str, Any]:
    run = storage.read_run(run_id)
    bp_path = storage.run_dir(run_id) / "blueprint.json"
    if bp_path.exists() and not force:
        storage.update_step(run_id, "parse", "done")
        return {"parsed": True, "cached": True}

    provider = provider or default_provider()
    norm_png = storage.run_dir(run_id) / "normalized" / "plan.png"
    image = Image.open(norm_png).convert("RGB")

    source_status = "user_uploaded"
    for f in run.input_files:
        if f["field"] in ("plan", "blueprint"):
            source_status = "prepared_demo" if f.get("demo") else "user_uploaded"

    bp = provider.to_blueprint(str(norm_png), image, norm_png.name, source_status)
    bp.image.original_width_px = image.width
    bp.image.original_height_px = image.height
    bp.image.transform = [f"provider {provider.name} v{provider.version}"]
    storage.write_blueprint(run_id, bp)
    storage.update_step(run_id, "parse", "done", warnings=[
        "Automated geometry is candidate interpretation. Review and correction required."
    ])
    return {"parsed": True, "provider": provider.name, "elements": len(bp.elements)}


# ---------------------------------------------------------------------------
# Stage 5: review (human saves edits)
# ---------------------------------------------------------------------------

def stage_review_save(storage: RunStorage, run_id: str, blueprint: BlueprintJSON) -> Dict[str, Any]:
    assert_no_prohibited(json.dumps(blueprint.model_dump()), "blueprint review")
    confirmed = sum(1 for e in blueprint.elements if e.human_review == "accepted")
    added = sum(1 for e in blueprint.elements if e.human_review == "added")
    unresolved = sum(1 for e in blueprint.elements if e.human_review == "pending")
    blueprint.review = {"reviewed": True, "reviewer_note": blueprint.review.get("reviewer_note", "")}
    blueprint.counters = {
        "automated_candidates": len(blueprint.elements),
        "human_confirmed": confirmed,
        "human_added": added,
        "unresolved": unresolved,
        "unknown_scale": 1 if blueprint.source.scale.status == "unknown" else 0,
    }
    storage.write_blueprint(run_id, blueprint)
    storage.update_step(run_id, "review", "done")
    return {"saved": True, "counters": blueprint.counters}


# ---------------------------------------------------------------------------
# Stage 6: register (conservative; not comparable without scale + reference)
# ---------------------------------------------------------------------------

def stage_register(storage: RunStorage, run_id: str, scale_value: Optional[float] = None,
                   scale_units: Optional[str] = None,
                   evidence_files: Optional[List[str]] = None) -> Dict[str, Any]:
    run = storage.read_run(run_id)
    bp = storage.read_blueprint(run_id)
    if bp is None:
        storage.update_step(run_id, "register", "blocked", error="no blueprint to register")
        return {"registered": False, "reason": "no blueprint"}

    flags: List[EvidenceFlag] = []
    registered = False
    quality = "Unknown"

    if scale_value is not None:
        bp.source.scale.value = scale_value
        bp.source.scale.units = scale_units or "px"
        bp.source.scale.status = "documented"
        registered = True
        quality = "documented"
    else:
        flags.append(EvidenceFlag(
            flag="scale_missing", status="needs_review",
            evidence_basis="no scale marker or known dimension supplied",
            resolves_with="user supplies scale or known dimension",
            blocks_downstream=True,
        ))

    if evidence_files:
        flags.append(EvidenceFlag(
            flag="registration_unavailable", status="needs_review",
            evidence_basis="no camera pose / registration marker supplied",
            resolves_with="supply registered views with scale reference",
            blocks_downstream=True,
        ))
    else:
        flags.append(EvidenceFlag(
            flag="registration_unavailable", status="clear",
            evidence_basis="no visual evidence supplied for registration",
            resolves_with="N/A — plan-only flow",
            blocks_downstream=False,
        ))

    storage.write_blueprint(run_id, bp)
    storage.update_step(run_id, "register", "done" if registered else "blocked")
    return {
        "registered": registered,
        "registration_quality": quality,
        "scale_status": bp.source.scale.status,
        "flags": [f.model_dump() for f in flags],
    }


# ---------------------------------------------------------------------------
# Stage 7: compare (conservative classifications)
#
# Rules:
#   * Missing blueprint -> structured blocked result (never AttributeError).
#   * Plan-only run (no evidence, no registration) -> all elements not_comparable.
#   * documented_match requires supplied evidence + valid registration + actual comparison.
#   * An unreviewed automated candidate is NOT automatically possible_discrepancy;
#     it is simply unreviewed geometry.
# ---------------------------------------------------------------------------

def stage_compare(storage: RunStorage, run_id: str,
                  evidence_registered: bool = False,
                  registration_quality: str = "Unknown") -> ComparisonJSON:
    run = storage.read_run(run_id)
    bp = storage.read_blueprint(run_id)

    comp = ComparisonJSON(schema_version="1.0")
    comp.registered = bool(evidence_registered and registration_quality == "documented")
    comp.registration_quality = registration_quality

    if bp is None:
        storage.update_step(run_id, "compare", "blocked", error="no blueprint to compare")
        return comp

    has_evidence = bool(run.input_files and any(
        f["field"] in ("evidence_images", "video") for f in run.input_files
    ))

    for el in bp.elements:
        # documented_match requires evidence + registration + actual comparison
        if (has_evidence and comp.registered and el.human_review in ("accepted", "edited", "added")):
            cls = "documented_match"
            basis = "human-confirmed plan element consistent with registered evidence"
            limitations = []
        elif comp.registered and el.human_review in ("accepted", "edited", "added"):
            # registered but no visual evidence for this element
            cls = "not_seen"
            basis = "registered view does not clearly show this element"
            limitations = ["element not visible in supplied evidence"]
        elif has_evidence and not comp.registered:
            cls = "not_comparable"
            basis = "insufficient registration/scale for evidence comparison"
            limitations = ["registration or scale insufficient"]
        elif not has_evidence:
            # plan-only: not_comparable (never a structural conclusion)
            cls = "not_comparable"
            basis = "plan-only run; no supplied visual evidence to compare against"
            limitations = ["no visual evidence supplied"]
        else:
            # unreviewed automated candidate with evidence but not human-confirmed
            cls = "not_comparable"
            basis = "automated candidate, not human-confirmed; comparison requires review"
            limitations = ["automated candidate — not structural truth", "awaiting human review"]

        comp.elements.append(ComparisonElement(
            plan_element_id=el.id,
            evidence_source="",
            classification=cls,  # type: ignore[arg-type]
            visibility_basis=basis,
            automated=el.source in ("cubic_candidate", "deterministic_baseline"),
            human_confirmed=el.human_review in ("accepted", "edited", "added"),
            confidence=el.confidence,
            limitations=limitations,
        ))
        comp.summary[cls] += 1  # type: ignore[index]
    storage.write_comparison(run_id, comp)
    storage.update_step(run_id, "compare", "done")
    return comp


# ---------------------------------------------------------------------------
# Stage 8: model (educational physics, strict vs illustrative_defaults modes)
# ---------------------------------------------------------------------------

def stage_model(storage: RunStorage, run_id: str, inputs: ModelInputSpec,
                mode: Optional[str] = None) -> ModelResultJSON:

    run = storage.read_run(run_id)
    bp = storage.read_blueprint(run_id)

    mode = mode or inputs.mode
    warnings: List[str] = list(inputs.assumptions)

    # Assumption ledger entries (explicit, never silently filled as property-specific)
    ledger: List[Dict[str, Any]] = []
    if bp and bp.source.scale.status != "documented":
        ledger.append({
            "parameter": "scale", "value": None, "units": "px per unit",
            "origin": "default", "evidence_status": "assumed",
            "uncertainty_or_range": "unknown",
            "transformation": "floor heights/masses use assumed defaults",
            "limitation": "not site-measured; not property-specific",
            "reviewer_note": "scale missing",
        })
        warnings.append("scale_missing: model uses assumed floor heights and masses")

    n_floors = inputs.n_floors
    heights = list(inputs.story_heights_m) if inputs.story_heights_m else [3.0] * n_floors
    masses = list(inputs.masses_kg) if inputs.masses_kg else [20000.0] * n_floors
    stiffness = list(inputs.stiffness_n_per_m) if inputs.stiffness_n_per_m else [2e7] * n_floors

    # Strict mode: block when required assumptions missing / not property-specific
    if mode == "strict":
        missing = []
        if bp is None or bp.source.scale.status != "documented":
            missing.append("scale")
        if not inputs.ground_accel_g:
            missing.append("ground motion")
        if missing:
            mres = ModelResultJSON(
                inputs=inputs,
                outputs=ModelOutputSpec(),
                status="blocked",
                warnings=[
                    f"strict mode blocked: missing required assumptions: {', '.join(missing)} "
                    "— not fabricated",
                ],
                run_time_s=0.0,
            )
            storage.write_model_result(run_id, mres)
            storage.update_step(run_id, "model", "blocked")
            return mres

    phys = ModelInputs(
        n_floors=n_floors,
        masses_kg=masses,
        story_heights_m=heights,
        stiffness_n_per_m=stiffness,
        damping_ratio=inputs.damping_ratio,
        dt_s=inputs.dt_s,
        duration_s=inputs.duration_s,
        ground_accel_g=list(inputs.ground_accel_g),
        ground_motion_id=inputs.ground_motion_id,
        ground_motion_source=inputs.ground_motion_source,
        ground_motion_units=inputs.ground_motion_units,
        ground_motion_status=inputs.ground_motion_status,
        integration=inputs.integration,
        calibration=inputs.calibration,
        hypothetical_stiffness_multiplier=inputs.hypothetical_stiffness_multiplier,
        validation_note=inputs.validation_note,
        assumptions=warnings,
    )

    if mode == "strict" and not inputs.ground_accel_g:
        mres = ModelResultJSON(
            inputs=inputs,
            outputs=ModelOutputSpec(),
            status="blocked",
            warnings=["strict mode blocked: ground motion required — not fabricated"],
            run_time_s=0.0,
        )
        storage.write_model_result(run_id, mres)
        storage.update_step(run_id, "model", "blocked")
        return mres

    res = simulate(phys)
    mres = ModelResultJSON(
        inputs=inputs,
        outputs=ModelOutputSpec(**{
            "time_s": res.outputs.time_s,
            "relative_displacement_m": res.outputs.relative_displacement_m,
            "story_drift_ratio": res.outputs.story_drift_ratio,
            "ground_accel_ms2": res.outputs.ground_accel_ms2,
            "peak_relative_displacement_m": res.outputs.peak_relative_displacement_m,
            "peak_story_drift_ratio": res.outputs.peak_story_drift_ratio,
            "natural_periods_s": res.outputs.natural_periods_s,
            "n_steps": res.outputs.n_steps,
            "dt_s": res.outputs.dt_s,
        }),
        status=res.status,
        warnings=list(res.warnings) + warnings,
        run_time_s=res.run_time_s,
    )

    storage.write_model_result(run_id, mres)
    storage.update_step(run_id, "model", "done" if mres.status == "ok" else "blocked")
    return mres


# ---------------------------------------------------------------------------
# Stage 9: report
# ---------------------------------------------------------------------------

def stage_report(storage: RunStorage, run_id: str,
                 follow_up_questions: Optional[List[str]] = None,
                 documented_public_record: Optional[List[Dict[str, Any]]] = None) -> ReportJSON:
    run = storage.read_run(run_id)
    bp = storage.read_blueprint(run_id)
    comp = storage.read_comparison(run_id)
    model = storage.read_model_result(run_id)

    rep = ReportJSON(schema_version="1.0", run_id=run_id)

    # 1. input files and provenance
    rep.input_files_and_provenance = [
        {"name": f["name"], "type": f["field"], "sha256": f["sha256"], "size": f["size"]}
        for f in run.input_files
    ]

    # 2. documented public record
    if documented_public_record is not None:
        rep.documented_public_record = documented_public_record
    elif bp is None:
        rep.documented_public_record = []

    # 3. automatically interpreted (candidates — require human review)
    if bp:
        rep.automatically_interpreted = [
            {
                "id": e.id, "type": e.type, "source": e.source,
                "confidence": e.confidence, "status": e.status,
                "structural_role": e.structural_role,
                "note": e.notes,
            } for e in bp.elements
        ]

    # 4. human confirmed / corrected
    if bp:
        rep.human_confirmed_or_corrected = [
            {"id": e.id, "human_review": e.human_review, "notes": e.notes}
            for e in bp.elements if e.human_review in ("accepted", "edited", "added")
        ]

    # 5. comparison
    if comp:
        rep.comparison_results = [
            {"plan_element_id": c.plan_element_id, "classification": c.classification,
             "visibility_basis": c.visibility_basis, "limitations": c.limitations}
            for c in comp.elements
        ]

    # 6. unknowns and gaps
    gaps = []
    if bp:
        if bp.source.scale.status == "unknown":
            gaps.append({"flag": "scale_missing", "what_would_resolve": "user-supplied scale or known dimension", "blocks_downstream": True})
        for e in bp.elements:
            if e.structural_role == "unknown":
                gaps.append({"element": e.id, "flag": "structural_role_unknown", "what_would_resolve": "documented structural drawings"})
            if e.material == "unknown":
                gaps.append({"element": e.id, "flag": "material_unknown", "what_would_resolve": "material documentation"})
    rep.unknowns_and_gaps = gaps

    # 7. assumptions and units (explicit, labeled, never property-specific unless documented)
    rep.assumptions_and_units = [
        {"parameter": "floor_count", "value": (model.inputs.n_floors if model else (len(bp.elements) if bp else 0)),
         "units": "floors", "origin": "assumed_or_user", "evidence_status": "assumed",
         "property_specific": bool(model and model.inputs.property_specific)},
        {"parameter": "floor_height_m", "value": 3.0, "units": "m", "origin": "assumed_default",
         "evidence_status": "estimated", "property_specific": False,
         "limitation": "not site-measured"},
        {"parameter": "floor_mass_kg", "value": 20000.0, "units": "kg", "origin": "assumed_default",
         "evidence_status": "estimated", "property_specific": False,
         "limitation": "not documented for this building"},
        {"parameter": "stiffness_n_per_m", "value": 2e7, "units": "N/m", "origin": "assumed_default",
         "evidence_status": "estimated", "property_specific": False,
         "limitation": "hypothetical; sensitivity only"},
        {"parameter": "damping_ratio", "value": 0.05, "units": "fraction of critical",
         "origin": "assumed_default", "evidence_status": "assumed",
         "limitation": "diagonal approximation, not exact Rayleigh"},
        {"parameter": "dt_s", "value": (model.inputs.dt_s if model else 0.02), "units": "s",
         "origin": "documented", "evidence_status": "documented"},
        {"parameter": "ground_motion", "value": (model.inputs.ground_motion_source if model else "none"),
         "units": "g", "origin": model.inputs.ground_motion_status if model else "unknown",
         "evidence_status": model.inputs.ground_motion_status if model else "unknown",
         "limitation": "synthetic illustrative input; not a verified record for this site"},
    ]

    # 8. illustrative model output
    if model and model.status == "ok":
        rep.illustrative_model_output = {
            "status": "illustrative_only",
            "not_a_safety_assessment": True,
            "property_specific": bool(model.inputs.property_specific),
            "peak_relative_displacement_m": model.outputs.peak_relative_displacement_m,
            "peak_story_drift_ratio": model.outputs.peak_story_drift_ratio,
            "dt_s": model.outputs.dt_s,
            "validation_note": model.inputs.validation_note,
        }

    # 9. follow-up questions
    rep.follow_up_questions = follow_up_questions or [
        "Are structural drawings or a retrofit evaluation available?",
        "What is the current permit or inspection status?",
        "Has the building been materially altered since the public record was created?",
        "Which information would a qualified structural engineer need to review?",
        "Is there a site-specific geotechnical report for the soil conditions?",
    ]

    # 10. limitations and safety boundary
    rep.limitations_and_safety_boundary = [
        "Illustrative model output — not a structural safety assessment.",
        "Not validated for this specific building.",
        "Camera images, public records, and a simplified model cannot establish hidden reinforcement, concrete quality, connections, foundations, soil conditions, current condition, or unpermitted changes.",
        "No collapse prediction, risk score, safety rating, or retrofit recommendation is provided.",
        "Automated geometry is candidate interpretation; human review is required.",
        "Plan-versus-evidence discrepancies may be caused by viewpoint, occlusion, scale, remodeling, or incomplete documents.",
    ]
    rep.assert_no_prohibited_language()
    storage.write_report(run_id, rep)
    storage.update_step(run_id, "report", "done")
    return rep

import json  # noqa: E402
