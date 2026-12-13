// FEMA P-154 (2015, 3rd ed.) Level 1 screening score (spec 5.4), with only the modifiers our
// records can decide. See docs/scoring.md for each rule and the two places this departs from
// the spec text in favour of the handbook.

import { isRetrofitted } from "./model";
import { P154, P154_BENCHMARK_YEAR, P154_PRE_CODE_YEAR } from "./tables";
import type { Building, P154Type, Scenario, SeismicityRegion, SiteClass, StructuralModel } from "./types";

export type P154Result = {
  type: P154Type;
  region: SeismicityRegion;
  regionNote: string | null;
  source: string;
  basic: number;
  modifiers: { name: string; value: number }[];
  final: number;
  sMin: number;
};

const round1 = (x: number) => Math.round(x * 10) / 10;

export function p154(b: Building, m: StructuralModel, s: Scenario): P154Result {
  const type = m.params.structuralSystem.value as P154Type;
  const regionField = b.fields.seismicity_region?.value ?? null;
  let region: SeismicityRegion = "high";
  let regionNote: string | null = null;
  if (regionField === "very_high" || regionField === "high") region = regionField;
  else regionNote = `seismicity region ${regionField ?? "unknown"}; the High Seismicity form (spec 5.4) is used`;
  const table = P154[region]!;
  const row = table.rows[type];

  const modifiers: { name: string; value: number }[] = [];
  const year = b.fields.year_built.value;
  const stories = m.stories;
  const site = m.params.siteClass.value as SiteClass;

  // Vertical irregularity, severe: listed soft story. A completed retrofit that addresses the
  // deficiency cancels it, and neither modifier is applied (P-154 section 4.3.7, pp. 4-17/18).
  if (b.fields.soft_story_listed.value === true) {
    const retro = isRetrofitted(b, s);
    if (retro.applied) {
      modifiers.push({
        name: retro.by === "record"
          ? "Soft story retrofitted (permit/program record): severe vertical irregularity not applied"
          : "What-if retrofit: severe vertical irregularity not applied",
        value: 0,
      });
    } else {
      modifiers.push({ name: "Severe vertical irregularity (listed soft story)", value: row.vl1_severe });
    }
  }
  if (year !== null && year < P154_PRE_CODE_YEAR) {
    modifiers.push({ name: `Pre-code (built ${year}, before ${P154_PRE_CODE_YEAR})`, value: row.pre_code });
  }
  // Post-benchmark follows the design/construction year (P-154 section 3.15.4, p. 3-55).
  const bench = P154_BENCHMARK_YEAR[type];
  if (year !== null && bench !== null && row.post_benchmark !== null && year >= bench) {
    modifiers.push({ name: `Post-benchmark (built ${year}, benchmark ${bench})`, value: row.post_benchmark });
  }
  if (site === "A" || site === "B") modifiers.push({ name: `Soil type ${site}`, value: row.soil_ab });
  if (site === "E") {
    modifiers.push(stories <= 3
      ? { name: "Soil type E (1-3 stories)", value: row.soil_e_1to3 }
      : { name: "Soil type E (more than 3 stories)", value: row.soil_e_gt3 });
  }

  const sum = row.basic + modifiers.reduce((acc, x) => acc + x.value, 0);
  const final = round1(Math.max(sum, row.s_min));
  return { type, region, regionNote, source: table.source, basic: row.basic, modifiers, final, sMin: row.s_min };
}
