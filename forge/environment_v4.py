"""Sequence-stable urban field and camera planning over Genesis V3.

The existing city planner remains authoritative for parcel geometry. Field
selection may thin candidates; it does not claim to simulate urban history.
"""
from copy import deepcopy
from math import hypot, sqrt, isfinite
from forge.surface_memory import digest, unit


DEFAULT_FIELDS={'density':1.,'prestige':.5,'commerce':.5,'vegetation':.5,'exposure':.5}


def fields_at(point, controls):
    if len(controls)>128: raise ValueError('Field control budget exceeded')
    sums={k:.25*v for k,v in DEFAULT_FIELDS.items()}; weights={k:.25 for k in sums}
    for control in controls:
        center=control['center']; radius=control['radius']
        if len(center)!=2 or not all(isfinite(v) for v in (*center,radius)) or radius<=0:
            raise ValueError('Invalid field support')
        weight=max(0.,1-hypot(point[0]-center[0],point[1]-center[1])/radius)**2
        for k,v in control['values'].items():
            if k not in sums: raise ValueError('Unknown urban field')
            sums[k]+=weight*unit(v); weights[k]+=weight
    return {k:sums[k]/weights[k] for k in sums}


def dot(a,b): return sum(x*y for x,y in zip(a,b))


def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def normalized(v):
    n=sqrt(dot(v,v))
    if n<1e-9: raise ValueError('Degenerate camera axis')
    return tuple(x/n for x in v)


def coverage(lot,camera):
    """Conservative bounding-sphere projected diameter, not occlusion measurement."""
    pos,target=camera['position'],camera['target']; width,height=camera['resolution']
    lens,sensor=camera['lens_mm'],camera.get('sensor_mm',36.)
    if len(pos)!=3 or len(target)!=3 or not all(isfinite(v) for v in (*pos,*target,width,height,lens,sensor)) or min(width,height,lens,sensor)<=0:
        raise ValueError('Invalid perspective camera')
    f=normalized(tuple(b-a for a,b in zip(pos,target)))
    right=normalized(cross(f,camera.get('up',[0,0,1])))
    up=cross(right,f)
    h=sum(lot['floor_heights'])+lot['roof_height_m']+1.6
    p=lot['projection_m']; r=sqrt((lot['width_m']/2+p)**2+(lot['depth_m']/2+p)**2+(h/2)**2)
    center=(lot['x'],lot['y'],lot.get('z',0.)+h/2)
    delta=tuple(b-a for a,b in zip(pos,center)); z=dot(delta,f)
    tx=sensor/(2*lens); ty=tx*height/width
    if z+r<=0 or abs(dot(delta,right))>z*tx+r*sqrt(1+tx*tx) or abs(dot(delta,up))>z*ty+r*sqrt(1+ty*ty):
        return 0.
    if z<=r+.01: return hypot(width,height)
    return min(hypot(width,height),2*r*lens*width/(sensor*(z-r)))


def allocate_detail(lot,cameras):
    if not cameras or len(cameras)>32: raise ValueError('Require 1..32 sequence cameras')
    scores=[coverage(lot,c) for c in cameras]; px=max(scores)
    quality='cinematic' if px>=650 else 'production' if px>=260 else 'preview' if px>=90 else 'blockout'
    return {'quality':quality,'max_pixels':round(px,2),'per_camera_pixels':[round(x,2) for x in scores]}


def city_v4(spec,height=None):
    from forge.environment_v3 import city_plan,inspect_city
    from forge.urban_grammar import roads,rect,envelope,overlaps
    from forge.monumental_composition import compose
    if spec.get('version')!='atelier.environment/4': raise ValueError('Require Genesis V4 manifest')
    base=deepcopy(spec['city'])
    total=segments=0
    for road in base['streets']:
        pts=[base['nodes'][road['from']],*road.get('via',[]),base['nodes'][road['to']]]
        segments+=len(pts)-1
        total+=sum(hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(pts,pts[1:]))
    if not isfinite(total) or total>2000 or segments>256: raise ValueError('City planning budget exceeded')
    plan=city_plan(base,height=height)
    controls=spec.get('fields',[]); cameras=spec['cameras']
    if not cameras or len(cameras)>32: raise ValueError('Require sequence camera coverage')
    if len(spec.get('plazas',[]))>32: raise ValueError('Plaza budget exceeded')
    corridors=[]
    for road in plan['streets']:
        corridors.extend(roads([plan['nodes'][road['from']],*road.get('via',[]),plan['nodes'][road['to']]],road.get('width',5.2),road.get('clearance',1.1)))
    reserves=[envelope(l,1.) for l in plan['landmarks']]; public=[]; props=[]; plaza_ids=set()
    for plaza in spec.get('plazas',[]):
        key=plaza['id']; x,y=plaza['center']; w,d=plaza['width'],plaza['depth']
        if not key or key in plaza_ids or not all(isfinite(v) for v in (x,y,w,d)) or min(w,d)<6 or max(w,d)>60:
            raise ValueError('Invalid public square')
        p=rect((x,y),0,w,d)
        if any(overlaps(p,q) for q in corridors+reserves): raise ValueError('Public square reservation conflicts')
        plaza_ids.add(key); public.append(p); reserves.append(p)
        # Keep the middle open; bench and planter footprints on opposite margins.
        props.extend([{'id':key+'/bench','kind':'bench','position':[x,y-d/2+.65,0.]},
                      {'id':key+'/planter','kind':'planter','position':[x,y+d/2-.85,0.]}])
    age={'new':.1,'established':.4,'weathered':.75,'ancient':.95}
    climate=spec.get('climate',{}); rain=unit(climate.get('rain',.5)); maintenance=unit(climate.get('maintenance',.5))
    rain_direction=climate.get('rain_direction',0.)
    if not isfinite(rain_direction): raise ValueError('Invalid rain direction')
    counts={k:0 for k in ('blockout','preview','production','cinematic')}
    for ward in plan['wards']:
        kept=[]
        for lot in ward['buildings']:
            p=envelope(lot,ward['gap_m']); field=fields_at((lot['x'],lot['y']),controls)
            sample=int(digest(lot['id'])[:12],16)/16**12
            if any(overlaps(p,q) for q in public) or sample>=field['density']:
                plan['rejected'].append({'id':lot['id'],'reason':'public space or density selection'}); continue
            lot['urban_fields']=field
            profile=lot['environment_profile']; profile['ornament']=round(.65*profile['ornament']+.35*field['prestige'],4)
            profile['revision']=digest({k:v for k,v in profile.items() if k!='revision'})
            lot['surface_memory']={'world_revision':plan['world_revision'],'age':age[lot['age']],
                'maintenance':maintenance,'rain':rain*field['exposure'],'rain_direction':rain_direction,
                'shelter':.15,'finish':.25,'repair':0.}
            detail=allocate_detail(lot,cameras); lot['detail']=detail; counts[detail['quality']]+=1
            kept.append(lot)
        ward['buildings']=kept
    for lot in plan['landmarks']:
        lot['composition']=compose(lot) if lot['archetype'] in ('government','palace') and lot['width_m']>=24 else None
    plan['building_count']=sum(counts.values())
    plan.update({'genesis_version':4,'detail_counts':counts,'plazas':deepcopy(spec.get('plazas',[])),
                 'public_props':props,'cameras':deepcopy(cameras),'manifest_revision':digest(spec)})
    if not inspect_city(plan)['passed']: raise ValueError('V4 city reservations failed')
    plan['revision']=digest({k:v for k,v in plan.items() if k!='revision'})
    return plan
