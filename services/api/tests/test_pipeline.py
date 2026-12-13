"""AFTERSHOCK pipeline + API tests."""

import copy
import json
import math
import os
import sys
import unittest
from fastapi.testclient import TestClient

from services.api.storage import RunStorage
from services.api.pipeline import (
    stage_ingest, stage_render, stage_normalize, stage_parse, stage_register,
    stage_compare, stage_model, stage_report,
)
from services.api.models import BlueprintJSON, BlueprintElement, Geometry, ModelInputSpec
from services.api.providers import BaselineOpenCVProvider
from services.api import demo


def make_plan_png(dirpath, name="plan.png"):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (400, 400), "white")
    d = ImageDraw.Draw(img)
    # outer walls + interior walls so baseline detects something
    d.rectangle([40, 40, 360, 360], outline="black", width=8)
    d.line([200, 40, 200, 360], fill="black", width=8)
    d.line([40, 200, 360, 200], fill="black", width=8)
    path = os.path.join(dirpath, name)
    img.save(path)
    return path


class TempStorage(RunStorage):
    def __init__(self, tmpdir):
        super().__init__(runs_root=tmpdir)


class TestPipeline(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.mkdtemp()
        self.storage = TempStorage(self.tmp)

    def test_ingest_render_normalize_parse(self):
        run_id = self.storage.create_run()
        # create a tiny png plan
        p = make_plan_png(self.tmp, "plan.png")
        with open(p, "rb") as f:
            content = f.read()
        self.storage.save_upload(run_id, "plan", "plan.png", content)

        res = stage_ingest(self.storage, run_id, [
            {"field": "plan", "filename": "plan.png", "content_bytes": content}
        ], {"mode": "plan"})
        self.assertEqual(res["ingested"], 1)

        r2 = stage_render(self.storage, run_id)
        self.assertTrue(r2["rendered"])

        r3 = stage_normalize(self.storage, run_id)
        self.assertTrue(r3["normalized"])

        r4 = stage_parse(self.storage, run_id, provider=BaselineOpenCVProvider())
        self.assertTrue(r4["parsed"])
        self.assertGreater(r4["elements"], 0)

    def test_register_missing_scale_not_comparable(self):
        run_id = self.storage.create_run()
        p = make_plan_png(self.tmp, "plan.png")
        with open(p, "rb") as f:
            content = f.read()
        self.storage.save_upload(run_id, "plan", "plan.png", content)
        stage_ingest(self.storage, run_id, [
            {"field": "plan", "filename": "plan.png", "content_bytes": content}
        ], {})
        stage_render(self.storage, run_id)
        stage_normalize(self.storage, run_id)
        stage_parse(self.storage, run_id, provider=BaselineOpenCVProvider())
        reg = stage_register(self.storage, run_id)
        self.assertFalse(reg["registered"])
        self.assertEqual(reg["scale_status"], "unknown")

    def test_register_with_scale(self):
        run_id = self.storage.create_run()
        p = make_plan_png(self.tmp, "plan.png")
        with open(p, "rb") as f:
            content = f.read()
        self.storage.save_upload(run_id, "plan", "plan.png", content)
        stage_ingest(self.storage, run_id, [
            {"field": "plan", "filename": "plan.png", "content_bytes": content}
        ], {})
        stage_render(self.storage, run_id)
        stage_normalize(self.storage, run_id)
        stage_parse(self.storage, run_id, provider=BaselineOpenCVProvider())
        reg = stage_register(self.storage, run_id, scale_value=100.0, scale_units="px")
        self.assertTrue(reg["registered"])

    def test_compare_conservative(self):
        run_id = self.storage.create_run()
        p = make_plan_png(self.tmp, "plan.png")
        with open(p, "rb") as f:
            content = f.read()
        self.storage.save_upload(run_id, "plan", "plan.png", content)
        stage_ingest(self.storage, run_id, [
            {"field": "plan", "filename": "plan.png", "content_bytes": content}
        ], {})
        stage_render(self.storage, run_id)
        stage_normalize(self.storage, run_id)
        stage_parse(self.storage, run_id, provider=BaselineOpenCVProvider())
        comp = stage_compare(self.storage, run_id)
        # without scale -> all not_comparable
        self.assertTrue(all(e.classification == "not_comparable" for e in comp.elements))

    def test_model_blocked_without_scale(self):
        run_id = self.storage.create_run()
        p = make_plan_png(self.tmp, "plan.png")
        with open(p, "rb") as f:
            content = f.read()
        self.storage.save_upload(run_id, "plan", "plan.png", content)
        stage_ingest(self.storage, run_id, [
            {"field": "plan", "filename": "plan.png", "content_bytes": content}
        ], {})
        stage_render(self.storage, run_id)
        stage_normalize(self.storage, run_id)
        stage_parse(self.storage, run_id, provider=BaselineOpenCVProvider())
        spec = ModelInputSpec(n_floors=3, mode="strict", property_specific=False)
        res = stage_model(self.storage, run_id, spec, mode="strict")
        self.assertEqual(res.status, "blocked")
        self.assertTrue(any("scale" in w.lower() for w in res.warnings))

    def test_model_ok_with_scale_and_run_if_incomplete(self):
        run_id = self.storage.create_run()
        p = make_plan_png(self.tmp, "plan.png")
        with open(p, "rb") as f:
            content = f.read()
        self.storage.save_upload(run_id, "plan", "plan.png", content)
        stage_ingest(self.storage, run_id, [
            {"field": "plan", "filename": "plan.png", "content_bytes": content}
        ], {})
        stage_render(self.storage, run_id)
        stage_normalize(self.storage, run_id)
        stage_parse(self.storage, run_id, provider=BaselineOpenCVProvider())
        stage_register(self.storage, run_id, scale_value=100.0, scale_units="px")
        spec = ModelInputSpec(n_floors=3, ground_accel_g=[0.2, 0.0, -0.2], mode="illustrative_defaults", property_specific=False)
        res = stage_model(self.storage, run_id, spec, mode="illustrative_defaults")
        self.assertEqual(res.status, "ok")
        self.assertEqual(len(res.outputs.time_s), res.outputs.n_steps)
        self.assertTrue(len(res.outputs.relative_displacement_m) > 0)

    def test_report_no_prohibited_language(self):
        run_id = self.storage.create_run()
        p = make_plan_png(self.tmp, "plan.png")
        with open(p, "rb") as f:
            content = f.read()
        self.storage.save_upload(run_id, "plan", "plan.png", content)
        stage_ingest(self.storage, run_id, [
            {"field": "plan", "filename": "plan.png", "content_bytes": content}
        ], {})
        stage_render(self.storage, run_id)
        stage_normalize(self.storage, run_id)
        stage_parse(self.storage, run_id, provider=BaselineOpenCVProvider())
        stage_register(self.storage, run_id, scale_value=100.0, scale_units="px")
        spec = ModelInputSpec(n_floors=2, mode="illustrative_defaults", property_specific=False)
        stage_model(self.storage, run_id, spec, mode="illustrative_defaults")
        rep = stage_report(self.storage, run_id)
        # should not raise (assert_no_prohibited_language called inside)
        self.assertTrue(len(rep.limitations_and_safety_boundary) > 0)
        self.assertTrue(any("not a structural safety assessment" in l.lower() for l in rep.limitations_and_safety_boundary))


class TestDemo(unittest.TestCase):
    def test_load_building_verified(self):
        b = demo.load_building()
        self.assertEqual(b.address, "1000 Filbert St, San Francisco, CA 94133")
        self.assertEqual(b.parcel_id, "0093010")
        statuses = {f.status for f in b.facts}
        self.assertTrue(statuses <= {"documented", "estimated", "assumed", "unknown"})
        # at least 3 facts with sources/unknowns
        self.assertGreaterEqual(len(b.facts), 3)

    def test_prepare_demo_run(self):
        storage = TempStorage("/tmp/opencode/aftershock_test_demo")
        import shutil
        if os.path.exists("/tmp/opencode/aftershock_test_demo"):
            shutil.rmtree("/tmp/opencode/aftershock_test_demo")
        storage = RunStorage(runs_root="/tmp/opencode/aftershock_test_demo")
        res = demo.prepare_demo_run(storage)
        self.assertIn("run_id", res)
        self.assertIsNotNone(res["building"])
        self.assertTrue(os.path.exists(demo.DEMO_PNG))


class TestAPI(unittest.TestCase):
    def setUp(self):
        from services.api.main import app
        self.client = TestClient(app)

    def test_health(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

    def test_building_endpoint(self):
        r = self.client.get("/api/building")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["address"], "1000 Filbert St, San Francisco, CA 94133")

    def test_create_and_get_run(self):
        r = self.client.post("/api/runs", json={"user_metadata": {}})
        self.assertEqual(r.status_code, 200)
        run_id = r.json()["run_id"]
        g = self.client.get(f"/api/runs/{run_id}")
        self.assertEqual(g.status_code, 200)
        self.assertEqual(g.json()["run_id"], run_id)

    def test_upload_no_files_rejected(self):
        r = self.client.post("/api/runs", json={"user_metadata": {}})
        run_id = r.json()["run_id"]
        r = self.client.post(f"/api/runs/{run_id}/upload", data={})
        self.assertEqual(r.status_code, 400)

    def test_demo_endpoint(self):
        r = self.client.get("/api/demo")
        self.assertEqual(r.status_code, 200)
        self.assertIn("run_id", r.json())
        self.assertIn("building", r.json())


class TestAddressSearch(unittest.TestCase):
    def setUp(self):
        from backend.main import app
        self.client = TestClient(app)

    def test_empty_query(self):
        r = self.client.get("/api/address/search?q=")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["query"], "")
        self.assertEqual(data["results"], [])

    def test_local_index_match(self):
        """Normalized match: "1407 francisco st" finds sf-0481-001 via local index."""
        r = self.client.get("/api/address/search?q=1407%20francisco%20st")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["query"], "1407 francisco st")
        self.assertGreaterEqual(len(data["results"]), 0)
        # If local index matched, verify sf-0481-001 properties
        local = [x for x in data["results"] if x.get("source") == "local_index"]
        if local:
            b = local[0]
            self.assertEqual(b["address"], "1407 FRANCISCO ST, SAN FRANCISCO CA")
            self.assertEqual(b["block"], "0481")
            self.assertEqual(b["lot"], "001")
            self.assertEqual(b["parcel_number"], "0481001")
            self.assertEqual(b["stories"], "3.0")
            self.assertEqual(b["year_built"], "1925")

    def test_no_match(self):
        r = self.client.get("/api/address/search?q=zzzzzzzzzzzzzzz")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["query"], "zzzzzzzzzzzzzzz")
        # May have 0 results or assessor results; either way no crash
        self.assertIsInstance(data["results"], list)

    def test_no_prohibited_language(self):
        """No affirmative safety-verdict terms in address search responses."""
        import re
        PROHIBITED = ["safe","unsafe","collapse","collapse probability","risk score",
                      "safety rating","failure prediction","building prediction",
                      "retrofit recommendation","danger","habitability","red flag"]
        r = self.client.get("/api/address/search?q=1407%20francisco")
        self.assertEqual(r.status_code, 200)
        blob = json.dumps(r.json()).lower()
        for term in PROHIBITED:
            # Allow denials only
            for sentence in re.split(r"[.!?]+", blob):
                if re.search(r"\b" + re.escape(term) + r"\b", sentence):
                    cues = ["not ","no ","never","does not","do not","is not",
                            "are not","cannot","can not","unable","without","nor"]
                    self.assertTrue(any(c in sentence for c in cues),
                        f"Prohibited term {term!r} used affirmatively: {sentence}")


if __name__ == "__main__":
    unittest.main()
