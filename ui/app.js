/* AFTERSHOCK — main application. Renders the building profile, evidence card,
   illustrative shake scenario, animation, plot, and checklist/report.
   Data is embedded (copy of data/building.json) so the demo runs from file://
   with no build step, no backend, and no live API. */

const BUILDING = {
  "building": {
    "id": "demo-sf-001",
    "address": "1000 Filbert St, San Francisco, CA 94133",
    "parcel_id": "0093010",
    "neighborhood": "Russian Hill",
    "board_of_supervisors_district": "3",
    "facts": [
      {
        "key": "soft_story_program_status",
        "value": "Work Complete, CFC Issued",
        "status": "documented",
        "source_title": "San Francisco Soft-Story Properties (Mandatory Soft Story Program)",
        "source_url": "https://data.sf.gov/Housing-and-Buildings/Soft-Story-Properties/beah-shgi",
        "source_api": "https://data.sf.gov/resource/beah-shgi.json?parcel_number=0093010",
        "source_published_at": "2019-12-02T22:30:44.000Z",
        "source_checked_at": "2026-12-12",
        "notes": "Listed under SF Mandatory Soft Story Program. Tier 4. Program inclusion does not prove present danger, noncompliance, or lack of retrofit."
      },
      {
        "key": "soft_story_program_tier",
        "value": "Tier 4",
        "status": "documented",
        "source_title": "San Francisco Soft-Story Properties (Mandatory Soft Story Program)",
        "source_url": "https://data.sf.gov/Housing-and-Buildings/Soft-Story-Properties/beah-shgi",
        "source_api": "https://data.sf.gov/resource/beah-shgi.json?parcel_number=0093010",
        "source_published_at": "2019-12-02T22:30:44.000Z",
        "source_checked_at": "2026-12-12",
        "notes": "Tier IV: buildings in mapped liquefaction zones, or Group B/M occupancy on the first story, except Tier I. Program classification only."
      },
      {
        "key": "data_as_of",
        "value": "2026-10-07",
        "status": "documented",
        "source_title": "San Francisco Soft-Story Properties dataset",
        "source_url": "https://data.sf.gov/Housing-and-Buildings/Soft-Story-Properties/beah-shgi",
        "source_published_at": "2019-12-02T22:30:44.000Z",
        "source_checked_at": "2026-12-12",
        "notes": "Dataset data_as_of timestamp from DataSF row."
      },
      {
        "key": "permit_records_checked",
        "value": "Found: 5 permit rows associated with block 0093 / lot 010 / 1000 Filbert St.",
        "status": "documented",
        "source_title": "San Francisco Building Permits (DBI)",
        "source_url": "https://data.sf.gov/Housing-and-Buildings/Building-Permits/i98e-djp9",
        "source_api": "https://data.sf.gov/resource/i98e-djp9.json?$where=block%20%3D%20%270093%27%20AND%20lot%20%3D%20%27010%27",
        "source_published_at": "2025-01-27T21:35:35.000Z",
        "source_checked_at": "2026-12-12",
        "notes": "A permit result found here means a permit exists in the checked source. It does not describe seismic work, retrofit quality, or current condition. Sample permits include sprinkler monitoring (2021-07-21), reroofing (2021-03-02), and unit remodels (2021). No permit in the checked set explicitly describes soft-story retrofit structural work."
      },
      {
        "key": "soft_story_retrofit_permit_found",
        "value": "Not found in the sources checked.",
        "status": "unknown",
        "source_title": "San Francisco Building Permits (DBI) - keyword check of returned descriptions",
        "source_url": "https://data.sf.gov/Housing-and-Buildings/Building-Permits/i98e-djp9",
        "source_api": "https://data.sf.gov/resource/i98e-djp9.json?$where=block%20%3D%20%270093%27%20AND%20lot%20%3D%20%27010%27",
        "source_published_at": "2025-01-27T21:35:35.000Z",
        "source_checked_at": "2026-12-12",
        "notes": "Not found in the sources checked. Does not mean no retrofit work occurred; means no explicit soft-story retrofit permit description surfaced in the permit rows checked."
      },
      {
        "key": "number_of_stories",
        "value": "3",
        "status": "documented",
        "source_title": "San Francisco Building Permits (DBI) - existing_stories field",
        "source_url": "https://data.sf.gov/Housing-and-Buildings/Building-Permits/i98e-djp9",
        "source_api": "https://data.sf.gov/resource/i98e-djp9.json?$where=block%20%3D%20%270093%27%20AND%20lot%20%3D%20%27010%27",
        "source_published_at": "2025-01-27T21:35:35.000Z",
        "source_checked_at": "2026-12-12",
        "notes": "Permit rows list existing_stories = 3 and proposed_stories = 3. Reflects permit application data, not an independent structural survey."
      },
      {
        "key": "building_material",
        "value": "Unknown",
        "status": "unknown",
        "source_title": "None",
        "source_url": "",
        "source_published_at": null,
        "source_checked_at": "2026-12-12",
        "notes": "Materials unknown unless directly documented. Permit construction_type references 'wood frame (5)' but this is permit classification data, not a verified materials conclusion."
      },
      {
        "key": "reinforcement_and_connections",
        "value": "Unknown",
        "status": "unknown",
        "source_title": "None",
        "source_url": "",
        "source_published_at": null,
        "source_checked_at": "2026-12-12",
        "notes": "Reinforcement and connections unknown unless directly documented elsewhere."
      },
      {
        "key": "current_structural_condition",
        "value": "Unknown",
        "status": "unknown",
        "source_title": "None",
        "source_url": "",
        "source_published_at": null,
        "source_checked_at": "2026-12-12",
        "notes": "Current structural condition unknown. Public records and camera images cannot establish condition."
      },
      {
        "key": "soil_context",
        "value": "Regional: San Francisco includes mapped liquefaction zones; property is listed Tier 4 (a tier that can include liquefaction-zone buildings). Not a site-specific geotechnical conclusion.",
        "status": "estimated",
        "source_title": "California Geological Survey Seismic Hazard Zoning Program / SF Soft-Story Tier definitions",
        "source_url": "https://www.conservation.ca.gov/cgs/geohazards/seismic-hazard-zoning",
        "source_published_at": null,
        "source_checked_at": "2026-12-12",
        "notes": "Regional estimated context only. Never a site-specific geotechnical report or conclusion."
      }
    ]
  },
  "scenario": {
    "label": "Scenario A - Illustrative ground motion",
    "input_type": "sample_record_or_synthetic",
    "input_record_source": "Preloaded synthetic illustrative ground motion (not a verified historic record for this site)",
    "input_units": "g (fraction of gravity), sampled at 0.02 s",
    "assumptions": [
      "5-story shear building, lumped mass at each floor",
      "Linear elastic behavior only; no yielding, no collapse modeling",
      "Fixed base, uniform story stiffness except the toggled ground-floor stiffness",
      "Rayleigh damping, 5% of critical per mode",
      "Ground motion applied as base acceleration",
      "Newmark average-acceleration integration, dt = 0.02 s",
      "Not validated for this specific building"
    ],
    "validation_note": "Not validated for this specific building. Illustrative model output only - not a structural safety assessment."
  }
};

const SAFE_TERMS = ["safe", "unsafe", "collapse", "collapse probability", "risk score",
  "safety rating", "failure prediction", "building prediction", "retrofit recommendation",
  "danger", "habitability"];
function hasSafetyVerdict(text){
  const t = String(text).toLowerCase();
  return SAFE_TERMS.some(term => t.includes(term));
}

// ---------- render helpers ----------
function $(id){ return document.getElementById(id); }
function esc(s){ return String(s ?? "").replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":"&#39;"}[c])); }
function badgeHtml(status){
  const cls = "badge--"+status;
  const label = status.charAt(0).toUpperCase() + status.slice(1);
  return `<span class="badge ${cls}">${esc(label)}</span>`;
}
function srcHtml(fact){
  const parts = [];
  if (fact.source_title) parts.push(`<b>Source:</b> ${esc(fact.source_title)}`);
  if (fact.source_checked_at) parts.push(`<b>Checked:</b> ${esc(fact.source_checked_at)}`);
  if (fact.source_url) parts.push(`<a href="${esc(fact.source_url)}" target="_blank" rel="noopener">Open source record</a>`);
  return parts.join(" · ");
}

// ---------- header ----------
function renderHeader(){
  const b = BUILDING.building;
  $("docSubtitle").textContent = "Public-record building profile &mdash; illustrative educational model only. Not a structural safety assessment.";
  $("headerAddress").textContent = b.address;
  $("headerCtx").innerHTML = `San Francisco &middot; Mandatory Soft Story Program &middot; Parcel ${esc(b.parcel_id)} &middot; Board District ${esc(b.board_of_supervisors_district)} &middot; ${esc(b.neighborhood)}`;
  const links = [];
  const progFact = b.facts.find(f => f.key === "soft_story_program_status");
  const permFact = b.facts.find(f => f.key === "permit_records_checked");
  if (progFact && progFact.source_url) links.push(`<a href="${esc(progFact.source_url)}" target="_blank" rel="noopener">Soft-story program record</a>`);
  if (permFact && permFact.source_url) links.push(`<a href="${esc(permFact.source_url)}" target="_blank" rel="noopener">Building permits (DBI)</a>`);
  if (progFact && progFact.source_api) links.push(`<a href="${esc(progFact.source_api)}" target="_blank" rel="noopener">Program API row</a>`);
  if (permFact && permFact.source_api) links.push(`<a href="${esc(permFact.source_api)}" target="_blank" rel="noopener">Permit API rows</a>`);
  $("headerLinks").innerHTML = links.map(l => l).join(" &nbsp;|&nbsp; ");
}

// ---------- evidence card ----------
function renderEvidence(){
  const container = $("evidenceList");
  container.innerHTML = BUILDING.building.facts.map(fact => {
    return `
      <div class="fact">
        <div class="key">${esc(fact.key.replace(/_/g," "))}</div>
        <div class="value">${esc(fact.value)}</div>
        <div class="meta">${badgeHtml(fact.status)} ${srcHtml(fact)}</div>
        ${fact.notes ? `<div class="note">${esc(fact.notes)}</div>` : ""}
      </div>`;
  }).join("");
}

// ---------- known / missing ----------
function renderKnownMissing(){
  const bfacts = BUILDING.building.facts;
  const known = bfacts.filter(f => f.status === "documented");
  const missing = bfacts.filter(f => f.status === "unknown");
  const estimated = bfacts.filter(f => f.status === "estimated");
  $("knownList").innerHTML = known.map(f => `<li>${esc(f.key.replace(/_/g," "))}: ${esc(f.value)} ${f.source_checked_at ? `<span class="src">(${esc(f.source_checked_at)})</span>` : ""}</li>`).join("");
  // include estimated as "context, not site-specific"
  const missingHtml = missing.map(f => `<li>${esc(f.key.replace(/_/g," "))}: ${esc(f.value)}</li>`);
  estimated.forEach(f => missingHtml.push(`<li>${esc(f.key.replace(/_/g," "))}: ${esc(f.value)} <span class="src">(regional estimated context)</span></li>`));
  $("missingList").innerHTML = missingHtml.join("");
}

// ---------- shake scenario ----------
let simState = null; // { times, disp, drift, accel, spec, maxDisp, maxDrift, hypo }
let anim = { playing: false, index: 0, raf: null, startTime: null, pausedAt: 0 };
let currentMultiplier = 1.0;

function initScenario(){
  // run both model variants up front
  const base = AftershockModel.runSimulation(AftershockModel.DEFAULT_SPEC, 1.0);
  const hypo = AftershockModel.runSimulation(AftershockModel.DEFAULT_SPEC, 0.5);
  simState = {
    base, hypo,
    maxDispBase: AftershockModel.maxAbsPerFloor(base.floorDisp),
    maxDispHypo: AftershockModel.maxAbsPerFloor(hypo.floorDisp),
    maxDriftBase: AftershockModel.maxAbsPerInterface(base.drift),
    maxDriftHypo: AftershockModel.maxAbsPerInterface(hypo.drift),
  };
  const n = simState.base.time.length;
  $("scrubber").max = n - 1;
  $("scrubber").value = 0;
  renderAssumptions();
  renderPlot(0);
  renderStage(0);
  updateScrubLabel(0);
  setupScenarioControls();
}

function renderAssumptions(){
  const list = $("assumptionList");
  list.innerHTML = BUILDING.scenario.assumptions.map(a => `<li>${esc(a)}</li>`).join("");
}

function toggleAssumptions(){
  const box = $("assumptions");
  const btn = $("btnAssumptions");
  const hidden = box.style.display === "none";
  box.style.display = hidden ? "block" : "none";
  btn.textContent = hidden ? "Hide assumptions &amp; limitations" : "Show assumptions &amp; limitations";
}

function setupScenarioControls(){
  $("btnPlay").onclick = () => { anim.playing = !anim.playing; $("btnPlay").textContent = anim.playing ? "&#9724;" : "&#9658;"; if (anim.playing) tick(); };
  $("btnRst").onclick = () => { anim.playing = false; anim.index = 0; anim.pausedAt = 0; $("btnPlay").textContent = "&#9658;"; $("scrubber").value = 0; renderFrame(0); };
  $("btnAssumptions").onclick = toggleAssumptions;
  $("scrubber").oninput = (e) => { anim.playing = false; anim.index = Number(e.target.value); anim.pausedAt = anim.index; $("btnPlay").textContent = "&#9658;"; renderFrame(anim.index); };
  $("scenarioSel").onchange = () => { /* only one scenario preloaded; kept for MVP structure */ renderFrame(anim.index); };
  $("btnHypo").onclick = () => {
    currentMultiplier = currentMultiplier === 1.0 ? 0.5 : 1.0;
    $("btnHypo").textContent = currentMultiplier + "&#215;";
    $("btnHypo").classList.toggle("btn--active", currentMultiplier !== 1.0);
    renderFrame(anim.index);
    renderPlot(anim.index);
  };
}

function tick(){
  if (!anim.playing) return;
  const n = simState.base.time.length;
  anim.index++;
  if (anim.index >= n){ anim.index = n - 1; anim.playing = false; $("btnPlay").textContent = "&#9658;"; }
  $("scrubber").value = anim.index;
  renderFrame(anim.index);
  anim.raf = requestAnimationFrame(() => {
    // step roughly real-time: 50 fps visual, but advance one model step per frame
    if (anim.playing) tick();
  });
}

function renderFrame(index){
  const active = currentMultiplier === 1.0 ? simState.base : simState.hypo;
  const disp = active.floorDisp[index];
  const nFloors = disp.length;
  // scale for display (meters -> px). Cap so floors stay on stage.
  const maxD = currentMultiplier === 1.0 ? simState.maxDispBase : simState.maxDispHypo;
  const scalePx = 90; // px per meter at max, scaled down
  const stage = $("stage");
  // remove existing floors except ground/storeys
  // rebuild floors each frame for correct transforms
  const floors = stage.querySelectorAll(".floor");
  for (let j = 0; j < nFloors; j++){
    const f = floors[j];
    if (!f) continue;
    const shiftM = disp[j];
    const maxShift = maxD[j] || 1;
    const px = (shiftM / maxShift) * scalePx;
    f.style.transform = `translateX(${px}px)`;
    const inner = f.querySelector(".floor-inner");
    if (inner) inner.textContent = shiftM.toFixed(3) + " m";
  }
  renderPlot(index);
  updateScrubLabel(index);
}

function renderStage(index){
  const nFloors = AftershockModel.DEFAULT_SPEC.numFloors;
  const stage = $("stage");
  stage.innerHTML = `
    <div class="ground"></div>
    ${Array.from({length: nFloors}, (_, j) => {
      const label = j === 0 ? "Ground floor" : `Floor ${j + 1}`;
      return `<div class="storey"></div><div class="floor"><div class="tag">${esc(label)}</div><div class="floor-inner">0.000 m</div></div>`;
    }).join("")}
  `;
  renderFrame(index);
}

function updateScrubLabel(index){
  const t = simState.base.time[index];
  $("scrubVal").textContent = t.toFixed(2);
}

function renderPlot(index){
  const svg = $("plot");
  const wrap = $("plotWrap");
  const w = wrap.clientWidth || 600;
  const h = 210;
  const active = currentMultiplier === 1.0 ? simState.base : simState.hypo;
  const times = active.time;
  const nFloors = active.floorDisp[0].length;
  const maxD = currentMultiplier === 1.0 ? simState.maxDispBase : simState.maxDispHypo;
  const globalMax = Math.max(...maxD) || 1;
  const svgNS = "http://www.w3.org/2000/svg";
  while (svg.firstChild) svg.removeChild(svg.firstChild);
  svg.setAttribute("width", w); svg.setAttribute("height", h);

  const pad = { l: 45, r: 20, t: 22, b: 30 };
  const plotW = w - pad.l - pad.r;
  const plotH = h - pad.t - pad.b;

  // axes
  const axis = document.createElementNS(svgNS, "path");
  axis.setAttribute("d", `M${pad.l},${pad.t} L${pad.l},${h - pad.b} L${w - pad.r},${h - pad.b}`);
  axis.setAttribute("stroke", "#9fb0bd"); axis.setAttribute("stroke-width", "1");
  svg.appendChild(axis);

  // x axis labels
  const tMin = times[0], tMax = times[times.length - 1];
  for (const tx of [0, tMax / 2, tMax]){
    const x = pad.l + (tx - tMin) / (tMax - tMin) * plotW;
    const txEl = document.createElementNS(svgNS, "text");
    txEl.setAttribute("x", x); txEl.setAttribute("y", h - 8); txEl.setAttribute("text-anchor", "middle");
    txEl.setAttribute("fill", "#5b626b"); txEl.setAttribute("font-size", "10");
    txEl.textContent = tx.toFixed(0);
    svg.appendChild(txEl);
  }
  const xl = document.createElementNS(svgNS, "text");
  xl.setAttribute("x", pad.l + plotW / 2); xl.setAttribute("y", h - 2);
  xl.setAttribute("text-anchor", "middle"); xl.setAttribute("fill", "#5b626b"); xl.setAttribute("font-size", "10");
  xl.textContent = "Time (s)";
  svg.appendChild(xl);

  // y axis labels
  for (const vy of [-globalMax, 0, globalMax]){
    const y = h - pad.b - (vy + globalMax) / (2 * globalMax) * plotH;
    const tyEl = document.createElementNS(svgNS, "text");
    tyEl.setAttribute("x", pad.l - 8); tyEl.setAttribute("y", y + 4);
    tyEl.setAttribute("text-anchor", "end"); tyEl.setAttribute("fill", "#5b626b"); tyEl.setAttribute("font-size", "10");
    tyEl.textContent = vy.toFixed(2);
    svg.appendChild(tyEl);
  }
  const yl = document.createElementNS(svgNS, "text");
  yl.setAttribute("x", pad.l - 40); yl.setAttribute("y", pad.t + plotH / 2);
  yl.setAttribute("text-anchor", "middle"); yl.setAttribute("fill", "#5b626b"); yl.setAttribute("font-size", "10");
  yl.setAttribute("transform", `rotate(-90 ${pad.l - 40},${pad.t + plotH / 2})`);
  yl.textContent = "Relative displacement (m)";
  svg.appendChild(yl);

  // lines per floor
  const colors = ["#0b6e4f","#1f5c99","#8a6d1b","#a33a3a","#6b5b95"];
  for (let j = 0; j < nFloors; j++){
    const pts = [];
    for (let i = 0; i < times.length; i++){
      const x = pad.l + (times[i] - tMin) / (tMax - tMin) * plotW;
      const y = h - pad.b - (active.floorDisp[i][j] + globalMax) / (2 * globalMax) * plotH;
      pts.push(`${x},${y}`);
    }
    const poly = document.createElementNS(svgNS, "polyline");
    poly.setAttribute("points", pts.join(" "));
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", colors[j % colors.length]);
    poly.setAttribute("stroke-width", "1.4");
    poly.setAttribute("opacity", "0.75");
    svg.appendChild(poly);
    // floor label at end
    const endX = pad.l + plotW - 4;
    const endY = h - pad.b - (active.floorDisp[times.length - 1][j] + globalMax) / (2 * globalMax) * plotH;
    const fl = document.createElementNS(svgNS, "text");
    fl.setAttribute("x", endX); fl.setAttribute("y", endY);
    fl.setAttribute("fill", colors[j]); fl.setAttribute("font-size", "9"); fl.setAttribute("font-weight", "700");
    fl.textContent = `F${j + 1}`;
    svg.appendChild(fl);
  }

  // playhead
  const tx = pad.l + (times[index] - tMin) / (tMax - tMin) * plotW;
  const ph = document.createElementNS(svgNS, "line");
  ph.setAttribute("x1", tx); ph.setAttribute("y1", pad.t); ph.setAttribute("x2", tx); ph.setAttribute("y2", h - pad.b);
  ph.setAttribute("stroke", "#a33a3a"); ph.setAttribute("stroke-width", "1.6"); ph.setAttribute("stroke-dasharray", "6 4");
  svg.appendChild(ph);
}

// ---------- report ----------
function renderReport(){
  const b = BUILDING.building;
  const sc = BUILDING.scenario;
  const documented = b.facts.filter(f => f.status === "documented");
  const unknowns = b.facts.filter(f => f.status === "unknown");
  const estimated = b.facts.filter(f => f.status === "estimated");
  const assumed = b.facts.filter(f => f.status === "assumed");

  // safety check: ensure no safety-verdict language in report content
  const reportText = JSON.stringify({ documented, unknowns, estimated, assumed, scenario: sc });
  if (hasSafetyVerdict(reportText)){
    console.error("Safety-verdict language detected in report content; aborting render.");
    $("reportBody").innerHTML = "<div class='alert'>Report generation blocked: content failed safety-language check.</div>";
    return;
  }

  const srcLinks = (facts) => facts.map(f => {
    if (!f.source_url) return "";
    return `<li><a href="${esc(f.source_url)}" target="_blank" rel="noopener">${esc(f.source_title)}</a> <span class="src">(checked ${esc(f.source_checked_at)})</span></li>`;
  }).filter(Boolean).join("");

  const questions = [
    "Are structural drawings or a retrofit evaluation available?",
    "What is the current permit or inspection status?",
    "Has the building been materially altered since the public record was created?",
    "Which information would a qualified structural engineer need to review?",
    "Is there a site-specific geotechnical report for the soil conditions?"
  ];

  const multiplierLabel = currentMultiplier === 1.0 ? "1.0× (baseline)" : currentMultiplier + "× (hypothetical ground-floor stiffness)";

  $("reportBody").innerHTML = `
    <h3>Report for ${esc(b.address)}</h3>
    <p><b>Parcel:</b> ${esc(b.parcel_id)} &middot; <b>Neighborhood:</b> ${esc(b.neighborhood)} &middot; <b>Board District:</b> ${esc(b.board_of_supervisors_district)}</p>

    <h3>Documented facts</h3>
    <ul>${documented.map(f => `<li><b>${esc(f.key.replace(/_/g," "))}:</b> ${esc(f.value)} ${srcHtml(f)} ${f.notes ? `<br><span class="src">${esc(f.notes)}</span>` : ""}</li>`).join("")}</ul>

    <h3>Estimated context</h3>
    <ul>${estimated.map(f => `<li><b>${esc(f.key.replace(/_/g," "))}:</b> ${esc(f.value)} ${srcHtml(f)} <span class="src">Regional estimate only &mdash; not a site-specific conclusion.</span></li>`).join("")}</ul>

    <h3>Unknowns</h3>
    <ul>${unknowns.map(f => `<li><b>${esc(f.key.replace(/_/g," "))}:</b> ${esc(f.value)} ${f.notes ? `<br><span class="src">${esc(f.notes)}</span>` : ""}</li>`).join("")}</ul>

    <h3>Source links</h3>
    <ul>${srcLinks(b.facts)}</ul>

    <h3>Illustrative shake scenario</h3>
    <p><b>Label:</b> ${esc(sc.label)}</p>
    <p><b>Input:</b> ${esc(sc.input_record_source)}</p>
    <p><b>Units:</b> ${esc(sc.input_units)}</p>
    <p><b>Hypothetical parameter:</b> ground-floor modeled stiffness = ${esc(multiplierLabel)}. This changes only the educational model &mdash; it does not represent an actual retrofit or this property&rsquo;s response.</p>
    <p class="src"><b>Limitation:</b> ${esc(sc.validation_note)} Illustrative model output &mdash; not a structural safety assessment.</p>

    <h3>Model assumptions</h3>
    <ul>${sc.assumptions.map(a => `<li>${esc(a)}</li>`).join("")}</ul>

    <h3>Neutral follow-up questions for a qualified professional</h3>
    <div>${questions.map(q => `<div class="q">${esc(q)}</div>`).join("")}</div>

    <p class="src" style="margin-top:12px;font-size:11.5px;">
      AFTERSHOCK is a public-record prototype, not an engineering determination. It does not predict collapse, damage, habitability, or failure, and provides no retrofit design or construction instruction.
    </p>
  `;
}

$("btnCopy").onclick = () => {
  const text = $("reportBody").innerText;
  navigator.clipboard.writeText(text).then(() => { $("btnCopy").textContent = "Copied!"; setTimeout(() => $("btnCopy").textContent = "Copy report text", 1500); });
};
$("btnPrint").onclick = () => window.print();

// ---------- init ----------
renderHeader();
renderEvidence();
renderKnownMissing();
initScenario();
renderReport();
