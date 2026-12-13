import { describe, expect, test } from "vitest";
import { simulate } from "../newmark";
import { G } from "../tables";
import { sdofModel, sineMotion } from "./fixtures";

describe("Newmark solver vs closed form (spec 5.7)", () => {
  // Steady-state amplitude of a damped SDOF under base acceleration a0 sin(wt):
  // u0 = (a0 / wn^2) / sqrt((1 - r^2)^2 + (2 zeta r)^2), r = w / wn  (Chopra eq. 3.2.x)
  const periodS = 0.5;
  const zeta = 0.05;
  const ampG = 0.3;
  for (const r of [0.5, 0.9, 1.0, 1.25, 2.0]) {
    test(`single story, frequency ratio ${r}: steady-state amplitude within 2%`, () => {
      const wn = (2 * Math.PI) / periodS;
      const hz = (r * wn) / (2 * Math.PI);
      const gm = sineMotion(`sine-${r}`, hz, ampG, 80);
      const m = sdofModel(10_000, periodS, zeta);
      const sim = simulate(m, gm, { groundMotionId: gm.id, targetPgaG: ampG, retrofit: false });
      const u = sim.floorDispM[0];
      const tail = u.slice(Math.floor(u.length * 0.75)); // last 20 s, transients decayed (exp(-zeta wn 60) < 1e-16)
      const measured = Math.max(...tail.map(Math.abs));
      const analytic = (ampG * G) / (wn * wn) / Math.sqrt((1 - r * r) ** 2 + (2 * zeta * r) ** 2);
      expect(Math.abs(measured - analytic) / analytic).toBeLessThan(0.02);
    });
  }

  test("output is sampled at 50 Hz with matching array lengths", () => {
    const gm = sineMotion("sine-out", 2, 0.3, 10);
    const sim = simulate(sdofModel(1000, 0.4, 0.05), gm, { groundMotionId: gm.id, targetPgaG: 0.3, retrofit: false });
    expect(sim.dtS).toBe(0.005);
    expect(sim.t[1] - sim.t[0]).toBeCloseTo(0.02, 12);
    expect(sim.t.length).toBe(501);
    expect(sim.groundAccelG.length).toBe(sim.t.length);
    expect(sim.floorDispM[0].length).toBe(sim.t.length);
  });

  test("ground motion is scaled to the target PGA (site class B, F_PGA = 1)", () => {
    const gm = sineMotion("sine-scale", 1.25, 0.25, 5); // peaks at 0.2 s + n 0.8 s, all on 50 Hz output samples
    const sim = simulate(sdofModel(1000, 0.4, 0.05), gm, { groundMotionId: gm.id, targetPgaG: 0.8, retrofit: false });
    expect(Math.max(...sim.groundAccelG.map(Math.abs))).toBeCloseTo(0.8, 3);
  });

  test("target PGA outside 0.1-1.2 g is rejected", () => {
    const gm = sineMotion("sine-bad", 1, 0.25, 2);
    expect(() => simulate(sdofModel(1000, 0.4, 0.05), gm, { groundMotionId: gm.id, targetPgaG: 1.5, retrofit: false })).toThrow(RangeError);
  });
});
