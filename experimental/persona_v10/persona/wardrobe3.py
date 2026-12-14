"""Curved native clothing patterns and coordinated trim; existing body and rig preserved."""
from dataclasses import dataclass,asdict
from pathlib import Path
import argparse,json,math
import numpy as np
from scipy.interpolate import PchipInterpolator
from . import wardrobe2 as w2, identity,v4,v3,motion,performance as p,release_v10 as rc,harmony
from .core import mesh,rgba
from .cinema_preview import render

@dataclass(frozen=True)
class Pattern:
    style:str='court'
    primary:str='#72364e'
    secondary:str='#e6cfaa'
    lining:str='#4d293d'
    trim:str='#cfa96b'
    material:str='silk'
    neckline:str='scoop'
    sleeve:str='gathered'
    detail:int=3
    def validate(self):
        if self.style not in ('court','herbalist','ember','traveler'):raise ValueError('style')
        if self.neckline not in ('scoop','square','high','v'):raise ValueError('neckline')
        if self.sleeve not in ('gathered','rolled','tailored'):raise ValueError('sleeve')
        w2.Pattern('herbalist',self.primary,self.secondary,self.lining,self.trim,self.material,self.detail).validate()
        return self

class Surface:
    def __init__(self,rows,fold=0.,clearance=0.):
        self.rows=np.asarray(rows,float);self.interp=PchipInterpolator(self.rows[:,0],self.rows[:,1:],axis=0)
        self.bottom,self.top=self.rows[[0,-1],0];self.fold=fold;self.clearance=clearance
    def xyz(self,z,a,offset=0):
        z,a=np.broadcast_arrays(z,a);w,r,y=np.moveaxis(self.interp(z),-1,0)
        t=np.clip((self.top-z)/(self.top-self.bottom),0,1)
        f=self.fold*t**1.4*(.70*np.cos(10*a+1.4*t)+.30*np.cos(17*a-2*t))
        return np.stack(((w+self.clearance+f+offset)*np.sin(a),y-(r+self.clearance+f+offset)*np.cos(a),z),-1)
    def section(self,bottom,top,lo,hi,color,nz=24,na=60,offset=0,closed=False):
        a=np.linspace(lo,hi,na,endpoint=not closed);u=np.linspace(0,1,nz)[:,None]
        low=bottom(a) if callable(bottom) else np.full_like(a,bottom);high=top(a) if callable(top) else np.full_like(a,top)
        z=low+u*(high-low);a=np.broadcast_to(a,z.shape);v=self.xyz(z,a,offset);faces=[]
        for j in range(nz-1):
            for i in range(na if closed else na-1):
                k=j*na+i;l=j*na+(i+1)%na;faces.extend([(k,l,l+na),(k,l+na,k+na)])
        m=mesh(v.reshape(-1,3),faces,color);t=(self.top-z)/(self.top-self.bottom)
        pigment=1-.075*(.5+.5*np.cos(10*a+1.4*t))*t
        cols=np.tile(rgba(color),(len(m.vertices),1));cols[:,:3]=np.rint(cols[:,:3]*pigment.reshape(-1,1)).astype(np.uint8);m.visual.vertex_colors=cols;return m
    def band(self,z,a,color,width=.005,offset=.004):
        z,a=np.broadcast_arrays(z,a);return v4.panel(np.stack([self.xyz(z-width,a,offset),self.xyz(z+width,a,offset)],axis=1),color,2)
    def edge(self,z,a,color,width=.018,offset=.004):
        z,a=np.broadcast_arrays(z,a);return v4.panel(np.stack([self.xyz(z,a-width,offset),self.xyz(z,a+width,offset)],axis=1),color,2)

def neckline(a,kind):
    front=np.maximum(np.cos(a),0);depth={'high':.015,'scoop':.078,'square':.065,'v':.085}[kind]
    curve={'high':front,'scoop':front**2,'square':np.clip(front*1.35,0,1)**5,'v':front**4}[kind]
    return 1.445-depth*curve

def sleeves(d,spec,side):
    sign=-1 if side=='L' else 1;sw=d.shoulder_width;wz=1.36-.44*d.limb_length
    points=np.array([(sign*.141*sw,.012,1.35),(sign*.215*sw,.014,1.30),(sign*.235*sw,.014,1.25),(sign*.285*sw,.01,1.14),(sign*.325*sw,-.008,(1.14+wz)/2),(sign*.352*sw,-.014,wz)])
    t=np.linspace(0,1,6);c=PchipInterpolator(t,points,axis=0);r=PchipInterpolator(t,[.049,.067,.058,.045,.039,.027]);end=.69 if spec.sleeve=='rolled' else .995
    u=np.linspace(0,end,16);rad=r(u)+(.015 if spec.sleeve=='gathered' else .004)*np.exp(-((u-.26)/.16)**2)+.003*np.sin(8*np.pi*u)*np.sin(np.pi*u)**2
    result={'sleeve_'+side:v3.lock(c(u),rad,rad*.89,spec.secondary,20)}
    q=np.linspace(end-.055,min(1,end+.012),6);rad=r(q)+.005;result['sleeve_cuff_'+side]=v3.lock(c(q),rad,rad*.95,spec.primary,20)
    if spec.sleeve=='rolled':
        q=np.linspace(end-.014,1,12);rad=PchipInterpolator(t,[.043,.056,.050,.038,.032,.024])(q);result['sleeve_skin_'+side]=v3.lock(c(q),rad,rad*.88,d.skin,20)
    return result

def wardrobe(parts,d,spec):
    spec.validate();family={'court':'herbalist','herbalist':'herbalist','ember':'split_coat','traveler':'traveler'}[spec.style]
    out=w2.wardrobe(parts,d,w2.Pattern(family,spec.primary,spec.secondary,spec.lining,spec.trim,spec.material,spec.detail));S=d.stature
    for k in list(out):
        if k.startswith(('bodice','skirt','overskirt','apron','hem_trim','identity_skirt','identity_vine','sleeve_','cuff_')) or k in ('belt','buckle','buckle_inset','cape'):del out[k]
    def add(k,m):m.apply_scale(S);out[k]=m
    def cord(k,pts,col,r=.0025):add(k,v4.tube(pts,[r]*len(pts),[r]*len(pts),col,8))
    upper=np.asarray(v4.body_rows(d));upper[:,1:3]+=.018;torso=Surface(upper,clearance=.003);a=np.linspace(-math.pi,math.pi,100)
    add('bodice_under',torso.section(.90,1.445,-math.pi,math.pi,spec.secondary,closed=True))
    add('bodice',torso.section(.945,lambda a:neckline(a,spec.neckline),-math.pi,math.pi,spec.primary,offset=.012,closed=True))
    add('bodice_neck_trim',torso.band(neckline(a,spec.neckline)-.009,a,spec.trim,.004,.016))
    add('bodice_inset',torso.section(1.06,lambda a:neckline(a,spec.neckline)-.015,-.27,.27,spec.lining,nz=20,na=20,offset=.017))
    for sign in (-1,1):
        zz=np.linspace(1.065,1.34,28);aa=sign*(.49+.09*np.sin((zz-1.06)*10));add('bodice_seam_'+str(sign),torso.edge(zz,aa,spec.trim,.018,.018))
    for j,z in enumerate(np.linspace(1.105,1.29,5+spec.detail)):
        aa=np.linspace(-.19,.19,13);zz=z+.013*np.sin(aa*8)*(1 if j%2 else -1);cord('bodice_lace_'+str(j),torso.xyz(zz,aa,.022),spec.trim)
    belt=Surface(upper,clearance=.026);add('belt',belt.section(1.007,1.06,-math.pi,math.pi,spec.lining,nz=6,closed=True));add('belt_trim',belt.band(np.full_like(a,1.052),a,spec.trim,.003,.004))
    for side in ('L','R'):
        for k,m in sleeves(d,spec,side).items():add(k,m)
    dress=spec.style in ('court','herbalist');hem={'court':.105,'herbalist':.22,'ember':.34,'traveler':.58}[spec.style]
    if dress:
        width=.38 if spec.style=='court' else .295
        rows=[(hem,width,width*.65,.015),(.35,width*.92,width*.61,.015),(.58,.275 if spec.style=='court' else .235,.173,.015),(.79,.237*d.hip_width,.151,.015),(.95,.18*d.hip_width,.12,.014),(1.045,.151*d.waist_width,.112,.012)]
        inner=Surface(rows,fold=.017 if spec.style=='court' else .012);add('skirt',inner.section(hem,1.045,-math.pi,math.pi,spec.secondary,nz=30,na=72,closed=True));add('hem_trim',inner.band(np.full_like(a,hem+.025),a,spec.trim,.005,.004));outer=Surface(rows,inner.fold,.028)
    else:
        rows=[(hem,.36 if spec.style=='ember' else .285,.23,.015),(.70,.275,.194,.015),(.87,.239*d.hip_width,.16,.014),(.95,.194*d.hip_width,.143,.014),(1.045,.157*d.waist_width,.123,.012)];outer=Surface(rows,.012)
    for side,sign in [('L',1),('R',-1)]:
        lo,hi=(.50,math.pi) if sign>0 else (-math.pi,-.50)
        bottom=lambda aa:hem+.075+.035*np.cos(aa)**2+.025*np.sin(aa)
        add('identity_skirt_panel_'+side,outer.section(bottom,1.04,lo,hi,spec.primary,nz=26,na=36))
        aa=np.linspace(lo,hi,60);add('identity_skirt_hem_'+side,outer.band(bottom(aa)+.012,aa,spec.trim,.005,.005))
        zz=np.linspace(float(bottom(np.array([sign*.5]))[0])+.01,1.032,40);add('identity_skirt_edge_'+side,outer.edge(zz,np.full_like(zz,sign*.5),spec.trim,.022,.005))
        for j,z in enumerate(np.linspace(hem+.19,.90,5+spec.detail)):
            t=np.linspace(0,1,24);aa=sign*(.68+.15*t+.055*np.sin(2*np.pi*t));zz=z+.055*t;cord('identity_vine_'+side+str(j),outer.xyz(zz,aa,.008),spec.trim,.0023)
            t=np.linspace(0,2*np.pi,22);aa=sign*(.78+.040*np.sin(t)+.025*np.cos(t));zz=z+.035+.022*np.cos(t);cord('identity_vine_leaf_'+side+str(j),outer.xyz(zz,aa,.009),spec.trim,.0019)
    if spec.style=='herbalist':
        apron=Surface(rows,inner.fold,.050);bottom=lambda aa:.38+.018*np.cos(aa*3);aa=np.linspace(-.63,.63,60)
        add('apron',apron.section(bottom,1.038,-.63,.63,spec.secondary,nz=24,na=32));add('apron_hem',apron.band(bottom(aa)+.015,aa,spec.trim,.005,.004))
        for j,aa in enumerate(np.linspace(-.5,.5,9)):
            t=np.linspace(0,2*math.pi,24);cord('apron_flower_'+str(j),apron.xyz(.47+.023*np.cos(t),aa+.04*np.sin(t),.006),spec.primary,.002)
        out.pop('cape',None)
    # Back-draped short cloak: no sleeve-crossing side panels.
    if spec.style in ('ember','traveler'):
        q=np.linspace(0,1,20)[:,None];a=np.linspace(-1,1,40)[None,:];x=np.broadcast_to(a*(.10+.13*q),(20,40));y=np.broadcast_to(.085+.09*q+.035*(1-a*a),(20,40));z=1.39-.43*q+.045*a*a+(.04*q*a if spec.style=='traveler' else 0);z=np.broadcast_to(z,(20,40));cape=v4.panel(np.stack((x,y,z),-1),spec.primary,40);vc=np.tile(rgba(spec.primary),(len(cape.vertices),1));vc[-40:]=rgba(spec.trim);cape.visual.vertex_colors=vc;add('cape',cape)
    return out

def build(character,spec,out):
    d,i=identity.load(json.loads(Path(character).read_text()));base,d,_,_=identity.generate(d,i);parts=wardrobe(base,d,spec);b,w,t=rc.bind(parts,d)
    report=w2.check(parts,d,b,w,t,w2.Pattern(material=spec.material));report['pattern']=asdict(spec)
    report['identity_preserved']=all(np.array_equal(m.vertices,parts[k].vertices) for k,m in base.items() if k in parts and k.startswith(('face','iris','pupil','hair','bang','body_core','neck')))
    raw=rc.append_performance(p.export(parts,d,b,w,t,spec.material),rc.DEMO,1.8);g=motion.GLB(raw)
    for node in g.g['nodes']:
        if node.get('name','').startswith('sleeve_skin_'):
            for prim in g.g['meshes'][node['mesh']]['primitives']:prim['material']=0
    raw=g.finish();report['clips']=len(g.g['animations']);report['sha256']=rc.digest(raw)
    out=Path(out);out.mkdir(parents=True,exist_ok=True);(out/'character.glb').write_bytes(raw);(out/'report.json').write_text(json.dumps(report,indent=2))
    from PIL import Image,ImageDraw
    lighting={**harmony.PROFILE['preview'],'shadow_floor':.67,'direction':[-.48,-.72,.55],'fabric_gloss':{'silk':1.8,'linen':.6,'wool':.4,'leather':.9}[spec.material]}
    im=Image.new('RGB',(1080,570),'#2d313c');draw=ImageDraw.Draw(im)
    for idx,(ang,name) in enumerate([(0,'FRONT'),(42,'THREE-QUARTER'),(180,'BACK')]):
        im.paste(render(parts,ang,360,frame=(2.02*d.stature,.89*d.stature),lighting=lighting),(360*idx,0));draw.text((360*idx+10,363),name,fill='white')
        im.paste(render(parts,ang,230,frame=(.91*d.stature,1.13*d.stature),lighting=lighting).resize((190,190)),(360*idx+85,380))
    im.save(out/'inspection.jpg',quality=93);return report

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--character',required=True);ap.add_argument('--pattern',required=True);ap.add_argument('--out',required=True);a=ap.parse_args();print(json.dumps(build(a.character,Pattern(**json.loads(Path(a.pattern).read_text())),a.out),indent=2))
if __name__=='__main__':main()
