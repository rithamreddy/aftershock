import '../styles/base.css';
import '../landing/landing.css';
import 'katex/dist/katex.min.css';
import './home.css';
import * as THREE from 'three';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import Lenis from 'lenis';
import katex from 'katex';
import { Viewer, setGrid } from '../viewer/viewer';
import { getJSON } from '../lib/data';
import { h, pct, C } from '../lib/ui';
import { LineBuilding } from './linework';
import { buildModel, simulate, fragility, score, stiffness, type Input, type Model, type Sim } from './engine';

const $ = (id: string) => document.getElementById(id)!;
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const phone = () => innerWidth <= 900;

// ---- scenario (sample building; see the ledger for provenance) ----------------------------------------
const PGA = 1.0;                                   // g, a near-fault scenario inside the spec's 0.1–1.2 g range
const DS = { slight: 0.004, moderate: 0.01, extensive: 0.025, complete: 0.06 }; // illustrative Hazus-style medians
const BETA = 0.6;
const S_P154 = 0.7;                                // illustrative P-154 final score
const EXAG = 12;
const DS_COL = (d: number) => { const a = Math.abs(d); return a < DS.slight ? C.green : a < DS.moderate ? C.yellow : a < DS.extensive ? C.orange : C.red; };
const DS_NAME = (d: number) => { const a = Math.abs(d); return a < DS.slight ? 'no' : a < DS.moderate ? 'slight' : a < DS.extensive ? 'moderate' : a < DS.complete ? 'extensive' : 'complete'; };

// ---- typeset every equation once ------------------------------------------------------------------------
document.querySelectorAll<HTMLElement>('.eq[data-tex]').forEach((el) => {
  const box = h('div', { class: 'eq-tex' });
  katex.render(el.dataset.tex!, box, { displayMode: true, throwOnError: false });
  el.prepend(box, h('span', { class: 'eqn', 'aria-hidden': 'true' }, `(${el.dataset.n})`));
});
document.querySelectorAll<HTMLElement>('.m[data-tex]').forEach((el) => katex.render(el.dataset.tex!, el, { throwOnError: false }));

// ---- scroll -----------------------------------------------------------------------------------------------
gsap.registerPlugin(ScrollTrigger);
let lenis: Lenis | null = null;
if (!reduce) {
  lenis = new Lenis({ lerp: 0.09 });
  lenis.on('scroll', ScrollTrigger.update);
  gsap.ticker.add((t) => lenis!.raf(t * 1000));
  gsap.ticker.lagSmoothing(0);
}
document.querySelectorAll<HTMLAnchorElement>('a[href^="#"]').forEach((a) => a.addEventListener('click', (e) => {
  const t = document.querySelector(a.getAttribute('href')!) as HTMLElement | null; if (!t) return;
  e.preventDefault();
  if (lenis) lenis.scrollTo(t, { offset: 0, duration: 1.4 }); else t.scrollIntoView();
  history.replaceState(null, '', a.getAttribute('href'));
}));

// ---- scene ------------------------------------------------------------------------------------------------
const v = new Viewer($('stage'));
v.controls.enableZoom = false;
v.controls.enablePan = false;
v.controls.enableRotate = false; // the page scrolls; the camera is directed, not dragged
v.autoOrbit = !reduce;

let md: Model, mdFix: Model, base: Sim, fixed: Sim;
let state = '';
let modeT = 0;
const R = { P: 0, Pfix: 0, sc: score(S_P154, 0), scFix: score(S_P154, 0), th: 0, thFix: 0 };

// the building: an engineer's line drawing; a faint copy is the as-is ghost during the retrofit
const SHAPE = { W: 7.6, D: 30, heights: [3, 3, 3, 3] };
const bld = new LineBuilding(SHAPE), ghost = new LineBuilding(SHAPE, true);
ghost.setOpacity(0);
v.renderer.localClippingEnabled = true;
v.root.add(bld.group, ghost.group);
setGrid(v.grid, bld.size);

// playback of a simulation result
const play = { sim: null as Sim | null, t: 0, on: false };
const idx = () => (play.sim ? Math.min(play.sim.time_s.length - 1, Math.max(0, Math.round(play.t / play.sim.dt_out_s))) : 0);
let drift: number[] | null = null;
function apply() {
  const sim = play.sim; if (!sim) return;
  const i = idx(), cs = sim.cases.weak;
  bld.setDisp([0, ...cs.u[i].map((x) => x * EXAG)]);
  drift = cs.drift[i];
  bld.setTint(drift.map(DS_COL));
  if (state === 'fix' && base) ghost.setDisp([0, ...base.cases.weak.u[i].map((x) => x * EXAG)]);
  v.shake.set(sim.ag_g[i] * bld.H * 0.012 * Math.min(1, EXAG / 10), 0, 0); // ground moves with the record (cosmetic)
}

// overlay: level datums beside the drawing, drift meters during the shake
const datums = bld.levels.map((y, k) => h('div', { class: 'datum' }, k === 0 ? '±0.00  GROUND' : `+${y.toFixed(2)}  ${k === bld.N ? 'ROOF' : 'L' + (k + 1)}`));
const softLbl = h('div', { class: 'datum red' }, 'SOFT STORY');
const meters = Array.from({ length: bld.N }, (_, i) => h('div', { class: 'meter' }, h('span', { class: 'lbl' }, i === 0 ? 'G' : `F${i + 1}`), h('div', { class: 'bar' }, h('b'), h('s')), h('span', { class: 'v' }, '0.00%')));
const peak = new Array(bld.N).fill(0);
v.overlay.append(...datums, softLbl, ...meters);
function overlay() {
  let c = bld.corners[0], bx = -1e9; // the corner furthest right on screen
  for (const k of bld.corners) { const x = v.project(k.clone().setY(bld.H / 2)).x; if (x > bx) { bx = x; c = k; } }
  const out = c.clone().setY(0).sub(bld.center.clone().setY(0)).normalize().multiplyScalar(1.2);
  const put = (el: HTMLElement, y: number, k: number, show: boolean, dx = 0) => {
    const p = v.project(bld.at(c.clone().add(out), y, k).add(v.root.position));
    el.style.left = `${Math.min(p.x + dx, v.host.clientWidth - 190)}px`; el.style.top = `${p.y}px`; el.classList.toggle('show', show);
  };
  const quiet = ['hero', 'assemble', 'model', 'modes'].includes(state) && !phone();
  datums.forEach((el, k) => put(el, bld.levels[k], k - 1, quiet));
  put(softLbl, (bld.levels[0] + bld.levels[1]) / 2, 0, quiet);
  meters.forEach((el, i) => {
    const on = !!drift && ['replay', 'score', 'fix'].includes(state) && !phone();
    put(el, (bld.levels[i] + bld.levels[i + 1]) / 2, i, on, 14);
    if (!on || !drift) return;
    const d = Math.abs(drift[i] ?? 0), col = DS_COL(d);
    peak[i] = Math.max(peak[i], d);
    const b = el.querySelector('b') as HTMLElement, m = el.querySelector('s') as HTMLElement, t = el.querySelector('.v') as HTMLElement;
    b.style.width = `${Math.min(100, (d / DS.extensive) * 100)}%`; b.style.background = col;
    m.style.left = `${Math.min(100, (peak[i] / DS.extensive) * 100)}%`;
    t.textContent = pct(d, 2); t.style.color = col;
  });
}

async function boot() {
  frame();
  $('loader').classList.add('done');
  setState(currentState(), true);
  const b = await getJSON('/demo/towerA/bundle.json'); // wall density per story, from the representative plan

  // physics: the record is fetched after the building is on screen
  const rec = await getJSON('/demo/towerA/physics_turkey_2023_none.json');
  const ag: number[] = rec.ag_g, dt: number = rec.dt_out_s;
  let ip = 0; ag.forEach((x, i) => { if (Math.abs(x) > Math.abs(ag[ip])) ip = i; });
  const i0 = Math.max(0, ip - Math.round(6 / dt));
  const win = ag.slice(i0, i0 + Math.round(24 / dt));
  const input: Input = { heights: [3, 3, 3, 3], areaPerStory: 230, floorKPa: 1.2, rho: b.floors.floors.map((f: any) => f.solid_wall_ratio), Ct: 0.02, x: 0.75, zeta: 0.05, retrofit: false };
  md = buildModel(input); mdFix = buildModel({ ...input, retrofit: true });
  const name = '2023 Kahramanmaraş Mw 7.8 · KO.KHMN N-S';
  base = simulate(md, win, dt, name, PGA, 1); fixed = simulate(mdFix, win, dt, name, PGA, 1);
  R.th = Math.max(...base.cases.weak.peak_drift); R.thFix = Math.max(...fixed.cases.weak.peak_drift);
  R.P = fragility(R.th, DS.extensive, BETA); R.Pfix = fragility(R.thFix, DS.extensive, BETA);
  R.sc = score(S_P154, R.P); R.scFix = score(S_P154, R.Pfix);
  fill(input, rec.record.pga_g);
  softLbl.textContent = `SOFT STORY · ρ = ${pct(input.rho[0], 0)}`;
  document.body.classList.add('ready');
  setState(state, true);
}

// ---- numbers into the page ---------------------------------------------------------------------------------
const MN = (x: number) => (x / 1e6).toFixed(1);
const fl = (i: number) => (i === 0 ? 'Ground' : `Floor ${i + 1}`);
const tierCol = (sc: number) => (sc < 25 ? C.green : sc < 50 ? C.yellow : sc < 75 ? C.orange : C.red);
const tex = (s: string) => { const e = h('span', { class: 'm' }); katex.render(s, e, { throwOnError: false }); return e; };
const td = (...k: (Node | string)[]) => h('td', {}, ...k);
const num = (x: string, style?: any) => h('td', { class: 'num', style }, x);

function fill(inp: Input, recPga: number) {
  const n = md.m.length, hm = inp.heights.reduce((a, b) => a + b, 0);

  const rows: [string, string, string, string][] = [
    ['Stories', String(n), 'Assessor roll · wv5m-vpq2', 'documented'],
    ['Height', `${hm.toFixed(1)} m`, 'Stories × 3.0 m story height', 'derived'],
    ['Floor area', `${(inp.areaPerStory * n).toLocaleString()} m²`, 'Assessor roll · wv5m-vpq2', 'documented'],
    ['Structure', 'Wood frame', 'Assessor use code → building type', 'derived'],
    ['Soft-story list', 'Listed, not retrofitted', 'Soft-Story Properties · beah-shgi', 'documented'],
    ['Retrofit permit', 'None found', 'Building permits · i98e-djp9', 'documented'],
    ['Wall density', inp.rho.map((r) => pct(r, 0)).join(' · '), 'Floor plans · CubiCasa5K match', 'representative'],
    ['Floor weight', `${inp.floorKPa} kPa`, 'Typical for wood frame', 'default'],
    ['P-154 score S', S_P154.toFixed(1), 'Until the official form tables land', 'illus'],
  ];
  const cap = (s: string) => (s === 'illus' ? 'Illustrative' : s[0].toUpperCase() + s.slice(1));
  $('ledger').append(
    h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Field'), h('th', { scope: 'col' }, 'Value'), h('th', { scope: 'col' }, 'Source'), h('th', { scope: 'col' }, h('span', { class: 'sr' }, 'Provenance')))),
    h('tbody', {}, ...rows.map(([f, val, s, pv]) => h('tr', {}, h('th', { scope: 'row' }, f), num(val), h('td', { class: 'src' }, s), td(h('span', { class: `pv ${pv}` }, cap(pv)))))));

  // 02 model
  $('g-hn').textContent = `hₙ = ${(hm / 0.3048).toFixed(1)} ft`;
  $('g-ta').textContent = `Tₐ = ${md.Ta.toFixed(3)} s`;
  const rho = $('rho');
  rho.append(h('div', { class: 'rho-ref', style: { bottom: `${100 * md.rhoUpper}%` } }, h('span', {}, `ρ upper ${pct(md.rhoUpper, 0)}`)));
  inp.rho.forEach((r, i) => rho.append(h('div', { class: `rho-b ${md.ratio[i] <= 0.15 ? 'soft' : ''}` },
    h('i', { style: { height: `${Math.max(2, 100 * r)}%` } }), h('b', {}, pct(r, 0)), h('span', {}, i === 0 ? 'Ground' : `F${i + 1}`))));
  rho.setAttribute('aria-label', `Wall density per story: ${inp.rho.map((r, i) => `${i === 0 ? 'ground' : 'floor ' + (i + 1)} ${pct(r, 0)}`).join(', ')}`);
  const K = stiffness(md.k);
  $('matK').append(...K.map((r, i) => h('tr', {}, ...r.map((x, j) => h('td', { class: i === 0 && j === 0 ? 'hot' : x === 0 ? 'zero' : '' }, x === 0 ? '0' : MN(x))))));
  $('knote').append('k₁ = ', h('b', { class: 'red' }, `${md.ratio[0].toFixed(2)} k`), ` = ${MN(md.k[0])} MN/m: the soft story. Uniform k = ${MN(md.kUniform)} MN/m.`);
  $('matM').append(...md.m.map((x, i) => h('tr', {}, h('td', { class: 'lbl' }, i === 0 ? 'G' : `F${i + 1}`), h('td', {}, (x / 1000).toFixed(1)))));
  $('mnote').textContent = `m = w·A/g with ${inp.floorKPa} kPa over ${inp.areaPerStory} m²; roof 0.75×.`;

  // 03 periods
  $('periods-t').append(h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Mode'), h('th', { scope: 'col' }, 'Period'), h('th', { scope: 'col' }, 'Frequency'))),
    h('tbody', {},
      h('tr', { class: 'ref' }, h('th', { scope: 'row' }, tex('T_a'), ' uniform'), num(`${md.Ta.toFixed(3)} s`), num(`${(1 / md.Ta).toFixed(2)} Hz`)),
      ...md.T.map((t, i) => h('tr', { class: i === 0 ? 'key' : '' }, h('th', { scope: 'row' }, tex(`T_${i + 1}`)), num(`${t.toFixed(3)} s`), num(`${md.f[i].toFixed(2)} Hz`)))));
  drawMode(md.phi1);

  // 04 shake
  $('g-ray').textContent = `a₀ = ${md.a0.toFixed(3)} s⁻¹, a₁ = ${(md.a1 * 1000).toFixed(2)} ms`;
  $('s-rec').textContent = `${base.record.name}: a real strong-motion recording, scaled from ${recPga.toFixed(2)} g to a ${PGA.toFixed(1)} g near-fault scenario. Any record can be swapped in. Motion drawn ${EXAG}× larger.`;

  // 05 score
  const sc = R.sc;
  $('s-score').textContent = String(sc.score); ($('s-score') as HTMLElement).style.color = tierCol(sc.score);
  $('s-tier').textContent = sc.tier; ($('s-tier') as HTMLElement).style.color = tierCol(sc.score);
  ($('tmark') as HTMLElement).style.left = `${sc.score}%`;
  const wf = base.cases.weak.worst_floor;
  $('worked').append(h('tbody', {},
    h('tr', {}, h('th', { scope: 'row' }, tex('S'), ' P-154 final'), num(S_P154.toFixed(1)), h('td', { class: 'num dim' }, tex(`r_S = ${sc.rS.toFixed(3)}`)), td(h('span', { class: 'pv illus' }, 'Illustrative'))),
    h('tr', {}, h('th', { scope: 'row' }, tex('\\theta_{\\max}'), ` ${fl(wf).toLowerCase()} story`), num(pct(R.th, 2), { color: DS_COL(R.th) }), h('td', { class: 'num dim' }, `${DS_NAME(R.th)} damage`), td(h('span', { class: 'pv derived' }, 'Computed'))),
    h('tr', {}, h('th', { scope: 'row' }, tex('\\theta_{\\text{ext}},\\ \\beta')), num(`${pct(DS.extensive, 1)}, ${BETA}`), h('td', { class: 'num dim' }, tex(`P_{\\text{ext}} = ${R.P.toFixed(3)}`)), td(h('span', { class: 'pv illus' }, 'Illustrative')))));

  // 06 retrofit
  const a = base.cases.weak, c = fixed.cases.weak;
  $('delta').append(h('span', { style: { color: tierCol(sc.score) } }, String(sc.score)),
    h('span', { class: 'arrow', 'aria-hidden': 'true', html: '<svg viewBox="0 0 48 16" width="48" height="16"><path d="M2 8h40M34 2l8 6-8 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>' }),
    h('span', { style: { color: tierCol(R.scFix.score) } }, String(R.scFix.score)), h('small', {}, `${sc.tier} → ${R.scFix.tier}`));
  $('delta').setAttribute('aria-label', `Score ${sc.score} before, ${R.scFix.score} after the retrofit`);
  $('g-fix').textContent = `3 × ${MN(md.k[0])} = ${MN(3 * md.k[0])} MN/m, under the ${MN(md.kUniform)} MN/m cap, so k₁′ = ${MN(mdFix.k[0])} MN/m.`;
  const cell = (d: number) => num(pct(d, 2), { color: DS_COL(d) });
  $('fixT').append(h('thead', {}, h('tr', {}, h('th', {}, h('span', { class: 'sr' }, 'Quantity')), h('th', { scope: 'col' }, 'As is'), h('th', { scope: 'col' }, 'Retrofitted'))),
    h('tbody', {},
      h('tr', {}, h('th', { scope: 'row' }, tex('k_1')), num(`${MN(md.k[0])} MN/m`), num(`${MN(mdFix.k[0])} MN/m`)),
      h('tr', {}, h('th', { scope: 'row' }, tex('T_1')), num(`${md.T[0].toFixed(3)} s`), num(`${mdFix.T[0].toFixed(3)} s`)),
      h('tr', {}, h('th', { scope: 'row' }, 'Ground drift'), cell(a.peak_drift[0]), cell(c.peak_drift[0])),
      h('tr', {}, h('th', { scope: 'row' }, tex('P_{\\text{ext}}')), num(R.P.toFixed(3)), num(R.Pfix.toFixed(3)))));
}

function drawMode(phi: number[]) {
  const svg = $('mode1'), ns = 'http://www.w3.org/2000/svg';
  const n = phi.length, x0 = 46, sx = 120, y0 = 186, H = 160;
  const el = (tag: string, a: Record<string, string | number>, text?: string) => { const e = document.createElementNS(ns, tag); for (const k in a) e.setAttribute(k, String(a[k])); if (text) e.textContent = text; svg.append(e); return e; };
  const txt = { fill: '#9AA1AB', 'font-size': 12, 'font-family': 'JetBrains Mono Variable, monospace' };
  for (let i = 0; i <= n; i++) { const y = y0 - (i / n) * H; el('line', { x1: x0 - 4, y1: y, x2: x0 + sx + 10, y2: y, stroke: '#232830' }); el('text', { ...txt, x: 0, y: y + 4 }, i === 0 ? 'base' : i === n ? 'roof' : `F${i + 1}`); }
  el('line', { x1: x0, y1: y0, x2: x0, y2: y0 - H, stroke: '#3a414c', 'stroke-dasharray': '3 3' });
  const pts = [[x0, y0], ...phi.map((p, i) => [x0 + p * sx, y0 - ((i + 1) / n) * H])];
  el('polyline', { points: pts.map((p) => p.join(',')).join(' '), fill: 'none', stroke: C.red, 'stroke-width': 2.5, 'stroke-linejoin': 'round' });
  pts.slice(1).forEach(([x, y]) => el('circle', { cx: x, cy: y, r: 4, fill: C.red }));
  el('text', { ...txt, x: x0 + phi[0] * sx + 9, y: y0 - H / n + 4, fill: '#FF8587' }, `${(phi[0] * 100).toFixed(0)}%`);
  el('text', { ...txt, x: x0, y: 212 }, 'roof = 1');
}

// ---- seismograph: ground acceleration on top, ground-story drift below, labels above each lane --------------
function drawSeis(sim: Sim, t: number) {
  const c = $('seis') as HTMLCanvasElement, ctx = c.getContext('2d')!;
  const dpr = Math.min(2, devicePixelRatio), W = c.clientWidth, H = c.clientHeight;
  if (c.width !== Math.round(W * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
  const T = sim.time_s[sim.time_s.length - 1], x = (s: number) => (s / T) * W;
  const n = sim.time_s.length, lane = (H - 36) / 2, y1 = 16 + lane / 2, y2 = 34 + lane * 1.5;
  ctx.font = '12px "JetBrains Mono Variable", monospace'; ctx.fillStyle = '#9AA1AB';
  ctx.fillText('ground acceleration', 0, 11); ctx.fillText('ground-story drift', 0, 29 + lane);
  let amax = 1e-6; for (const a of sim.ag_g) amax = Math.max(amax, Math.abs(a));
  ctx.strokeStyle = 'rgba(232,234,237,.7)'; ctx.lineWidth = 1; ctx.beginPath();
  for (let i = 0; i < n; i++) { const px = x(sim.time_s[i]), py = y1 - (sim.ag_g[i] / amax) * lane * 0.44; if (i) ctx.lineTo(px, py); else ctx.moveTo(px, py); }
  ctx.stroke();
  const d = sim.cases.weak.drift; let dmax = DS.extensive * 1.1; for (const r of d) dmax = Math.max(dmax, Math.abs(r[0]));
  const yd = (v: number) => y2 - (v / dmax) * lane * 0.46;
  ctx.setLineDash([3, 4]); ctx.strokeStyle = 'rgba(255,77,79,.5)';
  for (const s of [1, -1]) { ctx.beginPath(); ctx.moveTo(0, yd(s * DS.extensive)); ctx.lineTo(W, yd(s * DS.extensive)); ctx.stroke(); }
  ctx.setLineDash([]); ctx.fillStyle = '#FF8587'; ctx.textAlign = 'right'; ctx.fillText('extensive damage', W, yd(DS.extensive) - 4); ctx.textAlign = 'left';
  ctx.lineWidth = 1.4;
  for (let i = 1; i < n; i++) { ctx.strokeStyle = DS_COL(d[i][0]); ctx.beginPath(); ctx.moveTo(x(sim.time_s[i - 1]), yd(d[i - 1][0])); ctx.lineTo(x(sim.time_s[i]), yd(d[i][0])); ctx.stroke(); }
  const px = x(t); ctx.strokeStyle = C.red; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(px, 16); ctx.lineTo(px, H); ctx.stroke();
}

// ---- camera framing ----------------------------------------------------------------------------------------
function frame() {
  v.viewShift = phone() ? 0 : 0.2;
  v.viewShiftY = phone() ? 0.2 : 0;
  v.resize();
  v.frame3(bld.center.clone(), bld.size, new THREE.Vector3(1.0, 0.3, 1.0), phone() ? 3.9 : 2.7);
}
addEventListener('resize', frame);

// ---- states ------------------------------------------------------------------------------------------------
const STEP: Record<string, string> = { assemble: 'records', model: 'model', modes: 'modes', replay: 'replay', score: 'score', fix: 'fix' };
const links = [...document.querySelectorAll<HTMLAnchorElement>('.pipe a')];
function setPipe(s: string) {
  const k = links.findIndex((a) => a.dataset.step === STEP[s]);
  links.forEach((a, i) => { a.classList.toggle('on', i === k); a.classList.toggle('done', k >= 0 && i < k); if (i === k) a.setAttribute('aria-current', 'step'); else a.removeAttribute('aria-current'); });
  document.body.classList.toggle('in-pipe', k >= 0);
  $('nav').querySelector('.pipe-now')!.textContent = k >= 0 ? `${k + 1} / 6  ${links[k].textContent}` : '';
}

function setState(s: string, force = false) {
  if (s === state && !force) return;
  state = s; setPipe(s);
  play.on = false; play.sim = null; drift = null; peak.fill(0);
  bld.setDisp([]); bld.setTint(null); ghost.setDisp([]); v.shake.set(0, 0, 0);
  bld.braces.visible = s === 'fix';
  gsap.killTweensOf([fade, ex, rev]);
  gsap.to(fade, { a: s === 'facts' || s === 'end' ? 0 : 1, duration: reduce ? 0 : 0.8, onUpdate: () => bld.setOpacity(fade.a) });
  ghost.setOpacity(s === 'fix' ? 1 : 0);
  if (s === 'model' && !reduce) gsap.to(ex, { k: 0.7, duration: 1.1, ease: 'expo.out', delay: 0.2, onUpdate: () => bld.setExplode(ex.k) });
  else { ex.k = s === 'model' ? 0.7 : 0; bld.setExplode(ex.k); }
  if (s === 'assemble' && !reduce) gsap.fromTo(rev, { y: -0.5 }, { y: bld.H + 4, duration: 2.4, ease: 'power2.inOut', onUpdate: () => bld.reveal(rev.y) });
  else bld.reveal(Infinity);
  if (s === 'modes') modeT = 0;
  if (!base) return;
  const peakT = (sim: Sim) => sim.cases.weak.peak_drift_time_s[sim.cases.weak.worst_floor];
  if (s === 'replay') { play.sim = base; play.t = reduce ? peakT(base) : 0; play.on = !reduce; apply(); }
  if (s === 'score') { play.sim = base; play.t = peakT(base); apply(); }
  if (s === 'fix') { play.sim = fixed; play.t = reduce ? peakT(fixed) : 0; play.on = !reduce; apply(); }
}
const fade = { a: 1 }, ex = { k: 0 }, rev = { y: 0 };

function currentState() {
  const mid = innerHeight * 0.5;
  for (const sec of document.querySelectorAll<HTMLElement>('.ch')) { const r = sec.getBoundingClientRect(); if (r.top <= mid && r.bottom >= mid) return sec.dataset.state!; }
  return 'hero';
}

document.querySelectorAll<HTMLElement>('.ch').forEach((sec) => {
  const card = sec.querySelector('.card, .facts-wrap, .closing-in');
  if (card && !reduce) gsap.from(card, { y: 40, opacity: 0, filter: 'blur(6px)', duration: 1.1, ease: 'expo.out', clearProps: 'filter', scrollTrigger: { trigger: sec, start: 'top 80%' } });
});
ScrollTrigger.create({ start: 0, end: 'max', onUpdate: (st) => {
  ($('progress').firstElementChild as HTMLElement).style.transform = `scaleX(${st.progress})`;
  $('nav').classList.toggle('scrolled', st.scroll() > 40);
  setState(currentState()); // whichever section crosses mid-viewport; robust to jumps across sections
} });

// ---- per frame ---------------------------------------------------------------------------------------------
const hud = { t: $('h-t'), ag: $('h-ag'), u: $('h-u'), th: $('h-th') };
v.onFrame((dt) => {
  if (state === 'modes' && md) {
    modeT += reduce ? 0 : dt;
    const a = Math.sin(2 * Math.PI * (md.f[0] / 4) * modeT + (reduce ? Math.PI / 2 : 0)) * bld.H * 0.06;
    bld.setDisp([0, ...md.phi1.map((p) => p * a)]);
  } else if (play.on && play.sim) {
    play.t += dt;
    if (play.t > play.sim.time_s[play.sim.time_s.length - 1]) { play.t = 0; peak.fill(0); }
    apply();
  }
  overlay();
  if (state === 'replay' && play.sim) {
    const i = idx(), cs = play.sim.cases.weak, g = play.sim.ag_g[i];
    hud.t.textContent = `${play.t.toFixed(2)} s`;
    hud.ag.textContent = `${g >= 0 ? '+' : '−'}${Math.abs(g).toFixed(3)} g`;
    hud.u.textContent = `${(cs.u[i][cs.u[i].length - 1] * 1000).toFixed(0)} mm`;
    const th = Math.abs(cs.drift[i][0]); hud.th.textContent = pct(th, 2); hud.th.style.color = DS_COL(th);
    drawSeis(play.sim, play.t);
  }
});

boot().catch((e) => {
  const l = $('loader'); l.classList.add('error');
  l.querySelector('.ld-txt')!.textContent = `The earthquake record didn't load (${e.message}). The text and equations still work; reload to try again.`;
});
