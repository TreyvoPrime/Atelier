"""Reference-inspired modular garment construction on the V10 rig.
Open panel geometry, matched seams/trim and inherited modal cloth motion.
No Meshy or external services; no continuous collision solver.
"""
from dataclasses import dataclass, asdict
from pathlib import Path
import argparse, json, math
import numpy as np
import trimesh
from . import identity, v4, motion, performance as p, release_v10 as rc, harmony
from .core import rgba
from .run_v9 import sheet
from .audit import inside, samples, eye_audit

@dataclass(frozen=True)
class Pattern:
    style: str='herbalist'
    primary: str='#733448'
    secondary: str='#e9d6bd'
    lining: str='#49352e'
    trim: str='#c9a66b'
    material: str='linen'
    detail: int=3
    def validate(self):
        if self.style not in ('herbalist','split_coat','traveler','formal_uniform'):raise ValueError('style')
        if self.material not in p.FABRICS:raise ValueError('material')
        if type(self.detail)!=int or not 1<=self.detail<=4:raise ValueError('detail')
        for c in (self.primary,self.secondary,self.lining,self.trim):
            if not isinstance(c,str) or len(c)!=7 or c[0]!='#':raise ValueError('color')
            int(c[1:],16)
        return self

def profile(rows,z):
    return tuple(np.interp(z,[r[0] for r in rows],[r[i] for r in rows]) for i in (1,2,3))

def point(rows,z,a,offset=0.,pleat=0.):
    w,r,y=profile(rows,z);wave=pleat*max(0.,(rows[-1][0]-z)/(rows[-1][0]-rows[0][0]))*math.cos(12*a)
    return ((w+offset+wave)*math.sin(a),y-(r+offset+wave)*math.cos(a),z)

def shell(rows,color,lo=-math.pi,hi=math.pi,offset=0.,pleat=0.,steps=20,around=48):
    grid=[[point(rows,z,a,offset,pleat) for a in np.linspace(lo,hi,around)] for z in np.linspace(rows[0][0],rows[-1][0],steps)]
    return v4.panel(grid,color,around)

def ribbon(rows,color,zs,angles,width=.004,offset=.003,pleat=0.):
    grid=[]
    for z,a in zip(zs,angles):
        grid.append([point(rows,z-width,a,offset,pleat),point(rows,z+width,a,offset,pleat)])
    return v4.panel(grid,color,2)

def edge(rows,color,angle,offset=.003,pleat=0.):
    zs=np.linspace(rows[0][0],rows[-1][0],24)
    return v4.panel([[point(rows,z,angle-.018,offset,pleat),point(rows,z,angle+.018,offset,pleat)] for z in zs],color,2)

def wardrobe(parts,d,spec):
    spec.validate(); out={k:m.copy() for k,m in parts.items()}; S=d.stature
    keep=('face','ear','eye','iris','pupil','glint','upper_lid','lower_lid','brow','lip','hair','bang','neck','palm','finger','thumb','trouser','boot','sole','identity_flower','body_core','sleeve_','cuff_')
    out={k:m for k,m in out.items() if k.startswith(keep)}
    def add(k,m):m.apply_scale(S);out[k]=m
    def box(k,xyz,ext,color):
        m=trimesh.creation.box(extents=ext);m.apply_translation(xyz);identity.recolor(m,color);add(k,m)
    def tube(k,pts,width,color):add(k,v4.tube(pts,[width]*len(pts),[width*.75]*len(pts),color,6))
    def color(k,c):identity.recolor(out[k],c)
    br=v4.body_rows(d); upper=[(z,w+.013,r+.013,y) for z,w,r,y in br]
    # Fit using measured body profile; preserve body and identity. Underlayer open at hem.
    add('bodice',shell(upper,spec.secondary,steps=18,around=48))
    for side in ('L','R'):
        color('sleeve_'+side,spec.secondary);color('cuff_'+side,spec.lining);color('trouser_'+side,spec.lining)
    # Fitted vest shell with open front and broad lining edges.
    vest=[(z,w+.011,r+.009,y) for z,w,r,y in upper if .94<=z<=1.415]
    start=.28 if spec.style in ('herbalist','traveler') else .21
    add('bodice_vest_L',shell(vest,spec.primary,start,math.pi,steps=18,around=28))
    add('bodice_vest_R',shell(vest,spec.primary,-math.pi,-start,steps=18,around=28))
    for a,side in ((start,'L'),(-start,'R')):add('bodice_trim_'+side,edge(vest,spec.trim,a))
    # Separate belt and open neckline. Body-derived waist circumference.
    belt_rows=[(z,*profile(upper,z)) for z in (1.006,1.049)]
    add('belt',shell(belt_rows,spec.lining,offset=.026,steps=3))
    _,rr,yy=profile(upper,1.029);box('buckle',(0,yy-rr-.034,1.029),(.050,.014,.038),spec.trim)
    box('buckle_inset',(0,yy-rr-.043,1.029),(.030,.006,.022),spec.lining)
    # Repeat narrow closures and lacing fitted to actual front surface.
    for i,z in enumerate(np.linspace(1.08,1.29,4+spec.detail)):
        w,r,y=profile(upper,z)
        if spec.style=='herbalist':
            tube('bodice_lace_'+str(i),[(-.026,y-r-.018,z),(.026,y-r-.018,z+.016)],.003,spec.trim)
        else:box('bodice_button_'+str(i),(.024,y-r-.023,z),(.012,.008,.012),spec.trim)
    # Curved neckline border, attached to the fitted front of the bodice.
    for side,sign in [('L',1),('R',-1)]:
        zz=np.linspace(1.30,1.42,15); aa=sign*np.linspace(.08,.92,15)
        add('bodice_neck_trim_'+side,v4.panel([[point(upper,z,a-.045,.017),point(upper,z,a+.045,.017)] for z,a in zip(zz,aa)],spec.trim,2))
    # A second, narrower diagonal sash for traveling clothing and tailored coats.
    if spec.style in ('split_coat','formal_uniform'):
        zz=np.linspace(1.005,1.12,15);aa=np.linspace(-.65,.65,15)
        add('bodice_sash',v4.panel([[point(upper,z-.020,a,.028),point(upper,z+.020,a,.028)] for z,a in zip(zz,aa)],spec.lining,2))
    # Natural folded fabric sleeves: radial volume and shadow variation, no anatomy change.
    for side in ('L','R'):
        k='sleeve_'+side;m=out[k];v=m.vertices.copy()/S
        # Small surface pigment variation instead of extra geometry.
        vc=np.tile(rgba(spec.secondary),(len(v),1));t=(v[:,2]-v[:,2].min())/max(np.ptp(v[:,2]),1e-8)
        vc[:,:3]=np.clip(vc[:,:3]*(.91+.09*np.cos(t*10*math.pi)**2)[:,None],0,255).astype(np.uint8);m.visual.vertex_colors=vc
    # Calf-height boot shafts, leather cuffs and surface lacing; shoe base retained.
    for side,sign in [('L',-1),('R',1)]:
        fx=sign*.112*d.hip_width
        if spec.style in ('split_coat','formal_uniform','traveler'):
            boot_rows=[(.285,.058,.061,.015),(.36,.060,.064,.014),(.45,.065,.069,.012),(.49,.069,.072,.011)]
            shaft=shell(boot_rows,spec.lining,steps=9,around=32);shaft.apply_translation([fx,0,0]);add('boot_shaft_'+side,shaft)
            cuff=shell([(.471,.071,.074,.011),(.493,.072,.075,.011)],spec.primary,steps=3,around=32);cuff.apply_translation([fx,0,0]);add('boot_cuff_'+side,cuff)
        # Individual laces painted onto the boot's existing mesh vertices (do not change fit).
        m=out['boot_'+side];v=m.vertices/S;xx=v[:,0]-fx;zz=v[:,2];front=v[:,1]<-.014
        marks=front & (abs(xx)<.035) & (np.sin((zz*110+xx*30)*math.pi)>.52)
        vc=np.tile(rgba(spec.lining),(len(v),1));vc[marks]=rgba(spec.trim);m.visual.vertex_colors=vc
    waistw=.155*d.waist_width; hipw=.223*d.hip_width
    if spec.style=='herbalist':
        rows=[(.16,.335,.204,.015),(.32,.302,.185,.015),(.55,.255,.166,.015),(.78,hipw,.145,.015),(.95,.179*d.hip_width,.125,.014),(1.035,waistw,.111,.012)]
        add('skirt',shell(rows,spec.lining,steps=18,around=56,pleat=.014))
        outer=[(.25,.349,.221,.015),(.40,.318,.201,.015),(.60,.270,.180,.015),(.79,hipw+.019,.16,.015),(.95,.192*d.hip_width,.14,.014),(1.032,waistw+.013,.125,.012)]
        add('overskirt',shell(outer,spec.primary,steps=20,around=56,pleat=.016))
        a=np.linspace(-math.pi,math.pi,80);add('hem_trim',ribbon(outer,spec.trim,np.full(len(a),.278),a,.006,.003,.016))
        apron=[(.35,.306,.218,.015),(.58,.281,.200,.015),(.78,hipw+.031,.180,.015),(.95,.199*d.hip_width,.154,.014),(1.032,waistw+.024,.136,.012)]
        add('apron',shell(apron,spec.secondary,-.78,.78,steps=22,around=32,pleat=.008))
        for side,aa in [('L',.78),('R',-.78)]:add('apron_trim_'+side,edge(apron,spec.trim,aa,pleat=.008))
        a=np.linspace(-.78,.78,40);add('apron_hem_trim',ribbon(apron,spec.trim,np.full(len(a),.373),a,.004,.003,.008))
        # Embroidered diamond/leaf motifs lie on the apron and share its cloth deformation.
        for i,a0 in enumerate(np.linspace(-.50,.50,2*spec.detail+1)):
            z=.43+(.025 if i%2 else 0.);aa=np.array([a0,a0+.045,a0,a0-.045,a0]);zz=np.array([z-.026,z,z+.026,z,z-.026]);pts=[point(apron,q,a,.005,.008) for q,a in zip(zz,aa)];tube('apron_embroidery_'+str(i),pts,.0022,spec.primary)
    else:
        hem=.30 if spec.style in ('split_coat','formal_uniform') else .64
        rows=[(hem,.35 if hem<.5 else .255,.228 if hem<.5 else .18,.014),(.70,.265,.192,.014),(.87,.229*d.hip_width,.163,.014),(.96,.194*d.hip_width,.142,.013),(1.035,waistw+.020,.137,.012)]
        # Two independently editable open coat panels, not a sealed cylinder.
        for side,sign in [('L',1),('R',-1)]:
            lo,hi=(.43,math.pi) if sign==1 else (-math.pi,-.43)
            add('identity_skirt_panel_'+side,shell(rows,spec.primary,lo,hi,steps=17,around=30,pleat=.008))
            add('identity_skirt_edge_'+side,edge(rows,spec.secondary,sign*.43,offset=.004,pleat=.008))
            add('identity_skirt_trim_'+side,edge(rows,spec.trim,sign*.48,offset=.006,pleat=.008))
            a=np.linspace(lo,hi,44);add('identity_skirt_hem_'+side,ribbon(rows,spec.trim,np.full(len(a),hem+.02),a,.005,.005,.008))
            for i,z in enumerate(np.linspace(hem+.045,min(hem+.25,.92),spec.detail+2)):
                a0=sign*.68;pts=[point(rows,z-.02,a0,.007,.008),point(rows,z,a0+sign*.08,.007,.008),point(rows,z+.023,a0,.007,.008)];tube('identity_vine_'+side+str(i),pts,.003,spec.trim)
    if spec.style=='formal_uniform':
        for side,sign in [('L',1),('R',-1)]:
            for i in range(3):
                a=np.linspace(sign*.20,sign*.94,18);zz=1.29+i*.036-.024*np.sin(np.linspace(0,math.pi,18));add('bodice_braid_'+side+str(i),ribbon(upper,spec.trim,zz,a,.004,.031))
    # Capelet with curved shoulders, left/right asymmetry for traveler.
    rr=[]
    for q in np.linspace(0,1,14):
        rr.append([((.074+.198*q)*math.sin(a),.012+(.064+.094*q)*(-math.cos(a)),1.425-.10*q-.075*q*abs(math.sin(a))-.07*q*max(0,math.cos(a))-.06*q*math.sin(a)*(spec.style=='traveler')) for a in np.linspace(.95,2*math.pi-.95,44)])
    add('cape',v4.panel(rr,spec.primary,44))
    # Trim is on the same mesh (vertex colors), ensuring it follows the cape in every pose.
    m=out['cape'];vc=np.tile(rgba(spec.primary),(len(m.vertices),1));vc[-44:]=rgba(spec.trim);m.visual.vertex_colors=vc
    # Diagonal travel strap follows torso front, independently editable.
    if spec.style in ('traveler','herbalist'):
        zs=np.linspace(1.05,1.37,24);aa=np.linspace(.58,-.56,24)
        add('bodice_strap',v4.panel([[point(upper,z,a-.065,.029),point(upper,z,a+.065,.029)] for z,a in zip(zs,aa)],spec.lining,2))
        box('identity_satchel_body',(.155,-.10,.94),(.09,.055,.12),spec.lining)
        box('identity_satchel_flap',(.155,-.132,.976),(.095,.015,.042),spec.primary)
        box('identity_satchel_clasp',(.155,-.145,.967),(.016,.01,.018),spec.trim)
    return out

def check(parts,d,b,w,t,spec):
    rest=p.deform(parts,b,w,t);base=max(float(np.abs(m.vertices-rest[k].vertices).max()) for k,m in parts.items())
    # Explicit sampled checks for panel-to-leg intersections in rest/wind poses.
    response=p.spring(spec.material); frames=[0,int(np.argmax(np.linalg.norm(response,axis=1))),len(response)-1];rows=[]
    for frame in sorted(set(frames)):
        posed=p.deform(parts,b,w,t,p.cloth_weights(response[frame]));hits={}
        for k in ('skirt','overskirt','apron','identity_skirt_panel_L','identity_skirt_panel_R','identity_skirt_tab'):
            if k not in posed:continue
            pts=samples(posed[k],200)
            for leg in ('trouser_L','trouser_R'):hits[k+'/'+leg]=int(inside(pts,posed[leg]).sum())
        rows.append({'frame':frame,'sampled_leg_penetrations':hits})
    invalid=[k for k,m in parts.items() if not np.isfinite(m.vertices).all() or np.any(m.area_faces<1e-12)]
    return {'triangles':sum(len(m.faces) for m in parts.values()),'components':len(parts),'rest_error_m':base,'invalid_meshes':invalid,'cloth_samples':rows,'meshy_credits':0,'production_ready':False,'limitations':['sampled lower garment/leg checks only; not complete collision certification','modal spring motion only; no full cloth solver','not qualified in Blender or Atelier']}

def generate(path,spec,out):
    d,i=identity.load(json.loads(Path(path).read_text()));base,d,_,_=identity.generate(d,i);parts=wardrobe(base,d,spec);b,w,t=rc.bind(parts,d);report=check(parts,d,b,w,t,spec);report['pattern']=asdict(spec);out=Path(out);out.mkdir(parents=True,exist_ok=False);raw=rc.append_performance(p.export(parts,d,b,w,t,spec.material),rc.DEMO,1.8);(out/'character.glb').write_bytes(raw);report['clips']=len(motion.GLB(raw).g['animations']);report['sha256']=rc.digest(raw);(out/'report.json').write_text(json.dumps(report,indent=2));frame=(2.02*d.stature,.89*d.stature);sheet([(parts,a,frame,n) for a,n in [(0,'FRONT'),(40,'3/4'),(180,'BACK')]],out/'inspection.jpg',320);return parts,d,report

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--character',type=Path,required=True);ap.add_argument('--pattern',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args();generate(a.character,Pattern(**json.loads(a.pattern.read_text())),a.out)
if __name__=='__main__':main()
