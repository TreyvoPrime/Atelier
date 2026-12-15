"""Five synthetic revisions: compare serialized context traffic, not provider tokens."""
import json
from studio.accelerator_v8 import capsule, reconstruct, canonical, digest, apply_patch


def benchmark():
    records = {'canon':{'data':{'location':'lakstin','seed':423,'style':'creator-approved'},'requires':[]},
               'rights':{'data':[{'asset':f'asset-{i}','license':'synthetic fixture','source_sha256':digest(i)} for i in range(80)],'requires':[]},
               'scene':{'data':{'id':'lakstin','lens':35,'fog':.008},'requires':['canon','rights']}}
    for i in range(120):
        records[f'unrelated-{i}']={'data':{'notes':'unrelated synthetic asset detail '*100},'requires':[]}
    receiver={}; rows=[]
    for i in range(5):
        source=records['scene']['data']; lens=source['lens']; path=['lens']
        records['scene']['data']=apply_patch(source,digest(source),[{'path':path,'before':lens,'after':lens+1}],[path])['draft']
        task='Review changed camera lens against the pinned canon and asset records'
        fresh=capsule(records,['scene'],task); delta=capsule(records,['scene'],task,acknowledged={k:digest(v) for k,v in receiver.items()})
        restored=reconstruct(delta['packet'],receiver)
        if restored != fresh['packet']['records']: raise AssertionError('Required context changed')
        receiver=restored
        rows.append({'iteration':i+1,'full_registry_bytes':fresh['full_registry_bytes'],'fresh_required_bytes':fresh['packet_bytes'],'acknowledged_delta_bytes':delta['packet_bytes']})
    totals={k:sum(r[k] for r in rows) for k in ('full_registry_bytes','fresh_required_bytes','acknowledged_delta_bytes')}
    return {'scope':'Synthetic five-revision workload, 120 unrelated records, 80 required asset-rights rows, explicit receiver-held bytes; exact required context restored. No actual AI calls, tokens, native rendering or allowance measurements.',
            'iterations':rows,'totals':totals,'required_only_reduction':1-totals['fresh_required_bytes']/totals['full_registry_bytes'],
            'delta_vs_required_reduction':1-totals['acknowledged_delta_bytes']/totals['fresh_required_bytes']}


if __name__=='__main__': print(json.dumps(benchmark(),indent=2))
