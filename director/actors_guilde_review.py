"""Technical diagnostics and exact actor/frame change detection; not artistic approval."""
import argparse
import json
from pathlib import Path
from director.actors_guilde_blender import validate_plan
from director.actors_guilde_v2 import require


def inspect(plan):
    validate_plan(plan)
    result={}
    for name, actor in plan['actors'].items():
        samples=actor['samples']; require([s['frame'] for s in samples]==list(range(1,plan['frames']+1)),'incomplete frame track')
        control_keys=set(samples[0]['controls']); gaze_keys=set(samples[0]['gaze_degrees'])
        require(all(set(s['controls'])==control_keys and set(s['gaze_degrees'])==gaze_keys for s in samples),'inconsistent channel tracks')
        bounds={'head_yaw':55,'head_pitch':25,'eyeL_yaw':32,'eyeR_yaw':32,'eyeL_pitch':22,'eyeR_pitch':22}
        limits=[]; jumps=[]; jaw_frames=0; speaking_without_articulation=0
        for i,s in enumerate(samples):
            c=s['controls']; g=s['gaze_degrees']
            for k,v in c.items():
                lo=-1 if k in ('breath','head_nod','head_tilt','posture') else 0
                if not lo<=v<=1: limits.append([s['frame'],k,v])
            for k,v in g.items():
                if abs(v)>bounds[k]+1e-6: limits.append([s['frame'],k,v])
            jaw_frames+=c['jawOpen']>.01
            speaking_without_articulation+=s['intent']=='speak' and max(c[k] for k in ('jawOpen','mouthWide','mouthFunnel','mouthClose'))<.01
            if i:
                previous=samples[i-1]
                for k,v in g.items():
                    if abs(v-previous['gaze_degrees'][k])>(120 if k.startswith('head') else 240)/plan['fps']+1e-5: jumps.append([s['frame'],k,round(v-previous['gaze_degrees'][k],4)])
        result[name]={'limit_violations':limits,'gaze_step_flags':jumps,'jaw_active_frames':jaw_frames,
                      'speech_intent_without_articulation_frames':speaking_without_articulation,
                      'speech_source':actor['speech_source'],'constant_controls':sorted(k for k in control_keys if len({s['controls'][k] for s in samples})==1)}
    return {'status':'data_diagnostics_only','actors':result,'plan':plan['fingerprint']}


def changed_ranges(before,after):
    """Exact changed control-plan frames, not a render-cache or dependency safety proof."""
    validate_plan(before); validate_plan(after)
    require((before['fps'],before['frames'],set(before['actors']))==(after['fps'],after['frames'],set(after['actors'])),'incompatible plans')
    result={}
    for name in sorted(before['actors']):
        a,b=before['actors'][name],after['actors'][name]
        if a['speech_source']!=b['speech_source']:
            result[name]=[[1,before['frames']]]; continue
        changed=[x['frame'] for x,y in zip(a['samples'],b['samples']) if x!=y]
        ranges=[]
        for f in changed:
            if ranges and ranges[-1][1]+1==f: ranges[-1][1]=f
            else: ranges.append([f,f])
        if ranges: result[name]=ranges
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('plan',type=Path); p.add_argument('--baseline',type=Path); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    plan=json.loads(a.plan.read_text()); report=inspect(plan)
    if a.baseline: report['changed_ranges']=changed_ranges(json.loads(a.baseline.read_text()),plan)
    with a.out.open('x',encoding='utf-8') as f: json.dump(report,f,indent=2); f.write('\n')


if __name__=='__main__': main()
