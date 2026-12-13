// Street View for a prepared building, shared by the address screen and the report.
// shortcut: hand-picked camera for the sample; other buildings aim at the footprint center
// and let Google snap to the nearest panorama. Upgrade: store a camera point per building in the data.
const CAMERA = { "sf-1371-024": { lat: 37.78461, lon: -122.470773, heading: 357 } };

export function camera(b) {
  if (CAMERA[b.id]) return CAMERA[b.id];
  const ring = b.fields.footprint?.value?.coordinates?.[0] || [];
  if (!ring.length) return null;
  const avg = (k) => ring.reduce((t, p) => t + p[k], 0) / ring.length;
  return { lat: avg(1), lon: avg(0), heading: 0 };
}
export const embedUrl = (c) => `https://maps.google.com/maps?layer=c&cbll=${c.lat},${c.lon}&cbp=12,${c.heading},0,0,5&output=svembed`;
export const mapsUrl = (c) => `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${c.lat},${c.lon}&heading=${c.heading}`;
