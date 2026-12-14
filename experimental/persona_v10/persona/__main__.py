import argparse,json,hashlib,time
from pathlib import Path
from dataclasses import asdict
from .v3 import Design,generate,scene
from .preview import sheet
from .audit import audit

def main():
    p=argparse.ArgumentParser();p.add_argument('--spec',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    d=Design(**json.loads(a.spec.read_text())) if a.spec else Design();t=time.perf_counter();parts=generate(d);report=audit(parts,d)
    a.out.mkdir(parents=True,exist_ok=False);raw=scene(parts).export(file_type='glb');(a.out/'character.glb').write_bytes(raw);sheet(parts,a.out/'inspection.png')
    report.update(schema=3,design=asdict(d),mesh_sha256=hashlib.sha256(raw).hexdigest(),elapsed_seconds=round(time.perf_counter()-t,3),external_generation_calls=0,meshy_credits=0,production_status='experimental static bust; not approved')
    (a.out/'report.json').write_text(json.dumps(report,indent=2));print(d.id,report['metrics']['triangles'],report['errors'],report['warnings'],report['elapsed_seconds'])
if __name__=='__main__':main()
