"""Matched accepted-task cost and performance accounting, including failed attempts."""
from math import isfinite


def qualify(before, after):
    """Operator supplied receipts; unknown money/tokens remain unknown, not zero."""
    def collect(rows):
        tasks = {}
        for r in rows:
            if not isinstance(r['task'],str) or not r['task'] or not isinstance(r['domain'],str) or not r['domain']:
                raise ValueError('Missing task/domain')
            if type(r['seconds']) not in (int,float) or not isfinite(r['seconds']) or r['seconds'] < 0:
                raise ValueError('Invalid attempt duration')
            for k in ('cost_microusd','tokens'):
                if r[k] is not None and (type(r[k]) is not int or r[k]<0): raise ValueError('Invalid measured cost or token count')
            if type(r['accepted']) is not bool: raise ValueError('Require attempt disposition')
            t=tasks.setdefault(r['task'],{'domain':r['domain'],'seconds':0.,'cost_microusd':0,'tokens':0,'accepted':None,'attempts':0})
            if t['domain'] != r['domain']: raise ValueError('Conflicting domain')
            t['seconds'] += r['seconds']; t['attempts']+=1
            for k in ('cost_microusd','tokens'):
                t[k] = None if t[k] is None or r[k] is None else t[k]+r[k]
            if r['accepted']:
                if t['accepted'] is not None or not isinstance(r['evidence'],str) or not r['evidence'].strip(): raise ValueError('One accepted result and evidence per task')
                t['accepted']=r['evidence']
        if not tasks or any(t['accepted'] is None or t['seconds']<=0 for t in tasks.values()): raise ValueError('Every task requires an accepted result and positive duration')
        return tasks
    a,b=collect(before),collect(after)
    if set(a)!=set(b) or any((a[k]['domain'],a[k]['accepted'])!=(b[k]['domain'],b[k]['accepted']) for k in a):
        raise ValueError('Require matched tasks, domains and acceptance evidence IDs')
    def aggregate(items):
        out={}
        for k in ('seconds','cost_microusd','tokens','attempts'):
            vals=[t[k] for t in items]; out[k]=None if any(v is None for v in vals) else sum(vals)
        return out
    def report(keys):
        x,y=aggregate([a[k] for k in keys]),aggregate([b[k] for k in keys])
        ratio=x['seconds']/y['seconds']
        def reduction(k): return None if x[k] is None or y[k] is None or x[k]==0 else 1-y[k]/x[k]
        return {'baseline':x,'candidate':y,'speedup':ratio,'target_5x':ratio>=5,'cost_reduction':reduction('cost_microusd'),'token_reduction':reduction('tokens')}
    domains={d:report([k for k in a if a[k]['domain']==d]) for d in sorted({v['domain'] for v in a.values()})}
    return {'total':report(list(a)),'domains':domains,'all_reported_domains_5x':all(v['target_5x'] for v in domains.values()),
            'scope':'Supplied matched accepted-task receipts; summed attempt durations are not parallel wall time. Not independently audited billing.'}


def test_impact(changed, mapping, full_suite):
    """Advisory test selection; unknown changes force the complete declared suite."""
    if not isinstance(changed,list) or not isinstance(mapping,dict) or not isinstance(full_suite,list) or not full_suite:
        raise ValueError('Declare changed paths, mapping and full suite')
    suite=set(full_suite)
    if any(not isinstance(k,str) or not isinstance(v,list) or not v or not set(v)<=suite for k,v in mapping.items()):
        raise ValueError('Mapping must point to known tests')
    unknown=sorted(set(changed)-set(mapping))
    chosen=suite if unknown else {test for p in changed for test in mapping[p]}
    return {'selected_tests':sorted(chosen),'unknown_paths':unknown,'full_suite_required':bool(unknown),
            'scope':'Advisory exact-path map; full release regression remains mandatory.'}
