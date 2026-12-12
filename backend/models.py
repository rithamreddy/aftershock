"""AFTERSHOCK backend — Pydantic data contracts mirroring the required JSON schemas.

run.json, blueprint.json, assumptions.json, comparison.json, report.json, model I/O.
Every field carries provenance / evidence status; nothing is silently inferred.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field, validator
import hashlib
import re
import uuid

# ---------------------------------------------------------------------------
# Shared enums / constants
# ---------------------------------------------------------------------------

EvidenceStatus = Literal["documented", "estimated", "assumed", "unknown"]
ReviewStatus = Literal["pending", "accepted", "edited", "added", "rejected"]
RunStatus = Literal["queued", "running", "done", "error", "blocked"]
ComparisonClass = Literal[
    "documented_match", "possible_discrepancy", "not_seen", "not_comparable"
]
ElementType = Literal[
    "wall", "room", "door", "window", "column_or_post_candidate",
    "opening", "stair_candidate", "unknown_mark",
]
GeometryKind = Literal["polyline", "rect", "point", "polygon"]

PROHIBITED_TERMS = [
    "safe", "unsafe", "collapse", "collapse probability", "risk score",
    "safety rating", "failure prediction", "building prediction",
    "retrofit recommendation", "danger", "habitability", "red flag",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_run_id() -> str:
    return uuid.uuid4().hex


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def assert_no_prohibited(text: str, where: str = "") -> None:
    """Flag prohibited terms only when used as affirmative claims.

    Denials (e.g. 'No collapse prediction is provided') are required by the
    safety boundary and are allowed; affirmative claims are not.
    """
    low = text.lower()
    negation_cues = ["not ", "no ", "never", "does not", "do not", "is not",
                     "are not", "cannot", "can not", "unable", "without", "nor"]
    # crude sentence split
    sentences = [s.strip() for s in re.split(r"[.!?]+", low) if s.strip()]
    for sentence in sentences:
        for term in PROHIBITED_TERMS:
            if re.search(r"\b" + re.escape(term) + r"\b", sentence):
                is_denial = any(cue in sentence for cue in negation_cues)
                if not is_denial:
                    raise ValueError(
                        f"Prohibited safety-verdict term {term!r} used affirmatively"
                        + (f" in {where}" if where else "")
                    )


# ---------------------------------------------------------------------------
# Geometry / element
# ---------------------------------------------------------------------------

class Geometry(BaseModel):
    kind: GeometryKind
    points_px: List[List[float]] = Field(default_factory=list)  # [[x,y], ...]
    rect_px: Optional[List[float]] = None  # [x, y, w, h]


class BlueprintElement(BaseModel):
    id: str
    type: ElementType
    geometry: Geometry
    thickness_px: Optional[float] = None
    source: Literal["cubic_candidate", "deterministic_baseline", "human_added", "human_edited"]
    confidence: Optional[float] = Field(None, ge=0, le=1)
    status: EvidenceStatus = "estimated"
    human_review: ReviewStatus = "pending"
    notes: str = ""
    # structural-evidence layer (all unknown unless documented)
    structural_role: str = "Unknown"
    vertical_continuity: str = "Unknown"
    material: str = "Unknown"
    foundation_connection: str = "Unknown"
    evidence_status: str = "Unknown"


class ScaleInfo(BaseModel):
    value: Optional[float] = None
    units: Optional[str] = None
    status: EvidenceStatus = "unknown"


class ImageInfo(BaseModel):
    original_width_px: int = 0
    original_height_px: int = 0
    render_dpi: Optional[int] = None
    transform: List[str] = Field(default_factory=list)  # recorded transforms


class BlueprintSource(BaseModel):
    filename: str
    page: int = 1
    sha256: str = ""
    source_status: Literal["user_uploaded", "prepared_demo", "illustrative_example"] = "user_uploaded"
    scale: ScaleInfo = Field(default_factory=ScaleInfo)


class BlueprintJSON(BaseModel):
    schema_version: str = "1.0"
    source: BlueprintSource = Field(default_factory=BlueprintSource)
    image: ImageInfo = Field(default_factory=ImageInfo)
    elements: List[BlueprintElement] = Field(default_factory=list)
    review: Dict[str, Any] = Field(default_factory=lambda: {"reviewed": False, "reviewer_note": ""})
    counters: Dict[str, int] = Field(default_factory=lambda: {
        "automated_candidates": 0, "human_confirmed": 0, "human_added": 0,
        "unresolved": 0, "unknown_scale": 0,
    })

    class Config:
        extra = "forbid"


# ---------------------------------------------------------------------------
# Evidence flags (review flags = evidence flags, never danger flags)
# ---------------------------------------------------------------------------

class EvidenceFlag(BaseModel):
    flag: str  # e.g. scale_missing, floor_count_unconfirmed, ...
    status: Literal["clear", "needs_review", "unknown"] = "unknown"
    evidence_basis: str = ""
    resolves_with: str = ""
    blocks_downstream: bool = False


# ---------------------------------------------------------------------------
# Assumption ledger
# ---------------------------------------------------------------------------

class AssumptionEntry(BaseModel):
    parameter: str
    value: Any
    units: str = ""
    origin: Literal["user", "document", "automated_estimate", "default", "synthetic"]
    evidence_status: EvidenceStatus = "assumed"
    uncertainty_or_range: str = ""
    transformation: str = ""
    limitation: str = ""
    reviewer_note: str = ""


class AssumptionsJSON(BaseModel):
    schema_version: str = "1.0"
    entries: List[AssumptionEntry] = Field(default_factory=list)
    generated_at: str = Field(default_factory=now_iso)


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

class ComparisonElement(BaseModel):
    plan_element_id: str
    evidence_source: str = ""
    classification: ComparisonClass = "not_comparable"
    visibility_basis: str = ""
    automated: bool = True
    human_confirmed: bool = False
    confidence: Optional[float] = Field(None, ge=0, le=1)
    limitations: List[str] = Field(default_factory=list)


class ComparisonJSON(BaseModel):
    schema_version: str = "1.0"
    registered: bool = False
    registration_quality: str = "Unknown"
    elements: List[ComparisonElement] = Field(default_factory=list)
    summary: Dict[str, int] = Field(default_factory=lambda: {
        "documented_match": 0, "possible_discrepancy": 0,
        "not_seen": 0, "not_comparable": 0,
    })


# ---------------------------------------------------------------------------
# Model inputs/outputs (mirrors physics contracts)
# ---------------------------------------------------------------------------

class ModelInputSpec(BaseModel):
    model_name: str = "educational_lumped_mass_shear_model"
    model_version: str = "1.0"
    n_floors: int = 3
    masses_kg: List[float] = Field(default_factory=lambda: [20000.0, 20000.0, 20000.0])
    story_heights_m: List[float] = Field(default_factory=lambda: [3.0, 3.0, 3.0])
    stiffness_n_per_m: List[float] = Field(default_factory=lambda: [2e7, 2e7, 2e7])
    damping_ratio: float = 0.05
    dt_s: float = 0.02
    duration_s: float = 20.0
    ground_accel_g: List[float] = Field(default_factory=list)
    ground_motion_id: str = ""
    ground_motion_source: str = "preloaded synthetic illustrative input"
    ground_motion_units: str = "g"
    ground_motion_status: Literal["documented", "estimated", "assumed", "unknown", "synthetic"] = "synthetic"
    integration: str = "Newmark average-acceleration (gamma=0.5, beta=0.25)"
    calibration: str = "none — illustrative only"
    hypothetical_stiffness_multiplier: float = 1.0
    validation_note: str = "Not validated for this specific building. Illustrative only."
    assumptions: List[str] = Field(default_factory=list)

    @validator("ground_accel_g", each_item=True)
    def _finite(cls, v):
        f = float(v)
        if not math_isfinite(f):
            raise ValueError("ground accel must be finite")
        return f


def math_isfinite(x) -> bool:
    try:
        return math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


import math  # noqa: E402  (used by validator above)


class ModelOutputSpec(BaseModel):
    time_s: List[float] = Field(default_factory=list)
    relative_displacement_m: List[List[float]] = Field(default_factory=list)
    story_drift_ratio: List[List[float]] = Field(default_factory=list)
    ground_accel_ms2: List[float] = Field(default_factory=list)
    peak_relative_displacement_m: List[float] = Field(default_factory=list)
    peak_story_drift_ratio: List[float] = Field(default_factory=list)
    n_steps: int = 0
    dt_s: float = 0.0


class ModelResultJSON(BaseModel):
    inputs: ModelInputSpec = Field(default_factory=ModelInputSpec)
    outputs: ModelOutputSpec = Field(default_factory=ModelOutputSpec)
    status: str = "ok"
    warnings: List[str] = Field(default_factory=list)
    run_time_s: float = 0.0


# ---------------------------------------------------------------------------
# Public-record property record (separate from uploaded case)
# ---------------------------------------------------------------------------

class PropertyFact(BaseModel):
    key: str
    value: str
    status: EvidenceStatus
    source_title: str
    source_url: str = ""
    source_api: str = ""
    source_published_at: Optional[str] = None
    source_checked_at: str
    notes: str = ""


class PropertyRecord(BaseModel):
    id: str = "demo-sf-001"
    address: str = ""
    parcel_id: Optional[str] = None
    neighborhood: Optional[str] = None
    board_of_supervisors_district: Optional[str] = None
    facts: List[PropertyFact] = Field(default_factory=list)
    scenario: Dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Run artifact (run.json)
# ---------------------------------------------------------------------------

class StepStatus(BaseModel):
    name: str
    status: RunStatus = "queued"
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    error: Optional[str] = None


class RunJSON(BaseModel):
    run_id: str = Field(default_factory=new_run_id)
    created_at: str = Field(default_factory=now_iso)
    input_files: List[Dict[str, Any]] = Field(default_factory=list)  # name, type, sha256, size
    user_metadata: Dict[str, Any] = Field(default_factory=dict)
    pipeline_version: str = "1.0"
    model_versions: Dict[str, str] = Field(default_factory=lambda: {"physics": "1.0"})
    device_runtime: str = "python"
    steps: List[StepStatus] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    status: RunStatus = "queued"
    output_provenance: Dict[str, str] = Field(default_factory=dict)  # artifact -> automated/human-confirmed/etc.

    def step(self, name: str) -> StepStatus:
        for s in self.steps:
            if s.name == name:
                return s
        s = StepStatus(name=name)
        self.steps.append(s)
        return s


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

class ReportJSON(BaseModel):
    schema_version: str = "1.0"
    run_id: str = ""
    generated_at: str = Field(default_factory=now_iso)
    input_files_and_provenance: List[Dict[str, Any]] = Field(default_factory=list)
    documented_public_record: List[Dict[str, Any]] = Field(default_factory=list)
    automatically_interpreted: List[Dict[str, Any]] = Field(default_factory=list)
    human_confirmed_or_corrected: List[Dict[str, Any]] = Field(default_factory=list)
    comparison_results: List[Dict[str, Any]] = Field(default_factory=list)
    unknowns_and_gaps: List[Dict[str, Any]] = Field(default_factory=list)
    assumptions_and_units: List[Dict[str, Any]] = Field(default_factory=list)
    illustrative_model_output: Optional[Dict[str, Any]] = None
    follow_up_questions: List[str] = Field(default_factory=list)
    limitations_and_safety_boundary: List[str] = Field(default_factory=list)

    def assert_no_prohibited_language(self) -> None:
        blob = self.json()
        assert_no_prohibited(blob, "report")

