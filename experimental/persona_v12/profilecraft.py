"""Profile depth revision, Z up and -Y front. Preserves frontal face coordinates."""
import numpy as np
from scipy.interpolate import PchipInterpolator

def smooth(x):
 x=np.clip(x,0,1);return x*x*(3-2*x)
def profile(parts,name):
 chin=float(parts['face'].bounds[0,2]);lip=float(parts['lip_seam'].bounds.mean(0)[2]);eye=float(np.mean([parts['eye_white_'+s].bounds.mean(0)[2] for s in ('L','R')]))
 nose=lip+.52*(eye-lip)
 z=np.array([chin,chin+.012,lip-.022,lip-.011,lip,lip+.012,nose-.007,nose+.005,eye-.012,eye+.007,eye+.026,eye+.05,eye+.08,eye+.12,1.74])
 d=np.array([0,-.003,-.009,-.005,-.007,-.005,.004,.008,.007,.009,-.002,-.008,-.004,0,0])
 if name in ('flamora','merchant'):d[5:9]*=.90
 return dict(chin=chin,lip=lip,eye=eye,curve=PchipInterpolator(z,d,extrapolate=False))
def warp(k,v,p):
 q=np.array(v,float,copy=True);x,y,z=q.T.copy();chin,lip,eye=p['chin'],p['lip'],p['eye']
 if k=='face' or k.startswith(('lip_','eye_white_','iris','pupil','glint','upper_lid','lower_lid','brow_')):
  front=smooth((-y+.015)/.038);center=np.exp(-(x/.045)**2);dy=np.nan_to_num(p['curve'](z))*center*front
  cheek=np.exp(-((abs(x)-.074)/.027)**2-((z-(eye-.032))/.034)**2)*front
  jaw=np.exp(-((abs(x)-.057)/.037)**2-((z-(chin+.037))/.031)**2)*front
  dy-=.0045*cheek+.005*jaw
  eyezone=np.exp(-((abs(x)-.066)/.024)**2-((z-eye)/.024)**2)*front
  q[:,1]+=dy+.004*eyezone
  if k.startswith('lip_'):q[:,1]+=.0019 if k=='lip_seam' else .0015
 elif k in ('ear_L','ear_R'):
  lo,hi=v.min(0),v.max(0);c=(lo+hi)/2;u=(y-c[1])/.011;w=(z-c[2])/.025
  side=np.sign(c[0]);relief=smooth((abs(x)-abs(c[0]))/.013);bowl=np.exp(-2.3*(u*u+w*w));rim=np.exp(-((np.sqrt(u*u+w*w)-.77)/.24)**2)
  q[:,0]+=side*relief*(.0014*rim-.0038*bowl)
 elif k=='hair_base':
  a=np.arctan2(x,y);side=smooth((abs(x)-.045)/.04);rear=smooth((y+.005)/.045);low=smooth((1.60-z)/.067)
  q[:,2]+=low*(.0018*np.sin(11*a)+.0008*np.sin(19*a))*np.maximum(side,rear)
  q[:,0]*=1-.025*low*side;q[:,1]-=.0025*low*rear
 return q
def normals(k,m,old):
 n=m.vertex_normals.copy()
 if k=='face':
  w=(.04+.92*smooth((abs(n[:,0])-.38)/.56))[:,None];n=n*w+old*(1-w);n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-8)
 return n

def side_colors(k,m):
 c=m.visual.vertex_colors.copy()
 if k=='hair_base':
  x,y,z=m.vertices.T;a=np.arctan2(x,y);side=smooth((abs(x)-.05)/.05);rear=smooth((y+.01)/.05);low=smooth((1.67-z)/.075)
  # Directional low contrast strokes, confined to exposed lateral/rear hair.
  f=np.maximum(side,rear)*low;phase=17*a+36*(z-1.55)+.6*np.sin(3*a)
  factor=1+f*(.12*(.5+.5*np.cos(phase))**4-.045)
  c[:,:3]=np.uint8(np.clip(c[:,:3]*factor[:,None],0,255))
 return c
