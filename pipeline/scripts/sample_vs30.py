"""Sample the official USGS grid, recording model resolution and file fingerprint.
Run: uv run --with rasterio python pipeline/scripts/sample_vs30.py --grid PATH --buildings DIR
Rasterio is isolated tooling, not a runtime app dependency. Grid must be the USGS
WGS84 global mosaic downloaded from the source URL below, not a measured Vs30 map.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
from datetime import datetime, timezone
import rasterio
SOURCE='https://apps.usgs.gov/shakemap_geodata/vs30/global_vs30.grd'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--grid',type=Path,required=True)
p.add_argument('--buildings',type=Path,required=True)
a=p.parse_args()
h=hashlib.sha256()
with a.grid.open('rb') as stream:
    for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
now=datetime.now(timezone.utc).isoformat()
with rasterio.open(a.grid) as grid:
    if grid.crs and not grid.crs.is_geographic:raise ValueError('Expected geographic USGS grid')
    for path in sorted(a.buildings.glob('sf-*.json')):
        b=json.loads(path.read_text());footprint=b['fields']['footprint']['value']
        if not footprint:continue
        # Polygon area centroid, including holes, computed by signed ring areas.
        total=cx=cy=0
        for index,ring in enumerate(footprint['coordinates']):
            area=x=y=0
            for first,second in zip(ring,ring[1:]):
                cross=first[0]*second[1]-second[0]*first[1]
                area+=cross;x+=(first[0]+second[0])*cross;y+=(first[1]+second[1])*cross
            if area==0:raise ValueError('Degenerate footprint')
            weight=abs(area)*(1 if index==0 else -1)
            total+=weight;cx+=x/(3*area)*weight;cy+=y/(3*area)*weight
        lon,lat=cx/total,cy/total
        if not grid.bounds.left<=lon<=grid.bounds.right or not grid.bounds.bottom<=lat<=grid.bounds.top:raise ValueError('Outside grid coverage')
        sample=next(grid.sample([(lon,lat)],masked=True))[0]
        if getattr(sample,'mask',False):continue
        value=float(sample)
        if not math.isfinite(value) or value<=0:raise ValueError('Invalid Vs30 cell')
        b['sources']['vs30']={'title':'USGS Global Vs30 Mosaic','url':SOURCE,'dataset_id':'global_vs30.grd',
            'retrieved_at':now,'sha256':h.hexdigest(),'grid_resolution_degrees':list(grid.res),'sample_point':[lon,lat]}
        common={'source_id':'vs30','source_record_url':SOURCE,'retrieved_at':now,'provenance':'derived',
            'note':'Regional modeled raster estimate; not measured site-specific geotechnical data.'}
        b['fields']['vs30_mps']={**common,'value':value,'rule':'USGS global mosaic nearest raster cell at footprint centroid'}
        site='A' if value>1500 else 'B' if value>760 else 'C' if value>360 else 'D' if value>=180 else 'E'
        b['fields']['site_class']={**common,'value':site,'rule':'spec §4.4.5 Vs30 thresholds; derived from regional model'}
        path.write_text(json.dumps(b,indent=2,allow_nan=False)+'\n')
        print(b['id'],round(value,2),site)
