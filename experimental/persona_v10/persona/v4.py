"""Native full-body static character geometry and modular wardrobe."""
from dataclasses import dataclass, fields, replace
import math
import numpy as np
import trimesh
from . import v3, sculpt
from .core import ellipse_loft, loft, rgba, scene, mesh
from .audit import audit, inside, samples
@dataclass(frozen=True)
class Design(v3.Design):
    schema:int=4
    outfit:str='traveler'
    stature:float=1.0
    hip_width:float=1.0
    waist_width:float=1.0
    limb_length:float=1.0
    head_scale:float=1.0
    accent:str='#9a6554'
    cape:bool=False
    def validate(self):
        v3.Design(**{**{f.name:getattr(self,f.name) for f in fields(v3.Design)},'schema':3}).validate()
        if self.schema!=4 or self.outfit not in ('traveler','court_gown','rural_dress','civic_coat'):raise ValueError('schema/outfit')
        for k,lo,hi in [('stature',.85,1.15),('hip_width',.85,1.18),('waist_width',.85,1.18),('limb_length',.92,1.08),('head_scale',.94,1.06)]:
            x=getattr(self,k)
            if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not lo<=x<=hi:raise ValueError(k)
        if not isinstance(self.cape,bool) or not isinstance(self.accent,str) or len(self.accent)!=7 or self.accent[0]!='#':raise ValueError('cape/accent')
        rgba(self.accent);return self

def apply_landmarks(d,values):
    allowed={'face_width','face_length','eye_spacing','eye_scale','jaw','nose','shoulder_width','head_scale','hip_width','waist_width','stature','limb_length'}
    if not isinstance(values,dict) or not set(values)<=allowed:raise ValueError('unsupported landmark')
    return replace(d,**values).validate()

def repair_head(d):
    base=v3.generate(v3.Design(**{**{f.name:getattr(d,f.name) for f in fields(v3.Design)},'schema':3}));initial=audit(base,d);current=base;best=initial;history=[]
    score=lambda r:(r['errors'],r['warnings'],len(r['metrics']['overlap_candidates']))
    for _ in range(2):
        keys={i['component'] for i in best['issues'] if i['code']=='excess_lock_overlap'}
        if not keys:break
        candidate={k:m.copy() for k,m in current.items()}
        for k in keys:
            m=candidate[k];v=m.vertices.copy();n=8 if k.startswith('bang_') else 6
            if (len(v)-2)%n:continue
            rings=v[:-2].reshape(-1,n,3);centers=rings.mean(axis=1,keepdims=True);rings[:]=centers+(rings-centers)*.86;m.vertices=v
        report=audit(candidate,d);accept=score(report)<score(best)
        history.append({'components':sorted(keys),'accepted':accept,'before':score(best),'after':score(report)})
        if not accept:break
        current,best=candidate,report
    return current,initial,best,history

def tube(p,w,h,c,n=12):return v3.lock(p,w,h,c,n)
def band(r,c,n=32):return ellipse_loft(r,n,c)
def body_rows(d):return [(.87,.145*d.hip_width,.085,.014),(.94,.157*d.hip_width,.093,.013),(1.03,.113*d.waist_width,.078,.012),(1.12,.124*d.waist_width,.088,.01),(1.24,.171*d.shoulder_width,.104,.012),(1.36,.190*d.shoulder_width,.098,.011),(1.415,.141*d.shoulder_width,.082,.01),(1.455,.055,.053,.009)]
def skirt(rows,c,amp=.012,n=56):
    rings=[]
    for z,w,r,y in rows:
        a=(1.035-z)/.97
        rings.append([((w+amp*a*math.cos(12*t))*math.sin(t),y-(r+amp*a*math.cos(12*t))*math.cos(t),z+.004*a*math.cos(6*t)) for t in np.linspace(0,2*math.pi,n,endpoint=False)])
    return loft(rings,n,c)
def panel(rows,c,n):
    v=np.array(rows).reshape(-1,3);f=[]
    for j in range(len(rows)-1):
        for i in range(n-1):
            a=j*n+i;f.extend([(a,a+1,a+n+1),(a,a+n+1,a+n)])
    return mesh(v,f,c)
def hand(out,side,sign,wrist,skin):
    axis=np.array([sign*.38,0,-.925]);across=np.array([.925,0,sign*.38]);p=np.array(wrist)
    out['palm_'+side]=tube([p-axis*.006,p+axis*.025,p+axis*.047,p+axis*.079],[.025,.035,.042,.034],[.019,.024,.024,.018],skin)
    for i,(offset,length) in enumerate(zip([-.028,-.010,.010,.029],([.063,.077,.071,.055] if sign>0 else [.055,.071,.077,.063]))):
        start=p+axis*.068+across*offset;tip=start+axis*length+across*(offset*.15)+np.array([0,-.009,0]);out[f'finger_{side}_{i}']=tube([start,start+axis*length*.36,start+axis*length*.73+np.array([0,-.003,0]),tip],[.010,.009,.007,.003],[.009,.008,.007,.003],skin,8)
    inner=-sign;start=p+axis*.027+across*(inner*.027);end=start+axis*.044+across*(inner*.037)+np.array([0,-.014,0]);out['thumb_'+side]=tube([start,start+axis*.022+across*(inner*.019),end],[.014,.011,.005],[.012,.010,.005],skin,8)

def generate(d):
    d.validate();old,before,after,history=repair_head(d)
    out={k:m.copy() for k,m in old.items() if k.startswith(('face','ear','eye','iris','pupil','glint','upper_lid','lower_lid','brow','lip','hair_','bang_'))}
    for m in out.values():
        v=m.vertices.copy();v[:,:2]*=.48*d.head_scale;v[:,2]=1.48+(v[:,2]-1.4)*.48*d.head_scale;m.vertices=v
    out['neck']=band([(1.415,.063,.055,.01),(1.47,.046,.039,.01),(1.54,.049,.042,.01)],d.skin,24)
    rows=body_rows(d);out['body_core']=band(rows,sculpt.tone(d.cloth,.6));out['bodice']=band([(z,w+.014,r+.014,y) for z,w,r,y in rows],d.cloth,40)
    dress=d.outfit in ('court_gown','rural_dress');formal=d.outfit=='court_gown'
    if dress:
        sr=[(.065 if formal else .17,.348 if formal else .265,.192 if formal else .145,.015),(.28,.30 if formal else .24,.17 if formal else .135,.015),(.49,.245 if formal else .195,.145 if formal else .118,.015),(.73,.191*d.hip_width,.121,.015),(.94,.171*d.hip_width,.107,.013),(1.035,.132*d.waist_width,.095,.012)]
        out['skirt']=skirt(sr,d.cloth)
        if formal:
            out['overskirt']=skirt([(.27,.325,.195,.015),(.49,.270,.173,.015),(.73,.216*d.hip_width,.142,.015),(.94,.192*d.hip_width,.125,.013),(1.035,.145*d.waist_width,.110,.012)],sculpt.tone(d.cloth,.78),.013)
            out['hem_trim']=skirt([(.067,.352,.199,.015),(.095,.351,.197,.015)],d.trim,.012)
        else:out['apron']=panel([[(w*math.sin(t),y-(r+.018)*math.cos(t),z) for t in np.linspace(-.76,.76,20)] for z,w,r,y in sr[1:]],d.accent,20)
    else:
        out['coat_skirt']=band([(.66 if d.outfit=='civic_coat' else .81,.204*d.hip_width,.125,.012),(.93,.175*d.hip_width,.108,.012),(1.035,.13*d.waist_width,.094,.012)],sculpt.tone(d.cloth,.90))
    out['belt']=band([(1.015,.133*d.waist_width,.100,.012),(1.06,.138*d.waist_width,.101,.012)],sculpt.tone(d.accent,.63),36)
    def box(name,center,ext,color):
        m=trimesh.creation.box(extents=ext);m.apply_translation(center);m.visual.vertex_colors=np.tile(rgba(color),(len(m.vertices),1));out[name]=m
    box('buckle',(0,-.095,1.039),(.048,.018,.038),d.trim);box('buckle_inset',(0,-.106,1.039),(.027,.006,.020),d.accent)
    for side,sign in [('L',-1),('R',1)]:
        sw=d.shoulder_width;wrist_z=1.36-.44*d.limb_length
        pts=[(sign*.141*sw,.012,1.35),(sign*.215*sw,.014,1.30),(sign*.235*sw,.014,1.25),(sign*.285*sw,.01,1.14),(sign*.325*sw,-.008,(1.14+wrist_z)/2),(sign*.352*sw,-.014,wrist_z)]
        out['sleeve_'+side]=tube(pts,[.048,.073,.067,.049,.045,.028],[.050,.067,.057,.043,.036,.026],sculpt.tone(d.cloth,1.1 if dress else .96),16)
        p=np.array(pts[-1]);q=np.array(pts[-2]);direction=(p-q)/np.linalg.norm(p-q)
        out['cuff_'+side]=tube([p-direction*.045,p-direction*.014,p+direction*.003],[.037,.035,.033],[.033,.032,.03],d.trim if dress else d.accent)
        hand(out,side,sign,p,d.skin)
        if formal:
            a,b,c=map(np.array,[pts[0],pts[2],pts[3]]);out['shoulder_panel_'+side]=tube([a-(b-a)*.06,a+(b-a)*.24,b,b+(c-b)*.55,b+(c-b)*.91],[.071,.086,.078,.065,.050],[.072,.081,.071,.057,.046],sculpt.tone(d.accent,1.1),20)
        x=sign*.085*d.hip_width;fx=sign*.112*d.hip_width
        out['trouser_'+side]=tube([(x,.014,.94),(x,.018,.78),(fx,.01,.53),(fx,.012,.31),(fx,.017,.15)],[.074,.077,.057,.045,.035],[.079,.071,.06,.049,.038],sculpt.tone(d.cloth,.66),16)
        b=band([(.015,.058,.111,-.034),(.055,.06,.113,-.037),(.092,.054,.092,-.024),(.14,.044,.053,.009),(.23,.049,.050,.015),(.30,.055,.053,.015)],'#44362f',20);b.apply_translation([fx,0,0]);out['boot_'+side]=b
        b=band([(0,.059,.112,-.034),(.017,.060,.113,-.034)],'#29282c',20);b.apply_translation([fx,0,0]);out['sole_'+side]=b
        for i in range(2):out[f'boot_strap_{side}_{i}']=tube([(fx-.046,-.026,.24+i*.033),(fx,-.041,.24+i*.033),(fx+.046,-.026,.24+i*.033)],[.006]*3,[.007]*3,d.accent,6)
        out['lapel_'+side]=tube([(sign*.058,-.058,1.425),(sign*.107,-.094,1.35),(sign*.075,-.115,1.25),(sign*.025,-.103,1.145)],[.019,.026,.021,.007],[.006,.009,.007,.003],d.accent,8)
    for j in range(5):
        z=1.12+j*.046;y=-.115 if z>1.2 else -.095;m=trimesh.creation.icosphere(subdivisions=1,radius=.010);m.apply_scale([1,.5,1]);m.apply_translation([0,y-.01,z]);m.visual.vertex_colors=np.tile(rgba(d.trim),(len(m.vertices),1));out[f'button_{j}']=m
    # Distinct garment details, using controlled surface offsets from the bodice.
    if formal:
        for side,sign in [('L',-1),('R',1)]:
            for i in range(4):
                z=1.17+i*.05;x=sign*(.048+.009*i);y=-.108-.003*i
                out[f'embroidered_leaf_{side}_{i}']=tube([(x,y,z),(x+sign*.018,y+.001,z+.012),(x+sign*.028,y+.004,z+.021)],[.003,.007,.0015],[.0025]*3,d.trim,6)
    elif d.outfit=='rural_dress':
        for i in range(3):
            z=1.17+i*.038;out[f'lace_{i}']=tube([(-.034,-.101,z),(.034,-.101,z+.022)],[.004]*2,[.003]*2,d.trim,6)
        out['apron_patch']=panel([[(-.10,-.154,.40),(-.033,-.158,.40)],[(-.10,-.148,.48),(-.033,-.152,.48)]],sculpt.tone(d.accent,.78),2)
    elif d.outfit=='civic_coat':
        for side,sign in [('L',-1),('R',1)]:
            out['coat_piping_'+side]=tube([(sign*.10,-.105,1.31),(sign*.080,-.108,1.23),(sign*.045,-.090,1.12),(sign*.04,-.099,1.06)],[.004]*4,[.003]*4,d.trim,6)
    else:
        box('belt_pouch',(.105,-.087,.97),(.085,.045,.105),sculpt.tone(d.accent,.85))
        box('pouch_flap',(.105,-.113,1.002),(.092,.014,.035),d.accent)
    if d.cape:
        rr=[]
        for j in range(12):
            a=j/11;z=1.40-.85*a;w=.17+.135*a;rr.append([(w*t,.12+.085*a+.036*(1-t*t)+.012*math.cos(t*5*math.pi)*a,z+.025*t*t) for t in np.linspace(-1,1,31)])
        out['cape']=panel(rr,d.accent,31)
    for m in out.values():m.apply_scale(d.stature)
    return out,{'head_before':before,'head_after':after,'repair_attempts':history}

def inspect(parts,d,head_report):
    issues=[]
    def add(code,component,severity,**kw):issues.append(dict(code=code,component=component,severity=severity,**kw))
    for k,m in parts.items():
        if not np.isfinite(m.vertices).all():add('nonfinite',k,'error')
        if (m.area_faces<1e-12).any():add('degenerate',k,'error')
    for side in ('L','R'):
        for k in ['palm_'+side,'thumb_'+side]+[f'finger_{side}_{i}' for i in range(4)]:
            if k not in parts:add('missing_digit',k,'error')
        if abs(parts['sole_'+side].bounds[0,2])>.004:add('ground_contact','sole_'+side,'error')
    p=samples(parts['body_core'],350);p=p[(p[:,2]>.88*d.stature)&(p[:,2]<1.445*d.stature)];coverage=float(inside(p,parts['bodice']).mean())
    if coverage<.97:add('bodice_coverage','bodice','warning',fraction=coverage)
    for k,m in parts.items():
        if k.startswith(('hair_','bang_')):
            count=int(inside(samples(m,100),parts['bodice']).sum())
            if count>4:add('hair_outfit_penetration',k,'warning',count=count)
    total=sum(len(m.faces) for m in parts.values());height=max(m.bounds[1,2] for m in parts.values());ratio=height/np.ptp(parts['face'].bounds[:,2])
    if not 6<=ratio<=8.3:add('head_body_ratio','character','warning',ratio=ratio)
    if total>15000:add('triangle_budget','character','warning',triangles=total,target=15000)
    return {'triangles':total,'components':len(parts),'height_m':round(float(height),3),'head_height_ratio':round(float(ratio),2),'body_core_coverage':round(coverage,4),'issues':issues,'errors':sum(i['severity']=='error' for i in issues),'warnings':sum(i['severity']=='warning' for i in issues),**head_report,'limitations':['static multipart mesh, not rigged or continuous anatomy','sampled torso and hair checks only; no exhaustive collisions','reference ratios must be supplied by human or GPT','no Blender or actual Atelier environment qualification']}
