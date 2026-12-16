"""Seconds-domain, artist-authored full-body pose phrases and face controls.
Compatible with Study 1's control dictionary. Not a balance or collision solver.
Coordinates: +Z up, -Y forward, metres. No dependency on Blender.
"""
import math
import numpy as np
from studio.performance_contrast import sample as previous, clock, arm_directions

# t, side lean (deg), chest pitch, head yaw, head pitch, shoulder asymmetry,
# left arm elevation bias, right bias, finger curl L/R, weight shift (m).
# Gesture design: notice, gather, unfold, sweep, counter-sweep, resolve.
POSES=np.array([
[0,0,0,0,0,0,0,0,.15,.15,0],
[.32,-5,3,-13,4,3,.04,-.07,.38,.22,-.018],
[.88,-9,10,-9,7,7,.08,-.14,.72,.55,-.042],
[1.32,-11,15,-5,11,8,.02,-.10,.83,.76,-.05],
[1.48,8,-9,7,-7,-6,.12,.17,.10,.07,.045],
[1.78,4,-4,0,-3,-3,.04,.08,.18,.13,.022],
[2.32,8,1,15,0,-8,-.24,.20,.42,.08,.035],
[2.87,-7,3,-16,3,7,.20,-.23,.09,.45,-.036],
[3.45,-2,1,-3,0,1,.00,.02,.24,.20,-.008],
[4.03,9,-5,12,-4,-7,-.18,.23,.52,.11,.042],
[4.52,-4,0,-7,2,4,.15,-.13,.11,.43,-.02],
[5.15,-2,1,-4,1,2,.03,-.05,.25,.25,-.008],
[5.82,6,-2,9,-2,-4,-.10,.13,.44,.12,.024],
[6.4,1,0,0,0,0,0,.02,.25,.22,0],
[7.15,0,0,0,0,0,0,0,.19,.18,0],
[8,0,0,0,0,0,0,0,.15,.15,0]],float)
KEYS=('lean','pitch','head_yaw','head_pitch','shoulder_bias','arm_bias_L','arm_bias_R','curl_L','curl_R','weight_shift')

def smooth(a,b,t):
    u=float(np.clip((t-a)/(b-a),0,1));return u*u*(3-2*u)

def bump(t,c,w):
    return .5+.5*math.cos(math.pi*(t-c)/w) if abs(t-c)<w else 0.

def pose(t, strength=1.):
    if not np.isfinite([t,strength]).all() or not 0<=strength<=1:raise ValueError('pose parameters')
    t=float(np.clip(t,0,8));d=previous(t);i=int(np.clip(np.searchsorted(POSES[:,0],t,side='right')-1,0,len(POSES)-2));a,b=POSES[i:i+2];u=smooth(a[0],b[0],t)
    d.update(dict(zip(KEYS,(a[1:]*(1-u)+b[1:]*u)*strength)))
    d['shift']+=d['weight_shift'];d['left']=float(np.clip(d['left']+d['arm_bias_L'],0,1));d['right']=float(np.clip(d['right']+d['arm_bias_R'],0,1))
    # Keep pose intensity separate from the effect envelope. Actual foot IK belongs to adapter.
    d['lean']=float(d['lean']);return d

def face(t,strength=1.):
    """Actual Persona morph names. Mutually exclusive gaze directions and lip shapes.
    Blink precedes release; gaze anticipates head turns. No facial geometry invented.
    """
    if not np.isfinite([t,strength]).all() or not 0<=strength<=1:raise ValueError('face parameters')
    t=float(np.clip(t,0,8));d=pose(t);lead=pose(min(8,t+.10));focus=.20+.62*d['energy'];gaze=float(np.clip(lead['head_yaw']/24,-.65,.65));vert=float(np.clip(-lead['head_pitch']/25,-.50,.50))
    blink=max(bump(t,.24,.095),bump(t,1.28,.10),bump(t,3.28,.10),bump(t,5.01,.105),bump(t,7.28,.10));release=bump(t,1.52,.20)
    vals={'blink':blink,'squint':.38*focus*(1-blink),'brow_knit':.63*focus,'brow_raise':.40*release,'inner_brow':.10*(1-focus),'brow_lift_L':.22*bump(t,2.4,.48),'brow_lift_R':.18*bump(t,4.1,.40),'gaze_left':max(0,-gaze),'gaze_right':max(0,gaze),'gaze_up':max(0,vert),'gaze_down':max(0,-vert),'lip_press':.52*focus*(1-release),'mouth_open':.32*release,'asymmetric_smile':.16*bump(t,6.65,.70)}
    return {k:float(np.clip(v*strength,0,1)) for k,v in vals.items()}

def pose_diagnostics(joints):
    """Projected pelvis/support and silhouette proxies, not center of mass or contact proof."""
    p={k:np.asarray(v,float) for k,v in joints.items()};required=('hips','head','hand_L','hand_R','foot_L','foot_R')
    if any(k not in p or p[k].shape!=(3,) or not np.isfinite(p[k]).all() for k in required):raise ValueError('joint positions')
    lo=min(p['foot_L'][0],p['foot_R'][0]);hi=max(p['foot_L'][0],p['foot_R'][0]);x=p['hips'][0]
    return {'pelvis_outside_lateral_support_m':float(max(lo-x,x-hi,0)), 'hand_separation_m':float(np.linalg.norm(p['hand_L']-p['hand_R'])),'head_lateral_offset_m':float(abs(p['head'][0]-x))}


def pelvis_reach_drop(hips,targets,lengths,margin=.001):
    """Minimum downward pelvis correction for upper leg-reach limits.
    Assumes vertical pelvis translation and feet below their hip joints.
    Not ground collision or center-of-mass balance. Inputs in metres.
    """
    hips=np.asarray(hips,float);targets=np.asarray(targets,float);lengths=np.asarray(lengths,float)
    if hips.shape!=targets.shape or hips.ndim!=2 or hips.shape[1]!=3 or lengths.shape!=(len(hips),2) or not np.isfinite(np.r_[hips.ravel(),targets.ravel(),lengths.ravel(),margin]).all() or np.any(lengths<=0) or margin<=0:raise ValueError('leg reach inputs')
    delta=hips-targets;r=lengths.sum(1)-margin;h2=np.sum(delta[:,:2]**2,axis=1)
    if np.any(h2>=r*r) or np.any(delta[:,2]<0):raise ValueError('unreachable horizontal target or foot above hip')
    drop=float(max(0,np.max(delta[:,2]-np.sqrt(r*r-h2))))
    corrected=delta.copy();corrected[:,2]-=drop
    dist=np.linalg.norm(corrected,axis=1)
    if np.any(corrected[:,2]<0) or np.any(dist<abs(lengths[:,0]-lengths[:,1])+margin):raise ValueError('vertical correction violates leg reach')
    return drop
