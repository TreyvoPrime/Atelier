"""Fursona V1: deterministic review geometry and anatomical rig plans.

Coordinates: metres, +Y forward, +Z up. No provider calls or production approval.
"""
from dataclasses import dataclass, asdict
import hashlib
import json
import math
import re

import numpy as np

VERSION = "fursona-v1.0"
PRESETS = {
    "black_wolf": dict(family="canine", length=1.65, height=0.95,
                       width=0.43, coat=[0.055, 0.07, 0.10],
                       accent=[0.35, 0.68, 0.95], spirit=True),
    "phoenix": dict(family="avian", length=1.25, height=0.95,
                    width=2.6, coat=[0.64, 0.12, 0.035],
                    accent=[1.0, 0.48, 0.08], spirit=True),
}
CORNERS = np.array([(i,j,k) for i in (0,1) for j in (0,1) for k in (0,1)])
EDGES = [(i,j) for i in range(8) for j in range(i+1,8)
         if np.abs(CORNERS[i]-CORNERS[j]).sum() == 1]


@dataclass(frozen=True)
class Creature:
    id: str
    family: str
    length: float
    height: float
    width: float
    coat: tuple
    accent: tuple
    spirit: bool = False

    def __post_init__(self):
        if not isinstance(self.id, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", self.id):
            raise ValueError("invalid creature id")
        if self.family not in ("canine", "avian"):
            raise ValueError("unsupported anatomy family")
        for n in (self.length, self.height, self.width):
            if isinstance(n,bool) or not isinstance(n,(float,int)) or not math.isfinite(n) or not .15 <= n <= 6:
                raise ValueError("dimensions must be finite metres in [.15,6]")
        for c in (self.coat, self.accent):
            if not isinstance(c,(tuple,list)) or len(c)!=3 or any(
                    isinstance(v,bool) or not isinstance(v,(int,float)) or
                    not math.isfinite(v) or not 0<=v<=1 for v in c):
                raise ValueError("colors must be linear RGB triples")
        if type(self.spirit) is not bool:
            raise ValueError("spirit must be boolean")
        object.__setattr__(self,"coat",tuple(self.coat))
        object.__setattr__(self,"accent",tuple(self.accent))

    def digest(self, resolution):
        data=json.dumps([VERSION,asdict(self),resolution],sort_keys=True,
                        separators=(",",":"),allow_nan=False)
        return hashlib.sha256(data.encode()).hexdigest()


def preset(name):
    if name not in PRESETS:
        raise ValueError("unknown preset")
    return Creature(id=name, **PRESETS[name])


def anatomy(spec):
    """Return ellipsoid fields, tapered segment fields, and parented rest bones."""
    L,H,W=spec.length,spec.height,spec.width
    ell,seg,bones=[],[],[]
    def point(p):
        return (p[0]*W,p[1]*L,p[2]*H)
    def e(p,r):
        ell.append((point(p),point(r)))
    def s(a,b,ra,rb):
        scale=min(L,H,W)
        seg.append((point(a),point(b),ra*scale,rb*scale))
    def bone(name,a,b,parent=None):
        bones.append(dict(name=name,head=point(a),tail=point(b),parent=parent))
    if spec.family=="canine":
        e((0,-.12,.70),(.45,.37,.22))
        e((0,.19,.72),(.44,.23,.25))
        e((0,-.34,.70),(.39,.18,.19))
        s((0,.18,.77),(0,.39,1.00),.46,.34)
        e((0,.43,.99),(.36,.16,.17))
        e((0,.55,.94),(.25,.17,.105))
        e((0,.675,.94),(.19,.055,.08))
        bone("spine",(0,-.33,.70),(0,.20,.74))
        bone("neck",(0,.20,.74),(0,.39,1),"spine")
        bone("head",(0,.39,1),(0,.64,.94),"neck")
        for sign,side in ((-1,"L"),(1,"R")):
            x=sign*.24
            s((x,.39,1.04),(sign*.32,.35,1.28),.19,.025)
            bone("ear."+side,(x,.39,1.04),(sign*.32,.35,1.28),"head")
            for front in (True,False):
                label=("front" if front else "hind")+"."+side
                y=.20 if front else -.34
                a=(sign*.31,y,.70)
                b=(sign*.37,y+(-.055 if front else .12),.39)
                c=(sign*.37,y+(.01 if front else -.02),.16)
                d=(sign*.37,y+(.065 if front else .035),.065)
                for start,end,ra,rb in ((a,b,.29,.18),(b,c,.18,.11),(c,d,.11,.10)):
                    s(start,end,ra,rb)
                e((d[0],d[1]+.023,.065),(.17,.075,.065))
                bone(label+".upper",a,b,"spine")
                bone(label+".lower",b,c,label+".upper")
                bone(label+".paw",c,d,label+".lower")
        tail=[(0,-.42,.75),(0,-.60,.70),(0,-.77,.51),(0,-.88,.43)]
        for i,(a,b) in enumerate(zip(tail,tail[1:])):
            s(a,b,[.28,.29,.19][i],[.29,.19,.025][i])
            bone("tail."+str(i),a,b,"spine" if i==0 else "tail."+str(i-1))
    else:
        e((0,0,.66),(.095,.33,.26))
        e((0,.14,.75),(.10,.20,.21))
        s((0,.17,.80),(0,.30,1.04),.19,.105)
        e((0,.34,1.07),(.050,.115,.105))
        s((0,.40,1.055),(0,.54,1.02),.085,.012)
        bone("spine",(0,-.23,.65),(0,.16,.76))
        bone("neck",(0,.16,.76),(0,.30,1.04),"spine")
        bone("head",(0,.30,1.04),(0,.47,1.04),"neck")
        for sign,side in ((-1,"L"),(1,"R")):
            a=(sign*.065,.12,.77); b=(sign*.23,.08,.87)
            c=(sign*.40,.02,.79)
            s(a,b,.13,.10); s(b,c,.10,.065)
            bone("wing."+side+".upper",a,b,"spine")
            bone("wing."+side+".lower",b,c,"wing."+side+".upper")
            for i in range(8):
                t=i/7
                start=(sign*(.15+.25*t),.09-.08*t,.82-.04*t)
                tip=(sign*(.22+.31*t),-.40+.21*t,.66+.08*t)
                s(start,tip,.072,.012)
                bone("primary."+side+"."+str(i),start,tip,
                     "wing."+side+(".upper" if t<.43 else ".lower"))
            a=(sign*.045,-.09,.52); b=(sign*.055,-.13,.23)
            c=(sign*.055,-.055,.08)
            s(a,b,.10,.055); s(b,c,.055,.045)
            bone("leg."+side,a,b,"spine")
            bone("foot."+side,b,c,"leg."+side)
            for offset in (-.025,0,.025):
                s(c,(c[0]+offset,.065,.045),.035,.012)
        for i in range(5):
            t=(i-2)/2
            a=(t*.025,-.24,.61); b=(t*.11,-.82,.37-abs(t)*.035)
            s(a,b,.09,.012)
            bone("tail."+str(i),a,b,"spine")
        for i in (-1,0,1):
            s((i*.019,.29,1.13),(i*.037,.19,1.32-abs(i)*.07),.044,.009)
    return ell,seg,bones


def field_mesh(spec,resolution=64):
    """One smooth-union surface via surface nets; vertices in model metres.

    Mesh is a review cage, not artist-approved deformation topology.
    """
    if type(resolution) is not int or not 24<=resolution<=100:
        raise ValueError("resolution must be an integer in [24,100]")
    ell,seg,bones=anatomy(spec)
    lo=[];hi=[]
    for c,r in ell:
        lo.append(np.array(c)-r);hi.append(np.array(c)+r)
    for a,b,ra,rb in seg:
        lo.append(np.minimum(a,b)-max(ra,rb));hi.append(np.maximum(a,b)+max(ra,rb))
    k=.085*min(spec.length,spec.height,spec.width)
    lower=np.min(lo,axis=0)-3*k
    upper=np.max(hi,axis=0)+3*k
    step=max(upper-lower)/resolution
    lower-=2*step;upper+=2*step
    shape=np.ceil((upper-lower)/step).astype(int)+1
    grid=np.stack(np.meshgrid(*(lower[i]+np.arange(shape[i])*step
                                for i in range(3)),indexing="ij"),axis=-1)
    f=np.full(tuple(shape),np.inf)
    def add(d):
        nonlocal f
        h=np.maximum(k-np.abs(f-d),0)/k
        f=np.minimum(f,d)-h*h*k*.25
    for c,r in ell:
        r=np.array(r)
        add((np.linalg.norm((grid-c)/r,axis=-1)-1)*min(r))
    for a,b,ra,rb in seg:
        a,b=np.array(a),np.array(b)
        ab=b-a
        t=np.clip(np.sum((grid-a)*ab,axis=-1)/np.dot(ab,ab),0,1)
        add(np.linalg.norm(grid-a-t[...,None]*ab,axis=-1)-(ra+t*(rb-ra)))
    mask=f<0
    if any(np.take(mask,i,axis=a).any() for a in range(3) for i in (0,-1)):
        raise ValueError("surface reaches grid boundary")
    slices=[mask[tuple(slice(int(c),int(c)+int(n)-1) for c,n in zip(corner,shape))]
            for corner in CORNERS]
    active=np.argwhere(np.logical_or.reduce(slices)&~np.logical_and.reduce(slices))
    verts=[];cells={}
    for p in active:
        points=p+CORNERS
        values=f[tuple(points.T)]
        intersections=[]
        for i,j in EDGES:
            a,b=values[i],values[j]
            if (a<0)!=(b<0):
                intersections.append(points[i]+(points[j]-points[i])*a/(a-b))
        cells[tuple(p)]=len(verts)
        verts.append(tuple(float(v) for v in lower+np.mean(intersections,axis=0)*step))
    faces=[]
    for axis in range(3):
        a=[slice(None)]*3;b=a.copy()
        a[axis]=slice(None,-1);b[axis]=slice(1,None)
        crossings=np.argwhere(mask[tuple(a)]!=mask[tuple(b)])
        u=np.eye(3,dtype=int)[(axis+1)%3];v=np.eye(3,dtype=int)[(axis+2)%3]
        for p in crossings:
            keys=[tuple(q) for q in (p-u-v,p-v,p,p-u)]
            if not all(q in cells for q in keys):
                raise ValueError("open surface")
            face=tuple(cells[q] for q in keys)
            faces.append(face if mask[tuple(p)] else face[::-1])
    return verts,faces,bones


def audit(verts,faces,bones):
    from collections import Counter
    edges=Counter();used=set();degenerate=0
    for face in faces:
        if len(set(face))!=len(face) or any(i<0 or i>=len(verts) for i in face):
            raise ValueError("invalid face")
        used.update(face)
        a,b,c=(np.array(verts[i]) for i in face[:3])
        if np.linalg.norm(np.cross(b-a,c-a))<1e-12:
            degenerate+=1
        for a,b in zip(face,face[1:]+face[:1]):
            edges[tuple(sorted((a,b)))]+=1
    names=set()
    for b in bones:
        if b["name"] in names or (b["parent"] is not None and b["parent"] not in names):
            raise ValueError("invalid bone hierarchy")
        if math.dist(b["head"],b["tail"])<1e-6:
            raise ValueError("zero length bone")
        names.add(b["name"])
    return dict(vertices=len(verts),quads=len(faces),bones=len(bones),
                boundary_edges=sum(n==1 for n in edges.values()),
                nonmanifold_edges=sum(n!=2 for n in edges.values()),
                unused_vertices=len(verts)-len(used),degenerate_faces=degenerate,
                finite=bool(np.isfinite(verts).all()),
                status="review_only")


def weights(verts,bones):
    """Distance-based prototype skin weights, maximum three influences."""
    points=np.asarray(verts)
    ds=[]
    for b in bones:
        a=np.array(b["head"]);ab=np.array(b["tail"])-a
        t=np.clip((points-a)@ab/np.dot(ab,ab),0,1)
        ds.append(np.sum((points-a-t[:,None]*ab)**2,axis=1))
    distances=np.array(ds).T
    for row in distances:
        ids=np.argsort(row,kind="stable")[:3]
        raw=1/np.maximum(row[ids],1e-6)**2
        yield [(bones[i]["name"],float(w)) for i,w in zip(ids,raw/raw.sum())]
