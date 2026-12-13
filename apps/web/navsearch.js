// Address search in the report's top bar: prepared buildings first, then any other SF address via /api/lookup.
import index from "./data/buildings/index.json";

const form = document.getElementById("nsearch"), q = document.getElementById("nq"), list = document.getElementById("nlist");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const norm = (s) => s.toLowerCase().replace(/[.,#]/g, " ").replace(/\bstreet\b/g, "st").replace(/\bboulevard\b/g, "blvd").replace(/\s+/g, " ").trim();
const short = (a) => a.replace(/, San Francisco, CA \d{5}$/, "");
const looksLikeAddress = (t) => /^\s*\d+[a-z]?\s+\S{2,}/i.test(t);

let hits = [], active = -1, timer = 0, note = "";

function local(text) {
  const n = norm(text);
  if (!n) return [];
  return index.filter((e) => norm(e.address).includes(n) || n.includes(norm(e.address.split(",")[0])))
    .map((e) => ({ id: e.id, address: e.address, sub: `${e.stories} stories · built ${e.year_built}` }));
}

function paint() {
  const rows = hits.map((h, i) => `<li role="option" id="nopt${i}" aria-selected="${i === active}" data-i="${i}"><b>${esc(short(h.address))}</b><small>${esc(h.sub)}</small></li>`).join("");
  list.innerHTML = rows || (note ? `<li class="note">${esc(note)}</li>` : "");
  const open = Boolean(rows || note) && document.activeElement === q;
  list.hidden = !open;
  q.setAttribute("aria-expanded", String(open));
  if (active >= 0) q.setAttribute("aria-activedescendant", `nopt${active}`); else q.removeAttribute("aria-activedescendant");
}

async function lookup(text) {
  note = "Searching San Francisco addresses…"; paint();
  try {
    const r = await fetch(`/api/lookup?q=${encodeURIComponent(text)}`);
    const data = r.ok ? await r.json() : { results: [] };
    if (q.value !== text) return;
    hits = data.results.filter((x) => !x.prepared).map((x) => ({ id: x.building_id, address: x.address, sub: "Public records, gathered on request" }));
    note = hits.length ? "" : "No San Francisco address matches.";
  } catch { if (q.value === text) { hits = []; note = "The address search is not reachable right now."; } }
  if (q.value === text) { active = hits.length ? 0 : -1; paint(); }
}

const go = (h) => { if (h) location.href = `/report.html?id=${encodeURIComponent(h.id)}`; };

q.addEventListener("input", () => {
  clearTimeout(timer); note = "";
  hits = local(q.value); active = hits.length ? 0 : -1;
  if (!hits.length && looksLikeAddress(q.value)) { const t = q.value; timer = setTimeout(() => lookup(t), 450); }
  paint();
});
q.addEventListener("keydown", (ev) => {
  if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
    if (!hits.length) return;
    ev.preventDefault();
    active = (active + (ev.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length; paint();
  } else if (ev.key === "Escape") { q.blur(); list.hidden = true; }
});
q.addEventListener("focus", paint);
q.addEventListener("blur", () => setTimeout(() => { list.hidden = true; q.setAttribute("aria-expanded", "false"); }, 150));
list.addEventListener("mousedown", (ev) => { const li = ev.target.closest("li[data-i]"); if (li) go(hits[+li.dataset.i]); });
form.addEventListener("submit", (ev) => {
  ev.preventDefault();
  if (hits.length) go(hits[Math.max(active, 0)]);
  else if (looksLikeAddress(q.value)) lookup(q.value);
  else { note = "Type a street number and name, e.g. 1407 Francisco St."; paint(); }
});
// "/" jumps to the search box, as on YouTube
document.addEventListener("keydown", (ev) => {
  if (ev.key === "/" && !/^(INPUT|TEXTAREA)$/.test(document.activeElement?.tagName)) { ev.preventDefault(); q.focus(); }
});
