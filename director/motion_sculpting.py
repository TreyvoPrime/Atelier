"""Motion Sculpting V1: deterministic local-quaternion enhancement (NumPy only).
Quaternion convention wxyz; positions in metres; time in seconds. No source mutation.
"""
from dataclasses import dataclass
import numpy as np


def mul(a, b):
    w, v = a[..., :1], a[..., 1:]
    s, u = b[..., :1], b[..., 1:]
    return np.concatenate((w*s-np.sum(v*u, axis=-1, keepdims=True), w*u+s*v+np.cross(v,u)), axis=-1)


def inv(q):
    return q*np.array([1.,-1.,-1.,-1.])


def log(q):
    q=np.where(q[..., :1]<0,-q,q)
    n=np.linalg.norm(q[...,1:],axis=-1,keepdims=True)
    return q[...,1:]*np.divide(2*np.arctan2(n,q[...,:1]),n,out=np.full_like(n,2.),where=n>1e-12)


def exp(v):
    a=np.linalg.norm(v,axis=-1,keepdims=True)
    return np.concatenate((np.cos(a/2),v*.5*np.sinc(a/(2*np.pi))),axis=-1)


def rotate(q,v):
    return v+2*np.cross(q[...,1:],np.cross(q[...,1:],v)+q[...,:1]*v)


def norm(v):
    return np.linalg.norm(v,axis=-1)


@dataclass(frozen=True)
class Rig:
    names: tuple
    parents: tuple
    offsets: np.ndarray
    weights: np.ndarray
    limits: np.ndarray  # maximum deviation from source in radians, NOT anatomical limits
    contacts: tuple=()
    radii: tuple=()  # optional joint sphere proxy, metres

    def validate(self):
        n=len(self.names)
        if not n or len(set(self.names))!=n or len(self.parents)!=n or self.parents[0]!=-1 or any(not 0<=p<i for i,p in enumerate(self.parents) if i):
            raise ValueError('Expected unique names and ordered single-root hierarchy')
        for a,shape in [(self.offsets,(n,3)),(self.weights,(n,)),(self.limits,(n,))]:
            if np.shape(a)!=shape or not np.isfinite(a).all(): raise ValueError('Invalid rig array')
        if np.any(self.weights<0) or np.any(self.weights>1) or np.any(self.limits<0) or np.any(self.limits>np.pi): raise ValueError('Invalid weights or limits')
        if any(not 0<=i<n for i in self.contacts): raise ValueError('Invalid contact index')
        if len(self.radii) and (len(self.radii)!=n or not np.isfinite(self.radii).all() or min(self.radii)<0): raise ValueError('Invalid radii')


@dataclass(frozen=True)
class Genome:
    intensity: float=0.8
    radius: int=3  # temporal neighbourhood, samples
    gesture: float=1.0


def validate(rig,q,root,fps):
    rig.validate(); q=np.asarray(q,dtype=float); root=np.asarray(root,dtype=float)
    if q.ndim!=3 or q.shape[1:]!=(len(rig.names),4) or len(q)<3 or root.shape!=(len(q),3) or not np.isfinite(q).all() or not np.isfinite(root).all() or not np.isfinite(fps) or fps<=0: raise ValueError('Invalid clip')
    if not np.allclose(norm(q),1,atol=1e-5): raise ValueError('Non-unit quaternion')
    return q/norm(q)[...,None],root.copy()


def fk(rig,q,root):
    p=np.empty(q.shape[:-1]+(3,)); g=np.empty_like(q)
    p[:,0]=root; g[:,0]=q[:,0]
    for i,parent in enumerate(rig.parents[1:],1):
        p[:,i]=p[:,parent]+rotate(g[:,parent],rig.offsets[i]); g[:,i]=mul(g[:,parent],q[:,i])
    return p,g


def analyse(rig,q,root,fps,ground=0.,contact_height=.035,contact_speed=.12):
    q,root=validate(rig,q,root,fps); p,_=fk(rig,q,root)
    v=np.gradient(p,1/fps,axis=0); a=np.gradient(v,1/fps,axis=0)
    angular=log(mul(inv(q[:-1]),q[1:]))*fps
    speed=norm(v); energy=np.sqrt(np.mean(speed**2,axis=1)); threshold=max(float(np.quantile(energy,.7))*.35,1e-5)
    rate=np.gradient(energy); phase=np.where(energy<threshold,'settled',np.where(rate>threshold*.12,'preparation',np.where(rate<-threshold*.12,'follow_through','primary')))
    contact=np.zeros(q.shape[:2],bool)
    for j in rig.contacts: contact[:,j]=(np.abs(p[:,j,2]-ground)<=contact_height)&(speed[:,j]<=contact_speed)
    return dict(positions=p,velocity=v,acceleration=a,angular_velocity=angular,energy=energy,phase=phase,contacts=contact,centroid=p.mean(axis=1))


def proxy_overlap(rig,p):
    """Joint spheres only; excludes parent/child pairs. Not mesh collision."""
    if not len(rig.radii): return np.zeros((len(p),0))
    out=[]
    for i in range(len(rig.names)):
        for j in range(i):
            if rig.parents[i]==j or rig.parents[i]==rig.parents[j]: continue
            out.append(np.maximum(0,rig.radii[i]+rig.radii[j]-norm(p[:,i]-p[:,j])))
    return np.stack(out,axis=1) if out else np.zeros((len(p),0))


def sculpt(rig,q,root,fps,genome=Genome(),ground=0.,contact_tolerance=.003):
    q,root=validate(rig,q,root,fps)
    if not np.isfinite([genome.intensity,genome.gesture,ground,contact_tolerance]).all() or not 0<=genome.intensity<=2 or not 0<=genome.gesture<=2 or not isinstance(genome.radius,int) or not 1<=genome.radius<=30 or contact_tolerance<0: raise ValueError('Invalid sculpt settings')
    original=analyse(rig,q,root,fps,ground); p0=original['positions']; contacts=original['contacts']; T,J=q.shape[:2]
    # Symmetric local rotational residual: exaggerate deviations from nearby poses.
    delta=np.zeros((T,J,3)); count=np.zeros((T,1,1)); idx=np.arange(T)
    for shift in range(-genome.radius,genome.radius+1):
        if not shift: continue
        near=np.clip(idx+shift,0,T-1); w=1/(1+abs(shift)); delta-=w*log(mul(inv(q),q[near])); count+=w
    delta=delta/count*genome.intensity*genome.gesture*rig.weights[None,:,None]
    delta*=np.minimum(1,rig.limits[None,:]/np.maximum(norm(delta),1e-12))[...,None]
    # Root and explicit identity locks remain untouched. Preserve contact chains,
    # with a smooth guard band around contact events to avoid abrupt toggles.
    delta[:,0]=0; gate=np.ones((T,J))
    for j in rig.contacts:
        locked=contacts[:,j]; chain=[]; k=j
        while k>=0: chain.append(k); k=rig.parents[k]
        for shift in range(-2,3):
            affected=locked[np.clip(idx+shift,0,T-1)]
            for k in chain: gate[affected,k]=np.minimum(gate[affected,k],abs(shift)/3)
    delta*=gate[...,None]; delta[[0,-1]]=0
    baseline_overlap=proxy_overlap(rig,p0)
    # Whole-clip backtracking keeps temporal changes coherent. Preserve existing
    # imperfections rather than pretending this is a full IK/collision repair.
    for scale in (1.,.5,.25,.125,0.):
        candidate=mul(q,exp(delta*scale)); p,_=fk(rig,candidate,root)
        if np.any(norm(p-p0)[contacts]>contact_tolerance): continue
        if any(np.any(p[:,j,2]<np.minimum(p0[:,j,2],ground)-contact_tolerance) for j in rig.contacts): continue
        if np.any(proxy_overlap(rig,p)>baseline_overlap+contact_tolerance): continue
        break
    return candidate,{'scale':scale,'max_rotation_deg':float(np.degrees(norm(delta*scale)).max()),'contact_samples':int(contacts.sum()),'max_contact_drift_m':float(norm(p-p0)[contacts].max()) if contacts.any() else None,'original':original,'positions':p}


def silhouette(positions,view_right,view_up):
    """Orthographic joint projection diagnostic, not a raster silhouette score."""
    right=np.asarray(view_right,float); up=np.asarray(view_up,float)
    if right.shape!=(3,) or up.shape!=(3,) or not np.isfinite([right,up]).all() or not np.isclose(norm(right),1) or not np.isclose(norm(up),1) or abs(right@up)>1e-6: raise ValueError('Expected orthonormal camera axes')
    xy=np.stack((positions@right,positions@up),axis=-1)
    return {'projected_joints':xy,'extent':np.ptp(xy,axis=1)}
