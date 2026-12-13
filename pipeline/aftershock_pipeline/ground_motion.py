"""Import one reviewed acceleration component; never infer station, units, or dt."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from jsonschema import validate
from .contract import ROOT

def convert(samples,metadata,units):
    factor={'g':1,'m/s2':1/9.81,'cm/s2':1/981}[units]
    if len(samples)<2 or not all(math.isfinite(v) for v in samples):
        raise ValueError('At least two finite acceleration samples required')
    accel=[v*factor for v in samples]
    if not 0<metadata['dt_s']<=1 or len(accel)*metadata['dt_s']>120:
        raise ValueError('Unsupported time step or duration')
    result={**metadata,'units':'g','accel':accel,'pga_g':max(map(abs,accel))}
    schema=json.loads((ROOT/'shared/schema/ground_motion.schema.json').read_text())
    validate(result,schema)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--samples',type=Path,required=True,help='Whitespace-separated acceleration values only')
    p.add_argument('--metadata',type=Path,required=True,help='Reviewed event/station/component/source URL/dt metadata')
    p.add_argument('--units',choices=['g','m/s2','cm/s2'],required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();raw=a.samples.read_bytes()
    result=convert([float(v) for v in raw.decode().split()],json.loads(a.metadata.read_text()),a.units)
    result['input_sha256']=hashlib.sha256(raw).hexdigest()
    a.output.write_text(json.dumps(result,allow_nan=False)+'\n')
if __name__=='__main__':main()
