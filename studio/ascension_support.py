"""Deterministic world/effects cues, audio envelopes and camera preference learning."""
from math import sin, cos, pi, exp, isfinite
from random import Random
from studio.ascension_camera import digest


def world_cues(spec, frames, fps):
    """Sample authored activity intervals and a shared wind field at absolute frames."""
    seed=spec.get('seed',0)
    actors=spec.get('actors',[])
    wind=spec.get('wind',[0.,0.,0.])
    if len(wind)!=3 or not all(isfinite(x) for x in wind):
        raise ValueError('Invalid wind vector')
    if type(frames) is not int or not 1<=frames<=100000 or not 1<=fps<=120:
        raise ValueError('Invalid world timeline')
    ids=set(); schedules=[]
    for a in actors:
        if not a['id'] or a['id'] in ids:
            raise ValueError('Duplicate world actor')
        ids.add(a['id'])
        events=sorted(a['events'],key=lambda e:e['start'])
        if any(not 1<=e['start']<=e['end']<=frames or not e['action'] for e in events) or any(x['end']>=y['start'] for x,y in zip(events,events[1:])):
            raise ValueError('Invalid or overlapping world activities')
        # A stable independent phase per identity; reordering cast changes nothing.
        rng=Random(int(digest([seed,a['id']])[:16],16))
        schedules.append({'id':a['id'],'phase':rng.random(),'events':events})
    return {'frames':frames,'fps':fps,'seed':seed,'wind':wind,'actors':sorted(schedules,key=lambda a:a['id'])}


def world_at(world, frame):
    if not 1<=frame<=world['frames']:
        raise ValueError('World frame outside timeline')
    t=(frame-1)/world['fps']
    gust=1+.12*sin(2*pi*t*.31+world['seed'])
    return {'wind':[v*gust for v in world['wind']], 'actors':{
        a['id']:{'action':next((e['action'] for e in a['events'] if e['start']<=frame<=e['end']),'idle'),'phase':(a['phase']+t*.83)%1}
        for a in world['actors']}}


def effect_envelope(start,end,attack,release,peak=1.):
    """Bounded intensity track, in frames, for an authored effects binding."""
    if not 1<=start<end or attack<1 or release<1 or attack+release>end-start or not 0<=peak<=1:
        raise ValueError('Invalid effect envelope')
    def ease(t):return t*t*(3-2*t)
    return [{'frame':f,'intensity':peak*min(ease(min(1,(f-start)/attack)),ease(min(1,(end-f)/release)))} for f in range(start,end+1)]


def petal_track(origin, ground_z, wind, frames, fps):
    """A stylized, bounded falling-petal trajectory, not a physical fluid solver."""
    if len(origin)!=3 or len(wind)!=2 or not all(isfinite(x) for x in [*origin,*wind,ground_z]) or origin[2]<ground_z or not 2<=frames<=240 or not 1<=fps<=120:
        raise ValueError('Invalid petal parameters')
    duration=(frames-1)/fps
    rows=[]
    for i in range(frames):
        u=i/(frames-1); t=u*duration
        descent=u*u*(3-2*u)
        settle=sin(pi*u)**2
        rows.append({'frame':i+1,'location':[origin[0]+wind[0]*t+.06*sin(9*t)*settle,origin[1]+wind[1]*t+.04*sin(7*t)*settle,origin[2]+(ground_z-origin[2])*descent], 'roll_deg':35*sin(8*t)*settle})
    return rows


def audio_envelopes(frames, cues, *, duck_db=-10., ramp_frames=4):
    """Frame-indexed gain plans, not a PCM mixer. Silence overrides all stems."""
    if type(frames) is not int or not 1<=frames<=100000 or not -40<=duck_db<=0 or type(ramp_frames) is not int or ramp_frames<1:
        raise ValueError('Invalid audio settings')
    for cue in cues:
        if cue['kind'] not in ('dialogue','silence') or not 1<=cue['start']<=cue['end']<=frames:
            raise ValueError('Invalid audio cue')
    result=[]
    for f in range(1,frames+1):
        strength=0.; silent=False
        for cue in cues:
            a,b=cue['start'],cue['end']
            if cue['kind']=='silence':
                silent |= a<=f<=b
            else:
                distance=max(a-f,0,f-b)
                strength=max(strength,max(0.,1-distance/ramp_frames))
        gain=10**(duck_db*strength/20)
        result.append({'frame':f,'dialogue':0. if silent else 1.,'music':0. if silent else gain,'ambience':0. if silent else gain,'sfx':0. if silent else 1.})
    return result


def camera_experiments(groups):
    """Register only eligible camera candidates with explicit training/holdout groups."""
    result={}
    for g in groups:
        if g['id'] in result or g['split'] not in ('train','holdout'):
            raise ValueError('Invalid or duplicate camera group')
        c={}
        for row in g['candidates']:
            if not row['eligible']:
                continue
            m=row['metrics']; camera=row['camera']
            c[row['id']]={'features':[m['height'],m['headroom'],camera['lens_mm']/65,m['occlusion']], 'camera':camera}
        if len(c)<2:
            raise ValueError('Need at least two eligible camera choices')
        result[g['id']]={'split':g['split'],'candidates':c}
    return result


def fit_camera(catalog, labels):
    """Regularized pairwise preference fit, with holdout isolation."""
    examples=[]; groups=set(); seen=set()
    for r in labels:
        group=catalog[r['group']]
        if group['split']!='train':continue
        key=(r['group'],*sorted((r['winner'],r['loser'])))
        if key in seen or r['winner']==r['loser'] or not r.get('reviewer'):
            raise ValueError('Distinct reviewed comparisons required')
        seen.add(key);groups.add(r['group'])
        a=group['candidates'][r['winner']]['features'];b=group['candidates'][r['loser']]['features']
        examples.append([x-y for x,y in zip(a,b)])
    if len(examples)<5 or len(groups)<2:
        raise ValueError('Require five comparisons across two training groups')
    w=[0.]*4
    for _ in range(300):
        grad=[0.]*4
        for x in examples:
            err=1/(1+exp(max(-50,min(50,sum(a*b for a,b in zip(w,x))))))
            for i,v in enumerate(x):grad[i]+=err*v
        w=[v+.3*(g/len(examples)-.02*v) for v,g in zip(w,grad)]
    return {'weights':w,'catalog_key':digest(catalog),'training_count':len(examples)}


def predict_camera(catalog, model):
    if digest(catalog)!=model['catalog_key']:
        raise ValueError('Camera catalog changed')
    return {'catalog_key':model['catalog_key'],'model_key':digest(model),'scores':{g:{cid:sum(w*x for w,x in zip(model['weights'],c['features'])) for cid,c in group['candidates'].items()} for g,group in catalog.items() if group['split']=='holdout'}}
