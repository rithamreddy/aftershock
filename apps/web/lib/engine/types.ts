// Data contract (spec v2 sections 3.1-3.3). Signatures here are what the UI codes against.

export type Provenance = "documented" | "derived" | "representative" | "default";
export type SiteClass = "A" | "B" | "C" | "D" | "E";
export type CodeLevel = "pre" | "moderate" | "high";
export type P154Type = "W1" | "W1A" | "W2" | "S1" | "C1" | "C3" | "URM";
export type SeismicityRegion = "low" | "moderate" | "moderately_high" | "high" | "very_high";
export type HazusType =
  | "W1" | "W2" | "C1L" | "C1M" | "C1H" | "S1L" | "S1M" | "S1H"
  | "C3L" | "C3M" | "C3H" | "URML" | "URMM";

export type Field<T> = {
  value: T | null;
  provenance: Provenance;
  source_id: string | null;
  source_record_url: string | null;
  retrieved_at: string | null;
  rule: string | null;
  note: string | null;
};

export type Wall = { x1: number; y1: number; x2: number; y2: number; thickness_m: number; external?: boolean; openings_m?: number };

export type FloorPlan = {
  story: number;
  plan_id: string;
  source: string;
  description?: string;
  walls: Wall[];
  wall_length_x_m: number;
  wall_length_y_m: number;
  wall_density_x: number;
  wall_density_y: number;
  openings_front_ratio: number | null;
};

export type Permit = {
  permit_number: string;
  system?: string;
  type: string | null;
  description: string | null;
  status: string | null;
  filed_date: string | null;
  issued_date?: string | null;
  completed_date: string | null;
  url: string | null;
};

export type LocalFrame = {
  origin_lon: number;
  origin_lat: number;
  rotation_deg: number;
  footprint_m: [number, number][];
  width_m: number;
  depth_m: number;
  footprint_area_m2?: number;
  front_street?: string | null;
};

export type BuildingFields = {
  block_lot: Field<string>;
  year_built: Field<number>;
  stories: Field<number>;
  units: Field<number>;
  use: Field<string>;
  construction_class: Field<string>;
  floor_area_m2: Field<number>;
  height_m: Field<number>;
  footprint: Field<{ type: "Polygon"; coordinates: number[][][] }>;
  soft_story_listed: Field<boolean>;
  soft_story_tier: Field<number>;
  soft_story_status: Field<string>;
  seismic_permits: Field<Permit[]>;
  retrofit_status: Field<"completed" | "in_progress" | "none_found">;
  structural_system: Field<P154Type>;
  hazus_type: Field<HazusType>;
  code_level: Field<CodeLevel>;
  vs30_mps: Field<number>;
  site_class: Field<SiteClass>;
  liquefaction_zone: Field<boolean>;
  landslide_zone: Field<boolean>;
  nearest_fault: Field<{ name: string; section?: string | null; distance_km: number; slip_rate_mm_yr?: number | null }>;
  floor_plans: Field<FloorPlan[]>;
  // additions beyond spec 3.1 (see docs/data-sources.md)
  local_frame?: Field<LocalFrame>;
  mcer_bse2n?: Field<{ ss_g: number; s1_g: number }>;
  seismicity_region?: Field<SeismicityRegion>;
};

export type Building = {
  schema_version: 1;
  id: string;
  address: string;
  demo_role: "hero_unretrofitted" | "hero_retrofitted" | "hero_modern" | "extra";
  fields: BuildingFields;
  sources: Record<string, { title: string; url: string; dataset_id: string; retrieved_at: string; license?: string }>;
};

export type GroundMotion = {
  id: string;
  event: string;
  station: string;
  component: string;
  source_title: string;
  source_url: string;
  retrieved_at: string;
  dt_s: number;
  units: "g";
  pga_g: number;
  accel: number[];
};

export type Overrides = Partial<{
  stories: number;
  storyHeightM: number;
  floorWeightKPa: number;
  dampingRatio: number;
  softStoryStiffnessRatio: number;
  structuralSystem: string;
  codeLevel: CodeLevel;
}>;

export type Scenario = {
  groundMotionId: string; // file id from data/ground_motions
  targetPgaG: number; // 0.1-1.2, record scaled linearly to this PGA (site class B), then by F_PGA
  siteClassOverride?: SiteClass;
  overrides?: Overrides;
  retrofit: boolean; // what-if: ground story stiffness x3 (capped at 1.0 k); strength not modelled (linear)
};

export type ParamProvenance = Provenance | "override";

export type StructuralModel = {
  stories: number;
  storyHeightsM: number[];
  massesKg: number[];
  stiffnessNPerM: number[];
  dampingRatio: number;
  periodS: number;
  params: Record<string, { value: number | string; provenance: ParamProvenance; rule?: string }>;
};

export type DamageProb = { slight: number; moderate: number; extensive: number; complete: number };

export type SimResult = {
  dtS: number;
  t: number[]; // output sampled at 50 Hz for the UI
  groundAccelG: number[];
  floorDispM: number[][]; // [story][sample], relative to ground
  peakDriftRatio: number[]; // per story, |du|/h
  governingStory: number; // 0 = ground story
  damageProb: DamageProb[]; // per story, P(DS >= ds)
};

export type RiskFlag = { id: string; severity: "info" | "warning"; message: string; source: string };

export type SensitivityItem = {
  input: string;
  low: number;
  high: number;
  scoreLow: number;
  scoreHigh: number;
  lowLabel?: string;
  highLabel?: string;
  basis?: string;
};

export type RiskResult = {
  score: number; // 0-100 integer
  tier: "Low" | "Moderate" | "High" | "Very High";
  components: {
    p154: { basic: number; modifiers: { name: string; value: number }[]; final: number; rS: number };
    sim: { pExtensivePlus: number };
  };
  dataConfidence: { level: "High" | "Medium" | "Low"; documentedShare: number };
  sensitivity: SensitivityItem[]; // top 3
  nextStep: string;
  // additions beyond spec 3.3
  flags: RiskFlag[];
};
