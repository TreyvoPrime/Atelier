"""Authored key-pose locomotion controls, separate from the contact solver.
Coordinate convention: metres, +Z up, -Y forward. Digital animation only.
"""
import numpy as np
from studio.living_performance import movement
from studio.dynamic_performance import smooth
# Phase, arm swing (radians, positive forward), elbow flex, pelvis elevation
# normalized, torso pitch, shoulder counterrotation. Contact/down/pass/push-off.
RUN_KEYS=np.array([
 [0., -.63,1.47,.10,.23,-.17],
 [.12,-.42,1.38,-.65,.30,-.13],
 [.25,.06,1.65,-.22,.27,.02],
 [.40,.69,1.76,.78,.20,.16],
 [.50,.83,1.55,.25,.23,.18],
 [.62,.51,1.39,-.62,.29,.12],
 [.75,-.08,1.33,-.14,.26,-.02],
 [.90,-.69,1.28,.85,.20,-.15],
 [1.,-.63,1.47,.10,.23,-.17],
])
WALK_KEYS=np.array([
 [0.,-.33,.38,.0,.05,-.07], [.16,-.20,.30,-.58,.07,-.04],
 [.32,.10,.30,.60,.04,.02], [.50,.35,.42,0.,.05,.07],
 [.66,.20,.35,-.58,.07,.04], [.82,-.12,.28,.60,.04,-.02],
 [1.,-.33,.38,0.,.05,-.07]])

def pose_at(phase, keys):
    """Periodic monotone cubic interpolation; continuous through non-extreme keys."""
    if not np.isfinite(phase):
        raise ValueError('phase')
    keys = np.asarray(keys, dtype=float)
    if (keys.ndim != 2 or len(keys) < 3 or not np.isfinite(keys).all()
            or keys[0, 0] != 0 or keys[-1, 0] != 1
            or np.any(np.diff(keys[:, 0]) <= 0)
            or not np.allclose(keys[0, 1:], keys[-1, 1:])):
        raise ValueError('periodic pose keys')
    p = float(phase % 1)
    times, values = keys[:, 0], keys[:, 1:]
    h = np.diff(times)
    slopes = np.diff(values, axis=0) / h[:, None]
    tangents = np.zeros_like(values)
    for j in range(len(h)):
        prev = (j - 1) % len(h)
        left, right = slopes[prev], slopes[j]
        same = left * right > 0
        w1, w2 = 2*h[j] + h[prev], h[j] + 2*h[prev]
        tangents[j, same] = (w1+w2)/(w1/left[same]+w2/right[same])
    tangents[-1] = tangents[0]
    i = min(len(h)-1, int(np.searchsorted(times, p, side='right')-1))
    u = (p-times[i])/h[i]
    return ((2*u**3-3*u**2+1)*values[i] + (u**3-2*u**2+u)*h[i]*tangents[i]
            +(-2*u**3+3*u**2)*values[i+1]+(u**3-u**2)*h[i]*tangents[i+1])


def authored_movement(t,track,style,carry=False,*,ground=None):
    d=movement(t,track,style,carry);p=d['distance']/style.gait.stride; activity=float(smooth(d['speed']/.65));run=style.gait.duty<.5;keys=RUN_KEYS if run else WALK_KEYS
    a=pose_at(p,keys); b=pose_at(p+.5,keys)
    d['bob']=style.gait.bob*float((a[2]+b[2])*.5)*activity
    d['lean']=float(a[3])*activity*(style.gait.lean/(.24 if run else .06));d['twist']=float(a[4])*activity;d['hip_yaw']=-d['twist']*.65;d['head_yaw']=-d['twist']*.30
    for s,sign,shift in [('L',-1,0),('R',1,.5)]:
        q=pose_at(p+shift,keys);f=float(q[0])*activity; bend=float(q[1])*activity
        if not(carry and s=='R'):
            upper=np.array([sign*(.13+.025*activity),-np.sin(f),-np.cos(f)]);upper/=np.linalg.norm(upper)
            lower=np.array([sign*.07,-np.sin(f+bend),-np.cos(f+bend)]);lower/=np.linalg.norm(lower)
            d['arms'][s]={'upper':upper,'lower':lower,'curl':.18+.20*activity}
        foot=d['feet'][s]
        if not foot['contact']:
            w=(foot['phase']-style.gait.duty)/(1-style.gait.duty)
            # Explicit toe-off, passing, forward reach, landing shapes.
            swing=np.array([[0,0,0],[.20,.45,-.30],[.48,1.,.12],[.78,.46,.22],[1,0,0]])
            j=min(3,int(np.searchsorted(swing[:,0],w,side='right')-1)); j=max(0,j)
            x,y=swing[j:j+2];h=float(smooth((w-x[0])/(y[0]-x[0])));pose=x[1:]*(1-h)+y[1:]*h
            foot['target'][2]=style.gait.lift*pose[0];foot['pitch']=float(pose[1])
    if ground is not None:
        for foot in d['feet'].values():
            x, y = foot['target'][:2]
            z = float(ground(float(x), float(y)))
            if not np.isfinite(z):
                raise ValueError('non-finite terrain height')
            foot['target'][2] += z
    return d
