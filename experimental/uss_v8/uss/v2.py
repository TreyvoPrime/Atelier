"""Explicit local review runner, no automatic canonical updates."""
import argparse,json,subprocess,sys,re
from pathlib import Path
from .core import Ledger,Bus,file_hash,digest,require_hash
from .adapters import register,local_asset,read
from .collaboration import register_collaboration,contract,write_report

PIN_FILE=Path(__file__).resolve().parents[1]/'source-pins.json'
def verify_checkout(path, pin):
    path=Path(path).resolve()
    if not re.fullmatch(r'[0-9a-f]{40}',pin):raise ValueError('invalid commit pin')
    def git(*args):return subprocess.check_output(['git','-C',str(path),*args],text=True,timeout=15).strip()
    if git('rev-parse','HEAD')!=pin or git('status','--porcelain','--untracked-files=no'):raise ValueError('checkout must match pin and tracked source must be clean')
    return {'path':str(path),'commit':pin}

def run(config,ledger,execute=False):
    pins=json.loads(PIN_FILE.read_text()); sources={}
    for branch,path in config['worktrees'].items():sources[branch]=verify_checkout(path,pins[branch])
    for branch in ('project-persona-v10','buildsona/v7-rc2','project-fursona-v8'):
        if branch not in sources:raise ValueError('missing generator worktree '+branch)
    b=Bus(ledger); register_collaboration(b)
    a=dict(config['adapters']); w=dict(a['wardrobe']); source=Path(sources['project-persona-v10']['path'])/'experimental/persona_v10'
    w['source']=str(source);w['source_revision']=pins['project-persona-v10'];a['wardrobe']=w
    # V1 creature retrieval prematurely rejects all incompatible openings. Register separately after verifying its native contract.
    furroot=Path(a.pop('fursona_bundle'));register(b,a)
    production=config['production'];scene=config['scene'];scope=production+'/'+scene
    if not execute:return {'sources':sources,'plan':['retrieve character','retrieve environment','verify creature geometry','generate dressed character','review wardrobe','negotiate static route'],'executed':False,'production_approved':False}
    ledger.revise(scope,config['expected_context_revision'],config['context'],'director')
    c=b.request('USS','character.retrieve',{},production,scene);e=b.request('USS','environment.retrieve',{'name':config.get('environment','courtyard')},production,scene)
    m=read(furroot,'asset.json')
    if m['schema']!='atelier.asset/0.1' or m['generator']!='fursona' or m['units']!='m' or m['coordinate_system']!='+Y forward,+Z up' or m['revision']!=digest(m['files']):raise ValueError('Fursona manifest mismatch')
    files=dict(m['files']);files['asset.json']=file_hash(furroot/'asset.json')
    f=local_asset(b,furroot,'Fursona','creature',m['revision'],files,m)
    ec=contract(ledger,e['id'],e['metadata']['lods'][0]['file'],'Y-up GLB','Buildsona');fc=contract(ledger,f['id'],'creature.ply','Z-up PLY','Fursona')
    # Source checkout pin does not prove provenance of preexisting artifacts.
    w=b.request('USS','garment.generate',{'inputs':{'character':c}},production,scene)
    wr=b.request('USS','v2.wardrobe.review',{'character':c['id'],'dressed':w['id']},production,scene)
    route=b.request('USS','v2.route.negotiate',{'environment':e['id'],'creature':f['id'],'filename':'creature.ply',**config['route']},production,scene)
    return {'sources':sources,'asset_provenance':'preexisting assets hash verified; source linkage not attested','environment':ec,'creature':fc,'dressed_actor':wr,'route':route,'review_complete':route['status']!='unresolved','production_approved':False,'trace':ledger.trace()}

def main():
    p=argparse.ArgumentParser();p.add_argument('config',type=Path);p.add_argument('--ledger',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--execute',action='store_true');a=p.parse_args()
    if a.report.exists():raise SystemExit('report exists')
    a.ledger.parent.mkdir(parents=True,exist_ok=True);l=Ledger(a.ledger)
    try:r=run(json.loads(a.config.read_text()),l,a.execute)
    except Exception as exc:r={'error':str(exc),'trace':l.trace(),'production_approved':False};write_report(a.report,r);return 2
    finally:l.db.close()
    write_report(a.report,r);return 0 if not a.execute or r['review_complete'] else 2
if __name__=='__main__':raise SystemExit(main())
