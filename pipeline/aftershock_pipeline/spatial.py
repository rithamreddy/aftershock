"""Spatial operations on reviewed WGS84 GeoJSON exports from official providers.
Coverage is explicit: outside downloaded coverage is unknown, never False.
Distances use a local tangent plane suitable for SF, not global fault calculations.
"""
import math
from shapely.geometry import shape, Point
from shapely.ops import transform

def local_geometry(geometry,lon,lat):
    return transform(lambda x,y,z=None:((x-lon)*111320*math.cos(math.radians(lat)),(y-lat)*111320),shape(geometry))

def zone_membership(point,features,coverage):
    p=Point(point)
    if not shape(coverage).covers(p):return None
    return any(shape(f['geometry']).covers(p) for f in features)

def nearest_fault(point,features,coverage):
    p=Point(point)
    if not shape(coverage).covers(p) or not features:return None
    lon,lat=point
    candidates=[(local_geometry(f['geometry'],lon,lat).distance(Point(0,0)),f) for f in features]
    distance,f=min(candidates,key=lambda x:x[0])
    # Reject clipped search if the nearest fault is farther than coverage's edge.
    boundary=local_geometry(coverage,lon,lat).boundary.distance(Point(0,0))
    if distance>=boundary:return None
    return {'name':f['properties']['name'],'distance_km':distance/1000}
