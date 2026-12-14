"""Depth-buffered orthographic review of Fursona V4 mesh data (not Blender)."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from studio.fursona_v4 import sculpt
from studio.fursona_v3 import audit

try:
    from numba import njit
except ImportError:
    def njit(fn): return fn

@njit
def raster(xy,depth,faces,col,im,zb):
    h,w=zb.shape
    for a,b,c in faces:
        ax,ay=xy[a]; bx,by=xy[b]; cx,cy=xy[c]
        denom=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        if abs(denom)<1e-9: continue
        for y in range(max(0,int(np.floor(min(ay,by,cy)))),min(h,int(np.ceil(max(ay,by,cy)))+1)):
            for x in range(max(0,int(np.floor(min(ax,bx,cx)))),min(w,int(np.ceil(max(ax,bx,cx)))+1)):
                u=((by-cy)*(x+.5-cx)+(cx-bx)*(y+.5-cy))/denom
                v=((cy-ay)*(x+.5-cx)+(ax-cx)*(y+.5-cy))/denom
                t=1-u-v
                if u>=-1e-7 and v>=-1e-7 and t>=-1e-7:
                    z=u*depth[a]+v*depth[b]+t*depth[c]
                    if z>zb[y,x]:
                        zb[y,x]=z
                        for k in range(3): im[y,x,k]=u*col[a,k]+v*col[b,k]+t*col[c,k]


def panel(mesh,direction,size=(810,430)):
    v,f,c=mesh; w,h=size
    d=np.asarray(direction,float); d/=np.linalg.norm(d)
    r=np.cross([0,0,1],d); r/=np.linalg.norm(r); u=np.cross(d,r)
    xy=v@np.stack([r,u],axis=1); low=xy.min(0); high=xy.max(0)
    scale=min((w-100)/(high[0]-low[0]),(h-76)/(high[1]-low[1]))
    xy=(xy-(low+high)/2)*scale; xy[:,1]*=-1; xy+=[w/2,h/2+7]
    fn=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    normals=np.zeros_like(v)
    for i in range(3): np.add.at(normals,f[:,i],fn)
    normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-8)
    key=.6*d-.55*r+.85*u; key/=np.linalg.norm(key)
    diffuse=np.clip(normals@key,0,1); front=np.clip(normals@d,0,1)
    bands=np.interp(diffuse,[0,.26,.33,.66,.73,1],[.48,.48,.80,.80,1.08,1.12])
    tone=.78*bands+.22*(.50+.65*diffuse)
    rim=(1-front)**2*np.clip(normals@(u+.4*r),0,1)
    col=np.uint8(np.clip(c*tone[:,None]+np.array([10,15,22])+rim[:,None]*np.array([54,65,82]),0,255))
    yy,xx=np.mgrid[0:h,0:w]; glow=np.maximum(0,1-((xx-w*.48)/(w*.82))**2-((yy-h*.42)/(h*.85))**2)
    im=np.uint8(np.array([26,33,46])+glow[...,None]*np.array([37,43,52])); zb=np.full((h,w),-np.inf)
    raster(xy,v@d,f,col,im,zb)
    return Image.fromarray(im)


def showcase(path,step=.024):
    W,H=1700,1110; im=Image.new('RGB',(W,H),(15,20,30)); draw=ImageDraw.Draw(im)
    try: title=ImageFont.truetype('DejaVuSans-Bold.ttf',38); med=ImageFont.truetype('DejaVuSans-Bold.ttf',22); small=ImageFont.truetype('DejaVuSans.ttf',16)
    except OSError: title=med=small=ImageFont.load_default()
    draw.text((30,18),'FURSONA / V4',font=title,fill=(235,240,249)); draw.text((32,68),'ATELIER STUDIO  /  SURFACE SCULPT + CEL STUDY  /  ACTUAL GENERATED GEOMETRY',font=small,fill=(148,171,197))
    for i,name in enumerate(('black_wolf','phoenix')):
        mesh=sculpt(name,step); report=audit(*mesh[:2]); y=105+i*500
        draw.text((32,y),name.replace('_',' ').upper(),font=med,fill=(230,238,247)); draw.text((1080,y+4),f"{report['triangles']:,} TRIANGLES  /  {report['components']} CONNECTED SURFACE",font=small,fill=(148,171,197))
        views=[('THREE-QUARTER',(2,2.5,.65)),('PROFILE',(1,0,.08))] if i==0 else [('FRONT / LOW',(.10,3,-.85)),('THREE-QUARTER / HIGH',(1.5,2,2))]
        for j,(label,d) in enumerate(views):
            x=30+j*835; im.paste(panel(mesh,d,(815,448)),(x,y+34)); draw.text((x+15,y+46),label,font=small,fill=(215,228,241))
    im.save(path,quality=94,subsampling=0)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,required=True); p.add_argument('--step',type=float,default=.024); a=p.parse_args()
    if a.out.exists(): raise FileExistsError(a.out)
    showcase(a.out,a.step)
