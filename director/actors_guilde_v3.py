"""Embodied Performance: explicit straight-line contact plans and authored reach targets.
World metres, +Y forward, +Z up. No Blender dependency or claim of mesh contact.
"""
import argparse
import json
import math
from pathlib import Path
from director.actors_guilde_v2 import require, number, digest, smooth
from director.actors_guilde_blender import validate_plan

VERSION = 'atelier.actors-guilde/3'

def add(a,b): return [x+y for x,y in zip(a,b)]
def sub(a,b): return [x-y for x,y in zip(a,b)]
def scale(a,s): return [x*s for x in a]
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def norm(a): return math.sqrt(dot(a,a))
def unit(a):
    n=norm(a); require(n>1e-8,'degenerate direction'); return scale(a,1/n)
def lerp(a,b,t): return add(a,scale(sub(b,a),t))
def vec(v):
    require(isinstance(v,list) and len(v)==3 and all(number(x) for x in v),'invalid vector'); return v

def two_bone(shoulder, hand, pole, upper, lower):
    """Analytic elbow target. Reject unreachable and degenerate goals."""
    delta=sub(hand,shoulder); d=norm(delta)
    require(abs(upper-lower)+1e-5<d<upper+lower-1e-5,'unreachable hand target')
    axis=unit(delta); bend=unit(sub(pole,scale(axis,dot(pole,axis))))
    along=(upper*upper-lower*lower+d*d)/(2*d)
    return add(add(shoulder,scale(axis,along)),scale(bend,math.sqrt(max(0,upper*upper-along*along))))

def compile_actor(actor, frames, fps):
    require(isinstance(actor,dict) and set(actor)=={'origin','heading','stance','stride','clearance','walks','reaches','arms'},'invalid body fields')
    origin=vec(actor['origin']); heading=actor['heading']; stance=actor['stance']; stride=actor['stride']; clearance=actor['clearance']
    require(all(number(x) for x in (heading,stance,stride,clearance)) and .05<=stance<=.8 and .1<=stride<=.8 and .01<=clearance<=.2,'invalid locomotion profile')
    angle=math.radians(heading); forward=[math.sin(angle),math.cos(angle),0]; right=[math.cos(angle),-math.sin(angle),0]
    feet={s:add(origin,scale(right,sign*stance/2)) for s,sign in [('L',-1),('R',1)]}
    # Origin is ground-level root reference, not hips or COM.
    rows=[]; commands=[]; cursor=1; root=origin[:]
    def emit(f,points,support,shift=0.):
        center=scale(add(points['L'],points['R']),.5); center[2]=origin[2]
        center=add(center,scale(right,shift))
        rows.append({'frame':f,'root':center,'feet':{s:{'target':p[:],'planted':s in support} for s,p in points.items()}})
    require(isinstance(actor['walks'],list),'walks must be list')
    for w in actor['walks']:
        require(isinstance(w,dict) and set(w)=={'start','end','distance'},'invalid walk')
        start,end,d=w['start'],w['end'],w['distance']
        require(type(start) is int and type(end) is int and cursor<=start<end<=frames and number(d) and .01<=d<=20,'invalid walk interval or distance')
        for f in range(cursor,start): emit(f,feet,{'L','R'})
        # Last two landings share destination progress, so both feet settle.
        steps=max(2,math.ceil(d/stride)+1); duration=end-start
        require(duration>=steps*4,'insufficient frames per step')
        initial={s:p[:] for s,p in feet.items()}; final_root=add(root,scale(forward,d))
        for i in range(steps):
            a=start+round(i*duration/steps); b=start+round((i+1)*duration/steps)
            swing='L' if i%2==0 else 'R'; support='R' if swing=='L' else 'L'
            old=feet[swing][:]; progress=min(1,(i+1)/(steps-1)); new=add(initial[swing],scale(forward,d*progress))
            # Avoid duplicate boundary frames; each landing starts the next stance.
            for f in range(a,b):
                t=(f-a)/(b-a); p=lerp(old,new,smooth(t)); p[2]+=clearance*math.sin(math.pi*t)**2
                points={support:feet[support],swing:p}; shift=(1 if support=='R' else -1)*stance*.18*math.sin(math.pi*t)**2
                emit(f,points,{support,swing} if f==a else {support},shift)
            feet[swing]=new
        emit(end,feet,{'L','R'}); root=final_root; cursor=end+1
        commands.append({'frames':[start,end],'travel':scale(forward,d),'step':stride,'clearance':clearance})
    for f in range(cursor,frames+1): emit(f,feet,{'L','R'})
    require(len(rows)==frames,'incomplete motion timeline')
    arms=actor['arms']; require(isinstance(arms,dict) and set(arms)<={'L','R'},'invalid arms')
    for s,a in arms.items():
        require(isinstance(a,dict) and set(a)=={'shoulder','rest','pole','upper','lower'},'invalid arm calibration')
        for k in ('shoulder','rest','pole'): vec(a[k])
        require(all(number(a[k]) and .05<=a[k]<=1 for k in ('upper','lower')),'invalid arm lengths')
        two_bone(a['shoulder'],a['rest'],a['pole'],a['upper'],a['lower'])
    require(isinstance(actor['reaches'],list),'invalid reach list'); occupied={}
    for reach in actor['reaches']:
        require(isinstance(reach,dict) and set(reach)=={'side','start','arrive','release','end','target'},'invalid reach')
        s=reach['side']; a,b,c,d=(reach[k] for k in ('start','arrive','release','end')); target=vec(reach['target'])
        require(s in arms and all(type(x) is int for x in (a,b,c,d)) and 1<=a<b<=c<d<=frames and a>occupied.get(s,0),'invalid or overlapping reach')
        occupied[s]=d; arm=arms[s]
        for f in range(a,d+1):
            row=rows[f-1]; center=row['root']; shoulder=add(center,arm['shoulder']); rest=add(center,arm['rest'])
            t=smooth((f-a)/(b-a)) if f<b else (1. if f<=c else 1-smooth((f-c)/(d-c)))
            hand=lerp(rest,target,t); elbow=two_bone(shoulder,hand,arm['pole'],arm['upper'],arm['lower'])
            row.setdefault('hands',{})[s]={'shoulder':shoulder,'elbow':elbow,'target':hand,'phase':'contact_intent' if b<=f<=c else ('approach' if f<b else 'recover')}
    return {'samples':rows,'contact_motion_candidates':commands}

def compile_motion(spec, expression=None):
    require(isinstance(spec,dict) and set(spec)=={'version','fps','frames','actors'} and spec['version']==VERSION,'invalid motion spec')
    fps,frames=spec['fps'],spec['frames']; require(type(fps) is int and 12<=fps<=60 and type(frames) is int and 2<=frames<=fps*120,'invalid timeline')
    require(isinstance(spec['actors'],dict) and 1<=len(spec['actors'])<=16,'invalid actors')
    if expression is not None:
        validate_plan(expression); require((fps,frames,set(spec['actors']))==(expression['fps'],expression['frames'],set(expression['actors'])),'expression timeline mismatch')
    actors={name:compile_actor(a,frames,fps) for name,a in sorted(spec['actors'].items())}
    plan={'version':VERSION,'fps':fps,'frames':frames,'actors':actors,'expression_fingerprint':expression['fingerprint'] if expression else None,'status':'motion_targets_not_rendered'}
    return {**plan,'fingerprint':digest(plan)}

def inspect(plan):
    require(plan.get('version')==VERSION and digest({k:v for k,v in plan.items() if k!='fingerprint'})==plan.get('fingerprint'),'invalid motion fingerprint')
    report={}
    for name,actor in plan['actors'].items():
        prev=None; slip=0.; contact=0; unsupported=0; travel=0.; max_speed=0.
        for row in actor['samples']:
            unsupported+=not any(p['planted'] for p in row['feet'].values())
            contact+=sum(h['phase']=='contact_intent' for h in row.get('hands',{}).values())
            if prev:
                delta=norm(sub(row['root'],prev['root'])); travel+=delta; max_speed=max(max_speed,delta*plan['fps'])
                for s,p in row['feet'].items():
                    q=prev['feet'][s]
                    if p['planted'] and q['planted']: slip=max(slip,norm(sub(p['target'],q['target'])))
            prev=row
        report[name]={'max_consecutive_plant_target_drift_m':slip,'unsupported_frames':unsupported,'hand_contact_intent_frames':contact,'root_path_m':round(travel,6),'peak_root_speed_m_s':round(max_speed,6)}
    return {'status':'target_diagnostics_only','actors':report}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('scene',type=Path); p.add_argument('--expression',type=Path); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    plan=compile_motion(json.loads(a.scene.read_text()),json.loads(a.expression.read_text()) if a.expression else None)
    with a.out.open('x',encoding='utf-8') as f: json.dump({'plan':plan,'inspection':inspect(plan)},f,indent=2,allow_nan=False)

if __name__=='__main__': main()
