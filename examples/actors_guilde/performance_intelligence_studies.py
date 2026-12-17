"""Repeatable A-E numerical studies and honest existing Actors Guild V2 baseline.
No rendering or artistic score is inferred. Run with python -m examples.actors_guilde.performance_intelligence_studies --out NEW_DIRECTORY.
"""
import argparse
import json
from pathlib import Path
from time import perf_counter
from director.performance_intelligence import VERSION, compile_graph, inspect, profile, legacy_projection
from director.actors_guilde_v2 import VERSION as V2, EMOTIONS, compile_performance

N=192
FPS=24

def beat(f,internal=None,visible=None,intents=None,attention=None,react=False):
    return {'frame':f,'internal':internal or {},'visible':visible or {},
        'intents':intents or {'listen':1.},'attention':attention or {},
        'react':react,'overrides':{}}

def actor(x,y,heading=0,dna=None,beats=None,speech=None):
    return {'dna':dna or {},'head':[[1,[x,y,1.5]],[N,[x,y,1.5]]],
        'eyes':[[-.03,.04,0],[.03,.04,0]],'heading':heading,'initial':{},
        'beats':beats or [],'speech':{'source':'authored' if speech else 'none','intervals':speech or []}}

def graph(cast,targets=None):
    return {'version':VERSION,'fps':FPS,'frames':N,'actors':cast,'targets':targets or {}}

def examples():
    letter={'letter':[[1,[0,2,1.2]],[N,[0,2,1.2]]]}
    news=[beat(25,{'sadness':.85,'uncertainty':.7,'arousal':.6},{'sadness':.65},
               {'react':1.},{'letter':1.},True),beat(97,{}, {},{'reflect':1.},{'letter':.5})]
    yield 'A-emotional-transition',graph({'reader':actor(0,0,beats=news)},letter)
    yield 'B-contrasting-personalities',graph({
        'reserved':actor(-.6,0,dna={'expressivity':.4,'leakage':.1,'recovery':2.5},beats=news),
        'expressive':actor(.6,0,dna={'expressivity':1.2,'leakage':.35,'recovery':.65},beats=news)},letter)
    yield 'C-conversation',graph({
        'speaker':actor(-.65,0,90,beats=[beat(1,intents={'speak':1.},attention={'listener':1.}),
            beat(100,intents={'listen':1.},attention={'listener':1.})],speech=[[25,36,'AA'],[37,48,'EE'],[49,60,'OO']]),
        'listener':actor(.65,0,-90,beats=[beat(1,intents={'listen':1.}),
            beat(100,{'hope':.5},{'hope':.5},{'reassure':1.,'speak':.6},{'speaker':1.})],speech=[[116,130,'EE'],[131,140,'AA']])})
    yield 'D-internal-conflict',graph({'actor':actor(0,0,dna={'leakage':.3},
        beats=[beat(20,{'fear':.7,'uncertainty':.8,'restraint':.5},{'confidence':.8},
                    {'reassure':.9,'conceal':.85},{'letter':.5},True)])},letter)
    cast={}
    for i in range(12):
        cast['civilian%02d'%i]=actor((i%4)-1.5,(i//4)*.8,
            dna={'reaction':.10+.025*i,'gesture_frequency':.25+.05*i},
            beats=[beat(12+i*3,{'hope':.3,'anticipation':.2},{'happiness':.25},
                        {'react':.7,'listen':.4},{'stall':.8},True),
                   beat(100+i*2,intents={'rest':1.},attention={'stall':.3})])
    yield 'E-marketplace-attention',graph(cast,{'stall':[[1,[0,5,1.1]],[N,[0,5,1.1]]]})

def baseline(spec):
    targets={**spec['targets'],**{k:v['head'] for k,v in spec['actors'].items()}}
    cast={}
    for name,a in spec['actors'].items():
        dna=profile(a['dna'])
        style='reserved' if dna.expressivity<.8 else ('energetic' if dna.expressivity>1 else 'warm')
        events=[]
        for b in a['beats']:
            intent=max(b['intents'],key=lambda k:(b['intents'][k],k))
            if b['react']: intent='react'
            if intent=='reassure': intent='speak'
            if intent=='conceal': intent='reflect'
            events.append({'frame':b['frame'],'internal':{k:v for k,v in b['internal'].items() if k in EMOTIONS},
                           'external':{k:v for k,v in b['visible'].items() if k in EMOTIONS},
                           'gaze':max(b['attention'],key=b['attention'].get,default=None),
                           'intent':intent,'still':False})
        cast[name]={'profile':style,'head':a['head'],'eyes':a['eyes'],'heading':a['heading'],
                    'initial':{k:v for k,v in a['initial'].items() if k in EMOTIONS},'events':events,'speech':a['speech']}
    return compile_performance({'version':V2,'fps':spec['fps'],'frames':spec['frames'],'actors':cast,'targets':targets})

def write(path,obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n',encoding='utf8')

def run(out):
    out.mkdir(parents=True,exist_ok=False)
    summary=[]
    for name,spec in examples():
        folder=out/name; folder.mkdir()
        t=perf_counter(); b=baseline(spec); baseline_s=perf_counter()-t
        t=perf_counter(); p=compile_graph(spec); compile_s=perf_counter()-t
        t=perf_counter(); cached=compile_graph(spec,p); cached_s=perf_counter()-t
        assert cached==p
        write(folder/'graph.json',spec); write(folder/'baseline.json',b)
        write(folder/'intelligence.json',p); write(folder/'blender-plan.json',legacy_projection(p))
        write(folder/'diagnostics.json',inspect(p))
        summary.append({'study':name,'actors':len(spec['actors']),'frames':N,
            'baseline_seconds':baseline_s,'compile_seconds':compile_s,'reuse_seconds':cached_s,
            'render_status':'not_rendered'})
    write(out/'summary.json',summary)
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',type=Path,required=True)
    print(json.dumps(run(p.parse_args().out),indent=2))
