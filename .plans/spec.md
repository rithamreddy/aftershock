# AFTERSHOCK: Hackathon Build Spec (v2)

> **This file is the single source of truth.** If something here is unclear or wrong, raise it in the team channel and the coordinator updates this file. Do not work around it in code. Event timing, roles and merge rules come from the team's *24-hour Playbook* and *Repo Structure* guide. This spec covers **what** we build and **who builds which file**.

---

## 0. Decisions already made (do not reopen)

| # | Decision | Value |
| --- | --- | --- |
| D1 | Product | Public records → structural model → simulation under the engineer's settings → 0–100 Seismic Risk Score |
| D2 | City | San Francisco only |
| D3 | Coverage | **Prepared buildings only**: 8 real SF buildings, fully gathered, hand-checked, and committed as JSON. No live address lookup in the app. |
| D4 | Architecture | **Python data pipeline** (`pipeline/`, Role A) builds the building files offline. **TypeScript engine** (`apps/web/lib/engine/`, Role B) runs the simulation and scoring **in the browser**, so changing a setting re-runs instantly. **Next.js** site (`apps/web/`, Role C). Deploy on **Vercel** (Role D). No separate backend server. |
| D5 | Visualization | **3D massing model** in three.js (via `@react-three/fiber`): the building's real footprint extruded per floor, swaying in the simulation, each story colored by damage state |
| D6 | Headline output | **0–100 Seismic Risk Score** (higher = more risk) with the breakdown always visible, a risk tier, and data confidence |
| D7 | Not doing | No phone video, photos, 3D scanning, or computer vision (that was the `hophooligans` approach). No live lookup. No accounts. No scraping of listing sites (Zillow, Redfin, etc.) for floor plans. |
| D9 | Floor plans | Real permit plans for SF buildings cannot be obtained in 24 h (see §4.5). Each building gets a **representative floor plan** per story: a CubiCasa5K plan matched to the real footprint for upper floors, plus a typology rule for the ground floor. Labeled `representative`, never presented as the building's actual plan. Engineer-supplied plans are a stretch goal. |
| D8 | Units | SI everywhere in data and code (m, m², kg, s, m/s²). The UI may also show ft and g. |

---

## 1. Product

### One sentence
For a San Francisco building, AFTERSHOCK assembles every public record that matters for earthquake risk, turns it into a structural model, shakes that model under the earthquake the engineer picks, and gives a 0–100 risk score where every input is traced to its source.

### Problem
The facts an engineer needs for a first-pass seismic look at an existing building are public but scattered: the assessor roll (age, size, construction), permits (was it retrofitted?), the city's soft-story list, footprints and heights, soil maps, liquefaction zones, and fault maps. Pulling them together takes hours per building, so most buildings are never screened until an inspection or an earthquake.

### Users
- **Primary:** a structural engineer, building inspector, or city resilience analyst triaging buildings before a site visit. They want to set the scenario themselves.
- **Secondary:** an owner or tenant group deciding whether a professional evaluation is worth paying for.

### Differentiation
Records, not cameras. Every input is checkable, the method uses published engineering tables (FEMA P-154, Hazus, ASCE 7), and nothing is a black box.

---

## 2. Architecture

```
 ┌───────────── pipeline/ (Python, uv) ─── Role A ─────────────┐
 │ fetch → join on block/lot → derive → validate (JSON Schema) │
 │ output: data/buildings/<id>.json + data/buildings/index.json│
 └──────────────────────────────┬───────────────────────────────┘
                                │ committed JSON files (the contract)
 ┌──────────────────────────────▼───────────────────────────────┐
 │ apps/web/ (Next.js + TS)                                      │
 │  lib/engine/  ── Role B ── buildModel() simulate() score()    │
 │  data/ground_motions/*.json ── Role B                         │
 │  app/, components/ ── Role C ── pages, 3D, plots, report     │
 └──────────────────────────────┬───────────────────────────────┘
                                │ Vercel (root: apps/web) ── Role D
```

The site reads building JSON at **build time** (static import). It makes no network calls at runtime, so the demo works offline.

### Repository layout and ownership

**Only the owner edits a path.** To change someone else's path, ask them or open an issue.

| Path | Owner | Contents |
| --- | --- | --- |
| `shared/schema/building.schema.json` | A (B, C approve) | JSON Schema for a building file |
| `shared/schema/ground_motion.schema.json` | B | JSON Schema for a ground-motion file |
| `pipeline/` | A | Python package: `pyproject.toml`, `aftershock_pipeline/` (`sources/*.py`, `derive.py`, `build.py`), `tests/` |
| `apps/web/data/buildings/` | A (generated, never hand-edited) | `<id>.json` ×8, `index.json` |
| `apps/web/data/ground_motions/` | B | 3 record files |
| `apps/web/lib/engine/` | B | `types.ts`, `model.ts`, `newmark.ts`, `fragility.ts`, `p154.ts`, `score.ts`, `sensitivity.ts`, `tables.ts`, `index.ts`, `*.test.ts` |
| `apps/web/app/`, `apps/web/components/`, `apps/web/styles/` | C | All UI |
| `apps/web/e2e/` | C | Playwright tests |
| `docs/scoring.md` | B | Equations, tables, and citations behind the score |
| `docs/data-sources.md` | A | Every source: URL, dataset ID, fields used, date retrieved, license |
| `docs/who-else.md` | D | Existing tools and services, and the gap |
| `docs/validation.md` | B, with D | Test results and the sanity check |
| `README.md`, `AI_TOOLS.md`, `.github/workflows/` | D | Submission docs and CI |
| `.plans/spec.md` | Coordinator | This file |

---

## 3. Shared contracts

### 3.1 Building file: `apps/web/data/buildings/<id>.json`

`id` = `sf-<block>-<lot>` (block and lot from the assessor, no spaces, e.g. `sf-0123-004`).

Every field under `fields` uses the same **Field** shape:

```json
{
  "value": null,
  "provenance": "documented",
  "source_id": "assessor_roll",
  "source_record_url": "https://…",
  "retrieved_at": "2026-12-12",
  "rule": null,
  "note": null
}
```

- `provenance` is one of `documented` (read from an official record), `derived` (computed by a rule in §4.4), `representative` (a stand-in such as a matched floor plan, §4.5), or `default` (no record, so a typical value from a published table; `rule` names the table).
- `source_id` matches a key in `sources` below. `rule` is required for `derived` and `default`.
- `value: null` means **unknown**. It never means 0, false, or "none".

Full file:

```json
{
  "schema_version": 1,
  "id": "sf-0123-004",
  "address": "123 Example St, San Francisco, CA 94110",
  "demo_role": "hero_unretrofitted",
  "fields": {
    "block_lot":            { "...Field": "string" },
    "year_built":           { "...Field": "integer" },
    "stories":              { "...Field": "integer" },
    "units":                { "...Field": "integer" },
    "use":                  { "...Field": "string: assessor use description" },
    "construction_class":   { "...Field": "string: assessor construction type code + description" },
    "floor_area_m2":        { "...Field": "number: gross building area" },
    "height_m":             { "...Field": "number" },
    "footprint":            { "...Field": "GeoJSON Polygon, WGS84 lon/lat" },
    "soft_story_listed":    { "...Field": "boolean" },
    "soft_story_tier":      { "...Field": "integer 1-4 | null" },
    "soft_story_status":    { "...Field": "string: program status, verbatim" },
    "seismic_permits":      { "...Field": "array of {permit_number, type, description, status, filed_date, completed_date, url}" },
    "retrofit_status":      { "...Field": "'completed' | 'in_progress' | 'none_found' (derived)" },
    "structural_system":    { "...Field": "FEMA P-154 type code, e.g. 'W1A' (derived)" },
    "hazus_type":           { "...Field": "Hazus model building type, e.g. 'W1' (derived)" },
    "code_level":           { "...Field": "'pre' | 'moderate' | 'high' (derived)" },
    "vs30_mps":             { "...Field": "number" },
    "site_class":           { "...Field": "'A'..'E' (derived from vs30)" },
    "liquefaction_zone":    { "...Field": "boolean" },
    "landslide_zone":       { "...Field": "boolean" },
    "nearest_fault":        { "...Field": "{name, distance_km}" },
    "floor_plans":          { "...Field": "array, one per story: {story, plan_id, source ('cubicasa5k:<id>' | 'typology:<rule>' | 'engineer_upload'), walls: [{x1,y1,x2,y2,thickness_m}] in local meters, wall_length_x_m, wall_length_y_m, wall_density_x, wall_density_y, openings_front_ratio}" }
  },
  "sources": {
    "assessor_roll": { "title": "", "url": "", "dataset_id": "", "retrieved_at": "" }
  }
}
```

`demo_role` is one of: `hero_unretrofitted`, `hero_retrofitted`, `hero_modern`, `extra`.

`index.json`: `[{ "id", "address", "demo_role", "year_built", "stories", "structural_system" }]`, sorted with the hero buildings first.

### 3.2 Ground-motion file: `apps/web/data/ground_motions/<id>.json`

```json
{
  "id": "lomaprieta1989_<station>_<component>",
  "event": "1989 Loma Prieta, M6.9",
  "station": "station name and code",
  "component": "e.g. 090",
  "source_title": "CESMD (Center for Engineering Strong Motion Data)",
  "source_url": "https://…",
  "retrieved_at": "2026-12-12",
  "dt_s": 0.01,
  "units": "g",
  "pga_g": 0.0,
  "accel": [0.0]
}
```

### 3.3 Engine API (TypeScript, `apps/web/lib/engine/index.ts`)

Role C codes against **exactly these** signatures. Role B implements them. A stub returning contract-shaped fake data is merged in the first hour (§7), so C is never blocked.

```ts
export type Scenario = {
  groundMotionId: string;          // file id from data/ground_motions
  targetPgaG: number;              // 0.1–1.2, record scaled linearly to this PGA
  siteClassOverride?: "A"|"B"|"C"|"D"|"E";
  overrides?: Partial<{ stories: number; storyHeightM: number; floorWeightKPa: number;
                        dampingRatio: number; softStoryStiffnessRatio: number;
                        structuralSystem: string; codeLevel: "pre"|"moderate"|"high" }>;
  retrofit: boolean;               // ground story stiffness ×3, strength not modeled (linear)
};

export type StructuralModel = {
  stories: number; storyHeightsM: number[]; massesKg: number[]; stiffnessNPerM: number[];
  dampingRatio: number; periodS: number;
  params: Record<string, { value: number|string; provenance: "documented"|"derived"|"default"|"override"; rule?: string }>;
};

export type SimResult = {
  dtS: number; t: number[];               // output sampled at 50 Hz for the UI
  groundAccelG: number[];
  floorDispM: number[][];                 // [story][sample], relative to ground
  peakDriftRatio: number[];               // per story, |Δu|/h
  governingStory: number;                 // 0 = ground story
  damageProb: { slight: number; moderate: number; extensive: number; complete: number }[]; // per story, P(DS ≥ ds)
};

export type RiskResult = {
  score: number;                           // 0–100 integer
  tier: "Low"|"Moderate"|"High"|"Very High";
  components: { p154: { basic: number; modifiers: {name: string; value: number}[]; final: number; rS: number };
                sim: { pExtensivePlus: number } };
  dataConfidence: { level: "High"|"Medium"|"Low"; documentedShare: number };
  sensitivity: { input: string; low: number; high: number; scoreLow: number; scoreHigh: number }[]; // top 3
  nextStep: string;                        // FEMA wording, see §5.5
};

export function buildModel(b: Building, s: Scenario): StructuralModel;
export function simulate(m: StructuralModel, gm: GroundMotion, s: Scenario): SimResult;
export function score(b: Building, m: StructuralModel, sim: SimResult, s: Scenario): RiskResult;
export function runAll(b: Building, gm: GroundMotion, s: Scenario): { model: StructuralModel; sim: SimResult; risk: RiskResult };
```

Performance budget: `runAll` under **150 ms** on a laptop for 8 stories and a 40 s record, so sliders re-run live (debounced 150 ms).

---

## 4. Role A: Data pipeline (Python)

### 4.1 Setup

- `pipeline/` is a uv project with Python 3.11. Dependencies: `httpx`, `duckdb`, `shapely`, `jsonschema`, `pytest`. Nothing else without asking.
- Command: `uv run python -m aftershock_pipeline.build --ids-file pipeline/demo_ids.txt`. It writes all building files and `index.json`, and **fails** if any file breaks the schema.
- Cache raw API responses under `pipeline/.cache/` (gitignored) so reruns don't refetch.

### 4.2 Sources (dataset IDs confirmed 2026-12-12; check the column names in the first hour)

Record every source in `docs/data-sources.md`, with its exact ID, the columns used, and the retrieval date.

| `source_id` | Dataset | ID / access | Fields we take |
| --- | --- | --- | --- |
| `assessor_roll` | DataSF "Assessor Historical Secured Property Tax Rolls" | `wv5m-vpq2` (use the latest roll year only). Code meanings: DataSF "Reference: Assessor-Recorder Property Class Codes" | block/lot, address, year built, stories, units, use, construction type, building area |
| `soft_story` | DataSF "Soft-Story Properties" (updated weekly) | `beah-shgi` (has `block` and `lot` columns) | listed y/n, tier, status, dates |
| `permits` | DataSF "Building Permits" | `i98e-djp9` (legacy DBI system) **and** `tyz3-vt28` "PermitSF Permitting Data" (new system; some newer permits appear only here). Query both. | permit number, type, description, status, filed/completed dates |
| `footprints` | DataSF "Building Footprints" (collapsed from the city's 3D building model) | `ynuv-fyni` (has ground elevation and height columns) | polygon, height |
| `parcels` | SF Planning Property Information Map / GIS (sfplanninggis.org) | lookup by `blklot` | address ↔ block/lot, parcel polygon |
| `vs30` | USGS Vs30 map (earthquake.usgs.gov/data/vs30) | value at the footprint centroid | Vs30 |
| `cgs_zones` | California Geological Survey Seismic Hazard Zones | in-zone check at the centroid | liquefaction, landslide |
| `faults` | USGS Quaternary Fault and Fold Database | nearest fault | name, distance |
| `floor_plans` | CubiCasa5K (§4.5) | Zenodo record 2613548, **CC BY-NC 4.0** | wall polygons |

All four DataSF datasets are public domain (ODC PDDL).

Socrata queries use SoQL over `https://data.sfgov.org/resource/<id>.json?$where=…`. No API key is needed for this volume.

### 4.3 Choosing the 8 buildings (done by T+2)

Pick from the soft-story list plus the assessor roll. Every pick must have a footprint, a year built, and a story count.

| Count | `demo_role` | Criteria |
| --- | --- | --- |
| 1 | `hero_unretrofitted` | On the soft-story list, wood, 3–4 stories, **no** completed seismic permit found |
| 1 | `hero_retrofitted` | On the soft-story list, wood, 3–4 stories, completed retrofit permit, similar age and size to the unretrofitted hero |
| 1 | `hero_modern` | Built 1995 or later, similar use and height |
| 5 | `extra` | A mix: 2 more soft-story buildings (one retrofitted, one not), 1 pre-1940 non-soft-story wood building, 1 concrete or masonry building, 1 on a liquefaction zone |

Write the chosen block/lots to `pipeline/demo_ids.txt`, one per line, with a comment giving the reason. Post the list with addresses for team approval at the data checkpoint.

### 4.4 Derivation rules (implement exactly; cite in `docs/data-sources.md`)

1. **`retrofit_status`:** `completed` if the soft-story status says the work is complete, **or** any seismic permit is complete. `in_progress` if a seismic permit is filed or issued but not complete. Otherwise `none_found`. A permit counts as seismic if its description matches (case-insensitive) `soft.?story|seismic|retrofit|ordinance 66-13|shear wall|moment frame|foundation bolt`. Keep every matched permit in `seismic_permits`.
2. **`structural_system` (FEMA P-154 type):** assessor construction type wood → `W1A` if it is residential with 3 or more stories and 5 or more units, or on the soft-story list. Otherwise `W1` if the floor area is 3,000 ft² or less (279 m²), else `W2`. Concrete → `C3` if built before 1940 and listed as masonry-infilled, else `C1`. Masonry/brick → `URM`. Steel → `S1`. If unknown → `null` with provenance `default` and `rule` "assumed W1A, the most common soft-story type". Confirm the assessor's construction-type codes in the data dictionary first.
3. **`hazus_type`:** `W1A`→`W1` (multi-unit wood maps to W1 in Hazus fragility tables; note this), `W1`→`W1`, `W2`→`W2`, `C1`→`C1L`/`C1M` by stories (1–3 / 4–7), `URM`→`URML`/`URMM`, `S1`→`S1L`/`S1M`.
4. **`code_level` (Hazus convention for high seismicity, California):** built before 1941 → `pre`; 1941–1975 → `moderate`; after 1975 → `high`. `retrofit_status: completed` raises it one level (`pre`→`moderate`, `moderate`→`high`). Record the rule in `rule`.
5. **`site_class` from Vs30 (ASCE 7):** above 1500 → A, 760–1500 → B, 360–760 → C, 180–360 → D, below 180 → E.
6. **`height_m`:** from the footprint dataset if present. Otherwise stories × 3.0 m as `default`.
7. **`floor_area_m2`:** assessor area (ft²) × 0.092903.

### 4.5 Floor plans

**Why we can't use real plans.** In California, building plans held by a building department may only be copied with written permission from both the owner and the architect or engineer who signed them (Health & Safety Code §19851). SF DBI makes plans **view-only, in person** at 49 South Van Ness. A copy request costs $152 per plan set and takes about 30 days. Floor plans on listing sites are copyrighted, and the sites forbid scraping. So no real per-building plans are available during the event. This goes in the README limitations and in `docs/data-sources.md`.

**What we do instead (MVP):**
1. **Upper floors: a matched CubiCasa5K plan.** From CubiCasa5K's annotated SVGs, pick the plan whose total area is closest to the per-story floor area (`floor_area_m2 / stories`) and whose aspect ratio is closest to the footprint's minimum bounding rectangle. Scale it uniformly to fit the footprint. Parse only the **wall** polygons. Use the same plan for every upper story. Provenance: `representative`. Source: `cubicasa5k:<folder id>`.
2. **Ground floor: a typology rule.** A building on the soft-story list gets a "garage ground floor": walls on the back and sides only, a front opening ratio of 0.8, and no interior walls except one stair core. Other buildings reuse the upper-floor plan. Provenance: `representative`. Source: `typology:<rule name>`.
3. **Numbers derived per story:** total wall length along x and along y (m); wall density for each direction = (wall length × thickness) / floor area; and the front opening ratio. B uses these in §5.1.

**Data handling:**
- Download the CubiCasa5K zip **on a machine with more than 10 GB free**. The coordinator's laptop has about 3 GB free, so not there. Extract only the `model.svg` files.
- Commit **at most 40 selected SVGs** to `pipeline/data/cubicasa_subset/`, together with the license and attribution.
- `pipeline/aftershock_pipeline/sources/floorplans.py` holds three things:
  - the SVG wall parser. Check on 3 files first how CubiCasa labels walls (expected: `class="Wall"`).
  - the matcher.
  - the ground-floor typology generator.
- The README credits CubiCasa5K (Kalervo et al., 2019, CC BY-NC 4.0). Non-commercial use is fine for the hackathon.

**Stretch: a plan supplied by the engineer.**
- **What it does:** the workspace accepts a CubiCasa-format SVG or a JSON wall list for one story. It re-runs the wall math in the browser (B ports `wall_density()` to TS) and marks that story `engineer_upload`.
- **Why it matters:** this is the legal route to real plans, because an engineer hired by the owner can get them.

### 4.6 Role A acceptance

- `uv run pytest pipeline/tests` passes. It includes one test per derivation rule and a schema validation test over all 8 files.
- Each hero building has at least **10 `documented` fields**, and every story has a `floor_plans` entry.
- Parser test: on 3 hand-checked CubiCasa SVGs, wall lengths are within 2% of a manual measurement.
- `docs/data-sources.md` lists every source with its exact ID and retrieval date.
- Building files are generated by the pipeline only. A hand-edited file fails review.

---

## 5. Role B: Engine (TypeScript) and method

### 5.1 Model (`model.ts`)

- **Masses:** `m_i = floorWeightKPa × 1000 × floorAreaPerStory / 9.81`, where floor area per story = `floor_area_m2 / stories`. Default floor weight by type comes from `tables.ts` (wood 1.2 kPa, concrete 7.0 kPa, URM 9.0 kPa). These are `default` provenance, and B cites the source in `docs/scoring.md`. The roof story gets 0.75× mass.
- **Story heights:** `height_m / stories`. Default 3.0 m.
- **Target period:** ASCE 7 approximate period `T = C_t · h_n^x` (h_n in ft). Wood and other systems: C_t = 0.02, x = 0.75. Concrete moment frame: C_t = 0.016, x = 0.9. Steel moment frame: C_t = 0.028, x = 0.8.
- **Stiffness:** set a uniform upper-story stiffness `k` so the first-mode period equals T (solve the eigenproblem; bisection on `k` is fine). Then scale each story by its wall density from `floor_plans`: `k_i = k × clamp(ρ_i / ρ_upper, 0.15, 1.0)`. Here ρ_i is that story's density in its weaker direction (x or y), and ρ_upper is the density of the upper stories. This way the soft-story ratio is **derived from the plans**, not hard-coded. If plans are missing, fall back to 0.3 for soft-story buildings that are listed and not retrofitted, else 1.0, with provenance `default`. If `scenario.retrofit` is true, multiply the ground-story stiffness by 3 (capped at 1.0 × k).
- **Damping:** Rayleigh, 5% in modes 1 and 2 (override allowed).

### 5.2 Solver (`newmark.ts`)

- Newmark average acceleration (γ = 1/2, β = 1/4), linear, `dt = 0.005 s`. Resample the record to dt by linear interpolation.
- Ground acceleration in m/s² = `accel_g × 9.81 × (targetPgaG / pga_g)`.
- Site amplification: scale the record by the ASCE 7 short-period factor F_a for the site class at the target PGA (table in `tables.ts`). This is a simplification, stated in `docs/scoring.md`.
- Output sampled down to 50 Hz for the UI.

### 5.3 Damage (`fragility.ts`)

- Per story, the probability of reaching each damage state: `P(DS ≥ ds) = Φ( ln(θ / θ_ds) / β )`, where θ is the peak interstory drift ratio.
- θ_ds medians come from the Hazus Earthquake Model Technical Manual drift ratios at damage-state thresholds, by `hazus_type` × `code_level`. B transcribes **only the rows for our 8 buildings' types** into `tables.ts`, with table and page numbers. β = 0.6 for all (a simplification noted in `docs/scoring.md`) unless B finds a published per-type value in time.
- `pExtensivePlus` = P(DS ≥ extensive) for the **governing story** (the highest `extensive` probability across stories).

### 5.4 Screening score (`p154.ts`)

- FEMA P-154 (3rd edition, 2015), Level 1, **high-seismicity** form (San Francisco). Basic score for `structural_system`, then the modifiers that our data can determine:
  - Vertical irregularity, severe: applies if `soft_story_listed` and not retrofitted.
  - Pre-code: applies if `year_built` is before 1941.
  - Post-benchmark: applies if `retrofit_status` is completed, or `year_built` is at or after the type's benchmark year.
  - Soil type A/B, or soil type E, from `site_class`.
- Final `S = max(basic + Σ modifiers, S_min)` per the form.
- B transcribes the exact values for our types from the official form into `tables.ts`, with page references. **No value is typed from memory.**

### 5.5 Score (`score.ts`): the formula is fixed

```
rS     = clamp(1 − S / 3, 0, 1)          # P-154: S = −log10(P_collapse); S ≥ 3 → 0 risk share, S ≤ 0 → 1
rSim   = pExtensivePlus                  # 0..1 from §5.3 under the engineer's scenario
score  = round(100 × (0.5·rS + 0.5·rSim))
tier   = 0–24 Low · 25–49 Moderate · 50–74 High · 75–100 Very High
nextStep:
  S < 2.0  → "Detailed seismic evaluation recommended (FEMA P-154 cutoff S < 2.0; e.g. ASCE 41 Tier 1)."
  else     → "Screening does not flag this building for detailed evaluation at this scenario."
```

**Data confidence.** Take the 8 model inputs: `year_built`, `stories`, `height_m`, `floor_area_m2`, `structural_system`, `soft_story_listed`, `retrofit_status`, `site_class`. `documentedShare` is the share of these whose provenance is `documented` or `derived` from documented fields. 0.75 or more → High, 0.5 to 0.75 → Medium, below 0.5 → Low.

**Sensitivity (`sensitivity.ts`).** For each input that is `default`, or `retrofit_status = none_found`, re-run with plausible low and high values (table in `docs/scoring.md`). Return the top 3 by score swing.

Changing this formula requires a coordinator update to this spec. It is not a code-review decision.

### 5.6 Ground motions (3 files)

Take them from CESMD (strongmotioncenter.org), which is public:
1. 1989 Loma Prieta, M6.9: a San Francisco or Bay Area station record.
2. 1994 Northridge, M6.7: a strong near-field record.
3. 2014 South Napa, M6.0: a Bay Area record.

Convert each to the §3.2 format with `scripts/convert_gm.ts` or a Python helper in `pipeline/` (B's choice; record it in `docs/scoring.md`).

### 5.7 Role B acceptance (`npm test` runs these with Vitest or `node --test`)

- **Single story vs closed form:** under a sine ground motion, the steady-state amplitude is within 2% of the analytic value.
- **Period:** the eigen period of the built model is within 1% of the target T.
- **Repeatability:** the same input gives an identical output.
- **P-154:** hand-computed S for the 3 hero buildings matches `p154.ts` exactly, with the hand calculation written in `docs/validation.md`.
- **Ordering:** with the same scenario, unretrofitted hero > retrofitted hero > modern hero.
- **Performance:** the `runAll` budget in §3.3 is met.

---

## 6. Role C: Website (Next.js)

### 6.1 Before building: design direction

The UI direction is set with **Impeccable** (`/impeccable shape`, then new-work) **before** any page is built. The output is `DESIGN.md` plus `PRODUCT.md` at the repo root. Until then, C builds only data wiring and the 3D prototype.

### 6.2 Routes

| Route | Purpose |
| --- | --- |
| `/` | Intro (one line on the problem) and a picker of the 8 prepared buildings (hero 3 first) |
| `/b/[id]` | The building workspace: **Record → Simulate → Report** on one page with a step rail |
| `/b/[id]/report` | Print-optimized report (browser print to PDF) |
| `/method` | How it works: sources, model, score formula, limits. Rendered from the same tables the engine uses. |

All routes are statically generated (`generateStaticParams` from `index.json`).

### 6.3 The building workspace

1. **Record panel:** every field from the building file, grouped as Identity, Structure, Retrofit, Site, and **Floor plans**. The Floor plans group shows a 2D plan for each story, drawn from `walls`, with a visible `Representative` chip and its source (e.g. "CubiCasa5K plan 1234, scaled to footprint"). Each field shows its value, a provenance chip (`Documented` / `Derived` / `Default`), and a source link. `null` displays as "Unknown — not found in <source>".
2. **Simulate panel:** controls bound to `Scenario`: a ground-motion select (with event, station and source in the label), a target PGA slider (0.1–1.2 g, step 0.05), a site class select (default from the record), a retrofit toggle (only enabled when `soft_story_listed`), and an "Advanced overrides" disclosure for the `overrides` keys. Overridden values get an `Override` chip.
3. **3D view:** `@react-three/fiber` + `@react-three/drei`. Extrude the footprint polygon (projected to local meters) per story. Draw the plan's walls as thin extruded walls inside each story, behind a "Show walls" toggle, so the open ground floor is visible. Each story slab is offset in x by `floorDispM × exaggeration`, with exaggeration 1×, 10×, or 50× (default 10×, always labeled). Stories are colored by their current max damage state (none / slight / moderate / extensive / complete; colors come from DESIGN.md). Orbit controls, auto-rotate off during playback, and reduced-motion support (static peak-drift pose instead of animation).
4. **Timeline:** the ground-motion trace with a synced playhead (play, pause, scrub, speed 0.5× / 1×), plus per-story drift traces. The retrofit comparison overlays the second run as a dashed line, with two 3D buildings side by side.
5. **Score card:** the score, tier, P-154 breakdown (basic, each modifier, final S), `pExtensivePlus`, data confidence, the top 3 sensitivities ("If a retrofit exists: 78 → 41"), and nextStep.
6. **Report:** everything above as a static page with all source URLs, the scenario settings, and limitations.

### 6.4 Role C acceptance

- Playwright: for each hero building, open the workspace, change the PGA, check that the score changes, toggle the retrofit (unretrofitted hero) and check that the score drops, then open the report and check that the score matches.
- Lighthouse accessibility score of 95 or more on `/` and `/b/[id]`. Keyboard can operate every control.
- No runtime network requests (checked in Playwright).

---

## 7. First hour: stubs so nobody blocks anybody

| By | Who | What gets merged |
| --- | --- | --- |
| T+0:30 | A | `shared/schema/building.schema.json`, plus **one hand-written sample** `apps/web/data/buildings/sf-sample-000.json` with `demo_role: "extra"`, all values `null`, and provenance `default`. Deleted at T+3. |
| T+0:30 | B | `lib/engine/index.ts` + `types.ts` with the exact §3.3 signatures, returning deterministic fake data of the right shape. Plus one synthetic ground-motion file `synthetic_sine.json` (labeled synthetic, deleted at T+4). |
| T+0:45 | C | `apps/web` scaffold rebuilt from `main`, wired to the stubs, with the 3D extrusion prototype |
| T+1 | D | Vercel project on `main` (root `apps/web`); CI workflow running `pipeline` tests + `npm test` + `npm run build` |

---

## 8. Role D: research, integration, release

- `docs/who-else.md`: FEMA P-154 screening (manual, trained screeners), city soft-story programs (exist only where there are ordinances), Hazus (regional, not per building), commercial catastrophe-risk tools (proprietary, insurer-facing), and academic street-view screening. For each: what it does, who uses it, the cost and access, and what it lacks compared with AFTERSHOCK. Every claim gets a link.
- `docs/validation.md` sanity check, run with B: for all buildings on the soft-story list (via a pipeline script, offline), compute the P-154 component and compare retrofitted with unretrofitted. Report the result as is.
- README sections: what it does, demo link, how to run, sources, method summary (link `docs/scoring.md`), limitations, declared starter code (`create-next-app`), AI tools.
- Demo script and recording support with C. Submission form by T+23:30.

---

## 9. Conventions (everyone)

- **Branches and PRs:** per the repo guide: `agent/<issue#>-<short-name>`, one PR per issue, merge only when CI is green.
- **Commits:** Conventional Commits (`feat(engine): …`, `fix(pipeline): …`, `docs: …`).
- **JSON keys:** `snake_case`. **TS identifiers:** `camelCase`. **Python:** `snake_case`.
- **IDs:** buildings `sf-<block>-<lot>`; ground motions `<event><year>_<station>_<component>`.
- **Dates:** ISO `YYYY-MM-DD`.
- **No value from memory.** Every number in `tables.ts` and every derivation threshold cites a document and page. If you can't find the source, mark it `default` with a TODO and tell the coordinator.
- **No invented data.** Placeholders are labeled `sample` or `synthetic` and have a deletion deadline (§7).

---

## 10. Timeline (T+ from kickoff)

| T+ | A | B | C | D |
| --- | --- | --- | --- | --- |
| 0–1 | Schema + sample; verify sources | Engine stubs; synthetic GM | Scaffold; 3D prototype; Impeccable shape | Vercel + CI; start who-else |
| 1–3 | Pick 8 buildings → **data checkpoint (T+2)** | Model + Newmark + tests | Design direction locked (DESIGN.md) | who-else research |
| 3–6 | Full pipeline; 8 real files | P-154 + fragility + score → **method checkpoint (T+4)**; real GMs | Workspace: record + simulate + 3D | README skeleton; validation script with B |
| 6–8 | Fix data gaps; docs/data-sources.md | Sensitivity; perf | Timeline + score card + report | **Integration T+8:** hero building end to end on Vercel |
| 8–14 | Extras polish; tests | Validation doc | Polish, a11y, e2e | Demo script draft |
| 14–18 | Rest window (per playbook) | | | |
| 18 | **Feature freeze** | | | |
| 18–21 | Bug fixes only | Bug fixes only | Record demo | Final README, who-else |
| 21–23:30 | — | — | Demo locked | **Submit** |

---

## 11. Demo script (2:30)

1. **0:00–0:20 Problem:** the facts an engineer needs are public but scattered, so most buildings are never screened.
2. **0:20–0:50 Record:** open the unretrofitted hero. Walk the record: every fact has a source and a chip, and the unknowns are visible.
3. **0:50–1:30 Simulate:** Loma Prieta at 0.4 g. The 3D building sways, and the ground story turns red. Raise to 0.6 g.
4. **1:30–1:55 Score:** the score and breakdown. Toggle the retrofit: the score drops. Show the retrofitted hero for comparison.
5. **1:55–2:15 Who else:** P-154 is manual, city lists exist only where there are ordinances, and Hazus is regional. This is per-building, from records, in seconds.
6. **2:15–2:30 Limits:** a screening score built from public records. It can't see hidden damage, actual detailing, or unpermitted work. It tells you where to send an engineer first.

---

## 12. Scoring language (UI, README, video)

The product shows a **screening-level** score.

**Use:** "Seismic Risk Score", "risk tier", "Detailed evaluation recommended", "Based on public records; data confidence: Medium".

**Never use:** "certified safe", "will collapse", or "guaranteed". Never present a `default` value as a fact about the building.

---

## 13. Definition of done

- All 8 buildings open offline on the deployed site.
- Every number on screen traces to a source, a cited table, or the engineer's override.
- Changing the earthquake, PGA, site, overrides, or retrofit re-runs in under 150 ms and updates the 3D view, plots, and score.
- All acceptance tests in §4.6, §5.7 and §6.4 pass in CI.
- The README, `docs/*.md`, and AI disclosure are complete. Starter code is declared.

## 14. Open items (coordinator tracks)

- [x] Dataset IDs found: `wv5m-vpq2`, `beah-shgi`, `i98e-djp9` + `tyz3-vt28`, `ynuv-fyni` (coordinator, 2026-12-12)
- [ ] Column names checked against each dataset (A, T+1)
- [ ] CubiCasa5K downloaded on a machine with space; at most 40 SVGs committed (A, T+2)
- [ ] Stretch decision on engineer plan upload (team, T+8)
- [ ] 8 building picks approved (team, T+2)
- [ ] P-154 and Hazus table values transcribed with page references (B, T+4)
- [ ] Design direction approved (C and team, T+3)
