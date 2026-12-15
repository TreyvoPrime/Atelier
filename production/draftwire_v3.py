"""DraftWire V3: approval-pinned, reversible static grounding experiments."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from types import SimpleNamespace
from time import perf_counter
from studio.draftwire_v3 import digest,grounding,sweep_blockers,consistent_move,audit_issues,invalidation
from production.draftwire import mesh_snapshot,audit,file_hash,draw_view
from production.draftwire_v2 import analyze,keys,names
from studio.draftwire import fit_projector


LIMITS=dict(vertices=1000000,edges=1500000,triangles=2000000,objects=5000)
OPTS=SimpleNamespace(tolerance=.001,pair_budget=200000,narrow_budget=2000,triangle_product=10000000)


def write(path,data):
    with Path(path).open('x',encoding='utf-8') as f: json.dump(data,f,indent=2,allow_nan=False)


def policy_check(policy,known):
    keys(policy,('movable','supports'),('tolerance','max_drop'))
    movable=names(policy['movable'],known,64); supports=names(policy['supports'],known,128)
    if not movable or not supports or set(movable)&set(supports):
        raise ValueError('Declare disjoint movable props and candidate supports')
    t,d=policy.get('tolerance',.01),policy.get('max_drop',.25)
    if type(t) not in (int,float) or type(d) not in (int,float) or not .0001<=t<d<=.5:
        raise ValueError('Use .0001 <= tolerance < max_drop <= .5 world units')
    return t,d


def eligible(obj,scene,meshes):
    if obj is None or obj.type!='MESH' or obj.library or obj.data.library:
        return False
    if obj.name not in scene.objects or len(obj.users_scene)!=1 or obj.parent or obj.children:
        return False
    if obj.animation_data or obj.constraints or obj.modifiers or obj.rigid_body or obj.data.shape_keys:
        return False
    if getattr(obj.data,'animation_data',None) or obj.instance_type!='NONE':
        return False
    if any(n.startswith(obj.name+'@') or ('@'+obj.name+':') in n for n in meshes):
        return False
    return not obj.hide_render and not obj.hide_viewport


def snapshot(scene,frame,rules):
    import bpy
    scene.frame_set(frame); bpy.context.view_layer.update()
    m,skipped,counts=mesh_snapshot(bpy.context.evaluated_depsgraph_get(),set(rules.get('exclude',[])),LIMITS)
    return m,skipped,counts


def fingerprint(g):
    h=sha256()
    for v in g['vertices']: h.update(pack('<3d',*v))
    h.update(pack('<Q',len(g['vertices'])))
    for t in g['triangles']: h.update(pack('<3Q',*t))
    h.update(pack('<Q',len(g['triangles'])))
    for a,b,ns in g['edges']: h.update(pack('<2Q',a,b))
    for row in g['matrix']: h.update(pack('<4d',*row))
    return h.hexdigest()


def state_hash(meshes,skipped):
    return digest({'meshes':{n:fingerprint(g) for n,g in meshes.items()},'skipped':sorted(skipped,key=lambda x:x['object'])})


def footprint(g,tolerance):
    # Every distinct low vertex; no silent subsampling for a proposed repair.
    low=g['bounds'].lo[2]
    pts=sorted(set(tuple(v) for v in g['vertices'] if v.z<=low+tolerance/4))
    if not 3<=len(pts)<=64: return []
    a=pts[0]; b=max(pts,key=lambda p:(p[0]-a[0])**2+(p[1]-a[1])**2)
    if max(abs((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])) for p in pts)<tolerance**2:
        return []
    return pts


def discover(meshes,policy,name,t,d,cache):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    g=meshes[name]; points=footprint(g,t)
    if not points: return {'status':'unsupported_footprint'}
    probes=[]
    for coords in points:
        p=Vector(coords); hits=[]
        for n in sorted(policy['supports']):
            s=meshes[n]; b=s['bounds']
            if not (b.lo[0]-t<=p.x<=b.hi[0]+t and b.lo[1]-t<=p.y<=b.hi[1]+t and b.hi[2]>=p.z-d-t and b.lo[2]<=p.z+t):
                continue
            if n not in cache:
                cache[n]=BVHTree.FromPolygons(s['vertices'],s['triangles'],all_triangles=True) if s['triangles'] else None
            tree=cache[n]
            if tree is None: continue
            loc,normal,idx,dist=tree.ray_cast(p+Vector((0,0,t)),Vector((0,0,-1)),d+2*t)
            if loc is not None and normal.z>=.7: hits.append((n,float(p.z-loc.z)))
        probes.append(hits)
    result=grounding(probes,t,d)
    result['probes']=len(points)
    return result


def blockers(meshes,name,support,dz,t):
    g=meshes[name]
    return sweep_blockers(g['bounds'].lo,g['bounds'].hi,dz,
        {n:(m['bounds'].lo,m['bounds'].hi) for n,m in meshes.items() if n!=name},support,t)


def audits(meshes,rules,structure,frame):
    base=audit(meshes,rules,tolerance=OPTS.tolerance,pair_budget=OPTS.pair_budget,
               narrow_budget=OPTS.narrow_budget,triangle_product=OPTS.triangle_product)
    structural=analyze(meshes,structure,base,rules,OPTS,frame)
    return base,structural


def compile_plan(scene,frames,policy,rules,structure,source_sha):
    import bpy
    records=[]; observations={n:[] for n in policy['movable']}
    # Geometry snapshots and selected support relationships are pinned per frame.
    for frame in frames:
        meshes,skipped,counts=snapshot(scene,frame,rules)
        t,d=policy_check(policy,set(meshes))
        base,st=audits(meshes,rules,structure,frame)
        cache={}; discovered={}
        for n in sorted(policy['movable']):
            o=discover(meshes,policy,n,t,d,cache)
            if o['status']=='drop_candidate':
                hit=blockers(meshes,n,o['support'],o['dz'],t)
                if hit: o.update(status='blocked',blockers=hit)
                elif not eligible(bpy.data.objects.get(n),scene,meshes): o['status']='review_only_object'
                elif any(s['reason']!='hide_render' for s in skipped): o['status']='incomplete_geometry'
                elif bpy.data.libraries: o['status']='linked_libraries_review_only'
            discovered[n]=o; observations[n].append(o)
        records.append({'frame':frame,'geometry_sha256':state_hash(meshes,skipped),
                        'mesh_counts':counts,'observations':discovered,
                        'baseline_issue_signatures':sorted(audit_issues(base,st))})
    moves={}
    for n,obs in sorted(observations.items()):
        move=consistent_move(obs,t)
        if move is not None: moves[n]=move
    plan={'version':'atelier.draftwire/3','stage_sha256':source_sha,'blender':bpy.app.version_string,
          'frames':frames,'policy':policy,'rules':rules,'structure':structure,'records':records,'moves':moves,
          'status':'candidate_plan_only','scope':'One isolated static prop; sampled frames; human approval required.'}
    plan['approval_digest']=digest(plan)
    return plan


def draw(meshes,base,out):
    from mathutils import Vector
    bounds={n:g['bounds'] for n,g in meshes.items()}
    for label,axes,normal in [('top',(0,1),(0,0,1)),('elevation',(0,2),(0,-1,0))]:
        draw_view(meshes,fit_projector(bounds,axes,1280,720),lambda p,n=Vector(normal):n,1280,720,base,out,label)


def verify_translation(before,after,name,dz):
    if set(before)!=set(after): raise ValueError('Evaluated object inventory changed')
    for n in before:
        a,b=before[n],after[n]
        if n!=name:
            if fingerprint(a)!=fingerprint(b): raise ValueError('Another evaluated object changed: '+n)
        else:
            if a['triangles']!=b['triangles'] or len(a['vertices'])!=len(b['vertices']):
                raise ValueError('Target topology changed')
            if any(abs(float(q[i]-p[i])-(dz if i==2 else 0.))>1e-5 for p,q in zip(a['vertices'],b['vertices']) for i in range(3)):
                raise ValueError('Unexpected evaluated target deformation')


def apply_plan(scene,plan,name,out,stage):
    import bpy
    policy,rules,structure=plan['policy'],plan['rules'],plan['structure']
    move=plan['moves'][name]; support,dz=move['support'],move['dz']
    obj=bpy.data.objects.get(name)
    if obj is None or bpy.data.libraries or rules.get('exclude'): raise ValueError('Incomplete or linked stage cannot be repaired')
    original=obj.location.copy(); checks=[]
    try:
        for record in plan['records']:
            frame=record['frame']; obj.location=original
            before,skipped,_=snapshot(scene,frame,rules)
            t,d=policy_check(policy,set(before))
            if not eligible(obj,scene,before) or state_hash(before,skipped)!=record['geometry_sha256']:
                raise ValueError('Geometry or eligibility changed since planning')
            if blockers(before,name,support,dz,t): raise ValueError('Swept repair envelope is blocked')
            base,st=audits(before,rules,structure,frame)
            old=audit_issues(base,st)
            folder=out/f'frame-{frame:06d}'; folder.mkdir()
            bef=folder/'before'; bef.mkdir(); draw(before,base,bef)
            write(bef/'audit.json',{'base':base,'structure':st})
            obj.location.z=original.z+dz
            after,skipped_after,_=snapshot(scene,frame,rules)
            if skipped!=skipped_after: raise ValueError('Geometry coverage changed')
            verify_translation(before,after,name,dz)
            result=discover(after,policy,name,t,d,{})
            if result['status']!='contact' or result.get('support')!=support:
                raise ValueError('Repair did not achieve sampled support contact')
            newbase,newst=audits(after,rules,structure,frame)
            new=audit_issues(newbase,newst,[name,support])
            if new-old or any(name in c['pair'] for c in newbase['collisions']):
                raise ValueError('Repair introduces or changes an unresolved audit issue')
            aft=folder/'after'; aft.mkdir(); draw(after,newbase,aft)
            write(aft/'audit.json',{'base':newbase,'structure':newst,'discovery':result})
            checks.append({'frame':frame,'before_geometry':record['geometry_sha256'],
                           'after_geometry':state_hash(after,skipped_after),'contact':result,
                           'old_issue_count':len(old),'new_issue_count':len(new)})
        if file_hash(stage)!=plan['stage_sha256']: raise ValueError('Original source changed')
        # Restore first reviewed frame and persist only a separate candidate.
        obj.location.z=original.z+dz
        scene.frame_set(plan['frames'][0]); bpy.context.view_layer.update()
        candidate=out/'candidate.blend'
        result=bpy.ops.wm.save_as_mainfile(filepath=str(candidate),copy=True,relative_remap=True)
        if 'FINISHED' not in result or not candidate.is_file(): raise RuntimeError('Candidate save failed')
        if file_hash(stage)!=plan['stage_sha256']: raise RuntimeError('Original source changed')
        receipt=invalidation(structure.get('shots',[]),[name])
        receipt.update({'old_stage_sha256':plan['stage_sha256'],'new_stage_sha256':file_hash(candidate),
                        'plan_digest':plan['approval_digest'],'status':'candidate_review_required',
                        'validated_frames':plan['frames'],'checks':checks,'move':{'object':name,**move}})
        write(out/'invalidation.json',receipt)
        return receipt
    finally:
        obj.location=original
        bpy.context.view_layer.update()


def run(stage,expected,frames,policy,rules,structure,out,approve=None,object_name=None):
    import bpy
    start=perf_counter()
    stage=Path(stage).resolve(strict=True); out=Path(out).resolve()
    if file_hash(stage)!=expected: raise ValueError('Trusted stage hash mismatch')
    if not 1<=len(frames)<=12 or sorted(set(frames))!=list(frames): raise ValueError('Use 1–12 distinct ascending frames')
    if (approve is None)!=(object_name is None): raise ValueError('Apply requires both digest and object name')
    if not isinstance(policy,dict) or not isinstance(policy.get('movable'),list) or not isinstance(policy.get('supports'),list):
        raise ValueError('Invalid policy')
    out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.open_mainfile(filepath=str(stage),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    plan=compile_plan(scene,frames,policy,rules,structure,expected)
    if file_hash(stage)!=expected: raise ValueError('Original source changed during review')
    write(out/'plan.json',plan)
    if approve is None: return {'approval_digest':plan['approval_digest'],'moves':plan['moves'],'seconds':perf_counter()-start}
    if approve!=plan['approval_digest'] or object_name not in plan['moves']:
        raise ValueError('Plan digest or approved move mismatch')
    try:
        result=apply_plan(scene,plan,object_name,out,stage)
    except Exception as e:
        # Failed trials never retain a candidate that might be mistaken for valid.
        (out/'candidate.blend').unlink(missing_ok=True)
        write(out/'failure.json',{'status':'rejected','reason':str(e)})
        raise
    return {'status':result['status'],'candidate_sha256':result['new_stage_sha256'],
            'seconds':perf_counter()-start}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage'); p.add_argument('--expected',required=True)
    p.add_argument('--frames',nargs='+',type=int,required=True)
    p.add_argument('--policy',required=True); p.add_argument('--rules'); p.add_argument('--structure')
    p.add_argument('--out',required=True); p.add_argument('--approve'); p.add_argument('--object')
    a=p.parse_args()
    def read(path): return json.loads(Path(path).read_text(encoding='utf-8')) if path else {}
    print(json.dumps(run(a.stage,a.expected.lower(),a.frames,read(a.policy),read(a.rules),
                         read(a.structure),a.out,a.approve,a.object),indent=2))


if __name__=='__main__': main()
