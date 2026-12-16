"""Reproducible synthetic QA evidence; no native Blender claims."""
from collections import Counter
import json
from atelier_wires.world import geowire, growthwire, ecowire
from atelier_wires.anatomy import anatomywire
from wires import evaluate


def run():
    counts=Counter(); blocked=0; lots=0
    for seed in range(50):
        g=geowire(seed); s=growthwire(g); e=ecowire(g,s)
        r=evaluate(g,s,e,[anatomywire(f) for f in ('humanoid','quadruped','bird')])
        lots+=len(s['lots']); blocked+=r['gate']=='BLOCKED'
        counts.update((f['code'],f['status']) for f in r['findings'])
    return {'seeds':[0,49],'worlds':50,'lots':lots,'blocked_worlds':blocked,
            'findings':[{'code':c,'status':s,'count':n} for (c,s),n in sorted(counts.items())]}


if __name__=='__main__':
    print(json.dumps(run(),indent=2))
