"""Bounded facade relief and deterministic contextual pigment variation."""
from math import ceil, isfinite, floor
from random import Random

def masonry(length,z0,z1,openings,*,course=.24,block=.48,budget=5000):
    if not all(isfinite(v) for v in (length,z0,z1,course,block)) or min(length,course,block)<=0 or z1<=z0 or type(budget) is not int or budget<1:
        raise ValueError('Invalid masonry dimensions')
    result=[]
    rows=ceil((z1-z0)/course)
    if rows*(ceil(length/block)+2)>budget: raise ValueError('Masonry budget exceeded')
    for row in range(rows):
        a=z0+row*course; b=min(z1,a+course)
        if b-a<.04: continue
        spans=[(.06,length-.06)]
        for op in openings:
            if b<=op['z0']-.04 or a>=op['z1']+.04: continue
            lo,hi=op['u0']-.06,op['u1']+.06
            spans=[q for l,r in spans for q in ([(l,r)] if hi<=l or lo>=r else [(l,min(r,lo)),(max(l,hi),r)]) if q[1]-q[0]>.04]
        offset=block/2 if row%2 else 0
        for l,r in spans:
            for i in range(floor((l+offset)/block),ceil((r+offset)/block)):
                x=max(l,i*block-offset); y=min(r,(i+1)*block-offset)
                if y-x>.04:
                    result.append((x+.012,y-.012,a+.012,b-.012))
                    if len(result)>budget: raise ValueError('Masonry budget exceeded')
    return result

def weather_palette(color,*,age='established',exposure=.5,maintenance=.5,seed=0):
    ages={'new':.05,'established':.25,'weathered':.65,'ancient':.9}
    if age not in ages or len(color)!=4 or not all(isfinite(v) and 0<=v<=1 for v in [*color,exposure,maintenance]):
        raise ValueError('Invalid weathering inputs')
    wear=ages[age]*exposure*(1-.75*maintenance)
    jitter=Random(seed).uniform(-.025,.025)
    tint=[max(0.,min(1.,v*(1-.19*wear)+jitter)) for v in color[:3]]+[color[3]]
    return {'color':tint,'wear':wear}
