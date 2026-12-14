"""Areasona V1: spatial repair primitives used by the V3 source release."""
from pathlib import Path
import numpy as np, trimesh as tr, json, time, hashlib, collections
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
R=Path(__file__).resolve().parents[1]; UP=tr.transformations.rotation_matrix(-np.pi/2,[1,0,0]); INV=np.linalg.inv(UP)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def smooth(t):t=np.clip(t,0,1);return t*t*(3-2*t)
def transform(s,m):
 g=s.graph;r=g.base_frame
 for n in list(g.transforms.children[r]):
  d=dict(g.transforms.edge_data[(r,n)]);d['matrix']=m@d['matrix'];g.update(frame_from=r,frame_to=n,**d)
 return s
class Field:
 def __init__(self,q):
  self.q=q;v=q.vertices;self.x=np.unique(v[:,0]);self.y=np.unique(v[:,1]);self.z=v[:,2].reshape(len(self.y),len(self.x));X,Y=np.meshgrid(self.x,self.y);assert np.allclose(v[:,:2],np.c_[X.ravel(),Y.ravel()]);assert np.array_equal(q.faces[0],[0,1,len(self.x)])
 def sample(self,x,y):
  x,y=np.broadcast_arrays(x,y);i=np.clip(np.searchsorted(self.x,x,side='right')-1,0,len(self.x)-2);j=np.clip(np.searchsorted(self.y,y,side='right')-1,0,len(self.y)-2);u=np.clip((x-self.x[i])/(self.x[i+1]-self.x[i]),0,1);v=np.clip((y-self.y[j])/(self.y[j+1]-self.y[j]),0,1);a,b,c,d=self.z[j,i],self.z[j,i+1],self.z[j+1,i],self.z[j+1,i+1];return np.where(u+v<=1,a+(b-a)*u+(c-a)*v,d+(c-d)*(1-u)+(b-d)*(1-v))
 def refined(self):
  x=np.sort(np.r_[self.x,(self.x[:-1]+self.x[1:])/2]);y=np.sort(np.r_[self.y,(self.y[:-1]+self.y[1:])/2]);X,Y=np.meshgrid(x,y);return X,Y,self.sample(X,Y)
class Foundation:
 def __init__(self,**d):self.__dict__.update(d);self.target=self.slab_bottom_z+self.embed_m
 def local(self,x,y):
  a=np.radians(self.yaw_deg);dx=x-self.center[0];dy=y-self.center[1];return np.cos(a)*dx+np.sin(a)*dy,-np.sin(a)*dx+np.cos(a)*dy
 def dist(self,x,y):u,v=self.local(x,y);return np.maximum(abs(u)-self.size[0]/2,abs(v)-self.size[1]/2)
 def grade(self,X,Y,Z,g):w=1-smooth((self.dist(X,Y)-g)/self.feather_m);return Z*(1-w)+self.target*w
 def audit(self,field):
  v=field.q.vertices;f=field.q.faces;u,w=self.local(v[:,0],v[:,1]);U=u[f];W=w[f];a,b=np.array(self.size)/2;mask=(U.min(1)<=a)&(U.max(1)>=-a)&(W.min(1)<=b)&(W.max(1)>=-b);z=v[:,2][f[mask]];return {'candidate_triangles':len(z),'floor_conflict_triangles':int(np.sum(z.max(1)>=self.floor_z-1e-5)),'clearance_m':float(self.floor_z-z.max()),'ground_min_m':float(z.min()),'ground_max_m':float(z.max()),'support_proxy':bool(z.min()>=self.slab_bottom_z-.02 and z.max()<=self.slab_bottom_z+.03)}
class Pathway:
 def __init__(self,**d):self.__dict__.update(d)
 def field(self,X,Y):
  d=np.full(np.broadcast(X,Y).shape,np.inf);z=np.zeros_like(d)
  for a,b in zip(self.points[:-1],self.points[1:]):
   ax,ay,az=a;bx,by,bz=b;dx=bx-ax;dy=by-ay;t=np.clip(((X-ax)*dx+(Y-ay)*dy)/(dx*dx+dy*dy),0,1);dd=np.hypot(X-ax-t*dx,Y-ay-t*dy);m=dd<d;d=np.where(m,dd,d);z=np.where(m,az+t*(bz-az),z)
  return d,z
 def grade(self,X,Y,Z,g):d,z=self.field(X,Y);w=1-smooth((d-self.width/2-g)/self.feather_m);return Z*(1-w)+z*w
def mesh(old,X,Y,Z,paths):
 ny,nx=Z.shape;v=np.c_[X.ravel(),Y.ravel(),Z.ravel()];a=np.arange(nx*ny).reshape(ny,nx);f=np.vstack([np.c_[a[:-1,:-1].ravel(),a[:-1,1:].ravel(),a[1:,:-1].ravel()],np.c_[a[1:,:-1].ravel(),a[:-1,1:].ravel(),a[1:,1:].ravel()]]);q=tr.Trimesh(v,f,process=False);mat=old.q.visual.material.copy();im=np.array(mat.baseColorTexture.convert('RGB')).astype(float);h,w=im.shape[:2];xx,yy=np.meshgrid(np.linspace(old.x.min(),old.x.max(),w),np.linspace(old.y.max(),old.y.min(),h));noise=gaussian_filter(np.random.default_rng(24).normal(size=(h,w)),1);noise/=noise.std()
 for p in paths:
  d,_=p.field(xx,yy);weight=(1-smooth((d-p.width*.36+.04*noise)/(p.width*.32+.2)))*.88;tint=np.array([143,113,80])*(1+.035*noise[:,:,None]);im=im*(1-weight[:,:,None])+tint*weight[:,:,None]
 mat.baseColorTexture=Image.fromarray(np.uint8(np.clip(im,0,255)));q.visual=tr.visual.TextureVisuals(uv=np.c_[(v[:,0]-old.x.min())/np.ptp(old.x),(v[:,1]-old.y.min())/np.ptp(old.y)],material=mat);return q
