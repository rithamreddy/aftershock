export * from "./types.js";
export { buildModel } from "./model.js";
export { simulate } from "./newmark.js";
export { score } from "./score.js";
import { Building, GroundMotion, Scenario } from "./types.js";
import { buildModel } from "./model.js";
import { simulate } from "./newmark.js";
import { score } from "./score.js";
import { sensitivity } from "./sensitivity.js";
export function runAll(b: Building, gm: GroundMotion, s: Scenario) {
  const model = buildModel(b, s),
    sim = simulate(model, gm, s),
    risk = score(b, model, sim, s);
  risk.sensitivity = sensitivity(b, gm, s);
  return { model, sim, risk };
}
