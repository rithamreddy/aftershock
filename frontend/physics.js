/* AFTERSHOCK physics visualization — canvas animation + time plot. */

const physCanvas = $("physCanvas");
const driftCanvas = $("driftCanvas");
const ctx = physCanvas.getContext("2d");
const dctx = driftCanvas.getContext("2d");
let animFrame = null;
let animT = 0;
let animPlaying = false;

app.runPhysics = async function(){
  if (!app.state.runId) return toast("No run.");
  try {
    // build model inputs from defaults + current hypo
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
      assumptions: ["3 floors assumed", "uniform mass/stiffness defaults", "linear elastic"]
    };
    const res = await api(`/runs/${app.state.runId}/model`, { method:"POST", body: JSON.stringify(spec) });
    app.state.model = res;
    $("physMeta").textContent = `dt=${res.inputs.dt_s}s &middot; floors=${res.inputs.n_floors} &middot; ${res.inputs.integration}`;
    $("physWarn").textContent = (res.warnings||[]).join("; ");
    renderPhysics(res.outputs);
    renderAssumptions();
    $("physicsCard").classList.remove("hidden");
    toast("Illustrative simulation complete.");
  } catch(e){ toast("Physics failed: "+e.message); }
};

app.toggleHypo = function(v){
  app.state.hypo = parseFloat(v);
  $("hypoVal").textContent = app.state.hypo.toFixed(1) + "×";
};

function renderPhysics(out){
  if (!out) return;
  const disp = out.relative_displacement_m;
  const drift = out.story_drift_ratio;
  const time = out.time_s;
  const n = disp[0].length;
  const peakDisp = out.peak_relative_displacement_m;
  const peakDrift = out.peak_story_drift_ratio;

  $("peakDisp").innerHTML = `Peak relative displacement: ${peakDisp.map((v,i)=>`F${i+1}: ${v.toFixed(4)} m`).join(" &middot; ")}`;
  $("peakDrift").innerHTML = `Peak drift ratio: ${peakDrift.map((v,i)=>`F${i+1}: ${(v*100).toFixed(3)}%`).join(" &middot; ")}`;

  // displacement plot
  const w = physCanvas.width, h = physCanvas.height;
  ctx.clearRect(0,0,w,h);
  ctx.strokeStyle = "#d7dce1"; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(40, h-34); ctx.lineTo(w-10, h-34); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(40, 8); ctx.lineTo(40, h-34); ctx.stroke();
  // axes labels
  ctx.fillStyle="#5b626b"; ctx.font="11px sans-serif";
  ctx.fillText("Time (s)", w/2-20, h-10);
  ctx.fillText("Relative displacement (m)", 8, 20);

  const tMax = time[time.length-1];
  const maxD = Math.max(...peakDisp) || 1;
  const colors = ["#0b6e4f","#1f5c99","#8a6d1b","#a33a3a","#6b5b95"];
  for (let f=0; f<n; f++){
    ctx.strokeStyle = colors[f%colors.length]; ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i=0; i<time.length; i++){
      const x = 40 + (time[i]/tMax)*(w-50);
      const y = h-34 - (disp[i][f]/maxD)*(h-50)/2; // centered on mid
      if (i===0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.stroke();
    // label at end
    const last = disp[disp.length-1][f];
    const y = h-34 - (last/maxD)*(h-50)/2;
    ctx.fillStyle = colors[f%colors.length]; ctx.font="11px sans-serif";
    ctx.fillText("F"+(f+1), w-45, y+4);
  }

  // drift plot
  const dw = driftCanvas.width, dh = driftCanvas.height;
  dctx.clearRect(0,0,dw,dh);
  dctx.strokeStyle = "#d7dce1"; dctx.lineWidth = 1;
  dctx.beginPath(); dctx.moveTo(40, dh-30); dctx.lineTo(dw-10, dh-30); dctx.stroke();
  dctx.beginPath(); dctx.moveTo(40, 6); dctx.lineTo(40, dh-30); dctx.stroke();
  dctx.fillStyle="#5b626b"; dctx.font="11px sans-serif";
  dctx.fillText("Time (s)", dw/2-20, dh-8);
  dctx.fillText("Drift ratio", 6, 18);
  const maxDr = Math.max(...peakDrift) || 1;
  for (let f=0; f<n; f++){
    dctx.strokeStyle = colors[f%colors.length]; dctx.lineWidth = 2;
    dctx.beginPath();
    for (let i=0; i<time.length; i++){
      const x = 40 + (time[i]/tMax)*(dw-50);
      const y = dh-30 - (drift[i][f]/maxDr)*(dh-40)/2;
      if (i===0) dctx.moveTo(x, y); else dctx.lineTo(x, y);
    }
    dctx.stroke();
  }
}

app.playPhysics = function(){
  if (!app.state.model) return toast("Run the simulation first.");
  animPlaying = true;
  animLoop();
};
app.pausePhysics = function(){ animPlaying = false; };

function animLoop(){
  if (!animPlaying) return;
  const out = app.state.model.outputs;
  const time = out.time_s;
  const disp = out.relative_displacement_m;
  const n = disp[0].length;
  const maxD = Math.max(...out.peak_relative_displacement_m) || 1;
  // draw frame: ghost trails
  animT += 1;
  const idx = Math.min(animT, time.length-1);
  ctx.save();
  ctx.globalAlpha = 0.15;
  ctx.fillStyle="#fff"; ctx.fillRect(0,0,physCanvas.width,physCanvas.height);
  ctx.restore();
  // redraw static plot + highlight current frame
  renderPhysics(out);
  // playhead line
  const tMax = time[time.length-1];
  const x = 40 + (time[idx]/tMax)*(physCanvas.width-50);
  ctx.strokeStyle="#a33a3a"; ctx.lineWidth=2; ctx.setLineDash([6,4]);
  ctx.beginPath(); ctx.moveTo(x, 6); ctx.lineTo(x, physCanvas.height-34); ctx.stroke();
  ctx.setLineDash([]);
  // floor indicators at current displacements
  for (let f=0; f<n; f++){
    const y = physCanvas.height-34 - (disp[idx][f]/maxD)*(physCanvas.height-50)/2;
    ctx.fillStyle = ["#0b6e4f","#1f5c99","#8a6d1b"][f%3];
    ctx.beginPath(); ctx.arc(x, y, 6, 0, Math.PI*2); ctx.fill();
  }
  if (idx < time.length-1){
    animFrame = requestAnimationFrame(animLoop);
  } else {
    animPlaying = false;
  }
}

window.app.renderPhysics = renderPhysics;
