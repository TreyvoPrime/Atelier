"""Study 3C: curved, layered spiritual mane for an authored fantasy apparition.
Preserves Concept B anatomy. No physical creature simulation.
"""
import numpy as np
from studio.wolf_forms import wolf_form
from studio.illustrated_flame import blade, smooth

# Neck-to-tip cubic curves, broad sculptural shapes rather than line strokes.
MANE = (
    (((-.30,.41),(-.61,.53),(-.76,.73),(-1.02,.59)),.145),
    (((-.40,.26),(-.72,.34),(-.95,.19),(-1.27,.40)),.165),
    (((-.44,.07),(-.75,.04),(-1.02,.18),(-1.39,-.07)),.173),
    (((-.41,-.12),(-.65,-.32),(-1.00,-.14),(-1.24,-.42)),.149),
    (((-.32,-.29),(-.53,-.49),(-.67,-.45),(-.82,-.72)),.115),
)

def refined_wolf(t,start=.8,scale=.95):
    if not np.isfinite([t,start,scale]).all() or scale<=0:raise ValueError('wolf inputs')
    u=t-start
    # Retain the original sculpted head, jaw, eyes and ears. Replace the angular mane.
    # A monotonic time map gives the original form a longer, readable hold.
    source_t=1.+np.interp(u,[-1.,0.,.55,1.65,2.55,4.],[0.,0.,.48,1.25,1.87,2.5])
    parts=[p for p in wolf_form(source_t,'partial',1.,scale) if not p['id'].startswith('mane-')]
    for side in (-1,1):
        for i,(points,width) in enumerate(MANE):
            r=smooth((u-.035*i)/.50); alpha=r*(1-smooth((u-1.65-.025*i)/.78))
            g=blade(points,width,t,seed=71+i,scale=scale,reveal=max(.04,r),sections=24,depth=side*(.17+.026*(i%3)),phase=side*.45)
            # Bend the surfaces around the skull instead of layering everything in one plane.
            v=g['vertices'];s=np.repeat(np.linspace(0,1,len(v)//9),9);v[:,1]+=side*scale*(.10*np.sin(np.pi*s)+.05*s)
            if side<0:v[:,1]-=.08*scale*np.sin(np.pi*s)
            parts.append({'id':f'flow-{side}-{i}','vertices':v,'faces':g['faces'].tolist(),'band':g['band'],'color':(.075+.013*i,.045+.008*i,.145+.025*i),'alpha':float(alpha)})
    return parts
