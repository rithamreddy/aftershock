// Lumped-mass shear-building model (spec 5.1).

import {
  DEFAULT_DAMPING, DEFAULT_STORY_HEIGHT_M, G, RETROFIT_STIFFNESS_FACTOR, ROOF_MASS_FACTOR, SOFT_RATIO_CLAMP,
  SOFT_RATIO_FALLBACK, floorWeightFor, hazusTypeFor, periodParamsFor,
} from "./tables";
import type {
  Building, CodeLevel, HazusType, P154Type, ParamProvenance, Provenance, Scenario, SiteClass, StructuralModel,
} from "./types";

const P154_TYPES: P154Type[] = ["W1", "W1A", "W2", "S1", "C1", "C3", "URM"];
const SITE_CLASSES: SiteClass[] = ["A", "B", "C", "D", "E"];
const FT_PER_M = 1 / 0.3048;

export const clamp = (x: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, x));

function median(xs: number[]): number {
  const s = [...xs].sort((a, b) => a - b);
  const mid = s.length >> 1;
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

/** k-th smallest eigenvalue (0-based) of K phi = lambda M phi for a shear building, by Sturm-sequence
 *  bisection on the symmetric tridiagonal M^-1/2 K M^-1/2. Exact to ~1e-13 relative. */
export function shearBuildingEigenvalue(massesKg: number[], stiffness: number[], k: number): number {
  const n = massesKg.length;
  const d = new Float64Array(n);
  const e2 = new Float64Array(Math.max(0, n - 1));
  for (let i = 0; i < n; i++) {
    const above = i + 1 < n ? stiffness[i + 1] : 0;
    d[i] = (stiffness[i] + above) / massesKg[i];
    if (i + 1 < n) {
      const off = -stiffness[i + 1] / Math.sqrt(massesKg[i] * massesKg[i + 1]);
      e2[i] = off * off;
    }
  }
  // Gershgorin bounds
  let lo = Infinity;
  let hi = -Infinity;
  for (let i = 0; i < n; i++) {
    const r = (i > 0 ? Math.sqrt(e2[i - 1]) : 0) + (i + 1 < n ? Math.sqrt(e2[i]) : 0);
    lo = Math.min(lo, d[i] - r);
    hi = Math.max(hi, d[i] + r);
  }
  lo = Math.max(0, lo);
  const countBelow = (x: number) => {
    let count = 0;
    let q = d[0] - x;
    if (q < 0) count++;
    for (let i = 1; i < n; i++) {
      const prev = Math.abs(q) < 1e-300 ? 1e-300 : q;
      q = d[i] - x - e2[i - 1] / prev;
      if (q < 0) count++;
    }
    return count;
  };
  for (let iter = 0; iter < 200 && hi - lo > 1e-14 * Math.max(1, hi); iter++) {
    const mid = 0.5 * (lo + hi);
    if (countBelow(mid) > k) hi = mid;
    else lo = mid;
  }
  return 0.5 * (lo + hi);
}

export function periodsOf(massesKg: number[], stiffness: number[]): { omega1: number; omega2: number | null } {
  const omega1 = Math.sqrt(shearBuildingEigenvalue(massesKg, stiffness, 0));
  const omega2 = massesKg.length > 1 ? Math.sqrt(shearBuildingEigenvalue(massesKg, stiffness, 1)) : null;
  return { omega1, omega2 };
}

/** Rayleigh coefficients giving damping ratio zeta in modes 1 and 2 (mode 1 only for one story). */
export function rayleigh(zeta: number, omega1: number, omega2: number | null): { a0: number; a1: number } {
  if (omega2 === null) return { a0: zeta * omega1, a1: zeta / omega1 };
  return { a0: (2 * zeta * omega1 * omega2) / (omega1 + omega2), a1: (2 * zeta) / (omega1 + omega2) };
}

function prov(p: Provenance | undefined): ParamProvenance {
  return p ?? "default";
}

function raise(level: CodeLevel): CodeLevel {
  return level === "pre" ? "moderate" : "high";
}

export function isRetrofitted(b: Building, s: Scenario): { applied: boolean; by: "record" | "scenario" | null } {
  if (b.fields.retrofit_status.value === "completed") return { applied: true, by: "record" };
  if (s.retrofit) return { applied: true, by: "scenario" };
  return { applied: false, by: null };
}

/** Per-story stiffness ratio from the floor plans' weaker-direction wall density (spec 5.1). */
function stiffnessRatios(b: Building, n: number): { ratios: number[]; provenance: ParamProvenance; rule: string } {
  const plans = b.fields.floor_plans.value;
  if (plans && plans.length > 0) {
    const rho = [...plans].sort((a, c) => a.story - c.story).map((p) => Math.min(p.wall_density_x, p.wall_density_y));
    const upper = rho.length > 1 ? median(rho.slice(1)) : rho[0];
    const ratios = Array.from({ length: n }, (_, i) => {
      const r = i === 0 ? rho[0] : rho[Math.min(i, rho.length - 1)];
      return upper > 0 ? clamp(r / upper, SOFT_RATIO_CLAMP[0], SOFT_RATIO_CLAMP[1]) : 1;
    });
    return {
      ratios,
      provenance: "representative",
      rule: "k_i = k x clamp(rho_i / rho_upper, 0.15, 1.0), rho = weaker-direction wall density of the representative floor plans",
    };
  }
  const listed = b.fields.soft_story_listed.value === true;
  const retrofitted = b.fields.retrofit_status.value === "completed";
  const ground = listed && !retrofitted ? SOFT_RATIO_FALLBACK : 1.0;
  return {
    ratios: Array.from({ length: n }, (_, i) => (i === 0 ? ground : 1)),
    provenance: "default",
    rule: "No floor plans: spec 5.1 fallback, 0.3 for a listed, unretrofitted soft-story building, else 1.0",
  };
}

export function buildModel(b: Building, s: Scenario): StructuralModel {
  const f = b.fields;
  const o = s.overrides ?? {};
  const params: StructuralModel["params"] = {};

  // stories
  const docStories = f.stories.value;
  const n = Math.max(1, Math.round(o.stories ?? docStories ?? 1));
  params.stories = o.stories !== undefined
    ? { value: n, provenance: "override" }
    : docStories !== null
      ? { value: n, provenance: prov(f.stories.provenance) }
      : { value: n, provenance: "default", rule: "stories unknown; 1 assumed" };

  // story height
  let storyH: number;
  if (o.storyHeightM !== undefined) {
    storyH = o.storyHeightM;
    params.storyHeightM = { value: storyH, provenance: "override" };
  } else if (f.height_m.value !== null && docStories) {
    storyH = f.height_m.value / docStories;
    params.storyHeightM = {
      value: storyH,
      provenance: f.height_m.provenance === "default" ? "default" : "derived",
      rule: "height_m / stories",
    };
  } else {
    storyH = DEFAULT_STORY_HEIGHT_M;
    params.storyHeightM = { value: storyH, provenance: "default", rule: "spec 5.1 default 3.0 m" };
  }
  const heights = Array.from({ length: n }, () => storyH);
  const hn = storyH * n;

  // structural system (spec 4.4 rule 2 default: W1A)
  let system: P154Type;
  if (o.structuralSystem !== undefined) {
    if (!P154_TYPES.includes(o.structuralSystem as P154Type)) throw new RangeError(`unknown structural system ${o.structuralSystem}`);
    system = o.structuralSystem as P154Type;
    params.structuralSystem = { value: system, provenance: "override" };
  } else if (f.structural_system.value) {
    system = f.structural_system.value;
    params.structuralSystem = { value: system, provenance: prov(f.structural_system.provenance) };
  } else {
    system = "W1A";
    params.structuralSystem = { value: system, provenance: "default", rule: "assumed W1A, the most common soft-story type (spec 4.4 rule 2)" };
  }

  // Hazus type: the building's, unless the system or story count is overridden
  let hz: HazusType;
  if (o.structuralSystem !== undefined || (o.stories !== undefined && o.stories !== docStories) || !f.hazus_type.value) {
    hz = hazusTypeFor(system, n);
    params.hazusType = { value: hz, provenance: o.structuralSystem !== undefined || o.stories !== undefined ? "override" : "derived", rule: "spec 4.4 rule 3" };
  } else {
    hz = f.hazus_type.value;
    params.hazusType = { value: hz, provenance: prov(f.hazus_type.provenance) };
  }

  // code level (spec 4.4 rule 4); a what-if retrofit raises it one level like a documented one
  const retro = isRetrofitted(b, s);
  let level: CodeLevel;
  if (o.codeLevel !== undefined) {
    level = o.codeLevel;
    params.codeLevel = { value: level, provenance: "override" };
  } else if (f.code_level.value) {
    level = f.code_level.value;
    params.codeLevel = { value: level, provenance: prov(f.code_level.provenance) };
    if (retro.by === "scenario") {
      level = raise(level);
      params.codeLevel = { value: level, provenance: "override", rule: "what-if retrofit raises the code level one step (spec 4.4 rule 4)" };
    }
  } else {
    level = retro.applied ? "moderate" : "pre";
    params.codeLevel = { value: level, provenance: "default", rule: "unknown year: pre-code assumed (conservative)" };
  }

  // site class (P-154 Table 2-5: assume D when unknown)
  let site: SiteClass;
  if (s.siteClassOverride) {
    if (!SITE_CLASSES.includes(s.siteClassOverride)) throw new RangeError(`unknown site class ${s.siteClassOverride}`);
    site = s.siteClassOverride;
    params.siteClass = { value: site, provenance: "override" };
  } else if (f.site_class.value) {
    site = f.site_class.value;
    params.siteClass = { value: site, provenance: prov(f.site_class.provenance) };
  } else {
    site = "D";
    params.siteClass = { value: site, provenance: "default", rule: "FEMA P-154 Table 2-5 (p. 2-30): use Soil Type D when unknown" };
  }

  // masses (spec 5.1); floor weight cancels out of the drift (see tables.ts)
  const fw = floorWeightFor(system);
  const weight = o.floorWeightKPa ?? fw.kpa;
  params.floorWeightKPa = o.floorWeightKPa !== undefined
    ? { value: weight, provenance: "override" }
    : { value: weight, provenance: "default", rule: fw.rule };
  let areaPerStory: number;
  if (f.floor_area_m2.value !== null && docStories) {
    areaPerStory = f.floor_area_m2.value / docStories;
    params.floorAreaPerStoryM2 = { value: areaPerStory, provenance: "derived", rule: "floor_area_m2 / stories" };
  } else if (f.local_frame?.value?.footprint_area_m2) {
    areaPerStory = f.local_frame.value.footprint_area_m2;
    params.floorAreaPerStoryM2 = { value: areaPerStory, provenance: "derived", rule: "footprint area (assessor area unknown)" };
  } else {
    areaPerStory = 100;
    params.floorAreaPerStoryM2 = { value: areaPerStory, provenance: "default", rule: "unknown; 100 m2 assumed (no effect on drift)" };
  }
  const floorMass = (weight * 1000 * areaPerStory) / G;
  const masses = Array.from({ length: n }, (_, i) => (i === n - 1 ? ROOF_MASS_FACTOR * floorMass : floorMass));

  // target period, ASCE 7 approximate period with h_n in feet
  const pp = periodParamsFor(system);
  const targetT = pp.ct * Math.pow(hn * FT_PER_M, pp.x);
  params.targetPeriodS = { value: targetT, provenance: "derived", rule: `T = ${pp.ct} x h_n(ft)^${pp.x} (${pp.source})` };

  // story profile from the plans (or an override)
  const sr = stiffnessRatios(b, n);
  const ratios = sr.ratios.slice();
  if (o.softStoryStiffnessRatio !== undefined) {
    ratios[0] = clamp(o.softStoryStiffnessRatio, SOFT_RATIO_CLAMP[0], SOFT_RATIO_CLAMP[1]);
    params.softStoryStiffnessRatio = { value: ratios[0], provenance: "override" };
  } else {
    params.softStoryStiffnessRatio = { value: ratios[0], provenance: sr.provenance, rule: sr.rule };
  }

  // Spec 5.1, in its order: a uniform story stiffness k gives the code period T; then each story
  // is scaled by its plan ratio. A soft ground story therefore lengthens the period beyond T,
  // which is the point of deriving it from the plans. Exact rather than bisection: for a fixed
  // profile T scales with 1/sqrt(k).
  const unit = Array.from({ length: n }, () => 1);
  const tUnit = (2 * Math.PI) / Math.sqrt(shearBuildingEigenvalue(masses, unit, 0));
  const k = (tUnit / targetT) ** 2;
  params.upperStoryStiffnessNPerM = {
    value: k, provenance: "derived",
    rule: "uniform-stiffness model has period T; k_i = k x ratio_i",
  };

  if (retro.applied) ratios[0] = Math.min(ratios[0] * RETROFIT_STIFFNESS_FACTOR, 1.0);
  params.retrofitApplied = {
    value: retro.applied ? "yes" : "no",
    provenance: retro.by === "scenario" ? "override" : prov(f.retrofit_status.provenance),
    rule: retro.applied
      ? `ground-story stiffness x${RETROFIT_STIFFNESS_FACTOR}, capped at 1.0 k (${retro.by === "record" ? "documented completed retrofit" : "what-if scenario"})`
      : "no completed retrofit on record and none requested",
  };
  params.groundStiffnessRatio = { value: ratios[0], provenance: "derived", rule: "after retrofit, as used in the model" };
  const stiffness = ratios.map((r) => k * r);

  // damping
  const zeta = o.dampingRatio ?? DEFAULT_DAMPING;
  params.dampingRatio = o.dampingRatio !== undefined
    ? { value: zeta, provenance: "override" }
    : { value: zeta, provenance: "default", rule: "spec 5.1: Rayleigh, 5% in modes 1 and 2" };

  const { omega1, omega2 } = periodsOf(masses, stiffness);
  const ray = rayleigh(zeta, omega1, omega2);
  params.rayleighA0 = { value: ray.a0, provenance: "derived", rule: "C = a0 M + a1 K" };
  params.rayleighA1 = { value: ray.a1, provenance: "derived", rule: "C = a0 M + a1 K" };

  return {
    stories: n,
    storyHeightsM: heights,
    massesKg: masses,
    stiffnessNPerM: stiffness,
    dampingRatio: zeta,
    periodS: (2 * Math.PI) / omega1,
    params,
  };
}
