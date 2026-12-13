# AfterShock: research, sources and the math behind the score

This page lists every source behind AfterShock and every claim it supports. It also shows the full
calculation that turns a San Francisco address into a 0–100 screening score, and the decisions we
made along the way, including the ones we rejected.

Sources were checked December 12–13, 2026. Re-check any figure before quoting it publicly.

The rules we held ourselves to:

- **Every number has a source.** Published values (P-154 modifiers, Hazus drift limits, site factors) were read from the source PDFs, compared against page renders, and stored with a table and page reference in [`apps/web/lib/engine/tables.ts`](apps/web/lib/engine/tables.ts). None was typed from memory.
- **Every input says where it came from.** Each field in a building file is one of four kinds:
  - **documented**: read from a public record;
  - **derived**: computed from records by a stated rule;
  - **representative**: a stand-in, such as a matched floor plan;
  - **default**: a cited typical value.
- **Claims we could not verify were removed.** They are listed in [section 9](#9-claims-we-checked-and-dropped).

Deeper references: [Method](docs/scoring.md) · [Data sources](docs/data-sources.md) · [Validation](docs/validation.md)

## Contents

1. [Why it matters](#1-why-it-matters)
2. [Why it is neglected](#2-why-it-is-neglected)
3. [From an address to a building file](#3-from-an-address-to-a-building-file)
4. [The engine, step by step](#4-the-engine-step-by-step)
5. [Decisions we made, and why](#5-decisions-we-made-and-why)
6. [How we checked it](#6-how-we-checked-it)
7. [Prior work we studied](#7-prior-work-we-studied)
8. [Limits](#8-limits)
9. [Claims we checked and dropped](#9-claims-we-checked-and-dropped)

---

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

## 2. Why it is neglected

The risk is well studied. The individual building is not: each existing tool stops short of the
one address a resident actually lives in.

| ID | Tool or rule | Source | What it covers | Where it stops |
| --- | --- | --- | --- | --- |
| N1 | USGS forecast | I1 | The whole Bay Area | One probability for a whole region |
| N2 | FEMA Hazus | [Hazus 6.1 Earthquake Model Technical Manual](https://www.fema.gov/sites/default/files/documents/fema_hazus-earthquake-model-technical-manual-6-1.pdf), FEMA, July 2024 | Losses for census blocks and tracts | Never models one building |
| N3 | FEMA P-154 rapid visual screening | FEMA P-154, *Rapid Visual Screening of Buildings for Potential Seismic Hazards*, 3rd ed., 2015 | A score for one building | Needs a trained screener on the sidewalk, one visit at a time |
| N4 | San Francisco mandatory soft-story program | SF Building Code ch. 5E; [Soft-Story Properties dataset](https://data.sf.gov/d/beah-shgi) | Wood frame, 3+ stories, 5+ units, built before 1978 | A building that misses any one of the four criteria is outside the law |
| N5 | San Francisco concrete building screening program | sf.gov, Concrete Building Safety Program | Older concrete buildings: a screening form, due 2027 | Screening only; it does not require retrofits |
| N6 | Requesting a building's plans | sf.gov, [Apply to get copies of official building plans](https://www.sf.gov/step-by-step--apply-get-copies-official-building-plans) and [Documents you need](https://www.sf.gov/information--documents-you-need-request-official-building-plans) | The building's actual drawings | $152 per plan set, $10.98 per design professional contacted, a notarized owner affidavit, an in-person visit to DBI, and up to 30 days |
| N7 | Earthquake insurance | California Earthquake Authority, *2024 Market Conditions* (residential data call) | Who carries earthquake coverage | 12.48% of insured California residential policies include earthquake coverage, so about 87% do not (homeowners 14.94%, renters 12.73%, condo owners 14.15%) |

**What AfterShock adds:** any San Francisco address, screened in seconds from public records, with
the breakdown, the inputs and every source linked on the report.

## 3. From an address to a building file

A typed address goes through four steps:

1. **Address to parcel.** The city's Enterprise Addressing System ([`3mea-di5p`](https://data.sf.gov/d/3mea-di5p)) matches the address to a block and lot and gives a map point. See [`services/api/ondemand.py`](services/api/ondemand.py).
2. **Gather the records.** The data pipeline ([`pipeline/aftershock_pipeline`](pipeline/aftershock_pipeline)) pulls the public datasets below for that parcel. The eight sample buildings are prepared ahead of time; any other address is built live. In both cases the result is one building file.
3. **Validate.** The file must pass the JSON schema in [`shared/schema/building.schema.json`](shared/schema/building.schema.json). Every field carries its value, `source_id`, `retrieved_at` and provenance kind.
4. **Score.** The engine ([section 4](#4-the-engine-step-by-step)) runs in the browser.

### Datasets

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

### Derivation rules

All rules are in [`pipeline/aftershock_pipeline/derive.py`](pipeline/aftershock_pipeline/derive.py) and are tested at their boundaries.

- **Retrofit status.**
  - `completed` if the soft-story status says "work complete" or a seismic permit is complete.
  - `in_progress` if a seismic permit is filed, issued, approved or reinstated.
  - `none_found` otherwise.
  - A permit counts as seismic when its description matches `soft.?story|seismic|retrofit|ordinance 66-13|shear wall|moment frame|foundation bolt`.
- **Structural system.** From the assessor construction class:
  - Wood (D) is W1A if listed, or if residential with 3+ stories and 5+ units. Otherwise it is W1 up to 279 m², and W2 above that.
  - Concrete (B) is C1, masonry (C) is URM, and steel (A, S) is S1.
- **Code level.** Built before 1941 is *pre-code*, 1941–1975 *moderate*, after 1975 *high*. A completed retrofit raises it one level.
- **Site class from Vs30.** Above 1500 m/s is A, above 760 B, above 360 C, 180 or more D, otherwise E.
- **Height.** The LiDAR median roof height when available (documented); otherwise stories × 3.0 m (default).

---

## 4. The engine, step by step

The engine code is in [`apps/web/lib/engine/`](apps/web/lib/engine/). A full run takes a median of **6.8 ms** on a laptop, so
the whole calculation happens in the browser while the report loads.

```
building file ─► lumped-mass shear model ─► 3 recorded earthquakes, scaled to the site
              ─► Newmark time integration (Δt = 0.005 s) ─► peak drift per story
              ─► Hazus fragility: P(extensive damage)  ┐
building file ─► FEMA P-154 Level 1 score S            ┴─► 0–100 screening score
```

### 4.1 The building model

The model is a **lumped-mass shear building**: one mass per floor and one spring per story
([`model.ts`](apps/web/lib/engine/model.ts)). It is the standard reduced model for buildings that
deform mostly by story shear, which describes low-rise wood and concrete apartments.

**Mass.** For floor weight $w$ (kPa) and floor area $A$ (m²):

$$m_i = \frac{w \cdot 1000 \cdot A}{9.81}, \qquad m_{\text{roof}} = 0.75\, m$$

**Code period.** The fundamental period comes from ASCE 7 Table 12.8-2 (quoted in FEMA P-751, pp. 4-11, 7-14, 10-52), with $h_n$ in feet:

$$T = C_t \, h_n^{\,x}$$

| System | $C_t$ | $x$ |
| --- | --- | --- |
| Wood and all other systems | 0.02 | 0.75 |
| C1 concrete moment frame | 0.016 | 0.9 |
| S1 steel moment frame | 0.028 | 0.8 |

**Stiffness, step 1: calibrate.** A uniform story stiffness $k$ is chosen so that the model's first
mode matches $T$. For a fixed stiffness profile, $T \propto 1/\sqrt{k}$, so this has an exact
solution. The eigenvalues come from Sturm-sequence bisection on $M^{-1/2} K M^{-1/2}$.

**Stiffness, step 2: soften the weak story.** Each story is then scaled by how much wall it has
compared with the stories above it:

$$k_i = k \cdot \operatorname{clamp}\!\left(\frac{\rho_i}{\rho_{\text{upper}}},\; 0.15,\; 1.0\right)$$

Here $\rho_i$ is the wall density of story $i$'s floor plan in its weaker direction, and
$\rho_{\text{upper}}$ is the median over the upper stories. A garage ground floor has little wall,
so its spring gets weaker, the way the real building does. For the sample building at 4950
California St, the ground-story ratio is 0.31 and the period lengthens from 0.32 s to 0.49 s.

**Damping.** Rayleigh damping, $C = a_0 M + a_1 K$, set to 5% in modes 1 and 2.

**Why mass doesn't change the answer.** Stiffness is calibrated to a period. Multiplying every
mass by $c$ therefore multiplies $k$ by $c$ and leaves the equation of motion unchanged. The
uncited floor weights (wood 1.2, concrete 7.0, URM 9.0 kPa) cannot change a drift or a score, and
a test checks this from 0.8 to 9.0 kPa.

### 4.2 Ground motion

Each building is shaken by three real recorded earthquakes from CESMD:

| Record | Station, component | Recorded peak |
| --- | --- | --- |
| Loma Prieta, 1989 | Presidio (CE58222), 90° | 0.199 g |
| Northridge, 1994 | Sylmar (CE24763), 360° | 0.843 g |
| South Napa, 2014 | Napa College (CE68150), 90° | 0.369 g |

Each parsed peak was checked against the record header to within 1%.

**Target shaking for the site.** The report reads the site's USGS design value $S_S$ (BSE-2N) and
sets the rock peak ground acceleration with the ASCE 7 spectrum's $T = 0$ ordinate:

$$\text{PGA}_{\text{target}} = \operatorname{clamp}(0.4\, S_S,\; 0.1\text{ g},\; 1.2\text{ g})$$

**Site amplification.** That rock value is amplified for the site class with $F_{PGA}$ from FEMA
P-750 (2009) Part 1 Table 11.8-1: A 0.8; B 1.0; C 1.2–1.0; D 1.6–1.0; E 2.5–0.9. Values are
interpolated between columns. The record is then scaled:

$$a_g(t) = \text{accel}_g(t) \cdot 9.81 \cdot \frac{\text{PGA}_{\text{target}} \cdot F_{PGA}}{\text{PGA}_{\text{record}}}$$

### 4.3 Solving the motion

The equation of motion for the stack of floors, with $\iota$ a vector of ones:

$$M\ddot{u} + C\dot{u} + Ku = -M\iota\, a_g(t)$$

It is solved with **Newmark's average-acceleration method** ($\gamma = \tfrac12$, $\beta = \tfrac14$),
in incremental form (Chopra, *Dynamics of Structures*), at $\Delta t = 0.005$ s
([`newmark.ts`](apps/web/lib/engine/newmark.ts)). This method is unconditionally stable and has no
numerical damping.

For a shear building, $K$, $C$ and the effective stiffness are all tridiagonal:

$$\hat{K} = K + \frac{\gamma}{\beta \Delta t} C + \frac{1}{\beta \Delta t^2} M$$

$\hat{K}$ is factored once ($LDL^\top$), so each time step costs $O(n)$ in the number of stories.

The output is the **interstory drift ratio** of each story, tracked at every 0.005 s step:

$$\theta_i = \frac{\max_t \lvert u_i(t) - u_{i-1}(t) \rvert}{h_i}$$

### 4.4 Damage: Hazus fragility

The chance that story $i$ reaches damage state $ds$ or worse is a lognormal fragility curve
([`fragility.ts`](apps/web/lib/engine/fragility.ts)):

$$P(DS \ge ds \mid \theta) = \Phi\!\left(\frac{\ln(\theta / \theta_{ds})}{\beta}\right), \qquad \beta = 0.6$$

$\theta_{ds}$ are the Hazus 6.1 Technical Manual drift ratios at each damage-state threshold, chosen
by building type and code level (Tables 5-19 to 5-22). For example:

| Type, code level | Slight | Moderate | Extensive | Complete | Source |
| --- | --- | --- | --- | --- | --- |
| W1, Pre-Code | 0.0032 | 0.0079 | 0.0245 | 0.060 | Table 5-22, p. 5-50 |
| W1, Moderate-Code | 0.004 | 0.0099 | 0.0306 | 0.075 | Table 5-20, p. 5-47 |
| C1M, Pre-Code | 0.0027 | 0.0043 | 0.0107 | 0.0267 | Table 5-22, p. 5-51 |

The engine keeps the story with the highest chance of extensive damage:

$$P_{\text{ext}} = \max_i \; P(DS \ge \text{extensive} \mid \theta_i)$$

$\beta = 0.6$ is a simplification. Hazus 6.1 (p. 5-42) builds its $\beta$ from $\beta_M = 0.4$ and
$\beta_C = 0.25$–$0.30$, plus variability in demand.

### 4.5 FEMA P-154 rapid screening

The second half of the score is the FEMA P-154 (3rd ed., 2015) Level 1 score, computed from the
records instead of a sidewalk visit ([`p154.ts`](apps/web/lib/engine/p154.ts)):

$$S = \max\!\left(S_{\text{basic}} + \sum \text{modifiers},\; S_{\min}\right)$$

We use only the modifiers the records can decide:

| Modifier | When it applies | Source |
| --- | --- | --- |
| Severe vertical irregularity | On the soft-story list and not retrofitted | P-154 form |
| Pre-code | Built before 1941 | P-154 p. 2-18 |
| Post-benchmark | Built in or after the type's benchmark year (W1 1976, W1A 1997, W2 1976, S1 1994, C1 1994) | Table 2-3, p. 2-20 |
| Soil A/B or E | From the site class; unknown soil is treated as D, which has no modifier | Table 2-5, p. 2-30 |

**Seismicity region.** San Francisco sites have $S_S \ge 1.5$ g or $S_1 \ge 0.6$ g, which puts them
on the **Very High** seismicity form (Table 2-2, p. 2-16). The W1A row on that form (multi-unit
wood) is: basic 1.9; severe vertical irregularity −0.9; pre-code −0.3; post-benchmark +1.9; soil
A/B +0.5; $S_{\min}$ 0.7.

### 4.6 The screening score

$$r_S = \operatorname{clamp}\!\left(1 - \frac{S}{3},\; 0,\; 1\right)$$

$$\text{score} = \operatorname{round}\!\Big(100 \cdot \big(0.5\, r_S + 0.5\, P_{\text{ext}}\big)\Big)$$

The score is averaged over the three earthquakes. Tiers: 0–24 Low, 25–49 Moderate, 50–74 High,
75–100 Very High. Under the P-154 cut-off ($S < 2.0$), the report recommends a detailed evaluation
by an engineer (for example, an ASCE 41 Tier 1).

The two halves were chosen to cover each other's blind spots. P-154 is the accepted screening
standard, but it ignores the site's shaking and the building's actual weak story. The simulation
captures both, but it rests on representative plans. Each half is worth up to 50 points.

### 4.7 Worked example: 4950 California St (1371/024)

The records show a 1923 multi-unit wood building (W1A) with a garage ground floor. It is on the
soft-story list as Non-Compliant, with no seismic permit, on site class D (Vs30 356 m/s).

**P-154:**

$$S = 1.9 - 0.9_{\text{soft story}} - 0.3_{\text{pre-code}} = 0.7 \;(= S_{\min})$$

$$r_S = 1 - \frac{0.7}{3} = 0.767$$

**Simulation (Loma Prieta, 0.6 g):** the ground story drifts 2.1% while the stories above drift
0.45%, which gives $P_{\text{ext}} = 0.40$.

$$\text{score} = \operatorname{round}\big(100 \cdot (0.5 \cdot 0.767 + 0.5 \cdot 0.40)\big) = \operatorname{round}(58.3) = \mathbf{58\ (High)}$$

**What-if retrofit:** with the ground story stiffened 3× and the soft-story penalty removed, the
same building scores **23 (Low)**. That matches 1407 Francisco St, a near-identical 1925 building
whose retrofit is complete on city record (permit 201505186538, finished 2015-06-30).

### 4.8 Sensitivity and confidence

**Sensitivity.** Every uncertain input is re-run at a low and a high value under the same scenario.
The three inputs that move the score most are reported, with their basis
([`sensitivity.ts`](apps/web/lib/engine/sensitivity.ts)):

| Input | Low | High | Why we test it |
| --- | --- | --- | --- |
| Retrofit status | As recorded | Completed | A retrofit might be missing from the records |
| Soft-story stiffness ratio | 0.15 | 1.0 | The floor plan is a stand-in |
| Damping | 2% | 10% | Brackets the 5% default |
| Year built | 1900 | 2000 | Pre-code compared with post-benchmark |
| Stories | n − 1 | n + 1 | When the count is a default |
| Story height | 2.7 m | 3.6 m | When the height is a default |
| Site class | C | E | When soil is a default |

**Confidence.** Data confidence is the share of eight key inputs that are documented or derived:
High at 0.75 or more, Medium at 0.5 or more, Low otherwise.

**Flags.** Things the score cannot express are shown as flags: liquefaction zone (P-154 calls it
soil type F and recommends a geotechnical evaluation), landslide zone, retrofit in progress,
representative plans in use, and P-154's own warning that a retrofit does not guarantee a score
above the cut-off.

---

## 5. Decisions we made, and why

| Decision | What we chose | What we rejected, and why |
| --- | --- | --- |
| Where the weak story comes from | Calibrate total stiffness to the code period, then soften each story by its wall density | Calibrating the *softened* model to the code period. That stiffens the upper stories to compensate, and it cut the sample building's soft-story sensitivity from 31 points to 1. It hides exactly the weakness we are trying to show |
| Seismicity form | Very High, from each site's own $S_S$ and $S_1$ | The project spec's High form. P-154 section 2.6.1 picks the form from BSE-2N values, and every San Francisco site we tested meets the Very High bounds |
| Credit for a completed retrofit | Remove the soft-story penalty and add nothing else | The spec's Post-Benchmark bonus. P-154 bases post-benchmark on the design and construction year (section 3.15.4), and credits retrofits only at Level 2, where neither modifier is applied (section 4.3.7) |
| Scaling the shaking for soil | $F_{PGA}$ keyed by PGA | $F_a$, the short-period factor keyed by $S_S$. We scale PGA, so we use PGA's factor. The values match column by column |
| A documented retrofit in the simulation | Stiffen the ground story 3× when the city record shows a completed retrofit | Applying it only as a what-if. Then a real retrofit would be invisible to the simulation |
| Floor weights | Uncited defaults, kept | Searching for better values. Mass cancels out by construction (section 4.1), so better values would change nothing |
| Complaints and violations | Shown on the report, not scored | Scoring them. They describe upkeep and tenant issues, not structure, and their free text is not screened, so only the city category is shown |
| Buildings over 60 stories | Rejected by the schema | Scoring them. A one-spring-per-story model says nothing useful about a high-rise tower |

---

## 6. How we checked it

The engine has 64 tests (`cd apps/web && npm test`), the pipeline 95
(`cd pipeline && uv run pytest -q`), and the API 58. Full results are in [docs/validation.md](docs/validation.md).

**Solver against the closed form.** A single story ($T = 0.5$ s, $\zeta = 5\%$) under a sine-wave
base motion, compared with the analytic steady-state amplitude
$u_0 = \dfrac{a_0/\omega_n^2}{\sqrt{(1-r^2)^2 + (2\zeta r)^2}}$:

| $r = \omega/\omega_n$ | Newmark | Analytic | Error |
| --- | --- | --- | --- |
| 0.5 | 24.7952 mm | 24.7940 mm | +0.005% |
| 0.9 | 88.8060 mm | 88.6461 mm | +0.180% |
| 1.0 | 186.2983 mm | 186.3677 mm | −0.037% |
| 1.25 | 32.1059 mm | 32.3431 mm | −0.733% |
| 2.0 | 6.1890 mm | 6.1985 mm | −0.153% |

All results are within 0.75%. The integrator's own period error at $\Delta t / T = 0.01$ is
$(\pi^2/12)(\Delta t/T)^2 \approx 0.008\%$.

**Eigen solver.** It matches the closed-form two-story result $\lambda = \frac{3 \mp \sqrt5}{2}\,\frac{k}{m}$,
and each calibrated model's period is within 1% of the ASCE 7 value.

**P-154 by hand.** The engine returns exactly the hand-calculated scores for the three sample
buildings:

| Building | Calculation | S |
| --- | --- | --- |
| 4950 California St | 1.9 − 0.9 − 0.3 = 0.7 | 0.7 |
| 1407 Francisco St (retrofitted) | 1.9 − 0.3 | 1.6 |
| 3650 18th St (built 2003) | 1.9 + 1.9 | 3.8 |

**Ordering.** Across all three records at six shaking levels (0.2 to 1.2 g), the order unretrofitted >
retrofitted > modern holds in all 18 cases.

**Repeatability.** Two runs with the same input give byte-identical output. Nothing in the engine is
random.

**Published tables.** The P-154 and Hazus rows were extracted from the PDFs' text layer and compared
value by value with page renders. One extraction artifact was caught and fixed this way: the
Low-Code C3 and URM rows were flagged "shaded" but have published values (confirmed by Table 5-16).

**Live data.** Complaint and violation counts on the report were checked against DataSF directly
for five buildings, and matched.

---

## 7. Prior work we studied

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

---

## 8. Limits

AfterShock is a **screening tool**. It ranks which buildings deserve an engineer's attention first.
It is not an engineering evaluation, and it says so on every report.

- **Floor plans are representative.** The wall density comes from matched CubiCasa5K plans and a garage typology, not from the building's own drawings. The report flags this, and the sensitivity table shows how much it matters.
- **Footprints and heights come from 2010 LiDAR.** Buildings finished after 2010 may be missing or wrong.
- **Year built can be a blend.** The assessor notes it "can be a blend of original and newer construction".
- **Vs30 is a mapped estimate.** It is inferred from geology and topography; a geotechnical report would replace it.
- **The permit pattern can over-match.** It can pick up non-structural "retrofit" work. Every permit matched for the eight sample buildings was read by hand.
- **The shear model is not a high-rise model.** It suits low- and mid-rise buildings that deform by story shear.
- **Ground-motion scaling is uniform.** One factor scales the whole record, so no frequency content changes.
- **Scores cluster.** Many retrofitted wood buildings land between 18 and 25, because few inputs are available from records and the P-154 floor dominates.

## 9. Claims we checked and dropped

These figures appeared in early drafts. We could not confirm them against a primary source, so they
are not on the site or in the README.

| Claim | Why it was dropped |
| --- | --- |
| A specific death toll for the 2023 Türkiye earthquakes | Figures varied by source and date; we could not pin one to a primary source |
| "Concrete buildings cause 50% of deaths" | No primary source found |
| "85% of Californians are uninsured for earthquakes" | Wrong as stated. The CEA 2024 data gives 12.48% residential take-up, so about 87% of insured homes and apartments have no earthquake coverage (N7) |
| A typical cost for an engineer's seismic evaluation | Only single-firm promotional prices were found; no reliable public source |
