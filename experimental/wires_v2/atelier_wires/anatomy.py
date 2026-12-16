from math import isfinite, dist
from .core import WireMesh

# Z-up illustrative skeletons, normalized to overall height. Not skinning rigs.
TEMPLATES={
 'humanoid': [('pelvis',None,(0,0,.53)),('spine','pelvis',(0,0,.70)),('neck','spine',(0,0,.84)),('head','neck',(0,0,.95)),('shoulder.L','spine',(.15,0,.79)),('elbow.L','shoulder.L',(.28,0,.64)),('hand.L','elbow.L',(.39,0,.50)),('shoulder.R','spine',(-.15,0,.79)),('elbow.R','shoulder.R',(-.28,0,.64)),('hand.R','elbow.R',(-.39,0,.50)),('hip.L','pelvis',(.09,0,.51)),('knee.L','hip.L',(.10,-.02,.27)),('foot.L','knee.L',(.10,-.05,.035)),('hip.R','pelvis',(-.09,0,.51)),('knee.R','hip.R',(-.10,-.02,.27)),('foot.R','knee.R',(-.10,-.05,.035))],
 'quadruped': [('pelvis',None,(0,.48,.75)),('spine','pelvis',(0,-.32,.78)),('neck','spine',(0,-.58,.93)),('head','neck',(0,-.77,.96)),('tail','pelvis',(0,.83,.68)),*[(f'{part}.{side}',parent,(sgn*x,y,z)) for side,sgn in [('L',1),('R',-1)] for part,parent,x,y,z in [('front_shoulder','spine',.18,-.34,.73),('front_knee',f'front_shoulder.{side}',.18,-.30,.36),('front_foot',f'front_knee.{side}',.18,-.37,.035),('hind_hip','pelvis',.18,.47,.72),('hind_knee',f'hind_hip.{side}',.18,.35,.40),('hind_foot',f'hind_knee.{side}',.18,.51,.035)]]],
 'bird': [('pelvis',None,(0,0,.48)),('chest','pelvis',(0,-.12,.66)),('neck','chest',(0,-.23,.82)),('head','neck',(0,-.31,.96)),('tail','pelvis',(0,.43,.42)),*[(f'{part}.{side}',parent,(sgn*x,y,z)) for side,sgn in [('L',1),('R',-1)] for part,parent,x,y,z in [('wing_root','chest',.14,-.10,.66),('wing_elbow',f'wing_root.{side}',.45,.04,.69),('wing_tip',f'wing_elbow.{side}',.85,.23,.58),('hip','pelvis',.09,0,.46),('knee',f'hip.{side}',.10,-.04,.24),('foot',f'knee.{side}',.10,-.09,.03)]]]}


def anatomywire(family='humanoid',height=1.7):
    if family not in TEMPLATES or not isfinite(height) or not .1<=height<=30: raise ValueError('Unsupported anatomical template or scale')
    joints=[]; known={}
    for name,parent,coords in TEMPLATES[family]:
        pos=tuple(round(v*height,6) for v in coords)
        if parent is not None and (parent not in known or dist(pos,known[parent])<1e-6): raise ValueError('Invalid skeleton topology')
        known[name]=pos; joints.append({'id':name,'parent':parent,'position':pos,'length':round(dist(pos,known[parent]),6) if parent else None})
    return {'name':'AnatomyWire','version':1,'family':family,'height_m':height,'joints':joints,'scope':'schematic joint anchors only; no skin weights, muscles, joint limits or motion certification'}


def anatomymesh(spec):
    m=WireMesh(); joints=spec['joints']; ix={j['id']:i for i,j in enumerate(joints)}
    m.lines(spec['family'],[j['position'] for j in joints],[(ix[j['parent']],i) for i,j in enumerate(joints) if j['parent'] is not None]); return m
