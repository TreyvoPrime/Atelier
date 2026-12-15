"""Deterministic look-development math; independent of Blender and AI."""
from math import atan2, degrees, isfinite, sqrt


def number(x, low, high):
    if type(x) not in (float, int) or not isfinite(x) or not low <= x <= high:
        raise ValueError('Number outside permitted range')
    return x


def unit(v):
    if len(v) != 3 or any(type(x) not in (float, int) or not isfinite(x) for x in v):
        raise ValueError('Expected finite 3-vector')
    n = sqrt(sum(x*x for x in v))
    if n < 1e-8:
        raise ValueError('Zero direction')
    return tuple(x/n for x in v)


def head_light(direction, forward, right):
    d, f, r = map(unit, (direction, forward, right))
    dot = lambda a,b: sum(x*y for x,y in zip(a,b))
    if abs(dot(f,r)) > .001:
        raise ValueError('Head axes must be orthogonal')
    x,y = dot(d,r),dot(d,f)
    if x*x+y*y < 1e-8:
        return 0.,0.,.5
    yaw = degrees(atan2(x,y))
    # Continuous side blend at the front; both maps should agree at the back.
    side = max(0.,min(1.,.5+yaw/20.))
    return yaw,abs(yaw)/180.,side


def ease(x):
    x=max(0.,min(1.,x)); return x*x*(3-2*x)


def expression_plan(start, end, cues, groups=(), correctives=(), step=1, protected=()):
    if type(start) is not int or type(end) is not int or not 1<=end-start+1<=2400 or type(step) is not int or not 1<=step<=3:
        raise ValueError('Invalid expression timeline')
    if any(type(f) is not int or not start<=f<=end for f in protected):
        raise ValueError('Protected frame outside timeline')
    channels=set(); anchors={start,end,*protected}
    for c in cues:
        if set(c)!={'shape','start','peak','end','weight'} or not isinstance(c['shape'],str) or not c['shape']:
            raise ValueError('Invalid expression cue')
        a,p,b=(c[k] for k in ('start','peak','end'))
        if any(type(x) is not int for x in (a,p,b)) or not start<=a<p<b<=end:
            raise ValueError('Invalid anticipation/peak/release timing')
        number(c['weight'],0,1); channels.add(c['shape']); anchors.update((a,p,b))
    grouped=set()
    for group in groups:
        if len(group)<2 or len(set(group))!=len(group) or not set(group)<=channels or grouped.intersection(group):
            raise ValueError('Invalid mutually bounded expression group')
        grouped.update(group)
    outputs=set()
    for c in correctives:
        if set(c)!={'a','b','shape','gain'} or c['a']==c['b'] or not {c['a'],c['b']}<=channels or not isinstance(c['shape'],str) or not c['shape'] or c['shape'] in channels|outputs:
            raise ValueError('Invalid corrective binding')
        number(c['gain'],0,1); outputs.add(c['shape'])
    result={}; last=start
    for f in range(start,end+1):
        if f in anchors or (f-start)%step==0: last=f
        values={k:0. for k in sorted(channels)}
        for c in cues:
            a,p,b=(c[k] for k in ('start','peak','end'))
            if a<=last<=b:
                w=ease((last-a)/(p-a) if last<=p else (b-last)/(b-p))*c['weight']
                values[c['shape']]=max(values[c['shape']],w)
        for group in groups:
            total=max(1.,sum(values[k] for k in group))
            for k in group: values[k]/=total
        for c in correctives: values[c['shape']]=values[c['a']]*values[c['b']]*c['gain']
        result[f]=values
    return result


def exposure_schedule(start,end,step,protected=()):
    if type(start) is not int or type(end) is not int or not 1<=end-start+1<=7200 or type(step) is not int or not 1<=step<=3:
        raise ValueError('Invalid exposure schedule')
    if any(type(f) is not int or not start<=f<=end for f in protected): raise ValueError('Invalid protected frame')
    anchors={start,end,*protected,*range(start,end+1,step)}
    last=start; out={}
    for f in range(start,end+1):
        if f in anchors: last=f
        out[f]=last
    return out


def deflicker(previous,current,following,mask):
    """Conservative isolated luma outlier repair inside an authored stationary mask."""
    import numpy as np
    if any(x.shape!=current.shape or x.dtype!=np.uint8 for x in (previous,current,following)) or current.ndim!=3 or current.shape[2]!=3 or mask.shape!=current.shape[:2] or mask.dtype!=np.bool_:
        raise ValueError('Matched RGB8 frames and boolean stationary mask required')
    a,b,c=[x.astype(np.float32) for x in (previous,current,following)]
    target=(a+c)/2; delta=target-b
    # Only modest, approximately neutral shifts; never blur moving edges.
    valid=mask & (np.max(np.abs(a-c),axis=2)<=3) & (np.ptp(delta,axis=2)<=3)
    amount=delta.mean(axis=2); valid &= (np.abs(amount)>=3)&(np.abs(amount)<=18)
    out=current.copy(); out[valid]=np.clip(np.rint(b[valid]+amount[valid,None]),0,255).astype(np.uint8)
    return out,{'changed_pixels':int(valid.sum()),'eligible_pixels':int(mask.sum()),'delivery_approved':False}
