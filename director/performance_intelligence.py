"""Native narrative acting compiler, atop Actors Guilde V2.
Authored fictional states; not a model for inferring real people's emotions.
Times are frames (inclusive), angles degrees, positions metres.
"""
from dataclasses import dataclass, asdict
from functools import lru_cache
import math
from bisect import bisect_right

from director.actors_guilde_v2 import (
    EMOTIONS, MAP, GAZE_CHANNELS, SPEECH_CHANNELS, VISEMES,
    VERSION as ACTORS_VERSION, require, number, clamp, smooth, digest,
    emotion, track, gaze_solution, angles, compile_performance,
)

VERSION = 'atelier.performance-intelligence/1'
INTENTS = ('rest', 'listen', 'speak', 'reflect', 'react', 'reassure', 'conceal')
EXTRA = ('intensity', 'valence', 'arousal', 'uncertainty', 'anticipation', 'social_comfort', 'fatigue')
SIGNED = {'valence'}
BODY = {'gestureL', 'gestureR', 'finger_tension', 'shoulder_raise',
        'weight_shift', 'head_nod', 'head_tilt', 'posture', 'breath'}
FACE_SIGNED = {'head_nod', 'head_tilt', 'posture', 'breath'}
# The existing calibrated rig vocabulary remains intact. New channels require bindings.

@dataclass(frozen=True)
class DNA:
    expressivity: float = .8
    leakage: float = .15
    reaction: float = .25
    rise: float = .24
    recovery: float = 1.1
    gesture_frequency: float = .65
    gesture_amplitude: float = .6
    head_share: float = .65
    gaze_hold: float = .7
    gaze_habit: float = .8
    posture: float = .0
    energy: float = .65
    restraint: float = .2
    social_space: float = 1.1
    conversational: float = .65
    blink_interval: float = 3.8
    mannerism: float = .15

    def __post_init__(self):
        for k,v in asdict(self).items():
            bounds = {'expressivity':(0,1.5),'reaction':(0,1.5),
                      'rise':(.08,3),'recovery':(.1,12),'gaze_hold':(.1,4),
                      'posture':(-1,1),'social_space':(.3,4),'blink_interval':(1.2,8)}
            lo,hi=bounds.get(k,(0,1))
            require(number(v) and lo<=v<=hi,'invalid DNA '+k)

@lru_cache(maxsize=512)
def _dna(items):
    return DNA(**dict(items))

def profile(raw):
    require(isinstance(raw,dict) and set(raw)<=set(DNA.__dataclass_fields__),'invalid DNA fields')
    require(all(number(v) for v in raw.values()),'invalid DNA value')
    return _dna(tuple(sorted(raw.items())))

def approach(old,new,dt,tau):
    return old+(new-old)*(-math.expm1(-dt/tau))

def state(raw):
    require(isinstance(raw,dict) and set(raw)<=set(EMOTIONS)|set(EXTRA),'unknown emotional dimension')
    d=emotion({k:v for k,v in raw.items() if k in EMOTIONS})
    for k in EXTRA:
        v=raw.get(k,.5 if k=='social_comfort' else 0.)
        require(number(v) and (-1 if k in SIGNED else 0)<=v<=1,'invalid dimension '+k)
        d[k]=float(v)
    return d

def _at(keys, frames, f):
    i=bisect_right(frames,f)-1
    if i>=len(keys)-1: return keys[-1][1]
    a,x=keys[i]; b,y=keys[i+1]; u=(f-a)/(b-a)
    return [s+(t-s)*u for s,t in zip(x,y)]

def _pulse(f,start,length):
    u=(f-start)/length
    return math.sin(math.pi*u)**2 if 0<u<1 else 0.

def _round(d):
    return {k:round(v,6) for k,v in d.items()}

def _choose(candidates,current,held,minimum,margin=.12):
    if not candidates: return None
    best=max(candidates,key=lambda k:(candidates[k],k))
    if current in candidates and (held<minimum or candidates[best]<candidates[current]+margin):
        return current
    return best

def _claims(base, additions, overrides):
    """One output owner per channel. Absolute overrides replace, not add."""
    out=dict(base); owners={k:('speech' if k in SPEECH_CHANNELS else 'expression') for k in out}
    for k,v in additions.items():
        if k not in SPEECH_CHANNELS: out[k]=v; owners[k]='performance'
    for k,v in overrides.items():
        require(k not in SPEECH_CHANNELS,'speech is reserved to authored alignment')
        require(k in out,'unknown override '+k)
        out[k]=v; owners[k]='director'
    for k in out:
        out[k]=clamp(out[k],-1 if k in BODY else 0,1)
    return _round(out),owners

def _validate(spec):
    require(isinstance(spec,dict) and set(spec)=={'version','fps','frames','actors','targets'},'invalid graph fields')
    require(spec['version']==VERSION,'invalid graph version')
    fps,n=spec['fps'],spec['frames']
    require(type(fps) is int and 12<=fps<=60 and type(n) is int and 2<=n<=fps*120,'invalid timeline')
    actors,targets=spec['actors'],spec['targets']
    require(isinstance(actors,dict) and 1<=len(actors)<=32 and isinstance(targets,dict) and len(targets)<=128,'invalid cast/targets')
    require(not(set(actors)&set(targets)),'actor and external target names collide')
    for k,keys in targets.items():
        require(isinstance(k,str) and bool(k),'invalid target name'); track(keys,n,3)
    for k,a in actors.items():
        require(isinstance(k,str) and bool(k) and isinstance(a,dict) and set(a)=={'dna','head','eyes','heading','initial','beats','speech'},'invalid actor')
        profile(a['dna']); track(a['head'],n,3); state(a['initial'])
        require(number(a['heading']) and isinstance(a['eyes'],list) and len(a['eyes'])==2,'invalid head calibration')
        for eye in a['eyes']: require(isinstance(eye,list) and len(eye)==3 and all(number(v) for v in eye),'invalid eye offset')
        require(isinstance(a['beats'],list) and len(a['beats'])<=512,'invalid beats')
        last=0
        for b in a['beats']:
            require(isinstance(b,dict) and set(b)=={'frame','internal','visible','intents','attention','react','overrides'},'invalid beat')
            f=b['frame']; require(type(f) is int and last<f<=n,'unordered beat'); last=f
            state(b['internal']); state(b['visible'])
            intents=b['intents']; require(isinstance(intents,dict) and bool(intents) and set(intents)<=set(INTENTS) and all(number(v) and 0<=v<=1 for v in intents.values()) and any(intents.values()),'invalid intentions')
            att=b['attention']; require(isinstance(att,dict) and set(att)<=((set(actors)|set(targets))-{k}) and all(number(v) and 0<=v<=1 for v in att.values()),'invalid attention')
            require(type(b['react']) is bool and isinstance(b['overrides'],dict),'invalid react/overrides')
            for ch,v in b['overrides'].items():
                require(ch in (set(MAP)|BODY|{'eyeBlinkL','eyeBlinkR'})-set(SPEECH_CHANNELS) and number(v) and (-1 if ch in BODY else 0)<=v<=1,'invalid director override')
        s=a['speech']; require(isinstance(s,dict) and set(s)=={'source','intervals'} and s['source'] in ('none','authored','approximate','provided_alignment') and isinstance(s['intervals'],list),'invalid speech')
        last=0
        for row in s['intervals']:
            require(isinstance(row,list) and len(row)==3,'invalid speech interval')
            x,y,v=row; require(type(x) is int and type(y) is int and last<x<=y<=n and v in VISEMES,'invalid viseme'); last=y
        require(bool(s['intervals'])==(s['source']!='none'),'speech source mismatch')
    return fps,n

def compile_graph(spec, previous=None):
    """Compile a graph; reuse unchanged actors only when their social dependency
    fingerprint is identical. Existing plans are verified before reuse."""
    fps,n=_validate(spec); dt=1/fps
    if previous is not None:
        require(previous.get('version')==VERSION and digest({k:v for k,v in previous.items() if k!='fingerprint'})==previous.get('fingerprint'),'invalid previous plan')
    actors=spec['actors']; tracks={**spec['targets'],**{k:a['head'] for k,a in actors.items()}}
    frames={k:[r[0] for r in v] for k,v in tracks.items()}
    speaking={}
    for k,a in actors.items():
        speaking[k]=[False]*(n+1)
        for x,y,v in a['speech']['intervals']:
            if v!='sil':
                speaking[k][x:y+1]=[True]*(y-x+1)
    # Use the existing V2 speech synthesizer without replacing its alignment.
    result={}
    for name,a in sorted(actors.items()):
        dna=profile(a['dna'])
        # Others' speech and head motion influence gaze; unrelated emotion edits do not.
        dep=digest({'fps':fps,'frames':n,'actor':a,'tracks':tracks,'speaking':speaking})
        prior=(previous or {}).get('actors',{}).get(name)
        if prior and prior.get('dependency')==dep:
            result[name]=prior; continue
        v2={'version':ACTORS_VERSION,'fps':fps,'frames':n,'targets':{},'actors':{name:{
            'profile':'reserved','head':a['head'],'eyes':a['eyes'],'heading':a['heading'],
            'initial':{},'events':[],'speech':a['speech']}}}
        base=compile_performance(v2)['actors'][name]['samples']
        internal=state(a['initial']); visible=internal.copy()
        goal=internal.copy(); shown=internal.copy()
        intents={'rest':1.}; attention={}; overrides={}
        scheduled={}
        for b in a['beats']:
            actual=b['frame']+(round(dna.reaction*fps) if b['react'] else 0)
            require(actual<=n and actual not in scheduled,'reaction outside timeline or collision')
            scheduled[actual]=b
        # Stable actor-specific timing, independent of iteration ordering.
        phase=int(digest(name)[:8],16)/0xffffffff
        blink_at=round((1.2+phase*1.3)*fps); last_blink=-1000
        gesture_start=-1000; gesture_len=max(4,round(.65*fps)); next_gesture=1+round(phase*fps)
        gaze=[0.]*6; current=None; held=0; breath_phase=phase*math.tau
        intent='rest'; previous_intent=intent; nod_start=-1000; last_speaker=False
        samples=[]
        for f in range(1,n+1):
            if f in scheduled:
                b=scheduled[f]; goal=state(b['internal']); shown=state(b['visible'])
                intents=b['intents']; attention=b['attention']; overrides=b['overrides']
            # Exponential dynamics are causal; no reset on cuts.
            for k in internal:
                tau=dna.rise if abs(goal[k])>abs(internal[k]) else dna.recovery
                internal[k]=approach(internal[k],goal[k],dt,tau)
                visible[k]=approach(visible[k],shown[k],dt,max(.10,dna.rise*.85))
            intent=max(intents,key=lambda k:(intents[k],k))
            conceal=intents.get('conceal',0)
            restraint=clamp(dna.restraint+internal['restraint']*.5+conceal*.45)
            leak=dna.leakage*(1-restraint*.7)
            mix={k:visible[k]*(1-leak)+internal[k]*leak for k in internal}
            # Explicit expressive targets remain artistic, not a universal emotion classifier.
            scale=dna.expressivity*(1-.65*restraint)*(.75+.25*mix['intensity'])
            controls={ch:sum(mix[k]*w for k,w in weights.items())*scale for ch,weights in MAP.items()}
            origin=_at(a['head'],frames[name],f)
            scores={}
            for target in sorted(set(attention)|set(actors)):
                if target==name: continue
                p=_at(tracks[target],frames[target],f)
                if math.dist(origin,p)<1e-6: continue
                yaw,_=angles(origin,p,a['heading'])
                if abs(yaw)>115: continue
                sal=attention.get(target,0)
                if target in actors and speaking[target][max(1,f-round(dna.reaction*fps))] and intent in ('listen','reflect','reassure','rest'):
                    sal+=.55*dna.conversational
                if sal>0:
                    scores[target]=sal*(.7+.3*dna.gaze_habit)/(1+.08*math.dist(origin,p))
                    if target in actors and math.dist(origin,p)<dna.social_space:
                        scores[target]*=.8+.2*mix['social_comfort']
            target=_choose(scores,current,held,round(dna.gaze_hold*fps))
            switched=target!=current
            held=0 if switched else held+1; current=target
            desired=[0.]*6
            if current:
                p=_at(tracks[current],frames[current],f)
                yaw,pitch=angles(origin,p,a['heading'])
                desired[:2]=[clamp(yaw*dna.head_share,-55,55),clamp(pitch*dna.head_share,-25,25)]
                for i,offset in enumerate(a['eyes']):
                    eye=[x+y for x,y in zip(origin,offset)]
                    if math.dist(eye,p)>1e-6: desired[2+2*i:4+2*i]=angles(eye,p,a['heading'])
                    else: desired[2+2*i:4+2*i]=[yaw,pitch]
            for i in range(2):
                v=approach(gaze[i],desired[i],dt,.20)
                gaze[i]+=clamp(v-gaze[i],-120*dt,120*dt)
            for i in range(2,6):
                lim=32 if i%2==0 else 22
                v=approach(gaze[i],clamp(desired[i]-gaze[i%2],-lim,lim),dt,.055)
                gaze[i]+=clamp(v-gaze[i],-240*dt,240*dt)
            arousal=clamp(.25+mix['arousal']*.55+internal['fear']*.25+internal['anticipation']*.15-.15*internal['fatigue'])
            if switched and f-last_blink>fps and f<blink_at-round(.3*fps): blink_at=f+round(.10*fps)
            blink=smooth(1-abs(f-blink_at)/max(1,.12*fps))
            if f>blink_at+round(.12*fps):
                last_blink=blink_at; blink_at=f+round(fps*dna.blink_interval*(1-.27*arousal+.10*phase))
            for side in ('L','R'):
                controls['eyeWide'+side]*=1-blink; controls['eyeSquint'+side]*=1-blink
            talking=speaking[name][f]
            speaker=bool(current in actors and speaking[current][max(1,f-round(dna.reaction*fps))])
            if (speaker and not last_speaker and intent=='listen') or (intent!=previous_intent and intent in ('reassure','listen')):
                nod_start=f+round(.15*fps)
            last_speaker=speaker; previous_intent=intent
            gesture_drive=max(intents.get('speak',0),intents.get('reassure',0),intents.get('react',0))
            if f>=next_gesture and gesture_drive>.25 and (talking or intent in ('react','reassure')):
                gesture_start=f; next_gesture=f+max(gesture_len+1,round(fps*(2.8-1.8*dna.gesture_frequency)))
            gesture=_pulse(f,gesture_start,gesture_len)*dna.gesture_amplitude*gesture_drive*(1-.6*restraint)
            nod=_pulse(f,nod_start,max(4,round(.55*fps)))*dna.conversational*.18
            breath_phase+=math.tau*(.18+.18*arousal+.04*dna.energy)*dt
            additions={'eyeBlinkL':blink,'eyeBlinkR':blink,
                'breath':(.05+.055*arousal)*math.sin(breath_phase),
                'head_nod':controls['head_nod']+nod,
                'head_tilt':controls['head_tilt']+dna.mannerism*.13*mix['uncertainty'],
                'posture':controls['posture']+dna.posture*.25-.12*max(internal['fatigue'],internal['exhaustion']),
                'shoulder_raise':.18*internal['fear']+.15*internal['anticipation'],
                'finger_tension':.24*internal['frustration']+.22*internal['fear'],
                'weight_shift':(phase-.5)*.2+.16*gesture,
                'gestureL':gesture*(.55+.35*phase),'gestureR':gesture*(.9-.35*phase)}
            speech={k:base[f-1]['controls'][k] for k in SPEECH_CHANNELS}
            budget=max(1,(controls['mouthSmile']+controls['mouthFrown'])/.65)
            for k in ('mouthSmile','mouthFrown'): controls[k]*=(1-.65*max(speech.values()))/budget
            controls.update(speech)
            controls,owners=_claims(controls,additions,overrides)
            samples.append({'frame':f,'controls':controls,'gaze_degrees':_round(dict(zip(GAZE_CHANNELS,gaze))),
                'target':current,'secondary_target':max((k for k in scores if k!=current),key=lambda k:(scores[k],k),default=None),
                'intent':intent,'intent_weights':dict(intents),'emotion':_round(internal),'visible':_round(visible),
                'owners':owners,'locomotion_cues':{'energy':round(dna.energy*(1-.5*max(internal['exhaustion'],internal['fatigue'])),6),
                'caution':round(clamp(internal['fear']*.6+internal['uncertainty']*.4),6)},
                'vocal_cues':{'energy':round(arousal,6)},'speaking':talking})
        result[name]={'dependency':dep,'samples':samples,'speech_source':a['speech']['source'],'terminal':samples[-1]['emotion']}
    plan={'version':VERSION,'fps':fps,'frames':n,'actors':result,'status':'compiled_not_rendered'}
    return {**plan,'fingerprint':digest(plan)}

def legacy_projection(plan):
    """Reuse calibrated Actors Guilde V2 Blender realization, including new mapped channels."""
    require(plan.get('version')==VERSION and digest({k:v for k,v in plan.items() if k!='fingerprint'})==plan.get('fingerprint'),'invalid plan fingerprint')
    output={'version':ACTORS_VERSION,'fps':plan['fps'],'frames':plan['frames'],
            'actors':{k:{'samples':v['samples'],'speech_source':v['speech_source'],'terminal':v['terminal']} for k,v in plan['actors'].items()},'status':'planned_not_rendered'}
    return {**output,'fingerprint':digest(output)}

def inspect(plan):
    legacy_projection(plan)
    report={}
    for name,actor in plan['actors'].items():
        rows=actor['samples']; fps=plan['fps']
        jumps=[max(abs(a['emotion'][k]-b['emotion'][k]) for k in a['emotion']) for a,b in zip(rows,rows[1:])]
        speed=[max(abs(a['gaze_degrees'][k]-b['gaze_degrees'][k])*fps for k in GAZE_CHANNELS) for a,b in zip(rows,rows[1:])]
        starts=sum(a['controls']['gestureR']<=.001<b['controls']['gestureR'] for a,b in zip(rows,rows[1:]))
        report[name]={'emotion_max_frame_delta':max(jumps,default=0),'gaze_max_deg_s':max(speed,default=0),
            'gesture_onsets':starts,'attention_switches':sum(a['target']!=b['target'] for a,b in zip(rows,rows[1:])),
            'speech_owner_violations':sum(r['owners'][k]!='speech' for r in rows for k in SPEECH_CHANNELS),
            'static_face_channels':[k for k in MAP if k not in BODY and max(r['controls'][k] for r in rows)-min(r['controls'][k] for r in rows)<1e-5]}
    return {'status':'sampled_control_diagnostics_only','actors':report}
