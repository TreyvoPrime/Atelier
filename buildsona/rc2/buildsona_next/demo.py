import sys,math,random,json
from pathlib import Path
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(Path(__file__).parent.parent/'buildsona_demo'))
import preview as p
O=Path(__file__).parent; P=p.P; parts=p.parts; box=p.box
P.update({'blue':(.17,.24,.32),'green':(.21,.31,.26),'red2':(.34,.13,.12),'gold':(.65,.45,.22),'banner':(.42,.08,.12),'cream':(.76,.68,.54),'skin':(.73,.49,.35),'hair':(.12,.075,.055),'coat':(.15,.24,.30),'pants':(.17,.16,.18)})
def hull(v,m):parts.append((trimesh.convex.convex_hull(v),m))
def ball(c,s,m):
 q=trimesh.creation.icosphere(subdivisions=2);q.apply_scale(s);q.apply_translation(c);parts.append((q,m))
def move(n,pos,r=0):
 T=trimesh.transformations.rotation_matrix(r,[0,0,1]);T[:3,3]=pos
 for q,_ in parts[n:]:q.apply_transform(T)
def module(w,style,k,pos,r,seed):
 n=len(parts); op={'door':(1.2,0,2.2),'window':(1.2,.9,2.25),'gothic':(1.2,.65,2.65)}.get(k)
 def sec(a,b,c,d):
  if b<=a or d<=c:return
  if style=='stone':p.masonry(a,b,c,d,seed=seed+int((a+10)*19+c*13))
  else:box(((a+b)/2,0,(c+d)/2),(b-a,.32,d-c),'plaster' if style=='timber' else 'cream',.015)
 if op:
  a,b,c=op;sec(-w/2,-a/2,0,3);sec(a/2,w/2,0,3);sec(-a/2,a/2,0,b);sec(-a/2,a/2,c,3)
 else:sec(-w/2,w/2,0,3)
 if style!='stone':
  m='wood' if style=='timber' else 'stone_light'
  for x in [-w/2+.09,w/2-.09]:box((x,-.18,1.5),(.18,.13,3),m,.018)
  for z in [.1,2.9]:box((0,-.18,z),(w,.13,.20),m,.018)
  if k=='blank' and style=='timber':box((0,-.18,1.5),(.13,.12,math.hypot(w-.3,2.7)),'wood_light',.012,math.atan2(w-.3,2.7))
 else:box((0,0,2.94),(w,.38,.12),'stone_light',.014)
 if k=='door':p.door()
 elif k=='window':a=len(parts);p.window();move(a,(0,0,.9))
 elif k=='gothic':
  box((0,.045,1.65),(1.2,.15,2),'stone_dark',.015)
  pts=[(-.5,.68),(.5,.68),(.5,1.84),(.37,2.14),(.20,2.40),(0,2.58),(-.20,2.40),(-.37,2.14),(-.5,1.84)]
  hull([(x,y,z) for x,z in pts for y in [-.16,-.07]],'glass')
  for (a,b),(c,d) in zip(pts,pts[1:]+pts[:1]):box(((a+c)/2,-.19,(b+d)/2),(.13,.18,math.hypot(a-c,b-d)+.045),'stone_light',.015,math.atan2(c-a,d-b))
  box((0,-.20,1.58),(.075,.12,1.78),'iron',.006);box((0,-.19,.67),(1.35,.40,.13),'stone_light',.018)
 move(n,pos,r)
def roof(w,d,z,rise,color):
 h=w/2;over=.35;run=h+over;slope=rise/h;length=d+2*over
 # full-length closed attic prism and continuous solid sloping decks
 hull([(x,y,zz) for y in [-d/2-.17,d/2+.17] for x,zz in [(-h-.17,z-.07),(h+.17,z-.07),(0,z+rise)]],'plaster')
 for s in [-1,1]:
  hull([(s*x,y,z+rise-slope*x+off) for x in [-.025,run] for y in [-length/2,length/2] for off in [0,.14]],'wood')
  e=z-slope*over
  box((s*(h+over/2),0,e+.025),(over+.08,length,.10),'wood_light',.01)
  box((s*run,0,e+.1),(.15,length,.23),'wood',.02)
  rows=math.ceil(run/.36);cols=math.ceil(length/.42);dx=run/rows;dy=length/cols;t=s*math.atan(slope);rng=random.Random(18)
  for i in range(rows):
   x=(i+.5)*dx
   for j in range(cols):box((s*x,-length/2+(j+.5)*dy,z+rise-slope*x+.20),(dx*math.sqrt(1+slope*slope)+.055,dy-.012,.095),'red2' if color=='roof' and rng.random()<.22 else color,.018,t)
  for y in [-length/2,length/2]:box((s*run/2,y,z+rise-slope*run/2+.13),(run*math.sqrt(1+slope*slope)+.09,.15,.22),'wood',.018,t)
 box((0,0,z+rise+.19),(.23,length+.1,.23),color,.035)
 for y in [-d/2-.19,d/2+.19]:
  box((0,y,z+rise/2),(.13,.10,rise),'wood',.012);box((0,y,z+.04),(w,.11,.16),'wood',.012)
  for s in [-1,1]:box((s*h/2,y,z+rise/2),(math.hypot(h,rise),.12,.16),'wood',.014,s*math.atan(slope))
def building(w,d,styles,front,side,rise,color):
 nx=round(w/3);ny=round(d/3)
 box((0,0,-.12),(w+.32,d+.32,.24),'stone_dark',.025)
 for l,style in enumerate(styles):
  z=l*3
  for i in range(nx):
   x=(i+.5)*w/nx-w/2
   module(w/nx+.32/nx,style,front[l][i],(x,-d/2,z),0,i+l*9)
   module(w/nx+.32/nx,style,'window',(x,d/2,z),math.pi,i+23)
  for s in [-1,1]:
   span=d-.32
   for j in range(ny):module(span/ny,style,side[l],(s*w/2,(j+.5)*span/ny-span/2,z),s*math.pi/2,j+l*13+38)
  if l:
   for y in [-d/2,d/2]:box((0,y,z),(w+.38,.44,.22),'wood',.02)
   for x in [-w/2,w/2]:box((x,0,z),(.44,d,.22),'wood',.02)
 roof(w,d,len(styles)*3,rise,color)
def extras(i):
 if i==0:
  for y in [-1.5,1.5]:p.place('fence',(2.8,y,0),math.pi/2)
 if i==1:
  box((-1.5,-3.5,2.65),(.13,1.12,.13),'wood');box((-1.5,-3.93,2.36),(.08,.08,.52),'iron');box((-1.5,-3.95,2.03),(1.1,.12,.55),'wood_light');box((-1.5,-4.03,2.03),(.92,.035,.38),'banner');ball((-1.5,-4.07,2.03),(.13,.035,.13),'gold')
 if i==2:
  for j in range(17):box((2,1.5,.16+j*.3),(.80,.80,.29),'stone' if j%3 else 'stone_light')
  box((2,1.5,5.16),(1,1,.19),'stone_light')
  for x in [3.25,5.3]:
   for y in [-2.5,.1]:box((x,y,1.3),(.18,.18,2.6),'wood')
  box((4.26,-1.25,2.66),(2.73,3.22,.18),'wood',.02,-.13)
  for j in range(8):box((4.26,-2.68+j*.40,2.79),(2.76,.39,.13),'blue',.02,-.13)
  box((4.3,-1.5,.75),(1,.6,.15),'wood_light');box((4.3,-1.5,.44),(.65,.4,.7),'wood');box((4.3,-1.5,.87),(.65,.28,.18),'iron')
 if i==3:
  for x in [-3.1,3.1]:
   for z in [0,3]:p.place('column',(x,-3.3,z))
  box((0,-3.64,2.72),(3.15,1.14,.22),'stone_light')
  for x in [-1.38,1.38]:box((x,-3.95,1.35),(.25,.25,2.7),'stone_light')
  for x in [-2.85,2.85]:box((x,-3.43,4.5),(.61,.05,1.4),'banner')
 if i==4:
  for x in [-4.6,4.6]:
   box((x,-3.5,3.6),(1.8,2,7.2),'stone',.04)
   for z in [1,3,5,7.05]:box((x,-3.5,z),(2.02,2.18,.18),'stone_light')
   hull([(x+sx*.99,-3.5+sy*1.08,7.18) for sx in [-1,1] for sy in [-1,1]]+[(x,-3.5,9.35)],'blue')
   box((x,-3.5,9.43),(.075,.075,.35),'gold');ball((x,-3.5,9.62),(.09,.09,.09),'gold')
   for z in [2,4.5,6]:box((x,-4.53,z),(.34,.06,.75),'glass')
  for x in [-1.65,1.65]:
   for z in [0,3]:p.place('column',(x,-4.8,z))
  for x in [-3,3]:box((x,-4.73,4.4),(.65,.05,1.5),'banner')
def person(x,y,h):
 n=len(parts)
 for s in [-1,1]:
  box((s*.105,0,.45),(.15,.16,.75),'pants',.04);box((s*.105,-.035,.09),(.16,.25,.18),'wood',.03)
  box((s*.25,0,1.12),(.125,.15,.50),'coat',.035,s*.16);ball((s*.29,0,.84),(.055,.055,.08),'skin')
 hull([(sx*w,sy*d,z) for z,w,d in [(.76,.18,.11),(1.30,.22,.12),(1.42,.12,.09)] for sx in [-1,1] for sy in [-1,1]],'coat')
 box((0,-.12,1.24),(.1,.035,.28),'cream');ball((0,0,1.60),(.12,.10,.15),'skin');ball((0,.025,1.66),(.13,.11,.12),'hair')
 for q,_ in parts[n:]:q.apply_scale(h/1.78);q.apply_translation((x,y,0))
S=[('Cottage',3,6,['stone'],[['door']],['window'],1.35,'roof'),('Tavern',6,6,['stone','timber'],[['door','window'],['window','window']],['window','window'],2.1,'roof'),('Blacksmith',6,6,['stone'],[['door','window']],['blank'],1.65,'blue'),('Imperial residence',9,6,['imperial','imperial'],[['gothic','door','gothic'],['gothic','gothic','gothic']],['gothic','gothic'],2.4,'green'),('Gothic civic hall',9,9,['imperial','stone'],[['gothic','door','gothic'],['gothic','gothic','gothic']],['gothic','gothic'],3,'blue')]
def export(model,path):
 s=trimesh.Scene()
 for m,q in p.combined(model).items():
  q.visual=trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(name=m,baseColorFactor=[*P[m],1],roughnessFactor=.82));s.add_geometry(q,geom_name=m)
 s.export(path)
def jpg(path):Image.open(path).convert('RGB').save(path.with_suffix('.jpg'),quality=94)
if __name__=='__main__':
 stats=[]
 for i,(name,w,d,styles,f,side,rise,color) in enumerate(S):
  parts.clear();building(w,d,styles,f,side,rise,color);extras(i);model=list(parts);export(model,O/f'{i+1}.glb');person(-.55,-d/2-.95,1.75);person(.45,-d/2-1.0,1.65);box((0,0,-.36),(w+5,d+5,.2),'ground',.04);h=len(styles)*3+rise+.3
  path=O/f'{i+1}.png';p.render(parts,path,(w*1.2+5,-d*1.6-4,h*.75+3),(0,0,h*.39),max(w,d,h)*.64+1,1400,1100);jpg(path)
  if i==0:
   path=O/'roof_check.png';p.render(parts,path,(6,-10,1.85),(0,0,2.4),4.4,1400,1000);jpg(path)
  stats.append(dict(name=name,components=len(model),triangles=sum(len(q.faces) for q,_ in model)));print(stats[-1],flush=True)
 (O/'stats.json').write_text(json.dumps(stats,indent=2))
 sheet=Image.new('RGB',(1800,1120),'#18232d');D=ImageDraw.Draw(sheet);F=lambda size:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',size)
 D.text((30,20),'BUILDSONA  /  ARCHITECTURE STUDY',font=F(38),fill='#f5e9d7');D.text((32,72),'Closed roofs · Shared materials · 1.75 m and 1.65 m scale proxies',font=F(22),fill='#c4cbd0')
 for k,name in enumerate([s[0] for s in S]+['Low-angle roof check']):
  x=20+k%3*590;y=115+k//3*490;D.text((x+8,y),f'{k+1:02d}  {name}',font=F(24),fill='#f5e9d7');im=Image.open(O/(f'{k+1}.jpg' if k<5 else 'roof_check.jpg'));im.thumbnail((575,445));sheet.paste(im,(x+(575-im.width)//2,y+35))
 D.text((32,1080),'Native geometry preview · Scale figures are placeholders, not Persona production rigs',font=F(19),fill='#c4cbd0');sheet.save(O/'showcase.jpg',quality=94)
