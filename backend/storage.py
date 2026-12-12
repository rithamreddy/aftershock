"""AFTERSHOCK storage — per-run artifact directory management.

Runs live under runs/<run_id>/ with immutable original inputs and normalized
derivatives stored separately. All artifact reads/writes are atomic.
Uploads APPEND to run.input_files (deduplicated by sha256) so multiple files
across requests survive instead of replacing earlier ones.
"""

from __future__ import annotations

import os
import tempfile
import json
from typing import Any, Dict, List, Optional
from pathlib import Path
from datetime import datetime, timezone

from .models import RunJSON, BlueprintJSON, AssumptionsJSON, ComparisonJSON, ModelResultJSON, ReportJSON, new_run_id, now_iso


class RunStorage:
    def __init__(self, runs_root: str = "runs"):
        self.root = Path(runs_root)
        self.root.mkdir(parents=True, exist_ok=True)

    def run_dir(self, run_id: str) -> Path:
        d = self.root / run_id
        d.mkdir(parents=True, exist_ok=True)
        (d / "input").mkdir(parents=True, exist_ok=True)
        (d / "normalized").mkdir(parents=True, exist_ok=True)
        (d / "cubicasa").mkdir(parents=True, exist_ok=True)
        (d / "model").mkdir(parents=True, exist_ok=True)
        return d

    def create_run(self, run_id: Optional[str] = None) -> str:
        run_id = run_id or new_run_id()
        self.run_dir(run_id)
        self.write_json(Path(self.root, run_id, "run.json"), RunJSON(run_id=run_id).model_dump())
        return run_id

    def _atomic_write_json(self, path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_", suffix=".json")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, indent=2, default=str)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def write_json(self, path: Path, data: Any) -> None:
        self._atomic_write_json(path, data)

    def read_json(self, path: Path) -> Optional[Any]:
        if not path.exists():
            return None
        with open(path, "r") as f:
            return json.load(f)

    @staticmethod
    def _sha256_bytes(content: bytes) -> str:
        import hashlib
        return hashlib.sha256(content).hexdigest()

    @staticmethod
    def _safe_filename(filename: str) -> str:
        base = os.path.basename(filename)
        base = "".join(c if c.isalnum() or c in "._- " else "_" for c in base)
        return base

    def save_upload(self, run_id: str, field_name: str, filename: str, content: bytes) -> Dict[str, Any]:
        """Save an original upload immutably under input/.

        Appends to run.input_files. Deduplicates by sha256 so re-uploading the
        same bytes does not create duplicate entries. Returns metadata dict.
        """
        run = self.read_run(run_id)
        if run is None:
            raise ValueError(f"run {run_id} not found")

        digest = self._sha256_bytes(content)
        # Deduplicate by hash
        for existing in run.input_files:
            if existing.get("sha256") == digest:
                return existing

        safe = self._safe_filename(filename)
        dest = self.run_dir(run_id) / "input" / safe
        # Avoid clobbering an existing file with same name but different content
        if dest.exists() and dest.read_bytes() != content:
            stem, ext = os.path.splitext(safe)
            dest = self.run_dir(run_id) / "input" / f"{stem}_{digest[:8]}{ext}"
        dest.write_bytes(content)

        meta = {
            "name": dest.name,
            "original_name": filename,
            "field": field_name,
            "size": len(content),
            "sha256": digest,
            "saved_at": now_iso(),
        }
        run.input_files.append(meta)
        self.write_run(run)
        return meta

    # ---- run.json ----
    def read_run(self, run_id: str) -> Optional[RunJSON]:
        data = self.read_json(self.run_dir(run_id) / "run.json")
        if data is None:
            return None
        return RunJSON(**data)

    def write_run(self, run: RunJSON) -> None:
        self.write_json(Path(self.root, run.run_id, "run.json"), run.model_dump())

    def update_step(self, run_id: str, name: str, status: str = "running",
                    started_at: Optional[str] = None, completed_at: Optional[str] = None,
                    warnings: Optional[List[str]] = None, error: Optional[str] = None) -> None:
        run = self.read_run(run_id)
        if run is None:
            return
        step = run.step(name)
        step.status = status  # type: ignore[assignment]
        if started_at:
            step.started_at = started_at
        if completed_at:
            step.completed_at = completed_at
        if warnings is not None:
            step.warnings = warnings
        if error is not None:
            step.error = error
        run.status = status  # type: ignore[assignment]
        self.write_run(run)

    def complete_run(self, run_id: str, status: str = "done") -> None:
        run = self.read_run(run_id)
        if run:
            run.status = status  # type: ignore[assignment]
            self.write_run(run)

    # ---- artifacts ----
    def write_blueprint(self, run_id: str, bp: BlueprintJSON) -> None:
        self.write_json(Path(self.root, run_id, "blueprint.json"), bp.model_dump())

    def read_blueprint(self, run_id: str) -> Optional[BlueprintJSON]:
        data = self.read_json(Path(self.root, run_id, "blueprint.json"))
        return BlueprintJSON(**data) if data else None

    def write_assumptions(self, run_id: str, a: AssumptionsJSON) -> None:
        self.write_json(Path(self.root, run_id, "assumptions.json"), a.model_dump())

    def read_assumptions(self, run_id: str) -> Optional[AssumptionsJSON]:
        data = self.read_json(Path(self.root, run_id, "assumptions.json"))
        return AssumptionsJSON(**data) if data else None

    def write_comparison(self, run_id: str, c: ComparisonJSON) -> None:
        self.write_json(Path(self.root, run_id, "comparison.json"), c.model_dump())

    def read_comparison(self, run_id: str) -> Optional[ComparisonJSON]:
        data = self.read_json(Path(self.root, run_id, "comparison.json"))
        return ComparisonJSON(**data) if data else None

    def write_model_result(self, run_id: str, r: ModelResultJSON) -> None:
        self.write_json(Path(self.root, run_id, "model", "response.json"), r.model_dump())
        self.write_json(Path(self.root, run_id, "model", "scenario.json"), r.inputs.model_dump())

    def read_model_result(self, run_id: str) -> Optional[ModelResultJSON]:
        data = self.read_json(Path(self.root, run_id, "model", "response.json"))
        return ModelResultJSON(**data) if data else None

    def write_report(self, run_id: str, rep: ReportJSON) -> None:
        self.write_json(Path(self.root, run_id, "report.json"), rep.model_dump())

    def read_report(self, run_id: str) -> Optional[ReportJSON]:
        data = self.read_json(Path(self.root, run_id, "report.json"))
        return ReportJSON(**data) if data else None

    def list_artifacts(self, run_id: str) -> List[str]:
        d = self.run_dir(run_id)
        files = []
        for p in d.rglob("*"):
            if p.is_file() and not p.name.startswith(".tmp_"):
                files.append(str(p.relative_to(d)))
        return sorted(files)


# module-level default storage
default_storage = RunStorage()
