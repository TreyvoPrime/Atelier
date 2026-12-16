"""V2: bounded post-skin deformation in one consistent metre-space frame."""
from dataclasses import dataclass
import numpy as np
import heapq


def length(x):
    return np.linalg.norm(x, axis=-1)


def finite(x, shape):
    a = np.asarray(x, dtype=float)
    if a.shape != shape or not np.isfinite(a).all():
        raise ValueError('Invalid array shape or value')
    return a


@dataclass(frozen=True)
class Material:
    lag: float = .04          # seconds
    stretch: float = .08      # seconds per metre
    limit: float = .06        # metres
    recovery: float = .08     # seconds
    flexibility: float = 1.


class Field:
    """Cache topology, normalized sparse bone influences, and blended material maps."""
    def __init__(self, vertices, faces, bone_ids, weights, materials, mix, protected, blend=4, falloff_m=.12):
        n = len(vertices)
        self.rest = finite(vertices, (n, 3)).copy()
        f = np.asarray(faces)
        if n < 3 or f.ndim != 2 or f.shape[1] != 3 or not len(f) or f.dtype.kind not in 'iu' or f.min() < 0 or f.max() >= n:
            raise ValueError('Expected triangle indices')
        self.faces = f.copy()
        ids = np.asarray(bone_ids)
        if ids.ndim != 2 or ids.shape[0] != n or not ids.shape[1] or ids.dtype.kind not in 'iu' or ids.min() < 0:
            raise ValueError('Invalid bone indices')
        self.ids = ids.copy()
        self.weights = finite(weights, ids.shape).copy()
        if np.any(self.weights < 0) or not np.allclose(self.weights.sum(1), 1):
            raise ValueError('Weights must sum to one')
        self.lock = np.asarray(protected, dtype=bool).copy()
        if self.lock.shape != (n,) or not isinstance(blend, int) or not 0 <= blend <= 32:
            raise ValueError('Invalid mask or blend')
        if not np.isfinite(falloff_m) or falloff_m <= 0:
            raise ValueError('Invalid falloff distance')
        values = finite([[m.lag,m.stretch,m.limit,m.recovery,m.flexibility] for m in materials], (len(materials),5))
        if not len(values) or np.any(values < 0) or np.any(values[:,3] <= 0) or np.any(values[:,4] > 1):
            raise ValueError('Invalid material')
        mix = finite(mix, (n,len(materials))).copy()
        if np.any(mix < 0) or not np.allclose(mix.sum(1),1):
            raise ValueError('Material weights must sum to one')
        directed = np.concatenate((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]))
        self.edges, inverse, counts = np.unique(np.sort(directed,axis=1),axis=0,return_inverse=True,return_counts=True)
        orientation = np.bincount(inverse,weights=np.where(directed[:,0]<directed[:,1],1.,-1.))
        self.closed = bool(np.all(counts==2) and np.all(orientation==0))
        i,j = self.edges.T
        self.i,self.j = np.r_[i,j],np.r_[j,i]
        self.degree = np.maximum(1,np.bincount(self.i,minlength=n))
        # Truncated multi-source geodesic distance on mesh edges, measured in metres.
        # Fixed physical transition width avoids shrinking the lock falloff on dense meshes.
        order=np.argsort(self.i,kind='stable'); src=self.i[order]; dst=self.j[order]
        distances=length(self.rest[src]-self.rest[dst]); starts=np.r_[0,np.cumsum(np.bincount(src,minlength=n))]
        dist=np.full(n,falloff_m); dist[self.lock]=0
        queue=[(0.,int(k)) for k in np.flatnonzero(self.lock)]; heapq.heapify(queue)
        while queue:
            d,k=heapq.heappop(queue)
            if d!=dist[k]: continue
            for ix in range(starts[k],starts[k+1]):
                j=int(dst[ix]); v=d+distances[ix]
                if v<dist[j]: dist[j]=v; heapq.heappush(queue,(v,j))
        u=np.clip(dist/falloff_m,0,1); gate=u*u*(3-2*u)
        # Jacobi material mixing; preserve explicit lock and per-vertex cap.
        original_cap=mix@values[:,2]
        for _ in range(blend):
            for k in range(mix.shape[1]):
                avg = np.bincount(self.i,weights=mix[self.j,k],minlength=n)/self.degree
                mix[:,k] = np.where(self.degree==1,mix[:,k],.5*mix[:,k]+.5*avg)
        self.params = mix@values
        self.params[:,4] *= gate
        self.params[:,2] = np.minimum(self.params[:,2], original_cap)
        self.params[self.lock,2] = 0
        self._geometry(self.rest)  # reject degenerate reference

    def _geometry(self, p):
        a,b,c = p[self.faces].transpose(1,0,2)
        cross = np.cross(b-a,c-a); area = length(cross)
        edges = length(p[self.edges[:,0]]-p[self.edges[:,1]])
        if np.any(area <= 1e-12) or np.any(edges <= 1e-9):
            raise ValueError('Degenerate mesh')
        # Signed volume; meaningful only for consistently oriented closed shell.
        center=p.mean(0); volume=float(np.sum(np.einsum('ij,ij->i',a-center,np.cross(b-center,c-center)))/6) if self.closed else None
        return cross,area,edges,volume

    def target(self, posed, pivots, linear, angular, intensity=1.):
        p=finite(posed,self.rest.shape); b=len(pivots)
        pivots=finite(pivots,(b,3)); linear=finite(linear,(b,3)); angular=finite(angular,(b,3))
        if self.ids.max()>=b or not np.isfinite(intensity) or not 0<=intensity<=3:
            raise ValueError('Invalid driver or intensity')
        d=np.zeros_like(p)
        lag,stretch,cap,tau,flex=self.params.T
        for k in range(self.ids.shape[1]):
            ids=self.ids[:,k]; r=p-pivots[ids]
            v=linear[ids]+np.cross(angular[ids],r)
            speed=length(v); u=v/np.maximum(speed[:,None],1e-12)
            parallel=np.sum(r*u,axis=1)[:,None]*u
            strain=np.clip(stretch*speed,0,.35)
            # Unblended directional stretch has unit determinant; regional blending does not.
            squeeze=1/np.sqrt(1+strain)-1
            d+=self.weights[:,k,None]*(-lag[:,None]*v+strain[:,None]*parallel+squeeze[:,None]*(r-parallel))
        return self.bound(d*flex[:,None]*intensity)

    def bound(self, d):
        cap=self.params[:,2]
        out=d*np.minimum(1,cap/np.maximum(length(d),1e-15))[:,None]
        out[self.lock]=0
        return out

    def recover(self, state, previous, target, dt):
        """Exact first-order response for linearly interpolated targets over dt."""
        if not np.isfinite(dt) or dt<=0: raise ValueError('Invalid time step')
        state=finite(state,self.rest.shape); previous=finite(previous,self.rest.shape); target=finite(target,self.rest.shape)
        x=dt/self.params[:,3,None]; a=-np.expm1(-x)
        slope=np.where(x<1e-4,x/2-x*x/6,1-a/x)
        return self.bound((1-a)*state+a*previous+slope*(target-previous))

    def guard(self, posed, displacement, edge_limit=.25, min_area=.5, volume_limit=.04, ground=None):
        p=finite(posed,self.rest.shape); d=self.bound(finite(displacement,self.rest.shape))
        if not 0<edge_limit<1 or not 0<min_area<=1 or not 0<=volume_limit<1 or (ground is not None and not np.isfinite(ground)):
            raise ValueError('Invalid integrity limits')
        n0,a0,e0,v0=self._geometry(p)
        for scale in (1.,.5,.25,.125,.0625,0.):
            q=p+scale*d
            try: n,a,e,v=self._geometry(q)
            except ValueError: continue
            ratio=e/e0; ar=a/a0
            vr=abs(v/v0-1) if v0 is not None and abs(v0)>1e-12 else None
            if np.any(abs(ratio-1)>edge_limit) or np.any(ar<min_area) or np.any(np.einsum('ij,ij->i',n,n0)<=0): continue
            if vr is not None and vr>volume_limit: continue
            if ground is not None and np.any(q[:,2]<np.minimum(p[:,2],ground)-1e-8): continue
            return q,dict(scale=scale,peak_m=float(length(q-p).max()),edge_change=float(abs(ratio-1).max()),min_area_ratio=float(ar.min()),volume_change=vr)
        raise RuntimeError('Baseline failed integrity guard')


    def step(self, posed, pivots, linear, angular, state, previous, dt, intensity=1., **limits):
        """Advance one sample; accepted displacement feeds the next sample.

        Intensity zero is a hard bypass, including residual state. Drivers must
        describe motion in the same metre-space frame as the posed mesh. Use
        root-relative drivers when rigid character travel should not stylize.
        """
        target = self.target(posed,pivots,linear,angular,intensity)
        if intensity == 0:
            state = np.zeros_like(target)
            if not np.isfinite(dt) or dt<=0: raise ValueError('Invalid time step')
        else:
            state = self.recover(state,previous,target,dt)
        result, report = self.guard(posed,state,**limits)
        return result,result-np.asarray(posed,float),target,report

def protect_ancestors(rig, protected_names):
    """Opt-in V1 guard: preserve authored rotations of protected ancestor chains."""
    from dataclasses import replace
    rig.validate(); weights=rig.weights.copy()
    for name in protected_names:
        j=rig.names.index(name)
        while j>=0:
            weights[j]=0; j=rig.parents[j]
    return replace(rig,weights=weights)
