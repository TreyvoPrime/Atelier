'''Buildsona V6: interior-aware modular architecture, separate door pivots, courtyard assemblies.'''
import sys,math,json
from pathlib import Path
import numpy as np,trimesh
from PIL import Image
O=Path(__file__).resolve().parent
sys.path.insert(0,str(O.parent/'buildsona_v5'))
import v5 as v
u=v.u;d=v.d;p=v.p;parts=v.parts;box=v.box
G=[];doors=[];rooms=[]
def group(tag,f):
 n=len(parts);f();G.append((tag,n,len(parts)))
def reset(i):
 parts.clear();G.clear();doors.clear();rooms.clear();v.profile(i)
def floor(a,b,c,e,z,stone=False):
 if b-a<.02 or e-c<.02:return
 box(((a+b)/2,(c+e)/2,z-.146),(b-a,e-c,.188),'stone_dark' if stone else 'wood',.01)
 nx=math.ceil((b-a)/(.5 if stone else .29));ny=math.ceil((e-c)/(.5 if stone else 1.4));dx=(b-a)/nx;dy=(e-c)/ny
 for i in range(nx):
  for j in range(ny):box((a+(i+.5)*dx,c+(j+.5)*dy,z-.027),(dx-.009,dy-.009,.054),(['stone','stone_light','stone'] if stone else ['oak_mid','oak_light','oak_dark'])[(i+j*7)%3],.005)
def panel(w,style,k,pos,yaw,seed):
 if k!='door':d.module(w,style,k,pos,yaw,seed);return
 n=len(parts);a=.69;h=2.45;trim='wood' if style=='timber' else 'stone_light'
 for x0,x1,z0,z1 in [(-w/2,-a,0,3),(a,w/2,0,3),(-a,a,h,3)]:
  if style=='stone':p.masonry(x0,x1,z0,z1,seed=seed+int(x0*50+100))
  else:box(((x0+x1)/2,0,(z0+z1)/2),(x1-x0,.32,z1-z0),'plaster' if style=='timber' else 'cream',.015)
 for x in [-a+.065,a-.065]:box((x,0,h/2),(.13,.38,h),trim,.02)
 box((0,0,h-.065),(2*a-.26,.38,.13),trim,.02);box((0,0,2.94),(w,.38,.12),trim,.012);d.move(n,pos,yaw)
 n=len(parts)
 for i in range(6):box(((i+.5)*.18,0,1.17),(.173,.115,2.27),'oak_mid' if i%2 else 'oak_light',.01)
 for z in [.45,1.8]:box((.54,-.072,z),(1.02,.04,.09),'iron',.006)
 box((.96,-.105,1.05),(.13,.09,.08),'iron',.01)
 local=[(q.copy(),k) for q,k in parts[n:]];hinge=np.array(pos)+np.array([-.54*math.cos(yaw),-.54*math.sin(yaw),0]);angle=88
 d.move(n,hinge,yaw+math.radians(angle));doors.append(dict(id=f'door_{len(doors):02d}',hinge=hinge.tolist(),yaw=yaw,angle_deg=angle,clear_frame_width=1.12,clear_frame_height=2.32,start=n,end=len(parts),local=local))
def staircase(cx,cy):
 x=cx+1.95;start=cy-2.35;run=4.8;n=17;step=run/n;h=3/n
 for i in range(n):
  y=start+(i+.5)*step;z=(i+1)*h;box((x,y,z-.085),(1.18,step+.015,.17),'oak_light',.012);box((x,y-step/2+.04,z-h/2),(1.12,.075,h),'wood',.008)
  if i%3==0 or i==n-1:box((x-.57,y,z+.43),(.09,.09,.86),'wood',.012)
 for xx,zz,mat in [(x-.46,1.34,'wood'),(x+.46,1.34,'wood'),(x-.57,2.36,'wood_light')]:
  q=trimesh.creation.box(extents=(.11,math.hypot(run,3),.15));q.apply_transform(trimesh.transformations.rotation_matrix(math.atan2(3,run),[1,0,0]));q.apply_translation((xx,start+run/2,zz));parts.append((q,mat))
 for xx in [cx+1.23,cx+2.67]:
  for y in np.linspace(cy-2.55,cy+2.42,10):box((xx,y,3.44),(.075,.075,.88),'wood',.008)
  box((xx,cy-.06,3.9),(.10,5.05,.10),'wood_light',.01)
 for xx in np.linspace(cx+1.23,cx+2.67,6):box((xx,cy-2.55,3.44),(.075,.075,.88),'wood',.008)
 box((cx+1.95,cy-2.55,3.9),(1.54,.10,.10),'wood_light',.01)
def room(name,cx,cy,w,dep,styles,roof,color,front,back=None,right=None,left=None,stair=False):
 nx=round(w/3);ny=round(dep/3);x0=cx-w/2;x1=cx+w/2;y0=cy-dep/2;y1=cy+dep/2;levels=len(styles);rooms.append(dict(name=name,center=[cx,cy],size=[w,dep],levels=levels,stairs=stair))
 group(name+'/ground',lambda:floor(x0-.12,x1+.12,y0-.12,y1+.12,0,levels==1))
 for level,style in enumerate(styles):
  z=level*3
  if level:
   def upper():
    a,b,c,e=cx+1.23,cx+2.67,cy-2.6,cy+2.45
    for r in ([(x0+.16,a,y0+.16,y1-.16),(b,x1-.16,y0+.16,y1-.16),(a,b,y0+.16,c),(a,b,e,y1-.16)] if stair else [(x0+.16,x1-.16,y0+.16,y1-.16)]):floor(*r,z)
   group(name+'/upper',upper)
  for face,count,span,origin,yaw,arr in [('front',nx,w+.32,(cx,y0),0,front),('back',nx,w+.32,(cx,y1),math.pi,back),('right',ny,dep-.32,(x1,cy),math.pi/2,right),('left',ny,dep-.32,(x0,cy),-math.pi/2,left)]:
   types=arr[level] if arr and level<len(arr) else ['window']*count;assert len(types)==count
   def walls():
    for i,k in enumerate(types):
     off=(i+.5)*span/count-span/2;panel(span/count,style,k,(origin[0]+math.cos(yaw)*off,origin[1]+math.sin(yaw)*off,z),yaw,57+i+level*15)
   group(name+'/'+face+str(level),walls)
  if level:
   def bands():
    for y in [y0,y1]:box((cx,y,z),(w+.46,.46,.17),'wood',.018)
    for x in [x0,x1]:box((x,cy,z),(.46,dep,.17),'wood',.018)
   group(name+'/bands',bands)
 if stair:group(name+'/stairs',lambda:staircase(cx,cy))
 def top():
  n=len(parts);{'gable':u.roof,'curved':v.curved,'hip':v.hip}[roof](w,dep,levels*3,2.1 if w<=6 else 2.6,color);d.move(n,(cx,cy,0))
 group(name+'/roof',top)
def table(x,y):
 box((x,y,.77),(1.5,.8,.095),'oak_light',.02)
 for a in [-1,1]:
  for b in [-1,1]:box((x+a*.62,y+b*.29,.37),(.11,.11,.74),'wood',.014)
 for s in [-1,1]:
  yy=y+s*.69;box((x,yy,.44),(1.5,.31,.10),'oak_mid',.014)
  for xx in [-.63,.63]:box((x+xx,yy,.21),(.11,.11,.42),'wood',.012)
def bed(x,y,z):
 box((x,y,z+.25),(1.24,2.05,.42),'wood',.035);box((x,y,z+.51),(1.15,1.96,.21),'cream',.035);box((x,y-.25,z+.65),(1.13,1.28,.13),'green',.035);box((x,y+.70,z+.65),(.87,.34,.15),'cream',.035);box((x,y+1,z+.63),(1.28,.13,1.05),'oak_mid',.03)
def inn():
 room('inn',0,0,9,9,['stone','timber'],'curved','roof',[['window','door','window'],['window','window','window']],back=[['window','door','window']],stair=True)
 def lower():
  for x,y in [(-2.9,-2.3),(-.9,-2.3),(-2.9,1.2),(-.9,1.2)]:table(x,y)
  box((-3.55,3.35,.52),(1.1,1.55,1.04),'wood',.025);box((-3.55,3.35,1.08),(1.23,1.66,.12),'oak_light',.02)
 def upper():
  for y in [-2.85,1.65]:bed(-3.25,y,3);bed(-.85,y,3)
  for lo,hi,z0,z1 in [(-4.3,-2.4,0,2.8),(-1.1,1.1,0,2.8),(-2.4,-1.1,2.35,2.8)]:box(((lo+hi)/2,0,3+(z0+z1)/2),(hi-lo,.15,z1-z0),'plaster',.012)
  for x in [-4.23,-2.4,-1.1,1.04]:box((x,0,4.4),(.12,.20,2.8),'wood',.012)
 group('inn/furniture0',lower);group('inn/furniture1',upper);group('inn/awning',lambda:v.awning(0,2.7,-4.65,2.58,'green'))
def yard():
 room('west house',-4.5,1.2,6,9,['stone','timber'],'curved','roof',[['door','window'],['window','window']],right=[['door','window','window']],stair=True)
 room('north hall',2,6.4,6,4.5,['imperial'],'hip','green',[['door','gothic']],back=[['gothic','gothic']])
 room('east shop',5.8,-.4,3,6,['stone'],'gable','blue',[['door']],left=[['door','window']])
 floor(-1.3,4.2,-3.4,4.2,-.01,True)
 for x in [-.95,1.45,3.85]:
  for y in [2.05,3.3]:p.place('column',(x,y,0))
 box((1.45,2.68,2.95),(5.35,1.62,.22),'wood',.02)
 for j in range(16):box((-1.14+(j+.5)*5.18/16,2.68,3.10),(5.18/16-.008,1.75,.12),'green',.018)
 for i in range(16):
  t=i*2*math.pi/16;q=trimesh.creation.box(extents=(.28,.22,.58));q.apply_transform(trimesh.transformations.rotation_matrix(t+math.pi/2,[0,0,1]));q.apply_translation((1.4+.65*math.cos(t),-.2+.65*math.sin(t),.29));parts.append((q,'stone_light'))
 q=trimesh.creation.cylinder(radius=.59,height=.09,sections=32);q.apply_translation((1.4,-.2,.21));parts.append((q,'glass'))
 for x,y in [(-.75,-2.7),(3.5,-2.6)]:box((x,y,.27),(.75,.75,.54),'stone_light',.035);d.ball((x,y,.73),(.42,.42,.38),'green')
def export(name):
 v.uv();model=list(parts);scene=trimesh.Scene();excluded={i for a in doors for i in range(a['start'],a['end'])}
 for key,q in u.combine([q for i,q in enumerate(model) if i not in excluded]).items():scene.add_geometry(q,geom_name=key,node_name='structure_'+key)
 for a in doors:
  local=a['local'];parts[:]=local;v.uv();parts[:]=model
  t=trimesh.transformations.rotation_matrix(a['yaw']+math.radians(a['angle_deg']),[0,0,1]);t[:3,3]=a['hinge'];scene.graph.update(frame_to=a['id'],frame_from=scene.graph.base_frame,matrix=t)
  for key,q in u.combine(local).items():scene.add_geometry(q,geom_name=a['id']+'_'+key,node_name=a['id']+'_'+key,parent_node_name=a['id'])
 scene.export(O/(name+'.glb'));loaded=trimesh.load(O/(name+'.glb'),force='scene');assert all(a['id'] in loaded.graph.nodes for a in doors);assert all(np.isfinite(q.vertices).all() and len(q.faces)>0 for q,k in model);tiles=[q for q,k in model if '_tile_' in k];assert all(q.is_watertight for q in tiles)
 meta=dict(name=name,units='meters',rooms=rooms,doors=[{k:v for k,v in a.items() if k not in ('local','start','end')} for a in doors],components=len(model),triangles=sum(len(q.faces) for q,k in model),watertight_tiles=len(tiles));(O/(name+'.json')).write_text(json.dumps(meta,indent=2));print(name,meta['triangles'],len(tiles),len(doors),flush=True);return model
def render(name,items,cam,foc,scale,w=1350,h=1050):
 saved=list(parts);parts[:]=items;v.uv();u.render(parts,O/(name+'.png'),cam,foc,scale,w,h);parts[:]=saved;Image.open(O/(name+'.png')).convert('RGB').save(O/(name+'.jpg'),quality=94)
def cut(model,level):
 remove=set()
 for tag,l,r in G:
  bad=any(x in tag for x in (['/roof','/front','/right','/upper','/bands','/back1','/left1','/furniture1','/awning'] if level==0 else ['/roof','/front1','/right1','/awning']))
  if bad:remove.update(range(l,r))
 return [(q,k) for i,(q,k) in enumerate(model) if i not in remove and (q.bounds[0,2]<3.05 if level==0 else q.bounds[1,2]>2.95)]
if __name__=='__main__':
 reset(1);inn();model=export('guild_inn');d.person(-.8,-6,1.75);d.person(.6,-6,1.65);box((0,0,-.15),(14,14,.25),'ground',.03);render('guild_inn',list(parts),(16,-20,14),(0,0,3.6),7.5)
 render('ground_cutaway',cut(model,0),(13,-16,13),(0,0,1.3),6.6);render('upper_cutaway',cut(model,1),(13,-16,17),(0,0,4.1),6.6)
 reset(2);yard();model=export('courtyard');d.person(0,-2,1.75);d.person(2.5,-1.2,1.65);box((0,2,-.14),(21,18,.23),'ground',.03);render('courtyard',list(parts),(20,-23,19),(0,2.3,3),9.5,1550,1150)
