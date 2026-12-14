import argparse,json,hashlib,time
from dataclasses import asdict
from pathlib import Path
from PIL import Image,ImageDraw
from .v5 import Design
from . import harmony
from .core import scene
from .anime_preview import render

def main():
    p=argparse.ArgumentParser();p.add_argument('--spec',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    raw=json.loads(a.spec.read_text());d=Design(**raw).validate();t=time.perf_counter();parts,d,head,changes=harmony.generate(d);r=harmony.inspect(parts,d,head);a.out.mkdir(parents=True,exist_ok=False)
    glb=scene(parts).export(file_type='glb');(a.out/'character.glb').write_bytes(glb)
    size=420;im=Image.new('RGB',(size*3,(size+26)*2),'#20242d');draw=ImageDraw.Draw(im)
    for i,(angle,frame,label) in enumerate([(0,(2.02*d.stature,.89*d.stature),'FRONT'),(38,(2.02*d.stature,.89*d.stature),'3/4'),(90,(2.02*d.stature,.89*d.stature),'PROFILE'),(180,(2.02*d.stature,.89*d.stature),'BACK'),(0,(.36*d.stature,1.62*d.stature),'FACE'),(38,(.36*d.stature,1.62*d.stature),'FACE 3/4')]):
        x=i%3*size;y=i//3*(size+26);im.paste(render(parts,angle,size,frame=frame,lighting=harmony.PROFILE['preview']),(x,y));draw.text((x+12,y+size+7),label,fill='white')
    im.save(a.out/'inspection.jpg',quality=93);r.update(design=asdict(d),adjustments=changes,sha256=hashlib.sha256(glb).hexdigest(),external_generation_calls=0,meshy_credits=0,seconds=round(time.perf_counter()-t,2));(a.out/'report.json').write_text(json.dumps(r,indent=2));(a.out/'resolved_design.json').write_text(json.dumps(asdict(d),indent=2));print(d.id,r['triangles'],r['harmony'],flush=True)
if __name__=='__main__':main()
