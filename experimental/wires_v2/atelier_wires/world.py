from dataclasses import asdict
from math import sin, cos, hypot, isfinite
from random import Random
from heapq import heappop, heappush
from .core import Box, WireMesh, audit, digest


def adjacent(x,y,n):
    return [(a,b) for a,b in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)) if 0<=a<n and 0<=b<n]


def geowire(seed=42,n=33,step=8.):
    if type(n)!=int or not 9<=n<=81 or not isfinite(step) or not 3<=step<=30: raise ValueError('Grid outside supported range')
    rng=Random(seed); phase=rng.uniform(-1,1); center=(n-1)/2
    h={}; water=set()
    for y in range(n):
        river=center+2.1*sin(y*.25+phase)
        for x in range(n):
            d=abs(x-river); z=.38*d+3.5*sin(x*.23+phase)*cos(y*.18)+.05*y
            if d<1.1: water.add((x,y)); z=-1+.035*y
            h[x,y]=round(z,5)
    slope={p:max(abs(h[p]-h[q])/step for q in adjacent(*p,n)) for p in h}
    receiver={p:min((q for q in adjacent(*p,n) if h[q]<h[p]),key=lambda q:(h[q],q),default=None) for p in h}
    accumulation={p:1 for p in h}
    for p in sorted(h,key=lambda p:(-h[p],p)):
        q=receiver[p]
        if q is not None: accumulation[q]+=accumulation[p]
    moisture={p:round(min(1.,.12+.65/(1+min(abs(p[0]-q[0])+abs(p[1]-q[1]) for q in water))+.025*accumulation[p]),5) for p in h}
    return {'name':'GeoWire','version':1,'n':n,'step':step,'seed':seed,'cells':[{'cell':list(p),'z':h[p],'slope':round(slope[p],6),'water':p in water,'receiver':list(receiver[p]) if receiver[p] else None,'flow':accumulation[p],'moisture':moisture[p]} for p in sorted(h)]}


def growthwire(geo,count=38):
    n=geo['n']; step=geo['step']; cells={tuple(c['cell']):c for c in geo['cells']}
    if type(count)!=int or not 1<=count<=min(400,len(cells)): raise ValueError('Invalid settlement size')
    allowed={p for p,c in cells.items() if not c['water'] and c['slope']<=.34}
    if not allowed: raise ValueError('No viable site')
    center=(n-1)/2; seed=min(allowed,key=lambda p:(hypot(p[0]-center-4,p[1]-center),p))
    visited={}; frontier=[(0.,seed,None)]; costs={seed:0.}; rng=Random(geo['seed']+11)
    # Stable site attractiveness penalizes steep ground and rewards nearby moisture.
    noise={p:rng.uniform(0,.8) for p in sorted(allowed)}
    while frontier and len(visited)<count:
        cost,p,parent=heappop(frontier)
        if p in visited: continue
        visited[p]=parent
        for q in sorted(adjacent(*p,n)):
            if q not in allowed or q in visited: continue
            score=cost+1+4*cells[q]['slope']+noise[q]-.35*cells[q]['moisture']
            if score<costs.get(q,float('inf')):
                costs[q]=score; heappush(frontier,(score,q,p))
    if len(visited)!=count: raise ValueError('Requested growth exceeds connected viable land')
    roads=[]; lots=[]
    for i,(p,parent) in enumerate(visited.items()):
        c=cells[p]; x,y=(v*step for v in p); z=c['z']; phase=min(3,4*i//count)
        if parent is not None: roads.append({'from':list(parent),'to':list(p),'phase':phase})
        # Lots deliberately offset from road centerlines; separate from neighboring lots.
        cx=x+.27*step; cy=y+.27*step; half=.15*step; height=2.5+1.1*(i%3)
        lots.append({'id':f'lot-{i:03}','cell':list(p),'phase':phase,'kind':'market' if i==0 else 'workshop' if i%7==0 else 'home','box':{'lo':[cx-half,cy-half,z],'hi':[cx+half,cy+half,z+height]},'ground_status':'cell-center elevation proxy; foundation not qualified'})
    return {'name':'GrowthWire','version':1,'geo_digest':digest(geo),'center':list(seed),'lots':lots,'roads':roads,'method':'weighted connected frontier growth; four historical phases; no economic simulation'}


def ecowire(geo,growth):
    cells={tuple(c['cell']):c for c in geo['cells']}; n=geo['n']; step=geo['step']; rng=Random(geo['seed']+23)
    if growth['geo_digest']!=digest(geo): raise ValueError('Stale growth schematic')
    occupied={tuple(l['cell']) for l in growth['lots']}; reserved=occupied|{q for p in occupied for q in adjacent(*p,n)}
    plants=[]; accepted=set()
    order=sorted(cells,key=lambda p:(-cells[p]['moisture'],p))
    for p in order:
        c=cells[p]
        if p in reserved or c['water'] or c['slope']>.45: continue
        if any(q in accepted for q in adjacent(*p,n)): continue
        if rng.random()>.15+.65*c['moisture']: continue
        accepted.add(p); species='willow' if c['moisture']>.58 else 'pine' if c['slope']>.19 else 'oak'
        plants.append({'id':f'plant-{len(plants):04}','cell':list(p),'species':species,'position':[p[0]*step,p[1]*step,c['z']],'height':round(rng.uniform(2.5,6.2),3),'canopy_radius':round(min(step*.35,rng.uniform(1.1,2.7)),3)})
    return {'name':'EcoWire','version':1,'geo_digest':digest(geo),'growth_digest':digest(growth),'plants':plants,'method':'moisture/slope suitability, reserved settlement buffer, cardinal neighbor exclusion'}


def worldmesh(geo,growth,eco):
    m=WireMesh(); step=geo['step']; n=geo['n']; cells={tuple(c['cell']):c for c in geo['cells']}
    def p(c,offset=0): return (c[0]*step,c[1]*step,cells[c]['z']+offset)
    for row in sorted(cells):
        for q in ((row[0]+1,row[1]),(row[0],row[1]+1)):
            if q in cells: m.lines('water' if cells[row]['water'] and cells[q]['water'] else 'terrain',[p(row),p(q)],[(0,1)])
    for road in growth['roads']: m.lines('road',[p(tuple(road['from']),.12),p(tuple(road['to']),.12)],[(0,1)])
    for l in growth['lots']: m.box(Box(l['id'],tuple(l['box']['lo']),tuple(l['box']['hi'])))
    for t in eco['plants']:
        x,y,z=t['position']; h=t['height']; r=t['canopy_radius']; m.lines(t['id'],[(x,y,z),(x,y,z+h),(x-r,y,z+h*.55),(x+r,y,z+h*.55),(x,y-r,z+h*.55),(x,y+r,z+h*.55)],[(0,1),(1,2),(1,3),(1,4),(1,5),(2,3),(4,5)])
    return m
