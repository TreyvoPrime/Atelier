"""Measured, isolated Virtuoso planning and selective execution benchmark."""
import argparse
from copy import deepcopy
import json
from time import perf_counter
from production.virtuoso import ROOT,cache_path,execute,read,revision
from studio.virtuoso import compile_recipe,revision_diff


def benchmark(recipe,root,code_revision):
    root.mkdir(parents=True,exist_ok=False)
    candidate=deepcopy(recipe); candidate['jobs']['surface']['args']['maintenance']=.95
    old=compile_recipe(recipe,code_revision=code_revision)
    new=compile_recipe(candidate,code_revision=code_revision)
    def run(c,cache):
        t=perf_counter(); result=execute(c,cache); elapsed=perf_counter()-t
        if not result['audit']['all_declared_complete']: raise RuntimeError('Incomplete planning benchmark')
        return result,elapsed
    first,cold=run(old,root/'cache'); revised,warm=run(new,root/'cache'); fresh,full=run(new,root/'fresh')
    hashes=lambda result:{k:r['receipt']['artifact'] for k,r in result['audit']['operations'].items()}
    if hashes(revised)!=hashes(fresh): raise RuntimeError('Selective artifact mismatch')
    result={'source_revision':code_revision,'scope':'synthetic mathematical planning only, not render or AI-model speed',
            'first_executed':first['run']['executed'],'selective_executed':revised['run']['executed'],
            'fresh_executed':fresh['run']['executed'],'first_seconds':cold,'selective_seconds':warm,'fresh_seconds':full,
            'verified_receipts':revised['audit']['receipt_count'],'identical_artifacts':True,
            'revision':revision_diff(recipe,candidate,code_revision=code_revision)}
    with (root/'benchmark.json').open('x',encoding='utf-8') as f: json.dump(result,f,indent=2)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--run-id',required=True); p.add_argument('--execute',action='store_true')
    a=p.parse_args()
    if not a.execute: raise ValueError('Explicit --execute required')
    print(json.dumps(benchmark(read(ROOT/'benchmarks'/'virtuoso-plan.json'),cache_path(a.run_id),revision()),indent=2))


if __name__=='__main__': main()
