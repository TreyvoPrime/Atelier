"""Render actual V5 meshes and optional spirit layers, using a CPU depth buffer."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from studio.fursona_v4_review import raster
from studio.fursona_v5 import PROFILES, LEVELS, sculpt, spirit, emission, export


def panel(name,mesh,direction,level,time=0.,size=(700,410)):
    v,f,c=mesh; w,h=size; d=np.asarray(direction,float); d/=np.linalg.norm(d)
    r=np.cross([0,0,1],d); r/=np.linalg.norm(r); u=np.cross(d,r); basis=np.stack([r,u],axis=1)
    xy=v@basis; low=xy.min(0); high=xy.max(0); center=(low+high)/2
    scale=min((w-135)/(high[0]-low[0]),(h-115)/(high[1]-low[1]))
    def project(p):
        xy=(p@basis-center)*scale; xy[:,1]*=-1; return xy+[w/2,h/2+8]
    xy=project(v); depth=v@d
    fn=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); norm=np.zeros_like(v)
    for i in range(3): np.add.at(norm,f[:,i],fn)
    norm/=np.maximum(np.linalg.norm(norm,axis=1)[:,None],1e-8)
    key=.7*d-.45*r+.95*u; key/=np.linalg.norm(key)
    diff=np.clip(norm@key,0,1); rim=(1-np.clip(norm@d,0,1))**2
    bands=np.interp(diff,[0,.24,.31,.64,.71,1],[.51,.51,.80,.80,1.12,1.17]); tone=.75*bands+.25*(.5+.67*diff)
    k=LEVELS[level]; color,hot=map(np.asarray,PROFILES[name]); e=emission(name,v,level)
    col=c*tone[:,None]+[10,13,18]+rim[:,None]*([26,32,40]+color*.34*k)
    col=col*(1-e[:,None]*.8)+hot*e[:,None]*1.30
    col=np.uint8(np.clip(col,0,255)); yy,xx=np.mgrid[0:h,0:w]
    bg=np.array([17,23,33])+np.maximum(0,1-((xx-w*.5)/(w*.78))**2-((yy-h*.44)/(h*.85))**2)[...,None]*[29,35,43]
    im=np.uint8(bg); zb=np.full((h,w),-np.inf); raster(xy,depth,f,col,im,zb)
    if not k: return Image.fromarray(im)
    mask=np.isfinite(zb); sil=Image.fromarray(np.uint8(mask)*255)
    broad=np.asarray(sil.filter(ImageFilter.GaussianBlur(22)),float)/255
    narrow=np.asarray(sil.filter(ImageFilter.GaussianBlur(6)),float)/255
    halo=(broad*.38+narrow*.54)*(~mask)*k
    out=im.astype(float)+halo[...,None]*color
    effects=spirit(name,mesh,level,time)
    energy=Image.new('L',(w,h)); core=Image.new('L',(w,h)); ed=ImageDraw.Draw(energy); cd=ImageDraw.Draw(core)
    def visible(x,y,z):
        ix,iy=int(round(x)),int(round(y)); return 0<=ix<w and 0<=iy<h and z>=zb[iy,ix]-.015
    for trail in effects['trails']:
        p=np.asarray(trail['points']); q=project(p); z=p@d
        for i in range(len(q)-1):
            mid=(q[i]+q[i+1])/2
            if visible(*mid,(z[i]+z[i+1])/2):
                fade=np.sin(np.pi*(i+.5)/(len(q)-1))**.6; alpha=int(255*trail['alpha']*fade)
                line=[tuple(q[i]),tuple(q[i+1])]; ed.line(line,fill=alpha,width=5); cd.line(line,fill=alpha,width=1)
    for particle in effects['particles']:
        p=np.asarray(particle['position']); px,py=project(p[None])[0]
        if visible(px,py,float(p@d)):
            radius=max(1.,particle['radius']*scale); alpha=int(255*particle['alpha']); box=(px-radius,py-radius,px+radius,py+radius)
            ed.ellipse(box,fill=alpha); cd.ellipse((px-1,py-1,px+1,py+1),fill=alpha)
    bloom=np.asarray(energy.filter(ImageFilter.GaussianBlur(8)),float)/255; glow=np.asarray(energy.filter(ImageFilter.GaussianBlur(2)),float)/255; cores=np.asarray(core,float)/255
    out+=bloom[...,None]*color*1.9+glow[...,None]*color*.65+cores[...,None]*hot*.85
    return Image.fromarray(np.uint8(np.clip(out,0,255)))


def showcase(out,time=.6):
    out=Path(out); out.mkdir(parents=True,exist_ok=False)
    W,H=2180,1040; im=Image.new('RGB',(W,H),(12,17,26)); draw=ImageDraw.Draw(im)
    try: title=ImageFont.truetype('DejaVuSans-Bold.ttf',42); med=ImageFont.truetype('DejaVuSans-Bold.ttf',23); small=ImageFont.truetype('DejaVuSans.ttf',17)
    except OSError: title=med=small=ImageFont.load_default()
    draw.text((30,20),'FURSONA / V5',font=title,fill=(238,242,251)); draw.text((33,76),'ATELIER STUDIO   /   VERIDIAN SPIRIT LAB   /   GENERATED GEOMETRY + INDEPENDENT FX',font=small,fill=(156,180,205))
    for i,name in enumerate(PROFILES):
        step=.030 if name=='black_wolf' else .024; mesh=sculpt(name,step); report=export(name,out/name,mesh,step,'awakened'); y=115+i*451
        draw.text((30,y),name.replace('_',' ').upper(),font=med,fill=(234,239,248)); draw.text((1710,y+4),f"{report['triangles']:,} TRIANGLES / 1 SURFACE",font=small,fill=(156,180,205))
        direction=(2.3,2.6,.55) if i==0 else (.65,3,.30)
        for j,level in enumerate(('natural','awakened','ascended')):
            x=30+j*710; im.paste(panel(name,mesh,direction,level,time,(700,410)),(x,y+33)); draw.text((x+14,y+45),level.upper(),font=small,fill=(223,235,249))
    im.save(out/'showcase.jpg',quality=95,subsampling=0)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); p.add_argument('--time',type=float,default=.6); a=p.parse_args(); showcase(a.out,a.time)
