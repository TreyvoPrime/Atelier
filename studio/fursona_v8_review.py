"""Actual CPU geometry preview and evidence; not native Blender."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from studio import fursona_v8 as v8, fursona_v7 as v7, fursona_v7_rig as r7
from studio.fursona_v7_review import font
from studio.fursona_v6_review import panel,read_mesh

def run(out,baseline=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    gs=[v8.Genome('black_wolf','black_wolf'),v8.Genome('phoenix','phoenix',element='fire')]
    im=Image.new('RGB',(3840,1920),(12,17,26));d=ImageDraw.Draw(im);d.text((40,20),'FURSONA / V8',font=font(78,True),fill='#eef3fa');d.text((44,112),'UNITY CANDIDATE STUDY / ACTUAL CPU GEOMETRY / TECHNICAL ALPHA',font=font(30),fill='#9cb4cd')
    sheets={k:Image.new('RGB',(2240,1420),(12,17,26)) for k in ('Comparison','Facial','Rigging','Material','LOD')}
    for k,s in sheets.items():ImageDraw.Draw(s).text((30,16),'FURSONA / V8 — '+k.upper()+' REVIEW',font=font(32,True),fill='#eef3fa')
    records={}
    for i,g in enumerate(gs):
        n=g.species;direction=(2.6,2.1,.38) if i==0 else (.4,3,-.9);base=read_mesh(Path(baseline)/n/'creature.ply') if baseline and i==0 else None
        a0=v7.build(n,base);a=v8.refine(a0,g);m=a.mesh();v,f,c=m;manifest=v8.bundle(g,a,out/n);bones,w=v8.binding(a);record={'manifest':manifest['geometry'],'motion':manifest['validation']['motion']}
        _,rig0=r7.review(a0);angles=rig0['sample_angles_degrees'];p=v8.pose(v,bones,w,angles);record['matched_pose_v7']=rig0['diagnostics'];record['matched_pose_v8']=v8.stretch(v,f,p)
        y=176+i*867;d.text((40,y),n.replace('_',' ').upper(),font=font(39,True),fill='#eef3fa');d.text((2510,y+5),f"{len(f):,} TRIANGLES / REVIEW ONLY",font=font(30),fill='#9cb4cd')
        for j,level in enumerate(('natural','awakened','ascended')):
            x=40+j*1260;image=panel(n,m,direction,level,size=(1248,810),ss=1.25);image.save(out/n/(level+'.jpg'),quality=95);im.paste(image,(x,y+49));d.text((x+22,y+66),level.upper(),font=font(30),fill='#eef3fa')
        def pair(key,items):
            sheet=sheets[key];sd=ImageDraw.Draw(sheet);yy=72+i*665
            for j,(label,mesh,dr,level) in enumerate(items):
                x=30+j*1090;sheet.paste(panel(n,mesh,dr,level,size=(1070,640),ss=1.05),(x,yy));sd.text((x+16,yy+14),n.upper()+' / '+label,font=font(23),fill='#eef3fa')
        pair('Comparison',[('V7',a0.mesh(),direction,'natural'),('V8',m,direction,'natural')]);pair('Rigging',[('REST',m,direction,'natural'),('SAMPLE POSE',(p,f,c),direction,'natural')]);pair('Material',[('NEUTRAL CPU LIGHT',m,direction,'natural'),('SPIRIT CPU LIGHT',m,direction,'awakened')])
        keep=(v[:,1]>.49)&(v[:,2]>1.10) if i==0 else (np.abs(v[:,0])<.28)&(v[:,1]>.20)&(v[:,2]>1.35);ff=f[np.all(keep[f],axis=1)];ids=np.unique(ff);remap=np.full(len(v),-1);remap[ids]=np.arange(len(ids));crop=(v[ids],remap[ff],c[ids]);pair('Facial',[('FACE CROP',crop,(2.6,2.1,.38),'natural'),('PROFILE CROP',crop,(3,0,.12),'natural')])
        try:
            low=v8.lod(a,.65);v7.export(low,out/n/'standard');record['lod_triangles']=len(low.mesh()[1]);pair('LOD',[(f'HERO {len(f):,}',m,direction,'natural'),(f'STANDARD {record["lod_triangles"]:,}',low.mesh(),direction,'natural')])
            asset=out/n/'asset.json';manifest=json.loads(asset.read_text());manifest['lods']={'hero':'creature.ply','standard':'standard/creature.ply'};import hashlib;manifest['files'].update({'standard/'+p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (out/n/'standard').iterdir() if p.is_file()});manifest['revision']=v8.digest(manifest['files']);asset.write_text(json.dumps(manifest,indent=2))
        except ValueError as e:record['lod_error']=str(e);pair('LOD',[('HERO',m,direction,'natural'),('LOD REJECTED',m,direction,'natural')])
        records[n]=record;print(n,record,flush=True)
    im.save(out/'Fursona_V8_Showcase.jpg',quality=95,subsampling=0)
    for k,s in sheets.items():s.save(out/f'Fursona_V8_{k}.jpg',quality=94,subsampling=0)
    pop=v8.population(gs);(out/'population.json').write_text(json.dumps(pop,indent=2));records['population']={k:v for k,v in pop.items() if k!='instances'};records['population']['count']=len(pop['instances']);(out/'report.json').write_text(json.dumps(records,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--baseline',type=Path);a=p.parse_args();run(a.out,a.baseline)
