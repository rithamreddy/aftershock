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

let all = [], cur = null;
const q = $("q");

function match(text) {
  const n = norm(text);
  if (!n) return all;
  return all.filter(({ e }) => norm(e.address).includes(n) || n.includes(norm(e.address.split(",")[0])));
}

function paint() {
  const hits = match(q.value);
  $("opts").innerHTML = hits.map(({ e, b }) => `<li><button type="button" class="${cls(b)}" aria-pressed="${e.id === cur?.e.id}" data-id="${e.id}"><i></i><b>${esc(short(e.address))}</b><small>${facts(e)}</small></button></li>`).join("");
  $("none").hidden = !!hits.length;
  if (!hits.length) $("none").innerHTML = `“${esc(q.value.trim())}” isn’t prepared yet. <span>Clear the search to see the eight that are.</span>`;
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
  if (btn) show(all.find(({ e }) => e.id === btn.dataset.id), true);
});
q.addEventListener("input", paint);
q.addEventListener("keydown", (ev) => {
  if (ev.key !== "Enter") return;
  const hits = match(q.value);
  if (hits.length) show(hits[0], true);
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
