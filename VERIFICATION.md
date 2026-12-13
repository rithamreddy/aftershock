# AFTERSHOCK Verification

This document records the exact launch command, dependency command, test
command/count, and results of the upload smoke test, PDF test, multi-file test,
review persistence test, comparison test, physics hand-check, and CubiCasa
runtime status. Regenerate by running the commands below from a clean shell.

## 1. Dependency command

```
cd /Users/shaunakkanagal/ritham-aftershock
pip3 install fastapi uvicorn python-multipart pillow pypdf PyMuPDF numpy httpx
```

Verified Python version: 3.13.

## 2. Exact launch command (from repository root)

```
python3 -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The frontend is `frontend/index.html` (open directly or serve; it calls
`http://localhost:8000/api`).

## 3. Test command and count

```
python3 -m unittest discover -s tests
```

Result: **41 tests, 0 failures** (from clean environment).

Test files:
- `tests/test_physics.py` — Person B scientific acceptance gate
- `tests/test_pipeline.py` — pipeline + API integration tests

## 4. Upload smoke-test result (against live server)

All **36 smoke-test checks PASS**:

| # | Check | Result |
|---|-------|--------|
| 1 | Health endpoint returns ok | PASS |
| 2 | Prepared demo loads (verified SF address + parcel) | PASS |
| 2b | Demo pipeline reaches "done" | PASS |
| 2c | Candidate geometry parsed (4 elements) | PASS |
| 3 | One plan + two evidence images in ONE multipart request | PASS |
| 5 | All 3 files persist in run.json | PASS |
| 4 | PDF upload accepted | PASS |
| 4b | PDF first page renders via PyMuPDF (nonblank, 1130x1600) | PASS |
| 4c | Rendered PDF contains drawn content (18,769 dark px) | PASS |
| 6 | Missing blueprint returns structured response (not 500/AttributeError) | PASS |
| 7 | Human edit/save/reload persists | PASS |
| 8 | Plan-only comparison returns `not_comparable` | PASS |
| 9 | Register scale + comparison | PASS |
| 10 | Strict model blocks when assumptions missing | PASS |
| 11 | Explicit illustrative-defaults model runs | PASS |
| 11b | Time series produced, 3 floors/row, dt documented | PASS |
| 12 | GET /model returns stored result | PASS |
| 12b | Hypothetical toggle changes only model output | PASS |
| 12c | Ground motion unchanged (model only) | PASS |
| 13 | Report generated with limitations + safety boundary | PASS |
| 13b | Report input files match run.json | PASS |
| 13c | Report public record matches fixture | PASS |
| 14 | Path traversal rejected (404) | PASS |
| 14b | Unsupported file type rejected (400) | PASS |

## 5. Review persistence result

Human-confirmed element saved via `POST /api/runs/{run_id}/review` persists in
`blueprint.json` and survives a reload (`GET /api/runs/{run_id}/blueprint`).
Counters (automated_candidates, human_confirmed, human_added, unresolved,
unknown_scale) recompute correctly.

## 6. Comparison result

- Plan-only run (no supplied evidence) → every element classified `not_comparable`
  (never a structural conclusion).
- Missing blueprint → structured blocked response, not an `AttributeError`.
- `documented_match` requires supplied evidence + valid registration + human-confirmed
  element; never auto-assigned to unreviewed candidates.

## 7. Physics hand-check

Person B scientific acceptance gate verified:

| Test | Result |
|------|--------|
| 1-, 2-, and multi-floor matrix dimensions | PASS |
| Zero motion → zero response | PASS |
| Zero initial conditions respected | PASS |
| Correct g → m/s² conversion (null/NaN/∞ safe) | PASS |
| Correct fixed-base stiffness assembly | PASS |
| Correct first-story and upper-story drift | PASS |
| Repeatability (identical inputs → identical outputs) | PASS |
| No NaN/Inf for valid inputs | PASS |
| Invalid masses/heights/dt/array lengths rejected | PASS |
| Hypothetical multiplier changes only intended stiffness | PASS |
| Stored chart values match rendered JSON values | PASS |
| Missing assumptions block strict mode | PASS |
| Explicit illustrative-defaults mode runs with labeled defaults | PASS |
| Natural periods (Jacobi eigen solver) hand-checked vs analytic 2-floor values | PASS |
| 1-DOF static deflection hand-checked: u = -m·a_g/k | PASS |

Equation implemented:
```
M u¨(t) + C u˙(t) + K u(t) = -M · 1 · a_g(t)
```
- Newmark average-acceleration (γ=0.5, β=0.25)
- SI units: kg, N/m, m, m/s², s
- Explicit g → m/s² conversion
- Zero initial displacement/velocity
- Damping documented as "diagonal approximation, not exact Rayleigh"

## 8. Address search endpoint result (against live server)

All **4 address search tests PASS**:

| # | Check | Result |
|---|-------|--------|
| 1 | Empty query returns empty results | PASS |
| 2 | "1407 francisco st" → sf-0481-001 (block 0481, lot 001, 3 stories, 1925) | PASS |
| 3 | No-match query returns empty results (no crash) | PASS |
| 4 | No prohibited safety-verdict language in responses | PASS |

Live API verification:
- `GET /api/address/search?q=1407%20francisco%20st` → 200, 1 result:
  1407 FRANCISCO ST, block 0481, lot 001, soft-story Tier 3 "Work Complete, CFC Issued"
- All fields carry provenance and source URLs (DataSF assessor roll, soft-story,
  permits datasets)

## 9. CubiCasa runtime inference

**CubiCasa runtime inference did NOT execute.** The `CubiCasaProvider` exists as a
CubiCasa-compatible provider interface referencing the official repository
(https://github.com/CubiCasa/CubiCasa5k, DOI 10.5281/zenodo.2613548, CC BY-NC-SA 4.0),
but it is marked `available = False` because the research code targets
PyTorch 1.0 / Python 3.6 and its weights are not bundled. The app falls back to
the `deterministic_baseline` provider (PIL/numpy line detection) plus the
human-review canvas. The README and UI state this clearly: no claim is made that
CubiCasa runtime inference is active.

## 10. Safety boundary

- No screen presents a safety verdict, collapse prediction, risk score, or
  engineering prescription (asserted via `assert_no_prohibited_language` on every
  report).
- "Illustrative model output — not a structural safety assessment" shown beside
  shaking output and in the report.
- "Not validated for this specific building" shown beside the model.
- Unknown values never converted to zero/false/safe.

## 11. Verified demo property

1000 Filbert St, San Francisco, CA 94133 — Parcel 0093010 (Block 0093, Lot 010),
Russian Hill, Board District 3. Soft-Story Program: Work Complete, CFC Issued,
Tier 4 (DataSF `beah-shgi`, data as of 2026-10-07). 10 public-record facts, all
with Documented/Estimated/Assumed/Unknown statuses and source links/checked dates.
