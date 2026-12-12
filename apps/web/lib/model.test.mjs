// Run: node --test lib/   (Node 23.6+ strips TS types natively)
import { test } from "node:test";
import assert from "node:assert/strict";
import { simulate, peakAbs } from "./model.ts";

test("simulation is repeatable and finite", () => {
  const a = simulate({ groundStiffnessFactor: 1, inputId: "short" });
  const b = simulate({ groundStiffnessFactor: 1, inputId: "short" });
  assert.deepEqual(a.groundDrift, b.groundDrift);
  assert.ok(a.groundDrift.every(Number.isFinite));
  assert.ok(peakAbs(a.groundDrift) > 0);
});

// Absolute drift can go either way (stiffening shifts the natural period), so check the
// robust soft-story effect instead: a stiffer ground story takes a smaller share of roof sway.
test("stiffer ground story concentrates less of the sway at ground level", () => {
  const share = (f, inputId) => {
    const r = simulate({ groundStiffnessFactor: f, inputId });
    return peakAbs(r.groundDrift) / peakAbs(r.floors[2]);
  };
  for (const inputId of ["short", "long"]) {
    assert.ok(share(2, inputId) < share(1, inputId), inputId);
  }
});
