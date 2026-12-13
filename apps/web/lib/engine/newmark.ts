import {
  GroundMotion,
  Scenario,
  StructuralModel,
  SimResult,
  finite,
  DataGapError,
} from "./types.js";
import { stiffness, eigenvalues, factor } from "./linalg.js";
import { fragility } from "./fragility.js";
import { siteFactor } from "./site.js";
export function simulate(
  m: StructuralModel,
  gm: GroundMotion,
  s: Scenario,
): SimResult {
  const n = finite(m.stories, "stories", 1, 8);
  if (!Number.isInteger(n)) throw new DataGapError("Invalid stories");
  for (const a of [m.massesKg, m.stiffnessNPerM, m.storyHeightsM]) {
    if (a.length !== n) throw new DataGapError("Model dimensions mismatch");
    a.forEach((v) => finite(v, "model parameter", 1e-9));
  }
  finite(m.dampingRatio, "damping", 0, 0.3);
  if (
    gm.units !== "g" ||
    gm.id !== s.groundMotionId ||
    gm.accel.length < 2 ||
    gm.accel.length > 200000
  )
    throw new DataGapError("Invalid ground motion");
  gm.accel.forEach((v) => finite(v, "acceleration", -100, 100));
  finite(gm.dt_s, "sample interval", 0.0001, 1);
  const peak = gm.accel.reduce((a, b) => Math.max(a, Math.abs(b)), 0);
  finite(peak, "record PGA", 1e-12);
  if (Math.abs(peak - gm.pga_g) > Math.max(1e-8, peak * 0.001))
    throw new DataGapError("Declared PGA does not match acceleration");
  const duration = (gm.accel.length - 1) * gm.dt_s;
  finite(duration, "duration", 0.005, 120);
  const target = finite(s.targetPgaG, "target PGA", 0.1, 1.2),
    site = String(m.params.siteClass.value);
  const scale = (target / peak) * siteFactor(site, target),
    dt = 0.005;
  const K = stiffness(m.stiffnessNPerM),
    eig = eigenvalues(m.massesKg, m.stiffnessNPerM);
  const w1 = Math.sqrt(eig[0]),
    w2 = Math.sqrt(eig[Math.min(1, n - 1)]);
  const beta = n > 1 ? (2 * m.dampingRatio) / (w1 + w2) : 0,
    alpha = n > 1 ? beta * w1 * w2 : 2 * m.dampingRatio * w1;
  const C = K.map((row, i) =>
    row.map((v, j) => beta * v + (i === j ? alpha * m.massesKg[i] : 0)),
  );
  const a0 = 4 / (dt * dt),
    a1 = 2 / dt,
    a2 = 4 / dt;
  const solve = factor(
    K.map((row, i) =>
      row.map((v, j) => v + a1 * C[i][j] + (i === j ? a0 * m.massesKg[i] : 0)),
    ),
  );
  const ground = (t: number) => {
    const p = Math.min(t / gm.dt_s, gm.accel.length - 1),
      j = Math.floor(p),
      f = p - j;
    return (
      (gm.accel[j] * (1 - f) +
        gm.accel[Math.min(j + 1, gm.accel.length - 1)] * f) *
      scale
    );
  };
  let x = Array(n).fill(0),
    v = Array(n).fill(0),
    a = Array(n).fill(-ground(0) * 9.81);
  const result: SimResult = {
    dtS: 0.02,
    t: [0],
    groundAccelG: [ground(0)],
    floorDispM: Array.from({ length: n }, () => [0]),
    peakDriftRatio: Array(n).fill(0),
    governingStory: 0,
    damageProb: [],
  };
  for (let step = 1; step <= Math.floor(duration / dt + 1e-8); step++) {
    const t = step * dt,
      ag = ground(t) * 9.81;
    const rhs = x.map((_, i) => {
      let y =
        -m.massesKg[i] * ag + m.massesKg[i] * (a0 * x[i] + a2 * v[i] + a[i]);
      for (let j = 0; j < n; j++) y += C[i][j] * (a1 * x[j] + v[j]);
      return y;
    });
    const next = solve(rhs),
      na = next.map((z, i) => a0 * (z - x[i]) - a2 * v[i] - a[i]);
    v = v.map((z, i) => z + dt * 0.5 * (a[i] + na[i]));
    x = next;
    a = na;
    for (let i = 0; i < n; i++)
      result.peakDriftRatio[i] = Math.max(
        result.peakDriftRatio[i],
        Math.abs(x[i] - (i ? x[i - 1] : 0)) / m.storyHeightsM[i],
      );
    if (step % 4 === 0) {
      result.t.push(t);
      result.groundAccelG.push(ag / 9.81);
      x.forEach((z, i) => result.floorDispM[i].push(z));
    }
  }
  const sys = String(m.params.structuralSystem.value),
    type =
      sys === "W1A"
        ? "W1"
        : ["C1", "C3", "S1"].includes(sys)
          ? sys + (n <= 3 ? "L" : n <= 7 ? "M" : "H")
          : sys === "URM" ? (n <= 2 ? "URML" : "URMM") : sys;
  result.damageProb = result.peakDriftRatio.map((d) =>
    fragility(d, type, String(m.params.codeLevel.value)),
  );
  result.governingStory = result.damageProb.reduce(
    (best, p, i) =>
      p.extensive > result.damageProb[best].extensive ? i : best,
    0,
  );
  return result;
}
