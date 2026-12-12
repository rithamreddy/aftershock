/* AFTERSHOCK renderer — plan viewer, comparison table, assumptions table. */

function badgeHtml(status){
  return `<span class="badge badge--${status}">${esc(status.charAt(0).toUpperCase()+status.slice(1))}</span>`;
}
function esc(s){ return String(s?? "").replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }

function renderPlanView(){
  const bp = app.state.blueprint;
  const container = $("planView");
  const img = $("planImg");
  const svg = $("planSvg");
  const meta = $("planMeta");
  const legend = $("planLegend");

  if (!bp || !bp.image){
    container.classList.add("hidden"); return;
  }
  // image path
  const runId = app.state.runId;
  img.src = `${API}/runs/${runId}/artifacts/normalized/plan.png?t=${Date.now()}`;
  img.onload = () => { svg.style.width = img.width + "px"; svg.style.height = img.height + "px"; };

  // draw elements
  svg.innerHTML = "";
  (bp.elements||[]).forEach(el => {
    const pts = (el.geometry.points_px||[]);
    if (pts.length === 0 && el.geometry.rect_px){
      const [x,y,w,h] = el.geometry.rect_px;
      const rect = document.createElementNS("http://www.w3.org/2000/svg","rect");
      rect.setAttribute("x",x); rect.setAttribute("y",y); rect.setAttribute("width",w); rect.setAttribute("height",h);
      rect.setAttribute("class","el " + (el.human_review==="accepted"?"confirmed": el.human_review==="human_added"?"human-added":""));
      rect.setAttribute("data-id", el.id);
      rect.onclick = (e)=>{ e.stopPropagation(); app.selectElement(el.id); };
      svg.appendChild(rect);
      const lab = document.createElementNS("http://www.w3.org/2000/svg","text");
      lab.setAttribute("x", x+3); lab.setAttribute("y", y+14); lab.setAttribute("class","label");
      lab.textContent = el.type;
      svg.appendChild(lab);
      return;
    }
    if (pts.length >= 2){
      const poly = document.createElementNS("http://www.w3.org/2000/svg","polyline");
      poly.setAttribute("points", pts.map(p=>p.join(",")).join(" "));
      poly.setAttribute("class","el " + (el.human_review==="accepted"?"confirmed": el.human_review==="human_added"?"human-added":""));
      poly.setAttribute("data-id", el.id);
      poly.onclick = (e)=>{ e.stopPropagation(); app.selectElement(el.id); };
      svg.appendChild(poly);
      const first = pts[0];
      const lab = document.createElementNS("http://www.w3.org/2000/svg","text");
      lab.setAttribute("x", first[0]+3); lab.setAttribute("y", first[1]-4); lab.setAttribute("class","label");
      lab.textContent = el.type;
      svg.appendChild(lab);
    }
  });

  const confirmed = bp.counters?.human_confirmed||0;
  const added = bp.counters?.human_added||0;
  const unresolved = bp.counters?.unresolved||0;
  legend.innerHTML = `
    <div class="item"><div class="swatch" style="background:#0b6e4f;"></div> Human-confirmed (${confirmed})</div>
    <div class="item"><div class="swatch" style="background:#8a6d1b;"></div> Human-added (${added})</div>
    <div class="item"><div class="swatch" style="background:#e3f0fb;border-color:#bcd8ec;"></div> Automated candidate (${unresolved})</div>
  `;

  const scale = bp.source.scale;
  meta.innerHTML = `
    Source: <b>${esc(bp.source.filename)}</b> &middot; ${bp.image.original_width_px}x${bp.image.original_height_px}px
    &middot; Scale: <b>${scale.value?? "unknown"}</b> ${scale.units?? ""} (${scale.status})
    &middot; Elements: ${bp.elements.length}
  `;
}

app.selectElement = function(id){
  app.state.selectedElementId = id;
  renderPlanView();
  renderComparison();
};

app.saveReview = async function(){
  if (!app.state.runId || !app.state.blueprint) return toast("No blueprint to save.");
  try {
    await api(`/runs/${app.state.runId}/review`, {
      method:"POST", body: JSON.stringify({ blueprint: app.state.blueprint })
    });
    await app.fetchBlueprint();
    renderPlanView();
    toast("Review saved.");
  } catch(e){ toast("Save failed: "+e.message); }
};

app.setScale = async function(){
  if (!app.state.runId) return;
  const v = parseFloat($("scaleInput").value);
  const units = $("scaleUnitsInput").value || "m";
  if (!v) return toast("Enter a scale value.");
  try {
    const reg = await api(`/runs/${app.state.runId}/register`, {
      method:"POST", body: JSON.stringify({ scale_value: v, scale_units: units })
    });
    await app.fetchBlueprint();
    await app.fetchComparison();
    renderPlanView();
    renderComparison();
    toast("Scale set. " + (reg.registered ? "Registered." : "Awaiting registration."));
  } catch(e){ toast("Scale failed: "+e.message); }
};

function renderComparison(){
  const comp = app.state.comparison;
  const tbody = $("compareTable").querySelector("tbody");
  const card = $("compareCard");
  if (!comp){ card.classList.add("hidden"); return; }
  card.classList.remove("hidden");
  tbody.innerHTML = "";
  (comp.elements||[]).forEach(el => {
    const tr = document.createElement("tr");
    const cls = el.classification || "not_comparable";
    tr.innerHTML = `
      <td><b>${esc(el.plan_element_id)}</b></td>
      <td class="small">${esc("")}</td>
      <td><span class="badge badge--${cls==="documented_match"?"documented": cls==="possible_discrepancy"?"estimated": cls==="not_seen"?"assumed":"unknown"}">${esc(cls.replace(/_/g," "))}</span></td>
      <td class="small">${esc(el.visibility_basis||"")}</td>
      <td class="small">${el.confidence?? "—"}</td>
    `;
    tbody.appendChild(tr);
  });
}

function renderAssumptions(){
  const card = $("assumptionsCard");
  const model = app.state.model;
  const bp = app.state.blueprint;
  if (!model && !bp){ card.classList.add("hidden"); return; }
  card.classList.remove("hidden");
  const tbody = $("assumpTable").querySelector("tbody");
  tbody.innerHTML = "";
  const rows = [];
  if (model){
    const i = model.inputs;
    rows.push(["Floor count", i.n_floors, "floors", "assumed/user", "assumed", "not validated for this building"]);
    rows.push(["Floor height", "3.0 (default)", "m", "assumed default", "estimated", "not site-measured"]);
    rows.push(["Floor mass", "20000.0 (default)", "kg", "assumed default", "estimated", "not documented"]);
    rows.push(["Stiffness", "2e7 (default)", "N/m", "assumed default", "estimated", "hypothetical"]);
    rows.push(["Damping ratio", i.damping_ratio, "fraction of critical", "assumed default", "assumed", "Rayleigh approximation"]);
    rows.push(["Time step", i.dt_s, "s", "documented", "documented", "fixed"]);
    rows.push(["Ground motion", i.ground_motion_source, i.ground_motion_units, i.ground_motion_status, i.ground_motion_status, "synthetic illustrative input"]);
    rows.push(["Hypothetical stiffness multiplier", i.hypothetical_stiffness_multiplier, "—", "user", "assumed", "changes only the model"]);
  }
  rows.forEach(r => {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${esc(r[0])}</td><td class="small">${esc(r[1])}</td><td class="small">${esc(r[2])}</td><td class="small">${esc(r[3])}</td><td>${badgeHtml(r[4])}</td><td class="small">${esc(r[5])}</td>`;
    tbody.appendChild(tr);
  });
}

window.app.renderPlanView = renderPlanView;
window.app.renderComparison = renderComparison;
window.app.renderAssumptions = renderAssumptions;
