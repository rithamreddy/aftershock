"""Generate candidate profiles for review, never assign hero labels automatically."""
import argparse
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from .sources.socrata import Socrata
from .build import compile_building
from .contract import ROOT

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--limit',type=int,default=12)
    p.add_argument('--output',type=Path,default=ROOT/'pipeline/candidate_profiles')
    a=p.parse_args()
    if not 1<=a.limit<=40:p.error('limit must be 1..40')
    cache=ROOT/'pipeline/.cache';c=Socrata(cache)
    rows,_=c.rows('soft_story',"status != 'Work Complete, CFC Issued'",select='block,lot,address,status',order='block,lot')
    ids=list(dict.fromkeys(r['block']+'-'+r['lot'].zfill(3) for r in rows))[:a.limit]
    a.output.mkdir(parents=True,exist_ok=True)
    def build(id):
        try:
            # Separate caches avoid shared temporary-file races across workers.
            client=Socrata(cache/id)
            b=compile_building(client,id)
            (a.output/(b['id']+'.json')).write_text(json.dumps(b,indent=2)+'\n')
            return {'id':b['id'],'address':b['address'],'stories':b['fields']['stories']['value'],
                    'footprint_available':b['fields']['footprint']['value'] is not None,
                    'retrofit_status':b['fields']['retrofit_status']['value']}
        except Exception as e:return {'id':id,'error':str(e)}
    with ThreadPoolExecutor(max_workers=3) as pool:
        result=list(pool.map(build,ids))
    (a.output/'review.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
