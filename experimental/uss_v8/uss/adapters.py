"""Reviewed local artifact readers for documented branch contracts. No approval promotion."""
import json, math, subprocess, sys
from pathlib import Path
from .core import Manifest, digest, file_hash, safe_path, require_hash

def load(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def read(root,name): return load(safe_path(root,name))
def local_asset(bus,root,owner,kind,revision,files,metadata,deps=()):
    return bus.ledger.register({'root':str(Path(root).resolve()),'owner':owner,'kind':kind,'source_revision':revision,'files':files,'metadata':metadata,'dependencies':list(deps),'validation':'hash_verified_review_only'})

def persona(root,bus):
    root=Path(root); r=read(root,'manifest.json')
    if r['status']!='review_only' or r['key']!=digest(r['request']) or root.name!=r['key'] or set(r['files'])!={'character.glb','report.json','review.jpg'}:raise ValueError('Persona vault mismatch')
    files=dict(r['files']); files['manifest.json']=file_hash(root/'manifest.json')
    for n,h in files.items(): require_hash(root,n,h)
    report=read(root,'report.json'); spec=r['request']['spec']
    return local_asset(bus,root,'Persona','character',r['request']['source'],files,{'spec':spec,'spec_digest':digest(spec),'report':report,'units':'m','file_up':'Y'})

def environment(root,name,bus):
    if name not in {'courtyard','guild_inn','merchant_shop','townhome'}: raise ValueError('unknown Buildsona recipe')
    root=Path(root); meta=read(root,name+'.json')
    if meta['name']!=name or meta['units']!='meters' or meta['file_up']!='Y' or meta['authoring_up']!='Z':raise ValueError('Buildsona coordinates')
    files={x['file']:x['sha256'] for x in meta['lods']}; files[name+'.json']=file_hash(root/(name+'.json'))
    for n,h in files.items():require_hash(root,n,h)
    for d in meta['doors']:
        if not all(type(d[k]) in (int,float) and math.isfinite(d[k]) and d[k]>0 for k in ('clear_frame_width','clear_frame_height')):raise ValueError('invalid door dimension')
    return local_asset(bus,root,'Buildsona','environment',meta['revision'],files,meta)

def creature(root,bus,env_id,clearance):
    root=Path(root); m=read(root,'asset.json')
    if m['schema']!='atelier.asset/0.1' or m['generator']!='fursona' or m['units']!='m' or m['coordinate_system']!='+Y forward,+Z up' or m['revision']!=digest(m['files']):raise ValueError('Fursona contract mismatch')
    files=dict(m['files']); files['asset.json']=file_hash(root/'asset.json')
    for n,h in files.items():require_hash(root,n,h)
    lo,hi=m['bounds_m']
    if len(lo)!=3 or len(hi)!=3 or not all(type(x) in (int,float) and math.isfinite(x) for x in lo+hi) or any(b<=a for a,b in zip(lo,hi)):raise ValueError('invalid creature bounds')
    size=[b-a for a,b in zip(lo,hi)]
    # Conservative axis-aligned static envelope only; not motion/collision qualification.
    doors=[{'id':d['id'],'static_envelope_fits':max(size[0],size[1])<=d['clear_frame_width'] and size[2]<=d['clear_frame_height']} for d in clearance['doors']]
    if not doors or not any(d['static_envelope_fits'] for d in doors):raise ValueError('no compatible sampled doorway; request new placement or another asset')
    return local_asset(bus,root,'Fursona','creature',m['revision'],files,{'native':m,'size_m':size,'doorway_proxy':doors,'qualification':'static envelope only'},[env_id])

def register(bus,config):
    # Paths and executable are trusted operator configuration, never directive-supplied.
    if 'persona_vault' in config:
        def p(m,b):return persona(config['persona_vault'],b)
        def spec(m,b):
            a=b.ledger.asset(m.payload['id'])
            if a['owner']!='Persona':raise ValueError('not Persona')
            return {'spec':a['metadata']['spec'],'spec_digest':a['metadata']['spec_digest'],'asset_id':a['id']}
        bus.register(Manifest('Persona','10-RC1',('character.retrieve','character.spec'),'experimental/persona_v10/persona/release_v10.py',output_formats=('json','glb')),{'character.retrieve':p,'character.spec':spec})
    if 'buildsona_assets' in config:
        def e(m,b):return environment(config['buildsona_assets'],m.payload.get('name','courtyard'),b)
        def clearance(m,b):
            a=b.ledger.asset(m.payload['id'])
            if a['owner']!='Buildsona':raise ValueError('not Buildsona')
            return {'doors':a['metadata']['doors'],'units':'m','asset_id':a['id']}
        bus.register(Manifest('Buildsona','7-RC2',('environment.retrieve','environment.clearance'),'buildsona/rc2/v7.py',output_formats=('json','glb')),{'environment.retrieve':e,'environment.clearance':clearance})
    if 'fursona_bundle' in config:
        def f(m,b):
            env=m.payload['inputs']['environment']; c=b.assist(m,'environment.clearance',{'id':env['id']})
            return creature(config['fursona_bundle'],b,env['id'],c)
        bus.register(Manifest('Fursona','8-alpha',('creature.retrieve',),'studio/fursona_v8.py',output_formats=('json','ply')),{'creature.retrieve':f})
    if 'wardrobe' in config:
        w=config['wardrobe']; source=Path(w['source']).resolve(); out=Path(w['output']).resolve(); pattern=Path(w['pattern']).resolve(); python=Path(w.get('python',sys.executable)).resolve()
        def garment(m,b):
            character=m.payload['inputs']['character']; s=b.assist(m,'character.spec',{'id':character['id']})
            # Fresh review output. Do not overwrite an existing or approved artifact.
            out.mkdir(parents=True,exist_ok=False); spec=out/'character_spec.json'; spec.write_text(json.dumps(s['spec'],sort_keys=True),encoding='utf-8')
            pattern_copy=out/'input_pattern.json'; pattern_copy.write_bytes(pattern.read_bytes())
            cmd=[str(python),'-m','persona.wardrobe5','--character',str(spec),'--pattern',str(pattern_copy),'--out',str(out)]
            with (out/'generation.log').open('wb') as log:subprocess.run(cmd,cwd=source,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
            report=read(out,'report.json'); require_hash(out,'character.glb',report['sha256'])
            files={n:file_hash(safe_path(out,n)) for n in ('character.glb','report.json','character_spec.json','input_pattern.json','cloth_cache.npz','motion.json','pattern.json')}
            return local_asset(b,out,'Wardrobe','clothed_character',w['source_revision'],files,{'spec_digest':s['spec_digest'],'report':report,'identity':'same input recipe; geometry/rig compatibility not proven','combined_character':True},[character['id']])
        bus.register(Manifest('Wardrobe','5-RC1',('garment.generate',),'experimental/persona_v10/persona/wardrobe5.py',output_formats=('json','glb')),{'garment.generate':garment})
