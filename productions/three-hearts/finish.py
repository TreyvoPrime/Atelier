from biosona import *
from PIL import Image,ImageFont,ImageDraw
import cv2,json,os,subprocess as sp,time
cv2.setNumThreads(2)
cues=json.load(open('timings.json'))
cache={}
def label(im,s,y,size,color='#fff5df',font='arialbd',x=513):
 key=s,size,color,font
 if key not in cache:
  f=ImageFont.truetype('C:/Windows/Fonts/'+font+'.ttf',size)
  while f.getlength(s)>875:size-=1;f=ImageFont.truetype('C:/Windows/Fonts/'+font+'.ttf',size)
  a=Image.new('RGBA',(920,144));ImageDraw.Draw(a).text((460,72),s,font=f,anchor='mm',fill=color,stroke_width=3,stroke_fill='#041724')
  a=A(a);cache[key]=(a[:,:,2::-1],a[:,:,3:]/255)
 c,w=cache[key];sl=im[y-72:y+72,x-460:x+460];sl[:]=sl*(1-w)+c*w
Y,X=np.mgrid[0:1920:4,0:1080:4];rng=np.random.default_rng(20);dust=rng.random((84,3))
def finish(i,cover=False):
 t=i/60;file=os.path.join(os.getenv('NATURE_FRAMES','../../work/rc2/master'),'%04d.jpg'%(i+1))
 for j in range(360):
  if os.path.isfile(file) and os.path.getsize(file)>4000 and open(file,'rb').read()[-2:]==bytes([255,217]):break
  time.sleep(.5)
 im=cv2.imread(file)
 if im is None:raise ValueError(file)
 rays=(.5+.5*np.sin(.012*X+.004*Y+.7*t+.52*np.sin(.025*X+.009*Y+.5*t)))**4
 w=(np.exp(-Y/820)*(.58+.42*rays)*np.exp(-((X-370)/600)**2))
 im=cv2.add(im,cv2.resize(np.uint8(w[:,:,None]*[78,61,20]),(1080,1920)))
 fade=np.clip(1.13-.33*((X-540)/560)**2-.54*((Y-890)/990)**2-.32*ease(Y,1220,1560),.2,1)
 im=cv2.multiply(im,cv2.resize(np.uint8(fade[:,:,None]*[255,255,255]),(1080,1920)),scale=1/255)
 for u,v,r in dust:
  x=int(1020*u+30+23*sin(5*v+t*.44));y=int((v*1920-t*26*r)%1920)
  cv2.circle(im,(x,y),1+int(2*r),(121,104,64),-1,cv2.LINE_AA)

 if t<3.22 or cover:label(im,'WHY THREE HEARTS?',318,91)
 if 3.35<t<5.85:label(im,'TWO BRANCHIAL HEARTS',302,62,'#93f8ef')
 if 6.1<t<9.51:
  label(im,'GILLS',302,69,'#93f8ef')
  for k in range(11):
   u=(k*.173+t*.8)%1;cv2.circle(im,(int(127+u*220),int(735+32*k+26*sin(t*4+k))),int(3+4*u),(234,244,178),2,cv2.LINE_AA)
 if 9.78<t<14.69:label(im,'ONE SYSTEMIC HEART',301,67,'#93f8ef')
 if 19.68<t<22.61:
  label(im,'SYSTEMIC HEART',303,68,'#93f8ef')
  for k in range(180):
   u=t-1.2+k/150;v=1225 if 20.62<u<22.45 else 1225-int(53*max(0,cos(2*pi*(u-.12)))**24)
   if k:cv2.line(im,(245+3*k,prev),(248+3*k,v),(128,208,249),3,cv2.LINE_AA)
   prev=v
 if t>=29.8 or cover:label(im,'ENGINEERED  BY  NATURE',1330 if cover else 305,52,'#98f4e6')
 if not cover:
  for a,b,line in cues:
   if a<=t<b:label(im,line,1465,65,'#fffdf3','seguisb')
 return im
if __name__=='__main__':
 cv2.imwrite('Cover.jpg',finish(0,True),[1,98])
 for i in range(1,1981):
  p=os.path.join(os.getenv('NATURE_FRAMES','../../work/rc2/master'),'%04d.jpg'%i)
  while not os.path.exists(p) or open(p,'rb').read()[-2:]!=bytes([255,217]):time.sleep(2)
 proc=sp.Popen('ffmpeg -v error -y -f rawvideo -pix_fmt bgr24 -s 1080x1920 -r 60 -i - -i Mix.wav -c:v libx264 -threads 6 -crf 15 -preset veryfast -pix_fmt yuv420p -c:a aac -b:a 224k -movflags +faststart ThreeHearts.mp4'.split(),stdin=sp.PIPE)
 for i in range(1980):
  im=finish(i);proc.stdin.write(im.tobytes())
  if i in [34,278,463,686,1287,1560,1860]:cv2.imwrite('Shot-%04d.jpg'%i,im)
 proc.stdin.close();assert proc.wait()==0
 cap=cv2.VideoCapture('ThreeHearts.mp4');assert cap.get(5)==60;frames=0;prev=None;bad=[]
 while True:
  ok,x=cap.read()
  if not ok:break
  small=cv2.resize(x,(90,160),interpolation=cv2.INTER_AREA)
  if prev is not None and np.array_equal(small,prev):bad.append(frames)
  prev=small;frames+=1
 json.dump(dict(frames=frames,duplicates=bad),open('Decode.json','w'));assert frames==1980
