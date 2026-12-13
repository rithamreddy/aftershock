// 0-100 risk score (spec 5.5). The formula is fixed by the spec.

import { buildModel } from "./model";
import { simContext, simulate } from "./newmark";
import { p154 } from "./p154";
import { sensitivity } from "./sensitivity";
import type { Building, RiskFlag, RiskResult, Scenario, SimResult, StructuralModel } from "./types";

export const NEXT_STEP_FLAGGED =
  "Detailed seismic evaluation recommended (FEMA P-154 cutoff S < 2.0; e.g. ASCE 41 Tier 1).";
export const NEXT_STEP_CLEAR = "Screening does not flag this building for detailed evaluation at this scenario.";
const CONFIDENCE_INPUTS = [
  "year_built", "stories", "height_m", "floor_area_m2", "structural_system", "soft_story_listed", "retrofit_status", "site_class",
] as const;

export function tierOf(score: number): RiskResult["tier"] {
  if (score >= 75) return "Very High";
  if (score >= 50) return "High";
  if (score >= 25) return "Moderate";
  return "Low";
}

export function dataConfidence(b: Building): RiskResult["dataConfidence"] {
  const ok = CONFIDENCE_INPUTS.filter((k) => {
    const f = b.fields[k];
    return f.value !== null && (f.provenance === "documented" || f.provenance === "derived");
  }).length;
  const share = ok / CONFIDENCE_INPUTS.length;
  return { level: share >= 0.75 ? "High" : share >= 0.5 ? "Medium" : "Low", documentedShare: share };
}

function flags(b: Building, m: StructuralModel, regionNote: string | null): RiskFlag[] {
  const out: RiskFlag[] = [];
  const f = b.fields;
  if (f.liquefaction_zone.value === true) {
    out.push({
      id: "liquefaction_zone", severity: "warning",
      message: "Inside a state liquefaction hazard zone. FEMA P-154 treats liquefiable soil as Soil Type F, which a Level 1 screening cannot score; a geotechnical evaluation is recommended.",
      source: "FEMA P-154 (2015) Table 2-5, p. 2-30; CGS Seismic Hazard Zones",
    });
  }
  if (f.landslide_zone.value === true) {
    out.push({
      id: "landslide_zone", severity: "warning",
      message: "Inside a state earthquake-induced landslide hazard zone. The score does not include ground failure.",
      source: "CGS Seismic Hazard Zones",
    });
  }
  if (f.retrofit_status.value === "in_progress") {
    out.push({
      id: "retrofit_in_progress", severity: "info",
      message: "A seismic permit is filed or issued but not complete, so no retrofit credit is given.",
      source: "Spec 4.4 rule 1; DataSF permits",
    });
  }
  const plans = f.floor_plans.value;
  if (plans && plans.length) {
    out.push({
      id: "representative_plans", severity: "info",
      message: "Wall layouts are representative stand-ins (CubiCasa5K and a garage typology), not this building's plans; they set the soft-story stiffness ratio.",
      source: "Spec 4.5",
    });
  }
  if (m.params.retrofitApplied.value === "yes" && f.soft_story_listed.value === true) {
    out.push({
      id: "retrofit_not_guarantee", severity: "info",
      message: "A retrofit does not guarantee a score above the cut-off.",
      source: "FEMA P-154 (2015) section 4.3.7, p. 4-18",
    });
  }
  if (regionNote) out.push({ id: "seismicity_region", severity: "info", message: regionNote, source: "FEMA P-154 Table 2-2" });
  return out;
}

/** Everything except the sensitivity analysis. */
export function scoreCore(b: Building, m: StructuralModel, sim: SimResult, s: Scenario): Omit<RiskResult, "sensitivity"> {
  const p = p154(b, m, s);
  const rS = Math.min(1, Math.max(0, 1 - p.final / 3));
  const pExtensivePlus = Math.max(0, ...sim.damageProb.map((d) => d.extensive));
  const value = Math.round(100 * (0.5 * rS + 0.5 * pExtensivePlus));
  return {
    score: value,
    tier: tierOf(value),
    components: { p154: { basic: p.basic, modifiers: p.modifiers, final: p.final, rS }, sim: { pExtensivePlus } },
    dataConfidence: dataConfidence(b),
    nextStep: p.final < 2.0 ? NEXT_STEP_FLAGGED : NEXT_STEP_CLEAR,
    flags: flags(b, m, p.regionNote),
  };
}

export function score(b: Building, m: StructuralModel, sim: SimResult, s: Scenario): RiskResult {
  const core = scoreCore(b, m, sim, s);
  const ctx = simContext.get(sim);
  const sens = ctx
    ? sensitivity(b, m, s, (bb, ss) => {
        const mm = buildModel(bb, ss);
        return scoreCore(bb, mm, simulate(mm, ctx.gm, ss, { timeHistory: false }), ss).score;
      })
    : [];
  return { ...core, sensitivity: sens };
}
