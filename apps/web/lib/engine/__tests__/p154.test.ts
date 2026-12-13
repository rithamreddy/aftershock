import { describe, expect, test } from "vitest";
import { buildModel } from "../model";
import { p154 } from "../p154";
import { hero } from "./fixtures";
import type { Building, Scenario } from "../types";

// Hand calculations, written out in docs/validation.md. FEMA P-154 (2015) Level 1,
// Very High Seismicity form (all 8 buildings have SS >= 1.5 g, P-154 Table 2-2).
const s: Scenario = { groundMotionId: "x", targetPgaG: 0.6, retrofit: false };
const run = (b: Building, sc: Scenario = s) => p154(b, buildModel(b, sc), sc);

describe("FEMA P-154 score for the hero buildings (spec 5.7)", () => {
  test("hero_unretrofitted: W1A 1.9 - 0.9 (severe VL1) - 0.3 (pre-code) = 0.7", () => {
    const b = hero("hero_unretrofitted");
    expect(b.fields.structural_system.value).toBe("W1A");
    expect(b.fields.year_built.value).toBeLessThan(1941);
    expect(b.fields.site_class.value).toBe("D");
    const r = run(b);
    expect(r.region).toBe("very_high");
    expect(r.basic).toBe(1.9);
    expect(r.modifiers.map((m) => m.value)).toEqual([-0.9, -0.3]);
    expect(r.final).toBe(0.7);
  });

  test("hero_retrofitted: W1A 1.9 - 0.3 (pre-code) = 1.6; the retrofit cancels the VL1 penalty (P-154 4.3.7)", () => {
    const b = hero("hero_retrofitted");
    expect(b.fields.retrofit_status.value).toBe("completed");
    const r = run(b);
    expect(r.modifiers.map((m) => m.value)).toEqual([0, -0.3]);
    expect(r.final).toBe(1.6);
  });

  test("hero_modern: W1A 1.9 + 1.9 (post-benchmark, built after 1997) = 3.8; site class C has no soil modifier", () => {
    const b = hero("hero_modern");
    expect(b.fields.year_built.value).toBeGreaterThanOrEqual(1997);
    expect(b.fields.site_class.value).toBe("C");
    const r = run(b);
    expect(r.modifiers.map((m) => m.value)).toEqual([1.9]);
    expect(r.final).toBe(3.8);
  });

  test("S_min floor applies: soil E on the unretrofitted hero cannot push S below 0.7", () => {
    const b = hero("hero_unretrofitted");
    const r = run(b, { ...s, siteClassOverride: "E" });
    expect(r.modifiers.map((m) => m.value)).toEqual([-0.9, -0.3, -0.2]);
    expect(r.final).toBe(0.7);
  });

  test("soil A/B adds the published bonus", () => {
    const r = run(hero("hero_modern"), { ...s, siteClassOverride: "B" });
    expect(r.final).toBe(4.3);
  });
});
