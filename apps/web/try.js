// "Try the tool": pick one of the prepared buildings, check its Street View, then open its report.
import index from "./data/buildings/index.json";
import { camera, embedUrl } from "./streetview.js";

const FILES = import.meta.glob("./data/buildings/sf-*.json", { import: "default" });
const $ = (x) => document.getElementById(x);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const norm = (s) => s.toLowerCase().replace(/[.,#]/g, " ").replace(/\bstreet\b/g, "st").replace(/\bboulevard\b/g, "blvd").replace(/\s+/g, " ").trim();
const short = (a) => a.replace(/, San Francisco, CA \d{5}$/, "");
const val = (b, k) => b.fields[k]?.value;
const kind = (sys) => (/^W/.test(sys) ? "wood frame" : sys === "C1" ? "concrete frame" : sys);
const facts = (e) => `${e.stories} stories · built ${e.year_built} · ${kind(e.structural_system)}`;
const cls = (b) => (val(b, "retrofit_status") === "completed" ? "ok" : val(b, "soft_story_status") ? "hot" : "");

let all = [], cur = null, found = [], searching = false, timer = 0;
const q = $("q");
const looksLikeAddress = (t) => /^\s*\d+[a-z]?\s+\S{2,}/i.test(t);

function match(text) {
  const n = norm(text);
  if (!n) return all;
  return all.filter(({ e }) => norm(e.address).includes(n) || n.includes(norm(e.address.split(",")[0])));
}

// any other San Francisco address: the city's address table, via the backend
async function lookupCity(text) {
  searching = true; paint();
  try {
    const r = await fetch(`/api/lookup?q=${encodeURIComponent(text)}`);
    const data = r.ok ? await r.json() : { results: [] };
    if (q.value === text) found = data.results.filter((x) => !x.prepared);
  } catch { if (q.value === text) found = []; }
  if (q.value === text) { searching = false; paint(); }
}

function paint() {
  const hits = match(q.value);
  $("opts").innerHTML = hits.map(({ e, b }) => `<li><button type="button" class="${cls(b)}" aria-pressed="${e.id === cur?.e?.id}" data-id="${e.id}"><i></i><b>${esc(short(e.address))}</b><small>${facts(e)}</small></button></li>`).join("")
    + found.map((r, i) => `<li><button type="button" aria-pressed="${r.building_id === cur?.city?.building_id}" data-city="${i}"><i></i><b>${esc(short(r.address))}</b><small>Block/Lot ${esc(r.block_lot)} · ${r.ready ? "records gathered" : "records gathered when you screen it"}</small></button></li>`).join("");
  const none = $("none"), text = q.value.trim();
  none.hidden = !!(hits.length || found.length) || !text;
  if (searching) { none.hidden = false; none.innerHTML = "Searching the city’s address records…"; }
  else if (!none.hidden) none.innerHTML = looksLikeAddress(text)
    ? `No San Francisco address matches “${esc(text)}”. <span>Check the number and street name.</span>`
    : `Type a street number and name, like <span>1350 33rd Ave</span>.`;
}

function showCity(r, scroll) {
  cur = { city: r };
  const cam = r.lat ? { lat: r.lat, lon: r.lon, heading: 0 } : null;
  $("sv").hidden = !cam;
  if (cam) $("sv").src = embedUrl(cam);
  $("msg").hidden = !!cam;
  if (!cam) $("msg").textContent = "No street location on file for this address.";
  $("t").textContent = short(r.address);
  $("facts").textContent = `Block/Lot ${r.block_lot}`;
  $("st").textContent = "Not prepared: we gather its public records when you screen it.";
  $("st").className = "st";
  $("go").href = `/report.html?id=${encodeURIComponent(r.building_id)}`;
  $("bar").hidden = false;
  paint();
  if (scroll && matchMedia("(max-width: 900px)").matches) $("view").scrollIntoView({ behavior: "smooth", block: "start" });
}

function show(item, scroll) {
  cur = item;
  const { e, b } = item, cam = camera(b), soft = val(b, "soft_story_status");
  $("sv").hidden = !cam;
  if (cam) $("sv").src = embedUrl(cam);
  $("msg").hidden = !!cam;
  if (!cam) $("msg").textContent = "No street location on file for this building.";
  $("t").textContent = short(e.address);
  $("facts").textContent = facts(e) + (val(b, "use") ? " · " + String(val(b, "use")).toLowerCase() : "");
  $("st").textContent = val(b, "retrofit_status") === "completed" ? "Soft-story retrofit done" : soft ? `Soft-story list: ${soft}` : "Not on the soft-story list";
  $("st").className = "st " + cls(b);
  $("go").href = `/report.html?id=${encodeURIComponent(e.id)}`;
  $("bar").hidden = false;
  paint();
  // on a phone the preview sits under the list
  if (scroll && matchMedia("(max-width: 900px)").matches) $("view").scrollIntoView({ behavior: "smooth", block: "start" });
}

$("opts").addEventListener("click", (ev) => {
  const btn = ev.target.closest("button");
  if (btn?.dataset.city) showCity(found[btn.dataset.city], true);
  else if (btn) show(all.find(({ e }) => e.id === btn.dataset.id), true);
});
q.addEventListener("input", () => {
  found = []; searching = false; clearTimeout(timer);
  const text = q.value;
  if (looksLikeAddress(text) && !match(text).length) timer = setTimeout(() => lookupCity(text), 450);
  paint();
});
q.addEventListener("keydown", (ev) => {
  if (ev.key !== "Enter") return;
  const hits = match(q.value);
  if (hits.length) show(hits[0], true);
  else if (found.length) showCity(found[0], true);
});

(async () => {
  try {
    all = await Promise.all(index.map(async (e) => ({ e, b: await FILES[`./data/buildings/${e.id}.json`]() })));
    const first = all.find(({ e }) => e.demo_role === "hero_unretrofitted") || all[0];
    show(first, false);
  } catch (err) {
    $("msg").textContent = `Could not load the prepared buildings. ${err.message}`;
  }
})();
