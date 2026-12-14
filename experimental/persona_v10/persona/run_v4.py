import argparse,json,time,hashlib
from pathlib import Path
from dataclasses import asdict
from PIL import Image,ImageDraw
from .v4 import Design,generate,inspect,apply_landmarks,scene
from .preview import render

def main():
    p=argparse.ArgumentParser();p.add_argument('--spec',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--landmarks',type=Path);a=p.parse_args();d=Design(**json.loads(a.spec.read_text())).validate()
    if a.landmarks:d=apply_landmarks(d,json.loads(a.landmarks.read_text()))
    t=time.perf_counter();parts,head=generate(d);r=inspect(parts,d,head);a.out.mkdir(parents=True,exist_ok=False)
    raw=scene(parts).export(file_type='glb');(a.out/'character.glb').write_bytes(raw)
    size=400;im=Image.new('RGB',(size*3,(size+30)*2),'#141b25');draw=ImageDraw.Draw(im)
    for i,(angle,frame,label) in enumerate([(0,(2.02*d.stature,.89*d.stature),'FRONT'),(38,(2.02*d.stature,.89*d.stature),'3/4'),(90,(2.02*d.stature,.89*d.stature),'PROFILE'),(180,(2.02*d.stature,.89*d.stature),'BACK'),(10,(.38*d.stature,1.62*d.stature),'FACE'),(0,(1.05*d.stature,1.09*d.stature),'COSTUME / HANDS')]):
        x=i%3*size;y=i//3*(size+30);im.paste(render(parts,angle,size,frame=frame),(x,y));draw.text((x+12,y+size+9),label,fill='white')
    im.save(a.out/'inspection.jpg',quality=94);r.update(design=asdict(d),sha256=hashlib.sha256(raw).hexdigest(),external_generation_calls=0,meshy_credits=0,seconds=round(time.perf_counter()-t,2));(a.out/'report.json').write_text(json.dumps(r,indent=2));print(d.id,r['triangles'],r['errors'],r['warnings'],r['seconds'],flush=True)
if __name__=='__main__':main()
