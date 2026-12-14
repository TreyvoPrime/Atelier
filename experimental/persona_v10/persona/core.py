"""Native, deterministic Persona bust geometry. Coordinates: metres, front -Y, up Z."""
import math
from dataclasses import dataclass, asdict
import numpy as np
import trimesh

@dataclass(frozen=True)
class Design:
    schema: int = 1
    id: str = 'synthetic-bust'
    jaw: float = 0.85
    eye_scale: float = 0.92
    eye_spacing: float = 1.0
    nose: float = 1.0
    hair_sweep: float = 0.4
    skin: str = '#e4ad90'
    hair: str = '#352637'
    iris: str = '#876d51'
    cloth: str = '#34485e'
    def validate(self):
        if self.schema != 1 or not isinstance(self.id,str) or not self.id: raise ValueError('schema/id')
        for k,lo,hi in [('jaw',.75,1.2),('eye_scale',.8,1.2),('eye_spacing',.85,1.15),('nose',.6,1.4),('hair_sweep',-.8,.8)]:
            v=getattr(self,k)
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi: raise ValueError(k)
        for k in ('skin','hair','iris','cloth'):
            v=getattr(self,k)
            if not isinstance(v,str) or len(v)!=7 or v[0]!='#': raise ValueError(k)
            int(v[1:],16)
        return self

def rgba(s): return tuple(int(s[i:i+2],16) for i in (1,3,5))+(255,)

def mesh(v,f,c):
    m=trimesh.Trimesh(vertices=v,faces=f,process=False)
    m.visual.vertex_colors=np.tile(rgba(c),(len(v),1))
    return m

# z, width, depth, depth-centre; shape intentionally designed rather than assembled spheres.
PROFILE=np.array([[1.40,.025,.045,-.015],[1.425,.105,.085,-.022],[1.48,.172,.114,-.009],[1.55,.218,.145,.002],[1.62,.232,.162,.012],[1.70,.232,.171,.016],[1.78,.220,.169,.026],[1.85,.184,.150,.035],[1.90,.118,.107,.035],[1.92,.035,.040,.035]])

def profile(z,d):
    w,r,c=(np.interp(z,PROFILE[:,0],PROFILE[:,i]) for i in (1,2,3))
    w*=1+(d.jaw-1)*np.clip((1.66-z)/.19,0,1)
    return w,r,c

def front(x,z,d):
    w,r,c=profile(z,d)
    base=c-r*np.sqrt(np.maximum(0,1-(x/w)**2))
    # Local front-surface sculpt: nose bridge, tip and subtle muzzle.
    g=lambda xx,zz,sx,sz: np.exp(-((x-xx)/sx)**2-((z-zz)/sz)**2)
    return base-d.nose*(.035*g(0,1.595,.033,.045)+.026*g(0,1.562,.045,.026))-.012*g(0,1.49,.080,.035)

def loft(rings,n,c):
    v=[p for ring in rings for p in ring]; f=[]
    for j in range(len(rings)-1):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;f.extend(((a,b,b+n),(a,b+n,a+n)))
    for j in (0,len(rings)-1):
        idx=len(v);v.append(np.mean(rings[j],axis=0));start=j*n
        for i in range(n):
            a=start+i;b=start+(i+1)%n;f.append((idx,b,a) if j==0 else (idx,a,b))
    m=mesh(v,f,c);m.fix_normals();return m

def ellipse_loft(rows,n,c):
    return loft([[(w*math.sin(t),y-r*math.cos(t),z) for t in np.linspace(0,2*math.pi,n,endpoint=False)] for z,w,r,y in rows],n,c)

def patch(x,z,rx,rz,offset,d,c,almond=False,n=32):
    v=[(x,float(front(x,z,d))-offset,z)]
    for t in np.linspace(0,2*math.pi,n,endpoint=False):
        dx=rx*math.cos(t);dz=rz*math.sin(t)*(abs(math.sin(t))**.55 if almond else 1)
        xx=x+dx;zz=z+dz;v.append((xx,float(front(xx,zz,d))-offset,zz))
    return mesh(v,[(0,i+1,(i+1)%n+1) for i in range(n)],c)

def generate(d):
    d.validate(); out={}; n=64
    rings=[]
    for z in np.linspace(1.40,1.92,37):
        w,r,c=profile(z,d);ring=[]
        for t in np.linspace(0,2*math.pi,n,endpoint=False):
            x=w*math.sin(t);y=c-r*math.cos(t)
            if math.cos(t)>0: y=float(front(x,z,d))
            ring.append((x,y,z))
        rings.append(ring)
    out['face']=loft(rings,n,d.skin)
    out['neck']=ellipse_loft([(1.27,.09,.079,.026),(1.38,.085,.076,.026),(1.48,.084,.074,.025)],32,d.skin)
    out['tunic']=ellipse_loft([(0.95,.26,.15,.025),(1.08,.30,.15,.025),(1.24,.36,.14,.025),(1.31,.24,.11,.025),(1.34,.105,.09,.025)],48,d.cloth)
    out['collar']=ellipse_loft([(1.28,.16,.115,.025),(1.35,.103,.088,.025),(1.36,.105,.09,.025)],32,'#536078')
    for sign,side in [(-1,'L'),(1,'R')]:
        ear=trimesh.creation.icosphere(subdivisions=2,radius=1);ear.apply_scale([.029,.032,.064]);ear.apply_translation([sign*.222,.016,1.61]);ear.visual.vertex_colors=np.tile(rgba(d.skin),(len(ear.vertices),1));out['ear_'+side]=ear
        x=sign*.101*d.eye_spacing; z=1.644; s=d.eye_scale
        out['eye_'+side]=patch(x,z,.067*s,.032*s,.008,d,'#392b35',True)
        out['white_'+side]=patch(x,z-.002,.060*s,.025*s,.011,d,'#fff0df',True)
        out['iris_'+side]=patch(x,z,.023*s,.024*s,.014,d,d.iris)
        out['pupil_'+side]=patch(x,z,.012*s,.018*s,.017,d,'#29202e')
        out['glint_'+side]=patch(x-.008,z+.012,.006,.007,.020,d,'#fff8ed',n=16)
        out['brow_'+side]=patch(x,z+.065,.062,.010,.008,d,d.hair,True)
    out['mouth']=patch(0,1.50,.043,.006,.009,d,'#9e5c61',True)
    # Contiguous scalp cap, with a higher front hairline and low back hairline.
    hair=[]
    for j in range(16):
        a=j/15; ring=[]
        for t in np.linspace(0,2*math.pi,n,endpoint=False):
            bottom=1.53+.24*max(0,math.cos(t))+.025*d.hair_sweep*math.sin(t)
            z=bottom+(1.925-bottom)*a
            w,r,c=profile(min(z,1.92),d)
            w+=.012;r+=.015
            ring.append((w*math.sin(t),c-r*math.cos(t),z+.018))
        hair.append(ring)
    out['hair']=loft(hair,n,d.hair)
    out['hair'].update_faces((np.arange(len(out['hair'].faces))<len(out['hair'].faces)-2*n)|(np.arange(len(out['hair'].faces))>=len(out['hair'].faces)-n))
    out['hair'].remove_unreferenced_vertices()
    # Asymmetric bangs on a curved surface, separate editable components.
    for i,(x0,x1,end) in enumerate([(-.17,-.12,1.72),(-.09,-.04,1.74),(.00,.055,1.70),(.09,.14,1.72),(.17,.19,1.66)]):
        v=[];f=[]
        for j in range(9):
            a=j/8;root=1.875-.12*abs(x0)
            z=root+(end-root)*a;x=x0+(x1-x0)*a+.035*d.hair_sweep*a
            width=.061*(1-.96*a)
            for q in np.linspace(-1,1,7):
                w,_,_=profile(z,d); xx=float(w*.96*np.tanh((x+width*q)/(w*.96)))
                yy=float(front(xx,z,d))-.021-.017*(1-q*q);v.append((xx,yy,z))
        for j in range(8):
            for k in range(6):
                a=j*7+k;f.extend(((a,a+8,a+1),(a,a+7,a+8)))
        out['bang_'+str(i)]=mesh(v,f,d.hair)
    return out

def scene(parts):
    s=trimesh.Scene()
    for name,m in sorted(parts.items()): s.add_geometry(m,geom_name=name,node_name=name)
    return s
