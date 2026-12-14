"""Persona V6: shared, versioned art direction and measurable static style review.
The profile is a project convention, not a universal measure of facial appeal.
"""
from dataclasses import asdict, replace
import math
import numpy as np
from . import v5

PROFILE = {
    'id': 'roses-harmony-1',
    'ranges': {'eye_scale': (.98, 1.14), 'eye_openness': (.80,.92),
               'eye_spacing': (.94,1.02), 'eye_tilt': (.025,.125),
               'hair_sheen': (.34,.48), 'blush': (.18,.30),
               'costume_detail': (.42,.58), 'iris_detail': (.68,.88)},
    'geometry': {'eye_width_fraction': (.24,.33), 'eye_height_width': (.32,.49),
                 'eye_gap_width': (.32,.78), 'head_body_ratio': (6.3,7.5)},
    'preview': {'shadow_floor': .74, 'shadow_skin': [1.01,.92,.97],
                'shadow_other': [.93,.93,1.02], 'outline': [43,36,48],
                'background': [45,49,60], 'direction': [-.3,-.8,.5]},
}


def normalize(d):
    """Clamp shared style controls; do not replace identity, palette or wardrobe."""
    d.validate()
    changes={}
    for key,(lo,hi) in PROFILE['ranges'].items():
        old=getattr(d,key);new=min(hi,max(lo,old))
        if old!=new:changes[key]=new
    return replace(d,**changes).validate(), {k:{'before':getattr(d,k),'after':v} for k,v in changes.items()}


def geometry_metrics(parts):
    face=parts['face'];width=np.ptp(face.vertices[:,0]);head=np.ptp(face.vertices[:,2]);height=max(m.bounds[1,2] for m in parts.values())-min(m.bounds[0,2] for m in parts.values())
    l,r=[parts['eye_white_'+s] for s in ('L','R')]
    # aperture aspect measured in its local projected x/z principal orientation,
    # removing tilt using a least-squares centerline slope.
    def aperture(m):
        x,z=m.vertices[:,0],m.vertices[:,2];x=x-x.mean();z=z-z.mean();slope=float(x@z/(x@x));return np.ptp(x),np.ptp(z-slope*x)
    lw,lh=aperture(l);rw,rh=aperture(r);ew=(lw+rw)/2
    return {'eye_width_fraction':float(ew/width),'eye_height_width':float((lh+rh)/2/ew),'eye_gap_width':float((r.bounds[0,0]-l.bounds[1,0])/ew),'head_body_ratio':float(height/head)}


def inspect(parts,d,head):
    base=v5.inspect(parts,d,head);metrics=geometry_metrics(parts);flags=[]
    for key,(lo,hi) in PROFILE['ranges'].items():
        value=getattr(d,key)
        if not lo-1e-9<=value<=hi+1e-9:flags.append({'code':'style_parameter','field':key,'value':value,'range':[lo,hi]})
    for key,(lo,hi) in PROFILE['geometry'].items():
        value=metrics[key]
        if not math.isfinite(value) or not lo<=value<=hi:flags.append({'code':'style_geometry','field':key,'value':value,'range':[lo,hi]})
    if base['eye_issues']:flags.append({'code':'eye_visibility','count':len(base['eye_issues'])})
    return {**base,'harmony':{'profile':PROFILE['id'],'metrics':metrics,'flags':flags,'style_checks_pass':not flags,'human_artistic_approval':False}}


def generate(d):
    fitted,changes=normalize(d);parts,head=v5.generate(fitted)
    return parts,fitted,head,changes
