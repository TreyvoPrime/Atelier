"""USS V2 static collaboration: inspect real geometry, exchange constraints, repair route choices.
No dynamic locomotion, canonical promotion, or arbitrary executable requests.
"""
from dataclasses import dataclass, asdict
from pathlib import Path
import math, json, time, re
from .core import Bus, Manifest, Ledger, digest, file_hash, require_hash, safe_path

LIMIT=32

def finite(x): return type(x) in (int,float) and math.isfinite(x)
def positive(x): return finite(x) and x>0

def payload(m, required, optional=()):
    p={k:v for k,v in m.payload.items() if k!='_context'}
    if not set(required)<=set(p) or set(p)-set(required)-set(optional): raise ValueError('capability payload fields')
    return p

def geometry(path, convention):
    """Evaluated static scene geometry, not skinned animation or exact collision."""
    import trimesh, numpy as np
    path=Path(path)
    if path.suffix.lower() not in {'.glb','.ply'}: raise ValueError('unsupported mesh format')
    if path.stat().st_size>256*1024*1024: raise ValueError('mesh byte budget exceeded')
    s=trimesh.load(path,force='scene',process=False)
    if not s.geometry or not len(s.graph.nodes_geometry): raise ValueError('empty mesh')
    lo=np.full(3,np.inf);hi=np.full(3,-np.inf); tris=0
    if convention not in {'Y-up GLB','Z-up PLY'}: raise ValueError('unknown coordinates')
    for node in s.graph.nodes_geometry:
        matrix,name=s.graph.get(node); mesh=s.geometry[name]
        if not isinstance(mesh,trimesh.Trimesh) or not len(mesh.faces): raise ValueError('nontriangle/empty geometry')
        if not np.isfinite(mesh.vertices).all() or not np.isfinite(matrix).all(): raise ValueError('nonfinite mesh')
        if mesh.faces.min()<0 or mesh.faces.max()>=len(mesh.vertices): raise ValueError('bad index')
        v=trimesh.transform_points(mesh.vertices,matrix)
        if convention=='Y-up GLB': v=v[:,[0,2,1]]*np.array([1,-1,1])
        if not np.isfinite(v).all(): raise ValueError('nonfinite transformed geometry')
        lo=np.minimum(lo,v.min(0));hi=np.maximum(hi,v.max(0));tris+=len(mesh.faces)
    if not np.all(hi>lo): raise ValueError('degenerate bounds')
    return {'bounds_m':[lo.tolist(),hi.tolist()],'size_m':(hi-lo).tolist(),'triangles_expanded':tris,'units':'m','normalization':'x,-z,y' if convention=='Y-up GLB' else 'identity','method':'static transformed mesh bounds','source_sha256':file_hash(path)}


def contract(ledger, asset_id, filename, convention, expected_owner):
    a=ledger.asset(asset_id)
    if a['owner']!=expected_owner or filename not in a['files']: raise ValueError('asset owner/file mismatch')
    # Recursive revalidation with bounded dependency traversal.
    visited=set(); pending=list(a.get('dependencies',[]))
    while pending:
        x=pending.pop()
        if x in visited: continue
        if len(visited)>=256: raise ValueError('dependency validation budget')
        visited.add(x); pending.extend(ledger.asset(x).get('dependencies',[]))
    path=require_hash(a['root'],filename,a['files'][filename]); g=geometry(path,convention)
    if g['source_sha256']!=a['files'][filename]: raise ValueError('geometry changed during inspection')
    return {'schema':'uss.asset/2','receipt_id':asset_id,'owner':a['owner'],'source_revision':a.get('source_revision'),'dependencies':a.get('dependencies',[]),'geometry':g,'native_metadata':a.get('metadata',{}),'production_approved':False}


def clearances(rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=LIMIT: raise ValueError('door list budget')
    ids=set(); out=[]
    for d in rows:
        i=d.get('id')
        if not isinstance(i,str) or not i or i in ids: raise ValueError('invalid doorway ID')
        w,h=d.get('clear_frame_width'),d.get('clear_frame_height')
        if not positive(w) or not positive(h): raise ValueError('door dimensions')
        ids.add(i);out.append({'id':i,'clear_frame_width':w,'clear_frame_height':h})
    return out


def check(size, door, margin):
    if len(size)!=3 or not all(positive(x) for x in size) or not finite(margin) or not 0<=margin<=1: raise ValueError('invalid envelope or margin')
    # Conservative yaw-independent rectangular bound. Not swept volume/navmesh.
    width=math.hypot(size[0],size[1])+2*margin; height=size[2]+margin
    w=door['clear_frame_width']-width; h=door['clear_frame_height']-height
    return {'door_id':door['id'],'width_slack_m':w,'height_slack_m':h,'fits':min(w,h)>=0,'required_width_m':width,'required_height_m':height,'method':'conservative static envelope against authored opening; motion unverified'}


def register_collaboration(bus):
    """Additional trusted handlers over V1 receipts. No generator claims."""
    def spatial(m,b):
        p=payload(m,('asset_id',));a=b.ledger.asset(p['asset_id'])
        if a['owner']!='Buildsona':raise ValueError('wrong environment owner')
        return {'asset_id':a['id'],'doors':clearances(a['metadata']['doors']),'source_revision':a.get('source_revision')}
    def envelope(m,b):
        p=payload(m,('asset_id','filename')); c=contract(b.ledger,p['asset_id'],p['filename'],'Z-up PLY','Fursona')
        return {'asset_id':c['receipt_id'],'size_m':c['geometry']['size_m'],'geometry':c['geometry']}
    def propose(m,b):
        p=payload(m,('environment','creature','filename','preferred_door','margin_m','allow_alternate_door','max_proposals'))
        if type(p['max_proposals'])!=int or not 1<=p['max_proposals']<=LIMIT or type(p['allow_alternate_door'])!=bool:raise ValueError('proposal budget/permission')
        env=b.assist(m,'v2.environment.clearances',{'asset_id':p['environment']})
        fur=b.assist(m,'v2.creature.envelope',{'asset_id':p['creature'],'filename':p['filename']})
        # Direct cross-department response: Buildsona evaluates Fursona's measured requirements.
        proposals=b.assist(m,'v2.environment.propose',{'asset_id':env['asset_id'],'size_m':fur['size_m'],'margin_m':p['margin_m'],'preferred_door':p['preferred_door'],'max_proposals':p['max_proposals']})
        base=proposals['baseline']; alternatives=proposals['alternatives']
        conflict={'category':'spatial_envelope','measured':True,'assets':[env['asset_id'],fur['asset_id']],'baseline':base,'limitations':'authored opening; no swept motion or exact intersection'}
        if not base['fits']:b.ledger.event('CONFLICT',conflict)
        eligible=[x for x in alternatives if x['fits'] and (p['allow_alternate_door'] or x['door_id']==base['door_id'])]
        for x in alternatives:b.ledger.event('PROPOSAL',{'proposal':x,'eligible':x in eligible})
        chosen=base if base['fits'] else (max(eligible,key=lambda x:(min(x['width_slack_m'],x['height_slack_m']),x['door_id'])) if eligible else None)
        if not chosen:
            b.ledger.event('ESCALATION',conflict);return {'status':'unresolved','conflict':conflict,'alternatives':alternatives,'production_approved':False}
        # Re-read verified dependencies and remeasure before issuing a review-only route revision.
        current=b.assist(m,'v2.creature.envelope',{'asset_id':p['creature'],'filename':p['filename']})
        doors=b.assist(m,'v2.environment.clearances',{'asset_id':p['environment']})
        door=next(d for d in doors['doors'] if d['id']==chosen['door_id']); verified=check(current['size_m'],door,p['margin_m'])
        if verified!=chosen or not verified['fits']:raise ValueError('repair revalidation failed')
        revision={'schema':'uss.route/1','environment':env['asset_id'],'creature':fur['asset_id'],'original_door':base['door_id'],'candidate_door':verified['door_id'],'measurement':verified,'production_approved':False}
        revision['revision']=digest(revision);b.ledger.event('REPAIR_VALIDATED' if not base['fits'] else 'VALIDATION_RESULT',revision)
        return {'status':'corrected_static_route' if not base['fits'] else 'compatible_static_route','before':base,'after':verified,'revision':revision,'alternatives':alternatives,'production_approved':False}
    def propose_doors(m,b):
        p=payload(m,('asset_id','size_m','margin_m','preferred_door','max_proposals'))
        a=b.ledger.asset(p['asset_id']);
        if a['owner']!='Buildsona' or type(p['max_proposals'])!=int or not 1<=p['max_proposals']<=LIMIT:raise ValueError('environment proposal request')
        rows=clearances(a['metadata']['doors']); baseline=next((x for x in rows if x['id']==p['preferred_door']),None)
        if baseline is None: raise ValueError('unknown preferred doorway')
        ordered=[baseline]+[x for x in rows if x!=baseline]
        return {'baseline':check(p['size_m'],baseline,p['margin_m']),'alternatives':[check(p['size_m'],x,p['margin_m']) for x in ordered[:p['max_proposals']]]}
    def spec(m,b):
        p=payload(m,('character','dressed'))
        a=b.ledger.asset(p['character']);w=b.ledger.asset(p['dressed'])
        if a['owner']!='Persona' or w['owner']!='Wardrobe' or a['id'] not in w.get('dependencies',[]):raise ValueError('character dependency mismatch')
        if a['metadata']['spec_digest']!=w['metadata']['spec_digest']:raise ValueError('recipe mismatch')
        cg=contract(b.ledger,a['id'],'character.glb','Y-up GLB','Persona');wg=contract(b.ledger,w['id'],'character.glb','Y-up GLB','Wardrobe')
        return {'character':a['id'],'dressed_actor':w['id'],'same_recipe':True,'character_geometry':cg['geometry'],'dressed_geometry':wg['geometry'],'wardrobe_report':w['metadata'].get('report',{}),'limitations':'same recipe and static bounds only; rig, fit and motion unverified','production_approved':False}
    def review(m,b):
        p=payload(m,('character','dressed')); return b.assist(m,'v2.persona.review_dressed',p)
    for name,handlers in [('Buildsona.review',{'v2.environment.clearances':spatial,'v2.environment.propose':propose_doors}),('Fursona.review',{'v2.creature.envelope':envelope}),('USS.collaboration',{'v2.route.negotiate':propose}),('Persona.review',{'v2.persona.review_dressed':spec}),('Wardrobe.review',{'v2.wardrobe.review':review})]:
        bus.register(Manifest(name,'2',tuple(handlers),'trusted static review adapter'),handlers)


def write_report(path, data):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as f:json.dump(data,f,indent=2,allow_nan=False)
