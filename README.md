# AfterShock

**AfterShock is a seismic screening engine that fuses nine public datasets into a calibrated
multi-degree-of-freedom model of any San Francisco building, simulates its response to recorded
earthquakes with Newmark time-stepping, and converts peak drift into a 0–100 score using Hazus
fragility curves and FEMA P-154.**

**Live site:** https://aftershock-three.vercel.app/ · **2-minute video:** https://www.youtube.com/watch?v=1W0xFBQ0qB8 ·
**[Method](docs/scoring.md)** · **[Data sources](docs/data-sources.md)** · **[Validation](docs/validation.md)** ·
Built during [Blind Spot](https://www.blindspothack.io/), 12–13 December 2026

![AfterShock's report for 4950 California St: a screening score of 54 out of 100 (High), the Street View photo showing the garage doors, the weakest point (a ground floor with 26 % of the wall strength above it) and a what-if retrofit lowering the score from 54 to 23](docs/img/report.png)

_The report for 4950 California St: score and breakdown, the building as it stands, its weaknesses worst
first, and what a ground-floor retrofit would change._

## For the judges, in 30 seconds

| | |
| --- | --- |
| **The problem** | 58,000 San Franciscans live above an open ground floor (garages, shopfronts), the building type that fails first. In a M7.2 San Andreas earthquake, the city's own study expects 80 % of those buildings to be posted unsafe to occupy and 30 % to collapse: 46,000 people made homeless and 17,000 living in buildings that come down. The Bay Area has a 72 % chance of a M6.7+ earthquake before 2043. |
| **The blind spot** | Nobody is looking at most of these buildings. The city's soft-story list began as a sidewalk survey by volunteer engineers; its retrofit law covers only buildings that meet all four of its criteria. The records that could tell an owner or tenant where their building stands are split across city, state and federal agencies; one building's plans cost $152 and about 30 days to request. |
| **The tool** | Type any San Francisco address. AfterShock gathers that building's records from 9 public datasets in seconds, builds a floor-by-floor model, shakes it with three recorded earthquakes and returns a 0–100 screening score with its breakdown, the weaknesses worst first, a Tier 1 checklist and next steps. |
| **How it works, technically** | The address is matched to a parcel; 9 public datasets (assessor roll, soft-story list, two permit systems, LiDAR footprints, USGS soil, CGS hazard zones, fault database, USGS design maps) fill a schema checked building file where every value carries its source, date and provenance. A lumped mass shear building: one mass per floor, one spring per story. Total stiffness is calibrated so the first mode period matches ASCE 7. Each story's stiffness then scales with its wall density from a matched floor plan (CubiCasa5K floor plans plus a garage typology), so an open ground floor softens the model the way it softens the building. Rayleigh damping at 5 % in modes 1 and 2. Three recorded earthquakes (Loma Prieta 1989, Northridge 1994, South Napa 2014; CESMD records) are scaled to the site's USGS design shaking and site class amplification, then integrated with Newmark's average acceleration method, using a factored tridiagonal solve so each step costs O stories. Peak interstory drift per story feeds Hazus lognormal fragility curves for P(extensive damage); that is blended 50/50 with FEMA P-154 rapid screening into a 0–100 score. The solver matches closed form answers within 0.75 %, and a full engine run takes a median of 6.8 ms. |
| **The evidence** | The scores separate the cases they should: an unretrofitted soft-story building scores **54**; the same building with a what-if retrofit scores **23**, the same as a real building the city lists as retrofitted (**23**); a 2003 wood building scores **0**. |
| **What it cannot do** | It cannot see inside walls or foundations; as it is a screening aid. All limits are [below](#limits-we-know-about). |

## After the headlines

On 3 April 2024, a magnitude 7.4 earthquake hit Hualien, Taiwan. The defining photo of that day was the Uranus Building: a ten story building leaning hard over a ground floor of shopfronts that had given way. Its weak point was the one engineers call a soft story, an open ground floor with too little wall to hold up the floors above.

San Francisco is full of that design. Walk down almost any street in the Marina, the Richmond or the Mission and you'll see it: apartments stacked over garage doors and storefronts. The city counts nearly 5,000 soft story buildings, many built before the 2000s, and home to more than 111,000 people (SF GO Bond disclosure, 2020). What happened in Hualien is what these buildings are built to do in a large earthquake, and San Francisco is expecting one. USGS puts the chance of a magnitude 6.7 or larger Bay Area earthquake before 2043 at 72%. Its HayWired scenario for a magnitude 7.0 on the Hayward fault estimates 800 deaths, 16,000 injuries and over $82 billion in losses (USGS SIR 2017-5013). And 87% of insured California homes and apartments had no earthquake coverage in 2024 (California Earthquake Authority), so when a building fails, the cost lands on the people inside.

**AfterShock reads the records that already exist and shows, for one address at a time, what the
building is likely to do when the ground moves, before the headlines, not after.**

![The sample building, 4950 California St, modeled with its open ground floor leaning under a recorded earthquake](apps/web/public/steps/scored.jpg)

_4950 California St, a 1923 three-story wood building with a garage ground floor, as AfterShock models
it: the open ground story (orange) takes almost all of the movement._

## How it meets the four criteria

**Importance.**

*Statistically, it is a question of when.* The USGS puts the chance of at least one M6.7+ earthquake
in the Bay Area before 2043 at **72 %**, and of a M6.0+ at **98 %** (Fact Sheet 2016-3020).

*Economically, the losses are regional.* The USGS HayWired scenario, a M7.0 on the Hayward Fault,
estimates **more than $82 billion** in property damage and business disruption, plus fire losses
approaching **$30 billion** (2016 dollars). San Francisco's soft-story buildings alone are worth about
**$14 billion** to replace (CAPSS). And **85 %** of insured California homes had no earthquake policy
from the state insurer in 2024 (California Earthquake Authority): most owners would pay for the damage
themselves.

*Humanly, it is about who is inside.* HayWired estimates **800 deaths, 18,000 injuries and more than
2,500 people needing rescue from collapsed buildings**, and up to **152,000 households (about 411,000
people) displaced**. In San Francisco, the 58,000 people living in soft-story buildings are 8 % of the
city: in a M7.2 San Andreas earthquake, **46,000 of them would lose their homes**. Concrete buildings, whose
retrofit standards are voluntary, are expected to account for **half of all structural deaths and
injuries** in that earthquake (SF CAPSS). Abroad, the pattern is the same: **35,355 buildings collapsed**
in the 2023 Türkiye earthquakes, with ground floors left open for shopfronts a key cause (AFAD, EERI).

*Meeting today's code is not the finish line.* HayWired estimates that even if every building in the
region met current code, **0.4 % could collapse and 5 % could be unsafe to occupy**: codes protect
lives, not buildings. Knowing which building you are in matters either way.

**Neglectedness.**

*No one is looking at most buildings.* What San Francisco knows about its soft-story buildings began with
**a sidewalk survey of about 4,400 buildings by volunteer structural engineers** (CAPSS, 2009). The
mandatory retrofit program that followed covers wood buildings with **3+ stories, 5+ homes, built before
1978**: about 5,000 buildings. Miss one criterion and nothing is required. Concrete buildings have
**voluntary** standards only. We found no routine, public structural check of the rest of the city's
existing buildings.

*The records exist, but they are scattered and unread.* To understand one building today, a resident
would have to piece together:

| What | Where it lives |
| --- | --- |
| Year built, stories, construction type, units | Assessor's tax roll |
| Whether the city flagged it as soft-story, and its status | A separate soft-story program list |
| Whether any retrofit or bolting was ever done | Two permit systems (legacy DBI and PermitSF) |
| Height, footprint, neighbors | A LiDAR footprint dataset |
| Soil, liquefaction and landslide zones, faults | California Geological Survey and USGS maps |
| How hard the ground will shake there | USGS design-map service |
| The building's actual plans | A records request: **$152 and about 30 days** |

Nine sources, four agencies, three of them outside the city, and no one whose job is to put them together
for the people who live there. The city notifies owners on its list; we found no notice for tenants.

![The homepage's "Start with an address" step: a table of the six sources the simulation needs (assessor roll, soft-story list, permits, footprints, floor plan match, strong-motion record), beside an animation of those records orbiting an empty lot before the building is assembled](docs/img/sources.png)

_What AfterShock pulls together for one address. Each document on the right is a separate source._

*The tools that exist need a person or come too late.* FEMA's rapid visual screening (P-154) needs a
trained screener at each building. Research tools read floor plans or a single street photo, not one
address for a resident. Post-earthquake inspection is thorough, but it happens after the damage. See
[Who else is working on this](#who-else-is-working-on-this).

**Build.** A working site, an API and a records pipeline:
- any San Francisco address is gathered from 9 public datasets on request (2–10 s), with 8 buildings
  prepared and checked by hand;
- a TypeScript engine (lumped-mass model, Newmark solver at Δt = 0.005 s, Hazus fragility, FEMA P-154)
  checked against closed-form answers (within 0.75 %), running in a median of 6.8 ms;
- a report with an ASCE 41 Tier 1 checklist whose site items (touching neighbors, hillside, foundation
  bolting) are filled from footprints, USGS elevations and permits;
- 57 backend tests and 64 engine tests, all passing; the pipeline's suite is documented in
  [validation.md](docs/validation.md).

**Honesty.** Every input carries its provenance: documented (read from a record), derived (computed from
records), representative (a stand-in floor plan) or default (a cited typical value). Every published
coefficient lives in one file, `tables.ts`, with its table and page. Deviations from the method are listed
in [scoring.md](docs/scoring.md). Records gathered on request say so on the report.

## What we found (18 buildings, 13 December 2026)

| Building | Score | What drives it |
| --- | --- | --- |
| 4950 California St, 1923 wood, soft story **not** retrofitted | **54** · High | P-154 takes −0.9 for the soft story; the simulation adds 16 points |
| Same building, what-if retrofit | **23** · Low | Ground story 3× stiffer: the simulation's share drops to 0.3 points |
| 1407 Francisco St, 1925 wood, soft story retrofitted (city record) | **23** · Low | Matches the what-if |
| 1624 Sacramento St, 1908 concrete, 4 stories | **60** · High | Concrete type, and the simulation adds 25 points |
| 3650 18th St, 2003 wood, 4 stories | **0** · Low | Built after modern codes: P-154 S = 3.8 |
| 10 addresses gathered on request | 18–26 | Mostly retrofitted soft-story buildings |

![Two report cards side by side: 4950 California St, soft-story program Non-Compliant, scores 54 (High); 1407 Francisco St, soft-story program Work Complete, scores 23 (Low)](docs/img/retrofit-compare.png)

_Two 1920s three-story wood buildings with garage ground floors. Left: not retrofitted, 54. Right: retrofit
on record with the city, 23._

Scores are averaged over three recorded earthquakes, each scaled to the site's USGS design shaking:
1989 Loma Prieta M6.9, 1994 Northridge M6.7 and 2014 South Napa M6.0.

Many retrofitted wood buildings land on the same 18–25: with few inputs available from records, the
P-154 half gives them the same value and the simulation adds little. See [What's next](#whats-next).

## How it works

1. **Find**: the address is matched to a parcel through the city's address system.
2. **Gather**: the assessor roll, soft-story list, permits, footprint, soil, hazard zones and design
   shaking are pulled for that parcel; each value keeps its source and date.
3. **Model**: one mass per floor and one spring per story. Story stiffness follows how much solid wall
   each floor has, from a matched representative plan, so an open garage makes the ground story soft.
4. **Shake**: the model is solved every 5 ms under three recorded earthquakes scaled to the site.
5. **Score**: half FEMA P-154, half the simulated chance of extensive damage in the worst story:
   `score = round(100 · (½ · clamp(1 − S/3, 0, 1) + ½ · P_ext))`.

![The shake step on the homepage at 5.7 s: playback controls, ground acceleration and ground-story drift charts with a time cursor, a floor-by-floor drift panel showing 1.43 % at the ground story against 0.05–0.17 % above, and the building leaning with its ground story outlined](docs/img/shake.png)

_The shake step at the moment of peak ground-story drift: the ground story moves 1.43 % of its height while
the floors above barely move. The charts, the drift panel and the building share one playback clock._

```
address ──► parcel (EAS) ──► assessor · soft-story list · permits · footprint · soil · hazard zones · USGS design maps
                                                         │
                               building file (every value with source + date + provenance)
                                                         │
                 lumped-mass model ◄── representative floor plan (wall density per story)
                                                         │
                Newmark, Δt = 0.005 s × 3 recorded earthquakes ──► peak drift ──► Hazus P(extensive)
                                                         │
                               FEMA P-154 S ──► 0–100 screening score + Tier 1 checklist + next steps
```

## Measured, not claimed

- The solver matches the closed-form steady-state answer for a single story within 0.75 % across
  frequency ratios 0.5–2.0 ([validation.md](docs/validation.md)).
- A full engine run on an 8-story building under a 40 s record takes a median of 6.8 ms (max 8.5 ms).
- P-154 and Hazus values were read from the source PDFs and checked against page renders, not typed
  from memory.
- The 72 % and the magnitude table (98 / 72 / 51 / 20 %) were checked against USGS Fact Sheet 2016-3020.
- Floor weights cannot change a drift or a score: stiffness is calibrated to the period, and a test
  checks this from 0.8 to 9.0 kPa.

## Limits

- It cannot see inside walls, connections, foundations or material condition.
- Records gathered on request are automatic and not checked by hand.
- The Tier 1 checklist covers wood frame buildings only;
- One factor scales each record to the site, so frequency content is not site specific.
- Street View is a keyless embed; a public launch would need a Maps Embed API key.

## Who else is working on this

- **FEMA P-154 rapid visual screening**: trained screeners score visible features; it ranks buildings for
  engineers but needs a person at each building.
- **San Francisco's soft-story program**: required retrofits for about 5,000 listed buildings; buildings
  outside its four criteria are not covered.
- **Street-image soft-story detection** (research): flags soft stories from one street photo, with no
  floor-by-floor measure or shaking.
- **Floor-plan reading for seismic screening** (research): extracts walls and columns from drawings, but
  needs the drawings, which cost $152 and 30 days per building in San Francisco.
- **Post-earthquake inspection**: thorough, but after the damage.

AfterShock's contribution is the combination: public records in, a physical model shaken by real
earthquakes, and a score that shows its breakdown, for any address, in seconds.

## Run it

```bash
git clone https://github.com/rithamreddy/aftershock && cd aftershock

# backend
pip install -r requirements.txt
python -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000

# frontend (second terminal)
cd apps/web && npm install && npm run dev        # http://localhost:5173

# tests
python -m unittest services.api.tests.test_ondemand services.api.tests.test_assessment \
  services.api.tests.test_physics services.api.tests.test_pipeline   # 57
cd apps/web && npx vitest run                                          # 64
```

Python 3.12+, Node 20+. No API keys.

**Deploy:** backend on any Python host (start `uvicorn services.api.main:app --host 0.0.0.0 --port $PORT`,
health check `/api/health`); frontend on Vercel with root `apps/web`. `apps/web/vercel.json` forwards
`/api/*` to the backend.

## What's next

- Feed the facts we already gather into the score: footprint shape (plan irregularity), hillside sites,
  touching neighbors and liquefaction zones, so similar buildings stop landing on the same number.
- Read permit descriptions to tell a full soft-story retrofit from partial work.
- Train a physics-informed neural operator on the Newmark solver's outputs, so the city's whole building
  stock can be screened at once; the exact solver stays as the reference it is checked against.
- Let an owner or engineer upload the building's real plans to replace the stand-in.
- Other cities with open assessor and permit data.

## Disclosure

- Built during Blind Spot, 12–13 December 2026, by a team of four:
  Shaunak ([@shaunakrk10](https://github.com/shaunakrk10)), records pipeline;
  Rithik ([@RithikSamanthula](https://github.com/RithikSamanthula)), engine;
  Ritham ([@rithamreddy](https://github.com/rithamreddy)), website, report and demo;
  Aarush ([@2028agupta](https://github.com/2028agupta)), integration and deploy.
- Written with Claude Code (Anthropic), Nemotron (NVIDIA), Perplexity, Menus AI as coding agents, Here are our uses:
  - Claude Code: Front End, Design Renders, Animations, Documentation
  - Perplexity and Menus AI: Sources Compilation and Gathering, Ideation
  - Nemotron (NVIDIA): Backend Assistance
- The numbers come from public records, published
  tables and recorded earthquakes, not from a model's judgement.
- Building renders: Blender. Earthquake records: CESMD. City data: DataSF (ODC PDDL). USGS and CGS data:
  public domain. CubiCasa5K floor plans: CC BY-NC-SA 4.0. Code: MIT.

## Sources

- USGS Fact Sheet 2016-3020, *Earthquake Outlook for the San Francisco Bay Region 2014–2043*:
  https://pubs.usgs.gov/fs/2016/3020/
- USGS Fact Sheet 2018-3016, *The HayWired Earthquake Scenario—We Can Outsmart Disaster*:
  https://pubs.usgs.gov/fs/2018/3016/
- Porter (2009), *CAPSS soft-story loss estimates*, for San Francisco's Community Action Plan for
  Seismic Safety: https://www.sparisk.com/pubs/Porter-2009-CAPSS-Loss.pdf
- Peek-Asa et al., *Casualty patterns in the 1994 Northridge, California earthquake*, 11th WCEE (1996):
  https://www.iitk.ac.in/nicee/wcee/article/11_979.PDF
- San Francisco Existing Building Code ch. 5E (soft-story program); SF ordinance 250211 (CAPSS concrete
  figures); California Earthquake Authority (insurance take-up); AFAD and EERI (Türkiye 2023); sf.gov
  (plan-request fee)
- For our entire source list, visit: ([sources](sources.md))
