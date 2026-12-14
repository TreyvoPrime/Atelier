import argparse,json,time,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
from . import identity,harmony,motion
from .anime_preview import render

def main():
    p=argparse.ArgumentParser();p.add_argument('--spec',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();start=time.perf_counter();d,i=identity.load(json.loads(a.spec.read_text()));parts,d,h,changes=identity.generate(d,i);r=identity.inspect(parts,d,h,i);bones=motion.skeleton(d,parts);weights={k:motion.skin_weights(k,m.vertices,d,bones) for k,m in parts.items()};targets=motion.morphs(parts,d);g=motion.export(parts,d,bones,weights,targets);a.out.mkdir(parents=True,exist_ok=False);(a.out/'character_rigged.glb').write_bytes(g)
    diag=motion.diagnostics(parts,bones,weights,targets);r['motion']=diag;r.update(meshy_credits=0,sha256=hashlib.sha256(g).hexdigest());
    size=340;im=Image.new('RGB',(size*3,(size+24)*2),'#20242d');draw=ImageDraw.Draw(im)
    for j,(t,angle,frame,label) in enumerate([(0,0,(2.02*d.stature,.89*d.stature),'REST'),(1,0,(2.02*d.stature,.89*d.stature),'GESTURE'),(1,38,(2.02*d.stature,.89*d.stature),'GESTURE 3/4'),(0,0,(.36*d.stature,1.62*d.stature),'NEUTRAL'),(.5,0,(.36*d.stature,1.62*d.stature),'BLINK'),(1.25,0,(.36*d.stature,1.62*d.stature),'SPEECH SHAPE STUDY')]):
        posed=motion.deform(parts,bones,weights,targets,t);x=j%3*size;y=j//3*(size+24);im.paste(render(posed,angle,size,frame=frame,lighting=harmony.PROFILE['preview']),(x,y));draw.text((x+9,y+size+5),label,fill='white')
    im.save(a.out/'motion_sheet.jpg',quality=93);r['seconds']=round(time.perf_counter()-start,2);(a.out/'report.json').write_text(json.dumps(r,indent=2));print(i.name,diag,flush=True)
if __name__=='__main__':main()
