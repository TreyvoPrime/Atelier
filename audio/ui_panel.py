"""Audio Forge Blender 3D Viewport Workspace UI & multi-track synchronized timeline renderer."""
from pathlib import Path

import bpy
import numpy as np
from PIL import Image, ImageDraw

from audio.core import load_pcm


def render_timeline_png(project_spec, output_path, *, width=1100, row_h=82):
    """Render an authentic multi-track workstation timeline PNG with per-clip PCM waveforms & cue markers."""
    tracks = project_spec.data.get("tracks", [])
    clips = project_spec.data.get("clips", [])
    markers = project_spec.data.get("markers", [])
    sr = int(project_spec.data.get("sample_rate", 48000))

    max_s = 2.0
    for c in clips:
        dur = float(c.get("duration_s", 1.0))
        max_s = max(max_s, float(c.get("start_s", 0.0)) + dur + 0.5)

    header_h = 44
    label_w = 150
    total_h = header_h + max(1, len(tracks)) * row_h + 24
    im = Image.new("RGB", (width, total_h), (24, 26, 32))
    draw = ImageDraw.Draw(im)

    timeline_w = width - label_w - 20
    px_per_s = timeline_w / max_s

    # Time ruler ticks
    draw.rectangle([0, 0, width, header_h], fill=(32, 35, 44))
    sec_step = 1.0 if max_s <= 14.0 else 2.0
    t = 0.0
    while t <= max_s:
        x = int(label_w + t * px_per_s)
        draw.line([(x, header_h - 12), (x, total_h)], fill=(45, 49, 60), width=1)
        draw.text((x + 3, 12), f"{t:.1f}s", fill=(195, 204, 220))
        t += sec_step

    track_colors = {
        "dialogue": (84, 198, 152),
        "foley": (235, 178, 90),
        "sfx": (225, 108, 102),
        "ambience": (92, 168, 225),
        "music": (175, 130, 232),
    }

    row_y = {}
    for idx, trk in enumerate(tracks):
        y0 = header_h + idx * row_h
        row_y[trk["id"]] = y0
        bg = (30, 33, 41) if idx % 2 == 0 else (27, 29, 37)
        draw.rectangle([0, y0, width, y0 + row_h - 2], fill=bg)
        draw.rectangle([0, y0, label_w - 4, y0 + row_h - 2], fill=(36, 40, 50))
        col = track_colors.get(trk["id"], (180, 180, 190))
        draw.text((10, y0 + 18), f"{trk['name']}\n{trk.get('gain_db', 0.0):+.1f} dB", fill=col)

    for c in clips:
        tid = c.get("track", "sfx")
        if tid not in row_y:
            continue
        y0 = row_y[tid]
        x0 = int(label_w + float(c.get("start_s", 0.0)) * px_per_s)
        dur = float(c.get("duration_s", 1.0))
        x1 = max(x0 + 8, int(label_w + (float(c.get("start_s", 0.0)) + dur) * px_per_s))
        col = track_colors.get(tid, (180, 180, 190))
        fill_col = (col[0] // 4 + 16, col[1] // 4 + 16, col[2] // 4 + 16)
        draw.rectangle([x0, y0 + 6, x1, y0 + row_h - 8], fill=fill_col, outline=col, width=2)

        # Draw mini waveform inside clip box
        src = Path(c.get("source_file", ""))
        if src.is_file():
            try:
                pcm, _ = load_pcm(src, target_sr=sr, target_channels=2)
                if len(pcm) > 0:
                    mono = 0.5 * (pcm[:, 0] + pcm[:, 1])
                    mid = y0 + row_h // 2
                    cw = max(1, x1 - x0 - 4)
                    for dx in range(cw):
                        i0 = int(dx * len(mono) / cw)
                        i1 = min(len(mono), max(i0 + 1, int((dx + 1) * len(mono) / cw)))
                        pk = float(np.max(np.abs(mono[i0:i1])))
                        hh = int(pk * (row_h * 0.36))
                        draw.line([(x0 + 2 + dx, mid - hh), (x0 + 2 + dx, mid + hh)], fill=col, width=1)
            except Exception:
                pass
        draw.text((x0 + 5, y0 + 8), str(c.get("id", "clip"))[:22], fill=(240, 244, 248))

    for mk in markers:
        mx = int(label_w + float(mk.get("time_s", 0.0)) * px_per_s)
        draw.line([(mx, header_h - 4), (mx, total_h)], fill=(255, 224, 92), width=2)
        draw.text((mx + 3, header_h - 16), str(mk.get("label", ""))[:16], fill=(255, 224, 92))

    target = Path(output_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    im.save(target)
    return target


class AUDIO_PG_Settings(bpy.types.PropertyGroup):
    loudness_profile: bpy.props.EnumProperty(
        name="Loudness Target",
        items=[
            ("online_video", "Online Video (-14 LUFS)", ""),
            ("streaming", "Streaming (-16 LUFS)", ""),
            ("internal_review", "Internal Review (-18 LUFS)", ""),
            ("film", "Theatrical Film (-24 LUFS)", ""),
        ],
        default="online_video",
    )
    acoustic_mode: bpy.props.EnumProperty(
        name="Acoustics Mode",
        items=[
            ("basic", "Basic Preset", ""),
            ("intermediate", "Geometry Informed", ""),
            ("advanced", "IR Convolution", ""),
        ],
        default="intermediate",
    )
    sidechain_ducking: bpy.props.BoolProperty(name="Dialogue Ducking", default=True)
    nl_instruction: bpy.props.StringProperty(name="NL Audio Command", default="")


class AUDIO_OT_SyncVSE(bpy.types.Operator):
    bl_idname = "atelier_audio.sync_vse"
    bl_label = "Sync Timeline to VSE"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        import json
        from audio.mixer import sync_to_blender_vse
        from audio.spec import AudioProjectSpec

        raw = context.scene.get("atelier_audio_project")
        if not raw:
            self.report({"WARNING"}, "No Audio Forge project loaded in scene")
            return {"CANCELLED"}
        spec = AudioProjectSpec(json.loads(raw))
        strips = sync_to_blender_vse(context.scene, spec)
        self.report({"INFO"}, f"Synced {len(strips)} audio strips to Blender VSE")
        return {"FINISHED"}


class AUDIO_OT_NLEdit(bpy.types.Operator):
    bl_idname = "atelier_audio.apply_nl_edit"
    bl_label = "Apply Audio Direction"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        import json
        from audio.inputs import propose_nl_audio_edit
        from audio.spec import AudioProjectSpec

        props = context.scene.atelier_audio
        raw = context.scene.get("atelier_audio_project")
        spec = AudioProjectSpec(json.loads(raw)) if raw else AudioProjectSpec()
        prop = propose_nl_audio_edit(spec, props.nl_instruction)
        if not prop["understood"]:
            self.report({"WARNING"}, prop["note"])
            return {"CANCELLED"}
        context.scene["atelier_audio_project"] = prop["updated_spec"].to_json()
        self.report({"INFO"}, "; ".join(prop["actions"]))
        return {"FINISHED"}


class AUDIO_PT_Workspace(bpy.types.Panel):
    bl_label = "Audio Forge"
    bl_idname = "AUDIO_PT_workspace"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Audio Forge"

    def draw(self, context):
        layout = self.layout
        props = context.scene.atelier_audio
        layout.prop(props, "loudness_profile")
        layout.prop(props, "acoustic_mode")
        layout.prop(props, "sidechain_ducking")
        layout.operator("atelier_audio.sync_vse", icon="SOUND")
        layout.separator()
        layout.prop(props, "nl_instruction")
        layout.operator("atelier_audio.apply_nl_edit", icon="SPEAKER")


CLASSES = (
    AUDIO_PG_Settings,
    AUDIO_OT_SyncVSE,
    AUDIO_OT_NLEdit,
    AUDIO_PT_Workspace,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.atelier_audio = bpy.props.PointerProperty(type=AUDIO_PG_Settings)


def unregister():
    if hasattr(bpy.types.Scene, "atelier_audio"):
        del bpy.types.Scene.atelier_audio
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
