// Published values used by the engine. Every number has a citation; nothing is typed from memory.
// P154 and HAZUS_DRIFT were generated from the source PDFs by text extraction and checked
// against page renders (see docs/scoring.md for the procedure).

import type { CodeLevel, HazusType, P154Type, SeismicityRegion, SiteClass } from "./types";

export const G = 9.81; // m/s2, spec 5.1 and 5.2

export type P154Row = {
  basic: number;
  vl1_severe: number;
  vl1_moderate: number;
  pl1: number;
  pre_code: number;
  post_benchmark: number | null; // null = "NA" on the form
  soil_ab: number;
  soil_e_1to3: number;
  soil_e_gt3: number;
  s_min: number;
};

export type HazusLevel = "high" | "moderate" | "low" | "pre";

export const P154: Partial<Record<SeismicityRegion, { source: string; rows: Record<P154Type, P154Row> }>> = {
  very_high: { source: "FEMA P-154 (2015) Appendix B, Level 1 form, Very High Seismicity, data-collection form p.2 of the ATC forms PDF", rows: {
    W1: { basic: 2.1, vl1_severe: -0.9, vl1_moderate: -0.6, pl1: -0.7, pre_code: -0.3, post_benchmark: 1.9, soil_ab: 0.5, soil_e_1to3: 0.0, soil_e_gt3: -0.4, s_min: 0.7 },
    W1A: { basic: 1.9, vl1_severe: -0.9, vl1_moderate: -0.5, pl1: -0.7, pre_code: -0.3, post_benchmark: 1.9, soil_ab: 0.5, soil_e_1to3: -0.2, soil_e_gt3: -0.4, s_min: 0.7 },
    W2: { basic: 1.8, vl1_severe: -0.9, vl1_moderate: -0.5, pl1: -0.6, pre_code: -0.3, post_benchmark: 2.0, soil_ab: 0.4, soil_e_1to3: -0.4, soil_e_gt3: -0.4, s_min: 0.7 },
    S1: { basic: 1.5, vl1_severe: -0.8, vl1_moderate: -0.4, pl1: -0.5, pre_code: -0.3, post_benchmark: 1.0, soil_ab: 0.3, soil_e_1to3: -0.3, soil_e_gt3: -0.3, s_min: 0.5 },
    C1: { basic: 1.0, vl1_severe: -0.7, vl1_moderate: -0.4, pl1: -0.4, pre_code: -0.1, post_benchmark: 1.4, soil_ab: 0.2, soil_e_1to3: -0.1, soil_e_gt3: -0.1, s_min: 0.3 },
    C3: { basic: 0.9, vl1_severe: -0.6, vl1_moderate: -0.3, pl1: -0.3, pre_code: 0.0, post_benchmark: null, soil_ab: 0.1, soil_e_1to3: 0.0, soil_e_gt3: -0.1, s_min: 0.3 },
    URM: { basic: 0.9, vl1_severe: -0.6, vl1_moderate: -0.3, pl1: -0.3, pre_code: 0.0, post_benchmark: null, soil_ab: 0.1, soil_e_1to3: 0.0, soil_e_gt3: 0.0, s_min: 0.2 },
  } },
  high: { source: "FEMA P-154 (2015) Appendix B, Level 1 form, High Seismicity, data-collection form p.4 of the ATC forms PDF", rows: {
    W1: { basic: 3.6, vl1_severe: -1.2, vl1_moderate: -0.7, pl1: -1.1, pre_code: -1.1, post_benchmark: 1.6, soil_ab: 0.1, soil_e_1to3: 0.2, soil_e_gt3: -0.3, s_min: 1.1 },
    W1A: { basic: 3.2, vl1_severe: -1.2, vl1_moderate: -0.7, pl1: -1.0, pre_code: -1.0, post_benchmark: 1.9, soil_ab: 0.3, soil_e_1to3: 0.2, soil_e_gt3: -0.6, s_min: 0.9 },
    W2: { basic: 2.9, vl1_severe: -1.2, vl1_moderate: -0.7, pl1: -1.0, pre_code: -0.9, post_benchmark: 2.2, soil_ab: 0.5, soil_e_1to3: 0.1, soil_e_gt3: -0.9, s_min: 0.7 },
    S1: { basic: 2.1, vl1_severe: -1.0, vl1_moderate: -0.6, pl1: -0.8, pre_code: -0.6, post_benchmark: 1.4, soil_ab: 0.4, soil_e_1to3: -0.2, soil_e_gt3: -0.6, s_min: 0.5 },
    C1: { basic: 1.5, vl1_severe: -0.9, vl1_moderate: -0.5, pl1: -0.6, pre_code: -0.4, post_benchmark: 1.9, soil_ab: 0.4, soil_e_1to3: 0.0, soil_e_gt3: -0.5, s_min: 0.3 },
    C3: { basic: 1.2, vl1_severe: -0.7, vl1_moderate: -0.4, pl1: -0.5, pre_code: -0.1, post_benchmark: null, soil_ab: 0.3, soil_e_1to3: -0.2, soil_e_gt3: -0.3, s_min: 0.3 },
    URM: { basic: 1.0, vl1_severe: -0.7, vl1_moderate: -0.4, pl1: -0.4, pre_code: 0.0, post_benchmark: null, soil_ab: 0.3, soil_e_1to3: -0.2, soil_e_gt3: -0.2, s_min: 0.2 },
  } },
};
export const HAZUS_DRIFT: Record<HazusLevel, { table: string; rows: Partial<Record<HazusType, { page: string; drift: [number, number, number, number] }>> }> = {
  high: { table: "Hazus 6.1 Earthquake Model Technical Manual, Table 5-19 Structural Fragility Curve Parameters - High-Code Seismic Design Level", rows: {
    W1: { page: "5-46", drift: [0.004, 0.012, 0.04, 0.1] },
    W2: { page: "5-46", drift: [0.004, 0.012, 0.04, 0.1] },
    C1L: { page: "5-46", drift: [0.005, 0.01, 0.03, 0.08] },
    C1M: { page: "5-46", drift: [0.0033, 0.0067, 0.02, 0.0533] },
    C1H: { page: "5-46", drift: [0.0025, 0.005, 0.015, 0.04] },
    S1L: { page: "5-46", drift: [0.006, 0.012, 0.03, 0.08] },
    S1M: { page: "5-46", drift: [0.004, 0.008, 0.02, 0.0533] },
    S1H: { page: "5-46", drift: [0.003, 0.006, 0.015, 0.04] },
    // C3L: shaded (not applicable at this design level)
    // C3M: shaded (not applicable at this design level)
    // C3H: shaded (not applicable at this design level)
    // URML: shaded (not applicable at this design level)
    // URMM: shaded (not applicable at this design level)
  } },
  moderate: { table: "Hazus 6.1 Earthquake Model Technical Manual, Table 5-20 Structural Fragility Curve Parameters – Moderate Code Seismic Design Level", rows: {
    W1: { page: "5-47", drift: [0.004, 0.0099, 0.0306, 0.075] },
    W2: { page: "5-47", drift: [0.004, 0.0099, 0.0306, 0.075] },
    C1L: { page: "5-48", drift: [0.005, 0.0087, 0.0233, 0.06] },
    C1M: { page: "5-48", drift: [0.0033, 0.0058, 0.0156, 0.04] },
    C1H: { page: "5-48", drift: [0.0025, 0.0043, 0.0117, 0.03] },
    S1L: { page: "5-47", drift: [0.006, 0.0104, 0.0235, 0.06] },
    S1M: { page: "5-47", drift: [0.004, 0.0069, 0.0157, 0.04] },
    S1H: { page: "5-47", drift: [0.003, 0.0052, 0.0118, 0.03] },
    // C3L: shaded (not applicable at this design level)
    // C3M: shaded (not applicable at this design level)
    // C3H: shaded (not applicable at this design level)
    // URML: shaded (not applicable at this design level)
    // URMM: shaded (not applicable at this design level)
  } },
  low: { table: "Hazus 6.1 Earthquake Model Technical Manual, Table 5-21 Structural Fragility Curve Parameters - Low-Code Seismic Design level", rows: {
    W1: { page: "5-49", drift: [0.004, 0.0099, 0.0306, 0.075] },
    W2: { page: "5-49", drift: [0.004, 0.0099, 0.0306, 0.075] },
    C1L: { page: "5-49", drift: [0.005, 0.008, 0.02, 0.05] },
    C1M: { page: "5-49", drift: [0.0033, 0.0053, 0.0133, 0.0333] },
    C1H: { page: "5-49", drift: [0.0025, 0.004, 0.01, 0.025] },
    S1L: { page: "5-49", drift: [0.006, 0.0096, 0.0203, 0.05] },
    S1M: { page: "5-49", drift: [0.004, 0.0064, 0.0135, 0.0333] },
    S1H: { page: "5-49", drift: [0.003, 0.0048, 0.0101, 0.025] },
    C3L: { page: "5-49", drift: [0.003, 0.006, 0.015, 0.035] },
    C3M: { page: "5-49", drift: [0.002, 0.004, 0.01, 0.0233] },
    C3H: { page: "5-49", drift: [0.0015, 0.003, 0.0075, 0.0175] },
    URML: { page: "5-50", drift: [0.003, 0.006, 0.015, 0.035] },
    URMM: { page: "5-50", drift: [0.002, 0.004, 0.01, 0.0233] },
  } },
  pre: { table: "Hazus 6.1 Earthquake Model Technical Manual, Table 5-22 Structural Fragility Curve Parameters - Pre-Code Seismic Design Level", rows: {
    W1: { page: "5-50", drift: [0.0032, 0.0079, 0.0245, 0.06] },
    W2: { page: "5-50", drift: [0.0032, 0.0079, 0.0245, 0.06] },
    C1L: { page: "5-51", drift: [0.004, 0.0064, 0.016, 0.04] },
    C1M: { page: "5-51", drift: [0.0027, 0.0043, 0.0107, 0.0267] },
    C1H: { page: "5-51", drift: [0.002, 0.0032, 0.008, 0.02] },
    S1L: { page: "5-50", drift: [0.0048, 0.0076, 0.0162, 0.04] },
    S1M: { page: "5-50", drift: [0.0032, 0.0051, 0.0108, 0.0267] },
    S1H: { page: "5-50", drift: [0.0024, 0.0038, 0.0081, 0.02] },
    C3L: { page: "5-51", drift: [0.0024, 0.0048, 0.012, 0.028] },
    C3M: { page: "5-51", drift: [0.0016, 0.0032, 0.008, 0.0187] },
    C3H: { page: "5-51", drift: [0.0012, 0.0024, 0.006, 0.014] },
    URML: { page: "5-51", drift: [0.0024, 0.0048, 0.012, 0.028] },
    URMM: { page: "5-51", drift: [0.0016, 0.0032, 0.008, 0.0187] },
  } },
};

/** FEMA P-154 (2015) Table 2-3, p. 2-20: benchmark years for the 1997 UBC / later code
 *  (null = no benchmark year: the type has no Post-Benchmark modifier). */
export const P154_BENCHMARK_YEAR: Record<P154Type, number | null> = {
  W1: 1976, W1A: 1997, W2: 1976, S1: 1994, C1: 1994, C3: null, URM: null,
};

/** FEMA P-154 (2015) p. 2-18: default year of initial seismic-code adoption
 *  in regions that adopted the UBC; buildings built before it take the Pre-Code modifier. */
export const P154_PRE_CODE_YEAR = 1941;

/** Hazus design levels used for a building's code level. "low" is only reached through the
 *  shaded-row fallback (C3 and URM have no High- or Moderate-Code rows). */
export const CODE_LEVEL_TO_HAZUS: Record<CodeLevel, HazusLevel> = { pre: "pre", moderate: "moderate", high: "high" };
export const HAZUS_FALLBACK_ORDER: HazusLevel[] = ["high", "moderate", "low", "pre"];

/** Spec 5.3: one lognormal dispersion for every damage state (a simplification; Hazus 6.1
 *  p. 5-42 builds total beta from beta_M = 0.4 and beta_C = 0.25-0.30 plus demand). */
export const FRAGILITY_BETA = 0.6;

/** ASCE 7 Table 12.8-2 approximate-period parameters, as quoted in FEMA P-751 (2012):
 *  steel moment frame p. 4-11; concrete moment frame and "all other" p. 7-14 (also p. 10-52). */
export const PERIOD_PARAMS: Record<"steel_mrf" | "concrete_mrf" | "other", { ct: number; x: number; source: string }> = {
  steel_mrf: { ct: 0.028, x: 0.8, source: "ASCE 7 Table 12.8-2 via FEMA P-751 p. 4-11" },
  concrete_mrf: { ct: 0.016, x: 0.9, source: "ASCE 7 Table 12.8-2 via FEMA P-751 p. 7-14" },
  other: { ct: 0.02, x: 0.75, source: "ASCE 7 Table 12.8-2 via FEMA P-751 p. 7-14 and p. 10-52" },
};

export function periodParamsFor(system: P154Type) {
  if (system === "S1") return PERIOD_PARAMS.steel_mrf;
  if (system === "C1") return PERIOD_PARAMS.concrete_mrf;
  return PERIOD_PARAMS.other;
}

/** FEMA P-750 (2009 NEHRP Provisions) Part 1, Table 11.8-1 "Site Coefficient F_PGA", p. 9.
 *  Columns: PGA <= 0.1, 0.2, 0.3, 0.4, >= 0.5 g; straight-line interpolation between them. */
export const F_PGA_PGA = [0.1, 0.2, 0.3, 0.4, 0.5];
export const F_PGA: Record<SiteClass, number[]> = {
  A: [0.8, 0.8, 0.8, 0.8, 0.8],
  B: [1.0, 1.0, 1.0, 1.0, 1.0],
  C: [1.2, 1.2, 1.1, 1.0, 1.0],
  D: [1.6, 1.4, 1.2, 1.1, 1.0],
  E: [2.5, 1.7, 1.2, 0.9, 0.9],
};
export const F_PGA_SOURCE = "FEMA P-750 (2009) Part 1 Table 11.8-1, p. 9";

export function fPga(site: SiteClass, pgaG: number): number {
  const row = F_PGA[site];
  if (pgaG <= F_PGA_PGA[0]) return row[0];
  for (let i = 1; i < F_PGA_PGA.length; i++) {
    if (pgaG <= F_PGA_PGA[i]) {
      const f = (pgaG - F_PGA_PGA[i - 1]) / (F_PGA_PGA[i] - F_PGA_PGA[i - 1]);
      return row[i - 1] + f * (row[i] - row[i - 1]);
    }
  }
  return row[row.length - 1];
}

/** Spec 5.1 default floor weights (kPa). Not from a cited table. They cancel out of the drift:
 *  stiffness is calibrated to the code period, so scaling every mass scales k by the same factor
 *  and leaves the response unchanged (docs/scoring.md). */
export const FLOOR_WEIGHT_KPA: Record<"wood" | "concrete" | "urm" | "steel", number> = {
  wood: 1.2, concrete: 7.0, urm: 9.0, steel: 7.0,
};
export function floorWeightFor(system: P154Type): { kpa: number; rule: string } {
  if (system.startsWith("W")) return { kpa: FLOOR_WEIGHT_KPA.wood, rule: "spec 5.1 wood default" };
  if (system === "URM") return { kpa: FLOOR_WEIGHT_KPA.urm, rule: "spec 5.1 URM default" };
  if (system === "S1") return { kpa: FLOOR_WEIGHT_KPA.steel, rule: "spec 5.1 concrete default used for steel (concrete-on-deck floors); no effect on drift" };
  return { kpa: FLOOR_WEIGHT_KPA.concrete, rule: "spec 5.1 concrete default" };
}

export const ROOF_MASS_FACTOR = 0.75; // spec 5.1
export const DEFAULT_STORY_HEIGHT_M = 3.0; // spec 5.1
export const DEFAULT_DAMPING = 0.05; // spec 5.1, Rayleigh in modes 1 and 2
export const SOFT_RATIO_CLAMP: [number, number] = [0.15, 1.0]; // spec 5.1
export const SOFT_RATIO_FALLBACK = 0.3; // spec 5.1, listed and not retrofitted, no plans
export const RETROFIT_STIFFNESS_FACTOR = 3; // spec 3.3 / 5.1
export const NEWMARK_DT = 0.005; // spec 5.2
export const OUTPUT_HZ = 50; // spec 3.3

/** Spec 4.4 rule 3 (+ C3, S1 high-rise bands from Hazus 6.1 Table 5-1). */
export function hazusTypeFor(system: P154Type, stories: number): HazusType {
  const band = stories <= 3 ? "L" : stories <= 7 ? "M" : "H";
  switch (system) {
    case "W1A":
    case "W1":
      return "W1";
    case "W2":
      return "W2";
    case "C1":
      return `C1${band}` as HazusType;
    case "C3":
      return `C3${band}` as HazusType;
    case "S1":
      return `S1${band}` as HazusType;
    case "URM":
      return stories <= 2 ? "URML" : "URMM";
  }
}
