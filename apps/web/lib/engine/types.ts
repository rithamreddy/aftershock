export type Provenance =
  | "documented"
  | "derived"
  | "representative"
  | "default";
export type Field<T = unknown> = {
  value: T | null;
  provenance: Provenance;
  source_id: string;
  source_record_url: string | null;
  retrieved_at: string;
  rule: string | null;
  note: string | null;
};
export type Building = {
  schema_version: 1;
  id: string;
  address: string;
  demo_role: string;
  fields: Record<string, Field>;
  sources: Record<string, unknown>;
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
export type Scenario = {
  groundMotionId: string;
  targetPgaG: number;
  siteClassOverride?: "A" | "B" | "C" | "D" | "E";
  overrides?: Partial<{
    stories: number;
    storyHeightM: number;
    floorWeightKPa: number;
    dampingRatio: number;
    softStoryStiffnessRatio: number;
    structuralSystem: string;
    codeLevel: "pre" | "moderate" | "high";
  }>;
  retrofit: boolean;
};
export type StructuralModel = {
  stories: number;
  storyHeightsM: number[];
  massesKg: number[];
  stiffnessNPerM: number[];
  dampingRatio: number;
  periodS: number;
  params: Record<
    string,
    {
      value: number | string;
      provenance: "documented" | "derived" | "default" | "override";
      rule?: string;
    }
  >;
};
export type DamageProb = {
  slight: number;
  moderate: number;
  extensive: number;
  complete: number;
};
export type SimResult = {
  dtS: number;
  t: number[];
  groundAccelG: number[];
  floorDispM: number[][];
  peakDriftRatio: number[];
  governingStory: number;
  damageProb: DamageProb[];
};
export type RiskResult = {
  score: number;
  tier: "Low" | "Moderate" | "High" | "Very High";
  components: {
    p154: {
      basic: number;
      modifiers: { name: string; value: number }[];
      final: number;
      rS: number;
    };
    sim: { pExtensivePlus: number };
  };
  dataConfidence: { level: "High" | "Medium" | "Low"; documentedShare: number };
  sensitivity: {
    input: string;
    low: number;
    high: number;
    scoreLow: number;
    scoreHigh: number;
  }[];
  nextStep: string;
};
export class DataGapError extends Error {}
export function finite(
  value: unknown,
  name: string,
  min: number,
  max = Infinity,
): number {
  if (
    typeof value !== "number" ||
    !Number.isFinite(value) ||
    value < min ||
    value > max
  )
    throw new DataGapError(`Invalid or missing ${name}`);
  return value;
}
