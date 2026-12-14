"""Fursona V3: cohesive implicit creature sculpt and vertex-color review mesh.
Metres, +Y forward, +Z up. Experimental; no production approval.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
from skimage.measure import marching_cubes

VERSION = '3.0-review'


def ell(p,c,r):
    q=(p-np.asarray(c))/r
    a=np.linalg.norm(q,axis=-1)
    b=np.linalg.norm(q/np.asarray(r),axis=-1)
    return np.where(b>1e-8,a*(a-1)/np.maximum(b,1e-8),-min(r))


def taper(p,a,b,ra,rb):
    a=np.asarray(a); v=np.asarray(b)-a
    t=np.clip(np.sum((p-a)*v,axis=-1)/np.dot(v,v),0,1)
    return np.linalg.norm(p-a-t[...,None]*v,axis=-1)-(ra+(rb-ra)*t)


def union(a,b,k):
    h=np.maximum(k-np.abs(a-b),0)/k
    return np.minimum(a,b)-k*h*h/4


def wing_coords(p):
    x=np.abs(p[...,0]); dy=.15-p[...,1]; dz=1.12+.30*x-p[...,2]
    return x,.72*dy+.694*dz,.694*dy-.72*dz


# A single outline per wing, not a pile of intersecting feather meshes.
WING=np.array([[.04,-.13],[.43,-.27],[.94,-.36],[1.48,-.31],[1.98,-.17],
 [2.37,.04],[2.54,.20],[2.20,.26],[2.37,.43],[1.99,.46],[2.14,.64],
 [1.76,.66],[1.84,.83],[1.45,.83],[1.49,.98],[1.12,.91],[.99,.98],
 [.72,.75],[.43,.51],[.12,.28]])


def wing(p):
    x,t,n=wing_coords(p); inside=np.zeros(x.shape,bool); ds=np.full(x.shape,np.inf)
    for a,b in zip(WING,np.roll(WING,-1,axis=0)):
        vx,vy=b-a; u=np.clip(((x-a[0])*vx+(t-a[1])*vy)/(vx*vx+vy*vy),0,1)
        ds=np.minimum(ds,(x-a[0]-u*vx)**2+(t-a[1]-u*vy)**2)
        if abs(vy)>1e-9:
            inside^=((a[1]>t)!=(b[1]>t))&(x<a[0]+(t-a[1])*vx/vy)
    d=np.sqrt(ds)*np.where(inside,-1,1)
    camber=.10*np.sin(np.pi*np.clip((t+.33)/1.4,0,1))*np.clip(x/.5,0,1)
    thick=.025+.060*np.clip(1-x/2.7,0,1)*np.clip(-d/.14,0,1)
    # Rounded intersection of the outline and curved thin wing cross-section.
    q=np.stack([d,np.abs(n-camber)-thick],axis=-1)
    return np.linalg.norm(np.maximum(q,0),axis=-1)+np.minimum(np.max(q,axis=-1),0)-.014


def field(name,p):
    f=np.full(p.shape[:-1],10.)
    def e(c,r,k=.07):
        nonlocal f; f=union(f,ell(p,c,r),k)
    def s(a,b,ra,rb,k=.055):
        nonlocal f; f=union(f,taper(p,a,b,ra,rb),k)
    if name=='black_wolf':
        e((0,-.19,.86),(.255,.65,.30)); e((0,.32,.93),(.30,.38,.37)); e((0,-.65,.87),(.235,.30,.27))
        s((0,.33,.96),(0,.56,1.24),.245,.19,.11)
        e((0,.66,1.30),(.225,.26,.205),.085)
        e((0,.91,1.21),(.145,.28,.12),.07); e((0,1.10,1.23),(.093,.12,.077),.04)
        e((0,.87,1.145),(.128,.24,.075),.035)
        for z in (-1,1):
            # Shorter, broader ears and cheek/neck volumes instead of floating tufts.
            s((z*.145,.55,1.40),(z*.20,.48,1.70),.102,.012,.045)
            e((z*.17,.53,1.19),(.135,.21,.17),.07)
            e((z*.17,.83,1.325),(.085,.115,.075),.03)
            a=(z*.205,.33,.88); b=(z*.235,.31,.49); c=(z*.23,.26,.17); d=(z*.23,.36,.075)
            s(a,b,.135,.078); s(b,c,.078,.043); s(c,d,.043,.056)
            e((z*.23,.41,.08),(.082,.13,.073),.025)
            a=(z*.18,-.65,.87); b=(z*.23,-.43,.53); c=(z*.23,-.72,.29); d=(z*.23,-.65,.083)
            s(a,b,.172,.103); s(b,c,.103,.052); s(c,d,.052,.045)
            e((z*.23,-.57,.08),(.08,.128,.073),.025)
        for a,b,ra,rb in [((0,-.82,.90),(0,-1.07,.76),.13,.15),((0,-1.07,.76),(.035,-1.36,.46),.15,.145),((.035,-1.36,.46),(.09,-1.61,.35),.145,.085),((.09,-1.61,.35),(.14,-1.76,.40),.085,.012)]:
            s(a,b,ra,rb)
    elif name=='phoenix':
        e((0,-.10,.92),(.255,.49,.32)); e((0,.21,1.02),(.245,.33,.30)); s((0,.21,1.08),(0,.37,1.38),.18,.12,.095)
        e((0,.43,1.48),(.152,.205,.16),.07); s((0,.57,1.45),(0,.77,1.39),.088,.012,.03)
        s((0,.40,1.58),(0,.13,1.81),.062,.009,.04)
        s((0,.30,1.58),(0,.04,1.70),.057,.008,.04)
        f=union(f,wing(p),.08)
        for j in (-1,0,1):
            s((j*.075,-.38,.88),(j*.18,-.93,.73),.115,.12,.08)
            s((j*.18,-.93,.73),(j*.30,-1.55,.51+abs(j)*.08),.12,.016,.075)
        for z in (-1,1):
            s((z*.12,-.03,.77),(z*.16,-.15,.55),.075,.045,.045)
            s((z*.16,-.15,.55),(z*.17,-.05,.40),.045,.036,.03)
            for j in (-1,0,1): s((z*.17,-.05,.40),(z*.17+j*.045,.07,.37),.032,.012,.023)
            e((z*.127,.49,1.50),(.047,.075,.052),.025)
    else: raise ValueError('unknown species')
    return f


def colors(name,v):
    x,y,z=v.T; a=np.abs(x)
    def blend(c,d,t):
        return np.asarray(c)+(np.asarray(d)-c)*np.clip(t,0,1)[...,None]
    def mask(c,r):
        return np.clip(1-np.sum(((v-c)/r)**2,axis=1),0,1)
    if name=='black_wolf':
        rgb=blend([27,35,49],[66,78,94],(z-.2)/1.35)
        chest=np.exp(-((y-.43)/.27)**2-((z-.82)/.34)**2)*np.clip(1-a/.35,0,1)
        rgb=blend(rgb,[100,113,130],chest*.70)
        muzzle=(y>.83)&(z<1.24); rgb=blend(rgb,[84,94,111],muzzle*.68)
        rgb=blend(rgb,[16,20,30],(y>1.12)*np.clip((y-1.12)/.06,0,1))
        for sign in (-1,1):
            eye=mask([sign*.212,.855,1.33],[.075,.095,.050]); rgb=blend(rgb,[7,13,21],np.minimum(eye*4,1));
            iris=mask([sign*.23,.87,1.33],[.055,.047,.030]); rgb=blend(rgb,[75,216,250],np.minimum(iris*5,1));
            pupil=mask([sign*.245,.886,1.33],[.040,.015,.024]); rgb=blend(rgb,[11,24,34],np.minimum(pupil*6,1))
    else:
        rgb=blend([120,27,41],[232,101,42],(z-.4)/1.3)
        chest=np.exp(-((y-.32)/.24)**2-((z-1.04)/.42)**2)*np.clip(1-a/.32,0,1)
        rgb=blend(rgb,[250,183,64],chest*.9)
        wx,t,n=wing_coords(v); w=np.clip((wx-.21)/.34,0,1)
        # Broad contiguous color bands follow the wing, not separate overlapping coverts.
        band=np.clip((t-.07)/.72,0,1); wingrgb=blend([235,128,45],[111,24,48],band*.92)
        wingrgb=blend(wingrgb,[251,175,58],np.exp(-((t+.10)/.16)**2)*.60)
        # Low contrast painted feather divisions in the broad trailing region.
        ridge=np.exp(-(np.sin(np.pi*(wx-.46*t)/.34)/.15)**2)*np.clip((t-.28)/.35,0,1)*np.clip((wx-.55)/.6,0,1)
        wingrgb=blend(wingrgb,[88,27,43],ridge*.22)
        rgb=blend(rgb,wingrgb,w)
        rgb=blend(rgb,[249,184,62],np.clip((z-1.59)/.13,0,1)*(a<.18))
        rgb=blend(rgb,[248,178,64],np.clip((y-.60)/.10,0,1)*(z>1.32))
        rgb=blend(rgb,[200,128,49],np.clip((.61-z)/.16,0,1)*(np.abs(y)<.24)*(a<.25))
        for sign in (-1,1):
            eye=mask([sign*.158,.51,1.51],[.06,.085,.056]); rgb=blend(rgb,[58,25,27],np.minimum(eye*4,1));
            iris=mask([sign*.168,.53,1.51],[.048,.040,.033]); rgb=blend(rgb,[255,229,126],np.minimum(iris*6,1));
            pupil=mask([sign*.18,.54,1.51],[.038,.017,.023]); rgb=blend(rgb,[35,18,23],np.minimum(pupil*6,1))
    return np.uint8(np.clip(rgb,0,255))


def sculpt(name,step=.032):
    if not .02<=step<=.05: raise ValueError('step outside review range')
    bounds=((-0.65,-2.0,-.13),(.65,1.42,1.94)) if name=='black_wolf' else ((-2.75,-1.85,.16),(2.75,1.,2.37))
    lo,hi=map(np.asarray,bounds)
    axes=[np.arange(a,b+step,step,dtype=np.float32) for a,b in zip(lo,hi)]
    p=np.stack(np.meshgrid(*axes,indexing='ij'),axis=-1)
    f=field(name,p).astype(np.float32)
    if any(np.take(f,i,axis=a).min()<=0 for a in range(3) for i in (0,-1)): raise ValueError('clipped field')
    v,faces,_,_=marching_cubes(f,0,spacing=(step,)*3,allow_degenerate=False)
    v=v+lo
    # Two Taubin pairs remove sampling stair-steps without shrinking the silhouette.
    edge=np.unique(np.sort(np.concatenate([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]]),axis=1),axis=0)
    src=np.r_[edge[:,0],edge[:,1]]; dst=np.r_[edge[:,1],edge[:,0]]
    degree=np.bincount(src,minlength=len(v))[:,None]
    for gain in (.5,-.52,.5,-.52):
        avg=np.zeros_like(v); np.add.at(avg,src,v[dst]); v+=gain*(avg/np.maximum(degree,1)-v)
    volume=np.einsum('ij,ij->i',v[faces[:,0]],np.cross(v[faces[:,1]],v[faces[:,2]])).sum()/6
    if volume<0: faces=faces[:,::-1].copy()
    return v,faces,colors(name,v)


def audit(v,f):
    edges=Counter(); parent=list(range(len(v)))
    def root(a):
        while a!=parent[a]: parent[a]=parent[parent[a]]; a=parent[a]
        return a
    for a,b,c in f.tolist():
        for i,j in ((a,b),(b,c),(c,a)):
            edges[tuple(sorted((i,j)))]+=1; parent[root(i)]=root(j)
    return dict(vertices=len(v),triangles=len(f),components=len({root(i) for i in range(len(v))}),
                nonmanifold_edges=sum(n!=2 for n in edges.values()),finite=bool(np.isfinite(v).all()))


def export(name,out,step=.032):
    v,f,c=sculpt(name,step); r=audit(v,f)
    if not r['finite'] or r['components']!=1 or r['nonmanifold_edges']: raise ValueError(str(r))
    out=Path(out); out.mkdir(parents=True,exist_ok=False)
    with (out/'creature.ply').open('w',encoding='ascii') as h:
        h.write('ply\nformat ascii 1.0\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nelement face %d\nproperty list uchar int vertex_indices\nend_header\n'%(len(v),len(f)))
        for p,col in zip(v,c): h.write('%.7f %.7f %.7f %d %d %d\n'%(*p,*col))
        for face in f: h.write('3 %d %d %d\n'%tuple(face))
    r.update(name=name,version=VERSION,step=step,sha256=hashlib.sha256((out/'creature.ply').read_bytes()).hexdigest(),approval='review_only')
    (out/'manifest.json').write_text(json.dumps(r,indent=2),encoding='utf8')
    return v,f,c,r


def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); p.add_argument('--step',type=float,default=.032); a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    for name in ('black_wolf','phoenix'): print(json.dumps(export(name,a.out/name,a.step)[3]))

if __name__=='__main__': main()
