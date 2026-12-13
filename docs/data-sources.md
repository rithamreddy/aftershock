# Data sources and derivation rules

Everything in `apps/web/data/` is generated. Nothing in a building file is typed by hand.

```bash
cd pipeline
uv sync
uv run python -m aftershock_pipeline.build --ids-file demo_ids.txt   # 8 buildings + index.json, fails on any schema error
CESMD_EMAIL=<registered address> uv run python -m aftershock_pipeline.ground_motions   # 3 records
uv run pytest -q
```

Raw API responses are cached in `pipeline/.cache/` (gitignored). The first retrieval date of each
response is stored with it and written into every field as `retrieved_at`. All data below was
retrieved on **2026-12-12**.

## Sources

| `source_id` | Dataset | Access | Used for | License |
| --- | --- | --- | --- | --- |
| `assessor_roll` | Assessor Historical Secured Property Tax Rolls | DataSF `wv5m-vpq2`, latest `closed_roll_year` only (2025) | `block`, `lot`, `property_location`, `year_property_built`, `number_of_stories`, `number_of_units`, `use_definition`, `construction_type`, `property_area` | ODC PDDL |
| `assessor_codes` | Secured Roll Data 2026-27 workbook, sheet "Construction Type Key" | sf.gov document 63537 | meaning of `construction_type`: A structural steel, B reinforced concrete, C masonry or concrete load-bearing walls, D wood or steel frame, S special (unfireproofed metal) | Public record |
| `soft_story` | Soft-Story Properties | DataSF `beah-shgi`, matched on `block` + `lot` (padded and unpadded) | listed y/n, `tier`, `status`, `data_as_of` | ODC PDDL |
| `permits` | Building Permits (legacy DBI system) **and** PermitSF Permitting Data | DataSF `i98e-djp9` by `block` + `lot`; `tyz3-vt28` by `parcel_number` | number, type, description, status, filed / issued / completed dates. Each DBI permit links to its DBI tracking page (`dbiweb02.sfgov.org/dbipts/...PermitNumber=`, checked 2026-12-12) | ODC PDDL |
| `footprints` | Building Footprints | DataSF `ynuv-fyni` by `mblr` | polygon (largest on the lot), `hgt_median_m` | ODC PDDL |
| `streets` | Streets - Active and Retired | DataSF `3psu-pn9h`, centerlines intersecting a 240 m box around the centroid | which edge of the footprint faces the address street | ODC PDDL |
| `vs30` | USGS California Vs30 map, Thompson (2018) v2.0, 2022 release (doi:10.5066/F7JQ108S) | CGS ImageServer `MS48_Vs30_ShearWaveVelocity2022`, `identify` at the footprint centroid | `vs30_mps` (a mapped estimate, not a site measurement) | Public domain |
| `cgs_zones` | CGS Seismic Hazard Zones (liquefaction, earthquake-induced landslide) | ArcGIS FeatureServers `CGS_Liquefaction_Zones`, `CGS_Landslide_Zones`, point-in-polygon at the centroid | `liquefaction_zone`, `landslide_zone`, plus the quadrangle report link | Public |
| `faults` | USGS 2023 NSHM fault sections: Hatem et al. (2022), Western U.S. geologic deformation model for NSHM 2023, doi:10.5066/P9W63WOZ | CGS FeatureServer `MS48_NSHM2023_Faults`, 80 km search | nearest section: name, distance, preferred slip rate | Public domain |
| `usgs_design_maps` | USGS Seismic Design Web Service, ASCE 41-13, BSE-2N, Site Class B | `earthquake.usgs.gov/ws/designmaps/asce41-13.json` | `mcer_bse2n` (S_S, S_1) for the P-154 seismicity region | Public domain |
| `floor_plans` | CubiCasa5K, Kalervo et al. (2019), Zenodo 2613548 | 40 `model.svg` files in `pipeline/data/cubicasa_subset/` | wall polygons | **CC BY-NC-SA 4.0** |

Changes from spec 4.2, all forced by what the services return today:

- DataSF moved from `data.sfgov.org` to **`data.sf.gov`**. The old host redirects and returns empty JSON to API clients.
- The USGS Qfaults ArcGIS host timed out on every attempt. Faults come from the **USGS 2023 NSHM fault sections** (Hatem et al. 2022). CGS describes their traces as simplified from the Quaternary Fault and Fold Database, so they are the hazard-model version of the same faults.
- The USGS Vs30 web map now needs a token, so the same USGS map is read from the CGS ImageServer.
- CubiCasa5K is **CC BY-NC-SA 4.0** (Zenodo's record and the file's own metadata), not CC BY-NC 4.0. ShareAlike applies to the wall data in the building files. See `pipeline/data/cubicasa_subset/LICENSE.md`.
- Parcels (sfplanninggis.org) are not needed. The assessor roll gives block/lot and address, and footprints are keyed by `mblr`.

Known limits of the records:

- Footprints and heights come from the city's **2010 LiDAR** model, so buildings finished after 2010 are missing or wrong. The modern hero was therefore chosen from 1997-2009 construction.
- The assessor's year built "can be a blend of original and newer construction" (assessor note, kept in the field's `note`).
- Vs30 is a mapped estimate from geology and topography. A geotechnical report would replace it.
- The permit pattern (rule 4.4-1) can match non-structural "retrofit" work. Every permit matched for the 8 buildings was read by hand and is a soft-story or mandatory-program retrofit.

## The 8 buildings (`pipeline/demo_ids.txt`)

Chosen with `pipeline/scripts/select_candidates.py` (DuckDB join of the soft-story list and the 2025
roll) and checked one by one with `pipeline/scripts/check_candidates.py`.

| Role | Address | Block/lot | Built | Stories / units | Type | Program status | Retrofit | Site |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hero_unretrofitted | 4950 California St | 1371/024 | 1923 | 3 / 12 | W1A | Non-Compliant, tier 4 | none found (6 permits, none seismic) | D (356 m/s) |
| hero_retrofitted | 1407 Francisco St | 0481/001 | 1925 | 3 / 12 | W1A | Work Complete | completed: permit 201505186538, 2015-06-30 | D (352 m/s) |
| hero_modern | 3650 18th St | 3578/090 | 2003 | 4 / 6 | W1A | not listed | none needed | C (447 m/s), liquefaction zone |
| extra: retrofitted | 2435 Union St | 0537/001B | 1925 | 3 | W1A | listed | completed: 201608316517, 2017-05-12 | C |
| extra: not retrofitted | 1335 Clay St | 0220/034 | 1914 | 3 | W1A | Non-Compliant | in progress: 4 seismic permits issued or reinstated, none complete (one filed to comply with a notice of violation) | C |
| extra: pre-1940 wood, not soft-story | 1450-1448 Cole St | 1291/015 | 1907 | 2 / 4 | W1 | not listed | none found | C |
| extra: concrete | 1624 Sacramento St | 0621/008 | 1908 | 4 / 15 | C1 (C1M) | not listed | none found | D |
| extra: liquefaction zone | 98 Cervantes Blvd | 0443A/015 | 1925 | 3 | W1A | listed | completed: 201511061957, 2017-02-09 | D (226 m/s), Marina liquefaction zone |

All eight have BSE-2N S_S of at least 1.5 g, so all are **Very High** seismicity under P-154 Table 2-2.

## Derivation rules (spec 4.4), as implemented in `aftershock_pipeline/derive.py`

1. **`retrofit_status`.** `completed` if the soft-story status contains "work complete", or any seismic permit is complete (status complete/finaled/CFC issued, or a completion date). `in_progress` if a seismic permit is filed, issued, approved or reinstated. Otherwise `none_found`. Seismic = description matches `soft.?story|seismic|retrofit|ordinance 66-13|shear wall|moment frame|foundation bolt` (case-insensitive).
2. **`structural_system`.** Assessor class D (wood) → `W1A` if listed or residential with ≥3 stories and ≥5 units; else `W1` up to 279 m² (3,000 ft²), else `W2`. Class B → `C1`. Class C → `URM`. Class A or S → `S1`. Unknown → `null` (the engine then assumes W1A). The `C3` branch cannot fire: the roll has no masonry-infill flag (stated in the field's rule).
3. **`hazus_type`.** W1A/W1 → W1 (Hazus has no multi-unit wood type), W2 → W2; C1, C3 and S1 → L/M/H for 1-3 / 4-7 / 8+ stories; URM → URML (1-2) or URMM (3+). Height bands from Hazus 6.1 Table 5-1. C3 is an addition: spec rule 3 has no entry for it.
4. **`code_level`.** Before 1941 → `pre`; 1941-1975 → `moderate`; after 1975 → `high`; a completed retrofit raises one level.
5. **`site_class`** from Vs30: >1500 A, >760 B, >360 C, ≥180 D, else E.
6. **`height_m`.** Footprint `hgt_median_m` (documented); otherwise stories × 3.0 m (default).
7. **`floor_area_m2`.** Assessor ft² × 0.092903.

Fields added beyond spec 3.1 (marked as additions in the schema):

- **`local_frame`.** Origin at the footprint centroid, equirectangular projection (R = 6,371,008.8 m). The x axis runs along the street-facing edge of the footprint's minimum rotated rectangle. That edge is the one nearest the centerline of the address street, matched by base name since the roll writes "BL" and the street file "BLVD". The street side is at negative y. Floor-plan walls use this frame, so the 3D view can place them on the footprint.
- **`mcer_bse2n`** and **`seismicity_region`**: P-154 section 2.6.1 picks the seismicity form from these.
- **`floor_plans[].gross_wall_length_*`** and **`match`**: wall length before openings are subtracted, and how the plan was matched.

## Floor plans (spec 4.5)

**Why not real plans.** California Health & Safety Code §19851 allows copies of plans held by a
building department only with written consent from both the owner and the architect or engineer.
SF DBI makes plans view-only in person, and listing-site plans are copyrighted. Every plan here is
a labelled stand-in (`provenance: representative`).

**Parser** (`sources/floorplans.py`). CubiCasa5K draws each wall as one polygon in a
`<g class="Wall">` or `<g class="Wall External">` group; doors and windows are child groups of
their wall. Attribute order varies between files, so the parser reads the XML tree, not text.

- Thickness is the short side of the polygon's minimum rotated rectangle.
- Length is polygon area ÷ thickness. That is the centerline length for rectangles and for the mitred trapezoids CubiCasa uses at corners.
- Openings are the long side of each door or window polygon. They are subtracted to give net wall length.
- The metric scale comes from the plan's own room-dimension labels ("4.21 m x 2.06 m", or feet and inches) against their dimension marks. The median over all labels is used. Across all 4,984 parsed plans, the 5th to 95th percentile is 0.00999-0.01001 m per pixel.
- Files with more than one floor are rejected.

**Subset.** All 5,000 plans were surveyed (`scripts/survey_plans.py`); 3,683 pass the quality filter
in `scripts/select_plans.py`. The 40 committed plans are:

- the best match in all 3,683 for every building and grid layout, so matching against the subset gives the same answer as matching against the whole dataset;
- the three hand-checked parser fixtures;
- a spread over area and aspect bins.

`manifest.json` records why each plan was kept.

**Matching and placing.** Spec 4.5 matches one plan to the whole story area, but these are
apartment buildings with several flats per floor (4950 California St has 12 units on 3 stories).
One 85 m² flat stretched across its 339 m² story would have rooms about four times too large and
far too few walls per square metre. So, as an extension of the spec:

- **Units per floor:** k = round(units ÷ stories), capped at 8.
- **Layout search:** every columns × rows = k layout of the footprint rectangle is tried. The plan with the closest area to (story area ÷ k) and the closest aspect to the cell is chosen, scoring |ln(area ratio)| + |ln(aspect ratio)|.
- **Placement:** each unit is scaled uniformly to fit its cell and mirrored across party walls. Wall thickness is not scaled.

All 8 matches score ≤ 0.021 and are scaled by ×0.76-1.24.

**Ground floor of listed soft-story buildings** (`typology:garage_ground_floor`):

- full back and side walls;
- a street wall that is 80% open (two piers of 10% at the corners);
- one 2.5 × 5.0 m stair core at the back;
- the matched plan's median exterior and interior wall thicknesses.

The stair-core size is an assumption, recorded in the plan's description.

**Per-story numbers.**

- `wall_length_x_m` and `wall_length_y_m`: a wall at angle t adds net length × |cos t| to x and × |sin t| to y.
- `wall_density_*` = Σ (net length × thickness) ÷ story floor area.
- `openings_front_ratio`: 0.8 on garage floors, `null` elsewhere (not measured).

The resulting ground-to-upper density ratios are 0.21 to 0.52 for the five listed buildings and 1.0
for the others. The unretrofitted hero's 0.31 lands on the spec's own 0.3 fallback.

## Ground motions (spec 5.6)

`aftershock_pipeline/ground_motions.py` (Python, not `convert_gm.ts`):

- Downloads the CSMIP Volume 2 record from CESMD. CESMD requires a registered e-mail; it is read from `CESMD_EMAIL` and never written to disk or into a file.
- Parses the 8F10 blocks and checks the parsed peak against the header's "Peak acceleration" to within 1%.
- Converts to g (980.665 cm/s²) and keeps the horizontal component with the larger peak.
- Trims to 1 s before 0.1% to 3 s after 99.5% of the Arias intensity, capped at 40 s (the engine's budget), with 0.5 s cosine tapers.

| File | Event | Station | Peak | Kept |
| --- | --- | --- | --- | --- |
| `lomaprieta1989_ce58222_090` | 1989 Loma Prieta M6.9 | San Francisco - Presidio, CSMIP 58222, Vs30 594 m/s (C), 98 km from the epicentre | 0.199 g | 0-32.5 s of 40 s, 99.65% of Arias intensity |
| `northridge1994_ce24763_360` | 1994 Northridge M6.7 | Sylmar - County Hospital Parking Lot (CSMIP 24514 in the 1994 header, CESMD station 24763), Vs30 430 m/s (C), 1.9 km from the rupture | 0.843 g | 0.2-22.0 s of 60 s, 99.65% |
| `southnapa2014_ce68150_090` | 2014 South Napa M6.0 | Napa - Napa College, CSMIP 68150, Vs30 300 m/s (D), 4.5 km from the rupture | 0.369 g | 25.7-57.0 s of 119 s, 99.60% |

Station and distance values are from CESMD's record metadata. Data: California Strong Motion
Instrumentation Program, California Geological Survey, distributed by CESMD.
