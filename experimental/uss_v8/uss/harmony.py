"""USS V4 review slice: scoped styles and terrain-aware placement.
Uses trusted local receipts; no native generator or cinematic qualification claims.
"""
from dataclasses import asdict
import math
import numpy as np
from .core import Manifest, digest, require_hash, file_hash
from .collaboration import payload, contract, finite

MAX_PLANTS=256
MAX_TRIANGLES=50000

def point(p,n=2):
    if not isinstance(p,(list,tuple)) or len(p)!=n or not all(finite(x) for x in p): raise ValueError('invalid coordinates')
    return [float(x) for x in p]

def num(x,lo,hi):
    if not finite(x) or not lo<=x<=hi: raise ValueError('invalid numeric constraint')
    return float(x)

def rect(r):
    r=point(r,4)
    if not r[0]<r[2] or not r[1]<r[3]:raise ValueError('invalid footprint')
    return r

def intersects(p,r,radius):
    x,y=p; a,b,c,d=r
    return math.hypot(x-min(max(x,a),c),y-min(max(y,b),d))<=radius

def scoped_asset(m,b,asset_id,owner):
    a=b.ledger.asset(asset_id)
    if a['owner']!=owner or a.get('metadata',{}).get('scope')!=[m.production,m.scene]:raise ValueError('asset owner or production/scene scope mismatch')
    return a

def scope(production,scene):return 'harmony:'+digest([production,scene])

def set_style(ledger,production,scene,expected,style,actor='director'):
    if set(style)!={'name','palette','max_slope_deg','plant_ground_tolerance_m','foundation_tolerance_m'}:raise ValueError('style fields')
    if not isinstance(style['name'],str) or not style['name'].strip():raise ValueError('style name')
    import re
    palette=style['palette']
    if not isinstance(palette,list) or not 1<=len(palette)<=16 or not all(isinstance(x,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',x) for x in palette):raise ValueError('style palette')
    for k,hi in [('max_slope_deg',89),('plant_ground_tolerance_m',1),('foundation_tolerance_m',2)]:num(style[k],0,hi)
    return ledger.revise(scope(production,scene),expected,{'style':style},actor)

def get_style(m,b):
    rev,ctx=b.ledger.context(scope(m.production,m.scene))
    if not rev or 'style' not in ctx:raise ValueError('missing scoped style')
    return rev,ctx['style']

class Surface:
    def __init__(self,path):
        import trimesh
        s=trimesh.load(path,force='scene',process=False)
        tris=[];count=0
        for node in s.graph.nodes_geometry:
            matrix,n=s.graph.get(node);mesh=s.geometry[n]
            if not isinstance(mesh,trimesh.Trimesh):raise ValueError('nontriangle terrain')
            count+=len(mesh.faces)
            if count>MAX_TRIANGLES:raise ValueError('terrain triangle budget')
            v=trimesh.transform_points(mesh.vertices,matrix)
            if not np.isfinite(v).all() or not len(mesh.faces) or mesh.faces.min()<0 or mesh.faces.max()>=len(v):raise ValueError('invalid terrain mesh')
            tris.append(v[mesh.faces])
        if not tris:raise ValueError('empty terrain')
        self.t=np.concatenate(tris);self.a=self.t[:,0];self.u=self.t[:,1]-self.a;self.v=self.t[:,2]-self.a
        self.det=self.u[:,0]*self.v[:,1]-self.u[:,1]*self.v[:,0]
        if np.any(abs(self.det)<1e-12):raise ValueError('terrain must be a heightfield; vertical or degenerate projected face')
        normals=np.cross(self.u,self.v);self.slope=np.degrees(np.arctan2(np.linalg.norm(normals[:,:2],axis=1),abs(normals[:,2])))
    def sample(self,p):
        x,y=point(p);q=np.array([x,y])-self.a[:,:2]
        u=(q[:,0]*self.v[:,1]-q[:,1]*self.v[:,0])/self.det
        v=(self.u[:,0]*q[:,1]-self.u[:,1]*q[:,0])/self.det
        idx=np.flatnonzero((u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8))
        if not len(idx):return {'xy':[x,y],'supported':False,'reason':'outside terrain'}
        z=self.a[idx,2]+u[idx]*self.u[idx,2]+v[idx]*self.v[idx,2]
        if np.ptp(z)>1e-6:return {'xy':[x,y],'supported':False,'reason':'ambiguous overlapping surface'}
        return {'xy':[x,y],'supported':True,'height_m':float(z.mean()),'slope_deg':float(self.slope[idx].max())}

def register_harmony(bus):
    def sample(m,b):
        p=payload(m,('terrain','points'));a=scoped_asset(m,b,p['terrain'],'Terrasona')
        if not isinstance(p['points'],list) or not 1<=len(p['points'])<=2048:raise ValueError('sample budget')
        name=a['metadata']['mesh'];path=require_hash(a['root'],name,a['files'][name]);s=Surface(path)
        rows=[s.sample(x) for x in p['points']]
        if file_hash(path)!=a['files'][name]:raise ValueError('terrain changed during sample')
        return {'terrain':a['id'],'samples':rows,'method':'projected triangle interpolation; Z-up metres; static heightfield only'}
    def footprints(m,b):
        p=payload(m,('architecture',));a=scoped_asset(m,b,p['architecture'],'Buildsona');rows=a['metadata']['footprints']
        if not isinstance(rows,list) or not 1<=len(rows)<=64:raise ValueError('footprint count')
        ids=set();out=[]
        for row in rows:
            i=row['id'];r=rect(row['rect']);z=num(row['base_z'],-10000,10000)
            if not isinstance(i,str) or not i or i in ids:raise ValueError('footprint identity')
            ids.add(i);out.append({'id':i,'rect':r,'base_z':z})
        return {'architecture':a['id'],'footprints':out,'method':'authored axis-aligned footprint metadata, not extracted collision geometry'}
    def layout(m,b):
        p=payload(m,('vegetation',));a=scoped_asset(m,b,p['vegetation'],'Vegasona');rows=a['metadata']['plants']
        if not isinstance(rows,list) or not 1<=len(rows)<=MAX_PLANTS:raise ValueError('plant count')
        ids=set();out=[]
        for r in rows:
            i=r['id'];xyz=point(r['xyz'],3);radius=num(r['radius_m'],.01,5)
            if not isinstance(i,str) or not i or i in ids:raise ValueError('plant identity')
            ids.add(i);out.append({'id':i,'xyz':xyz,'radius_m':radius})
        return {'vegetation':a['id'],'plants':out,'method':'authored instance anchors and conservative footprint radii'}
    def harmony(m,b):
        p=payload(m,('terrain','architecture','vegetation','allow_repair','max_shift_m','roads'))
        if type(p['allow_repair'])!=bool:raise ValueError('repair permission')
        shift=num(p['max_shift_m'],0,10)
        if not isinstance(p['roads'],list) or len(p['roads'])>64:raise ValueError('road count')
        roads=[rect(r) for r in p['roads']];rev,style=get_style(m,b)
        buildings=b.assist(m,'v4.architecture.footprints',{'architecture':p['architecture']})['footprints']
        plants=b.assist(m,'v4.vegetation.layout',{'vegetation':p['vegetation']})['plants']
        exclusions=roads+[r['rect'] for r in buildings]
        # A 3x3 grid at each footprint is a diagnostic, not continuous terrain collision.
        coords=[]
        for r in buildings:
            a,c,d,e=r['rect'];coords.extend([[x,y] for x in (a,(a+d)/2,d) for y in (c,(c+e)/2,e)])
        samples=b.assist(m,'v4.terrain.sample',{'terrain':p['terrain'],'points':coords})['samples']
        foundations=[]
        for i,r in enumerate(buildings):
            rows=samples[i*9:i*9+9];ok=all(x['supported'] for x in rows)
            heights=[x['height_m'] for x in rows] if ok else []
            span=max(heights)-min(heights) if ok else None
            old=max(abs(r['base_z']-x) for x in heights) if ok else None
            z=(min(heights)+max(heights))/2 if ok and p['allow_repair'] and old>style['foundation_tolerance_m'] else r['base_z']
            after=max(abs(z-x) for x in heights) if ok else None
            good=ok and after<=style['foundation_tolerance_m']
            foundations.append({'id':r['id'],'before_error_m':old,'after_error_m':after,'candidate_base_z':z,'sampled_span_m':span,'status':'compatible' if good else 'unresolved','changed':z!=r['base_z']})
        # Generate only bounded deterministic placement candidates, preserving plant IDs.
        candidates=[]
        for plant in plants:
            x,y,z=plant['xyz'];opts=[[x,y]]
            if p['allow_repair'] and shift>0:
                opts += [[x+shift*rr*math.cos(i*math.pi/4),y+shift*rr*math.sin(i*math.pi/4)] for rr in (.5,1) for i in range(8)]
            candidates.append(opts)
        flat=[x for opts in candidates for x in opts];rows=[]
        for k in range(0,len(flat),2048):rows.extend(b.assist(m,'v4.terrain.sample',{'terrain':p['terrain'],'points':flat[k:k+2048]})['samples'])
        def feasible(s,rad,occupied):
            xy=s['xy'];return s['supported'] and s['slope_deg']<=style['max_slope_deg'] and not any(intersects(xy,r,rad) for r in exclusions) and not any(math.dist(xy,q)<rad+qr for q,qr in occupied)
        placed=[];out=[];offset=0
        for plant,opts in zip(plants,candidates):
            rs=rows[offset:offset+len(opts)];offset+=len(opts);base=rs[0];rad=plant['radius_m'];z=plant['xyz'][2]
            base_ok=feasible(base,rad,placed) and abs(z-base['height_m'])<=style['plant_ground_tolerance_m']
            selected=base if base_ok else next((s for s in rs if p['allow_repair'] and feasible(s,rad,placed)),None)
            xyz=plant['xyz'] if base_ok else ([*selected['xy'],selected['height_m']] if selected else None)
            if xyz is not None:placed.append((xyz[:2],rad))
            out.append({'id':plant['id'],'before_xyz':plant['xyz'],'candidate_xyz':xyz,'radius_m':rad,'before_valid':base_ok,'status':'compatible' if xyz is not None else 'unresolved','changed':xyz is not None and xyz!=plant['xyz']})
        # Recheck exact selected points against the terrain and constraints, not only proposals.
        valid=[x for x in out if x['candidate_xyz'] is not None]
        if valid:
            rechecked=b.assist(m,'v4.terrain.sample',{'terrain':p['terrain'],'points':[x['candidate_xyz'][:2] for x in valid]})['samples'];occupied=[]
            for x,s in zip(valid,rechecked):
                if not feasible(s,x['radius_m'],occupied) or abs(x['candidate_xyz'][2]-s['height_m'])>style['plant_ground_tolerance_m']:raise ValueError('placement revalidation failed')
                occupied.append((x['candidate_xyz'][:2],x['radius_m']))
        for aid,owner in [(p['terrain'],'Terrasona'),(p['architecture'],'Buildsona'),(p['vegetation'],'Vegasona')]:scoped_asset(m,b,aid,owner)
        if get_style(m,b)[0]!=rev:raise ValueError('style changed')
        result={'schema':'uss.harmony/1','scope':[m.production,m.scene],'style_revision':rev,'style_digest':digest(style),'assets':{k:p[k] for k in ('terrain','architecture','vegetation')},'roads':roads,'footprints':buildings,'foundations':foundations,'plants':out,'production_approved':False,'limitations':['sampled foundations only','authored vegetation radii and footprints','static heightfield; no native generation or render','candidate placements only; original assets unchanged']}
        result['status']='review_compatible' if all(x['status']=='compatible' for x in foundations+out) else 'unresolved'
        result['revision']=digest(result);b.ledger.event('HARMONY_REVIEW',result);return result
    for name,handlers in [('Terrasona.harmony_review',{'v4.terrain.sample':sample}),('Buildsona.harmony_review',{'v4.architecture.footprints':footprints}),('Vegasona.harmony_review',{'v4.vegetation.layout':layout}),('USS.harmony',{'v4.environment.harmony':harmony})]:bus.register(Manifest(name,'4-review',tuple(handlers),'review adapter; not native generator'),handlers)
