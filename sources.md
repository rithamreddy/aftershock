# Sources

Background research behind AfterShock, and the claim each source supports.
Checked December 12–13, 2026. Re-check any figure before quoting it publicly.

## 1. Why it matters

| ID | Source | Org / date | Claim supported |
| --- | --- | --- | --- |
| I1 | [Earthquake Outlook for the San Francisco Bay Region 2014–2043](https://pubs.usgs.gov/fs/2016/3020/), Fact Sheet 2016-3020 | USGS, 2016 | 72% chance of at least one M6.7+ earthquake in the Bay Area between 2014 and 2043; 98% for M6.0+, 51% for M7.0+, 20% for M7.5+ |
| I2 | [The HayWired Earthquake Scenario: Engineering Implications](https://pubs.usgs.gov/publication/sir20175013v2), SIR 2017-5013 | USGS, 2018 | An M7.0 Hayward fault earthquake: about 800 deaths and 16,000 nonfatal injuries from shaking alone, and over $82 billion in property and direct business losses |
| I3 | [HayWired scenario overview](https://pubs.usgs.gov/publication/sir20175013) and [Fact Sheet 2018-3016](https://pubs.usgs.gov/fs/2018/3016/) | USGS, 2018 | Scenario context and its three volumes (hazards, engineering, societal consequences) |
| I4 | San Francisco Earthquake Safety and Emergency Response (ESER) General Obligation Bond, 2020 disclosure | City and County of San Francisco, 2020 | Nearly 5,000 soft-story buildings housing over 111,000 residents |
| I5 | [Natural Hazard Mitigation Saves, 2019 Report](https://nibs.org/wp-content/uploads/2025/04/mitigationsaves2019_complete.pdf) | National Institute of Building Sciences, 2019 | Mitigation saves up to $13 for every $1 invested |
| I6 | [Casualty study of the 1994 Northridge earthquake](https://www.iitk.ac.in/nicee/wcee/article/11_979.PDF) | 11th World Conference on Earthquake Engineering, 1996 | 16 people died in one three-story apartment building whose ground floor was a parking garage; those were 16 of the 22 deaths caused by structural failure |
| I7 | [CAPSS: Earthquake loss estimates for San Francisco](https://www.sparisk.com/pubs/Porter-2009-CAPSS-Loss.pdf) | Community Action Plan for Seismic Safety (K. Porter), 2009 | Behavior of San Francisco's soft-story wood buildings in 1989 (Marina District) and in future scenarios |
| I8 | [Overview of the HayWired Scenario Societal-Consequences Volume](https://pubs.usgs.gov/sir/2017/5013/vol3/r/sir20175013r.pdf) | USGS (A. M. Wein), 2021 | How a Hayward fault earthquake would affect housing, displacement and recovery |
| I9 | [Analysis of Communities at Risk in the HayWired Scenario](https://jointventure.org/images/stories/pdf/LJohnson.pdf) | L. A. Johnson | 77,000–152,000 households displaced in the scenario |
| I10 | [M6.9 October 17, 1989 Loma Prieta Earthquake](https://www.usgs.gov/programs/earthquake-hazards/science/m-69-october-17-1989-loma-prieta-earthquake) | USGS | 63 deaths, 3,757 injuries and about $6 billion in property damage; the strongest Bay Area earthquake since 1906 |
| I11 | [M6.0 August 24, 2014 South Napa, California](https://www.usgs.gov/programs/earthquake-hazards/science/m60-south-napa-california-earthquake-august-24-2014) | USGS | The most recent damaging Bay Area earthquake, one of the three records the engine uses |

## 2. Why it is neglected

| ID | Tool or rule | Source | What it covers | Where it stops |
| --- | --- | --- | --- | --- |
| N1 | USGS forecast | I1 | The whole Bay Area | One probability for a whole region |
| N2 | FEMA Hazus | [Hazus 6.1 Earthquake Model Technical Manual](https://www.fema.gov/sites/default/files/documents/fema_hazus-earthquake-model-technical-manual-6-1.pdf), FEMA, July 2024 | Losses for census blocks and tracts | Never models one building |
| N3 | FEMA P-154 rapid visual screening | FEMA P-154, *Rapid Visual Screening of Buildings for Potential Seismic Hazards*, 3rd ed., 2015 | A score for one building | Needs a trained screener on the sidewalk, one visit at a time |
| N4 | San Francisco mandatory soft-story program | SF Building Code ch. 5E; [Earthquake Safety Implementation Program](https://www.sf.gov/earthquake-safety-implementation-program-esip); [Soft-Story Properties dataset](https://data.sf.gov/d/beah-shgi) | Wood frame, 3+ stories, 5+ units, built before 1978 | A building that misses any one of the four criteria is outside the law |
| N5 | San Francisco concrete building screening program | [DBI Concrete Building Screening Program](https://www.sf.gov/dbi-concrete-building-screening-program), sf.gov | Older concrete buildings: a screening form, due 2027 | Screening only; it does not require retrofits |
| N6 | Requesting a building's plans | sf.gov, [Apply to get copies of official building plans](https://www.sf.gov/step-by-step--apply-get-copies-official-building-plans) , [Documents you need](https://www.sf.gov/information--documents-you-need-request-official-building-plans) and [Request public building records](https://www.sf.gov/requestbuildingrecords) | The building's actual drawings | $152 per plan set, $10.98 per design professional contacted, a notarized owner affidavit, an in-person visit to DBI, and up to 30 days |
| N7 | Earthquake insurance | California Earthquake Authority, *2024 Market Conditions*; [CA Dept. of Insurance residential earthquake coverage study](https://www.insurance.ca.gov/0400-news/0200-studies-reports/0300-earthquake-study/) | Who carries earthquake coverage | 12.48% of insured California residential policies include earthquake coverage, so about 87% do not (homeowners 14.94%, renters 12.73%, condo owners 14.15%) |

## 3. Engineering standards and references

| ID | Source | Org / date | Used for |
| --- | --- | --- | --- |
| E1 | [FEMA P-154, *Rapid Visual Screening of Buildings for Potential Seismic Hazards: A Handbook*, 3rd ed.](https://www.hsdl.org/document/839038) | FEMA, 2015 | Level 1 screening score, modifiers, seismicity regions |
| E2 | [Hazus 6.1 Earthquake Model Technical Manual](https://www.fema.gov/sites/default/files/documents/fema_hazus-earthquake-model-technical-manual-6-1.pdf) | FEMA, July 2024 | Building types, drift thresholds for damage states, fragility curves |
| E3 | ASCE 7, *Minimum Design Loads for Buildings and Other Structures*, Table 12.8-2 (as quoted in FEMA P-751) | ASCE / FEMA | Approximate fundamental period |
| E4 | [FEMA P-750, *NEHRP Recommended Seismic Provisions*](https://www.fema.gov/node/nehrp-recommended-seismic-provisions-new-buildings-and-other-structures), Part 1 Table 11.8-1 | FEMA, 2009 | Site amplification factors |
| E5 | ASCE 41, *Seismic Evaluation and Retrofit of Existing Buildings* | ASCE | Tier 1 checklist; BSE-2N design values |
| E6 | A. K. Chopra, *Dynamics of Structures* | Pearson | Newmark time integration for multi-story buildings |
| E7 | [Center for Engineering Strong Motion Data (CESMD)](https://www.strongmotioncenter.org/) | USGS / CGS | Recorded ground motions: Loma Prieta 1989, Northridge 1994, South Napa 2014 |
| E8 | [FEMA P-807, *Seismic Evaluation and Retrofit of Multi-Unit Wood-Frame Buildings With Weak First Stories*](https://atcouncil.org/files/FEMA%20P-807Indexed.pdf) | FEMA / ATC, 2012 | How weak first stories in wood apartment buildings fail, and how retrofits target them |
| E9 | [FEMA P-807-1, *Guidance and Recommendations for Soft, Weak, or Open-Front Buildings*](https://femap8071.atcouncil.org/?view=article&id=1:home&catid=2) | FEMA / ATC | Current understanding of soft, weak and open-front buildings |
| E10 | [Hazus 6.1 Inventory Technical Manual](https://www.fema.gov/sites/default/files/documents/fema_hazus-inventory-technical-manual-6.1.pdf) | FEMA, 2024 | How Hazus classifies building types and occupancy |

## 4. Data sources

| Dataset | Access | Used for | License |
| --- | --- | --- | --- |
| Assessor Historical Secured Property Tax Rolls | DataSF [`wv5m-vpq2`](https://data.sf.gov/d/wv5m-vpq2), latest roll year | Year built, stories, units, use, construction class, floor area | ODC PDDL |
| Soft-Story Properties | DataSF [`beah-shgi`](https://data.sf.gov/d/beah-shgi) | Listed or not, tier, compliance status | ODC PDDL |
| Building Permits (legacy DBI) and PermitSF | DataSF [`i98e-djp9`](https://data.sf.gov/d/i98e-djp9), [`tyz3-vt28`](https://data.sf.gov/d/tyz3-vt28) | Seismic and retrofit permits, with status and dates | ODC PDDL |
| Building Footprints (2010 LiDAR) | DataSF [`ynuv-fyni`](https://data.sf.gov/d/ynuv-fyni) | Footprint polygon, median roof height | ODC PDDL |
| Streets, active and retired | DataSF [`3psu-pn9h`](https://data.sf.gov/d/3psu-pn9h) | Which side of the footprint faces the street | ODC PDDL |
| DBI Complaints | DataSF [`gm2e-bten`](https://data.sf.gov/d/gm2e-bten) | Complaint history, shown on the report for context only, not scored | ODC PDDL |
| DBI Notices of Violation | DataSF [`nbtm-fbw5`](https://data.sf.gov/d/nbtm-fbw5) | Violation history, shown for context only, not scored | ODC PDDL |
| USGS California Vs30 map, Thompson (2018) v2.0, 2022 release | doi:[10.5066/F7JQ108S](https://doi.org/10.5066/F7JQ108S), via the CGS ImageServer | Shear-wave velocity, giving the site class | Public domain |
| CGS Seismic Hazard Zones | CGS ArcGIS services | Liquefaction and landslide zones | Public |
| USGS 2023 NSHM fault sections, Hatem et al. (2022) | doi:[10.5066/P9W63WOZ](https://doi.org/10.5066/P9W63WOZ) | Nearest fault, distance, slip rate | Public domain |
| USGS Seismic Design Web Service (ASCE 41-13, BSE-2N, Site Class B) | `earthquake.usgs.gov/ws/designmaps/asce41-13.json` | S_S and S_1, used for the P-154 seismicity region and the target shaking | Public domain |
| CubiCasa5K floor plans, Kalervo et al. (2019) | [Zenodo 2613548](https://zenodo.org/records/2613548), 40 plans in `pipeline/data/cubicasa_subset/` | Wall density per story (representative plans) | CC BY-NC-SA 4.0 |
| Strong-motion records | [CESMD](https://www.strongmotioncenter.org/) | The three recorded earthquakes in [section 4.2](#42-ground-motion) | Public |

## 5. Prior work

### Screening methods

| ID | Source | Org / date | What we took from it |
| --- | --- | --- | --- |
| P1 | [FEMA P-154 Level 1 and Level 2 forms (exhibit copy)](https://www.humboldt.edu/sites/default/files/strategic-business-services/2025-03/rfp-pw25-1-exhibit-o2-seismic-review-addition-1.pdf) | Humboldt State RFP exhibit, 2025 | The soft-story rule (lateral system under 50% of the story above) and the form's structure |
| P2 | [FEMA 154 and ROVER workshop slides](http://cusec.org/documents/workshops/cusec/2013/2013.08.22_FEMA154_SSR_Memphis.pdf) | FEMA via CUSEC, 2013 | How rapid visual screening is done in the field, and how ROVER digitized the paper form |
| P3 | [Quantitative evaluation of damage to RC buildings in the 2023 southeast Türkiye earthquakes](https://doi.org/10.1177/87552930231211208) | Pujol et al., *Earthquake Spectra* 40, 2024 | Wall and column density at the critical floor as a damage indicator, the idea behind our wall-density stiffness scaling |

### Computer vision and AI approaches

| ID | Source | Org / date | Takeaway |
| --- | --- | --- | --- |
| P4 | [Computer vision floor-plan analysis for seismic assessment](https://findanexpert.unimelb.edu.au/scholarlywork/2376034-computer%20vision-based%20floor%20plan%20analysis%20for%20automated%20structural%20optimisation%20and%20seismic%20assessment%20of%20buildings) | Univ. of Melbourne, 2026 | Floor plans can drive seismic assessment |
| P5 | [Computer vision for seismic screening from structural drawings](https://blaketolmie.github.io/projects/structural-drawing-interpretation.html) | B. Tolmie | Column detection worked (precision 0.91), but wall detection did not (0.54) and overestimated the index on every test drawing. We chose parsed vector plans over image detection for that reason |
| P6 | [Rapid visual screening of soft-story buildings from street-view images](https://link.springer.com/article/10.1007/s11803-020-0598-2) | *Earthq. Eng. Eng. Vib.*, 2020 | Street View can spot soft stories at scale. The report shows the building's Street View image so a person can check it |
| P7 | [VGGT: Visual Geometry Grounded Transformer](https://arxiv.org/abs/2503.11651) | Wang et al., CVPR 2025 | 3D reconstruction from photos. Considered for an as-built check; not used |

### Global context

| ID | Source | Org / date | Claim |
| --- | --- | --- | --- |
| G1 | [M7.7 Mandalay, Myanmar earthquake impact page](https://earthquake.usgs.gov/earthquakes/eventpage/us7000pn9s/impact) | USGS, 2025 | At least 3,791 killed; 55,000 homes and 2,500 schools damaged or destroyed |
| G2 | [GRADE Report: Myanmar Earthquake](https://documents1.worldbank.org/curated/en/099050525010539325/pdf/P507337-f483c42a-89b3-42c3-939e-d7e93126d55b.pdf) | World Bank, 2025 | About US$10.97B direct damage, 45% of it residential |
| G3 | [Global Exposure Model documentation](https://docs.openquake.org/global_risk_model/exposure.html) | GEM Foundation | About half the world's population lives with moderate to high seismic hazard |
| G4 | [Exposure data development for the Global Earthquake Model](https://www.iitk.ac.in/nicee/wcee/article/WCEE2012_5057.pdf) | GEM, WCEE 2012 | Building stock is one of the least understood parts of disaster risk |
| G5 | [Global building exposure model for earthquake risk assessment](https://journals.sagepub.com/doi/abs/10.1177/87552930231194048) | Yepes-Estrada et al., *Earthquake Spectra*, 2023 | Exposure models are stitched together from national statistics and local data |
