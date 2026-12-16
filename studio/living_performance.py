"""Study 2: authored animation controls for ordinary cinematic movement and acting.
All geometry and trajectory values are for digital characters, metres, +Z up, -Y forward.
No autonomous navigation, exact collision detection, or native rendering is implied.
"""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import numpy as np
from studio.dynamic_performance import Gait, Track, gait_sample, smooth, overlaps

@dataclass(frozen=True)
class Style:
    gait: Gait
    arm: float
    elbow: float
    yaw: float
    focus: float
    def __post_init__(self):
        if not np.isfinite([self.arm,self.elbow,self.yaw,self.focus]).all() or min(self.arm,self.elbow,self.yaw,self.focus)<0 or self.focus>1:raise ValueError('style')

STYLES={
 'relaxed':Style(Gait(.78,.64,.09,.23,.024,.045),.32,.25,.075,.12),
 'confident':Style(Gait(.96,.61,.12,.23,.035,.075),.45,.38,.10,.25),
 'urgent':Style(Gait(1.28,.41,.34,.23,.052,.24),.92,1.28,.17,.85),
 'weary':Style(Gait(1.07,.47,.23,.24,.039,.19),.65,.90,.12,.62),
}

def movement(t,track,style,carry=False):
    """Continuous authored pace, stance anchoring, independent posture and arm controls."""
    if not np.isfinite(t):raise ValueError('time')
    d,v=track.sample(t);g=style.gait;p=d/g.stride;f=2*np.pi*p;a=float(smooth(v/.65));feet=gait_sample(d,g)
    # Highest pelvis position during support change; running and walking have different rhythm.
    bob=-g.bob*np.cos(2*f-.45)*a
    arms={}
    for s,sign in [('L',-1),('R',1)]:
        q=sign*np.sin(f+.38); bend=style.elbow*(.82+.18*q)*a
        upper=np.array([sign*(.14+.045*a),style.arm*q*a,-1.0]);upper/=np.linalg.norm(upper)
        # Forearm bends forward relative to the upper arm, not in a fixed world orientation.
        theta=float(np.arctan2(-upper[1],-upper[2]));phi=theta+bend
        lower=np.array([sign*.08,-np.sin(phi),-np.cos(phi)])
        if carry and s=='R':upper=np.array([.18,-.30,-.91]);lower=np.array([-.68,-.56,.46]);bend=.65
        arms[s]={'upper':upper,'lower':lower,'curl':.16+.22*a if not(carry and s=='R') else .47}
        u=feet[s]['phase'];w=float(np.clip((u-g.duty)/(1-g.duty),0,1));feet[s]['pitch']=0. if feet[s]['contact'] else .23*np.sin(2*np.pi*w)*np.sin(np.pi*w)**2
    return {'distance':d,'speed':v,'bob':bob,'lean':g.lean*a,'twist':style.yaw*np.sin(f+.25)*a,'hip_yaw':-.45*style.yaw*np.sin(f+.25)*a,'head_yaw':-.18*style.yaw*np.sin(f+.25)*a,'breath':.035+.11*a,'feet':feet,'arms':arms,'focus':style.focus*a}

@lru_cache(maxsize=4096)
def actor_seed(actor_id):
    seed=int.from_bytes(hashlib.sha256(actor_id.encode()).digest()[:8],'little');r=np.random.default_rng(seed)
    return tuple(map(float,[r.uniform(0,2*np.pi),r.uniform(.75,1.25),r.uniform(.14,.85),r.uniform(.6,1.45),r.uniform(.25,.85)]))

def civilian(actor_id,t,activity='browse',cue=2.0):
    """Deterministic authored everyday acting, in-place, no crowd navigation."""
    if activity not in ('browse','talk','arrange','idle') or not np.isfinite([t,cue]).all():raise ValueError('civilian')
    phase,rate,delay,duration,strength=actor_seed(actor_id);w=rate*t+phase
    u=float(np.clip((t-cue-delay)/duration,0,1));r=strength*np.sin(np.pi*u)**2
    gain={'browse':.48,'talk':.72,'arrange':.65,'idle':.12}[activity];beat=.5+.5*np.sin(w*2.1)
    return {'head_yaw':.16*np.sin(w)+.34*r,'head_pitch':-.11*gain*np.sin(w*.7),'lean':.045*np.sin(w*.65),'twist':.10*gain*np.sin(w),'left':gain*(.30+.50*beat),'right':gain*(.38+.42*(1-beat)),'reaction':float(r),'breath':.028+.022*beat,'blink':float(max(0,1-abs((w%(2*np.pi))-3.0)/.11))}

@dataclass(frozen=True)
class Shot:
    name:str
    start:float
    end:float
    offset:tuple
    look_height:float=1.0
    lens:float=48.
    def __post_init__(self):
        if len(self.offset)!=3 or not np.isfinite([self.start,self.end,*self.offset,self.look_height,self.lens]).all() or self.end<=self.start or self.lens<=0 or np.linalg.norm(self.offset)<.1:raise ValueError('shot')


def shot_camera(shot,t,track):
    """Artist-directed virtual camera; no world route planning."""
    if not np.isfinite(t):raise ValueError('time')
    t=float(np.clip(t,shot.start,shot.end));d,v=track.sample(t);p=np.array([0,-d,0.]);u=(t-shot.start)/(shot.end-shot.start);a=np.array(shot.offset,float);a[1]+=.16*np.sin(np.pi*u);a[2]+=.065*np.sin(np.pi*u);return {'location':p+a,'target':p+[0,-.10,shot.look_height],'lens':shot.lens}


def sampled_defects(ids,bounds,ground_z=0.,tolerance=.025):
    """AABB broad phase and sampled bottom-height report, not mesh collision proof."""
    b=np.asarray(bounds,float)
    if len(set(ids))!=len(ids) or b.shape!=(len(ids),2,3) or not np.isfinite([ground_z,tolerance]).all() or tolerance<0:raise ValueError('diagnostics')
    pairs=overlaps(b);return {'overlap':[(ids[i],ids[j]) for i,j in pairs],'below_ground':[ids[i] for i in range(len(ids)) if b[i,0,2]<ground_z-tolerance],'above_ground':[ids[i] for i in range(len(ids)) if b[i,0,2]>ground_z+tolerance]}
