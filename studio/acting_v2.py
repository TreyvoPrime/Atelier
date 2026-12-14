"""Pure performance cues, authored viseme timing and damped angular response."""
from math import exp, isfinite, pi, sin
from random import Random
from studio.motion_timing import swing_progress

PERSONALITY = {
    "reserved": (0.65,0.24,4.5),
    "confident": (1.1,0.25,3.9),
    "nervous": (0.85,0.37,2.5),
    "exhausted": (0.55,0.42,4.2),
    "authoritative": (0.8,0.22,4.8),
    "relaxed": (0.75,0.20,4.1),
}

def _validate(start,stop,fps):
    if type(start) is not int or type(stop) is not int or stop < start or not isfinite(fps) or fps <= 0:
        raise ValueError("Invalid performance timeline")

def performance(start, stop, *, fps=24, personality="reserved", cues=(), seed=0):
    """Channels are authored values: degrees for body, 0..1 for facial weights.
    Cue: channel, start, end, value, optional attack/release in frames.
    Intentional stillness is supported by the explicit 'still' profile channel.
    """
    _validate(start,stop,fps)
    amplitude, breath, blink_interval = PERSONALITY[personality]
    rng = Random(seed)
    blink_frames = []
    f = start+round(fps*blink_interval)
    while f <= stop:
        blink_frames.append(f)
        f += max(5,round(fps*blink_interval*rng.uniform(.72,1.27)))
    for cue in cues:
        if not start <= cue["start"] <= cue["end"] <= stop or not isfinite(cue["value"]):
            raise ValueError("Cue outside timeline or invalid value")
        if cue.get("attack",4)<0 or cue.get("release",5)<0:
            raise ValueError("Negative cue envelope")
    result = []
    for f in range(start,stop+1):
        t = (f-start)/fps
        channels = {"breath":amplitude*sin(2*pi*breath*t),
                    "head_pitch":amplitude*.45*sin(2*pi*breath*t+.6),
                    "shoulder_roll":amplitude*.35*sin(2*pi*breath*t+1.1),
                    "blink":max([0.0]+[max(0,1-abs(f-b)/max(1,round(fps*.09))) for b in blink_frames])}
        for cue in cues:
            if cue["start"] <= f <= cue["end"]:
                w = min(swing_progress((f-cue["start"])/max(1,cue.get("attack",4))),
                        swing_progress((cue["end"]-f)/max(1,cue.get("release",5))))
                c=cue["channel"]
                channels[c]=channels.get(c,0)+cue["value"]*w
        still=max(0,min(1,channels.pop("still",0)))
        for c in ("breath","head_pitch","shoulder_roll"):
            channels[c]*=1-still
        result.append({"frame":f,"channels":channels})
    return result

def visemes(start, stop, intervals, *, blend_frames=2):
    """Coarticulation for externally aligned or manually timed viseme intervals.
    No speech recognition or phoneme alignment is inferred from audio amplitude.
    Each interval is (start,end,shape_name), inclusive, nonoverlapping.
    """
    _validate(start,stop,24)
    if type(blend_frames) is not int or blend_frames < 0:
        raise ValueError("Invalid blend width")
    previous=start-1
    names=set()
    for a,b,name in intervals:
        if not start <= a <= b <= stop or a <= previous or not name:
            raise ValueError("Invalid or overlapping viseme intervals")
        previous=b
        names.add(name)
    rows=[]
    for f in range(start,stop+1):
        weights={n:0.0 for n in sorted(names)}
        for a,b,name in intervals:
            distance=max(a-f,0,f-b)
            if distance <= blend_frames:
                w=1.0 if distance==0 else 1-swing_progress(distance/(blend_frames+1))
                weights[name]=max(weights[name],w)
        total=max(1.0,sum(weights.values()))
        rows.append({"frame":f,"channels":{n:w/total for n,w in weights.items()}})
    return rows

def damped_response(targets, *, fps=24, frequency_hz=2.0, damping=0.75, limit_deg=20):
    """Stable analytic-step spring follower, bounded angular deflection.
    Input samples are target angles in degrees, not geometry. Collision and
    cloth mesh simulation are intentionally outside this solver.
    """
    if not all(isfinite(v) for v in (fps,frequency_hz,damping,limit_deg)) or min(fps,frequency_hz,damping,limit_deg)<=0:
        raise ValueError("Invalid spring parameters")
    # Substep explicit integration with conservative stability bound.
    omega=2*pi*frequency_hz
    substeps=max(1,int(omega/fps*8*(1+damping))+1)
    if substeps>1000:
        raise ValueError("Spring stiffness exceeds safe integration budget")
    dt=1/(fps*substeps)
    x=v=0.0
    result=[]
    for target in targets:
        if not isfinite(target):
            raise ValueError("Nonfinite secondary motion")
        target=max(-limit_deg,min(limit_deg,target))
        for _ in range(substeps):
            v+=dt*(omega*omega*(target-x)-2*damping*omega*v)
            x+=dt*v
            if abs(x)>limit_deg:
                x=max(-limit_deg,min(limit_deg,x))
                v=0.0
        result.append(x)
    return result
