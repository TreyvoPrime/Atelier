"""Director-facing integration: source coverage, existing profiles/scores and verified jobs."""
import argparse
from copy import deepcopy
from dataclasses import asdict
import json
from pathlib import Path
from studio.ascension_camera import digest
from studio.ascension_runtime import receipt, verified_receipts, workload, automate_stems
from production.ascension import compile_plan, ready


def coverage(script, shots, speaker_map=None):
    """Require all source beats in order, and preserve every spoken line verbatim."""
    beats=[b for s in script['scenes'] for b in s['beats']]
    ids=[b['id'] for b in beats]
    actual=[i for shot in shots for i in shot.get('source_beats',[])]
    if ids!=actual:
        raise ValueError('Shot coverage must preserve each source beat once, in order')
    spoken={b['id']:b for b in beats if b['kind']=='dialogue'}
    used=[]
    for shot in shots:
        for line in shot.get('dialogue',[]):
            key=line.get('source_beat')
            if key not in spoken or key not in shot['source_beats'] or line['text']!=spoken[key]['text'] or line.get('source_speaker')!=spoken[key]['speaker']:
                raise ValueError('Dialogue does not match the canonical source')
            if speaker_map is not None and speaker_map.get(line['source_speaker'])!=line['speaker']:
                raise ValueError('Speaker binding differs from canonical mapping')
            used.append(key)
    if list(spoken)!=used:
        raise ValueError('Every canonical spoken line needs one timed cue')
    return {'beats':len(beats),'dialogue_lines':len(used),'script_key':digest(script)}


def compile_project(spec, script=None):
    spec=deepcopy(spec)
    evidence=coverage(script,spec['shots'],spec.get('speaker_map')) if script is not None else None
    if script is not None:
        beats={b['id']:b for scene in script['scenes'] for b in scene['beats']}
        for shot in spec['shots']:
            shot['source_content']=[beats[k] for k in shot['source_beats']]
    if 'profile' in spec:
        from studio.art_direction import resolve_profile, profile_digest
        profile=resolve_profile(spec['profile'])
        spec['style']={'profile':profile,'key':profile_digest(profile)}
    # Reuse the existing score compiler only when the director supplies a calibrated score.
    for shot in spec['shots']:
        if 'performance' in shot:
            from director.score import compile_score
            p=shot['performance']
            if p['recipe']['fps']!=spec['fps'] or p['recipe']['frames']!=shot['frames']:
                raise ValueError('Performance score must match shot duration')
            shot['compiled_performance']=asdict(compile_score(p['recipe'],p['bindings']))
    plan=compile_plan(spec)
    deps=[s['id']+':final' for s in plan['shots']]
    plan['tasks']['assemble']={'stage':'assemble','shot':None,'dependencies':deps,'key':digest([plan['source_key'],[plan['tasks'][d]['key'] for d in deps]])}
    plan['canonical_coverage']=evidence
    plan['unqualified_assets']=[k for k,v in spec['assets'].items() if v.get('status')!='approved' or v.get('revision')=='pending']
    return plan


def ready_verified(plan, evidence):
    records=verified_receipts(plan,evidence)
    pending=set(plan.get('unqualified_assets',[]))
    for shot in plan['shots']:
        if pending.intersection(shot['assets']):
            records.pop(shot['id']+':assets',None)
    return ready(plan,records)


def groups_from_plan(plan):
    groups=[]
    for shot in plan['shots']:
        if 'academy_split' in shot:
            groups.append({'id':shot['id'],'split':shot['academy_split'],'candidates':shot['camera_candidates']})
    if not groups:raise ValueError('No explicitly assigned academy groups')
    return groups


def selected_camera_plan(plan, selections, *, location, scene_id='ascension-review'):
    """Export director-selected geometric proposals to existing cinema format.
    Absolute camera coordinates; no inferred tracking or art approval.
    """
    from studio.direction import validate
    shots=[]
    for s in plan['shots']:
        selected=selections.get(s['id'])
        if not selected:raise ValueError('Select a camera for '+s['id'])
        row=next((c for c in s['camera_candidates'] if c['id']==selected and c['eligible']),None)
        if row is None:raise ValueError('Camera is absent or technically ineligible')
        c=row['camera']
        shots.append({'id':s['id'],'subject':None,'purpose':s.get('intent','Review framing'),
                      'seconds':s['frames']/plan['fps'],'lens':c['lens_mm'],'eye':c['position'],'aim':c['target'],
                      'movement':'static','transition':'cut','sensor':36,'focus':c['focus_m']})
    result={'scene':scene_id,'location':location,'blocking':{},'characters':[],'audio':[],'fps':plan['fps'],'shots':shots}
    result['warnings']=validate(result)
    return result


def mix_files(spec, out):
    from audio.core import load_pcm, save_audio
    sr=48000
    pcm={name:load_pcm(path,target_sr=sr,target_channels=2)[0] for name,path in spec['stems'].items()}
    processed,master,report=automate_stems(pcm,spec['frames'],spec['fps'],sr,spec['audio_cues'])
    if report['clipped']:raise ValueError('Master clips; revise the source stem gains')
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    for k,v in processed.items():save_audio(v,sr,out/(k+'.wav'))
    save_audio(master,sr,out/'master.wav')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('compile','ready','receipt','budget','camera-export','camera-groups','mix'))
    p.add_argument('source');p.add_argument('--out');p.add_argument('--script');p.add_argument('--evidence');p.add_argument('--task');p.add_argument('--artifact');p.add_argument('--approved-by');p.add_argument('--location')
    a=p.parse_args()
    load=lambda x:json.loads(Path(x).read_text(encoding='utf-8-sig'))
    data=load(a.source)
    if a.command=='compile':result=compile_project(data,load(a.script) if a.script else None)
    elif a.command=='ready':result=ready_verified(data,load(a.evidence) if a.evidence else {})
    elif a.command=='receipt':
        if not a.task or not a.artifact:p.error('receipt needs --task and --artifact')
        result={a.task:receipt(data['tasks'][a.task],a.artifact,approved_by=a.approved_by)}
    elif a.command=='budget':result=workload(**data)
    elif a.command=='camera-groups':result=groups_from_plan(data)
    elif a.command=='camera-export':
        if not a.evidence or not a.location:p.error('camera-export needs --evidence selection JSON and --location')
        result=selected_camera_plan(data,load(a.evidence),location=a.location)
    else:
        if not a.out:p.error('mix needs --out directory')
        result=mix_files(data,a.out)
    if a.out and a.command!='mix':
        with Path(a.out).open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,ensure_ascii=False)
    else:print(json.dumps(result,indent=2))


if __name__=='__main__':main()
