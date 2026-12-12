"""AFTERSHOCK — deterministic educational shake model.

A small multi-floor lumped-mass shear-building model. Transparent, repeatable,
and explicitly illustrative. It is NOT a structural safety assessment, collapse
predictor, or retrofit recommendation.

Integration: Newmark average-acceleration (unconditionally stable, 2nd order).
Equation per DOF:  M xdd + C xd + K x = - M * 1 * ag(t)
where x is relative displacement of each floor w.r.t. ground.
"""

from __future__ import annotations

import json
import math
import copy
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

# ---------------------------------------------------------------------------
# Allowed evidence statuses (shared contract with data/building.json)
# ---------------------------------------------------------------------------

ALLOWED_STATUSES = {"documented", "estimated", "assumed", "unknown"}

# ---------------------------------------------------------------------------
# Deterministic sample ground motion.
# Synthetic illustrative input (clearly labeled). Units: fraction of g.
# Sampled at dt = 0.02 s. A handful of sine pulses to mimic strong motion.
# ---------------------------------------------------------------------------

SAMPLE_DT = 0.02  # seconds
SAMPLE_DURATION = 20.0  # seconds
SAMPLE_G = 1.0  # gravity in m/s^2


def sample_ground_motion(dt: float = SAMPLE_DT,
                         duration: float = SAMPLE_DURATION) -> List[float]:
    """Return a deterministic list of base accelerations (fraction of g).

    The same input every call -> repeatable scenario. Clearly synthetic and
    illustrative; not a verified record for this site.
    """
    n = int(round(duration / dt))
    accel: List[float] = []
    for i in range(n):
        t = i * dt
        # Composite of a few decaying sine pulses (illustrative only).
        a = (
            0.30 * math.sin(2 * math.pi * 1.0 * t) * math.exp(-t / 8.0)
            + 0.15 * math.sin(2 * math.pi * 2.5 * t) * math.exp(-t / 6.0)
            + 0.05 * math.sin(2 * math.pi * 5.0 * t) * math.exp(-t / 4.0)
        )
        accel.append(a)
    return accel


# ---------------------------------------------------------------------------
# Model definition
# ---------------------------------------------------------------------------

@dataclass
class ModelSpec:
    """Fully documents the simplified model (required transparency fields)."""
    num_floors: int = 5
    floor_masses: List[float] = field(default_factory=lambda: [20.0, 20.0, 20.0, 20.0, 20.0])  # tonnes
    story_stiffness: List[float] = field(default_factory=lambda: [100.0, 100.0, 100.0, 100.0, 100.0])  # kN/m
    damping_ratio: float = 0.05  # fraction of critical, Rayleigh
    dt: float = 0.02  # seconds
    duration: float = 20.0  # seconds
    ground_motion: List[float] = field(default_factory=list)
    gravity: float = 9.81  # m/s^2
    integration_method: str = "Newmark average-acceleration (gamma=0.5, beta=0.25)"
    initial_conditions: str = "zero displacement and velocity at all floors"
    input_units: str = "acceleration as fraction of g; masses in tonnes; stiffness kN/m"
    hypothetical_param: str = "ground_floor_stiffness_multiplier"
    validation_note: str = "Not validated for this specific building. Illustrative only."

    def to_dict(self) -> Dict[str, Any]:
        return {
            "num_floors": self.num_floors,
            "floor_masses": list(self.floor_masses),
            "story_stiffness": list(self.story_stiffness),
            "damping_ratio": self.damping_ratio,
            "dt": self.dt,
            "duration": self.duration,
            "gravity": self.gravity,
            "integration_method": self.integration_method,
            "initial_conditions": self.initial_conditions,
            "input_units": self.input_units,
            "hypothetical_param": self.hypothetical_param,
            "validation_note": self.validation_note,
        }


@dataclass
class SimulationResult:
    time: List[float]
    # relative displacement of each floor w.r.t. ground, in metres: shape [n_steps][n_floors]
    floor_disp: List[List[float]]
    # inter-story drift ratio (approx) per floor interface: shape [n_steps][n_floors-1]
    drift: List[List[float]]
    # ground acceleration (fraction of g): shape [n_steps]
    ground_accel: List[float]
    spec: ModelSpec

    def max_abs_disp_per_floor(self) -> List[float]:
        if not self.floor_disp:
            return []
        n = len(self.floor_disp[0])
        return [max(abs(row[j]) for row in self.floor_disp) for j in range(n)]

    def max_abs_drift(self) -> List[float]:
        if not self.drift:
            return []
        n = len(self.drift[0])
        return [max(abs(row[j]) for row in self.drift) for j in range(n)]


# ---------------------------------------------------------------------------
# Core solver
# ---------------------------------------------------------------------------

def _newmark_step(M: List[List[float]], C: List[List[float]], K: List[List[float]],
                  x: List[float], xd: List[float], xdd: List[float],
                  force: List[float], dt: float,
                  gamma: float = 0.5, beta: float = 0.25) -> None:
    """One Newmark average-acceleration step, updating x, xd, xdd in place.

    Solves K_eff * x_{n+1} = P_eff where
      K_eff = K + a0*M + a1*C
      P_eff = F_{n+1} + M*(a0*x_n + a2*v_n + a3*a_n) + C*(a1*x_n + a4*v_n + a5*a_n)
    then recovers acceleration and velocity. This is the standard unconditionally
    stable average-acceleration formulation (gamma=0.5, beta=0.25).
    """
    n = len(x)
    dt2 = dt * dt
    a0 = 1.0 / (beta * dt2)
    a1 = gamma / (beta * dt)
    a2 = 1.0 / (beta * dt)
    a3 = 1.0 / (2.0 * beta) - 1.0
    a4 = gamma / beta - 1.0
    a5 = dt / 2.0 * (gamma / beta - 2.0)
    a6 = dt * (1.0 - gamma)
    a7 = dt * gamma

    # Effective stiffness (constant across steps)
    Keff = [[K[i][j] + a0 * M[i][j] + a1 * C[i][j] for j in range(n)] for i in range(n)]

    # Effective load
    peff = [0.0] * n
    for i in range(n):
        m_term = sum(M[i][k] * (a0 * x[k] + a2 * xd[k] + a3 * xdd[k]) for k in range(n))
        c_term = sum(C[i][k] * (a1 * x[k] + a4 * xd[k] + a5 * xdd[k]) for k in range(n))
        peff[i] = force[i] + m_term + c_term

    # Solve for x_{n+1}
    x_next = _solve_linear(Keff, peff)

    # Recover acceleration at n+1 (uses old x, xd, xdd)
    a_next = [a0 * (x_next[i] - x[i]) - a2 * xd[i] - a3 * xdd[i] for i in range(n)]

    # Recover velocity at n+1: v_{n+1} = v_n + dt*((1-gamma)*a_n + gamma*a_{n+1})
    for i in range(n):
        xd[i] = xd[i] + dt * ((1.0 - gamma) * xdd[i] + gamma * a_next[i])
        xdd[i] = a_next[i]
        x[i] = x_next[i]


def _solve_linear(A: List[List[float]], b: List[float]) -> List[float]:
    """Solve A x = b via Gaussian elimination with partial pivoting."""
    n = len(A)
    # Augment
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        # Pivot
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-14:
            raise ValueError(f"Singular matrix at column {col}")
        M[col], M[piv] = M[piv], M[col]
        pivval = M[col][col]
        for r in range(col + 1, n):
            factor = M[r][col] / pivval
            for c in range(col, n + 1):
                M[r][c] -= factor * M[col][c]
    # Back substitution
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))
        x[i] = s / M[i][i]
    return x


def build_matrices(spec: ModelSpec,
                   ground_floor_multiplier: float = 1.0) -> tuple:
    """Build M, C, K matrices.

    ground_floor_multiplier scales only the first (ground) story stiffness —
    the clearly hypothetical parameter. It does not represent an actual retrofit.
    """
    n = spec.num_floors
    M = [[0.0] * n for _ in range(n)]
    for i in range(n):
        M[i][i] = spec.floor_masses[i]

    K = [[0.0] * n for _ in range(n)]
    # story i connects floor i-1 (ground for i=0) to floor i
    for i in range(n):
        ki = spec.story_stiffness[i]
        if i == 0:
            ki = ki * ground_floor_multiplier
        # floor i to ground (i==0) or floor i-1
        upper = i if i < n else n - 1
        lower = i - 1
        K[upper][upper] += ki
        if lower >= 0:
            K[lower][lower] += ki
            K[upper][lower] -= ki
            K[lower][upper] -= ki

    # Rayleigh damping: C = alpha*M + beta*K, tuned so zeta = damping_ratio
    # for the first two (approx) — we use a simple proportional form:
    # C = 2 * zeta * sqrt(K_diag * M_diag) diagonal approximation for stability
    C = [[0.0] * n for _ in range(n)]
    for i in range(n):
        ki = spec.story_stiffness[i]
        if i == 0:
            ki = ki * ground_floor_multiplier
        mi = spec.floor_masses[i]
        # effective stiffness at this DOF approximated by diagonal
        kd = K[i][i]
        C[i][i] = 2.0 * spec.damping_ratio * math.sqrt(max(kd, 1e-12) * mi)
    return M, C, K


def run_simulation(spec: Optional[ModelSpec] = None,
                   ground_floor_multiplier: float = 1.0,
                   ground_motion: Optional[List[float]] = None) -> SimulationResult:
    """Run a deterministic simulation.

    Returns relative displacement per floor and inter-story drift. Fully
    deterministic given the same inputs.
    """
    if spec is None:
        spec = ModelSpec()
    spec = copy.deepcopy(spec)

    if ground_motion is None:
        ground_motion = sample_ground_motion(dt=spec.dt, duration=spec.duration)

    n_steps = len(ground_motion)
    n = spec.num_floors

    # Convert ground accel from fraction of g to m/s^2 for the RHS.
    ag = [a * spec.gravity for a in ground_motion]

    M, C, K = build_matrices(spec, ground_floor_multiplier)

    x = [0.0] * n
    xd = [0.0] * n
    xdd = [0.0] * n

    time: List[float] = []
    floor_disp: List[List[float]] = []
    drift: List[List[float]] = []

    ones = [1.0] * n
    dt = spec.dt

    for i in range(n_steps):
        t = i * dt
        # Effective load: p = - M * 1 * ag(t)
        p_eff = [-sum(M[r][k] * ones[k] for k in range(n)) * ag[i] for r in range(n)]
        _newmark_step(M, C, K, x, xd, xdd, p_eff, dt)

        time.append(t)
        floor_disp.append(list(x))
        # inter-story drift = (x[i] - x[i-1]) / story_height ; assume 3 m/storey
        story_h = 3.0
        d = []
        for j in range(n):
            lower = x[j - 1] if j > 0 else 0.0
            d.append((x[j] - lower) / story_h)
        drift.append(d)

    return SimulationResult(
        time=time,
        floor_disp=floor_disp,
        drift=drift,
        ground_accel=ground_motion,
        spec=spec,
    )


# ---------------------------------------------------------------------------
# Unit conversion helpers (tested)
# ---------------------------------------------------------------------------

G_TO_MS2 = 9.80665


def g_to_ms2(g: float) -> float:
    """Convert fraction of g to m/s^2. Returns 0.0 for null/non-numeric input."""
    try:
        val = float(g)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(val) or math.isinf(val):
        return 0.0
    return val * G_TO_MS2


def ms2_to_g(ms2: float) -> float:
    try:
        val = float(ms2)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(val) or math.isinf(val):
        return 0.0
    return val / G_TO_MS2


# ---------------------------------------------------------------------------
# Fixture loading & validation (shared data contract)
# ---------------------------------------------------------------------------

def load_building(path: str = "data/building.json") -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_evidence_statuses(building: Dict[str, Any]) -> List[str]:
    """Return list of problems; empty means all statuses allowed."""
    problems: List[str] = []
    facts = building.get("building", {}).get("facts", [])
    for fact in facts:
        status = fact.get("status")
        if status not in ALLOWED_STATUSES:
            problems.append(f"Fact '{fact.get('key')}' has disallowed status {status!r}")
    return problems


def fact_by_key(building: Dict[str, Any], key: str) -> Optional[Dict[str, Any]]:
    for fact in building.get("building", {}).get("facts", []):
        if fact.get("key") == key:
            return fact
    return None


def is_unknown(building: Dict[str, Any], key: str) -> bool:
    fact = fact_by_key(building, key)
    return fact is not None and fact.get("status") == "unknown"


def is_documented(building: Dict[str, Any], key: str) -> bool:
    fact = fact_by_key(building, key)
    return fact is not None and fact.get("status") == "documented"
