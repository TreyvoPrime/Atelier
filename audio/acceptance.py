"""Part XXI Audio Forge Acceptance Suite (Sections 89-96): real DSP, FFmpeg EBU R128, Spatial/Acoustics, & Recovery."""
import argparse
import json
from pathlib import Path
import time

import bpy

from audio.core import load_pcm, measure_audio, render_edit_ops, render_waveform_png, save_audio
from audio.engine import AudioForge
from audio.library import export_portable_package
from audio.music import MusicCueSheet, synthesize_underscore_stem
from audio.sfx_foley import SfxLayerGraph, synthesize_sfx
from audio.spec import AudioAssetSpec, AudioProjectSpec, AudioTimebase, sha256_file
from audio.ui_panel import render_timeline_png
from interior.engine import InteriorForge
from interior.spec import InteriorSpec
from terrain.engine import TerrainForge
from terrain.spec import TerrainSpec


def _reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def test_89_dialogue_production(out_dir):
    """Section 89: Dialogue generation/import, voice lock, non-destructive edit, timeline placement, export & versioning."""
    out = Path(out_dir).resolve() / "89_dialogue"
    out.mkdir(parents=True, exist_ok=True)
    _reset()
    forge = AudioForge({"id": "dlg-89", "name": "Dialogue Scene"}, work_dir=out)
    forge.voices.register_profile("speaker_a", {
        "voice_id": "kal",
        "provider": "local_flite",
        "pitch_semitones": -1.0,
        "tempo": 0.96,
        "pronunciation_dict": {"Lakstin": "Lack stin"},
        "locked": True,
    }, force=True)

    take1, clip1 = forge.add_dialogue_line("line_01", speaker_id="speaker_a", text="Welcome back to Lakstin before nightfall.", start_s=0.4, enhance=True)
    src_hash_before = sha256_file(take1["source_file"])

    # Non-destructive clip edit (trim/fade/gain) leaving source untouched
    pcm_ed, sr = render_edit_ops(take1["active_file"], [{"op": "gain", "gain_db": 1.5}, {"op": "fade", "fade_in_s": 0.03, "fade_out_s": 0.08}])
    edited_wav = out / "line_01_edited.wav"
    save_audio(pcm_ed, sr, edited_wav, fmt="wav", bit_depth=24)
    wf_png = forge.render_waveform(take1["active_file"], out / "line_01_waveform.png")
    tl_png = forge.render_timeline(out / "timeline_89.png")
    mix_res = forge.mix(out / "dialogue_mix_89.wav")
    insp = forge.inspect()
    src_hash_after = sha256_file(take1["source_file"])

    return {
        "passed": insp["passed"] and src_hash_before == src_hash_after and len(take1["visemes"]["frames"]) > 0,
        "source_file_immutable": src_hash_before == src_hash_after,
        "duration_s": take1["duration_s"],
        "viseme_frame_count": len(take1["visemes"]["frames"]),
        "continuity": forge.dialogue.audit_continuity(),
        "mix_measured": mix_res["measured"],
        "waveform_png": str(wf_png),
        "timeline_png": str(tl_png),
    }


def test_90_interior_acoustics(out_dir):
    """Section 90: Dialogue scene tied to real Interior Forge room volumes, reverb, positioning & doorway transition."""
    out = Path(out_dir).resolve() / "90_interior_acoustics"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    int_spec = InteriorSpec({
        "identity": {"id": "int-audio-90", "name": "Stone Hall", "category": "civic", "style_profile": "historic_palace"},
        "geometry": {"floors": [{"floor_index": 0, "elevation_z": 0.0, "ceiling_height": 4.2, "footprint": [[-6.0, -5.0], [6.0, -5.0], [6.0, 5.0], [-6.0, 5.0]]}]},
    })
    int_forge = InteriorForge(scene)
    int_res = int_forge.generate(int_spec)
    ac_contract = int_res["acoustic_contract"]
    rooms = ac_contract["acoustic_zones"]
    room_a, room_b = rooms[0]["room_id"], rooms[1]["room_id"]

    forge = AudioForge({"id": "acoustics-90", "acoustic_mode": "intermediate"}, scene=scene, work_dir=out)
    ingested = forge.ingest_interior_acoustics(ac_contract)
    forge.voices.register_profile("herald", {"voice_id": "rms", "provider": "local_flite"})
    take, _ = forge.add_dialogue_line(
        "echo_line",
        speaker_id="herald",
        text="Listen closely as the sound carries through the open archway.",
        start_s=0.25,
        room_id=room_a,
        position=[rooms[0]["listener_anchor"][0], rooms[0]["listener_anchor"][1], 1.5],
    )

    listener = {"position": rooms[0]["listener_anchor"], "forward": [0.0, 1.0, 0.0], "up": [0.0, 0.0, 1.0]}
    same_room_mix = forge.mix(out / "same_room.wav", listener=listener, listener_room_id=room_a)
    other_room_mix = forge.mix(out / "across_doorway.wav", listener={"position": rooms[1]["listener_anchor"], "forward": [0.0, 1.0, 0.0], "up": [0.0, 0.0, 1.0]}, listener_room_id=room_b)

    # Editable acoustic parameter override check
    reverb_params = forge.acoustics.get_zone_reverb_params(room_a, overrides={"rt60_s": 1.85})

    return {
        "passed": ingested["loaded_zones"] >= 2 and same_room_mix["measured"]["rms_dbfs"] > other_room_mix["measured"]["rms_dbfs"],
        "loaded_zones": ingested["loaded_zones"],
        "same_room_rms_dbfs": same_room_mix["measured"]["rms_dbfs"],
        "across_doorway_rms_dbfs": other_room_mix["measured"]["rms_dbfs"],
        "overridden_rt60_s": reverb_params["rt60_s"],
    }


def test_91_outdoor_environment(out_dir):
    """Section 91: Outdoor soundscape linked to real Terrain Forge river/vegetation metadata with spatial attenuation."""
    out = Path(out_dir).resolve() / "91_outdoor"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    t_spec = TerrainSpec({
        "identity": {"id": "terrain-91", "seed": 505},
        "geometry": {"width": 90.0, "length": 90.0, "resolution": 40},
        "hydrology": {"rivers": [{"id": "brook", "points": [[-10.0, 35.0], [2.0, 0.0], [10.0, -35.0]], "width": 4.5, "depth": 1.5}]},
        "vegetation": {"enabled": True, "density": 0.6},
    })
    t_forge = TerrainForge(scene)
    t_res = t_forge.generate(t_spec)

    forge = AudioForge({"id": "outdoor-91"}, scene=scene, work_dir=out)
    amb = forge.ingest_terrain_ambience(t_res["lighting_metadata"], t_forge.hydro_res["rivers"], duration_s=3.5, weather="clear", wind_intensity=0.65)

    # Compare close-to-river vs far-from-river listener attenuation
    near_listener = {"position": [2.5, 0.0, 1.7], "forward": [-1.0, 0.0, 0.0], "up": [0.0, 0.0, 1.0]}
    far_listener = {"position": [36.0, 0.0, 5.0], "forward": [-1.0, 0.0, 0.0], "up": [0.0, 0.0, 1.0]}
    near_mix = forge.mix(out / "outdoor_near.wav", listener=near_listener, duration_s=3.5)
    far_mix = forge.mix(out / "outdoor_far.wav", listener=far_listener, duration_s=3.5)

    return {
        "passed": len(amb["clips"]) >= 3 and near_mix["measured"]["rms_dbfs"] > far_mix["measured"]["rms_dbfs"],
        "ambience_layers": {k: len(v) for k, v in amb["layers"].items()},
        "near_river_rms_dbfs": near_mix["measured"]["rms_dbfs"],
        "far_river_rms_dbfs": far_mix["measured"]["rms_dbfs"],
    }


def test_92_foley_sync(out_dir):
    """Section 92: Footstep foley synced to animation frame markers with surface material & variation."""
    out = Path(out_dir).resolve() / "92_foley"
    out.mkdir(parents=True, exist_ok=True)
    _reset()

    forge = AudioForge({"id": "foley-92", "fps": 24}, work_dir=out)
    events = [
        {"frame": 4, "kind": "footstep", "surface": "stone", "actor": "kordian", "position": [-2.0, 2.0, 0.0]},
        {"frame": 16, "kind": "footstep", "surface": "stone", "actor": "kordian", "position": [-1.2, 2.0, 0.0]},
        {"frame": 28, "kind": "footstep", "surface": "wood", "actor": "kordian", "position": [-0.4, 2.0, 0.0]},
        {"frame": 40, "kind": "footstep", "surface": "grass", "actor": "kordian", "position": [0.4, 2.0, 0.0]},
        {"frame": 48, "kind": "door", "surface": "wood", "actor": "kordian", "position": [1.0, 2.0, 1.0]},
    ]
    clips = forge.sync_foley_events(events)
    listener = {"position": [0.0, 0.0, 1.6], "forward": [0.0, 1.0, 0.0], "up": [0.0, 0.0, 1.0]}
    mix_res = forge.mix(out / "foley_sync_92.wav", listener=listener, duration_s=2.8)
    tl_png = forge.render_timeline(out / "timeline_foley_92.png")

    tb = AudioTimebase(48000, 24)
    expected_frame16_s = tb.samples_to_seconds(tb.frames_to_samples(16))
    return {
        "passed": len(clips) == 5 and abs(clips[1]["start_s"] - expected_frame16_s) < 1e-3,
        "events_placed": len(clips),
        "surfaces_used": sorted({c["surface"] for c in clips}),
        "mix_measured": mix_res["measured"],
        "timeline_png": str(tl_png),
    }


def test_93_cinematic_mixing(out_dir):
    """Section 93: Full 5-track mix (Dialogue + Foley + SFX + Ambience + Music) with independent bus control & VSE sync."""
    out = Path(out_dir).resolve() / "93_mixing"
    out.mkdir(parents=True, exist_ok=True)
    scene = _reset()

    forge = AudioForge({"id": "cinema-93", "fps": 24}, scene=scene, work_dir=out)
    forge.voices.register_profile("lead", {"voice_id": "slt", "provider": "local_flite"})
    forge.add_dialogue_line("hero_1", speaker_id="lead", text="Stay beside the bridge while the storm passes.", start_s=0.6)
    forge.sync_foley_events([
        {"frame": 6, "kind": "footstep", "surface": "wood"},
        {"frame": 18, "kind": "footstep", "surface": "wood"},
    ])
    sfx_wav = out / "layered_thunder_whoosh.wav"
    lg = SfxLayerGraph("storm_gust")
    lg.add_layer(kind="whoosh", offset_s=0.0, gain_db=-2.0, pan=-0.3)
    lg.add_layer(kind="impact", offset_s=0.25, gain_db=-5.0, pan=0.2)
    lg.render(sfx_wav)
    forge.add_clip({"id": "sfx_gust", "track": "sfx", "source_file": str(sfx_wav), "start_s": 0.2, "duration_s": 0.8})

    amb_wav = out / "rain_bed.wav"
    from audio.ambience import synthesize_ambience_bed
    synthesize_ambience_bed("rain", duration_s=4.2, out_wav=amb_wav, intensity=0.45)
    forge.add_clip({"id": "amb_rain", "track": "ambience", "source_file": str(amb_wav), "start_s": 0.0, "duration_s": 4.2, "gain_db": -6.0})

    pad_wav = out / "score_pad.wav"
    synthesize_underscore_stem(pad_wav, role="pad", bpm=96.0, duration_s=4.2, intensity=0.5)
    sheet = MusicCueSheet(bpm=96.0)
    sheet.add_stem("pad_01", pad_wav, start_s=0.0, gain_db=-4.0)
    sheet.add_cue_marker("storm_entrance", beat=0.5, event_type="scene_transition")
    forge.add_music_cues(sheet)

    vse_strips = forge.sync_vse()
    mix_res = forge.mix(out / "cinematic_premaster_93.wav", duration_s=4.5)
    tl_png = forge.render_timeline(out / "timeline_93.png")
    pkg = export_portable_package(forge.project, out / "portable_pkg", pre_master=mix_res["path"])
    insp = forge.inspect()

    return {
        "passed": insp["passed"] and mix_res["sidechain_ducking_applied"] and len(vse_strips) >= 5,
        "vse_strips": vse_strips,
        "bus_peaks_dbfs": mix_res["bus_peaks_dbfs"],
        "sidechain_ducking_applied": mix_res["sidechain_ducking_applied"],
        "portable_files": len(pkg["manifest"]["files"]),
        "timeline_png": str(tl_png),
    }


def test_94_high_intensity(out_dir):
    """Section 94: High-energy layered sequence with moving 3D emitter, peak safety & sync."""
    out = Path(out_dir).resolve() / "94_intensity"
    out.mkdir(parents=True, exist_ok=True)
    _reset()
    forge = AudioForge({"id": "intensity-94", "fps": 24}, work_dir=out)

    swing_wav = out / "blade_whoosh.wav"
    impact_wav = out / "heavy_impact.wav"
    chime_wav = out / "burst_chime.wav"
    synthesize_sfx("sword_swing", swing_wav, seed=901)
    synthesize_sfx("impact", impact_wav, seed=902)
    synthesize_sfx("magic_chime", chime_wav, seed=903)

    # Moving emitter flying past listener left-to-right!
    forge.add_clip({
        "id": "moving_slash",
        "track": "sfx",
        "source_file": str(swing_wav),
        "start_s": 0.3,
        "duration_s": 0.48,
        "position": [{"time_s": 0.3, "position": [-5.0, 2.0, 1.5]}, {"time_s": 0.78, "position": [5.0, 2.0, 1.5]}],
        "gain_db": 3.0,
    })
    forge.add_clip({"id": "clash_hit", "track": "sfx", "source_file": str(impact_wav), "start_s": 0.65, "duration_s": 0.55, "position": [0.2, 2.0, 1.5], "gain_db": 4.0})
    forge.add_clip({"id": "resonance", "track": "sfx", "source_file": str(chime_wav), "start_s": 0.72, "duration_s": 1.35, "gain_db": -2.0})

    pulse_wav = out / "action_pulse.wav"
    synthesize_underscore_stem(pulse_wav, role="pulse", bpm=140.0, duration_s=2.8, intensity=0.8)
    forge.add_clip({"id": "action_music", "track": "music", "source_file": str(pulse_wav), "start_s": 0.0, "duration_s": 2.8, "gain_db": -3.0})

    listener = {"position": [0.0, 0.0, 1.5], "forward": [0.0, 1.0, 0.0], "up": [0.0, 0.0, 1.0]}
    mix_res = forge.mix(out / "intensity_premaster_94.wav", listener=listener, duration_s=2.8)
    master_res = forge.master(out / "intensity_master_94.wav", profile="online_video")
    insp = forge.inspect(listener=listener)

    return {
        "passed": insp["passed"] and master_res["post_master_measured"]["clipping_samples"] <= 12,
        "post_master_lufs": master_res["post_master_measured"]["integrated_lufs"],
        "post_master_true_peak_dbtp": master_res["post_master_measured"]["true_peak_dbtp"],
        "clipping_samples": master_res["post_master_measured"]["clipping_samples"],
    }


def test_95_mastering(out_dir):
    """Section 95: Loudness measurement, delivery profile comparison (-14 LUFS online vs -24 LUFS film) & MP3/WAV export."""
    out = Path(out_dir).resolve() / "95_mastering"
    out.mkdir(parents=True, exist_ok=True)
    _reset()
    forge = AudioForge({"id": "master-95"}, work_dir=out)

    bed_wav = out / "source_score.wav"
    synthesize_underscore_stem(bed_wav, role="pad", bpm=100.0, duration_s=4.0, intensity=0.4)
    forge.add_clip({"id": "score_01", "track": "music", "source_file": str(bed_wav), "start_s": 0.0, "duration_s": 4.0})
    pre = forge.mix(out / "pre_master_95.wav", duration_s=4.0)

    online = forge.master(out / "master_online_14lufs.wav", profile="online_video", eq_contour="broadcast_clarity")
    film = forge.master(out / "master_film_24lufs.mp3", profile="film", fmt="mp3")

    return {
        "passed": abs(online["post_master_measured"]["integrated_lufs"] - (-14.0)) < 2.2 and online["post_master_measured"]["integrated_lufs"] > film["post_master_measured"]["integrated_lufs"],
        "pre_master_lufs": pre["measured"]["integrated_lufs"],
        "online_video_lufs": online["post_master_measured"]["integrated_lufs"],
        "online_true_peak_dbtp": online["post_master_measured"]["true_peak_dbtp"],
        "film_mp3_lufs": film["post_master_measured"]["integrated_lufs"],
        "film_probe": film["probe"],
    }


def test_96_recovery(out_dir):
    """Section 96: Interrupt audio mix mid-process and verify source files, approved takes & valid caches survive."""
    out = Path(out_dir).resolve() / "96_recovery"
    out.mkdir(parents=True, exist_ok=True)
    _reset()
    forge = AudioForge({"id": "recover-96"}, work_dir=out)
    forge.voices.register_profile("guard", {"voice_id": "kal", "provider": "local_flite", "locked": True}, force=True)
    take, _ = forge.add_dialogue_line("halt_line", speaker_id="guard", text="Hold right there.", start_s=0.1)
    src_sha = sha256_file(take["source_file"])
    cached_path = forge.cache.store(forge.cache.make_key(text_or_source_sha=src_sha, model="flite"), take["active_file"])

    # Successful initial export
    good_mix = out / "approved_mix.wav"
    forge.mix(good_mix)
    good_sha = sha256_file(good_mix)

    # Trigger mid-operation interruption on second mix
    interrupted = False
    try:
        forge.mix(good_mix, cancel_check=lambda: True)
    except InterruptedError:
        interrupted = True

    return {
        "passed": interrupted and sha256_file(take["source_file"]) == src_sha and sha256_file(good_mix) == good_sha and cached_path.is_file(),
        "interrupted_cleanly": interrupted,
        "source_preserved": sha256_file(take["source_file"]) == src_sha,
        "approved_mix_preserved": sha256_file(good_mix) == good_sha,
        "cache_preserved": cached_path.is_file(),
        "revisions_recorded": len(forge.history.list_revisions("recover-96")),
    }


def run_all_acceptance(out_dir="build/audio-acceptance"):
    t0 = time.perf_counter()
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "89_dialogue": test_89_dialogue_production(out),
        "90_interior_acoustics": test_90_interior_acoustics(out),
        "91_outdoor": test_91_outdoor_environment(out),
        "92_foley": test_92_foley_sync(out),
        "93_mixing": test_93_cinematic_mixing(out),
        "94_intensity": test_94_high_intensity(out),
        "95_mastering": test_95_mastering(out),
        "96_recovery": test_96_recovery(out),
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
    }
    (out / "acceptance-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Audio acceptance complete in {report['elapsed_seconds']} s")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="build/audio-acceptance")
    args = parser.parse_args()
    run_all_acceptance(args.output)


if __name__ == "__main__":
    main()
