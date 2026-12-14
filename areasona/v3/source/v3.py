"""Areasona V3: deterministic multi-building planning using V1 foundation and path primitives. Z-up meters."""
from pathlib import Path
import json,time,math,collections
import numpy as np,trimesh as tr
from scipy.ndimage import gaussian_filter
from scipy.interpolate import CubicSpline
from shapely.geometry import box,LineString,Point
from shapely.ops import unary_union,nearest_points
from shapely import affinity
from PIL import Image
from areasona import Field,Foundation,Pathway,smooth,mesh,UP,INV,sha,transform
from render_support import render
R=Path(__file__).resolve().parents[1]; I=R/'inputs'; O=R/'models'; Q=R/'previews'
ROOMS={'kordian_cottage':(6,6),'narrow_cottage':(3,6),'family_farmhouse':(6,9),'stone_cottage':(6,6),'grain_storehouse':(3,3),'village_bakehouse':(6,6),'grain_barn':(6,9),'grain_mill':(6,6)}
ROWS=[['narrow_cottage','stone_cottage','family_farmhouse','narrow_cottage','grain_storehouse'],['family_farmhouse','narrow_cottage','village_bakehouse','stone_cottage','grain_mill'],['stone_cottage','kordian_cottage','narrow_cottage','stone_cottage','grain_storehouse'],['narrow_cottage','grain_barn','family_farmhouse','stone_cottage','narrow_cottage']]
SEED=20261215
WORLD=1.35
def road(x):return WORLD*(-4+2.5*np.sin(x/(12*WORLD))+.6*np.sin(x/(4*WORLD)))
def river(y):return WORLD*(19+5*np.sin(y/(15*WORLD))+2*np.sin(y/(6*WORLD)))
def load(n):return tr.load(I/(n+'.glb'),force='scene',process=False)
def pose(x,y,z,a=0,scale=1):
 m=tr.transformations.rotation_matrix(a,[0,0,1]);m[:3,:3]*=scale;m[:3,3]=[x,y,z];return m
class Library:
 def __init__(self,s):self.s=s;self.cache={};self.records=[]
 def get(self,n):
  if n not in self.cache:
   a=load(n);p=tr.transform_points(tr.bounds.corners(a.bounds),INV);self.cache[n]=(a,p.min(0),p.max(0))
  return self.cache[n]
 def add(self,n,id,x,y,z,ang=0,scale=1,category='prop'):
  a,lo,hi=self.get(n);m=pose(x,y,z,ang,scale);self.s.graph.update(frame_to=id,matrix=m@INV)
  for g,q in a.geometry.items():
   k=n+'::'+g
   if k not in self.s.geometry:self.s.geometry[k]=q
  for (parent,child),d0 in a.graph.transforms.edge_data.items():
   if parent==child:continue
   d=dict(d0);d['matrix']=np.array(d['matrix']);
   if 'geometry' in d:d['geometry']=n+'::'+d['geometry']
   self.s.graph.update(frame_from=id if parent==a.graph.base_frame else id+'::'+parent,frame_to=id+'::'+child,**d)
  self.records.append(dict(id=id,asset=n,category=category,position_m=[float(x),float(y),float(z)],yaw_deg=math.degrees(ang),scale=scale))
def grade_profile(old,xy,maxgrade=.17):
 xy=np.asarray(xy);z=gaussian_filter(np.array(old.sample(xy[:,0],xy[:,1])),1);ds=np.linalg.norm(np.diff(xy,axis=0),axis=1)
 for i in range(1,len(z)):z[i]=np.clip(z[i],z[i-1]-ds[i-1]*maxgrade,z[i-1]+ds[i-1]*maxgrade)
 for i in range(len(z)-2,-1,-1):z[i]=np.clip(z[i],z[i+1]-ds[i]*maxgrade,z[i+1]+ds[i]*maxgrade)
 return np.c_[xy,z]
def pth(id,pts,width=1.2,feather=.65):return Pathway(id=id,points=np.asarray(pts).tolist(),width=width,feather_m=feather)
def line(p):return LineString(np.array(p.points)[:,:2])
def shape(lo,hi,x,y,ang):return affinity.translate(affinity.rotate(box(lo[0],lo[1],hi[0],hi[1]),math.degrees(ang),origin=(0,0)),x,y)
def boxmesh(s,id,center,ext,mat,ang=0):
 q=tr.creation.box(extents=ext);q.apply_transform(pose(*center,ang));p=q.vertices;q.visual=tr.visual.TextureVisuals(uv=np.c_[p[:,0]+.5*p[:,2],p[:,1]+.5*p[:,2]],material=mat);s.add_geometry(q,node_name=id,geom_name=id)
def ramp(s,id,door,forward,z,new,mat):
 d=np.array(door);f=np.array(forward);side=np.array([-f[1],f[0]]);length=1.55;end=d+f*length;endz=float(new.sample(*end))+.018;startz=z-.004;v=[]
 for t in np.linspace(0,1,9):
  center=d+f*t*length;top=startz*(1-t)+endz*t
  for sign in [-1,1]:
   x,y=center+sign*side*.59;v.extend([[x,y,top],[x,y,min(top-.06,float(new.sample(x,y))-.035)]])
 faces=[]
 for i in range(8):
  a=i*4;b=a+4;faces.extend([[a,b,a+2],[a+2,b,b+2],[a+1,a+3,b+1],[a+3,b+3,b+1],[a,a+1,b],[b,a+1,b+1],[a+2,b+2,a+3],[a+3,b+2,b+3]])
 faces.extend([[0,2,1],[1,2,3],[32,33,34],[33,35,34]]);q=tr.Trimesh(v,faces,process=False);q.fix_normals();q.visual=tr.visual.TextureVisuals(uv=np.asarray(v)[:,:2],material=mat);s.add_geometry(q,node_name=id,geom_name=id);return dict(length_m=length,rise_m=float(startz-endz),grade_deg=float(np.degrees(np.arctan2(abs(startz-endz),length))),watertight=bool(q.is_watertight))
def run():
 start=time.monotonic();rng=np.random.default_rng(SEED);s=tr.Scene();lib=Library(s);terrain=load('terrain_lakstin');ground=terrain.geometry['terrain_0'].copy();ground.apply_scale([WORLD,WORLD,1]);old=Field(ground);X,Y,Z0=old.refined();Z=Z0.copy();guard=float(np.hypot(np.diff(X[0]).max(),np.diff(Y[:,0]).max()))+.012
 # Organic branching lanes with a central village square.
 def spline(points,n=32):
  p=np.asarray(points,float);t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];return np.c_[CubicSpline(t,p[:,0],bc_type='natural')(np.linspace(0,t[-1],n)),CubicSpline(t,p[:,1],bc_type='natural')(np.linspace(0,t[-1],n))]
 xx=np.linspace(-55,9,42);main=pth('main',grade_profile(old,np.c_[xx,road(xx)],.12),2.8,1.35);roads=[main]
 def branch(name,pts,width):
  xy=spline(pts);profile=grade_profile(old,xy,.105);profile[0,2]=float(main.field(*xy[0])[1]);profile[-1,2]=float(main.field(*xy[-1])[1]);ds=np.linalg.norm(np.diff(xy,axis=0),axis=1)
  for _ in range(4):
   for i in range(1,len(profile)-1):profile[i,2]=np.clip(profile[i,2],profile[i-1,2]-.12*ds[i-1],profile[i-1,2]+.12*ds[i-1])
   for i in range(len(profile)-2,0,-1):profile[i,2]=np.clip(profile[i,2],profile[i+1,2]-.12*ds[i],profile[i+1,2]+.12*ds[i])
  return pth(name,profile,width,1.25)
 north=branch('orchard_lane',[(-43,float(road(-43))),(-39,5),(-32,14),(-20,17),(-9,12),(-3,float(road(-3)))],2.1)
 south=branch('farm_lane',[(-39,float(road(-39))),(-33,-17),(-20,-24),(-8,-22),(4,-13),(7,float(road(7)))],2.15)
 roads.extend([north,south]);plaza_center=np.array([-22.,3.]);plaza=affinity.scale(Point(*plaza_center).buffer(1,resolution=24),7.7,5.4);plaza_z=float(main.field(-22,road(-22))[1])+.08
 p0=np.array([-24.,float(road(-24))]);p2=np.array(nearest_points(Point(-22,17),line(north))[1].coords[0]);marketxy=spline([p0,(-25,-1),plaza_center,(-20,9),p2],23);profile=grade_profile(old,marketxy,.12);profile[0,2]=float(main.field(*p0)[1]);profile[-1,2]=float(north.field(*p2)[1]);profile[:,2]=np.interp(np.linspace(0,1,len(profile)),[0,.44,1],[profile[0,2],plaza_z,profile[-1,2]]);roads.append(pth('market_walk',profile,1.8,1.1))
 waterzone=LineString([(float(river(y)),y) for y in np.linspace(-40*WORLD,40*WORLD,201)]).buffer(3.4*WORLD)
 bx=18.*WORLD
 for _ in range(12):bx=float(river(road(bx)))
 by=float(road(bx));bs=2.2;bz=-.10;half=2*bs;deck=bz+(.11+.24*(1-(1.875/2)**2)+.055)*bs
 for key,xs in [('bridge_west',np.linspace(9,bx-half,14)),('bridge_east',np.linspace(bx+half,57,28))]:
  yy=road(xs);yy=yy.copy();end=-1 if key=='bridge_west' else 0;yy[end]=by;profile=grade_profile(old,np.c_[xs,yy],.14);profile[end,2]=deck-.015
  if key=='bridge_west':profile[0,2]=main.points[-1][2];profile[:,2]=np.linspace(profile[0,2],profile[-1,2],len(profile))
  else:
   for i in range(1,len(profile)):profile[i,2]=np.clip(profile[i,2],profile[i-1,2]-.14*np.linalg.norm(profile[i,:2]-profile[i-1,:2]),profile[i-1,2]+.14*np.linalg.norm(profile[i,:2]-profile[i-1,:2]))
  roads.append(pth(key,profile,2.5,1.1))
 corridors=unary_union([line(p).buffer(p.width/2+.35) for p in roads])
 sites=[];lots=[];paths=[];rejected=0
 requests=[('village_bakehouse','market',(-29,3)),('grain_mill','mill',(6,-5)),('grain_barn','agriculture',(-18,-29)),('grain_storehouse','agriculture',(-8,-28)),('grain_storehouse','market',(-14,4)),('kordian_cottage','residential',(-29,12)),('family_farmhouse','agriculture',(-31,-25)),('family_farmhouse','agriculture',(-3,-29)),('stone_cottage','market',(-30,0)),('stone_cottage','residential',(-15,23)),('family_farmhouse','residential',(-44,2)),('stone_cottage','residential',(-44,-14)),('narrow_cottage','residential',(-38,17)),('narrow_cottage','residential',(-8,20)),('stone_cottage','residential',(-5,5)),('narrow_cottage','residential',(-47,3)),('narrow_cottage','residential',(-24,18)),('stone_cottage','residential',(-17,-14)),('narrow_cottage','residential',(-10,-12)),('narrow_cottage','residential',(-43,-24)),('narrow_cottage','residential',(-3,-18)),('stone_cottage','residential',(-30,-12))]
 lanes=roads[:4];lane_lines=[line(p) for p in lanes];candidates=[]
 for li,ls in enumerate(lane_lines):
  for dist in np.arange(1.6,ls.length-1.6,1.65):
   p=np.array(ls.interpolate(dist).coords[0]);tan=np.array(ls.interpolate(min(ls.length,dist+.5)).coords[0])-np.array(ls.interpolate(max(0,dist-.5)).coords[0]);tan/=np.linalg.norm(tan);normal=np.array([-tan[1],tan[0]])
   for side in [-1,1]:
    for setback in [.5,2.3]:candidates.append((li,p,normal*side,setback,float(rng.uniform(-.21,.21)),float(rng.uniform(0,2.7))))
 for n,role,anchor in requests:
  a,lo,hi=lib.get(n);w,d=ROOMS[n];hinge=tr.transform_points([[0,0,0]],INV@a.graph.get('door_00')[0])[0];options=[]
  for li,p,normal,setback,jitter,tiebreak in candidates:
   lane=lanes[li];ang=math.atan2(-normal[0],normal[1])+jitter;forward=np.array([math.sin(ang),-math.cos(ang)]);center=p+normal*(max(abs(lo[1]),abs(hi[1]))+lane.width/2+1.6+setback);x,y=center;poly=shape(lo,hi,x,y,ang)
   if poly.bounds[0]<-57 or poly.bounds[2]>14 or poly.bounds[1]<-38 or poly.bounds[3]>38 or poly.intersects(corridors) or poly.intersects(waterzone) or poly.buffer(.85).intersects(plaza):continue
   if any(poly.buffer(1.4).intersects(q) for q in lots) or any(poly.buffer(.5).intersects(line(q).buffer(q.width/2)) for q in paths):continue
   ry=float(lane.field(*p)[1]);raw=float(old.sample(x,y));z=float(np.clip(raw+.12,ry-.20,ry+.34));m=pose(x,y,z,ang);door=tr.transform_points([[hinge[0]+.54,hinge[1],0]],m)[0];threshold=door[:2]+forward*.16;approach=threshold+forward*1.55;roadend=np.array(nearest_points(Point(*approach),lane_lines[li])[1].coords[0]);ls=LineString([threshold,approach,roadend]);rz=float(lane.field(*roadend)[1]);
   if np.linalg.norm(roadend-approach)<.25 or any(ls.buffer(.65).intersects(q) for q in lots) or ls.buffer(.4).intersects(waterzone) or np.linalg.norm(roadend-threshold)>10:continue
   corners=np.asarray(poly.exterior.coords)[:-1];hs=old.sample(corners[:,0],corners[:,1]);cut=max(0,float(hs.max())-z);score=np.linalg.norm(center-np.array(anchor))+4.8*cut+2.4*float(np.ptp(hs))+1.7*abs(raw-z)+tiebreak;options.append((score,x,y,ang,poly,z,threshold,forward,approach,roadend,rz,lane))
  if not options:print('unplaced',n,role,anchor,flush=True);rejected+=1;continue
  _,x,y,ang,poly,z,threshold,forward,approach,roadend,rz,lane=min(options,key=lambda q:q[0]);id=f'B{len(sites)+1:02d}_{n}';p=pth(f'walk_{len(sites)+1:02d}',[[*approach,z-.08],[*roadend,rz]],1.15,.65);f=Foundation(id=id,center=[x,y],size=[w+.24,d+.24],yaw_deg=math.degrees(ang),floor_z=z,slab_bottom_z=z-.24,embed_m=.015,feather_m=.85);sites.append(dict(id=id,asset=n,role=role,x=x,y=y,z=z,ang=ang,poly=poly,foundation=f,door=threshold,forward=forward,path=p,lo=lo,hi=hi,lane=lane.id));lots.append(poly);paths.append(p)
 print('planned',len(sites),'candidates rejected',rejected,flush=True)
 for p in roads:Z=p.grade(X,Y,Z,guard)
 pd=np.sqrt(((X-plaza_center[0])/7.7)**2+((Y-plaza_center[1])/5.4)**2);pw=1-smooth((pd-.90)/.37);Z=Z*(1-pw)+(plaza_z-.04)*pw
 for st in sites:
  f=st['foundation'];u,v=f.local(X,Y);lo,hi=st['lo'],st['hi'];dist=np.maximum.reduce([lo[0]-u,u-hi[0],lo[1]-v,v-hi[1]]);weight=1-smooth((dist-.12)/3.4);Z=Z*(1-weight)+(st['z']-.035)*weight
 for p in paths:Z=p.grade(X,Y,Z,guard)
 for st in sites:Z=st['foundation'].grade(X,Y,Z,guard)
 total=np.zeros_like(Z);weight=np.zeros_like(Z);cover=np.zeros_like(Z)
 for p in roads+paths:
  ds,zz=p.field(X,Y);w=(1-smooth((ds-p.width/2-guard)/p.feather_m));ww=w/(.15+ds**2);total+=ww*zz;weight+=ww;cover=np.maximum(cover,w)
 keep=np.abs(X-river(Y))>1.45*WORLD
 for st in sites:keep &= st['foundation'].dist(X,Y)>guard+.05
 blend=np.where(keep,cover,0.);Z=Z*(1-blend)+np.divide(total,weight,out=Z.copy(),where=weight>0)*blend
 lock=np.zeros_like(Z)
 for st in sites:lock=np.maximum(lock,1-smooth((st['foundation'].dist(X,Y)-guard-.08)/.80))
 for p in roads+paths:
  dd,_=p.field(X,Y);lock=np.maximum(lock,1-smooth((dd-p.width/2-.12)/.85))
 lock=np.maximum(lock,1-smooth((np.abs(X-river(Y))-1.65*WORLD)/.70))
 delta=Z-Z0;soft=gaussian_filter(delta,2.0);Z=Z0+delta*lock+soft*(1-lock)
 localx=X-bx;localy=Y-by;bridge_top=bz+bs*(.165+.24*(1-np.clip((localx/half)**2,0,1)));cut=(abs(localx)<half-.27)&(abs(localy)<.91*bs+.12)&(np.abs(X-river(Y))>1.45*WORLD);Z=np.where(cut,np.minimum(Z,bridge_top-.10),Z)
 q=mesh(old,X,Y,Z,roads+paths);new=Field(q);regions=[(38,55,-14,1,'healthy'),(40,57,4,18,'famine'),(-24,-8,40,46,'famine')]
 im=np.array(q.visual.material.baseColorTexture.convert('RGB')).astype(float);h,w=im.shape[:2];xx,yy=np.meshgrid(np.linspace(old.x.min(),old.x.max(),w),np.linspace(old.y.max(),old.y.min(),h));noise=gaussian_filter(rng.normal(size=(h,w)),1.2);noise/=noise.std();mask=np.clip(np.minimum.reduce([xx+13*WORLD,4*WORLD-xx,yy-WORLD,19*WORLD-yy])/.9,0,1);green=np.array([153,151,94])*(1+.045*noise[:,:,None]);im=im*(1-mask[:,:,None])+green*mask[:,:,None]
 for x0,x1,y0,y1,k in regions:
  edge=np.minimum.reduce([xx-x0,x1-xx,yy-y0,y1-yy]);wt=np.clip(edge/.8+.08*noise,0,1);tint=np.array([139,111,77])*(1+.035*noise[:,:,None]-.055*np.cos(xx*13+np.sin(yy*.65))[:,:,None]);im=im*(1-wt[:,:,None])+tint*wt[:,:,None]
 pd=np.sqrt(((xx-plaza_center[0])/7.7)**2+((yy-plaza_center[1])/5.4)**2);pw=1-smooth((pd-.84+.015*noise)/.27);col=np.array([157,136,103])*(1+.055*noise[:,:,None]);im=im*(1-pw[:,:,None])+col*pw[:,:,None]
 for p in roads+paths:
  ds,_=p.field(xx,yy);wt=(1-smooth((ds-p.width*.40+.04*noise)/(p.width*.22+.12)))*.94;col=np.array([143,113,80])*(1+.05*noise[:,:,None]);im=im*(1-wt[:,:,None])+col*wt[:,:,None]
 q.visual.material.baseColorTexture=Image.fromarray(np.uint8(np.clip(im,0,255)));s.add_geometry(q,node_name='terrain_ground',geom_name='terrain_ground');water=terrain.geometry['terrain_1'].copy();water.apply_scale([WORLD,WORLD,1]);s.add_geometry(water,node_name='terrain_water',geom_name='terrain_water')
 stone=lib.get('kordian_cottage')[0].geometry['stone'].visual.material.copy();light=lib.get('kordian_cottage')[0].geometry['stone_light'].visual.material.copy();audits=[]
 for st in sites:
  id=st['id'];lib.add(st['asset'],id,st['x'],st['y'],st['z'],st['ang'],category='building');f=st['foundation'];audit=f.audit(new);before=f.audit(old)
  if not audit['support_proxy'] or audit['floor_conflict_triangles']:raise RuntimeError((id,audit))
  supports=[];spec={'kordian_cottage':[(1.5,-3.48,1.55,.40),(2.45,3.7,1.12,.7),(4.8,0,2.4,3.2)],'family_farmhouse':[(-1.1,-4.95,1.55,.4),(4.65,1,2.4,3.2)],'stone_cottage':[(-1.5,-3.6,1.55,.4)],'narrow_cottage':[(0,3.55,1.12,.7)],'village_bakehouse':[(2.3,3.8,1.12,.7)]}.get(st['asset'],[])
  for i,(lx,ly,sw,sd) in enumerate(spec):
   m=pose(st['x'],st['y'],st['z'],st['ang']);cx,cy,_=tr.transform_points([[lx,ly,0]],m)[0];zz=st['z']-.002;pts=tr.transform_points([[lx+a*sw/2,ly+b*sd/2,0] for a in [-1,1] for b in [-1,1]],m);bottom=float(new.sample(pts[:,0],pts[:,1]).min())-.025
   if zz-bottom>.07:boxmesh(s,id+f'_support{i}',(cx,cy,(zz+bottom)/2),(sw,sd,zz-bottom),stone,st['ang']);supports.append(i)
  r=ramp(s,id+'_entry',st['door'],st['forward'],st['z'],new,light);audits.append(dict(id=id,asset=st['asset'],role=st['role'],before=before,after=audit,entry=r,accessory_supports=len(supports),road=st['lane'],floor_z_m=st['z'],center=[st['x'],st['y']],size=f.size,yaw_deg=f.yaw_deg))
 lib.add('creek_bridge','bridge_main',bx,by,bz,math.pi/2,bs,'bridge')
 for i,sgn in enumerate([-1,1]):
  xx0=bx+sgn*(half-.35);top=bz+.08*bs;bot=float(new.sample(xx0,by))-.12
  if bot<top:boxmesh(s,f'bridge_abutment_{i}',(xx0,by,(top+bot)/2),(.65,1.82*bs,top-bot),stone)
 bridge_gaps=[abs(float(new.sample(bx+sgn*half,by))-(deck-.015)) for sgn in [-1,1]]
 print('foundations audited',len(audits),flush=True)
 occupied=unary_union([p.buffer(.35) for p in lots]+[line(p).buffer(p.width/2+.25) for p in roads+paths]);fieldshapes=unary_union([box(x0,y0,x1,y1) for x0,x1,y0,y1,_ in regions]);excluded=occupied.union(waterzone);ecozone=excluded.union(fieldshapes).union(plaza.buffer(.65));trees=[];plants=collections.Counter();rejected_plants=0
 def place(n,id,x,y,sc,ang,cat,avoid):
  nonlocal rejected_plants
  a,lo,hi=lib.get(n);p=shape(lo*sc,hi*sc,x,y,ang)
  if p.intersects(avoid) or p.bounds[0]<-50*WORLD+.5 or p.bounds[2]>50*WORLD-.5 or p.bounds[1]<-40*WORLD+.5 or p.bounds[3]>40*WORLD-.5:rejected_plants+=1;return False
  z=float(new.sample(x,y))-lo[2]*sc;lib.add(n,id,x,y,z,ang,sc,cat);plants[cat]+=1;return True
 for i in range(1800):
  hub=rng.choice(6,p=[.23,.19,.18,.14,.14,.12]);cx,cy=[(-48,30),(-46,-32),(8,35),(49,30),(48,-31),(-3,28)][hub];x,y=rng.normal(cx,7.5),rng.normal(cy,7);n=str(rng.choice(['mature_oak_variant1','pine_variant1','birch_variant1','drought_tree_variant1','willow_variant1','young_oak_variant1','apple_tree_variant1'],p=[.26,.17,.20,.09,.08,.13,.07]));sc=float(rng.uniform(.55,.91));ang=float(rng.uniform(0,math.tau));a,lo,hi=lib.get(n);p=shape(lo*sc,hi*sc,x,y,ang)
  if any(p.buffer(.25).intersects(t) for t in trees):continue
  if place(n,f'T{i:04}',x,y,sc,ang,'tree',ecozone):trees.append(p)
  if len(trees)>=90:break
 for i in range(2000):
  if i%3==0:
   st=sites[i%len(sites)];x,y=rng.normal(st['x'],5.2),rng.normal(st['y'],5.2)
  else:x,y=rng.uniform(-47*WORLD,47*WORLD),rng.uniform(-38*WORLD,38*WORLD)
  n=str(rng.choice(['grass_cluster','dry_grass','fern','wildflowers','woodland_shrub'],p=[.40,.25,.10,.18,.07]));place(n,f'U{i:04}',x,y,float(rng.uniform(.65,1.17)),float(rng.uniform(0,math.tau)),'undergrowth',ecozone)
 for j,(x0,x1,y0,y1,kind) in enumerate(regions):
  for a,x in enumerate(np.arange(x0+.2,x1-.2,.47)):
   for b,y in enumerate(np.arange(y0+.2,y1-.2,.46)):
    if rng.random()<(.36 if kind=='famine' else .07):continue
    n='wheat_healthy' if kind=='healthy' else str(rng.choice(['wheat_moderate','wheat_severe','wheat_dead'],p=[.22,.63,.15]));place(n,f'F{j}_{a}_{b}',x+.07*np.sin(y*.7)+rng.uniform(-.04,.04),y+rng.uniform(-.05,.05),float(rng.uniform(.82,1.12)),float(rng.uniform(0,math.tau)),'crop',excluded)
 prop_used=[];prop_meta=[]
 def themed(n,id,cx,cy,owner,angles,allow_plaza=False):
  a,lo,hi=lib.get(n);avoid=excluded.union(fieldshapes) if allow_plaza else ecozone
  for rad in [0,.65,1.35,2.1,3.0,4.0]:
   for theta in np.linspace(0,math.tau,12,endpoint=False):
    x,y=cx+rad*np.cos(theta),cy+rad*np.sin(theta)
    for ang in angles:
     p=shape(lo,hi,x,y,ang)
     if any(p.buffer(.25).intersects(t) for t in prop_used+trees):continue
     if place(n,id,x,y,1,ang,'prop',avoid):prop_used.append(p);prop_meta.append(dict(id=id,asset=n,owner=owner));return True
  return False
 for j,(n,dx,dy,ang) in enumerate([('communal_well',-3.4,0,0),('market_stall',3.7,2.6,math.pi),('market_stall',3.7,-2.5,0),('market_stall',-4.6,2.5,-math.pi/2),('stacked_crates',-4.7,-2.3,0),('barrel_cluster',5.5,.2,0)]):themed(n,f'M{j}',*(plaza_center+[dx,dy]),'market_square',[ang,ang+.25],True)
 for i,st in enumerate(sites):
  role=st['role'];n='haystack' if st['asset']=='grain_barn' else 'empty_cart' if role=='agriculture' and i%2 else 'barrel_cluster' if role in ('market','mill') else 'firewood_stack' if i%2 else 'stacked_crates';offset=np.array([math.cos(st['ang']),math.sin(st['ang'])]);center=np.array([st['x'],st['y']])+offset*(max(abs(st['lo'][0]),abs(st['hi'][0]))+1.5);themed(n,f'P{i:02}',*center,st['id'],[st['ang'],st['ang']+math.pi/2])
 for i in range(52):
  y=rng.uniform(-42,42);x=float(river(y))+rng.choice([-1,1])*rng.uniform(5.1,7.2);n=str(rng.choice(['river_stones','moss_rock','irregular_boulder']));a,lo,hi=lib.get(n);sc=float(rng.uniform(.45,.9));ang=float(rng.uniform(0,math.tau));p=shape(lo*sc,hi*sc,x,y,ang)
  if any(p.buffer(.2).intersects(t) for t in prop_used+trees):continue
  if place(n,f'R{i:02}',x,y,sc,ang,'rock',ecozone):prop_used.append(p)
 overlaps=sum(a.intersects(b) for i,a in enumerate(lots) for b in lots[i+1:]);other_path_conflicts=sum(line(st['path']).buffer(.55).intersects(p) for i,st in enumerate(sites) for j,p in enumerate(lots) if i!=j);assert not overlaps and not other_path_conflicts
 assert all(np.isfinite(g.vertices).all() and len(g.faces)>0 for g in s.geometry.values())
 for st in sites:
  a,_,_=lib.get(st['asset']);assert all(np.array_equal(s.geometry[st['asset']+'::'+g].vertices,q0.vertices) for g,q0 in a.geometry.items());assert st['id']+'::door_00' in s.graph.nodes
 routes=[]
 for p in roads+paths:
  coords=np.array(p.points);segs=[]
  for a,b in zip(coords[:-1],coords[1:]):
   t=np.linspace(0,1,25);xy=a[:2]+t[:,None]*(b[:2]-a[:2]);zs=new.sample(xy[:,0],xy[:,1]);segs.extend(np.degrees(np.arctan2(abs(np.diff(zs)),np.linalg.norm(np.diff(xy,axis=0),axis=1))))
  routes.append(dict(id=p.id,max_sampled_grade_deg=float(max(segs)),width_m=p.width,points=p.points))
 connected=all(line(st['path']).distance(line(next(p for p in roads if p.id==st['lane'])))<.03 for st in sites) and all(line(p).distance(line(main))<.03 for p in roads[1:4]);assert connected
 (R/'layout.json').write_text(json.dumps({'schema':'areasona-spatial-v3','seed':SEED,'units':'m','internal_up':'Z','export_up':'Y','buildings':audits,'placements':lib.records,'roads':routes,'fields':regions,'plaza':{'center':plaza_center.tolist(),'radii_m':[7.7,5.4],'props':prop_meta},'input_sha256':{p.name:sha(p) for p in sorted(I.glob('*.glb'))}},indent=2));print('PLACED',len(sites),dict(plants),flush=True)
 output=O/'lakstin_village_v3.glb';sc=transform(s.copy(),UP);sc.export(output);loaded=tr.load(output,force='scene',process=False);assert np.allclose(sc.bounds,loaded.bounds,atol=.001);assert len(loaded.graph.nodes_geometry)==len(s.graph.nodes_geometry);assert all(st['id']+'::door_00' in loaded.graph.nodes for st in sites)
 report={'version':'3.0.0-prototype','buildings':len(sites),'building_types':len(set(st['asset'] for st in sites)),'placement_candidates_rejected':rejected,'building_footprint_overlaps':overlaps,'foreign_entrance_path_conflicts':other_path_conflicts,'before_floor_conflict_triangles':sum(a['before']['floor_conflict_triangles'] for a in audits),'after_floor_conflict_triangles':sum(a['after']['floor_conflict_triangles'] for a in audits),'supported_foundations':sum(a['after']['support_proxy'] for a in audits),'minimum_floor_clearance_m':min(a['after']['clearance_m'] for a in audits),'door_pivots_preserved':len(sites),'entry_ramps':len(sites),'bridge_approach_height_error_m':bridge_gaps,'bridge_added':True,'entry_ramp_max_grade_deg':max(a['entry']['grade_deg'] for a in audits),'max_sampled_primary_road_grade_deg':max(p['max_sampled_grade_deg'] for p in routes if not p['id'].startswith('walk_')),'max_sampled_entrance_path_grade_deg':max(p['max_sampled_grade_deg'] for p in routes if p['id'].startswith('walk_')),'terrain_horizontal_scale':WORLD,'connected_entrance_layout':connected,'population':dict(plants),'functional_props':len(prop_meta),'plaza_props':sum(p['owner']=='market_square' for p in prop_meta),'neighborhoods':dict(collections.Counter(st['role'] for st in sites)),'distinct_rounded_yaws':len({round(math.degrees(st['ang']))%360 for st in sites}),'rejected_population_or_prop_candidates':rejected_plants,'unique_meshes':len(s.geometry),'unique_triangles':sum(len(q.faces) for q in s.geometry.values()),'expanded_triangles':sum(len(s.geometry[s.graph.get(n)[1]].faces) for n in s.graph.nodes_geometry),'glb_reload_pass':True,'glb_bytes':output.stat().st_size,'generation_seconds':round(time.monotonic()-start,2),'limitations':['curved lane candidate planner with authored district anchors; not unrestricted urban solver; terrain source widened 1.35x in XY','conservative 2D bounds, not general mesh collision','slope measurements are not character navigation certification','bridge alignment tested at approach points only, not swept character traversal','Blender/EEVEE and actual Persona traversal not tested','VTK renderer; no external generation credits used']};(R/'validation.json').write_text(json.dumps(report,indent=2));print('EXPORTED',report,flush=True)
 del loaded,sc
 for name,cam,focus,scale,ortho in [('village_overview',(82,-112,108),(0,0,3),65,True),('village_center',(-9,-16,18),(-24,4,1),22,False),('market_square',(-15,-4,4.8),(-24,3,1.4),10,False),('village_street',(-48,-12,5.5),(-28,-4,2.5),12,False),('village_north',(-41,39,28),(-22,12,2),24,False),('bridge_approach',(40,-15,9),(-5,-5,2),26,False)]:
  render(s,Q/(name+'.jpg'),cam,focus,scale,1400,900,True,ortho);print('rendered',name,flush=True)
 print('DONE',flush=True)
if __name__=='__main__':run()
