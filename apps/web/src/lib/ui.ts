import * as THREE from 'three';

// ---- palette (spec) -------------------------------------------------------------
export const C = {
  bg: '#0B0D10', panel: '#14171C', text: '#E8EAED', muted: '#8A9099',
  open: '#FF4D4F', wall: '#EDE6DA', col: '#FFC53D', over: '#FA8C16', ground: '#2A2F36',
  green: '#52C41A', yellow: '#FADB14', orange: '#FA8C16', red: '#FF4D4F',
};

// class ids follow backend/common.py CLASSES
export const CLASSES = ['wall', 'window', 'door', 'garage_or_shopfront', 'column', 'balcony_or_overhang', 'roof_mass',
  'ground', 'sky_or_other', 'interior_column', 'interior_wall'];
export const LABEL_COLORS: Record<number, string> = {
  0: C.wall, 1: C.open, 2: C.open, 3: C.open, 4: C.col, 5: C.over, 6: C.over, 7: C.ground, 8: '#3a3f47', 9: C.col, 10: C.wall,
};
export const CLASS_NAMES: Record<string, string> = {
  wall: 'Wall', window: 'Window', door: 'Door', garage_or_shopfront: 'Garage / shop front', column: 'Column',
  balcony_or_overhang: 'Balcony / overhang', roof_mass: 'Roof mass', ground: 'Ground', interior_column: 'Column',
  interior_wall: 'Wall',
};

export function driftColor(d: number): string {
  const a = Math.abs(d);
  return a < 0.005 ? C.green : a < 0.01 ? C.yellow : a < 0.02 ? C.orange : C.red;
}
export function driftBand(d: number): string {
  const a = Math.abs(d);
  return a < 0.005 ? 'green' : a < 0.01 ? 'yellow' : a < 0.02 ? 'orange' : 'red';
}
export function bandClass(band?: string): string {
  return band === 'Check first' ? 'band-first' : band === 'Check soon' ? 'band-soon' : 'band-lower';
}
export function bandColor(band?: string): string {
  return band === 'Check first' ? C.red : band === 'Check soon' ? C.orange : C.green;
}
export const col3 = (hex: string) => new THREE.Color(hex);

// ---- formatting -----------------------------------------------------------------
export const pct = (v: number, d = 2) => `${(100 * v).toFixed(d)}%`;
export function len(m: number): string {
  const a = Math.abs(m);
  return a < 1 ? `${(m * 100).toFixed(1)} cm` : `${m.toFixed(2)} m`;
}
export function secs(s?: number | null): string {
  if (s == null) return '';
  return s < 1 ? `${(s * 1000).toFixed(0)} ms` : s < 60 ? `${s.toFixed(1)} s` : `${Math.floor(s / 60)}m ${Math.round(s % 60)}s`;
}

// numbers tick up when they change
const ticking = new WeakMap<HTMLElement, number>();
export function tick(el: HTMLElement, to: number, fmt: (v: number) => string, dur = 900) {
  const from = Number(el.dataset.v ?? (Number.isFinite(to) ? 0 : to));
  el.dataset.v = String(to);
  const t0 = performance.now();
  const prev = ticking.get(el);
  if (prev) cancelAnimationFrame(prev);
  const step = (t: number) => {
    const k = Math.min(1, (t - t0) / dur);
    const e = 1 - Math.pow(1 - k, 3);
    el.textContent = fmt(from + (to - from) * e);
    if (k < 1) ticking.set(el, requestAnimationFrame(step));
  };
  ticking.set(el, requestAnimationFrame(step));
}

export function h<K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Record<string, any> = {}, ...kids: (Node | string | null | undefined | false)[]): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'html') el.innerHTML = v;
    else el.setAttribute(k, String(v));
  }
  for (const c of kids) if (c != null && c !== false) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
}

// ---- sound: soft chime for the Diagnosis ------------------------------------------
let actx: AudioContext | null = null;
export function chime(i = 0) {
  try {
    actx ??= new AudioContext();
    const t = actx.currentTime;
    const base = [659.25, 783.99, 880.0, 987.77, 1174.66, 1318.51][i % 6];
    for (const [mult, g0] of [[1, 0.08], [2.01, 0.025], [3.02, 0.01]] as const) {
      const o = actx.createOscillator(); const g = actx.createGain();
      o.type = 'sine'; o.frequency.value = base * mult;
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(g0, t + 0.01); g.gain.exponentialRampToValueAtTime(0.0001, t + 1.4);
      o.connect(g).connect(actx.destination); o.start(t); o.stop(t + 1.5);
    }
  } catch { /* audio not available */ }
}
export function rumble(seconds = 1.2) {
  try {
    actx ??= new AudioContext();
    const t = actx.currentTime;
    const n = actx.sampleRate * seconds;
    const buf = actx.createBuffer(1, n, actx.sampleRate);
    const d = buf.getChannelData(0);
    let last = 0;
    for (let i = 0; i < n; i++) { last = 0.97 * last + 0.03 * (Math.random() * 2 - 1); d[i] = last * 4 * (1 - i / n); }
    const s = actx.createBufferSource(); s.buffer = buf;
    const g = actx.createGain(); g.gain.value = 0.25;
    s.connect(g).connect(actx.destination); s.start(t);
  } catch { /* audio not available */ }
}

/** append, skipping null / false children */
export function add(el: HTMLElement, ...kids: (Node | string | null | undefined | false)[]) {
  for (const k of kids) if (k != null && k !== false) el.append(k);
  return el;
}
