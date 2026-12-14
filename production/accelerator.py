"""Local Accelerator probes and review tools; no paid services or source rewriting."""
import argparse
import json
from pathlib import Path
from time import time_ns
from studio.accelerator import cpu_probe,economics,compare_cost
from studio.accelerator_devices import inventory,openvino_probe,encoder_probe,ENCODERS


def save_observation(cache,result):
    path=Path(cache)/('acceleration-'+str(time_ns())+'.json')
    record={'version':'atelier.accelerator.observation/1','telemetry':result['run']['telemetry'],
            'audit':result['audit'],'quality_accepted':False,'controllable_usd':None,
            'scope':'local Core execution observation; no billing or artistic approval'}
    with path.open('x',encoding='utf-8') as out: json.dump(record,out,indent=2,allow_nan=False)
    return path


def scan(folder,mandatory,limit):
    from studio.accelerator_review import review_frames
    root=Path(folder)
    paths=sorted(root.glob('*.png'))
    if not 1<=len(paths)<=2400: raise ValueError('Expected 1..2400 PNG frames in one shot folder')
    def frames():
        for path in paths:
            if path.is_symlink() or path.stat().st_size>32*1024*1024: raise ValueError('Invalid frame input')
            yield path.name,path.read_bytes()
    return review_frames(frames(),mandatory=mandatory,limit=limit)


def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='command',required=True)
    s.add_parser('inventory'); c=s.add_parser('cpu'); c.add_argument('--repeats',type=int,default=5)
    c=s.add_parser('openvino'); c.add_argument('device'); c.add_argument('--repeats',type=int,default=5)
    c=s.add_parser('encoder'); c.add_argument('encoder',choices=ENCODERS)
    c=s.add_parser('review'); c.add_argument('folder'); c.add_argument('--mandatory',action='append',default=[]); c.add_argument('--limit',type=int,default=12)
    c=s.add_parser('cost'); c.add_argument('before'); c.add_argument('after')
    a=p.parse_args()
    if a.command=='inventory': result=inventory()
    elif a.command=='cpu': result=cpu_probe(a.repeats)
    elif a.command=='openvino': result=openvino_probe(a.device,a.repeats)
    elif a.command=='encoder': result=encoder_probe(a.encoder)
    elif a.command=='review': result=scan(a.folder,a.mandatory,a.limit)
    else:
        before,after=(economics(**json.loads(Path(path).read_text(encoding='utf-8'))) for path in (a.before,a.after))
        result={'before':before,'after':after,'comparison':compare_cost(before,after)}
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__': main()
