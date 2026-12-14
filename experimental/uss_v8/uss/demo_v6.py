"""Measured fixture adaptation, interrupted execution recovery, and protected intent."""
import argparse, json
from pathlib import Path
from .core import Ledger
from .demo_v5 import fixture,directive,P,S
from .adaptation import Adaptation
from .collaboration import write_report

def setup(root, fresh=True):
    root.mkdir(parents=True,exist_ok=True);l=Ledger(root/'ledger.sqlite');d=fixture(root/'assets',l);a=Adaptation(d)
    if fresh:d.remember(P,S,'style',{'palette':['#77875B','#B8AA91']},0,provenance='synthetic review style')
    return l,d,a

def demo(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    l,d,a=setup(root/'adaptation');p=d.compile(directive());base=a.start(p['id'],p['id']);warm=a.start(p['id'],p['id']);q=a.propose_density(base['id'],'scene','vegetation','tree_count',8,allowed_args=['tree_count'],reason='review target: eight vegetation instances');candidate=a.start(q['candidate_plan'],q['candidate_plan']);e=a.evaluate(q['id'],candidate['id'])
    locked=directive();locked['protected'].append('no additional vegetation');lp=d.compile(locked);lb=a.start(lp['id'],lp['id']);lq=a.propose_density(lb['id'],'scene','vegetation','tree_count',8,allowed_args=['tree_count'],reason='conflicting density request');lc=a.start(lq['candidate_plan'],lq['candidate_plan']);le=a.evaluate(lq['id'],lc['id']);trace=l.trace();l.db.close()
    # Simulate interruption AFTER durable bus result, BEFORE USS job validation.
    l,d,a=setup(root/'recovery');p=d.compile(directive());d._validate=lambda *args,**kwargs: (_ for _ in ()).throw(KeyboardInterrupt())
    try:a.start(p['id'],p['id'])
    except KeyboardInterrupt:pass
    rid=l.db.execute('SELECT id FROM v6_runs').fetchone()[0];interrupted=a.inspect(rid);l.db.close()
    l,d,a=setup(root/'recovery',False);reason='operator reviewed completed bus result';token=a.recovery_token(rid,[],reason);resumed=a.resume(rid,token,reason=reason);recovery_trace=l.trace();l.db.close()
    # Independent case: actual handler exception, operator explicitly approves one retry.
    l,d,a=setup(root/'retry');req=directive();req['budget']['max_calls']=8;p=d.compile(req);route=d.routes['scene.compose'];handler=d.bus.routes[route.capability][route.system];d.bus.routes[route.capability][route.system]=lambda m,b: (_ for _ in ()).throw(ValueError('injected fixture composition failure'));failed=a.start(p['id'],p['id']);d.bus.routes[route.capability][route.system]=handler;reason='operator reviewed failure and restored fixture handler';repaired=a.resume(failed['id'],a.recovery_token(failed['id'],['scene'],reason),retry=['scene'],reason=reason);retry_trace=l.trace();l.db.close()
    report={'classification':'synthetic seven-domain proxy assets and fixture handlers; no native generator or rendering execution','baseline':base,'warm':warm,'proposal':q,'candidate':candidate,'evaluation':e,'locked_candidate':lc,'locked_evaluation':le,'interrupted':interrupted,'resumed':resumed,'failed':failed,'retried':repaired,'trace':trace,'recovery_trace':recovery_trace,'retry_trace':retry_trace,'production_approved':False}
    write_report(root/'report.json',report);return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);r=demo(p.parse_args().out)
    for k in ('baseline','warm','candidate','locked_candidate','interrupted','resumed','failed','retried'):
        x=r[k];print(k,x['status'],x['calls'],x['cache_hits'],x['recovered'])
    print('density evaluation',r['evaluation']);print('locked evaluation',r['locked_evaluation'])
