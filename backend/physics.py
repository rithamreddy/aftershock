"""AFTERSHOCK physics engine — deterministic educational lumped-mass shear model.

Implements the base-excited multi-degree-of-freedom shear building:

    M u¨(t) + C u˙(t) + K u(t) = -M * 1 * a_g(t)

where u is floor displacement relative to the moving ground.

Strictly educational. Outputs are relative movement inside a simplified model,
NOT a structural safety assessment, collapse prediction, or retrofit design.

All units are SI internally:
  mass: kg, stiffness: N/m, height: m, acceleration: m/s^2,
  displacement: m, time: s, damping ratio: dimensionless fraction of critical.
"""

from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass, field, asdict
from typing import List, Optional

G_TO_MS2 = 9.80665  # m/s^2 per 1 g


# ---------------------------------------------------------------------------
# Unit conversion (tested)
# ---------------------------------------------------------------------------

def g_to_ms2(g: float) -> float:
    """Convert fraction of g to m/s^2. Non-finite input -> 0.0 (never NaN/Inf)."""
    try:
        v = float(g)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(v):
        return 0.0
    return v * G_TO_MS2


def ms2_to_g(ms2: float) -> float:
    try:
        v = float(ms2)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(v):
        return 0.0
    return v / G_TO_MS2


# ---------------------------------------------------------------------------
# Data contracts (mirrors the required JSON schemas)
# ---------------------------------------------------------------------------

@dataclass
class ModelInputs:
    """Fully documented educational model inputs. Every field has units + origin."""
    model_name: str = "educational_lumped_mass_shear_model"
    model_version: str = "1.0"
    n_floors: int = 3
    masses_kg: List[float] = field(default_factory=lambda: [20000.0, 20000.0, 20000.0])
    story_heights_m: List[float] = field(default_factory=lambda: [3.0, 3.0, 3.0])
    stiffness_n_per_m: List[float] = field(default_factory=lambda: [2e7, 2e7, 2e7])
    damping_ratio: float = 0.05  # fraction of critical
    dt_s: float = 0.02
    duration_s: float = 20.0
    ground_accel_g: List[float] = field(default_factory=list)  # fraction of g
    ground_motion_id: str = ""
    ground_motion_source: str = "preloaded synthetic illustrative input"
    ground_motion_units: str = "g (fraction of gravity)"
    ground_motion_status: str = "synthetic"  # documented | estimated | assumed | synthetic | unknown
    integration: str = "Newmark average-acceleration (gamma=0.5, beta=0.25)"
    calibration: str = "none — illustrative only"
    hypothetical_stiffness_multiplier: float = 1.0  # ground floor only
    validation_note: str = "Not validated for this specific building. Illustrative only."
    assumptions: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ModelOutputs:
    """Serialized model outputs — chart values must equal these within tolerance."""
    time_s: List[float] = field(default_factory=list)
    # relative displacement of each floor w.r.t. ground, m: [n_steps][n_floors]
    relative_displacement_m: List[List[float]] = field(default_factory=list)
    # inter-story drift ratio: [n_steps][n_floors] (floor 0 drift = x0 / h0)
    story_drift_ratio: List[List[float]] = field(default_factory=list)
    # ground acceleration m/s^2: [n_steps]
    ground_accel_ms2: List[float] = field(default_factory=list)
    peak_relative_displacement_m: List[float] = field(default_factory=list)  # per floor
    peak_story_drift_ratio: List[float] = field(default_factory=list)  # per floor interface
    natural_periods_s: List[float] = field(default_factory=list)  # undamped natural periods
    n_steps: int = 0
    dt_s: float = 0.0


@dataclass
class ModelResult:
    inputs: ModelInputs
    outputs: ModelOutputs
    status: str = "ok"  # ok | blocked | assumed_defaults
    warnings: List[str] = field(default_factory=list)
    run_time_s: float = 0.0


# ---------------------------------------------------------------------------
# Matrix construction
# ---------------------------------------------------------------------------

def build_mass_matrix(masses_kg: List[float]) -> List[List[float]]:
    n = len(masses_kg)
    M = [[0.0] * n for _ in range(n)]
    for i, m in enumerate(masses_kg):
        if not math.isfinite(m) or m <= 0:
            raise ValueError(f"mass[{i}] must be a positive finite number, got {m!r}")
        M[i][i] = m
    return M


def build_stiffness_matrix(
    n_floors: int,
    stiffness_n_per_m: List[float],
    ground_floor_multiplier: float = 1.0,
) -> List[List[float]]:
    """Story i connects floor i-1 (ground for i=0) to floor i. Ground floor
    stiffness is scaled by ground_floor_multiplier (hypothetical sensitivity)."""
    if len(stiffness_n_per_m) < n_floors:
        raise ValueError("stiffness_n_per_m must have at least n_floors entries")
    K = [[0.0] * n_floors for _ in range(n_floors)]
    for i in range(n_floors):
        ki = stiffness_n_per_m[i]
        if not math.isfinite(ki) or ki <= 0:
            raise ValueError(f"stiffness[{i}] must be a positive finite number, got {ki!r}")
        if i == 0:
            ki = ki * ground_floor_multiplier
        K[i][i] += ki
        if i - 1 >= 0:
            K[i - 1][i - 1] += ki
            K[i][i - 1] -= ki
            K[i - 1][i] -= ki
    return K


def build_damping_matrix(
    M: List[List[float]],
    K: List[List[float]],
    damping_ratio: float,
) -> List[List[float]]:
    """Rayleigh-style diagonal damping approximation:
       C_ii = 2 * zeta * sqrt(K_ii * M_ii). Documented, bounded, stable."""
    n = len(M)
    C = [[0.0] * n for _ in range(n)]
    for i in range(n):
        kd = max(K[i][i], 1e-12)
        mi = max(M[i][i], 1e-12)
        C[i][i] = 2.0 * damping_ratio * math.sqrt(kd * mi)
    return C


def natural_periods_s(
    M: List[List[float]],
    K: List[List[float]],
) -> List[float]:
    """Undamped natural periods of the fixed-base shear building.

    Solves the generalized symmetric eigenproblem K phi = omega^2 M phi via the
    symmetric matrix A = M^{-1/2} K M^{-1/2} using the Jacobi eigenvalue
    algorithm. Periods T = 2*pi/omega, returned shortest-to-longest.
    Documented purely for educational reference; not a structural prediction.
    """
    n = len(M)
    # A = M^{-1/2} K M^{-1/2} (symmetric)
    A = [[0.0] * n for _ in range(n)]
    for i in range(n):
        mi = math.sqrt(max(M[i][i], 1e-12))
        for j in range(n):
            mj = math.sqrt(max(M[j][j], 1e-12))
            A[i][j] = K[i][j] / (mi * mj)

    # Jacobi eigenvalue algorithm on symmetric A
    V = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    B = [row[:] for row in A]
    for _ in range(100):
        # find largest off-diagonal
        p, q, maxv = 0, 1, 0.0
        for i in range(n):
            for j in range(i + 1, n):
                if abs(B[i][j]) > maxv:
                    maxv = abs(B[i][j])
                    p, q = i, j
        if maxv < 1e-13:
            break
        app, aqq, apq = B[p][p], B[q][q], B[p][q]
        if apq == 0.0:
            continue
        theta = (aqq - app) / (2.0 * apq)
        t = 1.0 / (abs(theta) + math.sqrt(1.0 + theta * theta))
        if theta < 0:
            t = -t
        c = 1.0 / math.sqrt(1.0 + t * t)
        s = t * c
        # rotate rows/cols p, q
        for k in range(n):
            bkp, bkq = B[k][p], B[k][q]
            B[k][p] = c * bkp - s * bkq
            B[k][q] = s * bkp + c * bkq
        for k in range(n):
            bpk, bqk = B[p][k], B[q][k]
            B[p][k] = c * bpk - s * bqk
            B[q][k] = s * bpk + c * bqk
        for k in range(n):
            vkp, vkq = V[k][p], V[k][q]
            V[k][p] = c * vkp - s * vkq
            V[k][q] = s * vkp + c * vkq
        B[p][p] = c * c * app + s * s * aqq - 2.0 * s * c * apq
        B[q][q] = s * s * app + c * c * aqq + 2.0 * s * c * apq
        B[p][q] = 0.0
        B[q][p] = 0.0

    eigenvals = [max(B[i][i], 0.0) for i in range(n)]
    eigenvals.sort(reverse=True)  # largest eigenvalue -> shortest period first
    periods = []
    for ev in eigenvals:
        if ev <= 0:
            periods.append(float("inf"))
        else:
            periods.append(2.0 * math.pi / math.sqrt(ev))
    return periods


# ---------------------------------------------------------------------------
# Linear solver (Gaussian elimination, partial pivot)
# ---------------------------------------------------------------------------

def _solve_linear(A: List[List[float]], b: List[float]) -> List[float]:
    n = len(A)
    aug = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-14:
            raise ValueError(f"Singular/stiff matrix at column {col}")
        if piv != col:
            aug[col], aug[piv] = aug[piv], aug[col]
        pivval = aug[col][col]
        for r in range(col + 1, n):
            factor = aug[r][col] / pivval
            for c in range(col, n + 1):
                aug[r][c] -= factor * aug[col][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = aug[i][n] - sum(aug[i][j] * x[j] for j in range(i + 1, n))
        x[i] = s / aug[i][i]
    return x


# ---------------------------------------------------------------------------
# Newmark average-acceleration step
# ---------------------------------------------------------------------------

def _newmark_step(
    M, C, K, x, xd, xdd, force, dt,
    gamma: float = 0.5, beta: float = 0.25,
):
    n = len(x)
    dt2 = dt * dt
    a0 = 1.0 / (beta * dt2)
    a1 = gamma / (beta * dt)
    a2 = 1.0 / (beta * dt)
    a3 = 1.0 / (2.0 * beta) - 1.0
    a4 = gamma / beta - 1.0
    a5 = dt / 2.0 * (gamma / beta - 2.0)

    Keff = [[K[i][j] + a0 * M[i][j] + a1 * C[i][j] for j in range(n)] for i in range(n)]
    peff = [0.0] * n
    for i in range(n):
        m_term = sum(M[i][k] * (a0 * x[k] + a2 * xd[k] + a3 * xdd[k]) for k in range(n))
        c_term = sum(C[i][k] * (a1 * x[k] + a4 * xd[k] + a5 * xdd[k]) for k in range(n))
        peff[i] = force[i] + m_term + c_term
    x_next = _solve_linear(Keff, peff)
    a_next = [a0 * (x_next[i] - x[i]) - a2 * xd[i] - a3 * xdd[i] for i in range(n)]
    for i in range(n):
        xd[i] = xd[i] + dt * ((1.0 - gamma) * xdd[i] + gamma * a_next[i])
        xdd[i] = a_next[i]
        x[i] = x_next[i]


# ---------------------------------------------------------------------------
# Core simulation
# ---------------------------------------------------------------------------

def simulate(inputs: ModelInputs) -> ModelResult:
    """Run a deterministic simulation. Identical inputs -> identical outputs."""
    import time
    t0 = time.perf_counter()

    warnings: List[str] = []
    status = "ok"
    n = inputs.n_floors

    # Validate core arrays
    if n < 1:
        raise ValueError("n_floors must be >= 1")
    if len(inputs.masses_kg) < n:
        raise ValueError("masses_kg must have at least n_floors entries")
    if len(inputs.story_heights_m) < n:
        raise ValueError("story_heights_m must have at least n_floors entries")
    if not math.isfinite(inputs.dt_s) or inputs.dt_s <= 0:
        raise ValueError("dt_s must be a positive finite number")
    if not math.isfinite(inputs.duration_s) or inputs.duration_s <= 0:
        raise ValueError("duration_s must be a positive finite number")
    if not math.isfinite(inputs.damping_ratio) or inputs.damping_ratio < 0:
        raise ValueError("damping_ratio must be non-negative")

    masses = inputs.masses_kg[:n]
    heights = inputs.story_heights_m[:n]
    for h in heights:
        if not math.isfinite(h) or h <= 0:
            raise ValueError(f"story_heights_m entries must be positive finite, got {h!r}")
    stiffness = inputs.stiffness_n_per_m[:n]

    # Undamped natural periods (educational reference, not a prediction)
    try:
        periods = natural_periods_s(
            build_mass_matrix(masses),
            build_stiffness_matrix(n, stiffness),
        )
    except Exception:
        periods = [float("inf")] * n

    # Ground motion: validate, resample to dt if needed, convert to m/s^2
    dt = inputs.dt_s
    n_steps = int(round(inputs.duration_s / dt))
    if n_steps < 1:
        n_steps = 1

    ag_g: List[float]
    if inputs.ground_accel_g:
        ag_g = [float(v) if math.isfinite(float(v)) else 0.0 for v in inputs.ground_accel_g]
    else:
        # deterministic synthetic illustrative sample
        ag_g = _synthetic_ground_motion(dt, inputs.duration_s)
        warnings.append("No ground motion supplied; using preloaded synthetic illustrative input.")

    # Resample if the provided motion length != n_steps
    if len(ag_g) != n_steps:
        ag_g = _resample(ag_g, n_steps)
        warnings.append("Ground motion resampled to simulation time step.")

    ag_ms2 = [g_to_ms2(a) for a in ag_g]

    M = build_mass_matrix(masses)
    K = build_stiffness_matrix(n, stiffness, inputs.hypothetical_stiffness_multiplier)
    C = build_damping_matrix(M, K, inputs.damping_ratio)

    x = [0.0] * n
    xd = [0.0] * n
    xdd = [0.0] * n
    ones = [1.0] * n

    time_s: List[float] = []
    rel_disp: List[List[float]] = []
    drift: List[List[float]] = []

    for i in range(n_steps):
        t = i * dt
        force = [-sum(M[r][k] * ones[k] for k in range(n)) * ag_ms2[i] for r in range(n)]
        _newmark_step(M, C, K, x, xd, xdd, force, dt)
        time_s.append(t)
        rel_disp.append(list(x))
        d = []
        for j in range(n):
            lower = x[j - 1] if j > 0 else 0.0
            d.append((x[j] - lower) / heights[j])
        drift.append(d)

    peak_disp = [max(abs(row[j]) for row in rel_disp) for j in range(n)] if rel_disp else [0.0] * n
    peak_drift = [max(abs(row[j]) for row in drift) for j in range(n)] if drift else [0.0] * n

    elapsed = time.perf_counter() - t0

    outputs = ModelOutputs(
        time_s=time_s,
        relative_displacement_m=rel_disp,
        story_drift_ratio=drift,
        ground_accel_ms2=ag_ms2,
        peak_relative_displacement_m=peak_disp,
        peak_story_drift_ratio=peak_drift,
        natural_periods_s=periods,
        n_steps=n_steps,
        dt_s=dt,
    )
    return ModelResult(
        inputs=inputs,
        outputs=outputs,
        status=status,
        warnings=warnings,
        run_time_s=elapsed,
    )


def _synthetic_ground_motion(dt: float, duration: float) -> List[float]:
    """Deterministic synthetic illustrative input (not a verified record)."""
    n = int(round(duration / dt))
    out = []
    for i in range(n):
        t = i * dt
        a = (
            0.30 * math.sin(2 * math.pi * 1.0 * t) * math.exp(-t / 8.0)
            + 0.15 * math.sin(2 * math.pi * 2.5 * t) * math.exp(-t / 6.0)
            + 0.05 * math.sin(2 * math.pi * 5.0 * t) * math.exp(-t / 4.0)
        )
        out.append(a)
    return out


def _resample(values: List[float], n_out: int) -> List[float]:
    n_in = len(values)
    if n_in == 0:
        return [0.0] * n_out
    if n_in == n_out:
        return list(values)
    out = []
    for i in range(n_out):
        src = i * (n_in - 1) / (n_out - 1) if n_out > 1 else 0
        i0 = int(math.floor(src))
        i1 = min(i0 + 1, n_in - 1)
        frac = src - i0
        out.append(values[i0] * (1 - frac) + values[i1] * frac)
    return out


def result_to_json(result: ModelResult) -> dict:
    return {
        "inputs": result.inputs.to_dict(),
        "outputs": {
            "time_s": result.outputs.time_s,
            "relative_displacement_m": result.outputs.relative_displacement_m,
            "story_drift_ratio": result.outputs.story_drift_ratio,
            "ground_accel_ms2": result.outputs.ground_accel_ms2,
            "peak_relative_displacement_m": result.outputs.peak_relative_displacement_m,
            "peak_story_drift_ratio": result.outputs.peak_story_drift_ratio,
            "natural_periods_s": result.outputs.natural_periods_s,
            "n_steps": result.outputs.n_steps,
            "dt_s": result.outputs.dt_s,
        },
        "status": result.status,
        "warnings": result.warnings,
        "run_time_s": result.run_time_s,
    }


def validate_inputs_no_silent_fill(inputs: ModelInputs) -> List[str]:
    """Return warnings for assumptions used; never silently converts unknown to zero."""
    warns = []
    if not inputs.ground_accel_g:
        warns.append("ground_accel_g not supplied — synthetic illustrative default used")
    if inputs.hypothetical_stiffness_multiplier != 1.0:
        warns.append(f"hypothetical ground-floor stiffness multiplier = {inputs.hypothetical_stiffness_multiplier}")
    return warns
