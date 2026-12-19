import numpy as np,json,subprocess as sp
from scipy.io.wavfile import write
from scipy.signal import butter,sosfilt
R=48000;T=np.arange(33*R)/R
def read(file):
 return np.frombuffer(sp.check_output(['ffmpeg','-v','error','-i',file,'-ar','48000','-ac','2','-f','f32le','-']),'<f4').reshape(-1,2).astype(float)
v=read('Narration.mp3');m=read('Score.mp3');v=np.pad(v,((0,len(T)-len(v)),(0,0)));v*=.122/np.std(v)
m=m[:len(T)].copy();m*=.038/np.std(m)
gain=np.interp(T,[0,.22,3,9,15,18,20,20.64,22.37,23.7,29,30,32,32.98],[.28,.76,.86,.7,.86,1.18,1.19,.06,.06,.97,1.12,.83,.82,0])
bg=m*gain[:,None]
rng=np.random.default_rng(7)
w=sosfilt(butter(3,[70,860],fs=R,btype='bandpass',output='sos'),rng.normal(size=(len(T),2)),axis=0);w*=.008/np.std(w);bg+=w
for t in [1.12,2.12,3.12,4.12,5.12,6.12,7.12,8.12,9.12,10.12,11.12,12.12,13.12,14.12,19.12,20.12,23.12]:
 for k in [0,.172]:
  x=T[:14000];i=int(R*(t+k));bg[i:i+len(x)]+=((.125 if k==0 else .067)*np.sin(2*np.pi*(66*x-25*x*x))*np.exp(-17*x)*(1-np.exp(-151*x)))[:,None]
for t in [1.23,6,9.64,17.6,19.6,22.95,29.8]:bg+=w*np.exp(-np.abs(T-t)*4)[:,None]*2.5
bg*=np.clip((33-T)*3,0,1)[:,None]
for file,a in [('Mix',v+bg),('Music-and-water',bg)]:write(file+'.wav',R,np.int16(31900*np.tanh(1.19*a)))
words=json.load(open('words.json'));cues=[]
for a,b in [(2,8),(8,12),(12,17),(17,23),(23,27),(27,31),(31,34),(34,38),(40,47),(47,51),(51,55),(55,58),(58,62),(62,65),(65,68),(68,72),(73,75),(75,79)]:
 cues.append([words[a]['start'],min(words[b-1]['end']+.06,words[b]['start'] if b<len(words) else 33),' '.join(w['text'] for w in words[a:b])])
json.dump(cues,open('timings.json','w'))
def stamp(t):return '00:00:%02d,%03d'%(int(t),round(t*1000)%1000)
open('ThreeHearts.srt','w').write(''.join(f'{i+1}\n{stamp(a)} --> {stamp(b)}\n{s}\n\n' for i,(a,b,s) in enumerate(cues)))
