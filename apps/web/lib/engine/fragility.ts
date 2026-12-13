// Story damage from peak interstory drift (spec 5.3).

import { CODE_LEVEL_TO_HAZUS, FRAGILITY_BETA, HAZUS_DRIFT, HAZUS_FALLBACK_ORDER, type HazusLevel } from "./tables";
import type { CodeLevel, DamageProb, HazusType } from "./types";

export type Thresholds = {
  drift: [number, number, number, number]; // slight, moderate, extensive, complete
  level: HazusLevel;
  citation: string;
  fallback: string | null;
};

/** Hazus drift thresholds for a type and code level. C3 and URM rows are shaded (not given) at
 *  High and Moderate Code, so those fall back to the next lower level that has a row. */
export function thresholds(type: HazusType, code: CodeLevel): Thresholds {
  const wanted = CODE_LEVEL_TO_HAZUS[code];
  const start = HAZUS_FALLBACK_ORDER.indexOf(wanted);
  for (let i = start; i < HAZUS_FALLBACK_ORDER.length; i++) {
    const level = HAZUS_FALLBACK_ORDER[i];
    const row = HAZUS_DRIFT[level].rows[type];
    if (row) {
      return {
        drift: row.drift,
        level,
        citation: `${HAZUS_DRIFT[level].table}, p. ${row.page}`,
        fallback: level === wanted ? null : `${type} has no ${wanted}-code row (shaded in Hazus); ${level}-code row used`,
      };
    }
  }
  throw new Error(`no Hazus drift thresholds for ${type}`);
}

/** erfc with fractional error below 1.2e-7 everywhere (Numerical Recipes erfcc, Chebyshev fit). */
function erfc(x: number): number {
  const z = Math.abs(x);
  const t = 1 / (1 + 0.5 * z);
  const r =
    t *
    Math.exp(
      -z * z - 1.26551223 +
        t * (1.00002368 + t * (0.37409196 + t * (0.09678418 + t * (-0.18628806 +
        t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277)))))))),
    );
  return x >= 0 ? r : 2 - r;
}

export function normalCdf(x: number): number {
  return 0.5 * erfc(-x / Math.SQRT2);
}

/** P(DS >= ds) = Phi(ln(theta / theta_ds) / beta). */
export function damageProbs(theta: number, th: Thresholds, beta = FRAGILITY_BETA): DamageProb {
  const p = (median: number) => (theta > 0 ? normalCdf(Math.log(theta / median) / beta) : 0);
  return { slight: p(th.drift[0]), moderate: p(th.drift[1]), extensive: p(th.drift[2]), complete: p(th.drift[3]) };
}
