"""Opt-in cold native shot rendering; qualify before running, preserve review gates."""
import argparse
import json
from pathlib import Path
import platform
import shutil
from tempfile import TemporaryDirectory
from time import perf_counter
from studio.accelerator_v7 import decide


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path,value):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf8') as f: json.dump(value,f,indent=2,allow_nan=False)


def prepare(folder,mode,approved,shot,runtime,dependencies):
    import bpy
    from PIL import __version__ as pillow
    from studio.edit import PRESETS,stamp
    from studio.direction import validate,shot_camera
    from studio.world import fingerprint
    from studio.accelerator_v3 import file_hash,layout
    from production.accelerator_v3 import check_stage,external_files
    folder=Path(folder).resolve(strict=True); plan=read(folder/'plan.json'); validate(plan)
    if not runtime.strip() or stamp(folder,plan,mode)!=approved:
        raise ValueError('Exact approved board and explicit local runtime required')
    name,start,count=next((x for x in layout(plan) if x[0]==shot), (None,0,0))
    if name is None: raise ValueError('Unknown shot')
    stage=folder/'stage.blend'; sha=file_hash(stage)
    bpy.ops.wm.open_mainfile(filepath=str(stage),use_scripts=False,load_ui=False)
    scene=bpy.context.scene; check_stage(scene,bpy)
    if len(bpy.data.scenes)!=1 or scene['plan_revision']!=fingerprint(plan) or not scene.frame_start<=start<=start+count-1<=scene.frame_end:
        raise ValueError('Use a single reviewed stage with matching timeline')
    if any(m.camera and start<m.frame<start+count for m in scene.timeline_markers):
        raise ValueError('Camera cut inside shot')
    deps=external_files(bpy,dependencies)
    width,height,samples=PRESETS[mode]; r=scene.render
    r.resolution_x=width; r.resolution_y=height; r.resolution_percentage=100
    scene.eevee.taa_render_samples=samples; r.image_settings.file_format='PNG'
    r.use_file_extension=True; r.use_overwrite=True
    if scene.render.fps!=plan['fps'] or scene.render.fps_base!=1:
        raise ValueError('Stage cadence mismatch')
    scene.frame_set(start); scene.camera=shot_camera(scene,name)
    root=Path(__file__).resolve().parents[1]
    paths=('production/accelerator_v7.py','studio/accelerator_v7.py','production/accelerator_v3.py','studio/accelerator_v3.py','studio/edit.py','studio/direction.py','studio/world.py','studio/execution.py','studio/production_format.py')
    pin={'folder':str(folder),'stage':sha,'plan':file_hash(folder/'plan.json'),'approval':approved,'mode':mode,'shot':shot,'start':start,'count':count,'fps':plan['fps'],
         'preset':[width,height,samples],'original_compression':r.image_settings.compression,'dependencies':deps,'runtime':runtime,'platform':platform.platform(),
         'blender':bpy.app.version_string,'build':str(bpy.app.build_hash),'pillow':pillow,'code':{p:file_hash(root/p) for p in paths}}
    return scene,pin


def render_range(scene,pin,root,start,count,batch):
    import bpy
    from studio.accelerator_v3 import png_signature
    root=Path(root); root.mkdir(parents=True,exist_ok=False)
    size=pin['preset'][:2]; r=scene.render; camera=scene.camera
    if shutil.disk_usage(root).free < size[0]*size[1]*8*count+256*1024**2:
        raise OSError('Allow lossless PNG scratch space plus reserve')
    begin=perf_counter()
    if batch:
        r.image_settings.compression=0; scene.frame_start=start; scene.frame_end=start+count-1; scene.frame_step=1
        r.filepath=str(root/'frame_'); scene.frame_set(start); scene.camera=camera
        if 'FINISHED' not in bpy.ops.render.render(animation=True): raise RuntimeError('Batch render failed')
    else:
        for f in range(start,start+count):
            scene.frame_set(f); scene.camera=camera; r.filepath=str(root/f'frame_{f:04}.png')
            if 'FINISHED' not in bpy.ops.render.render(write_still=True): raise RuntimeError('Still render failed')
    paths=[root/f'frame_{f:04}.png' for f in range(start,start+count)]
    if set(root.glob('*.png'))!=set(paths): raise ValueError('Unexpected rendered frame set')
    pixels=[png_signature(p,size) for p in paths]
    return paths,pixels,perf_counter()-begin


def qualify(folder,mode,approved,shot,runtime,dependencies,sample,repeats,output):
    from studio.accelerator_v3 import digest
    if type(sample) is not int or not 2<=sample<=12 or type(repeats) is not int or not 2<=repeats<=3:
        raise ValueError('Choose 2..12 sample frames and 2..3 paired trials')
    if Path(output).exists(): raise FileExistsError(output)
    begin=perf_counter(); pin=None; trials=[]
    for i in range(repeats):
        trial={}
        for method in (('still','batch') if i%2==0 else ('batch','still')):
            scene,current=prepare(folder,mode,approved,shot,runtime,dependencies)
            if pin is None: pin=current
            if current!=pin or sample>pin['count']: raise ValueError('Changed inputs or sample exceeds shot')
            with TemporaryDirectory() as tmp:
                _,pixels,seconds=render_range(scene,pin,Path(tmp)/'sample',pin['start'],sample,method=='batch')
            trial[method+'_pixels']=pixels; trial[method+'_seconds']=seconds
        trials.append(trial)
    _,current=prepare(folder,mode,approved,shot,runtime,dependencies)
    if current!=pin: raise ValueError('Inputs changed during qualification')
    gate=decide(trials,pin['count']); elapsed=perf_counter()-begin
    if gate.get('eligible') and gate['projected_render_seconds_saved']<=elapsed:
        gate['eligible']=False; gate['reason']='qualification_wall_cost_exceeds_projection'
    record={'state':'native_sample_review','identity':pin,'trials':trials,'gate':gate,'wall_seconds':elapsed,'delivery_approved':False,'paid_api_calls':0}
    record['digest']=digest(record); write(output,record); return record


def run(folder,report,expected,output,max_frames):
    from studio.accelerator_v3 import digest,file_hash
    from production.accelerator_v3 import encode,verify_clip
    record=read(report); body={k:v for k,v in record.items() if k!='digest'}
    if record['digest']!=expected or digest(body)!=expected or record['state']!='native_sample_review' or not record['gate']['eligible']:
        raise ValueError('Exact eligible native qualification required; otherwise use V3')
    pin=record['identity']; gate=decide(record['trials'],pin['count'])
    if not gate['eligible'] or gate['projected_render_seconds_saved']<=record['wall_seconds']:
        raise ValueError('Qualification did not justify its overhead')
    if type(max_frames) is not int or not pin['count']<=max_frames<=7200:
        raise ValueError('Explicit shot frame budget required')
    params=(folder,pin['mode'],pin['approval'],pin['shot'],pin['runtime'],list(pin['dependencies']))
    scene,current=prepare(*params)
    if current!=pin: raise ValueError('Stage/runtime/approval changed; requalify')
    output=Path(output).resolve(); output.mkdir(parents=True,exist_ok=False); begin=perf_counter()
    paths,pixels,seconds=render_range(scene,pin,output/'frames',pin['start'],pin['count'],True)
    ref=record['trials'][0]['still_pixels']
    if pixels[:len(ref)]!=ref: raise ValueError('Full batch sample mismatch; reject candidate, use V3')
    clip=output/'shot.mp4'; t=perf_counter(); encode(paths,clip,pin['fps']); verify_clip(clip,pin['count'],pin['fps'],pin['preset'][:2]); encode_seconds=perf_counter()-t
    _,current=prepare(*params)
    if current!=pin: raise ValueError('Inputs changed during render; reject candidate')
    result={'state':'full_shot_review_candidate','qualification':expected,'identity':pin,'frames':[{'frame':pin['start']+i,'pixels':p,'sha256':file_hash(paths[i])} for i,p in enumerate(pixels)],
            'clip_sha256':file_hash(clip),'render_seconds':seconds,'encode_seconds':encode_seconds,'wall_seconds':perf_counter()-begin,'sample_exact':True,'delivery_approved':False,'paid_api_calls':0}
    write(output/'receipt.json',result); return result


def compare_boards(a,b):
    from studio.accelerator_v3 import png_signature
    from PIL import Image
    a=Path(a); b=Path(b); plan=read(a/'plan.json')
    if plan!=read(b/'plan.json'): raise ValueError('Compare identical plans')
    rows=[]
    for s in plan['shots']:
        filename=s['id']+'.png'
        with Image.open(a/filename) as im: size=im.size
        rows.append({'shot':s['id'],'exact_pixels':png_signature(a/filename,size)==png_signature(b/filename,size)})
    return {'state':'board_comparison_only','shots':rows,'exact_board_pixels':bool(rows) and all(r['exact_pixels'] for r in rows),'delivery_approved':False}


def main():
    p=argparse.ArgumentParser(description=__doc__); s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('qualify'); a.add_argument('folder'); a.add_argument('--mode',required=True); a.add_argument('--approved',required=True); a.add_argument('--shot',required=True); a.add_argument('--runtime',required=True); a.add_argument('--dependency',action='append',default=[]); a.add_argument('--sample',type=int,default=3); a.add_argument('--repeats',type=int,default=2); a.add_argument('--out',required=True)
    a=s.add_parser('run'); a.add_argument('folder'); a.add_argument('--report',required=True); a.add_argument('--expected',required=True); a.add_argument('--out',required=True); a.add_argument('--max-frames',type=int,required=True)
    a=s.add_parser('compare-boards'); a.add_argument('baseline'); a.add_argument('candidate'); a.add_argument('--out',required=True)
    x=p.parse_args()
    if x.cmd=='qualify': result=qualify(x.folder,x.mode,x.approved,x.shot,x.runtime,x.dependency,x.sample,x.repeats,x.out)
    elif x.cmd=='run': result=run(x.folder,x.report,x.expected,x.out,x.max_frames)
    else:
        result=compare_boards(x.baseline,x.candidate); write(x.out,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('frames','trials','identity')},indent=2))


if __name__=='__main__': main()
