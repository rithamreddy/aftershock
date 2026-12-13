"""CubiCasa wall polygon parser. SVG coordinates must have reviewed metric scale.
Only simple polygon annotations supported; transformed geometry is rejected.
Representative annotations are not structural wall surveys.
"""
import math
import re
import xml.etree.ElementTree as ET
from shapely.geometry import Polygon

def parse_walls(svg,meters_per_unit):
    if not math.isfinite(meters_per_unit) or meters_per_unit<=0:raise ValueError('Invalid scale')
    if '<!DOCTYPE' in svg or '<!ENTITY' in svg:raise ValueError('DTD/entity declarations disallowed')
    root=ET.fromstring(svg)
    walls=[]
    def visit(element,in_wall=False):
        marked=in_wall or 'Wall' in element.attrib.get('class','').split()
        if 'transform' in element.attrib:raise ValueError('Normalize SVG transforms before parsing')
        if marked and element.tag.split('}')[-1]=='polygon':
            nums=[float(v) for v in re.split(r'[\s,]+',element.attrib['points'].strip())]
            if len(nums)<6 or len(nums)%2:raise ValueError('Invalid wall polygon')
            poly=Polygon(list(zip(nums[::2],nums[1::2])))
            if not poly.is_valid or poly.area<=0:raise ValueError('Invalid wall polygon')
            coords=list(poly.minimum_rotated_rectangle.exterior.coords)
            edges=[(math.dist(coords[i],coords[i+1]),i) for i in range(4)]
            length,i=max(edges);thickness=min(e[0] for e in edges)
            # Midline along long side, shifted halfway across short side.
            a,b=coords[i],coords[i+1];other=coords[(i+3)%4]
            shift=((other[0]-a[0])/2,(other[1]-a[1])/2)
            walls.append({'x1':(a[0]+shift[0])*meters_per_unit,'y1':(a[1]+shift[1])*meters_per_unit,
                          'x2':(b[0]+shift[0])*meters_per_unit,'y2':(b[1]+shift[1])*meters_per_unit,'thickness_m':thickness*meters_per_unit})
        for child in element:visit(child,marked)
    visit(root)
    if not walls:raise ValueError('No annotated walls found')
    return walls

def wall_density(walls,area):
    if not math.isfinite(area) or area<=0:raise ValueError('Invalid floor area')
    x=sum(abs(w['x2']-w['x1']) for w in walls);y=sum(abs(w['y2']-w['y1']) for w in walls)
    return {'wall_length_x_m':x,'wall_length_y_m':y,
            'wall_density_x':sum(abs(w['x2']-w['x1'])*w['thickness_m'] for w in walls)/area,
            'wall_density_y':sum(abs(w['y2']-w['y1'])*w['thickness_m'] for w in walls)/area}
