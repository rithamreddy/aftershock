/* AFTERSHOCK renderer — plan viewer, comparison table, assumptions table, physics, report. */

function esc(s){ return String(s?? "").replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }

function badgeHtml(status){
  return `<span class="badge badge--${status}">${esc(status.charAt(0).toUpperCase()+status.slice(1))}</span>`;
}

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
  container.classList.remove("hidden");
  const runId = app.state.runId;
  img.src = `${API}/runs/${runId}/artifacts/normalized/plan.png?t=${Date.now()}`;
  img.onload = () => {
    app.state.imgDims = { w: img.naturalWidth, h: img.naturalHeight };
    svg.style.width = img.clientWidth + "px";
    svg.style.height = img.clientHeight + "px";
  };

  // draw elements
  svg.innerHTML = "";
  const svgNS = "http://www.w3.org/2000/svg";
  (bp.elements||[]).forEach(el => {
    const clsBase = "el " + (el.human_review==="accepted"?"confirmed": el.human_review==="human_added"?"human-added":"");
    if (el.geometry.kind === "rect" && el.geometry.rect_px){
      const [x,y,w,h] = el.geometry.rect_px;
      const rect = document.createElementNS(svgNS,"rect");
      rect.setAttribute("class", clsBase + (app.state.selectedElementId===el.id?" selected":""));
      rect.setAttribute("x",x); rect.setAttribute("y",y); rect.setAttribute("width",w); rect.setAttribute("height",h);
      rect.setAttribute("data-id", el.id);
      rect.onclick = (ev)=>{ ev.stopPropagation(); app.selectElement(el.id); };
      svg.appendChild(rect);
      const lab = document.createElementNS(svgNS,"text");
      lab.setAttribute("x", x+3); lab.setAttribute("y", y+14); lab.setAttribute("class","label");
      lab.textContent = el.type;
      svg.appendChild(lab);
    } else if (el.geometry.points_px && el.geometry.points_px.length >= 2){
      const poly = document.createElementNS(svgNS,"polyline");
      poly.setAttribute("points", el.geometry.points_px.map(p=>p.join(",")).join(" "));
      poly.setAttribute("class", clsBase + (app.state.selectedElementId===el.id?" selected":""));
      poly.setAttribute("data-id", el.id);
      poly.onclick = (ev)=>{ ev.stopPropagation(); app.selectElement(el.id); };
      svg.appendChild(poly);
      const first = el.geometry.points_px[0];
      const lab = document.createElementNS(svgNS,"text");
      lab.setAttribute("x", first[0]+3); lab.setAttribute("y", first[1]-4); lab.setAttribute("class","label");
      lab.textContent = el.type;
      svg.appendChild(lab);
    }
  });

  const confirmed = bp.counters?.human_confirmed||0;
  const added = bp.counters?.human_added||0;
  const unresolved = bp.counters?.unresolved||0;
  const auto = bp.counters?.automated_candidates||0;
  legend.innerHTML = `
    <div class="item"><div class="swatch" style="background:#0b6e4f;"></div> Human-confirmed (${confirmed})</div>
    <div class="item"><div class="swatch" style="background:#8a6d1b;"></div> Human-added (${added})</div>
    <div class="item"><div class="swatch" style="background:#e3f0fb;border-color:#bcd8ec;"></div> Automated candidate (${unresolved})</div>
    <div class="item" style="font-size:11px;color:#5b626b;">Total: ${auto}</div>
  `;

  const scale = bp.source.scale;
  meta.innerHTML = `
    Source: <b>${esc(bp.source.filename)}</b> &middot; ${bp.image.original_width_px}x${bp.image.original_height_px}px
    &middot; Scale: <b>${scale.value?? "unknown"}</b> ${scale.units?? ""} (${scale.status})
    &middot; Elements: ${bp.elements.length}
  `;
}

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
    const badge = cls==="documented_match"?"documented": cls==="possible_discrepancy"?"estimated": cls==="not_seen"?"assumed":"unknown";
    tr.innerHTML = `
      <td><b>${esc(el.plan_element_id)}</b></td>
      <td class="small">${esc("")}</td>
      <td>${badgeHtml(badge)}</td>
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
    rows.push(["Stiffness", "2e7 (default)", "N/m", "assumed default", "estimated", "hypothetical; sensitivity only"]);
    rows.push(["Damping ratio", i.damping_ratio, "fraction of critical", "assumed default", "assumed", "diagonal approximation, not exact Rayleigh"]);
    rows.push(["Time step", i.dt_s, "s", "documented", "documented", "fixed"]);
    rows.push(["Ground motion", i.ground_motion_source, i.ground_motion_units, i.ground_motion_status, i.ground_motion_status, "synthetic illustrative input"]);
    rows.push(["Hypothetical stiffness multiplier", i.hypothetical_stiffness_multiplier, "—", "user", "assumed", "changes only the model"]);
    rows.push(["Mode", i.mode, "—", "user", "documented", "strict vs illustrative_defaults"]);
    rows.push(["Property specific", String(i.property_specific), "—", "user", "documented", "false unless sourced"]);
  }
  rows.forEach(r => {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${esc(r[0])}</td><td class="small">${esc(r[1])}</td><td class="small">${esc(r[2])}</td><td class="small">${esc(r[3])}</td><td>${badgeHtml(r[4])}</td><td class="small">${esc(r[5])}</td>`;
    tbody.appendChild(tr);
  });
}

function renderReport(){
  const rep = app.state.report;
  const card = $("reportCard");
  if (!rep){ card.classList.add("hidden"); return; }
  card.classList.remove("hidden");

  const b = app.state.building;
  let html = `<div style="font-size:16px;font-weight:700;margin-bottom:6px;">Evidence Report — Run ${app.state.runId}</div>`;
  html += `<div class="small">${esc(rep.generated_at||"")} &middot; Illustrative educational prototype — not a structural safety assessment.</div>`;

  // input files
  html += `<h3 style="font-size:13px;margin-top:12px;">1. Input files &amp; provenance</h3><ul>`;
  (rep.input_files_and_provenance||[]).forEach(f => {
    html += `<li>${esc(f.name)} (${esc(f.type)}) — sha256 ${esc(f.sha256?.slice(0,12))}… ${esc(f.size||0)} bytes</li>`;
  });
  html += `</ul>`;

  // documented public record
  html += `<h3 style="font-size:13px;margin-top:12px;">2. Documented public record</h3><ul>`;
  const recs = rep.documented_public_record || (b ? b.facts.map(f=>({
    key:f.key, value:f.value, status:f.status, source_title:f.source_title,
    source_url:f.source_url, source_checked_at:f.source_checked_at, notes:f.notes
  })) : []);
  if (recs.length===0) html += `<li class="small">No public-record facts attached.</li>`;
  recs.forEach(r => {
    html += `<li><b>${esc(r.key.replace(/_/g," "))}</b>: ${esc(r.value)} ${badgeHtml(r.status)}
      ${r.source_url? `<a href="${esc(r.source_url)}" target="_blank">source</a>` : ""}
      ${r.source_checked_at? `<span class="small">checked ${esc(r.source_checked_at)}</span>` : ""}</li>`;
  });
  html += `</ul>`;

  // automatically interpreted
  html += `<h3 style="font-size:13px;margin-top:12px;">3. Automatically interpreted (candidates — require human review)</h3><ul>`;
  (rep.automatically_interpreted||[]).forEach(a => {
    html += `<li>${esc(a.type)} ${esc(a.id)} — source ${esc(a.source)}, confidence ${esc(a.confidence)}, structural role ${esc(a.structural_role)}, material ${esc(a.material)}</li>`;
  });
  if (!(rep.automatically_interpreted||[]).length) html += `<li class="small">None.</li>`;
  html += `</ul>`;

  // human confirmed/corrected
  html += `<h3 style="font-size:13px;margin-top:12px;">4. Human confirmed or corrected</h3><ul>`;
  (rep.human_confirmed_or_corrected||[]).forEach(h => {
    html += `<li>${esc(h.id)} — ${esc(h.human_review)}${h.notes ? " ("+esc(h.notes)+")" : ""}</li>`;
  });
  if (!(rep.human_confirmed_or_corrected||[]).length) html += `<li class="small">None yet — use the review canvas.</li>`;
  html += `</ul>`;

  // comparison
  html += `<h3 style="font-size:13px;margin-top:12px;">5. Plan vs. supplied evidence</h3><ul>`;
  (rep.comparison_results||[]).forEach(c => {
    html += `<li>${esc(c.plan_element_id)} — <b>${esc(c.classification.replace(/_/g," "))}</b> ${esc(c.visibility_basis? "("+c.visibility_basis+")":"")}</li>`;
  });
  if (!(rep.comparison_results||[]).length) html += `<li class="small">Not comparable — insufficient scale/registration.</li>`;
  html += `</ul>`;

  // unknowns and gaps
  html += `<h3 style="font-size:13px;margin-top:12px;">6. Unknowns and evidence gaps</h3><ul>`;
  (rep.unknowns_and_gaps||[]).forEach(g => {
    html += `<li>${esc(g.flag||g.element||"gap")} — ${esc(g.what_would_resolve||"")}</li>`;
  });
  if (!(rep.unknowns_and_gaps||[]).length) html += `<li class="small">None flagged.</li>`;
  html += `</ul>`;

  // assumptions and units
  html += `<h3 style="font-size:13px;margin-top:12px;">7. Assumptions &amp; units</h3><ul>`;
  (rep.assumptions_and_units||[]).forEach(a => {
    html += `<li><b>${esc(a.parameter)}</b>: ${esc(a.value)} ${esc(a.units)} — origin ${esc(a.origin)} ${a.property_specific!==undefined?"(property_specific="+a.property_specific+")":""}</li>`;
  });
  html += `</ul>`;

  // illustrative model output
  html += `<h3 style="font-size:13px;margin-top:12px;">8. Illustrative model output (if run)</h3>`;
  if (rep.illustrative_model_output){
    const mo = rep.illustrative_model_output;
    html += `<div class="alert"><b>Illustrative model output — not a structural safety assessment.</b> Not validated for this building.</div>`;
    html += `<ul><li>Peak relative displacement (m): ${mo.peak_relative_displacement_m?.map(v=>v.toFixed(4)).join(", ")}</li>`;
    html += `<li>Peak drift ratio: ${mo.peak_story_drift_ratio?.map(v=>(v*100).toFixed(3)+"%").join(", ")}</li>`;
    html += `<li>dt: ${esc(mo.dt_s)} s</li></ul>`;
  } else {
    html += `<div class="small">Not run.</div>`;
  }

  // follow-up questions
  html += `<h3 style="font-size:13px;margin-top:12px;">9. Neutral follow-up questions</h3><ul>`;
  (rep.follow_up_questions||[]).forEach(q => html += `<li class="small">${esc(q)}</li>`);
  html += `</ul>`;

  // limitations
  html += `<h3 style="font-size:13px;margin-top:12px;">10. Limitations &amp; safety boundary</h3><ul>`;
  (rep.limitations_and_safety_boundary||[]).forEach(l => html += `<li class="small">${esc(l)}</li>`);
  html += `</ul>`;

  $("reportBody").innerHTML = html;
}

app.renderAll = function(){
  app.renderPlanView();
  app.renderComparison();
  app.renderAssumptions();
  app.renderReport();
  if (app.state.model) app.renderPhysics(app.state.model.outputs);
};

window.app.renderPlanView = renderPlanView;
window.app.renderComparison = renderComparison;
window.app.renderAssumptions = renderAssumptions;
window.app.renderReport = renderReport;
window.app.renderAll = app.renderAll;
