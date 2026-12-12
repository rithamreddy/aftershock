import * as THREE from 'three';
import gsap from 'gsap';
import type { Twin } from '../viewer/twin';
import { chime, h, len, pct } from '../lib/ui';

/** The Assembly (4 s): frames fly to their camera poses, dissolve into points; frustums stay as wireframes. */
export function assembly(tw: Twin, url?: (rel: string) => string): gsap.core.Timeline {
  const tl = gsap.timeline();
  const photos = tw.photos.length || !url ? tw.photos : tw.makePhotos(url);
  tw.u.uAssemble.value = 0;
  if (tw.frustums) (tw.frustums.material as THREE.LineBasicMaterial).opacity = 0;
  photos.forEach((p, i) => {
    const m = p.material as THREE.MeshBasicMaterial;
    const from = (p.userData.C as THREE.Vector3).clone().lerp(tw.center, -0.6);
    p.position.copy(from); m.opacity = 0;
    const at = 0.12 * i * (12 / Math.max(12, photos.length));
    tl.to(m, { opacity: 0.85, duration: 0.35, ease: 'power2.out' }, at)
      .to(p.position, { x: p.userData.target.x, y: p.userData.target.y, z: p.userData.target.z, duration: 0.9, ease: 'power3.out' }, at)
      .to(m, { opacity: 0, duration: 0.7, ease: 'power2.in' }, at + 1.1);
  });
  tl.to(tw.u.uAssemble, { value: 1, duration: 3.0, ease: 'power2.inOut' }, 0.6);
  if (tw.frustums) tl.to(tw.frustums.material, { opacity: 0.18, duration: 1.2 }, 1.2);
  return tl;
}

/** The Scan Sweep (3 s): a laser plane paints semantic colours upward; openings pop outlines with sizes. */
export function sweep(tw: Twin, tags?: HTMLElement[]): gsap.core.Timeline {
  const tl = gsap.timeline();
  tw.u.uSemantic.value = 1;
  tw.u.uSweep.value = -0.05 * tw.H;
  tl.to(tw.u.uSweep, { value: tw.H * 1.25, duration: 2.6, ease: 'none' });
  if (tw.outlines) tl.to(tw.outlines.material, { opacity: 0.95, duration: 0.4 }, 2.1);
  tags?.forEach((t, i) => tl.call(() => t.classList.add('show'), [], 2.2 + 0.03 * i));
  return tl;
}

export function unsweep(tw: Twin) {
  tw.u.uSemantic.value = 0; tw.u.uSweep.value = -1;
  if (tw.outlines) (tw.outlines.material as THREE.LineBasicMaterial).opacity = 0;
}

/** The Exploded View (3 s): floors separate by 30% of their height, hover 1.5 s, settle. */
export function exploded(tw: Twin): gsap.core.Timeline {
  return gsap.timeline()
    .to(tw.u.uExplode, { value: 1, duration: 0.8, ease: 'power3.out' })
    .to(tw.u.uExplode, { value: 1, duration: 1.5 })
    .to(tw.u.uExplode, { value: 0, duration: 0.7, ease: 'power3.inOut' });
}

/** Opening size tags ("3.0 cm x 4.2 cm") anchored to each detected opening. */
export function sizeTags(tw: Twin, overlay: HTMLElement, onClick: (inst: any) => void, toProto = 1): { els: HTMLElement[]; update: () => void } {
  const inst = (tw.bundle.instances?.instances ?? []).filter((i: any) => ['window', 'door', 'garage_or_shopfront'].includes(i.cls));
  const els = inst.map((i: any) => {
    const el = h('div', { class: 'size-tag', title: `${i.cls} #${i.id}: click for the source frame` },
      `${len(i.width_m * toProto)} × ${len(i.height_m * toProto)}`);
    el.addEventListener('click', () => onClick(i));
    overlay.appendChild(el);
    return el;
  });
  const P = inst.map((i: any) => new THREE.Vector3(i.center[0], i.y_max, i.center[2]));
  const update = () => {
    const cam = tw.v.camera.position;
    P.forEach((p: THREE.Vector3, k: number) => {
      const s = tw.v.project(p.clone().add(tw.v.root.position));
      const facing = new THREE.Vector3().subVectors(cam, p).dot(new THREE.Vector3(inst[k].center[0] - tw.center.x, 0, inst[k].center[2] - tw.center.z)) > 0;
      els[k].style.left = `${s.x}px`; els[k].style.top = `${s.y - 3}px`;
      els[k].style.visibility = s.visible && facing ? 'visible' : 'hidden';
      (els[k] as any)._s = s;
    });
    // greedy de-overlap: keep the tag of the best-supported opening when two collide on screen
    const shown: { x: number; y: number }[] = [];
    const order = inst.map((_: any, k: number) => k).sort((a: number, b: number) => inst[b].n_frames - inst[a].n_frames);
    for (const k of order) {
      const el = els[k]; const s = (el as any)._s;
      if (el.style.visibility === 'hidden') continue;
      if (shown.some((q) => Math.abs(q.x - s.x) < 74 && Math.abs(q.y - s.y) < 18)) { el.style.visibility = 'hidden'; continue; }
      shown.push(s);
    }
  };
  return { els, update };
}

/** The Diagnosis (5 s): flags appear one by one with a soft chime; leader lines from the 3D anchor to a card. */
export function diagnosis(tw: Twin, overlay: HTMLElement, flags: any, floors: any, fileUrl: (rel: string) => string): { tl: gsap.core.Timeline; update: () => void; clear: () => void } {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'leaders');
  overlay.appendChild(svg);
  const order: string[] = flags.order ?? Object.keys(flags.flags);
  const items = order.map((k) => flags.flags[k]).filter((f: any) => f && f.status === 'flagged');
  const cards: { el: HTMLElement; anchor: THREE.Vector3; line: SVGPathElement; side: number }[] = [];
  const tl = gsap.timeline();
  const W = () => overlay.clientWidth;
  items.forEach((f: any, i: number) => {
    const side = i % 2 === 0 ? 1 : -1;
    const el = h('div', { class: 'callout flag' },
      h('h4', {}, f.name, h('span', { class: 'mono red' }, `−${f.penalty}`)),
      h('div', { class: 'meas' }, f.detail ?? ''),
      f.key === 'soft_story' ? softBars(floors) : null,
      h('div', { class: 'rule' }, `Rule: ${f.rule ?? ''}`),
      f.evidence?.[0]?.overlay ? h('img', { src: fileUrl(f.evidence[0].overlay), alt: 'source frame' }) : null);
    overlay.appendChild(el);
    const line = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    line.setAttribute('stroke', '#FF4D4F'); line.setAttribute('stroke-width', '1.2'); line.setAttribute('fill', 'none');
    line.setAttribute('stroke-dasharray', '600'); line.setAttribute('stroke-dashoffset', '600');
    svg.appendChild(line);
    const a = f.anchor ?? [tw.center.x, tw.H / 2, tw.center.z];
    cards.push({ el, anchor: new THREE.Vector3(a[0], a[1], a[2]), line, side });
    tl.call(() => { el.classList.add('show'); chime(i); }, [], 0.2 + i * 0.9)
      .to(line, { attr: { 'stroke-dashoffset': 0 }, duration: 0.7, ease: 'power2.out' }, 0.2 + i * 0.9);
  });
  const update = () => {
    let yl = 70, yr = 70;
    for (const c of cards) {
      const s = tw.v.project(c.anchor.clone().add(tw.v.root.position));
      const x = c.side > 0 ? W() - 270 : 20;
      const y = c.side > 0 ? yr : yl;
      c.el.style.left = `${x}px`; c.el.style.top = `${y}px`;
      const hgt = c.el.offsetHeight + 14;
      if (c.side > 0) yr += hgt; else yl += hgt;
      const cx = c.side > 0 ? x : x + 250, cy = y + 18;
      const mx = (s.x + cx) / 2;
      c.line.setAttribute('d', `M${s.x},${s.y} C${mx},${s.y} ${mx},${cy} ${cx},${cy}`);
    }
  };
  const clear = () => { svg.remove(); cards.forEach((c) => c.el.remove()); };
  return { tl, update, clear };
}

export function softBars(floors: any): HTMLElement {
  const r: (number | null)[] = floors?.floors?.map((f: any) => f.solid_wall_ratio) ?? [];
  const up = r.slice(1).filter((x): x is number => x != null);
  const mean = up.length ? up.reduce((a, b) => a + b, 0) / up.length : 1;
  return h('div', { class: 'bars' }, ...r.map((v, i) => h('div', { class: `b ${v != null && v < 0.5 * mean ? 'low' : ''}` },
    h('i', { style: { height: `${Math.max(3, 100 * (v ?? 0))}%`, opacity: v == null ? '0.25' : '1' } }),
    h('span', {}, v == null ? 'n/a' : pct(v, 0)), h('span', {}, i === 0 ? 'G' : `F${i + 1}`))));
}

/** Drift meters beside each floor (fill + colour by band; marker at the running peak). */
export function driftMeters(tw: Twin, overlay: HTMLElement) {
  const els = Array.from({ length: tw.nF }, (_, f) => {
    const el = h('div', { class: 'meter' }, h('span', { class: 'lbl' }, f === 0 ? 'G' : `F${f + 1}`),
      h('div', { class: 'bar' }, h('b'), h('s')), h('span', { class: 'v' }, '0.00%'));
    overlay.appendChild(el);
    return el;
  });
  const peak = new Array(tw.nF).fill(0);
  const update = (drift: number[] | null, colors: string[]) => {
    const corner = tw.bundle.floors?.building_rect?.corners as number[][] | undefined;
    let best = corner?.[0] ?? [tw.center.x, tw.center.z];
    if (corner) { // rightmost corner on screen
      let bx = -1e9;
      for (const c of corner) { const s = tw.v.project(new THREE.Vector3(c[0], tw.H / 2, c[1])); if (s.x > bx) { bx = s.x; best = c; } }
    }
    els.forEach((el, f) => {
      const y = (tw.bounds[f] + tw.bounds[f + 1]) / 2 + tw.u.uExplode.value * f * tw.story * 0.3;
      const s = tw.v.project(new THREE.Vector3(best[0], y, best[1]).add(tw.v.root.position));
      el.style.left = `${s.x + 26}px`; el.style.top = `${s.y}px`;
      if (!drift) { el.classList.remove('show'); return; }
      el.classList.add('show');
      const d = Math.abs(drift[f] ?? 0);
      peak[f] = Math.max(peak[f], d);
      const b = el.querySelector('b') as HTMLElement, m = el.querySelector('s') as HTMLElement;
      b.style.width = `${Math.min(100, d / 0.025 * 100)}%`; b.style.background = colors[f];
      m.style.left = `${Math.min(100, peak[f] / 0.025 * 100)}%`;
      (el.querySelector('.v') as HTMLElement).textContent = pct(d, 2);
      (el.querySelector('.v') as HTMLElement).style.color = colors[f];
    });
  };
  return { els, update, reset: () => peak.fill(0), remove: () => els.forEach((e) => e.remove()) };
}

/** Swing the camera to look at the floor that fails, from its worst side. */
export function orbitTo(tw: Twin, floor: number, dur = 2.2) {
  const v = tw.v;
  const fc = tw.floorCenter(floor);
  const tgt = new THREE.Vector3(fc.x, 0.5 * fc.y + 0.25 * tw.H, fc.z);
  const d = Math.max(v.camera.position.distanceTo(v.controls.target), tw.size * 2.3);
  const side = new THREE.Vector3().crossVectors(tw.dir, new THREE.Vector3(0, 1, 0)).normalize();
  const camNow = v.camera.position.clone().sub(v.controls.target);
  if (camNow.dot(side) < 0) side.negate();
  const end = tgt.clone().add(side.multiplyScalar(d * 0.82)).add(tw.dir.clone().multiplyScalar(d * 0.42)).add(new THREE.Vector3(0, d * 0.28, 0));
  gsap.to(v.camera.position, { x: end.x, y: end.y, z: end.z, duration: dur, ease: 'power2.inOut' });
  gsap.to(v.controls.target, { x: tgt.x, y: tgt.y, z: tgt.z, duration: dur, ease: 'power2.inOut' });
}
