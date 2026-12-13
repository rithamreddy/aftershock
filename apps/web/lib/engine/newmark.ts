// Linear Newmark time integration (spec 5.2): average acceleration (gamma = 1/2, beta = 1/4),
// incremental form for MDOF systems (as in Chopra, Dynamics of Structures), dt = 0.005 s.
// K, C and the effective stiffness of a shear building are tridiagonal, so the effective
// stiffness is factored once (LDL^T) and every step is O(stories).

import { damageProbs, thresholds } from "./fragility";
import { G, NEWMARK_DT, OUTPUT_HZ, fPga } from "./tables";
import type { CodeLevel, GroundMotion, HazusType, Scenario, SimResult, SiteClass, StructuralModel } from "./types";

const GAMMA = 0.5;
const BETA = 0.25;

/** Internal: lets score() re-run the simulation for the sensitivity analysis without changing
 *  the spec 3.3 signature score(b, m, sim, s). */
export const simContext = new WeakMap<SimResult, { gm: GroundMotion }>();

export function groundScale(gm: GroundMotion, s: Scenario, site: SiteClass): { factor: number; fPga: number } {
  if (!(s.targetPgaG >= 0.1 && s.targetPgaG <= 1.2)) throw new RangeError(`targetPgaG ${s.targetPgaG} outside 0.1-1.2 g`);
  const f = fPga(site, s.targetPgaG);
  return { factor: (s.targetPgaG * f) / gm.pga_g, fPga: f };
}

export function simulate(m: StructuralModel, gm: GroundMotion, s: Scenario, options: { timeHistory?: boolean } = {}): SimResult {
  const keepHistory = options.timeHistory !== false;
  const n = m.stories;
  const dt = NEWMARK_DT;
  const site = m.params.siteClass.value as SiteClass;
  const { factor } = groundScale(gm, s, site);

  // ground acceleration resampled to dt by linear interpolation, in m/s2
  const duration = (gm.accel.length - 1) * gm.dt_s;
  const steps = Math.floor(duration / dt + 1e-9) + 1;
  const ag = new Float64Array(steps);
  for (let i = 0; i < steps; i++) {
    const x = (i * dt) / gm.dt_s;
    const j = Math.min(Math.floor(x), gm.accel.length - 2);
    const w = x - j;
    ag[i] = (gm.accel[j] * (1 - w) + gm.accel[j + 1] * w) * factor * G;
  }

  // tridiagonal matrices: diag (d) and first off-diagonal (o, between i and i+1)
  const mass = Float64Array.from(m.massesKg);
  const k = m.stiffnessNPerM;
  const kd = new Float64Array(n);
  const ko = new Float64Array(Math.max(0, n - 1));
  for (let i = 0; i < n; i++) {
    kd[i] = k[i] + (i + 1 < n ? k[i + 1] : 0);
    if (i + 1 < n) ko[i] = -k[i + 1];
  }
  const a0 = Number(m.params.rayleighA0.value);
  const a1 = Number(m.params.rayleighA1.value);
  const cd = new Float64Array(n);
  const co = new Float64Array(Math.max(0, n - 1));
  for (let i = 0; i < n; i++) cd[i] = a0 * mass[i] + a1 * kd[i];
  for (let i = 0; i < n - 1; i++) co[i] = a1 * ko[i];

  const c1 = GAMMA / (BETA * dt);
  const c2 = 1 / (BETA * dt * dt);
  // effective stiffness, factored as L D L^T
  const D = new Float64Array(n);
  const L = new Float64Array(n); // L[i] multiplies row i-1
  for (let i = 0; i < n; i++) {
    const hd = kd[i] + c1 * cd[i] + c2 * mass[i];
    if (i === 0) D[0] = hd;
    else {
      const ho = ko[i - 1] + c1 * co[i - 1];
      L[i] = ho / D[i - 1];
      D[i] = hd - L[i] * ho;
    }
  }
  // A = M/(beta dt) + (gamma/beta) C ; B = M/(2 beta) + dt (gamma/(2 beta) - 1) C
  const aM = 1 / (BETA * dt);
  const aC = GAMMA / BETA;
  const bM = 1 / (2 * BETA);
  const bC = dt * (GAMMA / (2 * BETA) - 1);

  const u = new Float64Array(n);
  const v = new Float64Array(n);
  const acc = new Float64Array(n);
  const rhs = new Float64Array(n);
  const du = new Float64Array(n);
  for (let i = 0; i < n; i++) acc[i] = -ag[0]; // M^-1 (p0 - C v0 - K u0) with u0 = v0 = 0

  const h = m.storyHeightsM;
  const peak = new Float64Array(n);
  const stride = Math.max(1, Math.round(1 / (OUTPUT_HZ * dt)));
  const outN = keepHistory ? Math.floor((steps - 1) / stride) + 1 : 0;
  const t: number[] = new Array(outN);
  const groundAccelG: number[] = new Array(outN);
  const floorDispM: number[][] = Array.from({ length: n }, () => new Array(outN));
  let out = 0;
  const record = (step: number) => {
    t[out] = Math.round(step * dt * 1e6) / 1e6;
    groundAccelG[out] = ag[step] / G;
    for (let i = 0; i < n; i++) floorDispM[i][out] = u[i];
    out++;
  };
  if (keepHistory) record(0);

  for (let step = 0; step < steps - 1; step++) {
    const dp = -(ag[step + 1] - ag[step]);
    // rhs = dP + A v + B a  (tridiagonal products)
    for (let i = 0; i < n; i++) {
      let av = (aM * mass[i] + aC * cd[i]) * v[i];
      let ba = (bM * mass[i] + bC * cd[i]) * acc[i];
      if (i > 0) {
        av += aC * co[i - 1] * v[i - 1];
        ba += bC * co[i - 1] * acc[i - 1];
      }
      if (i + 1 < n) {
        av += aC * co[i] * v[i + 1];
        ba += bC * co[i] * acc[i + 1];
      }
      rhs[i] = mass[i] * dp + av + ba;
    }
    // solve L D L^T du = rhs
    for (let i = 1; i < n; i++) rhs[i] -= L[i] * rhs[i - 1];
    for (let i = 0; i < n; i++) du[i] = rhs[i] / D[i];
    for (let i = n - 2; i >= 0; i--) du[i] -= L[i + 1] * du[i + 1];
    for (let i = 0; i < n; i++) {
      const dv = c1 * du[i] - (GAMMA / BETA) * v[i] + dt * (1 - GAMMA / (2 * BETA)) * acc[i];
      const da = c2 * du[i] - v[i] / (BETA * dt) - acc[i] / (2 * BETA);
      u[i] += du[i];
      v[i] += dv;
      acc[i] += da;
    }
    for (let i = 0; i < n; i++) {
      const drift = Math.abs(u[i] - (i > 0 ? u[i - 1] : 0)) / h[i];
      if (drift > peak[i]) peak[i] = drift;
    }
    if (keepHistory && (step + 1) % stride === 0) record(step + 1);
  }

  const th = thresholds(m.params.hazusType.value as HazusType, m.params.codeLevel.value as CodeLevel);
  const peakDriftRatio = Array.from(peak);
  const damageProb = peakDriftRatio.map((theta) => damageProbs(theta, th));
  let governingStory = 0;
  for (let i = 1; i < n; i++) {
    const a = damageProb[i].extensive;
    const b = damageProb[governingStory].extensive;
    if (a > b || (a === b && peakDriftRatio[i] > peakDriftRatio[governingStory])) governingStory = i;
  }

  const result: SimResult = { dtS: dt, t, groundAccelG, floorDispM, peakDriftRatio, governingStory, damageProb };
  simContext.set(result, { gm });
  return result;
}
