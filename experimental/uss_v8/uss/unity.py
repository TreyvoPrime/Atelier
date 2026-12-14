"""V8 Lakstin release preflight and post-export review. No generator execution.
Trusted local operator; no automatic merge, canon writes, or promotion.
"""
import argparse, importlib, importlib.metadata, json, math, shutil, subprocess, time
from pathlib import Path
from .core import Ledger, canonical, digest, file_hash, require_hash
from .convergence import (AREA_PIN, BUILD_PIN, check_hash, COMMIT, read_json,
    verify_manifest, legacy_buildsona, glb, intake, area_review, compare_handoffs)
from .v2 import verify_checkout

SCHEMA='uss.lakstin.preflight/1'
# Audited names in the pinned V3 source. Not asserted to be the entire 40-file inventory.
BUILDINGS={'kordian_cottage','narrow_cottage','family_farmhouse','stone_cottage','grain_storehouse','village_bakehouse','grain_barn','grain_mill','creek_bridge'}
PLANTS={'mature_oak_variant1','pine_variant1','birch_variant1','drought_tree_variant1','willow_variant1','young_oak_variant1','apple_tree_variant1','grass_cluster','dry_grass','fern','wildflowers','woodland_shrub','wheat_healthy','wheat_moderate','wheat_severe','wheat_dead'}
PROPS={'communal_well','market_stall','stacked_crates','barrel_cluster','haystack','empty_cart','firewood_stack','river_stones','moss_rock','irregular_boulder'}
KNOWN={**{n+'.glb':'Buildsona' for n in BUILDINGS},**{n+'.glb':'Vegasona' for n in PLANTS},'terrain_lakstin.glb':'Terrasona'}
REQUIRED=set(KNOWN)|{n+'.glb' for n in PROPS}
VERSIONS={'numpy':'2.3.5','scipy':'1.17.0','trimesh':'4.11.1','Pillow':'12.3.0','vtk':'9.6.2','shapely':'2.1.2'}

def runtime_versions():
    result={}
    for k,v in VERSIONS.items():
        try: found=importlib.metadata.version(k)
        except importlib.metadata.PackageNotFoundError:found=None
        result[k]={'required':v,'installed':found,'matches':found==v}
    return result

def native_shape(filename,scene):
    """Check specific assumptions read from pinned Areasona V3, not all runtime behavior."""
    import numpy as np
    stem=Path(filename).stem
    if stem in BUILDINGS-{'creek_bridge'}:
        if 'door_00' not in scene.graph.nodes:raise ValueError('required door_00 node missing')
        if not np.isfinite(scene.graph.get('door_00')[0]).all():raise ValueError('invalid door transform')
    if stem=='kordian_cottage':
        for key in ('stone','stone_light'):
            if key not in scene.geometry or getattr(scene.geometry[key].visual,'material',None) is None:raise ValueError('required cottage material geometry missing: '+key)
    if stem=='terrain_lakstin':
        if not {'terrain_0','terrain_1'}<=set(scene.geometry):raise ValueError('required terrain_0/terrain_1 geometry missing')
        q=scene.geometry['terrain_0'];v=q.vertices;x=np.unique(v[:,0]);y=np.unique(v[:,1])
        if len(x)<2 or len(y)<2 or len(v)!=len(x)*len(y):raise ValueError('terrain grid dimensions incompatible with Areasona Field')
        X,Y=np.meshgrid(x,y)
        if not np.allclose(v[:,:2],np.c_[X.ravel(),Y.ravel()]) or not np.array_equal(q.faces[0],[0,1,len(x)]):raise ValueError('terrain grid order incompatible with Areasona Field')
        if getattr(getattr(q.visual,'material',None),'baseColorTexture',None) is None:raise ValueError('terrain base color texture required by Areasona')
    return True

def load_entry(entry):
    if entry.get('format')=='buildsona-rc2':
        m=legacy_buildsona(entry['root'],entry['manifest'],entry['manifest_sha256'],entry.get('commit',BUILD_PIN),entry.get('lod_index',0))
    elif entry.get('format')=='handoff':
        m=verify_manifest(read_json(require_hash(entry['root'],entry['manifest'],check_hash(entry['manifest_sha256']))))
    else:raise ValueError('unsupported handoff format')
    if m['metadata'].get('synthetic') or any(w in m['provenance'].lower() for w in ('synthetic','fixture')):raise ValueError('explicitly synthetic handoff is not eligible for native preflight')
    for f,h in m['files'].items():require_hash(entry['root'],f,h)
    if not entry.get('checkout'):raise ValueError('producer checkout required for Lakstin preflight')
    verify_checkout(entry['checkout'],m['commit'])
    return m

def verify_area_checkout(path, pin=AREA_PIN, *, post_export=False):
    if not post_export:return verify_checkout(path,pin)
    # Upstream V3 writes two tracked reports. Allow ONLY unstaged modifications
    # to those reports after generation, never edits to source or staged changes.
    path=Path(path).resolve();check_hash(pin,COMMIT)
    def git(*args):return subprocess.check_output(['git','-C',str(path),*args],text=True,timeout=15)
    if git('rev-parse','HEAD').strip()!=pin:raise ValueError('Areasona checkout commit mismatch')
    allowed={' M areasona/v3/validation.json',' M areasona/v3/post_export_tests.json'}
    changed=set(filter(None,git('status','--porcelain=v1','-z','--untracked-files=no').split('\0')))
    if changed-allowed:raise ValueError('Areasona tracked source changes or staged changes: '+repr(sorted(changed-allowed)))
    return {'path':str(path),'commit':pin}

def preflight(c, *, post_export=False):
    start=time.monotonic();checks=[];prepared={};seen={}
    def record(code,fn):
        try:
            result=fn();checks.append({'check':code,'status':'pass','evidence':result});return result
        except Exception as e:checks.append({'check':code,'status':'blocked','reason':str(e)});return None
    def config_check():
        if c.get('schema')!=SCHEMA or c.get('production')!='even-roses-die' or c.get('scene')!='lakstin':raise ValueError('expected Lakstin preflight schema and scope')
        if c.get('input_origin')!='operator-attested-native':raise ValueError('native input origin attestation missing (not independently proved)')
        if not isinstance(c.get('inputs'),dict):raise ValueError('inputs must be a mapping')
        if not isinstance(c.get('buildsona_research'),dict):raise ValueError('Buildsona research decision required')
        return {'scope':['even-roses-die','lakstin'],'origin':'operator-attested, not independently proven'}
    record('configuration',config_check)
    area=c.get('areasona',{});root=Path(area.get('root','/missing-areasona')).resolve();entries=c.get('inputs',{});entries=entries if isinstance(entries,dict) else {}
    def source_check():
        source=verify_area_checkout(area['checkout'],AREA_PIN,post_export=post_export)
        if root!=(Path(source['path'])/'areasona/v3').resolve():raise ValueError('Areasona root must be inside pinned worktree')
        for f in ('source/v3.py','source/areasona.py','source/verify.py','source/render_support.py','requirements.txt'):
            if not (root/f).is_file():raise ValueError('missing source: '+f)
        return source
    record('areasona_source',source_check)
    def deps_check():
        v=runtime_versions()
        if not all(x['matches'] for x in v.values()):raise ValueError('dependency pin mismatch: '+canonical(v))
        for module in ('numpy','scipy','trimesh','PIL','vtk','shapely'):importlib.import_module(module)
        return v
    record('areasona_dependencies',deps_check)
    def coverage():
        supplied=set(entries);actual={f.name for f in (root/'inputs').glob('*.glb')}
        missing=sorted(REQUIRED-supplied);absent=sorted(supplied-actual);unlisted=sorted(actual-supplied)
        if len(supplied)!=40 or missing or absent or unlisted:raise ValueError(canonical({'expected_count':40,'declared_count':len(supplied),'files_on_disk':len(actual),'known_required_missing':missing,'missing_files':absent,'unlisted_files':unlisted}))
        return {'count':40,'known_required_count':len(REQUIRED),'exact_declared_disk_coverage':True,'inventory_origin':'operator declaration plus audited source subset'}
    record('input_coverage',coverage)
    for f,e in sorted(entries.items()):
        def one(f=f,e=e):
            if not isinstance(f,str) or Path(f).name!=f or not f.endswith('.glb'):raise ValueError('unsafe input filename')
            m=load_entry(e)
            if m['owner'] not in ('Buildsona','Vegasona','Terrasona'):raise ValueError('unsupported environment producer')
            if f in KNOWN and m['owner']!=KNOWN[f]:raise ValueError('incorrect producer ownership')
            h=m['files'][m['geometry']];p=require_hash(root,'inputs/'+f,h);g=glb(p);native_shape(f,g)
            identity=(m['owner'],m['entity']);md=digest(m)
            if identity in seen and seen[identity]!=md:raise ValueError('conflicting handoffs for same entity')
            seen[identity]=md;prepared[f]=m
            return {'owner':m['owner'],'entity':m['entity'],'commit':m['commit'],'handoff_digest':md,'geometry_sha256':h,'meshes':len(g.geometry),'triangles':sum(len(x.faces) for x in g.geometry.values())}
        record('input:'+f,one)
    def build_research():
        b=c['buildsona_research'];mode=b.get('decision');rows=[m for m in prepared.values() if m['owner']=='Buildsona'];unique={m['entity']:m for m in rows};rows=list(unique.values())
        if not rows:raise ValueError('no qualified Buildsona inputs')
        commits=sorted({m['commit'] for m in rows})
        if mode=='baseline-only':
            if commits!=[BUILD_PIN] or b.get('approved_commit')!=BUILD_PIN:raise ValueError('baseline mode must use exact RC2 pin')
            return {'decision':mode,'commits':commits,'separate_research_merged':False}
        if mode!='reviewed-new-research':raise ValueError('choose baseline-only or reviewed-new-research explicitly')
        pin=check_hash(b['approved_commit'],COMMIT)
        if commits!=[pin]:raise ValueError('mixed or unapproved Buildsona source revisions')
        baseline=read_json(require_hash(b['baseline_root'],b['baseline_manifest'],check_hash(b['baseline_sha256'])))
        if not isinstance(baseline,list) or not baseline or any(m['owner']!='Buildsona' or m['commit']!=BUILD_PIN for m in baseline):raise ValueError('baseline inventory must be audited Buildsona RC2')
        change=compare_handoffs(baseline,rows)
        if any(x['status']=='removed' for x in change['entries']):raise ValueError('removed baseline identities need explicit migration; cannot automatically replace')
        if b.get('approved_diff_digest')!=digest(change):raise ValueError('Buildsona comparison must be reviewed and approved by exact digest: '+digest(change))
        return {'decision':mode,'commits':commits,'diff':change,'diff_digest':digest(change),'separate_research_merged':False,'note':'artifact compatibility selection, not Git merge'}
    record('buildsona_research',build_research)
    def fresh():
        if any((root/f).exists() for f in ('layout.json','models/lakstin_village_v3.glb')):raise ValueError('existing outputs: use a separate clean generation worktree; do not overwrite')
        return {'existing_output_files':False}
    # Output existence is checked separately from stable input snapshot for post-export review.
    record('fresh_output_destination',fresh)
    stable=[x for x in checks if x['check']!='fresh_output_destination']
    blockers=[x for x in checks if x['status']=='blocked']
    report={'schema':'uss.lakstin.readiness/1','classification':'native preflight; no generation or rendering','checks':checks,'blockers':blockers,'ready_to_attempt_generation':not blockers,'production_approved':False,'input_snapshot':digest({'config':c,'checks':stable}),'config_digest':digest(c),'buildsona_research_merged':False,'blender_available':bool(shutil.which('blender')),'runtime_limitations':['dependency versions and top-level imports checked, not offscreen OpenGL execution','operator attestation does not prove artifact origin','no native character traversal, materials, rig or cinematic qualification'],'external_generation_calls':0,'duration_ms':round((time.monotonic()-start)*1000,3)}
    return report,prepared

def review(c,approved,ledger,output):
    """Recheck immutable preflight snapshot; review actual export, never promote production.
    The independent upstream verify.py must be run by operator. Its report is supplied evidence,
    not an independent proof of execution. V7 independently checks placement transforms.
    """
    if approved.get('schema')!='uss.lakstin.readiness/1' or approved.get('ready_to_attempt_generation') is not True or approved.get('blockers'):raise ValueError('successful preflight required')
    now,prepared=preflight(c,post_export=True)
    if any(x['check']!='fresh_output_destination' for x in now['blockers']) or now['input_snapshot']!=approved.get('input_snapshot') or now['config_digest']!=approved.get('config_digest'):raise ValueError('preflight inputs changed or unqualified')
    area=c['areasona'];root=Path(area['root']).resolve();p,s=c['production'],c['scene']
    for k in ('layout_sha256','scene_sha256','verification_sha256'):check_hash(output[k])
    layout=read_json(require_hash(root,'layout.json',output['layout_sha256']));verify=read_json(require_hash(root,'post_export_tests.json',output['verification_sha256']))
    require_hash(root,'models/lakstin_village_v3.glb',output['scene_sha256'])
    expected={f:m['files'][m['geometry']] for f,m in prepared.items()}
    if layout['input_sha256']!=expected:raise ValueError('layout does not consume approved input hashes')
    buildings=[x for x in layout['placements'] if x['category']=='building'];vegetation=[x for x in layout['placements'] if x['category'] in ('tree','undergrowth','crop','prop','rock')]
    if not buildings or not vegetation:raise ValueError('empty Lakstin building or vegetation population')
    if {x['id'] for x in buildings}!={x['id'] for x in layout['buildings']}:raise ValueError('building audit coverage mismatch')
    counts={'input_hashes_match':len(expected),'instance_transforms_checked':len(layout['placements']),'building_geometry_and_door_hierarchy_preserved':len(buildings),'foundation_supports_pass':len(buildings),'floor_conflict_triangles':0,'building_footprint_overlaps':0,'vegetation_and_props_clear_of_reserved_footprints':len(vegetation)}
    if verify.get('status')!='PASS' or verify.get('glb_sha256')!=output['scene_sha256'] or any(type(verify.get(k))!=int or verify[k]!=v for k,v in counts.items()):raise ValueError('upstream verification report missing, stale or inconsistent')
    receipts={f:intake(ledger,c['inputs'][f]['root'],m,p,s,checkout=c['inputs'][f]['checkout'])['id'] for f,m in prepared.items()}
    a=area_review(ledger,root,p,s,layout_sha=output['layout_sha256'],scene_sha=output['scene_sha256'],input_receipts=receipts,checkout=None)
    report={'schema':'uss.lakstin.review/1','status':'environment_review_candidate','source_snapshot':now['input_snapshot'],'verified_areasona_checkout':next(x['evidence'] for x in now['checks'] if x['check']=='areasona_source'),'scene_receipt':a,'upstream_report_hash':output['verification_sha256'],'upstream_report_classification':'operator-supplied upstream report, not independently executed','counts':counts,'production_approved':False,'remaining':['human visual review','native Blender and animation/rig qualification','actual upstream generation provenance','full seven-domain and Core integration']}
    ledger.event('V8_LAKSTIN_REVIEW',{'scene_receipt':a['id'],'snapshot':now['input_snapshot'],'production_approved':False});return report

def main():
    ap=argparse.ArgumentParser();ap.add_argument('config',type=Path);ap.add_argument('--report',type=Path,required=True);ap.add_argument('--approved-preflight',type=Path);ap.add_argument('--output-hashes',type=Path);ap.add_argument('--ledger',type=Path);a=ap.parse_args()
    if a.report.exists():raise SystemExit('report already exists')
    c=read_json(a.config);l=None
    try:
        if any((a.approved_preflight,a.output_hashes,a.ledger)):
            if not all((a.approved_preflight,a.output_hashes,a.ledger)):raise ValueError('review needs approved preflight, output hashes and ledger')
            a.ledger.parent.mkdir(parents=True,exist_ok=True);l=Ledger(a.ledger);r=review(c,read_json(a.approved_preflight),l,read_json(a.output_hashes));code=0
        else:r,_=preflight(c);code=0 if r['ready_to_attempt_generation'] else 2
    except Exception as exc:r={'status':'blocked','reason':str(exc),'production_approved':False};code=2
    finally:
        if l:l.db.close()
    a.report.parent.mkdir(parents=True,exist_ok=True)
    with a.report.open('x') as f:json.dump(r,f,indent=2)
    return code
if __name__=='__main__':raise SystemExit(main())
