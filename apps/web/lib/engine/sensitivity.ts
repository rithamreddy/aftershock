import { Building, GroundMotion, Scenario, RiskResult } from "./types.js";
import { buildModel } from "./model.js";
import { simulate } from "./newmark.js";
import { score } from "./score.js";
// Project exploration ranges, not uncertainty distributions or confidence intervals.
export function sensitivity(
  b: Building,
  gm: GroundMotion,
  s: Scenario,
): RiskResult["sensitivity"] {
  const variants: {
    input: string;
    low: number;
    high: number;
    lo: Scenario;
    hi: Scenario;
  }[] = [];
  const add = (
    input: "floorWeightKPa" | "softStoryStiffnessRatio" | "storyHeightM",
    low: number,
    high: number,
  ) =>
    variants.push({
      input,
      low,
      high,
      lo: { ...s, overrides: { ...s.overrides, [input]: low } },
      hi: { ...s, overrides: { ...s.overrides, [input]: high } },
    });
  if (s.overrides?.floorWeightKPa === undefined) {
    const m = buildModel(b, s),
      weight = Number(m.params.floorWeightKPa.value);
    add("floorWeightKPa", weight * 0.75, weight * 1.25);
  }
  if (
    b.fields.floor_plans?.value == null &&
    s.overrides?.softStoryStiffnessRatio === undefined
  )
    add("softStoryStiffnessRatio", 0.15, 1);
  if (
    b.fields.height_m?.provenance === "default" &&
    s.overrides?.storyHeightM === undefined
  )
    add("storyHeightM", 2.5, 3.5);
  if (b.fields.retrofit_status?.value === "none_found")
    variants.push({
      input: "hypotheticalRetrofit",
      low: 0,
      high: 1,
      lo: { ...s, retrofit: false },
      hi: { ...s, retrofit: true },
    });
  const evaluate = (sc: Scenario) => {
    const m = buildModel(b, sc);
    return score(b, m, simulate(m, gm, sc), sc).score;
  };
  return variants
    .map((v) => ({
      input: v.input,
      low: v.low,
      high: v.high,
      scoreLow: evaluate(v.lo),
      scoreHigh: evaluate(v.hi),
    }))
    .sort(
      (a, b) =>
        Math.abs(b.scoreHigh - b.scoreLow) - Math.abs(a.scoreHigh - a.scoreLow),
    )
    .slice(0, 3);
}
