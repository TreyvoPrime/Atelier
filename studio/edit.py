"""Review-bound, resumable shot renders and Blender's editable video sequencer."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from engine.spec import digest
from studio.action_cinema import (
    RAPID_CUT_MAX_SEC,
    RAPID_CUT_MIN_SEC,
    build_transition_descriptor,
    sequence_beat_cuts,
)
from studio.direction import validate, shot_camera
from studio.world import fingerprint
from studio.execution import require_review, require_edit, edit_evidence, write_record

PRESETS = {"portable":(320,180,4), "animatic":(480,270,6), "draft":(768,432,12),
           "720p":(1280,720,16), "1080p":(1920,1080,32)}


EXR_MAGIC = b"\x76\x2f\x31\x01"
REQUIRED_EXR_CHANNELS = ("Combined", "Depth", "Normal", "Albedo", "Emit")


def plan_beat_cuts(plan, *, bpm=128.0, min_sec=RAPID_CUT_MIN_SEC, max_sec=RAPID_CUT_MAX_SEC, loop_match=True):
    """Return a beat-locked copy of plan with 0.4s-1.5s rapid cuts, transition descriptors, and loop seam."""
    fps = int(plan.get("fps", 24))
    seq = sequence_beat_cuts(
        plan.get("shots", []),
        bpm=bpm,
        min_sec=min_sec,
        max_sec=max_sec,
        fps=fps,
        loop_match=loop_match,
    )
    updated = dict(plan)
    updated["shots"] = seq["shots"]
    updated["beat_sync"] = {
        "bpm": seq["bpm"],
        "beat_sec": seq["beat_sec"],
        "total_frames": seq["total_frames"],
        "total_seconds": seq["total_seconds"],
        "loop_seam": seq["loop_seam"],
    }
    return updated


def verify_exr_file(path, required_channels=REQUIRED_EXR_CHANNELS):
    """Verify MultiLayer OpenEXR magic bytes, non-empty payload, and required pass names."""
    exr_path = Path(path)
    if not exr_path.is_file() or exr_path.stat().st_size < 1024:
        raise ValueError(f"Missing or truncated EXR file: {exr_path}")
    with exr_path.open("rb") as fh:
        head = fh.read(65536)
    if not head.startswith(EXR_MAGIC):
        raise ValueError(f"Invalid OpenEXR magic header in {exr_path}")
    missing = [ch for ch in required_channels if ch.encode("ascii") not in head]
    if missing:
        raise ValueError(f"EXR {exr_path.name} missing required passes: {missing}")
    return True


def stamp(folder, plan, mode):
    review = None
    if plan.get("shots"):
        validate(plan)
        review = require_review(folder, plan, mode)
    media = {cue["file"]:digest(folder/"audio"/cue["file"]) for cue in plan.get("audio", [])}
    return fingerprint({"review":review,"audio":media,"stage":digest(folder/"stage.blend"), "plan":plan, "mode":mode,
                        "preset":PRESETS[mode]})


def render(folder, mode, approval, selected=None, frames=None, export_exr=False):
    from PIL import Image
    import bpy

    plan = json.loads((folder/"plan.json").read_text())
    validate(plan)
    expected = stamp(folder, plan, mode)
    if expected != approval:
        raise ValueError("Review this exact board and stage before rendering")
    bpy.ops.wm.open_mainfile(filepath=str(folder/"stage.blend"), use_scripts=False)
    scene = bpy.context.scene
    if scene["plan_revision"] != fingerprint(plan):
        raise ValueError("Rebuild storyboard after editing the plan")
    if selected and selected not in [s["id"] for s in plan["shots"]]:
        raise ValueError("Unknown shot")
    width,height,samples = PRESETS[mode]
    scene.render.resolution_x, scene.render.resolution_y = width,height
    scene.render.resolution_percentage = 100
    scene.eevee.taa_render_samples = samples
    scene.render.image_settings.file_format = "PNG"
    fps = plan["fps"]
    out = folder/mode/expected
    out.mkdir(parents=True,exist_ok=True)
    offset = 1
    for shot in plan["shots"]:
        count = round(shot["seconds"]*fps)
        key = shot["id"]
        if not selected or selected == key:
            cache = out/key
            cache.mkdir(exist_ok=True)
            indices = list(range(count)) if frames is None else frames
            if any(i<0 or i>=count for i in indices):
                raise ValueError(f"Frame outside {key}")
            missing = []
            for i in indices:
                path = cache/f"{i:05}.png"
                if path.exists():
                    try:
                        with Image.open(path) as im:
                            size = im.size
                            im.verify()
                        if size == (width,height):
                            continue
                    except (OSError, SyntaxError):
                        pass
                missing.append((i,path))
            estimate = width*height*4*len(missing)
            if shutil.disk_usage(out).free < estimate+256*1024**2:
                raise OSError(f"Allow {estimate} bytes for frames plus 256 MiB reserve")
            exr_dir = out / key / "exr"
            if export_exr:
                from engine.render import configure_exr_passes
                exr_dir.mkdir(exist_ok=True)
                configure_exr_passes(scene, exr_dir)
            print(key, len(missing), "uncached frames", flush=True)
            with TemporaryDirectory(dir=out) as tmp:
                for i, path in missing:
                    scene.frame_set(offset+i)
                    scene.camera = shot_camera(scene, key)
                    temp = Path(tmp)/path.name
                    scene.render.filepath = str(temp)
                    bpy.ops.render.render(write_still=True)
                    with Image.open(temp) as im:
                        if im.size != (width, height):
                            raise ValueError(f"Unexpected render dimensions for {key} frame {i}")
                        im.verify()
                    if export_exr:
                        verify_exr_file(exr_dir / f"{offset + i:04d}.exr")
                    temp.replace(path)
                if frames is None:
                    clip = Path(tmp)/"clip.mp4"
                    subprocess.run(["ffmpeg","-v","error","-framerate",str(fps),"-i",str(cache/"%05d.png"),
                                    "-frames:v",str(count),"-c:v","libx264","-pix_fmt","yuv420p",
                                    "-crf","17",str(clip)],check=True)
                    clip.replace(out/f"{key}.mp4")
        offset += count
    if not selected and frames is None:
        timeline(out, plan, width, height)
        write_record(out/"render.json", dict(approval=expected, files=edit_evidence(out, plan)))
    return out


def export_cut(out):
    import bpy
    folder = out.parents[1]
    if (folder/"plan.json").is_file():
        plan = json.loads((folder/"plan.json").read_text())
        if out.name != stamp(folder, plan, out.parent.name):
            raise ValueError("Export requires the current reviewed production revision")
        require_edit(out, plan, out.name)
    target = out/"cut.mp4"
    if target.exists():
        raise FileExistsError(target)
    bpy.ops.wm.open_mainfile(filepath=str(out/"edit.blend"),use_scripts=False)
    with TemporaryDirectory(dir=out) as tmp:
        movie = Path(tmp)/"cut.mp4"
        bpy.context.scene.render.filepath = str(movie)
        bpy.ops.render.render(animation=True)
        from fractions import Fraction
        scene = bpy.context.scene
        streams = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(movie)
        ], timeout=30))["streams"]
        video = next((stream for stream in streams if stream["codec_type"] == "video"), None)
        if not video or int(video.get("nb_frames", 0)) != scene.frame_end-scene.frame_start+1:
            raise ValueError("Export frame count mismatch")
        if (video["width"], video["height"]) != (scene.render.resolution_x, scene.render.resolution_y):
            raise ValueError("Export resolution mismatch")
        if Fraction(video["avg_frame_rate"]) != scene.render.fps:
            raise ValueError("Export frame rate mismatch")
        if scene.render.ffmpeg.audio_codec != "NONE" and not any(s["codec_type"] == "audio" for s in streams):
            raise ValueError("Export missing audio")
        movie.replace(target)
    return target


def timeline(out, plan, width, height):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stage = bpy.context.scene
    stage.render.resolution_x, stage.render.resolution_y = width,height
    stage.render.resolution_percentage = 100
    stage.render.fps = plan["fps"]
    stage.view_settings.view_transform = "Standard"
    strips = stage.sequence_editor_create().strips
    cursor = 1
    starts = {}
    wave3_transitions = []
    fx_base_channel = len(plan["shots"]) + len(plan.get("audio", [])) + 2
    for i,shot in enumerate(plan["shots"]):
        key = shot["id"]
        count = round(shot["seconds"]*plan["fps"])
        transition = shot["transition"]
        handle = min(count//3, max(1,plan["fps"]//3))
        if i and transition == "dissolve":
            cursor -= min(handle, previous_count//3)
        strip = strips.new_movie(key,str(out/f"{key}.mp4"),channel=i+1,frame_start=cursor)
        if strip.frame_duration != count:
            raise ValueError(f"Duration mismatch: {key}")
        if transition in ("fade","dissolve"):
            strip.blend_type = "ALPHA_OVER"
            strip.blend_alpha = 0
            strip.keyframe_insert("blend_alpha",frame=cursor)
            strip.blend_alpha = 1
            strip.keyframe_insert("blend_alpha",frame=cursor+handle)
        elif transition in ("whip_blur", "crimson_flash"):
            desc = shot.get("transition_descriptor") or build_transition_descriptor(
                transition,
                duration_frames=shot.get("transition_frames", 2),
                direction="right" if i % 2 else "left",
            )
            dur_f = max(1, min(2, int(desc.get("duration_frames", 2))))
            if hasattr(strips, "new_effect"):
                if transition == "whip_blur":
                    fx = strips.new_effect(
                        f"{key}_whip_blur",
                        "GAUSSIAN_BLUR",
                        channel=fx_base_channel + i,
                        frame_start=cursor,
                        frame_end=cursor + dur_f,
                        seq1=strip,
                    )
                    fx.size_x = desc.get("blur_px", 48.0)
                    fx.size_y = 0.0
                    fx.keyframe_insert("size_x", frame=cursor)
                    fx.size_x = 0.0
                    fx.keyframe_insert("size_x", frame=cursor + dur_f)
                else:
                    fx = strips.new_effect(
                        f"{key}_crimson_flash",
                        "COLOR",
                        channel=fx_base_channel + i,
                        frame_start=cursor,
                        frame_end=cursor + dur_f,
                    )
                    fx.color = tuple(desc.get("color", (0.88, 0.08, 0.18, 1.0))[:3])
                    fx.blend_type = "ADD"
                    fx.blend_alpha = float(desc.get("peak_alpha", 0.85))
                    fx.keyframe_insert("blend_alpha", frame=cursor)
                    fx.blend_alpha = 0.0
                    fx.keyframe_insert("blend_alpha", frame=cursor + dur_f)
            wave3_transitions.append({
                "shot_id": key,
                "frame_start": cursor,
                "frame_end": cursor + dur_f,
                "descriptor": desc,
            })
        starts[key] = cursor
        stage.timeline_markers.new(key,frame=cursor)
        cursor += count
        previous_count = count
    stage.frame_end = cursor-1
    if wave3_transitions:
        stage["wave3_transitions"] = json.dumps(wave3_transitions)
    for i, cue in enumerate(plan.get("audio", [])):
        start = starts[cue["shot"]] + round(cue.get("offset",0)*plan["fps"])
        source = (out.parents[1]/"audio"/cue["file"]).resolve()
        if not source.is_relative_to((out.parents[1]/"audio").resolve()):
            raise ValueError("Audio must stay within the review folder")
        if not 1 <= start <= stage.frame_end:
            raise ValueError("Cue starts outside the cut")
        sound = strips.new_sound(source.stem, str(source), channel=len(plan["shots"])+i+1, frame_start=start)
        sound.volume = cue.get("gain",1)
        sound.pan = cue.get("pan",0)
        sound.frame_final_end = min(sound.frame_final_end, stage.frame_end+1)
    if plan.get("audio"):
        stage.render.ffmpeg.audio_codec = "AAC"
    stage.render.image_settings.file_format = "FFMPEG"
    stage.render.ffmpeg.format = "MPEG4"
    stage.render.ffmpeg.codec = "H264"
    stage.render.filepath = "//cut.mp4"
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"edit.blend"),compress=True,relative_remap=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("--mode",choices=PRESETS,default="animatic")
    parser.add_argument("--approved")
    parser.add_argument("--export",action="store_true")
    parser.add_argument("--shot")
    parser.add_argument("--frames",type=int,nargs="+")
    parser.add_argument("--exr",action="store_true")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if args.export:
        plan = json.loads((folder/"plan.json").read_text())
        validate(plan)
        if args.approved != stamp(folder,plan,args.mode) or args.shot or args.frames:
            parser.error("Export requires an approved complete edit")
        out = folder/args.mode/args.approved
        print(export_cut(out))
    elif args.approved:
        print(render(folder,args.mode,args.approved,args.shot,args.frames,export_exr=args.exr))
    else:
        plan = json.loads((folder/"plan.json").read_text())
        validate(plan)
        print(stamp(folder,plan,args.mode))
