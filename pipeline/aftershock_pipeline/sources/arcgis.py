"""Read-only ArcGIS REST client with evidence receipts and explicit coverage."""
import math
from .socrata import Socrata, SourceError

class ArcGIS(Socrata):
    def __init__(self,cache,layer_url,**kwargs):
        super().__init__(cache,**kwargs)
        if not layer_url.startswith('https://') or not layer_url.rstrip('/').split('/')[-1].isdigit():
            raise ValueError('An HTTPS layer URL ending in a layer number is required')
        self.layer_url=layer_url.rstrip('/')

    def request(self,path='',params=None):
        # Reuse the immutable cached HTTP client via an explicit absolute URL.
        result=self.get(self.layer_url+path,params)
        if 'error' in result['data']:
            raise SourceError('ArcGIS query failed: '+str(result['data']['error']))
        return result

    def metadata(self):return self.request(params={'f':'json'})

    def intersect_point(self,lon,lat):
        if not all(math.isfinite(v) for v in [lon,lat]) or not -180<=lon<=180 or not -90<=lat<=90:
            raise ValueError('Invalid WGS84 point')
        params={'f':'json','where':'1=1','geometry':f'{lon},{lat}','geometryType':'esriGeometryPoint',
                'inSR':'4326','spatialRel':'esriSpatialRelIntersects','returnGeometry':'false','outFields':'*'}
        metadata=self.metadata()['data']
        oid=metadata.get('objectIdField')
        if not oid:raise SourceError('Layer lacks an object ID field')
        params['orderByFields']=oid
        params['resultRecordCount']='1000'
        rows=[];receipts=[]
        for offset in range(0,100000,1000):
            params['resultOffset']=str(offset)
            envelope=self.request('/query',params)
            data=envelope['data']
            if 'features' not in data:raise SourceError('Missing ArcGIS features')
            rows.extend(f['attributes'] for f in data['features'])
            receipts.append({k:v for k,v in envelope.items() if k!='data'})
            if not data.get('exceededTransferLimit'):return rows,receipts
            if not data['features']:raise SourceError('ArcGIS pagination stalled')
        raise SourceError('ArcGIS pagination exceeded bound')

    def membership(self,lon,lat,coverage_client):
        coverage,coverage_receipts=coverage_client.intersect_point(lon,lat)
        if not coverage:return None,coverage_receipts
        zones,receipts=self.intersect_point(lon,lat)
        return bool(zones),coverage_receipts+receipts
