import * as THREE from 'three';
import { Viewer, BLOOM_LAYER, setGrid } from './viewer';
import type { PointData } from '../lib/data';
import { LABEL_COLORS, col3 } from '../lib/ui';

const MAXF = 12;

const VERT = /* glsl */`
attribute vec3 color; attribute float aLabel; attribute float aFloor; attribute float aSeg; attribute float aRand; attribute vec3 aStart;
uniform float uSize, uScale, uSemantic, uSweep, uSweepBand, uExplode, uStory, uDriftMix, uPulse, uPulseFloor, uAssemble,
  uGroundDim, uNF, uFocus, uTime;
uniform vec3 uSem[11]; uniform float uBounds[${MAXF + 1}]; uniform float uDisp[${MAXF + 1}]; uniform vec3 uDriftCol[${MAXF}];
uniform vec3 uDir; uniform vec3 uUnl;
varying vec3 vCol; varying float vA; varying float vGlow;
float dispAt(float y){
  float d = 0.0;
  int nf = int(uNF);
  if (y <= uBounds[0]) return 0.0;
  for (int i = 0; i < ${MAXF}; i++) { if (i >= nf) break;
    float y0 = uBounds[i]; float y1 = uBounds[i+1];
    if (y >= y0 && y < y1) d = mix(uDisp[i], uDisp[i+1], (y - y0) / max(1e-6, y1 - y0)); }
  if (y >= uBounds[nf]) d = uDisp[nf];
  return d;
}
void main(){
  vec3 p = position;
  bool bld = aSeg > 0.5 && aSeg < 1.5;
  int f = int(aFloor + 0.5);
  if (bld && f < 255) {
    p.y += float(f) * uExplode * uStory * 0.3;
    p += uDir * dispAt(position.y);
  }
  // semantic colour behind the sweep plane
  vec3 sem = aLabel > 254.5 ? (bld ? uUnl : vec3(0.18,0.20,0.23)) : uSem[int(aLabel + 0.5)];
  if (!bld && aLabel > 254.5) sem = vec3(0.16, 0.18, 0.21);
  float s = uSemantic * (1.0 - smoothstep(uSweep - uSweepBand * 0.2, uSweep + uSweepBand * 0.2, position.y));
  vec3 c = mix(color, sem, s);
  float band = 1.0 - smoothstep(0.0, uSweepBand, abs(position.y - uSweep));
  vGlow = band * step(0.001, uSemantic) * step(position.y, uSweep + uSweepBand);
  c = mix(c, vec3(1.0, 0.36, 0.37), vGlow * 0.8);
  if (bld && f < ${MAXF}) c = mix(c, uDriftCol[f], uDriftMix);
  if (bld && float(f) == uPulseFloor) c = mix(c, vec3(1.0, 0.30, 0.31), uPulse);
  if (!bld) c *= uGroundDim;
  // assembly: points fly in from the camera that saw them
  float k = clamp((uAssemble - aRand * 0.55) / 0.45, 0.0, 1.0);
  k = k * k * (3.0 - 2.0 * k);
  p = mix(aStart, p, k);
  vA = k * (bld ? 1.0 : uFocus);
  vCol = c;
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_PointSize = uSize * uScale / -mv.z * (1.0 + 1.5 * (1.0 - k));
  gl_Position = projectionMatrix * mv;
}`;

const FRAG = /* glsl */`
uniform float uAlpha; uniform float uBloomOnly;
varying vec3 vCol; varying float vA; varying float vGlow;
void main(){
  vec2 q = gl_PointCoord * 2.0 - 1.0; float r = dot(q, q);
  if (r > 1.0 || vA < 0.01) discard;
  vec3 c = vCol;
  if (uBloomOnly > 0.5) {
    bool red = c.r > 0.75 && c.g < 0.5 && c.b < 0.5;
    if (!red) discard;
    c *= 0.42;
  }
  gl_FragColor = vec4(c, uAlpha * vA * (1.0 - smoothstep(0.6, 1.0, r) * 0.6));
}`;

export interface Floors { boundaries: number[]; n_floors: number; total_height_m: number; building_rect: any; floors: any[] }

/** The scanned building: points (+ opening membranes), camera frustums, opening outlines, overlays. */
export class Twin {
  group = new THREE.Group();
  points: THREE.Points;
  bloomPts: THREE.Points;
  ghost: THREE.Points;
  u: Record<string, THREE.IUniform>;
  gu: Record<string, THREE.IUniform>;
  bounds: number[];
  nF: number;
  H: number;
  center = new THREE.Vector3();
  size = 1;
  dir = new THREE.Vector3(1, 0, 0);
  story: number;
  frustums?: THREE.LineSegments;
  outlines?: THREE.LineSegments;
  photos: THREE.Mesh[] = [];
  geo: THREE.BufferGeometry;

  constructor(public v: Viewer, pts: PointData, open: PointData | null, public bundle: any) {
    const fl: Floors = bundle.floors;
    this.bounds = fl?.boundaries ?? [0, bundle.scale?.building_height_m ?? 1];
    this.nF = this.bounds.length - 1;
    this.H = fl?.total_height_m ?? this.bounds[this.nF];
    this.story = this.H / Math.max(1, this.nF);
    const rect = fl?.building_rect ?? bundle.instances?.building_rect;
    if (rect) {
      this.center.set(rect.center[0], this.H / 2, rect.center[1]);
      const a = rect.sides[0].a, b = rect.sides[0].b;
      this.dir.set(b[0] - a[0], 0, b[1] - a[1]).normalize();
    } else this.center.set(0, this.H / 2, 0);
    this.size = Math.max(this.H, ...(rect?.size ?? [this.H]));

    // merge scene points + opening membranes into one geometry
    const no = open?.n ?? 0, n = pts.n + no;
    const P = new Float32Array(n * 3), Cc = new Float32Array(n * 3), L = new Float32Array(n), F = new Float32Array(n),
      S = new Float32Array(n), R = new Float32Array(n), St = new Float32Array(n * 3);
    P.set(pts.xyz);
    for (let i = 0; i < pts.n; i++) {
      Cc[3 * i] = pts.rgb[3 * i] / 255; Cc[3 * i + 1] = pts.rgb[3 * i + 1] / 255; Cc[3 * i + 2] = pts.rgb[3 * i + 2] / 255;
      L[i] = pts.label[i]; F[i] = pts.floor[i]; S[i] = pts.seg[i];
    }
    if (open && no) {
      P.set(open.xyz, pts.n * 3);
      for (let j = 0; j < no; j++) {
        const i = pts.n + j;
        Cc[3 * i] = open.rgb[3 * j] / 255; Cc[3 * i + 1] = open.rgb[3 * j + 1] / 255; Cc[3 * i + 2] = open.rgb[3 * j + 2] / 255;
        L[i] = open.label[j]; S[i] = 1;
        const y = open.xyz[3 * j + 1];
        let f = 0; while (f < this.nF - 1 && y >= this.bounds[f + 1]) f++;
        F[i] = f;
      }
    }
    // assembly start positions: the camera centre of a random frame, jittered
    const cams: any[] = bundle.cameras ?? [];
    for (let i = 0; i < n; i++) {
      R[i] = Math.random();
      if (cams.length) {
        const c = cams[(Math.random() * cams.length) | 0].C;
        const j = this.size * 0.05;
        St[3 * i] = c[0] + (Math.random() - 0.5) * j; St[3 * i + 1] = c[1] + (Math.random() - 0.5) * j; St[3 * i + 2] = c[2] + (Math.random() - 0.5) * j;
      } else { St[3 * i] = P[3 * i] * 3; St[3 * i + 1] = P[3 * i + 1] + this.H; St[3 * i + 2] = P[3 * i + 2] * 3; }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(P, 3));
    g.setAttribute('color', new THREE.BufferAttribute(Cc, 3));
    g.setAttribute('aLabel', new THREE.BufferAttribute(L, 1));
    g.setAttribute('aFloor', new THREE.BufferAttribute(F, 1));
    g.setAttribute('aSeg', new THREE.BufferAttribute(S, 1));
    g.setAttribute('aRand', new THREE.BufferAttribute(R, 1));
    g.setAttribute('aStart', new THREE.BufferAttribute(St, 3));
    this.geo = g;

    const vox = bundle.scale?.voxel_m ?? this.size / 150;
    const sem = Array.from({ length: 11 }, (_, k) => col3(LABEL_COLORS[k] ?? '#888'));
    const bArr = new Array(MAXF + 1).fill(this.H * 10); this.bounds.forEach((b, i) => (bArr[i] = b));
    const mk = () => ({
      uSize: { value: vox * 1.7 }, uScale: { value: 400 }, uSemantic: { value: 0 }, uSweep: { value: -1 }, uSweepBand: { value: this.H * 0.06 },
      uExplode: { value: 0 }, uStory: { value: this.story }, uDriftMix: { value: 0 }, uPulse: { value: 0 }, uPulseFloor: { value: -1 },
      uAssemble: { value: 1 }, uGroundDim: { value: 0.55 }, uNF: { value: this.nF }, uFocus: { value: 1 }, uTime: { value: 0 },
      uSem: { value: sem }, uBounds: { value: bArr }, uDisp: { value: new Array(MAXF + 1).fill(0) },
      uDriftCol: { value: Array.from({ length: MAXF }, () => new THREE.Color(0x52c41a)) }, uDir: { value: this.dir },
      uUnl: { value: new THREE.Color(0x6b7280) }, uAlpha: { value: 1 }, uBloomOnly: { value: 0 },
    });
    this.u = mk();
    const mat = new THREE.ShaderMaterial({ uniforms: this.u, vertexShader: VERT, fragmentShader: FRAG, transparent: true, depthWrite: true });
    this.points = new THREE.Points(g, mat);
    this.points.frustumCulled = false;
    // bloom copy: shares uniforms but only red survives; lives on the bloom layer only
    const bu = { ...this.u, uBloomOnly: { value: 1 }, uAlpha: { value: 1 } };
    this.bloomPts = new THREE.Points(g, new THREE.ShaderMaterial({ uniforms: bu, vertexShader: VERT, fragmentShader: FRAG, transparent: true }));
    this.bloomPts.layers.set(BLOOM_LAYER);
    this.bloomPts.frustumCulled = false;
    // ghost: faint copy (at rest, or the other material case)
    this.gu = { ...this.u, uDisp: { value: new Array(MAXF + 1).fill(0) }, uAlpha: { value: 0 }, uDriftMix: { value: 0 },
      uPulse: { value: 0 }, uSemantic: { value: 0 }, uFocus: { value: 0 } };
    this.ghost = new THREE.Points(g, new THREE.ShaderMaterial({ uniforms: this.gu, vertexShader: VERT, fragmentShader: FRAG, transparent: true, depthWrite: false }));
    this.ghost.frustumCulled = false;
    this.group.add(this.points, this.bloomPts, this.ghost);
    v.root.add(this.group);
    setGrid(v.grid, this.size);
    v.onFrame((_, t) => {
      const h = v.renderer.domElement.height;
      this.u.uScale.value = h / (2 * Math.tan(THREE.MathUtils.degToRad(v.camera.fov) / 2));
      this.u.uTime.value = t;
    });
    this.buildFrustums(cams);
    this.buildOutlines();
  }

  buildFrustums(cams: any[]) {
    if (!cams.length) return;
    const pos: number[] = [];
    const d = this.size * 0.12;
    for (const c of cams) {
      const R = c.R as number[][]; const C = c.C as number[];
      const [w, hgt] = c.image_wh; const K = c.K as number[][];
      const corners = [[0, 0], [w, 0], [w, hgt], [0, hgt]].map(([u, vv]) => {
        const x = (u - K[0][2]) / K[0][0] * d, y = (vv - K[1][2]) / K[1][1] * d, z = d;
        // world = R^T * cam + C
        return [R[0][0] * x + R[1][0] * y + R[2][0] * z + C[0], R[0][1] * x + R[1][1] * y + R[2][1] * z + C[1], R[0][2] * x + R[1][2] * y + R[2][2] * z + C[2]];
      });
      for (let k = 0; k < 4; k++) { pos.push(...C, ...corners[k]); pos.push(...corners[k], ...corners[(k + 1) % 4]); }
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    this.frustums = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: 0xaab4c3, transparent: true, opacity: 0.18 }));
    this.group.add(this.frustums);
  }

  buildOutlines() {
    const inst = (this.bundle.instances?.instances ?? []).filter((i: any) => ['window', 'door', 'garage_or_shopfront'].includes(i.cls));
    if (!inst.length) return;
    const pos: number[] = [];
    for (const i of inst) for (let k = 0; k < 4; k++) pos.push(...i.outline[k], ...i.outline[(k + 1) % 4]);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    const m = new THREE.LineBasicMaterial({ color: 0xff4d4f, transparent: true, opacity: 0 });
    this.outlines = new THREE.LineSegments(g, m);
    const bl = new THREE.LineSegments(g, m); bl.layers.set(BLOOM_LAYER);
    this.outlines.add(bl);
    this.group.add(this.outlines);
  }

  /** Photo frames for the Assembly: textured planes at the solved camera poses. */
  makePhotos(url: (rel: string) => string, max = 14): THREE.Mesh[] {
    const cams: any[] = this.bundle.cameras ?? [];
    if (!cams.length) return [];
    const step = Math.max(1, Math.floor(cams.length / max));
    const loader = new THREE.TextureLoader();
    const d = this.size * 0.12;
    for (let k = 0; k < cams.length; k += step) {
      const c = cams[k];
      const [w, hgt] = c.image_wh; const K = c.K;
      const pw = (w / K[0][0]) * d, ph = (hgt / K[1][1]) * d;
      const tex = loader.load(url(c.file)); tex.colorSpace = THREE.SRGBColorSpace;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(pw, ph), new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false }));
      const R = c.R as number[][];
      // OpenCV camera axes in world: columns of R^T; three's camera looks along -z with +y up
      const xw = new THREE.Vector3(R[0][0], R[0][1], R[0][2]);
      const yw = new THREE.Vector3(-R[1][0], -R[1][1], -R[1][2]);
      const zw = new THREE.Vector3(-R[2][0], -R[2][1], -R[2][2]);
      const basis = new THREE.Matrix4().makeBasis(xw, yw, zw);
      m.quaternion.setFromRotationMatrix(basis);
      const C = new THREE.Vector3(...(c.C as [number, number, number]));
      m.position.copy(C).addScaledVector(zw, -d);
      m.userData.C = C.clone();
      m.userData.target = m.position.clone();
      this.group.add(m);
      this.photos.push(m);
    }
    return this.photos;
  }

  levelOf(f: number) { return this.bounds[Math.min(f, this.nF)]; }
  floorCenter(f: number): THREE.Vector3 { return new THREE.Vector3(this.center.x, (this.bounds[f] + this.bounds[f + 1]) / 2, this.center.z); }

  setDisp(levels: number[], target = this.u) {
    const a = target.uDisp.value as number[];
    for (let i = 0; i <= MAXF; i++) a[i] = levels[i] ?? levels[levels.length - 1] ?? 0;
  }
  setDriftColors(cols: string[]) {
    const a = this.u.uDriftCol.value as THREE.Color[];
    cols.forEach((c, i) => a[i]?.set(c));
  }

  dispose() {
    this.v.root.remove(this.group);
    this.geo.dispose();
    for (const p of this.photos) { ((p.material as THREE.MeshBasicMaterial).map)?.dispose(); }
  }
}
