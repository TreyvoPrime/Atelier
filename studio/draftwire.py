"""Deterministic, dependency-free structural review math. Units are explicit."""
from dataclasses import dataclass
from html import escape
from math import isfinite, sqrt


@dataclass(frozen=True)
class Bounds:
    lo: tuple
    hi: tuple

    @classmethod
    def of(cls, vertices):
        points = [tuple(v) for v in vertices]
        if not points or any(len(p) != 3 or not all(isfinite(x) for x in p) for p in points):
            raise ValueError('Expected finite nonempty 3D geometry')
        return cls(tuple(min(p[i] for p in points) for i in range(3)),
                   tuple(max(p[i] for p in points) for i in range(3)))

    def overlap(self, other):
        return tuple(min(a, b) - max(c, d) for a, b, c, d in
                     zip(self.hi, other.hi, self.lo, other.lo))

    def distance(self, other):
        return sqrt(sum(max(0., -d) ** 2 for d in self.overlap(other)))


def candidates(bounds, tolerance, budget):
    """Sweep X, then check Y/Z. Touching AABBs aren't volumetric collisions."""
    if not isfinite(tolerance) or tolerance < 0 or type(budget) is not int or budget < 1:
        raise ValueError('Invalid sweep budget/tolerance')
    active = []
    result = []
    checks = 0
    for name in sorted(bounds, key=lambda n: (bounds[n].lo[0], n)):
        box = bounds[name]
        active = [n for n in active if bounds[n].hi[0] > box.lo[0] + tolerance]
        for other in active:
            checks += 1
            if checks > budget:
                raise ValueError('Broad-phase budget exceeded; audit a smaller region')
            if min(box.overlap(bounds[other])) > tolerance:
                result.append(tuple(sorted((name, other))))
        active.append(name)
    return sorted(result), checks


def contact_state(gap, tolerance):
    if not isfinite(tolerance) or tolerance < 0:
        raise ValueError('Invalid contact tolerance')
    if gap is None:
        return 'unresolved'
    if not isfinite(gap):
        raise ValueError('Nonfinite contact gap')
    return 'floating' if gap > tolerance else 'penetrating' if gap < -tolerance else 'contact'


def clip_segment(a, b):
    """Clip homogeneous 4D points to OpenGL clip volume, then divide by w."""
    if len(a) != 4 or len(b) != 4 or not all(isfinite(x) for x in (*a, *b)):
        raise ValueError('Invalid clip coordinates')
    lo, hi = 0., 1.
    for i in range(3):
        for sign in (-1., 1.):
            p, q = a[3] + sign*a[i], b[3] + sign*b[i]
            if p < 0 and q < 0:
                return None
            if p < 0 or q < 0:
                t = p / (p-q)
                if p < 0:
                    lo = max(lo, t)
                else:
                    hi = min(hi, t)
    if lo > hi:
        return None
    points = [tuple(x+(y-x)*t for x,y in zip(a,b)) for t in (lo,hi)]
    if min(p[3] for p in points) <= 1e-12:
        return None
    return tuple((p[0]/p[3], p[1]/p[3]) for p in points)


def fit_projector(bounds, axes, width, height, margin=.92):
    if not bounds or axes not in ((0,1),(0,2)) or min(width,height) < 1:
        raise ValueError('Invalid orthographic view')
    i,j = axes
    lo = [min(b.lo[k] for b in bounds.values()) for k in axes]
    hi = [max(b.hi[k] for b in bounds.values()) for k in axes]
    cx,cy = [(a+b)/2 for a,b in zip(lo,hi)]
    scale = min(width/max(hi[0]-lo[0],1e-9), height/max(hi[1]-lo[1],1e-9))*margin
    return lambda p: ((p[i]-cx)*scale*2/width,(p[j]-cy)*scale*2/height,0.,1.)


def svg(width, height, lines, marks=()):
    """One line record per object: (name, color, clipped NDC segments)."""
    if min(width,height) < 1 or max(width,height) > 8192:
        raise ValueError('Invalid canvas size')
    def pixel(p):
        return ((p[0]+1)*width/2,(1-p[1])*height/2)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" fill="black"/>']
    for name,color,segments in lines:
        commands = []
        for a,b in segments:
            x,y = pixel(a); u,v = pixel(b)
            commands.append(f'M{x:.2f},{y:.2f}L{u:.2f},{v:.2f}')
        if commands:
            out.append(f'<g><title>{escape(name)}</title><path fill="none" stroke="{escape(color,quote=True)}" stroke-width="0.8" d="{" ".join(commands)}"/></g>')
    for name,color,p in marks:
        x,y = pixel(p)
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" fill="{escape(color,quote=True)}"><title>{escape(name)}</title></circle>')
    return '\n'.join(out+['</svg>'])+'\n'
