# AFTERSHOCK — Hackathon Build Spec

## Project in one sentence

AFTERSHOCK brings together public earthquake-related records for one San Francisco soft-story property, clearly distinguishes documented facts from unknowns, and lets users explore an explicitly illustrative shaking scenario without presenting it as an engineering safety assessment.

## Problem and intended gap

Information that may help people understand a building’s earthquake preparedness can be spread across city datasets, permit records, maps, and reports. A public record may identify a building in a retrofit program, but may not describe its current structural condition or retrofit details.

AFTERSHOCK tests whether a concise, source-linked building record and follow-up checklist can help a resident or preparedness volunteer understand what public records do and do not establish. This gap must be checked against existing city services, screening tools, and engineering services before it is presented as neglected. Do not claim that nobody provides building information or that the whole problem is neglected.

## Target user

**A community preparedness volunteer or local resident researching earthquake-related public records for a building.** They need a concise, sourced overview and a way to identify what information is missing before contacting a qualified professional. They are not making an engineering determination.

## Demo scope

- **City:** San Francisco, California.
- **Building type:** One property identified in the city’s Mandatory Soft-Story Retrofit Program dataset.
- **Demo property:** Select one property with a usable public record trail. Confirm its address, program status, and available permit records before using it in the demo. Do not invent an address or structural details.
- **Scenario:** A user chooses a preloaded ground-motion sample or an explicitly synthetic input and explores how a simplified educational model responds. Keep the model’s assumptions visible.

One verified property is enough. Address search, broad city coverage, and live data connections are optional stretch work only after the core flow is reliable.

## Product flow

1. **Find a building.** Search by address or open the prepared demo property. A single “Open demo building” button is acceptable for the MVP.
2. **Review its public-record card.** Show the address, soft-story program status, permit links or summaries, source dates, and source links.
3. **Inspect evidence and gaps.** Label each field `Documented`, `Estimated`, `User assumption`, or `Unknown`. Open the source for documented facts.
4. **Explore an illustrative shake scenario.** Choose a small set of preconfigured sample ground motions. Animate a simplified multi-floor model and plot relative movement over time.
5. **Compare one assumption.** Optionally toggle a clearly hypothetical model change, such as increasing modeled ground-floor stiffness, and compare the outputs. This is a mathematical what-if demonstration, not a retrofit prescription or a prediction for the selected property.
6. **Get a follow-up checklist.** Summarize missing records and neutral questions to bring to a qualified structural engineer or the relevant building department.

## MVP requirements

### 1. Sourced building profile

- Use one verified San Francisco soft-story property.
- Show the official program status and relevant permit/property links where available.
- Show a source name, URL, and publication, update, or retrieval date for each sourced item.
- Do not imply that program inclusion proves present danger, noncompliance, or lack of retrofit.
- A missing permit result means only “not found in the sources checked”; it does not prove no work occurred.

### 2. Evidence and uncertainty panel

Use a consistent, field-level provenance model. Keep the source wording where possible.

| Field | Allowed label | Handling |
| --- | --- | --- |
| Address / parcel | `Documented` | Cite the official city record. |
| Soft-story program status | `Documented` | Preserve the source wording and date. |
| Permit records | `Documented` or `Unknown` | “Not found” is not evidence that work never happened. |
| Stories / visible configuration | `Documented` or `Estimated` | Cite the source or label the visual estimate and its limits. |
| Materials | `Unknown` unless documented | Never infer hidden materials from a photo. |
| Reinforcement / connections | `Unknown` unless documented | Do not visually certify structural details. |
| Soil context | `Estimated` regional context | Link the hazard/geology source; do not present it as a site-specific geotechnical report. |

### 3. Educational shake visualization

- Use a transparent, simplified model, such as a small multi-floor mass-and-spring model.
- Show the model assumptions in the interface or an information panel.
- Use preloaded sample input data so the demo works offline and repeatably.
- Show relative displacement or drift **within the simplified model** and a time plot.
- If the model is not validated for the selected building, display that limitation beside the result.
- Label outputs **Illustrative model output**. Do not call them a building prediction, risk score, failure probability, or safety rating.
- A parameter comparison changes only the educational model. Do not imply that it represents an actual retrofit or a real property’s response.

### 4. Shareable report and next steps

- Summarize documented facts, unknowns, scenario assumptions, and source links.
- Provide neutral follow-up prompts, not repair instructions. Example: “Ask whether structural drawings or a retrofit evaluation are available.”
- Include a visible limitation statement in the report and interface.

## Out of scope

- Automated retrieval of every record about a building.
- Claiming to know hidden reinforcement, connections, materials, current condition, or unpermitted renovations.
- Predicting collapse, damage, habitability, or a building’s safety.
- Ranking buildings by danger or publishing a public danger map.
- Giving retrofit designs, construction instructions, or site-specific engineering advice.
- Automatic 3D reconstruction from arbitrary phone footage.
- Citywide coverage, multiple structural systems, or a validated structural-engineering simulator.
- Using soft-story program status as a ground-truth failure label.
- Treating the educational simulation as an assessment of the selected property.

## Data sources and demo fixture

Start with these official sources. During the build, verify that each source is accessible and contains the selected property and fields needed for the demo. Record the exact URLs and dates checked.

- [San Francisco Soft-Story Properties dataset](https://catalog.data.gov/dataset/soft-story-properties)
- [San Francisco Property Information Map](https://sfplanninggis.org/PIM_Dev/)
- [San Francisco soft-story program overview](https://www.sfgov.org/sfc/esip/soft-story)
- San Francisco permit search and property records, linked from the Property Information Map or Department of Building Inspection. Record the exact source URL used for the selected property.
- A documented public ground-motion record from a reputable seismology source, if available. Otherwise, use a clearly labeled synthetic input for visualization only.
- Optional regional soil or hazard context from an official geological or hazard map. Describe it as regional context, not site-specific soil information.

Store a small local JSON fixture for the selected building and scenario so the demo does not depend on live APIs. Keep source URLs and check dates beside each fact. Do not commit private, restricted, or unlicensed records.

## Shared data contract

`building.json` is the source of truth for the prepared property and its public evidence. Keep provenance at the field level. The team must review and agree on one small fixture and schema at the data checkpoint before parallel tasks depend on it.

Example shape (empty values are placeholders, not findings):

```json
{
  "building": {
    "id": "demo-sf-001",
    "address": "",
    "parcel_id": null,
    "facts": [
      {
        "key": "soft_story_program_status",
        "value": "",
        "status": "documented",
        "source_title": "",
        "source_url": "",
        "source_published_at": null,
        "source_checked_at": "YYYY-MM-DD",
        "notes": ""
      }
    ]
  },
  "scenario": {
    "label": "Illustrative scenario",
    "input_type": "sample_record_or_synthetic",
    "input_record_source": "",
    "input_units": "",
    "assumptions": [],
    "validation_note": "Not validated for this specific building"
  }
}
```

Allowed fact statuses: `documented`, `estimated`, `assumed`, and `unknown`. Do not use an empty value to imply zero, false, or “none.” The UI must display source and uncertainty labels from this contract; components must not invent or silently infer missing fields.

## Four-person work split

Use the four roles and integration process in the team’s planning-folder 24-hour playbook and repo-structure guide. The coordinator should turn these work areas into GitHub Issues with clear file ownership and acceptance checks after the team approves the data contract. Do not duplicate branch creation or merge instructions here.

| Playbook role | AFTERSHOCK work area | Deliverable |
| --- | --- | --- |
| **A — Data/backend** | Verify the demo property, collect available official status and permit links, record source dates, and create `building.json`. | A verified fixture with field-level sources; unknowns remain explicit. |
| **B — Method/evaluation** | Define the educational model, prepare the sample ground-motion input, document units and assumptions, and check that the outputs are repeatable. | A transparent model with a clear validation note and no building-safety conclusions. |
| **C — Website/demo** | Build the building card, evidence panel, scenario controls/animation, plot, and report view against the shared schema. | A working end-to-end demo path with clear status labels. |
| **D — Evidence/integration** | Research existing services and the specific remaining gap; coordinate issue integration, README/limitations, and demo script. | A sourced “who else / what is missing” brief and a submission-ready project. |

If one role’s deliverable is blocked, use a working placeholder that preserves the end-to-end flow and clearly labels unavailable data or functionality.

## Decision gates and build order

At each major product or data decision, show the team the current evidence, recommendation, and decision needed; wait for the answer before locking it. Do not ask again for information already recorded. The team’s 24-hour playbook is the source of truth for event hours and checkpoints.

1. **Kickoff:** Confirm the event has started, read current rules, and agree on the selected idea and demo property.
2. **Product/data checkpoint:** Verify access to the property record, agree on the sample ground-motion input (real with provenance or synthetic and labeled), and review/approve the shared fixture and schema.
3. **Task checkpoint:** The coordinator proposes issue owners, file boundaries, dependencies, and acceptance checks. Wait for team approval before creating issues/branches or starting parallel implementation, following the repo guide.
4. **Early integration:** Render the building profile from the local fixture and connect the evidence panel before expanding the simulation.
5. **Core demo:** Show the known/unknown facts; run the illustrative scenario from preloaded input; preserve all assumptions in the result.
6. **Finish:** Add the checklist/report, verify the cited gap claim, rehearse the demo, and follow the playbook’s freeze and submission checkpoints.

## Demo script (2–3 minutes)

1. **Problem (20 sec):** Building information is spread across public records, and those records do not necessarily describe current structural condition.
2. **Lookup (30 sec):** Open the chosen San Francisco property and show its official program record and linked property/permit sources.
3. **Evidence (30 sec):** Show documented, estimated, assumed, and unknown fields. Explain that a missing permit result does not prove that no work occurred.
4. **Simulation (40 sec):** Play the illustrative model, show its plot, and compare one explicitly hypothetical parameter change. State that the model is not validated for this property.
5. **Useful outcome (20 sec):** Show the follow-up checklist/report and who it is intended to help.
6. **Existing work and limits (20 sec):** Name the existing tools/services researched, state the specific evidence-backed gap, and describe what the prototype cannot determine.

## Claims and safety language

Use:

- “Public-record building profile”
- “Documented,” “estimated,” “assumed,” and “unknown”
- “Illustrative scenario” and “relative movement in this simplified model”
- “This record may be incomplete or outdated”
- “Use this checklist to ask a qualified professional”

Avoid:

- “This building is safe/unsafe.”
- “This building will fail/collapse at magnitude X.”
- “Risk score,” unless it refers to a separately justified and clearly named record-completeness measure. The MVP does not need such a score.
- “Recommended retrofit” or specific construction instructions.
- Treating a map layer, program classification, or simulation as a current engineering verdict.

## Definition of done

- A judge can open the app and reach the selected property without setup or a live API dependency.
- At least three building facts show a source or an explicit `unknown` status.
- Every estimated or assumed input is visibly identified.
- The shake scenario runs repeatably from preloaded input and is labeled illustrative.
- The hypothetical comparison changes only the educational model and is labeled as such.
- The report/checklist matches the displayed evidence and preserves source links.
- The demo names the existing services/tools researched and makes a specific, evidence-backed claim about the gap.
- No screen presents a building safety verdict or an unqualified engineering prescription.
- The public repository’s README identifies setup, sources, assumptions, limitations, demo instructions, and AI-tool disclosures required by the event.
