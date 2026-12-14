"""Persona Sculpt V2: parametric sculpt surfaces, volumetric locks, clothing modules."""
from dataclasses import dataclass, fields, asdict
import math
import numpy as np
from scipy.interpolate import PchipInterpolator
from .core import Design as V1, mesh, loft, ellipse_loft, rgba, scene

@dataclass(frozen=True)
class Design(V1):
    schema: int = 2
    id: str = 'persona-sculpt-study'
    jaw: float = .94
    eye_scale: float = .93
    eye_spacing: float = .96
    nose: float = 1.03
    cheek: float = 1.0
    socket: float = 1.0
    chin: float = 1.0
    lip: float = 1.0
    brow: float = 1.0
    hair_volume: float = .88
    hair_length: float = 1.0
    hair_sweep: float = .65
    trim: str = '#ba9864'
    scarf: str = '#743c49'
    costume: str = 'travel'
    accessory: str = 'brooch'
    earring: bool = False
    def validate(self):
        V1(**{**{f.name:getattr(self,f.name) for f in fields(V1)},'schema':1}).validate()
        if self.schema != 2: raise ValueError('schema')
        for key,lo,hi in [('cheek',.5,1.5),('socket',.5,1.4),('chin',.75,1.25),('lip',.65,1.3),('brow',.7,1.3),('hair_volume',.7,1.3),('hair_length',.75,1.2)]:
            v=getattr(self,key)
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi: raise ValueError(key)
        for key in ('trim','scarf'):
            v=getattr(self,key)
            if not isinstance(v,str) or len(v)!=7 or v[0]!='#': raise ValueError(key)
            int(v[1:],16)
        if not isinstance(self.earring,bool): raise ValueError('earring')
        if self.costume not in ('travel','formal','plain') or self.accessory not in ('brooch','buttons','none'): raise ValueError('costume/accessory')
        return self

P=np.array([[1.40,.027,.037,-.018],[1.425,.095,.078,-.018],[1.48,.164,.119,-.003],[1.55,.205,.143,.009],[1.62,.225,.158,.018],[1.70,.228,.167,.023],[1.78,.217,.161,.032],[1.85,.174,.139,.039],[1.90,.104,.090,.039],[1.925,.024,.027,.039]])
CURVE=PchipInterpolator(P[:,0],P[:,1:],axis=0)
def profile(z,d):
    w,r,c=CURVE(np.clip(z,1.40,1.925)); w*=1+(d.jaw-1)*np.clip((1.66-z)/.22,0,1);return w,r,c

def front(x,z,d):
    w,r,c=profile(z,d);b=c-r*np.sqrt(np.maximum(0,1-(x/w)**2));a=abs(x)
    g=lambda u,v,s,t: math.exp(-((a-u)/s)**2-((z-v)/t)**2)
    # Form, not texture: inward orbit, outward cheek, brow, chin and nose planes.
    return b + .018*d.socket*g(.097,1.646,.075,.047) - .019*d.cheek*g(.147,1.575,.065,.046) - .009*d.brow*g(.097,1.707,.071,.023) - d.nose*(.027*g(0,1.625,.035,.060)+.045*g(0,1.575,.028,.023)+.014*g(.029,1.566,.018,.018)) - .014*g(0,1.512,.078,.035) - .011*d.chin*g(0,1.447,.065,.025)

def face_mesh(d):
    n=60;rings=[]
    for z in np.linspace(1.40,1.925,39):
        w,r,c=profile(z,d);ring=[]
        for t in np.linspace(0,2*math.pi,n,endpoint=False):
            x=w*math.sin(t); y=c-r*math.cos(t)
            if math.cos(t)>0:
                # smoothly blend to side plane to avoid seams
                a=min(1,math.cos(t)*4);y=y+(front(x,z,d)-y)*a
            ring.append((x,y,z))
        rings.append(ring)
    return loft(rings,n,d.skin)

def disc(x,z,rx,rz,surface,color,n=32,nr=4,almond=False,tilt=0):
    v=[(x,surface(x,z),z)];f=[]
    for k in range(1,nr+1):
        a=k/nr
        for t in np.linspace(0,2*math.pi,n,endpoint=False):
            u=a*rx*math.cos(t); h=math.sin(t);w=a*rz*h*(abs(h)**.38 if almond else 1);w+=tilt*u
            xx=x+u;zz=z+w;v.append((xx,surface(xx,zz),zz))
    for i in range(n):f.append((0,1+i,1+(i+1)%n))
    for k in range(nr-1):
        for i in range(n):
            a=1+k*n+i;b=1+k*n+(i+1)%n;f.extend(((a,a+n,b),(b,a+n,b+n)))
    m=mesh(v,f,color)
    if m.face_normals[:,1].mean()>0:m.invert()
    return m

def tube(points,widths,depths,color,n=8,normal=(0,-1,0)):
    p=np.array(points,float);rings=[]
    for i,o in enumerate(p):
        t=p[min(i+1,len(p)-1)]-p[max(i-1,0)];t/=np.linalg.norm(t)
        a=np.cross(t,normal); a/=np.linalg.norm(a);b=np.cross(a,t);b/=np.linalg.norm(b)
        rings.append([o+a*w*widths[i]+b*h*depths[i] for w,h in [(math.cos(x),math.sin(x)) for x in np.linspace(0,2*math.pi,n,endpoint=False)]])
    return loft(rings,n,color)

def tone(c,f):return '#'+''.join(f'{min(255,round(int(c[i:i+2],16)*f)):02x}' for i in (1,3,5))

def eyes(d,out):
    for sign,side in [(-1,'L'),(1,'R')]:
        x=sign*.096*d.eye_spacing;z=1.647;s=d.eye_scale;rx=.064*s;rz=.031*s;tilt=sign*.115
        def orb(xx,zz):
            u=(xx-x)/rx;h=(zz-z-tilt*(xx-x))/rz
            return front(xx,zz,d)-.004-.013*max(0,1-u*u-h*h)
        out['eye_white_'+side]=disc(x,z,rx,rz,orb,'#f4e8dc',28,3,True,tilt)
        # iris on the curved eyeball with nested geometry
        irx=.022*s;irz=.026*s
        out['iris_ring_'+side]=disc(x,z,irx,irz,lambda xx,zz:orb(xx,zz)-.0018,tone(d.iris,.55),24,2)
        out['iris_'+side]=disc(x,z,irx*.82,irz*.89,lambda xx,zz:orb(xx,zz)-.003,d.iris,20,2)
        out['pupil_'+side]=disc(x,z,.010*s,.017*s,lambda xx,zz:orb(xx,zz)-.0048,'#211e2a',20,2)
        out['glint_'+side]=disc(x-.007,z+.011,.005,.006,lambda xx,zz:orb(xx,zz)-.006,'#fff7e8',12,1)
        for upper in (True,False):
            t=np.linspace(0,math.pi,19); pts=[]
            for q in t:
                u=rx*math.cos(q);h=(1 if upper else -1)*rz*math.sin(q)**1.38;xx=x+u;zz=z+h+tilt*u
                pts.append((xx,front(xx,zz,d)-.0045,zz))
            widths=[.002+.004*math.sin(q)**.5 if upper else .0015+.0018*math.sin(q) for q in t]
            out[('upper_lid_' if upper else 'lower_lid_')+side]=tube(pts,widths,[w*.62 for w in widths],tone(d.hair,.82) if upper else tone(d.skin,.76),8)
        pts=[];ts=np.linspace(-1,1,15)
        for u in ts:
            xx=x+u*.058;zz=z+.052+.011*(1-u*u)+tilt*u*.058
            pts.append((xx,front(xx,zz,d)-.004,zz))
        out['brow_'+side]=tube(pts,[.002+.005*(1-u*u) for u in ts],[.0025]*len(ts),d.hair,6)

def lips(d,out):
    ts=np.linspace(-1,1,23);z=1.505;w=.045*d.lip
    for label,dy,col in [('upper',.0025,tone(d.skin,.76)),('lower',-.006,tone(d.skin,.9)),('seam',0,'#754c4b')]:
        pts=[];widths=[]
        for u in ts:
            xx=u*w;zz=z+dy*(1-u*u)+.004*abs(u)**1.8
            if label=='upper':zz+=.002*math.exp(-((abs(u)-.3)/.22)**2)
            pts.append((xx,front(xx,zz,d)-(.009 if label=='seam' else .0045),zz));widths.append(.0008+(.0013 if label=='seam' else .003)*(1-u*u))
        out['lip_'+label]=tube(pts,widths,[max(.0007,a*.6) for a in widths],col,6)

def scalp(t,z,d,offset):
    w,r,c=profile(z,d);x=w*math.sin(t);y=c-r*math.cos(t)
    if math.cos(t)>0:y=front(x,z,d)
    return np.array([x+offset*math.sin(t),y-offset*math.cos(t),z+offset*.52])

def hair(d,out):
    n=48;rings=[]
    for j in range(11):
        a=j/10;ring=[]
        for t in np.linspace(0,2*math.pi,n,endpoint=False):
            bottom=1.565+.214*max(0,math.cos(t))+.013*math.sin(t)*d.hair_sweep
            z=bottom+(1.925-bottom)*a
            off=d.hair_volume*(.016+.018*math.sin(math.pi*a/2)+.004*math.cos(9*t+2*a))
            ring.append(scalp(t,z,d,off))
        rings.append(ring)
    out['hair_base']=loft(rings,n,tone(d.hair,.86))
    # Remove bottom fan: it would otherwise cover the head interior.
    m=out['hair_base'];m.update_faces((np.arange(len(m.faces))<len(m.faces)-2*n)|(np.arange(len(m.faces))>=len(m.faces)-n));m.remove_unreferenced_vertices()
    # Crown-to-side locks: a curved tapered volumetric surface with a pointed tip.
    for i,t in enumerate(np.linspace(-math.pi,math.pi,12,endpoint=False)):
        if abs(t)<.7:continue
        rings=[];n2=6
        for j in range(10):
            a=j/9;tt=t+.68*d.hair_sweep*(1-a)+.22*math.sin(a*math.pi)
            end=1.535+.15*max(0,math.cos(t))+.018*math.sin(t*3)-.045*(d.hair_length-1)
            z=1.91+(end-1.91)*a
            cen=scalp(tt,z,d,.030*d.hair_volume+ .011*math.sin(a*math.pi))
            wid=(.009+.052*math.sin(math.pi*(a*.92+.04))**.85)*(1-.94*a**6)
            dep=(.007+.015*math.sin(math.pi*a))*(1-.85*a**5)
            tangent=np.array([math.cos(tt),math.sin(tt),0]);normal=np.array([math.sin(tt),-math.cos(tt),.2]);normal/=np.linalg.norm(normal)
            rings.append([cen+tangent*wid*math.cos(q)+normal*dep*math.sin(q) for q in np.linspace(0,2*math.pi,n2,endpoint=False)])
        out['hair_lock_%02d'%i]=loft(rings,n2,tone(d.hair,1.03+ .12*(i%3)))
    # Sculpted overlapping bangs, each a closed curved mesh with actual cross-section.
    for i,(x0,x1,end,width) in enumerate([(-.15,-.207,1.65,.047),(-.115,-.155,1.703,.052),(-.067,-.091,1.725,.058),(-.025,.022,1.755,.056),(.029,.092,1.727,.061),(.080,.153,1.700,.056),(.117,.207,1.642,.048)]):
        pts=[];ws=[];ds=[]
        for j in range(12):
            a=j/11;z=1.892-.045*abs(x0)/.15+(end-1.892+.045*abs(x0)/.15)*a-.030*(d.hair_length-1)*a
            xx=x0+(x1-x0)*a+.030*d.hair_sweep*math.sin(math.pi*a);w,_,_=profile(z,d);xx=float(np.clip(xx,-w*.95,w*.95))
            y=front(xx,z,d)-(.023+.017*math.sin(math.pi*a))*d.hair_volume
            pts.append((xx,y,z+.012));ws.append(width*(.45+.55*math.sin(math.pi*a))*(1-.97*a**3));ds.append((.012+.013*math.sin(math.pi*a))*(1-.9*a**4))
        out['bang_%02d'%i]=tube(pts,ws,ds,tone(d.hair,1.04+.10*(i%3)),8)

def clothing(d,out):
    out['neck']=ellipse_loft([(1.25,.092,.078,.026),(1.34,.084,.075,.026),(1.48,.081,.072,.025)],32,d.skin)
    out['tunic']=ellipse_loft([(0.94,.245,.145,.025),(1.06,.282,.152,.025),(1.17,.338,.145,.025),(1.235,.359,.129,.025),(1.29,.26,.113,.025),(1.33,.11,.087,.025)],48,d.cloth)
    if d.costume!='plain':
        # Tailored layered collar and diagonal lapels. Editable volumes, not paint.
        out['collar']=ellipse_loft([(1.27,.149,.113,.025),(1.32,.118,.101,.025),(1.365,.103,.092,.025)],32,d.scarf)
        for sign,side in [(-1,'L'),(1,'R')]:
            pts=[(sign*x,y,z) for x,y,z in [(.105,-.078,1.316),(.148,-.102,1.26),(.105,-.133,1.18),(.045,-.133,1.11)]]
            out['lapel_'+side]=tube(pts,[.030,.053,.046,.013],[.009,.012,.012,.006],tone(d.cloth,1.24),8)
            out['seam_'+side]=tube([(sign*x,y-.01,z) for x,y,z in [(.137,-.089,1.304),(.182,-.108,1.26),(.146,-.143,1.18),(.065,-.143,1.10)]],[.005]*4,[.004]*4,d.trim,6)
    if d.costume=='formal':
        for sign,side in [(-1,'L'),(1,'R')]:
            pts=[(sign*x,y,z) for x,y,z in [(.145,-.056,1.285),(.205,-.072,1.258),(.273,-.071,1.236),(.326,-.054,1.225)]]
            out['shoulder_trim_'+side]=tube(pts,[.014,.022,.024,.012],[.008]*4,d.trim,8)
    if d.accessory!='none':
        for j in range(1 if d.accessory=='brooch' else 3):
            z=1.235-j*.073;x=.08 if d.accessory=='brooch' else 0
            r=.029 if d.accessory=='brooch' else .014
            out['fastener_%d'%j]=disc(x,z,r,r,lambda xx,zz:-.148-.009*max(0,1-((xx-x)/r)**2-((zz-z)/r)**2),d.trim,24,3)
            if d.accessory=='brooch':out['brooch_inset']=disc(x,z,r*.64,r*.64,lambda xx,zz:-.162,d.scarf,24,2)

def generate(d):
    d.validate();out={'face':face_mesh(d)}
    import trimesh
    for sign,side in [(-1,'L'),(1,'R')]:
        ear=trimesh.creation.icosphere(subdivisions=2);ear.apply_scale([.031,.026,.058]);ear.apply_translation([sign*.218,.025,1.61]);ear.visual.vertex_colors=np.tile(rgba(d.skin),(len(ear.vertices),1));out['ear_'+side]=ear
        inner=trimesh.creation.icosphere(subdivisions=1);inner.apply_scale([.014,.005,.032]);inner.apply_translation([sign*.226,.001,1.613]);inner.visual.vertex_colors=np.tile(rgba(tone(d.skin,.76)),(len(inner.vertices),1));out['ear_inset_'+side]=inner
    if d.earring:
        pts=[(-.229+.013*math.cos(t),-.003,1.548+.018*math.sin(t)) for t in np.linspace(0,2*math.pi-.01,22)]
        out['earring_L']=tube(pts,[.003]*22,[.003]*22,d.trim,8)
    eyes(d,out);lips(d,out);hair(d,out);clothing(d,out);return out
