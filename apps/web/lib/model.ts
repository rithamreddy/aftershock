// shortcut: placeholder educational model by Role C so the UI works end-to-end; replace with Role B's model + input.
// Three-mass shear building, linear springs, semi-implicit Euler. Model units only, not a building prediction.

export type ModelParams = { groundStiffnessFactor: number; inputId: InputId };
export type InputId = "short" | "long";
export type SimResult = { t: number[]; ground: number[]; floors: number[][]; groundDrift: number[] };

export const INPUTS: Record<InputId, { label: string; duration: number }> = {
  short: { label: "Synthetic input A: short, strong pulse", duration: 10 },
  long: { label: "Synthetic input B: longer, steadier shaking", duration: 15 },
};

const DT = 0.005;
const N = 3;
const MASS = 1;
const K_UPPER = 60;
const ZETA_C = 0.6; // damping coefficient per story, roughly 5% in the first mode

// Deterministic synthetic ground acceleration, so every run is identical.
export function groundAccel(id: InputId, t: number): number {
  if (id === "short") {
    const env = Math.exp(-((t - 2) ** 2) / 1.2);
    return 6 * env * Math.sin(2 * Math.PI * 1.4 * t);
  }
  const env = Math.min(1, t / 2) * Math.exp(-Math.max(0, t - 8) / 2);
  return 3 * env * (Math.sin(2 * Math.PI * 1.1 * t) + 0.5 * Math.sin(2 * Math.PI * 2.3 * t + 1));
}

export function simulate({ groundStiffnessFactor, inputId }: ModelParams): SimResult {
  // Baseline ground story at half the upper-story stiffness (the "soft story" assumption).
  const k = [0.5 * K_UPPER * groundStiffnessFactor, K_UPPER, K_UPPER];
  const u = new Array(N).fill(0);
  const v = new Array(N).fill(0);
  const out: SimResult = { t: [], ground: [], floors: [[], [], []], groundDrift: [] };
  const steps = Math.round(INPUTS[inputId].duration / DT);
  const every = 4; // store every 4th step (50 Hz) to keep the arrays small

  for (let s = 0; s <= steps; s++) {
    const t = s * DT;
    const ag = groundAccel(inputId, t);
    const force = (i: number) => {
      const du = u[i] - (i ? u[i - 1] : 0);
      const dv = v[i] - (i ? v[i - 1] : 0);
      return k[i] * du + ZETA_C * dv;
    };
    for (let i = 0; i < N; i++) {
      const a = (-force(i) + (i < N - 1 ? force(i + 1) : 0)) / MASS - ag;
      v[i] += a * DT;
    }
    for (let i = 0; i < N; i++) u[i] += v[i] * DT;
    if (s % every === 0) {
      out.t.push(t);
      out.ground.push(ag);
      for (let i = 0; i < N; i++) out.floors[i].push(u[i]);
      out.groundDrift.push(u[0]);
    }
  }
  return out;
}

export const peakAbs = (xs: number[]) => xs.reduce((m, x) => Math.max(m, Math.abs(x)), 0);
