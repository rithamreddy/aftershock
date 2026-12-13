import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { BLOOM_LAYER } from '../viewer/viewer';

const INK = new THREE.Color(0xe8e2d4);
const SOFT = new THREE.Color(0xff4d4f);
const BG = 0x0b0d10;
const SLAB = 0x161a20; // floor plates read as planes, walls stay paper-dark
const THIN = 0.5;      // walls and window frames: secondary line weight

export interface Opts { W: number; D: number; heights: number[] }
type Kind = 'base' | 'slab' | 'col' | 'softcol' | 'wall' | 'glass' | 'roof' | 'brace';

/** Engineer's line drawing of a soft-story building: visible edges over an occluding fill, faint hidden lines,
 *  per-story shear deformation, explode, bottom-up reveal and per-story drift tint. Units are metres. */
export class LineBuilding {
  group = new THREE.Group();
  braces: THREE.LineSegments;
  private glow: THREE.LineSegments | null = null;
  levels: number[];
  N: number; H: number; W: number; D: number; story: number;
  center: THREE.Vector3; size: number;
  corners: THREE.Vector3[];
  private items: { g: THREE.BufferGeometry; base: Float32Array; k: Int8Array; col?: Float32Array; w?: Float32Array }[] = [];
  private mats: { m: THREE.Material & { opacity: number }; op: number }[] = [];
  private u: number[];
  private ex = 0;
  private tint: (string | null)[] | null = null;
  private clip = new THREE.Plane(new THREE.Vector3(0, -1, 0), 1e4);

  constructor(o: Opts, ghost = false) {
    this.W = o.W; this.D = o.D; this.N = o.heights.length;
    this.levels = o.heights.reduce((a, h) => [...a, a[a.length - 1] + h], [0]);
    this.H = this.levels[this.N]; this.story = this.H / this.N;
    this.center = new THREE.Vector3(0, this.H / 2, 0);
    this.size = Math.hypot(this.H, o.W, o.D) * 0.8; // framing size: diagonal, so a long low building still fills the view
    this.corners = [[1, 1], [1, -1], [-1, 1], [-1, -1]].map(([a, b]) => new THREE.Vector3((a * o.W) / 2, 0, (b * o.D) / 2));
    this.u = new Array(this.N + 1).fill(0);
    const parts = this.parts();
    const merged = (ks: Kind[]) => mergeGeometries(parts.filter((p) => ks.includes(p.k)).map((p) => p.g.toNonIndexed()));
    const edges = (g: THREE.BufferGeometry, c: THREE.Color) => {
      const e = new THREE.EdgesGeometry(g, 20);
      const n = e.attributes.position.count, col = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) c.toArray(col, i * 3);
      e.setAttribute('color', new THREE.BufferAttribute(col, 3));
      return e;
    };
    const mat = <M extends THREE.Material & { opacity: number }>(m: M, op: number) => {
      m.transparent = true; m.opacity = op; m.clippingPlanes = [this.clip]; this.mats.push({ m, op }); return m;
    };
    const softEdges = edges(merged(['softcol']), SOFT);
    const lines = mergeGeometries([edges(merged(['base', 'slab', 'col', 'roof']), INK), edges(merged(['wall']), INK.clone().multiplyScalar(THIN)), softEdges.clone()]);
    this.track(lines, true);
    if (ghost) {
      this.group.add(new THREE.LineSegments(lines, mat(new THREE.LineBasicMaterial({ color: INK }), 0.16)));
    } else {
      const po = { polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 };
      this.group.add(new THREE.Mesh(this.track(merged(['col', 'softcol', 'wall', 'glass'])), mat(new THREE.MeshBasicMaterial({ color: BG, ...po }), 1)));
      this.group.add(new THREE.Mesh(this.track(merged(['base', 'slab', 'roof'])), mat(new THREE.MeshBasicMaterial({ color: SLAB, ...po }), 1)));
      // drafting hatch under the footprint, and a soft red glow on the soft story
      this.group.add(new THREE.LineSegments(this.hatch(), mat(new THREE.LineBasicMaterial({ color: INK }), 0.09)));
      this.glow = new THREE.LineSegments(this.track(softEdges), mat(new THREE.LineBasicMaterial({ color: SOFT.clone().multiplyScalar(0.35) }), 1));
      this.glow.layers.enable(BLOOM_LAYER);
      this.group.add(this.glow);
      this.group.add(new THREE.LineSegments(lines, mat(new THREE.LineBasicMaterial({ vertexColors: true }), 1)));
      this.group.add(new THREE.LineSegments(lines, mat(new THREE.LineBasicMaterial({ color: INK, depthTest: false }), 0.07)));
    }
    // retrofit: steel X-braces in the open garage bays (hidden unless shown)
    this.braces = new THREE.LineSegments(this.track(this.braceGeo()), mat(new THREE.LineBasicMaterial({ color: INK }), 1));
    this.braces.visible = false;
    this.group.add(this.braces);
    this.update();
  }

  /** Floor displacements (m), index 0 = ground. Missing entries are 0. */
  setDisp(u: number[]) { for (let k = 0; k <= this.N; k++) this.u[k] = u[k] ?? 0; this.update(); }
  /** 0 = assembled, 1 = stories pulled apart. */
  setExplode(k: number) { this.ex = k; this.update(); }
  /** Per-story line colour (null = drawing ink). Pass null to clear. */
  setTint(c: (string | null)[] | null) { this.tint = c; if (this.glow) this.glow.visible = !c; this.update(true); }
  setOpacity(a: number) { for (const { m, op } of this.mats) m.opacity = op * a; this.group.visible = a > 0.01; }
  /** Draw only below height y (m); Infinity shows everything. */
  reveal(y: number) { this.clip.constant = Number.isFinite(y) ? y : 1e4; }

  uAt(y: number) {
    const L = this.levels, u = this.u;
    if (y <= 0) return 0;
    if (y >= this.H) return u[this.N];
    let k = 0; while (y > L[k + 1]) k++;
    return u[k] + ((u[k + 1] - u[k]) * (y - L[k])) / (L[k + 1] - L[k]);
  }
  /** Vertical offset of story k when exploded. */
  lift(k: number) { return k < 0 ? 0 : this.ex * k * this.story * 0.45; }
  /** A point on the drawing (follows sway and explode); y in undeformed metres, k = story it belongs to. */
  at(c: THREE.Vector3, y: number, k: number) { return new THREE.Vector3(c.x + this.uAt(y), y + this.lift(k), c.z); }

  private storyOf(y: number) {
    if (y < 0) return -1;
    for (let k = 0; k < this.N - 1; k++) if (y <= this.levels[k + 1] + 1e-3) return k;
    return this.N - 1;
  }

  private track(g: THREE.BufferGeometry, colored = false) {
    const p = g.attributes.position.array as Float32Array, base = p.slice(), k = new Int8Array(p.length / 3);
    for (let i = 0; i < k.length; i++) k[i] = this.storyOf(base[i * 3 + 1]);
    const col = colored ? (g.attributes.color.array as Float32Array).slice() : undefined;
    const w = col ? Float32Array.from({ length: k.length }, (_, j) => (col[j * 3 + 1] < 0.6 && col[j * 3] < 0.6 ? THIN : 1)) : undefined;
    this.items.push({ g, base, k, col, w });
    return g;
  }

  private update(colors = false) {
    const tint = this.tint?.map((c) => (c ? new THREE.Color(c) : null));
    for (const it of this.items) {
      const p = it.g.attributes.position.array as Float32Array;
      for (let i = 0, j = 0; i < p.length; i += 3, j++) {
        p[i] = it.base[i] + this.uAt(it.base[i + 1]);
        p[i + 1] = it.base[i + 1] + this.lift(it.k[j]);
      }
      it.g.attributes.position.needsUpdate = true;
      if (colors && it.col) {
        const c = it.g.attributes.color.array as Float32Array;
        for (let j = 0; j < it.k.length; j++) {
          const t = tint?.[it.k[j]];
          if (t) { const w = it.w![j]; c[j * 3] = t.r * w; c[j * 3 + 1] = t.g * w; c[j * 3 + 2] = t.b * w; } else { c[j * 3] = it.col[j * 3]; c[j * 3 + 1] = it.col[j * 3 + 1]; c[j * 3 + 2] = it.col[j * 3 + 2]; }
        }
        it.g.attributes.color.needsUpdate = true;
      }
    }
  }

  // ---- geometry: a typical SF soft-story row building, open garage at grade --------------------------------
  private parts() {
    const { W, D, N, levels } = this;
    const out: { g: THREE.BufferGeometry; k: Kind }[] = [];
    const box = (w: number, h: number, d: number, x: number, y: number, z: number, k: Kind) => {
      const g = new THREE.BoxGeometry(w, h, d); g.translate(x, y, z); out.push({ g, k });
    };
    const t = 0.16, slabT = 0.26;
    const xs = [-W / 2 + 0.15, W / 2 - 0.15];
    const zs = Array.from({ length: 6 }, (_, i) => -D / 2 + 0.15 + (i * (D - 0.3)) / 5);
    const panel = (axis: 'x' | 'z', fixed: number, a: number, b: number, y0: number, wh: number, win: boolean) => {
      const L = b - a, c = (a + b) / 2;
      const put = (len: number, hh: number, cc: number, yc: number, k: Kind = 'wall', th = t) =>
        axis === 'x' ? box(len, hh, th, cc, yc, fixed, k) : box(th, hh, len, fixed, yc, cc, k);
      if (!win) { put(L, wh, c, y0 + wh / 2); return; }
      const sill = 0.9, head = 0.5, pier = L * 0.2, oh = wh - sill - head;
      put(L, sill, c, y0 + sill / 2); put(L, head, c, y0 + wh - head / 2);
      put(pier, oh, a + pier / 2, y0 + sill + oh / 2); put(pier, oh, b - pier / 2, y0 + sill + oh / 2);
      put(L - 2 * pier, oh, c, y0 + sill + oh / 2, 'glass', 0.04);
    };
    box(W + 1.2, 0.3, D + 1.2, 0, -0.15, 0, 'base');
    for (let i = 0; i < N; i++) {
      const y0 = levels[i] + (i ? 0.002 : 0), wh = levels[i + 1] - y0 - slabT; // 2 mm gap: a wall's foot belongs to its own story
      box(W + 0.3, slabT, D + 0.3, 0, levels[i + 1] - slabT / 2, 0, i === N - 1 ? 'roof' : 'slab');
      const cw = i === 0 ? 0.2 : 0.3, kind: Kind = i === 0 ? 'softcol' : 'col';
      for (const x of xs) for (const z of zs) box(cw, wh, cw, x, y0 + wh / 2, z, kind);
      for (const z of [zs[0], zs[5]]) box(cw, wh, cw, 0, y0 + wh / 2, z, kind);
      if (i === 0) {
        // the soft story: open garage front, one short wall bay per side at the back, solid back wall
        for (const x of xs) panel('z', x, zs[0] + 0.15, zs[1] - 0.15, y0, wh, false);
        panel('x', zs[0], -W / 2 + 0.3, -0.15, y0, wh, false); panel('x', zs[0], 0.15, W / 2 - 0.3, y0, wh, false);
        continue;
      }
      for (const zf of [zs[0], zs[5]]) { panel('x', zf, -W / 2 + 0.3, -0.15, y0, wh, true); panel('x', zf, 0.15, W / 2 - 0.3, y0, wh, true); }
      for (const xf of xs) for (let j = 0; j < 5; j++) panel('z', xf, zs[j] + 0.15, zs[j + 1] - 0.15, y0, wh, true);
    }
    const top = levels[N];
    box(W + 0.3, 0.8, 0.15, 0, top + 0.4, D / 2 + 0.08, 'roof'); box(W + 0.3, 0.8, 0.15, 0, top + 0.4, -D / 2 - 0.08, 'roof');
    box(0.15, 0.8, D + 0.3, W / 2 + 0.08, top + 0.4, 0, 'roof'); box(0.15, 0.8, D + 0.3, -W / 2 - 0.08, top + 0.4, 0, 'roof');
    box(2.6, 2.3, 3.2, -1.2, top + 1.15, -D / 4, 'roof');
    return out;
  }

  private hatch() {
    const { W, D } = this, hw = W / 2 + 1.6, hd = D / 2 + 1.6, y = -0.29, pts: number[] = [];
    for (let s = -hw - hd; s < hw + hd; s += 1.1) { // 45° lines clipped to the rectangle
      const z0 = Math.max(-hd, s - hw), z1 = Math.min(hd, s + hw);
      if (z1 > z0) pts.push(s - z0, y, z0, s - z1, y, z1);
    }
    return new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
  }

  private braceGeo() {
    const { W, D } = this, y1 = this.levels[1] - 0.3, pts: number[] = [];
    const zs = Array.from({ length: 6 }, (_, i) => -D / 2 + 0.15 + (i * (D - 0.3)) / 5);
    for (const x of [-W / 2 + 0.15, W / 2 - 0.15]) for (let j = 1; j < 5; j++) {
      const a = zs[j] + 0.2, b = zs[j + 1] - 0.2;
      pts.push(x, 0.05, a, x, y1, b, x, 0.05, b, x, y1, a);
    }
    return new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
  }
}
