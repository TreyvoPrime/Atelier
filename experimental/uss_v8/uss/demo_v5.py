"""Seven-domain fixture execution; real proxy files, NOT native Sona generators."""
import argparse,copy,json
from pathlib import Path
from .core import Ledger,Bus,Manifest,digest,file_hash,canonical
from .directive import Director,Route,receipt,SCHEMA
from .collaboration import write_report

P,S='roses-review','radawn-outskirts'
DOMAINS={'terrain':('Terrasona','terrain.retrieve'),'architecture':('Buildsona','architecture.retrieve'),'vegetation':('Vegasona','vegetation.retrieve'),'character':('Persona','character.retrieve'),'costume':('Wardrobe','costume.retrieve'),'creature':('Fursona','creature.retrieve'),'scene':('Areasona','scene.compose')}

def fixture(root,ledger):
    import trimesh
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    b=Bus(ledger);d=Director(b)
    meshes={'terrain':trimesh.creation.box(extents=[20,20,.1]),'architecture':trimesh.creation.box(extents=[2,2,3]),'vegetation':trimesh.creation.cone(radius=.4,height=2),'character':trimesh.creation.box(extents=[.5,.3,1.7]),'costume':trimesh.creation.box(extents=[.6,.4,1.7]),'creature':trimesh.creation.box(extents=[1,.4,.6])}
    # Fixture files are explicitly synthetic; generation happens before orchestration.
    for k,mesh in meshes.items():
        path=root/(k+'.ply')
        if not path.exists():mesh.export(path)
    def add(k,owner,m,filename,metadata):
        a=ledger.register({'owner':owner,'kind':k,'source_revision':'fixture-v5','root':str(root),'files':{filename:file_hash(root/filename)},'metadata':{'scope':[m.production,m.scene],**metadata},'dependencies':list(m.payload['inputs'].values())});return {'status':'review_complete','asset_id':a['id']}
    def fetch(k,owner):
        def handler(m,b):
            if m.payload['args']:raise ValueError('unexpected fixture arguments')
            meta={'synthetic':True,'coordinate_system':'Z-up metres'}
            if k=='costume':
                c=receipt(ledger,m.payload['inputs']['character'],m.production,m.scene,'Persona');meta.update(combined_character=True,identity=c['metadata']['identity'])
            if k=='character':meta['identity']='review-character'
            return add(k,owner,m,k+'.ply',meta)
        return handler
    def compose(m,b):
        # This fixture adapter owns placement; the USS compiler never creates layouts.
        a=m.payload['args'];inputs=m.payload['inputs'];n=a.get('tree_count')
        if set(a)!={'tree_count'} or type(n)!=int or not 1<=n<=16:raise ValueError('tree count')
        if set(inputs)!={'terrain','architecture','vegetation','character','costume','creature'}:raise ValueError('missing fixture domains')
        for k,aid in inputs.items():receipt(ledger,aid,m.production,m.scene,DOMAINS[k][0])
        if m.payload['context']['style']['value']['palette']!=['#77875B','#B8AA91']:raise ValueError('unsupported fixture style')
        # Coordinates are a simple authored review arrangement, not an Areasona algorithm.
        positions=[('terrain','terrain',[0,0,-.05]),('house','architecture',[0,0,1.5]),('actor','costume',[3,0,.85]),('animal','creature',[3,2,.3])]
        positions += [('tree-'+str(i),'vegetation',[-8+(i%4)*2,4+(i//4)*1.5,0]) for i in range(n)]
        instances=[{'id':i,'asset_id':inputs[k],'xyz_m':xyz} for i,k,xyz in positions]
        if 'no additional vegetation' in m.payload['protected'] and n>4:raise ValueError('protected vegetation count')
        if len(instances)>m.payload['budget']['max_instances']:raise ValueError('instance budget')
        body={'schema':'uss.scene/1','coordinate_system':'Z-up metres','instances':instances,'scope':[m.production,m.scene],'production_approved':False,'classification':'synthetic fixture layout'}
        f='scene-'+digest(body)+'.json';path=root/f
        if not path.exists():path.write_text(canonical(body))
        return add('scene','Areasona',m,f,body)
    for k,(owner,cap) in DOMAINS.items():
        handler=compose if k=='scene' else fetch(k,owner);system=owner+'.fixture'
        b.register(Manifest(system,'fixture-v5',(cap,),'synthetic review adapter'),{cap:handler})
        d.register(Route(cap,system,owner,'fixture-v5',kind='scene' if k=='scene' else 'asset',context_keys=('style',) if k=='scene' else (),cacheable=True,qualification='fixture'))
    return d

def directive(n=4,production=P,scene=S):
    jobs={k:{'capability':cap,'deps':(['character'] if k=='costume' else list(DOMAINS)[:-1] if k=='scene' else []),'args':{'tree_count':n} if k=='scene' else {}} for k,(owner,cap) in DOMAINS.items()}
    return {'schema':SCHEMA,'id':'radawn-fixture','production':production,'scene':scene,'objectives':['Prepare a review-only settlement proxy scene.'],'jobs':jobs,'budget':{'max_calls':7,'max_instances':32},'protected':['preserve character identity']}

def demo(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False);l=Ledger(root/'demo.sqlite');d=fixture(root/'assets',l)
    d.remember(P,S,'style',{'palette':['#77875B','#B8AA91']},0,provenance='synthetic review style')
    p=d.compile(directive());cold=d.run(p['id'],p['id']);warm=d.run(p['id'],p['id'])
    q=d.compile(directive(8));impact=d.impact(p,q);revision=d.run(q['id'],q['id'])
    bad=directive(8);bad['protected'].append('no additional vegetation');z=d.compile(bad);locked=d.run(z['id'],z['id'])
    before=receipt(l,cold['jobs']['scene']['asset_id'],P,S)['metadata'];after=receipt(l,revision['jobs']['scene']['asset_id'],P,S)['metadata']
    report={'classification':'synthetic seven-domain proxy receipt orchestration, no native generator execution','cold':cold,'warm':warm,'revision':revision,'impact':impact,'locked':locked,'before_instances':len(before['instances']),'after_instances':len(after['instances']),'unchanged_asset_ids':{k:cold['jobs'][k]['asset_id']==revision['jobs'][k]['asset_id'] for k in DOMAINS if k!='scene'},'trace':l.trace(),'production_approved':False}
    for name_,data in [('plan.json',p),('revision-plan.json',q),('report.json',report),('scene-before.json',before),('scene-after.json',after)]:write_report(root/name_,data)
    l.db.close();return report
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,required=True);args=ap.parse_args();r=demo(args.out);print(json.dumps({k:r[k] for k in ('before_instances','after_instances','impact','unchanged_asset_ids')},indent=2));print({k:(r[k]['status'],r[k]['calls'],r[k]['cache_hits']) for k in ('cold','warm','revision','locked')})
