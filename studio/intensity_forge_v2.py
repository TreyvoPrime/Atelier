"""Cataclysm: offline, deterministic cinematic planning. No Blender import.
All outputs are artistic directives, not physical simulations or approved renders.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
from time import perf_counter

VERSION = 'atelier.intensity-forge/2-draft'
DIMENSIONS = ('emotional_intensity narrative_tension physical_activity environmental_activity '
              'character_expression cinematic_energy musical_intensity sound_design_intensity '
              'vfx_intensity atmospheric_intensity suspense urgency wonder melancholy hope '
              'emotional_intimacy narrative_importance audience_attention perceived_speed spectacle_scale').split()
# Profiles specify editorial emphasis, not real-world motion or forces.
PHASES = {
    'stillness': (.22,.12,.10,.20,.70), 'anticipation': (.55,.30,.25,.40,.80),
    'escalation': (.75,.78,.48,.70,.85), 'release': (.43,.30,.25,.32,.65),
    'climax': (.95,.90,.94,.90,.98), 'resolution': (.42,.13,.15,.22,.72),
}
LOOKS = {'pursuit':'track', 'encounter':'medium', 'spirit':'reveal',
         'spectacle':'wide', 'crowd':'wide', 'emotion':'close'}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def require(test, message):
    if not test:
        raise ValueError(message)


def unit(x):
    return type(x) in (int,float) and math.isfinite(x) and 0 <= x <= 1


def smooth(t):
    return t*t*(3-2*t)


def genome(beat):
    tension, energy, fx, pace, attention = PHASES[beat['phase']]
    d = dict.fromkeys(DIMENSIONS,.25)
    d.update(emotional_intensity=tension, narrative_tension=tension, physical_activity=pace,
             environmental_activity=fx, character_expression=tension, cinematic_energy=energy,
             musical_intensity=energy, sound_design_intensity=fx, vfx_intensity=fx,
             atmospheric_intensity=.3+.4*fx, suspense=tension, urgency=pace,
             wonder=fx, melancholy=.3, hope=.4, emotional_intimacy=1-pace,
             narrative_importance=attention, audience_attention=attention,
             perceived_speed=pace, spectacle_scale=fx)
    d.update(beat.get('dimensions',{}))
    if beat['phase'] in ('stillness','resolution'):
        d['vfx_intensity']=min(.25,d['vfx_intensity'])
        d['cinematic_energy']=min(.35,d['cinematic_energy'])
    return d


def validate(spec):
    require(isinstance(spec,dict) and set(spec) <= {'id','fps','style','beats','camera','palette','asset_revision'},'invalid fields')
    require(isinstance(spec.get('id'),str) and bool(spec['id']),'missing ID')
    require(spec.get('style') in LOOKS,'unknown style')
    fps=spec.get('fps'); require(type(fps) is int and 12<=fps<=60,'invalid fps')
    require(isinstance(spec.get('beats'),list) and 1<=len(spec['beats'])<=120,'invalid beats')
    require(spec.get('camera','auto') in ('auto','wide','medium','close','track','reveal'),'invalid camera')
    require(spec.get('palette','amber') in ('amber','azure','violet'),'invalid palette')
    require(isinstance(spec.get('asset_revision','unbound'),str),'invalid asset revision')
    seen=set(); total=0
    for b in spec['beats']:
        require(isinstance(b,dict) and set(b)<={'id','phase','frames','dimensions','rate'},'invalid beat fields')
        require(isinstance(b.get('id'),str) and b['id'] and b['id'] not in seen,'duplicate or invalid beat ID')
        seen.add(b['id']); require(b.get('phase') in PHASES,'unknown phase')
        require(type(b.get('frames')) is int and b['frames']>=2,'invalid beat length'); total+=b['frames']
        overrides=b.get('dimensions',{}); require(isinstance(overrides,dict) and set(overrides)<=set(DIMENSIONS) and all(unit(x) for x in overrides.values()),'invalid dimensions')
        rate=b.get('rate',1); require(type(rate) in (int,float) and math.isfinite(rate) and .25<=rate<=2,'invalid editorial rate')
    require(total<=fps*120,'sequence exceeds 120 seconds')


def compile_plan(spec):
    validate(spec); fps=spec['fps']; beats=spec['beats']; dims=[genome(b) for b in beats]
    cursor=0; source=0.; timeline=[]; cuts=[]; cues=[]; effects=[]; performance=[]
    for i,b in enumerate(beats):
        n=b['frames']; end=cursor+n; phase=b['phase']; d=dims[i]; mid=cursor+n//2
        camera=spec.get('camera','auto')
        if camera=='auto':
            camera='close' if phase in ('stillness','resolution') else ('wide' if phase=='climax' else LOOKS[spec['style']])
        cuts.append({'beat':b['id'],'start':cursor,'end':end,'framing':camera,'stability':round(1-.35*d['cinematic_energy'],4)})
        cues.append({'beat':b['id'],'frame':mid,'music_density':d['musical_intensity'],'dialogue_duck_db':-12 if d['emotional_intimacy']>.6 else -8,'silence':phase=='stillness'})
        effects.append({'beat':b['id'],'start':cursor,'end':end,'peak':mid,'style':spec['style'],'palette':spec.get('palette','amber'),'density':d['vfx_intensity'],'environment':d['environmental_activity']})
        performance.append({'beat':b['id'],'start':cursor,'end':end,'expression':d['character_expression'],'motion_energy':d['physical_activity'],'grounding_required':True})
        for j in range(n):
            # Blend from the preceding beat over its first third; preserve explicit final hold.
            t=smooth(min(1,j/max(1,n//3))); prev=dims[max(0,i-1)]
            row={k:round(prev[k]+(d[k]-prev[k])*t,5) for k in DIMENSIONS}
            rate=b.get('rate',1); timeline.append({'frame':cursor+j,'source_time':round(source/fps,8),'genome':row}); source+=rate
        cursor=end
    base={'version':VERSION,'id':spec['id'],'fps':fps,'frames':cursor,'style':spec['style'],'asset_revision':spec.get('asset_revision','unbound')}
    layers={'timeline':timeline,'camera':cuts,'audio':cues,'effects':effects,'performance':performance}
    pins={k:digest({'version':VERSION,'fps':fps,'asset':base['asset_revision'],'data':v}) for k,v in layers.items()}
    # Downstream cache identities depend on upstream content; camera edits do not invalidate world/effects.
    keys={'animation':digest([pins['timeline'],pins['performance']]),'effects':digest([pins['timeline'],pins['effects']]),'audio':digest([pins['timeline'],pins['audio']])}
    keys['camera']=digest([keys['animation'],pins['camera']]); keys['composite']=digest([base,keys])
    body={**base,'layers':layers,'keys':keys,'status':'cinematic_directives_not_rigged_or_rendered'}
    return {**body,'fingerprint':digest(body)}


def inspect(plan):
    require(plan.get('fingerprint')==digest({k:v for k,v in plan.items() if k!='fingerprint'}),'changed plan')
    rows=plan['layers']['timeline']; cuts=plan['layers']['camera']; n=plan['frames']; defects=[]
    if [r['frame'] for r in rows]!=list(range(n)): defects.append('frame coverage')
    if any(a['source_time']>=b['source_time'] for a,b in zip(rows,rows[1:])): defects.append('temporal monotonicity')
    if not cuts or cuts[0]['start']!=0 or cuts[-1]['end']!=n or any(a['end']!=b['start'] for a,b in zip(cuts,cuts[1:])): defects.append('shot coverage')
    if any(not 0<=c['frame']<n for c in plan['layers']['audio']): defects.append('cue range')
    high=sum(r['genome']['narrative_tension']>=.85 and r['genome']['vfx_intensity']>=.8 for r in rows)/n
    return {'passed':not defects,'defects':defects,'saturation_ratio':round(high,4),'warnings':['insufficient contrast'] if high>.65 else [],'scope':'plan only; no geometry, contact or rendered pixel validation'}


def cache_plan(plan, folder):
    """Store actual immutable layer JSON; corrupt content is repaired atomically."""
    folder=Path(folder); folder.mkdir(parents=True,exist_ok=True); hits=0; writes=0
    for name,value in plan['layers'].items():
        key=digest({'version':VERSION,'name':name,'fps':plan['fps'],'asset':plan['asset_revision'],'data':value}); path=folder/(key+'.json')
        try:
            if digest(json.loads(path.read_text()))==digest(value): hits+=1; continue
        except (OSError,ValueError): pass
        with tempfile.NamedTemporaryFile(mode='w',dir=folder,delete=False,encoding='utf-8') as f:
            json.dump(value,f,separators=(',',':')); tmp=f.name
        os.replace(tmp,path); writes+=1
    return {'hits':hits,'writes':writes,'scope':'layer JSON only; not render or simulation cache'}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('recipe'); p.add_argument('--out',required=True); p.add_argument('--cache'); a=p.parse_args()
    start=perf_counter(); plan=compile_plan(json.loads(Path(a.recipe).read_text())); report=inspect(plan)
    if a.cache: report['cache']=cache_plan(plan,a.cache)
    target=Path(a.out); target.parent.mkdir(parents=True,exist_ok=True); target.write_text(json.dumps(plan,indent=2))
    print(json.dumps({**report,'wall_seconds':perf_counter()-start},indent=2))
    if not report['passed']: raise SystemExit(1)


if __name__=='__main__': main()
