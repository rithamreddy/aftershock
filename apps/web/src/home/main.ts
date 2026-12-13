import './home.css';
import './story.js';

const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const $ = <T extends Element = HTMLElement>(sel: string) => document.querySelector(sel) as T;

// Headline reveal: split text into characters and light them left to right once in view.
const heads = document.querySelectorAll<HTMLElement>('.rv');
for (const h of heads) {
  let n = 0;
  const walk = (el: Node) => {
    for (const node of [...el.childNodes]) {
      if (node.nodeType !== Node.TEXT_NODE) { walk(node); continue; }
      const f = document.createDocumentFragment();
      for (const c of node.textContent ?? '') {
        const s = document.createElement('span');
        s.className = 'ch'; s.textContent = c; s.style.transitionDelay = `${n++ * 18}ms`; f.append(s);
      }
      (node as ChildNode).replaceWith(f);
    }
  };
  walk(h);
}
if (reduce) heads.forEach((h) => h.classList.add('in'));
else {
  const io = new IntersectionObserver((es) => {
    for (const e of es) if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
  }, { threshold: 0.6 });
  heads.forEach((h) => io.observe(h));
}

// Stacked tool screens fan open after load, then take turns at the front in the order a
// visitor meets them: the front screen lifts away and slides in again at the back.
const stack = $('#stack');
setTimeout(() => stack.classList.add('open'), reduce ? 0 : 400);
const screens = [...stack.querySelectorAll<HTMLElement>('.scr')];
const typed = stack.querySelector<HTMLElement>('.m-typed')!;
let order = screens.map((_, k) => k), visible = false, paused = false;
const place = () => order.forEach((k, pos) => { screens[k].style.setProperty('--i', String(pos)); screens[k].style.zIndex = String(screens.length - pos); });
function typeAddress() {
  const text = typed.dataset.text!;
  let n = 0;
  typed.textContent = '';
  const tick = () => { typed.textContent = text.slice(0, ++n); if (n < text.length) setTimeout(tick, 35); };
  setTimeout(tick, 200);
}
function advance() {
  const front = screens[order[0]];
  front.classList.add('out');
  setTimeout(() => {
    order = [...order.slice(1), order[0]];
    front.style.transition = 'none';  // jump to the back unseen, then fade in there
    place();
    void front.offsetWidth;
    front.style.transition = '';
    front.classList.remove('out');
    place();
    if (order[0] === 0) typeAddress();
  }, 450);
}
if (!reduce) {
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }, { threshold: 0.3 }).observe(stack);
  stack.addEventListener('pointerenter', () => { paused = true; });
  stack.addEventListener('pointerleave', () => { paused = false; });
  setTimeout(() => { typeAddress(); setInterval(() => { if (visible && !paused && !document.hidden) advance(); }, 1800); }, 1600);
}

// 72% card: the magnitude bars grow when the card comes into view.
const mag = document.querySelector('.mag');
if (mag) {
  if (reduce) mag.classList.add('in');
  else new IntersectionObserver(([e], o) => { if (e.isIntersecting) { mag.classList.add('in'); o.disconnect(); } }, { threshold: 0.4 }).observe(mag);
}

// Hero: the section pins while scrolling moves a Cycles-rendered camera down the block
// (public/street, made by the Blender script), then shakes and scores the sample building.
const N = 72, S = 12, T1 = 615;  // path frames, shake-loop frames, first-mode period in ms
const pano = $('#pano'), cap = $('#cap'), bars = [...pano.querySelectorAll('.prog b')];
const canvas = $<HTMLCanvasElement>('#p3'), ctx = canvas.getContext('2d')!;
const CAPS = [
  'Reading the assessor roll, permits and the soft-story list.',
  'Matched a floor plan: the garage is 4% solid wall.',
  'Shaking it with the 2023 Kahramanmaraş record at 1.0 g.',
  'Seismic Risk Score 56, High. Brace the garage and it drops to 43.',
];
const queue: HTMLImageElement[] = [];
const img = (name: string) => { const im = Object.assign(new Image(), { decoding: 'async' }); im.dataset.src = `/street/${name}.jpg`; queue.push(im); return im; };
const path = Array.from({ length: N }, (_, i) => img(`f${String(i).padStart(3, '0')}`));
const shake = Array.from({ length: S }, (_, i) => img(`s${String(i).padStart(2, '0')}`));
const scored = img('scored');
// First frame now; the rest stream in, in scroll order, once the page itself has loaded.
const fetchFrame = (im: HTMLImageElement) => { if (!im.src) im.src = im.dataset.src!; };
fetchFrame(path[0]);
const streamRest = () => { let k = 0; const next = () => { for (let n = 0; n < 6 && k < queue.length; n++) fetchFrame(queue[k++]); if (k < queue.length) setTimeout(next, 120); }; next(); };
if (document.readyState === 'complete') streamRest(); else addEventListener('load', streamRest, { once: true });

let stage = 0, pan = 0;
const onScroll = () => {
  const r = pano.getBoundingClientRect();
  const p = Math.max(0, Math.min(1, -r.top / (r.height - innerHeight)));
  pan = Math.min(1, p / 0.62);  // the camera arrives before the shake, so it plays at the close-up
  const st = p < 0.3 ? 0 : p < 0.62 ? 1 : p < 0.88 ? 2 : 3;
  if (st !== stage) {
    stage = st; cap.classList.add('out');
    setTimeout(() => { cap.textContent = CAPS[st]; cap.classList.remove('out'); }, 200);
  }
  bars.forEach((b, i) => b.classList.toggle('on', i <= st));
  pano.classList.toggle('shake', st === 2 && !reduce);
  pano.classList.toggle('scored', st === 3);
};
addEventListener('scroll', onScroll, { passive: true });
addEventListener('resize', onScroll);
onScroll();

const resize = () => { canvas.width = canvas.clientWidth * devicePixelRatio; canvas.height = canvas.clientHeight * devicePixelRatio; };
addEventListener('resize', resize); resize();

// object-fit: cover, anchored right so the sample building stays clear of the headline
function cover(im: HTMLImageElement, alpha = 1) {
  if (!im.complete || !im.naturalWidth) return false;
  const k = Math.max(canvas.width / im.naturalWidth, canvas.height / im.naturalHeight);
  const w = im.naturalWidth * k, h = im.naturalHeight * k;
  ctx.globalAlpha = alpha; ctx.drawImage(im, canvas.width - w, (canvas.height - h) / 2, w, h); ctx.globalAlpha = 1;
  return true;
}
function frame(now: number) {
  if (stage === 3) cover(scored);
  else if (stage === 2 && !reduce) cover(shake[Math.floor(now / (T1 / S)) % S]);
  else {
    const f = pan * (N - 1), i = Math.floor(f), t = f - i;
    let j = i; while (j > 0 && !path[j].naturalWidth) j--;  // until frame i arrives, hold the nearest earlier one
    if (cover(path[j]) && j === i && t > 0 && path[i + 1]) cover(path[i + 1], t);  // cross-fade neighbouring frames
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

// Facts grid: count each stat up from 0 the first time it scrolls into view.
// Reads the number from the text itself, so "$152", "72%" and "35,355" keep their prefix, suffix and commas.
const stats = [...document.querySelectorAll<HTMLElement>('.bento .num')].filter((el) => /^\D*[\d,]+\D*$/.test(el.textContent!));
if (!reduce) {
  const sio = new IntersectionObserver((es) => {
    for (const e of es) {
      if (!e.isIntersecting) continue;
      sio.unobserve(e.target);
      const el = e.target as HTMLElement, full = el.textContent!;
      const [, pre, num, suf] = full.match(/^(\D*)([\d,]+)(\D*)$/)!;
      const to = +num.replace(/,/g, ''), commas = num.includes(','), t0 = performance.now();
      el.style.minWidth = `${el.offsetWidth}px`;  // no reflow while digits change width
      el.setAttribute('aria-hidden', 'true');
      el.after(Object.assign(document.createElement('span'), { className: 'sr', textContent: full }));
      const tick = (now: number) => {
        const k = Math.min(1, (now - t0) / 1200), v = Math.round(to * (1 - (1 - k) ** 3));
        el.textContent = pre + (commas ? v.toLocaleString('en-US') : v) + suf;
        if (k < 1) requestAnimationFrame(tick); else el.textContent = full;
      };
      requestAnimationFrame(tick);
    }
  }, { threshold: 0.6 });
  stats.forEach((s) => sio.observe(s));
}
