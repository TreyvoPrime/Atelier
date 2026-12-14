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


def neural_qualification(model,backend,images):
    from hashlib import sha256
    from time import perf_counter
    from studio.accelerator_neural import DinoSession,compare_features,FEATURE_VERSION
    if not 1<=len(images)<=8: raise ValueError('Choose 1..8 matched reference images')
    data=[]
    for name in images:
        path=Path(name)
        if path.stat().st_size>32*1024*1024: raise ValueError('Image byte budget')
        data.append(path.read_bytes())
    cpu='ort:CPUExecutionProvider' if backend.startswith('ort:') else 'ov:CPU'
    def run(target):
        session=DinoSession(model,target); vectors=[]; timings=[]
        try:
            for frame in data:
                t=perf_counter(); vectors.append(session.features.extract(frame,reuse=False)); timings.append(perf_counter()-t)
            t=perf_counter()
            for frame in data: session.features.extract(frame)
            reuse=perf_counter()-t
        finally: report=session.close()
        return vectors,{**report,'uncached_seconds':timings,'cached_total_seconds':reuse}
    a,baseline=run(cpu); b,candidate=run(backend)
    comparisons=[{'image_sha256':sha256(frame).hexdigest(),**compare_features(x,y)} for frame,x,y in zip(data,a,b)]
    return {'feature_version':FEATURE_VERSION,'reference':baseline,'candidate':candidate,'comparisons':comparisons,
            'qualified_feature_agreement':bool(baseline['requested_execution_observed'] and candidate['requested_execution_observed'] and all(x['passed'] for x in comparisons)),
            'scope':'matched features only; no held-out production accuracy or monetary claim'}


def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='command',required=True)
    s.add_parser('inventory'); c=s.add_parser('cpu'); c.add_argument('--repeats',type=int,default=5)
    c=s.add_parser('openvino'); c.add_argument('device'); c.add_argument('--repeats',type=int,default=5)
    c=s.add_parser('encoder'); c.add_argument('encoder',choices=ENCODERS)
    c=s.add_parser('review'); c.add_argument('folder'); c.add_argument('--mandatory',action='append',default=[]); c.add_argument('--limit',type=int,default=12)
    c=s.add_parser('neural'); c.add_argument('model'); c.add_argument('backend'); c.add_argument('images',nargs='+')
    c=s.add_parser('cost'); c.add_argument('before'); c.add_argument('after')
    a=p.parse_args()
    if a.command=='inventory': result=inventory()
    elif a.command=='cpu': result=cpu_probe(a.repeats)
    elif a.command=='openvino': result=openvino_probe(a.device,a.repeats)
    elif a.command=='encoder': result=encoder_probe(a.encoder)
    elif a.command=='review': result=scan(a.folder,a.mandatory,a.limit)
    elif a.command=='neural': result=neural_qualification(a.model,a.backend,a.images)
    else:
        before,after=(economics(**json.loads(Path(path).read_text(encoding='utf-8'))) for path in (a.before,a.after))
        result={'before':before,'after':after,'comparison':compare_cost(before,after)}
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__': main()
