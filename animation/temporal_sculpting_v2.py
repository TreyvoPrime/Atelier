"""Autonomous timing prototype for normalized sampled channels. No paid dependencies."""
from math import acos, sin, sqrt, isfinite, pi
from bisect import bisect_right
from .temporal_sculpting import Warp, plan, sample, dist, validate_track, digest, contact_drift

VERSION = 'atelier.temporal/2'
# Artistic proposals, not calibrated character identities. (contrast, cadence profile)
SIGNATURES = {'natural':(.15,'peaceful'), 'cinematic':(.55,'dramatic'),
 'anime':(.9,'dramatic'), 'Kordian':(.7,'dramatic'), 'Rosery':(.4,'reserved'),
 'Flamora':(1.,'energetic'), 'emotional':(.65,'emotional')}

def analyze(track):
    validate_track(track)
    n=len(track)
    if n<2: raise ValueError('need two or more samples')
    speed=[0.]+[dist(a,b) for a,b in zip(track,track[1:])]
    def smooth(i,r):
        v=speed[max(1,i-r):min(n,i+r+1)]
        return sum(v)/len(v) if v else 0.
    fine=[smooth(i,1) for i in range(n)]
    coarse=[smooth(i,4) for i in range(n)]
    scale=max(coarse)
    phases=[]; saliency=[]
    for i,v in enumerate(fine):
        prev=fine[max(0,i-2)]; following=fine[min(n-1,i+2)]
        activity=v/scale if scale>1e-12 else 0.
        slope=(following-prev)/scale if scale>1e-12 else 0.
        label=('rest' if activity<.12 else 'peak' if activity>.75 else
               'acceleration' if slope>.12 else 'deceleration' if slope<-.12 else 'transition')
        phases.append(label)
        saliency.append(min(1.,abs(v-coarse[i])/max(scale,1e-12)+abs(slope)))
    segments=[]
    for i,label in enumerate(phases):
        if segments and segments[-1]['phase']==label: segments[-1]['end']=i
        else: segments.append({'start':i,'end':i,'phase':label})
    return {'speed':speed,'activity':[v/max(scale,1e-12) for v in fine],
            'saliency':saliency,'segments':segments,'phases':phases,
            'confidence_kind':'heuristic activity, not emotional inference'}

def _warp(analysis, hard, strength):
    """Integrate positive dwell density in each anchor interval; invert to output->source."""
    activity=analysis['activity']; anchors=[hard[0]]
    for (o0,s0),(o1,s1) in zip(hard,hard[1:]):
        if s1==s0:
            anchors.append((o1,s1)); continue
        cumulative=[0.]
        for s in range(s0+1,s1+1):
            a=min(1.,activity[s]); density=1+strength*(1.5-2.1*a)
            cumulative.append(cumulative[-1]+max(.35,density))
        # Sparse knots make interpolation efficient; source positions inferred from activity.
        for j in range(4,o1-o0,4):
            target=cumulative[-1]*j/(o1-o0)
            k=min(len(cumulative)-2,bisect_right(cumulative,target)-1)
            source=s0+k+(target-cumulative[k])/(cumulative[k+1]-cumulative[k])
            anchors.append((o0+j,source))
        anchors.append((o1,s1))
    return Warp(tuple(anchors))

def sculpt(track, signature='anime', strength=None, anchors=(), protected=(), contacts=(), screen_weights=None):
    """Return a deterministic bounded search. Contacts are sampled vector checks, not IK."""
    validate_track(track); n=len(track)
    protected=tuple(protected); contacts=tuple(contacts)
    if n<2 or n>2400 or signature not in SIGNATURES: raise ValueError('invalid clip or signature')
    default,profile=SIGNATURES[signature]; strength=default if strength is None else strength
    if not isfinite(strength) or not 0<=strength<=1: raise ValueError('strength must be 0..1')
    if screen_weights is None: screen_weights=[1.]*len(track[0])
    if len(screen_weights)!=len(track[0]) or any(not isfinite(w) or w<0 for w in screen_weights) or not any(screen_weights): raise ValueError('invalid channel weights')
    weighted=[tuple(v*w for v,w in zip(p,screen_weights)) for p in track]
    a=analyze(weighted)
    hard=sorted(set([(0,0),(n-1,n-1)]+[tuple(p) for p in anchors]))
    if any(type(x) is not int or type(y) is not int or not 0<=x<n or not 0<=y<n for x,y in hard): raise ValueError('anchors must be integer frame pairs within clip')
    Warp(tuple(hard))
    guide=_warp(a,hard,strength).samples()
    candidates=[]; rejected=[]
    for level in sorted(set([0.,strength*.5,strength*.75,strength])):
        try:
            w=_warp(a,hard,level); times=w.samples()
            # V1 DP chooses exposures; weighted error is evaluated in projected/channel space.
            p=plan(weighted,w,profile,protected=protected,max_exposure=1 if strength==0 else None)
            p['poses']=[sample(track,times[i]) for i in p['exposure']]
            for start,end,ref,limit in contacts:
                if not isfinite(limit) or limit<0 or contact_drift(p['poses'],start,end,ref)>limit: raise ValueError('contact constraint')
            mismatch=sum((x-y)**2 for x,y in zip(times,guide))/n
            roughness=sum((z-2*y+x)**2 for x,y,z in zip(times,times[1:],times[2:]))/n
            score=mismatch+.1*roughness+.1*p['objective']/n
            p['source_digest']=digest(track); p.pop('digest',None)
            p['digest']=digest(p)
            candidates.append((score,level,p))
        except ValueError as e: rejected.append({'strength':level,'reason':str(e)})
    if not candidates: return {'version':VERSION,'status':'infeasible','rejected':rejected}
    score,level,p=min(candidates,key=lambda c:(c[0],c[1]))
    return {'version':VERSION,'status':'feasible','signature':signature,'strength':level,
            'analysis':a,'plan':p,'score':score,'candidate_scores':[{'strength':l,'score':s} for s,l,_ in candidates], 'rejected':rejected}

def unit(q):
    if len(q)!=4 or not all(isfinite(x) for x in q): raise ValueError('invalid quaternion')
    norm=sqrt(sum(x*x for x in q))
    if norm<1e-12: raise ValueError('zero quaternion')
    return tuple(x/norm for x in q)

def slerp(a,b,u):
    if not isfinite(u) or not 0<=u<=1: raise ValueError('invalid interpolation')
    a,b=unit(a),unit(b); dot=sum(x*y for x,y in zip(a,b))
    if dot<0: b=tuple(-x for x in b); dot=-dot
    dot=min(1.,dot)
    if dot>.9995: return unit(tuple(x+(y-x)*u for x,y in zip(a,b)))
    theta=acos(dot); den=sin(theta)
    return unit(tuple((sin((1-u)*theta)*x+sin(u*theta)*y)/den for x,y in zip(a,b)))

def rotation_track(track,times,offset=0.,protected=()):
    """Experimental bounded local clock; no FK/contact correction. WXYZ quaternion convention."""
    if not track or not times or not isfinite(offset) or abs(offset)>2: raise ValueError('invalid track or offset')
    if any(not isfinite(t) or not 0<=t<=len(track)-1 for t in times) or any(x>y for x,y in zip(times,times[1:])): raise ValueError('invalid timeline')
    if offset and protected: raise ValueError('local timing disabled on protected channel')
    qs=[unit(q) for q in track]; result=[]; clocks=[]
    for i,t in enumerate(times):
        # Envelope vanishes at ends; monotonic guard fails closed.
        x=t+offset*sin(pi*i/max(1,len(times)-1))**2
        x=max(0.,min(len(qs)-1,x))
        if clocks and x<clocks[-1]-1e-9: raise ValueError('local clock reverses')
        clocks.append(x); k=int(x); q=slerp(qs[k],qs[min(k+1,len(qs)-1)],x-k)
        if result and sum(a*b for a,b in zip(result[-1],q))<0: q=tuple(-v for v in q)
        result.append(q)
    return result
