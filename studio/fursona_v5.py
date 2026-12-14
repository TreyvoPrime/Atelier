"""Fursona V5: review-only creature refinement and independent animated spirit layers."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from studio import fursona_v4 as v4, fursona_v3 as v3

VERSION='5.0-review'
PROFILES={'black_wolf':((53,146,255),(171,231,255)), 'phoenix':((255,78,25),(255,222,123))}
LEVELS={'natural':0.,'dormant':.25,'awakened':.65,'ascended':1.}

def validate(name,level,time):
    if name not in PROFILES or level not in LEVELS or not np.isfinite(time):
        raise ValueError('invalid spirit recipe')

def sculpt(name,step=None):
    if name not in PROFILES: raise ValueError('unknown creature')
    if step is None: step=.030 if name=='black_wolf' else .024
    v,f,c=v4.sculpt(name,step)
    x,y,z=v.T.copy(); a=np.abs(x)
    # Smooth local deformations preserve the connected V4 topology.
    if name=='black_wolf':
        v[:,0]*=1+.10*np.exp(-((y-.30)/.40)**2-((z-1.08)/.35)**2)
        v[:,1]+=.085*np.clip((y-.65)/.5,0,1)*np.clip((1.44-z)/.20,0,1)
        v[:,2]+=.055*np.exp(-((y-.65)/.33)**2-((z-1.42)/.18)**2)
    else:
        v[:,2]+=.13*(np.clip((a-.32)/2.2,0,1)**2)-.065*np.exp(-((a-.80)/.35)**2)
        v[:,1]-=.17*np.clip((-y-.55)/1.5,0,1)**2*(a<.65)
    rgb=c.astype(float)
    def blend(target,w):
        nonlocal rgb; w=np.clip(w,0,1)[:,None]; rgb=rgb*(1-w)+np.array(target)*w
    # More readable eyelids and intentionally placed color accents.
    if name=='black_wolf':
        blend([16,23,37],np.exp(-((y-.83)/.14)**2-((z-1.38)/.065)**2)*np.clip((a-.115)/.07,0,1)*.85)
        blend([114,145,178],np.exp(-((y-.44)/.29)**2-((z-1.13)/.19)**2)*.25)
    else:
        wx,t,_=v4.coords(v); seam,row,fade=v4.feather(wx,t)
        blend([255,198,93],np.exp(-((t-.03)/.13)**2)*np.clip((wx-.3)/.5,0,1)*.35)
        blend([105,22,43],seam*fade*np.clip((wx-.3)/.5,0,1)*.18)
    r=v3.audit(v,f)
    areas=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)
    if r['components']!=1 or r['nonmanifold_edges'] or not r['finite'] or np.any(areas<1e-12): raise ValueError(str(r))
    return v,f,np.uint8(np.clip(rgb,0,255))

def emission(name,v,level):
    validate(name,level,0.)
    x,y,z=v.T; a=np.abs(x); k=LEVELS[level]
    if name=='black_wolf':
        eye=np.exp(-((a-.188)/.071)**2-((y-.83)/.067)**2-((z-1.37)/.037)**2)
        cheek=np.exp(-((z-(1.27+.48*(y-.57)))/.021)**2)*np.exp(-((y-.51)/.22)**2)*np.clip((a-.14)/.13,0,1)
        neck=np.exp(-((z-(1.06+.28*np.sin(5*y)))/.026)**2)*np.exp(-((y-.25)/.25)**2)*np.clip((a-.15)/.13,0,1)
        strength=np.maximum(eye,np.maximum(.65*cheek,.55*neck))
    else:
        wx,t,_=v4.coords(v)
        eye=np.exp(-((a-.135)/.068)**2-((y-.55)/.07)**2-((z-1.55)/.04)**2)
        edge=np.clip((t-.52)/.47,0,1)*np.clip((wx-.28)/.7,0,1)
        crest=np.clip((z-1.63)/.25,0,1)*(a<.18)
        tail=np.clip((-y-1.22)/.90,0,1)*(a<.7)
        strength=np.maximum.reduce([eye,edge*.85,crest*.85,tail*.65])
    return np.clip(strength*k,0,1)

def spirit(name,mesh,level='awakened',time=0.,seed=23):
    """Independent local-space effect positions; time in seconds, not mesh mutation."""
    validate(name,level,time); v,f,_=mesh; k=LEVELS[level]
    rng=np.random.default_rng(seed); color,hot=PROFILES[name]
    if not k: return dict(level=level,color=color,hot=hot,particles=[],trails=[])
    count=round(78*k); particles=[]; trails=[]
    ids=rng.choice(len(v),count,replace=False)
    center=np.median(v,axis=0)
    for i in ids:
        p=v[i].copy(); d=p-center; d/=max(np.linalg.norm(d),1e-7)
        phase=rng.uniform(0,1); age=(phase+time*(.22 if name=='phoenix' else .13))%1
        p+=d*(.055+age*.22); p[2]+=age*(.43 if name=='phoenix' else .19)
        particles.append(dict(position=p.tolist(),radius=float(rng.uniform(.009,.024)),alpha=float(k*np.sin(np.pi*age)**.6)))
    # Long thin streamlines follow silhouette motion, with a separate local-space layer.
    for sign in (-1,1):
        for j in range(3):
            phase=time*1.8+j*1.1; t=np.linspace(0,1,36)
            if name=='black_wolf':
                p=np.stack([sign*(.34+.12*j+.12*np.sin(2*np.pi*t+phase)),.86-2.7*t,1.15-.62*t+.13*np.sin(5*t+phase)+.09*j],axis=1)
            else:
                p=np.stack([sign*(.55+2.0*t),.18-.57*t-.15*j+.07*np.sin(7*t+phase),1.1+.77*t+.13*j+.08*np.sin(8*t+phase)],axis=1)
            trails.append(dict(points=p.tolist(),alpha=float(k*(.70-.16*j))))
    return dict(level=level,color=color,hot=hot,particles=particles,trails=trails)

def export(name,out,mesh,step,level='awakened'):
    out=Path(out); report=v4.export(name,out,step,mesh)
    v,f,c=mesh; e=emission(name,v,level); effects=spirit(name,mesh,level)
    effects.update(version=VERSION,coordinate_space='creature_local_m',time_seconds=0.,seed=23,vertex_emission=e.tolist())
    path=out/'aura.json'; path.write_text(json.dumps(effects,separators=(',',':')),encoding='utf8')
    report.update(version=VERSION,aura_level=level,aura_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (out/'manifest.json').write_text(json.dumps(report,indent=2),encoding='utf8'); return report

def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); p.add_argument('--step',type=float,default=None); p.add_argument('--level',choices=LEVELS,default='awakened'); a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=False)
    for name in PROFILES:
        step=a.step if a.step is not None else (.030 if name=='black_wolf' else .024)
        print(json.dumps(export(name,a.out/name,sculpt(name,step),step,a.level)))
if __name__=='__main__': main()
