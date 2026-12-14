"""Accelerator V4 CLI: deterministic graph, verified render replay and evidence ledger."""
import argparse
from importlib import import_module
import json
from pathlib import Path
import platform
from time import perf_counter
from studio.accelerator_v4 import Handler, Store, compile_graph, execute, compare_runs, digest, file_hash
from studio.accelerator_v4_metrics import qualify, test_impact

ROOT = Path(__file__).resolve().parents[1]


def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def publish(path, value):
    p=Path(path); p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf8') as f: json.dump(value,f,indent=2,allow_nan=False)


def lazy(module, name):
    def run(**kwargs): return getattr(import_module(module),name)(**kwargs)
    return run


def project(value, path):
    if not isinstance(path,list) or len(path)>32: raise ValueError('Invalid projection path')
    for part in path:
        if type(part) is int and isinstance(value,list) and 0<=part<len(value): value=value[part]
        elif isinstance(part,str) and isinstance(value,dict) and part in value: value=value[part]
        else: raise ValueError('Missing projection field')
    return value


def bundle(**values): return values


def motion(path, offsets, options=None):
    from studio.motion_plan import plan, measure
    options=options or {}
    if set(options)-{'gait','start','stop','stride_m','clearance_m','ramp','bob_m'}: raise ValueError('Unknown motion option')
    if type(options.get('start',1)) is not int or type(options.get('stop',121)) is not int or options.get('stop',121)-options.get('start',1)>7200:
        raise ValueError('Motion frame budget exceeded')
    if not 2<=len(path)<=256: raise ValueError('Motion path budget exceeded')
    result=plan(path,offsets,**options)
    return {'plan':result,'diagnostics':measure(result),'scope':'Planner targets, not actual posed rig.'}


def broadphase(vertices, tolerance=.001, budget=500000):
    from studio.draftwire import Bounds, candidates
    if not isinstance(vertices,dict) or not 1<=len(vertices)<=1500 or sum(len(v) for v in vertices.values())>100000 or type(budget) is not int or not 1<=budget<=1000000:
        raise ValueError('Geometry planning budget exceeded')
    pairs,checks=candidates({k:Bounds.of(v) for k,v in vertices.items()},tolerance,budget)
    return {'pairs':pairs,'checks':checks,'scope':'AABB candidates only, not final mesh intersection.'}


def caption_files(spec,cues):
    from studio.reserve_rc import captions
    srt,ass=captions(spec,cues); return {'srt':srt,'ass':ass}


def asset_contract(records):
    """Group identical declared bytes without merging canon identities or rights."""
    import re
    if not isinstance(records,list) or not 1<=len(records)<=1000: raise ValueError('Asset record budget exceeded')
    groups={}; identities={}
    for r in records:
        for k in ('id','kind','revision','sha256','source','author','license'):
            if not isinstance(r.get(k),str) or not r[k].strip(): raise ValueError('Missing asset provenance')
        if not re.fullmatch('[0-9a-f]{64}',r['sha256']) or r['id'] in identities: raise ValueError('Invalid digest or duplicate identity')
        identities[r['id']]=r; groups.setdefault(r['sha256'],[]).append(r['id'])
    return {'identities':identities,'byte_groups':groups,'unique_declared_blobs':len(groups),
            'scope':'Declared identity/provenance grouping only; verify source bytes, rights and rigs before reuse.'}


def registry():
    base=['studio/accelerator_v4.py','production/accelerator_v4.py']
    def h(domain,fn,*sources):
        pins={p:file_hash(ROOT/p) for p in base+list(sources)}
        return Handler(digest(pins),domain,fn)
    return {
        'project':h('orchestration',project),'bundle':h('orchestration',bundle),
        'asset_contract':h('asset_intake',asset_contract),
        'camera_plan':h('direction',lazy('studio.direction','propose'),'studio/direction.py','studio/production_format.py'),
        'story_timeline':h('story',lazy('studio.core_state','compile_timeline'),'studio/core_state.py'),
        'world_layout':h('environment',lazy('studio.world','layout'),'studio/world.py'),
        'motion_plan':h('animation',motion,'studio/motion_plan.py','studio/motion_timing.py'),
        'sequence_fx':h('effects',lazy('studio.sequence_fx','compile_cues'),'studio/sequence_fx.py'),
        'expression_plan':h('expression',lazy('studio.aurel_motion','expression_plan'),'studio/aurel_motion.py'),
        'draftwire_bounds':h('geometry',broadphase,'studio/draftwire.py'),
        'captions':h('presentation',caption_files,'studio/reserve_rc.py'),
        'context_packet':h('ai_context',lazy('studio.accelerator_intelligence','context_packet'),'studio/accelerator_intelligence.py'),
        'test_impact':h('development',test_impact,'studio/accelerator_v4_metrics.py'),
    }


def runtime_identity():
    return {'python':platform.python_version(),'implementation':platform.python_implementation(),'platform':platform.platform(),'machine':platform.machine()}


def pins(handlers): return {k:(v.revision,v.domain) for k,v in handlers.items()}


def verified_replay(folder, report_path, cache_root, runtime, approval, dependencies=()):
    """Replay exact cached V3 artifacts with no bpy import or stage open."""
    begin=perf_counter()
    from PIL import __version__ as pillow_version
    from studio.edit import stamp, PRESETS
    from studio.accelerator_v3 import Cache
    from studio.accelerator_v4_replay import replay_artifacts
    from production.accelerator_v3 import encoder_identity
    folder=Path(folder).resolve(strict=True); report_path=Path(report_path).resolve(strict=True)
    report_hash=file_hash(report_path); report=read(report_path)
    deps={str(Path(p).resolve(strict=True)) for p in dependencies}
    code_paths={'studio/accelerator_v3.py','production/accelerator_v3.py','studio/edit.py','studio/direction.py','studio/execution.py','studio/world.py','studio/production_format.py'}
    def verify(identity):
        plan=read(folder/'plan.json'); mode=identity['mode']
        if set(identity['code'])!=code_paths or identity['code']!={p:file_hash(ROOT/p) for p in code_paths}:
            raise ValueError('V3 renderer implementation changed; requalify')
        if (identity['approval']!=approval or stamp(folder,plan,mode)!=approval or identity['plan']!=plan or identity['stage']!=file_hash(folder/'stage.blend') or identity['preset']!=list(PRESETS[mode])):
            raise ValueError('V3 stage, plan, preset or approval changed')
        if (identity['runtime_label']!=runtime or not runtime.strip() or identity['platform']!=platform.platform() or identity['pillow']!=pillow_version):
            raise ValueError('V3 runtime identity changed')
        if set(identity['dependencies'])!=deps or identity['dependencies']!={p:file_hash(p) for p in sorted(deps)}:
            raise ValueError('V3 dependency identity changed')
        if report_hash!=file_hash(report_path): raise ValueError('Source report changed')
    result=replay_artifacts(Cache(cache_root),report,encoder_identity(),verify)
    return {**result,'source_report_sha256':report_hash,'approval':approval,'wall_seconds':perf_counter()-begin}


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('catalog')
    a=sub.add_parser('plan'); a.add_argument('spec'); a.add_argument('--out',required=True)
    a=sub.add_parser('run'); a.add_argument('spec'); a.add_argument('--cache',required=True); a.add_argument('--approve',required=True); a.add_argument('--max-new',type=int,required=True); a.add_argument('--out',required=True); a.add_argument('--baseline',action='store_true')
    for name in ('compare','qualify'):
        a=sub.add_parser(name); a.add_argument('baseline'); a.add_argument('candidate'); a.add_argument('--out',required=True)
    a=sub.add_parser('replay'); a.add_argument('folder'); a.add_argument('--v3-report',required=True); a.add_argument('--cache',required=True); a.add_argument('--runtime',required=True); a.add_argument('--approved',required=True); a.add_argument('--dependency',action='append',default=[]); a.add_argument('--out',required=True)
    x=p.parse_args()
    if x.cmd=='catalog':
        print(json.dumps({'operations':{k:{'domain':v.domain,'revision':v.revision} for k,v in registry().items()},'native_handlers':False,'state':'local_graph_candidate'},indent=2)); return
    if Path(x.out).exists(): p.error('Use a new report path')
    if x.cmd in ('plan','run'):
        h=registry(); runtime=runtime_identity(); spec=read(x.spec)
        if x.cmd=='plan': result=compile_graph(spec,h,runtime)
        else:
            store=Store(x.cache)
            try: result=execute(spec,h,runtime,store,x.approve,x.max_new,reuse=not x.baseline)
            finally:
                try: unchanged=pins(h)==pins(registry()) and runtime==runtime_identity()
                except Exception: unchanged=False
                if not unchanged:
                    (store.root/'INVALID').touch(); raise ValueError('Implementation/runtime changed; cache invalidated')
    elif x.cmd=='compare': result=compare_runs(read(x.baseline),read(x.candidate))
    elif x.cmd=='qualify': result=qualify(read(x.baseline),read(x.candidate))
    else: result=verified_replay(x.folder,x.v3_report,x.cache,x.runtime,x.approved,x.dependency)
    publish(x.out,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('nodes','targets','shots','pins')},indent=2))


if __name__=='__main__': main()
