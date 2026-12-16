"""Reusable authored locomotion and scene-time diagnostics. Metres, +Z up, -Y forward.
Not autonomous navigation, a physics solver, or a Blender renderer.
"""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import numpy as np


def smooth(u):
    u=np.clip(u,0,1);return u*u*(3-2*u)

@dataclass(frozen=True)
class Gait:
    stride:float=.85
    duty:float=.43
    lift:float=.21
    width:float=.22
    bob:float=.045
    lean:float=.16
    def __post_init__(self):
        if not np.isfinite([self.stride,self.duty,self.lift,self.width,self.bob,self.lean]).all() or self.stride<=0 or not .2<=self.duty<=.8 or min(self.lift,self.width,self.bob)<0:raise ValueError('gait')

WALK=Gait(.85,.64,.105,.22,.025,.06)
RUN=Gait(1.65,.42,.28,.22,.065,.22)

@dataclass(frozen=True)
class Track:
    """Artist-authored one-dimensional travel. Smooth speeds and analytic displacement."""
    times:tuple
    speeds:tuple
    def __post_init__(self):
        t=np.asarray(self.times);v=np.asarray(self.speeds)
        if t.ndim!=1 or v.shape!=t.shape or len(t)<2 or t[0]!=0 or not np.isfinite(np.r_[t,v]).all() or np.any(np.diff(t)<=0) or np.any(v<0):raise ValueError('track')
    def sample(self,t):
        t=float(np.clip(t,0,self.times[-1]));x=np.asarray(self.times);v=np.asarray(self.speeds);h=np.diff(x);i=min(len(h)-1,max(0,np.searchsorted(x,t,side='right')-1));u=(t-x[i])/h[i]
        d=np.sum(h[:i]*(v[:i]+v[1:i+1])/2)+h[i]*(v[i]*u+(v[i+1]-v[i])*(u**3-.5*u**4))
        return float(d),float(v[i]+(v[i+1]-v[i])*smooth(u))


def gait_sample(distance,gait,ground=lambda x,y:0.):
    """Distance-driven phase, world-fixed stance target and C1 swing interpolation."""
    result={};phase=distance/gait.stride
    for name,sign,offset in [('L',-1,0),('R',1,.5)]:
        q=phase+offset;k=np.floor(q);u=q-k;plant=(k-offset+gait.duty*.5)*gait.stride;stance=u<gait.duty
        w=float(np.clip((u-gait.duty)/(1-gait.duty),0,1));y=-(plant+(0 if stance else gait.stride*smooth(w)));x=sign*gait.width*.5;z=ground(x,y)+(0 if stance else gait.lift*np.sin(np.pi*w)**2)
        result[name]={'target':np.array([x,y,z]),'contact':bool(stance),'phase':float(u),'cycle':int(k)}
    return result


def pose_controls(t,track,gait):
    d,v=track.sample(t);p=d/gait.stride;f=2*np.pi*p;activity=float(np.clip(v/.6,0,1));return {'distance':d,'speed':v,'bob':gait.bob*np.cos(2*f)*activity,'lean':gait.lean*activity,'twist':.11*np.sin(f)*activity,'swing':.66*np.sin(f)*activity,'breath':.04+.09*activity,'feet':gait_sample(d,gait)}


def attachment(matrix,offset):
    m=np.asarray(matrix,float);o=np.asarray(offset,float)
    if m.shape!=(4,4) or o.shape!=(3,) or not np.isfinite(np.r_[m.ravel(),o]).all():raise ValueError('attachment')
    return (m@np.r_[o,1])[:3]


def reaction(actor_id,event_id,t,event_time):
    """Deterministic staggered *acting* responses to authored scene cues."""
    seed=int.from_bytes(hashlib.sha256(f'{actor_id}:{event_id}'.encode()).digest()[:8],'little');rng=np.random.default_rng(seed);delay=float(rng.uniform(.12,.8));duration=float(rng.uniform(.7,1.7));strength=float(rng.uniform(.25,.9));u=(t-event_time-delay)/duration
    return {'delay':delay,'intensity':strength*float(np.sin(np.pi*np.clip(u,0,1))**2),'duration':duration}


def camera_target(track,t,height=1.3,lookahead=.12):
    """Authored dolly framing; no avoidance or route planning."""
    d,_=track.sample(t);lead,_=track.sample(t+lookahead);return np.array([3.8,-d-2.4,1.65]),np.array([0,-lead,height])


def overlaps(boxes):
    """Sampled AABB overlap diagnostics only; not exact mesh collision."""
    a=np.asarray(boxes,float)
    if a.ndim!=3 or a.shape[1:]!=(2,3) or not np.isfinite(a).all() or np.any(a[:,0]>a[:,1]):raise ValueError('bounds')
    order=np.argsort(a[:,0,0]);active=[];hits=[]
    for i in order:
        active=[j for j in active if a[j,1,0]>a[i,0,0]]
        for j in active:
            if np.all(np.minimum(a[j,1],a[i,1])>np.maximum(a[j,0],a[i,0])):hits.append(tuple(sorted((int(i),int(j)))))
        active.append(i)
    return sorted(hits)


def editorial_report(shots,duration):
    """Validate authored cuts and contiguous shot coverage; no automatic editing."""
    if not shots or not np.isfinite(duration) or duration<=0:raise ValueError('shots')
    issues=[];end=0
    for name,start,stop in shots:
        if not np.isfinite([start,stop]).all() or stop<=start or abs(start-end)>1e-6:issues.append(name)
        end=stop
    if abs(end-duration)>1e-6:issues.append('coverage')
    return issues
