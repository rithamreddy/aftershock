import { describe, expect, test } from "vitest";
import { buildModel, periodsOf, shearBuildingEigenvalue } from "../model";
import { simulate } from "../newmark";
import { buildings, groundMotions } from "./fixtures";
import type { Scenario } from "../types";

const base = (gmId: string): Scenario => ({ groundMotionId: gmId, targetPgaG: 0.6, retrofit: false });

describe("eigen solver", () => {
  test("two equal stories match the closed form lambda = (3 -/+ sqrt5)/2 k/m", () => {
    const m = 2.5e5, k = 4.0e7;
    expect(shearBuildingEigenvalue([m, m], [k, k], 0)).toBeCloseTo(((3 - Math.sqrt(5)) / 2) * (k / m), 6);
    expect(shearBuildingEigenvalue([m, m], [k, k], 1)).toBeCloseTo(((3 + Math.sqrt(5)) / 2) * (k / m), 6);
  });
  test("one story gives k/m", () => {
    expect(periodsOf([1000], [4e6]).omega1).toBeCloseTo(Math.sqrt(4e3), 9);
  });
});

describe("model (spec 5.1)", () => {
  const gm = groundMotions()[0];
  for (const b of buildings()) {
    test(`${b.id}: the calibrated uniform model has the ASCE 7 period; a soft story only lengthens it`, () => {
      const m = buildModel(b, base(gm.id));
      const target = Number(m.params.targetPeriodS.value);
      const k = Number(m.params.upperStoryStiffnessNPerM.value);
      const uniform = periodsOf(m.massesKg, m.massesKg.map(() => k)).omega1;
      expect(Math.abs((2 * Math.PI) / uniform - target) / target).toBeLessThan(0.01);
      if (m.stiffnessNPerM.every((ki) => Math.abs(ki - k) / k < 1e-12)) {
        expect(Math.abs(m.periodS - target) / target).toBeLessThan(0.01); // regular building: built model = T
      } else {
        expect(m.periodS).toBeGreaterThan(target);
      }
    });
  }

  test("stiffness profile follows the plans: soft-story heroes have a softer ground story", () => {
    const hero = buildings().find((b) => b.demo_role === "hero_unretrofitted")!;
    const m = buildModel(hero, base(gm.id));
    expect(m.stiffnessNPerM[0]).toBeLessThan(m.stiffnessNPerM[1]);
    expect(m.params.softStoryStiffnessRatio.provenance).toBe("representative");
  });

  test("what-if retrofit multiplies the ground story by 3, capped at the upper-story stiffness", () => {
    const hero = buildings().find((b) => b.demo_role === "hero_unretrofitted")!;
    const before = buildModel(hero, base(gm.id));
    const after = buildModel(hero, { ...base(gm.id), retrofit: true });
    const k = Number(before.params.upperStoryStiffnessNPerM.value);
    expect(after.stiffnessNPerM[0]).toBeCloseTo(Math.min(3 * before.stiffnessNPerM[0], k), 6);
  });

  test("floor weight cancels out of the drift (stiffness is calibrated to the period)", () => {
    const b = buildings()[0];
    const s1 = { ...base(gm.id), overrides: { floorWeightKPa: 0.8 } };
    const s2 = { ...base(gm.id), overrides: { floorWeightKPa: 9.0 } };
    const d1 = simulate(buildModel(b, s1), gm, s1).peakDriftRatio;
    const d2 = simulate(buildModel(b, s2), gm, s2).peakDriftRatio;
    d1.forEach((d, i) => expect(Math.abs(d2[i] - d) / d).toBeLessThan(1e-6)); // round-off only
  });

  test("roof mass is 0.75 of a floor", () => {
    const m = buildModel(buildings()[0], base(gm.id));
    expect(m.massesKg[m.stories - 1] / m.massesKg[0]).toBeCloseTo(0.75, 12);
  });
});
