import sys,math,random,inspect,json
from pathlib import Path
import numpy as np,trimesh,vtk
from PIL import Image
from scipy.ndimage import gaussian_filter
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
O=Path(__file__).parent;sys.path[:0]=[str(O.parent/'buildsona_next'),str(O.parent/'buildsona_demo')]
import demo as d
p=d.p;P=p.P;parts=p.parts;box=p.box;hull=d.hull
T={}
for col in ['roof','blue','green']:
 for k in range(5):
  key=f'{col}_tile_{k}';P[key]=tuple(np.array(P[col])*(.87+.065*k));r=np.random.default_rng(19+k);n=gaussian_filter(r.normal(size=(96,96)),2);n/=n.std();b=gaussian_filter(r.normal(size=(96,96)),9);b/=b.std();y,x=np.mgrid[:96,:96];edge=np.minimum.reduce([x,y,95-x,95-y]);v=1+.07*n+.085*b+.02*r.normal(size=(96,96))-.15*np.exp(-edge/4);T[key]=Image.fromarray(np.uint8(np.clip(np.array(P[key])[None,None,:]*v[:,:,None]*255,0,255)))
P.update({'oak_mid':(.35,.21,.12),'oak_light':(.43,.27,.15),'oak_dark':(.28,.16,.09),'vent':(.09,.11,.12)})
def beam(a,b,y,depth,width,mat):
 x,z=a;X,Z=b;box(((x+X)/2,y,(z+Z)/2),(width,depth,math.hypot(X-x,Z-z)),mat,.015,math.atan2(X-x,Z-z))
def tile(s,a,b,lo,hi,z,rise,slope,key):
 v=[]
 for x in [a,b]:
  for j in range(7):
   t=j/6;y=lo+(hi-lo)*t;zz=z+rise-slope*x+.16+.045*math.sin(math.pi*t)+.02*(x-a)/(b-a);v.extend([(s*x,y,zz),(s*x,y,zz-.065)])
 q=trimesh.convex.convex_hull(v);q.visual=trimesh.visual.TextureVisuals(uv=np.column_stack([(s*q.vertices[:,0]-a)/(b-a),(q.vertices[:,1]-lo)/(hi-lo)]));parts.append((q,key))
def roof(w,d,z,rise,color):
 h=w/2+.24;over=.35;run=h+over;slope=rise/h;length=d+2*over;rng=random.Random(118)
 hull([(x,y,zz) for y in [-d/2-.17,d/2+.17] for x,zz in [(-h,z-.07),(h,z-.07),(0,z+rise)]],'plaster')
 for s in [-1,1]:
  hull([(s*x,y,z+rise-slope*x+off) for x in [-.025,run] for y in [-length/2,length/2] for off in [0,.14]],'wood');e=z-slope*over
  box((s*(h+over/2),0,e+.025),(over+.08,length,.10),'wood_light',.01);box((s*run,0,e+.1),(.15,length,.23),'wood',.02)
  rows=math.ceil(run/.32);dx=run/rows;dy=.35
  for i in range(rows):
   a=i*dx;b=min(run,(i+1)*dx+.035);edges=[-length/2];cursor=-length/2+(dy/2 if i%2 else dy)
   while cursor<length/2-.08:edges.append(cursor);cursor+=dy
   edges.append(length/2)
   for lo,hi in zip(edges,edges[1:]):tile(s,a,b,lo+.004,hi-.004,z,rise,slope,f'{color}_tile_{rng.choices(range(5),[1,3,5,3,1])[0]}')
  for sign in [-1,1]:
   y=sign*(length/2+.02);beam((0,z+rise+.1),(s*run,e+.1),y,.16,.23,'wood');beam((0,z+rise+.15),(s*run,e+.15),y+sign*.084,.065,.075,'wood_light')
  for y in np.arange(-length/2+.21,length/2-.15,.58):box((s*(run-.10),float(y),e-.035),(.36,.105,.105),'wood',.012)
 count=math.ceil(length/.43)
 for i in range(count):box((0,-length/2+(i+.5)*length/count,z+rise+.22),(.27,length/count+.015,.19),color,.039)
 for sign in [-1,1]:
  y=sign*(d/2+.19);face=y+sign*.064;timber=color=='roof';trim='wood' if timber else 'stone_light'
  if timber:
   cols=math.ceil(w/.24);dx=w/cols
   for j in range(cols):
    a=-h+j*dx+.008;b=-h+(j+1)*dx-.008;za=max(.018,rise-slope*abs(a));zb=max(.018,rise-slope*abs(b));hull([(x,Y,Z) for Y in [y,face] for x,Z in [(a,z),(b,z),(b,z+zb),(a,z+za)]],rng.choice(['oak_mid','oak_light','oak_mid','oak_dark']))
  else:
   rows=math.ceil(rise/.24);rh=rise/rows
   for i in range(rows):
    lo=i*rh+.008;hi=(i+1)*rh-.008;lim=h*(1-lo/rise);x=-lim
    while x<lim-.02:
     end=min(lim,x+rng.uniform(.35,.58));a=x+.007;b=end-.007;x=end
     if b<=a:continue
     za=max(lo,min(hi,rise-slope*abs(a)));zb=max(lo,min(hi,rise-slope*abs(b)))
     if max(za,zb)<=lo+.001:continue
     hull([(X,Y,z+Z) for X,Z in [(a,lo),(b,lo),(b,zb),(a,za)] for Y in [y,face]],rng.choice(['stone','stone_light','stone','stone']))
  yy=face+sign*.055;beam((-h,z+.08),(0,z+rise-.015),yy,.14,.18,trim);beam((h,z+.08),(0,z+rise-.015),yy,.14,.18,trim);beam((-h+.08,z+.075),(h-.08,z+.075),yy,.15,.18,trim)
  if timber:
   for s in [-1,1]:
    x=s*h*.66;beam((x,z+.12),(x,z+rise-slope*abs(x)-.045),yy,.12,.11,'wood');beam((s*h*.63,z+.15),(s*h*.26,z+rise*.54),yy,.12,.105,'wood_light')
  else:
   for x in np.arange(-h+.30,h-.19,.38):box((float(x),yy,z+.15),(.19,.18,.15),'stone_light',.016)
  rad=min(.27,rise*.19);cz=z+rise*.48;vy=yy+sign*.10
  if timber:
   box((0,vy,cz),(rad*2,.07,rad*2.2),'vent',.018)
   for x in [-rad,rad]:box((x,vy+sign*.03,cz),(.07,.09,rad*2.35),'wood_light',.012)
   for zz in [cz-rad*1.1,cz+rad*1.1]:box((0,vy+sign*.03,zz),(rad*2.25,.09,.075),'wood_light',.012)
   for k in range(4):box((0,vy+sign*.055,cz+(k-1.5)*rad*.46),(rad*1.65,.055,.035),'oak_light',.005)
  else:
   q=trimesh.creation.cylinder(radius=rad,height=.065,sections=24);q.apply_transform(trimesh.transformations.rotation_matrix(math.pi/2,[1,0,0]));q.apply_translation((0,vy,cz));parts.append((q,'vent'))
   for i in range(12):
    A=2*math.pi*i/12;B=2*math.pi*(i+1)/12;hull([(r*math.cos(t),Y,cz+r*math.sin(t)) for r in [rad,rad+.075] for t in [A+.012,B-.012] for Y in [vy,vy+sign*.085]],'stone_light')
   box((0,vy+sign*.07,cz),(.045,.06,rad*1.9),'iron',.006);box((0,vy+sign*.07,cz),(rad*1.9,.06,.045),'iron',.006)
def combine(items):
 result={}
 for key in sorted(set(m for _,m in items)):
  meshes=[q for q,m in items if m==key];q=trimesh.util.concatenate(meshes)
  if key in T:q.visual=trimesh.visual.TextureVisuals(uv=np.concatenate([m.visual.uv for m in meshes]),material=trimesh.visual.material.PBRMaterial(name=key,baseColorTexture=T[key],roughnessFactor=.86))
  else:q.visual=trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(name=key,baseColorFactor=[*P[key],1],roughnessFactor=.82))
  result[key]=q
 return result
src=inspect.getsource(p.render).replace('combined(items)','combine(items)').replace('r.AddActor(a)','''\n        if m in T:
            tc=numpy_to_vtk(np.asarray(q.visual.uv,dtype=np.float32),deep=True);tc.SetName('UV');poly.GetPointData().SetTCoords(tc)
            im=np.asarray(T[m]);data=vtk.vtkImageData();data.SetDimensions(im.shape[1],im.shape[0],1);data.GetPointData().SetScalars(numpy_to_vtk(np.ascontiguousarray(im[::-1].reshape(-1,3)),deep=True));tex=vtk.vtkTexture();tex.SetInputData(data);tex.InterpolateOn();a.SetTexture(tex);pr.SetColor(1,1,1)
        r.AddActor(a)''')
exec(src)
def jpg(name,cam,foc,scale,w=1300,h=1000):
 render(parts,O/(name+'.png'),cam,foc,scale,w,h);Image.open(O/(name+'.png')).convert('RGB').save(O/(name+'.jpg'),quality=94)
if __name__=='__main__':
 d.roof=roof;stats=[]
 for i in map(int,sys.argv[1:] or ['0']):
  name,w,dep,styles,f,side,rise,color=d.S[i];parts.clear();d.building(w,dep,styles,f,side,rise,color);d.extras(i);model=list(parts);s=trimesh.Scene()
  for key,q in combine(model).items():s.add_geometry(q,geom_name=key)
  s.export(O/f'{i+1}.glb');loaded=trimesh.load(O/f'{i+1}.glb',force='scene');assert len(loaded.geometry)>0
  tiles=[q for q,m in model if m in T];assert all(q.is_watertight for q in tiles)
  d.person(-.55,-dep/2-.95,1.75);d.person(.45,-dep/2-1,1.65);box((0,0,-.36),(w+5,dep+5,.2),'ground',.04);h=len(styles)*3+rise+.3
  jpg(str(i+1),(w*1.2+5,-dep*1.6-4,h*.75+3),(0,0,h*.39),max(w,dep,h)*.64+1)
  if i==0:
   jpg('front_detail',(4,-12,6),(0,-2.7,3.5),1.8);jpg('rear_detail',(-4,12,6),(0,2.7,3.5),1.8);jpg('tile_detail',(8,-6,8),(1,0,3.9),1.5)
  stats.append(dict(name=name,tiles=len(tiles),triangles=sum(len(q.faces) for q,_ in model),tile_meshes_closed=True));print(stats[-1],flush=True)
 (O/'stats.json').write_text(json.dumps(stats,indent=2))
