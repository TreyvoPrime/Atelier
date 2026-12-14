"""Prepare a portrait review board from a trusted, already-animated local stage."""
import argparse
import json
from pathlib import Path
import shutil
from time import perf_counter
from studio.direction import validate, shot_ranges
from studio.production_format import VERTICAL, VERTICAL_PRESETS, check_panels
from studio.reserve_intake import verify, sha
from studio.world import fingerprint


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(value, f, indent=2, allow_nan=False)


def prepare(stage_path, expected, plan, root, manifest, out, execute=False):
    validate(plan)
    if plan.get('format') != VERTICAL:
        raise ValueError('This bridge requires vertical-30')
    start = perf_counter()
    stage_path = Path(stage_path).resolve(strict=True)
    if sha(stage_path) != expected:
        raise ValueError('Stage hash mismatch')
    root = Path(root).resolve(strict=True)
    intake = verify(root, manifest, plan)
    ranges = list(shot_ranges(plan))
    if ranges[-1][2] > 7200:
        raise ValueError('Split longer episodes into reviewed segments')
    if len(ranges) > 80:
        raise ValueError('Split large boards into reviewed segments')
    if len({s.get('camera_object') for s, _, _ in ranges}) != len(ranges) or any(not isinstance(s.get('camera_object'), str) or not s['camera_object'] for s, _, _ in ranges):
        raise ValueError('Each shot needs a distinct existing camera_object')
    if not execute:
        return {'status':'preflight_only','frames':ranges[-1][2],'shots':len(ranges),
                'seconds_at_30fps':ranges[-1][2]/30,'assets':intake['asset_count'],
                'board_renders':len(ranges),'paid_api_calls':0,'stage_loaded':False}
    import bpy
    from PIL import Image, ImageDraw
    from production.accelerator_v3 import check_stage, external_files
    from studio.inspector import inspect_stage
    from studio.execution import record_board
    out = Path(out).resolve()
    if out.exists():
        raise FileExistsError(out)
    bpy.ops.wm.open_mainfile(filepath=str(stage_path), use_scripts=False, load_ui=False)
    scene = bpy.context.scene
    check_stage(scene, bpy)
    external_files(bpy, ())
    r = scene.render
    if (r.fps != 30 or r.fps_base != 1 or r.pixel_aspect_x != r.pixel_aspect_y or
        r.resolution_x*16 != r.resolution_y*9 or scene.frame_start != 1 or scene.frame_end != ranges[-1][2]):
        raise ValueError('Prepared stage must already match 9:16, 30 fps and exact shot timeline')
    if scene.eevee.taa_render_samples > VERTICAL_PRESETS['vertical-1080p'][2]:
        raise ValueError('Stage sample count exceeds current portrait delivery preset; qualify separately')
    camera_map = {}
    for shot, a, b in ranges:
        cam = scene.objects.get(shot['camera_object'])
        if cam is None or cam.type != 'CAMERA':
            raise ValueError('Missing camera: '+shot['camera_object'])
        camera_map[shot['id']] = cam
    expected_markers = [(a, camera_map[s['id']].name) for s, a, _ in ranges]
    existing = sorted((m.frame, m.camera.name) for m in scene.timeline_markers if m.camera)
    if existing and existing != expected_markers:
        raise ValueError('Existing camera cuts differ from plan')
    # Bind the prepared cameras; no new motion or material conversion.
    for cam in scene.objects:
        if cam.type == 'CAMERA' and 'shot_id' in cam:
            del cam['shot_id']
    for shot, a, b in ranges:
        cam = camera_map[shot['id']]
        cam['shot_id'] = shot['id']
        if not existing:
            scene.timeline_markers.new(shot['id'], frame=a).camera = cam
    scene['director_version'] = 2
    scene['director_plan'] = json.dumps(plan, sort_keys=True)
    scene['plan_revision'] = fingerprint(plan)
    scene.frame_set(1)
    scene.camera = camera_map[ranges[0][0]['id']]
    out.mkdir(parents=True, exist_ok=False)
    audio = out/'audio'; audio.mkdir()
    for cue in plan.get('audio', []):
        rec = intake['assets'][cue['asset_id']]
        target = audio/cue['file']
        if target.exists():
            if sha(target) != rec['sha256']:
                raise ValueError('Two different recordings share a cue filename')
        else:
            shutil.copyfile(root/rec['path'], target)
            if sha(target) != rec['sha256']:
                raise ValueError('Copied audio digest mismatch')
    write(out/'plan.json', plan)
    write(out/'intake.json', {'manifest':manifest,'source_stage_sha256':expected})
    # The working stage and representative panels use the same portrait ratio
    # and the final preset's full sampling. Panel size is reduced only for review.
    r.resolution_x, r.resolution_y = 1080, 1920
    r.resolution_percentage = 100
    r.image_settings.file_format = 'PNG'
    r.use_file_extension = True
    scene.eevee.taa_render_samples = 32
    if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(out/'stage.blend'), compress=True, copy=True, relative_remap=True):
        raise RuntimeError('Stage copy failed')
    r.resolution_x, r.resolution_y = 540, 960
    panels=[]; paths=[]
    sheet=Image.new('RGB',(540*3,(960+32)*((len(ranges)+2)//3)), '#17191f')
    draw=ImageDraw.Draw(sheet)
    for i,(shot,a,b) in enumerate(ranges):
        frame=(a+b)//2
        scene.frame_set(frame); scene.camera=camera_map[shot['id']]
        p=out/(shot['id']+'.png'); r.filepath=str(p)
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError('Board render failed')
        with Image.open(p) as im:
            if im.size!=(540,960): raise ValueError('Unexpected board raster')
            sheet.paste(im,((i%3)*540,(i//3)*992))
        draw.text(((i%3)*540+8,(i//3)*992+965),shot['id']+' / frame '+str(frame),fill='white')
        paths.append(p); panels.append({'shot':shot['id'],'frame':frame})
    sheet.save(out/'board.jpg', quality=90)
    check_panels(out,plan,'vertical-1080p')
    write(out/'audit.json',{'panels':panels,'continuity':validate(plan),'source_stage_sha256':expected})
    inspection=inspect_stage(scene, paths, quality='final')
    write(out/'inspection.json',inspection)
    if sha(stage_path)!=expected or verify(root,manifest,plan)!=intake:
        raise ValueError('Source changed during board preparation')
    record_board(out,plan,inspection,False)
    return {'status':'board_review_required','technical_passed':inspection['passed'],
            'frames':ranges[-1][2],'board_renders':len(paths),'seconds':perf_counter()-start,
            'paid_api_calls':0,'delivery_approved':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path); p.add_argument('--expected',required=True)
    p.add_argument('--plan',type=Path,required=True); p.add_argument('--root',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True); p.add_argument('--out',type=Path,required=True)
    p.add_argument('--execute',action='store_true')
    a=p.parse_args()
    print(json.dumps(prepare(a.stage,a.expected.lower(),read(a.plan),a.root,read(a.manifest),a.out,a.execute),indent=2))


if __name__=='__main__': main()
