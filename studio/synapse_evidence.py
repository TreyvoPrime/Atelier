"""Read-only canon projections, matched observations and explicit preference records."""
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from studio.core_state import WorldLedger, digest
from studio import synapse as s
from studio.ascension import read, write_new, fit_preferences, freeze_predictions


def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def bind_world(spec, database, references, *, tick=None):
    """Project explicit entity references from the pinned Core ledger. No commit."""
    if not Path(database).is_file(): raise ValueError('Choose an existing Core world ledger')
    world=WorldLedger(database)
    try: snap=world.read(tick)
    finally: world.close()
    if spec['world_revision']!=snap['hash']:
        raise ValueError('World snapshot differs from pinned revision')
    out=deepcopy(spec)
    scopes={j['scope'] for j in out['jobs'].values()}|{'global'}
    for scope,ids in references.items():
        if scope not in scopes or not isinstance(ids,list): raise ValueError('Unknown scope or invalid entity references')
        for eid in ids:
            row=snap['entities'][eid]
            key='world:'+scope+':'+eid
            if key in out['inputs']: raise ValueError('Duplicate canonical projection')
            out['inputs'][key]={'domain':'canon','scope':scope,'locked':True,
                                'value':{'entity':eid,'state':row,'snapshot':snap['hash'],'tick':snap['tick']}}
    s.compile_spec(out)
    return out


def load_observation(folder):
    folder=Path(folder); o=read(folder/'observation.json')
    if o.get('version')!='atelier.observation/1' or not all(o.get(k) for k in ('revision','world_revision','shot','stage_sha256','bindings','camera')) or type(o.get('frame')) is not int or o['frame']<1:
        raise ValueError('Incomplete observation provenance')
    image=folder/'beauty.png'
    if o.get('beauty_sha256')!=file_hash(image): raise ValueError('Image evidence digest mismatch')
    return o,image


def compare_observations(before,after):
    a,ap=load_observation(before); b,bp=load_observation(after)
    for field in ('world_revision','shot','frame','bindings','render_settings'):
        if a[field]!=b[field]: raise ValueError('Unmatched evidence: '+field)
    result=s.compare_images(ap,bp,baseline_revision=a['revision'],candidate_revision=b['revision'],shot=a['shot'],frame=a['frame'])
    result['observation_hashes']=[digest(a),digest(b)]
    result['world_revision']=a['world_revision']
    result['stage_hashes']=[a['stage_sha256'],b['stage_sha256']]
    return result


def record_review(root, spec, alternative, before, after, *, operator, choice, note, group, split):
    """Record a human comparison, not automatic promotion or authenticated approval."""
    if choice not in ('baseline','candidate') or split not in ('train','holdout') or not all(isinstance(x,str) and x.strip() for x in (operator,note,group)):
        raise ValueError('Require explicit preference and reviewer provenance')
    current=s.alternative(spec,alternative['changes'],expected=alternative['baseline'])
    if current['candidate']!=alternative['candidate']:
        raise ValueError('Alternative revision mismatch')
    evidence=compare_observations(before,after)
    if evidence['revisions']!=[current['baseline'],current['candidate']] or evidence['world_revision']!=spec['world_revision']:
        raise ValueError('Evidence is not bound to this experiment')
    record={'version':'atelier.synapse.review/1','group':group,'split':split,'operator':operator,
            'choice':choice,'note':note,'changes':current['changes'],'affected':current['affected'],
            'comparison':evidence,'status':'preference_recorded_not_production_approval'}
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    key=digest(record); write_new(root/(key+'.json'),record)
    return {'key':key,'record':record}


def preference_data(root):
    """Adapt recorded RGB comparisons to the existing Ascension pairwise ranker."""
    groups={}; labels=[]; pairs=set()
    for path in sorted(Path(root).glob('*.json')):
        r=read(path)
        if digest(r)!=path.stem or r.get('version')!='atelier.synapse.review/1': raise ValueError('Review record changed or unknown schema')
        e=r['comparison']; group=r['group']; split=r['split']
        if split not in ('train','holdout') or r['choice'] not in ('baseline','candidate'): raise ValueError('Invalid recorded preference')
        identity=[e['world_revision'],e['shot'],e['frame'],e['dimensions']]
        g=groups.setdefault(group,{'split':split,'identity':identity,'candidates':{}})
        if g['split']!=split or g['identity']!=identity: raise ValueError('Mixed experiment group or split')
        ids=[digest([revision,sha]) for revision,sha in zip(e['revisions'],e['sha256'])]
        pair=(group,*sorted(ids))
        if len(set(ids))!=2 or pair in pairs: raise ValueError('Duplicate comparison')
        pairs.add(pair)
        for key,m in zip(ids,e['metrics']):
            features=[m['mean_luma'],m['contrast'],m['shadow_fraction'],m['highlight_fraction'],m['subject_luma'],m['edge_density']]
            if key in g['candidates'] and g['candidates'][key]!=features: raise ValueError('Conflicting feature evidence')
            g['candidates'][key]=features
        winner=0 if r['choice']=='baseline' else 1
        labels.append({'group':group,'winner':ids[winner],'loser':ids[1-winner]})
    return groups,labels


def learn(root):
    groups,labels=preference_data(root)
    model=fit_preferences(groups,labels)
    return {'catalog':groups,'model':model,'scope':'pairwise RGB preference ranker; no semantic or aesthetic certification'}
