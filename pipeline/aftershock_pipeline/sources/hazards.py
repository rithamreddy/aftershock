"""Site hazard sources, each queried at the footprint centroid.

* Vs30: USGS California Vs30 map (Thompson 2018, v2.0 2022), served by CGS as an ImageServer.
* Liquefaction / landslide: CGS Seismic Hazards Program zones (Seismic Hazards Mapping Act).
* Faults: USGS 2023 NSHM fault sections (Hatem et al. 2022 geologic deformation model), served by CGS.
  The spec names the USGS Quaternary Fault and Fold Database; its ArcGIS host
  (earthquake.usgs.gov/arcgis) did not respond on 2026-12-12, and the NSHM 2023 sections are
  the subset of those faults that the national hazard model treats as earthquake sources.
* MCER spectral values: USGS Seismic Design Web Service, ASCE 41-13, BSE-2N, Site Class B,
  which is the procedure FEMA P-154 section 2.6.1 prescribes for choosing the seismicity region.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

from shapely.geometry import LineString, Point

from ..http import fetch

VS30_IMAGE = "https://gis.conservation.ca.gov/server/rest/services/CGS/MS48_Vs30_ShearWaveVelocity2022/ImageServer"
LIQUEFACTION = "https://services2.arcgis.com/zr3KAIbsRSUyARHG/ArcGIS/rest/services/CGS_Liquefaction_Zones/FeatureServer/0"
LANDSLIDE = "https://services2.arcgis.com/zr3KAIbsRSUyARHG/ArcGIS/rest/services/CGS_Landslide_Zones/FeatureServer/0"
FAULTS = "https://gis.conservation.ca.gov/server/rest/services/CGS/MS48_NSHM2023_Faults/FeatureServer/0"
DESIGN_MAPS = "https://earthquake.usgs.gov/ws/designmaps/asce41-13.json"

EARTH_RADIUS_M = 6_371_008.8


@dataclass
class Lookup:
    value: Any
    url: str
    retrieved_at: str
    record_url: str | None = None
    note: str | None = None


def vs30(lon: float, lat: float) -> Lookup:
    geometry = json.dumps({"x": round(lon, 7), "y": round(lat, 7), "spatialReference": {"wkid": 4326}})
    fetched = fetch(f"{VS30_IMAGE}/identify", {
        "geometry": geometry, "geometryType": "esriGeometryPoint",
        "returnGeometry": "false", "returnCatalogItems": "false", "f": "json",
    })
    data = fetched.json()
    raw = data.get("value")
    try:
        value = round(float(raw), 1)
    except (TypeError, ValueError):
        value = None
    return Lookup(value, fetched.url, fetched.retrieved_at, record_url=fetched.url,
                  note="Mapped estimate from geology and topography at the footprint centroid, not a site measurement.")


def _zone(layer: str, lon: float, lat: float) -> Lookup:
    fetched = fetch(f"{layer}/query", {
        "geometry": f"{lon:.7f},{lat:.7f}", "geometryType": "esriGeometryPoint", "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects", "outFields": "QUAD_NAME,RELEASED,REPORTLINK",
        "returnGeometry": "false", "f": "json",
    })
    data = fetched.json()
    if "error" in data:
        raise RuntimeError(f"zone query failed: {data['error']}")
    features = data.get("features", [])
    if features:
        attrs = features[0]["attributes"]
        note = f"Inside the zone on the {attrs.get('QUAD_NAME')} quadrangle map (released {attrs.get('RELEASED')})."
        return Lookup(True, fetched.url, fetched.retrieved_at, record_url=attrs.get("REPORTLINK"), note=note)
    return Lookup(False, fetched.url, fetched.retrieved_at, record_url=fetched.url,
                  note="Centroid is outside every mapped zone polygon of this layer.")


def liquefaction_zone(lon: float, lat: float) -> Lookup:
    return _zone(LIQUEFACTION, lon, lat)


def landslide_zone(lon: float, lat: float) -> Lookup:
    return _zone(LANDSLIDE, lon, lat)


def _to_local(lon: float, lat: float, lon0: float, lat0: float) -> tuple[float, float]:
    x = math.radians(lon - lon0) * EARTH_RADIUS_M * math.cos(math.radians(lat0))
    y = math.radians(lat - lat0) * EARTH_RADIUS_M
    return x, y


def nearest_fault(lon: float, lat: float, search_km: float = 80) -> Lookup:
    fetched = fetch(f"{FAULTS}/query", {
        "geometry": f"{lon:.7f},{lat:.7f}", "geometryType": "esriGeometryPoint", "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects", "distance": int(search_km * 1000), "units": "esriSRUnit_Meter",
        "outFields": "FaultID,FaultName,ParentName,PrefRate", "returnGeometry": "true", "outSR": "4326", "f": "json",
    })
    data = fetched.json()
    if "error" in data:
        raise RuntimeError(f"fault query failed: {data['error']}")
    best: tuple[float, dict[str, Any]] | None = None
    origin = Point(0.0, 0.0)
    for feature in data.get("features", []):
        for path in feature.get("geometry", {}).get("paths", []):
            line = LineString([_to_local(px, py, lon, lat) for px, py in path])
            distance = line.distance(origin)
            if best is None or distance < best[0]:
                best = (distance, feature["attributes"])
    if best is None:
        return Lookup(None, fetched.url, fetched.retrieved_at, record_url=fetched.url,
                      note=f"No NSHM 2023 fault section within {search_km:.0f} km.")
    distance_m, attrs = best
    name = attrs.get("ParentName") or attrs.get("FaultName")
    value = {"name": name, "section": attrs.get("FaultName"), "distance_km": round(distance_m / 1000, 2),
             "slip_rate_mm_yr": attrs.get("PrefRate")}
    return Lookup(value, fetched.url, fetched.retrieved_at, record_url=fetched.url,
                  note="Shortest horizontal distance from the footprint centroid to the mapped fault-section trace.")


def mcer_bse2n(lon: float, lat: float) -> Lookup:
    fetched = fetch(DESIGN_MAPS, {"latitude": f"{lat:.6f}", "longitude": f"{lon:.6f}", "siteClass": "B", "title": "AFTERSHOCK"})
    data = fetched.json()
    entries = data.get("response", {}).get("data", [])
    bse2n = next((e for e in entries if e.get("hazardLevel") == "BSE-2N"), None)
    if bse2n is None:
        return Lookup(None, fetched.url, fetched.retrieved_at, note="BSE-2N values missing from the response.")
    value = {"ss_g": bse2n["sxs"], "s1_g": bse2n["sx1"]}
    return Lookup(value, fetched.url, fetched.retrieved_at, record_url=data.get("request", {}).get("url", fetched.url),
                  note="ASCE 41-13 BSE-2N (risk-targeted MCE) for Site Class B, as FEMA P-154 section 2.6.1 prescribes.")
