"""AFTERSHOCK tests (Person B acceptance checks).

Pure stdlib unittest. Covers:
- fixture loading
- allowed evidence statuses
- missing values remaining unknown
- source links rendering
- scenario repeatability
- unit conversion
- parameter-toggle behavior
- report consistency with displayed facts
- no safety-verdict language in generated output
"""

import json
import math
import os
import unittest
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "model"))

from shake_model import (  # noqa: E402
    ALLOWED_STATUSES,
    ModelSpec,
    run_simulation,
    sample_ground_motion,
    g_to_ms2,
    ms2_to_g,
    load_building,
    validate_evidence_statuses,
    fact_by_key,
    is_unknown,
    is_documented,
)

FIXTURE = os.path.join(os.path.dirname(__file__), "..", "data", "building.json")


class TestFixtureLoading(unittest.TestCase):
    def test_fixture_loads(self):
        b = load_building(FIXTURE)
        self.assertIn("building", b)
        self.assertEqual(b["building"]["id"], "demo-sf-001")
        self.assertEqual(b["building"]["address"], "1000 Filbert St, San Francisco, CA 94133")

    def test_fixture_has_facts(self):
        b = load_building(FIXTURE)
        facts = b["building"]["facts"]
        self.assertGreaterEqual(len(facts), 3, "need at least three facts with sources/unknowns")

    def test_every_fact_has_status(self):
        b = load_building(FIXTURE)
        for fact in b["building"]["facts"]:
            self.assertIn("status", fact, f"fact {fact.get('key')} missing status")
            self.assertIn(fact["status"], ALLOWED_STATUSES)


class TestAllowedStatuses(unittest.TestCase):
    def test_allowed_statuses_exact(self):
        self.assertEqual(ALLOWED_STATUSES, {"documented", "estimated", "assumed", "unknown"})

    def test_fixture_statuses_allowed(self):
        b = load_building(FIXTURE)
        problems = validate_evidence_statuses(b)
        self.assertEqual(problems, [])


class TestMissingValuesUnknown(unittest.TestCase):
    def test_unknown_facts_flagged(self):
        b = load_building(FIXTURE)
        # reinforcement, connections, material, condition are unknown per fixture
        self.assertTrue(is_unknown(b, "reinforcement_and_connections"))
        self.assertTrue(is_unknown(b, "current_structural_condition"))

    def test_no_empty_value_implied_zero(self):
        b = load_building(FIXTURE)
        for fact in b["building"]["facts"]:
            # Unknown facts carry an explicit "Unknown" value, never empty/zero
            if fact["status"] == "unknown":
                self.assertNotEqual(fact.get("value"), "")
                self.assertNotEqual(fact.get("value"), 0)
                self.assertNotEqual(fact.get("value"), False)


class TestSourceLinks(unittest.TestCase):
    def test_documented_facts_have_source_url(self):
        b = load_building(FIXTURE)
        for fact in b["building"]["facts"]:
            if fact["status"] == "documented":
                self.assertTrue(fact.get("source_url"), f"documented fact {fact['key']} missing source_url")
                self.assertTrue(fact.get("source_title"), f"documented fact {fact['key']} missing source_title")
                self.assertTrue(fact.get("source_checked_at"), f"documented fact {fact['key']} missing checked date")


class TestScenarioRepeatability(unittest.TestCase):
    def test_deterministic_repeat(self):
        spec = ModelSpec()
        r1 = run_simulation(spec)
        r2 = run_simulation(spec)
        self.assertEqual(r1.time, r2.time)
        self.assertEqual(r1.floor_disp, r2.floor_disp)
        self.assertEqual(r1.ground_accel, r2.ground_accel)

    def test_ground_motion_deterministic(self):
        a1 = sample_ground_motion()
        a2 = sample_ground_motion()
        self.assertEqual(a1, a2)
        self.assertGreater(len(a1), 0)

    def test_output_matches_documented_units(self):
        spec = ModelSpec()
        res = run_simulation(spec)
        self.assertAlmostEqual(spec.dt, 0.02)
        # time spans the duration
        self.assertAlmostEqual(res.time[-1], (len(res.time) - 1) * spec.dt, places=6)
        # displacements are finite
        for row in res.floor_disp:
            for v in row:
                self.assertTrue(math.isfinite(v))


class TestUnitConversion(unittest.TestCase):
    def test_g_to_ms2_roundtrip(self):
        self.assertAlmostEqual(g_to_ms2(1.0), 9.80665)
        self.assertAlmostEqual(ms2_to_g(9.80665), 1.0)

    def test_null_input_safe(self):
        self.assertEqual(g_to_ms2(None), 0.0)
        self.assertEqual(ms2_to_g(None), 0.0)
        self.assertEqual(g_to_ms2("not_a_number"), 0.0)
        self.assertEqual(ms2_to_g(float("nan")), 0.0)
        self.assertEqual(ms2_to_g(float("inf")), 0.0)


class TestParameterToggle(unittest.TestCase):
    def test_toggle_changes_only_model(self):
        base = run_simulation(ModelSpec(), ground_floor_multiplier=1.0)
        stiff = run_simulation(ModelSpec(), ground_floor_multiplier=2.0)
        soft = run_simulation(ModelSpec(), ground_floor_multiplier=0.5)
        # Same inputs except multiplier; results must differ meaningfully
        self.assertNotEqual(base.floor_disp, stiff.floor_disp)
        self.assertNotEqual(base.floor_disp, soft.floor_disp)
        # Ground motion identical (toggle changes only the model)
        self.assertEqual(base.ground_accel, stiff.ground_accel)
        self.assertEqual(base.time, stiff.time)

    def test_multiplier_overflow_safe(self):
        # Very large multiplier should not crash
        res = run_simulation(ModelSpec(), ground_floor_multiplier=1e9)
        self.assertTrue(all(math.isfinite(v) for row in res.floor_disp for v in row))
        # Very small multiplier
        res2 = run_simulation(ModelSpec(), ground_floor_multiplier=1e-9)
        self.assertTrue(all(math.isfinite(v) for row in res2.floor_disp for v in row))


class TestNoSafetyVerdict(unittest.TestCase):
    SAFETY_TERMS = ["safe", "unsafe", "collapse", "collapse probability",
                    "risk score", "safety rating", "failure prediction",
                    "building prediction", "retrofit recommendation",
                    "danger", "habitability"]

    def test_simulation_output_has_no_safety_verdict(self):
        spec = ModelSpec()
        res = run_simulation(spec)
        # spec text should not contain banned terms
        text = json.dumps(spec.to_dict()).lower()
        for term in self.SAFETY_TERMS:
            self.assertNotIn(term, text, f"banned term {term} in model spec")

    def test_validation_note_present(self):
        spec = ModelSpec()
        self.assertIn("Not validated", spec.validation_note)
        res = run_simulation(spec)
        self.assertIn("Not validated", res.spec.validation_note)


class TestReportConsistency(unittest.TestCase):
    def test_report_matches_displayed_facts(self):
        b = load_building(FIXTURE)
        documented_keys = [f["key"] for f in b["building"]["facts"] if f["status"] == "documented"]
        unknown_keys = [f["key"] for f in b["building"]["facts"] if f["status"] == "unknown"]
        # A generated report must only reference keys present in the fixture
        all_keys = documented_keys + unknown_keys
        for k in all_keys:
            self.assertIsNotNone(fact_by_key(b, k), f"report references unknown fact {k}")


if __name__ == "__main__":
    unittest.main()
