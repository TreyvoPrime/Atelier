"""Audio Forge Orchestrator: coordinates all 14 audio subsystems, Blender VSE sync, recovery, and validation."""
from copy import deepcopy
from pathlib import Path
import time

import bpy

from audio.acoustics import AcousticIntelligence
from audio.ambience import AmbientSoundscapeEngine
from audio.core import PlaybackEngine, render_waveform_png
from audio.elevenlabs import ElevenLabsClient
from audio.inputs import propose_nl_audio_edit, sync_animation_timing
from audio.inspector import inspect_audio_project, repair_audio_project
from audio.library import AudioCache, AudioLibrary, export_portable_package
from audio.mastering import MasteringEngine
from audio.mixer import MixingConsole, sync_to_blender_vse
from audio.music import MusicCueSheet
from audio.sfx_foley import FoleyEngine
from audio.spatial import SpatialAudioEngine, listener_from_blender_camera
from audio.spec import AudioProjectHistory, AudioProjectSpec
from audio.ui_panel import render_timeline_png
from audio.voice import DialogueDirector, VoiceRegistry


class AudioForge:
    """Unified, production-independent audio production environment."""

    def __init__(self, project_spec=None, *, scene=None, work_dir="build/audio-forge"):
        self.work_dir = Path(work_dir).resolve()
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.scene = scene or bpy.context.scene
        self.project = project_spec if isinstance(project_spec, AudioProjectSpec) else AudioProjectSpec(project_spec)

        self.history = AudioProjectHistory(self.work_dir / "history.sqlite")
        self.cache = AudioCache(self.work_dir / "cache")
        self.library = AudioLibrary(self.work_dir / "library")
        self.voices = VoiceRegistry(self.work_dir / "voices.json")
        self.elevenlabs = ElevenLabsClient(self.work_dir / "elevenlabs-cache")
        self.dialogue = DialogueDirector(self.voices, self.work_dir / "dialogue")
        self.foley = FoleyEngine(self.work_dir / "foley")
        self.ambience = AmbientSoundscapeEngine(self.work_dir / "ambience")
        self.spatial = SpatialAudioEngine(self.project.data["sample_rate"])
        self.acoustics = AcousticIntelligence(self.work_dir / "acoustics-cache", sample_rate=self.project.data["sample_rate"])
        self.music = MusicCueSheet()
        self.mastering = MasteringEngine()
        self.playback = PlaybackEngine()

        self.pre_master_path = None
        self.master_path = None
        self.last_mix_report = None
        self.last_master_report = None
        self.last_inspection = None

    def add_clip(self, clip_dict, *, note="add_clip"):
        self.history.commit(self.project, note=note)
        clips = list(self.project.data.get("clips", []))
        clips.append(dict(clip_dict))
        self.project.data["clips"] = clips
        if self.scene is not None:
            self.scene["atelier_audio_project"] = self.project.to_json()
        return clip_dict

    def add_dialogue_line(self, line_id, *, speaker_id, text, start_s=0.0, room_id=None, position=None, source_wav=None, approve=True, enhance=True):
        take = self.dialogue.create_line(
            line_id,
            production=self.project.data["production"],
            speaker_id=speaker_id,
            text=text,
            start_s=start_s,
            source_wav=source_wav,
            enhance=enhance,
            elevenlabs_client=self.elevenlabs,
        )
        if approve:
            self.dialogue.approve_take(line_id)
        clip = {
            "id": f"dlg_{line_id}",
            "track": "dialogue",
            "line_id": line_id,
            "speaker_id": speaker_id,
            "source_file": take["active_file"],
            "raw_source_file": take["source_file"],
            "start_s": float(start_s),
            "duration_s": take["duration_s"],
            "room_id": room_id,
            "position": position,
            "gain_db": 0.0,
        }
        self.add_clip(clip, note=f"dialogue:{line_id}")
        return take, clip

    def ingest_interior_acoustics(self, acoustic_contract):
        return self.acoustics.load_interior_contract(acoustic_contract)

    def ingest_terrain_ambience(self, terrain_meta, hydro_rivers=(), *, duration_s=4.0, weather="clear", wind_intensity=0.55):
        res = self.ambience.build_from_terrain_metadata(terrain_meta, hydro_rivers, duration_s=duration_s, weather=weather, wind_intensity=wind_intensity)
        for clip in res["clips"]:
            self.add_clip(clip, note=f"ambience:{clip['id']}")
        return res

    def sync_foley_events(self, events, *, base_seed=700):
        clips = self.foley.resolve_events(events, fps=self.project.data["fps"], base_seed=base_seed, sample_rate=self.project.data["sample_rate"])
        for c in clips:
            self.add_clip(c, note=f"foley:{c['id']}")
        return clips

    def add_music_cues(self, music_cue_sheet=None):
        sheet = music_cue_sheet or self.music
        for stem in sheet.stems:
            self.add_clip(stem, note=f"music:{stem['id']}")
        self.project.data["markers"].extend(sheet.cues)
        return len(sheet.stems)

    def mix(self, out_wav=None, *, listener=None, listener_room_id=None, duration_s=None, cancel_check=None):
        target = Path(out_wav or (self.work_dir / "pre_master_mix.wav")).resolve()
        self.history.commit(self.project, note="pre_mix_checkpoint")
        if listener is None and self.scene is not None and self.scene.camera is not None:
            listener = listener_from_blender_camera(self.scene.camera)
        console = MixingConsole(self.project, spatial_engine=self.spatial, acoustic_engine=self.acoustics)
        res = console.render_mix(target, listener=listener, listener_room_id=listener_room_id, duration_s=duration_s, cancel_check=cancel_check)
        self.pre_master_path = Path(res["path"])
        self.last_mix_report = res
        return res

    def master(self, out_path=None, *, profile=None, eq_contour="neutral", fmt=None, custom_target_lufs=None, custom_true_peak_dbtp=None):
        if self.pre_master_path is None or not Path(self.pre_master_path).is_file():
            self.mix()
        prof = profile or self.project.data.get("loudness_profile", "online_video")
        ext = fmt or (Path(out_path).suffix.lstrip(".") if out_path else "wav")
        target = Path(out_path or (self.work_dir / f"master_{prof}.{ext}")).resolve()
        res = self.mastering.master(
            self.pre_master_path,
            target,
            profile=prof,
            custom_target_lufs=custom_target_lufs,
            custom_true_peak_dbtp=custom_true_peak_dbtp,
            eq_contour=eq_contour,
            fmt=ext,
        )
        self.master_path = Path(res["master_file"])
        self.last_master_report = res
        return res

    def sync_vse(self):
        if self.scene is None:
            return []
        return sync_to_blender_vse(self.scene, self.project)

    def edit_nl(self, instruction):
        prop = propose_nl_audio_edit(self.project, instruction)
        if not prop["understood"]:
            raise ValueError(prop["note"])
        self.history.commit(self.project, note=f"nl:{instruction}")
        self.project = prop["updated_spec"]
        if self.scene is not None:
            self.scene["atelier_audio_project"] = self.project.to_json()
        return prop

    def rollback(self, revision):
        self.project = self.history.rollback(self.project.data["id"], revision)
        if self.scene is not None:
            self.scene["atelier_audio_project"] = self.project.to_json()
        return self.project

    def inspect(self, *, listener=None):
        t_gen = (self.last_mix_report or {}).get("render_seconds", 0.0)
        rep = inspect_audio_project(
            self.project,
            dialogue_director=self.dialogue,
            acoustic_engine=self.acoustics,
            listener=listener or (listener_from_blender_camera(self.scene.camera) if self.scene and self.scene.camera else None),
            pre_master_path=self.pre_master_path,
            master_path=self.master_path,
            generation_seconds=t_gen,
        )
        self.last_inspection = rep
        return rep

    def repair(self, search_dirs=()):
        res = repair_audio_project(self.project, search_dirs=list(search_dirs) + [self.work_dir], waveform_dir=self.work_dir / "waveforms")
        self.project = res["updated_spec"]
        return res

    def render_timeline(self, output_path):
        return render_timeline_png(self.project, output_path)

    def render_waveform(self, audio_path, output_path):
        return render_waveform_png(audio_path, output_path)
