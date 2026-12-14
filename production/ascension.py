"""Compile and inspect authored shot plans; never execute arbitrary jobs."""
import argparse
import json
from pathlib import Path
from math import isfinite
from studio.ascension_camera import candidates, digest, image_metrics
from studio.ascension_support import world_cues, audio_envelopes, camera_experiments, fit_camera, predict_camera


def compile_plan(spec):
    fps=spec['fps']
    if type(fps) is not int or not 1<=fps<=120:
        raise ValueError('Invalid FPS')
    if not isfinite(spec['aspect']) or spec['aspect']<=0:
        raise ValueError('Invalid aspect ratio')
    assets=spec['assets']
    shots=spec['shots']
    if not shots or not isinstance(assets,dict) or any(not a or not isinstance(v,dict) or not v.get('revision') for a,v in assets.items()):
        raise ValueError('Require assets and shots')
    tasks={}
    cursor=1
    compiled=[]
    for shot in shots:
        sid=shot['id']
        if not isinstance(sid,str) or not sid or sid in {s['id'] for s in compiled}:
            raise ValueError('Duplicate or empty shot ID')
        frames=shot['frames']
        if type(frames) is not int or frames<=0:
            raise ValueError('Invalid shot frame count')
        refs=shot['assets']
        if not set(refs)<=set(assets):
            raise ValueError('Unresolved asset in '+sid)
        for line in shot.get('dialogue',[]):
            if type(line['start']) is not int or type(line['end']) is not int or line['speaker'] not in refs or not isinstance(line['text'],str) or not line['text'].strip() or not 0<=line['start']<line['end']<=frames:
                raise ValueError('Invalid dialogue in '+sid)
        bounds=sorted((line['start'],line['end']) for line in shot.get('dialogue',[]))
        if any(b[0]<a[1] for a,b in zip(bounds,bounds[1:])):
            raise ValueError('Overlapping dialogue requires explicit separate plan')
        ranked=candidates(shot['subject_box'],aspect=spec['aspect'],obstacles=shot.get('obstacles',()),scale=shot.get('scale','medium'),axis=shot.get('axis'),composition=shot.get('composition','center')) if 'subject_box' in shot else []
        audio=[{'kind':'dialogue','start':line['start']+1,'end':line['end']} for line in shot.get('dialogue',[])]
        audio += [{'kind':'silence','start':a,'end':b} for a,b in shot.get('silence',[])]
        if any(not 1<=c['start']<=c['end']<=frames for c in audio):
            raise ValueError('Audio cue outside shot')
        if any(a['start']<=b['end'] and b['start']<=a['end'] for a in audio for b in audio if a['kind']=='dialogue' and b['kind']=='silence'):
            raise ValueError('Silence conflicts with dialogue')
        record={**shot,'audio_cues':audio,'start_frame':cursor,'end_frame':cursor+frames-1,'camera_candidates':ranked}
        compiled.append(record)
        cursor+=frames
        # These are explicit work items, not executable shell commands.
        stages=(('assets',[]),('world',['assets']),('animation',['world']),('camera',['world','animation']),('lighting',['camera']),('effects',['lighting']),('audio',['animation']),('preview',['effects','audio']),('review',['preview']),('final',['review']))
        for stage,dependencies in stages:
            task_id=sid+':'+stage
            dep=[sid+':'+d for d in dependencies]
            inputs={'shot':shot,'assets':{a:assets[a] for a in refs},'fps':fps,'aspect':spec['aspect'],'stage':stage,'world':spec.get('world'),'style':spec.get('style'),'deps':[tasks[d]['key'] for d in dep]}
            tasks[task_id]={'dependencies':dep,'key':digest(inputs),'stage':stage,'shot':sid}
    world=world_cues(spec.get('world',{}),cursor-1,fps)
    return {'world':world,'schema':'atelier.ascension/1','fps':fps,'frames':cursor-1,'shots':compiled,'tasks':tasks,'source_key':digest(spec)}


def ready(plan, evidence):
    """Report eligible tasks. Evidence must match key, and review requires creator approval."""
    tasks=plan['tasks']
    from functools import lru_cache
    active=set()
    @lru_cache(maxsize=None)
    def valid(t):
        if t in active:
            raise ValueError('Cyclic dependency')
        active.add(t)
        try:
            e=evidence.get(t,{})
            review=tasks[t]['stage']=='review'
            return e.get('key')==tasks[t]['key'] and e.get('status')==('approved' if review else 'complete') and bool(e.get('artifact')) and (not review or bool(e.get('approved_by'))) and all(valid(d) for d in tasks[t]['dependencies'])
        finally:
            active.remove(t)
    return [t for t,v in tasks.items() if not valid(t) and all(valid(d) for d in v['dependencies'])]


def record_memory(root, record):
    """Append immutable evidence-linked knowledge; approval must be explicitly supplied."""
    root=Path(root)
    if record['status'] not in ('experimental','technical','visual','approved','rejected') or not record.get('source') or not record.get('category'):
        raise ValueError('Missing status or provenance')
    if record['status']!='experimental' and not record.get('evidence'):
        raise ValueError('Evidence required')
    if record['status']=='approved' and not record.get('approved_by'):
        raise ValueError('Explicit approver required')
    key=digest(record)
    root.mkdir(parents=True,exist_ok=True)
    path=root/(key+'.json')
    if not path.exists():
        with path.open('x',encoding='utf-8') as f:
            json.dump(record,f,indent=2)
    return key


def recall(root, category, status='approved'):
    result=[]
    for path in sorted(Path(root).glob('*.json')):
        r=json.loads(path.read_text(encoding='utf-8'))
        if digest(r)!=path.stem:
            raise ValueError('Corrupt memory record')
        if r['category']==category and r['status']==status:
            result.append(r)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('compile','ready','image','remember','recall','camera-catalog','camera-fit','camera-predict','audio'))
    p.add_argument('source')
    p.add_argument('--out')
    p.add_argument('--evidence')
    p.add_argument('--mask')
    p.add_argument('--category')
    a=p.parse_args()
    load=lambda x:json.loads(Path(x).read_text(encoding='utf-8'))
    if a.command=='compile':
        result=compile_plan(load(a.source))
    elif a.command=='ready':
        result=ready(load(a.source),load(a.evidence) if a.evidence else {})
    elif a.command=='image':
        result=image_metrics(a.source,a.mask)
    elif a.command=='remember':
        if not a.out:
            p.error('remember requires --out memory directory')
        result=record_memory(a.out,load(a.source))
    elif a.command=='camera-catalog':
        result=camera_experiments(load(a.source))
    elif a.command=='camera-fit':
        if not a.evidence:p.error('camera-fit requires --evidence labels JSON')
        result=fit_camera(load(a.source),load(a.evidence))
    elif a.command=='camera-predict':
        if not a.evidence:p.error('camera-predict requires --evidence model JSON')
        result=predict_camera(load(a.source),load(a.evidence))
    elif a.command=='audio':
        s=load(a.source);result=audio_envelopes(s['frames'],s['audio_cues'])
    else:
        result=recall(a.source,a.category)
    if a.out and a.command!='remember':
        with Path(a.out).open('x',encoding='utf-8') as f:
            json.dump(result,f,indent=2)
    else:
        print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
