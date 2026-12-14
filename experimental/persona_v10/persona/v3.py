"""Persona Sculpt V3: editable hair styles, swept lock geometry, wardrobe and audit."""
from dataclasses import dataclass, fields, replace
import math
import numpy as np
from scipy.interpolate import PchipInterpolator
from . import sculpt as s
from .core import loft, rgba, scene

@dataclass(frozen=True)
class Design(s.Design):
    schema: int = 3
    id: str = 'traveler-short'
    presentation: str = 'male'
    hairstyle: str = 'short_sweep'
    setting: str = 'lakstin'
    hair_detail: float = 1.0
    face_length: float = 1.04
    face_width: float = .97
    shoulder_width: float = 1.06
    trim: str = '#a58a5c'
    def validate(self):
        s.Design(**{**{f.name:getattr(self,f.name) for f in fields(s.Design)},'schema':2}).validate()
        if self.schema!=3 or self.presentation not in ('male','female','neutral'): raise ValueError('schema/presentation')
        if self.hairstyle not in ('short_sweep','long_layered','short_crop','medium_part'): raise ValueError('hairstyle')
        if self.setting not in ('lakstin','radawn','court'): raise ValueError('setting')
        for k,lo,hi in [('hair_detail',.8,1.2),('face_length',.91,1.1),('face_width',.92,1.09),('shoulder_width',.85,1.12)]:
            v=getattr(self,k)
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi: raise ValueError(k)
        return self

# Styles are independent of presentation. Geometry is designed by paths, with
# noncircular tapered cross sections and continuous transported frames.
def lock(points, widths, depths, color, n=8):
    p=np.array(points,float); widths=np.array(widths); depths=np.array(depths)
    rings=[]; prev=None
    for i,o in enumerate(p):
        t=p[min(i+1,len(p)-1)]-p[max(i-1,0)]; t/=np.linalg.norm(t)
        a=np.cross(t,[0,-1,0]) if prev is None else prev-t*np.dot(prev,t)
        if np.linalg.norm(a)<1e-7:a=np.cross(t,[1,0,0])
        a/=np.linalg.norm(a);prev=a; b=np.cross(a,t)
        rings.append([o+a*widths[i]*math.cos(q)+b*depths[i]*math.sin(q) for q in np.linspace(0,2*math.pi,n,endpoint=False)])
    return loft(rings,n,color)

def curve_lock(controls, widths, depths, color, steps=13, sides=6):
    t=np.linspace(0,1,len(controls));u=np.linspace(0,1,steps)
    p=PchipInterpolator(t,controls,axis=0)(u); w=PchipInterpolator(t,widths)(u); h=PchipInterpolator(t,depths)(u)
    return lock(p,w,h,color,sides)

def scalp_cap(d,out):
    n=48;rings=[]
    for j in range(12):
        a=j/11; ring=[]
        for t in np.linspace(-math.pi,math.pi,n,endpoint=False):
            bottom=1.575+.215*max(0,math.cos(t))-.025*max(0,-math.cos(t))+.012*math.sin(t)*d.hair_sweep
            z=bottom+(1.925-bottom)*a
            off=d.hair_volume*(.015+.017*math.sin(math.pi*a/2)+.0025*math.cos(11*t+3*a))
            ring.append(s.scalp(t,z,d,off))
        rings.append(ring)
    m=loft(rings,n,s.tone(d.hair,.89)); m.update_faces((np.arange(len(m.faces))<len(m.faces)-2*n)|(np.arange(len(m.faces))>=len(m.faces)-n));m.remove_unreferenced_vertices();out['hair_base']=m

def sculpt_hair(d,out):
    scalp_cap(d,out)
    style=d.hairstyle; long=style=='long_layered'; medium=style=='medium_part'; crop=style=='short_crop'
    # Crown and side locks follow the skull, rather than radiating straight up.
    for i,t in enumerate(np.linspace(-math.pi,math.pi,14,endpoint=False)):
        if abs(t)<.65:continue
        end=1.585+.125*max(0,math.cos(t)) + (.045 if crop else 0)
        pts=[]; ws=[];ds=[]
        for j in range(11):
            a=j/10;tt=t+.45*d.hair_sweep*(1-a)+.12*math.sin(math.pi*a)
            z=1.913+(end-1.913)*a
            cen=s.scalp(tt,z,d,(.029+.012*math.sin(math.pi*a))*d.hair_volume)
            pts.append(cen);ws.append((.012+.040*math.sin(math.pi*(.07+.90*a)))*(1-.94*a**5)*d.hair_detail);ds.append((.006+.013*math.sin(math.pi*a))*(1-.84*a**5))
        out[f'hair_lock_{i:02d}']=lock(pts,ws,ds,s.tone(d.hair,.99+.05*(i%3)),6)
    # Parted fringe with guarded tips; no strands cross the pupils by design.
    specs=[(-.153,-.207,1.68,.043),(-.112,-.17,1.743,.048),(-.060,-.098,1.77,.051),(-.012,.049,1.774,.05),(.04,.12,1.752,.049),(.091,.17,1.723,.043),(.139,.214,1.674,.039)]
    if long or medium:
        specs=[(-.028,-.178,1.69,.043),(-.090,-.222,1.66,.042),(-.125,-.225,1.645,.038),(.035,.14,1.735,.043),(.093,.205,1.70,.043),(.132,.224,1.65,.04)]
    if crop:specs=[(x0,x1*.83,min(1.82,end+.055),w*.83) for x0,x1,end,w in specs]
    for i,(x0,x1,end,width) in enumerate(specs):
        pts=[];ws=[];ds=[]
        for j in range(12):
            a=j/11; root=1.895-.040*abs(x0)/.15;z=root+(end-root)*a
            xx=x0+(x1-x0)*a+.022*d.hair_sweep*math.sin(math.pi*a);w,_,_=s.profile(z,d);xx=float(np.clip(xx,-w*.97,w*.97));y=s.front(xx,z,d)-(.031+.013*math.sin(math.pi*a))*d.hair_volume
            pts.append((xx,y,z+.009));ws.append(width*(.48+.52*math.sin(math.pi*a))*(1-.97*a**4)*(.81 if i in (1,4) else .91));ds.append((.009+.013*math.sin(math.pi*a))*(1-.9*a**4))
        out[f'bang_{i:02d}']=lock(pts,ws,ds,s.tone(d.hair,1.04+.07*(i%3)),8)
    if long or medium:
        # Back curtain deliberately sits behind neck and clothing. Long side locks
        # curve backward over the shoulder, not through the eye or ear.
        for i,t in enumerate(np.linspace(math.pi*.52,math.pi*1.48,11)):
            sign=1 if math.sin(t)>=0 else -1
            start=s.scalp(t,1.80,d,.043*d.hair_volume);mid=s.scalp(t,1.59,d,.045*d.hair_volume)
            x=float(.25*math.sin(t)); endz=(.99+.09*abs(math.sin(t))+.045*math.cos(i*2)) if long else 1.42+.025*math.cos(i*2)
            if long:
                controls=[start,mid,(x*1.10,.215+.035*abs(math.cos(t)),1.40),(x*1.27,.224+.055*abs(math.cos(t)),1.23),(x*1.36,.237+.055*abs(math.cos(t)),endz)]
                ws=[.021,.037,.040,.038,.003];ds=[.013,.018,.020,.017,.002]
            else:
                controls=[start,mid,(x*1.03,.18+.045*abs(math.cos(t)),1.52),(x*1.05,.18+.048*abs(math.cos(t)),endz)];ws=[.018,.040,.037,.002];ds=[.012,.020,.015,.002]
            out[f'hair_back_{i:02d}']=curve_lock(controls,ws,ds,s.tone(d.hair,.95+.075*(i%4)),15)
        if long:
            for sign,side in [(-1,'L'),(1,'R')]:
                # Side tendrils curve behind ears, then outside shoulder silhouette.
                for i in range(2):
                    pts=[(sign*(.226+.018*i),.060+.027*i,1.80),(sign*(.251+.016*i),.065+.033*i,1.62),(sign*(.262+.025*i),.115+.025*i,1.43),(sign*(.335+.03*i),.19+.018*i,1.24),(sign*(.354+.02*i),.181+.028*i,1.075+.055*i)]
                    out[f'hair_side_{side}_{i}']=curve_lock(pts,[.018,.031,.034,.029,.002],[.012,.015,.019,.014,.002],s.tone(d.hair,1.03+i*.07),16)

def face_mesh(d):
    n=52; rings=[]
    for z in np.linspace(1.40,1.925,35):
        w,r,c=s.profile(z,d);ring=[]
        for t in np.linspace(0,2*math.pi,n,endpoint=False):
            x=w*math.sin(t);y=c-r*math.cos(t)
            if math.cos(t)>0:y+=(s.front(x,z,d)-y)*min(1,math.cos(t)*4)
            ring.append((x,y,z))
        rings.append(ring)
    return loft(rings,n,d.skin)

def generate(d):
    d.validate(); base=s.Design(**{**{f.name:getattr(d,f.name) for f in fields(s.Design)},'schema':2});out=s.generate(base)
    out={k:m for k,m in out.items() if not k.startswith(('hair_','bang_'))};out['face']=face_mesh(d);sculpt_hair(d,out)
    # Apply consistent head sculpt proportions to every head component, preserving
    # the relative eye/hair/ear alignment. Below the chin use a smooth fade.
    for k,m in out.items():
        v=m.vertices.copy();z=v[:,2]
        if k=='face' or k.startswith(('ear','eye','iris','pupil','glint','upper_lid','lower_lid','brow','lip','hair_','bang_')):
            fade=np.clip((z-1.29)/.16,0,1);v[:,0]*=1+(d.face_width-1)*fade;v[:,2]+=(z-1.40)*(d.face_length-1)*fade
        else:
            fade=np.clip((1.36-z)/.13,0,1);v[:,0]*=1+(d.shoulder_width-1)*fade
        m.vertices=v
    # Additional environmental wardrobe details. Keep palette adjustable and local.
    if d.setting=='court':
        for sign,side in [(-1,'L'),(1,'R')]:
            pts=[(sign*x*d.shoulder_width,y,z) for x,y,z in [(0.23,-.088,1.252),(.26,-.101,1.236),(.29,-.086,1.222)]]
            out['court_braid_'+side]=lock(pts,[.009,.011,.009],[.004]*3,d.trim,6)
    elif d.setting=='lakstin':
        for i in range(3):
            x=(-.17+.012*i)*d.shoulder_width
            out[f'mend_{i}']=lock([(x,-.124,1.082),(x+.009,-.129,1.091),(x+.014,-.123,1.10)],[.0018]*3,[.0018]*3,d.trim,6)
    return out
