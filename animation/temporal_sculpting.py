"""Pure Python temporal planner; sampled scalar/vector channels, zero-based frames."""
from bisect import bisect_right
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite, sqrt
import json

VERSION = 'atelier.temporal/1'

def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()

@dataclass(frozen=True)
class Warp:
    anchors: tuple
    def __post_init__(self):
        a = tuple(tuple(p) for p in self.anchors)
        if len(a) < 2 or any(len(p) != 2 or not all(isinstance(v, (int,float)) and isfinite(v) for v in p) for p in a):
            raise ValueError('invalid anchors')
        if any(x1 <= x0 or y1 < y0 for (x0,y0),(x1,y1) in zip(a,a[1:])):
            raise ValueError('anchors must increase in output and not decrease in source')
        object.__setattr__(self, 'anchors', a)
    def __call__(self,t):
        if not isfinite(t) or not self.anchors[0][0] <= t <= self.anchors[-1][0]:
            raise ValueError('outside warp domain')
        a=self.anchors
        i=min(len(a)-2,bisect_right([p[0] for p in a],t)-1)
        h=[q[0]-p[0] for p,q in zip(a,a[1:])]
        d=[(q[1]-p[1])/k for p,q,k in zip(a,a[1:],h)]
        m=[d[0]]
        for j in range(1,len(a)-1):
            l,r=d[j-1],d[j]
            w1,w2=2*h[j]+h[j-1],h[j]+2*h[j-1]
            m.append((w1+w2)/(w1/l+w2/r) if l*r>0 else 0.)
        m.append(d[-1])
        x,y=a[i]; _,z=a[i+1]; u=(t-x)/h[i]
        if t == x: return y
        if t == a[i+1][0]: return z
        if m[i] == d[i] == m[i+1]: return y+(t-x)*d[i]
        v=(2*u**3-3*u*u+1)*y+(u**3-2*u*u+u)*h[i]*m[i]+(-2*u**3+3*u*u)*z+(u**3-u*u)*h[i]*m[i+1]
        return min(z,max(y,v))
    def samples(self):
        start,end=self.anchors[0][0],self.anchors[-1][0]
        if start != 0 or int(end)!=end: raise ValueError('expected zero-based integer output extent')
        return tuple(self(i) for i in range(int(end)+1))

def validate_track(track):
    if not track or not track[0] or any(len(p)!=len(track[0]) or not all(isfinite(v) for v in p) for p in track):
        raise ValueError('invalid sampled vector track')

def sample(track,t):
    if not isfinite(t) or not 0<=t<=len(track)-1: raise ValueError('outside source')
    i=int(t); u=t-i; j=min(i+1,len(track)-1)
    return tuple(a+(b-a)*u for a,b in zip(track[i],track[j]))

def dist(a,b): return sqrt(sum((x-y)**2 for x,y in zip(a,b)))

def analyze(track):
    validate_track(track)
    speed=[0.]+[dist(a,b) for a,b in zip(track,track[1:])]
    return {'speed':speed,'acceleration':[0.]+[b-a for a,b in zip(speed,speed[1:])], 'stationary':[i for i,s in enumerate(speed) if i and s<1e-8]}

PROFILES={'peaceful':(3,.035),'emotional':(3,.045),'dramatic':(3,.06),'urgent':(2,.025),'comedic':(3,.055),'energetic':(2,.04),'mysterious':(3,.07),'supernatural':(3,.08),'reserved':(3,.03)}

def plan(track,warp,profile='dramatic',protected=(),max_step=3.,max_exposure=None,tolerance=None):
    """Optimize exposure using a DAG; hard event frames are mandatory updates.

    Cost = reconstruction error + update penalty. Protected frames prohibit
    cadence holds, but do not themselves impose world-space IK constraints.
    """
    validate_track(track)
    if profile not in PROFILES: raise ValueError('unknown profile')
    cap,penalty=PROFILES[profile]; cap=cap if max_exposure is None else max_exposure
    tol=penalty if tolerance is None else tolerance
    if type(cap) is not int or cap not in (1,2,3) or not isfinite(tol) or tol<0 or not isfinite(max_step) or max_step<=0: raise ValueError('invalid policy')
    times=warp.samples(); n=len(times)
    if any(b-a>max_step+1e-9 for a,b in zip(times,times[1:])): raise ValueError('warp exceeds sampled speed limit')
    target=[sample(track,t) for t in times]
    hard=set(protected)|{0,n-1}|{int(x) for x,_ in warp.anchors if int(x)==x}
    if any(not isinstance(i,int) or not 0<=i<n for i in hard): raise ValueError('invalid protected frame')
    cost=[float('inf')]*(n+1); cost[n]=0.; nxt=[0]*n
    for i in range(n-1,-1,-1):
        for span in range(1,min(cap,n-i)+1):
            j=i+span
            if any(k in hard for k in range(i+1,j)): continue
            errors=[dist(target[i],target[k]) for k in range(i+1,j)]
            if any(e>tol for e in errors): continue
            c=penalty+sum(e*e for e in errors)+cost[j]
            if c<cost[i]-1e-12: cost[i],nxt[i]=c,j
    exposure=[]; poses=[]; i=0
    while i<n:
        j=nxt[i]; exposure.extend([i]*(j-i)); poses.extend([target[i]]*(j-i)); i=j
    report={'version':VERSION,'source_digest':digest(track),'profile':profile,'source_frames':list(times),'exposure':exposure,'poses':poses,'protected':sorted(hard),'objective':cost[0], 'max_error':max(dist(a,b) for a,b in zip(target,poses)), 'pose_updates':len(set(exposure))}
    report['digest']=digest(report)
    return report

def contact_drift(poses, start, end, reference):
    """World-space sampled point diagnostic, not a contact correction solver."""
    if not 0<=start<=end<len(poses): raise ValueError('invalid contact interval')
    if len(reference)!=len(poses[start]) or not all(isfinite(v) for v in reference): raise ValueError("invalid reference point")
    return max(dist(poses[i],reference) for i in range(start,end+1))


def solve(track,candidates,guide,anchors=(),protected=(),profile='dramatic',contacts=(),rhythm_weight=1.,cadence_weight=1.,smooth_weight=.01):
    """Experimental finite candidate search with exact anchors and contact gates.

    Contacts: (output_start, output_end, reference_vector, max_drift).
    Guide: desired source-frame schedule, one value per output frame.
    This is not continuous optimization or a physical contact solver.
    """
    guide=tuple(guide); anchors=tuple(anchors); protected=tuple(protected); contacts=tuple(contacts)
    if not guide or not all(isfinite(x) for x in guide): raise ValueError('invalid guide')
    if any(not isfinite(x) or x<0 for x in (rhythm_weight,cadence_weight,smooth_weight)): raise ValueError('invalid objective weights')
    feasible=[]; rejected=[]
    for index,warp in enumerate(candidates):
        try:
            if any(abs(warp(x)-y)>1e-8 for x,y in anchors): raise ValueError('hard anchor conflict')
            p=plan(track,warp,profile,protected=protected+tuple(x for x,_ in anchors))
            times=p['source_frames']; n=len(times)
            if n!=len(guide): raise ValueError('guide extent mismatch')
            for start,end,reference,limit in contacts:
                if not isfinite(limit) or limit<0: raise ValueError('invalid contact tolerance')
                if contact_drift(p['poses'],start,end,reference)>limit: raise ValueError('contact drift exceeds limit')
            rhythm=sum((a-b)**2 for a,b in zip(times,guide))/n
            roughness=sum((c-2*b+a)**2 for a,b,c in zip(times,times[1:],times[2:]))/n
            score=rhythm_weight*rhythm+cadence_weight*p['objective']/n+smooth_weight*roughness
            feasible.append((score,index,p,{'rhythm_error':rhythm,'cadence_cost':p['objective']/n,'time_roughness':roughness}))
        except ValueError as exc: rejected.append({'candidate':index,'reason':str(exc)})
    if not feasible: return {'version':VERSION,'status':'infeasible','rejected':rejected}
    score,index,p,metrics=min(feasible,key=lambda a:(a[0],a[1]))
    return {'version':VERSION,'status':'feasible','selected':index,'score':score,'metrics':metrics,'plan':p,'rejected':rejected}


def main():
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request',type=Path); parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    request=json.loads(args.request.read_text(encoding='utf-8'))
    if request.get('version')!=VERSION: raise ValueError('unsupported request version')
    track=request['track']; warp=Warp(request['anchors'])
    result=plan(track,warp,request.get('profile','dramatic'),request.get('protected',()))
    result['fps']=request['fps']; result['source_id']=request['source_id']
    if not isinstance(result['fps'],(float,int)) or not isfinite(result['fps']) or result['fps']<=0: raise ValueError('invalid fps')
    result.pop('digest'); result['digest']=digest(result)
    with args.out.open('x',encoding='utf-8') as f: json.dump(result,f,indent=2,allow_nan=False)

if __name__=='__main__': main()
