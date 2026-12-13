import { describe, expect, test } from "vitest";
import { damageProbs, normalCdf, thresholds } from "../fragility";

describe("fragility (spec 5.3)", () => {
  test("standard normal CDF", () => {
    expect(normalCdf(0)).toBeCloseTo(0.5, 7);
    expect(normalCdf(1)).toBeCloseTo(0.8413447, 6);
    expect(normalCdf(-1.959964)).toBeCloseTo(0.025, 6);
  });
  test("probability is 0.5 at the median drift and ordered by damage state", () => {
    const th = thresholds("W1", "pre");
    expect(th.drift).toEqual([0.0032, 0.0079, 0.0245, 0.06]);
    const p = damageProbs(0.0245, th);
    expect(p.extensive).toBeCloseTo(0.5, 7);
    expect(p.slight).toBeGreaterThan(p.moderate);
    expect(p.moderate).toBeGreaterThan(p.extensive);
    expect(p.extensive).toBeGreaterThan(p.complete);
  });
  test("zero drift means zero damage", () => {
    expect(damageProbs(0, thresholds("W1", "high"))).toEqual({ slight: 0, moderate: 0, extensive: 0, complete: 0 });
  });
  test("C3 and URM have no High-Code row, so the Low-Code row is used and the fallback is stated", () => {
    const th = thresholds("URML", "high");
    expect(th.level).toBe("low");
    expect(th.drift).toEqual([0.003, 0.006, 0.015, 0.035]);
    expect(th.fallback).toMatch(/shaded/);
  });
  test("Hazus rows for our 8 buildings are the published values", () => {
    expect(thresholds("W1", "high").drift).toEqual([0.004, 0.012, 0.04, 0.1]);
    expect(thresholds("W1", "moderate").drift).toEqual([0.004, 0.0099, 0.0306, 0.075]);
    expect(thresholds("C1M", "pre").drift).toEqual([0.0027, 0.0043, 0.0107, 0.0267]);
  });
});
