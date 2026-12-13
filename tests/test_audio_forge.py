"""Comprehensive unit and integration tests for Audio Forge."""
import tempfile
import unittest
from pathlib import Path

import bpy
import numpy as np

from audio import AudioAssetSpec, AudioForge, AudioProjectHistory, AudioProjectSpec, AudioTimebase, LOUDNESS_PROFILES
from audio.acoustics import AcousticIntelligence, generate_room_impulse_response
from audio.core import biquad_filter, load_pcm, measure_audio, probe_audio, render_edit_ops, render_waveform_png, save_audio
from audio.elevenlabs import ElevenLabsClient
from audio.inputs import propose_nl_audio_edit, sync_animation_timing
from audio.inspector import inspect_audio_project, repair_audio_project
from audio.library import AudioLibrary
from audio.music import MusicCueSheet, synthesize_underscore_stem
from audio.sfx_foley import FoleyEngine, SfxLayerGraph, synthesize_sfx
from audio.spatial import SpatialAudioEngine, compute_portal_occlusion, compute_spatial_parameters
from audio.ui_panel import register as register_audio_ui, unregister as unregister_audio_ui
from audio.voice import DialogueDirector, VoiceRegistry, extract_speech_visemes


class AudioForgeTests(unittest.TestCase):
    def test_timebase_no_drift_and_project_history_rollback(self):
        tb = AudioTimebase(sample_rate=48000, fps=24)
        self.assertEqual(tb.frames_to_samples(24), 48000)
        self.assertEqual(tb.frames_to_samples(240, subframe=0.5), 481000)
        self.assertEqual(tb.samples_to_timecode(48000 * 65), "00:01:05:00")

        with tempfile.TemporaryDirectory() as tmp:
            hist = AudioProjectHistory(Path(tmp) / "hist.sqlite")
            s1 = AudioProjectSpec({"id": "proj-tb", "loudness_profile": "online_video"})
            r1 = hist.commit(s1, "init")
            s2 = AudioProjectSpec({"id": "proj-tb", "loudness_profile": "film"})
            hist.commit(s2, "film")
            rolled = hist.rollback("proj-tb", r1)
            self.assertEqual(rolled.data["loudness_profile"], "online_video")

    def test_formats_non_destructive_edits_ebur128_and_elevenlabs_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pcm, sr = synthesize_sfx("impact", tmp_path / "src.wav", seed=44)
            # Export & probe FLAC + MP3 cleanly
            flac_p = save_audio(pcm, sr, tmp_path / "out.flac")
            mp3_p = save_audio(pcm, sr, tmp_path / "out.mp3")
            self.assertEqual(probe_audio(flac_p)["codec"], "flac")
            self.assertEqual(probe_audio(mp3_p)["codec"], "mp3")

            ed, _ = render_edit_ops(
                tmp_path / "src.wav",
                [{"op": "trim", "start_s": 0.05, "end_s": 0.4}, {"op": "pan", "pan": -0.6}, {"op": "pitch_stretch", "tempo": 0.92, "pitch_semitones": 2.0}],
            )
            self.assertGreater(len(ed), 1000)
            stats = measure_audio(ed, sr=sr)
            self.assertIn("integrated_lufs", stats)
            self.assertIn("true_peak_dbtp", stats)

            el = ElevenLabsClient(tmp_path / "el-cache", api_key="")
            self.assertFalse(el.is_configured())
            self.assertEqual(el.estimate_speech_cost("Hello")["characters"], 5)
            with self.assertRaises(PermissionError):
                el.generate_speech("voice1", "Test", tmp_path / "test.mp3", approved=False)

    def test_voice_visemes_foley_spatial_acoustics_and_mastering(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            forge = AudioForge({"id": "unit-af", "fps": 24}, work_dir=tmp_path)
            forge.voices.register_profile("hero", {"voice_id": "kal", "provider": "local_flite", "locked": True})
            with self.assertRaises(ValueError):
                forge.voices.register_profile("hero", {"voice_id": "slt"})

            take, _ = forge.add_dialogue_line("l1", speaker_id="hero", text="Testing dialogue alignment and room reverb.", start_s=0.1)
            self.assertGreater(len(take["visemes"]["frames"]), 5)

            # Layer graph SFX + Foley
            lg = SfxLayerGraph("door_boom")
            lg.add_layer(kind="door", offset_s=0.0)
            lg.add_layer(kind="cloth_rustle", offset_s=0.1, gain_db=-4.0)
            lpcm, _ = lg.render(tmp_path / "layered.wav")
            self.assertGreater(len(lpcm), 5000)

            forge.sync_foley_events([{"frame": 12, "kind": "footstep", "surface": "metal"}])

            # Music underscore
            m_path = tmp_path / "pad.wav"
            synthesize_underscore_stem(m_path, role="pad", bpm=120.0, duration_s=2.5)
            sheet = MusicCueSheet(bpm=120.0)
            self.assertEqual(sheet.snap_to_beat(0.49), 0.5)
            sheet.add_stem("u_pad", m_path, start_s=0.0, gain_db=-4.0)
            forge.add_music_cues(sheet)

            # Spatial attenuation & IR convolution check
            sp_near = compute_spatial_parameters([1.0, 1.0, 1.5], {"position": [0, 0, 1.5], "forward": [0, 1, 0], "up": [0, 0, 1]})
            sp_far = compute_spatial_parameters([12.0, 1.0, 1.5], {"position": [0, 0, 1.5], "forward": [0, 1, 0], "up": [0, 0, 1]})
            self.assertGreater(sp_near["attenuation"], sp_far["attenuation"])

            occ = compute_portal_occlusion(None, None, [{"rooms": ["r1", "r2"], "open_ratio": 0.0}], "r1", "r2")
            self.assertGreater(occ, 0.5)

            mix_res = forge.mix()
            self.assertTrue(mix_res["sidechain_ducking_applied"])
            master_res = forge.master(tmp_path / "master.wav", profile="online_video")
            self.assertLess(abs(master_res["post_master_measured"]["integrated_lufs"] - (-14.0)), 2.5)
            insp = forge.inspect()
            self.assertTrue(insp["passed"])

    def test_nl_assist_timing_sync_library_repair_and_ui(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav, sr = synthesize_sfx("magic_chime", tmp_path / "chime.wav")
            spec = AudioProjectSpec({
                "id": "nl-ui-test",
                "clips": [
                    {"id": "c1", "track": "dialogue", "source_file": str(tmp_path / "chime.wav"), "start_s": 1.0, "duration_s": 1.35, "marker_id": "m1", "ops": [{"op": "pitch_stretch", "tempo": 1.5}]}
                ],
            })
            prop = propose_nl_audio_edit(spec, "Make the dialogue clearer and lower the music during this conversation")
            self.assertTrue(prop["understood"])

            sync = sync_animation_timing(spec, [{"id": "m1", "time_s": 1.0}], [{"id": "m1", "time_s": 2.25}])
            self.assertEqual(sync["repositioned_clips"][0]["new_start_s"], 2.25)
            self.assertTrue(sync["warnings"])  # Warns on 1.5x dialogue stretch!

            # Repair broken bus & relink missing file
            broken = AudioProjectSpec({
                "tracks": [{"id": "sfx", "name": "SFX", "bus": "nonexistent_bus"}],
                "clips": [{"id": "c_miss", "track": "sfx", "source_file": str(tmp_path / "missing" / "chime.wav"), "start_s": 0.0}],
            })
            rep = repair_audio_project(broken, search_dirs=[tmp_path], waveform_dir=tmp_path / "wf")
            self.assertEqual(rep["repair_count"], 3)

            lib = AudioLibrary(tmp_path / "lib")
            rec = lib.register(AudioAssetSpec({"category": "sfx", "source_file": str(tmp_path / "chime.wav"), "tags": ["magic"]}))
            self.assertEqual(len(lib.search(tag="magic")), 1)

        register_audio_ui()
        self.assertTrue(hasattr(bpy.types.Scene, "atelier_audio"))
        unregister_audio_ui()


if __name__ == "__main__":
    unittest.main()
