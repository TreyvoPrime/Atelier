"""Seconds-domain motion phrases, monotone retiming and synchronized energy signals.
Numerical prototype. Does not modify existing animation files or solve full rig collision.
"""
from dataclasses import dataclass
import math
import numpy as np
from studio.phoenix_performance_rc5 import sample as baseline

@dataclass(frozen=True)
class Phrase:
    time: float
    source: float
    name: str

# Same source poses, new spacing. Holds and the activation window are intentional.
PHRASES=(Phrase(0,0,'presence'),Phrase(.45,.65,'notice'),Phrase(.95,2.5,'gather'),Phrase(1.35,3.9,'anticipate'),Phrase(1.46,4.08,'release'),Phrase(1.78,4.55,'overshoot'),Phrase(3.0,5.55,'sustain'),Phrase(4.45,6.35,'transition'),Phrase(6.25,7.2,'recover'),Phrase(8,8,'resolve'))

def clock(t,phrases=PHRASES):
    """Shape-preserving cubic Hermite interpolation with zero endpoint slopes."""
    x=np.array([p.time for p in phrases],float);y=np.array([p.source for p in phrases],float)
    if len(x)<2 or not np.isfinite(np.r_[x,y,t]).all() or np.any(np.diff(x)<=0) or np.any(np.diff(y)<0):raise ValueError('invalid phrase clock')
    h=np.diff(x);d=np.diff(y)/h;m=np.zeros(len(x))
    for i in range(1,len(x)-1):
        if d[i-1]*d[i]>0:
            a=2*h[i]+h[i-1];b=h[i]+2*h[i-1];m[i]=(a+b)/(a/d[i-1]+b/d[i])
    t=float(np.clip(t,x[0],x[-1]));i=min(len(h)-1,max(0,np.searchsorted(x,t,side='right')-1));u=(t-x[i])/h[i]
    return float((2*u**3-3*u*u+1)*y[i]+(u**3-2*u*u+u)*h[i]*m[i]+(-2*u**3+3*u*u)*y[i+1]+(u**3-u*u)*h[i]*m[i+1])

def pulse(t,start,end):
    u=float(np.clip((t-start)/(end-start),0,1));return math.sin(math.pi*u)**2

def sample(t):
    t=float(np.clip(t,0,8));d=baseline(clock(t));d['t']=t
    # Regional timing offsets vanish at shot boundaries. Separate source pose
    # trajectory from intentional new performance phrases.
    env=pulse(t,0,8);d['left']=baseline(clock(t+.045*env))['left'];d['right']=baseline(clock(t-.045*env))['right']
    # Additional sustained gesture changes instead of six seconds of passive settling.
    p1=pulse(t,2.12,3.25);p2=pulse(t,3.55,4.70);p3=pulse(t,5.05,6.25)
    d['yaw']+=-15*p1+20*p2-11*p3;d['shift']+=.045*(p1-p2);d['crouch']+=.045*p2
    d['left']=float(np.clip(d['left']+.27*p1-.18*p2,0,1));d['right']=float(np.clip(d['right']-.16*p1+.30*p2+.15*p3,0,1))
    d['energy']=float(np.clip(d['energy']+.18*p1+.24*p2+.10*p3,0,1))
    q=t-1.43;d['impulse']=math.exp(-4*q)*math.sin(15*q) if q>=0 else 0.
    d['cape']=.75*d['impulse']+.32*p1-.38*p2+.18*p3
    d['pulse']=d['energy']*(.96+.04*math.sin(8*t)**2);d['eye']=min(1.,d['energy']*1.2)
    d['phoenix']=pulse(t,1.47,3.45);d['gather']=float(np.clip(d['gather']+.25*p3,0,1))
    # Preserve original IK foot-target semantics; recompute at retimed source clock.
    return d

def timeline(fps=60,improved=True):
    if type(fps) is not int or not 1<=fps<=240:raise ValueError('fps')
    fn=sample if improved else baseline
    return [fn(i/fps) for i in range(8*fps)]

def arm_directions(d,side):
    """Existing RC5 arm goals, reusable for numerical joint studies and adapters."""
    a=d['left' if side<0 else 'right'];g=d['gather'];p=d['phoenix']
    upper=np.array([side*(.36+.43*a-.65*g),-.12-.68*a,-.92+.95*a]);lower=np.array([side*(.25-.80*g+.32*p),-.16-.5*a,-.85+1.60*a])
    return upper/np.linalg.norm(upper),lower/np.linalg.norm(lower)

def motion_signals(position,t,lag=.075,cap=.22):
    """Bounded, deterministic emitter-local trailing field from a trajectory.
    Central velocity estimate; no state dependence or FPS-dependent integrator.
    """
    if not np.isfinite([t,lag,cap]).all() or lag<=0 or cap<=0:raise ValueError('motion signal parameters')
    p=np.asarray(position(t),float);past=np.asarray(position(max(0,t-lag)),float);future=np.asarray(position(min(8,t+lag)),float)
    if p.shape!=(3,) or not np.isfinite([p,past,future]).all():raise ValueError('emitter trajectory')
    offset=past-p;offset*=min(1.,cap/max(np.linalg.norm(offset),1e-12));v=(future-past)/max(min(8,t+lag)-max(0,t-lag),1e-12)
    return {'position':p,'velocity':v,'trail':offset}
