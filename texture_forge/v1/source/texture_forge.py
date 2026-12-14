"""Texture Forge V1: world-space texture synthesis and terrain detail baking."""
from pathlib import Path
import argparse,hashlib,json,time
import numpy as np
from scipy.ndimage import gaussian_filter,map_coordinates
from PIL import Image,ImageDraw
import trimesh as tr
R=Path(__file__).resolve().parents[1]; N=1024; PERIOD=4.
COLORS={'grass':(112,131,71),'dry_grass':(154,145,83),'road':(142,112,80),'soil':(124,94,66),'gravel':(144,132,110),'rock':(122,117,100),'forest':(103,100,63),'bank':(146,126,92)}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def smooth(t):t=np.clip(t,0,1);return t*t*(3-2*t)
def noise(r,s):
 a=gaussian_filter(r.standard_normal((N,N)).astype('f'),s,mode='wrap');return a/max(a.std(),1e-6)
def draw_wrap(d,pts,method,**kw):
 xs,ys=zip(*pts);ox=[0]+([N] if min(xs)<0 else [])+([-N] if max(xs)>=N else []);oy=[0]+([N] if min(ys)<0 else [])+([-N] if max(ys)>=N else [])
 for a in ox:
  for b in oy:getattr(d,method)([(x+a,y+b) for x,y in pts],**kw)
def generate(k,seed):
 r=np.random.default_rng(seed);b=np.array(COLORS[k]);x,y=np.meshgrid(np.arange(N,dtype='f'),np.arange(N,dtype='f'));a=noise(r,30);m=noise(r,8);f=noise(r,1.4);h=.5+.06*a+.035*m+.018*f
 if k=='soil':h+=.06*np.cos(2*np.pi*(x/N*13+.025*np.sin(y/N*4*np.pi)))
 if k=='rock':h+=.08*np.sin(2*np.pi*(y/N*9+.14*np.sin(x/N*6*np.pi)))
 im=Image.fromarray(np.uint8(np.clip(b[None,None,:]*(1+.065*a+.05*m+.035*f)[:,:,None],0,255)));d=ImageDraw.Draw(im);height=Image.fromarray(np.uint8(np.clip(h*255,0,255)));hd=ImageDraw.Draw(height)
 def col(mult):return tuple(int(z) for z in np.clip(b*mult,0,255))
 if k in ('grass','dry_grass','forest'):
  for _ in range(14500 if k!='forest' else 8500):
   xx,yy=r.uniform(0,N,2);l=r.uniform(8,26);w=r.uniform(1.4,3.9);ang=r.uniform(0,6.283);v=np.array([np.cos(ang),np.sin(ang)]);s=np.array([-v[1],v[0]])*w;p=np.array([xx,yy]);tip=p+v*l;mid=p+v*l*.58;pts=[tuple(p-s),tuple(mid+s*.6),tuple(tip),tuple(mid-s*.6)];draw_wrap(d,pts,'polygon',fill=col(r.uniform(.64,1.48)));draw_wrap(hd,pts,'polygon',fill=int(r.uniform(135,184)))
 else:
  for _ in range({'road':4500,'soil':6500,'gravel':9500,'rock':1500,'bank':4600}[k]):
   xx,yy=r.uniform(0,N,2);rad=r.uniform(2,10 if k=='gravel' else 7.5);angs=np.sort(r.uniform(0,6.283,6));rr=rad*r.uniform(.6,1.2,6);pts=list(zip(xx+rr*np.cos(angs),yy+rr*np.sin(angs)*.7));c=col(r.uniform(.67,1.35));draw_wrap(d,[(u+1,v+1) for u,v in pts],'polygon',fill=col(.58));draw_wrap(d,pts,'polygon',fill=c);draw_wrap(hd,pts,'polygon',fill=int(r.uniform(120,190)));draw_wrap(d,pts[:3],'line',fill=tuple(min(255,int(z*1.15)) for z in c),width=1)
 h=gaussian_filter(np.asarray(height,dtype='f')/255,.65,mode='wrap');dx=(np.roll(h,-1,1)-np.roll(h,1,1))*3.6;dy=(np.roll(h,-1,0)-np.roll(h,1,0))*3.6;n=np.stack([-dx,dy,np.ones_like(dx)],-1);n/=np.linalg.norm(n,axis=-1,keepdims=True);rough=np.clip(.86+.08*m-.10*(h-.5),.58,.99)
 return im,Image.fromarray(np.uint8((n*.5+.5)*255)),Image.fromarray(np.uint8(h*255)),Image.fromarray(np.uint8(rough*255))
def sample(im,u,v,repeat=False):
 a=np.asarray(im,dtype='f');H,W=a.shape[:2];coords=[v*H-.5,u*W-.5];mode='grid-wrap' if repeat else 'nearest'
 if a.ndim==2:return map_coordinates(a,coords,order=1,mode=mode)
 return np.stack([map_coordinates(a[:,:,k],coords,order=1,mode=mode) for k in range(a.shape[2])],-1)
def pathmask(x,y,roads):
 result=np.zeros_like(x);xmin,xmax,ymin,ymax=x.min(),x.max(),y.min(),y.max()
 for p in roads:
  pts=np.asarray(p['points']);w=p['width_m'];dd=np.full_like(x,1e6)
  for a,b in zip(pts[:-1],pts[1:]):
   if xmax<min(a[0],b[0])-w-1 or xmin>max(a[0],b[0])+w+1 or ymax<min(a[1],b[1])-w-1 or ymin>max(a[1],b[1])+w+1:continue
   dx,dy=b[:2]-a[:2];L=dx*dx+dy*dy
   if L<1e-10:continue
   t=np.clip(((x-a[0])*dx+(y-a[1])*dy)/L,0,1);dd=np.minimum(dd,np.hypot(x-a[0]-dx*t,y-a[1]-dy*t))
  result=np.maximum(result,1-smooth((dd-w*.36)/(w*.24+.18)))
 return result
def bake(macro,maps,layout,bounds,ext,res):
 x0,x1,y0,y1=ext;lo,hi=bounds;xs=np.linspace(x0,x1,res,dtype='f');ys=np.linspace(y1,y0,res,dtype='f');x,y=np.meshgrid(xs,ys);base=sample(macro,(x-lo[0])/(hi[0]-lo[0]),(hi[1]-y)/(hi[1]-lo[1]));green=smooth((base[:,:,1]-base[:,:,0]+22)/44);road=pathmask(x,y,layout['roads']);soil=np.zeros_like(x)
 for a,b,c,d,_ in layout['fields']:soil=np.maximum(soil,smooth(np.minimum.reduce([x-a,b-x,y-c,d-y])/.7))
 cx,cy=layout['plaza']['center'];rx,ry=layout['plaza']['radii_m'];road=np.maximum(road,(1-smooth((np.sqrt(((x-cx)/rx)**2+((y-cy)/ry)**2)-.76)/.30))*.92)
 weights={'grass':green*(1-road)*(1-soil),'dry_grass':(1-green)*(1-road)*(1-soil),'road':road*(1-soil),'soil':soil};detail=np.zeros_like(base);normal=np.zeros_like(base);rough=np.zeros_like(x)
 for k,w in weights.items():
  if w.max()<.0001:continue
  a,n,h,r=maps[k];u=x/PERIOD;v=-y/PERIOD;detail+=w[:,:,None]*sample(a,u,v,True)/np.array(COLORS[k]);normal+=w[:,:,None]*sample(n,u,v,True);rough+=w*sample(r,u,v,True)
 color=np.clip(base*(.10+.90*detail),0,255);return Image.fromarray(color.astype('uint8')),Image.fromarray(np.uint8(np.clip(normal,0,255))),Image.fromarray(np.uint8(np.stack([np.full_like(rough,255),rough,np.zeros_like(rough)],-1)))
def apply(scene,layout,maps,nx,ny,res):
 q=scene.geometry['terrain_ground'];v=np.asarray(q.vertices);f=np.asarray(q.faces);macro=q.visual.material.baseColorTexture.copy();x=np.unique(v[:,0]);y=np.unique(v[:,1]);assert len(x)*len(y)==len(v);ix=np.linspace(0,len(x)-1,nx+1).round().astype(int);iy=np.linspace(0,len(y)-1,ny+1).round().astype(int);fc=v[f].mean(1);node=next(n for n in scene.graph.nodes_geometry if scene.graph.get(n)[1]=='terrain_ground');mat,_=scene.graph.get(node);scene.delete_geometry('terrain_ground');tiles=[];seen=np.zeros(len(f),dtype='u1');edges={};seam=[]
 for j in range(ny):
  for i in range(nx):
   x0,x1=x[ix[i]],x[ix[i+1]];y0,y1=y[iy[j]],y[iy[j+1]];mask=(fc[:,0]>=x0)&(fc[:,0]<x1)&(fc[:,1]>=y0)&(fc[:,1]<y1);seen+=mask;faces=f[mask];used,inv=np.unique(faces.ravel(),return_inverse=True);vv=v[used];uv=np.c_[(vv[:,0]-x0)/(x1-x0),(vv[:,1]-y0)/(y1-y0)];a,n,mr=bake(macro,maps,layout,q.bounds,(x0,x1,y0,y1),res);ar=np.array(a,dtype='int16');
   if i:seam.append(int(np.max(np.abs(ar[:,0]-edges[j,i-1,'right']))))
   if j:seam.append(int(np.max(np.abs(ar[-1]-edges[j-1,i,'top']))))
   edges[j,i,'right']=ar[:,-1].copy();edges[j,i,'top']=ar[0].copy();name=f'terrain_tf_{j:02}_{i:02}';m=tr.visual.material.PBRMaterial(name=name,baseColorTexture=a,normalTexture=n,metallicRoughnessTexture=mr,baseColorFactor=[255]*4,roughnessFactor=1.,metallicFactor=0.);part=tr.Trimesh(vv,inv.reshape(-1,3),process=False);part.visual=tr.visual.TextureVisuals(uv=uv,material=m);scene.add_geometry(part,node_name=name,geom_name=name,transform=mat);tiles.append({'id':name,'bounds_m':[float(a) for a in (x0,x1,y0,y1)],'triangles':len(part.faces),'texels_per_m':[res/float(x1-x0),res/float(y1-y0)]});print('baked',name,flush=True)
 assert np.all(seen==1);return tiles,max(seam,default=0)
def run(src,layout_path,cols,rows,res):
 start=time.monotonic();maps={};out=R/'materials';out.mkdir(exist_ok=True)
 for i,k in enumerate(COLORS):
  paths=[out/f'{k}_{name}.png' for name in ['albedo','normal','height','roughness']];maps[k]=tuple(Image.open(p).copy() for p in paths) if all(p.exists() for p in paths) else generate(k,20261214+i*37)
  for p,im in zip(paths,maps[k]):
   if not p.exists():im.save(p)
  print('material',k,flush=True)
 s=tr.load(src,force='scene',process=False);base_nodes={n:(s.graph.get(n)[0].copy(),s.graph.get(n)[1]) for n in s.graph.nodes_geometry if s.graph.get(n)[1]!='terrain_ground'};q=s.geometry['terrain_ground'];nf=len(q.faces);bounds=s.bounds.copy();old=q.visual.material.baseColorTexture.size;layout=json.loads(Path(layout_path).read_text());tiles,seam=apply(s,layout,maps,cols,rows,res);assert all(np.array_equal(s.graph.get(n)[0],m) and s.graph.get(n)[1]==g for n,(m,g) in base_nodes.items());target=R/'models/lakstin_village_textureforge_v1.glb';s.export(target);loaded=tr.load(target,force='scene',process=False);assert np.allclose(loaded.bounds,bounds,atol=1e-4);assert sum(len(loaded.geometry[t['id']].faces) for t in tiles)==nf;assert all(np.allclose(loaded.graph.get(n)[0],m,atol=1e-6) for n,(m,g) in base_nodes.items());report={'version':'1.0.0-prototype','input_sha256':sha(src),'output_sha256':sha(target),'original_texture_resolution':old,'original_texels_per_meter':[old[0]/135,old[1]/108],'tiles':tiles,'resolution_per_tile':res,'unique_material_families':len(maps),'world_repeat_m':PERIOD,'terrain_triangles_before_after':[nf,nf],'nonterrain_nodes_preserved':len(base_nodes),'max_shared_edge_albedo_channel_difference':seam,'glb_reload_pass':True,'seconds':round(time.monotonic()-start,2),'limitations':['VTK preview shows albedo only; normal and roughness maps embedded but not visually tested in Blender','baked material chunks; no runtime shader blending','no change to geometry, lighting or population']};(R/'validation.json').write_text(json.dumps(report,indent=2));print('DONE',report['seconds'],flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('layout');p.add_argument('--cols',type=int,default=6);p.add_argument('--rows',type=int,default=5);p.add_argument('--resolution',type=int,default=1024);a=p.parse_args();run(a.source,a.layout,a.cols,a.rows,a.resolution)
