"""Genesis V3: hierarchical architectural profiles and connected city plans.

Pure planning layer over the existing ward grammar. No new canonical database.
Coordinates are metres. Roads and buildings use conservative plan reservations.
"""
from copy import deepcopy
from hashlib import sha256
from math import hypot, isfinite
import json

from forge.urban_grammar import plan_ward, roads, envelope, overlaps, audit


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def resolve_profile(layers):
    """Explicit inheritance; lower levels can narrow but never broaden allowed sets."""
    result={}
    for layer in layers:
        if set(layer)-{'id','allowed_roofs','allowed_walls','max_floors','palette','ornament','exposure'}:
            raise ValueError('Unknown architectural profile property')
        if not layer.get('id'):
            raise ValueError('Profile identity required')
        for field in ('allowed_roofs','allowed_walls'):
            if field in layer:
                values=layer[field]
                valid={'gable','hip','mansard','gambrel'} if field=='allowed_roofs' else {'brick','plaster'}
                if not isinstance(values,list) or not values or set(values)-valid:
                    raise ValueError('Invalid architectural vocabulary')
                if field in result and not set(values)<=set(result[field]):
                    raise ValueError('Child profile broadens parent vocabulary')
                result[field]=sorted(set(values))
        if 'max_floors' in layer:
            v=layer['max_floors']
            if type(v) is not int or not 1<=v<=4 or v>result.get('max_floors',4):
                raise ValueError('Invalid or broadened floor limit')
            result['max_floors']=v
        if 'palette' in layer:
            for key,c in layer['palette'].items():
                if key not in ('wall','roof','trim') or len(c)!=4 or not all(type(v) in (int,float) and isfinite(v) and 0<=v<=1 for v in c):
                    raise ValueError('Invalid palette')
                result.setdefault('palette',{})[key]=list(c)
        if 'exposure' in layer:
            v=layer['exposure']
            if type(v) not in (float,int) or not isfinite(v) or not 0<=v<=1: raise ValueError('Invalid exposure')
            result['exposure']=v
        if 'ornament' in layer:
            v=layer['ornament']
            if type(v) not in (int,float) or not isfinite(v) or not 0<=v<=1:
                raise ValueError('Invalid ornament density')
            result['ornament']=v
    result.setdefault('allowed_roofs',['gable','gambrel','hip','mansard'])
    result.setdefault('allowed_walls',['brick','plaster'])
    result.setdefault('max_floors',4)
    result.setdefault('palette',{})
    result.setdefault('ornament',.5)
    result['lineage']=[l['id'] for l in layers]
    result['revision']=digest(result)
    return result


def city_plan(spec, height=None):
    """Generate connected authored street network, then reserve parcels globally.

    Connectivity uses shared endpoint node IDs, not inferred crossing geometry.
    Explicit street paths supply their endpoints and intermediate vertices.
    """
    if spec.get('version')!='atelier.environment/3' or not spec.get('id') or not spec.get('world_revision'):
        raise ValueError('Pin city identity and world revision')
    nodes=spec['nodes']; streets=spec['streets']
    if not nodes or not streets or len(streets)>100:
        raise ValueError('Require bounded nonempty road network')
    adjacency={k:set() for k in nodes}; corridors=[]; prepared=[]; seen=set()
    for row in streets:
        key=row['id']; a,b=row['from'],row['to']
        if not key or key in seen or a==b or a not in nodes or b not in nodes:
            raise ValueError('Invalid street identity or endpoints')
        seen.add(key); adjacency[a].add(b); adjacency[b].add(a)
        spine=[nodes[a],*row.get('via',[]),nodes[b]]
        width=row.get('width',5.2); clear=row.get('clearance',1.1)
        corridor=roads(spine,width,clear)
        corridors.extend(corridor)
        prepared.append((row,spine,width,clear))
    visited=set(); stack=[next(iter(nodes))]
    while stack:
        k=stack.pop()
        if k not in visited:
            visited.add(k); stack.extend(adjacency[k]-visited)
    if visited!=set(nodes):
        raise ValueError('Disconnected street network')
    from forge.environment_landmarks import reserve_landmarks
    reserved=[]; wards=[]; rejected=[]; ids=set()
    landmarks=reserve_landmarks(spec,corridors,reserved)
    landmark_ids={l['id'] for l in landmarks}
    for row,spine,width,clear in sorted(prepared,key=lambda x:x[0]['id']):
        profile=resolve_profile([spec['civilization'],spec.get('city_profile',{'id':spec['id']}),row.get('profile',{'id':row['id']})])
        ward=plan_ward(spine,mode=row.get('mode','market'),ward=spec['id']+'-'+row['id'],
                       seed=spec.get('seed',42),street_width=width,clearance=clear,height=height)
        accepted=[]
        for lot in ward['buildings']:
            p=envelope(lot,ward['gap_m'])
            if lot['roof_type'] not in profile['allowed_roofs'] or lot['wall_style'] not in profile['allowed_walls'] or lot['floors']>profile['max_floors']:
                rejected.append({'id':lot['id'],'reason':'profile constraint'}); continue
            if any(overlaps(p,q) for q in corridors+reserved):
                rejected.append({'id':lot['id'],'reason':'cross-street reservation'}); continue
            if lot['id'] in ids or lot['id'] in landmark_ids: raise ValueError('Duplicate building ID')
            ids.add(lot['id']); reserved.append(p)
            lot['environment_profile']=deepcopy(profile)
            accepted.append(lot)
        rejected.extend(ward['rejected'])
        ward['buildings']=accepted
        wards.append(ward)
    result={'version':'atelier.environment/3','id':spec['id'],'world_revision':spec['world_revision'],
            'source_revision':digest(spec),'nodes':deepcopy(nodes),'streets':deepcopy(streets),'wards':wards,
            'landmarks':landmarks,'rejected':rejected,'building_count':len(ids),'scope':'connected authored road graph and parcel envelopes; not mesh or terrain navigation verification'}
    result['revision']=digest(result)
    return result


def inspect_city(plan):
    corridors=[]
    for row in plan['streets']:
        corridors.extend(roads([plan['nodes'][row['from']],*row.get('via',[]),plan['nodes'][row['to']]],row.get('width',5.2),row.get('clearance',1.1)))
    reserved=[]; ids=set(); defects=[]
    landmark_ids=set()
    for lot in plan.get('landmarks',[]):
        p=envelope(lot,1.)
        if lot['id'] in landmark_ids or any(overlaps(p,q) for q in corridors+reserved): defects.append([lot['id'],'landmark conflict'])
        landmark_ids.add(lot['id']); reserved.append(p)
    for ward in plan['wards']:
        defects.extend(audit(ward)['defects'])
        for lot in ward['buildings']:
            key=lot['id']; p=envelope(lot,ward['gap_m'])
            if key in ids or key in landmark_ids: defects.append([key,'duplicate'])
            ids.add(key)
            if any(overlaps(p,q) for q in corridors): defects.append([key,'road'])
            if any(overlaps(p,q) for q in reserved): defects.append([key,'cross-ward overlap'])
            reserved.append(p)
    return {'passed':not defects,'buildings':len(ids),'defects':defects,'scope':'plan geometry only'}


def detail_tier(lot, viewpoints, *, near=18., middle=55.):
    """Distance-based review recommendation, not visibility or LOD equivalence."""
    if not 0<near<middle or not viewpoints: raise ValueError('Invalid detail thresholds')
    d=min(hypot(lot['x']-p[0],lot['y']-p[1]) for p in viewpoints)
    return 'cinematic' if d<=near else 'production' if d<=middle else 'blockout'
