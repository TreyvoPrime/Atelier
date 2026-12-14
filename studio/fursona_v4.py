"""Fursona V4: directional surface relief and refined connected creature sculpts."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from skimage.measure import marching_cubes
from studio import fursona_v3 as v3

NAMES=('black_wolf','phoenix')
VERSION='4.0-review'

def coords(p):
    x=np.abs(p[...,0]); dy=.16-.08*x-p[...,1]; dz=1.12+.17*x+.10*x*x-p[...,2]
    return x,.78*dy+.626*dz,.626*dy-.78*dz

def feather(x,t):
    phase=(x-.48*t-.075*np.sin(3*t))/.29
    seam=np.exp(-(np.sin(np.pi*phase)/.24)**2)
    row=np.exp(-((t-.25-.055*np.cos(phase*2*np.pi))/.055)**2)
    fade=np.clip((t-.10)/.34,0,1)*np.clip((x-.28)/.4,0,1)
    return seam,row,fade

def wing(p):
    x,t,n=coords(p); inside=np.zeros(x.shape,bool); ds=np.full(x.shape,np.inf)
    for a,b in zip(v3.WING,np.roll(v3.WING,-1,axis=0)):
        vx,vy=b-a; u=np.clip(((x-a[0])*vx+(t-a[1])*vy)/(vx*vx+vy*vy),0,1)
        ds=np.minimum(ds,(x-a[0]-u*vx)**2+(t-a[1]-u*vy)**2)
        if abs(vy)>1e-9: inside^=((a[1]>t)!=(b[1]>t))&(x<a[0]+(t-a[1])*vx/vy)
    d=np.sqrt(ds)*np.where(inside,-1,1); seam,row,fade=feather(x,t)
    relief=(.036*(1-seam)*fade+.013*(1-row))*np.clip(-d/.07,0,1)
    thick=.032+.064*np.clip(1-x/2.7,0,1)*np.clip(-d/.14,0,1)+relief
    camber=.08*np.sin(np.pi*np.clip((t+.33)/1.4,0,1))
    q=np.stack([d,np.abs(n-camber)-thick],axis=-1)
    return np.linalg.norm(np.maximum(q,0),axis=-1)+np.minimum(np.max(q,axis=-1),0)-.008

def field(name,p):
    f=np.full(p.shape[:-1],10.)
    def e(c,r,k=.045):
        nonlocal f; f=v3.union(f,v3.ell(p,c,r),k)
    def s(a,b,ra,rb,k=.035):
        nonlocal f; f=v3.union(f,v3.taper(p,a,b,ra,rb),k)
    if name=='black_wolf':
        e((0,-.12,.91),(.24,.64,.27)); e((0,.28,.99),(.29,.38,.36)); e((0,-.65,.89),(.235,.31,.26))
        s((0,.33,1.04),(0,.55,1.31),.26,.174,.075)
        e((0,.65,1.35),(.205,.255,.177),.055); e((0,.89,1.255),(.13,.25,.105)); e((0,1.09,1.255),(.092,.112,.076),.027); e((0,.90,1.18),(.109,.20,.051),.022)
        for sign in (-1,1):
            def m(x,y,z): return (sign*x,y,z)
            s(m(.127,.57,1.45),m(.20,.49,1.70),.094,.015,.025)
            s(m(.125,.87,1.394),m(.19,.70,1.425),.046,.059,.029)
            for a,b,ra in [((.14,.66,1.29),(.285,.43,1.22),.105),((.17,.51,1.19),(.34,.27,1.07),.108),((.19,.35,1.05),(.36,.13,.94),.105),((.15,.45,.92),(.24,.39,.70),.09)]: s(m(*a),m(*b),ra,.014,.028)
            for a,b,ra,rb in [((.195,.26,.96),(.235,.29,.58),.14,.081),((.235,.29,.58),(.225,.24,.20),.081,.049),((.225,.24,.20),(.225,.32,.085),.049,.054),((.18,-.65,.91),(.235,-.45,.58),.17,.112),((.235,-.45,.58),(.225,-.72,.29),.112,.053),((.225,-.72,.29),(.225,-.64,.085),.053,.048)]: s(m(*a),m(*b),ra,rb)
            for y in (.36,-.58):
                e(m(.225,y,.077),(.078,.122,.068),.025)
                for dx in (-.043,0,.043): e(m(.225+dx,y+.065,.059),(.029,.06,.047),.012)
        s((0,-.83,.91),(0,-1.13,.75),.12,.15); s((0,-1.13,.75),(.025,-1.43,.51),.15,.14); s((.025,-1.43,.51),(.10,-1.78,.42),.14,.019)
        for i in range(3): s((.015,-1.13-i*.14,.72-i*.085),(.025,-1.40-i*.14,.51-i*.05),.105-i*.016,.012,.025)
    elif name=='phoenix':
        e((0,-.10,.98),(.225,.44,.29)); e((0,.23,1.09),(.205,.30,.27)); s((0,.22,1.13),(0,.43,1.45),.16,.105,.063)
        e((0,.46,1.52),(.145,.188,.138),.041); s((0,.59,1.51),(0,.77,1.48),.075,.035,.025); s((0,.77,1.48),(0,.79,1.395),.035,.012,.015)
        for i in (-1,0,1): s((i*.052,.39,1.60),(i*.075,.10,1.89-abs(i)*.08),.055,.012,.026)
        f=v3.union(f,wing(p),.065)
        for j in (-2,-1,0,1,2):
            t=j/2; a=(t*.08,-.36,.93); b=(t*.19,-.86,.74); c=(t*.34,-1.50,.57); d=(t*.48,-2.19+.24*abs(t),.65+.12*abs(t))
            s(a,b,.105,.096,.045); s(b,c,.096,.069,.027); s(c,d,.069,.011,.020)
        for sign in (-1,1):
            s((sign*.11,-.04,.82),(sign*.15,-.14,.56),.076,.044); s((sign*.15,-.14,.56),(sign*.17,-.05,.41),.044,.031)
            for j in (-1,0,1): s((sign*.17,-.05,.41),(sign*.17+j*.043,.08,.38),.029,.021,.02)
            s((sign*.09,.61,1.565),(sign*.135,.44,1.60),.033,.038,.017)
    else: raise ValueError('unknown creature')
    return f

def colors(name,v):
    x,y,z=v.T; a=np.abs(x)
    def blend(c,d,t): return np.asarray(c)+(np.asarray(d)-c)*np.clip(t,0,1)[...,None]
    def spot(c,r): return np.exp(-np.sum(((v-c)/r)**2,axis=1))
    if name=='black_wolf':
        rgb=blend([25,28,40],[69,83,103],(z-.20)/1.35)
        ruff=np.exp(-((y-.35)/.33)**2-((z-1.06)/.40)**2); flow=.5+.5*np.cos(26*(z+.42*y+.11*a))
        rgb=blend(rgb,[121,141,163],ruff*(.20+.28*flow))
        rgb=blend(rgb,[103,115,132],np.exp(-((y-.91)/.27)**2-((z-1.19)/.11)**2)*.65)
        rgb=blend(rgb,[15,18,26],np.clip((y-1.075)/.065,0,1))
        mouth=np.exp(-((z-(1.184+.055*(y-.86)))/.017)**2)*np.clip((y-.76)/.10,0,1)*np.clip((1.14-y)/.08,0,1); rgb=blend(rgb,[20,22,30],mouth*.9)
        for sign in (-1,1):
            rgb=blend(rgb,[22,24,34],spot([sign*.154,.62,1.58],[.07,.08,.09])*.85)
            rgb=blend(rgb,[9,13,21],spot([sign*.181,.805,1.36],[.085,.080,.036]))
            rgb=blend(rgb,[88,220,246],np.clip(spot([sign*.182,.820,1.36],[.065,.047,.024])*1.35,0,1))
            rgb=blend(rgb,[9,21,31],spot([sign*.188,.833,1.36],[.06,.014,.024]))
    else:
        rgb=blend([108,22,43],[225,75,31],(z-.40)/1.37)
        breast=np.exp(-((y-.36)/.27)**2-((z-1.12)/.38)**2)*np.clip(1-a/.32,0,1); rgb=blend(rgb,[255,186,71],breast*.88)
        wx,t,n=coords(v); seam,row,fade=feather(wx,t)
        w=blend([252,174,59],[118,27,61],np.clip((t+.06)/1.09,0,1)); w=blend(w,[95,27,45],seam*fade*.56+row*.21); w=blend(w,[255,207,100],np.exp(-((t-.10)/.15)**2)*.48)
        rgb=blend(rgb,w,np.clip((wx-.19)/.29,0,1)*np.clip((y+1.27)/.24,0,1))
        rgb=blend(rgb,[255,185,54],np.clip((z-1.61)/.16,0,1)*(a<.17)); rgb=blend(rgb,[247,178,65],np.clip((y-.60)/.10,0,1)*(z>1.36))
        rgb=blend(rgb,[193,124,52],np.clip((.65-z)/.17,0,1)*(np.abs(y)<.25)*(a<.25)); rgb=blend(rgb,[247,140,55],np.clip((-y-.75)/1.30,0,1)*(a<.60))
        for sign in (-1,1):
            rgb=blend(rgb,[60,21,30],spot([sign*.130,.54,1.54],[.07,.073,.038]))
            rgb=blend(rgb,[255,237,143],np.clip(spot([sign*.137,.55,1.54],[.06,.037,.025])*1.3,0,1)); rgb=blend(rgb,[25,17,26],spot([sign*.14,.56,1.54],[.06,.012,.024]))
    return np.uint8(np.clip(rgb,0,255))

def sculpt(name,step=.024):
    if name not in NAMES or not np.isfinite(step) or not .020<=step<=.040: raise ValueError('invalid recipe')
    lo,hi=map(np.asarray,((-.62,-2.05,-.14),(.62,1.42,1.91)) if name=='black_wolf' else ((-2.80,-2.46,.14),(2.80,1.08,2.65)))
    axes=[np.arange(a,b+step,step,dtype=np.float32) for a,b in zip(lo,hi)]; f=np.empty(tuple(map(len,axes)),np.float32)
    for i in range(0,len(axes[0]),8):
        p=np.stack(np.meshgrid(axes[0][i:i+8],*axes[1:],indexing='ij'),axis=-1); f[i:i+8]=field(name,p)
    if any(np.take(f,i,axis=a).min()<=0 for a in range(3) for i in (0,-1)): raise ValueError('clipped field')
    v,faces,_,_=marching_cubes(f,0,spacing=(step,)*3,allow_degenerate=False); v=v+lo
    edge=np.unique(np.sort(np.concatenate([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]]),axis=1),axis=0)
    src=np.r_[edge[:,0],edge[:,1]]; dst=np.r_[edge[:,1],edge[:,0]]; degree=np.bincount(src,minlength=len(v))[:,None]
    for gain in (.43,-.45,.43,-.45):
        avg=np.zeros_like(v); np.add.at(avg,src,v[dst]); v+=gain*(avg/degree-v)
    if np.einsum('ij,ij->i',v[faces[:,0]],np.cross(v[faces[:,1]],v[faces[:,2]])).sum()<0: faces=faces[:,::-1].copy()
    return v,faces,colors(name,v)

def export(name,out,step=.024,mesh=None):
    v,f,c=sculpt(name,step) if mesh is None else mesh; r=v3.audit(v,f)
    areas=np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1)
    if not r['finite'] or r['components']!=1 or r['nonmanifold_edges'] or np.any(areas<1e-12): raise ValueError(str(r))
    out=Path(out); out.mkdir(parents=True,exist_ok=False)
    with (out/'creature.ply').open('w',encoding='ascii') as h:
        h.write('ply\nformat ascii 1.0\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nelement face %d\nproperty list uchar int vertex_indices\nend_header\n'%(len(v),len(f)))
        for p,col in zip(v,c): h.write('%.7f %.7f %.7f %d %d %d\n'%(*p,*col))
        for face in f: h.write('3 %d %d %d\n'%tuple(face))
    r.update(name=name,version=VERSION,step=step,sha256=hashlib.sha256((out/'creature.ply').read_bytes()).hexdigest(),approval='review_only')
    (out/'manifest.json').write_text(json.dumps(r,indent=2),encoding='utf8'); return r

def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); p.add_argument('--step',type=float,default=.024); a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=False)
    for name in NAMES: print(json.dumps(export(name,a.out/name,a.step)))
if __name__=='__main__': main()
