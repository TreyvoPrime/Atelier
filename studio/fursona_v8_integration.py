"""CPU-only Unity placement fixture: actual creature meshes plus simple original blocks."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from studio.fursona_v8_native import load_ply
from studio.fursona_v6_review import panel
from studio.fursona_v7_review import font

def study(root,out):
    root=Path(root);meshes=[];placements=[]
    for name,location in [('black_wolf',(-1.5,0,0)),('phoenix',(1.4,.65,.7))]:
        a=json.loads((root/name/'asset.json').read_text());path=root/name/'creature.ply'
        if hashlib.sha256(path.read_bytes()).hexdigest()!=a['files']['creature.ply']:raise ValueError('asset revision mismatch')
        v,f,c=load_ply(path);v-=np.array([0,0,v[:,2].min()]);v+=np.asarray(location);meshes.append((v,f,np.uint8(c*255)));placements.append(dict(asset_id=a['asset_id'],revision=a['revision'],position_m=location,scale=1))
    # Original low-poly blocks are only placement/scale references, not Buildsona assets.
    def box(center,size,color):
        x,y,z=np.asarray(center);a,b,c=np.asarray(size)/2;v=np.array([(x+i*a,y+j*b,z+k*c) for i,j,k in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]);f=np.array([(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]);meshes.append((v,f,np.tile(color,(8,1)).astype(np.uint8)))
    box((0,0,-.11),(8,5,.22),(86,99,111));box((1.4,.65,.35),(1,1,.7),(108,112,120));box((-3,-1.9,1.2),(.38,.38,2.4),(123,130,141));box((3,-1.9,1.2),(.38,.38,2.4),(123,130,141));box((0,-1.9,2.4),(6.4,.38,.35),(123,130,141))
    vs=[];fs=[];cs=[];off=0
    for v,f,c in meshes:vs.append(v);fs.append(f+off);cs.append(c);off+=len(v)
    m=tuple(map(np.concatenate,(vs,fs,cs)));im=Image.new('RGB',(1920,1080),(12,17,26));d=ImageDraw.Draw(im);d.text((35,18),'FURSONA V8 / UNITY PLACEMENT FIXTURE',font=font(40,True),fill='#eef3fa');d.text((38,74),'Actual creature geometry / original scale blocks / CPU review only',font=font(24),fill='#9cb4cd');im.paste(panel('black_wolf',m,(2.1,4,2.5),'natural',size=(1850,920),ss=1.1),(35,120));im.save(out,quality=95,subsampling=0)
    (root/'placement_fixture.json').write_text(json.dumps(dict(schema='atelier.scene.fixture/0.1',placements=placements,environment='original test blocks',native=False,approval=False),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();study(a.root,a.out)
