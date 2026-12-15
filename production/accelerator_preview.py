"""Budgeted, explicitly non-delivery render from an existing local Blender stage."""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path


def exposure_plan(start, end, cuts, step, mandatory=()):
    if type(step) is not int or not 1 <= step <= 12 or not 1 <= end-start+1 <= 7200:
        raise ValueError('Invalid frame range or exposure step')
    if any(type(f) is not int or not start <= f <= end for f in [*cuts, *mandatory]):
        raise ValueError('Cut or mandatory frame outside timeline')
    boundaries = sorted({start, *cuts}) + [end+1]
    samples = set(mandatory)
    for a, b in zip(boundaries, boundaries[1:]):
        samples.update(range(a, b, step))
        samples.add(b-1)
    mapping = []
    for f in range(start, end+1):
        if f in samples:
            current = f
        mapping.append(current)
    return sorted(samples), mapping


def encode_preview(source, mapping, fps, target, audio=None):
    with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
        seq = Path(scratch)
        for i, f in enumerate(mapping):
            a, b = source / f'{f:06}.png', seq / f'{i:06}.png'
            try:
                os.link(a, b)
            except OSError:
                shutil.copyfile(a, b)
        cmd = ['ffmpeg','-v','error','-n','-framerate',str(fps),'-i',str(seq/'%06d.png')]
        if audio is not None:
            cmd += ['-i',str(audio),'-map','0:v:0','-map','1:a:0','-af','apad','-c:a','aac']
        cmd += ['-frames:v',str(len(mapping)),'-t',str(len(mapping)/fps),'-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2',str(target)]
        subprocess.run(cmd,check=True)
    info = json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(target)]))
    video = next(s for s in info['streams'] if s['codec_type']=='video')
    if int(video['nb_read_frames']) != len(mapping):
        raise ValueError('Preview frame count mismatch')
    if audio is not None and not any(s['codec_type']=='audio' for s in info['streams']):
        raise ValueError('Preview audio missing')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path); p.add_argument('output',type=Path)
    p.add_argument('--step',type=int,default=4); p.add_argument('--scale',type=int,default=50)
    p.add_argument('--must-render',type=int,action='append',default=[])
    p.add_argument('--audio',type=Path); p.add_argument('--max-renders',type=int)
    p.add_argument('--execute',action='store_true')
    a = p.parse_args()
    if not 10 <= a.scale <= 100 or a.output.exists():
        p.error('Scale must be 10..100 and output must not exist')
    if a.audio is not None and not a.audio.is_file():
        p.error('Audio must be an existing local mix')
    import bpy
    from PIL import Image
    begin = time.monotonic()
    bpy.ops.wm.open_mainfile(filepath=str(a.stage.resolve()),use_scripts=False)
    scene = bpy.context.scene
    start,end = scene.frame_start,scene.frame_end
    fps = scene.render.fps / scene.render.fps_base
    if not 1 <= fps <= 120:
        raise ValueError('Unsupported frame rate')
    cameras = sorted((m.frame,m.camera) for m in scene.timeline_markers if m.camera and start <= m.frame <= end)
    if len({f for f,c in cameras}) != len(cameras):
        raise ValueError('Ambiguous camera cut')
    if 'director_plan' in scene:
        from studio.direction import shot_camera
        plan = json.loads(scene['director_plan']); pos = start; cameras = []
        for shot in plan['shots']:
            cameras.append((pos,shot_camera(scene,shot['id'])))
            pos += round(shot['seconds']*fps)
        if pos != end+1:
            raise ValueError('Director plan does not cover stage timeline')
    samples,mapping = exposure_plan(start,end,[f for f,c in cameras],a.step,a.must_render)
    record = dict(state='unapproved_sparse_review',source=str(a.stage.resolve()),fps=fps,
                  output_frames=len(mapping),source_frames=len(samples),scale_percent=a.scale,
                  exposure_step=a.step,render_call_reduction=1-len(samples)/len(mapping),
                  sample_frames=samples,exposure_map=mapping,paid_api_calls=0,
                  limitations=['Held frames and reduced resolution; not final delivery or motion approval',
                               'Sparse evaluation may omit simulation or facial motion; use dense final renders'])
    if not a.execute:
        print(json.dumps(record,indent=2)); return
    if a.max_renders is None or len(samples)>a.max_renders:
        p.error('Explicit --max-renders must cover planned render calls')
    target = a.output.resolve(); target.parent.mkdir(parents=True,exist_ok=True)
    scene.render.resolution_percentage=a.scale
    scene.render.image_settings.file_format='PNG'; scene.render.image_settings.compression=8
    camera=scene.camera
    with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
        work=Path(scratch)/'review'; work.mkdir(); frames=work/'frames'; frames.mkdir()
        rendered=0; render_start=time.monotonic()
        for f in samples:
            scene.frame_set(f)
            for cut, cam in cameras:
                if cut<=f: camera=cam
                else: break
            if camera is None: raise ValueError('No active camera')
            scene.camera=camera
            dest=frames/f'{f:06}.png'; scene.render.filepath=str(dest)
            bpy.ops.render.render(write_still=True)
            with Image.open(dest) as im: im.verify()
            rendered+=1
        record['render_seconds']=time.monotonic()-render_start
        encode_preview(frames,mapping,fps,work/'review.mp4',a.audio.resolve() if a.audio else None)
        record.update(actual_render_calls=rendered,total_seconds=time.monotonic()-begin)
        (work/'review.json').write_text(json.dumps(record,indent=2),encoding='utf8')
        if target.exists(): raise FileExistsError(target)
        work.rename(target)
    print(target/'review.mp4')


if __name__=='__main__': main()
