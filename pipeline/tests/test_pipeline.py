import json
from pathlib import Path
import httpx
import pytest
from aftershock_pipeline import derive as d
from aftershock_pipeline.sources.socrata import Socrata, SourceError
from aftershock_pipeline.build import parcel_parts
from aftershock_pipeline.contract import validate, ROOT

@pytest.mark.parametrize('value,expected',[(None,None),('',None),('nan',None),('inf',None),('0',None),('3',3),('3.5',None)])
def test_integer(value,expected): assert d.number(value,integer=True)==expected

def test_retrofit():
    assert d.retrofit_status('Work Complete, CFC Issued',[])=='completed'
    assert d.retrofit_status(None,[{'status':'issued'}])=='in_progress'
    assert d.retrofit_status(None,[{'status':'cancelled'}])=='none_found'
    assert len(d.seismic_permits([{'description':'SEISMIC upgrades'},{'description':'paint'}]))==1

@pytest.mark.parametrize('year,retrofit,expected',[(1940,'none_found','pre'),(1941,'none_found','moderate'),(1975,'none_found','moderate'),(1976,'none_found','high'),(1920,'completed','moderate'),(None,'completed',None)])
def test_code(year,retrofit,expected): assert d.code_level(year,retrofit)==expected

@pytest.mark.parametrize('vs,expected',[(1501,'A'),(1500,'B'),(760,'C'),(360,'D'),(180,'D'),(179,'E'),(None,None)])
def test_site(vs,expected): assert d.site_class(vs)==expected

def test_system():
    assert d.structural_system('wood',True,3,6,False,400,1920)=='W1A'
    assert d.structural_system('wood',False,2,1,False,279,1920)=='W1'
    assert d.structural_system('wood',False,2,1,False,280,1920)=='W2'
    assert d.structural_system(None,True,3,6,True,400,1920) is None
    assert d.hazus_type('W1A',3)=='W1'
    assert d.hazus_type('C1',4)=='C1M'
    assert d.hazus_type('C1',8) is None

def test_parcel_injection():
    assert parcel_parts('sf-0093-010')==('0093','010')
    with pytest.raises(ValueError): parcel_parts("0093-010' OR 1=1")

def test_cache_integrity_and_offline(tmp_path):
    client=httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,json=[{'x':1}])))
    c=Socrata(tmp_path,client=client)
    data=c.get('resource/test.json')
    assert Socrata(tmp_path,offline=True).get('resource/test.json')==data
    file=next(tmp_path.glob('*.json'))
    envelope=json.loads(file.read_text()); envelope['data']=[]; file.write_text(json.dumps(envelope))
    with pytest.raises(SourceError): Socrata(tmp_path,offline=True).get('resource/test.json')
    with pytest.raises(SourceError): Socrata(tmp_path,offline=True).get('missing')

def test_pagination(tmp_path):
    def respond(req):
        offset=int(req.url.params['$offset'])
        return httpx.Response(200,json=[{'x':i} for i in range(offset,min(offset+1000,1003))])
    c=Socrata(tmp_path,client=httpx.Client(transport=httpx.MockTransport(respond)))
    rows,receipts=c.rows('soft_story','1=1')
    assert len(rows)==1003 and len(receipts)==2

def test_generated_contract():
    for path in (ROOT/'apps/web/data/buildings').glob('sf-*.json'):
        validate(json.loads(path.read_text()))

def test_compiler_serializes_real_footprint():
    # Exact fetched source replay catches Shapely tuples before JSON Schema checks.
    from aftershock_pipeline.build import compile_building
    cache=ROOT/'pipeline/.cache/0041-004'
    if not cache.exists():
        pytest.skip('Local recorded source cache not present')
    b=compile_building(Socrata(cache,offline=True),'0041-004')
    assert isinstance(b['fields']['footprint']['value']['coordinates'],list)
    validate(b)
