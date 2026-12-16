"""DraftWire V2: declared structural connections, route audits and repair triage.

Extends the V1 read-only review. No geometry is moved or final rendering run.
"""
from collections import Counter
import json
from math import isfinite
from pathlib import Path
from time import perf_counter
import xml.etree.ElementTree as ET
from studio.draftwire import fit_projector,clip_segment
from studio.draftwire_v2 import (point,positive,relationship_graph,sample_path,
    swept_clearance,grade_path,impact,extra_pairs)


def keys(record, required, optional=()):
    if not isinstance(record,dict) or not set(required)<=set(record) or set(record)-set(required)-set(optional):
        raise ValueError('Invalid structural record: '+repr(record)[:300])


def names(value, known, limit=5000):
    if not isinstance(value,list) or len(value)>limit or any(not isinstance(n,str) or n not in known for n in value) or len(set(value))!=len(value):
        raise ValueError('Unknown or duplicate object name(s)')
    return value


def entries(value, limit):
    if not isinstance(value,list) or len(value)>limit: raise ValueError('Structural list budget exceeded')
    return value


def validate(spec, known):
    keys(spec,(),('roots','components','connections','routes','shots','near_intersections'))
    components=names(spec.get('components',[]),known)
    roots=names(spec.get('roots',[]),set(components))
    if components and not roots: raise ValueError('Declare structural roots')
    ids=set()
    def unique(r):
        n=r['id']
        if not isinstance(n,str) or not n or n in ids: raise ValueError('Invalid or duplicate record ID')
        ids.add(n)
    for c in entries(spec.get('connections',[]),2000):
        keys(c,('id','child','support','child_anchor','support_anchor'),('tolerance',))
        unique(c)
        names([c['child'],c['support']],set(components))
        point(c['child_anchor']); point(c['support_anchor']); positive(c.get('tolerance',.025),'connection tolerance')
    for r in entries(spec.get('routes',[]),32):
        keys(r,('id','points','supports','half_width','height'),('obstacles','ignore','sample_step','max_gap','max_step','max_grade','search'))
        unique(r)
        supports=names(r['supports'],known,32)
        if not supports: raise ValueError('Route needs declared support meshes')
        ignored=names(r.get('ignore',[]),known)
        if set(ignored)&set(supports): raise ValueError('Route support/ignore conflict')
        if 'obstacles' in r:
            obstacles=names(r['obstacles'],known)
            if set(obstacles)&(set(ignored)|set(supports)): raise ValueError('Conflicting obstacle role')
        for p in entries(r['points'],256): point(p)
        if len(r['points'])<2: raise ValueError('Route needs at least two points')
        for key,default in [('half_width',None),('height',None),('sample_step',.25),('max_gap',.1),('max_step',.25),('max_grade',.6),('search',.5)]:
            positive(r.get(key,default),key)
        if r.get('search',.5)<=r.get('max_gap',.1): raise ValueError('Search must exceed allowed gap')
    for s in entries(spec.get('shots',[]),1000):
        keys(s,('id','start','end'),('objects',))
        unique(s)
        if type(s['start']) is not int or type(s['end']) is not int or s['start']>s['end']:
            raise ValueError('Invalid shot frame range')
        if 'objects' in s: names(s['objects'],known)
    if type(spec.get('near_intersections',True)) is not bool: raise ValueError('Expected near_intersections boolean')
    return components,roots


def analyze(meshes,spec,base,rules,opts,frame):
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    components,roots=validate(spec,set(meshes))
    bounds={n:g['bounds'] for n,g in meshes.items()}; cache={}
    def bvh(n):
        if n not in cache:
            g=meshes[n]
            cache[n]=BVHTree.FromPolygons(g['vertices'],g['triangles'],all_triangles=True) if g['triangles'] else None
        return cache[n]
    def nearest(n,p):
        tree=bvh(n)
        return tree.find_nearest(p)[3] if tree is not None else None
    links=[]; suggestions=[]; affected=set()
    def advise(kind,objects,detail):
        objects=sorted(set(objects)); affected.update(objects)
        suggestions.append({'kind':kind,'objects':objects,'detail':detail,
                            'candidate_shots_at_sampled_frame':impact(spec.get('shots',[]),objects,frame)})
    for c in spec.get('connections',[]):
        a,b=c['child'],c['support']; tol=c.get('tolerance',.025)
        p=meshes[a]['matrix']@Vector(c['child_anchor']); q=meshes[b]['matrix']@Vector(c['support_anchor'])
        gap=(p-q).length; da,db=nearest(a,p),nearest(b,q)
        status='unresolved' if da is None or db is None else 'anchor_off_surface' if max(da,db)>tol else 'gap' if gap>tol else 'contact'
        links.append({'id':c['id'],'child':a,'support':b,'child_point':tuple(p),'support_point':tuple(q),
                      'anchor_gap':gap,'child_surface_distance':da,'support_surface_distance':db,'status':status})
        if status!='contact':
            advise('inspect_connection',[a,b],{'id':c['id'],'status':status,'gap':gap,
                'anchor_alignment_delta_world':tuple(q-p) if status=='gap' else None,
                'note':'Review local anchors and all attached geometry; not an automatic translation command.'})
    graph=relationship_graph(components,roots,links)
    for obj in graph['unrooted']: advise('inspect_unrooted_component',[obj],{'note':'No observed declared connection to root'})
    routes=[]
    for r in spec.get('routes',[]):
        support=set(r['supports']); ignored=set(r.get('ignore',[]))
        obstacles=set(r['obstacles']) if 'obstacles' in r else set(meshes)-support-ignored
        hits=swept_clearance(r['points'],{n:(bounds[n].lo,bounds[n].hi) for n in obstacles},
                             r['half_width'],r['height'],opts.pair_budget)
        search=r.get('search',.5)
        samples=[]
        for coords in sample_path(r['points'],r.get('sample_step',.25),1024):
            p=Vector(coords); found=[]
            for n in sorted(support):
                tree=bvh(n)
                if tree is None: continue
                loc,normal,idx,d=tree.ray_cast(p+Vector((0,0,search)),Vector((0,0,-1)),2*search)
                if loc is not None and abs(normal.z)>.1:
                    found.append((abs(loc.z-p.z),n,float(loc.z)))
            best=min(found) if found else None
            samples.append({'point':coords,'support_z':best[2] if best else None,'support':best[1] if best else None})
        issues=grade_path(samples,r.get('max_gap',.1),r.get('max_step',.25),r.get('max_grade',.6))
        if hits: advise('inspect_route_clearance',[h['object'] for h in hits],{'route':r['id'],'candidate_count':len(hits)})
        if issues: advise('inspect_route_support',support,{'route':r['id'],'issue_counts':dict(Counter(i['status'] for i in issues))})
        routes.append({'id':r['id'],'points':r['points'],'support_objects':sorted(support),
                       'obstacles_audited':sorted(obstacles),'ignored':sorted(ignored),'samples':samples,
                       'support_issues':issues,'clearance_candidates':hits,
                       'status':'review_required' if hits or issues else 'no_sampled_issue',
                       'scope':'Swept actor AABB vs obstacle bounds; centerline support samples only.'})
    planar=[]; allowed={tuple(sorted(p)) for p in rules.get('allow_pairs',[])}
    if spec.get('near_intersections',True):
        pairs=[p for p in extra_pairs(bounds,opts.tolerance,opts.pair_budget) if p not in allowed]
        if len(pairs)>opts.narrow_budget: raise ValueError('Near-pair budget exceeded; use smaller region or explicit exclusions')
        for a,b in pairs:
            ga,gb=meshes[a],meshes[b]; count=None
            if ga['triangles'] and gb['triangles'] and len(ga['triangles'])*len(gb['triangles'])<=opts.triangle_product:
                count=len(bvh(a).overlap(bvh(b)))
            status='unchecked' if count is None else 'surface_contact_or_intersection' if count else 'no_surface_pair_detected'
            planar.append({'pair':[a,b],'triangle_pairs':count,'status':status})
            if count is None or count:
                advise('inspect_planar_contact',[a,b],{'status':status,'note':'May be an intentional join; review before editing'})
    # Include V1 issues in the compact repair queue, even if not part of authored structural graph.
    for c in base['collisions']: advise('inspect_collision',c['pair'],{'status':c['status']})
    for c in base['contacts']:
        if c['status']!='contact': advise('inspect_support',[c['object']]+([c['support']] if c['support'] else []),{'status':c['status'],'gap':c['gap']})
    for c in base['clearances']:
        if c['status']=='clearance_candidate': advise('inspect_clearance',c['pair'],{'minimum':c['minimum'],'lower_bound':c['lower_bound']})
    return {'version':'atelier.draftwire/2','frame':frame,'connections':links,'structure':graph,'routes':routes,
            'near_intersections':planar,'repair_suggestions':suggestions,'affected_objects':sorted(affected),
            'candidate_shots_at_sampled_frame':impact(spec.get('shots',[]),affected,frame) if affected else [],
            'shot_scope':'Advisory map at the sampled frame only; missing dependency maps and unsampled frames require review.',
            'scope':'Declared structural contacts and conservative route/collision diagnostics; not physics certification or final approval.',
            'status':'review_required'}


def overlay(meshes,report,out,opts):
    """Add graph and path marks to the original top sketch (no raster render)."""
    ns='http://www.w3.org/2000/svg'
    ET.register_namespace('',ns)
    tree=ET.parse(out/'top-sketch.svg'); root=tree.getroot()
    w,h=opts.width,opts.height
    project=fit_projector({n:g['bounds'] for n,g in meshes.items()},(0,1),w,h)
    def xy(p): return ((p[0]+1)*w/2,(1-p[1])*h/2)
    def line(a,b,color,label,dashed=False):
        s=clip_segment(project(a),project(b))
        if s is None: return
        (x,y),(u,v)=map(xy,s)
        attr={'x1':str(x),'y1':str(y),'x2':str(u),'y2':str(v),'stroke':color,'stroke-width':'2.2'}
        if dashed: attr['stroke-dasharray']='5 3'
        e=ET.SubElement(root,'{'+ns+'}line',attr); ET.SubElement(e,'{'+ns+'}title').text=label
        # Vertical connections collapse in top view; a dot still identifies them.
        if abs(x-u)+abs(y-v)<1:
            e=ET.SubElement(root,'{'+ns+'}circle',{'cx':str(x),'cy':str(y),'r':'3','fill':color})
            ET.SubElement(e,'{'+ns+'}title').text=label
    for c in report['connections']:
        line(c['child_point'],c['support_point'],'#72e5a0' if c['status']=='contact' else '#ff666b',c['id'],True)
    for r in report['routes']:
        color='#72e5a0' if r['status']=='no_sampled_issue' else '#ffae66'
        for a,b in zip(r['points'],r['points'][1:]): line(a,b,color,r['id'])
        for hit in r['clearance_candidates']:
            line(hit['point'],hit['point'],'#ff666b',hit['object'])
        for issue in r['support_issues']:
            p=r['samples'][issue['sample']]['point']; line(p,p,'#ff666b',issue['status'])
    tree.write(out/'top-structure.svg',encoding='utf-8',xml_declaration=True)


def review(scene,meshes,rules,base,out,opts):
    t=perf_counter()
    report=analyze(meshes,opts.structure,base,rules,opts,scene.frame_current)
    overlay(meshes,report,out,opts)
    report['seconds']=perf_counter()-t
    (out/'structure-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    summary={'unrooted':len(report['structure']['unrooted']),
             'failed_connections':sum(c['status']!='contact' for c in report['connections']),
             'routes_needing_review':sum(r['status']=='review_required' for r in report['routes']),
             'repair_suggestions':len(report['repair_suggestions']),
             'candidate_shots_at_sampled_frame':report['candidate_shots_at_sampled_frame'],
             'seconds':report['seconds']}
    (out/'repair-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    return summary


if __name__=='__main__':
    from production.draftwire import main
    main(extension=review)
