"""Artist-authored contour recipes, animated ribbon geometry in camera-local metres.
Not silhouette extraction, a physical creature, or a renderer. No Blender/PIL dependency.
"""
import numpy as np
from dataclasses import dataclass
from studio.performance_contrast import pulse

@dataclass(frozen=True)
class Stroke:
    points: tuple
    width: float
    delay: float=0.

# Cubic Bezier paths, each segment shares its endpoint with its successor.
WING=((.08,.09),(.37,.21),(.77,.72),(1.07,.84),(.99,.53),(.88,.38),(.77,.27),(.86,.33),(.95,.43),(1.02,.49),(.82,.12),(.57,-.03),(.25,-.07))
HEAD=((-0.17,-.10),(-.16,.17),(-.18,.44),(-.06,.55),(-.12,.68),(-.17,.74),(-.24,.80),(-.04,.78),(.10,.68),(.12,.52),(.23,.50),(.26,.45),(.30,.39),(.14,.39),(.12,.28),(.15,.07))
TAIL=((-0.08,-.08),(-.17,-.42),(-.56,-.63),(-.39,-.91),(-.23,-.74),(-.03,-.67),(.04,-.34),(.15,-.55),(.24,-.76),(.40,-.83))
WOLF=((-0.82,-.22),(-.57,-.10),(-.43,.12),(-.42,.32),(-.53,.50),(-.49,.66),(-.37,.78),(-.32,.55),(-.14,.46),(.08,.50),(.25,.64),(.34,.56),(.36,.42),(.59,.33),(.76,.20),(.82,.10),(.70,-.03),(.61,-.05),(.38,-.09),(.28,-.36),(.04,-.53),(-.10,-.36),(-.26,-.60),(-.49,-.39),(-.64,-.49),(-.71,-.29),(-.82,-.22),(-.82,-.22))

def mirror(p):return tuple((-x,y) for x,y in p)

def recipes(species):
    if species=='phoenix':
        strokes=[Stroke(WING,.042),Stroke(mirror(WING),.042,.035),Stroke(HEAD,.027,.06),Stroke(TAIL,.032,.12)]
        for side in (-1,1):
            for j in range(4):
                k=.25+j*.16
                strokes.append(Stroke(((side*k,.04+j*.075),(side*(k+.13),.07+j*.08),(side*(k+.25),.18+j*.07),(side*(k+.30),.35+j*.10)),.021,.08+j*.025))
        return strokes
    if species=='black_wolf':return [Stroke(WOLF,.041),Stroke(((.17,.30),(.25,.35),(.31,.32),(.37,.26)),.022,.08),Stroke(((-.35,.17),(-.25,.05),(-.16,-.08),(-.02,-.18)),.023,.12),Stroke(((-.18,.22),(-.08,.12),(.01,.06),(.14,.01)),.020,.17)]
    raise ValueError('unknown spirit recipe')

def curve(points,steps=18):
    p=np.asarray(points,float)
    if p.ndim!=2 or p.shape[1]!=2 or len(p)<4 or (len(p)-1)%3 or not np.isfinite(p).all():raise ValueError('Bezier recipe')
    u=np.linspace(0,1,steps+1)[:,None];parts=[]
    for i in range(0,len(p)-1,3):
        a,b,c,d=p[i:i+4];q=(1-u)**3*a+3*(1-u)**2*u*b+3*(1-u)*u*u*c+u**3*d;parts.append(q if i==0 else q[1:])
    q=np.concatenate(parts);length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))];return q,length/length[-1]

def geometry(species,t,mode='outline',scale=1.,energy=1.):
    if mode not in ('invisible','aura','partial','outline','apparition','physical'):raise ValueError('mode')
    if mode=='physical':raise NotImplementedError('route to Fursona physical asset adapter')
    if not np.isfinite([t,scale,energy]).all() or scale<=0 or not 0<=energy<=1:raise ValueError('parameters')
    if mode in ('invisible','aura'):return []
    results=[]
    for i,stroke in enumerate(recipes(species)):
        if mode=='partial' and i>1:continue
        q,u=curve(stroke.points);start=1.42+stroke.delay;show=float(np.clip((t-start)/.32,0,1));fade=float(np.clip((3.65-t)/.52,0,1));alpha=energy*fade
        if show<=0 or alpha<=0:continue
        # Arc-length reveal; fixed seed/identity, no per-frame randomized flicker.
        q[:,0]*=.76+.24*min(1,show*2);q[:,1]+=.017*np.sin(9*u-6*t+i)*np.sin(np.pi*u)
        tang=np.gradient(q,axis=0);n=np.column_stack((-tang[:,1],tang[:,0]));n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-9)
        width=stroke.width*(.24+.76*np.sin(np.pi*u)**.65)*(.88+.12*np.sin(13*u-5*t+i))
        width*=np.clip((show-u)/.09,0,1)*alpha
        keep=np.flatnonzero(u<show)
        if len(keep)<2:continue
        k=keep[-1]+1;q=q[:k];n=n[:k];width=width[:k];u=u[:k]
        # Width varies across line; 3D ribbon can be transformed to any camera basis.
        v=np.stack([np.column_stack(((q[:,0]+side*n[:,0]*width)*scale,np.full(len(q),.018*i/len(recipes(species)),float),(q[:,1]+side*n[:,1]*width)*scale)) for side in (-1,1)],axis=1).reshape(-1,3)
        faces=np.array([(2*j,2*j+1,2*j+3,2*j+2) for j in range(len(q)-1)],int)
        results.append(dict(id=i,vertices=v,faces=faces,opacity=alpha,center=q*scale,width=width*scale))
    return results
