"""V9 expression controls, wardrobe construction and bounded modal cloth motion.
All meshes and morphs are local. No paid providers. These are authored approximations,
not biomechanical face tracking or a full contact-aware cloth solver.
"""
import math
from dataclasses import dataclass, replace
import numpy as np
from scipy.spatial.transform import Rotation
from . import motion, v4, identity
from .core import rgba

# Independent controls, composed into reusable acting and speech-shape poses.
EXPRESSIONS={
 'neutral':{}, 'joy':{'smile':.85,'squint':.24,'brow_raise':.20},
 'sadness':{'inner_brow':.9,'frown':.68,'squint':.15},
 'anger':{'brow_knit':.85,'squint':.45,'frown':.3},
 'surprise':{'brow_raise':.88,'mouth_open':.52,'round_lips':.55},
 'fear':{'inner_brow':.68,'brow_raise':.35,'mouth_open':.43,'wide_lips':.24},
 'determination':{'brow_knit':.42,'squint':.23,'smile':.13},
 'confusion':{'brow_raise_R':.78,'brow_knit':.16,'asymmetric_smile':.22},
 'gentle_smile':{'smile':.48,'squint':.08},
 'disappointment':{'inner_brow':.42,'frown':.85},
}
VISEMES={'REST':{},'AA':{'mouth_open':.85,'wide_lips':.25},'EE':{'mouth_open':.25,'wide_lips':.8},'OH':{'mouth_open':.65,'round_lips':.8},'OO':{'mouth_open':.22,'round_lips':.85},'MBP':{'lip_press':.85},'FV':{'lip_press':.45,'mouth_open':.12}}

def face_targets(parts,d):
    targets=motion.morphs(parts,d); S=d.stature
    for name,m in parts.items():
        v=m.vertices/S;x,y,z=v.T;delta={}
        def add(k,dx=0.,dy=0.,dz=0.):
            a=np.zeros_like(v);a[:,0]=dx;a[:,1]=dy;a[:,2]=dz
            if np.max(np.abs(a))>1e-9:delta[k]=a*S
        if name.startswith('brow_'):
            sign=-1 if name.endswith('L') else 1; inner=np.clip((.068-np.abs(x))/.055,0,1)
            add('brow_raise',dz=.005+.002*inner)
            add('inner_brow',dz=.008*inner-.002*(1-inner))
            add('brow_knit',dx=-sign*.003*inner,dz=-.005*inner+.001*(1-inner))
            if sign==1:add('brow_raise_R',dz=.007)
        if name.startswith(motion.EYE_PREFIX):
            # Reuse the qualified blink deformation at a reduced amount, including iris recession.
            delta['squint']=targets[name]['blink']*.35
        if name=='face':
            front=np.clip(-y/.04,0,1)
            # Smooth localized fields prevent isolated facial patches from floating.
            for side,sign in [('L',-1),('R',1)]:
                brow=np.exp(-((x-sign*.041)/.036)**2-((z-1.625)/.017)**2)*front
                inner=np.clip((.068-np.abs(x))/.055,0,1)
                for k,zz,xx in [('brow_raise',.005+.002*inner,0.),('inner_brow',.008*inner-.002*(1-inner),0.),('brow_knit',-.005*inner+.001*(1-inner),-sign*.003*inner)]:
                    a=delta.setdefault(k,np.zeros_like(v));a[:,0]+=xx*brow*S;a[:,2]+=zz*brow*S
                if sign==1:add('brow_raise_R',dz=.007*brow)
        if name=='face' or name.startswith('lip'):
            f=np.exp(-((x/.026)**2+((z-1.531)/.018)**2))*np.clip(-y/.045,0,1) if name=='face' else np.ones(len(v))
            corner=np.clip(np.abs(x)/.017,0,1)**1.5; lower=np.clip((1.534-z)/.008,0,1)
            add('frown',dz=-.005*corner*f)
            add('asymmetric_smile',dz=.004*np.clip(x/.017,0,1)*f)
            add('round_lips',dx=-.25*x*f,dy=-.0018*f,dz=-.0017*lower*f)
            add('wide_lips',dx=.18*x*f,dz=.0015*corner*f)
            add('lip_press',dz=(1.531-z)*.52*f)
            # More readable smile, with matched displacement on both lip surfaces and face.
            add('smile',dz=.0055*corner*f)
        if name.startswith('lip'):
            # Expand the dark mouth seam between the moving upper and lower lip.
            u=np.clip(x/max(np.max(np.abs(x)),1e-6),-1,1); taper=1-u*u
            if name=='lip_upper':add('mouth_open',dz=.0015*taper)
            elif name=='lip_lower':add('mouth_open',dy=.001*taper,dz=-.010*taper)
            elif name=='lip_seam':
                # Estimate local seam centre from its narrow ring cross sections.
                n=6; vv=v[:-2].reshape(-1,n,3); center=np.repeat(vv.mean(axis=1),n,axis=0); center=np.vstack((center,v[-2:]))
                add('mouth_open',dy=-.003*taper,dz=-.004*taper+3.1*(z-center[:,2])*taper)
        if delta:targets.setdefault(name,{}).update(delta)
    return targets

@dataclass(frozen=True)
class Wardrobe:
    style:str='original'
    primary:str='#8e5366'
    secondary:str='#e9d6bd'
    trim:str='#bfa16b'
    hem:float=.21
    material:str='linen'
    def validate(self):
        if self.style not in ('original','cropped_tunic','layered_dress','travel_coat'):raise ValueError('style')
        if self.material not in FABRICS:raise ValueError('material')
        if not np.isfinite(self.hem) or not .12<=self.hem<=.65:raise ValueError('hem')
        for c in (self.primary,self.secondary,self.trim):
            if not isinstance(c,str) or len(c)!=7 or not c.startswith('#'):raise ValueError('color')
            rgba(c)
        return self

# Parameters of a reduced-order spring/damper; not calibrated real-world fabric coefficients.
FABRICS={'linen':(1.,42.,8.),'silk':(.72,29.,4.8),'wool':(1.45,53.,10.5),'leather':(1.75,95.,16.)}

def wardrobe(parts,d,spec):
    spec.validate();out={k:m.copy() for k,m in parts.items()}
    if spec.style=='original':return out
    S=d.stature
    def put(k,m):m.apply_scale(S);out[k]=m
    def color(k,c):identity.recolor(out[k],c)
    for k in list(out):
        if k.startswith('identity_flower_'):continue
        if k.startswith(('identity_','lapel_','button_','embroidered_leaf_','coat_piping_','lace_','shoulder_panel_')) or k in ('belt','buckle','buckle_inset','belt_pouch','pouch_flap','skirt','overskirt','hem_trim','apron','apron_patch','coat_skirt','cape'):out.pop(k)
    rows=v4.body_rows(d)
    color('body_core',d.skin)
    for k in ('sleeve_L','sleeve_R'):color(k,spec.secondary)
    for k in ('cuff_L','cuff_R'):color(k,spec.trim)
    if spec.style=='cropped_tunic':
        # Cropped outer bodice over a high-waisted skirt, a normal fashion garment.
        upper=[(1.095,.121*d.waist_width,.085,.012)]+[r for r in rows if r[0]>1.095]
        put('bodice',v4.band([(z,w+.014,r+.014,y) for z,w,r,y in upper],spec.primary,40))
        put('wardrobe_top_trim',v4.band([(1.093,.139*d.waist_width,.103,.012),(1.111,.141*d.waist_width,.104,.012)],spec.trim,40))
        skirt_top=1.045
    else:
        put('bodice',v4.band([(z,w+.014,r+.014,y) for z,w,r,y in rows],spec.primary,40));skirt_top=1.035
    if spec.style in ('cropped_tunic','layered_dress'):
        sr=[(spec.hem,.32,.185,.014),(.28+spec.hem*.4,.278,.165,.014),(.67,.212*d.hip_width,.129,.014),(.90,.182*d.hip_width,.112,.014),(skirt_top,.139*d.waist_width,.103,.012)]
        # Sorted unique heights for custom length; no zero-height rings.
        sr=[r for r in sr if r[0]>spec.hem or r is sr[0]];sr.sort(key=lambda r:r[0]);put('skirt',v4.skirt(sr,spec.secondary,.013,56))
        if spec.style=='layered_dress':
            for side,sign in [('L',-1),('R',1)]:
                rr=[];n=28
                for z,w,r,y in sr:
                    opening=.45+.33*(1-z);rr.append([(sign*(w+.028)*math.sin(a),y-(r+.032)*math.cos(a),z+.006) for a in np.linspace(opening,math.pi,n)])
                put('identity_skirt_panel_'+side,v4.panel(rr,spec.primary,n))
                put('identity_skirt_edge_'+side,v4.tube([r[0] for r in rr],[.004]*len(rr),[.003]*len(rr),spec.trim,6))
        put('belt',v4.band([(skirt_top-.024,.143*d.waist_width,.109,.012),(skirt_top+.009,.143*d.waist_width,.109,.012)],spec.trim,40))
    else:
        put('coat_skirt',v4.band([(.65,.222*d.hip_width,.142,.012),(.85,.190*d.hip_width,.125,.012),(1.035,.142*d.waist_width,.104,.012)],spec.primary,40))
        put('belt',v4.band([(1.015,.14*d.waist_width,.108,.012),(1.06,.145*d.waist_width,.109,.012)],spec.trim,40))
        rr=[]
        for a in np.linspace(0,1,14):rr.append([((.17+.135*a)*x,.14+.10*a+.02*(1-x*x),1.4-.82*a+.025*x*x) for x in np.linspace(-1,1,32)])
        put('cape',v4.panel(rr,spec.secondary,32))
    return out

def cloth_target_names(name):
    return name=='cape' or name.startswith(('skirt','overskirt','hem_trim','apron','coat_skirt','identity_skirt','identity_vine'))

def cloth_targets(parts,d,targets):
    # Shared displacement field across layers keeps panel edges/ornaments together.
    for k,m in parts.items():
        if not cloth_target_names(k):continue
        v=m.vertices/d.stature;x,y,z=v.T;anchor=1.37 if k=='cape' else 1.035
        f=np.clip((anchor-z)/(.75 if k=='cape' else .85),0,1)**1.6
        # Mode amplitudes are small and pinned at the waist/shoulder. Never lower the hem.
        a=np.column_stack((.026*f,np.zeros(len(v)),np.zeros(len(v))))*d.stature
        b=np.column_stack((np.zeros(len(v)),.034*f,np.zeros(len(v))))*d.stature
        for n,delta in [('cloth_x_pos',a),('cloth_x_neg',-a),('cloth_y_pos',b),('cloth_y_neg',-b)]:targets.setdefault(k,{})[n]=delta
    return targets

def spring(material='linen',duration=3.,fps=24,drive=True):
    mass,k,c=FABRICS[material];dt=1/(fps*8);x=np.zeros(2);v=x.copy();out=[]
    for i in range(round(duration*fps)+1):
        if i:
            for j in range(8):
                t=((i-1)*8+j)*dt
                # Short wind impulse followed by unforced settling.
                force=np.array([17*math.sin(math.pi*t/.75),12*math.sin(2*math.pi*t/1.2)]) if drive and t<.75 else np.zeros(2)
                v+=dt*(force-k*x-c*v)/mass;x+=dt*v
        out.append(x.copy())
    return np.asarray(out)

def cloth_weights(x):
    x=np.clip(x,-1,1);return {'cloth_x_pos':max(0,float(x[0])),'cloth_x_neg':max(0,float(-x[0])),'cloth_y_pos':max(0,float(x[1])),'cloth_y_neg':max(0,float(-x[1]))}

def deform(parts,bones,weights,targets,controls=None,angles=None):
    matrices=motion.transforms(bones,angles or {});out={}
    for k,m in parts.items():
        v=m.vertices.copy()
        for n,delta in targets.get(k,{}).items():v+=delta*(controls or {}).get(n,0.)
        j,w=weights[k];v4a=np.column_stack((v,np.ones(len(v))));result=np.zeros((len(v),3))
        for col in range(4):result+=np.einsum('nij,nj->ni',matrices[j[:,col]],v4a)[:,:3]*w[:,col,None]
        mm=m.copy();mm.vertices=result;out[k]=mm
    return out

def export(parts,d,bones,weights,targets,material='linen'):
    # Build on the V8 exporter, preserving its skin and original demo. Append named clips.
    b=motion.GLB(motion.export(parts,d,bones,weights,targets));g=b.g
    def append(name,times,states,angles=None):
        a={'name':name,'samplers':[],'channels':[]};ti=b.accessor(times,'SCALAR',bounds=True)
        def channel(node,path,data,kind):
            s=len(a['samplers']);a['samplers'].append({'input':ti,'output':b.accessor(data,kind),'interpolation':'LINEAR'});a['channels'].append({'sampler':s,'target':{'node':node,'path':path}})
        for ix,node in enumerate(g['nodes']):
            if 'mesh' in node:
                names=g['meshes'][node['mesh']].get('extras',{}).get('targetNames',[])
                if names:channel(ix,'weights',[s.get(n,0.) for s in states for n in names],'SCALAR')
            elif angles and node.get('name') in angles:
                channel(ix,'rotation',Rotation.from_euler('xyz',angles[node['name']],degrees=True).as_quat(),'VEC4')
        g['animations'].append(a)
    for n,control in EXPRESSIONS.items():
        if n!='neutral':append('Expression_'+n,np.array([0.,.3,.85,1.2]),[{},control,control,{}])
    # A demonstration of authored timed viseme cues, not audio recognition.
    append('Viseme_study',np.arange(len(VISEMES)+1)*.28,[*VISEMES.values(),{}])
    response=spring(material);ts=np.arange(len(response))/24
    append('Cloth_wind_'+material,ts,[cloth_weights(x) for x in response])
    return materialize_roles(b)


def materialize_roles(b):
    """Export per-role stock PBR properties; the toon preview is separate."""
    roles={'skin':(.83,0.),'hair':(.48,0.),'eye':(.26,0.),'metal':(.38,.55),'fabric':(.88,0.),'leather':(.69,0.)}
    g=b.g;g['materials']=[{'name':'PersonaV9_'+role,'doubleSided':True,'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'roughnessFactor':rough,'metallicFactor':metal}} for role,(rough,metal) in roles.items()]
    for node in g['nodes']:
        if 'mesh' not in node:continue
        name=node['name']
        role='eye' if name.startswith(('eye_white','iris','pupil','glint')) else 'skin' if name.startswith(('face','neck','ear_','palm','thumb','finger','lip','body_core')) else 'hair' if name.startswith(('hair_','bang_','brow_','upper_lid','lower_lid')) else 'metal' if any(x in name for x in ('buckle','brooch_frame','trim','earring','flower_center')) else 'leather' if any(x in name for x in ('boot','sole','satchel','corset')) else 'fabric'
        for prim in g['meshes'][node['mesh']]['primitives']:prim['material']=list(roles).index(role)
    return b.finish()
