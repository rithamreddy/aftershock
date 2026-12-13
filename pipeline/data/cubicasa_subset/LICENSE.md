# CubiCasa5K subset: license and attribution

The `*/model.svg` files in this folder are unmodified copies of 40 floor-plan annotations from
**CubiCasa5K** (`cubicasa5k.zip`, Zenodo record 2613548, https://zenodo.org/records/2613548,
MD5 `0ce0b203d1e3c125b51087b219bd23b9`, retrieved 2026-12-12).

> Ahti Kalervo, Juha Ylioinas, Markus Häikiö, Antti Karhu, Juho Kannala.
> "CubiCasa5K: A Dataset and an Improved Multi-Task Model for Floorplan Image Analysis."
> Scandinavian Conference on Image Analysis (SCIA), 2019.

License: **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)**,
https://creativecommons.org/licenses/by-nc-sa/4.0/ (the license Zenodo lists for the record).

What this means for AFTERSHOCK:

- **Attribution:** credit the dataset as above wherever plans or values derived from them are shown.
- **NonCommercial:** no commercial use of these files or anything derived from them.
- **ShareAlike:** the wall layouts and wall statistics in `apps/web/data/buildings/*.json`
  (`fields.floor_plans`) are adaptations of these plans and are shared under the same license.

`manifest.json` lists each plan's original path inside the zip and why it was selected
(`pipeline/scripts/select_plans.py`). The plans are Finnish apartments; they stand in for
San Francisco layouts and are labelled `representative` everywhere they are used.
