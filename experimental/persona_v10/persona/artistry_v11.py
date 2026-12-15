"""V11 artistry checkpoint. Deterministic mesh revision, metres/front -Y/up Z."""
from dataclasses import dataclass, asdict
import hashlib
import numpy as np
VERSION='11.0.0-dev1'
EYE=('eye_white','iris','pupil','glint','upper_lid','lower_lid')
HEAD=('face','ear','eye','iris','pupil','glint','upper_lid','lower_lid','brow','lip','hair','bang')
CLOTH=('cape','mantle','coat','vest','bodice','shirt','skirt','sleeve','trouser','waist_banner')
FABRIC={'linen':(.88,0.,.8),'wool':(.94,0.,.65),'silk':(.43,0.,1.),'velvet':(.74,0.,.8),'leather':(.61,0.,.35),'metal':(.37,.65,0.)}
@dataclass(frozen=True)
class IdentityProfile:
    id:str
    eye_height:float=1.
    eye_sweep:float=0.
    nose_soften:float=.002
    lip_width:float=1.
    hair_flow:float=.012
    hair_highlight:tuple=(120,77,53)
    drape:float=.01
    fabric:str='linen'
    gesture:str='reserved'
    def validate(self):
        if not self.id or self.fabric not in FABRIC:raise ValueError('identity/fabric')
        if not (.75<=self.eye_height<=1.25 and abs(self.eye_sweep)<=.2 and 0<=self.nose_soften<=.006 and .8<=self.lip_width<=1.2 and 0<=self.hair_flow<=.035 and 0<=self.drape<=.025):raise ValueError('landmark controls')
        if len(self.hair_highlight)!=3 or not all(0<=x<=255 for x in self.hair_highlight):raise ValueError('highlight')
        return self
PROFILES={'kordian':IdentityProfile('roses.kordian',.93,.035,.0034,1.08,.016,(116,77,49),.014,'wool','thoughtful'),'flamora':IdentityProfile('roses.flamora',1.03,.09,.0029,1.04,.027,(234,128,58),.018,'silk','commanding')}
def smooth(x):
    x=np.clip(x,0,1);return x*x*(3-2*x)
def side(k):return next((s for s in k.split('_') if s in ('L','R')),None)
def frame(parts):
    f=parts['face'].vertices;lo,hi=f.min(0),f.max(0);h=hi[2]-lo[2];S=h/.26
    eyes={s:parts['eye_white_'+s].bounds.mean(0) for s in ('L','R')}
    return dict(h=h,S=S,eyes=eyes,lip=parts['lip_seam'].bounds.mean(0),chin=lo[2],top=hi[2])
def warp(k,vertices,p,f):
    v=np.array(vertices,dtype=float,copy=True);x,y,z=v.T;S=f['S'];lip=f['lip'];s=side(k)
    if k=='face':
        ez=np.mean([a[2] for a in f['eyes'].values()]);nz=lip[2]+.47*(ez-lip[2]);front=smooth((-y+.008*S)/(.035*S))
        v[:,1]+=p.nose_soften*S*np.exp(-(x/(.019*S))**2-((z-nz)/(.018*S))**2)*front
        for sign in ('L','R'):
            c=f['eyes'][sign];w=np.exp(-((x-c[0])/(.032*S))**2-((z-c[2])/(.026*S))**2)*front
            v[:,2]+=w*((p.eye_height-1)*(z-c[2])+p.eye_sweep*np.sign(c[0])*(x-c[0]))
        w=np.exp(-(x/(.033*S))**2-((z-lip[2])/(.016*S))**2)*front
        v[:,0]+=(p.lip_width-1)*x*w
    elif k.startswith(EYE+('brow',)) and s:
        c=f['eyes'][s];v[:,2]=c[2]+(z-c[2])*p.eye_height+p.eye_sweep*np.sign(c[0])*(x-c[0])
    elif k.startswith('lip'):v[:,0]*=p.lip_width
    elif k.startswith(('hair_back','hair_side')):
        t=smooth((f['chin']+.08*S-z)/(.40*S));phase=(sum(map(ord,k))%13)/13*2*np.pi
        v[:,0]+=p.hair_flow*S*t*np.sin(phase+2.4*t);v[:,1]+=p.hair_flow*S*t*(.5+.5*np.cos(phase+3*t));v[:,2]+=p.hair_flow*S*.55*t*np.sin(phase)
    elif k.startswith(('bang','hair_lock','hair_crown','hair_top')):
        ez=np.mean([a[2] for a in f['eyes'].values()]);t=smooth((f['top']-z)/(.14*S));near=np.exp(-((np.abs(x)-.045*S)/(.025*S))**2-((z-ez)/(.048*S))**2)
        v[:,2]+=.008*S*t*near;v[:,0]+=.004*S*np.sign(x)*t*near
    elif k.startswith(('cape','mantle','coat_tail','coat_lining','coat_plume','coat_trim','coat_embroidery')):
        top=f['chin']-.08*S;t=smooth((top-z)/(.53*S));xscale=np.maximum(.14*S,.21*S+.04*S*t)
        v[:,1]+=p.drape*S*t*(.45+.55*np.cos(x/xscale*3*np.pi+2*t))*np.where(y>0,1,-.6)
        v[:,2]+=p.drape*S*.35*t*np.sin(x/xscale*2*np.pi+1.3*t)
        if k.startswith('mantle'):v[:,2]-=.011*S*smooth((np.abs(x)-.16*S)/(.13*S))
    return v
def material_family(k,p):
    if any(x in k for x in ('buckle','clasp','crest','brooch','rose_','ornament','embroidery','_gold')):return 'metal'
    if k.startswith(('boot','sole','satchel','belt','glove','palm')):return 'leather'
    if k.startswith(('hair','bang')):return 'hair'
    if k.startswith(('face','neck','ear','lip','finger','thumb','forearm_skin')):return 'skin'
    if k.startswith(EYE+('brow',)):return 'eye'
    return p.fabric
def colors(k,m,p,f):
    v=m.vertices;x,y,z=v.T;S=f['S'];c=m.visual.vertex_colors.copy();col=c[:,:3].astype(float)
    if k.startswith(('hair','bang')) and 'ornament' not in k:
        center=f['top']-.065*S+.014*S*np.sin(x/(.06*S)*2.3)
        ribbon=np.exp(-((z-center)/(.028*S))**2)*(.18+.28*np.clip(-y/(.08*S),0,1))
        if k.startswith(('hair_back','hair_side')):ribbon+=.13*np.exp(-((z-(f['chin']-.13*S))/(.07*S))**2)
        col=col+(np.asarray(p.hair_highlight)-col)*ribbon[:,None]
    elif k=='face':
        ez=np.mean([a[2] for a in f['eyes'].values()]);cheeks=np.exp(-((np.abs(x)-.064*S)/(.035*S))**2-((z-(ez-.035*S))/(.026*S))**2)*smooth(-y/(.05*S))
        col=col+(np.array([216,131,113])-col)*(.10*cheeks[:,None])
    elif k.startswith(CLOTH):
        amp={'wool':.055,'silk':.035,'linen':.045,'velvet':.055}.get(p.fabric,.025)
        col*=(1+amp*np.sin(x/S*55+z/S*12)*np.cos(y/S*37-z/S*19))[:,None]
    c[:,:3]=np.uint8(np.clip(col,0,255));return c
def revise(parts,profile,targets=None):
    p=profile.validate();f=frame(parts);out={};morph={}
    for k,m in parts.items():
        q=m.copy();q.vertices=warp(k,m.vertices,p,f);q.visual.vertex_colors=colors(k,q,p,f);out[k]=q
        if targets is not None and k in targets:morph[k]={n:warp(k,m.vertices+d,p,f)-q.vertices for n,d in targets[k].items()}
    return out,morph
def extra_controls(parts,targets):
    f=frame(parts);S=f['S'];result={k:{n:np.array(d,copy=True) for n,d in a.items()} for k,a in targets.items()}
    for k,m in parts.items():
        s=side(k);v=m.vertices
        if k.startswith(('iris','pupil','glint')) and s:
            c=f['eyes'][s];white=parts['eye_white_'+s].vertices
            def A(a):
                x=(a[:,0]-c[0])/S;z=(a[:,2]-c[2])/S;return np.c_[np.ones(len(a)),x,z,x*x,x*z,z*z]
            coeff=np.linalg.lstsq(A(white),white[:,1],rcond=None)[0]
            for name,dx,dz in [('gaze_left',-.0028,0),('gaze_right',.0028,0),('gaze_up',0,.0008),('gaze_down',0,-.0008)]:
                q=v.copy();q[:,0]+=dx*S;q[:,2]+=dz*S;q[:,1]+=(A(q)-A(v))@coeff-.00025*S;result.setdefault(k,{})[name]=q-v
        if k.startswith('brow_') and s:
            a=np.zeros_like(v);a[:,2]=.005*S;result.setdefault(k,{})['brow_lift_'+s]=a
    return result
EXPRESSIONS={
'Neutral':{},'Gentle smile':{'smile':.48,'squint':.08},'Joy':{'smile':.90,'squint':.3,'brow_raise':.18},'Hope':{'smile':.35,'brow_raise':.3,'gaze_up':.45},'Confidence':{'asymmetric_smile':.55,'squint':.2},'Determination':{'brow_knit':.7,'squint':.3,'lip_press':.3},'Curiosity':{'brow_lift_R':.8,'gaze_left':.6},'Concern':{'inner_brow':.8,'frown':.35},'Confusion':{'brow_lift_L':.75,'asymmetric_smile':.2},'Worry':{'inner_brow':.8,'mouth_open':.2,'gaze_down':.45},'Sadness':{'inner_brow':.8,'frown':.8,'gaze_down':.5},'Disappointment':{'frown':.9,'squint':.3},'Grief':{'inner_brow':.95,'frown':.9,'squint':.5},'Surprise':{'brow_raise':.9,'mouth_open':.7,'round_lips':.45},'Fear':{'inner_brow':.75,'mouth_open':.55,'wide_lips':.5},'Relief':{'smile':.35,'squint':.55},'Empathy':{'inner_brow':.45,'smile':.25},'Frustration':{'brow_knit':.7,'frown':.45,'gaze_left':.5},'Restrained anger':{'brow_knit':.85,'lip_press':.7,'squint':.45},'Concentration':{'brow_knit':.55,'gaze_down':.75,'squint':.28},'Exhaustion':{'squint':.7,'frown':.18},'Reflection':{'gaze_down':.8,'lip_press':.25},'Nervousness':{'inner_brow':.5,'gaze_right':.7,'lip_press':.55},'Embarrassment':{'gaze_down':.7,'asymmetric_smile':.35,'brow_lift_L':.2},'Skepticism':{'brow_lift_R':.85,'squint':.45},'Compassion':{'inner_brow':.35,'smile':.45,'squint':.12},'Vulnerability':{'inner_brow':.8,'mouth_open':.18,'frown':.3},'Amusement':{'asymmetric_smile':.7,'smile':.25,'squint':.28},'Disbelief':{'brow_raise':.7,'mouth_open':.25,'gaze_right':.4},'Conversation':{'smile':.18,'mouth_open':.2,'gaze_left':.28}}
VISEMES={'AA':{'mouth_open':.85,'wide_lips':.25},'EE':{'mouth_open':.25,'wide_lips':.8},'OH':{'mouth_open':.65,'round_lips':.8},'OO':{'mouth_open':.22,'round_lips':.85},'MBP':{'lip_press':.85},'FV':{'lip_press':.45,'mouth_open':.12}}
def blend(*states):
    out={}
    for state in states:
        for k,v in state.items():out[k]=max(out.get(k,0.),float(np.clip(v,0,1)))
    for a,b in [('smile','frown'),('round_lips','wide_lips'),('lip_press','mouth_open'),('gaze_left','gaze_right'),('gaze_up','gaze_down')]:
        m=min(out.get(a,0),out.get(b,0));out[a]=out.get(a,0)-m;out[b]=out.get(b,0)-m
    if out.get('blink',0)>0:
        for k in ('blink_L','blink_R','squint'):out[k]=min(out.get(k,0),1-out['blink'])
    return {k:v for k,v in out.items() if v>0}
def inspect(parts,targets):
    names=sorted({n for a in targets.values() for n in a});bad=[];invalid=[];max_disp=0.
    for k,m in parts.items():
        if not np.isfinite(m.vertices).all() or np.any(m.area_faces<1e-12):bad.append(k)
        for n,d in targets.get(k,{}).items():
            if d.shape!=m.vertices.shape or not np.isfinite(d).all():invalid.append(k+'/'+n)
            else:max_disp=max(max_disp,float(np.linalg.norm(d,axis=1).max()))
    return {'triangles':sum(len(m.faces) for m in parts.values()),'controls':names,'invalid_meshes':bad,'invalid_morphs':invalid,'max_morph_displacement_m':max_disp,'recipe_count':len(EXPRESSIONS),'missing_recipe_controls':sorted({n for s in EXPRESSIONS.values() for n in s}-set(names)),'production_ready':False}
def component_hash(m):
    h=hashlib.sha256();h.update(np.asarray(m.vertices,dtype='<f8').tobytes());h.update(np.asarray(m.faces,dtype='<i8').tobytes());h.update(np.asarray(m.visual.vertex_colors,dtype='u1').tobytes());return h.hexdigest()
