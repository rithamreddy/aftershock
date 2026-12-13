# Neglectedness: what exists and what is missing (blueprint-first version)

Checked: December 12-13, 2026. Not an exhaustive review. We do not claim that no similar tool exists. Source IDs refer to evidence/sources.md.

## Why this problem is overlooked

- Attention follows the disaster, not the building: UN-Habitat's assessments of 23,000+ buildings happened after the shaking (S4).
- More than 70% of the world's population lives in buildings with no seismic provisions (S6).
- GEM researchers describe building stock information as one of the most poorly understood areas of disaster risk management (S7), and many earthquake-prone regions have no accessible risk models (S8).

## Existing approaches

| Approach | What it does | What it does not do | Sources |
|---|---|---|---|
| FEMA P-154 Rapid Visual Screening | Trained screeners score visible attributes and may review drawings; ranks buildings for engineering review. ROVER digitizes the form. | Needs trained people; no automated plan measurement; no dynamic replay. | S10, S11 |
| Wall and column indices (ACI 133 survey) | Relates wall and column area to damage in about 250 RC buildings after 2023 Turkiye earthquakes. | Measured by field survey crews; not an automated screening tool. | S12 |
| Computer-vision floor-plan analysis | Extracts structural elements and metrics from plans for seismic assessment (Melbourne, 2026). | Not shown to us as a resident-facing tool with replay or physical validation (record only; not read in full). | S13 |
| Student pipeline for scanned structural drawings | Detects columns and walls and computes the Hassan Index. | Weak wall detection; overestimated the index on all 3 test drawings; author calls it assisted only. | S14 |
| Street-view soft-story detection | Flags soft stories from 2D street images at regional scale. | Needs no plans but classifies only a single 2D image; no per-floor measurement or dynamics. | S15 |
| Post-earthquake assessment | Inspects buildings after damage. | Reactive. | S4 |

## AFTERSHOCK's claimed distinction (to be backed by what we build)

1. A plan-first pipeline with a human-confirmation step for every extracted wall and column.
2. Per-floor wall and column measurement tied to published indices (S12) and FEMA geometry rules (S10).
3. A floor-by-floor dynamic replay with a recorded earthquake and hypothetical retrofit what-ifs.
4. A planned foam-tower shake-table check, with plans drawn by the team.
5. An optional phone scan comparing the plan with the building as built.

Honest overlap: plan reading for seismic screening is already being researched (S13, S14). Our contribution is the combination, the confirmation step, and the planned physical test, not the idea of reading plans.

## Limits to carry into README and docs/limitations.md

- A plan shows intent, not construction (S10 shows a real example of a wall drawn but not built).
- Plans may not exist for many vulnerable buildings.
- Plan parsing can misread drawings, and errors may understate risk (S14), so every element is confirmed by a person.
- Cannot see concrete quality, rebar or foundations; lumped-mass model uses assumed masses and stiffness.
- Foam towers show mechanism, not real strength.
- Priority band only; the tool never says "safe".
