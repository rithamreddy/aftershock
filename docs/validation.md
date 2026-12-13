# Validation

```bash
cd pipeline && uv run pytest -q          # 95 tests: rules, parser, schema, outputs
cd apps/web && npm install && npm test   # 64 tests: solver, model, fragility, P-154, score, performance
```

Every number on this page was produced by the code or read from a cited page on 2026-12-12.

## Engine acceptance (spec 5.7)

### Single story vs closed form (`newmark.test.ts`)

SDOF with T = 0.5 s, ζ = 5%, under base acceleration 0.3 g · sin(ωt) for 80 s. The steady-state
amplitude is measured over the last 20 s. The transient has decayed by then:
e^(−ζω_n·60 s) < 10⁻¹⁶. Analytic value: u₀ = (a₀/ω_n²) / √((1 − r²)² + (2ζr)²).

| r = ω/ω_n | Newmark | Analytic | Error |
| --- | --- | --- | --- |
| 0.5 | 24.7952 mm | 24.7940 mm | +0.005% |
| 0.9 | 88.8060 mm | 88.6461 mm | +0.180% |
| 1.0 | 186.2983 mm | 186.3677 mm | −0.037% |
| 1.25 | 32.1059 mm | 32.3431 mm | −0.733% |
| 2.0 | 6.1890 mm | 6.1985 mm | −0.153% |

All are within the 2% limit. The test reads peaks from the 50 Hz output, which can under-read a sine
by up to 1 − cos(π/N) for N samples per cycle (1.2% at r = 1.25, where N = 20). The integrator's own
period error at dt/T = 0.01 is (π²/12)(dt/T)² ≈ 0.008%.

### Period (`model.test.ts`)

- **Calibration.** For each of the 8 buildings, the uniform-stiffness calibration model is solved independently with the eigen solver. Its period is within 1% of the ASCE 7 T.
- **Built model.** For regular buildings, the built model's period also equals T. For soft-story buildings it is longer by design (scoring.md §1).
- **Eigen solver.** It matches the closed-form two-story result λ = (3 ∓ √5)/2 · k/m.

### Repeatability

Two `runAll` calls with the same input give byte-identical JSON. There is no randomness anywhere in
the engine.

### P-154 hand calculations (`p154.test.ts`)

All three heroes are W1A on the Very High Seismicity form (P-154 Appendix B, form p. 2; region per
Table 2-2, p. 2-16). Values are the W1A row: basic 1.9, severe VL1 −0.9, pre-code −0.3,
post-benchmark +1.9, S_min 0.7.

| Hero | Facts from the records | Calculation | S |
| --- | --- | --- | --- |
| 4950 California St (1371/024) | listed, Non-Compliant, no seismic permit; built 1923; site D | 1.9 − 0.9 (soft story) − 0.3 (built before 1941) = 0.7; S_min 0.7 | **0.7** |
| 1407 Francisco St (0481/001) | listed, Work Complete, permit 201505186538 complete 2015-06-30; built 1925; site D | 1.9 − 0.3 (pre-code); the retrofit cancels the soft-story penalty, and neither modifier is applied (§4.3.7) | **1.6** |
| 3650 18th St (3578/090) | not listed; built 2003 ≥ W1A benchmark 1997 (Table 2-3, p. 2-20); site C (no soil modifier) | 1.9 + 1.9 (post-benchmark) | **3.8** |

The engine returns exactly 0.7, 1.6 and 3.8. Two more tests check the S_min floor (adding soil E to
the unretrofitted hero still gives 0.7) and the soil A/B bonus (3.8 + 0.5 = 4.3).

### Ordering (`score.test.ts`)

The same scenario is applied to all three heroes, for each of the 3 records at 0.2, 0.4, 0.6, 0.8,
1.0 and 1.2 g (18 cases). Unretrofitted > retrofitted > modern holds in every case. For example,
Loma Prieta at 0.6 g gives 58 > 23 > 0.

### Performance (`score.test.ts`)

The test runs `runAll` on the unretrofitted hero overridden to 8 stories, under a 40 s record. This
includes the sensitivity re-runs. The test warms up once, times 7 runs and requires a median under 150 ms. A separate 15-run
measurement on an Apple-silicon laptop under Node 22 gave **median 6.8 ms, max 8.5 ms**. The effective stiffness is
factored once, so each time step is O(stories).

## Pipeline

### Derivation rules (`tests/test_derive.py`)

Each rule in spec 4.4 is tested at its boundaries:

- the 1941 and 1975 code-level breaks;
- the Vs30 class limits 180 / 360 / 760 / 1500;
- the 279 m² W1/W2 split;
- the story bands for Hazus types;
- the P-154 Table 2-2 region bounds.

The permit pattern is tested on real-style descriptions.

### Floor-plan parser (`tests/test_floorplans.py`)

Expected values were computed by hand from the raw `points` of the wall polygons. CubiCasa walls are
trapezoids with mitred ends: thickness is the distance between the long edges, and the centreline
length is their mean. Distances are in pixels at 1 cm/px.

| Plan, wall | Hand: length, thickness | Parser |
| --- | --- | --- |
| 1245, wall 0 (exterior) | (837.91 + 892.91)/2 = 865.41 px → 8.654 m; 34.00 px → 0.340 m | 8.6504 m, 0.3399 m |
| 1245, wall 1 | (1037.24 + 973.24)/2 = 1005.24 px → 10.052 m; 22 px → 0.220 m | 10.0481 m, 0.2199 m |
| 1318, wall 0 | (844.76 + 780.73)/2 = 812.75 px → 8.127 m; 33 px → 0.330 m | 8.1282 m, 0.3300 m |
| 1318, wall 1 | (1049.01 + 999.66)/2 = 1024.34 px → 10.243 m; 32.03 px → 0.320 m | 10.2443 m, 0.3203 m |
| 3858, wall 0 | (815.24 + 861.24)/2 = 838.24 px → 8.382 m; 23 px → 0.230 m | 8.3848 m, 0.2301 m |
| 3858, wall 1 | (459.97 + 482.97)/2 = 471.47 px → 4.715 m; 23 px → 0.230 m | 4.7160 m, 0.2301 m |
| 3858, wall 0 openings | door 83.97 + windows 256.05 + 224.86 = 564.88 px → 5.649 m | 5.650 m |

The parser's scale comes from each plan's dimension labels: 0.0099958, 0.0100009 and 0.0100028 m/px.
All agree with the hand values to within 0.1%; the test allows 2%. Plan 1318 is one where `class`
comes after `style` in the XML, which a text pattern would have missed.

### Outputs (`tests/test_outputs.py`)

- All 8 building files and all 3 ground-motion files validate against `shared/schema/`.
- Every `source_id` resolves in `sources`.
- Each story has one plan, and listed buildings have the garage typology ground floor.
- Each record's `pga_g` equals its own peak.
- No ground-motion file contains an e-mail address.
- `index.json` lists the heroes first.
- `build.py` also validates while it writes, and exits non-zero on any error.

### Ground motions

The parsed peak of the chosen channel is checked against the V2 header's "Peak acceleration" to
within 1% before conversion:

| Record | Header | Parsed |
| --- | --- | --- |
| Presidio, 90° | −194.873 cm/s² | 0.1987 g |
| Sylmar, 360° | 826.76 cm/s² | 0.843 g |
| Napa College, 90° | −362.203 cm/s² | 0.369 g |

### Published tables

- **P-154 Level 1 rows:** extracted from the text layer of the ATC data-collection forms (Very High p. 2, High p. 4) and compared value by value with page renders.
- **Hazus Tables 5-19 to 5-22:** parsed as 14-value rows (roof height, modal height, 4 drift ratios, 4 × (S_d, β)), then compared with renders.
- **Extraction artifact found:** the Low-Code C3 and URM rows (Table 5-21) carried a "shaded" flag but have published values. Table 5-16 (p. 5-41) confirms them: URML/C3L Low-Code 0.003 / 0.006 / 0.015 / 0.035. They are used as published.
- **F_PGA:** FEMA P-750 Part 1 Table 11.8-1, p. 9, read from the PDF text.
- **Seismicity bounds:** P-154 Table 2-2, p. 2-16.
