import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

export const BLOOM_LAYER = 1;

/** Renderer, camera, fading grid, auto-orbit (6 deg/s when idle) and selective bloom (red elements only). */
export class Viewer {
  renderer: THREE.WebGLRenderer;
  scene = new THREE.Scene();
  camera: THREE.PerspectiveCamera;
  controls: OrbitControls;
  overlay: HTMLDivElement;
  grid: THREE.Mesh;
  private bloomComposer: EffectComposer;
  private finalComposer: EffectComposer;
  private lastInput = 0;
  private callbacks: ((dt: number, t: number) => void)[] = [];
  private tPrev = performance.now();
  private tSum = 0;
  autoOrbit = true;
  viewShift = 0; // shift the image horizontally (fraction of width), e.g. to leave room for text
  viewShiftY = 0; // shift the image up (fraction of height), e.g. above text on phones
  split: null | { left: () => void; right: () => void; frac: number } = null;
  shake = new THREE.Vector3();  // ground shake offset (scene units)
  root = new THREE.Group();     // everything that shakes with the ground

  constructor(public host: HTMLElement, opts: { bloom?: boolean; transparent?: boolean } = {}) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: !!opts.transparent, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(2, window.devicePixelRatio));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.NoToneMapping;
    host.appendChild(this.renderer.domElement);
    Object.assign(this.renderer.domElement.style, { position: 'absolute', inset: '0', width: '100%', height: '100%', display: 'block' });
    this.overlay = document.createElement('div');
    Object.assign(this.overlay.style, { position: 'absolute', inset: '0', pointerEvents: 'none', overflow: 'hidden' });
    host.appendChild(this.overlay);
    if (!opts.transparent) this.scene.background = new THREE.Color(0x0B0D10);
    this.scene.fog = new THREE.Fog(0x0B0D10, 6, 14);
    this.camera = new THREE.PerspectiveCamera(36, 1, 0.005, 200);
    this.camera.position.set(1.2, 0.7, 1.2);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.autoRotateSpeed = 1.0; // 2.0 = 30 s per orbit -> 1.0 = 6 deg/s
    this.controls.addEventListener('start', () => { this.lastInput = performance.now(); });
    this.controls.addEventListener('change', () => { if (!this.controls.autoRotate) this.lastInput = performance.now(); });
    this.scene.add(this.root);
    this.scene.add(new THREE.AmbientLight(0xffffff, 1));
    this.grid = makeGrid();
    this.root.add(this.grid);

    const rt = () => new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType });
    this.bloomComposer = new EffectComposer(this.renderer, rt());
    this.bloomComposer.renderToScreen = false;
    this.bloomComposer.addPass(new RenderPass(this.scene, this.camera));
    const bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.6, 0.22, 0.0);
    this.bloomComposer.addPass(bloom);
    this.finalComposer = new EffectComposer(this.renderer, rt());
    this.finalComposer.addPass(new RenderPass(this.scene, this.camera));
    const mix = new ShaderPass(new THREE.ShaderMaterial({
      uniforms: { baseTexture: { value: null }, bloomTexture: { value: this.bloomComposer.renderTarget2.texture }, uBloom: { value: opts.bloom === false ? 0 : 1 } },
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
      fragmentShader: `uniform sampler2D baseTexture; uniform sampler2D bloomTexture; uniform float uBloom; varying vec2 vUv;
        void main(){ vec4 b = texture2D(baseTexture, vUv); vec4 g = texture2D(bloomTexture, vUv); gl_FragColor = vec4(b.rgb + uBloom * g.rgb, max(b.a, g.a)); }`,
    }), 'baseTexture');
    this.finalComposer.addPass(mix);
    this.finalComposer.addPass(new OutputPass());

    new ResizeObserver(() => this.resize()).observe(host);
    this.resize();
    this.renderer.setAnimationLoop(() => this.frame());
  }

  onFrame(cb: (dt: number, t: number) => void) { this.callbacks.push(cb); return () => { this.callbacks = this.callbacks.filter((c) => c !== cb); }; }

  resize() {
    const w = this.host.clientWidth || 1, h = this.host.clientHeight || 1;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    if (this.viewShift || this.viewShiftY) this.camera.setViewOffset(w, h, -this.viewShift * w, this.viewShiftY * h, w, h); else this.camera.clearViewOffset();
    this.camera.updateProjectionMatrix();
    const pr = this.renderer.getPixelRatio();
    this.bloomComposer.setSize(w * pr, h * pr);
    this.finalComposer.setSize(w * pr, h * pr);
  }

  /** Frame the camera on a box (centre + size), from a direction. */
  frame3(center: THREE.Vector3, size: number, dir = new THREE.Vector3(1, 0.45, 1.1), dist = 2.6) {
    this.controls.target.copy(center);
    this.camera.position.copy(center).add(dir.normalize().multiplyScalar(size * dist));
    this.camera.near = size / 200; this.camera.far = size * 60; this.camera.updateProjectionMatrix();
    const fog = this.scene.fog as THREE.Fog;
    fog.near = size * 4; fog.far = size * 12;
    this.controls.update();
  }

  project(p: THREE.Vector3): { x: number; y: number; visible: boolean } {
    const v = p.clone().project(this.camera);
    const w = this.host.clientWidth, hh = this.host.clientHeight;
    return { x: (v.x * 0.5 + 0.5) * w, y: (-v.y * 0.5 + 0.5) * hh, visible: v.z < 1 && v.z > -1 };
  }

  private frame() {
    const now = performance.now();
    const dt = Math.min(0.05, (now - this.tPrev) / 1000);
    this.tPrev = now; this.tSum += dt;
    const t = this.tSum;
    this.controls.autoRotate = this.autoOrbit && performance.now() - this.lastInput > 2500;
    this.controls.update(dt);
    for (const cb of this.callbacks) cb(dt, t);
    this.root.position.copy(this.shake);
    const r = this.renderer;
    if (this.split) {
      const w = this.host.clientWidth, h = this.host.clientHeight;
      const xs = Math.round(w * this.split.frac);
      r.setScissorTest(true);
      const aspect = this.camera.aspect;
      for (const [x, ww, fn] of [[0, xs, this.split.left], [xs, w - xs, this.split.right]] as const) {
        fn();
        r.setViewport(x, 0, ww, h); r.setScissor(x, 0, ww, h);
        this.camera.aspect = ww / h; this.camera.updateProjectionMatrix();
        this.camera.layers.set(0);
        r.render(this.scene, this.camera);
      }
      this.camera.aspect = aspect; this.camera.updateProjectionMatrix();
      r.setScissorTest(false);
      r.setViewport(0, 0, w, h);
      return;
    }
    const bg = this.scene.background; const fog = this.scene.fog;
    this.scene.background = new THREE.Color(0x000000); this.scene.fog = null;
    this.camera.layers.set(BLOOM_LAYER);
    this.bloomComposer.render();
    this.scene.background = bg; this.scene.fog = fog;
    this.camera.layers.set(0);
    this.finalComposer.render();
  }
}

function makeGrid(): THREE.Mesh {
  const g = new THREE.PlaneGeometry(1, 1);
  g.rotateX(-Math.PI / 2);
  const m = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    uniforms: { uCell: { value: 0.05 }, uFade: { value: 1.2 }, uColor: { value: new THREE.Color(0x2a2f36) } },
    vertexShader: 'varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position,1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }',
    fragmentShader: `uniform float uCell; uniform float uFade; uniform vec3 uColor; varying vec3 vW;
      float line(float c){ vec2 g = abs(fract(vW.xz / c - 0.5) - 0.5) / fwidth(vW.xz / c); return 1.0 - min(min(g.x, g.y), 1.0); }
      void main(){ float d = length(vW.xz); float f = 1.0 - smoothstep(uFade * 0.25, uFade, d);
        float a = max(line(uCell) * 0.55, line(uCell * 5.0) * 0.9) * f;
        if (a < 0.01) discard; gl_FragColor = vec4(uColor * 1.35, a); }`,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.renderOrder = -1;
  return mesh;
}

export function setGrid(grid: THREE.Mesh, size: number) {
  grid.scale.set(size * 12, 1, size * 12);
  const m = grid.material as THREE.ShaderMaterial;
  m.uniforms.uCell.value = niceCell(size / 8);
  m.uniforms.uFade.value = size * 4;
}
function niceCell(x: number) {
  const p = Math.pow(10, Math.floor(Math.log10(x)));
  const m = x / p;
  return (m < 2 ? 1 : m < 5 ? 2 : 5) * p;
}
