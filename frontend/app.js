/* AFTERSHOCK frontend — single-page app talking to the FastAPI backend.
   Runs against http://localhost:8000/api by default. */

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
  drag: { active: false, startX: 0, startY: 0, offsetX: 0, offsetY: 0 },
  hypo: 1.0,
};

const $ = (id) => document.getElementById(id);
const toast = (msg, ms=2500)=>{
  const t=$("toast"); t.textContent=msg; t.classList.add("show");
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
      toast("Prepared demo loaded.");
    } catch(e){ toast("Demo load failed: "+e.message); alert(e.message); }
  },

  async upload(ev){
    ev.preventDefault();
    const form = $("uploadForm");
    const fd = new FormData(form);
    // also grab mode/address from fields not in FormData auto
    const planFile = $("planFile").files[0];
    const evFiles = Array.from($("evidenceFiles").files||[]);
    if (!planFile && evFiles.length===0){
      toast("Select a plan/blueprint first.");
      return;
    }
    $("uploadBtn").disabled = true; $("uploadBtn").textContent = "Uploading…";
    try {
      // create run first
      const created = await api("/runs", { method:"POST", body: JSON.stringify({user_metadata:{address:$("addrInput").value, mode:$("modeSel").value}}) });
      state.runId = created.runId;
      $("runIdBox").textContent = "Run: " + state.runId;
      $("runIdBox").classList.remove("hidden");

      const parts = [];
      if (planFile) parts.push({field:"plan", filename:planFile.name, file:planFile});
      evFiles.forEach((f,i)=>parts.push({field:"evidence_images", filename:f.name, file:f}));
      for (const p of parts){
        const fd2 = new FormData();
        fd2.append(p.field, p.file, p.filename);
        fd2.append("address",$("addrInput").value);
        fd2.append("name","");
        fd2.append("mode",$("modeSel").value);
        fd2.append("settings","{}");
        await api(`/runs/${state.runId}/upload`, { method:"POST", body: fd2 });
      }
      $("runBtn").disabled = false;
      toast("Uploaded.");
    } catch(e){ toast("Upload failed: "+e.message); alert(e.message); }
    finally{ $("uploadBtn").disabled = false; $("uploadBtn").textContent = "Create run &amp; upload"; }
  },

  async triggerPipeline(){
    try {
      await api(`/runs/${state.runId}/run`, { method:"POST" });
      app.poll();
    } catch(e){ toast("Pipeline trigger failed: "+e.message); }
  },

  async poll(){
    try {
      const run = await api(`/runs/${state.runId}`);
      state.run = run;
      $("statusText").textContent = run.status;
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
    } catch(e){ /* keep polling */ setTimeout(()=>app.poll(), 800); }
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
    try { state.model = await api(`/runs/${state.runId}/model`); } catch(e){ state.model = null; }
  },
  async fetchReport(){
    try { state.report = await api(`/runs/${state.runId}/report`); } catch(e){ state.report = null; }
  },

  showViewer(){ $("viewerCard").classList.remove("hidden"); },
  renderAll(){ /* filled in by later modules */ }
};

window.app = app;
