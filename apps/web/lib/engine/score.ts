import {
  Building,
  Scenario,
  StructuralModel,
  SimResult,
  RiskResult,
} from "./types.js";
import { p154 } from "./p154.js";
export function score(
  b: Building,
  m: StructuralModel,
  sim: SimResult,
  s: Scenario,
): RiskResult {
  const screening = p154(b, m, s),
    p = sim.damageProb[sim.governingStory].extensive;
  const value = Math.round(100 * (0.5 * screening.rS + 0.5 * p));
  const keys = [
    "year_built",
    "stories",
    "height_m",
    "floor_area_m2",
    "structural_system",
    "soft_story_listed",
    "retrofit_status",
    "site_class",
  ];
  // Derived fields are counted only with an explicit dependency trail; rule prose alone is insufficient.
  const share =
    keys.filter(
      (k) =>
        b.fields[k]?.value != null && b.fields[k].provenance === "documented",
    ).length / keys.length;
  return {
    score: value,
    tier:
      value < 25
        ? "Low"
        : value < 50
          ? "Moderate"
          : value < 75
            ? "High"
            : "Very High",
    components: { p154: screening, sim: { pExtensivePlus: p } },
    dataConfidence: {
      level: share >= 0.75 ? "High" : share >= 0.5 ? "Medium" : "Low",
      documentedShare: share,
    },
    sensitivity: [],
    nextStep:
      screening.final < 2
        ? "Detailed seismic evaluation recommended (FEMA P-154 cutoff S < 2.0; e.g. ASCE 41 Tier 1)."
        : "Screening does not flag this building for detailed evaluation at this scenario.",
  };
}
