"""Qualify full-quality native Blender animation batches against still rendering."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import tempfile
import time


def image_signature(path):
    from PIL import Image
    with Image.open(path) as im:
        im.load()
        return (im.size,im.mode,hashlib.sha256(im.tobytes()).hexdigest())


def qualify(stage, start, end, repeats=2):
    if not 1 <= end-start+1 <= 120 or not 2 <= repeats <= 5:
        raise ValueError('Benchmark 1..120 frames and 2..5 paired repeats')
    import bpy
    stage=Path(stage).resolve(strict=True)
    results=[]; reference=None; matches=True
    for trial in range(repeats):
        for method in (('still','batch') if trial%2==0 else ('batch','still')):
            t=time.monotonic()
            bpy.ops.wm.open_mainfile(filepath=str(stage),use_scripts=False)
            scene=bpy.context.scene
            load_seconds=time.monotonic()-t
            if not scene.frame_start<=start<=end<=scene.frame_end:
                raise ValueError('Range outside source timeline')
            if any(m.camera and start<m.frame<=end for m in scene.timeline_markers):
                raise ValueError('Choose one shot without a camera cut')
            if 'director_plan' in scene:
                from studio.direction import shot_camera,shot_ranges
                plan=json.loads(scene['director_plan'])
                shot=next((s for s,a,b in shot_ranges(plan) if a<=start<=end<=b),None)
                if shot is None: raise ValueError('Choose one director shot')
                scene.frame_set(start); scene.camera=shot_camera(scene,shot['id'])
            else:
                scene.frame_set(start)
            if scene.camera is None: raise ValueError('Stage has no active camera')
            camera=scene.camera
            if scene.render.image_settings.file_format!='PNG' or scene.render.image_settings.color_depth!='8':
                raise ValueError('Benchmark requires existing 8-bit PNG output settings')
            if scene.render.use_multiview or scene.render.use_border:
                raise ValueError('Multiview and border rendering not supported')
            scene.render.use_file_extension=True; scene.render.use_overwrite=True
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp); scene.render.filepath=str(root/'frame_')
                t=time.monotonic()
                if method=='batch':
                    scene.frame_start=start; scene.frame_end=end; scene.frame_step=1
                    bpy.ops.render.render(animation=True)
                else:
                    for f in range(start,end+1):
                        scene.frame_set(f); scene.camera=camera
                        scene.render.filepath=str(root/f'frame_{f:04}.png')
                        bpy.ops.render.render(write_still=True)
                elapsed=time.monotonic()-t
                signatures=[image_signature(root/f'frame_{f:04}.png') for f in range(start,end+1)]
                if reference is None: reference=signatures
                equal=signatures==reference; matches=matches and equal
                results.append(dict(trial=trial,method=method,load_seconds=load_seconds,
                    render_seconds=elapsed,decoded_pixels_match=equal,frames=len(signatures)))
    still=statistics.median(r['render_seconds'] for r in results if r['method']=='still')
    batch=statistics.median(r['render_seconds'] for r in results if r['method']=='batch')
    return dict(state='local_qualification_only',stage=str(stage),start=start,end=end,runs=results,
        still_median_seconds=still,batch_median_seconds=batch,render_time_reduction=1-batch/still,
        exact_pixels=matches,qualified_for_sample=matches and batch<still,
        limitations=['Reloaded stage per trial; OS and GPU caches may remain warm',
                     'Sample only; qualify other shots, simulations and complete cost separately',
                     'No changes saved and no final-delivery approval'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path); p.add_argument('start',type=int); p.add_argument('end',type=int)
    p.add_argument('--repeats',type=int,default=2)
    a=p.parse_args(); print(json.dumps(qualify(a.stage,a.start,a.end,a.repeats),indent=2))


if __name__=='__main__': main()
