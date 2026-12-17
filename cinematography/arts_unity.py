"""D09 Unity V1: opt-in shot compiler. World metres, lens mm, inclusive frames.
Existing studio.direction owns shot ranges; studio.edit owns editorial conform.
No Blender dependency in the numerical kernel.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import math

VERSION = 'atelier.cinematic-arts/1'
OWNERS = {'location':'Kinetic Cinematography','rotation':'Kinetic Cinematography',
          'lens':'Kinetic Lens','focus_distance':'Kinetic Lens','aperture_fstop':'Kinetic Lens',
          'shift':'Kinetic Lens','cut':'Cinematic Montage'}
PROFILES = {'restrained':.85,'dramatic':1.,'urgent':1.35,'reflective':.75,
            'suspenseful':.9,'revealing':1.1,'disorienting':1.25}

def require(ok, msg):
    if not ok: raise ValueError(msg)

def num(x): return type(x) in (float,int) and math.isfinite(x)
def vec(x):
    require(isinstance(x,(tuple,list)) and len(x)==3 and all(num(v) for v in x),'expected finite vector')
    return tuple(float(v) for v in x)
def add(a,b): return tuple(x+y for x,y in zip(a,b))
def sub(a,b): return tuple(x-y for x,y in zip(a,b))
def mul(a,s): return tuple(x*s for x in a)
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(a): return math.sqrt(dot(a,a))
def unit(a):
    n=norm(a); require(n>1e-8,'degenerate vector'); return mul(a,1/n)
def blend(a,b,u): return add(a,mul(sub(b,a),u))
def digest(a): return sha256(json.dumps(a,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def ease(u,profile='dramatic'):
    require(num(u) and 0<=u<=1 and profile in PROFILES,'invalid easing')
    p=PROFILES[profile]; a=u**p; b=(1-u)**p; t=a/(a+b)
    return t*t*t*(10+t*(-15+6*t))

def basis(eye,aim):
    forward=unit(sub(aim,eye)); side=unit(cross(forward,(0,0,1)))
    return side,unit(cross(side,forward)),forward

def project(point,eye,aim,lens,sensor,aspect,shift=(0,0)):
    """Pinhole horizontal sensor fit, normalized lower-left image coordinates."""
    right,up,forward=basis(eye,aim); q=sub(point,eye); depth=dot(q,forward)
    require(depth>1e-6,'point behind camera')
    return (.5+lens*dot(q,right)/(sensor*depth)-shift[0],
            .5+aspect*lens*dot(q,up)/(sensor*depth)-aspect*shift[1],depth)

def track(keys,n,profile):
    require(isinstance(keys,list) and len(keys)>=2,'two or more path knots required')
    last=-1
    for k in keys:
        require(isinstance(k,list) and len(k)==2 and type(k[0]) is int and last<k[0]<n,'invalid path knot')
        vec(k[1]); last=k[0]
    require(keys[0][0]==0 and last==n-1,'path must cover shot')
    values=[]
    for (a,x),(b,y) in zip(keys,keys[1:]):
        values.extend(blend(vec(x),vec(y),ease((i-a)/(b-a),profile)) for i in range(a,b))
    return values+[vec(keys[-1][1])]

@dataclass(frozen=True)
class Optics:
    mode: str='zoom'
    start: float=35
    end: float=50
    sensor: float=36
    aperture: float=4
    near: float=.1
    far: float=1000
    shift_x: float=0
    shift_y: float=0
    rack_start: float=.25
    rack_end: float=.75
    def __post_init__(self):
        require(self.mode in ('zoom','dolly_zoom'),'invalid lens mode')
        for k,lo,hi in [('start',12,200),('end',12,200),('sensor',10,70),('aperture',.5,32),('near',.001,10),('far',1,100000),('shift_x',-.4,.4),('shift_y',-.4,.4),('rack_start',0,1),('rack_end',0,1)]:
            v=getattr(self,k); require(num(v) and lo<=v<=hi,'invalid optics '+k)
        require(self.near<self.far and self.rack_start<self.rack_end,'invalid optical intervals')

def compile_shot(shot,start,end,targets,aspect,*,previous=None):
    """Compile resolved per-frame world-space anchors; no changes to actor timing.
    Relative path offsets follow the evaluated anchor. A dolly zoom preserves the
    pinhole scale at the aim plane, not arbitrary rotating/deforming silhouettes.
    """
    n=end-start+1; require(type(start) is int and type(end) is int and n>=2,'invalid frame range')
    require(num(aspect) and .2<=aspect<=5,'invalid image aspect')
    require(set(shot)=={'id','anchor','path','profile','optics','focus','aim_offset'},'invalid shot fields')
    p=shot['profile']; require(p in PROFILES,'unknown profile')
    require(shot['anchor'] in targets,'missing subject anchor')
    focus=shot['focus']; require(isinstance(focus,list) and len(focus) in (1,2) and all(k in targets for k in focus),'missing focus anchors')
    ids=set(focus+[shot['anchor']]); resolved={k:[vec(v) for v in targets[k]] for k in ids}
    require(all(len(v)==n for v in resolved.values()),'anchor sample count mismatch')
    offset=vec(shot['aim_offset']); o=Optics(**shot['optics']); path=track(shot['path'],n,p)
    key=digest({'shot':shot,'start':start,'end':end,'targets':resolved,'aspect':aspect})
    if previous and previous.get('key')==key and previous.get('digest')==digest({k:v for k,v in previous.items() if k!='digest'}): return previous
    rows=[]; base_depth=None
    for i,d in enumerate(path):
        u=i/(n-1); anchor=resolved[shot['anchor']][i]; aim=add(anchor,offset); eye=add(anchor,d)
        _,_,forward=basis(eye,aim); depth=dot(sub(anchor,eye),forward)
        require(o.near<depth<o.far,'subject outside clip range')
        if base_depth is None: base_depth=depth
        lens=o.start*depth/base_depth if o.mode=='dolly_zoom' else o.start+(o.end-o.start)*ease(u,p)
        require(12<=lens<=200,'dolly zoom requires unsupported focal length')
        depths=[dot(sub(resolved[k][i],eye),forward) for k in focus]
        require(all(o.near<d<o.far for d in depths),'focus outside clip range')
        w=ease(min(1,max(0,(u-o.rack_start)/(o.rack_end-o.rack_start))),p)
        distance=depths[0] if len(depths)==1 else depths[0]+(depths[1]-depths[0])*w
        screen=project(anchor,eye,aim,lens,o.sensor,aspect,(o.shift_x,o.shift_y))
        rows.append({'frame':start+i,'eye':list(eye),'aim':list(aim),'lens':lens,'focus':distance,
                     'screen':list(screen[:2]),'plane_scale':lens/(o.sensor*depth)})
    result={'key':key,'id':shot['id'],'optics':shot['optics'],'rows':rows}
    return {**result,'digest':digest(result)}

def montage(plan,ranges):
    """Use studio.direction.shot_ranges; mirror existing studio.edit overlap rule."""
    fps=plan['fps']; require(fps in (12,24),'legacy timeline supports 12/24 fps')
    require(isinstance(ranges,list) and bool(ranges),'no shots')
    require([s['id'] for s,_,_ in ranges]==[s['id'] for s in plan['shots']],'range order mismatch')
    cursor=1; source=1; last=0; result=[]; seen=set()
    for s,a,b in ranges:
        n=b-a+1; require(a==source and n==round(s['seconds']*fps) and n>=2 and s['id'] not in seen,'invalid legacy range')
        seen.add(s['id']); transition=s['transition']; require(transition in ('cut','fade','dissolve'),'unsupported transition')
        require(not(s==ranges[0][0] and transition=='dissolve'),'first shot cannot dissolve')
        handle=min(n//3,max(1,fps//3)); overlap=min(handle,last//3) if transition=='dissolve' else 0
        cursor-=overlap
        result.append({'id':s['id'],'source_start':a,'source_end':b,'edit_start':cursor,'edit_end':cursor+n-1,'transition':transition,'overlap':overlap,'fade_frames':handle if transition!='cut' else 0})
        cursor+=n; source=b+1; last=n
    return {'fps':fps,'source_frames':source-1,'edit_frames':cursor-1,'shots':result}

def inspect(shot,fps):
    require(fps in (12,24),'invalid fps')
    rows=shot['rows']; require(len(rows)>=2,'no rows')
    velocity=[mul(sub(b['eye'],a['eye']),fps) for a,b in zip(rows,rows[1:])]
    accel=[mul(sub(b,a),fps) for a,b in zip(velocity,velocity[1:])]
    scale=[r['plane_scale'] for r in rows]
    return {'frames':len(rows),'peak_speed_m_s':max(map(norm,velocity)),
            'peak_acceleration_m_s2':max(map(norm,accel),default=0),
            'max_lens_step_mm':max(abs(a['lens']-b['lens']) for a,b in zip(rows,rows[1:])),
            'plane_scale_relative_drift':(max(scale)-min(scale))/scale[0],
            'offscreen_anchor_frames':sum(not all(0<=v<=1 for v in r['screen']) for r in rows),
            'min_focus_m':min(r['focus'] for r in rows),'evidence':'numerical_projection_only'}
