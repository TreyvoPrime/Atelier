"""DraftWire: CPU structural sketches and conservative mesh audits on a pinned stage.

Run in the existing Atelier bpy environment. Never saves or renders the stage.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import cos, radians, isfinite
from pathlib import Path
from time import perf_counter
from studio.draftwire import Bounds, candidates, contact_state, clip_segment, fit_projector, svg


COLORS = {'contact':'#72e5a0','floating':'#ff5f64','penetrating':'#ffe173',
          'unresolved':'#ffae66','surface_candidate':'#ff666b','bounds_candidate':'#ffae66',
          'clearance_candidate':'#ffae66'}
GEOMETRY = {'MESH','CURVE','SURFACE','FONT','META'}


def file_hash(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def mesh_snapshot(graph, excluded, limits):
    """Capture world-space evaluated vertices, feature adjacency and triangles."""
    result={}; skipped=[]; counts=dict(vertices=0,edges=0,triangles=0,objects=0)
    for inst in graph.object_instances:
        obj=inst.object
        if obj.type in {'LIGHT','CAMERA','EMPTY','ARMATURE','SPEAKER','LIGHT_PROBE','LATTICE'}:
            continue
        name=obj.original.name
        if inst.is_instance:
            name += '@'+(inst.parent.original.name if inst.parent else '-')+':' + '.'.join(map(str,inst.persistent_id))
        if name in excluded or (not inst.is_instance and obj.hide_render):
            skipped.append({'object':name,'reason':'explicit exclusion' if name in excluded else 'hide_render'})
            continue
        if obj.type not in GEOMETRY:
            skipped.append({'object':name,'reason':'unsupported geometry '+obj.type}); continue
        if name in result: raise ValueError('Ambiguous evaluated instance: '+name)
        mat=inst.matrix_world.copy()
        mesh=obj.to_mesh()
        if mesh is None:
            skipped.append({'object':name,'reason':'no evaluated mesh'}); continue
        try:
            mesh.calc_loop_triangles()
            for key,amount in [('vertices',len(mesh.vertices)),('edges',len(mesh.edges)),
                               ('triangles',len(mesh.loop_triangles)),('objects',1)]:
                counts[key]+=amount
                if counts[key]>limits[key]: raise ValueError(key+' budget exceeded; audit a smaller region')
            if not mesh.vertices:
                skipped.append({'object':name,'reason':'empty evaluated mesh'}); continue
            vertices=[mat @ v.co for v in mesh.vertices]
            normals=mat.to_3x3().inverted_safe().transposed()
            adjacency=defaultdict(list)
            for poly in mesh.polygons:
                n=(normals @ poly.normal).normalized()
                for key in poly.edge_keys: adjacency[tuple(sorted(key))].append(n)
            edges=[]
            for e in mesh.edges:
                a,b=e.vertices
                ns=adjacency[tuple(sorted((a,b)))]
                edges.append((a,b,ns))
            triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
            result[name]={'vertices':vertices,'edges':edges,'triangles':triangles,
                          'matrix':mat,'bounds':Bounds.of(vertices)}
        finally: obj.to_mesh_clear()
    if not result: raise ValueError('No supported geometry in evaluated view layer')
    unknown=set(excluded)-{x['object'] for x in skipped}
    if unknown: raise ValueError('Excluded objects not present: '+repr(sorted(unknown)))
    return result,skipped,counts


def validate_rules(rules, names):
    if not isinstance(rules,dict) or set(rules)-{'exclude','allow_pairs','contacts','clearances'}:
        raise ValueError('Unknown DraftWire rule')
    def pair(p):
        if not isinstance(p,list) or len(p)!=2 or p[0]==p[1] or any(n not in names for n in p):
            raise ValueError('Expected two distinct audited object names: '+repr(p))
        return tuple(sorted(p))
    allowed={pair(p) for p in rules.get('allow_pairs',[])}
    for c in rules.get('contacts',[]):
        if set(c)-{'object','supports','anchors','tolerance','search'} or c.get('object') not in names:
            raise ValueError('Invalid contact rule: '+repr(c))
        supports=c.get('supports',[])
        if not supports or len(supports)>32 or any(n not in names or n==c['object'] for n in supports):
            raise ValueError('Contact requires explicit distinct support geometry')
        anchors=c.get('anchors')
        if anchors is not None and (not 1<=len(anchors)<=32 or any(len(a)!=3 or not all(isfinite(x) for x in a) for a in anchors)):
            raise ValueError('Expected 1–32 finite object-local XYZ anchors')
        tol,search=c.get('tolerance',.02),c.get('search',1.)
        if not isfinite(tol) or not isfinite(search) or not 0<=tol<search<=1000:
            raise ValueError('Invalid contact tolerance/search')
    for c in rules.get('clearances',[]):
        if set(c)!={'pair','minimum'}: raise ValueError('Invalid clearance rule')
        pair(c['pair'])
        if not isfinite(c['minimum']) or c['minimum']<=0: raise ValueError('Invalid minimum clearance')
    return allowed


def audit(meshes,rules,*,tolerance,pair_budget,narrow_budget,triangle_product):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    allowed=validate_rules(rules,set(meshes))
    bounds={n:g['bounds'] for n,g in meshes.items()}
    pairs,checks=candidates(bounds,tolerance,pair_budget)
    if len(pairs)>narrow_budget: raise ValueError('Candidate budget exceeded; audit a smaller region')
    cache={}
    def bvh(name):
        if name not in cache:
            g=meshes[name]
            cache[name]=BVHTree.FromPolygons(g['vertices'],g['triangles'],all_triangles=True) if g['triangles'] else None
        return cache[name]
    collisions=[]; allowed_count=0
    for a,b in pairs:
        if (a,b) in allowed: allowed_count+=1; continue
        ga,gb=meshes[a],meshes[b]
        if not ga['triangles'] or not gb['triangles'] or len(ga['triangles'])*len(gb['triangles'])>triangle_product:
            count=None
        else:
            count=len(bvh(a).overlap(bvh(b)))
        collisions.append({'pair':[a,b],'status':'surface_candidate' if count else 'bounds_candidate',
                           'triangle_pairs':count,'bounds_overlap':bounds[a].overlap(bounds[b]),
                           'note':'Not a certified penetration; containment, touching and permitted joins need review.'})
    contacts=[]
    for c in rules.get('contacts',[]):
        name=c['object']; g=meshes[name]; tol=c.get('tolerance',.02); search=c.get('search',1.)
        # Explicit anchors are best. Automatic low-vertex probes are observations only.
        if 'anchors' in c and c['anchors'] is not None:
            anchors=[g['matrix'] @ Vector(a) for a in c['anchors']]; mode='authored'
        else:
            low=g['bounds'].lo[2]
            points=sorted((v for v in g['vertices'] if v.z<=low+tol),key=lambda v:(v.x,v.y,v.z))
            anchors=[points[round(i*(len(points)-1)/max(1,min(9,len(points))-1))] for i in range(min(9,len(points)))]
            mode='automatic_low_vertices'
        for p in anchors:
            hits=[]
            for support in c['supports']:
                tree=bvh(support)
                if tree is None: continue
                location,normal,idx,distance=tree.ray_cast(p+Vector((0,0,search)),Vector((0,0,-1)),2*search)
                if location is not None: hits.append((abs(p.z-location.z),p.z-location.z,support))
            nearest=min(hits) if hits else None
            gap=nearest[1] if nearest else None
            contacts.append({'object':name,'mode':mode,'point':tuple(p),'gap':gap,
                             'support':nearest[2] if nearest else None,'status':contact_state(gap,tol)})
    clearances=[]
    for c in rules.get('clearances',[]):
        a,b=c['pair']; d=bounds[a].distance(bounds[b])
        clearances.append({'pair':[a,b],'minimum':c['minimum'],'lower_bound':d,
                           'status':'clearance_proven_by_bounds' if d>=c['minimum'] else 'clearance_candidate'})
    return {'collisions':collisions,'contacts':contacts,'clearances':clearances,
            'allowed_candidate_count':allowed_count,'broad_phase_checks':checks,
            'candidate_count':len(pairs),'collision_scope':'positive-volume AABB candidates only; zero-thickness surfaces and sub-tolerance overlaps not covered'}


def draw_view(meshes,project,direction,width,height,report,out,name,all_edges=False):
    from mathutils import Vector
    severity={}; marks=[]; visible=set()
    rank={'contact':0,'clearance_candidate':1,'bounds_candidate':1,'unresolved':1,
          'penetrating':2,'floating':3,'surface_candidate':3}
    def flag(obj,status):
        if obj not in severity or rank[status]>rank[severity[obj]]: severity[obj]=status
    for c in report['collisions']:
        for n in c['pair']: flag(n,c['status'])
    for c in report['clearances']:
        if c['status']=='clearance_candidate':
            for n in c['pair']: flag(n,c['status'])
    for c in report['contacts']:
        flag(c['object'],c['status'])
        p=project(Vector(c['point'])); pt=clip_segment(p,p)
        if pt: marks.append((c['object']+' '+c['status'],COLORS[c['status']],pt[0]))
    lines=[]; colored=[]; total=0
    cutoff=cos(radians(30))
    for obj,g in sorted(meshes.items()):
        verts=g['vertices']; projected=[project(v) for v in verts]; segments=[]
        for a,b,ns in g['edges']:
            keep=all_edges or len(ns)!=2
            if not keep:
                n,m=ns; view=direction((verts[a]+verts[b])*.5)
                keep=n.dot(m)<cutoff or (n.dot(view)>0)!=(m.dot(view)>0)
            if keep:
                s=clip_segment(projected[a],projected[b])
                if s: segments.append(s)
        if segments:
            visible.add(obj); total+=len(segments)
            lines.append((obj,'white',segments))
            colored.append((obj,COLORS.get(severity.get(obj),'white'),segments))
    for suffix,data,points in [('sketch',lines,[]),('audit',colored,marks)]:
        (out/(name+'-'+suffix+'.svg')).write_text(svg(width,height,data,points),encoding='utf-8')
    return {'view':name,'line_count':total,'objects_with_projected_lines':sorted(visible),
            'visibility_scope':'in-frustum projected edges only; occlusion not evaluated'}


def review_frame(scene,graph,rules,out,opts,extension=None):
    from mathutils import Vector
    t=perf_counter()
    meshes,skipped,counts=mesh_snapshot(graph,set(rules.get('exclude',[])),
        {'vertices':opts.max_vertices,'edges':opts.max_edges,'triangles':opts.max_triangles,'objects':opts.max_objects})
    extracted=perf_counter()
    report=audit(meshes,rules,tolerance=opts.tolerance,pair_budget=opts.pair_budget,
                 narrow_budget=opts.narrow_budget,triangle_product=opts.triangle_product)
    audited=perf_counter()
    bounds={n:g['bounds'] for n,g in meshes.items()}
    width,height=opts.width,opts.height
    views=[]
    for name,axes,normal in [('top',(0,1),(0,0,1)),('elevation',(0,2),(0,-1,0))]:
        views.append(draw_view(meshes,fit_projector(bounds,axes,width,height),
                     lambda p,n=Vector(normal):n,width,height,report,out,name,opts.all_edges))
    camera=scene.camera
    if camera and camera.data.type in {'PERSP','ORTHO'}:
        cam=camera.evaluated_get(graph); r=scene.render
        # Preserve camera aspect incl. pixel aspect; output is capped at requested width/height.
        aspect=r.resolution_x*r.pixel_aspect_x/(r.resolution_y*r.pixel_aspect_y)
        w=min(width,max(1,round(height*aspect))); h=min(height,max(1,round(width/aspect)))
        proj=cam.calc_matrix_camera(graph,x=r.resolution_x,y=r.resolution_y,
                                    scale_x=r.pixel_aspect_x,scale_y=r.pixel_aspect_y) @ cam.matrix_world.inverted()
        direction=(lambda p:cam.matrix_world.translation-p) if cam.data.type=='PERSP' else (lambda p:cam.matrix_world.to_3x3() @ Vector((0,0,1)))
        views.append(draw_view(meshes,lambda p:tuple(proj @ p.to_4d()),direction,w,h,report,out,'camera',opts.all_edges))
    report.update({'frame':scene.frame_current,'mesh_counts':counts,'excluded_or_unsupported':skipped,
                   'views':views,'objects':{n:{'min':b.lo,'max':b.hi} for n,b in bounds.items()},
                   'seconds':{'extract':extracted-t,'audit':audited-extracted,'draw':perf_counter()-audited},
                   'unit_system':scene.unit_settings.system,'scale_length':scene.unit_settings.scale_length,
                   'scope':'Review only: X-ray structural lines, sampled contacts, conservative collision and clearance candidates. No final-render approval.'})
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    result={'frame':scene.frame_current,'counts':counts,'collision_candidates':len(report['collisions']),
            'contact_problems':sum(c['status']!='contact' for c in report['contacts']),
            'clearance_candidates':sum(c['status']=='clearance_candidate' for c in report['clearances']),
            'unsupported':sum(s['reason'] not in {'explicit exclusion','hide_render'} for s in skipped),
            'seconds':perf_counter()-t}
    if extension is not None:
        result['structural']=extension(scene,meshes,rules,report,out,opts)
    return result


def main(extension=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage'); p.add_argument('--expected',required=True,help='SHA-256 of trusted local stage')
    p.add_argument('--out',required=True); p.add_argument('--rules'); p.add_argument('--frames',nargs='+',type=int,required=True)
    p.add_argument('--width',type=int,default=1280); p.add_argument('--height',type=int,default=720)
    if extension is not None: p.add_argument('--structure',required=True)
    p.add_argument('--all-edges',action='store_true'); p.add_argument('--tolerance',type=float,default=.001)
    for name,value in [('max-vertices',1000000),('max-edges',1500000),('max-triangles',2000000),
                       ('max-objects',5000),('pair-budget',200000),('narrow-budget',2000),('triangle-product',10000000)]:
        p.add_argument('--'+name,type=int,default=value)
    a=p.parse_args()
    if not 1<=len(a.frames)<=12 or len(set(a.frames))!=len(a.frames) or not 64<=min(a.width,a.height)<=max(a.width,a.height)<=4096:
        p.error('Use 1–12 distinct frames and a 64–4096px canvas')
    if any(getattr(a,n)<1 for n in ('max_vertices','max_edges','max_triangles','max_objects','pair_budget','narrow_budget','triangle_product')):
        p.error('All resource budgets must be positive')
    if not isfinite(a.tolerance) or a.tolerance<0: p.error('Invalid tolerance')
    stage=Path(a.stage).resolve(strict=True); expected=a.expected.lower()
    if file_hash(stage)!=expected: raise ValueError('Stage hash mismatch')
    rules=json.loads(Path(a.rules).read_text(encoding='utf-8')) if a.rules else {}
    if not isinstance(rules,dict) or not isinstance(rules.get('exclude',[]),list) or not all(isinstance(x,str) for x in rules.get('exclude',[])):
        raise ValueError('Invalid rules or exclusion list')
    if extension is not None:
        a.structure=json.loads(Path(a.structure).read_text(encoding='utf-8'))
    out=Path(a.out).resolve(); out.mkdir(parents=True,exist_ok=False)
    import bpy
    start=perf_counter()
    bpy.ops.wm.open_mainfile(filepath=str(stage),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    records=[]
    for frame in a.frames:
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        folder=out/f'frame-{frame:06d}'; folder.mkdir()
        records.append(review_frame(scene,bpy.context.evaluated_depsgraph_get(),rules,folder,a,extension=extension))
    if file_hash(stage)!=expected: raise RuntimeError('Source stage changed during review')
    receipt={'version':'atelier.draftwire/1','stage_sha256':expected,'rules':rules,'frames':records,
             'blender':bpy.app.version_string,'seconds':perf_counter()-start,'status':'review_required'}
    if extension is not None:
        receipt.update({'version':'atelier.draftwire/2','structure':a.structure})
    (out/'summary.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__': main()
