# Neglectedness: what exists and what is missing

Checked: December 12-13, 2026 (search-level review, not exhaustive). We do not claim that no similar tool exists.

| Approach | What it does | What it does not do | Source IDs |
|---|---|---|---|
| FEMA P-154 Rapid Visual Screening | Trained screeners score visible attributes (building type, irregularity, pounding) and rank buildings for engineering review. ROVER digitizes the form. | Needs trained people on site; no 3D model, no dynamic simulation. | S7, S8, S9 |
| Street-view deep learning for soft stories (Yu et al.) | Classifies or segments soft-story buildings from street-view images at regional scale. | Works on a single 2D image; no phone-captured 3D, no per-floor measurement, no dynamic response, no physical test (as far as the excerpts show). | S10, S11 |
| Post-earthquake assessment (UN-Habitat, ATC-20 style) | Inspects buildings after the damage. | Reactive; happens after failure. | S4 |
| City retrofit programs (e.g., San Francisco) | Mandate soft-story retrofits from a known list. | Depend on an existing inventory; lead only, unverified by us. | Section D of sources.md |
| Licensed lab testing (Turkiye) | Core sampling to officially label a building risky. | Slow and costly per building; lead only, unverified by us. | Section D of sources.md |

## AFTERSHOCK's claimed distinction (to be backed by what we build)

1. Phone video to metrically scaled 3D model (VGGT plus a printed marker).
2. Per-floor wall share measured from lifted 2D labels.
3. Simplified floor-by-floor dynamic replay with a recorded earthquake.
4. Planned physical foam-tower check of predicted versus measured response.

Honest overlap: automated soft-story detection already exists in research. Our contribution is the combination and the traceability of each flag to a source frame, not the idea of automating soft-story detection.

## Limits to state in README and docs/limitations.md

- Exterior video only; cannot see concrete quality, rebar, foundations or interior changes.
- Lumped-mass model with assumed masses and stiffness proxies.
- Foam towers show mechanism, not real strength.
- Any San Francisco test would cover mostly wood-frame buildings; accuracy on concrete and masonry is unproven.
- A priority band is not a safety verdict; the tool never says "safe".
