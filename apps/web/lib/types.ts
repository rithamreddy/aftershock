// Mirrors the shared data contract in .plans/spec.md ("Shared data contract").
export type FactStatus = "documented" | "estimated" | "assumed" | "unknown";

export type Fact = {
  key: string;
  value: string;
  status: FactStatus;
  source_title: string;
  source_url: string;
  source_published_at: string | null;
  source_checked_at: string | null;
  notes: string;
};

export type Fixture = {
  building: { id: string; address: string; parcel_id: string | null; facts: Fact[] };
  scenario: {
    label: string;
    input_type: string;
    input_record_source: string;
    input_units: string;
    assumptions: string[];
    validation_note: string;
  };
};

export const FACT_LABELS: Record<string, string> = {
  address: "Address / parcel",
  soft_story_program_status: "Soft-story program status",
  permit_records: "Permit records",
  stories: "Stories / visible configuration",
  materials: "Materials",
  reinforcement_connections: "Reinforcement / connections",
  soil_context: "Soil context (regional)",
};

export const STATUS_LABELS: Record<FactStatus, string> = {
  documented: "Documented",
  estimated: "Estimated",
  assumed: "Assumed",
  unknown: "Unknown",
};

// Neutral follow-up prompts for the checklist. Questions only, never repair advice.
export const FOLLOW_UPS: Record<string, string> = {
  address: "Confirm the exact address and parcel number with the city's property records.",
  soft_story_program_status: "Ask the Department of Building Inspection for the building's current soft-story program status and date.",
  permit_records: "Ask whether permits related to seismic work exist for this property. A missing search result does not show that no work occurred.",
  stories: "Ask for documentation of the number of stories and ground-floor configuration.",
  materials: "Ask whether structural drawings that describe the building's materials are available.",
  reinforcement_connections: "Ask whether structural drawings or a retrofit evaluation are available.",
  soil_context: "Ask a qualified professional whether a site-specific geotechnical report exists.",
};
