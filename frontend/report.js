/* AFTERSHOCK report rendering. */

function esc(s){ return String(s?? "").replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }

function badgeHtml2(status){
  return `<span class="badge badge--${status}">${esc(status.charAt(0).toUpperCase()+status.slice(1))}</span>`;
}

app.renderReport = function(){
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
    html += `<li><b>${esc(r.key.replace(/_/g," "))}</b>: ${esc(r.value)} ${badgeHtml2(r.status)}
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
    html += `<li><b>${esc(a.parameter)}</b>: ${esc(a.value)} ${esc(a.units)} — origin ${esc(a.origin)}</li>`;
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
};

app.renderAll = function(){
  app.renderPlanView();
  app.renderComparison();
  app.renderAssumptions();
  app.renderReport();
  if (app.state.model) app.renderPhysics(app.state.model.outputs);
};

app.printReport = function(){ window.print(); };
app.copyReport = async function(){
  const text = $("reportBody").innerText || "";
  await navigator.clipboard.writeText(text);
  toast("Report copied.");
};

window.app.renderReport = app.renderReport;
window.app.renderAll = app.renderAll;
