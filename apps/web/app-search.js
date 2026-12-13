/* AFTERSHOCK app-search.js — "Test on your building" state machine.

States:
  A. Search — address input, debounced results, plan-status chips
  B. Processing — poll run status, pipeline rail
  C. Human review — plan viewer + geometry overlay + scale
  D. 3D model + shake — canvas visualization, seismograph, play/pause

All fields carry provenance. No safety verdicts anywhere.
*/

const API = "http://localhost:8000/api";

const searchState = {
  stage: "A", // A | B | C | D
  runId: null,
  building: null,
  blueprint: null,
  comparison: null,
  model: null,
  report: null,
  selectedResult: null,
  searchDebounce: null,
  reviewTool: "wall",
  drag: { active: false, startX: 0, startY: 0, ox: 0, oy: 0 },
  hypo: 1.0,
  play: false,
  animFrame: null,
  exag: 10,
  record: "loma_prieta",
  pga: 1.0,
};

const $ = (id) => document.getElementById(id);
const toast = (msg, ms=2500, isError=false)=>{
  const t=$("toast"); t.textContent=msg; t.className="toast" + (isError?" error":"") + " show";
  setTimeout(()=>t.classList.remove("show"), ms);
};

async function api(path, opts={}){
  const headers = {};
  if (opts.body && !(opts.body instanceof FormData)) headers["Content-Type"]="application/json";
  const res = await fetch(API + path, { ...opts, headers });
  if (!res.ok){
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch(_){}
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  const ct = res.headers.get("content-type")||"";
  if (ct.includes("application/json")) return res.json();
  return res.text();
}

// ---------- State machine ----------

app.newTest = function(){
  searchState.stage = "A";
  searchState.runId = null;
  searchState.building = null;
  searchState.blueprint = null;
  searchState.comparison = null;
  searchState.model = null;
  searchState.report = null;
  searchState.selectedResult = null;
  $("stageTitle").textContent = "Search a San Francisco address";
  $("stageMeta").textContent = "Illustrative model output &mdash; not a structural safety assessment.";
  $("emptyState").style.display = "flex";
  $("processingState").style.display = "none";
  $("reviewState").style.display = "none";
  $("modelState").style.display = "none";
  $("resultsList").innerHTML = "";
  $("noMatch").style.display = "none";
  $("searchInput").value = "";
  $("searchHint").textContent = "";
  renderRail([]);
  renderReportCard(null);
  toast("New test started.");
};

app.collapseRail = function(){
  const rail = document.querySelector(".rail");
  if (rail.style.width === "64px") {
    rail.style.width = "240px";
  } else {
    rail.style.width = "64px";
  }
};

app.setReviewTool = function(tool){
  searchState.reviewTool = tool;
  ["wall","door","window","unknown_mark"].forEach(t=>{
    const el = $("tool"+t.charAt(0).toUpperCase()+t.slice(1));
    if(el) el.classList.toggle("btn--primary", t===tool);
    if(el) el.classList.toggle("btn--outline", t!==tool);
  });
};

// ---------- Search (State A) ----------

app.search = async function(q){
  if (!q || q.length < 2){
    $("resultsList").innerHTML = "";
    $("noMatch").style.display = "none";
    return;
  }
  $("searchHint").textContent = "Searching&hellip;";
  try {
    const data = await api(`/api/address/search?q=${encodeURIComponent(q)}`);
    $("searchHint").textContent = data.cached ? "(cached)" : "";
    renderResults(data.results || []);
  } catch(e){
    $("searchHint").textContent = "Search unavailable.";
    $("resultsList").innerHTML = "";
  }
};

// Wire up search input
$("searchInput").addEventListener("keypress", function(e){
  if (e.key === "Enter") {
    e.preventDefault();
    app.search($("searchInput").value);
  }
});
$("searchInput").addEventListener("input", function(){
  const q = $("searchInput").value;
  if (q.length >= 2) {
    app.search(q);
  } else if (q.length === 0) {
    $("resultsList").innerHTML = "";
    $("noMatch").style.display = "none";
    $("searchHint").textContent = "";
  }
});

app.selectResult = function(result){
  searchState.selectedResult = result;
  // Highlight selected
  Array.from($("resultsList").children).forEach(el=>{
    el.classList.toggle("selected", el.dataset.id === result.id || el.dataset.id === result.address);
  });

  if (result.floor_plans && result.floor_plans.length > 0) {
    // Has floor plan — go straight to model state (prepared building)
    searchState.building = result;
    searchState.stage = "D";
    $("stageTitle").textContent = result.address;
    $("stageMeta").textContent = "Representative plan (matched stand-in, not this building&rsquo;s actual plan). Illustrative model output &mdash; not a structural safety assessment.";
    $("emptyState").style.display = "none";
    $("processingState").style.display = "none";
    $("reviewState").style.display = "none";
    $("modelState").style.display = "flex";
    initModelCanvas();
    renderReportCard(result);
    return;
  }

  // No plan — go to upload (State B → C)
  showUploadFromSearch(result);
};

app.showUploadFromSearch = function(result){
  searchState.building = result;
  searchState.stage = "B";
  $("stageTitle").textContent = "Upload floor plan";
  $("stageMeta").textContent = "No plan on file — upload required for 3D model.";
  $("emptyState").style.display = "none";
  $("processingState").style.display = "flex";
  $("procMsg").textContent = "Ready to upload floor plan.";
  $("procStep").textContent = "upload";

  // Show upload UI inline in the empty state area
  $("emptyState").style.display = "flex";
  $("emptyState").innerHTML = `
    <div class="search-card" style="max-width:420px;">
      <div class="search-label">Upload floor plan for <span style="font-family:'JetBrains Mono Variable',monospace;font-size:11px;">${result.address}</span></div>
      <input type="file" id="searchPlanFile" accept="image/*,.pdf">
      <div class="scale-field" style="margin-top:12px;">
        <label>Scale (px per known unit)</label>
        <div class="scale-inputs">
          <input type="number" id="searchScaleValue" placeholder="e.g. 100">
          <input type="text" id="searchScaleUnits" placeholder="m">
        </div>
        <button class="btn btn--small btn--full" onclick="app.uploadSearchPlan()" style="margin-top:8px;">Set scale &amp; upload</button>
      </div>
      <div class="scale-note" style="margin-top:6px;">PNG, JPG, PDF (max 25 MB). Scale unknown → model stays blocked.</div>
    </div>
    <div class="results-list" style="margin-top:16px;">
      <div class="result-item" style="cursor:default;border-color:var(--line-2);">
        <div class="result-info">
          <div class="result-addr">${result.address}</div>
          <div class="result-detail">Block ${result.block} · Lot ${result.lot} · ${result.stories || "?"} stories · ${result.year_built || "?"} built</div>
        </div>
        <span class="result-chip result-chip--${result.soft_story ? "representative" : "noplan"}">${result.soft_story ? "Soft-story: " + result.soft_story.status : "No plan — upload"}</span>
      </div>
    </div>
  `;
  $("processingState").style.display = "none";
};

app.uploadSearchPlan = async function(){
  const file = $("searchPlanFile").files[0];
  if (!file){ toast("Select a floor plan file first.", 0, true); return; }
  const sv = parseFloat($("searchScaleValue").value);
  const su = $("searchScaleUnits").value || "m";

  try {
    // Create run
    const created = await api("/runs", {
      method:"POST", body: JSON.stringify({
        user_metadata:{ address: searchState.building.address, mode: "plan", name: searchState.building.address }
      })
    });
    searchState.runId = created.runId;

    // Upload plan
    const fd = new FormData();
    fd.append("plan", file, file.name);
    fd.append("address", searchState.building.address);
    fd.append("name", searchState.building.address);
    fd.append("mode", "plan");
    fd.append("settings", "{}");
    await api(`/runs/${searchState.runId}/upload`, { method:"POST", body: fd });

    // Set scale if provided
    if (sv) {
      await api(`/runs/${searchState.runId}/register`, {
        method:"POST", body: JSON.stringify({ scale_value: sv, scale_units: su })
      });
    }

    // Trigger pipeline
    await api(`/runs/${searchState.runId}/run`, { method:"POST" });
    toast("Uploaded. Pipeline running.");
    app.poll();
  } catch(e){
    toast("Upload failed: " + e.message, 0, true);
  }
};

// ---------- Processing (State B) ----------

app.poll = async function(){
  if (!searchState.runId) return;
  try {
    const run = await api(`/runs/${searchState.runId}`);
    renderRail(run.steps || []);
    const steps = {};
    (run.steps||[]).forEach(s=>steps[s.name]=s.status);
    $("procMsg").textContent = run.status || "unknown";
    $("procStep").textContent = (run.current_step || "").replace(/_/g," ");

    if (run.status === "done" || run.status === "error") {
      await Promise.all([
        app.fetchBlueprint(),
        app.fetchComparison(),
        app.fetchModel(),
        app.fetchReport(),
      ]);
      searchState.stage = run.status === "error" ? "C" : "D";
      if (searchState.stage === "C") {
        $("processingState").style.display = "none";
        $("reviewState").style.display = "flex";
        renderPlanView();
        renderReviewCounters();
      } else {
        $("processingState").style.display = "none";
        $("reviewState").style.display = "none";
        $("modelState").style.display = "flex";
        initModelCanvas();
        renderReportCard(searchState.building);
      }
      return;
    }
    setTimeout(()=>app.poll(), 1500);
  } catch(e){
    setTimeout(()=>app.poll(), 1500);
  }
};

app.fetchBlueprint = async function(){
  try { searchState.blueprint = await api(`/runs/${searchState.runId}/blueprint`); } catch(e){ searchState.blueprint = null; }
};
app.fetchComparison = async function(){
  try { searchState.comparison = await api(`/runs/${searchState.runId}/compare`); } catch(e){ searchState.comparison = null; }
};
app.fetchModel = async function(){
  try { searchState.model = await api(`/runs/${searchState.runId}/model`); } catch(e){ searchState.model = null; }
};
app.fetchReport = async function(){
  try {
    searchState.report = await api(`/runs/${searchState.runId}/report`);
    if (searchState.building) {
      searchState.report.documented_public_record = searchState.building;
    }
  } catch(e){ searchState.report = null; }
};

// ---------- Review (State C) ----------

app.setScale = async function(){
  if (!searchState.runId) return;
  const v = parseFloat($("scaleValue").value);
  const su = $("scaleUnits").value || "m";
  if (!v){ toast("Enter a scale value.", 0, true); return; }
  try {
    const reg = await api(`/runs/${searchState.runId}/register`, {
      method:"POST", body: JSON.stringify({ scale_value: v, scale_units: su })
    });
    await app.fetchBlueprint();
    await app.fetchComparison();
    renderPlanView();
    renderReviewCounters();
    toast("Scale set. " + (reg.registered ? "Registered — model unblocked." : "Awaiting registration."));
    if (reg.registered && searchState.model) {
      // Model can now run
    }
  } catch(e){ toast("Scale failed: " + e.message, 0, true); }
};

app.saveReview = async function(){
  if (!searchState.runId || !searchState.blueprint) return toast("No blueprint to save.");
  try {
    await api(`/runs/${searchState.runId}/review`, {
      method:"POST", body: JSON.stringify({ blueprint: searchState.blueprint })
    });
    await app.fetchBlueprint();
    renderPlanView();
    renderReviewCounters();
    toast("Review saved.");
  } catch(e){ toast("Save failed: " + e.message, 0, true); }
};

app.deleteSelected = async function(){
  if (!searchState.selectedElementId) return toast("No element selected.");
  if (!searchState.blueprint) return;
  searchState.blueprint.elements = searchState.blueprint.elements.filter(e=>e.id!==searchState.selectedElementId);
  searchState.selectedElementId = null;
  await app.saveReview();
};

app.renderPlanView = function(){
  const bp = searchState.blueprint;
  const container = $("planView")?.querySelector(".plan-view");
  const img = $("planImg");
  const svg = $("planSvg");
  if (!bp || !bp.image) return;
  const runId = searchState.runId;
  img.src = `${API}/runs/${runId}/artifacts/normalized/plan.png?t=${Date.now()}`;
  img.onload = ()=>{
    if(svg){ svg.style.width = img.clientWidth + "px"; svg.style.height = img.clientHeight + "px"; }
  };
  svg.innerHTML = "";
  const svgNS = "http://www.w3.org/2000/svg";
  (bp.elements||[]).forEach(el=>{
    const clsBase = "el " + (el.human_review==="accepted"?"confirmed": el.human_review==="human_added"?"human-added":"");
    if (el.geometry.kind === "rect" && el.geometry.rect_px){
      const [x,y,w,h] = el.geometry.rect_px;
      const rect = document.createElementNS(svgNS,"rect");
      rect.setAttribute("class", clsBase + (searchState.selectedElementId===el.id?" selected":""));
      rect.setAttribute("x",x); rect.setAttribute("y",y); rect.setAttribute("width",w); rect.setAttribute("height",h);
      rect.setAttribute("data-id", el.id);
      rect.onclick = (ev)=>{ ev.stopPropagation(); app.selectElement(el.id); };
      svg.appendChild(rect);
    } else if (el.geometry.points_px && el.geometry.points_px.length >= 2){
      const poly = document.createElementNS(svgNS,"polyline");
      poly.setAttribute("points", el.geometry.points_px.map(p=>p.join(",")).join(" "));
      poly.setAttribute("class", clsBase + (searchState.selectedElementId===el.id?" selected":""));
      poly.setAttribute("data-id", el.id);
      poly.onclick = (ev)=>{ ev.stopPropagation(); app.selectElement(el.id); };
      svg.appendChild(poly);
    }
  });
  const confirmed = bp.counters?.human_confirmed||0;
  const added = bp.counters?.human_added||0;
  const unresolved = bp.counters?.unresolved||0;
  $("reviewCounters").innerHTML = `
    <div>Human-confirmed: <b>${confirmed}</b></div>
    <div>Human-added: <b>${added}</b></div>
    <div>Automated candidates: <b>${unresolved}</b></div>
  `;
};

app.selectElement = function(id){
  searchState.selectedElementId = id;
  app.renderPlanView();
};

app.renderReviewCounters = function(){
  // Already rendered in renderPlanView
};

// ---------- Model / Shake (State D) ----------

function initModelCanvas(){
  const canvas = $("modelCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  // Draw empty state
  ctx.fillStyle = "#14171C"; ctx.fillRect(0,0,canvas.width,canvas.height);
  ctx.fillStyle = "#8A9099"; ctx.font = "14px 'JetBrains Mono Variable', monospace";
  ctx.textAlign = "center";
  ctx.fillText("3D model — illustrative relative movement", canvas.width/2, canvas.height/2);
}

app.toggleViewMode = function(){
  toast("Photo / X-ray toggle — illustrative only.");
};

app.setCine = function(mode){
  Array.from($("cineBar").children).forEach(b=>b.classList.toggle("active", b.textContent.toLowerCase() === mode));
  toast("Cine mode: " + mode);
};

app.togglePlay = function(){
  searchState.play = !searchState.play;
  if (searchState.play) runAnimLoop();
};

app.prevRecord = function(){
  const records = ["loma_prieta","northridge","south_napa"];
  const i = records.indexOf(searchState.record);
  searchState.record = records[(i - 1 + records.length) % records.length];
  $("recordSelect").value = searchState.record;
  toast("Record: " + searchState.record);
};

function runAnimLoop(){
  if (!searchState.play) return;
  const model = searchState.model;
  if (!model || !model.outputs) return;
  const disp = model.outputs.relative_displacement_m;
  const time = model.outputs.time_s;
  const n = disp[0].length;
  const canvas = $("modelCanvas");
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#14171C"; ctx.fillRect(0,0,canvas.width,canvas.height);
  // Simple story bars showing displacement
  const maxD = Math.max(...model.outputs.peak_relative_displacement_m) || 1;
  const tMax = time[time.length-1];
  // Use latest time step
  const lastDisp = disp[disp.length-1];
  const barW = (canvas.width - 80) / n;
  for (let f=0; f<n; f++){
    const d = lastDisp[f];
    const h = (Math.abs(d) / maxD) * (canvas.height - 100);
    const x = 40 + f * barW;
    const y = canvas.height - 50 - h;
    const drift = model.outputs.peak_story_drift_ratio[f] || 0;
    const adrift = Math.abs(drift);
    let color = varGreen;
    if (adrift > 0.02) color = varRed;
    else if (adrift > 0.01) color = varOrange;
    else if (adrift > 0.005) color = varYellow;
    else color = varGreen;
    ctx.fillStyle = color;
    ctx.fillRect(x, y, barW - 4, h);
    ctx.fillStyle = "#8A9099"; ctx.font = "10px 'JetBrains Mono Variable', monospace";
    ctx.fillText("F"+(f+1), x + 2, canvas.height - 32);
  }
  searchState.animFrame = requestAnimationFrame(()=>{
    if (searchState.play) runAnimLoop();
  });
}

const varGreen = "var(--green)";
const varYellow = "var(--yellow)";
const varOrange = "var(--orange)";
const varRed = "var(--red)";

app.renderModelMeta = function(){
  const m = searchState.model;
  if (!m) return;
  const i = m.inputs;
  $("modelMeta").innerHTML = `
    <div class="mono" style="font-size:11px;">
      Floors: ${i.n_floors} &middot; dt: ${i.dt_s}s &middot; ${i.integration}<br>
      Ground motion: ${i.ground_motion_source} (${i.ground_motion_status})<br>
      <span style="color:var(--orange);">Hypothetical stiffness multiplier: ${i.hypothetical_stiffness_multiplier}× — model only, not a retrofit.</span><br>
      ${i.validation_note}
    </div>
  `;
  const warn = [];
  if (i.property_specific === false) warn.push("Not property-specific — assumed defaults.");
  if (i.ground_motion_status === "synthetic") warn.push("Synthetic ground motion — not a verified record for this site.");
  $("modelWarn").textContent = warn.join(" ");
};

// ---------- Report card ----------

app.renderReportCard = function(building){
  const rb = $("reportBody");
  if (!rb) return;
  if (!building && !searchState.report) {
    rb.innerHTML = `<div class="small">No data yet. Search an address or upload a floor plan.</div>`;
    return;
  }
  const b = building || searchState.building;
  const rep = searchState.report;
  let html = `<div class="mono" style="font-size:11px;">Run ${searchState.runId || "—"}</div>`;
  html += `<h3>Building</h3>`;
  if (b) {
    html += `<div style="font-size:12px;font-weight:700;margin-bottom:4px;">${b.address || "—"}</div>`;
    html += `<div class="small mono">${b.parcel_id || b.parcel_number || "—"} &middot; ${b.block || "—"}/${b.lot || "—"} &middot; ${b.neighborhood || "—"}</div>`;
    if (b.facts) {
      html += `<ul>`;
      b.facts.forEach(f=>{
        html += `<li><b>${f.key.replace(/_/g," ")}:</b> ${f.value} <span class="badge badge--${f.status}">${f.status}</span></li>`;
      });
      html += `</ul>`;
    }
  }
  html += `<h3>Record provenance</h3>`;
  html += `<ul>`;
  if (b && b.facts) {
    b.facts.forEach(f=>{
      html += `<li>${f.source_title} <span class="badge badge--${f.status}">${f.status}</span> <a href="${f.source_url}" target="_blank">source</a></li>`;
    });
  }
  html += `</ul>`;
  if (rep && rep.limitations_and_safety_boundary) {
    html += `<h3>Limitations</h3>`;
    html += `<div class="alert">${rep.limitations_and_safety_boundary.join("<br>")}</div>`;
  }
  rb.innerHTML = html;
};

// ---------- Rail ----------

function renderRail(steps){
  const container = $("railSteps");
  if (!container) return;
  const order = ["ingest","render","normalize","parse","review","register","compare","model","report"];
  const labels = {
    ingest:"Ingest", render:"Render", normalize:"Normalize", parse:"Parse",
    review:"Review", register:"Register", compare:"Compare", model:"Model", report:"Report"
  };
  let html = "";
  order.forEach((name, i)=>{
    const st = steps.find(s=>s.name===name) || {status:"pending"};
    const cls = "step " + (st.status || "pending");
    let msg = labels[name];
    if (st.warning) msg += " — " + st.warning;
    let timeTxt = "";
    if (st.completed_at && st.started_at) {
      const ms = new Date(st.completed_at) - new Date(st.started_at);
      timeTxt = (ms/1000).toFixed(1) + "s";
    }
    html += `<div class="${cls}">
      <div class="step-num">${i+1}</div>
      <div class="step-msg">${msg}</div>
      <div class="step-time">${timeTxt}</div>
    </div>`;
  });
  container.innerHTML = html;
}

// ---------- Expose on window.app ----------
app.renderPlanView = app.renderPlanView || function(){};
app.renderModelMeta = app.renderModelMeta || function(){};
app.renderReportCard = app.renderReportCard || function(){};

window.app = app;
