import {
  Building,
  Scenario,
  StructuralModel,
  DataGapError,
  finite,
} from "./types.js";
import { WEIGHT } from "./tables.js";
import { eigenvalues } from "./linalg.js";
export function buildModel(b: Building, s: Scenario): StructuralModel {
  const o = s.overrides ?? {},
    f = b.fields,
    params: StructuralModel["params"] = {};
  const n = finite(o.stories ?? f.stories?.value, "stories", 1, 8);
  if (!Number.isInteger(n)) throw new DataGapError("Stories must be integral");
  const system = o.structuralSystem ?? f.structural_system?.value;
  if (
    typeof system !== "string" ||
    !["W1", "W1A", "W2", "C1", "C3", "S1", "URM"].includes(system)
  )
    throw new DataGapError("Structural classification unresolved");
  const area = finite(f.floor_area_m2?.value, "floor area", 0.01, 1e6) / n;
  const height =
    o.storyHeightM ??
    (typeof f.height_m?.value === "number" ? f.height_m.value / n : 3);
  finite(height, "story height", 1, 10);
  const weight = finite(
    o.floorWeightKPa ?? WEIGHT[system],
    "floor weight",
    0.1,
    30,
  );
  const damping = finite(o.dampingRatio ?? 0.05, "damping", 0.001, 0.3);
  const masses = Array.from(
    { length: n },
    (_, i) => ((weight * 1000 * area) / 9.81) * (i === n - 1 ? 0.75 : 1),
  );
  const [ct, x] =
    system === "C1"
      ? [0.016, 0.9]
      : system === "S1"
        ? [0.028, 0.8]
        : [0.02, 0.75];
  const target = ct * ((height * n) / 0.3048) ** x;
  const lambda = eigenvalues(masses, Array(n).fill(1))[0];
  const k = ((2 * Math.PI) / target) ** 2 / lambda;
  const stiffness = Array(n).fill(k);
  let ratio = 1,
    rule = "spec §5.1 fallback";
  const plans = f.floor_plans?.value as
    | { story: number; wall_density_x: number; wall_density_y: number }[]
    | null;
  if (plans && plans.length === n && n > 1) {
    const sorted = [...plans].sort((a, b) => a.story - b.story);
    const densities = sorted.map((p) =>
      Math.min(
        finite(p.wall_density_x, "wall density", 0, 1),
        finite(p.wall_density_y, "wall density", 0, 1),
      ),
    );
    const upper = densities.slice(1).reduce((a, b) => a + b, 0) / (n - 1);
    if (upper <= 0) throw new DataGapError("Upper story wall density is zero");
    for (let i = 0; i < n; i++)
      stiffness[i] *= Math.max(0.15, Math.min(1, densities[i] / upper));
    ratio = stiffness[0] / k;
    rule = "spec §5.1 representative wall-density ratio";
  } else if (
    f.soft_story_listed?.value === true &&
    f.retrofit_status?.value !== "completed"
  )
    ratio = 0.3;
  if (o.softStoryStiffnessRatio !== undefined)
    ratio = finite(o.softStoryStiffnessRatio, "soft story ratio", 0.15, 1);
  stiffness[0] = k * Math.min(1, ratio * (s.retrofit ? 3 : 1));
  const level = o.codeLevel ?? f.code_level?.value;
  if (!["pre", "moderate", "high"].includes(String(level)))
    throw new DataGapError("Code level unresolved");
  const site = s.siteClassOverride ?? f.site_class?.value;
  if (!["A", "B", "C", "D", "E"].includes(String(site)))
    throw new DataGapError("Site class unresolved");
  for (const [key, value, provenance, r] of [
    [
      "structuralSystem",
      system,
      o.structuralSystem ? "override" : "derived",
      "spec §4.4",
    ],
    [
      "codeLevel",
      String(level),
      o.codeLevel ? "override" : "derived",
      "spec §4.4",
    ],
    [
      "siteClass",
      String(site),
      s.siteClassOverride ? "override" : "derived",
      "spec §4.4",
    ],
    [
      "floorWeightKPa",
      weight,
      o.floorWeightKPa !== undefined ? "override" : "default",
      "spec §5.1; engineering load citation pending",
    ],
    [
      "softStoryStiffnessRatio",
      stiffness[0] / k,
      o.softStoryStiffnessRatio !== undefined ? "override" : "default",
      rule,
    ],
    [
      "targetPeriodS",
      target,
      "derived",
      "spec §5.1 ASCE approximate-period formula; calibration before wall scaling",
    ],
  ] as const)
    params[key] = { value, provenance, rule: r };
  return {
    stories: n,
    storyHeightsM: Array(n).fill(height),
    massesKg: masses,
    stiffnessNPerM: stiffness,
    dampingRatio: damping,
    periodS: (2 * Math.PI) / Math.sqrt(eigenvalues(masses, stiffness)[0]),
    params,
  };
}
