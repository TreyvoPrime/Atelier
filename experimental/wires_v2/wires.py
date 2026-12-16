"""Review-only schematic generation and QA, in metres, Z up."""
import hashlib
import json
import math
from pathlib import Path
from collections import Counter


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def point(v):
    if not isinstance(v, (list, tuple)) or len(v) != 3 or not all(map(finite, v)):
        raise ValueError('invalid 3D point')
    return tuple(v)


def box(b):
    lo, hi = point(b['lo']), point(b['hi'])
    if any(a >= z for a, z in zip(lo, hi)):
        raise ValueError('invalid bounds')
    return lo, hi


def swept(a, b, lo, hi, pad=(0, 0, 0)):
    """Closed linear segment vs padded box; conservative touching policy."""
    a, b, pad = point(a), point(b), point(pad)
    if min(pad) < 0:
        raise ValueError('negative padding')
    t0, t1 = 0., 1.
    for x, y, l, h, p in zip(a, b, lo, hi, pad):
        l, h, d = l-p, h+p, y-x
        if d == 0:
            if not l <= x <= h:
                return False
        else:
            f, g = sorted(((l-x)/d, (h-x)/d))
            t0, t1 = max(t0, f), min(t1, g)
            if t0 > t1:
                return False
    return True


def moving_overlap(a0, a1, b0, b1, ha, hb):
    """Exact for linearly translating, fixed axis-aligned boxes on same interval."""
    a0, a1, b0, b1, ha, hb = map(point, (a0,a1,b0,b1,ha,hb))
    if min(*ha,*hb) <= 0:
        raise ValueError('nonpositive half extent')
    r0 = tuple(a-b for a,b in zip(a0,b0)); r1 = tuple(a-b for a,b in zip(a1,b1))
    p = tuple(a+b for a,b in zip(ha,hb))
    return swept(r0,r1,tuple(-x for x in p),p)


def terrain(geo):
    n, step = geo['n'], geo['step']
    if type(n) is not int or not 2 <= n <= 81 or not finite(step) or not 0 < step <= 30:
        raise ValueError('invalid terrain grid')
    cells = {}
    for c in geo['cells']:
        p = tuple(c['cell'])
        if len(p)!=2 or any(type(i) is not int or not 0<=i<n for i in p) or p in cells or not finite(c['z']) or type(c['water']) is not bool:
            raise ValueError('invalid terrain cell')
        cells[p] = c
    if len(cells) != n*n:
        raise ValueError('incomplete terrain')
    return cells


def height(geo, cells, x, y):
    n, s = geo['n'], geo['step']
    if not finite(x) or not finite(y) or not (0<=x<=s*(n-1) and 0<=y<=s*(n-1)):
        raise ValueError('outside terrain')
    i,j = min(int(x/s),n-2),min(int(y/s),n-2)
    u,v = x/s-i,y/s-j
    return sum(cells[i+dx,j+dy]['z'] * (u if dx else 1-u) * (v if dy else 1-v) for dx in (0,1) for dy in (0,1))


def foundation(geo, cells, lot):
    lo, hi = box(lot['box']); s=geo['step']
    # Include all grid-line intersections: extrema of bilinear patches lie at corners.
    axes=[]
    for a,b in zip(lo[:2],hi[:2]):
        axes.append(sorted({a,b,*[i*s for i in range(geo['n']) if a<i*s<b]}))
    samples=[(x,y,height(geo,cells,x,y)) for x in axes[0] for y in axes[1]]
    base=max(z for _,_,z in samples)
    return {'id':lot['id'],'existing_base':lo[2],'proposed_base':base,
            'max_foundation_depth':base-min(z for _,_,z in samples),
            'samples':samples,'status':'proposal_only'}


def evaluate(geo, growth, eco, anatomies, motions=(), *, tolerance=.05):
    """V1-compatible input; never certifies native geometry or a final render."""
    if not finite(tolerance) or not 0<=tolerance<=.1:
        raise ValueError('invalid tolerance')
    cells=terrain(geo); n,s=geo['n'],geo['step']; findings=[]; plans=[]
    def emit(code, owner, entity, status, observed, *, critical=True):
        findings.append(dict(code=code,owner=owner,entity=entity,status=status,critical=critical,observed=observed))
    if growth.get('geo_digest')!=digest(geo) or eco.get('geo_digest')!=digest(geo) or eco.get('growth_digest')!=digest(growth):
        emit('DEP-STALE','USS','world','FAIL','source digest mismatch')
        return report(findings,plans,geo,growth,eco,anatomies,motions)
    for p,c in sorted(cells.items()):
        q=c.get('receiver')
        if q is not None:
            q=tuple(q)
            if q not in cells or sum(abs(a-b) for a,b in zip(p,q))!=1 or cells[q]['z']>=c['z']:
                emit('GEO-DRAIN','GeoWire',str(p),'FAIL','invalid downhill receiver')
        elif not c['water'] and all(0<i<n-1 for i in p):
            emit('GEO-SINK','GeoWire',str(p),'WARNING','interior dry sink; intentional basin not established',critical=False)
    lots=growth['lots']; plants=eco['plants']; roads=growth['roads']
    if len(lots)>400 or len(plants)>6600 or len(roads)>1000 or len(motions)>500:
        raise ValueError('review budget exceeded')
    ids=[r['id'] for r in [*lots,*plants,*motions]]
    if any(not isinstance(i,str) or not i for i in ids) or len(set(ids))!=len(ids):
        emit('ID-DUP','USS','world','FAIL','invalid or duplicate entity IDs')
    graph={p:set() for p in cells}; road_segments=[]
    for r in roads:
        a,b=tuple(r['from']),tuple(r['to'])
        if a not in cells or b not in cells or sum(abs(x-y) for x,y in zip(a,b))!=1 or cells[a]['water'] or cells[b]['water']:
            emit('GROW-ROAD','GrowthWire',str((a,b)),'FAIL','invalid road segment'); continue
        graph[a].add(b); graph[b].add(a)
        road_segments.append(((a[0]*s,a[1]*s,0),(b[0]*s,b[1]*s,0)))
    start=tuple(growth['center']); seen=set(); todo=[start] if start in graph else []
    while todo:
        p=todo.pop()
        if p not in seen:
            seen.add(p); todo.extend(sorted(graph[p]-seen))
    boxes=[]; occupied=set()
    for l in lots:
        ident=l['id']; p=tuple(l['cell']); lo,hi=box(l['box']); boxes.append((ident,lo,hi))
        if p not in cells or cells[p]['water'] or p not in seen or p in occupied:
            emit('GROW-ACCESS','GrowthWire',ident,'FAIL','invalid, duplicate or disconnected parcel cell')
        occupied.add(p)
        f=foundation(geo,cells,l); plans.append(f)
        gap=max(abs(z-lo[2]) for _,_,z in f['samples'])
        emit('GROW-FOUNDATION','GrowthWire',ident,'FAIL' if gap>tolerance else 'PASS',{'max_base_mismatch_m':gap})
        # 1 m half-width reserved around road centerlines, conservative planar envelope.
        if any(swept(a,b,(lo[0],lo[1],-1),(hi[0],hi[1],1),(1,1,0)) for a,b in road_segments):
            emit('GROW-CORRIDOR','GrowthWire',ident,'FAIL','parcel intersects reserved road corridor')
    for i,(name,lo,hi) in enumerate(boxes):
        for other,L,H in boxes[i+1:]:
            if all(min(b,d)>max(a,c) for a,b,c,d in zip(lo,hi,L,H)):
                emit('DRAFT-OVERLAP','DraftWire',name,'FAIL',other)
    # Spatial bins avoid quadratic canopy checking at maximum grid size.
    bins={}
    for p in plants:
        ident=p['id']; cell=tuple(p['cell']); x,y,z=point(p['position']); r=p['canopy_radius']
        if not finite(r) or not 0<r<=s or not finite(p['height']) or p['height']<=0:
            raise ValueError('invalid vegetation envelope')
        if cell not in cells or cells[cell]['water'] or cell in occupied or abs(height(geo,cells,x,y)-z)>tolerance:
            emit('ECO-SUPPORT','EcoWire',ident,'FAIL','invalid plant location or support')
        if any(swept(a,b,(x-r,y-r,-1),(x+r,y+r,1),(1,1,0)) for a,b in road_segments):
            emit('ECO-CORRIDOR','EcoWire',ident,'FAIL','canopy envelope intersects road corridor')
        for name,lo,hi in boxes:
            dx=max(lo[0]-x,0,x-hi[0]); dy=max(lo[1]-y,0,y-hi[1])
            if math.hypot(dx,dy)<r:
                emit('ECO-PARCEL','EcoWire',ident,'FAIL',name)
        i,j=math.floor(x/s),math.floor(y/s)
        for u in range(i-2,i+3):
            for v in range(j-2,j+3):
                for name,X,Y,R in bins.get((u,v),[]):
                    if math.hypot(x-X,y-Y)<r+R:
                        emit('ECO-CANOPY','EcoWire',ident,'WARNING',name,critical=False)
        bins.setdefault((i,j),[]).append((ident,x,y,r))
    if not anatomies:
        emit('ANA-MISSING','AnatomyWire','cast','UNVERIFIED','no skeletons provided')
    for spec in anatomies:
        rows=spec['joints']; joints={j['id'] if 'id' in j else j['name']:j for j in rows}
        roots=[j for j in rows if j['parent'] is None]
        ok=len(rows)==len(joints) and len(roots)==1 and bool(rows)
        for key,j in joints.items():
            visited={key}; parent=j['parent']
            while parent is not None:
                if parent in visited or parent not in joints:
                    ok=False; break
                visited.add(parent); parent=joints[parent]['parent']
            if j['parent'] is not None and (not finite(j.get('length')) or j['length']<=0): ok=False
        emit('ANA-TREE','AnatomyWire',spec.get('family','unknown'),'PASS' if ok else 'FAIL','root, parent graph and positive bone lengths')
    for m in motions:
        a,b=point(m['start']),point(m['end']); pad=point(m['half_extents'])
        if min(pad)<=0: raise ValueError('invalid motion envelope')
        for name,lo,hi in boxes:
            if swept(a,b,lo,hi,pad): emit('DRAFT-SWEEP','DraftWire',m['id'],'FAIL',name)
    for i,a in enumerate(motions):
        for b in motions[i+1:]:
            if moving_overlap(a['start'],a['end'],b['start'],b['end'],a['half_extents'],b['half_extents']):
                emit('DRAFT-DYNAMIC','DraftWire',a['id'],'FAIL',b['id'])
    for code,owner,entity in [('NATIVE-MESH','DraftWire','world'),('NATIVE-RIG','AnatomyWire','cast'),('NATIVE-TERRAIN','GeoWire','world'),('NATIVE-ASSETS','USS','world'),('NATIVE-MOTION','Actors Guild','motion'),('ART-REVIEW','Quality Forge','world')]:
        emit(code,owner,entity,'UNVERIFIED','requires actual native production evidence')
    return report(findings,plans,geo,growth,eco,anatomies,motions)


def report(findings,plans,*inputs):
    counts=dict(Counter(f['status'] for f in findings))
    return {'schema':'atelier.wires.qa/2','status':'review_only','release_eligible':False,
            'gate':'BLOCKED' if any(f['critical'] and f['status'] in ('FAIL','UNVERIFIED') for f in findings) else 'SCHEMATIC_ONLY',
            'input_digests':[digest(x) for x in inputs],'counts':counts,'findings':findings,'foundation_proposals':plans,
            'scope':'bilinear terrain, planar corridors, AABB envelopes, linear simultaneous motion; no native or artistic certification'}


def main():
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('input',type=Path); p.add_argument('output',type=Path); p.add_argument('--motions',type=Path); a=p.parse_args()
    def read(name): return json.loads((a.input/name).read_text(encoding='utf-8'))
    result=evaluate(read('geowire.json'),read('growthwire.json'),read('ecowire.json'),[read('anatomy-'+f+'.json') for f in ('humanoid','quadruped','bird')],json.loads(a.motions.read_text()) if a.motions else [])
    with a.output.open('x',encoding='utf-8') as f: json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({'gate':result['gate'],'counts':result['counts']})); return 2 if result['gate']=='BLOCKED' else 0


if __name__=='__main__':
    raise SystemExit(main())
