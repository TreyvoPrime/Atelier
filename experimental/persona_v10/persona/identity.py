"""V7: reference briefs, localized identity geometry, wardrobe tailoring.
Static preview only. All edits are deterministic and preserve shared V6 style.
"""
from dataclasses import dataclass, asdict, replace
import math
import numpy as np
import trimesh
from . import harmony, v5, v4, v3, sculpt
from .core import rgba, mesh
from .audit import audit, inside, samples, depth_hits, eye_audit

@dataclass(frozen=True)
class Identity:
    name: str
    reference: str
    reference_status: str
    wardrobe: str = 'base'
    jaw_taper: float = 0.
    chin_depth: float = 0.
    smile: float = 0.
    hair_flow: float = 0.
    hair_taper: float = .15
    hair_extension: float = 0.
    def validate(self):
        if not self.name or self.reference_status not in ('description_based','provisional','synthetic') or self.wardrobe not in ('base','chalkel','lakstin'):raise ValueError('identity metadata')
        for k,lo,hi in [('jaw_taper',-.10,.10),('chin_depth',-.012,.012),('smile',-.004,.006),('hair_flow',-.045,.045),('hair_taper',0,.40),('hair_extension',0,.13)]:
            x=getattr(self,k)
            if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not lo<=x<=hi:raise ValueError(k)
        return self

def load(raw):
    if set(raw)!={'schema','design','identity'} or raw['schema']!=7:raise ValueError('schema')
    return v5.Design(**raw['design']).validate(),Identity(**raw['identity']).validate()

def face_identity(parts,d,i):
    # Shared continuous lower-face warp; eyelid and eye geometry remain untouched.
    for k,m in parts.items():
        if k!='face' and not k.startswith('lip'):continue
        v=m.vertices.copy()/d.stature; z=v[:,2]; x=v[:,0];
        weight=np.exp(-((z-1.525)/.043)**2)*np.clip((1.59-z)/.035,0,1)
        v[:,0]*=1+i.jaw_taper*weight
        v[:,1]-=i.chin_depth*np.exp(-((z-1.503)/.025)**2-(x/.048)**2)*np.clip(-v[:,1]/.05,0,1)
        # Move both lips and the underlying face surface with the same smooth field.
        mouth=np.exp(-((z-1.531)/.016)**2)*np.clip(-v[:,1]/.045,0,1)
        v[:,2]+=i.smile*np.clip((x/.027)**2,0,1)*mouth
        m.vertices=v*d.stature

def hair_identity(parts,d,i):
    for k,m in parts.items():
        if not k.startswith(('hair_lock_','hair_back_','hair_side_','bang_')):continue
        n=8 if k.startswith('bang_') else 6
        v=m.vertices.copy()/d.stature
        if (len(v)-2)%n:continue
        rings=v[:-2].reshape(-1,n,3); centers=rings.mean(axis=1,keepdims=True); t=np.linspace(0,1,len(rings))
        # Thin, tapered ends; gentle directional sweep that starts below the roots.
        ring_delta=(rings-centers)*(1-i.hair_taper*t[:,None,None]**1.4)
        c=centers.copy(); phase=sum(ord(a) for a in k)%7*.5
        if k.startswith(('hair_back_','hair_side_')):
            c[:,0,0]+=i.hair_flow*np.sin(t*2.8*math.pi+phase)*t**1.8
            c[:,0,1]+=abs(i.hair_flow)*.45*t**1.5
            c[:,0,2]-=i.hair_extension*t**2
        elif k.startswith('bang_'):
            c[:,0,0]+=i.hair_flow*.18*np.sin(math.pi*t)*t
        else:c[:,0,0]+=i.hair_flow*.20*np.sin(math.pi*t)
        rings[:]=c+ring_delta;v[-2]=rings[0].mean(axis=0);v[-1]=rings[-1].mean(axis=0);m.vertices=v*d.stature

def recolor(m,c):m.visual.vertex_colors=np.tile(rgba(c),(len(m.vertices),1))
def local_add(parts,d,name,m):m.apply_scale(d.stature);parts[name]=m

def garment(parts,d,i):
    if i.wardrobe=='base':return
    def add(k,m):local_add(parts,d,k,m)
    def tube(k,p,w,h,c,n=8):add(k,v3.lock(p,w,h,c,n))
    def oval(k,center,scale,color,sub=1,rot=0):
        m=trimesh.creation.icosphere(subdivisions=sub,radius=1);m.apply_scale(scale);m.apply_transform(trimesh.transformations.rotation_matrix(rot,[0,1,0]));m.apply_translation(center);recolor(m,color);add(k,m)
    def box(k,center,extent,c):
        m=trimesh.creation.box(extents=extent);m.apply_translation(center);recolor(m,c);add(k,m)
    if i.wardrobe=='chalkel':
        cream='#e8d5b8';burg='#782e49';gold=d.trim;leather='#49302d'
        for k in list(parts):
            if k.startswith(('lapel_','shoulder_panel_','button_','embroidered_leaf_')) or k in ('overskirt','hem_trim','belt','buckle','buckle_inset'):del parts[k]
        for k in ('bodice','skirt','sleeve_L','sleeve_R'):recolor(parts[k],cream)
        # Waist cincher follows body profile; layered split overskirt panels.
        add('identity_corset',v4.band([(1.005,.149*d.waist_width,.112,.012),(1.065,.135*d.waist_width,.106,.011),(1.135,.143*d.waist_width,.110,.011),(1.185,.171*d.waist_width,.119,.012)],leather,40))
        for j,z in enumerate([1.025,1.073,1.123]):
            w=[.151,.140,.155][j]*d.waist_width;r=[.115,.110,.115][j]
            add(f'identity_belt_{j}',v4.band([(z-.013,w,r,.012),(z+.013,w,r,.012)],burg,32));box(f'identity_buckle_{j}',(.013,-r-.002,z),(.044,.014,.024),gold)
        for sign,side in [(-1,'L'),(1,'R')]:
            rows=[];n=28
            for z,w,r,opening in [(.20,.346,.226,.60),(.42,.316,.206,.47),(.65,.269,.18,.33),(.86,.218*d.hip_width,.158,.20),(1.02,.174*d.waist_width,.140,.08)]:
                rows.append([(sign*w*math.sin(a),.014-r*math.cos(a),z+.013*math.cos(a*4)) for a in np.linspace(opening,math.pi,n)])
            add('identity_skirt_panel_'+side,v4.panel(rows,burg,n))
            path=[row[0] for row in rows];tube('identity_skirt_edge_'+side,path,[.005]*len(path),[.004]*len(path),gold,6)
            for j in range(4):
                z=.30+j*.13; w=.33-.15*(z-.2); x=sign*(.17-.12*(z-.2)); y=.014-(.19-.08*(z-.2))*math.sqrt(max(.05,1-(x/w)**2))-.009
                pts=np.array([(x,y,z),(x+sign*.023,y+.001,z+.026),(x+sign*.013,y+.002,z+.055)]);support=parts['identity_skirt_panel_'+side];hit=depth_hits(pts*d.stature,support.triangles)/d.stature
                if np.isfinite(hit).all():
                    pts[:,1]=hit-.004;tube(f'identity_vine_{side}_{j}',pts,[.003,.005,.0015],[.002]*3,gold,6)
        # Ivory pleated collar and a small rose-colored gemstone.
        for j,z in enumerate([1.385,1.355,1.325]):
            w=.046+.014*j; p=[(x,-.098-.008*math.cos(x/w*math.pi),z-.012*(x/w)**2) for x in np.linspace(-w,w,13)]
            p=np.array(p); hit=depth_hits(p*d.stature,parts['bodice'].triangles)/d.stature
            if np.isfinite(hit).all():
                p[:,1]=hit-.005-.003*np.cos(p[:,0]/w*math.pi);tube(f'identity_jabot_{j}',p,[.006]*len(p),[.007]*len(p),'#f4e4cb',6)
        oval('identity_brooch_frame',(0,-.116,1.405),(.024,.009,.028),gold,2);oval('identity_brooch_gem',(0,-.124,1.405),(.016,.009,.020),'#bc4869',2)
        # White flower with individually shaped petals, located outside left temple.
        center=np.array([-.103,-.061,1.695]);center[0]*=d.face_width*d.head_scale
        for j in range(6):
            a=j*math.pi/3; p=center+np.array([math.sin(a)*.016,0,math.cos(a)*.016]);oval(f'identity_flower_petal_{j}',p,(.010,.005,.021),cream,2,a)
        oval('identity_flower_center',center+[0,-.006,0],(.010,.006,.010),gold,2)
        for j in range(2):
            a=-.8+j*1.6; p=center+np.array([-.012,0,.021+j*.012]);oval(f'identity_flower_leaf_{j}',p,(.006,.004,.017),gold,1,a)
    else:
        # Travel-specific diagonal satchel strap and rolled bag; no weapon props.
        for k in ('belt_pouch','pouch_flap'):parts.pop(k,None)
        path=[(-.126,-.077,1.388),(-.095,-.106,1.33),(-.025,-.114,1.22),(.051,-.092,1.13),(.112,-.091,1.055)]
        tube('identity_satchel_strap',path,[.014]*len(path),[.006]*len(path),'#694936',8)
        oval('identity_satchel_body',(.151,-.088,.952),(.075,.047,.087),'#79543d',2)
        oval('identity_satchel_flap',(.151,-.126,.987),(.079,.013,.044),'#946848',2)
        box('identity_satchel_clasp',(.151,-.143,.973),(.024,.009,.025),d.trim)
        for side,sgn in [('L',-1),('R',1)]:
            for j in range(3):
                x=sgn*(.084+.009*j); z=.89+j*.021
                tube(f'identity_mend_{side}_{j}',[(x,-.115,z),(x+.012,-.117,z+.012)],[.0018]*2,[.0016]*2,d.trim,6)

def generate(d,i):
    i.validate();parts,d,head,changes=harmony.generate(d)
    face_identity(parts,d,i);hair_identity(parts,d,i);garment(parts,d,i)
    return parts,d,head,changes

def inspect(parts,d,head,i):
    r=harmony.inspect(parts,d,head)
    # Re-run hair checks on the actual post-edit head; inherited source audit is not sufficient.
    head_parts={k:m.copy() for k,m in parts.items() if k=='face' or k.startswith(('hair_','bang_','eye_white','iris','pupil','upper_lid','lower_lid','glint','brow','ear','lip'))}
    for m in head_parts.values():
        m.apply_scale(1/d.stature);v=m.vertices.copy();v[:,:2]/=(.48*d.head_scale);v[:,2]=(v[:,2]-1.48)/(.48*d.head_scale)+1.4;m.vertices=v
    h=audit(head_parts,d)
    r['identity']={**asdict(i),'reference_matching':'manual translation of reference description; no image fitting','approval':False,'features':sorted(k for k in parts if k.startswith('identity_'))}
    r['post_identity_head_audit']=h
    extra=dict(parts)
    for k,m in parts.items():
        if k.startswith('identity_flower_'):extra['hair_ornament_'+k]=m
    r['hair_and_ornament_eye_visibility']=eye_audit(extra)
    if i.wardrobe=='chalkel':
        r['overlay_inside_underskirt_sample_counts']={}
        for k in ('identity_skirt_panel_L','identity_skirt_panel_R'):
            p=samples(parts[k],500);r['overlay_inside_underskirt_sample_counts'][k]={'inside':int(inside(p,parts['skirt']).sum()),'tested':len(p)}
    return r
