"""Study 3: shared seconds-domain controls and bounded secondary dynamics.
Reuses Pose Intelligence, Motion Sculpting V3 and RC7 flame geometry.
Actual skeletal trajectories are supplied by the caller; no renderer dependency.
"""
from functools import lru_cache
from dataclasses import dataclass
import hashlib,json
import numpy as np
from studio.pose_intelligence import pose,face
from director.motion_sculpting_v3 import Graph,MATERIALS,acceleration
from studio.flame_sculpting_rc7 import sculpt
HZ=120
DURATION=8
EVENTS={'notice':.32,'gather':.88,'activate':1.46,'spirit_peak':1.95,'sweep':2.32,'counter_sweep':4.03,'recover':6.25,'resolve':8.}
FILTER_KEYS=('lean','pitch','head_yaw','head_pitch','shoulder_bias','left','right','curl_L','curl_R','shift','yaw','crouch','weight_shift','cape')
@lru_cache(maxsize=8192)
def _control(t):
    d=pose(t);w=np.array([1,4,6,4,1],float)/16
    a=[pose(float(np.clip(t+x,0,8))) for x in (-.032,-.016,0,.016,.032)]
    strength=min(1.,t/.05,(8-t)/.05)
    for k in FILTER_KEYS:d[k]=float((1-strength)*d[k]+strength*sum(wi*p[k] for wi,p in zip(w,a)))
    return d

def controls(t):
    if not np.isfinite(t):raise ValueError('nonfinite time')
    return _control(float(np.clip(t,0,8))).copy()

def facial(t):
    t=float(np.clip(t,0,8));d=face(t);a=face(max(0,t-.018));b=face(min(8,t+.018))
    for k in ('brow_knit','brow_raise','inner_brow','lip_press','mouth_open','asymmetric_smile'):
        d[k]=.25*a[k]+.5*d[k]+.25*b[k]
    return d

def hemisphere(q):
    """Normalize and choose continuous signs for XYZW quaternion samples."""
    q=np.asarray(q,float).copy()
    if q.ndim<2 or q.shape[-1]!=4 or not np.isfinite(q).all():raise ValueError('quaternions')
    n=np.linalg.norm(q,axis=-1,keepdims=True)
    if np.any(n<1e-10):raise ValueError('zero quaternion')
    q/=n
    for i in range(1,len(q)):q[i]*=np.where(np.sum(q[i]*q[i-1],axis=-1,keepdims=True)<0,-1,1)
    return q

@dataclass(frozen=True)
class Performance:
    asset_sha256:str
    names:tuple
    positions:np.ndarray
    def __post_init__(self):
        p=np.asarray(self.positions,float)
        if len(self.asset_sha256)!=64 or any(c not in '0123456789abcdef' for c in self.asset_sha256) or len(set(self.names))!=len(self.names) or p.shape!=(HZ*DURATION+1,len(self.names),3) or not np.isfinite(p).all():raise ValueError('performance contract')
        p=p.copy();p.flags.writeable=False;object.__setattr__(self,'positions',p)
    def point(self,name,t):
        u=float(np.clip(t,0,DURATION))*HZ;i=min(len(self.positions)-2,int(u));f=u-i;j=self.names.index(name);return self.positions[i,j]*(1-f)+self.positions[i+1,j]*f
    def secondary(self):
        """V3 modal graph with independent shoulder drivers. Bone offsets, not cloth collision."""
        ids=[self.names.index(k) for k in ('head','chest','upper_arm_L','upper_arm_R')]
        a=acceleration(self.positions[:,ids],1/HZ)
        g=Graph([MATERIALS['hair'],MATERIALS['heavy_cloth'],MATERIALS['light_cloth'],MATERIALS['light_cloth']],[(0,1,12),(1,2,24),(1,3,24)])
        s=g.reset();out=[]
        for x in a:
            s=g.step(s,x,1/HZ,intensity=1.25)
            out.append([np.clip(s.x[0,1]*3.2,-.22,.22),np.clip(s.x[1,1]*2.6,-.28,.28),np.clip(s.x[0,0]*2.3,-.18,.18),np.clip(s.x[1,0]*2.2,-.22,.22)])
        return np.array(out)
    def signal(self,name,t,lag=.075,cap=.20):
        p=self.point(name,t);past=self.point(name,t-lag);future=self.point(name,t+lag);v=(future-past)/max(min(8,t+lag)-max(0,t-lag),1e-9);d=past-p;d*=min(1,cap/max(np.linalg.norm(d),1e-12));return p,v,d
    def fingerprint(self):
        h=hashlib.sha256(self.asset_sha256.encode());h.update(json.dumps(self.names).encode());h.update(self.positions.astype('<f8').tobytes());return h.hexdigest()

def reactive_flame(seed,t,energy,velocity,trail,sections=24):
    """Preserve RC7 topology; add bounded wrist-driven shear."""
    velocity=np.asarray(velocity,float);trail=np.asarray(trail,float)
    if velocity.shape!=(3,) or trail.shape!=(3,) or not np.isfinite([velocity,trail]).all():raise ValueError('motion signal')
    v,f,uv=sculpt(seed,t,energy,float(np.clip(velocity[0],-5,5)),sections);d=trail.copy();d*=min(1,.20/max(np.linalg.norm(d),1e-12))
    v+=v[:,2,None]**1.65*(d*1.8)[None,:]
    return v,f,uv
