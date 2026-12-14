import argparse,json
from pathlib import Path
from .core import Ledger,Bus,plan,execute
from .adapters import register

def main():
    p=argparse.ArgumentParser(); p.add_argument('config',type=Path); p.add_argument('--ledger',type=Path,required=True); p.add_argument('--report',type=Path,required=True); p.add_argument('--execute',action='store_true'); a=p.parse_args()
    c=json.loads(a.config.read_text()); a.ledger.parent.mkdir(parents=True,exist_ok=True); a.report.parent.mkdir(parents=True,exist_ok=True)
    if a.report.exists():raise SystemExit('report exists; use a fresh path')
    l=Ledger(a.ledger); b=Bus(l); register(b,c['adapters']); production=c['production']; scene=c['scene']; scope=production+'/'+scene
    jobs={'character':{'capability':'character.retrieve'},'environment':{'capability':'environment.retrieve','payload':{'name':c.get('environment','courtyard')}},'garment':{'capability':'garment.generate','deps':['character']},'creature':{'capability':'creature.retrieve','deps':['environment']}}
    if a.execute:
        if l.context(scope)[0]!=c['expected_context_revision']:raise SystemExit('stale directive context')
        l.revise(scope,c['expected_context_revision'],c['context'],'director'); r=execute(jobs,b,production,scene)
    else:r={'plan':plan(jobs,b),'executed':False,'production_approved':False}
    r['context']=l.context(scope); r['trace']=l.trace(); a.report.write_text(json.dumps(r,indent=2),encoding='utf-8'); print(json.dumps({k:v for k,v in r.items() if k!='trace'},indent=2)); return 0 if not a.execute or r['complete'] else 2
if __name__=='__main__':raise SystemExit(main())
