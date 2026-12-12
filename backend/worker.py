"""AFTERSHOCK worker — simple background job queue for the run pipeline."""

from __future__ import annotations

import threading
import time
from typing import Optional, Dict, Any, List

from .storage import RunStorage, default_storage
from .pipeline import (
    stage_ingest, stage_render, stage_normalize, stage_parse, stage_register,
    stage_compare, stage_model, stage_report, STAGE_NAMES,
)
from .models import RunJSON, ModelInputSpec, BlueprintJSON
from .providers import default_provider


class Worker:
    """Single-threaded background worker. Runs stages sequentially per run."""

    def __init__(self, storage: Optional[RunStorage] = None):
        self.storage = storage or default_storage
        self._thread: Optional[threading.Thread] = None
        self._stop = False
        self._lock = threading.Lock()
        self.current_run: Optional[str] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop = False
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop = True
        if self._thread:
            self._thread.join(timeout=2)

    def _loop(self) -> None:
        while not self._stop:
            run_id = self._claim_next()
            if run_id is None:
                time.sleep(0.5)
                continue
            self.current_run = run_id
            try:
                self._process_run(run_id)
            except Exception as exc:  # pragma: no cover - top-level guard
                run = self.storage.read_run(run_id)
                if run:
                    run.errors.append(str(exc))
                    run.status = "error"
                    self.storage.write_run(run)
            finally:
                self.current_run = None

    def _claim_next(self) -> Optional[str]:
        """Find the oldest queued/running run not yet complete."""
        root = self.storage.root
        best = None
        best_time = None
        for d in sorted(root.iterdir()):
            if not d.is_dir():
                continue
            run_json = d / "run.json"
            if not run_json.exists():
                continue
            import json
            with open(run_json) as f:
                data = json.load(f)
            status = data.get("status", "queued")
            if status in ("queued", "running"):
                ct = data.get("created_at", "")
                if best_time is None or ct < best_time:
                    best = data.get("run_id")
                    best_time = ct
        return best

    def _process_run(self, run_id: str) -> None:
        storage = self.storage
        run = storage.read_run(run_id)
        if not run:
            return

        # ingest already done at upload time; mark done
        storage.update_step(run_id, "ingest", "done")

        # 2. render
        storage.update_step(run_id, "render", "running")
        try:
            stage_render(storage, run_id)
        except Exception as e:
            storage.update_step(run_id, "render", "error", error=str(e))
            return

        # 3. normalize
        storage.update_step(run_id, "normalize", "running")
        try:
            stage_normalize(storage, run_id)
        except Exception as e:
            storage.update_step(run_id, "normalize", "error", error=str(e))
            return

        # 4. parse
        storage.update_step(run_id, "parse", "running")
        try:
            stage_parse(storage, run_id)
        except Exception as e:
            storage.update_step(run_id, "parse", "error", error=str(e))
            return

        # 5. review — pending human action; mark done (review canvas saves later)
        storage.update_step(run_id, "review", "done")

        # 6. register
        storage.update_step(run_id, "register", "running")
        try:
            stage_register(storage, run_id)
        except Exception as e:
            storage.update_step(run_id, "register", "error", error=str(e))
            return

        # 7. compare — plan-only unless evidence + registration present
        storage.update_step(run_id, "compare", "running")
        try:
            has_evidence = any(f["field"] in ("evidence_images", "video") for f in run.input_files)
            stage_compare(storage, run_id, evidence_registered=False, registration_quality="Unknown")
        except Exception as e:
            storage.update_step(run_id, "compare", "error", error=str(e))
            return

        # 8. model — explicit illustrative defaults by default (not strict)
        storage.update_step(run_id, "model", "running")
        try:
            model_inputs = ModelInputSpec(mode="illustrative_defaults", property_specific=False)
            um = run.user_metadata or {}
            if "n_floors" in um:
                model_inputs.n_floors = int(um["n_floors"])
            stage_model(storage, run_id, model_inputs, mode="illustrative_defaults")
        except Exception as e:
            storage.update_step(run_id, "model", "error", error=str(e))
            return

        # 9. report
        storage.update_step(run_id, "report", "running")
        try:
            stage_report(storage, run_id)
        except Exception as e:
            storage.update_step(run_id, "report", "error", error=str(e))
            return

        storage.complete_run(run_id, "done")


worker = Worker()
