// Data access. The app talks to the FastAPI backend (/api); the landing page reads a static export of the same
// run outputs (/demo), written by `python -m backend.export_demo`. Every number shown comes from these files.

export interface PointData {
  n: number;
  xyz: Float32Array;
  rgb: Uint8Array;
  label: Uint8Array;
  floor: Uint8Array;
  seg: Uint8Array;
}

export function parsePoints(buf: ArrayBuffer): PointData {
  const dv = new DataView(buf);
  const magic = String.fromCharCode(dv.getUint8(0), dv.getUint8(1), dv.getUint8(2), dv.getUint8(3));
  if (magic !== 'AFT1') throw new Error('bad point file');
  const n = dv.getUint32(4, true);
  const k = dv.getUint32(8, true);
  let off = 12;
  const xyz = new Float32Array(buf.slice(off, off + n * 12)); off += n * 12;
  const rgb = new Uint8Array(buf, off, n * 3); off += n * 3;
  const arrs: Uint8Array[] = [];
  for (let i = 0; i < k; i++) { arrs.push(new Uint8Array(buf, off, n)); off += n; }
  const fill = (v: number) => new Uint8Array(n).fill(v);
  return { n, xyz, rgb, label: arrs[0] ?? fill(255), floor: arrs[1] ?? fill(255), seg: arrs[2] ?? fill(1) };
}

export async function getJSON<T = any>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) {
    let msg = `${r.status} ${r.statusText}`;
    try { const j = await r.json(); msg = j.detail ?? j.error ?? msg; } catch { /* not json */ }
    throw new Error(msg);
  }
  return r.json();
}

export async function getPoints(url: string): Promise<PointData> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} loading points`);
  return parsePoints(await r.arrayBuffer());
}

export interface Source {
  bundle(): Promise<any>;
  points(): Promise<PointData>;
  openings(): Promise<PointData>;
  physics(record: string, retrofit: string[], extra?: Record<string, string | number>): Promise<any>;
  file(rel: string): string;
  groundMotion(id: string): Promise<any>;
}

export function apiSource(runId: string): Source {
  const base = `/api/runs/${encodeURIComponent(runId)}`;
  return {
    bundle: () => getJSON(`${base}/bundle`),
    points: () => getPoints(`${base}/points`),
    openings: () => getPoints(`${base}/openings`),
    physics: (record, retrofit, extra = {}) => {
      const q = new URLSearchParams({ record, retrofit: [...retrofit].sort().join(','), ...Object.fromEntries(Object.entries(extra).map(([k, v]) => [k, String(v)])) });
      return getJSON(`${base}/physics?${q}`);
    },
    file: (rel) => `${base}/file/${rel}`,
    groundMotion: (id) => getJSON(`/api/ground_motions/${id}`),
  };
}

export function staticSource(prefix: string): Source {
  return {
    bundle: () => getJSON(`${prefix}/bundle.json`),
    points: () => getPoints(`${prefix}/points.bin`),
    openings: () => getPoints(`${prefix}/openings.bin`),
    physics: (record, retrofit) => getJSON(`${prefix}/physics_${record}_${retrofit.length ? [...retrofit].sort().join('+') : 'none'}.json`),
    file: (rel) => `${prefix}/files/${rel}`,
    groundMotion: (id) => getJSON(`${prefix}/../gm_${id}.json`),
  };
}
