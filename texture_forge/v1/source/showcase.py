from pathlib import Path
import sys, numpy as np,trimesh as tr
from PIL import Image,ImageDraw,ImageFont
from render_support import render
R=Path(__file__).resolve().parents[1];P=R/'previews';P.mkdir(exist_ok=True)
INV=tr.transformations.rotation_matrix(np.pi/2,[1,0,0])
def load(path):
 s=tr.load(path,force='scene',process=False)
 for n in list(s.graph.transforms.children[s.graph.base_frame]):
  d=dict(s.graph.transforms.edge_data[(s.graph.base_frame,n)]);d['matrix']=INV@d['matrix'];s.graph.update(frame_from=s.graph.base_frame,frame_to=n,**d)
 return s

def compare(a,b,output,title):
 a=Image.open(a).convert('RGB');b=Image.open(b).convert('RGB');w,h=a.size;out=Image.new('RGB',(w*2,h+95),(21,29,33));d=ImageDraw.Draw(out);font='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';d.text((18,12),title,font=ImageFont.truetype(font,27),fill=(240,237,219));out.paste(a,(0,50));out.paste(b,(w,50));d.text((18,h+57),'BEFORE / TERRASONA V2',font=ImageFont.truetype(font,23),fill=(235,170,135));d.text((w+18,h+57),'AFTER / TEXTURE FORGE V1',font=ImageFont.truetype(font,23),fill=(167,220,165));out.save(output,quality=94)
for label,path in [('before',Path(sys.argv[1])),('after',R/'models/lakstin_village_textureforge_v1.glb')]:
 s=load(path)
 for name,cam,target,scale in [('market',(-15,-4,4.8),(-24,3,1.4),10),('bridge',(40,-15,9),(-5,-5,2),26)]:
  render(s,P/f'{name}_{label}.jpg',cam,target,scale,1100,720,True,False);print('rendered',label,name,flush=True)
 del s
for name in ['market','bridge']:compare(P/f'{name}_before.jpg',P/f'{name}_after.jpg',P/f'{name}_comparison.jpg','TEXTURE FORGE / '+name.upper()+' — IDENTICAL CAMERA AND GEOMETRY')
font='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';out=Image.new('RGB',(1200,700),(21,29,33));d=ImageDraw.Draw(out);d.text((20,12),'TEXTURE FORGE V1 / REUSABLE 1024² SURFACES',font=ImageFont.truetype(font,26),fill=(240,237,219))
for i,k in enumerate(['grass','dry_grass','road','soil','gravel','rock','forest','bank']):
 im=Image.open(R/'materials'/f'{k}_albedo.png');im=im.resize((284,284));x=8+i%4*300;y=52+i//4*324;out.paste(im,(x,y));d.text((x,y+288),k.replace('_',' ').title(),font=ImageFont.truetype(font,18),fill=(240,237,219))
out.save(P/'materials.jpg',quality=95)
