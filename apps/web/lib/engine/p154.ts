import {
  Building,
  Scenario,
  StructuralModel,
  DataGapError,
  RiskResult,
  finite,
} from "./types.js";
import { P154 } from "./tables.js";
// FEMA P154 Table 2-3, p2-20, UBC column. S1 requires emergency provisions; conservative 1995 proxy.
const benchmark: Record<string, number> = {
  W1: 1976,
  W1A: 1997,
  W2: 1976,
  S1: 1995,
  C1: 1994,
};
export function p154(
  b: Building,
  m: StructuralModel,
  s: Scenario,
): RiskResult["components"]["p154"] {
  const system = String(m.params.structuralSystem.value),
    row = P154[system];
  if (!row) throw new DataGapError("Unsupported P154 system");
  const f = b.fields,
    year = finite(f.year_built?.value, "year built", 1600, 2200),
    site = String(m.params.siteClass.value);
  if (
    typeof f.soft_story_listed?.value !== "boolean" ||
    !["completed", "in_progress", "none_found"].includes(
      String(f.retrofit_status?.value),
    )
  )
    throw new DataGapError("Retrofit evidence unresolved");
  const completed = f.retrofit_status.value === "completed",
    modifiers: { name: string; value: number }[] = [];
  if (f.soft_story_listed.value && !completed && !s.retrofit)
    modifiers.push({
      name: "Severe vertical irregularity (program proxy)",
      value: row[1],
    });
  if (year < 1941)
    modifiers.push({ name: "Pre-code (project year rule)", value: row[2] });
  if (completed || year >= (benchmark[system] ?? Infinity)) {
    if (!Number.isFinite(row[3]))
      throw new DataGapError("No post-benchmark modifier for this type");
    modifiers.push({
      name: "Post-benchmark (project retrofit/year proxy)",
      value: row[3],
    });
  }
  if (["A", "B"].includes(site))
    modifiers.push({ name: "Soil A/B", value: row[4] });
  if (site === "E")
    modifiers.push({ name: "Soil E", value: row[m.stories <= 3 ? 5 : 6] });
  const final = Math.max(
    row[0] + modifiers.reduce((sum, x) => sum + x.value, 0),
    row[7],
  );
  return {
    basic: row[0],
    modifiers,
    final,
    rS: Math.max(0, Math.min(1, 1 - final / 3)),
  };
}
