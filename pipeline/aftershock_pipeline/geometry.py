"""Local building frame.

Every building gets one metric frame that the floor plans, the engine and the 3D
view share, so nobody re-projects the footprint differently:

* origin: footprint centroid (lon0, lat0)
* E, N: equirectangular metres about the origin (R = 6 371 008.8 m); error is below
  a millimetre across a city lot
* x axis: along the street-facing edge of the footprint's minimum rotated
  rectangle; y axis: from the street towards the back of the lot (front at -y)

local (x, y) = ( cos r * E + sin r * N,  -sin r * E + cos r * N ),  r = rotation_deg
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, shape

EARTH_RADIUS_M = 6_371_008.8


def to_local_en(lon: float, lat: float, lon0: float, lat0: float) -> tuple[float, float]:
    e = math.radians(lon - lon0) * EARTH_RADIUS_M * math.cos(math.radians(lat0))
    n = math.radians(lat - lat0) * EARTH_RADIUS_M
    return e, n


def to_lonlat(e: float, n: float, lon0: float, lat0: float) -> tuple[float, float]:
    lon = lon0 + math.degrees(e / (EARTH_RADIUS_M * math.cos(math.radians(lat0))))
    lat = lat0 + math.degrees(n / EARTH_RADIUS_M)
    return lon, lat


def largest_polygon(geojson: dict[str, Any]) -> Polygon:
    geom = shape(geojson)
    if isinstance(geom, MultiPolygon):
        geom = max(geom.geoms, key=lambda g: g.area)
    if not isinstance(geom, Polygon):
        raise ValueError(f"footprint is not a polygon: {geom.geom_type}")
    return geom


def polygon_area_m2(poly_lonlat: Polygon) -> float:
    c = poly_lonlat.centroid
    return Polygon([to_local_en(x, y, c.x, c.y) for x, y in poly_lonlat.exterior.coords]).area


def centroid_lonlat(poly_lonlat: Polygon) -> tuple[float, float]:
    """Centroid computed in metres (not in degrees) and mapped back to lon/lat."""
    c0 = poly_lonlat.centroid
    local = Polygon([to_local_en(x, y, c0.x, c0.y) for x, y in poly_lonlat.exterior.coords])
    return to_lonlat(local.centroid.x, local.centroid.y, c0.x, c0.y)


@dataclass
class Frame:
    origin_lon: float
    origin_lat: float
    rotation_deg: float
    footprint_m: list[list[float]]
    width_m: float  # along x (street frontage)
    depth_m: float  # along y
    footprint_area_m2: float
    front_street: str | None
    front_rule: str

    def to_value(self) -> dict[str, Any]:
        return {
            "origin_lon": round(self.origin_lon, 7),
            "origin_lat": round(self.origin_lat, 7),
            "rotation_deg": round(self.rotation_deg, 3),
            "x_axis": "along the street-facing edge of the footprint's minimum rotated rectangle",
            "y_axis": "from the street towards the back of the lot (street side at negative y)",
            "projection": "equirectangular about the origin, R = 6371008.8 m",
            "footprint_m": self.footprint_m,
            "width_m": round(self.width_m, 3),
            "depth_m": round(self.depth_m, 3),
            "footprint_area_m2": round(self.footprint_area_m2, 2),
            "front_street": self.front_street,
            "front_rule": self.front_rule,
        }

    def project(self, lon: float, lat: float) -> tuple[float, float]:
        e, n = to_local_en(lon, lat, self.origin_lon, self.origin_lat)
        r = math.radians(self.rotation_deg)
        return (math.cos(r) * e + math.sin(r) * n, -math.sin(r) * e + math.cos(r) * n)


def _normalize_street(name: str) -> str:
    return " ".join(name.upper().replace(".", "").split())


_TYPES = {"ST", "AV", "AVE", "BL", "BLVD", "DR", "WY", "WAY", "TE", "TER", "PL", "CT", "LN", "RD", "HY", "AL", "ALY", "CR", "CIR", "PZ", "PLZ"}


def _base_name(address_street: str) -> str:
    """'CERVANTES BL' -> 'CERVANTES'; the street table spells types differently (BLVD, AVE)."""
    words = _normalize_street(address_street).split()
    if len(words) > 1 and words[-1] in _TYPES:
        words = words[:-1]
    return " ".join(words)


def build_frame(poly_lonlat: Polygon, streets: Sequence[dict[str, Any]], address_street: str | None) -> Frame:
    lon0, lat0 = centroid_lonlat(poly_lonlat)
    local = Polygon([to_local_en(x, y, lon0, lat0) for x, y in poly_lonlat.exterior.coords]).buffer(0)
    mbr = local.minimum_rotated_rectangle
    corners = list(mbr.exterior.coords)[:4]
    edges = [(corners[i], corners[(i + 1) % 4]) for i in range(4)]

    # street lines in local metres; prefer segments named like the address street
    lines: list[tuple[str, LineString]] = []
    for row in streets:
        geom = row.get("line")
        if not geom:
            continue
        coords = geom["coordinates"]
        parts = coords if geom["type"] == "MultiLineString" else [coords]
        for part in parts:
            lines.append((row.get("streetname") or "", LineString([to_local_en(x, y, lon0, lat0) for x, y in part]),
                          _normalize_street(row.get("street") or "")))
    wanted = _base_name(address_street) if address_street else None
    named = [(n, ln) for n, ln, base in lines if wanted and base == wanted]
    lines = [(n, ln) for n, ln, _ in lines]
    candidates = named or lines
    front_street = None
    if candidates:
        def edge_score(edge):
            mid = Point((edge[0][0] + edge[1][0]) / 2, (edge[0][1] + edge[1][1]) / 2)
            return min(ln.distance(mid) for _, ln in candidates)
        front = min(edges, key=edge_score)
        front_street = (named[0][0] if named else min(candidates, key=lambda c: c[1].distance(local.centroid))[0]) or None
        rule = ("street-facing edge = minimum-rectangle edge nearest to the address street centerline"
                if named else "address street not found within 120 m; used the nearest street centerline")
    else:
        front = max(edges, key=lambda e: math.dist(*e))  # fall back to the long side
        rule = "no street centerline found within 120 m; x axis set along the long side"

    (x1, y1), (x2, y2) = front
    rotation = math.atan2(y2 - y1, x2 - x1)
    rotated = affinity.rotate(local, -rotation, origin=(0, 0), use_radians=True)
    front_mid = affinity.rotate(Point((x1 + x2) / 2, (y1 + y2) / 2), -rotation, origin=(0, 0), use_radians=True)
    if front_mid.y > 0:  # put the street side at negative y
        rotation += math.pi
        rotated = affinity.rotate(rotated, math.pi, origin=(0, 0), use_radians=True)
    rotation = math.atan2(math.sin(rotation), math.cos(rotation))
    minx, miny, maxx, maxy = rotated.bounds
    ring = [[round(x, 3), round(y, 3)] for x, y in rotated.exterior.coords]
    return Frame(lon0, lat0, math.degrees(rotation), ring, maxx - minx, maxy - miny, rotated.area, front_street, rule)


def bbox(points: Iterable[Sequence[float]]) -> tuple[float, float, float, float]:
    xs, ys = zip(*[(p[0], p[1]) for p in points])
    return min(xs), min(ys), max(xs), max(ys)
