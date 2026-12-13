import json
import math
import unittest

from services.api import assessment as a
from services.api.models import assert_no_prohibited


class TestDemand(unittest.TestCase):
    def test_site_coefficients_site_d(self):
        d = a.site_demand(1.652, 0.761, "D")
        self.assertAlmostEqual(d["fa"], 1.0)
        self.assertAlmostEqual(d["fv"], 1.5)
        self.assertAlmostEqual(d["bse2n"]["sx1_g"], 1.1415, places=3)
        self.assertAlmostEqual(d["bse1n"]["sxs_g"], 1.652 * 2 / 3, places=6)
        self.assertAlmostEqual(a.site_demand(0.5, 0.2, "D")["fa"], 1.4)
        self.assertTrue(a.site_demand(1.0, 0.4, None)["site_class_assumed"])

    def test_spectrum_shape(self):
        lvl = {"sxs_g": 1.5, "sx1_g": 0.9}  # Ts = 0.6 s
        self.assertAlmostEqual(a.spectral_accel(lvl, 0.0), 0.6)
        self.assertAlmostEqual(a.spectral_accel(lvl, 0.3), 1.5)
        self.assertAlmostEqual(a.spectral_accel(lvl, 1.0), 0.9)


class TestWalls(unittest.TestCase):
    def test_p807_table_points(self):
        self.assertEqual(a.plf("stucco", 0.5), 330)
        self.assertEqual(a.plf("plywood", 2.0), 565)
        self.assertEqual(a.plf("horizontal_sheathing", 4.0), 0)
        self.assertEqual(a.plf("stucco", 2.0), 0)

    def test_story_backbone_sums_length_times_plf(self):
        ten_ft = 10 / a.FT_PER_M
        wall = {"x1": 0, "y1": 0, "x2": ten_ft, "y2": 0, "external": True, "openings_m": 0}
        fin = {"exterior": "stucco", "interior": "plaster_wood_lath"}
        bb = a.story_backbone([wall], "x", fin)
        self.assertAlmostEqual(bb[1], 10 * (330 + 440) * a.N_PER_LB, places=3)
        self.assertEqual(a.story_backbone([wall], "y", fin)[1], 0)


class TestResponse(unittest.TestCase):
    rec = a.load_records()[0]

    def test_rigid_oscillator_sa_equals_pga(self):
        pga = max(abs(x) for x in self.rec["accel"])
        self.assertAlmostEqual(a.elastic_sa_g(self.rec["accel"], self.rec["dt"], 0.02), pga, delta=0.05 * pga)

    def test_strong_stays_small_weak_passes_limit(self):
        m, h = [60000.0], [3.0]
        strong = [[s * 50e6 for s in (0, 1, 2, 2, 2, 2, 2)]]
        weak = [[s * 5e3 for s in (0, 1, 2, 2, 2, 2, 0)]]
        args = (self.rec["accel"], self.rec["dt"], 1.0, 2 * math.pi / 0.3)
        self.assertLess(a.peak_story_drift_pct(m, h, strong, *args), 0.5)
        self.assertGreater(a.peak_story_drift_pct(m, h, weak, *args), a.DRIFT_LIMIT_PCT)


class TestBuilding(unittest.TestCase):
    def test_hero_soft_story(self):
        r = a.assess_building("sf-1371-024")
        items = {i["item"]: i for i in r["tier1"]["items"]}
        for name in ("Weak story", "Soft story", "Openings"):
            self.assertEqual(items[name]["status"], "NC", name)
        self.assertEqual(items["Liquefaction"]["evidence"], "documented")
        ws = r["weak_story"]["directions"][r["weak_story"]["governing_direction"]]
        self.assertGreater(ws["levels"]["bse2n"]["p_exceed"], ws["levels"]["bse1n"]["p_exceed"])
        assert_no_prohibited(json.dumps(r), "assessment output")

    def test_added_plywood_raises_capacity(self):
        base = a.assess_building("sf-1371-024")["weak_story"]["directions"]["x"]
        more = a.assess_building("sf-1371-024", 40.0)["weak_story"]["directions"]["x"]
        self.assertGreater(more["median_capacity_sa_g"], base["median_capacity_sa_g"])
        self.assertGreater(more["stories"][0]["peak_strength_kN"], base["stories"][0]["peak_strength_kN"])

    def test_findings_for_every_wood_sample(self):
        with open(a.os.path.join(a.DATA_DIR, "buildings", "index.json")) as fh:
            ids = [b["id"] for b in json.load(fh) if b["structural_system"].upper() in a.WOOD_TYPES]
        for bid in ids:
            r = a.assess_building(bid)
            self.assertTrue(r["actions"], bid)
            sev = [w["severity"] for w in r["weaknesses"]]
            self.assertEqual(sev, sorted(sev, key=["major", "moderate", "minor"].index), bid)
            assert_no_prohibited(json.dumps(r["weaknesses"] + r["actions"]), bid)
        hero = a.assess_building("sf-1371-024")
        self.assertEqual(hero["weaknesses"][0]["id"], "weak_ground_floor")
        self.assertEqual(hero["weaknesses"][0]["figure"], "26%")
        self.assertIn("Price out strengthening the ground floor", [x["title"] for x in hero["actions"]])
        retro = a.assess_building("sf-0481-001")
        self.assertNotIn("Price out strengthening the ground floor", [x["title"] for x in retro["actions"]])
        self.assertNotIn("major", [w["severity"] for w in retro["weaknesses"]])  # retrofit not in the wall model
        modern = a.assess_building("sf-3578-090")  # 2003: outside P-807 scope
        self.assertNotIn("large_drift", [w["id"] for w in modern["weaknesses"]])

    def test_non_wood_not_applicable(self):
        r = a.assess_building("sf-0621-008")
        self.assertFalse(r["applicable"])
        assert_no_prohibited(json.dumps(r))


class TestEndpoint(unittest.TestCase):
    def test_routes(self):
        from fastapi.testclient import TestClient
        from services.api.main import app
        c = TestClient(app)
        r = c.get("/api/assessment/sf-1371-024?added_plywood_m=10")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["weak_story"]["added_plywood_m"], 10.0)
        self.assertEqual(c.get("/api/assessment/..%2Fsecrets").status_code, 404)
        self.assertEqual(c.get("/api/assessment/sf-9999-999").status_code, 404)
        self.assertEqual(c.get("/api/assessment/sf-1371-024?added_plywood_m=-1").status_code, 422)


if __name__ == "__main__":
    unittest.main()
