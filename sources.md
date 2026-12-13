# Evidence: Sources and the claims each supports

Checked: December 12-13, 2026. Verification level: **excerpt** = read the search-result excerpt only (not the full document); **lead** = named in our build spec, not verified by us. Re-check any figure before quoting it in the demo or README.

## A. The problem (Myanmar earthquake, March 28, 2025)

| ID | Source | Org / date | URL | Type | Claim supported | Verification |
|---|---|---|---|---|---|---|
| S1 | M 7.7 - 2025 Mandalay, Burma (Myanmar) Earthquake, impact page | USGS, 2025 | https://earthquake.usgs.gov/earthquakes/eventpage/us7000pn9s/impact | Government | At least 3,791 deaths; about 55,000 homes damaged or destroyed | excerpt |
| S2 | M7.7 Mandalay, Burma (Myanmar) Earthquake | USGS, 2025-04-03 | https://www.usgs.gov/news/featured-story/m77-mandalay-burma-myanmar-earthquake | Government | Event summary: shallow M7.7 near Mandalay | excerpt |
| S3 | Global Rapid Post-Disaster Damage Estimation (GRADE) Report: Myanmar Earthquake | World Bank, 2025 | https://documents1.worldbank.org/curated/en/099050525010539325/pdf/P507337-f483c42a-89b3-42c3-939e-d7e93126d55b.pdf | Agency report | About US$10.97B direct damage; residential buildings the largest share (45%) | excerpt |
| S4 | Post Earthquake Building Damage Assessment Report (March-June 2025) | UN-Habitat Myanmar, 2025 | https://unhabitatmyanmar.org/wp-content/uploads/2025/09/Post-Disaster-Rapid-Damage-Assessment-PDRA-Report_UN-Habitat-Myanmar.pdf | NGO report | Post-quake assessments expanded to 23,000+ buildings; inspection happened after the shaking | excerpt |
| S5 | Building Damage Assessment of the March 2025 Myanmar Earthquake | UNU-INWEH, 2025-06-16 | https://unu.edu/inweh/collection/building-damage-assessment-march-2025-myanmar-earthquake | Research brief | Damage linked partly to weak planning and building-code enforcement | excerpt |
| S6 | Earthquake compounds Myanmar's humanitarian crisis as the death toll passes 2,000 | Associated Press, 2025-03-31 | https://apnews.com/ee151c1f08d1dd36c3cc01c3c83fa870 | News | Early report of the Mandalay preschool collapse (50 children, two teachers), a UN-sourced early figure | excerpt; re-check before using |

## B. Existing screening methods

| ID | Source | Org / date | URL | Type | Claim supported | Verification |
|---|---|---|---|---|---|---|
| S7 | FEMA 154: Rapid Visual Screening of Buildings for Potential Seismic Hazards (workshop slides) | FEMA via CUSEC, 2013-08-22 | http://cusec.org/documents/workshops/cusec/2013/2013.08.22_FEMA154_SSR_Memphis.pdf | Government training | RVS identifies, inventories and ranks potentially hazardous buildings; ROVER digitizes the paper process | excerpt |
| S8 | RVS of Buildings for Potential Seismic Hazards: A Handbook | FEMA P-154, HSDL listing | https://www.hsdl.org/document/38170 | Government | RVS is a preliminary phase before detailed engineering evaluation | excerpt |
| S9 | FEMA P-154 Level 1 form (exhibit copy) | Humboldt State RFP exhibit, 2025 | https://www.humboldt.edu/sites/default/files/strategic-business-services/2025-03/rfp-pw25-1-exhibit-o2-seismic-review-addition-1.pdf | Form copy | Level 1 form includes pounding/adjacency and other visible hazards | excerpt |

## C. Existing AI / computer-vision work

| ID | Source | Org / date | URL | Type | Claim supported | Verification |
|---|---|---|---|---|---|---|
| S10 | Rapid visual screening of soft-story buildings from street view images using deep learning classification | Earthquake Engineering and Engineering Vibration, 2020-10-19 | https://link.springer.com/article/10.1007/s11803-020-0598-2 | Peer-reviewed | Deep learning flags soft-story buildings from street-view images at regional scale | excerpt |
| S11 | Instance segmentation of soft-story buildings from street-view images | Univ. of Michigan (Yu group) / EESD, 2022 | https://web.eecs.umich.edu/~stellayu/publication/doc/2022softstoryEESD.pdf | Peer-reviewed | Instance-segmentation approach; 79.5% mAP on about 1,000 images. Confirm author list on the PDF | excerpt |
| S12 | VGGT: Visual Geometry Grounded Transformer | Wang et al., CVPR 2025 | https://arxiv.org/abs/2503.11651 (DOI 10.1109/CVPR52734.2025.00499) | Peer-reviewed | Feed-forward camera poses, depth and point maps from images | excerpt |

## D. Leads from the build spec (not verified; keep out of public claims until checked)

- Fortune/AP and AFP via The Star: Myanmar toll and preschool figures.
- The Irrawaddy: Mandalay one year on.
- Daily Sabah: about 6 million risky buildings in Turkiye; core-sampling requirement for an official "risky" label.
- Pujol et al. 2024, Earthquake Spectra: ACI 133 Turkiye 2023 survey of about 250 RC buildings (wall and column indices).
- San Francisco mandatory soft-story retrofit program (sfgov.org, data.sfgov.org); the 5,000+ building list.
- Mapillary API (street-level photos); OpenStreetMap footprints.
- ASCE 7 approximate-period formula; FEMA Hazus damage-state tables; 1940 El Centro and 2023 Kahramanmaras ground-motion records (PEER / AFAD).

## E. Our interpretation (not established findings)

- First-pass phone screening could shorten the path to an engineer's inspection in places with no inventory.
- Floor-level wall share is a usable proxy for story stiffness (to be tested).
- Foam-tower results, if collected, show mechanism only, not real-building strength.
