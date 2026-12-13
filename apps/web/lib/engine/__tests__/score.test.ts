import { describe, expect, test } from "vitest";
import { runAll } from "../index";
import { NEXT_STEP_CLEAR, NEXT_STEP_FLAGGED, tierOf } from "../score";
import { buildings, groundMotions, hero, sineMotion } from "./fixtures";
import type { Scenario } from "../types";

describe("score formula (spec 5.5)", () => {
  test("tiers", () => {
    expect([0, 24, 25, 49, 50, 74, 75, 100].map(tierOf)).toEqual(["Low", "Low", "Moderate", "Moderate", "High", "High", "Very High", "Very High"]);
  });

  for (const b of buildings()) {
    test(`${b.id}: score = round(100 (0.5 rS + 0.5 pExtensivePlus)) and the result is well formed`, () => {
      const gm = groundMotions()[0];
      const { sim, risk } = runAll(b, gm, { groundMotionId: gm.id, targetPgaG: 0.6, retrofit: false });
      const S = risk.components.p154.final;
      const rS = Math.min(1, Math.max(0, 1 - S / 3));
      expect(risk.components.p154.rS).toBeCloseTo(rS, 12);
      const pExt = Math.max(...sim.damageProb.map((d) => d.extensive));
      expect(risk.components.sim.pExtensivePlus).toBe(pExt);
      expect(sim.damageProb[sim.governingStory].extensive).toBe(pExt);
      expect(risk.score).toBe(Math.round(100 * (0.5 * rS + 0.5 * pExt)));
      expect(Number.isInteger(risk.score)).toBe(true);
      expect(risk.tier).toBe(tierOf(risk.score));
      expect(risk.nextStep).toBe(S < 2 ? NEXT_STEP_FLAGGED : NEXT_STEP_CLEAR);
      expect(risk.sensitivity.length).toBeLessThanOrEqual(3);
      expect(["High", "Medium", "Low"]).toContain(risk.dataConfidence.level);
    });
  }
});

describe("ordering (spec 5.7): unretrofitted hero > retrofitted hero > modern hero", () => {
  const heroes = [hero("hero_unretrofitted"), hero("hero_retrofitted"), hero("hero_modern")];
  for (const gm of groundMotions()) {
    for (const pga of [0.2, 0.4, 0.6, 0.8, 1.0, 1.2]) {
      test(`${gm.id} at ${pga} g`, () => {
        const s: Scenario = { groundMotionId: gm.id, targetPgaG: pga, retrofit: false };
        const [u, r, m] = heroes.map((b) => runAll(b, gm, s).risk.score);
        expect(u).toBeGreaterThan(r);
        expect(r).toBeGreaterThan(m);
      });
    }
  }
});

describe("repeatability (spec 5.7)", () => {
  test("same input, identical output", () => {
    const gm = groundMotions()[1];
    const s: Scenario = { groundMotionId: gm.id, targetPgaG: 0.7, retrofit: false, overrides: { dampingRatio: 0.04 } };
    const b = hero("hero_unretrofitted");
    expect(JSON.stringify(runAll(b, gm, s))).toBe(JSON.stringify(runAll(b, gm, s)));
  });
});

describe("sensitivity and flags", () => {
  test("unretrofitted hero: the soft-story ratio and the missing retrofit are top drivers, sorted by swing", () => {
    const gm = groundMotions()[0];
    const { risk } = runAll(hero("hero_unretrofitted"), gm, { groundMotionId: gm.id, targetPgaG: 0.6, retrofit: false });
    const inputs = risk.sensitivity.map((x) => x.input);
    expect(inputs).toContain("softStoryStiffnessRatio");
    expect(inputs).toContain("retrofit_status");
    const swings = risk.sensitivity.map((x) => Math.abs(x.scoreHigh - x.scoreLow));
    expect([...swings].sort((a, b) => b - a)).toEqual(swings);
    const retro = risk.sensitivity.find((x) => x.input === "retrofit_status")!;
    expect(retro.scoreHigh).toBeLessThan(retro.scoreLow);
  });

  test("buildings in a liquefaction zone carry the Soil Type F flag", () => {
    const gm = groundMotions()[0];
    for (const b of buildings()) {
      const { risk } = runAll(b, gm, { groundMotionId: gm.id, targetPgaG: 0.6, retrofit: false });
      expect(risk.flags.some((f) => f.id === "liquefaction_zone")).toBe(b.fields.liquefaction_zone.value === true);
    }
  });

  test("runAll refuses a ground motion that does not match the scenario", () => {
    const [a, b] = groundMotions();
    expect(() => runAll(hero("hero_modern"), a, { groundMotionId: b.id, targetPgaG: 0.5, retrofit: false })).toThrow();
  });
});

describe("performance (spec 3.3)", () => {
  test("runAll for 8 stories and a 40 s record takes under 150 ms", () => {
    const gm = sineMotion("perf-40s", 1.7, 0.4, 40);
    const s: Scenario = { groundMotionId: gm.id, targetPgaG: 0.8, retrofit: false, overrides: { stories: 8 } };
    const b = hero("hero_unretrofitted");
    runAll(b, gm, s); // warm-up (JIT)
    const times: number[] = [];
    for (let i = 0; i < 7; i++) {
      const t0 = performance.now();
      const { model } = runAll(b, gm, s);
      times.push(performance.now() - t0);
      expect(model.stories).toBe(8);
    }
    times.sort((x, y) => x - y);
    expect(times[3]).toBeLessThan(150);
  });
});
