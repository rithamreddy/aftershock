import { DRIFT } from "./tables.js";
import { DamageProb, DataGapError } from "./types.js";
export function cdf(x: number): number {
  if (x === 0) return 0.5;
  const z = Math.abs(x) / Math.SQRT2,
    t = 1 / (1 + 0.3275911 * z);
  const erf =
    1 -
    ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) *
      t +
      0.254829592) *
      t *
      Math.exp(-z * z);
  return 0.5 * (1 + Math.sign(x) * erf);
}
export function fragility(
  drift: number,
  type: string,
  level: string,
): DamageProb {
  const row = DRIFT[type]?.[level];
  if (!row)
    throw new DataGapError(`Unverified fragility table: ${type}/${level}`);
  if (!Number.isFinite(drift) || drift < 0)
    throw new DataGapError("Invalid drift");
  const values = row.map((m) =>
    drift === 0 ? 0 : cdf(Math.log(drift / m) / 0.6),
  );
  return {
    slight: values[0],
    moderate: values[1],
    extensive: values[2],
    complete: values[3],
  };
}
