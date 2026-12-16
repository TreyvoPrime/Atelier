"""Buildsona 7.0.0-rc2: V6 geometry with cache, LOD and instanced district."""
import sys,math,json,hashlib,copy,time
from pathlib import Path
import numpy as np,trimesh
from scipy.spatial import cKDTree
from PIL import Image
R=Path(__file__).resolve().parent; O=R/'assets';O.mkdir(exist_ok=True)
sys.path.insert(0,str(R/'buildsona_v6'));import v6 as b
v=b.v;u=b.u;parts=b.parts;box=b.box
Y=trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0])
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
REV=hashlib.sha256(''.join(hashfile(p) for p in sorted([R/'v7.py', R/'buildsona_v6/v6.py', R/'buildsona_v5/v5.py', R/'buildsona_roofs/upgrade.py', R/'buildsona_next/demo.py', R/'buildsona_demo/preview.py'])).encode()).hexdigest()
def write(p,d):p.write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
def proxy(q,k):
 if '_tile_' not in k or len(q.faces)<=16:return q
 xyz=q.vertices;coords=(xyz-xyz.mean(0))@np.linalg.svd(xyz-xyz.mean(0),full_matrices=False)[2].T;coords/=np.maximum(np.ptp(coords,axis=0),1e-8)
 ids=sorted({int(np.argmax(coords@np.array([a,b,c]))) for a in [-1,1] for b in [-1,1] for c in [-1,1]})
 try:
  h=trimesh.convex.convex_hull(xyz[ids]);assert h.is_watertight and len(h.faces)<len(q.faces) and np.max(np.abs(h.bounds-q.bounds))<.065
  h.visual=trimesh.visual.TextureVisuals(uv=q.visual.uv[cKDTree(xyz).query(h.vertices)[1]]);return h
 except Exception:return q

def shop():
 b.room('merchant shop',0,0,6,6,['stone'],'gable','blue',[['door','window']]);b.group('shop/awning',lambda:v.awning(-1.5,2.45,-3.12,2.55,'blue'));b.group('shop/furniture',lambda:b.table(.8,.9))
def home():
 b.room('townhome',0,0,6,9,['stone','timber'],'curved','roof',[['door','window'],['window','window']],stair=True);b.group('home/furniture',lambda:b.bed(-1,1.3,3))
RECIPES={'guild_inn':b.inn,'courtyard':b.yard,'merchant_shop':shop,'townhome':home}
def model(n):
 b.reset(1);RECIPES[n]();v.uv();return list(parts),copy.deepcopy(b.doors),copy.deepcopy(b.rooms)
def scene_for(items,doors,lod):
 s=trimesh.Scene();s.graph.update(frame_to='authoring_z_up',frame_from=s.graph.base_frame,matrix=Y)
 excluded={i for a in doors for i in range(a['start'],a['end'])}
 for k,q in u.combine([(proxy(q,k) if lod else q,k) for i,(q,k) in enumerate(items) if i not in excluded]).items():s.add_geometry(q,geom_name=k,node_name='structure_'+k,parent_node_name='authoring_z_up')
 for a in doors:
  local=a['local'];saved=list(parts);parts[:]=local;v.uv();parts[:]=saved
  t=trimesh.transformations.rotation_matrix(a['yaw']+math.radians(a['angle_deg']),[0,0,1]);t[:3,3]=a['hinge'];s.graph.update(frame_to=a['id'],frame_from='authoring_z_up',matrix=t)
  for k,q in u.combine(local).items():s.add_geometry(q,geom_name=a['id']+'_'+k,node_name=a['id']+'_'+k,parent_node_name=a['id'])
 return s

def build(n):
 path=O/(n+'.json')
 try:
  m=json.loads(path.read_text());assert m['revision']==REV
  for a in m['lods']:assert hashfile(O/a['file'])==a['sha256']
  return m,True
 except (OSError,ValueError,AssertionError,KeyError):pass
 items,doors,rooms=model(n);tiles=[q for q,k in items if '_tile_' in k];assert tiles and all(q.is_watertight for q in tiles);assert all(np.isfinite(q.vertices).all() and len(q.faces)>0 for q,k in items)
 m=dict(name=n,revision=REV,units='meters',file_up='Y',authoring_up='Z',rooms=rooms,doors=[{k:x for k,x in a.items() if k not in ['local','start','end']} for a in doors],watertight_tiles=len(tiles),lods=[])
 assert all(a['clear_frame_width']>=.9 and a['clear_frame_height']>=2.05 for a in doors)
 for lod in [0,1]:
  s=scene_for(items,doors,lod);p=O/f'{n}_lod{lod}.glb';s.export(p);loaded=trimesh.load(p,force='scene');assert np.allclose(s.bounds,loaded.bounds,atol=1e-4)
  for a in doors:
   t,_=loaded.graph.get(a['id']);assert np.allclose(t[:3,3],(Y@np.r_[a['hinge'],1])[:3],atol=1e-5)
  m['lods'].append(dict(file=p.name,sha256=hashfile(p),triangles=sum(len(q.faces) for q in loaded.geometry.values()),bytes=p.stat().st_size))
 assert m['lods'][1]['triangles']<=m['lods'][0]['triangles'];write(path,m);return m,False

PL=[('townhome',-13,-8,0),('merchant_shop',-5,-8,0),('guild_inn',6,-9,0),('courtyard',-9,12,math.pi),('townhome',7,10,math.pi),('merchant_shop',16,10,math.pi),('merchant_shop',17,-8,0)]
def mat(x,y,a):
 t=trimesh.transformations.rotation_matrix(a,[0,0,1]);t[:3,3]=[x,y,0];return t

def street():
 parts.clear();box((1,1,-.22),(46,44,.36),'ground',.03);b.floor(-22,24,-2.1,4.5,-.01,True)
 for x in range(-21,24,2):
  for y in [-2.25,4.65]:box((x,y,.07),(1.96,.23,.18),'stone_light',.018)
 for x in [-18,-1,12,21]:
  for y in [-1.7,4.1]:
   box((x,y,.18),(.55,.55,.36),'stone_light',.03);box((x,y,1.35),(.10,.10,2.35),'iron',.012);box((x,y,2.55),(.34,.34,.37),'glass',.025);box((x,y,2.79),(.44,.44,.12),'iron',.02)
 v.uv();return list(parts)
def district(metas):
 s=trimesh.Scene();src={n:trimesh.load(O/m['lods'][0]['file'],force='scene') for n,m in metas.items()};bounds=[]
 for i,(n,x,y,a) in enumerate(PL):
  source=src[n];t=Y@mat(x,y,a)@np.linalg.inv(Y);prefix=f'p{i}_{n}';s.graph.update(frame_to=prefix,frame_from=s.graph.base_frame,matrix=t)
  # Preserve hierarchy and share geometry across instances.
  for parent,child,data in source.graph.to_edgelist():
   parent_id=prefix if parent==source.graph.base_frame else prefix+'__'+parent
   child_id=prefix+'__'+child
   kw={'matrix':np.asarray(data['matrix'])}
   if 'geometry' in data:
    g=data['geometry'];key=n+'__'+g
    if key not in s.geometry:s.geometry[key]=source.geometry[g]
    kw['geometry']=key
   s.graph.update(frame_from=parent_id,frame_to=child_id,**kw)
  q=trimesh.transform_points(trimesh.bounds.corners(source.bounds),t);bounds.append((q.min(0)[[0,2]],q.max(0)[[0,2]]))
 for i,(lo,hi) in enumerate(bounds):
  for j,(l,h) in enumerate(bounds[:i]):assert not np.all(np.minimum(hi,h)-np.maximum(lo,l)>.02),(i,j)
 street_items=street()
 for k,q in u.combine(street_items).items():s.add_geometry(q,geom_name='street__'+k,transform=Y)
 p=O/'radawn_district.glb';s.export(p);r=trimesh.load(p,force='scene');assert np.allclose(s.bounds,r.bounds,atol=1e-4)
 stats=dict(placements=PL,instances=len(PL),unique_asset_types=len(src),footprint_overlaps=0,unique_triangles=sum(len(q.faces) for q in r.geometry.values()),expanded_triangles=sum(len(r.geometry[r.graph.get(n)[1]].faces) for n in r.graph.nodes_geometry),sha256=hashfile(p));write(O/'district.json',stats)
 for i,(n,x,y,a) in enumerate(PL):
  prefix=f'p{i}_{n}';t=Y@mat(x,y,a)
  for door in metas[n]['doors']:
   node=prefix+'__'+door['id'];actual,_=r.graph.get(node)
   assert np.allclose(actual[:3,3],(t@np.r_[door['hinge'],1])[:3],atol=1e-5),node
   assert any(parent==node and 'geometry' in data for parent,child,data in r.graph.to_edgelist()),node
 stats['district_hinges']=sum(len(metas[n]['doors']) for n,*_ in PL);write(O/'district.json',stats)
 return stats
if __name__=='__main__':
 t=time.monotonic();metas={};hits=0
 for n in RECIPES:
  m,hit=build(n);metas[n]=m;hits+=hit;print(n,[a['triangles'] for a in m['lods']],flush=True)
 repeat=sum(build(n)[1] for n in RECIPES);assert repeat==len(RECIPES)
 stats=district(metas);write(R/'validation.json',dict(version='7.0.0-rc2',assets=metas,first_cache_hits=hits,repeat_cache_hits=repeat,district=stats,seconds=round(time.monotonic()-t,2),unverified=['Blender/EEVEE import','actual Persona rig and motion','full collision/swept door clearance','100 unique generation stress test','Accelerator integration']));print('PASS',stats,flush=True)
