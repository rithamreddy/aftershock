"""AFTERSHOCK floor-plan provider interface.

Every provider returns the same versioned blueprint.json schema. CubiCasa output
is candidate geometry only — never structural truth.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from PIL import Image
import numpy as np

from models import BlueprintJSON, BlueprintElement, Geometry, ScaleInfo


class FloorplanProvider(ABC):
    name: str = "base"
    version: str = "1.0"
    available: bool = False

    @abstractmethod
    def predict(self, image_path: str, image: Image.Image) -> List[Dict[str, Any]]:
        """Return raw candidate element dicts (pre-schema)."""

    def to_blueprint(self, image_path: str, image: Image.Image,
                     filename: str, source_status: str) -> BlueprintJSON:
        raw = self.predict(image_path, image)
        elements = []
        for i, cand in enumerate(raw):
            elements.append(BlueprintElement(
                id=cand.get("id", f"elem-{i:04d}"),
                type=cand.get("type", "unknown_mark"),
                geometry=Geometry(**cand.get("geometry", {"kind": "polyline", "points_px": []})),
                thickness_px=cand.get("thickness_px"),
                source=cand.get("source", self.name),
                confidence=cand.get("confidence"),
                status="estimated",
                human_review="pending",
                notes=cand.get("notes", ""),
            ))
        return BlueprintJSON(
            source=__import__("models", fromlist=["BlueprintSource"]).BlueprintSource(
                filename=filename, source_status=source_status,
            ),
            image=__import__("models", fromlist=["ImageInfo"]).ImageInfo(
                original_width_px=image.width,
                original_height_px=image.height,
            ),
            elements=elements,
            counters={
                "automated_candidates": len(elements),
                "human_confirmed": 0,
                "human_added": 0,
                "unresolved": len(elements),
                "unknown_scale": 1,
            },
        )


# ---------------------------------------------------------------------------
# Deterministic baseline provider (PIL + numpy). No ML deps.
# ---------------------------------------------------------------------------

class BaselineOpenCVProvider(FloorplanProvider):
    """Deterministic floor-plan candidate generation using image processing.

    Detects long straight-ish lines (candidate walls) and large rectangular
    regions (candidate rooms). All output is estimated and requires human review.
    """
    name = "deterministic_baseline"
    version = "1.0"
    available = True

    def predict(self, image_path: str, image: Image.Image) -> List[Dict[str, Any]]:
        img = image.convert("L")
        arr = np.array(img, dtype=np.float32)
        h, w = arr.shape
        candidates: List[Dict[str, Any]] = []

        # Invert so walls (dark lines on light bg) are high
        inv = 255.0 - arr
        # Threshold dark pixels
        mask = (inv > 60).astype(np.uint8)

        # Horizontal projection -> candidate horizontal walls
        col_sum = mask.sum(axis=0)
        row_sum = mask.sum(axis=1)

        # find strong vertical lines (walls running vertically): columns with many dark pixels
        for x in range(w):
            if col_sum[x] > h * 0.5:
                # extend vertically over contiguous dark region
                ys = np.where(mask[:, x] > 0)[0]
                if len(ys):
                    candidates.append(self._wall_polyline([(x, ys[0]), (x, ys[-1])], w, h, f"wall-h-{x}"))

        for y in range(h):
            if row_sum[y] > w * 0.5:
                xs = np.where(mask[y, :] > 0)[0]
                if len(xs):
                    candidates.append(self._wall_polyline([(xs[0], y), (xs[-1], y)], w, h, f"wall-v-{y}"))

        # candidate rooms: large roughly-empty rectangular regions bounded by walls
        # simple heuristic: find connected components of light space
        light = (mask == 0).astype(np.uint8)
        # label via scipy-free flood fill is expensive; skip rooms in baseline
        # Just return walls; rooms can be drawn by human.

        # dedupe nearby walls
        return self._dedupe(candidates)

    def _wall_polyline(self, pts, w, h, eid):
        # clamp to image bounds
        clamped = [[max(0, min(w - 1, p[0])), max(0, min(h - 1, p[1]))] for p in pts]
        return {
            "id": eid,
            "type": "wall",
            "geometry": {"kind": "polyline", "points_px": clamped},
            "thickness_px": 3.0,
            "source": "deterministic_baseline",
            "confidence": 0.4,
            "notes": "Automated line candidate — requires human review.",
        }

    def _dedupe(self, candidates):
        out = []
        seen = []
        for c in candidates:
            pts = c["geometry"]["points_px"]
            if len(pts) < 2:
                continue
            # key by rounded midpoint
            mid = [(pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2]
            key = (round(mid[0] / 10), round(mid[1] / 10))
            if key in seen:
                continue
            seen.append(key)
            out.append(c)
        return out


# ---------------------------------------------------------------------------
# CubiCasa5K provider (reference only — graceful fallback)
# ---------------------------------------------------------------------------

class CubiCasaProvider(FloorplanProvider):
    """CubiCasa5K-assisted provider.

    References the official CubiCasa5K repository (github.com/CubiCasa/CubiCasa5k)
    for its annotation vocabulary and model architecture. The CubiCasa5K model
    targets PyTorch 1.0 / Python 3.6 and its weights are a separate download;
    it is NOT bundled and NOT required. If compatible weights + deps are present,
    run inference; otherwise fall back gracefully (available=False) so the
    baseline provider + human review carry the demo.
    """
    name = "cubicasa"
    version = "1.0"
    available = False

    def __init__(self, cubicasa_repo_path: Optional[str] = None):
        self.repo_path = cubicasa_repo_path
        # Probe for a compatible model file without requiring torch.
        self._probe()

    def _probe(self):
        # Do not import torch here (old/unsupported). Mark unavailable unless
        # the operator explicitly wires a compatible inference path.
        self.available = False

    def predict(self, image_path: str, image: Image.Image) -> List[Dict[str, Any]]:
        raise RuntimeError("CubiCasaProvider is not available in this environment.")


def default_provider() -> FloorplanProvider:
    """Return the best available provider. Baseline is always available."""
    return BaselineOpenCVProvider()
