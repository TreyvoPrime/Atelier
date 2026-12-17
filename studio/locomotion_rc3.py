"""RC3 contact timeline for digital actors. World metres, +Z up, -Y forward.
Explicit swing events preserve planted world targets; not a skeletal IK solver.
"""
from dataclasses import dataclass
import math
import numpy as np
from studio.dynamic_performance import smooth

@dataclass(frozen=True)
class Proportions:
    leg_length: float = .90
    stance_width: float = .23
    max_step_height: float = .30
    def __post_init__(self):
        if not np.isfinite([self.leg_length,self.stance_width,self.max_step_height]).all() or min(self.leg_length,self.stance_width,self.max_step_height)<=0:
            raise ValueError('proportions')

@dataclass(frozen=True)
class Step:
    side: str
    start: float
    end: float
    origin: tuple
    target: tuple
    lift: float

def straight(distance):
    return (0., -distance, 0.)

def flat(x,y):
    return 0.

def anchor(track,t,side,body,path,ground,lead=0.):
    distance,_=track.sample(t)
    x,y,yaw=map(float,path(distance+lead))
    lateral=(-1 if side=='L' else 1)*body.stance_width*.5
    x+=lateral*math.cos(yaw)
    y+=lateral*math.sin(yaw)
    z=float(ground(x,y))
    if not np.isfinite([x,y,z,yaw]).all():
        raise ValueError('invalid path or terrain')
    return (x,y,z)

class ContactTimeline:
    def __init__(self,track,body=Proportions(),path=straight,ground=flat):
        self.track,self.body,self.path,self.ground=track,body,path,ground
        if abs(track.speeds[0])>1e-8 or abs(track.speeds[-1])>1e-8:
            raise ValueError('RC3 take requires rest-to-rest trajectory')
        self.initial={s:anchor(track,0,s,body,path,ground) for s in ('L','R')}
        current=dict(self.initial)
        self.events={'L':[],'R':[]}
        end=float(track.times[-1])
        t=0.
        side='L'
        while t<end-1e-8:
            _,speed=track.sample(t)
            if speed<.12:
                t+=.025
                continue
            # Cadence smoothly responds to pace and leg length.
            relative=speed/math.sqrt(9.81*body.leg_length)
            interval=float(np.clip(.57-.25*relative,.22,.57))*math.sqrt(body.leg_length/.9)
            run=float(smooth((relative-.65)/.45))
            duration=interval*(.78+.36*run)
            previous=self.events[side]
            begin=max(t,previous[-1].end if previous else 0.)
            land=min(end,begin+duration)
            if land-begin<.08:
                break
            _,landing_speed=track.sample(land)
            lead=min(body.leg_length*.30,landing_speed*interval*.35)
            dest=anchor(track,land,side,body,path,ground,lead)
            lift=min(body.max_step_height,body.leg_length*(.09+.20*run))
            event=Step(side,begin,land,current[side],dest,lift)
            self.events[side].append(event)
            current[side]=dest
            side='R' if side=='L' else 'L'
            t+=interval
        # At rest, recover each displaced foot with its own explicit settling step.
        t=end
        for side in ('L','R'):
            dest=anchor(track,end,side,body,path,ground)
            if np.linalg.norm(np.subtract(dest,current[side]))>1e-6:
                self.events[side].append(Step(side,t,t+.35,current[side],dest,min(.09,body.max_step_height)))
                t+=.35
        self.end_time=t

    def sample(self,t):
        if not np.isfinite(t):
            raise ValueError('time')
        t=float(np.clip(t,0,self.end_time))
        result={}
        for side,events in self.events.items():
            p=np.asarray(self.initial[side],float)
            contact=True
            for event in events:
                if t<event.start:
                    break
                if t>=event.end:
                    p=np.asarray(event.target,float)
                    continue
                u=(t-event.start)/(event.end-event.start)
                p=(1-smooth(u))*np.asarray(event.origin)+smooth(u)*np.asarray(event.target)
                terrain=float(self.ground(*p[:2]))
                if not np.isfinite(terrain):
                    raise ValueError('invalid terrain')
                p[2]=max(p[2],terrain)+event.lift*math.sin(math.pi*u)**2
                contact=False
                break
            result[side]={'target':p,'contact':contact}
        return result

def contact_report(samples,expected_frames,ground=flat,tolerance=.005):
    """Target-level diagnostics; never certify evaluated mesh collision or IK."""
    if not np.isfinite(tolerance) or tolerance<0:
        raise ValueError('tolerance')
    if len(samples)!=expected_frames or expected_frames<2:
        return {'passed':False,'status':'incomplete','frames':len(samples)}
    slip=penetration=0.
    previous=None
    for sample in samples:
        for side in ('L','R'):
            item=sample[side]
            p=np.asarray(item['target'],float)
            if p.shape!=(3,) or not np.isfinite(p).all():
                raise ValueError('target')
            z=float(ground(*p[:2]))
            if not np.isfinite(z):
                raise ValueError('terrain')
            penetration=max(penetration,z-p[2])
            if previous is not None and item['contact'] and previous[side]['contact']:
                slip=max(slip,float(np.linalg.norm(p-previous[side]['target'])))
        previous=sample
    return {'passed':max(slip,penetration)<=tolerance,'status':'target_only',
            'frames':len(samples),'max_contact_delta_m':slip,'max_penetration_m':penetration}
