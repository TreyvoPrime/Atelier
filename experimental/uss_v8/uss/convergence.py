"""V7: versioned artifact intake and native Areasona V3 scene review.
Trusted local operator only. Import existing artifacts, never generate layouts or change canon.
"""
import argparse, json, math, re, struct
from pathlib import Path
from .core import Ledger, Bus, Manifest, canonical, digest, file_hash, require_hash
from .directive import Director, Route, receipt, name
from .v2 import verify_checkout

HANDOFF='uss.handoff/1'
AREA_PIN='06503284e00c21b0b06ad338706478ca798a1a66'
BUILD_PIN='73e179e63a1f9e03fd286ca7aa27385b0ee9345f'
SHA=re.compile(r'[0-9a-f]{64}\Z'); COMMIT=re.compile(r'[0-9a-f]{40}\Z')

def check_hash(s, pattern=SHA):
    if not isinstance(s,str) or not pattern.fullmatch(s):raise ValueError('invalid hash or commit')
    return s

def read_json(path):
    path=Path(path)
    if path.stat().st_size>32*1024*1024:raise ValueError('JSON intake limit')
    return json.loads(path.read_text(encoding='utf-8'))

def glb(path, *, load=True):
    """Reject external resources, inspect decoded geometry; no rig/material qualification."""
    with Path(path).open('rb') as f:
        h=f.read(20)
        if len(h)!=20:raise ValueError('short GLB header')
        magic,ver,n,jlen,jkind=struct.unpack('<4sIIII',h)
        if magic!=b'glTF' or ver!=2 or n!=Path(path).stat().st_size or jkind!=0x4E4F534A or not 0<jlen<=min(n-20,64*1024*1024):raise ValueError('invalid GLB header')
        doc=json.loads(f.read(jlen))
    for item in doc.get('buffers',[])+doc.get('images',[]):
        if 'uri' in item and not str(item['uri']).startswith('data:'):raise ValueError('external GLB resource not supported')
    if not load:return doc
    import numpy as np, trimesh
    s=trimesh.load(path,force='scene',process=False)
    if not s.geometry or any(not len(g.vertices) or not len(g.faces) or not np.isfinite(g.vertices).all() for g in s.geometry.values()):raise ValueError('empty or invalid GLB geometry')
    if s.bounds is None or not np.isfinite(s.bounds).all():raise ValueError('invalid GLB bounds')
    return s

def verify_manifest(m):
    fields={'schema','owner','entity','commit','native_revision','files','geometry','coordinates','provenance','metadata'}
    if not isinstance(m,dict) or set(m)!=fields or m['schema']!=HANDOFF:raise ValueError('handoff schema')
    for k in ('owner','entity','native_revision','provenance'):name(m[k])
    check_hash(m['commit'],COMMIT)
    if m['coordinates']!='Y-up GLB metres' or not isinstance(m['metadata'],dict):raise ValueError('unsupported coordinates or metadata')
    if not isinstance(m['files'],dict) or not 1<=len(m['files'])<=256:raise ValueError('file inventory')
    for f,h in m['files'].items():
        name(f);check_hash(h)
    if m['geometry'] not in m['files'] or not m['geometry'].endswith('.glb'):raise ValueError('primary GLB missing')
    canonical(m);return m

def legacy_buildsona(root,manifest,expected_sha,commit=BUILD_PIN,lod_index=0):
    """Read audited RC2 contract. No fixed list of building names; never rewrite producer."""
    check_hash(expected_sha)
    if commit!=BUILD_PIN:raise ValueError('legacy Buildsona adapter requires audited RC2 pin; use versioned handoff for new research')
    p=require_hash(root,manifest,expected_sha);d=read_json(p)
    if d.get('units')!='meters' or d.get('file_up')!='Y' or d.get('authoring_up')!='Z':raise ValueError('Buildsona coordinate contract')
    lods=d['lods'];name(d['name']);name(d['revision'])
    if not isinstance(lods,list) or not lods or type(lod_index)!=int or not 0<=lod_index<len(lods):raise ValueError('invalid LOD selection')
    files={manifest:expected_sha}
    for l in lods:
        f=l['file'];h=check_hash(l['sha256']);require_hash(root,f,h)
        if f in files:raise ValueError('duplicate LOD path')
        files[f]=h
    return verify_manifest({'schema':HANDOFF,'owner':'Buildsona','entity':d['name'],'commit':commit,'native_revision':d['revision'],'files':files,'geometry':lods[lod_index]['file'],'coordinates':'Y-up GLB metres','provenance':'operator-attested RC2 artifact origin','metadata':{'native_manifest':d,'selected_lod':lod_index}})

def intake(ledger,root,m,p,s,*,checkout=None,deps=()):
    m=verify_manifest(m);root=Path(root).resolve();name(p);name(s)
    for f,h in m['files'].items():require_hash(root,f,h)
    g=glb(require_hash(root,m['geometry'],m['files'][m['geometry']]))
    source=verify_checkout(checkout,m['commit']) if checkout else None
    for aid in deps:receipt(ledger,aid,p,s)
    a=ledger.register({'owner':m['owner'],'kind':'native_artifact','source_revision':m['commit'],'root':str(root),'files':m['files'],'dependencies':list(deps),'metadata':{'scope':[p,s],'handoff':m,'handoff_digest':digest(m),'source_checkout':source,'artifact_origin':'operator-attested, not build-proven','coordinate_system':m['coordinates'],'geometry_stats':{'meshes':len(g.geometry),'triangles':sum(len(x.faces) for x in g.geometry.values()),'bounds_y_up_m':g.bounds.tolist()}}})
    ledger.event('V7_HANDOFF',{'id':a['id'],'owner':m['owner'],'entity':m['entity'],'classification':'native-format review intake, origin unverified'});return a

def register_intake(director,capability,root,m,*,checkout=None,context_keys=()):
    """Use the V6 approved execution/recovery machinery to retrieve a fixed handoff.
    Cache disabled: a new native retrieval rechecks source/geometry. No arbitrary generator commands.
    """
    m=json.loads(canonical(verify_manifest(m)));name(capability)
    if m['owner']=='Areasona':raise ValueError('Areasona uses dedicated scene intake')
    system=m['owner']+'.handoff.'+digest([capability,m])[:12]
    def handler(msg,bus):
        if msg.payload['args'] or msg.payload['protected']:raise ValueError('fixed handoff cannot interpret arguments or protected requirements')
        a=intake(bus.ledger,root,m,msg.production,msg.scene,checkout=checkout,deps=msg.payload['inputs'].values())
        return {'status':'review_complete','asset_id':a['id']}
    director.bus.register(Manifest(system,'handoff/1',(capability,),'trusted local artifact intake'),{capability:handler})
    director.register(Route(capability,system,m['owner'],digest([m,str(Path(root).resolve()),str(checkout)]),context_keys=context_keys,qualification='native_unqualified',cacheable=False))

def compare_handoffs(old,new):
    """A merge review, not a Git merge. Stable entity names; no silent overwrite."""
    def indexed(rows):
        result={}
        for m in rows:
            verify_manifest(m);k=(m['owner'],m['entity'])
            if k in result:raise ValueError('ambiguous entity handoff')
            result[k]=m
        return result
    a,b=indexed(old),indexed(new);out=[]
    for k in sorted(a.keys()|b.keys()):
        x,y=a.get(k),b.get(k)
        state='added' if x is None else 'removed' if y is None else 'identical' if digest(x)==digest(y) else 'changed'
        out.append({'owner':k[0],'entity':k[1],'status':state,'old':digest(x) if x else None,'new':digest(y) if y else None,'revalidate_dependents':state!='identical','requires_review':state!='identical'})
    return {'entries':out,'automatic_merge':False,'production_approved':False}

def area_review(ledger,root,p,s,*,layout_sha,scene_sha,input_receipts,commit=AREA_PIN,checkout=None):
    """Import the actual published Areasona V3 export shape. Verify every input hash,
    placement root transform and mapped geometry-node transform; preserve native layout.
    This fixed benchmark is environment-only, not a generic seven-domain composer.
    """
    import numpy as np, trimesh
    root=Path(root).resolve();check_hash(layout_sha);check_hash(scene_sha);check_hash(commit,COMMIT)
    if commit!=AREA_PIN:raise ValueError('unsupported Areasona source revision; review adapter update')
    source=verify_checkout(checkout,commit) if checkout else None
    lp=require_hash(root,'layout.json',layout_sha);sp=require_hash(root,'models/lakstin_village_v3.glb',scene_sha);d=read_json(lp)
    if (d.get('schema'),d.get('units'),d.get('internal_up'),d.get('export_up'))!=('areasona-spatial-v3','m','Z','Y'):raise ValueError('Areasona layout schema')
    hashes=d['input_sha256'];placements=d['placements']
    if not isinstance(hashes,dict) or not 1<=len(hashes)<=256 or set(hashes)!=set(input_receipts):raise ValueError('exact input receipt coverage required')
    if not isinstance(placements,list) or not 1<=len(placements)<=100000:raise ValueError('placement limit')
    # Import only native-format review artifacts with exact source file identity.
    inputs={};graphs={};receipt_owner={};files={'layout.json':layout_sha,'models/lakstin_village_v3.glb':scene_sha}
    for f,h in hashes.items():
        if Path(f).name!=f or not f.endswith('.glb'):raise ValueError('invalid Areasona input filename')
        check_hash(h);require_hash(root,'inputs/'+f,h);files['inputs/'+f]=h
        a=receipt(ledger,input_receipts[f],p,s);m=verify_manifest(a['metadata']['handoff'])
        if m['files'][m['geometry']]!=h:raise ValueError('input receipt hash mismatch: '+f)
        if m['owner'] not in ('Buildsona','Vegasona','Terrasona'):raise ValueError('unsupported Areasona V3 input owner')
        inputs[f]=a['id'];receipt_owner[f]=m['owner'];graphs[f]=glb(root/'inputs'/f)
    scene=glb(sp);UP=trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]);INV=np.linalg.inv(UP)
    ids=set();normalized=[];used=set();checks=0
    for row in placements:
        ident=name(row['id']);asset=name(row['asset']);f=asset+'.glb';pos=row['position_m'];yaw=row['yaw_deg'];scale=row['scale'];category=name(row['category'])
        if ident in ids or f not in inputs or ident not in scene.graph.nodes:raise ValueError('unknown or duplicate placement')
        if not isinstance(pos,list) or len(pos)!=3 or not all(type(v) in (int,float) and math.isfinite(v) for v in pos+[yaw,scale]) or scale<=0:raise ValueError('invalid placement transform')
        mat=trimesh.transformations.rotation_matrix(math.radians(yaw),[0,0,1]);mat[:3,:3]*=scale;mat[:3,3]=pos
        actual=scene.graph.get(ident)[0]
        if not np.allclose(actual,UP@mat@INV,atol=1e-4,rtol=0):raise ValueError('scene root transform mismatch: '+ident)
        src=graphs[f]
        for node in src.graph.nodes_geometry:
            dst=ident+'::'+node
            if dst not in scene.graph.nodes:raise ValueError('missing exported geometry node: '+dst)
            sm,sg=src.graph.get(node);dm,dg=scene.graph.get(dst)
            if not np.allclose(dm,UP@mat@INV@sm,atol=1e-4,rtol=0):raise ValueError('geometry transform mismatch: '+dst)
            if category=='building' or receipt_owner[f]=='Buildsona':
                a,b=src.geometry[sg],scene.geometry[dg]
                if a.vertices.shape!=b.vertices.shape or a.faces.shape!=b.faces.shape or not np.allclose(a.vertices,b.vertices,atol=1e-6,rtol=0) or not np.array_equal(a.faces,b.faces):raise ValueError('building mesh changed: '+dst)
            checks+=1
        ids.add(ident);used.add(f);normalized.append({'id':ident,'asset_id':inputs[f],'native_asset':asset,'category':category,'xyz_m':pos,'yaw_deg':yaw,'scale':scale})
    meta={'scope':[p,s],'schema':'uss.areasona.review/1','coordinate_system':'Z-up metres','export_coordinates':'Y-up GLB metres','instances':normalized,'input_receipts':inputs,'unplaced_library_inputs':sorted(set(inputs)-used),'source_checkout':source,'source_origin':'operator-attested','layout_sha256':layout_sha,'scene_sha256':scene_sha,'geometry_node_checks':checks,'limitations':['environment-only import; terrain may be graded by Areasona','unlisted generated scene geometry not independently qualified','no rig, collision, traversal, texture fidelity or cinematic qualification']}
    result=ledger.register({'owner':'Areasona','kind':'native_scene_review','source_revision':commit,'root':str(root),'files':files,'metadata':meta,'dependencies':sorted(set(inputs.values()))})
    ledger.event('V7_AREA_REVIEW',{'id':result['id'],'placements':len(ids),'geometry_node_checks':checks});return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('config',type=Path);ap.add_argument('--ledger',type=Path,required=True);ap.add_argument('--report',type=Path,required=True);ap.add_argument('--execute',action='store_true');args=ap.parse_args()
    c=read_json(args.config);p,s=c['production'],c['scene'];name(p);name(s)
    if args.report.exists():raise SystemExit('report already exists')
    report={'classification':'local review intake; no generation','production_approved':False,'executed':False,'gaps':[]}
    l=None
    try:
        prepared={}
        for key,entry in c['inputs'].items():
            m=legacy_buildsona(entry['root'],entry['manifest'],entry['manifest_sha256'],entry.get('commit',BUILD_PIN),entry.get('lod_index',0)) if entry.get('format')=='buildsona-rc2' else verify_manifest(read_json(entry['manifest']))
            for f,h in m['files'].items():require_hash(entry['root'],f,h)
            if entry.get('checkout'):verify_checkout(entry['checkout'],m['commit'])
            prepared[key]=(entry,m)
        report['planned_inputs']={k:{'owner':m['owner'],'entity':m['entity'],'commit':m['commit'],'digest':digest(m)} for k,(e,m) in prepared.items()}
        area=c['areasona'];require_hash(area['root'],'layout.json',area['layout_sha256']);require_hash(area['root'],'models/lakstin_village_v3.glb',area['scene_sha256'])
        if args.execute:
            args.ledger.parent.mkdir(parents=True,exist_ok=True);l=Ledger(args.ledger);receipts={k:intake(l,e['root'],m,p,s,checkout=e.get('checkout'))['id'] for k,(e,m) in prepared.items()}
            scene=area_review(l,area['root'],p,s,layout_sha=area['layout_sha256'],scene_sha=area['scene_sha256'],input_receipts=receipts,checkout=area.get('checkout'))
            report.update(executed=True,scene_receipt=scene,trace=l.trace())
    except Exception as exc:report['gaps'].append(str(exc))
    finally:
        if l:l.db.close()
    args.report.parent.mkdir(parents=True,exist_ok=True)
    with args.report.open('x') as f:json.dump(report,f,indent=2)
    return 2 if report['gaps'] else 0
if __name__=='__main__':raise SystemExit(main())
