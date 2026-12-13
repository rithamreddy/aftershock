# Validation record

Local checks on 2026-12-12:
- Original Python model: 18 tests pass.
- Pipeline: derivation boundaries, cache integrity/offline replay, pagination, identifier rejection, generated contract, spatial coverage, acceleration conversion and synthetic SVG dimensions.
- TypeScript: strict compilation; closed-form SDOF steady-state amplitude within 2%; uniform eigenperiod within 1%; deterministic results; exceedance ordering; explicit P154 arithmetic; invalid input rejection.
- Eight-story, 40-second synthetic test with sensitivity reruns: 54.7 ms observed on this machine (150 ms target). CI measures again; runtime varies by hardware.

Hand calculation for the synthetic test fixture (not a hero property): W1A high-seismicity basic 3.2 − severe vertical 1.2 − pre-code 1.0 = S 1.0, above the .9 minimum. Site D has no modifier. This is verified in `engine.test.ts`.

Outstanding: three real hero hand calculations and ordering, eight-building schema/release acceptance, three real hand-measured CubiCasa fixtures, three CESMD records, citywide retrospective comparison, and frontend/deployment tests. The current data manifest is intentionally not release-ready. Passing unit tests is not engineering validation of any real building.
