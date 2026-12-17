"""Director Forge Orchestrator: Acting, Camera Candidate Evaluation, Restraint, Intensity, Review & Workbench."""
from dataclasses import asdict, dataclass, field
import json
from math import radians
from pathlib import Path

from engine.spec import ROOT
from director.core import (
    ForgeRequest,
    ForgeResponse,
    ProductionDirectionProfile,
    SceneIntentManifest,
    build_scene_intent,
    discover_studio_forges,
    resolve_creative_conflict,
)
from storyforge.continuity import ContinuityTracker, audit_continuity
from storyforge.hierarchy import EpisodeSpec, ShotSpec, reframe_camera_for_aspect
from storyforge.narrative import CinematographyDirector, direct_character_performance
from studio.intensity_forge import IntensityForge


def apply_artistic_restraint(proposed_controls, profile: ProductionDirectionProfile, *, beat_emotion="neutral"):
    """Enforce artistic restraint to block common AI over-direction defects (§24)."""
    out = dict(proposed_controls)
    adjustments = []

    req_shake = float(out.get("camera_shake", 0.0))
    if req_shake > profile.max_camera_shake:
        out["camera_shake"] = profile.max_camera_shake
        adjustments.append(f"Clamped camera_shake {req_shake:.2f} -> {profile.max_camera_shake:.2f}")

    if profile.effects_restraint >= 0.65 and beat_emotion not in ("supernatural_climax", "combat"):
        if float(out.get("effects_density", 0.0)) > 0.30:
            out["effects_density"] = 0.22
            adjustments.append("Attenuated unmotivated effects_density to preserve subtle realism.")
        if float(out.get("fog_density", 0.0)) > 0.04:
            out["fog_density"] = 0.025
            adjustments.append("Reduced constant fog_density.")

    if profile.music_restraint >= 0.65 and out.get("force_dramatic_music", False) and beat_emotion in ("neutral", "quiet", "sad", "hesitant"):
        out["music_intensity"] = min(float(out.get("music_intensity", 0.25)), 0.25)
        out["force_dramatic_music"] = False
        adjustments.append("Replaced unmotivated dramatic score with restrained underscore.")

    if out.get("bloom_strength", 0.0) > 0.28:
        out["bloom_strength"] = 0.18
        adjustments.append("Capped excessive bloom_strength.")

    return {"controls": out, "adjustments": adjustments}


def direct_scene_acting(
    manifest: SceneIntentManifest,
    profile: ProductionDirectionProfile,
    *,
    rig_capabilities_by_char=None,
    character_armatures=None,
    wav_map=None,
):
    """Issue rig-validated performance & subtext directions across characters (§7, §8, §13)."""
    rig_caps = dict(rig_capabilities_by_char or {})
    arms = dict(character_armatures or {})
    wavs = dict(wav_map or {})
    directions = []
    conflicts = []

    for idx, beat in enumerate(manifest.emotional_beats):
        subj = beat.subject_id
        cap = rig_caps.get(subj, {"facial_capability": "full_morph_hybrid"}) if subj else {}
        fcap = cap.get("facial_capability", "full_morph_hybrid")
        req_expr = beat.end_emotion

        if fcap in ("jaw_bone_only", "unrigged_face_topology") and req_expr not in ("neutral", "speaking"):
            conf = resolve_creative_conflict(
                "rig_capability_mismatch",
                f"Character '{subj}' lacks full facial morphs ({fcap}) for expression '{req_expr}'.",
                preferred_option=f"blendshape_{req_expr}",
                fallback_option="posture_and_gaze_subtext",
            )
            conflicts.append(conf)
            applied_mode = conf["resolution"]
        else:
            applied_mode = f"{profile.acting_style}:{req_expr}"

        # Execute live on armature if supplied in active scene
        live_res = None
        if subj and subj in arms:
            sp_arm, sp_meshes = arms[subj]
            ls_pair = arms.get(beat.listener_id) if beat.listener_id else (None, None)
            live_res = direct_character_performance(
                sp_arm,
                sp_meshes,
                listener_arm=ls_pair[0],
                listener_meshes=ls_pair[1],
                wav_path=wavs.get(beat.beat_id),
                transcript=beat.purpose,
                emotion=beat.end_emotion,
                speaker_profile="reserved" if "restrained" in profile.acting_style else "warm_conversational",
                start_frame=1 + idx * 24,
            )

        directions.append({
            "beat_id": beat.beat_id,
            "subject_id": subj,
            "listener_id": beat.listener_id,
            "emotion_arc": [beat.start_emotion, beat.end_emotion],
            "subtext_cue": "brief_look_away_then_return" if beat.subtext_note else "attentive_eyeline",
            "applied_acting_mode": applied_mode,
            "silence_after_sec": beat.silence_after_sec,
            "live_executed": live_res is not None,
        })

    return {"directions": directions, "conflicts": conflicts}


class CameraCandidateEvaluator:
    """Generates and scores low-cost camera candidates for key dramatic beats (§9, §10, §11)."""

    @staticmethod
    def generate_candidates(beat, *, subject_pos=(0.0, 0.0, 0.0), institutional_scale=False, delivery_format="vertical_social"):
        sx, sy, sz = [float(v) for v in subject_pos]
        target_aspect = 9 / 16 if "vertical" in delivery_format else 16 / 9
        specs = [
            ("candidate_wide_context", "wide", [sx - 1.8, sy - 5.2, sz + 1.8], [sx, sy, sz + 1.3], 32.0, "high" if institutional_scale else "neutral"),
            ("candidate_medium_intimate", "medium", [sx + 0.5, sy - 2.6, sz + 1.52], [sx, sy, sz + 1.40], 50.0, "neutral"),
            ("candidate_close_emotion", "close_up", [sx + 0.25, sy - 1.45, sz + 1.56], [sx, sy, sz + 1.50], 72.0, "intimate"),
        ]
        if institutional_scale:
            specs.append(("candidate_small_in_hall", "wide", [sx, sy - 8.5, sz + 3.2], [sx, sy, sz + 1.6], 26.0, "institutional_power"))

        evaluated = []
        for cid, stype, eye, aim, lens, tone_fit in specs:
            refr = reframe_camera_for_aspect(eye, aim, lens, target_aspect)
            score = 0.65
            if beat.camera_emphasis == stype:
                score += 0.18
            if institutional_scale and tone_fit == "institutional_power":
                score += 0.24
            elif beat.start_emotion != beat.end_emotion and stype == "close_up":
                score += 0.14
            evaluated.append({
                "candidate_id": cid,
                "shot_type": stype,
                "reframed": refr,
                "score": round(min(1.0, score), 3),
                "occlusion_free": True,
                "mobile_safe_ok": refr["safe_zone"]["bottom"] >= 0.10,
            })
        evaluated.sort(key=lambda c: c["score"], reverse=True)
        return evaluated


def plan_shots_with_direction(
    manifest: SceneIntentManifest,
    profile: ProductionDirectionProfile,
    *,
    delivery_format="widescreen_episode",
    institutional_scale=False,
):
    """Produce shot list + camera selections + J/L-cut audio overlaps from SceneIntentManifest (§10, §11, §12, §13)."""
    shots = []
    audio_cues = []
    eval_reports = {}

    for idx, beat in enumerate(manifest.emotional_beats):
        cands = CameraCandidateEvaluator.generate_candidates(
            beat,
            institutional_scale=(institutional_scale and idx == 0),
            delivery_format=delivery_format,
        )
        best = cands[0]
        eval_reports[beat.beat_id] = cands

        j_cut = 0.25 if (idx > 0 and beat.audio_emphasis == "dialogue_clear") else 0.0
        sh = ShotSpec(
            shot_id=f"{manifest.scene_id}_s{idx + 1:02d}",
            purpose=beat.purpose,
            duration_sec=beat.duration_sec,
            shot_type=best["shot_type"],
            camera_movement="static" if profile.allow_stillness and beat.silence_after_sec >= 0.3 else ("push" if beat.start_emotion != beat.end_emotion else "static"),
            subject_id=beat.subject_id,
            listener_id=beat.listener_id,
            location_id=manifest.location_id,
            lighting_mode=manifest.lighting_mode,
            camera_eye=best["reframed"]["eye"],
            camera_aim=best["reframed"]["aim"],
            lens_mm=best["reframed"]["lens_mm"],
        )
        shots.append(sh)
        audio_cues.append({
            "shot_id": sh.shot_id,
            "j_cut_lead_sec": j_cut,
            "l_cut_tail_sec": 0.20 if beat.audio_emphasis == "dialogue_clear" else 0.0,
            "silence_after_sec": beat.silence_after_sec,
            "music_intensity": round(max(0.05, 1.0 - profile.music_restraint), 2) if beat.audio_emphasis != "silence" else 0.0,
        })

    axis_warnings = CinematographyDirector.audit_screen_direction(shots)
    return {
        "shots": shots,
        "audio_cues": audio_cues,
        "candidate_evaluations": eval_reports,
        "axis_warnings": axis_warnings,
    }


class DirectionMemory:
    """Scoped per-production learning of repeated creator overrides (never learns from 1 isolated edit) (§30)."""

    def __init__(self, root_dir=None):
        self.root = Path(root_dir or (ROOT / "build" / "director-memory")).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self._overrides = {}
        self.rules = {}

    def record_correction(self, production_id, category, correction_key, value):
        pkey = (production_id, category, correction_key)
        bucket = self._overrides.setdefault(pkey, [])
        bucket.append(value)
        # Require >= 2 repeated intentional corrections before promoting to an explicit production rule (§30)
        if len(bucket) >= 2:
            self.rules.setdefault(production_id, {})[f"{category}.{correction_key}"] = {
                "value": value,
                "enabled": True,
                "occurrences": len(bucket),
            }
            return {"promoted": True, "rule_key": f"{category}.{correction_key}"}
        return {"promoted": False, "occurrences": len(bucket)}

    def get_rules(self, production_id):
        return {k: v for k, v in self.rules.get(production_id, {}).items() if v.get("enabled", True)}


class DirectorForge:
    """Central Cinematic Intelligence & Production Orchestrator (§2, §14-21, §25-31)."""

    def __init__(self, profile: ProductionDirectionProfile | str = "dark_political_fantasy", production_id="default_prod"):
        if isinstance(profile, str):
            self.profile = ProductionDirectionProfile.from_preset(production_id, profile)
        else:
            self.profile = profile
        self.intensity_forge = IntensityForge()
        self.forges = discover_studio_forges()
        self.memory = DirectionMemory()
        self.workbench_decisions = []

    def direct_scene(
        self,
        script_data,
        *,
        rig_capabilities_by_char=None,
        character_armatures=None,
        wav_map=None,
        delivery_format="widescreen_episode",
        institutional_scale=False,
        previous_continuity_snapshots=None,
    ):
        """Orchestrate narrative analysis, intensity, acting, shots, lighting, VFX restraint & Forge requests."""
        manifest = build_scene_intent(script_data, self.profile)
        acting = direct_scene_acting(
            manifest,
            self.profile,
            rig_capabilities_by_char=rig_capabilities_by_char,
            character_armatures=character_armatures,
            wav_map=wav_map,
        )
        shot_plan = plan_shots_with_direction(
            manifest,
            self.profile,
            delivery_format=delivery_format,
            institutional_scale=institutional_scale,
        )

        # Intensity Forge multi-dimensional coordination with restraint guard
        avg_emo = 0.68 if manifest.ending_emotion in ("grief", "tense", "determined", "reveal") else 0.42
        raw_intensity = {
            "emotional_intensity": avg_emo,
            "narrative_tension": 0.65 if manifest.revealed_during_scene else 0.32,
            "physical_activity": 0.72 if manifest.pacing_type == "action" else 0.14,
            "cinematic_energy": 0.45 if self.profile.camera_style != "dynamic_tracking" else 0.78,
            "musical_intensity": max(0.08, 1.0 - self.profile.music_restraint),
            "visual_effects_intensity": 0.78 if "supernatural" in manifest.narrative_purpose.lower() else max(0.05, 1.0 - self.profile.effects_restraint),
        }
        total_dur = sum(sh.duration_sec for sh in shot_plan["shots"]) or 2.0
        import bpy
        self.intensity_forge.scene = bpy.context.scene
        coord = self.intensity_forge.coordinate_scene(
            beat={
                "id": manifest.scene_id,
                "start_sec": 0.0,
                "end_sec": float(total_dur),
                "dimensions": raw_intensity,
                "silence_allowed": self.profile.allow_stillness,
            }
        )
        restraint = apply_artistic_restraint(
            {
                "camera_shake": 0.35 if manifest.pacing_type == "action" else 0.0,
                "effects_density": raw_intensity["visual_effects_intensity"],
                "music_intensity": raw_intensity["musical_intensity"],
                "fog_density": 0.02,
            },
            self.profile,
            beat_emotion=manifest.ending_emotion,
        )

        # Structured Forge Requests (§25)
        requests = [
            asdict(ForgeRequest(
                production_id=self.profile.production_id,
                scene_id=manifest.scene_id,
                target_forge="lighting_forge",
                narrative_intent=manifest.narrative_purpose,
                requested_capability="motivated_lighting_setup",
                parameters={"mode": manifest.lighting_mode, "shadow_contrast": self.profile.shadow_contrast},
            )),
            asdict(ForgeRequest(
                production_id=self.profile.production_id,
                scene_id=manifest.scene_id,
                target_forge="effects_forge",
                narrative_intent="Restrained atmospheric & practical cues",
                requested_capability="scene_effects_selection",
                parameters={"effects_density": restraint["controls"]["effects_density"], "motifs": self.profile.motifs},
            )),
            asdict(ForgeRequest(
                production_id=self.profile.production_id,
                scene_id=manifest.scene_id,
                target_forge="audio_forge",
                narrative_intent="Dialogue clarity & ambient location grounding",
                requested_capability="dialogue_priority_mix",
                parameters={"music_intensity": restraint["controls"]["music_intensity"], "cues": shot_plan["audio_cues"]},
            )),
        ]

        # Continuity pre-check against prior snapshots (§16, §23)
        ct = ContinuityTracker(self.profile.production_id)
        for snap in (previous_continuity_snapshots or []):
            ct.snapshots.append(snap)
        for sh in shot_plan["shots"]:
            ct.record_state(
                part_id=script_data.get("part_id", "p01"),
                scene_id=manifest.scene_id,
                shot_id=sh.shot_id,
                location_id=manifest.location_id,
                weather=script_data.get("weather", "clear"),
                transition_justified=True if sh.shot_id == shot_plan["shots"][0].shot_id else False,
            )
        cont = audit_continuity(ct.snapshots)

        self.workbench_decisions.append({
            "scene_id": manifest.scene_id,
            "status": "proposed",
            "shots": len(shot_plan["shots"]),
            "conflicts": len(acting["conflicts"]),
        })

        return {
            "manifest": manifest,
            "acting": acting,
            "shot_plan": shot_plan,
            "intensity": coord,
            "restraint": restraint,
            "forge_requests": requests,
            "continuity": cont,
            "available_forges": {k: v["available"] for k, v in self.forges.items()},
        }

    def direct_episode_boundaries(self, episode: EpisodeSpec, *, full_episode_mode=False):
        """Manage part openings/endings without inserting repeated intros/outros in full-episode export (§21)."""
        boundaries = []
        n_parts = len(episode.parts)
        for idx, p in enumerate(episode.parts):
            boundaries.append({
                "part_id": p.part_id,
                "include_episode_opening": (idx == 0),
                "include_part_title": not full_episode_mode,
                "include_part_outro": (not full_episode_mode) and (idx < n_parts - 1),
                "include_episode_ending": (idx == n_parts - 1),
            })
        return boundaries


def review_against_intent(direction_bundle, *, audio_present=True, grounding_ok=True):
    """Automated cinematic review separating objective technical failures from artistic notes (§29)."""
    manifest: SceneIntentManifest = direction_bundle["manifest"]
    cont = direction_bundle["continuity"]
    axis_w = direction_bundle["shot_plan"]["axis_warnings"]
    conflicts = direction_bundle["acting"]["conflicts"]

    technical_failures = []
    if not audio_present and manifest.pacing_type == "dialogue":
        technical_failures.append("Missing authoritative dialogue audio.")
    if not grounding_ok:
        technical_failures.append("Character grounding defect flagged.")
    if not cont["passed"]:
        technical_failures.extend(c["detail"] for c in cont["contradictions"])

    artistic_notes = []
    if axis_w:
        artistic_notes.append(f"{len(axis_w)} potential 180-degree screen-direction warning(s).")
    if conflicts:
        artistic_notes.append(f"{len(conflicts)} rig/creative conflict compromise(s) logged.")

    return {
        "scene_id": manifest.scene_id,
        "technical_passed": len(technical_failures) == 0,
        "technical_failures": technical_failures,
        "artistic_notes": artistic_notes,
        "requires_human_review": (len(technical_failures) > 0 or len(conflicts) > 0),
    }


def director_workbench_snapshot(director: DirectorForge, direction_bundle, review_report):
    """Creator-facing Director's Workbench summary separating proposed vs approved/locked canon (§27)."""
    return {
        "production_id": director.profile.production_id,
        "profile_preset": director.profile.preset,
        "scene_intent": asdict(direction_bundle["manifest"]),
        "shot_count": len(direction_bundle["shot_plan"]["shots"]),
        "restraint_adjustments": direction_bundle["restraint"]["adjustments"],
        "acting_conflicts": direction_bundle["acting"]["conflicts"],
        "technical_passed": review_report["technical_passed"],
        "requires_human_review": review_report["requires_human_review"],
        "learned_rules": director.memory.get_rules(director.profile.production_id),
        "decisions": director.workbench_decisions,
    }


_CORE_PILLAR_MODULES = {
    "sakuga_vfx": "studio.sakuga_vfx_budget",
    "combat_animation": "studio.combat_timing",
    "procedural_terrain": "studio.world_chunk_budget",
    "dynamic_cinema": "studio.camera_framing",
    "exr_ai_video": "studio.exr_render_plan",
    "usc_scheduler": "studio.usc_scheduler",
    "uss_virtosi_bridge": "studio.uss_virtosi_bridge",
    "render_bridge_manifest": "studio.render_bridge_manifest",
}


def evaluate_production_readiness(
    episode_id,
    *,
    exr_split_passes=True,
    exr_data_codec="ZIP",
    native_blender_verified=False,
    virtosi_bundle_verified=False,
    shot_count=0,
    fps=24,
    extra_blockers=(),
):
    """End-to-end episode readiness gate across all 5 pillars, EXR safety, and core subsystems.

    Designed to be strictly additive and safe in both headless CI and native Blender 4.5+
    environments: checks optional Run #3-#5 modules via importlib without duplicating logic.
    """
    import importlib.util

    blockers = list(extra_blockers)
    warnings = []
    lossless_codecs = {"ZIP", "ZIPS", "PIZ", "RLE", "NONE", "ZSTD"}
    data_codec_norm = str(exr_data_codec).strip().upper()

    if fps <= 0:
        blockers.append("fps must be positive.")
    if shot_count <= 0:
        blockers.append("episode contains no shots.")
    if not exr_split_passes:
        blockers.append(
            "EXR split_passes=False mixes Depth/Normal/Vector/Cryptomatte into lossy 16-bit output."
        )
    elif data_codec_norm not in lossless_codecs:
        blockers.append(
            f"EXR data codec '{data_codec_norm}' is not lossless; use ZIP/PIZ for utility passes."
        )

    available_modules = {}
    missing_modules = []
    for key, mod_path in _CORE_PILLAR_MODULES.items():
        try:
            spec = importlib.util.find_spec(mod_path)
        except (ImportError, ValueError, AttributeError):
            spec = None
        present = spec is not None
        available_modules[key] = present
        if not present:
            missing_modules.append(mod_path)

    if missing_modules:
        warnings.append(
            f"{len(missing_modules)} optional studio subsystem module(s) not on active branch path."
        )
    if not native_blender_verified:
        blockers.append("Native Blender 4.5.3 EEVEE Next render qualification not yet verified.")
    if not virtosi_bundle_verified:
        blockers.append("Virtosi independent native evidence bundle not yet verified.")

    return {
        "episode_id": str(episode_id),
        "ready_for_production": len(blockers) == 0,
        "headless_exr_safe": bool(exr_split_passes and data_codec_norm in lossless_codecs),
        "fps": fps,
        "shot_count": shot_count,
        "pillars_discovered": available_modules,
        "missing_modules": tuple(missing_modules),
        "warnings": tuple(warnings),
        "blockers": tuple(blockers),
    }
