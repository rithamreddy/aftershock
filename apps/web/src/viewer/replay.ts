import type { Twin } from './twin';
import { driftColor, C } from '../lib/ui';

/** Drives the twin from a physics result: per-floor displacement (exaggerated), drift colours, soft-story flash. */
export class Replay {
  sim: any = null;
  t = 0;
  playing = false;
  exag = 50;
  rate = 1;
  caseKey: 'weak' | 'strong' = 'weak';
  ghostCase: 'rest' | 'other' = 'rest';
  shakeGround = true;
  onTime: ((t: number) => void)[] = [];
  drift: number[] | null = null;
  colors: string[] = [];
  colorOf: (d: number) => string = driftColor;

  constructor(public tw: Twin) {}

  get lam() { return this.sim?.retrofit_ctx?.prototype_scale ?? 1; }
  get dt() { return this.sim?.dt_out_s ?? 0.02; }
  get duration() { return this.sim ? this.sim.time_s[this.sim.time_s.length - 1] : 0; }

  load(sim: any) { this.sim = sim; this.t = Math.min(this.t, this.duration); this.apply(); }

  idx(t = this.t) { return Math.max(0, Math.min(this.sim.time_s.length - 1, Math.round(t / this.dt))); }

  levels(caseKey: 'weak' | 'strong', i: number): number[] {
    const u: number[] = this.sim.cases[caseKey].u[i];
    return [0, ...u.map((x) => (x / this.lam) * this.exag)];
  }

  step(dt: number) {
    if (!this.sim) return;
    if (this.playing) {
      this.t += dt * this.rate;
      if (this.t > this.duration) this.t = 0;
    }
    this.apply();
  }

  apply(target = this.tw.u, sim = this.sim) {
    if (!sim) return;
    const prev = this.sim; this.sim = sim;
    const i = this.idx();
    const tw = this.tw;
    tw.setDisp(this.levels(this.caseKey, i), target);
    const d: number[] = sim.cases[this.caseKey].drift[i];
    this.drift = d;
    this.colors = d.map(this.colorOf);
    const a = target.uDriftCol.value as any[];
    this.colors.forEach((c, k) => a[k]?.set(c));
    target.uDriftMix.value = 0.82;
    // soft story flashes when its drift is in the orange/red band
    const worst = sim.cases[this.caseKey].worst_floor;
    const dw = Math.abs(d[worst] ?? 0);
    target.uPulseFloor.value = worst;
    target.uPulse.value = dw >= 0.005 ? 0.35 + 0.35 * Math.sin(performance.now() / 90) * Math.min(1, dw / 0.01) : 0;
    // ghost: at rest, or the other material case
    tw.gu.uAlpha.value = 0.16;
    if (this.ghostCase === 'other') tw.setDisp(this.levels(this.caseKey === 'weak' ? 'strong' : 'weak', i), tw.gu);
    else tw.setDisp([0], tw.gu);
    // the ground plane shakes with the record (cosmetic: proportional to recorded acceleration)
    const ag = sim.ag_g[i] ?? 0;
    if (this.shakeGround && target === tw.u) tw.v.shake.copy(tw.dir).multiplyScalar(ag * tw.H * 0.012 * Math.min(1, this.exag / 10));
    for (const f of this.onTime) f(this.t);
    this.sim = prev;
  }

  stop() {
    const tw = this.tw;
    tw.setDisp([0]); tw.u.uDriftMix.value = 0; tw.u.uPulse.value = 0; tw.gu.uAlpha.value = 0;
    tw.v.shake.set(0, 0, 0);
    this.drift = null;
  }
}

/** Seismograph strip: recorded ground acceleration + the worst floor's drift, playhead, drag to scrub. */
export class Seismograph {
  ctx: CanvasRenderingContext2D;
  private dragging = false;
  constructor(public canvas: HTMLCanvasElement, public rp: Replay | null) {
    this.ctx = canvas.getContext('2d')!;
    const scrub = (e: PointerEvent) => {
      if (!this.rp?.sim) return;
      const rp = this.rp;
      const r = canvas.getBoundingClientRect();
      rp.t = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * rp.duration;
      rp.apply();
    };
    canvas.addEventListener('pointerdown', (e) => { if (!this.rp) return; this.dragging = true; canvas.setPointerCapture(e.pointerId); this.rp.playing = false; scrub(e); });
    canvas.addEventListener('pointermove', (e) => { if (this.dragging) scrub(e); });
    canvas.addEventListener('pointerup', () => { this.dragging = false; });
  }

  draw() {
    const c = this.canvas, ctx = this.ctx, rp = this.rp;
    const dpr = Math.min(2, devicePixelRatio);
    const W = c.clientWidth, H = c.clientHeight;
    if (c.width !== Math.round(W * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    if (!rp?.sim) return;
    const s = rp.sim, n = s.time_s.length, T = rp.duration;
    const x = (t: number) => (t / T) * W;
    // lanes
    const l1 = H * 0.5, l2 = H * 0.86;
    ctx.strokeStyle = '#1f242b'; ctx.lineWidth = 1;
    for (let k = 0; k <= T; k += 5) { ctx.beginPath(); ctx.moveTo(x(k), 4); ctx.lineTo(x(k), H - 2); ctx.stroke(); }
    ctx.fillStyle = '#5C636D'; ctx.font = '10px JetBrains Mono Variable, monospace';
    for (let k = 0; k <= T; k += 10) ctx.fillText(`${k}s`, x(k) + 3, H - 4);
    let amax = 1e-6; for (let i = 0; i < n; i++) amax = Math.max(amax, Math.abs(s.ag_g[i]));
    ctx.strokeStyle = 'rgba(232,234,237,0.75)'; ctx.lineWidth = 1; ctx.beginPath();
    for (let i = 0; i < n; i += 1) { const px = x(s.time_s[i]), py = l1 - (s.ag_g[i] / amax) * H * 0.32; i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); }
    ctx.stroke();
    const wf = s.cases[rp.caseKey].worst_floor;
    let dmax = 1e-6; for (let i = 0; i < n; i++) dmax = Math.max(dmax, Math.abs(s.cases[rp.caseKey].drift[i][wf]));
    for (let i = 1; i < n; i++) {
      const d = s.cases[rp.caseKey].drift[i][wf];
      ctx.strokeStyle = driftColor(d);
      ctx.beginPath(); ctx.moveTo(x(s.time_s[i - 1]), l2); ctx.lineTo(x(s.time_s[i]), l2 - (Math.abs(d) / dmax) * H * 0.26); ctx.stroke();
    }
    ctx.fillStyle = '#8A9099';
    ctx.fillText(`ground accel. (peak ${s.record.pga_g.toFixed(2)} g)`, 6, 12);
    ctx.fillText(`${wf === 0 ? 'ground floor' : 'floor ' + (wf + 1)} drift`, 6, l2 - H * 0.26 - 2);
    // playhead
    const px = x(rp.t);
    ctx.fillStyle = 'rgba(255,77,79,0.12)'; ctx.fillRect(0, 0, px, H);
    ctx.strokeStyle = C.red; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, H); ctx.stroke();
  }
}
