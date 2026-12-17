"""Actors Guilde V2: deterministic continuous authored performance, no Blender import."""
import argparse
import hashlib
import json
import math
import random
from pathlib import Path

VERSION = 'atelier.actors-guilde/2'
# Artistic controls, not a psychological model.
EMOTIONS = dict(zip(('happiness','sadness','fear','anger','concern','confidence','affection','shame','surprise','hope','determination','exhaustion','confusion','relief','frustration','restraint'), range(16)))
# Signed facial/body coefficients, calibrated at the rig boundary.
MAP = {
 'mouthSmile': {'happiness':.45,'affection':.23,'relief':.18,'hope':.12},
 'mouthFrown': {'sadness':.48,'frustration':.17,'shame':.13},
 'browInnerUp': {'sadness':.46,'concern':.32,'fear':.22,'confusion':.20},
 'browDownL': {'anger':.42,'determination':.24,'frustration':.23},
 'browDownR': {'anger':.39,'determination':.24,'frustration':.15},
 'eyeSquintL': {'happiness':.15,'anger':.17,'exhaustion':.18},
 'eyeSquintR': {'happiness':.15,'anger':.15,'exhaustion':.18},
 'eyeWideL': {'surprise':.43,'fear':.25}, 'eyeWideR': {'surprise':.43,'fear':.25},
 'cheekRaise': {'happiness':.26,'affection':.12},
 'head_nod': {'sadness':.18,'shame':.22,'confidence':-.10},
 'head_tilt': {'confusion':.22,'concern':.12},
 'posture': {'confidence':.24,'determination':.16,'exhaustion':-.28,'sadness':-.14},
}
# Profiles: expressivity, hidden-state leakage, reaction time, breathing, blink interval.
PROFILES = {'reserved':(.65,.12,.35,.22,4.4),'warm':(.9,.26,.25,.26,3.7),
            'commanding':(.8,.10,.22,.23,4.9),'energetic':(1.10,.32,.15,.33,3.1)}
VISEMES = {'sil':(0,0,0,0),'PP':(0,0,0,1),'AA':(.68,0,0,0),
           'EE':(.22,.65,0,0),'OO':(.30,0,.75,0),'FF':(.13,0,0,.4),
           'TH':(.25,.1,0,0),'CH':(.24,0,.35,0)}
SPEECH_CHANNELS = ('jawOpen','mouthWide','mouthFunnel','mouthClose')
GAZE_CHANNELS = ('head_yaw','head_pitch','eyeL_yaw','eyeL_pitch','eyeR_yaw','eyeR_pitch')


def require(ok, message):
    if not ok: raise ValueError(message)


def number(x): return type(x) in (int,float) and math.isfinite(x)
def clamp(x, low=0., high=1.): return min(high,max(low,x))
def smooth(x):
    x=clamp(x); return x*x*(3-2*x)
def digest(x): return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def vector(x):
    require(isinstance(x,list) and len(x)==3 and all(number(v) for v in x),'invalid world vector'); return x


def emotion(x):
    require(isinstance(x,dict) and set(x)<=set(EMOTIONS) and all(number(v) and 0<=v<=1 for v in x.values()),'invalid emotion vector')
    return {k:float(x.get(k,0)) for k in EMOTIONS}


def track(keys, frames, dimensions):
    require(isinstance(keys,list) and keys,'empty track')
    last=0
    for key in keys:
        require(isinstance(key,list) and len(key)==2 and type(key[0]) is int and last<key[0]<=frames,'invalid track frame')
        require(isinstance(key[1],list) and len(key[1])==dimensions and all(number(x) for x in key[1]),'invalid track value')
        last=key[0]
    require(keys[0][0]==1 and keys[-1][0]==frames,'track must cover timeline')
    return keys


def sample(keys, frame):
    if frame<=keys[0][0]: return keys[0][1]
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if frame<=b:
            t=(frame-a)/(b-a); return [u+(v-u)*t for u,v in zip(x,y)]
    return keys[-1][1]


def angles(origin,target,heading):
    x,y,z=(t-o for o,t in zip(origin,target)); h=math.hypot(x,y)
    require(h>1e-8 or abs(z)>1e-8,'coincident gaze target')
    yaw=(math.degrees(math.atan2(x,y))-heading+180)%360-180
    return yaw,math.degrees(math.atan2(z,h))


def gaze_solution(origin,target,heading):
    """World +Y forward, +Z up; yaw clockwise toward +X. Degrees, not bone axes."""
    yaw,pitch=angles(origin,target,heading)
    head=(clamp(yaw*.65,-55,55),clamp(pitch*.65,-25,25))
    eye=(clamp(yaw-head[0],-32,32),clamp(pitch-head[1],-22,22))
    return head,eye


def compile_performance(spec):
    require(isinstance(spec,dict) and set(spec)=={'version','fps','frames','actors','targets'},'invalid scene fields')
    require(spec['version']==VERSION,'wrong version')
    fps,frames=spec['fps'],spec['frames']; require(type(fps) is int and 12<=fps<=60 and type(frames) is int and 2<=frames<=fps*120,'invalid timeline')
    actors,targets=spec['actors'],spec['targets']; require(isinstance(actors,dict) and 1<=len(actors)<=16 and isinstance(targets,dict),'invalid cast or targets')
    for keys in targets.values(): track(keys,frames,3)
    output={}
    for name,actor in sorted(actors.items()):
        require(isinstance(name,str) and name and isinstance(actor,dict) and set(actor)=={'profile','head','eyes','heading','initial','events','speech'},'invalid actor fields')
        require(actor['profile'] in PROFILES and number(actor['heading']),'invalid profile or heading')
        express,leak,delay,rate,interval=PROFILES[actor['profile']]
        track(actor['head'],frames,3); require(isinstance(actor['eyes'],list) and len(actor['eyes'])==2,'two eye offsets required')
        for eye in actor['eyes']: vector(eye)
        initial=emotion(actor['initial']); state=initial.copy(); goal=initial.copy(); visible=initial.copy(); visible_goal=initial.copy()
        events={}; speech={}; gaze=None; still=False; intent='rest'
        require(isinstance(actor['events'],list) and len(actor['events'])<=512,'invalid events')
        for event in actor['events']:
            require(isinstance(event,dict) and set(event)=={'frame','internal','external','gaze','intent','still'},'invalid event fields')
            f=event['frame']; require(type(f) is int and 1<=f<=frames and event['intent'] in ('listen','speak','reflect','react','rest') and type(event['still']) is bool,'invalid event')
            require(event['gaze'] is None or event['gaze'] in targets,'unknown gaze target')
            actual=f+(round(delay*fps) if event['intent']=='react' else 0)
            require(actual<=frames and actual not in events,'colliding or out-of-range reaction')
            events[actual]=(emotion(event['internal']),emotion(event['external']),event)
        s=actor['speech']; require(isinstance(s,dict) and set(s)=={'source','intervals'} and s['source'] in ('none','authored','approximate','provided_alignment'),'invalid speech source')
        last=0
        require(isinstance(s['intervals'],list),'invalid speech intervals')
        for row in s['intervals']:
            require(isinstance(row,list) and len(row)==3,'invalid speech row'); a,b,v=row
            require(type(a) is int and type(b) is int and last<a<=b<=frames and v in VISEMES,'invalid or overlapping speech interval')
            for f in range(a,b+1): speech[f]=v
            last=b
        require(bool(speech)==(s['source']!='none'),'speech source mismatch')
        rng=random.Random(int(hashlib.sha256(name.encode()).hexdigest()[:16],16)); phase=rng.uniform(0,math.tau); blink_at=rng.uniform(1.2,2.8)
        gaze_state=[0.]*6; samples=[]; prior_still=0.
        for f in range(1,frames+1):
            if f in events:
                goal,visible_goal,e=events[f]; gaze=e['gaze']; still=e['still']; intent=e['intent']
            for k in EMOTIONS:
                tau=.20 if goal[k]>state[k] else .55
                state[k]+=(goal[k]-state[k])*(1-math.exp(-1/(fps*tau)))
                visible[k]+=(visible_goal[k]-visible[k])*(1-math.exp(-1/(fps*.28)))
            mix={k:visible[k]*(1-leak)+state[k]*leak for k in EMOTIONS}
            scale=express*(1-.65*mix['restraint'])
            controls={ch:sum(mix[k]*v for k,v in weights.items())*scale for ch,weights in MAP.items()}
            # Mutually opposing mouth expressions share a bounded budget.
            total=controls['mouthSmile']+controls['mouthFrown']; factor=max(1.,total/.65)
            for ch in ('mouthSmile','mouthFrown'): controls[ch]/=factor
            t=(f-1)/fps; prior_still+=(float(still)-prior_still)*(1-math.exp(-1/(fps*.15)))
            if t>blink_at+.13: blink_at+=interval*rng.uniform(.8,1.2)
            blink=smooth(1-abs(t-blink_at)/.12)*(1-prior_still)
            controls.update(eyeBlinkL=blink,eyeBlinkR=blink,breath=.10*math.sin(math.tau*rate*t+phase)*(1-.9*prior_still))
            for side in ('L','R'): controls['eyeWide'+side]*=1-blink; controls['eyeSquint'+side]*=1-blink
            # Symmetric short look-ahead/behind window blends supplied viseme intervals.
            window=max(1,round(.065*fps)); weights=[window+1-abs(d) for d in range(-window,window+1)]; denom=sum(weights)
            values=[sum(w*VISEMES[speech.get(f+d,'sil')][i] for d,w in zip(range(-window,window+1),weights))/denom for i in range(4)]
            controls.update(zip(SPEECH_CHANNELS,values))
            articulation=max(values); controls['mouthSmile']*=1-.65*articulation; controls['mouthFrown']*=1-.65*articulation
            desired=[0.]*6
            if gaze is not None:
                origin=sample(actor['head'],f); target=sample(targets[gaze],f)
                head,_=gaze_solution(origin,target,actor['heading']); desired[:2]=head
                for i,offset in enumerate(actor['eyes']):
                    eye=[a+b for a,b in zip(origin,offset)]; yaw,pitch=angles(eye,target,actor['heading'])
                    desired[2+i*2:4+i*2]=[yaw,pitch]
            # Eyes lead; residual eye rotation compensates for current head direction.
            for i in range(2):
                step=(desired[i]-gaze_state[i])*(1-math.exp(-1/(fps*.20)))
                gaze_state[i]+=clamp(step,-120/fps,120/fps)
            for i in range(2,6):
                limit=32 if i%2==0 else 22
                goal_eye=clamp(desired[i]-gaze_state[i%2],-limit,limit)
                step=(goal_eye-gaze_state[i])*(1-math.exp(-1/(fps*.055)))
                gaze_state[i]+=clamp(step,-240/fps,240/fps)
            controls={k:round(clamp(v,-1 if k in ('breath','head_nod','head_tilt','posture') else 0),6) for k,v in controls.items()}
            samples.append({'frame':f,'controls':controls,'gaze_degrees':dict(zip(GAZE_CHANNELS,[round(x,6) for x in gaze_state])),'target':gaze,'intent':intent,'emotion':{k:round(v,6) for k,v in state.items()}})
        output[name]={'samples':samples,'speech_source':s['source'],'terminal':samples[-1]['emotion']}
    plan={'version':VERSION,'fps':fps,'frames':frames,'actors':output,'status':'planned_not_rendered'}
    return {**plan,'fingerprint':digest(plan)}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('scene',type=Path); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    result=compile_performance(json.loads(a.scene.read_text(encoding='utf-8')))
    with a.out.open('x',encoding='utf-8') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')


if __name__=='__main__': main()
