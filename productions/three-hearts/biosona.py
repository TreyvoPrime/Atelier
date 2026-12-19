import numpy as np
from math import *
A=np.array;G={};rng=np.random.default_rng(13)
def ease(t,a,b):
 x=np.clip((t-a)/(b-a),0,1);return x*x*(3-2*x)
def mesh(g,p,c):
 a,b,d,e=p[:-1,:-1],p[1:,:-1],p[1:,1:],p[:-1,1:]
 v=np.stack([a,b,d,d,e,a],2).reshape(-1,3)
 G.setdefault(g,[]).append(np.column_stack((v,np.tile(A(list(bytes.fromhex(c)))/255,(len(v),1)))))
def egg(g,p,r,c,n=12):
 a,b=np.meshgrid(np.linspace(0,2*pi,n+1),np.linspace(0,pi,n//2+1))
 mesh(g,p+np.stack([np.cos(a)*np.sin(b),np.sin(a)*np.sin(b),np.cos(b)],2)*r,c)
def tube(g,path,r,c,n=10):
 p=A(path);v=np.gradient(p,axis=0);unit=lambda x:x/np.linalg.norm(x,axis=1)[:,None]
 z=unit(v);x=unit(np.cross(z,[.001,1,.002]));y=np.cross(z,x);u=np.linspace(0,2*pi,n+1)[None,:,None]
 mesh(g,p[:,None,:]+(np.cos(u)*x[:,None]+np.sin(u)*y[:,None])*np.broadcast_to(r,(len(p),))[:,None,None],c)
skin='ca6139';blue='40bcff';gold='f6ba58'
egg('Mantle',[0,.12,1.03],[.748,.678,.93],skin,64)
egg('Head',[0,0,.02],[.66,.62,.56],skin,48)
tube('Head',[[.12,-.38,.36],[.22,-.64,.27],[.27,-.72,.08]],[.16,.115,.088],'db8458')
for s in [-1,1]:
 x=.48*s
 egg('Head',[x,-.35,.13],[.265,.245,.246],skin,36)
 egg('Eyes',[x,-.54,.15],[.15,.108,.121],'efae48',40)
 egg('Eyes',[x,-.632,.15],[.139,.034,.032],'0a1018',32)
 egg('Eyes',[x-.055,-.656,.19],[.027,.012,.016],'ffffff')
for i in range(8):
 a=i*pi/4+pi/8;d=A([sin(a),cos(a),0]);h=A([cos(a),-sin(a),0])
 def arm(u):return d*(.33+1.45*u+.18*sin(4*u))+h*(.26*sin(6*u+i)*u)+[0,0,-.19-2.03*u+.38*u**5+.23*sin(i*2)*u]
 u=np.linspace(0,1,56);p=A([arm(j) for j in u]);g='Arm'+str(i)
 tube(g,p,.206*(1-u)**.78+.009,skin,20)
 tube('Cord'+str(i),p,.016*(1-u)+.004,gold)
 tube('Artery'+str(i),p,.013*(1-u)+.004,blue)
 for j in np.linspace(.09,.94,21):
  r=.21*(1-j)**.78
  for k in [-1,1]:
   q=arm(j)-d*r*.91+h*k*r*.38
   a1,a2=np.meshgrid(np.linspace(0,2*pi,13),np.linspace(0,2*pi,7))
   ring=(.245+.087*np.cos(a2))[:,:,None]*(np.cos(a1)[:,:,None]*h+np.sin(a1)[:,:,None]*A([0,0,1]))
   mesh(g,q+r*(ring-(.18+.11*np.sin(a2))[:,:,None]*d),'f2b68b')
   egg(g,q-d*r*.14,[r*.16]*3,'883831',8)
for s in [-1,1]:
 x=.43*s;g='Branchial'+str(s)
 egg(g,[x,-.19,1.23],[.126,.105,.152],'f07568',28)
 tube('Gills',[[x,-.19,1.23],[s*.54,-.23,.49]],.026,'ccc9bd')
 for j in range(9):
  z=1.09-j*.067;w=.14*sin((j+1)*pi/10)**.58
  for k in [-1,1]:
   l=x+s*j*.011
   tube('Gills',[[l,-.23,z],[l+w*k*.8,-.245,z-.044],[l+w*k,-.24,z-.105]],[.026,.024,.004],'ff9e81')
 tube('Return',[[s*.54,-.21,.49],[s*.30,-.24,.72],[s*.26,-.23,1.12],[0,-.23,1.23]],.025,blue)
 tube('Return',[[0,-.04,-.26],[s*.20,-.055,.35],[s*.31,-.08,1.02],[x,-.19,1.23]],.024,'abbed3')
 egg('Systemic',[.154*s,-.21,1.19],[.111,.074,.069],'ffae88')
egg('Systemic',[0,-.24,1.27],[.172,.14,.187],'ff6043',32)
tube('Aorta',[[0,-.22,1.23],[0,-.28,.58],[0,-.13,0],[0,0,-.25]],.039,blue)
tube('Aorta',[[0,-.21,1.31],[.04,-.1,1.64]],.022,blue)
for i in range(8):
 a=i*pi/4+pi/8
 for g,c in [('Aorta',blue),('Brain',gold)]:tube(g,[[0,0,-.18],[.33*sin(a),.33*cos(a),-.19]],.023,c)
for i in [-1,0,1]:egg('Brain',[i*.214,0,.07],[.14,.15,.143],gold,24)
egg('Brain',[0,0,-.11],[.134,.12,.139],gold)
for k in range(135):
 x,y=rng.uniform(-6,6),rng.uniform(.9,5)
 for i in range(4):
  h=rng.uniform(.2,1.35);q=np.linspace(0,1,9)
  tube('Kelp',[[x+.17*sin(j*4+k)+.14*i*j,y+.09*cos(i+j),-2.33+h*j] for j in q],.044*np.sin(pi*q)**.5+.002,rng.choice(['306559','52775c','508472']),6)
for i in range(240):
 x,y=rng.uniform(-8,8,2);r=rng.uniform(.1,.32) if abs(y)<1.8 else rng.uniform(.3,1.24)
 egg('Reef',[x,y,-2.36],[r,r,r*.65],rng.choice(['4b6767','466069','758477']),10)
egg('Reef',[0,0,-2.65],[18,18,.35],'54787a',36)
egg('Tracer',[0,0,0],[.034]*3,'b9faff')
G={k:np.concatenate(v).astype('f') for k,v in G.items()}
def T(p=(0,0,0),s=1,a=0):
 m=np.eye(4);m[:3,3]=p;m[:3,:3]=A([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0,0,1]])*s;return m
def pose(t):
 E=lambda a,b:ease(t,a,b)
 micro=False;neural=False;cut=E(.72,2.5)-E(14.18,15.55)+E(19.12,19.96)-E(22.38,23.06)
 jet=E(17.4,19.85)-E(21.6,24.65);root=T([rootX(t),0,.81*jet+.04*sin(t*3)-.17],1,.16*sin(t*.58))
 out=[]
 def put(g,m,alpha=1):
  if alpha>.005:out.append((g,m,float(alpha)))
 if micro:
  m=T(a=.27*sin(t*1.5));put('Protein',m);put('Oxygen',m@T([0,-.45*(1-E(12,15)),.58*(1-E(12,15))]));return out
 put('Reef',T());put('Kelp',T(a=.016*sin(t*1.57)))
 for g in G:
  M=root;alpha=1
  if g in ['Kelp','Reef','Protein','Oxygen','Tracer']:continue
  if g.startswith(('Arm','Cord','Artery')):
   i=int(g[-1]);M=root@T(a=.17*sin(2*pi*t/3+i))@T(s=[1-.56*jet,1-.56*jet,1+.13*jet+.045*sin(t*pi+i)])
  if g in ['Head','Mantle'] or g.startswith('Arm'):
   alpha=1-.925*cut
   if g=='Mantle':M=root@T([0,0,1])@T(s=[1+.029*sin(4*pi*t/3)-.10*jet]*2+[1])@T([0,0,-1])
  elif g=='Eyes':alpha=1-.86*cut
  else:
   alpha=cut*int(neural==(g.startswith('Cord') or g=='Brain'))
   if g.startswith('Branchial') or g=='Systemic':
    s=0 if g=='Systemic' else int(g[9:]);p=A([s*.43,-.2,1.23]);pulse=0 if not s and 20.62<t<22.45 else max(0,cos(2*pi*(t-.12)))**4
    M=root@T(p)@T(s=1-.17*pulse)@T(-p)
  put(g,M,alpha)
 for i in range(8):
  u=(t*.85+i/8)%1;s=(-1)**i
  if neural:
   a=i*pi/4+pi/8+.17*sin(2*pi*t/3+i)
   u=(t*.76)%1
   r=.33+1.45*u+.18*sin(4*u);h=.26*sin(6*u+i)*u
   put('Tracer',root@T([sin(a)*r+cos(a)*h,cos(a)*r-sin(a)*h,(-.19-2.03*u+.38*u**5+.23*sin(i*2)*u)*(1+.045*sin(t*pi+i))]),cut)
   continue
  if t>15:continue
  if t<9.64:p=[s*(.43+.11*u),-.269,1.22-.73*u]
  else:p=[0,-.33,1.24-1.46*u]
  put('Tracer',root@T(p),cut)
 return out

def rootX(t):return -.28+.31*ease(t,0,3)+.58*ease(t,17,20)-1.48*ease(t,23,33)
def camera(t):
 E=lambda a,b:ease(t,a,b)
 x=rootX(t)
 if t<3.25:return (x,0,-.17+.99*E(0,3.25)),6.65-3.68*E(0,3.25),-.6+.79*E(0,3.25)
 if t<6:return (x,0,.81),2.98-.3*E(3.25,6),.19-.41*E(3.25,6)
 if t<9.64:return (x-.44,-.15,.755),1.88-.56*E(6,9.6),-.27+.41*E(6,9.6)
 if t<15.5:return (x,0,1.04-1.22*E(11.7,15.5)),1.93+4.56*E(11.6,15.5),-.21+.42*E(10,15)
 if t<22.86:return (x,0,-.16+1.73*E(17.6,20.42)),6.6-3.48*E(18,20.6),.62-.83*E(15.5,22)
 if t<29.8:return (x+.12,0,-.59),5.89-.9*E(23,29.8),-.62+.27*E(23,29.8)
 return (x,0,-.17),6.45+3.21*E(29.8,33),.52
