import { DataGapError, finite } from "./types.js";
// FEMA P1050-1 (2015), printed p15 / PDF p53, Table 11.4-1.
// This table is defined for Ss, NOT PGA. Using target PGA is the project's §5.2 approximation.
// E above .75 requires site-specific analysis; no invented extrapolation.
export const SITE_SOURCE =
  "https://www.fema.gov/sites/default/files/2020-07/fema_nehrp-seismic-provisions-new-buildings_p-1050-1_2015.pdf#page=53";
const rows: Record<string, number[]> = {
  A: [0.8, 0.8, 0.8, 0.8, 0.8, 0.8],
  B: [0.9, 0.9, 0.9, 0.9, 0.9, 0.9],
  C: [1.3, 1.3, 1.2, 1.2, 1.2, 1.2],
  D: [1.6, 1.4, 1.2, 1.1, 1, 1],
  E: [2.4, 1.7, 1.3],
};
export function siteFactor(site: string, pga: number): number {
  finite(pga, "target PGA", 0.1, 1.2);
  const row = rows[site];
  if (!row || (site === "E" && pga > 0.75))
    throw new DataGapError(
      "Site-specific analysis required for this site/scenario",
    );
  if (pga <= 0.25) return row[0];
  const pos = (pga - 0.25) / 0.25,
    lo = Math.floor(pos),
    hi = Math.min(lo + 1, row.length - 1);
  return row[lo] + (row[hi] - row[lo]) * (pos - lo);
}
