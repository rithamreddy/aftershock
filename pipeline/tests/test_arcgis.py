import httpx
import pytest
from aftershock_pipeline.sources.arcgis import ArcGIS
from aftershock_pipeline.sources.socrata import SourceError

def client(tmp_path,reply):
    return ArcGIS(tmp_path,'https://example.org/FeatureServer/0',client=httpx.Client(transport=httpx.MockTransport(reply)))

def test_arcgis_error_is_not_absence(tmp_path):
    c=client(tmp_path,lambda r:httpx.Response(200,json={'error':{'message':'Unavailable'}}))
    with pytest.raises(SourceError):c.intersect_point(-122,37)

def test_point_receipts_and_offline(tmp_path):
    def reply(r):
        return httpx.Response(200,json={'features':[{'attributes':{'OBJECTID':1}}]} if r.url.path.endswith('query') else {'objectIdField':'OBJECTID'})
    c=client(tmp_path,reply)
    rows,receipts=c.intersect_point(-122,37)
    assert rows==[{'OBJECTID':1}] and len(receipts)==1
    offline=ArcGIS(tmp_path,'https://example.org/FeatureServer/0',offline=True)
    assert offline.intersect_point(-122,37)==(rows,receipts)

def test_absence_without_coverage_is_unknown(tmp_path):
    c=client(tmp_path,lambda r:httpx.Response(200,json={'features':[]} if r.url.path.endswith('query') else {'objectIdField':'OBJECTID'}))
    assert c.membership(-122,37,c)[0] is None
