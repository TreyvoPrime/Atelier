"""Bounded, deterministic facade surface fields; artistic approximations, not physics certification."""
from hashlib import sha256
import json
from math import cos, isfinite, pi
from random import Random

# absorption, aging, oxidation, growth susceptibility
SUBSTRATES = {
    'limestone': (.72,.45,.0,.65), 'sandstone': (.85,.55,.0,.6),
    'granite': (.18,.18,.0,.25), 'brick': (.65,.4,.0,.55),
    'plaster': (.8,.65,.0,.55), 'timber': (.7,.8,.0,.45),
    'copper': (.08,.25,.95,.08), 'iron': (.08,.3,.8,.08),
    'ceramic': (.12,.16,.0,.18), 'slate': (.18,.2,.0,.3),
}


def unit(v):
    if type(v) not in (int,float) or not isfinite(v) or not 0<=v<=1:
        raise ValueError('Expected finite normalized value')
    return float(v)


def clamp(v): return max(0.,min(1.,v))


def digest(record):
    return sha256(json.dumps(record,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def surface_fields(spec, *, resolution=32, steps=24):
    """RGB masks: deposits, biological growth, aged finish/oxidation; bottom row first.

    Opening intervals are local metres, with sill/head measured from facade base.
    Explicit exposure and shelter are authored or derived from facade orientation.
    Conservative convex update: lateral diffusion .08, downward transfer .24.
    """
    if type(resolution) is not int or not 8<=resolution<=96 or type(steps) is not int or not 1<=steps<=96:
        raise ValueError('Surface field budget exceeded')
    if not all(isinstance(spec.get(k),str) and spec[k] for k in ('surface_id','world_revision','material_revision')):
        raise ValueError('Pin surface, world and material identities')
    absorption,aging,oxidation,growth=SUBSTRATES[spec['substrate']]
    age,maintenance,rain,shelter,finish,repair=(unit(spec.get(k,d)) for k,d in (
        ('age',.5),('maintenance',.5),('rain',.5),('shelter',0.),('finish',.2),('repair',0.)))
    w,h=spec['width'],spec['height']
    if not all(type(v) in (int,float) and isfinite(v) and .1<=v<=100 for v in (w,h)):
        raise ValueError('Invalid facade dimensions')
    yaw,wind=spec.get('yaw',0.),spec.get('rain_direction',0.)
    if not all(type(v) in (int,float) and isfinite(v) for v in (yaw,wind)):
        raise ValueError('Invalid orientation')
    openings=spec.get('openings',[])
    if len(openings)>100: raise ValueError('Opening budget exceeded')
    for o in openings:
        if not all(type(v) in (int,float) and isfinite(v) for v in o) or len(o)!=4 or not (0<=o[0]<o[1]<=w and 0<=o[2]<o[3]<=h):
            raise ValueError('Invalid opening bounds')
    exposure=rain*(1-shelter)*(.35+.65*max(0.,cos((yaw-wind)*pi/180)))
    altitude=spec.get('height_above_ground',0.)
    if type(altitude) not in (int,float) or not isfinite(altitude) or altitude<0: raise ValueError('Invalid ground height')
    rng=Random(int(sha256(spec['surface_id'].encode()).hexdigest()[:16],16)); n=resolution
    wet=[0.]*(n*n); source=[]; solid=[]; texture=[rng.uniform(.7,1.) for _ in range(n)]
    for j in range(n):
        z=(j+.5)*h/n
        for i in range(n):
            x=(i+.5)*w/n
            inside=any(a<=x<=b and c<=z<=d for a,b,c,d in openings)
            ledge=any(a-.1<=x<=b+.1 and 0<=c-z<=h/n*2 for a,b,c,d in openings)
            ground=max(0.,1-(altitude+z)/.75)
            solid.append(not inside)
            source.append(0. if inside else clamp(exposure*(.035+.065*ledge)*texture[i]+rain*ground*.08))
    dry=.06+.12*(1-absorption)
    for _ in range(steps):
        new=[0.]*(n*n)
        for j in range(n):
            for i in range(n):
                k=j*n+i
                if not solid[k]: continue
                def neighbor(x,y):
                    q=y*n+x
                    return wet[q] if 0<=x<n and 0<=y<n and solid[q] else wet[k]
                # Top boundary supplies no upstream flux; lateral barriers reflect.
                above=wet[k+n] if j<n-1 and solid[k+n] else 0.
                new[k]=clamp((1-.16-.24-dry)*wet[k]+.08*(neighbor(i-1,j)+neighbor(i+1,j))+.24*above+source[k])
        wet=new
    masks=[]; factor=age*(1-.8*maintenance)*(1-.65*repair)
    for k,m in enumerate(wet):
        if not solid[k]: masks.append([0.,0.,0.]); continue
        deposit=clamp(factor*m*(.3+.7*absorption)*1.5)
        moss=clamp(factor*growth*m*m*2.8)
        aged=clamp(factor*(aging*(1-.7*finish)+oxidation*m)*(.75+.25*texture[k%n]))
        masks.append([round(deposit,6),round(moss,6),round(aged,6)])
    return {'version':'atelier.surface/1','surface_id':spec['surface_id'],'input_revision':digest(spec),
            'resolution':n,'steps':steps,'exposure':exposure,'masks':masks,
            'mean_moisture':sum(wet)/max(1,sum(solid)),
            'scope':'bounded facade-grid approximation; no calibrated hydrology'}
