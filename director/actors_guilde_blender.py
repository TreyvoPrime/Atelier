"""Opt-in Blender review adapter. Reject existing animation on any bound owner.
Run under Blender Python; source stage and original rig assets are not saved over.
"""
import argparse
import json
import math
from pathlib import Path
from director.actors_guilde_v2 import VERSION, digest, require


def validate_plan(plan):
    require(plan.get('version')==VERSION and plan.get('status')=='planned_not_rendered','not a V2 plan')
    require(digest({k:v for k,v in plan.items() if k!='fingerprint'})==plan.get('fingerprint'),'plan fingerprint mismatch')


def preflight(plan, bindings, objects):
    """Resolve every required mapping before writing. No synthetic morphs or axis guesses."""
    validate_plan(plan)
    require(set(bindings)==set(plan['actors']),'binding actor mismatch')
    entries=[]; used=set(); missing=[]
    for actor, data in plan['actors'].items():
        binding=bindings[actor]; require(set(binding)=={'morphs','bones'},'invalid binding fields')
        sample=data['samples'][0]
        channels=set(sample['controls'])|set(sample['gaze_degrees'])
        require(not(set(binding['morphs'])&set(binding['bones'])),'channel bound twice')
        require(set(binding['morphs'])|set(binding['bones']) <= channels,'unknown control channel')
        for ch in sorted(channels-set(binding['morphs'])-set(binding['bones'])): missing.append([actor,ch])
        for kind in ('morphs','bones'):
            for ch, row in binding[kind].items():
                require(set(row)==({'object','key','gain'} if kind=='morphs' else {'object','bone','axis','gain'}),'invalid mapping')
                require(type(row['gain']) in (int,float) and math.isfinite(row['gain']),'invalid gain')
                obj=objects.get(row['object']); require(obj is not None,'missing object '+row['object'])
                if kind=='morphs':
                    owner=getattr(obj.data,'shape_keys',None); require(owner is not None,'missing shape keys')
                    target=owner.key_blocks.get(row['key']); require(target is not None and target!=owner.reference_key,'missing or basis morph')
                    field='value'; index=None; base=target.value
                else:
                    require(obj.type=='ARMATURE','not armature'); owner=obj; target=obj.pose.bones.get(row['bone'])
                    require(target is not None and target.rotation_mode=='XYZ' and not target.constraints,'bone requires calibrated unconstrained XYZ')
                    index=row['axis']; require(type(index) is int and 0<=index<=2,'invalid axis')
                    field='rotation_euler'; base=target.rotation_euler[index]
                anim=owner.animation_data
                require(not anim or not(anim.action or len(anim.drivers) or len(anim.nla_tracks)),'existing animation: isolated static review rig required')
                token=(owner.as_pointer(),target.name,field,index); require(token not in used,'animation channel collision'); used.add(token)
                entries.append((actor,ch,kind,target,field,index,base,row['gain']))
    require(entries,'no supported channels'); return entries,missing


def bake(plan,bindings,objects,scene):
    entries,missing=preflight(plan,bindings,objects)
    require(scene.render.fps/scene.render.fps_base==plan['fps'],'stage FPS mismatch')
    for actor,ch,kind,target,field,index,base,gain in entries:
        for sample in plan['actors'][actor]['samples']:
            value=sample['controls'].get(ch,sample['gaze_degrees'].get(ch))
            if kind=='morphs':
                target.value=min(target.slider_max,max(target.slider_min,base+gain*value))
                target.keyframe_insert(data_path=field,frame=sample['frame'])
            else:
                delta=math.radians(value*gain)  # degrees per unit for normalized controls; scale for gaze degrees
                target.rotation_euler[index]=base+delta
                target.keyframe_insert(data_path=field,index=index,frame=sample['frame'])
    scene.frame_start=1; scene.frame_end=plan['frames']; scene.frame_set(1)
    return {'status':'keys_inserted_not_visually_approved','bound_channels':len(entries),'unsupported_channels':missing,'plan':plan['fingerprint']}


def main():
    import bpy
    import sys
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--stage',type=Path,required=True); p.add_argument('--plan',type=Path,required=True); p.add_argument('--bindings',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    require(args.out.suffix=='.blend' and not args.out.exists() and args.stage.resolve()!=args.out.resolve(),'use a fresh review blend')
    receipt=args.out.with_suffix('.json'); require(not receipt.exists(),'receipt exists')
    bpy.ops.wm.open_mainfile(filepath=str(args.stage)); plan=json.loads(args.plan.read_text()); bindings=json.loads(args.bindings.read_text())
    report=bake(plan,bindings,bpy.data.objects,bpy.context.scene)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out))
    with receipt.open('x') as f: json.dump(report,f,indent=2)


if __name__=='__main__': main()
