"""High-resolution antialiased review of the exported V6 assets; no concept art."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from studio.fursona_v5 import LEVELS,PROFILES,emission,spirit
from studio.fursona_v4_review import raster
from studio.fursona_v6 import BUDGETS,checked


def read_mesh(path):
    with Path(path).open() as h:
        nv=nf=None
        for line in h:
            if line.startswith('element vertex '): nv=int(line.split()[-1])
            if line.startswith('element face '): nf=int(line.split()[-1])
            if line.strip()=='end_header': break
        if nv is None or nf is None: raise ValueError('missing mesh counts')
        a=np.loadtxt([next(h) for _ in range(nv)]); f=np.loadtxt([next(h) for _ in range(nf)],dtype=np.int64)
    v,c=a[:,:3],a[:,3:].astype(np.uint8); f=f[:,1:]; checked(v,f); return v,f,c


def panel(name,mesh,direction,level,time=.6,size=(1248,810),ss=1.5):
    # Supersample real triangles, including effects, then resolve with Lanczos.
    w,h=map(lambda n: int(n*ss),size); v,f,c=mesh; d=np.array(direction,float); d/=np.linalg.norm(d)
    r=np.cross([0,0,1],d); r/=np.linalg.norm(r); u=np.cross(d,r); basis=np.stack([r,u],axis=1)
    xy=v@basis; low=xy.min(0); high=xy.max(0); center=(low+high)/2
    scale=min(w*.80/(high[0]-low[0]),h*.76/(high[1]-low[1]))
    def project(p):
        q=(p@basis-center)*scale; q[:,1]*=-1; return q+[w/2,h*.53]
    xy=project(v); depth=v@d
    fn=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); norm=np.zeros_like(v)
    for i in range(3): np.add.at(norm,f[:,i],fn)
    norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-8)
    key=.65*d-.52*r+.88*u; key/=np.linalg.norm(key)
    diff=np.clip(norm@key,0,1); rim=(1-np.clip(norm@d,0,1))**2
    tone=.74*np.interp(diff,[0,.23,.31,.61,.70,1],[.62,.62,.87,.87,1.16,1.24])+.26*(.55+.66*diff)
    k=LEVELS[level]; color,hot=map(np.asarray,PROFILES[name]); e=emission(name,v,level)
    col=c*tone[:,None]+[13,18,25]+rim[:,None]*([35,43,54]+color*.30*k)
    col=np.uint8(np.clip(col*(1-e[:,None]*.82)+hot*e[:,None]*1.3,0,255))
    yy,xx=np.ogrid[0:h,0:w]; glow=np.maximum(0,1-((xx-w*.48)/(w*.70))**2-((yy-h*.43)/(h*.82))**2)
    bg=np.uint8(np.array([16,22,33])+glow[...,None]*[35,43,58]); im=bg.copy(); zb=np.full((h,w),-np.inf); raster(xy,depth,f,col,im,zb)
    if not k: return Image.fromarray(im).resize(size,Image.Resampling.LANCZOS)
    mask=np.isfinite(zb); sil=Image.fromarray(np.uint8(mask)*255); blur=w/700
    broad=np.asarray(sil.filter(ImageFilter.GaussianBlur(19*blur)),np.float32)/255; narrow=np.asarray(sil.filter(ImageFilter.GaussianBlur(5*blur)),np.float32)/255
    out=im.astype(np.float32)+(broad*.30+narrow*.46)[...,None]*(~mask)[...,None]*k*color.astype(np.float32)
    effects=spirit(name,mesh,level,time); energy=Image.new('L',(w,h)); core=Image.new('L',(w,h)); ed=ImageDraw.Draw(energy); cd=ImageDraw.Draw(core)
    def visible(x,y,z):
        ix,iy=int(round(x)),int(round(y)); return 0<=ix<w and 0<=iy<h and z>=zb[iy,ix]-.015
    for trail in effects['trails']:
        p=np.asarray(trail['points']); q=project(p); z=p@d
        for i in range(len(q)-1):
            mid=(q[i]+q[i+1])/2
            if visible(*mid,(z[i]+z[i+1])/2):
                alpha=int(255*trail['alpha']*np.sin(np.pi*(i+.5)/(len(q)-1))**.6); line=[tuple(q[i]),tuple(q[i+1])]
                ed.line(line,fill=alpha,width=max(1,round(4*blur))); cd.line(line,fill=alpha,width=max(1,round(blur)))
    for particle in effects['particles']:
        p=np.asarray(particle['position']); px,py=project(p[None])[0]
        if visible(px,py,float(p@d)):
            radius=max(1.,particle['radius']*scale); alpha=int(255*particle['alpha']); ed.ellipse((px-radius,py-radius,px+radius,py+radius),fill=alpha); cd.ellipse((px-blur,py-blur,px+blur,py+blur),fill=alpha)
    for layer,rad,col,gain in [(energy,7*blur,color,1.8),(energy,2*blur,color,.65),(core,0,hot,.90)]:
        a=np.asarray(layer.filter(ImageFilter.GaussianBlur(rad)) if rad else layer,dtype=np.float32)/255; out+=a[...,None]*np.asarray(col,np.float32)*gain
    return Image.fromarray(np.uint8(np.clip(out,0,255))).resize(size,Image.Resampling.LANCZOS)


def showcase(root,out):
    root=Path(root); W,H=3840,1920; im=Image.new('RGB',(W,H),(12,17,26)); draw=ImageDraw.Draw(im)
    try: title=ImageFont.truetype('DejaVuSans-Bold.ttf',78); med=ImageFont.truetype('DejaVuSans-Bold.ttf',39); small=ImageFont.truetype('DejaVuSans.ttf',30)
    except OSError: title=med=small=ImageFont.load_default()
    draw.text((38,22),'FURSONA / V6',font=title,fill=(238,243,251)); draw.text((42,115),'ATELIER STUDIO  /  HIGH-FIDELITY SCULPT & SPIRIT REVIEW  /  ACTUAL MESH RENDER',font=small,fill=(156,180,205))
    for i,name in enumerate(BUDGETS):
        mesh=read_mesh(root/name/'creature.ply'); report=json.loads((root/name/'manifest.json').read_text()); y=178+i*867
        draw.text((40,y),name.replace('_',' ').upper(),font=med,fill=(234,239,248)); draw.text((2720,y+5),f"{report['triangles']:,} TRIANGLES / 1 SURFACE",font=small,fill=(156,180,205))
        direction=(2.6,2.1,.38) if i==0 else (1.25,3,.88)
        for j,level in enumerate(('natural','awakened','ascended')):
            x=40+j*1260; im.paste(panel(name,mesh,direction,level),(x,y+49)); draw.text((x+24,y+67),level.upper(),font=small,fill=(222,235,247))
    im.save(out,quality=96,subsampling=0)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--build',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args(); showcase(a.build,a.out)
