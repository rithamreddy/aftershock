# Backend implementation status

Authority: `.plans/spec.md` v2. The README's original static single-building prototype predates that spec. The spec's backend is an offline compiler plus a browser engine, not a network server.

Implemented:
- Python project and locked dependencies; official DataSF schema inspection, latest-roll selection, parcel queries, both permit systems, paginated fetch, retry, SHA-256 cache verification, offline rebuild, field provenance and manifest.
- Building and ground-motion schemas; fail-closed release validation.
- Spec derivation functions, explicit ambiguity handling for multiple footprint rows, acceleration unit conversion, covered-area spatial helpers, representative SVG wall parsing and density calculation.
- TypeScript public API, eigenperiod calibration, Rayleigh damping, Newmark integration at 200 Hz, 50 Hz output, full-rate peak drift, supported FEMA/Hazus rows, score breakdown, sensitivity reruns and bounded input validation.
- Pipeline, numerical/analytic, reproducibility, table calculation and performance tests; CI.

Not complete / not release-ready:
- Only one candidate building has been compiled. Eight reviewed, complementary buildings and the three hero comparisons are outstanding.
- The candidate parcel has two footprint rows. Neither is selected automatically; the main building needs a reviewed identification.
- Assessor construction codebook mapping remains unverified. Raw `D` is retained; structural-system and Hazus classification stay null.
- ArcGIS REST client is implemented, tested, and verified against the live official CGS landslide layer. Coverage-layer pairing and building enrichment are still pending. USGS Vs30, parcel geometry and fault connectors remain unwired.
- CubiCasa annotations have not been downloaded, matched to footprints, or manually measured. Parser tests use synthetic rectangles, not the three real acceptance fixtures.
- Three CESMD records are not imported. The acceleration converter accepts reviewed samples/metadata; it is not a CESMD downloader. Synthetic signals exist only in tests.
- P154/Hazus table coverage is limited to the implemented rows. C3/URM fragility and unsupported combinations fail instead of reusing another system's coefficients.
- ASCE period coefficients and floor weights currently cite project assumptions; independent engineering source review remains outstanding.
- Confidence currently counts documented fields conservatively. Derived-from-documented dependency tracking is not complete.
- No new Next.js frontend or deployment has been made. Existing `ui/` is unchanged.

Do not call this a complete backend or a validated building-risk product. `--release` intentionally fails on the current data. A green unit-test run is not the spec's release acceptance.
