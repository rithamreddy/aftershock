"""AFTERSHOCK physics tests — Person B acceptance gate.

Covers: matrix dimensions, zero-motion/zero-initial-state, g conversion,
hand-checked simple input, repeatability, NaN/Inf safety, invalid-input errors,
drift correctness, hypothetical multiplier isolation, time-step metadata,
chart-value equality, missing-assumption handling.
"""

import copy
import json
import math
import os
import sys
import unittest

from services.api.physics import (  # noqa: E402
    ModelInputs, ModelResult, simulate, result_to_json, validate_inputs_no_silent_fill,
    build_mass_matrix, build_stiffness_matrix, build_damping_matrix,
    g_to_ms2, ms2_to_g, _newmark_step, _solve_linear, _synthetic_ground_motion,
    natural_periods_s,
)


class TestPhysicsMatrix(unittest.TestCase):
    def test_mass_matrix_dimensions(self):
        for n in (1, 2, 5):
            M = build_mass_matrix([1000.0] * n)
            self.assertEqual(len(M), n)
            self.assertEqual(all(len(r) == n for r in M), True)
            for i in range(n):
                self.assertAlmostEqual(M[i][i], 1000.0)
                for j in range(n):
                    if i != j:
                        self.assertAlmostEqual(M[i][j], 0.0)

    def test_stiffness_matrix_dimensions(self):
        for n in (1, 2, 5):
            K = build_stiffness_matrix(n, [1e6] * n)
            self.assertEqual(len(K), n)
            self.assertEqual(all(len(r) == n for r in K), True)

    def test_stiffness_symmetric_positive(self):
        n = 3
        K = build_stiffness_matrix(n, [1e6, 1e6, 1e6])
        for i in range(n):
            for j in range(n):
                self.assertAlmostEqual(K[i][j], K[j][i])
            self.assertGreater(K[i][i], 0)


class TestZeroMotionZeroInitial(unittest.TestCase):
    def test_zero_motion_zero_response(self):
        inputs = ModelInputs(
            n_floors=3,
            masses_kg=[10000.0] * 3,
            story_heights_m=[3.0] * 3,
            stiffness_n_per_m=[1e7] * 3,
            damping_ratio=0.05,
            dt_s=0.02,
            duration_s=5.0,
            ground_accel_g=[0.0] * 250,
        )
        res = simulate(inputs)
        for row in res.outputs.relative_displacement_m:
            for v in row:
                self.assertAlmostEqual(v, 0.0, places=12)
        for row in res.outputs.story_drift_ratio:
            for v in row:
                self.assertAlmostEqual(v, 0.0, places=12)

    def test_zero_initial_state_respected(self):
        inputs = ModelInputs(
            n_floors=1,
            masses_kg=[10000.0],
            story_heights_m=[3.0],
            stiffness_n_per_m=[1e7],
            damping_ratio=0.05,
            dt_s=0.02,
            duration_s=1.0,
            ground_accel_g=[0.0] * 50,
        )
        res = simulate(inputs)
        self.assertEqual(res.outputs.relative_displacement_m[0], [0.0])


class TestUnitConversion(unittest.TestCase):
    def test_g_to_ms2(self):
        self.assertAlmostEqual(g_to_ms2(1.0), 9.80665)
        self.assertAlmostEqual(ms2_to_g(9.80665), 1.0)
    def test_null_safe(self):
        self.assertEqual(g_to_ms2(None), 0.0)
        self.assertEqual(g_to_ms2(float("nan")), 0.0)
        self.assertEqual(g_to_ms2(float("inf")), 0.0)
        self.assertEqual(ms2_to_g(None), 0.0)


class TestHandCheckedSimpleInput(unittest.TestCase):
    def test_one_floor_static_response(self):
        """Single floor under constant 1 g ground acceleration. Displacement
        must be bounded, oppose the motion (negative for positive input), and
        stay on the order of the static deflection m*a_g/k."""
        inputs = ModelInputs(
            n_floors=1,
            masses_kg=[10000.0],
            story_heights_m=[3.0],
            stiffness_n_per_m=[1e7],
            damping_ratio=0.05,
            dt_s=0.01,
            duration_s=2.0,
            ground_accel_g=[1.0] * 200,  # 1 g constant
        )
        res = simulate(inputs)
        all_disp = [v for row in res.outputs.relative_displacement_m for v in row]
        # bounded, no NaN/Inf
        for v in all_disp:
            self.assertTrue(math.isfinite(v))
        # direction: opposes ground motion (mean negative for positive input)
        mean_disp = sum(all_disp) / len(all_disp)
        self.assertLess(mean_disp, 0.0)
        # order of magnitude near static deflection m*a_g/k = 0.0098 m
        static = 10000.0 * 9.80665 / 1e7
        peak = max(abs(v) for v in all_disp)
        self.assertLess(peak, static * 5)  # within 5x of static

    def test_one_floor_hand_checked_static_deflection(self):
        """Hand-checked 1-DOF: with damping, a sustained step ground acceleration
        settles to the static relative deflection u = -m*a_g/k.
        m=10000 kg, ag=0.5 g -> m*ag = 4903.3 N, k=1e7 N/m -> u=-0.00049033 m."""
        inputs = ModelInputs(
            n_floors=1,
            masses_kg=[10000.0],
            story_heights_m=[3.0],
            stiffness_n_per_m=[1e7],
            damping_ratio=0.2,  # higher damping to settle faster
            dt_s=0.005,
            duration_s=10.0,
            ground_accel_g=[0.5] * 2000,  # sustained 0.5 g step
        )
        res = simulate(inputs)
        expected = -(10000.0 * 0.5 * 9.80665) / 1e7
        final = res.outputs.relative_displacement_m[-1][0]
        self.assertAlmostEqual(final, expected, places=4)

    def test_natural_periods_hand_checked(self):
        """Hand-checked natural periods for a 2-floor shear building.
        m=[10000,10000] kg, k=[1e7,1e7] N/m.
        Eigenvalues of M^-1 K: lambda1=(3-sqrt(5))/2 * k/m, lambda2=(3+sqrt(5))/2 * k/m.
        k/m=1000. lambda1=381.966, lambda2=2618.034.
        omega1=19.544, omega2=51.167. T1=0.3214s, T2=0.1228s."""
        M = build_mass_matrix([10000.0, 10000.0])
        K = build_stiffness_matrix(2, [1e7, 1e7])
        periods = natural_periods_s(M, K)
        self.assertEqual(len(periods), 2)
        for p in periods:
            self.assertTrue(math.isfinite(p))
        # shortest period ~0.1228s, longest ~0.3214s
        self.assertAlmostEqual(periods[0], 0.1228, places=3)
        self.assertAlmostEqual(periods[1], 0.3214, places=3)



class TestRepeatability(unittest.TestCase):
    def test_identical_inputs_identical_outputs(self):
        inputs = ModelInputs(
            n_floors=3,
            masses_kg=[10000.0, 12000.0, 11000.0],
            story_heights_m=[3.0, 3.0, 3.0],
            stiffness_n_per_m=[1e7, 1.2e7, 1.1e7],
            damping_ratio=0.05,
            dt_s=0.02,
            duration_s=5.0,
        )
        r1 = simulate(inputs)
        r2 = simulate(inputs)
        self.assertEqual(r1.outputs.time_s, r2.outputs.time_s)
        self.assertEqual(r1.outputs.relative_displacement_m, r2.outputs.relative_displacement_m)
        self.assertEqual(r1.outputs.story_drift_ratio, r2.outputs.story_drift_ratio)


class TestNaNInfSafety(unittest.TestCase):
    def test_no_nan_inf_for_valid_inputs(self):
        inputs = ModelInputs(
            n_floors=5,
            masses_kg=[10000.0] * 5,
            story_heights_m=[3.0] * 5,
            stiffness_n_per_m=[1e7] * 5,
            damping_ratio=0.05,
            dt_s=0.02,
            duration_s=10.0,
        )
        res = simulate(inputs)
        for row in res.outputs.relative_displacement_m:
            for v in row:
                self.assertTrue(math.isfinite(v))
        for row in res.outputs.story_drift_ratio:
            for v in row:
                self.assertTrue(math.isfinite(v))
        for v in res.outputs.ground_accel_ms2:
            self.assertTrue(math.isfinite(v))


class TestInvalidInputs(unittest.TestCase):
    def test_negative_mass_rejected(self):
        inputs = ModelInputs(
            n_floors=2, masses_kg=[10000.0, -1000.0],
            story_heights_m=[3.0, 3.0], stiffness_n_per_m=[1e7, 1e7],
        )
        with self.assertRaises(ValueError):
            simulate(inputs)

    def test_nonpositive_height_rejected(self):
        inputs = ModelInputs(
            n_floors=2, masses_kg=[10000.0, 10000.0],
            story_heights_m=[3.0, 0.0], stiffness_n_per_m=[1e7, 1e7],
        )
        with self.assertRaises(ValueError):
            simulate(inputs)

    def test_mismatched_array_lengths_rejected(self):
        inputs = ModelInputs(
            n_floors=3, masses_kg=[10000.0] * 2,
            story_heights_m=[3.0] * 3, stiffness_n_per_m=[1e7] * 3,
        )
        with self.assertRaises(ValueError):
            simulate(inputs)

    def test_invalid_dt_rejected(self):
        inputs = ModelInputs(
            n_floors=1, masses_kg=[10000.0],
            story_heights_m=[3.0], stiffness_n_per_m=[1e7], dt_s=0.0,
        )
        with self.assertRaises(ValueError):
            simulate(inputs)


class TestDriftCorrectness(unittest.TestCase):
    def test_drift_uses_floor_relative_difference(self):
        inputs = ModelInputs(
            n_floors=2,
            masses_kg=[10000.0, 10000.0],
            story_heights_m=[3.0, 3.0],
            stiffness_n_per_m=[1e7, 1e7],
            damping_ratio=0.05,
            dt_s=0.02,
            duration_s=1.0,
            ground_accel_g=[0.5] * 50,
        )
        res = simulate(inputs)
        # drift[0] = x0 / h0 ; drift[1] = (x1 - x0) / h1
        row = res.outputs.relative_displacement_m[-1]
        d0 = row[0] / 3.0
        d1 = (row[1] - row[0]) / 3.0
        self.assertAlmostEqual(res.outputs.story_drift_ratio[-1][0], d0, places=6)
        self.assertAlmostEqual(res.outputs.story_drift_ratio[-1][1], d1, places=6)


class TestHypotheticalMultiplierIsolation(unittest.TestCase):
    def test_only_intended_stiffness_entry_changes(self):
        base = ModelInputs(
            n_floors=3,
            masses_kg=[10000.0] * 3,
            story_heights_m=[3.0] * 3,
            stiffness_n_per_m=[1e7, 1e7, 1e7],
            damping_ratio=0.05,
            dt_s=0.02,
            duration_s=5.0,
            hypothetical_stiffness_multiplier=1.0,
        )
        alt = copy.deepcopy(base)
        alt.hypothetical_stiffness_multiplier = 0.5
        rb = simulate(base)
        ra = simulate(alt)
        # Ground motion identical
        self.assertEqual(rb.outputs.ground_accel_ms2, ra.outputs.ground_accel_ms2)
        # Results must differ (ground floor softened)
        self.assertNotEqual(rb.outputs.relative_displacement_m, ra.outputs.relative_displacement_m)
        # But only the model changed — inputs except multiplier identical
        base_dict = base.to_dict()
        alt_dict = alt.to_dict()
        diff_keys = [k for k in base_dict if base_dict[k] != alt_dict[k]]
        self.assertEqual(diff_keys, ["hypothetical_stiffness_multiplier"])


class TestTimeStepMetadata(unittest.TestCase):
    def test_dt_recorded_in_outputs(self):
        inputs = ModelInputs(
            n_floors=2, masses_kg=[10000.0] * 2,
            story_heights_m=[3.0] * 2, stiffness_n_per_m=[1e7] * 2,
            dt_s=0.005, duration_s=2.0,
        )
        res = simulate(inputs)
        self.assertAlmostEqual(res.outputs.dt_s, 0.005)
        self.assertAlmostEqual(res.outputs.time_s[-1], (res.outputs.n_steps - 1) * 0.005, places=6)


class TestChartValuesEqualStoredJSON(unittest.TestCase):
    def test_serialized_outputs_match_ui_values(self):
        inputs = ModelInputs(
            n_floors=3, masses_kg=[10000.0] * 3,
            story_heights_m=[3.0] * 3, stiffness_n_per_m=[1e7] * 3,
            dt_s=0.02, duration_s=4.0,
        )
        res = simulate(inputs)
        js = result_to_json(res)
        # round trip
        back = js["outputs"]
        self.assertEqual(len(back["time_s"]), len(res.outputs.time_s))
        self.assertEqual(len(back["relative_displacement_m"]), len(res.outputs.relative_displacement_m))
        self.assertAlmostEqual(back["relative_displacement_m"][0][0], res.outputs.relative_displacement_m[0][0])
        self.assertAlmostEqual(back["peak_relative_displacement_m"][0], res.outputs.peak_relative_displacement_m[0])


class TestMissingAssumptionsLabeled(unittest.TestCase):
    def test_no_ground_motion_warns_synthetic_default(self):
        inputs = ModelInputs(
            n_floors=2, masses_kg=[10000.0] * 2,
            story_heights_m=[3.0] * 2, stiffness_n_per_m=[1e7] * 2,
            ground_accel_g=[],  # empty -> synthetic default
        )
        res = simulate(inputs)
        self.assertTrue(any("synthetic" in w.lower() for w in res.warnings))
        self.assertEqual(len(res.outputs.ground_accel_ms2), res.outputs.n_steps)


class TestOneFloorCase(unittest.TestCase):
    def test_one_floor_works(self):
        inputs = ModelInputs(
            n_floors=1, masses_kg=[10000.0],
            story_heights_m=[3.0], stiffness_n_per_m=[1e7],
            damping_ratio=0.05, dt_s=0.02, duration_s=2.0,
        )
        res = simulate(inputs)
        self.assertEqual(res.outputs.n_steps, int(round(2.0 / 0.02)))
        self.assertTrue(all(len(row) == 1 for row in res.outputs.relative_displacement_m))


class TestMalformedInputClearError(unittest.TestCase):
    def test_nonfinite_damping_rejected(self):
        inputs = ModelInputs(
            n_floors=1, masses_kg=[10000.0],
            story_heights_m=[3.0], stiffness_n_per_m=[1e7],
            damping_ratio=float("nan"),
        )
        with self.assertRaises(ValueError):
            simulate(inputs)


if __name__ == "__main__":
    unittest.main()
