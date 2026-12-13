import pytest
from aftershock_pipeline.plans import parse_walls,wall_density
from aftershock_pipeline.spatial import zone_membership,nearest_fault
from aftershock_pipeline.ground_motion import convert

@pytest.mark.parametrize('width,height,scale',[(100,10,.01),(10,100,.1),(40,4,.05)])
def test_synthetic_rectangular_wall_measurement(width,height,scale):
    svg=f'<svg><g class="Wall"><polygon points="0,0 {width},0 {width},{height} 0,{height}"/></g></svg>'
    walls=parse_walls(svg,scale);d=wall_density(walls,100)
    assert max(d['wall_length_x_m'],d['wall_length_y_m'])==pytest.approx(max(width,height)*scale)
    assert walls[0]['thickness_m']==pytest.approx(min(width,height)*scale)

def test_invalid_wall_input():
    with pytest.raises(ValueError):parse_walls('<svg transform="scale(2)"/>',1)
    with pytest.raises(ValueError):parse_walls('<!DOCTYPE svg><svg/>',1)

COVERAGE={'type':'Polygon','coordinates':[[[-1,-1],[1,-1],[1,1],[-1,1],[-1,-1]]]}
def test_coverage_unknown_and_boundary():
    assert zone_membership((2,2),[],COVERAGE) is None
    assert zone_membership((0,0),[],COVERAGE) is False
    assert zone_membership((1,1),[{'geometry':COVERAGE}],COVERAGE) is True
    assert nearest_fault((0,0),[],COVERAGE) is None

def test_motion_units():
    metadata={'id':'synthetic-test','event':'synthetic','station':'test','component':'test','source_title':'test fixture','source_url':'https://example.org','retrieved_at':'2026-12-12','dt_s':.01}
    result=convert([0,981,-981],metadata,'cm/s2')
    assert result['pga_g']==1 and result['accel']==[0,1,-1]
    with pytest.raises(ValueError):convert([0,float('nan')],metadata,'g')
