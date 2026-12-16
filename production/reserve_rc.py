"""Candidate stage assembly and subtitle export from explicit local assets."""
import argparse
import json
from math import radians
from pathlib import Path
from studio.reserve_rc import compile_scene, captions, digest, file_hash, visibility


def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    with Path(path).open('x', encoding='utf-8') as f: json.dump(value,f,indent=2,allow_nan=False)


def stage_candidate(source, expected, spec, root, output, approval=None):
    source=Path(source).resolve(strict=True); output=Path(output).resolve()
    if output.exists() or file_hash(source)!=expected: raise ValueError('New output and exact source stage required')
    compiled=compile_scene(spec,root)
    token=digest({'source':expected,'compiled':compiled,'spec':spec})
    summary={k:compiled[k] for k in ('frames','unique_files','unique_collections','crowd_instances','paid_api_calls')}
    if approval is None: return {**summary,'approval_digest':token,'status':'plan_only'}
    if approval!=token: raise ValueError('Review exact assembly plan')
    import bpy
    from production.accelerator_v3 import check_stage, external_files
    bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False,load_ui=False)
    scene=bpy.context.scene; r=scene.render
    if r.fps!=30 or r.fps_base!=1 or scene.frame_start!=1 or scene.frame_end!=compiled['frames'] or r.resolution_x*16!=r.resolution_y*9 or r.pixel_aspect_x!=r.pixel_aspect_y:
        raise ValueError('Base stage must have exact portrait timing and prepared cameras')
    check_stage(scene,bpy); external_files(bpy,())
    if bpy.data.collections.get('Reserve RC Instances'): raise ValueError('Use original base stage')
    parent=bpy.data.collections.new('Reserve RC Instances'); scene.collection.children.link(parent)
    loaded={}
    for p in compiled['instances']:
        a=compiled['library'][p['asset']]; key=(a['path'],a['collection'])
        if key not in loaded:
            with bpy.data.libraries.load(a['path'],link=False) as (src,dst):
                if a['collection'] not in src.collections: raise ValueError('Missing collection: '+a['collection'])
                dst.collections=[a['collection']]
            col=dst.collections[0]
            if col is None or not col.all_objects: raise ValueError('Empty collection')
            if col in list(scene.collection.children): raise ValueError('Unexpected direct collection link')
            # Keep authored animations, rig links and materials. Reject dynamic simulations.
            for o in col.all_objects:
                if o.type in ('CAMERA','SPEAKER','VOLUME') or o.particle_systems or o.rigid_body or any(m.type in ('CLOTH','FLUID','SOFT_BODY','DYNAMIC_PAINT','PARTICLE_SYSTEM','NODES','OCEAN','MESH_CACHE','MESH_SEQUENCE_CACHE') for m in o.modifiers):
                    raise ValueError('Unsupported collection member: '+o.name)
                if o.parent and o.parent not in col.all_objects: raise ValueError('External parent: '+o.name)
            loaded[key]=col
        col=loaded[key]
        obj=bpy.data.objects.new('RC '+p['id'],None); parent.objects.link(obj)
        obj.instance_type='COLLECTION'; obj.instance_collection=col
        obj.location=p['position']; obj.rotation_euler.z=radians(p['yaw']); obj.scale=(p['scale'],)*3
        obj['reserve_asset']=p['asset']; obj['reserve_world']=p['world']
        for frame,hidden in visibility(compiled['shots'],p['shots']):
            obj.hide_render=hidden; obj.keyframe_insert(data_path='hide_render',frame=frame)
            obj.hide_viewport=hidden; obj.keyframe_insert(data_path='hide_viewport',frame=frame)
    external_files(bpy,())
    scene.frame_set(1); bpy.context.view_layer.update()
    if file_hash(source)!=expected or compile_scene(spec,root)!=compiled: raise ValueError('Source changed')
    output.mkdir(parents=True,exist_ok=False); candidate=output/'candidate.blend'
    try:
        if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(candidate),copy=True,compress=True,relative_remap=True): raise RuntimeError('Save failed')
        if file_hash(source)!=expected or compile_scene(spec,root)!=compiled: raise ValueError('Source changed')
        result={**summary,'status':'candidate_review_required','candidate_sha256':file_hash(candidate),'approval_digest':token,'delivery_approved':False}
        write(output/'receipt.json',result); return result
    except Exception:
        candidate.unlink(missing_ok=True); raise


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('stage'); a.add_argument('source'); a.add_argument('--expected',required=True); a.add_argument('--spec',required=True); a.add_argument('--root',required=True); a.add_argument('--out',required=True); a.add_argument('--approve')
    a=sub.add_parser('captions'); a.add_argument('--spec',required=True); a.add_argument('--cues',required=True); a.add_argument('--out',required=True)
    a=sub.add_parser('preflight'); a.add_argument('--spec',required=True); a.add_argument('--root',required=True)
    x=p.parse_args(); spec=read(x.spec)
    if x.cmd=='stage': result=stage_candidate(x.source,x.expected.lower(),spec,x.root,x.out,x.approve)
    elif x.cmd=='preflight':
        result={k:v for k,v in compile_scene(spec,x.root).items() if k not in ('library','instances')}
    else:
        srt,ass=captions(spec,read(x.cues)); out=Path(x.out); out.mkdir(parents=True,exist_ok=False)
        (out/'dialogue.srt').write_text(srt,encoding='utf-8'); (out/'presentation.ass').write_text(ass,encoding='utf-8')
        result={'status':'subtitle_review_required','output':str(out),'paid_api_calls':0}
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
