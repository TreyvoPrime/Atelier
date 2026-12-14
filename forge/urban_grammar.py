"""Street-facing, constraint-checked ward plans for the existing Architecture Forge.
All dimensions in metres. Pure Python; polygons are conservative plan envelopes.
"""
from hashlib import sha256
from math import atan2, cos, degrees, hypot, isfinite, radians, sin, tan
from random import Random


FAMILIES = {
    'lower': [('house','gable',2,5.0,5.5), ('workshop','gambrel',2,6.5,6.5), ('townhouse','gable',3,5.5,6.0)],
    'market': [('shop','gable',2,6.5,6.5), ('townhouse','mansard',3,5.5,7.0), ('shop','hip',3,7.0,6.5), ('house','gable',2,5.0,6.0)],
    'upper': [('townhouse','mansard',3,6.5,7.0), ('townhouse','hip',4,7.0,7.5), ('shop','hip',3,7.5,7.0)],
}
WEALTH = {'lower':'humble','market':'modest','upper':'prosperous'}


def point(p):
    if len(p)!=2 or not all(type(v) in (int,float) and isfinite(v) for v in p):
        raise ValueError('Expected finite XY point')
    return tuple(p)


def transform(center,yaw,x,y):
    a=radians(yaw)
    return (center[0]+cos(a)*x-sin(a)*y,center[1]+sin(a)*x+cos(a)*y)


def rect(center,yaw,width,depth):
    return [transform(center,yaw,x,y) for x,y in ((-width/2,-depth/2),(width/2,-depth/2),(width/2,depth/2),(-width/2,depth/2))]


def overlaps(a,b):
    """Separating axis test for convex rectangles; touching is reserved space."""
    for poly in (a,b):
        for p,q in zip(poly,poly[1:]+poly[:1]):
            axis=(q[1]-p[1],p[0]-q[0])
            aa=[x*axis[0]+y*axis[1] for x,y in a]
            bb=[x*axis[0]+y*axis[1] for x,y in b]
            if max(aa)<min(bb)-1e-8 or max(bb)<min(aa)-1e-8:
                return False
    return True


def roads(spine,width,clearance):
    if len(spine)<2 or any(not isfinite(v) or v<=0 for v in (width,clearance)):
        raise ValueError('Invalid street')
    result=[]
    for a,b in zip(spine,spine[1:]):
        a,b=point(a),point(b); dx,dy=b[0]-a[0],b[1]-a[1]; length=hypot(dx,dy)
        if length<.01: raise ValueError('Duplicate street point')
        pad=width/2+clearance
        result.append(rect(((a[0]+b[0])/2,(a[1]+b[1])/2),degrees(atan2(dy,dx)),length+2*pad,2*pad))
    return result


def envelope(lot,gap=0):
    # Extra metre on every side reserves trim, steps and roof projection.
    margin=lot['projection_m']+gap/2
    return rect((lot['x'],lot['y']),lot['yaw_deg'],lot['width_m']+2*margin,lot['depth_m']+2*margin)


def terrain_samples(lot,height):
    """Sample world-oriented footprint corners, edge centres and centre."""
    w,d=lot['width_m']/2,lot['depth_m']/2
    values=[]
    for x in (-w,0,w):
        for y in (-d,0,d):
            p=transform((lot['x'],lot['y']),lot['yaw_deg'],x,y)
            z=height(*p)
            if type(z) not in (int,float) or not isfinite(z): raise ValueError('Missing terrain support')
            values.append(z)
    return {'min_z':min(values),'max_z':max(values),'relief_m':max(values)-min(values)}


def plan_ward(spine,*,mode='market',ward='ward',seed=42,elevation=0.,street_width=5.2,clearance=1.1,gap=.6,height=None,max_relief=.85):
    """Stable per-parcel seeds, varied families and fail-closed road/parcel placement."""
    spine=[point(p) for p in spine]
    corridor=roads(spine,street_width,clearance)
    if mode not in FAMILIES or not all(isfinite(v) for v in (elevation,gap,max_relief)) or min(gap,max_relief)<0:
        raise ValueError('Invalid district parameters')
    segments=[]; total=0.
    for a,b in zip(spine,spine[1:]):
        length=hypot(b[0]-a[0],b[1]-a[1]); segments.append((total,total+length,a,b)); total+=length
    def sample(s):
        for start,end,a,b in segments:
            if s<=end:
                t=(s-start)/(end-start); yaw=degrees(atan2(b[1]-a[1],b[0]-a[0]))
                return ((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t),yaw)
        raise ValueError('Parcel outside street')
    lots=[]; reserved=[]; rejected=[]
    for side in (-1,1):
        s=4.5; index=0; previous=None
        while s<total-3:
            key=f'{ward}-{side}-{index:03d}'
            rng=Random(int(sha256(f'{seed}:{key}'.encode()).hexdigest()[:16],16))
            choices=[v for v in FAMILIES[mode] if v!=previous] or FAMILIES[mode]
            family=rng.choice(choices); kind,roof,floors,w,d=family
            w=round(w*rng.uniform(.93,1.07),2); d=round(d*rng.uniform(.93,1.07),2)
            projection=1.05; ground=3.45 if kind in ('shop','workshop') else 3.05
            heights=[ground]+[round(rng.uniform(2.65,2.95),2) for _ in range(floors-1)]
            pitch=rng.uniform(31,42) if roof in ('gable','gambrel') else rng.uniform(26,37)
            center,tangent=sample(s); yaw=tangent if side==1 else tangent+180
            nx,ny=-sin(radians(tangent))*side,cos(radians(tangent))*side
            placed=False
            for extra in (0,.5,1,1.5,2,3):
                offset=street_width/2+clearance+d/2+projection+extra+.05
                lot={'id':key,'x':center[0]+nx*offset,'y':center[1]+ny*offset,'z':elevation,
                     'yaw_deg':yaw,'frontage':list(center),'side':side,'district_mode':mode,'archetype':kind,
                     'roof_type':roof,'floors':floors,'floor_heights':heights,'width_m':w,'depth_m':d,
                     'roof_pitch_deg':round(pitch,2),'roof_height_m':round(min(w,d)/2*tan(radians(pitch)),2),
                     'projection_m':projection,'seed':rng.randrange(2**31),'wealth':WEALTH[mode],
                     'age':rng.choice(('established','weathered')),'wall_style':'brick' if mode=='lower' or kind=='workshop' else 'plaster'}
                poly=envelope(lot,gap)
                if any(overlaps(poly,q) for q in corridor+reserved): continue
                try: support=terrain_samples(lot,height or (lambda x,y:elevation))
                except ValueError: continue
                if support['relief_m']>max_relief: continue
                lot['z']=support['max_z']; lot['terrain']=support
                lots.append(lot); reserved.append(poly); previous=family; placed=True; break
            if not placed: rejected.append({'id':key,'reason':'clearance or terrain constraints'})
            # A rejection does not change the deterministic seeds of later parcels.
            s+=max(8.8,w+2*projection+gap+.5); index+=1
    return {'layout_version':2,'ward':ward,'district_mode':mode,'spine':spine,'street_width_m':street_width,
            'clearance_m':clearance,'gap_m':gap,'max_relief_m':max_relief,'buildings':lots,'rejected':rejected,
            'props':[],'trees':[],'landmarks':[],'scope':'conservative plan envelopes; actual meshes require validation'}


def audit(plan):
    corridor=roads(plan['spine'],plan['street_width_m'],plan['clearance_m'])
    defects=[]; reserved=[]; ids=set()
    for lot in plan['buildings']:
        key=lot['id']; p=envelope(lot,plan['gap_m'])
        if key in ids: defects.append([key,'duplicate_id'])
        ids.add(key)
        if any(overlaps(p,q) for q in corridor): defects.append([key,'street_clearance'])
        for other,q in reserved:
            if overlaps(p,q): defects.append([key,'overlap:'+other])
        x,y=transform((lot['x'],lot['y']),lot['yaw_deg'],0,-1)
        dx,dy=lot['frontage'][0]-lot['x'],lot['frontage'][1]-lot['y']
        if (x-lot['x'])*dx+(y-lot['y'])*dy < .98*hypot(dx,dy): defects.append([key,'frontage'])
        reserved.append((key,p))
    return {'passed':not defects,'buildings':len(ids),'defects':defects,'roof_families':sorted({b['roof_type'] for b in plan['buildings']}),
            'scope':'plan envelopes only; no structural engineering or visual approval'}


def spec_overrides(lot):
    """Translate the grammar into existing BuildingSpec dimensions and openings."""
    commercial=lot['archetype'] in ('shop','workshop')
    return {'dimensions':{'width':lot['width_m'],'length':lot['depth_m'],'floor_count':lot['floors'],
             'floor_heights':lot['floor_heights'],'roof_height':lot['roof_height_m'],'roof_pitch_deg':lot['roof_pitch_deg'],
             'orientation_deg':0.0,'foundation_depth':.45},
            'architecture':{'footprint':'rectangular','roof_type':lot['roof_type'],'roof_overhang':.38,
             'foundation_type':'stone_base','columns':False,'tower':None,'balconies':[],
             'stairs':{'enabled':False,'exterior':False},
             'windows':{'width':1.35 if commercial else .95,'height':1.35,'spacing':2.15 if commercial else 2.45,'sill_height':.85,'shutters':lot['district_mode']=='lower','arched':lot['district_mode']=='upper'},
             'doors':[{'wall':0,'offset':0.,'width':1.4 if commercial else 1.05,'height':2.2,'style':'paneled','steps':True,'porch':False}],
             'details':{'beams':lot['wall_style']=='plaster','cornices':True,'braces':lot['district_mode']=='lower','chimney':True,'roof_trim':True}}}
