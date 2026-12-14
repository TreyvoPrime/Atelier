"""Fursona V2: regional loft modeling and offline review exports. +Y forward, +Z up."""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter
import numpy as np
from PIL import Image, ImageDraw, ImageFont

VERSION = '2.0-review'
PALETTES = {
    'black_wolf': {'coat':(39,48,63),'mane':(56,70,88),'dark':(21,27,39), 'inner':(91,100,120),'eye':(102,219,255),'nose':(13,18,25),'accent':(78,147,197)},
    'phoenix': {'coat':(169,48,36),'mane':(233,90,38),'dark':(103,29,41),'inner':(244,149,49),'eye':(255,236,156),'nose':(249,183,75),'accent':(255,194,71)}
}

class Model:
    def __init__(self,name):
        self.name=name; self.parts=[]
    def loft(self,name,material,rows,bone,n=12,up=(0,0,1)):
        """Closed anisotropic curved ring sweep; rows = (x,y,z,side radius,up radius)."""
        a=np.asarray(rows,dtype=float); p=a[:,:3]; rad=a[:,3:]; ref=np.array(up,dtype=float)
        if n<3 or len(p)<2 or (rad<=0).any(): raise ValueError('invalid loft')
        verts=[]
        for i,c in enumerate(p):
            t=p[min(i+1,len(p)-1)]-p[max(i-1,0)]; t/=np.linalg.norm(t)
            u=np.cross(t,ref)
            if np.linalg.norm(u)<1e-8: u=np.cross(t,[1,0,0])
            u/=np.linalg.norm(u); v=np.cross(t,u)
            for theta in np.arange(n)*2*np.pi/n:
                verts.append(c+u*rad[i,0]*np.cos(theta)+v*rad[i,1]*np.sin(theta))
        faces=[]
        for j in range(len(p)-1):
            for i in range(n):
                k=(i+1)%n; faces.append((j*n+i,j*n+k,(j+1)*n+k,(j+1)*n+i))
        faces.extend([tuple(reversed(range(n))),tuple(range((len(p)-1)*n,len(p)*n))])
        self.parts.append(dict(name=name,material=material,bone=bone,vertices=np.array(verts),faces=faces))
    def ell(self,name,material,center,radii,bone,n=12):
        x,y,z=center; rx,ry,rz=radii
        self.loft(name,material,[(x,y+ry*t,z,rx*max(.025,np.sqrt(1-t*t)),rz*max(.025,np.sqrt(1-t*t))) for t in (-.999,-.8,-.4,0,.4,.8,.999)],bone,n)
    def audit(self):
        names=set(); count=0; verts=0
        for p in self.parts:
            if p['name'] in names or p['material'] not in PALETTES[self.name]: raise ValueError('invalid region')
            names.add(p['name']); v=p['vertices']; edges=Counter()
            if not np.isfinite(v).all(): raise ValueError('nonfinite')
            for f in p['faces']:
                if len(set(f))!=len(f) or any(i<0 or i>=len(v) for i in f): raise ValueError('invalid face')
                if np.linalg.norm(np.cross(v[f[1]]-v[f[0]],v[f[2]]-v[f[0]]))<1e-12: raise ValueError('degenerate')
                for a,b in zip(f,f[1:]+f[:1]): edges[tuple(sorted((a,b)))]+=1
            if any(k!=2 for k in edges.values()): raise ValueError('open region')
            count+=len(p['faces']); verts+=len(v)
        return dict(parts=len(names),faces=count,vertices=verts,closed_regions=True,approval='review_only')


def creature(name):
    if name not in PALETTES: raise ValueError('unknown creature')
    m=Model(name); L=m.loft; E=m.ell
    if name=='black_wolf':
        L('body','coat',[(0,-.68,.78,.025,.06),(0,-.54,.80,.24,.27),(0,-.27,.82,.25,.25),(0,.04,.87,.23,.27),(0,.30,.90,.28,.32),(0,.50,1.00,.22,.27),(0,.60,1.16,.17,.19),(0,.65,1.27,.15,.15)],'spine',16)
        L('head','coat',[(0,.48,1.26,.13,.15),(0,.65,1.35,.215,.21),(0,.82,1.35,.19,.175),(0,.99,1.27,.125,.105),(0,1.15,1.25,.09,.075),(0,1.19,1.25,.065,.055)],'head',16)
        L('jaw','mane',[(0,.69,1.22,.11,.08),(0,.89,1.17,.12,.065),(0,1.11,1.19,.065,.045)],'head')
        E('nose','nose',(0,1.19,1.265),(.089,.045,.061),'head')
        for s,side in ((-1,'L'),(1,'R')):
            L('ear_'+side,'coat',[(s*.13,.65,1.46,.105,.075),(s*.18,.61,1.61,.083,.054),(s*.225,.56,1.79,.006,.006)],'ear.'+side,10,(0,1,0))
            L('ear_inner_'+side,'inner',[(s*.14,.714,1.49,.052,.014),(s*.18,.659,1.62,.047,.011),(s*.22,.58,1.75,.004,.004)],'ear.'+side,8,(0,1,0))
            E('eye_socket_'+side,'dark',(s*.169,.855,1.36),(.056,.097,.064),'head')
            E('eye_'+side,'eye',(s*.196,.868,1.365),(.031,.061,.038),'head')
            E('pupil_'+side,'nose',(s*.22,.888,1.365),(.012,.018,.028),'head',8)
            for i in range(3):
                L('cheek_'+side+str(i),'mane',[(s*.14,.67-i*.055,1.34-i*.085,.09,.07),(s*(.27+i*.01),.49-i*.055,1.24-i*.1,.055,.042),(s*(.33+i*.012),.40-i*.055,1.18-i*.1,.004,.005)],'head',8)
            for kind,y in (('front',.31),('hind',-.48)):
                x=s*.20; b=kind+'.'+side
                if kind=='front': rows=[(x,y,.95,.145,.19),(x,y-.02,.63,.115,.13),(x,y+.01,.38,.069,.077),(x,y-.02,.14,.045,.053),(x,y+.06,.055,.077,.05)]
                else: rows=[(x,y,.88,.19,.19),(x,y+.13,.59,.14,.14),(x,y-.13,.35,.075,.077),(x,y-.12,.16,.05,.056),(x,y-.015,.055,.077,.05)]
                L(kind+'_'+side,'coat',rows,b+'.upper',12,(0,1,0))
                E('paw_'+b,'dark',(x,rows[-1][1]+.04,.063),(.085,.135,.062),b+'.paw')
            for i in range(3):
                L('ruff_'+side+str(i),'mane',[(s*.15,.46-i*.08,1.13-i*.07,.12,.11),(s*.30,.30-i*.10,1.06-i*.08,.07,.06),(s*.31,.19-i*.12,.94-i*.1,.006,.006)],'neck',8)
        L('tail','coat',[(0,-.54,.86,.11,.105),(0,-.75,.81,.15,.13),(.025,-1.01,.67,.19,.16),(.055,-1.25,.49,.15,.14),(.08,-1.46,.44,.07,.075),(.09,-1.55,.49,.006,.006)],'tail.0',14)
        L('chest','mane',[(0,.43,1.06,.18,.12),(0,.57,.87,.16,.12),(0,.52,.62,.015,.015)],'neck',12,(0,1,0))
    else:
        L('body','coat',[(0,-.66,.77,.035,.04),(0,-.39,.86,.22,.24),(0,-.09,.96,.29,.32),(0,.19,1.01,.24,.29),(0,.39,1.18,.16,.22),(0,.45,1.39,.12,.14)],'spine',16)
        L('head','mane',[(0,.30,1.43,.09,.09),(0,.42,1.53,.153,.16),(0,.59,1.52,.12,.12),(0,.68,1.48,.065,.067)],'head',14)
        L('beak','nose',[(0,.61,1.48,.087,.066),(0,.77,1.455,.071,.057),(0,.83,1.40,.009,.009)],'head',10)
        for s,side in ((-1,'L'),(1,'R')):
            E('eye_socket_'+side,'dark',(s*.117,.54,1.55),(.044,.068,.052),'head'); E('eye_'+side,'eye',(s*.151,.555,1.55),(.023,.042,.03),'head'); E('pupil_'+side,'nose',(s*.171,.568,1.55),(.008,.014,.021),'head',8)
            L('wing_'+side,'coat',[(s*.14,.18,1.09,.19,.13),(s*.49,.15,1.25,.21,.12),(s*.91,.15,1.47,.19,.11),(s*1.29,.05,1.54,.13,.075),(s*1.52,-.02,1.49,.025,.027)],'wing.'+side+'.upper',14)
            for i in range(10):
                t=i/9; x=.30+1.02*t; z=1.18+.36*t; y=.12-.08*t
                L('primary_'+side+str(i),'dark' if i%3==0 else 'mane',[(s*x,y,z,.105,.043),(s*(x+.22+.16*t),y-.25,z-.025,.12,.042),(s*(x+.45+.22*t),y-.60+.25*t,z-.10,.07,.029),(s*(x+.52+.29*t),y-.91+.38*t,z-.16,.006,.006)],'primary.'+side+'.'+str(i),10)
            for i in range(8):
                t=i/7; x=.22+.99*t; z=1.22+.33*t
                L('covert_'+side+str(i),'inner' if i%2==0 else 'mane',[(s*x,.19,z,.09,.048),(s*(x+.13),-.09,z+.02,.085,.038),(s*(x+.25),-.29,z-.035,.007,.007)],'wing.'+side+'.upper',8)
            L('leg_'+side,'nose',[(s*.12,.01,.85,.065,.07),(s*.16,-.04,.45,.039,.04),(s*.18,.03,.18,.034,.038)],'leg.'+side,10,(0,1,0))
            for i in range(3):
                L('toe_'+side+str(i),'nose',[(s*.18,.03,.18,.035,.035),(s*.18+(i-1)*.075,.16,.085,.024,.025),(s*.18+(i-1)*.085,.24,.075,.007,.007)],'foot.'+side,8)
        for i in range(7):
            t=(i-3)/3; L('tail_'+str(i),'inner' if i%2==0 else 'mane',[(t*.09,-.40,.82,.09,.045),(t*.25,-.86,.73,.105,.047),(t*.43,-1.36,.62,.08,.035),(t*.57,-1.82+.28*abs(t),.58+.09*abs(t),.006,.006)],'tail.'+str(i),10)
        for i in range(5):
            t=(i-2)/2; L('crest_'+str(i),'inner',[(t*.06,.43,1.62,.037,.039),(t*.095,.33,1.80,.045,.035),(t*.16,.12,1.97-.10*abs(t),.005,.005)],'head',8,(0,1,0))
        L('breast','inner',[(0,.29,1.27,.11,.08),(0,.43,1.09,.17,.105),(0,.28,.79,.14,.09),(0,.11,.67,.008,.009)],'spine',12,(0,1,0))
    return m


def export(model,out):
    report=model.audit(); out=Path(out); out.mkdir(parents=True,exist_ok=False)
    obj=['mtllib creature.mtl']; mtl=[]; offset=1
    for name,c in PALETTES[model.name].items(): mtl.extend(['newmtl '+name,'Kd '+' '.join(str(round(x/255,4)) for x in c),''])
    for p in model.parts:
        obj.extend(['o '+p['name'],'usemtl '+p['material']]); obj.extend('v %.7f %.7f %.7f'%tuple(v) for v in p['vertices']); obj.extend('f '+' '.join(str(i+offset) for i in f) for f in p['faces']); offset+=len(p['vertices'])
    for file,lines in [('creature.obj',obj),('creature.mtl',mtl)]: (out/file).write_text('\n'.join(lines)+'\n')
    report.update(version=VERSION,name=model.name,sha256=hashlib.sha256((out/'creature.obj').read_bytes()).hexdigest(),regions=[{k:p[k] for k in ('name','material','bone')} for p in model.parts])
    (out/'manifest.json').write_text(json.dumps(report,indent=2)); return report


def panel(model,direction,size=(820,470)):
    """Orthographic CPU preview of exactly the exported regional geometry."""
    w,h=size; im=Image.new('RGB',size,(61,75,94)); draw=ImageDraw.Draw(im)
    d=np.asarray(direction,float); d/=np.linalg.norm(d); r=np.cross([0,0,1],d); r/=np.linalg.norm(r); u=np.cross(d,r)
    allv=np.concatenate([p['vertices'] for p in model.parts]); xy=allv@np.stack([r,u],axis=1); low=xy.min(0); high=xy.max(0); scale=min((w-72)/(high[0]-low[0]),(h-55)/(high[1]-low[1])); center=(low+high)/2
    light=np.array([.65,.65,.9]); light/=np.linalg.norm(light); polys=[]
    for p in model.parts:
        v=p['vertices']; proj=(v@np.stack([r,u],axis=1)-center)*scale; proj[:,1]*=-1; proj+=[w/2,h/2]
        color=np.array(PALETTES[model.name][p['material']],float)
        for f in p['faces']:
            q=v[list(f)]; normal=np.cross(q[1]-q[0],q[2]-q[0]); normal/=max(np.linalg.norm(normal),1e-12)
            if normal@d<=0: continue
            lam=max(0,normal@light); tone=.60+.35*lam+.16*max(0,normal@d); tone=round(tone*12)/12
            c=np.clip(color*tone+np.array([9,12,19]),0,255).astype(int)
            if p['material']=='eye': c=np.clip(color+15,0,255).astype(int)
            polys.append((float((q@d).mean()),[tuple(x) for x in proj[list(f)]],tuple(c)))
    for _,poly,c in sorted(polys,key=lambda x:x[0]): draw.polygon(poly,fill=c)
    return im


def showcase(models,path):
    W,H=1700,1150; sheet=Image.new('RGB',(W,H),(15,21,31)); draw=ImageDraw.Draw(sheet)
    try: title=ImageFont.truetype('DejaVuSans-Bold.ttf',36); text=ImageFont.truetype('DejaVuSans.ttf',22); small=ImageFont.truetype('DejaVuSans.ttf',16)
    except OSError: title=text=small=ImageFont.load_default()
    draw.text((32,22),'FURSONA / V2',font=title,fill=(230,237,248)); draw.text((32,69),'ATELIER STUDIO   •   GENERATED GEOMETRY REVIEW',font=small,fill=(139,163,189))
    for i,m in enumerate(models):
        y=110+i*510; draw.text((34,y),m.name.replace('_',' ').upper(),font=text,fill=(219,232,248))
        for j,(view,d) in enumerate([('THREE-QUARTER',(2,3,1.1)),('PROFILE',(1,0,.10))]):
            x=30+j*835; sheet.paste(panel(m,d,(815,455)),(x,y+33)); draw.text((x+14,y+44),view,font=small,fill=(206,221,239))
    sheet.save(path,quality=94,subsampling=0)


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--out',type=Path,required=True); a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=False)
    models=[creature(n) for n in PALETTES]
    for m in models: print(json.dumps({k:v for k,v in export(m,a.out/m.name).items() if k!='regions'}))
    showcase(models,a.out/'showcase.jpg')

if __name__=='__main__': main()
