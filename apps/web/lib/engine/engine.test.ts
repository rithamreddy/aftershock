import test from "node:test";
import assert from "node:assert/strict";
import {
  buildModel,
  simulate,
  runAll,
  Building,
  GroundMotion,
  Scenario,
  StructuralModel,
} from "./index.js";
import { fragility } from "./fragility.js";
import { p154 } from "./p154.js";
import { siteFactor } from "./site.js";
const field = (value: unknown) => ({
  value,
  provenance: "documented" as const,
  source_id: "test",
  source_record_url: "https://example.org",
  retrieved_at: "2026-12-12T00:00:00Z",
  rule: null,
  note: null,
});
const b: Building = {
  schema_version: 1,
  id: "test-only",
  address: "Synthetic test fixture",
  demo_role: "extra",
  sources: {},
  fields: Object.fromEntries(
    Object.entries({
      stories: 3,
      year_built: 1920,
      structural_system: "W1A",
      floor_area_m2: 600,
      height_m: 9,
      soft_story_listed: true,
      retrofit_status: "none_found",
      code_level: "pre",
      site_class: "D",
      floor_plans: null,
    }).map(([k, v]) => [k, field(v)]),
  ),
};
const s: Scenario = {
  groundMotionId: "test_sine",
  targetPgaG: 0.2,
  retrofit: false,
};
const accel = Array.from(
  { length: 8001 },
  (_, i) => 0.2 * Math.sin(2 * Math.PI * 0.8 * i * 0.005),
);
const gm: GroundMotion = {
  id: "test_sine",
  event: "Synthetic test only",
  station: "test",
  component: "test",
  source_title: "analytic test",
  source_url: "https://example.org",
  retrieved_at: "2026-12-12",
  dt_s: 0.005,
  units: "g",
  pga_g: Math.max(...accel.map(Math.abs)),
  accel,
};
test("period calibration for uniform model", () => {
  const m = buildModel(b, { ...s, overrides: { softStoryStiffnessRatio: 1 } });
  assert.ok(
    Math.abs(m.periodS / Number(m.params.targetPeriodS.value) - 1) < 0.01,
  );
});
test("single degree of freedom agrees with closed form within 2%", () => {
  const mass = 1000,
    w = 2 * Math.PI * 2,
    z = 0.05;
  const m: StructuralModel = {
    stories: 1,
    storyHeightsM: [3],
    massesKg: [mass],
    stiffnessNPerM: [mass * w * w],
    dampingRatio: z,
    periodS: 0.5,
    params: {
      siteClass: { value: "A", provenance: "override" },
      structuralSystem: { value: "W1", provenance: "override" },
      codeLevel: { value: "pre", provenance: "override" },
    },
  };
  const result = simulate(m, gm, s);
  const omega = 2 * Math.PI * 0.8,
    analytic =
      (0.2 * 0.8 * 9.81) /
      Math.sqrt((w * w - omega * omega) ** 2 + (2 * z * w * omega) ** 2);
  const peak = Math.max(...result.floorDispM[0].slice(1000).map(Math.abs));
  assert.ok(Math.abs(peak / analytic - 1) < 0.02);
  assert.equal(result.floorDispM[0][0], 0);
});
test("repeatable, probability ordering, and shape", () => {
  const a = runAll(b, gm, s),
    c = runAll(b, gm, s);
  assert.deepEqual(a, c);
  assert.equal(a.sim.floorDispM.length, 3);
  assert.equal(a.sim.t.length, 2001);
  for (const p of a.sim.damageProb)
    assert.ok(
      p.slight >= p.moderate &&
        p.moderate >= p.extensive &&
        p.extensive >= p.complete,
    );
});
test("P154 explicit hand calculation", () => {
  const p = p154(b, buildModel(b, s), s);
  assert.equal(p.final, 1);
  assert.equal(p.basic, 3.2);
  assert.equal(p.modifiers.length, 2);
});
test("fragility median and zero", () => {
  assert.equal(fragility(0.0245, "W1", "pre").extensive, 0.5);
  assert.equal(fragility(0, "W1", "pre").complete, 0);
});
test("unknown required facts and invalid motion fail", () => {
  assert.throws(() =>
    buildModel({ ...b, fields: { ...b.fields, stories: field(null) } }, s),
  );
  assert.throws(() => simulate(buildModel(b, s), { ...gm, pga_g: 0 }, s));
  assert.throws(() => siteFactor("E", 1));
  assert.throws(() => fragility(0.01, "unsupported", "pre"));
});
test("8 story 40 second computation benchmark", () => {
  const sc = { ...s, overrides: { stories: 8, structuralSystem: "W1A" } };
  runAll(b, gm, sc);
  const begin = performance.now();
  runAll(b, gm, sc);
  const elapsed = performance.now() - begin;
  console.log(`8-story runAll: ${elapsed.toFixed(1)} ms`);
  assert.ok(elapsed < 150, `Took ${elapsed}ms`);
});

test('pre-code masonry and infilled concrete use their own fragility rows',()=>{
  for(const structuralSystem of ['URM','C3']) {
    const sc={...s,overrides:{structuralSystem,codeLevel:'pre' as const}};
    const result=runAll(b,gm,sc);
    assert.ok(Number.isFinite(result.risk.score));
  }
  assert.equal(fragility(.008,'URMM','pre').extensive,.5);
  assert.equal(fragility(.012,'C3L','pre').extensive,.5);
  assert.throws(()=>fragility(.01,'URML','high'));
});
