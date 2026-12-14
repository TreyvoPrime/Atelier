"""V5 anime look development on the V4 native full-body generator.
Color detail is exported as real mesh vertex colors, not baked camera lighting.
"""
from dataclasses import dataclass, fields, replace
import math
import numpy as np
from . import v4, sculpt as s
from .core import rgba
from .audit import eye_audit

@dataclass(frozen=True)
class Design(v4.Design):
    schema: int=5
    eye_openness: float=.86
    eye_tilt: float=.12
    iris_detail: float=.85
    iris_secondary: str='#b4efff'
    hair_highlight: str='#79628d'
    hair_sheen: float=.6
    blush: float=.35
    costume_detail: float=.65
    def validate(self):
        v4.Design(**{**{f.name:getattr(self,f.name) for f in fields(v4.Design)},'schema':4}).validate()
        if self.schema!=5: raise ValueError('schema')
        for k,lo,hi in [('eye_openness',.65,1.4),('eye_tilt',-.20,.25),('iris_detail',0,1),('hair_sheen',0,1),('blush',0,1),('costume_detail',0,1)]:
            n=getattr(self,k)
            if isinstance(n,bool) or not isinstance(n,(float,int)) or not math.isfinite(n) or not lo<=n<=hi:raise ValueError(k)
        for k in ('iris_secondary','hair_highlight'):
            val=getattr(self,k)
            if not isinstance(val,str) or len(val)!=7 or val[0]!='#':raise ValueError(k)
            rgba(val)
        return self

def rgb(c):return np.array(rgba(c)[:3],float)
def paint(m,c):
    m.visual.vertex_colors=np.column_stack((np.clip(c,0,255).astype(np.uint8),np.full(len(m.vertices),255,np.uint8)))

def mix(a,b,t):return a+(b-a)*np.asarray(t)[...,None]

def anime_eyes(d):
    out={}
    for sign,side in [(-1,'L'),(1,'R')]:
        x=sign*.096*d.eye_spacing;z=1.647;size=d.eye_scale;rx=.061*size;rz=.030*size*d.eye_openness;tilt=sign*d.eye_tilt
        def orb(xx,zz):
            u=(xx-x)/rx;v=(zz-z-tilt*(xx-x))/rz
            return s.front(xx,zz,d)-.004-.008*max(0,1-u*u-v*v)
        white=s.disc(x,z,rx,rz,orb,'#fff4ec',40,5,True,tilt)
        v=(white.vertices[:,2]-z)/rz;paint(white,mix(rgb('#f1e9e5'),rgb('#b4aec7'),np.clip(v,0,1)*.30));out['eye_white_'+side]=white
        irx=min(.026*size,rz*.96);irz=rz*.91
        # The iris follows the eye curvature and stays inside the aperture.
        out['iris_ring_'+side]=s.disc(x,z,irx,irz,lambda xx,zz:orb(xx,zz)-.0015,s.tone(d.iris,.38),36,3)
        iris=s.disc(x,z,irx*.88,irz*.92,lambda xx,zz:orb(xx,zz)-.003,d.iris,48,7)
        xx=(iris.vertices[:,0]-x)/(irx*.88);zz=(iris.vertices[:,2]-z)/(irz*.92);rad=np.hypot(xx,zz);a=np.arctan2(zz,xx)
        # Painted radial fibers, darker upper iris, luminous lower iris and inner ring.
        fibers=(.5+.5*np.sin(19*a+rad*7))*(.5+.5*np.cos(11*a-rad*4));bright=np.clip(.30-.28*zz+.19*fibers*d.iris_detail+.12*np.exp(-((rad-.58)/.15)**2),0,.78)
        col=mix(rgb(d.iris)*(.60+.4*np.clip(-zz,0,1))[:,None],rgb(d.iris_secondary),bright);col*= (1-.27*np.clip((rad-.83)/.17,0,1))[:,None];paint(iris,col);out['iris_'+side]=iris
        out['pupil_'+side]=s.disc(x,z+.001,irx*.42,irz*.52,lambda xx,zz:orb(xx,zz)-.0048,'#17172a',28,3)
        for j,(dx,dz,wx,wz) in enumerate([(-irx*.30/size,irz*.34/size,irx*.19/size,irz*.20/size),(irx*.34/size,-irz*.34/size,irx*.085/size,irz*.09/size)]):
            out[f'glint_{side}_{j}']=s.disc(x+dx*size,z+dz*size,wx*size,wz*size,lambda xx,zz:orb(xx,zz)-.007,'#fffaff',20,2)
        # A pronounced tapered upper lash, delicate lower lash and shaped brows.
        for upper in (True,False):
            t=np.linspace(0,math.pi,25);pts=[];ws=[]
            for q in t:
                u=rx*math.cos(q);h=(1 if upper else -1)*rz*math.sin(q)**1.38;px=x+u;pz=z+h+tilt*u
                pts.append((px,s.front(px,pz,d)-.007,pz));outer=(1+sign*math.cos(q))/2
                ws.append((.0012+.0030*math.sin(q)**.55+.0012*outer) if upper else (.0006+.0008*math.sin(q)))
            out[('upper_lid_' if upper else 'lower_lid_')+side]=s.tube(pts,ws,[w*.57 for w in ws], '#382b3a' if upper else s.tone(d.skin,.83),8)
        pts=[];ws=[]
        for u in np.linspace(-1,1,17):
            px=x+u*.056;pz=z+rz+.014+.007*(1-u*u)+tilt*u*.056
            pts.append((px,s.front(px,pz,d)-.005,pz));ws.append(.0012+.0035*(1-u*u))
        out['brow_'+side]=s.tube(pts,ws,[.0025]*len(pts),s.tone(d.hair,.73),6)
    return out

def transform_head(parts,d):
    for m in parts.values():
        v=m.vertices.copy();z=v[:,2];fade=np.clip((z-1.29)/.16,0,1);v[:,0]*=1+(d.face_width-1)*fade;v[:,2]+=(z-1.40)*(d.face_length-1)*fade
        v[:,:2]*=.48*d.head_scale;v[:,2]=1.48+(v[:,2]-1.4)*.48*d.head_scale;m.vertices=v*d.stature
    return parts

def palette(parts,d):
    for k,m in parts.items():
        if k.startswith(('eye_white','iris','pupil','glint','upper_lid','lower_lid','brow')):continue
        v=m.vertices/d.stature;col=np.asarray(m.visual.vertex_colors[:,:3],float);x,y,z=v.T
        if k.startswith(('hair_','bang_')):
            # Narrow, curved ribbon of pigment following each lock's existing geometry.
            n=8 if k.startswith('bang_') else (48 if k=='hair_base' else 6)
            if k!='hair_base' and (len(v)-2)%n==0:
                count=(len(v)-2)//n;t=np.repeat(np.linspace(0,1,count),n);q=np.tile(np.linspace(0,2*np.pi,n,endpoint=False),count)
                band=np.exp(-((t-.35-.07*np.cos(q))/.15)**2)*(.28+.72*np.maximum(0,np.cos(q-.7)))
                t=np.r_[t,0,1];band=np.r_[band,0,0];col=mix(col,rgb(d.hair_highlight),band*d.hair_sheen*.82);col=mix(col,rgb(d.hair)*.69,np.clip((t-.68)*1.8,0,.44))
            else:
                band=np.exp(-((z-1.72)/.043)**2)*.15*d.hair_sheen;col=mix(col,rgb(d.hair_highlight),band)
        elif k=='face':
            # subtle stylized pigment, independent of lighting and only on the front
            xx=np.abs(x)/(.48*d.head_scale*d.face_width);zz=(z-1.48)/(.48*d.head_scale*d.face_length)+1.4
            cheeks=np.exp(-((xx-.145)/.061)**2-((zz-1.59)/.036)**2)*np.clip((-y+.015)/.06,0,1)
            col=mix(col,rgb('#e07b83'),cheeks*d.blush*.52)
        elif k.startswith(('bodice','skirt','overskirt','coat_skirt','cape','sleeve','apron','shoulder_panel')):
            # low-frequency woven color variation and ornamental border pigment.
            lo,hi=m.bounds[:,2]/d.stature;t=(z-lo)/max(hi-lo,.001)
            border=np.exp(-((t-.055)/.038)**2) if k in ('skirt','overskirt','coat_skirt','cape','apron') else np.zeros_like(t)
            col=mix(col,rgb(d.accent),(.05+.09*np.sin(x*29+z*8)**2)*d.costume_detail);col=mix(col,rgb(d.trim),border*d.costume_detail*.65)
        paint(m,col)

def generate(d):
    d.validate();base=v4.Design(**{**{f.name:getattr(d,f.name) for f in fields(v4.Design)},'schema':4});parts,head=v4.generate(base)
    # Preserve V4 anatomy and wardrobe; replace only the eye assembly.
    parts={k:m for k,m in parts.items() if not k.startswith(('eye_white','iris','pupil','glint','upper_lid','lower_lid','brow'))}
    parts.update(transform_head(anime_eyes(d),d));palette(parts,d)
    return parts,head

def inspect(parts,d,head):
    r=v4.inspect(parts,d,head);vis=eye_audit(parts);r['v5_eye_visibility']=vis
    r['eye_issues']=[a for a in vis if a['visible_samples']<10 or a['blocked_fraction']>.05]
    r['vertex_color_components']=sum(len(np.unique(m.visual.vertex_colors,axis=0))>1 for m in parts.values());r['artistic_approval']=False
    return r
