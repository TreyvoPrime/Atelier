"""Buildsona V5: four architecture recipes, shared textured geometry, new roof forms."""
import sys,math,random,json
from pathlib import Path
import numpy as np,trimesh
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter
O=Path(__file__).resolve().parent;sys.path.insert(0,str(O.parent/'buildsona_roofs'))
import upgrade as u
d=u.d;p=u.p;P=u.P;parts=u.parts;box=u.box;hull=u.hull;BASE=dict(P);BT=dict(u.T)
PROFILES=[{'stone':(.43,.39,.33),'stone_light':(.58,.51,.40),'plaster':(.72,.63,.48)}, {'stone':(.49,.45,.39),'stone_light':(.66,.59,.48),'plaster':(.82,.73,.56),'wood_light':(.46,.29,.16)}, {'stone':(.56,.53,.46),'stone_light':(.77,.71,.60),'cream':(.83,.76,.63)}, {'stone':(.46,.48,.48),'stone_light':(.67,.68,.63),'stone_dark':(.29,.33,.34),'cream':(.72,.72,.64)}]
def profile(i):
 P.clear();P.update(BASE);P.update(PROFILES[i]);u.T.clear();u.T.update(BT)
 for key in ['stone','stone_light','stone_dark','wood','wood_light','plaster','cream','oak_mid','oak_light','oak_dark']:
  r=np.random.default_rng(i*97+sum(map(ord,key)));a=r.normal(size=(96,96));n=gaussian_filter(a,(9,.6) if 'wood' in key or 'oak' in key else 1);n/=n.std();b=gaussian_filter(a,7);b/=b.std();v=1+.04*n+.04*b;u.T[key]=Image.fromarray(np.uint8(np.clip(np.array(P[key])[None,None,:]*v[:,:,None]*255,0,255)))
def uv():
 for q,k in parts:
  if k in u.T and not isinstance(q.visual,trimesh.visual.TextureVisuals):
   v=q.vertices;xy=np.column_stack((v[:,0]+.47*v[:,1],v[:,2]+.38*v[:,1]));q.visual=trimesh.visual.TextureVisuals(uv=(xy-xy.min(0))/np.maximum(np.ptp(xy,axis=0),.04))
def curved(w,dep,z,rise,color):
 start=len(parts);u.roof(w,dep,z,rise,color)
 for j in range(start,len(parts)):
  q,k=parts[j]
  if '_tile_' not in k:
   # Refine long roof edges before bending so gable panels and trim follow the profile.
   for _ in range(3):
    if q.edges_unique_length.max()<=.55:break
    q=q.subdivide()
   parts[j]=(q,k)
  v=q.vertices.copy();t=np.clip(abs(v[:,0])/(w/2+.24),0,1);v[:,2]+=.20*rise*np.sin(np.pi*t)*np.clip((v[:,2]-z+.05)/max(rise*.28,.1),0,1);q.vertices=v
def hip(w,dep,z,rise,color):
 hx=w/2+.36;hy=dep/2+.36;tx=hx*.30;ty=hy*.35;rng=random.Random(424);C=np.array([[-hx,-hy],[hx,-hy],[hx,hy],[-hx,hy]]);T=np.array([[-tx,-ty],[tx,-ty],[tx,ty],[-tx,ty]])
 hull([(x,y,z-.04) for x,y in C]+[(x,y,z+rise) for x,y in T],'wood')
 for i in range(4):
  j=(i+1)%4
  def pt(t,s,o):
   a=(1-t)*C[i]+t*T[i];b=(1-t)*C[j]+t*T[j];x,y=(1-s)*a+s*b;return (x,y,z+t*rise+o)
  rows=math.ceil(math.hypot(rise,np.linalg.norm(C[i]-T[i]))/.34)
  for k in range(rows):
   a=k/rows;b=min(1,(k+1)/rows+.022);L=np.linalg.norm(np.array(pt((a+b)/2,1,0))-np.array(pt((a+b)/2,0,0)));n=max(2,math.ceil(L/.36))
   for c in range(n):hull([pt(t,s,o) for t in (a,b) for s in (c/n+.003/n,(c+1)/n-.003/n) for o in (.045,.14)],f'{color}_tile_{rng.randrange(5)}')
  mid=(C[i]+C[j])/2;L=np.linalg.norm(C[j]-C[i]);box((*mid,z+.015),(L+.12,.16,.20) if i%2==0 else (.16,L+.12,.20),'wood',.02)
  q=trimesh.creation.cylinder(radius=.105,segment=[[ *C[i],z+.16],[*T[i],z+rise+.16]],sections=12);parts.append((q,color))
 box((0,0,z+rise+.09),(2*tx+.14,2*ty+.14,.18),color,.035)
 box((0,0,z+rise+.42),(tx*1.16,ty*1.16,.5),'glass',.02)
 for x in [-tx*.55,tx*.55]:
  for y in [-ty*.55,ty*.55]:box((x,y,z+rise+.46),(.13,.13,.68),'wood',.015)
 hull([(x,y,z+rise+.78) for x in [-tx*.77,tx*.77] for y in [-ty*.77,ty*.77]]+[(0,0,z+rise+1.42)],color)
def balcony(w,y,z):
 box((0,y,z),(w,1.12,.19),'stone_light',.035)
 for x in [-w*.35,w*.35]:hull([(x+a,Y,Z) for a in [-.13,.13] for Y,Z in [(y+.5,z-.65),(y+.5,z-.1),(y-.48,z-.1)]],'stone_light')
 for x in np.linspace(-w/2+.1,w/2-.1,11):box((x,y-.49,z+.49),(.065,.065,.84),'iron',.009)
 for zz in [z+.14,z+.90]:box((0,y-.49,zz),(w,.09,.09),'iron',.01)
 for x in [-w/2+.06,w/2-.06]:
  for yy in np.linspace(y-.47,y+.45,4):box((x,yy,z+.49),(.065,.065,.84),'iron',.009)
  box((x,y,z+.90),(.09,1,.09),'iron',.01)
def tower(x,y,r,h,color):
 n=24;rows=math.ceil(h/.32);rng=random.Random(123);q=trimesh.creation.cylinder(radius=r-.035,height=h,sections=48);q.apply_translation((x,y,h/2));parts.append((q,'mortar'))
 for j in range(rows):
  for k in range(n):
   a=2*math.pi*(k+.5*(j%2))/n+.009;b=a+2*math.pi/n-.018;hull([(x+rr*math.cos(t),y+rr*math.sin(t),zz) for rr in [r-.06,r+.012] for t in [a,b] for zz in [j*h/rows+.009,(j+1)*h/rows-.009]],rng.choices(['stone','stone_light','stone_dark'],[8,2,1])[0])
 for z in [.15,h*.53,h-.13]:
  q=trimesh.creation.cylinder(radius=r+.10,height=.17,sections=48);q.apply_translation((x,y,z));parts.append((q,'stone_light'))
 R=r+.29;rise=r*2.15;hull([(x+R*math.cos(t),y+R*math.sin(t),h) for t in np.linspace(0,2*math.pi,48,endpoint=False)]+[(x,y,h+rise)],'wood')
 for row in range(10):
  a=row/10;b=min(.985,(row+1)/10+.02);n2=max(6,math.ceil(2*math.pi*R*(1-a)/.31))
  for k in range(n2):
   t=2*math.pi*(k+.5*(row%2))/n2+.008;v=t+2*math.pi/n2-.016;hull([(x+(R*(1-tt)+o)*math.cos(A),y+(R*(1-tt)+o)*math.sin(A),h+tt*rise+.04) for tt in [a,b] for o in [.025,.09] for A in [t,v]],f'{color}_tile_{rng.randrange(5)}')
 d.ball((x,y,h+rise+.11),(.105,.105,.14),'gold');box((x,y,h+rise+.27),(.075,.075,.25),'gold',.012)
 for zz in [h*.34,h*.76]:
  for theta in [-math.pi/2,0,math.pi/2,math.pi]:
   n0=len(parts);box((0,0,0),(.29,.09,.73),'glass',.014)
   for xx in [-.19,.19]:box((xx,-.02,0),(.085,.12,.9),'stone_light',.012)
   for z in [-.42,.42]:box((0,-.03,z),(.46,.15,.09),'stone_light',.014)
   d.move(n0,(x+(r+.04)*math.cos(theta),y+(r+.04)*math.sin(theta),zz),theta+math.pi/2)
def awning(x,w,y,z,color):
 for xx in [-w/2+.13,w/2-.13]:box((x+xx,y-.75,1.24),(.13,.13,2.48),'wood',.018)
 for i in range(10):box((x-w/2+(i+.5)*w/10,y-.30,z),(w/10-.009,1.38,.08),color if i%2 else 'cream',.009)
 box((x,y-.99,z-.12),(w,.11,.19),'wood_light',.012)
RECIPES=[('Lower district residence',6,6,['stone','timber'],[['door','window'],['window','window']],['window','window'],2.35,'roof','curved'),('Merchant guildhouse',9,6,['stone','timber'],[['window','door','window'],['window','door','window']],['window','window'],2.7,'roof','gable'),('Imperial garden manor',9,9,['imperial','imperial'],[['gothic','door','gothic'],['gothic','door','gothic']],['gothic','gothic'],2.35,'green','hip'),('Radawn watch residence',6,6,['stone','imperial'],[['door','gothic'],['gothic','gothic']],['gothic','gothic'],2.25,'blue','curved')]
def build(i):
 name,w,dep,styles,front,side,rise,color,roof=RECIPES[i];parts.clear();profile(i);d.roof={'gable':u.roof,'curved':curved,'hip':hip}[roof];d.building(w,dep,styles,front,side,rise,color)
 for x in [-w/2+.11,w/2-.11]:
  for y in [-dep/2,dep/2]:
   for z in np.arange(.25,len(styles)*3,.58):box((x,y,z),(.36,.40,.50),'stone_light',.024)
 if i==0:awning(-1.5,2.65,-dep/2-.12,2.55,'roof')
 if i==1:
  balcony(3.15,-dep/2-.62,3.0);awning(0,2.5,-dep/2-.18,2.56,'green')
  for x in [-3,3]:box((x,-dep/2-.24,4.4),(.58,.06,1.27),'banner')
 if i==2:
  balcony(3.65,-dep/2-.67,3.0)
  for x in [-1.85,1.85]:p.place('column',(x,-dep/2-.88,0))
  for x in [-3.6,3.6]:
   box((x,-dep/2-.75,.34),(.8,.6,.68),'stone_light',.035);d.ball((x,-dep/2-.75,.82),(.46,.35,.31),'green')
 if i==3:tower(w/2+.88,dep/2-1.1,1.18,6.7,'blue')
 uv();return list(parts)
if __name__=='__main__':
 stats=[]
 for i in map(int,sys.argv[1:] or range(4)):
  model=build(i);name,w,dep,styles,front,side,rise,color,roof=RECIPES[i];assert all(len(q.faces)>0 and np.isfinite(q.vertices).all() for q,_ in model);tiles=[q for q,k in model if '_tile_' in k];assert all(q.is_watertight for q in tiles)
  s=trimesh.Scene()
  for k,q in u.combine(model).items():s.add_geometry(q,geom_name=k)
  s.export(O/f'{i+1}.glb');assert len(trimesh.load(O/f'{i+1}.glb',force='scene').geometry)>0
  d.person(-.6,-dep/2-1.65,1.75);d.person(.45,-dep/2-1.7,1.65);box((0,0,-.36),(w+6.4,dep+6,.2),'ground',.04);uv();h=6+rise+1
  u.render(parts,O/f'{i+1}.png',(w*1.25+6,-dep*1.6-5,h*.75+4),(.2,0,h*.41),max(w,dep,h)*.64+1,1300,1050);Image.open(O/f'{i+1}.png').convert('RGB').save(O/f'{i+1}.jpg',quality=94)
  stat=dict(name=name,roof=roof,triangles=sum(len(q.faces) for q,_ in model),components=len(model),watertight_tiles=len(tiles));(O/f'{i+1}.json').write_text(json.dumps(stat,indent=2));print(stat,flush=True)
