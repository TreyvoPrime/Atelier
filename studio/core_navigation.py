"""Conservative local 2D visibility-graph routing; no unsafe fallback."""
from heapq import heappop, heappush
from math import dist, isfinite


def _xy(p):
    p = tuple(map(float, p))
    if len(p) != 2 or not all(isfinite(x) for x in p):
        raise ValueError('Expected finite XY point')
    return p


def segment_hits(a, b, box):
    lo, hi = box
    t0, t1 = 0.0, 1.0
    for i in range(2):
        d = b[i]-a[i]
        if abs(d) < 1e-12:
            if not lo[i] <= a[i] <= hi[i]:
                return False
        else:
            u, v = sorted(((lo[i]-a[i])/d, (hi[i]-a[i])/d))
            t0, t1 = max(t0, u), min(t1, v)
            if t0 > t1:
                return False
    return True


def route(start, end, obstacles, bounds, *, clearance=.38, max_boxes=64):
    start, end = _xy(start), _xy(end)
    lo, hi = map(_xy, bounds)
    if any(a >= b for a,b in zip(lo,hi)) or not isfinite(clearance) or clearance < 0:
        raise ValueError('Invalid walkable bounds or clearance')
    boxes = []
    for a,b in obstacles:
        a,b = _xy(a),_xy(b)
        if any(x>y for x,y in zip(a,b)):
            raise ValueError('Invalid obstacle')
        boxes.append((tuple(x-clearance for x in a),tuple(y+clearance for y in b)))
    def inside(p):
        return all(a<=x<=b for a,x,b in zip(lo,p,hi))
    def free(p):
        return inside(p) and not any(segment_hits(p,p,box) for box in boxes)
    def visible(a,b):
        return not any(segment_hits(a,b,box) for box in boxes)
    if not free(start) or not free(end):
        raise ValueError('Start or destination outside navigable clearance')
    if visible(start,end):
        return [start,end]
    if len(boxes)>max_boxes:
        raise ValueError('Local route budget exceeded; partition or use a navmesh')
    nodes=[start,end]
    for a,b in boxes:
        for x in (a[0]-.01,b[0]+.01):
            for y in (a[1]-.01,b[1]+.01):
                if free((x,y)):
                    nodes.append((x,y))
    costs={0:0.0}; parents={}; queue=[(dist(start,end),0.0,0)]
    while queue:
        _, cost, i = heappop(queue)
        if cost!=costs.get(i):
            continue
        if i==1:
            path=[end]
            while i:
                i=parents[i]; path.append(nodes[i])
            return list(reversed(path))
        for j,p in enumerate(nodes):
            new=cost+dist(nodes[i],p)
            if i!=j and new<costs.get(j,float('inf')) and visible(nodes[i],p):
                costs[j]=new; parents[j]=i
                heappush(queue,(new+dist(p,end),new,j))
    raise ValueError('No collision-free local route')


def sample_path(points, start, end, frame):
    """Arc-length linear preview of a planned XY trajectory, not evaluated motion."""
    points = [_xy(p) for p in points]
    if len(points)<2 or end<start:
        raise ValueError('Invalid trajectory')
    lengths = [dist(a,b) for a,b in zip(points,points[1:])]
    total = sum(lengths)
    u = max(0., min(1., (frame-start)/max(1,end-start)))
    remaining = total*u
    for i,length in enumerate(lengths):
        if length>0 and remaining<=length:
            a,b = points[i:i+2]
            f = remaining/length
            return tuple(x+(y-x)*f for x,y in zip(a,b))
        remaining -= length
    return points[-1]
