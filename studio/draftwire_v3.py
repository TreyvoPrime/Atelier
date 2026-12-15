"""Conservative static grounding repair planning and audit gates."""
import hashlib
import json
from math import isfinite


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def grounding(probes, tolerance, max_drop):
    """Each probe is a list of (support name, signed gap) observations."""
    if not 0 < tolerance < max_drop or not isfinite(max_drop):
        raise ValueError('Invalid repair limits')
    if len(probes)<3 or len(probes)>64:
        return {'status':'insufficient_or_excessive_probes'}
    chosen=[]
    for hits in probes:
        if any(not isfinite(gap) for _,gap in hits): raise ValueError('Invalid gap')
        # A hit above the anchor means ambiguous/penetrating support.
        if any(gap < -tolerance for _,gap in hits): return {'status':'penetration_candidate'}
        hits=sorted((gap,name) for name,gap in hits)
        if not hits: return {'status':'missing_support'}
        gap,name=hits[0]
        if len(hits)>1 and hits[1][0]-gap<=tolerance:
            return {'status':'ambiguous_support'}
        chosen.append((gap,name))
    names={n for _,n in chosen}; gaps=[g for g,_ in chosen]
    if len(names)!=1 or max(gaps)-min(gaps)>tolerance:
        return {'status':'uneven_or_multiple_supports'}
    name=chosen[0][1]
    if max(abs(g) for g in gaps)<=tolerance:
        return {'status':'contact','support':name,'gaps':gaps}
    if min(gaps)<=tolerance or max(gaps)>max_drop:
        return {'status':'outside_repair_limits','support':name,'gaps':gaps}
    return {'status':'drop_candidate','support':name,'gaps':gaps,'dz':-min(gaps)}


def sweep_blockers(lo, hi, dz, obstacles, support, tolerance):
    """Conservative downward translation envelope, excluding only target support.

    Selected support must have no geometry above the proposed bottom by more
    than tolerance. All other bounds, including allowed joins, are blockers.
    """
    if not isfinite(dz) or dz>=0 or support not in obstacles:
        raise ValueError('Expected downward move and named support')
    lower=(lo[0],lo[1],lo[2]+dz)
    hits=[]
    for name,(a,b) in sorted(obstacles.items()):
        if name==support:
            if b[2]>lower[2]+tolerance: hits.append(name)
        elif all(min(x,y)-max(u,v)>=-tolerance for x,y,u,v in zip(hi,b,lower,a)):
            hits.append(name)
    return hits


def consistent_move(observations, tolerance):
    if not observations or any(o['status']!='drop_candidate' for o in observations): return None
    if len({o['support'] for o in observations})!=1: return None
    gaps=[g for o in observations for g in o['gaps']]
    if max(gaps)-min(gaps)>tolerance: return None
    return {'support':observations[0]['support'],'dz':-min(gaps)}


def audit_issues(base, structure, expected_contact=None):
    """Exact issue signatures; conservative subset comparison after repair."""
    issues=[]
    for c in base['collisions']: issues.append(['collision',c])
    for i,c in enumerate(base['contacts']):
        if c['status']!='contact':
            issues.append(['contact',i,c['object'],c['support'],c['status'],c['gap']])
    for c in base['clearances']:
        if c['status']=='clearance_candidate': issues.append(['clearance',c])
    for c in structure['connections']:
        if c['status']!='contact': issues.append(['connection',c])
    for n in structure['structure']['unrooted']: issues.append(['unrooted',n])
    for r in structure['routes']:
        for i in r['support_issues']: issues.append(['route_support',r['id'],i])
        for h in r['clearance_candidates']: issues.append(['route_clearance',r['id'],h])
    for c in structure['near_intersections']:
        if c['status']=='no_surface_pair_detected': continue
        if expected_contact is not None and set(c['pair'])==set(expected_contact) and c['status']=='surface_contact_or_intersection': continue
        issues.append(['near',c])
    return {digest(i) for i in issues}


def invalidation(shots, changed, complete=False):
    """Static edits can affect every frame; shot map only prioritizes review."""
    changed=set(changed)
    ids=sorted(s['id'] for s in shots if not complete or s.get('objects') is None or changed.intersection(s['objects']))
    return {'changed_objects':sorted(changed),'review_shots':ids,'cache_policy':'invalidate_old_stage_key',
            'reuse_authorized':False,'scope':'All frames; lighting, shadows, reflection and indirect dependencies require review.'}
