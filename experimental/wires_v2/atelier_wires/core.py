from dataclasses import dataclass, asdict
from hashlib import sha256
from math import isfinite, dist
import json


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class Box:
    id: str
    lo: tuple
    hi: tuple

    def __post_init__(self):
        if not self.id or len(self.lo)!=3 or len(self.hi)!=3 or any(not isfinite(v) for v in (*self.lo,*self.hi)) or any(a>=b for a,b in zip(self.lo,self.hi)):
            raise ValueError('Invalid box')


def overlap(a,b):
    return all(min(x,y)>max(u,v) for u,v,x,y in zip(a.lo,b.lo,a.hi,b.hi))


def segment_box(a,b,box,padding=(0,0,0)):
    """Continuous linear segment vs expanded box; touching counts as blocked."""
    if len(a)!=3 or len(b)!=3 or len(padding)!=3 or any(not isfinite(x) for x in (*a,*b,*padding)) or min(padding)<0:
        raise ValueError('Invalid segment')
    t0,t1=0.,1.
    for x,y,l,h,p in zip(a,b,box.lo,box.hi,padding):
        l-=p; h+=p; d=y-x
        if abs(d)<1e-12:
            if not l<=x<=h: return False
        else:
            f,g=sorted(((l-x)/d,(h-x)/d)); t0=max(t0,f); t1=min(t1,g)
            if t0>t1: return False
    return True


def audit(boxes, paths=(), *, existing_backend=False):
    """Conservative design-time proxies, not evaluated Blender mesh inspection."""
    boxes=list(boxes); ids=[b.id for b in boxes]
    if len(ids)!=len(set(ids)) or len(boxes)>2000: raise ValueError('Duplicate IDs or box budget exceeded')
    if existing_backend:
        # Explicit opt-in; if the repository backend is unavailable fail rather than silently substitute.
        from studio.draftwire import Bounds, candidates
        pairs,_=candidates({b.id:Bounds(b.lo,b.hi) for b in boxes},0.,2_000_000)
    else:
        pairs=[sorted((a.id,b.id)) for i,a in enumerate(boxes) for b in boxes[i+1:] if overlap(a,b)]
    hits=[]
    for path in paths:
        points=path['points']; pad=tuple(path['half_extents'])
        if len(points)<2: raise ValueError('Path requires two points')
        for i,(a,b) in enumerate(zip(points,points[1:])):
            for box in boxes:
                if segment_box(a,b,box,pad): hits.append({'path':path['id'],'segment':i,'obstacle':box.id})
    return {'status':'blocked' if pairs or hits else 'proxy_clear','overlaps':sorted([list(p) for p in pairs]),'route_hits':hits,'backend':'studio.draftwire' if existing_backend else 'standalone_reference','scope':'static AABB proxies; linear swept actor boxes; not articulated or dynamic mesh collision certification'}


class WireMesh:
    def __init__(self): self.vertices=[]; self.edges=[]; self.groups=[]
    def lines(self,name,verts,edges):
        start=len(self.vertices); self.vertices.extend(tuple(float(x) for x in v) for v in verts)
        self.edges.extend((start+a,start+b) for a,b in edges)
        self.groups.append({'name':name,'edge_start':len(self.edges)-len(edges),'edge_count':len(edges)})
    def box(self,b):
        x,y,z=b.lo; X,Y,Z=b.hi
        self.lines(b.id,[(x,y,z),(X,y,z),(X,Y,z),(x,Y,z),(x,y,Z),(X,y,Z),(X,Y,Z),(x,Y,Z)],[(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7)])
    def as_dict(self): return {'vertices':self.vertices,'edges':self.edges,'groups':self.groups,'units':'meters','up':'Z'}
    def obj(self):
        out=['# Atelier schematic, Z up, meters']+[f'v {x:.6f} {y:.6f} {z:.6f}' for x,y,z in self.vertices]
        for g in self.groups:
            out.append('g '+g['name'].replace(' ','_'))
            out.extend(f'l {a+1} {b+1}' for a,b in self.edges[g['edge_start']:g['edge_start']+g['edge_count']])
        return '\n'.join(out)+'\n'
