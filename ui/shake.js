/* AFTERSHOCK — deterministic educational shake model (JS port of model/shake_model.py).
   Mirrors the Python source of truth so the frontend runs with no backend and no live API.
   Illustrative only — not a structural safety assessment. */

const G_TO_MS2 = 9.80665;
const SAMPLE_DT = 0.02;
const SAMPLE_DURATION = 20.0;
const STORY_HEIGHT_M = 3.0;

function gToMs2(g){
  const v = Number(g);
  if (!Number.isFinite(v)) return 0;
  return v * G_TO_MS2;
}
function ms2ToG(ms2){
  const v = Number(ms2);
  if (!Number.isFinite(v)) return 0;
  return v / G_TO_MS2;
}

function sampleGroundMotion(dt = SAMPLE_DT, duration = SAMPLE_DURATION){
  const n = Math.round(duration / dt);
  const out = new Array(n);
  for (let i = 0; i < n; i++){
    const t = i * dt;
    out[i] =
      0.30 * Math.sin(2 * Math.PI * 1.0 * t) * Math.exp(-t / 8.0) +
      0.15 * Math.sin(2 * Math.PI * 2.5 * t) * Math.exp(-t / 6.0) +
      0.05 * Math.sin(2 * Math.PI * 5.0 * t) * Math.exp(-t / 4.0);
  }
  return out;
}

const DEFAULT_SPEC = {
  numFloors: 5,
  floorMasses: [20, 20, 20, 20, 20], // tonnes
  storyStiffness: [100, 100, 100, 100, 100], // kN/m
  dampingRatio: 0.05,
  dt: 0.02,
  duration: 20.0,
  gravity: 9.81,
  integrationMethod: "Newmark average-acceleration (gamma=0.5, beta=0.25)",
  initialConditions: "zero displacement and velocity at all floors",
  inputUnits: "acceleration as fraction of g; masses in tonnes; stiffness kN/m",
  hypotheticalParam: "ground_floor_stiffness_multiplier",
  validationNote: "Not validated for this specific building. Illustrative model output only - not a structural safety assessment."
};

function solveLinear(A, b){
  const n = A.length;
  const M = A.map((row, i) => row.slice().concat(b[i]));
  for (let col = 0; col < n; col++){
    let piv = col;
    let maxv = Math.abs(M[col][col]);
    for (let r = col + 1; r < n; r++){ if (Math.abs(M[r][col]) > maxv){ maxv = Math.abs(M[r][col]); piv = r; } }
    if (maxv < 1e-14) throw new Error("Singular matrix at column " + col);
    if (piv !== col){ const tmp = M[col]; M[col] = M[piv]; M[piv] = tmp; }
    const pivval = M[col][col];
    for (let r = col + 1; r < n; r++){
      const factor = M[r][col] / pivval;
      for (let c = col; c <= n; c++){ M[r][c] -= factor * M[col][c]; }
    }
  }
  const x = new Array(n);
  for (let i = n - 1; i >= 0; i--){
    let s = M[i][n];
    for (let j = i + 1; j < n; j++){ s -= M[i][j] * x[j]; }
    x[i] = s / M[i][i];
  }
  return x;
}

function buildMatrices(spec, groundFloorMultiplier = 1.0){
  const n = spec.numFloors;
  const M = Array.from({length: n}, () => Array(n).fill(0));
  for (let i = 0; i < n; i++) M[i][i] = spec.floorMasses[i];

  const K = Array.from({length: n}, () => Array(n).fill(0));
  for (let i = 0; i < n; i++){
    let ki = spec.storyStiffness[i];
    if (i === 0) ki = ki * groundFloorMultiplier;
    K[i][i] += ki;
    if (i - 1 >= 0){
      K[i - 1][i - 1] += ki;
      K[i][i - 1] -= ki;
      K[i - 1][i] -= ki;
    }
  }

  const C = Array.from({length: n}, () => Array(n).fill(0));
  for (let i = 0; i < n; i++){
    let ki = spec.storyStiffness[i];
    if (i === 0) ki = ki * groundFloorMultiplier;
    const kd = K[i][i];
    C[i][i] = 2 * spec.dampingRatio * Math.sqrt(Math.max(kd, 1e-12) * spec.floorMasses[i]);
  }
  return { M, C, K };
}

function newmarkStep(M, C, K, x, xd, xdd, force, dt, gamma = 0.5, beta = 0.25){
  const n = x.length;
  const dt2 = dt * dt;
  const a0 = 1 / (beta * dt2);
  const a1 = gamma / (beta * dt);
  const a2 = 1 / (beta * dt);
  const a3 = 1 / (2 * beta) - 1;
  const a4 = gamma / beta - 1;
  const a5 = dt / 2 * (gamma / beta - 2);
  const a6 = dt * (1 - gamma);
  const a7 = dt * gamma;

  const Keff = K.map((row, i) => row.map((v, j) => v + a0 * M[i][j] + a1 * C[i][j]));
  const peff = new Array(n).fill(0);
  for (let i = 0; i < n; i++){
    let mTerm = 0, cTerm = 0;
    for (let k = 0; k < n; k++){
      mTerm += M[i][k] * (a0 * x[k] + a2 * xd[k] + a3 * xdd[k]);
      cTerm += C[i][k] * (a1 * x[k] + a4 * xd[k] + a5 * xdd[k]);
    }
    peff[i] = force[i] + mTerm + cTerm;
  }
  const xNext = solveLinear(Keff, peff);
  const aNext = xNext.map((v, i) => a0 * (v - x[i]) - a2 * xd[i] - a3 * xdd[i]);
  for (let i = 0; i < n; i++){
    xd[i] = xd[i] + dt * ((1 - gamma) * xdd[i] + gamma * aNext[i]);
    xdd[i] = aNext[i];
    x[i] = xNext[i];
  }
}

function runSimulation(spec = DEFAULT_SPEC, groundFloorMultiplier = 1.0, groundMotion = null){
  spec = JSON.parse(JSON.stringify(spec));
  if (!groundMotion) groundMotion = sampleGroundMotion(spec.dt, spec.duration);
  const nSteps = groundMotion.length;
  const n = spec.numFloors;
  const ag = groundMotion.map(a => a * spec.gravity);
  const { M, C, K } = buildMatrices(spec, groundFloorMultiplier);

  let x = new Array(n).fill(0);
  let xd = new Array(n).fill(0);
  let xdd = new Array(n).fill(0);

  const time = new Array(nSteps);
  const floorDisp = new Array(nSteps);
  const drift = new Array(nSteps);
  const ones = new Array(n).fill(1);

  for (let i = 0; i < nSteps; i++){
    const t = i * spec.dt;
    const force = ones.map(() => 0).map((_, r) => {
      let s = 0;
      for (let k = 0; k < n; k++) s += M[r][k] * ones[k];
      return -s * ag[i];
    });
    newmarkStep(M, C, K, x, xd, xdd, force, spec.dt);
    time[i] = t;
    floorDisp[i] = x.slice();
    const d = [];
    for (let j = 0; j < n; j++){
      const lower = j > 0 ? x[j - 1] : 0;
      d.push((x[j] - lower) / STORY_HEIGHT_M);
    }
    drift[i] = d;
  }
  return { time, floorDisp, drift, groundAccel: groundMotion, spec };
}

function maxAbsPerFloor(floorDisp){
  if (!floorDisp.length) return [];
  const n = floorDisp[0].length;
  const out = new Array(n).fill(0);
  for (const row of floorDisp) for (let j = 0; j < n; j++) out[j] = Math.max(out[j], Math.abs(row[j]));
  return out;
}
function maxAbsPerInterface(drift){
  if (!drift.length) return [];
  const n = drift[0].length;
  const out = new Array(n).fill(0);
  for (const row of drift) for (let j = 0; j < n; j++) out[j] = Math.max(out[j], Math.abs(row[j]));
  return out;
}

// Expose
window.AftershockModel = {
  sampleGroundMotion, gToMs2, ms2ToG, runSimulation, maxAbsPerFloor, maxAbsPerInterface,
  DEFAULT_SPEC, STORY_HEIGHT_M, G_TO_MS2
};
