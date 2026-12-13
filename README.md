# Backend implementation (spec v2)

The current build target is [`.plans/spec.md`](.plans/spec.md): an offline Python data pipeline and browser TypeScript engine. The original prototype documentation is retained below.

**Status: implementation in progress, not release-ready.** See [backend status](docs/backend-status.md), [source register](docs/data-sources.md), [method](docs/scoring.md), and [validation](docs/validation.md). One real candidate profile is generated; missing source integrations remain explicit nulls and the release gate rejects it.

```sh
uv sync --project pipeline --python 3.12 --locked
uv run --project pipeline python -m aftershock_pipeline.build --ids-file pipeline/demo_ids.txt
# After the first fetch, reproduce from the cache without network:
uv run --project pipeline python -m aftershock_pipeline.build --ids-file pipeline/demo_ids.txt --offline
uv run --project pipeline pytest pipeline/tests -q
npm ci --prefix apps/web
npm run typecheck --prefix apps/web
npm test --prefix apps/web
```

Add `--release` to enforce the prepared dataset requirements; this currently fails intentionally. No API keys are needed for the implemented DataSF reads. The cache is local and gitignored. The generated manifest records queries, retrieval times and hashes. No server, accounts, or runtime source fetches are introduced.

---

# AFTERSHOCK

Blind Spot Hackathon 24-hour prototype. A public-record building profile for one
verified San Francisco soft-story property, with field-level evidence labels and
an explicitly educational, illustrative shaking model.

> **Never a safety verdict.** AFTERSHOCK never presents a building as safe or
> unsafe, never predicts collapse/damage/habitability/failure, and never gives a
> retrofit design or construction instruction. Shaking output is labeled
> "Illustrative model output — not a structural safety assessment."

## What it does (narrow MVP)

1. Open one prepared San Francisco property (one click: `Open demo building`).
2. Show its official Soft-Story Program record and available permit links.
3. Display field-level evidence labels: **Documented**, **Estimated**, **Assumed**, **Unknown**.
4. Show an evidence and gaps panel (what is known vs. what is missing).
5. Run a repeatable preloaded ground-motion scenario through a small multi-floor
   mass-and-spring model.
6. Animate relative movement and show a simple time plot.
7. Toggle one clearly hypothetical model parameter (ground-floor modeled stiffness).
8. Generate a concise follow-up checklist and shareable report.

No address search, no live APIs, no citywide map, no AI perception, no video
processing. Works from a local fixture with no setup.

## Demo property (verified)

**1000 Filbert St, San Francisco, CA 94133**
- Parcel: `0093010` (Block 0093, Lot 010)
- Neighborhood: Russian Hill; Board of Supervisors District 3
- Soft-Story Program status: **Work Complete, CFC Issued** (Tier 4)
- Dataset data as of: 2026-10-07

Verification trail:
- Soft-Story Properties row: `parcel_number=0093010` → status `Work Complete, CFC Issued`, tier `4`.
- Building Permits rows for block 0093 / lot 010 exist (e.g. sprinkler monitoring, reroofing, unit remodels 2021); no row explicitly describes soft-story retrofit structural work → permit result documented as found, retrofit-permit question labeled **Unknown** ("not found in the sources checked").

Program inclusion does **not** prove present danger, noncompliance, or lack of retrofit. A missing permit result means only "not found in the sources checked."

## Stack

- `data/building.json` — single local fixture, source of truth for the demo (no live API).
- `model/shake_model.py` — deterministic educational model + data-contract validation (pure Python stdlib).
- `tests/test_model.py` — stdlib unittest suite (18 tests).
- `ui/index.html`, `ui/shake.js`, `ui/app.js` — single-page frontend, runs from `file://`, no build step, no backend. `shake.js` is a JS port of the Python model.

## Run the demo

```
# Option A: open directly (no server)
open ui/index.html

# Option B: local server (recommended)
python3 -m http.server 5173 -d ui
# then open http://localhost:5173/index.html
```

No `npm install`, no API key, no network required after the files are on disk.

## Run tests

```
python3 -m unittest discover -s tests
```

(18 tests: fixture loading, allowed evidence statuses, missing values stay unknown,
source links present, scenario repeatability/determinism, unit conversion null/overflow
safety, parameter-toggle behavior, report consistency, no safety-verdict language.)

## Data contract (`data/building.json`)

Every displayed fact has a `status` of exactly one of:
`documented`, `estimated`, `assumed`, `unknown`.

Each fact carries `source_title`, `source_url`, `source_published_at`, and
`source_checked_at`. Empty values are never used to imply zero/false/none; unknown
facts carry an explicit "Unknown" value. The UI renders status from the data and never
infers missing facts.

Minimum fields shown, per the product spec:
- Address / parcel — documented with official city source.
- Soft-story program status — documented, preserving source wording and date.
- Permit records — documented if found; otherwise Unknown ("not found in sources checked").
- Stories / visible configuration — documented or estimated, with limits.
- Materials — Unknown unless directly documented.
- Reinforcement and connections — Unknown unless directly documented.
- Soil context — optional regional Estimated context, never a site-specific geotechnical conclusion.

## Educational model (Person B)

Small multi-floor lumped-mass shear building. Documented transparently:

- Number of floors: 5
- Floor masses: 20 tonnes each
- Story stiffness: 100 kN/m each (ground floor is the toggled hypothetical parameter)
- Damping: Rayleigh, 5% of critical
- Time step: 0.02 s; duration 20 s; units: acceleration as fraction of g
- Ground motion: preloaded synthetic illustrative sample (not a verified record for this site)
- Initial conditions: zero displacement and velocity
- Integration: Newmark average-acceleration (gamma=0.5, beta=0.25)
- Hypothetical parameter: ground-floor stiffness multiplier (baseline 1.0× vs 0.5×)

Output: relative displacement per floor and inter-story drift, plus a time plot.
Labeled **Illustrative relative movement — not a structural safety assessment**, with
"Not validated for this specific building" beside the graph. The toggle changes only
the educational model and does not represent an actual retrofit or the property's
response.

The model is deterministic: identical inputs produce identical outputs (tested). It is
linear elastic — no yielding, no collapse modeling.

## Existing San Francisco tools named

- San Francisco Soft-Story Properties (DataSF, dataset `beah-shgi`, DBI Mandatory Soft Story Program)
- San Francisco Building Permits (DataSF, dataset `i98e-djp9`, DBI Permit Tracking System)
- California Geological Survey Seismic Hazard Zoning Program (regional soil/liquefaction context)
- SF Property Information Map (sfplanninggis.org/PIM_Dev) — referenced program context

## What this prototype adds (narrow, evidence-backed gap)

Existing tools publish program status and permit rows separately. AFTERSHOCK's narrow
add: one verified property, one public-record profile with field-level evidence labels
(Documented/Estimated/Assumed/Unknown), explicit unknowns for materials, reinforcement,
connections, and current condition, one transparent illustrative shaking model with a
clearly hypothetical toggle, and a neutral follow-up checklist of questions to bring to a
qualified professional. It does not claim to be the first or only tool, does not rank
buildings by danger, and publishes no danger map.

## Limitations

- Single demo property only; no citywide coverage or address search.
- Soft-story program status is a program classification, not a ground-truth safety or
  compliance label.
- Permit presence/absence in one checked source does not establish retrofit occurrence
  or quality.
- Materials, reinforcement, connections, foundations, soil conditions, current
  condition, and unpermitted changes are unknown or regional-estimate only.
- The shaking model is synthetic, unvalidated for this building, linear elastic, and
  illustrative. It predicts nothing about the selected property.
- No structural drawings, blueprint interpretation, or video processing.

## Demo script (2–3 minutes)

0:00–0:20 Problem — earthquake records are scattered across program records, permits,
maps, and reports; they document what was recorded, not current structural condition.
0:20–0:50 Public-record profile — open 1000 Filbert St; show program status, source
date, links; stress that inclusion ≠ danger/noncompliance/lack of retrofit.
0:50–1:20 Evidence and gaps — status badges; open one source; show missing permit →
"not found in sources checked"; unknown materials/reinforcement/condition.
1:20–2:00 Illustrative scenario — run Scenario A; show relative movement + plot;
toggle ground-floor stiffness; state it changes the educational model only.
2:00–2:30 Useful outcome — open checklist/report; neutral questions for a qualified
professional; end with the limitation statement.

## AI disclosures

This prototype was produced for a hackathon. AI tooling may have been used to draft
code and prose; all data facts were verified against the official San Francisco sources
listed above and are stored in `data/building.json`. No model output is represented as
an engineering determination. Review sources before relying on any displayed fact.

## License

Open Data Commons Public Domain Dedication and License (PDDL) for City and County of
San Francisco data (DataSF). Prototype code: MIT.
