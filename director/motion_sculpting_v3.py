"""Reduced-order coupled secondary motion. Metres, seconds, NumPy only."""
from dataclasses import dataclass
import numpy as np
from director.motion_sculpting_v2 import finite, length

@dataclass(frozen=True)
class Material:
    mass: float=1.
    hz: float=3.
    damping: float=.65
    gain: float=.04
    cap: float=.12
    echo: float=.25
    fast: float=.045
    slow: float=.18

MATERIALS={
    'hair':Material(.4,4,.55,.035,.08,.25,.025,.12),
    'light_cloth':Material(.6,2.5,.5,.06,.20,.35,.04,.20),
    'heavy_cloth':Material(1.8,1.7,.85,.045,.16,.45,.08,.32),
    'leather':Material(1.2,4,.9,.015,.035,.15),
    'fur':Material(.4,5,.75,.018,.04,.2),
    'rigid':Material(2,8,1,0,0,0),
    'armor':Material(1.5,5,.85,.008,.02,.1),
    'feather':Material(.3,3,.6,.05,.13,.3),
    'energy':Material(.3,2,.4,.09,.24,.5),
}

@dataclass
class State:
    x: np.ndarray
    v: np.ndarray
    fast: np.ndarray
    slow: np.ndarray

class Graph:
    """Symmetric passive spring graph with mass-normalized modal integration.
    Locked guides are eliminated from the solve; their authored offset is zero.
    Edges are (i,j,stiffness), nonnegative. Driver is acceleration in m/s^2.
    """
    def __init__(self, materials, edges, locked=()):
        self.n=len(materials)
        if not 1<=self.n<=256: raise ValueError('1..256 guides required')
        a=finite([[m.mass,m.hz,m.damping,m.gain,m.cap,m.echo,m.fast,m.slow] for m in materials],(self.n,8))
        if np.any(a<0) or np.any(a[:,[0,1,2,6,7]]<=0) or np.any(a[:,5]>1) or np.any(a[:,2]>1) or np.any(a[:,1]>30) or np.any(a[:,0]<.01): raise ValueError('Invalid material')
        self.params=a; self.lock=a[:,4]==0
        for i in locked:
            if not isinstance(i,(int,np.integer)) or not 0<=i<self.n: raise ValueError('Invalid anchor')
            self.lock[i]=True
        self.free=np.flatnonzero(~self.lock); m,hz=a[:,:2].T; self.mass=m
        K=np.diag(m*(2*np.pi*hz)**2)
        for i,j,k in edges:
            if not isinstance(i,(int,np.integer)) or not isinstance(j,(int,np.integer)) or not 0<=i<self.n or not 0<=j<self.n or i==j or not np.isfinite(k) or not 0<=k<=1e5: raise ValueError('Invalid edge')
            K[i,i]+=k; K[j,j]+=k; K[i,j]-=k; K[j,i]-=k
        self.K=K; self.sqrt=np.sqrt(m[self.free])[:,None]
        eig,self.U=np.linalg.eigh(K[np.ix_(self.free,self.free)]/(self.sqrt@self.sqrt.T))
        self.w=np.sqrt(eig)[:,None]; self.z=(self.U**2).T@a[self.free,2]; self.z=self.z[:,None]
        if not np.isfinite(self.w).all() or np.any(self.w<=0): raise ValueError('Invalid graph spectrum')

    def reset(self):
        return State(*(np.zeros((self.n,3)) for _ in range(4)))

    def energy(self,s):
        return float((np.sum(self.mass[:,None]*s.v**2)+np.sum(s.x*(self.K@s.x)))/2)

    def step(self,s,driver,dt,intensity=1.,echo=True):
        if not np.isfinite([dt,intensity]).all() or not 0<dt<=1 or not 0<=intensity<=3: raise ValueError('Invalid step')
        d=finite(driver,(self.n,3)); x,v,f,g=(finite(t,(self.n,3)).copy() for t in (s.x,s.v,s.fast,s.slow))
        if intensity==0: return self.reset()
        # Bounded external target. Echo mixes two causal low-pass histories.
        mass,hz,z,gain,cap,mix,tfast,tslow=self.params.T
        target=-d*gain[:,None]*intensity; target*=np.minimum(1,cap/np.maximum(length(target),1e-15))[:,None]
        for arr in (x,v,f,g,target): arr[self.lock]=0
        # Exact constant-force modal response; approximate varying echo force by substeps.
        steps=max(1,int(np.ceil(dt*240-1e-10))) if echo else 1; h=dt/steps
        w,z=self.w,self.z; wd=w*np.sqrt(np.maximum(0,1-z*z)); decay=np.exp(-z*w*h)
        c=np.cos(wd*h); si=h*np.sinc(wd*h/np.pi)
        af=-np.expm1(-h/tfast[:,None]); ag=-np.expm1(-h/tslow[:,None])
        for _ in range(steps):
            f+=af*(target-f); g+=ag*(target-g)
            drive=(1-mix[:,None])*target+mix[:,None]*(.65*f+.35*g) if echo else target
            u=self.U.T@(x[self.free]*self.sqrt); vel=self.U.T@(v[self.free]*self.sqrt)
            force=self.U.T@(mass[self.free,None]*(2*np.pi*hz[self.free,None])**2*drive[self.free]/self.sqrt)
            eq=force/(w*w); y=u-eq
            x[self.free]=(self.U@(eq+decay*(y*c+(vel+z*w*y)*si)))/self.sqrt
            v[self.free]=(self.U@(decay*(vel*c-(w*w*y+z*w*vel)*si)))/self.sqrt
            # Hard cap with outward velocity removed. Local constraint, not energy proof under clipping.
            r=length(x); hit=r>cap; x*=np.minimum(1,cap/np.maximum(r,1e-15))[:,None]
            normal=x/np.maximum(length(x)[:,None],1e-15); outward=np.maximum(0,np.sum(v*normal,axis=1)); v[hit]-=outward[hit,None]*normal[hit]
        return State(x,v,f,g)

    def checkpoint(self,s):
        return {k:getattr(s,k).tolist() for k in ('x','v','fast','slow')}

    def restore(self,data):
        return State(*(finite(data[k],(self.n,3)).copy() for k in ('x','v','fast','slow')))


def acceleration(positions,dt):
    p=np.asarray(positions,float)
    if p.ndim!=3 or p.shape[-1]!=3 or len(p)<3 or not np.isfinite(p).all() or not np.isfinite(dt) or dt<=0: raise ValueError('Invalid trajectory')
    return np.gradient(np.gradient(p,dt,axis=0),dt,axis=0)


def sphere_guard(p,d,spheres):
    """Clip vertex displacement segments before new sphere entry. Baseline-inside
    vertices are frozen for that sphere. Not triangle or self-collision detection."""
    d=d.copy(); count=0
    for center,radius in spheres:
        c=finite(center,(3,)); r=float(radius)
        if not np.isfinite(r) or r<=0: raise ValueError('Invalid sphere')
        q=p-c; a=np.sum(d*d,axis=1); b=np.sum(q*d,axis=1); c2=np.sum(q*q,axis=1)-r*r
        disc=b*b-a*c2; t=(-b-np.sqrt(np.maximum(disc,0)))/np.maximum(a,1e-30)
        hit=(a>1e-30)&(disc>=0)&(t>=0)&(t<=1)&(b<0); inside=c2<0
        scale=np.where(inside,0,np.where(hit,np.maximum(0,t-1e-7),1)); count+=int(np.count_nonzero(scale<1)); d*=scale[:,None]
    return d,count


def deform(field,posed,state,guide_ids,weights,spheres=(),intensity=1.,**limits):
    p=finite(posed,field.rest.shape); ids=np.asarray(guide_ids); w=finite(weights,ids.shape)
    if ids.ndim!=2 or ids.shape[0]!=len(p) or not ids.shape[1] or ids.dtype.kind not in 'iu' or ids.min()<0 or ids.max()>=len(state.x) or np.any(w<0) or not np.allclose(w.sum(1),1) or not np.isfinite(intensity) or not 0<=intensity<=3: raise ValueError('Invalid guide map')
    d=field.bound(np.sum(state.x[ids]*w[...,None],axis=1)*field.params[:,4,None]*intensity)
    d,count=sphere_guard(p,d,spheres); result,report=field.guard(p,d,**limits); report['proxy_clamps']=count
    return result,report
