# AFTERSHOCK

Blind Spot Hackathon 24-hour prototype — an upload-first building-evidence review
tool with a transparent, tested educational shaking model.

> **Never a safety verdict.** AFTERSHOCK never presents a building as safe or
> unsafe, never predicts collapse/damage/habitability/failure, and never gives a
> retrofit design or construction instruction. Shaking output is labeled
> "Illustrative model output — not a structural safety assessment."

## What it does (upload-first MVP)

1. Open the app — one-click "Load prepared demo" (verified SF property + sample floor plan) OR upload your own floor-plan/blueprint.
2. Upload a floor-plan image/PDF and optional evidence images/video.
3. See a processing progress rail (ingest → render → normalize → parse → review → register → compare → model → report).
4. View the normalized floor plan with candidate geometry overlaid (walls, doors, windows, uncertain regions).
5. Human review: accept, edit, delete, or add geometry. Automated candidates vs. human-confirmed are shown separately.
6. Run a conservative plan-vs-supplied-evidence comparison (documented match / possible discrepancy / not seen / not comparable — never a structural conclusion).
7. Inspect the assumption ledger (every input: value, units, origin, evidence status, limitation).
8. Run the illustrative lumped-mass shear-building model only when assumptions are sufficient; see animated relative movement, charts, and units.
9. Export/view a report preserving evidence, uncertainty, assumptions, and limitations.

No address search, no live APIs, no citywide map, no AI perception as a safety determinant. CubiCasa5K is an optional candidate-geometry provider with a deterministic fallback.

## Verified demo property (local fixture, no live API)

**1000 Filbert St, San Francisco, CA 94133** — Parcel `0093010` (Block 0093, Lot 010), Russian Hill, Board District 3.
- Soft-Story Program: `Work Complete, CFC Issued`, Tier 4 (DataSF `beah-shgi`, data as of 2026-10-07).
- Building Permits rows exist (DBI `i98e-djp9`); none explicitly describe soft-story retrofit structural work → labeled **Unknown** ("not found in the sources checked").
- Program inclusion does **not** prove danger, noncompliance, or lack of retrofit.

## Stack

- Backend: Python FastAPI + uvicorn (stdlib + pydantic, pillow, pypdf).
- Physics: `backend/physics.py` — deterministic lumped-mass shear model, Newmark average-acceleration (γ=0.5, β=0.25), SI units.
- Storage: per-run artifact dirs under `runs/<run_id>/` (run.json, blueprint.json, assumptions.json, comparison.json, model/response.json, report.json).
- Frontend: single-page `frontend/index.html` + `app.js`/`renderer.js`/`physics.js`/`report.js` (vanilla JS, calls the API).
- Tests: `tests/test_physics.py`, `tests/test_pipeline.py` (stdlib unittest).
- Optional floor-plan inference: CubiCasa5K reference (github.com/CubiCasa/CubiCasa5k) — NOT bundled, NOT required; deterministic baseline + human review is the fallback.

## Run the app

```
# install deps (one-time)
pip3 install fastapi uvicorn python-multipart pillow pypdf

# start backend
cd backend
python3 -m uvicorn main:app --host 127.0.0.1 --port 8000

# open frontend
open ../frontend/index.html   # or serve it; it calls http://localhost:8000/api
```

No `npm install`, no API key, no network required after files are on disk. The frontend talks to the local backend; the demo property and sample plan ship locally.

## Run tests

```
cd /Users/shaunakkanagal/ritham-aftershock
python3 -m unittest discover -s tests
```

41 tests: physics matrix construction, zero-motion/zero-initial-state, g↔m/s² conversion (null/NaN/∞ safe), hand-checked simple input, repeatability, invalid-input errors, drift correctness, hypothetical-multiplier isolation, time-step metadata, chart-value equality, missing-assumption handling, pipeline ingest/render/normalize/parse/register/compare/model/report, conservative not-comparable classification, model-blocked-without-scale, report prohibited-language guard, demo property verification, API health/building/upload endpoints, address search (local index match, no-match, empty query, no prohibited language).

## Data contracts (versioned JSON)

- `run.json` — run id, timestamps, input files/hashes, per-step status, warnings/errors, output provenance.
- `blueprint.json` (schema v1.0) — candidate geometry (wall, room, door, window, column_or_post_candidate, opening, stair_candidate, unknown_mark), source (cubic_candidate/deterministic_baseline/human_added), confidence, human_review status, structural-evidence layer (all Unknown unless documented).
- `assumptions.json` — assumption ledger: parameter, value, units, origin, evidence status, uncertainty, limitation.
- `comparison.json` — conservative classifications: documented_match / possible_discrepancy / not_seen / not_comparable, with visibility basis and limitations.
- `model/response.json` — deterministic simulation inputs + outputs (all with units), status, warnings.
- `report.json` — 10-section report: input provenance, documented public record, automated interpretation, human confirmed/corrected, comparison, unknowns/gaps, assumptions/units, illustrative output, follow-up questions, limitations & safety boundary.

## CubiCasa5K (optional, not bundled)

Reference only: https://github.com/CubiCasa/CubiCasa5k — DOI https://doi.org/10.5281/zenodo.2613548 — CC BY-NC-SA 4.0.

The full ~5.5 GB dataset is NOT downloaded or bundled. The app works completely without it. If compatible CubiCasa code + weights are present in the environment, they may be wired as the `cubicasa` provider; otherwise the `deterministic_baseline` provider generates candidate geometry and the human-review canvas carries the demo. CubiCasa output is candidate floor-plan geometry only — never structural truth, never load-bearing determination.

CC BY-NC-SA 4.0 attribution retained; license notice shown with any CubiCasa example.

## Safety & honesty boundaries (enforced in code + UI)

- No safety verdict, collapse prediction, risk score, safety rating, failure prediction, or retrofit recommendation anywhere (asserted in `models.assert_no_prohibited_language` on every report).
- "Illustrative model output — not a structural safety assessment" shown beside shaking output and in the report.
- "Not validated for this specific building" beside the model.
- Empty values never imply zero/false/none; unknowns carry an explicit "Unknown" value.
- Review flags are evidence flags (scale_missing, registration_unavailable, material_unknown, model_not_validated_for_property) — never "red flags"/danger labels.
- Hypothetical parameters (ground-floor stiffness multiplier) labeled as model-only, not a retrofit.
- Plan vs. evidence: without scale/registration → "not comparable," never a fabricated alignment.
- Property record and uploaded case kept separate; an uploaded blueprint is never silently tied to 1000 Filbert St.

## Definition of done (verified)

- Clean install + `python3 -m uvicorn main:app` works.
- Health endpoint responds.
- Fresh run creatable; real plan image upload works; PDF first-page path documented.
- Prepared demo loads without network.
- Pipeline status changes visible via progress rail.
- Normalized plan preview renders; candidate geometry renders.
- Manual review changes an element; reviewed geometry saved and reloads.
- Comparison yields conservative classifications; missing scale/registration → not comparable.
- Physics endpoint deterministic; charts use returned values; every number has units.
- Assumptions visible; report values match API values.
- Tests pass from a clean environment (41/41).
- No prohibited safety-verdict language in user-facing text.
- README documents setup, data, CubiCasa license, limitations, model equations, fallback mode.

## Demo script (2–3 minutes)

0:00–0:20 Problem — earthquake records scattered across program records, permits, maps, reports; they document what was recorded, not current condition.
0:20–0:50 Profile — load 1000 Filbert St; show program status, source date, links; inclusion ≠ danger/noncompliance/lack of retrofit.
0:50–1:20 Evidence & gaps — status badges; missing permit → "not found in sources checked"; unknown materials/reinforcement/condition.
1:20–2:00 Illustrative scenario — run shaking model; show relative movement + plot; toggle ground-floor stiffness; state model-only, not a prediction.
2:00–2:30 Useful outcome — open report; neutral questions for a qualified professional; end with limitation statement.

## License

City/County of San Francisco data: Open Data Commons PDDL. Prototype code: MIT. CubiCasa5K examples: CC BY-NC-SA 4.0.
