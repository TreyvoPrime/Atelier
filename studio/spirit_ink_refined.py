"""Refined layered Spirit Ink; fixed topology, arc-length reveal, distinct species.
Camera-local X/Z ribbon geometry. No physical creature dependency.
"""
from functools import lru_cache
import numpy as np
from studio.spirit_ink import Stroke,recipes,curve
@lru_cache(maxsize=2)
def paths(species):
    strokes=list(recipes(species))
    if species=='phoenix':
        for s in (-1,1):
            for i in range(5):
                x=.17+.115*i;y=-.055+.035*i
                strokes.append(Stroke(((s*x,y),(s*(x+.14),y+.05),(s*(x+.28),y+.19),(s*(x+.37),y+.32+.045*i)),.017+.002*(4-i),.08+.018*i))
            strokes.append(Stroke(((s*.035,-.10),(s*.17,-.36),(s*.45,-.50),(s*.40,-.83)),.025,.13))
        strokes.append(Stroke(((-.09,.47),(-.12,.65),(-.05,.75),(-.09,.86)),.018,.06))
        strokes.append(Stroke(((.03,.48),(.08,.48),(.13,.46),(.16,.44)),.013,.08))
    else:
        strokes.extend([Stroke(((-.48,.15),(-.36,-.07),(-.38,-.28),(-.52,-.40)),.022,.07),Stroke(((.10,.40),(.24,.40),(.32,.36),(.39,.28)),.017,.12),Stroke(((.28,-.09),(.14,-.17),(.03,-.27),(-.06,-.39)),.018,.13)])
    return tuple((curve(s.points,24),s.width,s.delay) for s in strokes)

def smooth(x):
    x=float(np.clip(x,0,1));return x*x*(3-2*x)

def ink(species,t,energy=1.,scale=.65):
    if not np.isfinite([t,energy,scale]).all() or not 0<=energy<=1 or scale<=0:raise ValueError('ink input')
    result=[]
    for i,((path,u),width,delay) in enumerate(paths(species)):
        start=1.40+delay;reveal=smooth((t-start)/.38);fade=1-smooth((t-2.95-delay)/.52);alpha=energy*fade*smooth((t-start)/.09)
        a=np.linspace(0,max(.015,reveal),len(u));q=np.stack([np.interp(a,u,path[:,j]) for j in range(2)],axis=1)
        q[:,0]*=.82+.18*reveal;q[:,1]+=.012*np.sin(11*a-5*t+i)*np.sin(np.pi*a)
        v=np.gradient(q,axis=0);n=np.stack([-v[:,1],v[:,0]],axis=1);n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-10)
        z=np.linspace(0,1,len(u));w=width*(.12+.88*np.sin(np.pi*z)**.72)*(.90+.10*np.sin(16*a-6*t+i));w=np.maximum(w,.001)
        verts=np.stack([np.column_stack(((q[:,0]+n[:,0]*w*s)*scale,np.full(len(u),.006*i),(q[:,1]+n[:,1]*w*s)*scale)) for s in (-1,-.37,.37,1)],axis=1).reshape(-1,3)
        faces=np.array([(4*j+k,4*j+k+1,4*(j+1)+k+1,4*(j+1)+k) for j in range(len(u)-1) for k in range(3)],int)
        result.append({'id':i,'vertices':verts,'faces':faces,'band':np.tile([0,1,0],len(u)-1),'alpha':float(alpha)})
    return result
