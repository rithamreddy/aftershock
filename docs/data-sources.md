# Data source register

Inspected on 2026-12-12. Exact query URLs, original retrieval timestamps, and SHA-256 hashes are retained in generated `sources.*.queries` and `manifest.json`. Cache reads preserve original retrieval times. Data freshness and retrieval time are different; `data_as_of` remains in cached raw rows.

| Source | Official endpoint / ID | Fields used | License / status |
| --- | --- | --- | --- |
| Assessor Historical Secured Property Tax Rolls | https://data.sfgov.org/d/wv5m-vpq2 | latest `closed_roll_year`, `block`, `lot`, `property_location`, `year_property_built`, `number_of_stories`, `number_of_units`, `use_definition`, `construction_type`, `property_area` | DataSF metadata; integrated |
| Soft-Story Properties | https://data.sfgov.org/d/beah-shgi | `block`, `lot`, `address`, `tier`, `status` | PDDL; integrated |
| Building Permits (legacy) | https://data.sfgov.org/d/i98e-djp9 | `block`, `lot`, `permit_number`, `permit_type_definition`, `description`, `status`, `filed_date`, `completed_date` | PDDL; integrated |
| PermitSF Permitting Data | https://data.sfgov.org/d/tyz3-vt28 | `parcel_number`, `recordno`, `recordtype`, `description`, `status_detail`, `submitted_date`, `completed_date`, `url` | PDDL; integrated |
| Building Footprints | https://data.sfgov.org/d/ynuv-fyni | `mblr`, `shape`, `hgt_median_m` | PDDL; integrated, ambiguous parcel matches rejected |
| Property class dictionary | https://data.sfgov.org/d/pa56-ek2h | Reference for property use; NOT construction material codes | Reference only |
| Parcel GIS | https://sfplanninggis.org/pim/help.html | Parcel boundaries / identity | Connector pending |
| USGS Vs30 | https://earthquake.usgs.gov/data/vs30/ | Regional modeled Vs30 at centroid | Connector pending; not a measured site investigation |
| CGS Seismic Hazard Zones | https://www.conservation.ca.gov/cgs/geohazards/seismic-hazard-zoning | Liquefaction and landslide zones, plus coverage | Connector pending; no coverage must remain unknown |
| USGS faults | https://www.usgs.gov/programs/earthquake-hazards/faults | Named fault geometries | Connector pending; downloaded extent must contain nearest-fault search |
| CubiCasa5K | https://zenodo.org/records/2613548 | Annotated wall polygons | CC BY-NC-SA 4.0 confirmed from Zenodo API on 2026-12-12; spec omits ShareAlike; no assets redistributed |
| CESMD | https://www.strongmotioncenter.org/ | Corrected acceleration components | Record acquisition and reuse terms pending |

## Join and interpretation rules

Socrata metadata and query responses are cached independently. Latest assessor roll is selected globally; an older property record is not silently substituted. An exact single assessor record is required. Soft-story lots can be padded or unpadded; conflicting statuses fail. Footprint `mblr` includes `SF` before block+lot. Multiple footprint rows are not silently merged or reduced to the largest building. LiDAR median height is explicitly labeled as such.

Both permit systems are queried. Source failures abort compilation; only successful empty results mean not found. All keyword matches retain their source identity. The matching expressions and code/year/site thresholds implement `.plans/spec.md` §4.4, not an independently validated engineering classification. Cancelled permits do not establish completion. Program status is preserved verbatim. `none_found` does not mean no retrofit exists.

Area conversion is ft² × 0.092903 (§4.4.7). Missing height may use stories × 3 m with default provenance (§4.4.6). Unknown construction codes stay unknown. Hazard layers and representative floor plans are not replaced with invented values. A class-D assessor code must not be confused with site class D or a permit construction type.

## Source quality

Official origin is not a guarantee of complete or error-free data. Administrative records may conflict, lag actual work, or describe parcel-wide rather than building-specific characteristics. The compiler exposes these limits and rejects unresolved release inputs. Source fingerprints establish which payload was used; they do not establish its engineering accuracy.
