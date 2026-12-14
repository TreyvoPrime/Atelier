"""Actual V7 mesh and pose inspection, using the unchanged V6 CPU rasterizer."""
import argparse,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from studio.fursona_v7 import build,export,BUDGET
from studio.fursona_v7_rig import review
from studio.fursona_v6_review import panel,read_mesh
from studio.fursona_v6 import sculpt

def font(size,bold=False):
    try:return ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf',size)
    except OSError:return ImageFont.load_default()

def board(out,baseline_root=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);im=Image.new('RGB',(3840,1920),(12,17,26));draw=ImageDraw.Draw(im)
    draw.text((38,22),'FURSONA / V7',font=font(78,True),fill=(238,243,251));draw.text((42,115),'ATELIER STUDIO / ANATOMICAL COMPONENTS + VERIDIAN SPIRIT / ACTUAL CPU MESH RENDER',font=font(30),fill=(156,180,205))
    comp=Image.new('RGB',(2200,1420),(12,17,26));cd=ImageDraw.Draw(comp);cd.text((28,15),'FURSONA / V6 vs V7 — SAME CAMERA, NATURAL FORM',font=font(32,True),fill=(240,244,250))
    views=Image.new('RGB',(2200,2240),(12,17,26));vd=ImageDraw.Draw(views);vd.text((28,15),'FURSONA / V7 — MULTI-VIEW + SAMPLE DEFORMATION',font=font(32,True),fill=(240,244,250))
    for i,n in enumerate(BUDGET):
        base=read_mesh(Path(baseline_root)/n/'creature.ply') if baseline_root else sculpt(n)[0]
        a=build(n,base if n=='black_wolf' else None);r=export(a,out/n);mesh=a.mesh();posed,rig=review(a);(out/n/'rig.json').write_text(json.dumps(rig,separators=(',',':')));print(n,r['triangles'],r['components'],rig['diagnostics'],flush=True)
        y=178+i*867;draw.text((40,y),n.replace('_',' ').upper(),font=font(39,True),fill=(234,239,248));draw.text((2510,y+5),f"{r['triangles']:,} TRIANGLES / {r['components']} CLOSED PARTS",font=font(30),fill=(156,180,205))
        d=(2.6,2.1,.38) if i==0 else (.4,3,-.9)
        for j,level in enumerate(('natural','awakened','ascended')):
            x=40+j*1260;p=panel(n,mesh,d,level,size=(1248,810));p.save(out/n/(level+'.jpg'),quality=95);im.paste(p,(x,y+49));draw.text((x+24,y+67),level.upper(),font=font(30),fill=(222,235,247))
        for j,(title,m) in enumerate([('V6',base),('V7',mesh)]):
            x=28+j*1080;y2=75+i*670;comp.paste(panel(n,m,d,'natural',size=(1060,625),ss=1.25),(x,y2));cd.text((x+18,y2+14),n.upper()+' / '+title,font=font(24),fill=(235,240,250))
        for j,(title,dr,m) in enumerate([('FRONT',(0,3,.18),mesh),('PROFILE',(3,0,.12),mesh),('REAR',(1,-3,1),mesh),('POSE STUDY',d,posed)]):
            x=28+(j%2)*1080;y2=70+i*1070+(j//2)*535;views.paste(panel(n,m,dr,'natural',size=(1060,520),ss=1.15),(x,y2));vd.text((x+15,y2+14),n.upper()+' / '+title,font=font(23),fill=(235,240,250))
    im.save(out/'showcase.jpg',quality=95,subsampling=0);comp.save(out/'comparison.jpg',quality=94,subsampling=0);views.save(out/'views.jpg',quality=94,subsampling=0)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--baseline',type=Path);a=p.parse_args();board(a.out,a.baseline)

# Optional inspection utilities are deliberately separate from the hero renderer.
def detail_sheet(root,out):
    import numpy as np
    from studio.fursona_v6_review import raster
    root=Path(root);im=Image.new('RGB',(2240,1460),(12,17,26));draw=ImageDraw.Draw(im)
    draw.text((25,15),'FURSONA / V7 — FACE & TOPOLOGY INSPECTION',font=font(32,True),fill=(238,243,251))
    for i,n in enumerate(BUDGET):
        # Read multipart PLY without the V6 single-component gate.
        path=root/n/'creature.ply'
        with path.open() as h:
            nv=nf=0
            for line in h:
                if line.startswith('element vertex '):nv=int(line.split()[-1])
                if line.startswith('element face '):nf=int(line.split()[-1])
                if line.strip()=='end_header':break
            arr=np.loadtxt([next(h) for _ in range(nv)]);f=np.loadtxt([next(h) for _ in range(nf)],dtype=np.int64)[:,1:]
        v=arr[:,:3];c=arr[:,3:].astype(np.uint8);m=(v,f,c);y=65+i*690
        keep=(v[:,1]>.49)&(v[:,2]>1.10) if n=='black_wolf' else (np.abs(v[:,0])<.28)&(v[:,1]>.20)&(v[:,2]>1.35)
        faces=f[np.all(keep[f],axis=1)];ids=np.unique(faces);remap=np.full(len(v),-1);remap[ids]=np.arange(len(ids));crop=(v[ids],remap[faces],c[ids]);d=(2.6,2.1,.38) if i==0 else (1.8,3,.4)
        im.paste(panel(n,crop,d,'natural',size=(1080,655),ss=1.4),(25,y));draw.text((42,y+14),n.upper()+' / FACE GEOMETRY CROP',font=font(23),fill=(235,240,250))
        # Depth tested visible-edge rendering of the actual triangle mesh.
        w,h=1080,655;direction=np.asarray((2.6,2.1,.38) if i==0 else (.4,3,-.9),float);direction/=np.linalg.norm(direction);right=np.cross([0,0,1],direction);right/=np.linalg.norm(right);up=np.cross(direction,right);q=v@np.stack([right,up],axis=1);lo=q.min(0);hi=q.max(0);scale=min(w*.86/(hi[0]-lo[0]),h*.82/(hi[1]-lo[1]));q=(q-(lo+hi)/2)*scale;q[:,1]*=-1;q+=[w/2,h/2];depth=v@direction;zb=np.full((h,w),-np.inf);rgb=np.zeros((h,w,3),np.uint8);rgb[:]=[24,31,44];raster(q,depth,f,np.tile(np.array([49,65,83],np.uint8),(len(v),1)),rgb,zb)
        for a,b in np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0):
            count=max(2,int(np.linalg.norm(q[a]-q[b]))+1);t=np.linspace(0,1,count);p=q[a]+(q[b]-q[a])*t[:,None];z=depth[a]+(depth[b]-depth[a])*t;xx=np.clip(np.rint(p[:,0]).astype(int),0,w-1);yy=np.clip(np.rint(p[:,1]).astype(int),0,h-1);visible=z>=zb[yy,xx]-.018;rgb[yy[visible],xx[visible]]=[130,159,184]
        im.paste(Image.fromarray(rgb),(1130,y));draw.text((1147,y+14),n.upper()+' / VISIBLE TRIANGLE EDGES',font=font(23),fill=(235,240,250))
    im.save(out,quality=95,subsampling=0)
