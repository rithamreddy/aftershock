# Evidence: Sources and the claims each supports (blueprint-first version)

Checked: December 12-13, 2026. Re-check any figure before quoting it publicly.

## A. The problem (Myanmar earthquake, March 28, 2025)

| ID | Source | Org / date | URL | Type | Claim supported |
| --- | --- | --- | --- | --- | --- |
| S1 | M 7.7 - 2025 Mandalay, Burma (Myanmar) Earthquake, impact page | USGS, 2025 | https://earthquake.usgs.gov/earthquakes/eventpage/us7000pn9s/impact | Government | At least 3,791 killed; 55,000 homes and 2,500 schools damaged or destroyed |
| S2 | Earthquake compounds Myanmar's humanitarian crisis as the death toll passes 2,000 | AP (D. Rising), 2025-04-01 | https://apnews.com/ee151c1f08d1dd36c3cc01c3c83fa870 | News | UN-reported preschool classroom collapse (50 children, two teachers); 10,000+ buildings collapsed or severely damaged |
| S3 | GRADE Report: Myanmar Earthquake | World Bank, 2025 | https://documents1.worldbank.org/curated/en/099050525010539325/pdf/P507337-f483c42a-89b3-42c3-939e-d7e93126d55b.pdf | Agency report | About US$10.97B direct damage; residential 45% |
| S4 | Post Earthquake Building Damage Assessment Report | UN-Habitat Myanmar, 2025 | https://unhabitatmyanmar.org/wp-content/uploads/2025/09/Post-Disaster-Rapid-Damage-Assessment-PDRA-Report_UN-Habitat-Myanmar.pdf | NGO report | 23,000+ buildings assessed after the shaking |
| S5 | Building Damage Assessment of the March 2025 Myanmar Earthquake | UNU-INWEH, 2025-06-16 | https://unu.edu/inweh/collection/building-damage-assessment-march-2025-myanmar-earthquake | Research brief | Damage linked partly to weak planning and code enforcement |

## B. The problem is commonly overlooked

| ID | Source | Org / date | URL | Type | Claim supported |
| --- | --- | --- | --- | --- | --- |
| S6 | Global Exposure Model, documentation v2026.0.0 | GEM Foundation / OpenQuake | https://docs.openquake.org/global_risk_model/exposure.html | Technical documentation | About 50% of world population (~4.1B) lives in areas of moderate to high seismic hazard; more than 70% live in buildings with no seismic provisions |
| S7 | Exposure Data Development for the Global Earthquake Model | GEM (WCEE 2012) | https://www.iitk.ac.in/nicee/wcee/article/WCEE2012_5057.pdf | Conference paper | Building stock information is one of the most poorly understood areas of disaster risk management; over half a million earthquake deaths in the preceding decade, mostly in less-developed countries |
| S8 | Global Earthquake Model (overview) | UNISDR / GEM | https://www.unisdr.org/files/11768_AGlobalEarthquakeModel.pdf | Agency document | In many earthquake-prone regions no risk models exist, and where they do they can be inaccessible |
| S9 | Global building exposure model for earthquake risk assessment | Yepes-Estrada et al., Earthquake Spectra, 2023 | https://journals.sagepub.com/doi/abs/10.1177/87552930231194048 | Peer-reviewed | Exposure models are mosaics of regional models built from national statistics and local datasets |

## C. Existing screening methods

| ID | Source | Org / date | URL | Type | Claim supported |
| --- | --- | --- | --- | --- | --- |
| S10 | FEMA P-154 Level 1 and Level 2 form (exhibit copy) | Humboldt State RFP exhibit, 2025 | https://www.humboldt.edu/sites/default/files/strategic-business-services/2025-03/rfp-pw25-1-exhibit-o2-seismic-review-addition-1.pdf | Form copy | "Drawings Reviewed" field; soft-story rule (lateral system under 50% of story above); short-column and pounding (<1.5% of height) rules; example where a wall on the drawings was not built |
| S11 | FEMA 154 + ROVER workshop slides | FEMA via CUSEC, 2013-08-22 | http://cusec.org/documents/workshops/cusec/2013/2013.08.22_FEMA154_SSR_Memphis.pdf | Government training | RVS purpose; ROVER digitizes the paper process |
| S12 | Quantitative evaluation of the damage to RC buildings caused by the 2023 southeast Turkey earthquake sequence | Pujol et al., Earthquake Spectra 40:505-530, 2024 | https://doi.org/10.1177/87552930231211208 | Peer-reviewed | Column index and wall index at the critical floor; nearly 250 RC buildings; data public |

## D. Existing AI / computer-vision work

| ID | Source | Org / date | URL | Type | Claim supported |
| --- | --- | --- | --- | --- | --- |
| S13 | Computer Vision-Based Floor Plan Analysis for Automated Structural Optimisation and Seismic Assessment of Buildings | Univ. of Melbourne, 2026 | https://findanexpert.unimelb.edu.au/scholarlywork/2376034-computer%20vision-based%20floor%20plan%20analysis%20for%20automated%20structural%20optimisation%20and%20seismic%20assessment%20of%20buildings | Research record | OpenCV-based floor-plan analysis for seismic assessment |
| S14 | Computer Vision for Seismic Screening from Structural Drawings | B. Tolmie, COSC428 project | https://blaketolmie.github.io/projects/structural-drawing-interpretation.html | Student project | Column precision 0.912 / recall 0.893; wall 0.535 / 0.440; overestimated the Hassan Index on all 3 test drawings; "assisted measurement tool" |
| S15 | Rapid visual screening of soft-story buildings from street view images using deep learning classification | Earthq. Eng. Eng. Vib., 2020-10-19 | https://link.springer.com/article/10.1007/s11803-020-0598-2 | Peer-reviewed | Street-view soft-story detection at regional scale |
| S16 | VGGT: Visual Geometry Grounded Transformer | Wang et al., CVPR 2025 | https://arxiv.org/abs/2503.11651 | Peer-reviewed | Reconstruction used only for the optional as-built scan check |

## E. Our interpretation (not established findings)

- Floor-level wall and column share from a plan is a usable stiffness proxy (to be tested on foam towers).
- A plan-based first pass can help prioritize buildings where drawings exist but nobody has measured them.
- Foam-tower results, if collected, show mechanism only.
