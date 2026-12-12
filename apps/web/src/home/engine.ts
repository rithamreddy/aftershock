// Homepage demo of the spec v2 engine (§5.1–5.5): shear building from records, Newmark, fragility, score.
// shortcut: demo copy for the landing page; Role B's apps/web/lib/engine is the source of truth once it lands.

export interface Input {
  heights: number[];       // story heights, m
  areaPerStory: number;    // m²
  floorKPa: number;        // floor weight, kPa
  rho: number[];           // wall density per story (weaker direction)
  Ct: number; x: number;   // ASCE 7 approximate period coefficients
  zeta: number;            // damping ratio
  retrofit: boolean;
}

export interface Model {
  m: number[]; k: number[]; kUniform: number; Ta: number; ratio: number[]; rhoUpper: number;
  T: number[]; f: number[]; phi1: number[]; a0: number; a1: number; heights: number[];
}

const G = 9.81;

export function buildModel(p: Input): Model {
  const n = p.heights.length;
  const m = Array.from({ length: n }, (_, i) => (p.floorKPa * 1000 * p.areaPerStory / G) * (i === n - 1 ? 0.75 : 1));
  const hn = p.heights.reduce((a, b) => a + b, 0) / 0.3048; // ft
  const Ta = p.Ct * Math.pow(hn, p.x);
  // uniform k so that T1 = Ta (bisection in log k)
  let lo = Math.log(1e4), hi = Math.log(1e11);
  for (let it = 0; it < 80; it++) {
    const mid = (lo + hi) / 2;
    const T1 = modes(m, new Array(n).fill(Math.exp(mid))).T[0];
    if (T1 > Ta) lo = mid; else hi = mid;
  }
  const kU = Math.exp((lo + hi) / 2);
  const rhoUpper = p.rho.slice(1).reduce((a, b) => a + b, 0) / Math.max(1, n - 1);
  const ratio = p.rho.map((r) => Math.min(1, Math.max(0.15, r / rhoUpper)));
  if (p.retrofit) ratio[0] = Math.min(1, 3 * ratio[0]);
  const k = ratio.map((r) => kU * r);
  const md = modes(m, k);
  const w1 = 2 * Math.PI / md.T[0], w2 = 2 * Math.PI / md.T[1];
  const a0 = p.zeta * 2 * w1 * w2 / (w1 + w2), a1 = p.zeta * 2 / (w1 + w2);
  return { m, k, kUniform: kU, Ta, ratio, rhoUpper, T: md.T, f: md.T.map((t) => 1 / t), phi1: md.phi[0], a0, a1, heights: p.heights };
}

export function stiffness(k: number[]): number[][] {
  const n = k.length;
  return k.map((_, i) => k.map((__, j) => (i === j ? k[i] + (k[i + 1] ?? 0) : j === i + 1 ? -k[j] : j === i - 1 ? -k[i] : 0)));
}

/** Natural periods and mode shapes (roof-normalised), via Jacobi on M^-1/2 K M^-1/2. */
export function modes(m: number[], k: number[]): { T: number[]; phi: number[][] } {
  const n = m.length, K = stiffness(k), s = m.map((x) => 1 / Math.sqrt(x));
  const A = K.map((r, i) => r.map((v, j) => v * s[i] * s[j]));
  const V: number[][] = A.map((_, i) => A.map((__, j) => (i === j ? 1 : 0)));
  for (let sweep = 0; sweep < 60; sweep++) {
    let off = 0;
    for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) off += A[p][q] ** 2;
    if (off < 1e-18 * (A[0][0] ** 2 + 1)) break;
    for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) {
      if (Math.abs(A[p][q]) < 1e-30) continue;
      const th = (A[q][q] - A[p][p]) / (2 * A[p][q]);
      const t = Math.sign(th || 1) / (Math.abs(th) + Math.sqrt(th * th + 1));
      const c = 1 / Math.sqrt(t * t + 1), sn = t * c;
      for (let r = 0; r < n; r++) { const ap = A[r][p], aq = A[r][q]; A[r][p] = c * ap - sn * aq; A[r][q] = sn * ap + c * aq; }
      for (let r = 0; r < n; r++) { const ap = A[p][r], aq = A[q][r]; A[p][r] = c * ap - sn * aq; A[q][r] = sn * ap + c * aq; }
      for (let r = 0; r < n; r++) { const vp = V[r][p], vq = V[r][q]; V[r][p] = c * vp - sn * vq; V[r][q] = sn * vp + c * vq; }
    }
  }
  const order = A.map((r, i) => [r[i], i]).sort((a, b) => a[0] - b[0]);
  return {
    T: order.map(([w2]) => 2 * Math.PI / Math.sqrt(w2)),
    phi: order.map(([, j]) => { const v = V.map((r, i) => r[j] * s[i]); const top = v[n - 1]; return v.map((x) => x / top); }),
  };
}

function inv(A: number[][]): number[][] {
  const n = A.length, M = A.map((r, i) => [...r, ...r.map((_, j) => (i === j ? 1 : 0))]);
  for (let c = 0; c < n; c++) {
    let p = c; for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
    [M[c], M[p]] = [M[p], M[c]];
    const d = M[c][c]; for (let j = 0; j < 2 * n; j++) M[c][j] /= d;
    for (let r = 0; r < n; r++) if (r !== c) { const f = M[r][c]; for (let j = 0; j < 2 * n; j++) M[r][j] -= f * M[c][j]; }
  }
  return M.map((r) => r.slice(n));
}
const mv = (A: number[][], x: number[]) => A.map((r) => r.reduce((s, v, j) => s + v * x[j], 0));

export interface Sim {
  record: { name: string; pga_g: number }; dt_out_s: number; time_s: number[]; ag_g: number[];
  cases: { weak: { u: number[][]; drift: number[][]; peak_drift: number[]; peak_drift_time_s: number[]; worst_floor: number } };
  retrofit_ctx: { prototype_scale: number };
}

/** Newmark average acceleration (γ=½, β=¼), dt = 0.005 s, output at 50 Hz. ag in g at dtIn. */
export function simulate(md: Model, agIn: number[], dtIn: number, name: string, pgaTarget: number, lam: number): Sim {
  const n = md.m.length, dt = 0.005, g = 0.5, b = 0.25;
  const pga = Math.max(...agIn.map(Math.abs));
  const steps = Math.floor((agIn.length - 1) * dtIn / dt);
  const ag = (i: number) => { const t = i * dt / dtIn, j = Math.floor(t), f = t - j; return ((1 - f) * agIn[j] + f * (agIn[j + 1] ?? agIn[j])) * (pgaTarget / pga); };
  const K = stiffness(md.k), M = md.m;
  const C = K.map((r, i) => r.map((v, j) => md.a1 * v + (i === j ? md.a0 * M[i] : 0)));
  const Keff = inv(K.map((r, i) => r.map((v, j) => v + (g / (b * dt)) * C[i][j] + (i === j ? M[i] / (b * dt * dt) : 0))));
  let u = new Array(n).fill(0), v = new Array(n).fill(0), a = new Array(n).fill(-ag(0) * G);
  const out: Sim = { record: { name, pga_g: pgaTarget }, dt_out_s: 0.02, time_s: [], ag_g: [], cases: { weak: { u: [], drift: [], peak_drift: new Array(n).fill(0), peak_drift_time_s: new Array(n).fill(0), worst_floor: 0 } }, retrofit_ctx: { prototype_scale: lam } };
  const w = out.cases.weak;
  for (let i = 0; i <= steps; i++) {
    if (i > 0) {
      const p = M.map((mi) => -mi * ag(i) * G);
      const mt = u.map((ui, j) => ui / (b * dt * dt) + v[j] / (b * dt) + (1 / (2 * b) - 1) * a[j]);
      const ct = u.map((ui, j) => g * ui / (b * dt) + (g / b - 1) * v[j] + dt * (g / (2 * b) - 1) * a[j]);
      const Cct = mv(C, ct);
      const u1 = mv(Keff, p.map((pj, j) => pj + M[j] * mt[j] + Cct[j]));
      const a1 = u1.map((x, j) => (x - u[j]) / (b * dt * dt) - v[j] / (b * dt) - (1 / (2 * b) - 1) * a[j]);
      v = v.map((x, j) => x + dt * ((1 - g) * a[j] + g * a1[j])); u = u1; a = a1;
    }
    if (i % 4 === 0) {
      const d = u.map((x, j) => (x - (u[j - 1] ?? 0)) / md.heights[j]);
      const t = i * dt;
      out.time_s.push(t); out.ag_g.push(ag(i)); w.u.push(u.slice()); w.drift.push(d);
      d.forEach((x, j) => { if (Math.abs(x) > w.peak_drift[j]) { w.peak_drift[j] = Math.abs(x); w.peak_drift_time_s[j] = t; } });
    }
  }
  w.worst_floor = w.peak_drift.indexOf(Math.max(...w.peak_drift));
  return out;
}

// standard normal CDF (Abramowitz–Stegun 26.2.17, |err| < 7.5e-8)
export function Phi(x: number) {
  const t = 1 / (1 + 0.2316419 * Math.abs(x));
  const p = 0.3989423 * Math.exp(-x * x / 2) * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
  return x > 0 ? 1 - p : p;
}

export const fragility = (theta: number, thetaDs: number, beta: number) => Phi(Math.log(theta / thetaDs) / beta);

export function score(S: number, pExt: number) {
  const rS = Math.min(1, Math.max(0, 1 - S / 3));
  const s = Math.round(100 * (0.5 * rS + 0.5 * pExt));
  return { rS, score: s, tier: s < 25 ? 'Low' : s < 50 ? 'Moderate' : s < 75 ? 'High' : 'Very high' };
}

// self-checks: Φ, and a 1-story model whose period must equal 2π√(m/k)
console.assert(Math.abs(Phi(0) - 0.5) < 1e-6 && Math.abs(Phi(1.96) - 0.975) < 1e-3, 'Phi');
console.assert(Math.abs(modes([1000], [4e5]).T[0] - 2 * Math.PI * Math.sqrt(1000 / 4e5)) < 1e-9, 'modes 1-DOF');
