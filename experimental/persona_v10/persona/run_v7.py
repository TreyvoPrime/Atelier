import argparse,json,hashlib,time
from pathlib import Path
from dataclasses import asdict
from PIL import Image,ImageDraw
from . import identity,harmony
from .core import scene
from .anime_preview import render

def main():
    p=argparse.ArgumentParser();p.add_argument('--spec',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    d,i=identity.load(json.loads(a.spec.read_text()));t=time.perf_counter();parts,d,h,changes=identity.generate(d,i);r=identity.inspect(parts,d,h,i)
    a.out.mkdir(parents=True,exist_ok=False);glb=scene(parts).export(file_type='glb');(a.out/'character.glb').write_bytes(glb)
    size=400;im=Image.new('RGB',(size*3,(size+26)*2),'#20242d');draw=ImageDraw.Draw(im)
    for j,(angle,frame,label) in enumerate([(0,(2.02*d.stature,.89*d.stature),'FRONT'),(38,(2.02*d.stature,.89*d.stature),'3/4'),(180,(2.02*d.stature,.89*d.stature),'BACK'),(0,(.36*d.stature,1.62*d.stature),'FACE'),(38,(.36*d.stature,1.62*d.stature),'FACE 3/4'),(90,(.36*d.stature,1.62*d.stature),'PROFILE')]):
        x=j%3*size;y=j//3*(size+26);im.paste(render(parts,angle,size,frame=frame,lighting=harmony.PROFILE['preview']),(x,y));draw.text((x+12,y+size+7),label,fill='white')
    im.save(a.out/'inspection.jpg',quality=94);r.update(design=asdict(d),adjustments=changes,sha256=hashlib.sha256(glb).hexdigest(),external_generation_calls=0,meshy_credits=0,seconds=round(time.perf_counter()-t,2));(a.out/'report.json').write_text(json.dumps(r,indent=2));(a.out/'resolved_design.json').write_text(json.dumps({'schema':7,'design':asdict(d),'identity':asdict(i)},indent=2));print(i.name,r['triangles'],r['harmony'],r['post_identity_head_audit']['issues'],flush=True)
if __name__=='__main__':main()
