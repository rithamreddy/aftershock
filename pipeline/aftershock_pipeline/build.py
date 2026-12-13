"""Compile official records; --release refuses unresolved demo requirements."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from shapely.geometry import shape, mapping
from .sources.socrata import Socrata, SourceError, DATASETS
from . import derive
from .contract import ROOT, FIELD_NAMES, validate, release_errors

def parcel_parts(value):
    match = re.fullmatch(r'(?:sf-)?([0-9A-Z]{4,5})-([0-9A-Z]{3,5})', value)
    if not match:
        raise ValueError('Use canonical block-lot, e.g. 0093-010')
    return match.groups()

def compile_building(client, parcel, role='extra'):
    block, lot = parcel_parts(parcel)
    sources, responses = {}, {}
    for name in ['assessor_roll','soft_story','permits','permits_new','footprints']:
        meta = client.metadata(name)
        sources[name] = {'title':meta['data']['name'], 'url':'https://data.sfgov.org/d/'+DATASETS[name],
                         'dataset_id':DATASETS[name], 'retrieved_at':meta['retrieved_at'],
                         'license':meta['data'].get('license',{}), 'queries':[]}
    def query(name, where, **kw):
        rows, receipts = client.rows(name,where,**kw)
        sources[name]['queries'].extend({k:v for k,v in r.items() if k!='data'} for r in receipts)
        sources[name]['retrieved_at'] = min(r['retrieved_at'] for r in receipts)
        responses[name] = receipts[0]
        return rows
    latest = query('assessor_roll','1=1',select='max(closed_roll_year) as year',order='year')[0]['year']
    assessor = query('assessor_roll',f"block='{block}' AND lot='{lot}' AND closed_roll_year='{latest}'")
    if len(assessor)!=1:
        raise SourceError(f'{parcel}: expected one assessor record in latest roll {latest}; got {len(assessor)}')
    a=assessor[0]
    # Soft-story source contains both zero-padded and unpadded lots.
    lots = sorted({lot,lot.lstrip('0') or '0'})
    lot_list = ','.join("'"+v+"'" for v in lots)
    soft=query('soft_story',f"block='{block}' AND lot in ({lot_list})")
    if len({r.get('status') for r in soft})>1:
        raise SourceError('Conflicting soft-story records: '+parcel)
    old=query('permits',f"block='{block}' AND lot='{lot}'")
    new=query('permits_new',f"parcel_number='{block+lot}'")
    footprints=query('footprints',f"mblr='SF{block+lot}'")
    fields={}
    def put(key,value,src='assessor_roll',provenance='documented',rule=None,note=None):
        fields[key]={'value':value,'provenance':provenance,'source_id':src,
                     'source_record_url':responses[src]['url'],'retrieved_at':sources[src]['retrieved_at'],
                     'rule':rule,'note':note}
    put('block_lot',block+lot)
    for key,col in [('year_built','year_property_built'),('stories','number_of_stories'),('units','number_of_units')]:
        put(key,derive.number(a.get(col),integer=True))
    put('use',a.get('use_definition'))
    put('construction_class',a.get('construction_type'),note='Raw assessor code; material mapping requires a verified codebook.')
    area=derive.number(a.get('property_area'))
    put('floor_area_m2',area*0.092903 if area else None,provenance='derived',rule='spec §4.4.7: assessor ft² × 0.092903')
    put('soft_story_listed',bool(soft),'soft_story',note='Program inclusion is not a safety finding; absence is only absence from this snapshot.')
    put('soft_story_tier',derive.number(soft[0].get('tier'),integer=True) if soft else None,'soft_story')
    status=soft[0].get('status') if soft else None
    put('soft_story_status',status,'soft_story')
    permits=[]
    for src,rows in [('permits',old),('permits_new',new)]:
        for r in rows:
            permits.append({'permit_number':r.get('permit_number',r.get('recordno')),'type':r.get('permit_type_definition',r.get('recordtype')),
                            'description':r.get('description'),'status':r.get('status',r.get('status_detail')),
                            'filed_date':r.get('filed_date',r.get('submitted_date')),'completed_date':r.get('completed_date'),
                            'url':r.get('url') or responses[src]['url'],'source_id':src})
    matched=derive.seismic_permits(permits)
    matched=list({json.dumps(p,sort_keys=True):p for p in matched}.values())
    put('seismic_permits',matched,'permits',note='Both DBI legacy and PermitSF queried; each item retains its source. Keyword matches require review.')
    retrofit=derive.retrofit_status(status,matched)
    put('retrofit_status',retrofit,'soft_story','derived','spec §4.4.1; soft-story status + both permit systems',
        'none_found means not found in the checked sources; no conclusion about unrecorded work.')
    # Multi-building parcels are ambiguous. Do not choose the largest without review.
    geom=None; height=None
    if len(footprints)==1:
        g=shape(footprints[0]['shape'])
        if g.geom_type=='MultiPolygon' and len(g.geoms)==1:
            g=g.geoms[0]
        if g.geom_type=='Polygon' and g.is_valid:
            geom=json.loads(json.dumps(mapping(g))); height=derive.number(footprints[0].get('hgt_median_m'))
    put('footprint',geom,'footprints',note=f'{len(footprints)} matching footprint rows; ambiguous geometry stays null.')
    stories=fields['stories']['value']
    put('height_m',height if height else stories*3 if stories else None,'footprints',
        'documented' if height else 'default',None if height else 'spec §4.4.6: stories × 3 m',
        'LiDAR median height, not surveyed story height.' if height else 'No unambiguous measured height.')
    year=fields['year_built']['value']
    put('code_level',derive.code_level(year,retrofit),'assessor_roll','derived','spec §4.4.4: year thresholds 1941/1975; completed retrofit raises one level')
    sources['project_rules']={'title':'AFTERSHOCK spec: unresolved inputs', 'url':'https://github.com/rithamreddy/aftershock/blob/main/.plans/spec.md', 'dataset_id':'project-spec-v2', 'retrieved_at':sources['assessor_roll']['retrieved_at']}
    responses['project_rules']={'url':sources['project_rules']['url']}
    for key in ['structural_system','hazus_type','vs30_mps','site_class','liquefaction_zone','landslide_zone','nearest_fault','floor_plans']:
        put(key,None,src='project_rules',provenance='default',rule='Unresolved source integration; no value assumed',note='Not available; excluded from release.')
    building={'schema_version':1,'id':f'sf-{block}-{lot}','address':soft[0].get('address') if soft else a['property_location'],
              'demo_role':role,'fields':fields,'sources':sources}
    validate(building)
    return building

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ids-file',type=Path,required=True)
    parser.add_argument('--cache',type=Path,default=ROOT/'pipeline/.cache')
    parser.add_argument('--output',type=Path,default=ROOT/'apps/web/data/buildings')
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--refresh',action='store_true')
    parser.add_argument('--release',action='store_true')
    args=parser.parse_args()
    if args.offline and args.refresh: parser.error('--offline and --refresh are mutually exclusive')
    client=Socrata(args.cache,offline=args.offline,refresh=args.refresh)
    buildings=[]
    for line in args.ids_file.read_text().splitlines():
        parts=line.split('#',1)[0].split()
        if parts: buildings.append(compile_building(client,parts[0],parts[1] if len(parts)>1 else 'extra'))
    if len({b['id'] for b in buildings})!=len(buildings): raise ValueError('Duplicate building IDs')
    buildings.sort(key=lambda b:(b['demo_role']=='extra',b['demo_role'],b['id']))
    errors=release_errors(buildings)
    if args.release and errors: raise ValueError('\n'.join(errors))
    args.output.mkdir(parents=True,exist_ok=True)
    outputs={b['id']+'.json':b for b in buildings}
    outputs['index.json']=[{**{k:b[k] for k in ['id','address','demo_role']},**{k:b['fields'][k]['value'] for k in ['year_built','stories','structural_system']}} for b in buildings]
    outputs['manifest.json']={'release_ready':not errors,'release_errors':errors,'sources':client.receipts,
                              'buildings':{b['id']:hashlib.sha256(json.dumps(b,sort_keys=True).encode()).hexdigest() for b in buildings}}
    for name,data in outputs.items():
        tmp=args.output/(name+'.tmp');tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n');os.replace(tmp,args.output/name)
    print(f'Built {len(buildings)} profiles; release_ready={not errors}')
    for error in errors: print('  '+error)

if __name__=='__main__': main()
