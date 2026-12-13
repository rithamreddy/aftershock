# Engine method and score

Code: `apps/web/lib/engine/`. Every published number lives in `tables.ts`, with a table and page
citation. The P-154 and Hazus rows were extracted from the source PDFs' text layer and checked
against page renders (see `validation.md`). None was typed from memory.

## 1. Model (`model.ts`, spec 5.1)

Lumped-mass shear building, one degree of freedom per floor.

- **Stories and heights.** `stories`, and `height_m / stories` (3.0 m default).
- **Masses.** m = w × 1000 × A / 9.81, with A = `floor_area_m2 / stories` and the roof at 0.75 m. The spec's floor weights are used: wood 1.2, concrete 7.0, URM 9.0 kPa; steel uses the concrete value. They are uncited `default`s, and **they cannot change a drift or a score.** Stiffness is calibrated to a period, so multiplying every mass by c multiplies k by c and leaves the equation of motion unchanged. A test checks this for weights from 0.8 to 9.0 kPa.
- **Code period.** T = C_t · h_n^x with h_n in feet: wood and all other systems 0.02 and 0.75; C1 concrete moment frame 0.016 and 0.9; S1 steel moment frame 0.028 and 0.8. Source: ASCE 7 Table 12.8-2, quoted in FEMA P-751 on pp. 4-11, 7-14 and 10-52.
- **Stiffness.** Following the spec's order:
  1. A uniform story stiffness k is set so the uniform model's first-mode period equals T. This is solved exactly, because for a fixed profile T is proportional to 1/√k. The eigenvalues come from Sturm-sequence bisection on M^-1/2 K M^-1/2.
  2. Then each story is scaled: k_i = k × clamp(ρ_i / ρ_upper, 0.15, 1.0). Here ρ is the weaker-direction wall density of that story's floor plan, and ρ_upper is the median over the upper stories.

  A soft ground story therefore makes the building more flexible than T. For example, the unretrofitted hero goes from 0.32 s to 0.49 s. That is the intended physics, and it is why the ratio is derived from the plans. The alternative reading, which calibrates the softened model to T, stiffens the upper stories to compensate. It cut the hero's soft-story sensitivity from 31 points to 1, so it was rejected. Without plans, the ground ratio falls back to 0.3 for listed, unretrofitted buildings and 1.0 otherwise (`default`).
- **Retrofit.** The ground story is multiplied by 3, capped at k. It applies when the building's own record shows a completed retrofit, or when the scenario asks for one (`retrofit: true`, a what-if). A what-if retrofit also raises the Hazus code level one step, the same as rule 4.4-4 does for a documented retrofit.
  - Deviation: the spec ties the ×3 to the scenario flag only. Without this change, a documented retrofit would be invisible to the simulation, because the garage typology floor plan does not know about it.
- **Damping.** Rayleigh, 5% in modes 1 and 2 (mode 1 only for one story). Overridable.
- **Overrides.** Each override is marked `override` in `model.params`. They cover stories, story height, floor weight, damping, ground-story ratio, structural system and code level. A changed system or story count re-derives the Hazus type with rule 4.4-3.

## 2. Solver (`newmark.ts`, spec 5.2)

- **Integration.** Linear Newmark, average acceleration (γ = 1/2, β = 1/4), incremental form for MDOF systems (as in Chopra, *Dynamics of Structures*), with dt = 0.005 s. The record is resampled to dt by linear interpolation.
- **Matrix work.** K, C and the effective stiffness are tridiagonal for a shear building. The effective stiffness is factored once (LDLᵀ), so each step costs O(stories).
- **Output.** Displacements relative to the ground at 50 Hz. Peak interstory drift is taken at every 0.005 s step, not from the 50 Hz output.
- **Ground motion.** a_g = accel_g × 9.81 × (target PGA × F_PGA / record PGA).
  - The target PGA is read as a rock (site class B) value. F_PGA amplifies it for the building's site class, interpolated between columns, using FEMA P-750 (2009) Part 1 Table 11.8-1, p. 9 (A 0.8; B 1.0; C 1.2 to 1.0; D 1.6 to 1.0; E 2.5 to 0.9).
  - Deviation: the spec names F_a, the short-period spectral factor keyed by S_S. F_PGA is the companion factor keyed by PGA, which is the quantity being scaled. Its values match F_a's column by column.
  - This is a simplification: one factor scales the whole record, so no frequency content changes.

## 3. Damage (`fragility.ts`, spec 5.3)

P(DS ≥ ds) = Φ(ln(θ / θ_ds) / β) per story, with β = 0.6 for every state (spec simplification;
Hazus 6.1 p. 5-42 builds its β from β_M = 0.4 and β_C = 0.25-0.30 plus demand variability).

θ_ds are the Hazus 6.1 Technical Manual inter-story drift ratios at the damage-state thresholds:

| Type | High-Code (Table 5-19) | Moderate-Code (5-20) | Low-Code (5-21) | Pre-Code (5-22) |
| --- | --- | --- | --- | --- |
| W1 | .004 / .012 / .040 / .100 (p. 5-46) | .004 / .0099 / .0306 / .075 (p. 5-47) | same as moderate (p. 5-49) | .0032 / .0079 / .0245 / .060 (p. 5-50) |
| C1M | .0033 / .0067 / .020 / .0533 (p. 5-46) | .0033 / .0058 / .0156 / .040 (p. 5-48) | .0033 / .0053 / .0133 / .0333 (p. 5-49) | .0027 / .0043 / .0107 / .0267 (p. 5-51) |

`tables.ts` also carries W2, C1L/H, S1L/M/H, C3L/M/H and URML/M, so overrides work. C3 and URM rows
are shaded (not given) at High and Moderate Code. The engine then uses the next lower level that
has a row and says so in `thresholds().fallback`. The Low-Code URML/C3L row was cross-checked
against Table 5-16 (p. 5-41).

`pExtensivePlus` is P(DS ≥ extensive) of the governing story, the story with the highest value.

## 4. FEMA P-154 (`p154.ts`, spec 5.4)

FEMA P-154 (2015, 3rd ed.), Level 1, using only the modifiers our records can decide.

**Seismicity region: Very High, not High (deviation).**
- P-154 section 2.6.1 (pp. 2-14/15) picks the form from the ASCE 41-13 BSE-2N, Site Class B values S_S and S_1.
- Table 2-2 (p. 2-16) puts S_S ≥ 1.5 g or S_1 ≥ 0.6 g in Very High.
- The 8 buildings have S_S 1.50-1.65 g and S_1 0.60-0.76 g (USGS design maps, stored in `mcer_bse2n`). Six sit exactly at S_S = 1.500 g; the table reads "greater than or equal to 1.500g", and every building also meets S_1 ≥ 0.600 g on its own.
- So the engine uses each building's `seismicity_region`, and that is the Very High form for all 8. If the region is unknown, it uses the spec's High form and says so in a flag.

| Very High (form p. 2) | Basic | VL1 severe | Pre-code | Post-benchmark | Soil A/B | Soil E (1-3 st.) | Soil E (>3 st.) | S_min |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| W1 | 2.1 | -0.9 | -0.3 | +1.9 | +0.5 | 0.0 | -0.4 | 0.7 |
| W1A | 1.9 | -0.9 | -0.3 | +1.9 | +0.5 | -0.2 | -0.4 | 0.7 |
| W2 | 1.8 | -0.9 | -0.3 | +2.0 | +0.4 | -0.4 | -0.4 | 0.7 |
| S1 | 1.5 | -0.8 | -0.3 | +1.0 | +0.3 | -0.3 | -0.3 | 0.5 |
| C1 | 1.0 | -0.7 | -0.1 | +1.4 | +0.2 | -0.1 | -0.1 | 0.3 |
| C3 | 0.9 | -0.6 | 0.0 | NA | +0.1 | 0.0 | -0.1 | 0.3 |
| URM | 0.9 | -0.6 | 0.0 | NA | +0.1 | 0.0 | 0.0 | 0.2 |

The High-Seismicity rows (form p. 4) are in `tables.ts` too.

Modifier rules:

- **Severe vertical irregularity** applies when the building is on the soft-story list and not retrofitted.
- **Pre-code** applies when built before 1941 (P-154 p. 2-18 default for UBC regions).
- **Post-benchmark** applies when built in or after the type's benchmark year (Table 2-3, p. 2-20: W1 1976, W1A 1997, W2 1976, S1 1994, C1 1994; none for C3 and URM).
- **Soil A/B or E** follows `site_class`. Unknown soil is treated as D, which has no modifier (Table 2-5, p. 2-30).
- **Final S** = max(basic + Σ modifiers, S_min), rounded to 0.1.

**Retrofit handling (deviation).** The spec gives a completed retrofit the Post-Benchmark bonus. P-154 does not:

- Post-benchmark "is based on the design and construction year" (section 3.15.4, p. 3-55).
- Retrofits are credited only at Level 2. When a retrofit counteracts a deficiency, neither modifier is applied (section 4.3.7, pp. 4-17/18).

So a completed or what-if retrofit removes the soft-story penalty, which is shown as a 0-valued modifier so the UI can explain it, and adds nothing else. P-154 also warns that "a retrofit does not guarantee a score above the cut-off"; that sentence is a flag. Both readings keep the hero ordering.

## 5. Score (`score.ts`, spec 5.5, unchanged)

```
rS    = clamp(1 − S/3, 0, 1)
score = round(100 × (0.5·rS + 0.5·pExtensivePlus))
tier  = 0–24 Low · 25–49 Moderate · 50–74 High · 75–100 Very High
nextStep: S < 2.0 → "Detailed seismic evaluation recommended (FEMA P-154 cutoff S < 2.0; e.g. ASCE 41 Tier 1)."
          else    → "Screening does not flag this building for detailed evaluation at this scenario."
```

**Data confidence.** The share of `year_built`, `stories`, `height_m`, `floor_area_m2`,
`structural_system`, `soft_story_listed`, `retrofit_status` and `site_class` that are `documented` or
`derived` and not null. ≥ 0.75 is High, ≥ 0.5 Medium, otherwise Low. All 8 buildings score 1.0
(High). The representative floor plans are not one of the 8 inputs; they show up in sensitivity and
in a flag instead.

**Sensitivity** (`sensitivity.ts`). Each candidate is re-run at its low and high value with the same
scenario. The top 3 by |scoreHigh − scoreLow| are returned, each with its labels and basis.

| Input | Tested when | Low | High | Basis |
| --- | --- | --- | --- | --- |
| `retrofit_status` | `none_found` | as recorded | completed (what-if retrofit) | a retrofit missing from the records |
| `softStoryStiffnessRatio` | listed, or ratio < 1, from representative/default plans | 0.15 | 1.0 | the spec's whole clamp range, because the plan is a stand-in |
| `dampingRatio` | not overridden | 2% | 10% | assumption bracketing the 5% default, not from a cited table |
| `floorWeightKPa` | not overridden | ×0.5 | ×1.5 | default value; shows zero swing by construction |
| `year_built` | default | 1900 | 2000 | pre-code vs post-benchmark |
| `stories` | default | n − 1 | n + 1 | |
| `storyHeightM` | height default | 2.7 m | 3.6 m | assumption |
| `site_class` | default | C | E | stiffer and softer than the default D |

**Flags (addition to `RiskResult`).** These are things the score cannot express:

- `liquefaction_zone`: P-154 Table 2-5 calls liquefiable soil Type F, which a Level 1 screening cannot score, and recommends a geotechnical evaluation.
- `landslide_zone`.
- `retrofit_in_progress`.
- `representative_plans`.
- `retrofit_not_guarantee`.
- `seismicity_region`, when the region is unknown.

## 6. Results at the reference scenario

Loma Prieta (Presidio), target PGA 0.6 g, `retrofit: false`, no overrides. Computed by the engine
on the committed data:

| Building | Role | T code → model (s) | Ground ratio plan → model | S | pExt+ | Score |
| --- | --- | --- | --- | --- | --- | --- |
| 4950 California St | hero_unretrofitted | 0.322 → 0.494 | 0.31 → 0.31 | 0.7 | 0.40 | **58 High** |
| 1407 Francisco St | hero_retrofitted | 0.322 → 0.322 | 0.52 → 1.00 | 1.6 | 0.00 | **23 Low** |
| 3650 18th St | hero_modern | 0.315 → 0.315 | 1.00 | 3.8 | 0.00 | **0 Low** |
| 1335 Clay St | retrofit in progress | 0.324 → 0.591 | 0.21 → 0.21 | 0.7 | 0.40 | 58 High |
| 2435 Union St | retrofitted | 0.339 → 0.339 | 0.44 → 1.00 | 1.6 | 0.00 | 23 Low |
| 98 Cervantes Blvd | retrofitted, liquefaction zone | 0.331 → 0.331 | 0.49 → 1.00 | 1.6 | 0.00 | 23 Low + flag |
| 1450 Cole St | pre-1940 wood, not soft-story | 0.244 → 0.244 | 1.00 | 1.8 | 0.00 | 20 Low |
| 1624 Sacramento St | pre-1941 concrete (C1M) | 0.464 → 0.464 | 1.00 | 0.9 | 0.64 | 67 High |

Across the three records at 0.3-1.2 g, the scores range as follows:

- **Unretrofitted hero:** 39-79. Its ground story takes 2.1% drift against 0.45% above at the reference scenario. A what-if retrofit brings it to 23.
- **Retrofitted buildings:** 23-29.
- **Modern hero:** 0-3.
- **Concrete building:** 39-82.

Every retrofitted building is still below the S = 2.0 cutoff (1.6), so it gets the detailed-evaluation
next step. That matches P-154's warning that a retrofit does not guarantee passing a Level 1 screen.

## 7. Limits

- **Linear model.** It has no yielding, no strength and no P-delta. The retrofit is stiffness only, as the spec says. Large drifts are linear-elastic estimates.
- **One horizontal direction.** No torsion.
- **Single site factor.** The record's spectral shape is not adapted to the site.
- **Representative plans.** They set the soft-story ratio, and the sensitivity table shows how much that matters.
- **Uncalibrated score.** The 0-100 score combines a screening index and a scenario damage probability. It is not a probability of collapse or loss.
