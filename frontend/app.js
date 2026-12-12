/* AFTERSHOCK frontend — single-page app talking to the FastAPI backend.
   Launch backend: python3 -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
   Then open frontend/index.html (served from repo root or opened directly). */

const API = "http://localhost:8000/api";

const state = {
  runId: null,
  run: null,
  blueprint: null,
  comparison: null,
  model: null,
  report: null,
  building: null,
  selectedElementId: null,
  reviewTool: "wall",
  drag: { active: false, startX: 0, startY: 0, ox: 0, oy: 0 },
  hypo: 1.0,
  imgDims: { w: 0, h: 0 },
};

const $ = (id) => document.getElementById(id);
const toast = (msg, ms=2500, isError=false)=>{
  const t=$("toast"); t.textContent=msg; t.className = "toast" + (isError?" error":"") + " show";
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

const app = {
  async loadDemo(){
    try {
      const d = await api("/demo");
      state.runId = d.runId;
      state.building = d.building;
      $("runIdBox").textContent = "Run: " + d.runId;
      $("runIdBox").classList.remove("hidden");
      $("runBtn").disabled = false;
      await app.fetchRun();
      app.showViewer();
      toast("Prepared demo loaded. Pipeline running.");
    } catch(e){ toast("Demo load failed: "+e.message, 0, true); alert(e.message); }
  },

  async upload(ev){
    ev.preventDefault();
    const planFile = $("planFile").files[0];
    const evFiles = Array.from($("evidenceFiles").files||[]);
    if (!planFile && evFiles.length===0){
      toast("Select a plan/blueprint first.", 0, true);
      return;
    }
    $("uploadBtn").disabled = true; $("uploadBtn").textContent = "Uploading…";
    try {
      // create run first
      const created = await api("/runs", { method:"POST", body: JSON.stringify({user_metadata:{address:$("addrInput").value, mode:$("modeSel").value}}) });
      state.runId = created.runId;
      $("runIdBox").textContent = "Run: " + state.runId;
      $("runIdBox").classList.remove("hidden");

      // ONE multipart request with all files
      const fd = new FormData();
      if (planFile) fd.append("plan", planFile, planFile.name);
      evFiles.forEach((f,i)=>fd.append("evidence_images", f, f.name));
      fd.append("address",$("addrInput").value);
      fd.append("name","");
      fd.append("mode",$("modeSel").value);
      fd.append("settings","{}");

      const res = await api(`/runs/${state.runId}/upload`, { method:"POST", body: fd });
      $("runBtn").disabled = false;
      toast("Uploaded. " + res.ingested + " file(s) tracked.");
    } catch(e){ toast("Upload failed: "+e.message, 0, true); alert(e.message); }
    finally{ $("uploadBtn").disabled = false; $("uploadBtn").textContent = "Create run &amp; upload"; }
  },

  async triggerPipeline(){
    try {
      await api(`/runs/${state.runId}/run`, { method:"POST" });
      app.poll();
    } catch(e){ toast("Pipeline trigger failed: "+e.message, 0, true); }
  },

  async poll(){
    try {
      const run = await api(`/runs/${state.runId}`);
      state.run = run;
      $("statusText").textContent = run.status || "unknown";
      const steps = {};
      (run.steps||[]).forEach(s=>steps[s.name]=s.status);
      const done = ["ingest","render","normalize","parse","review","register","compare","model","report"];
      const pct = done.filter(s=>steps[s]==="done").length/done.length*100;
      $("progressFill").style.width = pct + "%";
      $("statusDetail").textContent = JSON.stringify(steps);
      const warnings = (run.warnings||[]).join("; ");
      if (warnings) $("statusDetail").textContent += " | " + warnings;
      const errors = (run.errors||[]).join("; ");
      if (errors){ $("statusDetail").textContent += " | ERRORS: " + errors; $("statusDetail").style.color="#a33a3a"; }

      if (run.status === "done" || run.status === "error") {
        await Promise.all([app.fetchBlueprint(), app.fetchComparison(), app.fetchModel(), app.fetchReport()]);
        app.renderAll();
        return;
      }
      setTimeout(()=>app.poll(), 800);
    } catch(e){
      setTimeout(()=>app.poll(), 800);
    }
  },

  async fetchRun(){
    state.run = await api(`/runs/${state.runId}`);
  },
  async fetchBlueprint(){
    try { state.blueprint = await api(`/runs/${state.runId}/blueprint`); } catch(e){ state.blueprint = null; }
  },
  async fetchComparison(){
    try { state.comparison = await api(`/runs/${state.runId}/compare`); } catch(e){ state.comparison = null; }
  },
  async fetchModel(){
    // GET stored model result (POST /model creates/reruns)
    try { state.model = await api(`/runs/${state.runId}/model`); } catch(e){ state.model = null; }
  },
  async fetchReport(){
    try {
      const rep = await api(`/runs/${state.runId}/report`);
      state.report = rep;
      // attach documented public record if available
      if (state.building) {
        state.report.documented_public_record = state.building.facts;
      }
    } catch(e){ state.report = null; }
  },

  showViewer(){ $("viewerCard").classList.remove("hidden"); },
  renderAll(){ /* defined in renderer.js */ }
};

// ---------- review canvas (select, drag, add, delete) ----------
const planView = $("planView");
const planImg = $("planImg");
const planSvg = $("planSvg");

planView.addEventListener("mousedown", (e)=>{
  if (app.state.reviewTool === "delete") return;
  const rect = planView.getBoundingClientRect();
  const x = e.clientX - rect.left;
  const y = e.clientY - rect.top;
  // scale to image coords
  const sx = planImg.naturalWidth > 0 ? planImg.naturalWidth / planImg.clientWidth : 1;
  const sy = planImg.naturalHeight > 0 ? planImg.naturalHeight / planImg.clientHeight : 1;
  const ix = x * sx; const iy = y * sy;

  if (app.state.reviewTool === "unknown_mark" || app.state.reviewTool === "wall" ||
      app.state.reviewTool === "door" || app.state.reviewTool === "window"){
    app.state.drag.active = true;
    app.state.drag.startX = ix; app.state.drag.startY = iy;
    app.state.drag.ox = ix; app.state.drag.oy = iy;
  }
}, {passive:false});

planView.addEventListener("mousemove", (e)=>{
  if (!app.state.drag.active) return;
  const rect = planView.getBoundingClientRect();
  const x = e.clientX - rect.left;
  const y = e.clientY - rect.top;
  const sx = planImg.naturalWidth > 0 ? planImg.naturalWidth / planImg.clientWidth : 1;
  const sy = planImg.naturalHeight > 0 ? planImg.naturalHeight / planImg.clientHeight : 1;
  app.state.drag.ox = x * sx;
  app.state.drag.oy = y * sy;
  app.drawPreview();
});

planView.addEventListener("mouseup", async (e)=>{
  if (!app.state.drag.active) return;
  app.state.drag.active = false;
  const tool = app.state.reviewTool;
  if (tool === "delete") return;
  // only save if we drew something meaningful
  const dx = Math.abs(app.state.drag.ox - app.state.drag.startX);
  const dy = Math.abs(app.state.drag.oy - app.state.drag.startY);
  if (dx < 4 && dy < 4) return;
  await app.addElement(tool, app.state.drag.startX, app.state.drag.startY, app.state.drag.ox, app.state.drag.oy);
  app.drawPreview();
});

planView.addEventListener("mouseleave", ()=>{ app.state.drag.active = false; });

app.drawPreview = function(){
  // clear any previous preview layer
  let prev = planSvg.querySelector(".preview");
  if (prev) prev.remove();
  if (!app.state.drag.active) return;
  const svgNS = "http://www.w3.org/2000/svg";
  const el = document.createElementNS(svgNS, "rect");
  const x = Math.min(app.state.drag.startX, app.state.drag.ox);
  const y = Math.min(app.state.drag.startY, app.state.drag.oy);
  const w = Math.abs(app.state.drag.ox - app.state.drag.startX);
  const h = Math.abs(app.state.drag.oy - app.state.drag.startY);
  el.setAttribute("class","preview"); el.setAttribute("x",x); el.setAttribute("y",y);
  el.setAttribute("width",w); el.setAttribute("height",h);
  el.setAttribute("fill","rgba(31,92,153,0.25)"); el.setAttribute("stroke","#1f5c99"); el.setAttribute("stroke-width","2");
  planSvg.appendChild(el);
};

app.addElement = async function(type, x1, y1, x2, y2){
  if (!app.state.runId || !app.state.blueprint) return;
  const x = Math.min(x1,x2); const y = Math.min(y1,y2);
  const w = Math.abs(x2-x1); const h = Math.abs(y2-y1);
  const el = {
    id: "elem-"+Date.now(),
    type: type,
    geometry: { kind: "rect", rect_px: [x, y, w, h] },
    thickness_px: null,
    source: "human_added",
    confidence: null,
    status: "estimated",
    human_review: "added",
    notes: "human-added "+type,
    structural_role: "unknown",
    vertical_continuity: "unknown",
    material: "unknown",
    foundation_connection: "unknown",
    evidence_status: "unknown",
  };
  app.state.blueprint.elements.push(el);
  app.state.selectedElementId = el.id;
  await app.saveReview();
};

app.selectElement = function(id){
  app.state.selectedElementId = id;
  app.renderPlanView();
  app.renderComparison();
};

app.deleteSelected = async function(){
  if (!app.state.selectedElementId) return toast("No element selected.");
  if (!app.state.blueprint) return;
  app.state.blueprint.elements = app.state.blueprint.elements.filter(e=>e.id!==app.state.selectedElementId);
  app.state.selectedElementId = null;
  await app.saveReview();
};

app.saveReview = async function(){
  if (!app.state.runId || !app.state.blueprint) return toast("No blueprint to save.");
  try {
    await api(`/runs/${app.state.runId}/review`, {
      method:"POST", body: JSON.stringify({ blueprint: app.state.blueprint })
    });
    await app.fetchBlueprint();
    app.renderPlanView();
    app.renderComparison();
    app.renderAssumptions();
    toast("Review saved.");
  } catch(e){ toast("Save failed: "+e.message, 0, true); }
};

app.setScale = async function(){
  if (!app.state.runId) return;
  const v = parseFloat($("scaleInput").value);
  const units = $("scaleUnitsInput").value || "m";
  if (!v) return toast("Enter a scale value.", 0, true);
  try {
    const reg = await api(`/runs/${app.state.runId}/register`, {
      method:"POST", body: JSON.stringify({ scale_value: v, scale_units: units })
    });
    await app.fetchBlueprint();
    await app.fetchComparison();
    app.renderPlanView();
    app.renderComparison();
    toast("Scale set. " + (reg.registered ? "Registered." : "Awaiting registration."));
  } catch(e){ toast("Scale failed: "+e.message, 0, true); }
};

app.runPhysics = async function(){
  if (!app.state.runId) return toast("No run.", 0, true);
  try {
    const spec = {
      n_floors: 3,
      masses_kg: [20000.0, 20000.0, 20000.0],
      story_heights_m: [3.0, 3.0, 3.0],
      stiffness_n_per_m: [2e7, 2e7, 2e7],
      damping_ratio: 0.05,
      dt_s: 0.02,
      duration_s: 20.0,
      ground_accel_g: [],
      ground_motion_source: "preloaded synthetic illustrative input",
      ground_motion_units: "g",
      ground_motion_status: "synthetic",
      integration: "Newmark average-acceleration (gamma=0.5, beta=0.25)",
      calibration: "none — illustrative only",
      hypothetical_stiffness_multiplier: app.state.hypo,
      validation_note: "Not validated for this specific building. Illustrative only.",
      assumptions: ["3 floors assumed", "uniform mass/stiffness defaults", "linear elastic"],
      mode: "illustrative_defaults",
      property_specific: false,
    };
    const res = await api(`/runs/${app.state.runId}/model`, { method:"POST", body: JSON.stringify(spec) });
    app.state.model = res;
    $("physMeta").textContent = `dt=${res.inputs.dt_s}s &middot; floors=${res.inputs.n_floors} &middot; ${res.inputs.integration}`;
    $("physWarn").textContent = (res.warnings||[]).join("; ");
    app.renderPhysics(res.outputs);
    app.renderAssumptions();
    $("physicsCard").classList.remove("hidden");
    toast("Illustrative simulation complete.");
  } catch(e){ toast("Physics failed: "+e.message, 0, true); }
};

app.toggleHypo = function(v){
  app.state.hypo = parseFloat(v);
  $("hypoVal").textContent = app.state.hypo.toFixed(1) + "×";
};

app.printReport = function(){ window.print(); };
app.copyReport = async function(){
  const text = $("reportBody").innerText || "";
  await navigator.clipboard.writeText(text);
  toast("Report copied.");
};

window.app = app;
