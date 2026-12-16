"""Measured local execution, cost accounting and conservative ready-job ordering."""
from math import isfinite
from statistics import median
from time import perf_counter
import platform
import os


def positive(value, label, *, zero=False):
    if type(value) not in (int,float) or not isfinite(value) or value<0 or (not zero and value==0):
        raise ValueError('Invalid '+label)
    return value


def cpu_probe(repeats=5):
    """Bounded CPU numerical qualification; not a rendering or AI benchmark."""
    if type(repeats) is not int or not 3<=repeats<=20: raise ValueError('Probe repeat budget')
    import numpy as np
    rng=np.random.default_rng(1234)
    x=rng.uniform(-1,1,(128,128)).astype(np.float32)
    w=rng.uniform(-1,1,(128,128)).astype(np.float32)
    ref=np.maximum(x.astype(np.float64)@w.astype(np.float64),0)
    t=perf_counter(); first=np.maximum(x@w,0); cold=perf_counter()-t
    samples=[]; error=float(np.max(np.abs(first-ref)))
    for _ in range(repeats):
        t=perf_counter(); result=np.maximum(x@w,0); samples.append(perf_counter()-t)
        error=max(error,float(np.max(np.abs(result-ref))))
    if not isfinite(error) or error>1e-4: raise ValueError('CPU numerical mismatch')
    return {'backend':'numpy','runtime_version':np.__version__,'requested_device':'CPU','observed_device':'CPU',
            'workload':'synthetic 128x128 float32 matmul and ReLU','first_seconds':cold,'median_seconds':median(samples),
            'samples_seconds':samples,'max_absolute_error':error,'qualified':True,
            'logical_threads':os.cpu_count(),'machine':platform.machine(),'scope':'synthetic numerical workload only'}


def priority_order(plan, estimates):
    """Critical-path estimate over Core's topological order; no speculative concurrency."""
    if set(estimates)-set(plan['jobs']): raise ValueError('Unknown job estimate')
    weights={k:positive(estimates.get(k,1.),'duration') for k in plan['jobs']}
    tails={k:0. for k in weights}
    for k in reversed(plan['order']):
        for d in plan['jobs'][k]['deps']: tails[d]=max(tails[d],weights[k]+tails[k])
    return sorted(weights,key=lambda k:(-(weights[k]+tails[k]),k))


def economics(*,accepted_seconds,external_usd,energy_kwh,tariff_usd_kwh,other_usd,quality_accepted):
    """Never turn unknown expenditure or unapproved output into a savings claim."""
    if type(quality_accepted) is not bool: raise ValueError('Explicit quality disposition required')
    positive(accepted_seconds,'accepted duration',zero=True)
    values={'external_usd':external_usd,'energy_kwh':energy_kwh,'tariff_usd_kwh':tariff_usd_kwh,'other_usd':other_usd}
    for k,v in values.items():
        if v is not None: positive(v,k,zero=True)
    complete=all(v is not None for v in values.values())
    total=external_usd+energy_kwh*tariff_usd_kwh+other_usd if complete else None
    return {**values,'quality_accepted':quality_accepted,'accepted_seconds':accepted_seconds,
            'controllable_usd':total,'usd_per_accepted_minute':total*60/accepted_seconds if complete and quality_accepted and accepted_seconds>0 else None,
            'scope':'operator-supplied costs; include failed and corrective work; human time/depreciation tracked separately'}


def compare_cost(before,after):
    a,b=before['usd_per_accepted_minute'],after['usd_per_accepted_minute']
    if a is None or b is None or a<=0: return {'reduction_fraction':None,'target_90_percent_met':None}
    reduction=1-b/a
    return {'reduction_fraction':reduction,'target_90_percent_met':reduction>=.9-1e-12,
            'scope':'requires comparable accepted productions and complete operator-supplied cost categories'}
