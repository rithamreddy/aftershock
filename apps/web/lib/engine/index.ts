// Public engine API (spec 3.3).

import { buildModel } from "./model";
import { simulate } from "./newmark";
import { score } from "./score";
import type { Building, GroundMotion, RiskResult, Scenario, SimResult, StructuralModel } from "./types";

export * from "./types";
export { buildModel } from "./model";
export { simulate } from "./newmark";
export { score } from "./score";

export function runAll(b: Building, gm: GroundMotion, s: Scenario): { model: StructuralModel; sim: SimResult; risk: RiskResult } {
  if (gm.id !== s.groundMotionId) throw new Error(`scenario asks for ${s.groundMotionId} but got ${gm.id}`);
  const model = buildModel(b, s);
  const sim = simulate(model, gm, s);
  const risk = score(b, model, sim, s);
  return { model, sim, risk };
}
