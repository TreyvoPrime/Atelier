import argparse,json,time,hashlib
from pathlib import Path
from dataclasses import asdict
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from . import identity,harmony,motion,performance as p
from .cinema_preview import render
from .audit import inside,samples

def build(path,ward):
    d,i=identity.load(json.loads(Path(path).read_text()));parts,d,h,changes=identity.generate(d,i);parts=p.wardrobe(parts,d,ward);bones=motion.skeleton(d,parts);weights={k:motion.skin_weights(k,m.vertices,d,bones) for k,m in parts.items()};targets=p.cloth_targets(parts,d,p.face_targets(parts,d));return parts,d,i,bones,weights,targets

def sheet(tiles,path,size=270):
    cols=3;rows=(len(tiles)+cols-1)//cols;im=Image.new('RGB',(size*cols,(size+29)*rows),'#262a35');draw=ImageDraw.Draw(im)
    try:font=ImageFont.truetype('DejaVuSans.ttf',15)
    except OSError:font=ImageFont.load_default()
    for j,(parts,angle,frame,label) in enumerate(tiles):
        x=j%cols*size;y=j//cols*(size+29);im.paste(render(parts,angle,size,frame=frame,lighting=harmony.PROFILE['preview']),(x,y));draw.text((x+9,y+size+5),label,font=font,fill='white')
    im.save(path,quality=92)

def evaluate(parts,d,bones,weights,targets,ward):
    rest=p.deform(parts,bones,weights,targets);err=max(float(np.max(np.abs(m.vertices-rest[k].vertices))) for k,m in parts.items());r=p.spring(ward.material);peak=int(np.argmax(np.linalg.norm(r,axis=1)));poses=[]
    for index in sorted(set([0,peak,len(r)//2,len(r)-1])):
        m=p.deform(parts,bones,weights,targets,p.cloth_weights(r[index]));coll={}
        for k in ['skirt','coat_skirt','identity_skirt_panel_L','identity_skirt_panel_R']:
            if k not in m:continue
            q=samples(m[k],160)
            for b in (('skirt',) if k.startswith('identity_skirt_panel') else ('trouser_L','trouser_R')):
                if b in m:coll[k+'/'+b]=int(inside(q,m[b]).sum())
        poses.append({'frame':index,'collision_samples':coll,'minimum_z':min(float(x.bounds[0,2]) for x in m.values()),'max_cloth_displacement_m':max((float(np.linalg.norm(x.vertices-parts[k].vertices,axis=1).max()) for k,x in m.items() if p.cloth_target_names(k)),default=0.)})
    base=poses[0]['collision_samples']
    for pose in poses:pose['new_collision_samples']={k:v-base.get(k,0) for k,v in pose['collision_samples'].items() if v>base.get(k,0)}
    expressions={}
    for n,control in p.EXPRESSIONS.items():
        m=p.deform(parts,bones,weights,targets,control);expressions[n]={'finite':all(np.isfinite(x.vertices).all() for x in m.values()),'max_displacement_m':{k:float(np.linalg.norm(m[k].vertices-parts[k].vertices,axis=1).max()) for k in ('face','brow_L','brow_R','lip_lower')}}
    return {'rest_error_m':err,'wardrobe':asdict(ward),'triangles':sum(len(m.faces) for m in parts.values()),'expression_controls':sorted(set(n for t in targets.values() for n in t if not n.startswith('cloth_'))),'expression_presets':expressions,'speech_shapes':list(p.VISEMES),'cloth_peak_modal_response':float(np.linalg.norm(r,axis=1).max()),'cloth_final_modal_response':float(np.linalg.norm(r[-1])),'cloth_samples':poses,'meshy_credits':0,'geometry_approval':False}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True);a=parser.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    jobs=[('rosery','designs_v7/rosery.json',p.Wardrobe(material='silk')),('kordian','designs_v7/kordian.json',p.Wardrobe(material='wool')),('cropped-tunic','designs_v7/rosery.json',p.Wardrobe('cropped_tunic','#315875','#c9b391','#c5a370',.26,'linen')),('layered-dress','designs_v7/rosery.json',p.Wardrobe('layered_dress','#6c405d','#e6d3be','#bf9a60',.15,'silk')),('travel-coat','designs_v7/kordian.json',p.Wardrobe('travel_coat','#42625c','#704653','#c5a370',.25,'wool'))]
    outfits=[];reports={}
    for name,path,ward in jobs:
        start=time.perf_counter();parts,d,i,b,w,t=build(path,ward);dest=a.out/name;dest.mkdir();g=p.export(parts,d,b,w,t,ward.material);(dest/'character_rigged.glb').write_bytes(g);rep=evaluate(parts,d,b,w,t,ward);rep['glb_sha256']=hashlib.sha256(g).hexdigest();rep['animation_clips']=len(motion.GLB(g).g['animations']);reports[name]=rep
        frame=(2.02*d.stature,.89*d.stature);outfits.append((parts,0,frame,name.upper()))
        if name=='rosery':
            faceframe=(.32*d.stature,1.625*d.stature);sheet([(p.deform(parts,b,w,t,c),0,faceframe,n.replace('_',' ').upper()) for n,c in p.EXPRESSIONS.items()],a.out/'expressions.jpg',250)
            sheet([(p.deform(parts,b,w,t,c),0,faceframe,n) for n,c in p.VISEMES.items()],a.out/'speech_shapes.jpg',220)
        if name in ('layered-dress','travel-coat'):
            r=p.spring(ward.material);peak=int(np.argmax(np.linalg.norm(r,axis=1)));sheet([(p.deform(parts,b,w,t,p.cloth_weights(r[j])),30,frame,f'{j/24:.2f}s') for j in [0,peak,len(r)-1]],dest/'cloth.jpg',280)
        rep['seconds']=round(time.perf_counter()-start,2);(dest/'report.json').write_text(json.dumps(rep,indent=2));print(name,rep['triangles'],rep['animation_clips'],rep['cloth_samples'],flush=True)
    sheet(outfits,a.out/'wardrobe.jpg',300);(a.out/'summary.json').write_text(json.dumps(reports,indent=2))
if __name__=='__main__':main()
