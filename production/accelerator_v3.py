"""Approved-stage, full-quality resumable shot rendering, not delivery export."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
from time import perf_counter
from studio.accelerator_v3 import Cache,digest,file_hash,layout,missing_frames,run_job,compare


ENCODER_ARGS=['-c:v','libx264','-preset','medium','-pix_fmt','yuv420p','-crf','17']


def encoder_identity():
    binaries={}
    for name in ('ffmpeg','ffprobe'):
        p=shutil.which(name)
        if not p: raise RuntimeError(name+' required')
        binaries[name]={'sha256':file_hash(p),'version':subprocess.check_output([p,'-version'],text=True).splitlines()[0]}
    return {'binaries':binaries,'args':ENCODER_ARGS,'host':platform.platform()}


def encode(paths,target,fps):
    if shutil.disk_usage(target.parent).free < sum(p.stat().st_size for p in paths)+256*1024**2:
        raise OSError('Insufficient scratch/encode disk space')
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        root=Path(temp)
        for i,src in enumerate(paths):
            dst=root/f'{i:06}.png'
            try: os.link(src,dst)
            except OSError: shutil.copyfile(src,dst)
        subprocess.run(['ffmpeg','-v','error','-xerror','-n','-framerate',str(fps),'-i',str(root/'%06d.png'),
                        '-frames:v',str(len(paths)),*ENCODER_ARGS,str(target)],check=True)


def verify_clip(path,count,fps,size):
    data=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',str(path)],text=True))
    streams=data['streams']
    if len(streams)!=1 or streams[0]['codec_type']!='video': raise ValueError('Expected one silent shot stream')
    s=streams[0]
    if (s['codec_name']!='h264' or (s['width'],s['height'])!=tuple(size) or int(s['nb_read_frames'])!=count
            or Fraction(s['avg_frame_rate'])!=fps or Fraction(s['r_frame_rate'])!=fps):
        raise ValueError('Encoded shot raster, frame count, or cadence mismatch')
    return {'size':list(size),'frames':count,'fps':fps,'codec':'h264'}


def external_files(bpy,dependencies):
    declared={str(Path(p).resolve(strict=True)) for p in dependencies}
    if bpy.data.libraries or bpy.data.cache_files or bpy.data.movieclips:
        raise ValueError('Linked libraries, cache files and movie clips require separate qualification')
    if any(im.source in ('MOVIE','SEQUENCE','TILED') for im in bpy.data.images):
        raise ValueError('Dynamic/tiled image sources not supported')
    found={str(Path(p).resolve()) for p in bpy.utils.blend_paths(absolute=True,packed=False,local=False) if p}
    if found-declared: raise ValueError('Unpinned Blender paths: '+repr(sorted(found-declared)))
    return {p:file_hash(p) for p in sorted(declared)}


def check_stage(scene,bpy):
    if scene.render.engine!='BLENDER_EEVEE_NEXT' or scene.render.use_border or scene.render.use_multiview:
        raise ValueError('V3 first slice supports nonborder single-view EEVEE only')
    if scene.sequence_editor and len(scene.sequence_editor.strips): raise ValueError('Use the shot stage, not an edit stage')
    if scene.render.image_settings.color_depth!='8' or scene.render.image_settings.color_mode not in ('RGB','RGBA'):
        raise ValueError('Expected existing 8-bit RGB/RGBA output')
    if scene.rigidbody_world: raise ValueError('Rigid body evaluation requires separate qualification')
    if any(o.particle_systems or any(m.type in ('CLOTH','FLUID','SOFT_BODY','DYNAMIC_PAINT','PARTICLE_SYSTEM','NODES','OCEAN','MESH_CACHE','MESH_SEQUENCE_CACHE') for m in o.modifiers) for o in scene.objects):
        raise ValueError('Stateful or procedural modifiers require separate qualification')
    if any(n.type=='OUTPUT_FILE' for s in bpy.data.scenes if s.node_tree for n in s.node_tree.nodes):
        raise ValueError('Compositor file-output nodes are unsupported')
    if any(getattr(o,'type',None)=='VOLUME' for o in scene.objects): raise ValueError('External volume evaluation requires separate qualification')


def write_new(path,data):
    with Path(path).open('x',encoding='utf8') as f: json.dump(data,f,indent=2,allow_nan=False)


def native(folder,mode,approval,cache_root,report,runtime,dependencies=(),*,execute=False,max_renders=None,compression=None):
    import bpy
    from studio.edit import PRESETS,stamp
    from studio.direction import validate,shot_camera
    from studio.world import fingerprint
    start=perf_counter(); folder=Path(folder).resolve(); report=Path(report).resolve()
    if report.exists() or not runtime.strip(): raise ValueError('New report and explicit host/GPU/driver runtime label required')
    plan_path=folder/'plan.json'; plan_hash=file_hash(plan_path)
    plan=json.loads(plan_path.read_text(encoding='utf8')); validate(plan)
    if approval!=stamp(folder,plan,mode): raise ValueError('Exact existing board approval required')
    stage=folder/'stage.blend'; stage_hash=file_hash(stage)
    shots=layout(plan); fps=plan['fps']; size=PRESETS[mode][:2]
    if compression is not None and not 0<=compression<=100: raise ValueError('Invalid lossless PNG compression')
    bpy.ops.wm.open_mainfile(filepath=str(stage),use_scripts=False,load_ui=False)
    scene=bpy.context.scene
    if scene['plan_revision']!=fingerprint(plan): raise ValueError('Rebuild the storyboard')
    check_stage(scene,bpy); dep_hashes=external_files(bpy,dependencies)
    scene.render.resolution_x,scene.render.resolution_y=size; scene.render.resolution_percentage=100
    scene.eevee.taa_render_samples=PRESETS[mode][2]
    scene.render.image_settings.file_format='PNG'; scene.render.use_file_extension=True
    if compression is not None: scene.render.image_settings.compression=compression
    if not scene.frame_start<=1 or scene.frame_end<sum(s[2] for s in shots): raise ValueError('Shot ranges outside stage')
    root=Path(__file__).resolve().parents[1]
    code={p:file_hash(root/p) for p in ('studio/accelerator_v3.py','production/accelerator_v3.py','studio/edit.py','studio/direction.py','studio/execution.py','studio/world.py','studio/production_format.py')}
    from PIL import __version__ as pillow_version
    identity={'stage':stage_hash,'approval':approval,'mode':mode,'preset':list(PRESETS[mode]),'plan':plan,
              'compression':scene.render.image_settings.compression,'dependencies':dep_hashes,'code':code,
              'runtime_label':runtime,'blender':bpy.app.version_string,'build':str(bpy.app.build_hash),
              'platform':platform.platform(),'pillow':pillow_version}
    job=digest(identity); encoder=encoder_identity(); cache=Cache(cache_root)
    invalid=cache.root/(job+'.invalid')
    if invalid.exists(): raise ValueError('Job invalidated; quarantine its cache or use a fresh cache root')
    missing=missing_frames(cache,job,shots)
    ready=perf_counter(); result={'state':'plan_only','job':job,'identity':identity,'frames':sum(s[2] for s in shots),
        'missing_frames':missing,'reusable_frames':sum(s[2] for s in shots)-missing,'setup_seconds':ready-start,
        'paid_api_calls':0,'delivery_approved':False}
    def advance(name,f):
        scene.frame_set(f); scene.camera=shot_camera(scene,name)
    def render(name,f,path):
        if shutil.disk_usage(cache.root).free < size[0]*size[1]*8+256*1024**2: raise OSError('Insufficient frame disk space')
        scene.render.filepath=str(path)
        if 'FINISHED' not in bpy.ops.render.render(write_still=True): raise RuntimeError('Frame render failed')
    try:
        if execute:
            result.update(run_job(cache,job,shots,fps=fps,size=size,encoder=encoder,max_renders=max_renders,
                                 render=render,encode=encode,verify_clip=verify_clip,advance=advance))
            result['state']='full_quality_review_candidate'
    finally:
        try:
            unchanged=(file_hash(stage)==stage_hash and file_hash(plan_path)==plan_hash
                       and stamp(folder,plan,mode)==approval and external_files(bpy,dependencies)==dep_hashes)
        except Exception:
            unchanged=False
        if not unchanged:
            invalid.touch()
            raise ValueError('Production input changed or became unverifiable; job invalidated')
    result['wall_seconds']=perf_counter()-start
    report.parent.mkdir(parents=True,exist_ok=True); write_new(report,result)
    return {k:v for k,v in result.items() if k not in ('identity','shots')}


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('run'); a.add_argument('folder',type=Path); a.add_argument('--mode',required=True,choices=('portable','animatic','draft','720p','1080p','vertical-preview','vertical-1080p'))
    a.add_argument('--approved',required=True); a.add_argument('--cache',type=Path,required=True); a.add_argument('--report',type=Path,required=True)
    a.add_argument('--runtime',required=True,help='Local hardware/driver identity; change whenever the environment changes')
    a.add_argument('--dependency',action='append',default=[]); a.add_argument('--compression',type=int)
    a.add_argument('--execute',action='store_true'); a.add_argument('--max-renders',type=int)
    b=sub.add_parser('compare'); b.add_argument('reference',type=Path); b.add_argument('candidate',type=Path)
    x=p.parse_args()
    if x.command=='compare': result=compare(*[json.loads(y.read_text(encoding='utf8')) for y in (x.reference,x.candidate)])
    else: result=native(x.folder,x.mode,x.approved,x.cache,x.report,x.runtime,x.dependency,
                        execute=x.execute,max_renders=x.max_renders,compression=x.compression)
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
