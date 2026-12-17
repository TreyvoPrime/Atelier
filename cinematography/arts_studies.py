"""Numerical camera studies; synthetic anchor tracks, not substitute scene assets."""
import json
from pathlib import Path
from time import perf_counter
from cinematography.arts_unity import compile_shot, inspect, montage, project


def study(key,seconds,path,mode='zoom',lens=(35,50),focus=('subject',),moving=False):
    n=seconds*24
    targets={'subject':[[i/48 if moving else 0,0,1.6] for i in range(n)],
             'background':[[0,5,1.6] for _ in range(n)]}
    s={'id':key,'anchor':'subject','path':[[round(i*(n-1)/(len(path)-1)),v] for i,v in enumerate(path)],
       'profile':'revealing','optics':{'mode':mode,'start':lens[0],'end':lens[1]},'focus':list(focus),'aim_offset':[0,0,0]}
    return s,targets,n


def run(out):
    out.mkdir(parents=True,exist_ok=False)
    studies=[study('A-aerial',7,[[ -18,-26,20],[4,-17,12],[8,-10,7]],lens=(24,28)),
             study('B-closeup',6,[[0,-4,.3],[0,-2.5,.1]],lens=(35,65)),
             study('C-dolly-zoom',5,[[0,-4,0],[0,-8,0]],mode='dolly_zoom',lens=(35,70)),
             study('D-rack-focus',6,[[0,-4,0],[0,-4,0]],lens=(50,50),focus=('subject','background')),
             study('E-tracking',7,[[2,-4,.2],[-1,-5,.3]],lens=(35,40),moving=True)]
    report={}
    for spec,targets,n in studies:
        t=perf_counter(); p=compile_shot(spec,1,n,targets,16/9); elapsed=perf_counter()-t
        t=perf_counter(); q=compile_shot(spec,1,n,targets,16/9,previous=p); reuse=perf_counter()-t
        assert q is p
        report[spec['id']]={**inspect(p,24),'compile_ms':elapsed*1000,'reuse_ms':reuse*1000}
        (out/(spec['id']+'.json')).write_text(json.dumps({'spec':spec,'anchors':targets,'compiled':p},indent=2))
    clips=[{'id':k,'seconds':s,'transition':'cut' if i==0 or i==2 else 'dissolve'} for i,(k,s) in enumerate([('establish',4),('close',4),('reveal',5)])]
    ranges=[]; a=1
    for s in clips:
        b=a+s['seconds']*24-1; ranges.append((s,a,b)); a=b+1
    report['F-montage']=montage({'fps':24,'shots':clips},ranges)
    (out/'summary.json').write_text(json.dumps(report,indent=2)); return report

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); print(json.dumps(run(p.parse_args().out),indent=2))
