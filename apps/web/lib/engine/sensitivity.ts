// Sensitivity (spec 5.5): every input we could not document is re-run at a plausible low and
// high value; the three with the largest score swing are reported. Ranges and their basis are
// listed in docs/scoring.md. This module takes a runner callback so it has no import cycle
// with score.ts.

import { SOFT_RATIO_CLAMP } from "./tables";
import type { Building, Scenario, SensitivityItem, StructuralModel } from "./types";

export type Runner = (b: Building, s: Scenario) => number;

type Candidate = {
  input: string;
  low: number;
  high: number;
  lowLabel: string;
  highLabel: string;
  basis: string;
  apply: (b: Building, s: Scenario, which: "low" | "high") => [Building, Scenario];
};

const withOverride = (s: Scenario, key: string, value: number): Scenario => ({
  ...s,
  overrides: { ...(s.overrides ?? {}), [key]: value },
});

function withField(b: Building, key: "year_built", value: number): Building {
  return { ...b, fields: { ...b.fields, [key]: { ...b.fields[key], value } } };
}

export function candidates(b: Building, m: StructuralModel, s: Scenario): Candidate[] {
  const f = b.fields;
  const o = s.overrides ?? {};
  const out: Candidate[] = [];

  if (f.retrofit_status.value === "none_found" && !s.retrofit) {
    out.push({
      input: "retrofit_status", low: 0, high: 1, lowLabel: "none found (as recorded)", highLabel: "completed",
      basis: "No completed seismic permit was found; a retrofit missing from the records would change the result",
      apply: (bb, ss, which) => [bb, { ...ss, retrofit: which === "high" }],
    });
  }
  const softProv = m.params.softStoryStiffnessRatio?.provenance;
  if (o.softStoryStiffnessRatio === undefined && (softProv === "representative" || softProv === "default") &&
      (f.soft_story_listed.value === true || Number(m.params.softStoryStiffnessRatio.value) < 1)) {
    out.push({
      input: "softStoryStiffnessRatio", low: SOFT_RATIO_CLAMP[0], high: SOFT_RATIO_CLAMP[1],
      lowLabel: `${SOFT_RATIO_CLAMP[0]} (spec clamp floor)`, highLabel: "1.0 (no soft story)",
      basis: "The ground-story ratio comes from a representative floor plan, so its whole allowed range is tested",
      apply: (bb, ss, which) => [bb, withOverride(ss, "softStoryStiffnessRatio", which === "low" ? SOFT_RATIO_CLAMP[0] : SOFT_RATIO_CLAMP[1])],
    });
  }
  if (o.dampingRatio === undefined) {
    out.push({
      input: "dampingRatio", low: 0.02, high: 0.1, lowLabel: "2%", highLabel: "10%",
      basis: "Assumption: a bracket around the 5% default, not from a cited table",
      apply: (bb, ss, which) => [bb, withOverride(ss, "dampingRatio", which === "low" ? 0.02 : 0.1)],
    });
  }
  if (o.floorWeightKPa === undefined) {
    const w = Number(m.params.floorWeightKPa.value);
    out.push({
      input: "floorWeightKPa", low: w * 0.5, high: w * 1.5, lowLabel: `${(w * 0.5).toFixed(2)} kPa`, highLabel: `${(w * 1.5).toFixed(2)} kPa`,
      basis: "Default value; it cancels out of the drift because stiffness is calibrated to the code period",
      apply: (bb, ss, which) => [bb, withOverride(ss, "floorWeightKPa", which === "low" ? w * 0.5 : w * 1.5)],
    });
  }
  if (f.year_built.provenance === "default" || f.year_built.value === null) {
    out.push({
      input: "year_built", low: 1900, high: 2000, lowLabel: "1900", highLabel: "2000",
      basis: "Year unknown: pre-code and post-benchmark ends of the plausible range",
      apply: (bb, ss, which) => [withField(bb, "year_built", which === "low" ? 1900 : 2000), ss],
    });
  }
  if ((f.stories.provenance === "default" || f.stories.value === null) && o.stories === undefined) {
    const n = m.stories;
    out.push({
      input: "stories", low: Math.max(1, n - 1), high: n + 1, lowLabel: String(Math.max(1, n - 1)), highLabel: String(n + 1),
      basis: "Story count unknown: one fewer and one more",
      apply: (bb, ss, which) => [bb, withOverride(ss, "stories", which === "low" ? Math.max(1, n - 1) : n + 1)],
    });
  }
  if ((f.height_m.provenance === "default" || f.height_m.value === null) && o.storyHeightM === undefined) {
    out.push({
      input: "storyHeightM", low: 2.7, high: 3.6, lowLabel: "2.7 m", highLabel: "3.6 m",
      basis: "Height unknown: assumption bracketing the 3.0 m default",
      apply: (bb, ss, which) => [bb, withOverride(ss, "storyHeightM", which === "low" ? 2.7 : 3.6)],
    });
  }
  if ((f.site_class.provenance === "default" || f.site_class.value === null) && !s.siteClassOverride) {
    out.push({
      input: "site_class", low: 560, high: 150, lowLabel: "C (Vs30 ~560 m/s)", highLabel: "E (Vs30 ~150 m/s)",
      basis: "Site class unknown: stiffer and softer soil than the default D",
      apply: (bb, ss, which) => [bb, { ...ss, siteClassOverride: which === "low" ? "C" : "E" }],
    });
  }
  return out;
}

export function sensitivity(b: Building, m: StructuralModel, s: Scenario, run: Runner, top = 3): SensitivityItem[] {
  const items: SensitivityItem[] = candidates(b, m, s).map((c) => {
    const [bl, sl] = c.apply(b, s, "low");
    const [bh, sh] = c.apply(b, s, "high");
    return {
      input: c.input, low: c.low, high: c.high, scoreLow: run(bl, sl), scoreHigh: run(bh, sh),
      lowLabel: c.lowLabel, highLabel: c.highLabel, basis: c.basis,
    };
  });
  items.sort((x, y) => Math.abs(y.scoreHigh - y.scoreLow) - Math.abs(x.scoreHigh - x.scoreLow) || x.input.localeCompare(y.input));
  return items.slice(0, top);
}
