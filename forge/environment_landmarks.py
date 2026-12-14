"""Explicit monumental reservations and native Forge spec adapter."""
from math import isfinite
from forge.urban_grammar import envelope, overlaps

def reserve_landmarks(spec,corridors,reserved):
    result=[]; ids=set()
    for row in spec.get('landmarks',[]):
        key=row['id']; kind=row['archetype']
        if not isinstance(key,str) or not key or key in ids or kind not in ('government','palace','temple','tower'):
            raise ValueError('Invalid landmark identity or archetype')
        x,y=row['center']; w,d=row['width'],row['depth']; yaw=row.get('yaw',0)
        if not all(type(v) in (int,float) and isfinite(v) for v in (x,y,w,d,yaw)) or not 5<=w<=40 or not 5<=d<=40:
            raise ValueError('Invalid landmark reservation')
        lot={'id':key,'archetype':kind,'x':x,'y':y,'yaw_deg':yaw,'width_m':w,'depth_m':d,'projection_m':3.0}
        p=envelope(lot,1.)
        if any(overlaps(p,q) for q in corridors+reserved): raise ValueError('Landmark reservation conflicts: '+key)
        reserved.append(p); ids.add(key); result.append(lot)
    return result

def landmark_spec(lot):
    from forge.styles import build_archetype_spec
    base=build_archetype_spec(lot['archetype'],wealth='royal',seed=42,building_id=lot['id'],name=lot['id'])
    return base.clone({'dimensions':{'width':lot['width_m'],'length':lot['depth_m'],'orientation_deg':0.},
                       'identity':{'art_direction':'cinematic_anime'}})
