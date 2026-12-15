"""Bounded, deterministic structural relationship and route review math."""
from collections import defaultdict, deque
from math import ceil, dist, hypot, isfinite


def point(p):
    if not isinstance(p, (list, tuple)) or len(p) != 3 or any(type(x) not in (int,float) or not isfinite(x) for x in p):
        raise ValueError('Expected finite XYZ point')
    return tuple(float(x) for x in p)


def positive(x, name):
    if type(x) not in (int,float) or not isfinite(x) or x <= 0:
        raise ValueError('Invalid '+name)
    return float(x)


def relationship_graph(nodes, roots, observations):
    """Reachability along observed child->support contacts, not load simulation."""
    nodes, roots = set(nodes), set(roots)
    if not roots <= nodes:
        raise ValueError('Unknown structural root')
    reverse=defaultdict(set)
    for o in observations:
        if o['child'] not in nodes or o['support'] not in nodes or o['child']==o['support']:
            raise ValueError('Invalid structural edge')
        if o['status']=='contact': reverse[o['support']].add(o['child'])
    reached=set(roots); queue=deque(sorted(roots))
    while queue:
        for child in sorted(reverse[queue.popleft()]):
            if child not in reached: reached.add(child); queue.append(child)
    return {'roots':sorted(roots),'connected':sorted(reached),'unrooted':sorted(nodes-reached),
            'scope':'Observed declared connections only; not proof of load-bearing stability.'}


def sample_path(points, step, budget):
    step=positive(step,'step'); pts=[point(p) for p in points]
    if not 2<=len(pts)<=256 or type(budget) is not int or budget<2:
        raise ValueError('Invalid path/budget')
    out=[pts[0]]
    for a,b in zip(pts,pts[1:]):
        length=dist(a,b)
        if length==0: continue
        n=ceil(length/step)
        if len(out)+n>budget: raise ValueError('Route sample budget exceeded')
        out.extend(tuple(x+(y-x)*i/n for x,y in zip(a,b)) for i in range(1,n+1))
    if len(out)<2: raise ValueError('Zero length route')
    return out


def segment_box(a,b,lo,hi):
    """Closed segment vs AABB; returns entry/exit parameters, or None."""
    t0,t1=0.,1.
    for x,y,l,h in zip(a,b,lo,hi):
        delta=y-x
        if abs(delta)<1e-12:
            if not l<=x<=h: return None
        else:
            p,q=sorted(((l-x)/delta,(h-x)/delta)); t0=max(t0,p); t1=min(t1,q)
            if t0>t1: return None
    return t0,t1


def swept_clearance(points, obstacles, half_width, height, budget):
    """Continuous swept axis-aligned actor box vs obstacle bounds. Conservative."""
    w,h=positive(half_width,'half_width'),positive(height,'height')
    pts=[point(p) for p in points]
    if len(pts)<2 or type(budget) is not int or budget<1: raise ValueError('Invalid sweep')
    if (len(pts)-1)*len(obstacles)>budget: raise ValueError('Clearance budget exceeded')
    hits=[]
    for name,(lo,hi) in sorted(obstacles.items()):
        lo,hi=point(lo),point(hi)
        if any(x>y for x,y in zip(lo,hi)): raise ValueError('Invalid obstacle bounds')
        low=(lo[0]-w,lo[1]-w,lo[2]-h); high=(hi[0]+w,hi[1]+w,hi[2])
        for i,(a,b) in enumerate(zip(pts,pts[1:])):
            interval=segment_box(a,b,low,high)
            if interval is not None:
                t=interval[0]; hits.append({'object':name,'segment':i,'t':t,
                    'point':tuple(x+(y-x)*t for x,y in zip(a,b))})
                break
    return hits


def grade_path(samples, max_gap, max_step, max_grade):
    """Audit sampled support heights; grade = rise/horizontal distance."""
    gap,step,grade=(positive(v,n) for v,n in zip((max_gap,max_step,max_grade),('gap','step','grade')))
    issues=[]; previous=None
    for i,s in enumerate(samples):
        p=point(s['point']); z=s['support_z']
        if z is None:
            issues.append({'sample':i,'status':'missing_support'}); previous=None; continue
        if not isfinite(z): raise ValueError('Nonfinite support')
        if abs(p[2]-z)>gap: issues.append({'sample':i,'status':'support_gap','gap':p[2]-z})
        if previous is not None:
            q,last=previous; rise=abs(z-last); run=hypot(p[0]-q[0],p[1]-q[1])
            if rise>step: issues.append({'sample':i,'status':'step_exceeded','rise':rise})
            if rise>1e-9 and (run<1e-9 or rise/run>grade): issues.append({'sample':i,'status':'grade_exceeded','rise':rise,'run':run})
        previous=p,z
    return issues


def impact(shots, objects, frame):
    """Explicit dependency map; absent dependencies are unknown, not safe."""
    affected=set(objects); output=[]
    for shot in shots:
        if shot['start']<=frame<=shot['end']:
            deps=shot.get('objects')
            if deps is None or affected.intersection(deps): output.append(shot['id'])
    return sorted(set(output))


def extra_pairs(bounds, tolerance, budget):
    """Near-touch/planar broad phase; positive-volume overlaps belong to V1."""
    if not isfinite(tolerance) or tolerance<0 or type(budget) is not int or budget<1:
        raise ValueError('Invalid pair budget/tolerance')
    active=[]; out=[]; checks=0
    for n in sorted(bounds,key=lambda n:(bounds[n].lo[0],n)):
        b=bounds[n]; active=[k for k in active if bounds[k].hi[0]>=b.lo[0]-tolerance]
        for k in active:
            checks+=1
            if checks>budget: raise ValueError('Near-pair budget exceeded')
            overlap=b.overlap(bounds[k])
            if min(overlap)>=-tolerance and min(overlap)<=tolerance:
                out.append(tuple(sorted((n,k))))
        active.append(n)
    return sorted(out)
