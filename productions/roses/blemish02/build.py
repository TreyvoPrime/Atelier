import bpy as b,os
from math import *
from mathutils import Vector
os.chdir(os.path.dirname(__file__))
b.ops.wm.read_factory_settings(use_empty=True)
scene=b.context.scene
def group(n):
 global col
 col=b.data.collections.new(n);scene.collection.children.link(col)
def dye(n,c,metal=0,rough=.55):
 m=b.data.materials.new(n);m.diffuse_color=(*[(int(c[j:j+2],16)/255)**2.2 for j in (0,2,4)],1);m.metallic=metal;m.roughness=rough;m.use_backface_culling=False;return m
skin=dye('Porcelain','ffc8bb'); blush=dye('Rosewood','a44555');ink=dye('Aubergine','321525');iris=dye('Berry','ad3755');white=dye('Pearl','fff4ee')
iv=dye('Ivory faille','f3e9df');edge=dye('Warm seam','b78c84');rose=dye('Dusty rose','c65383');wine=dye('Burgundy','70263f');leather=dye('Oxblood','391827');silver=dye('Silver','bfc0c8',.58,.28);steel=dye('Engraving','80636b',.35)
pink=[dye('Strawberry '+str(i),c) for i,c in enumerate(['a93859','cc506d','e7758e','f895a4','ffb2bc'])]
def grid(n,fn,m,U=24,V=16,loop=False,sub=0):
 w=U if loop else U+1
 vs=[fn(i/U,j/V) for j in range(V+1) for i in range(w)]
 fs=[(j*w+i,j*w+(i+1)%w,(j+1)*w+(i+1)%w,(j+1)*w+i) for j in range(V) for i in range(U)]
 data=b.data.meshes.new(n);data.from_pydata(vs,[],fs);data.update();o=b.data.objects.new(n,data);col.objects.link(o);data.materials.append(m)
 for f in data.polygons:f.use_smooth=True
 if sub:q=o.modifiers.new('Polish','SUBSURF');q.levels=sub;q.render_levels=sub
 return o
def ball(n,p,r,m):
 x,y,z=p;a,h,c=r
 return grid(n,lambda u,v:(x+a*sin(tau*u)*sin(pi*v),y-h*cos(tau*u)*sin(pi*v),z-c*cos(pi*v)),m,14,10,True)
def loft(n,rows,m,sub=1):
 def fn(u,v):
  z,x,y,w,h=rows[round(v*(len(rows)-1))]
  return x+w*sin(tau*u),y-h*cos(tau*u),z
 return grid(n,fn,m,32,len(rows)-1,True,sub)
def stroke(n,pts,r,m):
 c=b.data.curves.new(n,'CURVE');c.dimensions='3D';c.resolution_u=8;c.bevel_depth=r;c.bevel_resolution=2;c.use_fill_caps=True
 a=c.splines.new('BEZIER');a.bezier_points.add(len(pts)-1)
 for bp,p in zip(a.bezier_points,pts):
  bp.co=p[:3];bp.handle_left_type=bp.handle_right_type='AUTO';bp.radius=p[3] if len(p)>3 else 1
 o=b.data.objects.new(n,c);col.objects.link(o);c.materials.append(m)
def path(n,f,m,r=.002):stroke(n,[f(j/16) for j in range(17)],r,m)
def G(t):return exp(-t*t)
group('01 | Expression')
# chin to crown
rows=[(2.098,.008,.018,-.084),(2.111,.037,.05,-.058),(2.14,.075,.085,-.028),(2.185,.111,.109,-.005),(2.232,.138,.127,.006),(2.298,.144,.135,.01),(2.355,.141,.125,.012),(2.41,.114,.108,.014),(2.451,.062,.062,.02),(2.46,.002,.002,.02)]
def profile(z):
 j=next((k for k in range(len(rows)-1) if rows[k+1][0]>=z),len(rows)-2)
 a,c=rows[j:j+2];h=c[0]-a[0];t=(z-a[0])/h
 def slope(k,l):
  p,q=rows[max(k-1,0)],rows[min(k+1,len(rows)-1)]
  return (q[l]-p[l])/(q[0]-p[0])
 return [a[l]+(c[l]-a[l])*t*t*(3-2*t)+t*(1-t)*h*((1-t)*slope(j,l)-t*slope(j+1,l)) for l in (1,2,3)]
def relief(x,z):
 return -.019*G(x/.014)*G((z-2.204)/.014)-.011*G(x/.013)*G((z-2.227)/.036)-.007*G(x/.039)*G((z-2.164)/.021)-.006*G((abs(x)-.068)/.033)*G((z-2.215)/.028)+.005*G((abs(x)-.063)/.036)*G((z-2.25)/.019)
def front(x,z):
 w,h,y=profile(z);return y-h*sqrt(max(0,1-(x/w)**2))+relief(x,z)
def head(u,v):
 z=2.098+.362*v;w,h,y=profile(z);x=w*sin(tau*u);c=cos(tau*u)
 return x,y-h*c+(relief(x,z) if c>0 else 0),z
grid('Blemish',head,skin,88,80,True)
loft('Neck',[(1.97,0,.02,.085,.08),(2.08,0,.018,.059,.061),(2.19,0,.015,.071,.07)],skin)
for d in [-1,1]:
 ball('Ear',(d*.134,.006,2.213),(.024,.018,.04),skin)
 def eye(t,v,h=0):
  x=d*(.023+.083*t);z=2.239+.018*t+(.014 if v>=0 else .011)*v*sin(pi*t)**.78
  return x,front(x,z)-.002-.006*sin(pi*t)*(1-v*v)-h,z
 grid('Sclera',lambda t,v:eye(t,2*v-1),white,40)
 for r,m,o in [(.015,ink,.001),(.012,iris,.002),(.006,ink,.003)]:
  def disc(u,v):
   t=.46+r*sin(tau*u)*v/.083
   return eye(t,max(-.96,min(.96,(.001+r*cos(tau*u)*v)/(.013*sin(pi*t)**.78))),o)
  grid('Eye',disc,m,28,5,True)
 ball('Reflex',eye(.515,-.59,.003),(.0022,.001,.0015),pink[3] if False else blush)
 ball('Catchlight',eye(.41,.42,.004),(.0036,.002,.0036),white)
 stroke('Lash',[(*eye(t/20,1,.002),.18+1.13*t/20) for t in range(21)]+[(d*.12,front(d*.12,2.269)-.002,2.269,.01)],.0036,ink)
 path('Lower lid',lambda t:eye(.53+.47*t,-1,.001),ink,.001)
 def brow(t):
  x=d*(.022+.087*t);z=2.278+.014*t+.009*sin(pi*t)+(.012 if d>0 else 0)
  return x,front(x,z)-.002,z,.3+sin(pi*t)**.7
 path('Arch',brow,dye("Brow","94405c"),.0034)
 path('Nostril',lambda t:(d*(.006+.009*t),front(d*(.006+.009*t),2.197)-.0006,2.197+.001*sin(t*pi),sin(pi*t)),blush,.001)
def mouth(t,v):
 x=.072*(t-.5);z=2.164+.006*(2*t-1)**2+.004*(2*t-1)+.005*v*sin(pi*t)
 return x,front(x,z)-.002-.002*sin(pi*t),z
grid('Smile',lambda t,v:mouth(t,v*2-1),blush)
path('Lip edge',lambda t:(*mouth(t,0),sin(pi*t)**.4),ink,.0016)
group('02 | Loose rose waves')
def cap(u,v):
 a=tau*u;t=(1.93-.86*cos(a))*v
 return .167*sin(t)*sin(a),.022-.167*sin(t)*cos(a),2.296+.186*cos(t)
grid('Crown',cap,pink[1],64,40,True)
for d in [-1,1]:
 for j in range(12):
  a=.08+j*.134;w=.039+.011*sin(j*1.7)**2
  def strand(u,v):
   p=sin(min(1,v*3.6)*pi/2);q=v**1.5
   z=2.481-(1.27-.22*sin(a)+.092*sin(j*3+d))*q
   x=d*(.159*cos(a)*p+.085*q+.093*sin(v*15+j*.39)*v**1.6)-.218*q**1.6
   y=.017+.151*sin(a)*p+.152*q+.038*sin(v*12+j)*q
   r=w*(.03+.97*sin(pi*v)**.52)*(1-.88*v**6)
   return x+r*sin(tau*u),y-r*.74*cos(tau*u),z
  grid('Wave',strand,pink[1+j%3],10,35,True,0)
  if j%3==0:path('Sheen',lambda t:(*strand(.93,.09+.89*t),sin(pi*t)),pink[4],.0021)
 for j in range(7):
  x=d*(.016+.023*j);end=[2.245,2.298,2.318,2.27,2.191,2.153,2.08][j]+(.03 if d>0 else 0)
  def bang(u,v):
   a=tau*u;r=(.033-.001*j)*sin(pi*v)**.66
   X=.021*(1-v)+x*sin(v*pi/2)+d*.022*sin(pi*v)+.013*sin(5*v+j)*v+.012*(j==0)*v
   Y=.008-(.161-.075*(j/6)**3)*sin(min(1,v*1.42)*pi/2)-.019*sin(pi*v)
   return X+r*sin(a),Y-.51*r*cos(a),2.475+.012*sin(pi*v)-(2.475-end)*v**1.73
  grid('Swept fringe',bang,pink[2+j%2],12,22,True,0)
  path('Silk',lambda t:(*bang(.94,.12+.86*t),sin(pi*t)),pink[4],.0013)
 for j in range(3):
  path('Tendril',lambda t:(d*(.129+.064*t+.042*sin(11*t+j)),-.059-.052*t,2.38-t*(.46+.06*j),sin(pi*t)**.68),pink[3],.008)
stroke('Crest',[(.016,0,2.46,1),(-.004,-.018,2.528,.67),(-.091,-.024,2.526,.07)],.012,pink[3])
for d in [-1,1]:
 for j in range(3):
  path('Wind curl',lambda t:(d*(.14+.15*t+.085*sin(11*t+j*.27)*t)-.222*t*t,.055+.17*t+.034*j,2.345-(1.14-.056*j)*t,sin(pi*t)**.65),pink[2+j%3],.012+.002*j)
group('03 | Tailoring')
orchid=dye('Orchid','e8a0b7');rose.roughness=.68;wine.roughness=.78;iv.roughness=.83
def shape(a,t,pad=0):
 w=.127+.039*G((t-.65)/.27)+.071*G((t-.87)/.15)+.068*G(t/.26)-.085*t**17
 h=.099+.052*G((t-.65)/.245)+.035*G(t/.22)-.036*t**13
 pad+=.003*sin(53*t+3*sin(a))*G((t-.19)/.15)+.002*cos(12*a)*sin(t*pi)
 return (w+pad)*sin(a),-(h+pad)*cos(a),1.421+.624*t
grid('Jacket',lambda u,v:shape(tau*u,v),iv,64,37,True)
for d in [-1,1]:
 def seam(t):return .71+.18*t+.07*sin(2*pi*t)
 grid('Rose panel',lambda u,v:shape(d*(seam(v)+1.52*u),v,.004),orchid)
 path('Seam',lambda t:shape(d*seam(t),t,.005),edge)
path('Placket',lambda t:shape(0,t,.002),edge)
loft('Collar',[(1.987,0,0,.118,.085),(2.047,0,0,.076,.072),(2.094,0,0,.086,.078)],iv)
for z in [2.087,2.045]:path('Collar piping',lambda t:(.084*sin(tau*t),-.078*cos(tau*t),z),steel)
for t in [.23,.4,.57,.74,.91]:
 path('Silver clasp',lambda u:shape((u-.5)*.46,t,.006),silver,.005)
 for d in [-1,1]:ball('Toggle',shape(d*.23,t,.006),(.009,.008,.009),steel)
for d in [-1,1]:
 def tail(u,v,offset=0):
  a=.075+u*(pi-.075)+(.29*v-.046*sin(pi*v))*(1-u)**3
  drop=.30+.71*sin(pi*u)**1.45+.35*u+.06*sin(pi*u*4)
  r=.192+.319*v**1.32+.019*sin(17*u-6*v)*v+.014*sin(10*u)*v*v+offset
  return d*r*sin(a),-(.143+.206*v+offset)*cos(a)+.077*v*v,1.452-drop*v
 grid('Split coat',tail,iv,38,29)
 grid('Rose lining',lambda u,v:tail(u,v,-.005),rose,38,29)
 path('Hem cord',lambda t:tail(t,1,.001),steel,.003)
 path('Facing',lambda t:tail(.012,t,.002),edge)
 path('Vine',lambda t:tail(.031+.009*sin(10*t),.42+.52*t,.004),steel,.002)
 for k in range(7):
  path('Leaf',lambda t:tail(.032+.015*(-1)**k*sin(pi*t),.42+.067*k+.082*t,.004),steel,.0022)
 def panel(u,v):
  a=.079+.96*u+.17*v
  return d*(.191+.117*v)*sin(a),-(.146+.084*v)*cos(a)-.015,1.439-v*(.348-.102*u)
 grid('Front vent',panel,iv)
 path('Vent piping',lambda t:panel(t,.956),edge)
 for e in [-1,1]:
  path('Filigree',lambda t:panel(.76+e*.076*sin(pi*t),.69+.235*t),steel,.002)
group('04 | Leather and silver')
loft('Belt',[(1.406,0,0,.21,.151),(1.411,0,0,.218,.154),(1.47,0,0,.207,.153),(1.48,0,0,.196,.144)],leather)
def insignia(x,y,z,r):
 ball('Cabochon',(x,y,z),(.36*r,.012,.76*r),rose)
 for d in [-1,1]:
  for k in [0,1]:
   path('Sickle',lambda t:(x+d*r*(.16+(.99-.28*k)*sin(pi*t)**.85),y-.012-.006*sin(t*pi),z+r*((1.42-.4*k)*t-.7+.08*k),.4+.92*sin(pi*t)),silver,r*.079)
  stroke('Sepal',[(x,y-.014,z-r*.92,.15),(x+d*r*.39,y-.021,z-r*.19,1),(x+d*r*.85,y-.013,z+r*.74,.1)],.09*r,silver)
 ball('Moonstone',(x,y-.017,z),(.17*r,.006,.39*r),orchid)
insignia(0,-.164,1.443,.062)
def box(n,p,r,m):
 b.ops.mesh.primitive_cube_add(size=1,location=p);o=b.context.object;o.name=n;o.dimensions=r;b.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(m);mod=o.modifiers.new('Round','BEVEL');mod.width=.011;mod.segments=4
box('Purse',(.181,-.121,1.38),(.123,.092,.154),iv)
box('Flap',(.181,-.173,1.412),(.121,.017,.075),iv)
ball('Button',(.181,-.187,1.383),(.008,.004,.013),silver)
for d in [-1,1]:
 def side(n,rows,m):return loft(n,[(z,d*x,y,w,h) for z,x,y,w,h in rows],m)
 side('Breeches',[(.55,.158,0,.061,.065),(.76,.146,0,.083,.086),(.815,.143,-.01,.073,.079),(.85,.14,0,.088,.086),(.875,.14,0,.076,.084),(1.09,.121,0,.108,.114),(1.284,.102,0,.119,.122),(1.41,.092,0,.104,.114)],wine)
 side('Boot',[(.028,.162,-.058,.077,.135),(.062,.162,-.074,.078,.152),(.102,.162,-.039,.069,.119),(.155,.162,0,.054,.062),(.206,.162,0,.062,.069),(.24,.162,0,.055,.06),(.466,.16,.011,.068,.086),(.594,.158,0,.084,.091),(.713,.154,0,.078,.083)],iv)
 side('Outsole',[(.004,.162,-.063,.077,.147),(.026,.162,-.063,.08,.152),(.039,.162,-.063,.079,.149)],leather)
 for z in [.216,.35]:
  side('Boot strap',[(z+t,.162,0,.067,.079) for t in [0,.027]],wine)
  box('Buckle',(d*.202,-.064,z+.014),(.029,.013,.032),silver)
 side('Turnover',[(.583,.157,0,.087,.098),(.695,.155,0,.093,.099),(.737,.154,0,.1,.105)],iv)
 insignia(d*.155,-.101,.68,.025)
 for e in [-1,1]:
  path('Embroidered boot',lambda t:(d*.155+e*.078*t,-.1+.045*t*t,.606+.112*t),steel,.003)
  path('Branch',lambda t:(d*.155+e*(.03+.031*t),-.096+.02*t,.651+.015*sin(pi*t)+.039*t),steel)
 side('Sleeve',[(1.418,.318,0,.061,.066),(1.51,.306,0,.068,.076),(1.537,.298,0,.089,.086),(1.56,.3,0,.061,.064),(1.598,.293,0,.084,.08),(1.64,.286,0,.058,.062),(1.83,.229,0,.087,.09),(1.954,.197,0,.078,.087),(1.986,.19,0,.033,.045)],iv)
 side('Cuff',[(1.402,.33,0,.072,.075),(1.5,.308,0,.078,.081)],iv)
 for z,x in [(1.409,.329),(1.49,.311)]:side('Cuff binding',[(z+t,x,0,.075,.084) for t in [0,.009]],rose)
 side('Forearm',[(1.169,.41,0,.036,.042),(1.335,.352,0,.052,.056),(1.465,.309,0,.06,.061)],skin)
 side('Glove',[(1.049,.451,-.025,.035,.027),(1.11,.433,-.014,.047,.033),(1.178,.415,0,.033,.04),(1.235,.392,0,.051,.052)],wine)
 for j in range(4):
  x=.421+.018*j;z=1.054-.006*cos(j)
  stroke('Finger',[(d*x,-.023,1.086,1.1),(d*x,-.033,z,1),(d*(x+.013),-.049,z-.068+.013*abs(j-1),.67)],.010,wine)
 stroke('Thumb',[(d*.412,-.018,1.125,1.2),(d*.392,-.044,1.084,1),(d*.386,-.059,1.04,.6)],.013,wine)
 side('Glove silver',[(1.186+t,.41,0,.046,.048) for t in [0,.009]],silver)

 for j in range(3):
  def shell(u,v):
   a=tau*u
   w=.085+.009*j
   return d*(.226-.012*j+(w+.013*v)*sin(a)),(.111+.009*j)*cos(a),1.987+.021*j-.028*sin(a)-v*(.111-.019*j+.044*cos(3*a+.38)**2)
  grid('Petal',shell,[rose,orchid,iv][j],40,6,True)
  grid('Cap',lambda u,v:tuple(p*(1-v)+q*v for p,q in zip(shell(u,0),(d*.161,0,2.001+.015*j))),[rose,orchid,iv][j],40,4,True)
  path('Rim',lambda t:shell(t,.995),silver,.003)
  if j==2:
   for k in [-1,1]:path('Engraved arc',lambda t:shell(.49+k*.072*sin(pi*t),.09+.8*t),steel,.0018)
 for k in range(3):
  path('Collar dart',lambda t:(d*(.018+k*.013+.008*sin(t*pi)),-.079+.008*k,2.051+.033*t),steel,.0016)
 path('Trouser piping',lambda t:(d*(.209+.009*sin(t*pi)),-.064,.724+.489*t),rose,.002)
 for k in range(3):
  path('Ankle pleat',lambda t:(d*(.162+.055*sin((t-.5)*pi)),-.062*cos((t-.5)*pi),.136+.018*k+.006*cos(5*t)),edge,.0015)
import sys,json,bmesh
from pathlib import Path
sys.path.insert(0,str(Path.cwd().parents[2]))
from studio.contact_motion import ease
data=json.load(open('motion.json'))
scene.render.fps=30;scene.frame_end=480;scene.frame_start=1
scene.render.resolution_x=1280;scene.render.resolution_y=720;scene.render.resolution_percentage=100
scene.render.engine='CYCLES';scene.cycles.samples=12;scene.cycles.use_denoising=True
scene.world=b.data.worlds.new('Dusk');scene.world.color=(.22,.16,.21)
for o in scene.objects:
 if o.type=='CURVE':o.data.resolution_u=2;o.data.bevel_resolution=0
 if o.name.startswith(('Jacket','Collar','Front vent','Shell','Petal','Split coat')) and o.type=='MESH':
  o.modifiers.new('Facing','SOLIDIFY').thickness=.003
b.ops.object.select_all(action='SELECT');b.ops.object.convert(target='MESH')
objects=list(scene.objects)
for o in objects:
 bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:]);bm.to_mesh(o.data);bm.free()
b.ops.object.armature_add(enter_editmode=True)
rig=b.context.object;rig.name='Blemish | Orchid';ed=rig.data.edit_bones;ed.remove(ed[0])
def bone(n,p,q,parent=None):
 a=ed.new(n);a.head=p;a.tail=q
 if parent:a.parent=ed[parent]
bone('Root',(0,0,0),(0,0,.2));bone('Pelvis',(0,0,1.27),(0,0,1.45),'Root')
bone('Spine',(0,0,1.45),(0,0,1.79),'Pelvis');bone('Chest',(0,0,1.79),(0,0,2.02),'Spine')
bone('Neck',(0,0,2.02),(0,0,2.12),'Chest');bone('Head',(0,0,2.12),(0,0,2.44),'Neck')
for sign,L in [(-1,'L'),(1,'R')]:
 def P(x,z,y=0):return (sign*x,y,z)
 for labels,pts,parent in [(['Upper','Elbow','Hand'],[P(.212,1.957),P(.311,1.49),P(.411,1.19),P(.448,1.053)],'Chest'),(['Thigh','Knee','Ankle','Toe'],[P(.102,1.32),P(.145,.82),P(.162,.143),P(.162,.05,-.112),P(.162,.05,-.202)],'Pelvis'),(['Hair','Ends'],[P(.12,2.29,.12),P(.19,1.82,.23),P(.28,1.21,.29)],'Head'),(['Coat','Hem'],[P(.155,1.44),P(.265,1.03),P(.434,.42)],'Pelvis')]:
  for k,n in enumerate(labels):bone(n+L,pts[k],pts[k+1],parent);parent=n+L
 for j in range(5):
  x=.421+.018*j if j<4 else .405
  bone('Digit'+str(j)+L,P(x,1.084),P(x+.012,1.015),'Hand'+L)
b.ops.object.mode_set(mode='OBJECT')
def pair(a,c,t):
 t=ease(t);return [(a,1-t),(c,t)]
express=['Composure','Amusement','Focus','Concern','Surprise','Resolve','Blink','Speak']
for o in objects:
 n=o.name.split('.')[0];vs=o.data.vertices
 center=sum((o.matrix_world@Vector(v) for v in o.bound_box),Vector())/8
 L='L' if center.x<0 else 'R'
 facial=n in ('Lash','Eye','Catchlight','Lower lid','Sclera','Arch','Smile','Lip edge','Reflex')
 if facial:
  o.shape_key_add(name='Basis')
  for j,label in enumerate(express):
   key=o.shape_key_add(name=label)
   for v in key.data:
    x,y,z=v.co;u=abs(x)/.1;d=1 if x>0 else -1
    if n=='Arch':
     v.co.z+=[-.004,.009*d,-.009*(1-u),.014*(1-u),.014,-.015+.017*u,-.002,0][j]
    elif n in ('Smile','Lip edge'):
     v.co.z+=[-.006,.007*d,-.01,-.009,-.006,-.007,0,-.006][j]*u*1.65
     if j in [4,7]:v.co.z-=.005*G(x/.02);v.co.x*=.87
     v.co.y-=.0035
    else:
     mid=2.239+.018*(abs(x)-.023)/.083
     v.co.z=mid+(z-mid)*[.92,.82,.61,.98,1.33,.72,.025,1][j]
     if j==6 and n=='Lash':v.co.y-=.006;v.co.z-=.003
     if j==6 and n!='Lash':v.co.y+=.016
     if n=='Lash':v.co.y-=.003
   for f in range(1,481,3 if j<6 else 1):
    t=(f-1)/30
    if j<6:key.value=G((t-(8.5+j))/.4) if 8<=t<14 else (.65 if j==0 and t<4 else .74 if j==1 and t>14 else 0)
    elif j==6:key.value=data['face'][f-1]['blink'] if t<8 else max(G((t-p)/.064) for p in [9,11,13,15])
    else:key.value=data['face'][f-1]['mouth_open'] if t>14 else 0
    key.keyframe_insert('value',frame=f)
 weights={}
 for v in vs:
  x,y,z=o.matrix_world@v.co
  if n in ('Wave','Tendril','Wind curl','Sheen'):
   w=pair('Head','Hair'+L,(2.29-z)/.37) if z>1.91 else pair('Hair'+L,'Ends'+L,(1.91-z)/.48)
  elif n in ('Split coat','Rose lining','Hem cord','Facing','Vine','Leaf','Front vent','Vent piping','Filigree'):
   w=pair('Pelvis','Coat'+L,(1.44-z)/.31) if z>1.12 else pair('Coat'+L,'Hem'+L,(1.12-z)/.54)
  elif n in ('Sleeve','Cuff','Cuff binding','Forearm','Glove','Glove silver'):
   w=pair('Upper'+L,'Elbow'+L,(1.59-z)/.18) if z>1.32 else pair('Elbow'+L,'Hand'+L,(1.25-z)/.13)
  elif n in ('Finger','Thumb'):w=[('Digit'+str(4 if n=='Thumb' else max(0,min(3,round((abs(center.x)-.427)/.018))))+L,1)]
  elif n in ('Petal','Cap','Rim','Engraved arc'):w=pair('Chest','Upper'+L,(abs(x)-.15)/.17)
  elif center.z<1.23:
   if z>.34:w=pair('Thigh'+L,'Knee'+L,(.94-z)/.24)
   elif z>.09:w=pair('Knee'+L,'Ankle'+L,(.224-z)/.127)
   else:w=pair('Ankle'+L,'Toe'+L,(-y-.099)/.07)
  elif n=='Neck':w=pair('Chest','Head',(z-2.04)/.125)
  elif facial or center.z>2.1 or n in ('Swept fringe','Silk','Crown','Crest','Blemish'):w=[('Head',1)]
  else:w=pair('Pelvis','Spine',(z-1.47)/.2) if z<1.685 else pair('Spine','Chest',(z-1.69)/.2)
  for bn,val in w:
   if val>.00001:weights.setdefault((bn,round(val,4)),[]).append(v.index)
 for (bn,val),ids in weights.items():(o.vertex_groups.get(bn) or o.vertex_groups.new(name=bn)).add(ids,val,'REPLACE')
 o.parent=rig;o.modifiers.new('Skin','ARMATURE').object=rig
from mathutils import Quaternion
def pose(n,x=0,y=0,z=0):
 a=rig.pose.bones[n];inv=a.bone.matrix_local.to_3x3().inverted()
 a.rotation_quaternion=Quaternion(inv@Vector((0,0,1)),z)@Quaternion(inv@Vector((0,1,0)),y)@Quaternion(inv@Vector((1,0,0)),x)
 a.keyframe_insert('rotation_quaternion',frame=f)
for f in range(1,481):
 t=(f-1)/30;p=t*tau;walk=ease(t*4)*ease((4-t)*3);turn=ease((t-4.25)/3.44);gesture=ease((t-13.93)*1.35)*ease((16-t)*1.8)
 pel=rig.pose.bones['Pelvis']
 pel.location=(.011*walk*sin(p),-walk*(.026+.012*cos(2*p)),0)
 pel.keyframe_insert('location',frame=f)
 pose('Root',z=tau*turn);pose('Spine',.011*sin(p*.32),.008*walk*sin(p),.035*sin(p)*walk)
 pose('Chest',-.014*sin(p*.32),0,-.052*sin(p)*walk-.08*gesture)
 pose('Head',.025*sin(p*.52),.034*sin(p*.27),.098*sin(p*.33)+.29*sin(tau*turn))
 for d,L in [(-1,'L'),(1,'R')]:
  swing=walk*d*sin(p)
  phase=(t+(.5 if d==1 else 0))%1
  step=.198*walk*((1-4*phase) if phase<.5 else -cos(tau*(phase-.5)))
  lift=.074*walk*sin(tau*(phase-.5))**2 if phase>.5 else 0.
  height=1.177-walk*(.026+.012*cos(2*p))-lift
  bend=acos(min(1,max(-1,(step**2+height**2-.5**2-.677**2)/.677)))
  hip=atan2(step,height)+atan2(.677*sin(bend),.5+.677*cos(bend))
  pose('Thigh'+L,hip);pose('Knee'+L,-bend);pose('Ankle'+L,bend-hip)
  swing=step/.198
  pose('Upper'+L,-.17*swing+.13*gesture*(d>0),-.042*d-.135*d*gesture*(d>0))
  pose('Elbow'+L,.095+.08*walk+.87*gesture*(d>0));pose('Hand'+L,-.06,0,.16*gesture*d)
  for k in range(5):pose('Digit'+str(k)+L,.08+.04*k+.11*gesture)
  flow=sin(pi*turn)
  pose('Hair'+L,-.04-.035*walk*cos(p)-.092*flow,.045*sin(p*.61)+.06*flow,-.22*flow)
  pose('Ends'+L,-.051-.043*sin(p*.61-1),.068*sin(p*.61-1.1),-.25*flow)
  pose('Coat'+L,-.05+.12*max(0,swing)-.065*walk*(1+cos(p)),d*-.045,-.135*flow)
  pose('Hem'+L,-.054+.061*sin(p-.9),-.05*d-.07*sin(p*.62),-.31*flow)
for f,n in [(1,'Walk'),(121,'Turn'),(241,'Expressions'),(421,'Gesture')]:scene.timeline_markers.new(n,frame=f)
b.ops.object.camera_add(location=(0,-6,1.265),rotation=(pi/2,0,0));scene.camera=b.context.object;scene.camera.data.type='ORTHO';scene.camera.data.ortho_scale=4.95
for x,y,z,power,size in [(-3,-4,5,480,4),(3,2,4,620,3),(2,-3,2,135,3)]:
 b.ops.object.light_add(type='AREA',location=(x,y,z));o=b.context.object;o.data.energy=power;o.data.size=size;o.rotation_euler=(Vector((0,0,1.35))-o.location).to_track_quat('-Z','Y').to_euler()

scene.render.filepath='//bridge-output/frame_'
scene.frame_set(1)
b.ops.wm.save_as_mainfile(filepath=os.path.abspath('Blemish.blend'),compress=True)
b.ops.export_scene.gltf(filepath=os.path.abspath('Studio/blemish.glb'),export_format='GLB',export_apply=False,export_animation_mode='SCENE',export_frame_range=True,export_morph=True)
