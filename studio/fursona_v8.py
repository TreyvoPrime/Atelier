"""V8 technical alpha: Unity contract, smooth skinning, review motion."""
import hashlib,json,math,time,re
from dataclasses import dataclass,asdict
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from studio import fursona_v7 as v7,fursona_v7_rig as rig,fursona_v6 as v6,fursona_v5 as v5
ELEMENTS={'shadow':(60,145,255),'fire':(255,100,30),'ice':(130,220,255),'lightning':(185,175,255),'nature':(90,220,130),'celestial':(255,223,140)}
MOTIONS={'black_wolf':('idle','head_turn','walk_review'),'phoenix':('idle','head_turn','flight_review')}
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
@dataclass(frozen=True)
class Genome:
    asset_id:str
    species:str
    seed:int=23
    scale:float=1.
    palette:tuple=(1.,1.,1.)
    element:str='shadow'
    owner_id:str|None=None
    def __post_init__(self):
        if not re.fullmatch(r'[a-z][a-z0-9_]{0,63}',self.asset_id) or self.species not in MOTIONS or self.element not in ELEMENTS:raise ValueError('recipe')
        if type(self.seed) is not int or not 0<=self.seed<2**32 or not .5<=self.scale<=2:raise ValueError('seed/scale')
        if len(self.palette)!=3 or any(not .5<=x<=1.5 for x in self.palette):raise ValueError('palette')
        object.__setattr__(self,'palette',tuple(self.palette))
    @property
    def key(self):return digest(asdict(self))
def edges(f):return np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
def refine(a,g):
    parts=[]
    for name,role,(v,f,c),anchor in a.parts:
        v=v.copy();c=c.astype(float)
        if role=='fur':
            q=np.asarray(anchor);v=q+(v-q)*.83;c=c*.90+[3,6,10]
        if role in ('primary','secondary','covert','tail','crest') and a.name=='phoenix':
            q=np.asarray(anchor);v[:,2]+=.035*np.sin(np.pi*np.clip(np.linalg.norm(v-q,axis=1)/.8,0,1));c=c*[1,1.04,.95]
        if role=='body' and a.name=='black_wolf':
            x,y,z=v.T;mask=np.exp(-((y-.28)/.47)**2-((z-1.12)/.37)**2);flow=.5+.5*np.cos(58*(z+.45*y+.12*abs(x)));c+=mask[:,None]*flow[:,None]*[9,12,18]
        parts.append((name,role,(v,f.copy(),np.uint8(np.clip(c*np.array(g.palette),0,255))),anchor))
    b=v7.Assembly(a.name,parts[0][2]);b.parts=parts;b.audit();return b
def build(g,baseline=None):return refine(v7.build(g.species,baseline),g)
def binding(a):
    bones=rig.skeleton(a.name);bv,bf,_=a.parts[0][2];ds=[]
    for b in bones:
        h=np.array(b['head']);d=np.array(b['tail'])-h;t=np.clip((bv-h)@d/(d@d),0,1);dist=np.linalg.norm(bv-h-t[:,None]*d,axis=1)
        if '.L' in b['name']:dist+=np.maximum(bv[:,0],0)*2.5
        if '.R' in b['name']:dist+=np.maximum(-bv[:,0],0)*2.5
        ds.append(dist)
    d=np.array(ds).T;w=np.exp(-(d-d.min(1,keepdims=True))/.15);w/=w.sum(1,keepdims=True)
    # Continuous spatial weights avoid jumps across tiny marching-cubes edges.
    tree=cKDTree(bv);rows=[w]
    for _,_,(v,_,_),anchor in a.parts[1:]:rows.append(np.broadcast_to(w[tree.query(anchor)[1]],(len(v),len(bones))).copy())
    full=np.concatenate(rows);full/=full.sum(1,keepdims=True);return bones,full
def pose(v,bones,w,angles):
    from scipy.spatial.transform import Rotation
    matrices={};result=np.zeros_like(v,dtype=float)
    for j,b in enumerate(bones):
        h=np.array(b['head']);r=Rotation.from_euler('xyz',angles.get(b['name'],[0,0,0]),degrees=True).as_matrix();t=h-r@h
        if b['parent'] is not None:
            pr,pt=matrices[b['parent']];r,t=pr@r,pr@t+pt
        matrices[b['name']]=(r,t);result+=(v@r.T+t)*w[:,j,None]
    return result
def motion(name,clip,phase,intensity=1.):
    if clip not in MOTIONS[name] or not np.isfinite(phase) or not 0<=intensity<=1:raise ValueError('motion')
    s=math.sin(2*math.pi*phase)*intensity
    if clip=='head_turn':return {'head':[0,0,12*s]}
    if clip=='idle':return {'neck':[2*s,0,0],'tail.0':[0,3*s,0]}
    if clip=='walk_review':return {f'{k}.{side}.0':[11*s*sign,0,0] for k,side,sign in [('front','L',1),('front','R',-1),('hind','L',-1),('hind','R',1)]}
    return {f'wing.{side}.{i}':[0,sign*18*s/(i+1),0] for side,sign in [('L',-1),('R',1)] for i in range(2)}
def stretch(v,f,p):
    e=edges(f);old=np.linalg.norm(v[e[:,0]]-v[e[:,1]],axis=1);r=np.linalg.norm(p[e[:,0]]-p[e[:,1]],axis=1)/np.maximum(old,1e-12);return {'max':float(r.max()),'p95':float(np.percentile(r,95)),'min':float(r.min())}
def aura(g,mesh,level,t=0.):
    fx=v5.spirit(g.species,mesh,level,t,seed=g.seed);fx['color']=ELEMENTS[g.element];fx['element']=g.element;fx['vertex_emission']=v5.emission(g.species,mesh[0],level).tolist();return fx
def population(gs,count=111):
    if not gs or not 1<=count<=10000:raise ValueError('population')
    start=time.perf_counter();rows=[]
    for i in range(count):
        g=gs[i%len(gs)];rng=np.random.default_rng(g.seed+i);rows.append(dict(id=f'creature_{i:03d}',asset_id=g.asset_id,recipe_digest=g.key,position_m=[(i%12)*6,(i//12)*6,0],scale=float(rng.uniform(.85,1.15))*g.scale,phase=float(rng.random()),owner_id=g.owner_id))
    return dict(instances=rows,unique_recipes=len({x['recipe_digest'] for x in rows}),plan_seconds=time.perf_counter()-start,status='placement_plan_only')
def lod(a,ratio=.65):
    if not .25<=ratio<=1:raise ValueError('LOD')
    b=v7.Assembly(a.name,a.parts[0][2]);b.parts=[]
    for name,role,(v,f,c),anchor in a.parts:
        if role=='body' and ratio<1:
            vv,ff=v6.reduce_mesh(v,f,int(len(f)*ratio));v6.checked(vv,ff);c=c[cKDTree(v).query(vv)[1]];v,f=vv,ff
        b.parts.append((name,role,(v,f,c),anchor))
    b.audit();return b
def bundle(g,a,out):
    out=Path(out);report=v7.export(a,out);v,f,c=a.mesh();bones,w=binding(a);diag={}
    for clip in MOTIONS[a.name]:
        samples=[stretch(v,f,pose(v,bones,w,motion(a.name,clip,t))) for t in np.linspace(0,1,9)];diag[clip]=dict(max=max(x['max'] for x in samples),p95=max(x['p95'] for x in samples),min=min(x['min'] for x in samples))
    np.savez_compressed(out/'skin.npz',weights=w);(out/'rig_v8.json').write_text(json.dumps(dict(bones=bones,clips=MOTIONS[g.species],diagnostics=diag),indent=2));(out/'aura.json').write_text(json.dumps(aura(g,(v,f,c),'awakened'),separators=(',',':')))
    files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}
    m=dict(schema='atelier.asset/0.1',asset_id=g.asset_id,asset_type='creature',generator='fursona',generator_version='8.0-alpha',recipe=asdict(g),recipe_digest=g.key,revision=digest(files),units='m',coordinate_system='+Y forward,+Z up',bounds_m=[v.min(0).tolist(),v.max(0).tolist()],geometry=dict(triangles=len(f),vertices=len(v),components=report['components']),materials=['vertex_color_review'],rig=dict(file='rig_v8.json',weights='skin.npz',bones=len(bones)),animations=list(MOTIONS[g.species]),attachments=dict(owner_id=g.owner_id),files=files,provenance='Atelier generated review',rights='creator review pending',review_status='technical_alpha',production_approved=False,validation=dict(geometry='component edge checks passed',motion=diag,native='unverified'))
    (out/'asset.json').write_text(json.dumps(m,indent=2));return m
