"""Guarded V3 walk-only route through Atelier's existing contact_motion baker.
The baker computes its own terrain-aware native targets; V3 target samples are not baked directly.
"""
import argparse
import json
from pathlib import Path
from director.actors_guilde_v3 import inspect, norm, sub
from director.actors_guilde_v2 import require, number


def prepare(plan, bindings, objects, scene, walk_only=False):
    inspect(plan)
    require(scene.render.fps / scene.render.fps_base == plan['fps'], 'stage FPS mismatch')
    require(set(bindings) == set(plan['actors']), 'binding actor mismatch')
    ready=[]; skipped=[]; seen=set()
    for name, actor in plan['actors'].items():
        row=bindings[name]
        require(isinstance(row,dict) and set(row)=={'rig','expected_location','tolerance_m'},'invalid walk binding')
        require(isinstance(row['rig'],str) and row['rig'] not in seen,'duplicate or invalid rig'); seen.add(row['rig'])
        rig=objects.get(row['rig']); require(rig is not None and rig.type=='ARMATURE','missing armature')
        expected=row['expected_location']; tolerance=row['tolerance_m']
        require(isinstance(expected,list) and len(expected)==3 and all(number(x) for x in expected) and number(tolerance) and 0<tolerance<=.02,'invalid root calibration')
        require(norm(sub(list(rig.matrix_world.translation),expected))<=tolerance,'root position differs from calibration')
        require(not rig.parent and not rig.constraints and not rig.animation_data,'requires isolated unanimated root')
        commands=actor['contact_motion_candidates']
        require(len(commands)<=1,'only one walk per actor supported by this adapter')
        has_hands=any(s.get('hands') for s in actor['samples'])
        if has_hands:
            require(walk_only,'hand tracks not supported; explicitly select walk-only review')
            skipped.append({'actor':name,'channel':'hands','reason':'native reach adapter not implemented'})
        if commands: ready.append((name,rig,commands[0]))
    require(ready,'no walk commands to execute')
    return ready,skipped


def bake(plan,bindings,objects,scene,walk_only=False,baker=None):
    ready,skipped=prepare(plan,bindings,objects,scene,walk_only)
    if baker is None:
        from studio.contact_motion import bake as baker
    reports=[]
    for name,rig,command in ready:
        # Existing native baker owns terrain and IK; do not present it as exact V3 samples.
        error=baker(scene,rig,dict(command))
        require(number(error) and error>=0,'invalid native tracking result')
        reports.append({'actor':name,'ankle_tracking_error_m':error,'frames':command['frames']})
    return {'status':'native_walk_only_not_visually_approved','plan':plan['fingerprint'],'walks':reports,'skipped':skipped,'expression_applied':False}


def main():
    import bpy
    import sys
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('stage','plan','bindings','out'): p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--walk-only',action='store_true'); a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    require(a.out.suffix=='.blend' and not a.out.exists() and a.out.resolve()!=a.stage.resolve(),'use fresh review blend')
    receipt=a.out.with_suffix('.json'); require(not receipt.exists(),'receipt exists')
    bpy.ops.wm.open_mainfile(filepath=str(a.stage)); scene=bpy.context.scene
    plan=json.loads(a.plan.read_text()); plan=plan.get('plan',plan); bindings=json.loads(a.bindings.read_text())
    result=bake(plan,bindings,bpy.data.objects,scene,a.walk_only)
    scene.frame_start=1; scene.frame_end=plan['frames']; scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out))
    with receipt.open('x') as f: json.dump(result,f,indent=2,allow_nan=False)

if __name__=='__main__': main()
