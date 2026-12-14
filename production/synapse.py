"""Fixed local Synapse adapters, reproducible benchmark and offline workspace."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from studio import synapse as s
from studio.core_state import canonical, digest
from studio.core_runtime import Runtime
from studio import ascension as a
from production.synapse_departments import HANDLERS as DEPARTMENTS


def _input(p, name):
    return p['inputs'][name]


def camera(p,deps):
    scope=p['scope']
    return canonical(a.camera_candidates(_input(p,scope+'.bounds'),scale=_input(p,scope+'.scale'))).encode()


def camera_diagnostics(p,deps):
    rows=json.loads(deps[p['scope']+':camera'])
    return canonical({'candidates':len(rows),'unblocked':sum(not r['cropped'] and r['occlusion_fraction']==0 for r in rows),
                      'best_geometric_score':rows[0]['score'],'scope':'geometric only'}).encode()


def effects(p,deps):
    return canonical(a.effect_envelope(**_input(p,p['scope']+'.effect'))).encode()


def audio(p,deps):
    return canonical(a.audio_cues(**_input(p,p['scope']+'.audio'))).encode()


HANDLERS={**DEPARTMENTS,'camera_candidates':camera,'camera_diagnostics':camera_diagnostics,'effect_envelope':effects,'audio_windows':audio}


def fixture(shots=12):
    inputs={'delivery':{'domain':'constraint','scope':'global','value':{'fps':24,'resolution':[1920,1080]}}}
    jobs={}
    for i in range(shots):
        k=f'shot-{i:02}'
        inputs[k+'.bounds']={'domain':'asset','scope':k,'value':[[0,0,0],[.6,.4,1.7]]}
        inputs[k+'.scale']={'domain':'camera','scope':k,'value':'wide','edit':{'choices':['wide','medium','close']}}
        inputs[k+'.effect']={'domain':'effects','scope':k,'value':{'start':1,'end':25,'attack':4,'release':4}}
        inputs[k+'.audio']={'domain':'audio','scope':k,'value':{'lines':[],'frames':25,'silence':[[20,25]]}}
        jobs[k+':camera']={'scope':k,'stage':'camera_candidates','reads':[k+'.bounds',k+'.scale'],'deps':[]}
        jobs[k+':diagnostic']={'scope':k,'stage':'camera_diagnostics','reads':[],'deps':[k+':camera']}
        jobs[k+':effects']={'scope':k,'stage':'effect_envelope','reads':[k+'.effect'],'deps':[]}
        jobs[k+':audio']={'scope':k,'stage':'audio_windows','reads':[k+'.audio'],'deps':[]}
    return {'version':'atelier.synapse/1','world_revision':'synthetic-world-v1','code_revision':'synthetic-benchmark-v1','inputs':inputs,'jobs':jobs}


def benchmark(output):
    root=Path(output); root.mkdir(parents=True,exist_ok=False)
    spec=fixture(); nodes=s.graph(spec); plan=s.compile_spec(spec)
    cap=s.capsule(nodes,'job:shot-00:diagnostic')
    alt=s.alternative(spec,{'shot-00.scale':'medium'},expected=digest(spec))
    runtime=Runtime(root/'cache',HANDLERS)
    started=perf_counter(); first=runtime.run(plan,max_jobs=1000); cold=perf_counter()-started
    started=perf_counter(); revised=runtime.run(alt['plan'],max_jobs=1000); warm=perf_counter()-started
    # Same input and handlers, fresh cache, not a different or weaker renderer.
    started=perf_counter(); full=Runtime(root/'fresh-cache',HANDLERS).run(alt['plan'],max_jobs=1000); fresh=perf_counter()-started
    for report in (first,revised,full):
        if report['failures'] or set(report['status'].values())!={'completed'}:
            raise RuntimeError('Incomplete benchmark: '+str(report))
    actual=runtime.inspect(alt['plan'])[1]; reference=Runtime(root/'fresh-cache',HANDLERS).inspect(alt['plan'])[1]
    identical=all(actual[k]['artifact']==reference[k]['artifact'] for k in actual)
    if not identical: raise RuntimeError('Selective execution differs from fresh execution')
    # Coarse per-shot invalidation comparison using the same Core executor.
    coarse=json.loads(canonical(spec))
    for j in coarse['jobs'].values():
        j['reads']=sorted(k for k,r in coarse['inputs'].items() if r['scope']==j['scope'])
    coarse_alt=s.alternative(coarse,{'shot-00.scale':'medium'},expected=digest(coarse))
    report={'scope':'synthetic 12-shot geometry/cue planning; no Blender renders or model token measurements',
            'baseline_jobs':len(first['executed']),'selective_jobs':len(revised['executed']),
            'fresh_jobs':len(full['executed']),'coarse_invalidated_jobs':len(coarse_alt['affected']),
            'identical_artifacts':identical,'graph_bytes':len(canonical(nodes).encode()),
            'capsule_bytes':cap['payload_bytes'],'cold_seconds':cold,'selective_seconds':warm,'fresh_seconds':fresh,
            'affected':alt['affected'],'status':revised['status']}
    for name,value in [('spec',spec),('graph',nodes),('capsule',cap),('alternative',alt),('benchmark',report)]:
        a.write_new(root/(name+'.json'),value)
    workspace(root/'workspace.html',nodes,cap,report)
    return report


def workspace(path,nodes,cap,report):
    data=canonical({'nodes':nodes,'capsule':cap,'report':report}).replace('<','\\u003c')
    html='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Atelier Synapse</title>
<style>body{font:15px system-ui;background:#141b25;color:#e2e8f0;margin:30px;max-width:1200px}h1{font-size:32px}small{color:#9fb1c7}section{border:1px solid #34445b;padding:18px;margin:16px 0;border-radius:10px}input,select{padding:8px;background:#243246;color:white;border:1px solid #52657d}pre{white-space:pre-wrap;overflow-wrap:anywhere}button{display:block;margin:4px;padding:7px;background:#26364b;color:#e2e8f0;border:0;border-radius:4px;text-align:left;width:100%}.columns{display:grid;grid-template-columns:1fr 1.5fr;gap:18px}@media(max-width:700px){.columns{display:block}}</style>
<h1>Atelier / Synapse</h1><small>Local evidence workspace. Geometric benchmark, not a rendered production.</small>
<section><h2>Revision experiment</h2><pre id="report"></pre></section><section><h2>Intelligence graph</h2><input id="search" placeholder="Filter node IDs or types"><label><input id="required" type="checkbox"> Capsule only</label><div class="columns"><div id="nodes"></div><pre id="detail"></pre></div></section>
<script>const data=__DATA__;const q=document.getElementById('search'),r=document.getElementById('required'),list=document.getElementById('nodes'),detail=document.getElementById('detail');document.getElementById('report').textContent=JSON.stringify(data.report,null,2);function show(id){detail.textContent=JSON.stringify({id,...data.nodes[id]},null,2)}function refresh(){list.replaceChildren();for(const [id,node] of Object.entries(data.nodes)){if(r.checked&&!Object.hasOwn(data.capsule.records,id))continue;if(!(id+' '+node.kind).toLowerCase().includes(q.value.toLowerCase()))continue;const b=document.createElement('button');b.textContent=id+' · '+node.kind;b.onclick=()=>show(id);list.appendChild(b)}}q.oninput=refresh;r.onchange=refresh;refresh();show(data.capsule.root);</script></html>'''
    Path(path).write_text(html.replace('__DATA__',data),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    b=sub.add_parser('benchmark'); b.add_argument('--out',required=True)
    c=sub.add_parser('context'); c.add_argument('spec'); c.add_argument('job'); c.add_argument('--registry'); c.add_argument('--budget',type=int,default=12000); c.add_argument('--out',required=True)
    c=sub.add_parser('branch'); c.add_argument('spec'); c.add_argument('changes'); c.add_argument('--expected',required=True); c.add_argument('--out',required=True)
    c=sub.add_parser('run'); c.add_argument('spec'); c.add_argument('--cache',required=True); c.add_argument('--max-jobs',type=int,default=20)
    args=p.parse_args()
    if args.command=='benchmark': result=benchmark(args.out)
    elif args.command=='context':
        knowledge=a.read(args.registry)['capabilities'] if args.registry else []
        result=s.capsule(s.graph(a.read(args.spec),knowledge),'job:'+args.job,budget=args.budget,terms=args.job.replace(':',' ').split()); a.write_new(args.out,result)
    elif args.command=='branch':
        result=s.alternative(a.read(args.spec),a.read(args.changes),expected=args.expected); a.write_new(args.out,result)
    else: result=Runtime(args.cache,HANDLERS).run(s.compile_spec(a.read(args.spec)),max_jobs=args.max_jobs)
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
