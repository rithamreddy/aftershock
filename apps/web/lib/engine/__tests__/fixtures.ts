import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Building, GroundMotion, StructuralModel } from "../types";

const DATA = fileURLToPath(new URL("../../../data", import.meta.url));

export function buildings(): Building[] {
  const dir = join(DATA, "buildings");
  return readdirSync(dir)
    .filter((f) => f.startsWith("sf-") && f.endsWith(".json"))
    .sort()
    .map((f) => JSON.parse(readFileSync(join(dir, f), "utf8")));
}

export function hero(role: Building["demo_role"]): Building {
  const b = buildings().find((x) => x.demo_role === role);
  if (!b) throw new Error(`no ${role} building`);
  return b;
}

export function groundMotions(): GroundMotion[] {
  const dir = join(DATA, "ground_motions");
  return readdirSync(dir).filter((f) => f.endsWith(".json")).sort().map((f) => JSON.parse(readFileSync(join(dir, f), "utf8")));
}

/** Test-only synthetic record (never shipped): a sine at frequency hz, amplitude ampG, duration s. */
export function sineMotion(id: string, hz: number, ampG: number, durationS: number, dt = 0.005): GroundMotion {
  const n = Math.round(durationS / dt) + 1;
  const accel = Array.from({ length: n }, (_, i) => ampG * Math.sin(2 * Math.PI * hz * i * dt));
  return {
    id, event: "synthetic test sine", station: "none", component: "x", source_title: "test fixture", source_url: "https://example.invalid",
    retrieved_at: "2026-12-12", dt_s: dt, units: "g", pga_g: Math.max(...accel.map(Math.abs)), accel,
  };
}

/** A one-story model built by hand, for closed-form checks. */
export function sdofModel(massKg: number, periodS: number, zeta: number): StructuralModel {
  const w = (2 * Math.PI) / periodS;
  const k = massKg * w * w;
  return {
    stories: 1, storyHeightsM: [3], massesKg: [massKg], stiffnessNPerM: [k], dampingRatio: zeta, periodS,
    params: {
      siteClass: { value: "B", provenance: "override" },
      hazusType: { value: "W1", provenance: "override" },
      codeLevel: { value: "high", provenance: "override" },
      rayleighA0: { value: zeta * w, provenance: "derived" },
      rayleighA1: { value: zeta / w, provenance: "derived" },
    },
  };
}
