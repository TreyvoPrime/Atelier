import argparse,json
from pathlib import Path
from .world import geowire,growthwire,ecowire,worldmesh
from .anatomy import anatomywire,anatomymesh
from .core import Box,audit,digest


def build(out,seed=42,count=38,existing_backend=False):
    g=geowire(seed); s=growthwire(g,count); e=ecowire(g,s)
    boxes=[Box(l['id'],tuple(l['box']['lo']),tuple(l['box']['hi'])) for l in s['lots']]
    cells={tuple(c['cell']):c for c in g['cells']}; step=g['step']
    paths=[]
    for i,r in enumerate(s['roads']):
        points=[(p[0]*step,p[1]*step,cells[tuple(p)]['z']+.9) for p in (r['from'],r['to'])]
        paths.append({'id':f'road-{i:03}','points':points,'half_extents':(.3,.3,.85)})
    a=audit(boxes,paths,existing_backend=existing_backend)
    a.update({'name':'DraftWire schematic preflight','geo_digest':digest(g),'growth_digest':digest(s),'eco_digest':digest(e),'production_qualified':False})
    out=Path(out); out.mkdir(parents=True,exist_ok=False)
    def write(name,data): (out/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    for n,d in [('geowire.json',g),('growthwire.json',s),('ecowire.json',e),('draftwire.json',a)]: write(n,d)
    m=worldmesh(g,s,e); write('world-wire.json',m.as_dict()); (out/'world-wire.obj').write_text(m.obj())
    for f,h in [('humanoid',1.7),('quadruped',1.),('bird',.8)]:
        spec=anatomywire(f,h); m=anatomymesh(spec); write(f'anatomy-{f}.json',spec); write(f'anatomy-{f}-wire.json',m.as_dict()); (out/f'anatomy-{f}.obj').write_text(m.obj())
    manifest={'release':'Wires V1 RC1','status':'review_only','seed':seed,'lots':len(s['lots']),'roads':len(s['roads']),'plants':len(e['plants']),'proxy_audit':a['status'],'artifact_digests':{p.name:__import__('hashlib').sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir())},'native_integration':'unqualified'}
    write('manifest.json',manifest); return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--out',required=True); p.add_argument('--seed',type=int,default=42); p.add_argument('--lots',type=int,default=38); p.add_argument('--existing-draftwire',action='store_true'); args=p.parse_args(); print(json.dumps(build(args.out,args.seed,args.lots,args.existing_draftwire),indent=2))
