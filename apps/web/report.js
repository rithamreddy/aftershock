// Screening report: score (Rithik's engine, unchanged) + ASCE 41 Tier 1 / FEMA P-807 assessment from the API.
import { runAll } from "./lib/engine/index.ts";
import { tierOf } from "./lib/engine/score.ts";
import { camera, embedUrl, mapsUrl } from "./streetview.js";

const BUILDINGS = import.meta.glob("./data/buildings/sf-*.json", { import: "default" });
const MOTIONS = import.meta.glob("./data/ground_motions/*.json", { import: "default" });
const id = new URLSearchParams(location.search).get("id") || "sf-1371-024";
const $ = (x) => document.getElementById(x);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// Half FEMA P-154, half the simulated chance of extensive damage, averaged over the three
// recorded earthquakes, each scaled to this site's USGS shaking.
async function screeningScore(b) {
  const gms = await Promise.all(Object.values(MOTIONS).map((f) => f()));
  const ss = b.fields.mcer_bse2n?.value?.ss_g ?? 1.5;
  const pga = Math.min(1.2, Math.max(0.1, 0.4 * ss)); // rock PGA ~ 0.4 Ss (ASCE 7 spectrum at T = 0)
  const mean = (xs) => xs.reduce((t, x) => t + x, 0) / xs.length;
  const run = (retrofit) => {
    const rs = gms.map((gm) => runAll(b, gm, { groundMotionId: gm.id, targetPgaG: pga, retrofit }).risk);
    const score = Math.round(mean(rs.map((r) => r.score)));
    return { score, tier: tierOf(score), pExt: mean(rs.map((r) => r.components.sim.pExtensivePlus)), p154: rs[0].components.p154 };
  };
  return { ...run(false), whatIf: run(true) };
}

function render(A, b, S) {
  const f = A.facts, short = A.address.replace(/, CA \d{5}$/, "");
  document.title = `AFTERSHOCK · ${short}`;
  $("addr").textContent = short;
  $("facts").textContent = [
    `${f.stories} stories`, `built ${f.year_built}`,
    /^W/i.test(f.structural_system || "") ? "wood frame" : f.structural_system,
    f.soft_story_status && `soft-story program: ${f.soft_story_status}`,
  ].filter(Boolean).join(" · ");

  const tierCls = S.tier.toLowerCase().replace(" ", "-");
  $("score").textContent = S.score;
  $("tier").textContent = S.tier;
  $("tier").className = `tier ${tierCls}`;
  for (const d of $("tiers").children) if (d.textContent.toLowerCase() === S.tier.toLowerCase()) d.classList.add("on", tierCls);
  const sFinal = S.p154.final, p154pts = Math.round(50 * Math.min(1, Math.max(0, 1 - sFinal / 3)));
  $("why").innerHTML = `FEMA P-154 form gives <span class="num">S = ${sFinal}</span>, ${sFinal < 2 ? "under" : "above"} the 2.0 cut-off (${p154pts} points). Three recorded earthquakes scaled to this site reach extensive damage <span class="num">${Math.round(S.pExt * 100)}%</span> of the time (${Math.round(50 * S.pExt)} points).`;

  const cam = camera(b);
  if (cam) {
    $("sv").src = embedUrl(cam);
    $("gm").href = mapsUrl(cam);
  } else $("sv").closest(".photo").hidden = true;
  if (A.weaknesses.some((w) => w.id === "open_front"))
    $("svcap").firstChild.textContent = "Google Street View, front of the building. The ground floor is mostly garage doors: that is the open front and weak floor listed below. ";

  const W = S.whatIf;
  $("whatif").innerHTML = `<span class="num">${S.score} → <span class="${W.score < S.score ? "lo" : ""}">${W.score}</span></span><p>What-if: ground story stiffened 3×, same three earthquakes.</p>`;

  // weaknesses, worst first, each with its key number and the steps that address it
  const ws = A.weak_story?.directions?.x?.stories || [];
  const bars = () => ws.length > 1 ? `<div class="bars">${ws.slice().reverse().map((s) => `<div class="${s.story === 1 ? "hot" : ""}"><span>Floor ${s.story}</span><i style="width:${Math.min(100, s.peak_strength_kN / Math.max(...ws.map((x) => x.peak_strength_kN)) * 100)}%"></i><span class="num">${Math.round(s.peak_strength_kN).toLocaleString()} kN</span></div>`).join("")}</div>` : "";
  const fixes = (wid) => A.actions.map((a, i) => (a.because.includes(wid) ? i : -1)).filter((i) => i >= 0);
  $("wc").textContent = !A.applicable ? "not checked: the checklist here covers wood-frame buildings only"
    : A.weaknesses.length ? `${A.weaknesses.length} found, worst first` : "none found";
  $("weak").innerHTML = A.weaknesses.map((w, n) => {
    const fx = fixes(w.id);
    return `<details class="w" ${n === 0 ? "open" : ""}><summary><span class="sev ${w.severity}">${w.severity[0].toUpperCase() + w.severity.slice(1)}</span><b>${esc(w.title)}</b><span class="k ${w.severity === "major" ? "hot" : ""}">${esc(w.figure || "")}</span><svg class="chev" width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M5 3l4 4-4 4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></summary>
    <div class="body"><p>${esc(w.detail)}</p>${w.id === "weak_ground_floor" ? bars() : ""}<div class="src">${esc(w.check)}</div>
    ${fx.length ? `<div class="fix">Addressed by ${fx.map((i) => `<a href="#step-${i}" data-step="${i}">step ${i + 1}</a>`).join(", ")}</div>` : ""}</div></details>`;
  }).join("");

  // each next step gets official links and, where we can, a ready-to-send draft
  const lot = A.building_id.replace(/^sf-(\d+)-(\w+)$/, "$1/$2");
  const unknown = (A.tier1?.items || []).filter((i) => i.status === "U");
  const DRAFT = {
    engineer: ["Draft email to an engineer", `Subject: ASCE 41 seismic evaluation request, ${A.address}\n\nHello,\n\nI am looking for a structural engineer to do an ASCE 41 seismic evaluation of ${A.address} (Block/Lot ${lot}). It is a ${f.stories}-story ${/^W/i.test(f.structural_system || "") ? "wood-frame " : ""}building from ${f.year_built}${f.soft_story_status ? `, listed in San Francisco's Mandatory Soft Story Program as ${f.soft_story_status}` : ""}.\n\n${A.weaknesses.length ? `A public-records screening flagged these items to check first:\n${A.weaknesses.map((w) => "- " + w.title).join("\n")}\n\n` : ""}Could you send your availability and a fee estimate?\n\nThank you,`],
    records: ["Draft records request", `Request for building records\n\nAddress: ${A.address}\nBlock/Lot: ${lot}\n\nRequested:\n- Permit history and records (3R report)\n- Copies of the approved plans on file, including foundation and framing plans\n- Any soft-story screening forms or retrofit permits on file\n\nPurpose: seismic evaluation by a licensed structural engineer.\nNote: copies of plans need written permission from the owner and the original design professional.`],
    visit: ["Site-visit checklist", `Site visit: ${A.address} (Block/Lot ${lot})\nItems public records cannot settle (ASCE 41 Tier 1):\n\n${unknown.map((i) => `[ ] ${i.item}\n    ${i.requirement}`).join("\n")}`],
  };
  const STEP = [
    [/ASCE 41 evaluation/, [["Find an engineer (SEAONC)", "https://www.seaonc.org/content.aspx?page_id=22&club_id=192484&module_id=747339"], ["SEAOC directory", "https://www.seaoc.org/find-an-engineer"]], "engineer"],
    [/soft-story program/, [["SF soft-story rules", "https://www.sf.gov/check-earthquake-safety-rules"], ["Permits filed at this address", "https://dbiweb02.sfgov.org/dbipts/default.aspx?page=addressquery"]]],
    [/strengthening/, [["Soft-story retrofit permit, step by step", "https://www.sf.gov/step-by-step--get-building-permit-do-soft-story-retrofit"]]],
    [/drawings/, [["Request building records", "https://www.sf.gov/requestbuildingrecords"], ["Order a 3R report", "https://www.sf.gov/request3r/"], ["Copies of plans", "https://www.sf.gov/step-by-step--apply-get-copies-official-building-plans/"]], "records"],
    [/Site visit/, [], "visit"],
  ];
  const draft = (k) => {
    const [label, text] = DRAFT[k];
    const mail = k === "visit" ? "" : `<a href="mailto:?subject=${encodeURIComponent(text.split("\n")[0].replace(/^Subject: /, ""))}&body=${encodeURIComponent(text)}">Open in mail app</a>`;
    return `<details><summary>${label}</summary><pre>${esc(text)}</pre><div class="row"><button type="button" data-copy="${k}">Copy</button>${mail}</div></details>`;
  };
  $("steps").innerHTML = A.actions.map((a, i) => {
    const [, links = [], d] = STEP.find(([re]) => re.test(a.title)) || [];
    const go = links.map(([t, u]) => `<a href="${u}" target="_blank" rel="noopener">${t}</a>`).join("") + (d ? draft(d) : "");
    return `<li id="step-${i}"><b>${esc(a.title)}</b><span class="who">${esc(a.who)}</span><p>${esc(a.detail)}</p>${go ? `<div class="go">${go}</div>` : ""}</li>`;
  }).join("");
  document.querySelectorAll("[data-copy]").forEach((btn) => btn.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(DRAFT[btn.dataset.copy][1]); btn.textContent = "Copied"; btn.classList.add("done"); }
    catch { getSelection().selectAllChildren(btn.closest("details").querySelector("pre")); btn.textContent = "Press ⌘C"; }
  }));
  document.querySelectorAll("[data-step]").forEach((l) => l.addEventListener("click", () => {
    const li = $("step-" + l.dataset.step); li.classList.add("lit"); setTimeout(() => li.classList.remove("lit"), 1600);
  }));

  const t = A.tier1, EV = { documented: "public record", derived: "calculated", representative: "stand-in plan", assumed: "assumed", needs_site_check: "site visit" };
  const L = { NC: "Not met", U: "Unknown", C: "Met" };
  if (t?.items?.length) {
    $("cnt").textContent = `${t.counts.NC} not met · ${t.counts.C} met`;
    $("chk").innerHTML = ["NC", "U", "C"].flatMap((s) => t.items.filter((i) => i.status === s)).map((i) => `<tr><td>${esc(i.item)}</td><td><span class="st ${i.status}">${L[i.status]}</span></td><td><small>${esc(i.status === "U" && i.basis === "Not visible in public records" ? i.requirement : i.basis)}</small></td><td><small>${EV[i.evidence] || ""}</small></td></tr>`).join("");
  } else document.querySelector(".chk").hidden = true;
  const h = A.history, c = h?.complaints, v = h?.violations;
  if (c && v && (c.total || v.items)) {
    $("hcnt").textContent = `${c.total} complaint${c.total === 1 ? "" : "s"}${c.since ? ` since ${c.since}` : ""}, ${c.open} open · ${v.items} violation item${v.items === 1 ? "" : "s"}, ${v.open_items} open`;
    const rows = [...c.recent.map((r) => ({ ...r, kind: "Complaint" })), ...v.recent.map((r) => ({ ...r, kind: "Violation" }))].sort((a, b) => b.date.localeCompare(a.date));
    $("hrows").innerHTML = rows.map((r) => `<tr><td><small>${esc(r.date)}</small></td><td>${r.kind}</td><td><small>${esc(r.text || "—")}</small></td><td><span class="st ${r.open ? "U" : "C"}">${r.open ? "Open" : "Closed"}</span></td></tr>`).join("");
    $("hist").hidden = false;
  }
  const onDemand = /^Built on request/.test(b.generated_by?.selection_reason || "");
  $("scope").textContent = onDemand ? `Records for this address were gathered automatically on ${b.generated_by.built_at} and not checked by hand.` : "";
}

(async () => {
  try {
    const load = BUILDINGS[`./data/buildings/${id}.json`];
    let b;
    if (load) b = await load();
    else {
      // not prepared: the backend gathers the public records now (a few seconds the first time)
      $("msg").textContent = "Gathering public records for this address…";
      const r = await fetch(`/api/buildings/${encodeURIComponent(id)}`);
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || `The records service answered ${r.status}.`);
      b = await r.json();
      $("msg").textContent = "Running the screening…";
    }
    const res = await fetch(`/api/assessment/${encodeURIComponent(id)}`);
    if (!res.ok) throw new Error(`The assessment service answered ${res.status}.`);
    const A = await res.json();
    render(A, b, await screeningScore(b));
    $("msg").hidden = true;
    $("report").hidden = false;
  } catch (e) {
    $("msg").textContent = `Could not load the screening. ${e.message}`;
  }
})();
