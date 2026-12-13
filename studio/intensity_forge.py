"""Intensity Forge: Multidimensional Narrative, Emotional & Cinematic Coordination Engine."""
from copy import deepcopy
from dataclasses import asdict, dataclass, field
import json
from math import isfinite

import bpy

from studio.effects_forge import EffectsForge, GlobalWindField, SharedSceneState
from studio.pipeline_integration import apply_intensity_state, sync_environmental_effects
from studio.visual_dna import resolve_visual_dna


INTENSITY_DIMENSIONS = (
    "emotional_intensity",
    "narrative_tension",
    "physical_activity",
    "environmental_activity",
    "character_expression",
    "cinematic_energy",
    "musical_intensity",
    "sound_design_intensity",
    "vfx_intensity",
    "atmospheric_intensity",
    "suspense",
    "urgency",
    "wonder",
    "melancholy",
    "hope",
    "emotional_intimacy",
    "narrative_importance",
)

INTENSITY_PROFILES = {
    "dark_fantasy_drama": {"vfx_cap": 0.55, "camera_energy_cap": 0.50, "silence_affinity": 0.75, "music_density_scale": 0.85},
    "high_energy_adventure": {"vfx_cap": 0.95, "camera_energy_cap": 0.90, "silence_affinity": 0.25, "music_density_scale": 1.15},
    "peaceful_fantasy": {"vfx_cap": 0.45, "camera_energy_cap": 0.35, "silence_affinity": 0.60, "music_density_scale": 0.70},
    "mystery_suspense": {"vfx_cap": 0.40, "camera_energy_cap": 0.40, "silence_affinity": 0.85, "music_density_scale": 0.65},
    "comedy": {"vfx_cap": 0.75, "camera_energy_cap": 0.70, "silence_affinity": 0.35, "music_density_scale": 0.95},
}

PRODUCTION_PRESETS = {
    "peaceful_village_morning": {"weather": "clear", "time_of_day_hr": 8.0, "wind_speed": 0.25, "profile": "peaceful_fantasy", "dimensions": {"wonder": 0.65, "emotional_intensity": 0.30, "narrative_tension": 0.12, "environmental_activity": 0.60}},
    "crowded_marketplace": {"weather": "clear", "time_of_day_hr": 13.0, "wind_speed": 0.35, "profile": "high_energy_adventure", "dimensions": {"environmental_activity": 0.85, "physical_activity": 0.70, "musical_intensity": 0.55, "vfx_intensity": 0.35}},
    "quiet_palace_interior": {"weather": "clear", "time_of_day_hr": 15.0, "wind_speed": 0.05, "profile": "dark_fantasy_drama", "dimensions": {"emotional_intimacy": 0.75, "physical_activity": 0.12, "vfx_intensity": 0.15, "musical_intensity": 0.25}},
    "atmospheric_forest": {"weather": "mist", "time_of_day_hr": 7.5, "wind_speed": 0.45, "profile": "peaceful_fantasy", "dimensions": {"wonder": 0.80, "atmospheric_intensity": 0.68, "vfx_intensity": 0.42}},
    "rainy_city_street": {"weather": "rain", "time_of_day_hr": 17.5, "wind_speed": 0.95, "profile": "dark_fantasy_drama", "dimensions": {"melancholy": 0.72, "atmospheric_intensity": 0.82, "sound_design_intensity": 0.65}},
    "reflective_sunset": {"weather": "clear", "time_of_day_hr": 18.5, "wind_speed": 0.28, "profile": "dark_fantasy_drama", "dimensions": {"emotional_intensity": 0.78, "melancholy": 0.55, "hope": 0.45, "physical_activity": 0.18, "vfx_intensity": 0.20}},
    "emotional_conversation": {"weather": "clear", "time_of_day_hr": 16.0, "wind_speed": 0.15, "profile": "dark_fantasy_drama", "dimensions": {"emotional_intensity": 0.88, "emotional_intimacy": 0.92, "physical_activity": 0.10, "cinematic_energy": 0.18, "vfx_intensity": 0.10}},
    "mysterious_nighttime": {"weather": "fog", "time_of_day_hr": 23.0, "wind_speed": 0.40, "profile": "mystery_suspense", "dimensions": {"suspense": 0.82, "narrative_tension": 0.75, "atmospheric_intensity": 0.78, "musical_intensity": 0.30}},
    "dramatic_revelation": {"weather": "clear", "time_of_day_hr": 18.0, "wind_speed": 0.35, "profile": "dark_fantasy_drama", "dimensions": {"emotional_intensity": 0.92, "narrative_tension": 0.88, "narrative_importance": 0.96, "physical_activity": 0.22, "musical_intensity": 0.48}},
    "celebratory_gathering": {"weather": "clear", "time_of_day_hr": 19.5, "wind_speed": 0.30, "profile": "peaceful_fantasy", "dimensions": {"hope": 0.88, "wonder": 0.75, "environmental_activity": 0.80, "musical_intensity": 0.78}},
}


def _smoothstep(t):
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


class IntensityTimeline:
    """Frame-rate-independent multidimensional curve interpolator & saturation analyzer (§21, §30)."""

    def __init__(self, curves=None):
        self.curves = {dim: list((curves or {}).get(dim, [(0.0, 0.25)])) for dim in INTENSITY_DIMENSIONS}

    def set_keyframes(self, dimension, keyframes):
        if dimension not in self.curves:
            raise ValueError(f"Unknown intensity dimension '{dimension}'.")
        pts = sorted((float(t), max(0.0, min(1.0, float(v)))) for t, v in keyframes)
        if not pts:
            raise ValueError("At least one (time_sec, value) keyframe is required.")
        self.curves[dimension] = pts

    def sample(self, time_sec):
        t = float(time_sec)
        out = {}
        for dim, kfs in self.curves.items():
            if t <= kfs[0][0]:
                out[dim] = kfs[0][1]
            elif t >= kfs[-1][0]:
                out[dim] = kfs[-1][1]
            else:
                for i in range(len(kfs) - 1):
                    t0, v0 = kfs[i]
                    t1, v1 = kfs[i + 1]
                    if t0 <= t <= t1:
                        u = (t - t0) / max(1e-6, t1 - t0)
                        out[dim] = round(v0 + (v1 - v0) * _smoothstep(u), 4)
                        break
        return out

    def check_saturation(self, duration_sec=12.0, samples=24, max_high_ratio=0.65):
        """Verify emotional breathing room: avoids keeping tension/VFX pinned >= 0.85 constantly (§30)."""
        high_vfx_or_tension = 0
        dt = max(0.1, float(duration_sec)) / max(1, samples)
        for i in range(samples):
            vals = self.sample(i * dt)
            if vals["narrative_tension"] >= 0.85 and vals["vfx_intensity"] >= 0.80:
                high_vfx_or_tension += 1
        ratio = high_vfx_or_tension / max(1, samples)
        return {
            "saturated": ratio > max_high_ratio,
            "high_saturation_ratio": round(ratio, 3),
            "recommendation": "Insert calm/reflective contrast beats for pacing recovery." if ratio > max_high_ratio else "Balanced contrast.",
        }


@dataclass
class CharacterEmotionalState:
    """Persistent character-specific emotional & personality state preserved across cuts (§31)."""
    character_id: str
    personality: str = "stoic"  # stoic, expressive, anxious, gentle, guarded
    restraint: float = 0.55
    confidence: float = 0.55
    current_emotion: str = "calm"
    emotion_intensity: float = 0.25
    motivations: list = field(default_factory=list)
    history: list = field(default_factory=list)

    def react_to_beat(self, event_emotion, event_strength):
        """Translate a scene beat into an individual character reaction without homogenizing cast (§31)."""
        scale = max(0.25, 1.0 - self.restraint * 0.6)
        if self.personality == "expressive":
            scale = min(1.2, scale * 1.35)
        elif self.personality == "anxious" and event_emotion in ("concern", "fear", "tension", "uncertainty"):
            scale = min(1.2, scale * 1.3)
        self.current_emotion = event_emotion
        self.emotion_intensity = round(max(0.0, min(1.0, float(event_strength) * scale)), 3)
        self.history.append({"emotion": event_emotion, "intensity": self.emotion_intensity})
        return {
            "character_id": self.character_id,
            "emotion": self.current_emotion,
            "expression_strength": self.emotion_intensity,
            "restraint": self.restraint,
        }


def analyze_narrative_beats(beats_input, *, profile="dark_fantasy_drama", overrides=None):
    """Parse inspectable, editable narrative beats into an IntensityTimeline (§20-21)."""
    prof_cfg = INTENSITY_PROFILES.get(profile, INTENSITY_PROFILES["dark_fantasy_drama"])
    parsed_beats = []
    curves = {dim: [] for dim in INTENSITY_DIMENSIONS}

    for idx, b in enumerate(beats_input):
        btype = str(b.get("type", "conversation")).lower()
        t0 = float(b.get("start_sec", idx * 3.0))
        t1 = float(b.get("end_sec", t0 + 3.0))
        tm = 0.5 * (t0 + t1)

        base = {dim: 0.25 for dim in INTENSITY_DIMENSIONS}
        if btype in ("establishing", "peaceful_introduction"):
            base.update({"wonder": 0.72, "environmental_activity": 0.65, "narrative_tension": 0.12, "physical_activity": 0.20, "vfx_intensity": 0.30})
        elif btype in ("conversation", "emotional_discovery"):
            base.update({"emotional_intensity": 0.78, "emotional_intimacy": 0.85, "physical_activity": 0.12, "cinematic_energy": 0.18, "vfx_intensity": 0.10, "musical_intensity": 0.28})
        elif btype in ("rising_tension", "suspense", "uncertainty"):
            base.update({"narrative_tension": 0.72, "suspense": 0.78, "atmospheric_intensity": 0.65, "cinematic_energy": 0.45, "vfx_intensity": 0.30})
        elif btype in ("reveal", "troubling_news"):
            base.update({"emotional_intensity": 0.90, "emotional_intimacy": 0.82, "narrative_tension": 0.85, "narrative_importance": 0.95, "physical_activity": 0.16, "cinematic_energy": 0.25, "vfx_intensity": 0.15, "musical_intensity": 0.42})
        elif btype in ("climax",):
            base.update({"emotional_intensity": 0.95, "narrative_tension": 0.95, "narrative_importance": 1.0, "cinematic_energy": min(0.85, prof_cfg["camera_energy_cap"]), "vfx_intensity": min(0.85, prof_cfg["vfx_cap"]), "musical_intensity": 0.85})
        elif btype in ("quiet_reflection", "resolution"):
            base.update({"emotional_intensity": 0.62, "melancholy": 0.52, "hope": 0.48, "physical_activity": 0.10, "cinematic_energy": 0.12, "vfx_intensity": 0.12, "musical_intensity": 0.18})

        if overrides and b.get("id") in overrides:
            base.update(overrides[b["id"]])
        if "dimensions" in b:
            base.update(b["dimensions"])

        for dim in INTENSITY_DIMENSIONS:
            curves[dim].append((round(tm, 3), round(max(0.0, min(1.0, float(base[dim]))), 3)))

        parsed_beats.append({
            "id": b.get("id", f"beat_{idx:02d}"),
            "type": btype,
            "start_sec": t0,
            "end_sec": t1,
            "purpose": b.get("purpose", btype),
            "participants": list(b.get("participants", [])),
            "silence_allowed": btype in ("quiet_reflection", "reveal", "conversation"),
            "dimensions": base,
        })

    timeline = IntensityTimeline(curves)
    return {"profile": profile, "beats": parsed_beats, "timeline": timeline, "saturation": timeline.check_saturation(parsed_beats[-1]["end_sec"] if parsed_beats else 6.0)}


class IntensityForge:
    """Coordinated director across Director, Performance, Motion, Audio, Effects & Lighting (§18, §23-34)."""

    def __init__(self, scene=None, visual_dna=None, profile="dark_fantasy_drama"):
        self.scene = scene or bpy.context.scene
        self.dna = resolve_visual_dna(visual_dna)
        self.profile = profile

    def coordinate_scene(
        self,
        *,
        beat,
        timeline=None,
        time_sec=None,
        cast_states=(),
        effects_forge=None,
        shared_state=None,
        director_overrides=None,
    ):
        """Translate multidimensional narrative intensity into coordinated subsystem directives (§23-29, §34)."""
        t = float(time_sec if time_sec is not None else 0.5 * (beat["start_sec"] + beat["end_sec"]))
        dims = timeline.sample(t) if timeline is not None else beat.get("dimensions", {})
        quiet_emotional = (dims.get("emotional_intimacy", 0.0) >= 0.65 or dims.get("emotional_intensity", 0.0) >= 0.75) and dims.get("physical_activity", 0.0) <= 0.25

        # 1. Director Forge Directive (§23): emotional intimacy favors calm, still close framing — NOT camera shake!
        director_dir = {
            "camera_distance_bias": "close_up" if quiet_emotional else ("wide" if dims.get("wonder", 0) > 0.65 else "medium"),
            "camera_stability": round(1.0 - dims.get("cinematic_energy", 0.2) * 0.45, 3),
            "allow_handheld_shake": (not quiet_emotional) and dims.get("physical_activity", 0.0) > 0.65,
            "pacing_hold_sec": 1.6 if beat.get("silence_allowed") else 0.6,
        }
        if director_overrides:
            # Director approved instructions take strict priority (§34)
            director_dir.update(director_overrides)

        # 2. Performance & Motion Directives (§24-25): preserve audio lip-sync & ground physics
        emo_name = "sadness" if dims.get("melancholy", 0) > 0.5 else ("concern" if dims.get("narrative_tension", 0) > 0.6 else "calm")
        cast_reactions = [c.react_to_beat(emo_name, dims.get("emotional_intensity", 0.4)) for c in cast_states]
        motion_dir = {
            "walking_pace_scale": round(max(0.70, min(1.35, 0.85 + dims.get("urgency", 0.0) * 0.45)), 3),
            "gesture_amplitude": round(max(0.25, min(1.0, 0.35 + dims.get("physical_activity", 0.2) * 0.65)), 3),
            "enforce_foot_grounding": True,  # §34: intensity cannot override grounding
        }

        # 3. Audio Forge Directive (§26): dialogue intelligibility & strategic silence first
        audio_dir = {
            "dialogue_priority_duck_db": -12.0 if dims.get("emotional_intimacy", 0) > 0.5 else -8.0,
            "music_density": round(dims.get("musical_intensity", 0.3), 3),
            "intentional_silence": bool(beat.get("silence_allowed") and dims.get("musical_intensity", 0.4) < 0.25),
            "preserve_voice_performances": True,
        }

        # 4. Effects & Lighting Coordination (§27-28): no fake character glow; symbolic restraint on quiet reveals
        vfx_scale = min(0.25, dims.get("vfx_intensity", 0.2)) if quiet_emotional else dims.get("vfx_intensity", 0.35)
        bridge_res = apply_intensity_state(
            self.scene,
            self.dna,
            {
                "atmosphere": dims.get("atmospheric_intensity", 0.35),
                "lighting_contrast": 1.0 + (dims.get("narrative_tension", 0.3) - 0.3) * 0.22,
                "weather_intensity": shared_state.data.get("wetness", 0.0) if shared_state else 0.0,
                "wind_intensity": shared_state.data.get("wind_speed", 0.3) if shared_state else 0.3,
                "vfx_intensity": vfx_scale,
            },
        )
        directives = {
            "time_sec": round(t, 3),
            "beat_id": beat.get("id"),
            "quiet_emotional": quiet_emotional,
            "dimensions": dims,
            "director": director_dir,
            "performance": cast_reactions,
            "motion": motion_dir,
            "audio": audio_dir,
            "effects_bridge": bridge_res,
            "no_artificial_character_glow": True,
        }
        self.scene["atelier_intensity_directives"] = json.dumps(directives, default=str)
        return directives


def inspect_intensity_timeline(analysis, *, directives_list=()):
    """Objective Intensity Quality Inspector flagging saturation, abrupt spikes, or quiet-scene over-FX (§39)."""
    defects = []
    warnings = []
    sat = analysis.get("saturation", {})
    if sat.get("saturated"):
        defects.append({"check": "intensity_saturation", "detail": sat["recommendation"], "ratio": sat["high_saturation_ratio"]})

    tl = analysis["timeline"]
    beats = analysis["beats"]
    # Check abrupt unmotivated jumps between adjacent beats
    for i in range(len(beats) - 1):
        b0, b1 = beats[i], beats[i + 1]
        if b1["type"] not in ("reveal", "climax"):
            dv = abs(b1["dimensions"]["cinematic_energy"] - b0["dimensions"]["cinematic_energy"])
            if dv > 0.72:
                warnings.append({"check": "abrupt_intensity_jump", "from": b0["id"], "to": b1["id"], "delta": round(dv, 3)})

    for d in directives_list:
        if d.get("quiet_emotional") and d["director"].get("allow_handheld_shake"):
            defects.append({"check": "unmotivated_camera_shake_in_quiet_scene", "beat": d.get("beat_id")})
        if d.get("quiet_emotional") and d["effects_bridge"].get("vfx_intensity", 0.0) > 0.35:
            defects.append({"check": "excessive_vfx_in_quiet_scene", "beat": d.get("beat_id")})

    return {"passed": len(defects) == 0, "blocking_defects": defects, "warnings": warnings, "saturation": sat}
