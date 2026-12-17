"""Director Forge Core: Capability Discovery, Direction Profiles, Narrative Intelligence, Scene Intent & Arbitration."""
from dataclasses import asdict, dataclass, field
import importlib
import json
from pathlib import Path

from engine.spec import ROOT


BUILTIN_DIRECTION_PROFILES = {
    "dark_political_fantasy": {
        "genre": "dark_political_fantasy",
        "tone": "grounded_melancholic",
        "visual_dna_style": "cinematic_anime",
        "acting_style": "restrained_naturalistic",
        "camera_style": "deliberate_classic",
        "allow_stillness": True,
        "max_camera_shake": 0.12,
        "music_restraint": 0.78,
        "effects_restraint": 0.80,
        "shadow_contrast": 0.68,
        "editing_pace": "deliberate",
        "motifs": ["wilted_flora", "window_light_bars", "cobble_reflections"],
    },
    "lighthearted_animal_adventure": {
        "genre": "animal_adventure",
        "tone": "warm_playful",
        "visual_dna_style": "illustrative_toon",
        "acting_style": "expressive_spirited",
        "camera_style": "agile_follow",
        "allow_stillness": False,
        "max_camera_shake": 0.25,
        "music_restraint": 0.35,
        "effects_restraint": 0.45,
        "shadow_contrast": 0.32,
        "editing_pace": "brisk",
        "motifs": ["sunlit_canopy", "fluttering_leaves"],
    },
    "supernatural_mystery_drama": {
        "genre": "supernatural_mystery",
        "tone": "tense_atmospheric",
        "visual_dna_style": "cinematic_anime",
        "acting_style": "subtextual_guarded",
        "camera_style": "negative_space_push",
        "allow_stillness": True,
        "max_camera_shake": 0.18,
        "music_restraint": 0.72,
        "effects_restraint": 0.70,
        "shadow_contrast": 0.74,
        "editing_pace": "measured",
        "motifs": ["lantern_glow", "mist_threshold", "arcane_dust"],
    },
    "action_short": {
        "genre": "fantasy_action",
        "tone": "kinetic_urgent",
        "visual_dna_style": "cinematic_anime",
        "acting_style": "heightened_athletic",
        "camera_style": "dynamic_tracking",
        "allow_stillness": False,
        "max_camera_shake": 0.55,
        "music_restraint": 0.20,
        "effects_restraint": 0.25,
        "shadow_contrast": 0.62,
        "editing_pace": "fast",
        "motifs": ["slash_arcs", "ember_sparks"],
    },
}

ARBITRATION_PRIORITY = (
    "technical_validity",
    "approved_canon",
    "narrative_clarity",
    "character_performance",
    "visual_continuity",
    "artistic_quality",
    "resource_efficiency",
)

CONFLICT_CATEGORIES = (
    "camera_occlusion",
    "lighting_readability",
    "rig_capability_mismatch",
    "dialogue_duration_conflict",
    "vfx_obscures_subject",
    "continuity_contradiction",
)


def discover_studio_forges():
    """Capability-aware discovery of implemented Atelier/StoryForge systems (§2)."""
    candidates = {
        "storyforge": "storyforge.hierarchy",
        "rigging_forge": "rigging.validation",
        "architecture_forge": "forge.engine",
        "terrain_forge": "terrain.engine",
        "interior_forge": "interior.engine",
        "effects_forge": "studio.effects_forge",
        "intensity_forge": "studio.intensity_forge",
        "lighting_forge": "studio.lighting_director",
        "post_forge": "studio.post_process",
        "audio_forge": "audio.engine",
        "continuity_forge": "storyforge.continuity",
        "camera_forge": "studio.direction",
        "quality_inspector": "studio.inspector",
        "asset_vault": "studio.vault",
        "visual_dna": "studio.visual_dna",
        "genesis_usc": "director.genesis",
        "genesis_performer": "studio.genesis_performer",
        "contact_motion": "studio.contact_motion",
        "temporal_sculpting": "studio.temporal_sculpting",
        "render_bridge": "engine.render",
        "cel_shading": "materials.cel",
        "pipeline_integration": "studio.pipeline_integration",
        "inspection_chamber": "studio.inspection_chamber",
        "edit_sequencer": "studio.edit",
        "cinema_ai_manifest": "studio.cinema",
        # Explicitly verify nonexistent/planned systems are NOT faked as available
        "lore_forge_standalone": "lore.engine",
        "life_forge_standalone": "life.engine",
    }
    report = {}
    for name, mod_path in candidates.items():
        try:
            importlib.import_module(mod_path)
            report[name] = {"available": True, "module": mod_path}
        except Exception as exc:
            report[name] = {"available": False, "module": mod_path, "reason": str(exc)}
    return report


@dataclass
class ProductionDirectionProfile:
    """Persistent studio-wide creative policy for a series, film, or short (§3)."""

    production_id: str
    preset: str = "dark_political_fantasy"
    genre: str = "dark_political_fantasy"
    tone: str = "grounded_melancholic"
    visual_dna_style: str = "cinematic_anime"
    acting_style: str = "restrained_naturalistic"
    camera_style: str = "deliberate_classic"
    allow_stillness: bool = True
    max_camera_shake: float = 0.12
    music_restraint: float = 0.78
    effects_restraint: float = 0.80
    shadow_contrast: float = 0.68
    editing_pace: str = "deliberate"
    delivery_formats: list = field(default_factory=lambda: ["vertical_social", "widescreen_episode"])
    motifs: list = field(default_factory=list)
    fps: int = 24

    @classmethod
    def from_preset(cls, production_id, preset="dark_political_fantasy", **overrides):
        cfg = dict(BUILTIN_DIRECTION_PROFILES.get(preset, BUILTIN_DIRECTION_PROFILES["dark_political_fantasy"]))
        cfg.update(overrides)
        return cls(production_id=production_id, preset=preset, **cfg)


@dataclass
class EmotionalBeat:
    """Sub-scene narrative/emotional unit preventing monotonic single-mood scenes (§6)."""

    beat_id: str
    purpose: str
    duration_sec: float
    subject_id: str | None = None
    listener_id: str | None = None
    start_emotion: str = "neutral"
    end_emotion: str = "neutral"
    subtext_note: str = ""
    performance_emphasis: str = "subtle_gaze"
    camera_emphasis: str = "medium"
    audio_emphasis: str = "dialogue_clear"
    silence_after_sec: float = 0.0


@dataclass
class SceneIntentManifest:
    """Structured creative contract produced before directing or rendering a scene (§5)."""

    scene_id: str
    narrative_purpose: str
    location_id: str
    primary_characters: list = field(default_factory=list)
    secondary_characters: list = field(default_factory=list)
    starting_emotion: str = "neutral"
    ending_emotion: str = "neutral"
    audience_knows_before: list = field(default_factory=list)
    revealed_during_scene: list = field(default_factory=list)
    character_knowledge: dict = field(default_factory=dict)
    emotional_beats: list = field(default_factory=list)
    visual_focal_points: list = field(default_factory=list)
    pacing_type: str = "dialogue"
    lighting_mode: str = "exterior_daylight"
    required_forges: list = field(default_factory=list)
    required_rig_capabilities: dict = field(default_factory=dict)
    explicit_script_facts: list = field(default_factory=list)
    inferred_opportunities: list = field(default_factory=list)


def analyze_narrative_script(script_data):
    """Analyze script without inventing canon facts or rewriting approved dialogue (§4)."""
    chars = list(script_data.get("characters", []))
    beats_raw = list(script_data.get("beats", []))
    reveals = []
    explicit_facts = list(script_data.get("explicit_facts", []))
    inferred_ops = []

    for idx, b in enumerate(beats_raw):
        if b.get("reveal"):
            reveals.append({"beat_index": idx, "fact": b["reveal"]})
        if b.get("subtext"):
            inferred_ops.append({"beat_index": idx, "opportunity": f"Subtext pause/gaze shift for '{b['subtext']}'."})
        elif b.get("pause_sec", 0.0) >= 0.4:
            inferred_ops.append({"beat_index": idx, "opportunity": "Meaningful silence hold before response."})

    # Distinguish character vs audience knowledge states (§4, §23)
    audience_before = list(script_data.get("audience_knows_before", []))
    char_knowledge = dict(script_data.get("character_knowledge", {}))
    dialogue_lines = [b["dialogue"] for b in beats_raw if b.get("dialogue")]

    return {
        "scene_id": script_data.get("scene_id", "scene_01"),
        "location_id": script_data.get("location_id", "unknown_location"),
        "time_of_day": script_data.get("time_of_day", "day"),
        "pacing_type": script_data.get("pacing_type", "dialogue"),
        "characters": chars,
        "relationships": dict(script_data.get("relationships", {})),
        "motivations": dict(script_data.get("motivations", {})),
        "reveals": reveals,
        "symbolism": list(script_data.get("symbolism", [])),
        "audience_knows_before": audience_before,
        "character_knowledge": char_knowledge,
        "approved_dialogue_count": len(dialogue_lines),
        "explicit_script_facts": explicit_facts,
        "inferred_opportunities": inferred_ops,
    }


def build_scene_intent(script_data, profile: ProductionDirectionProfile):
    """Convert analyzed narrative + direction profile into a structured SceneIntentManifest (§5, §6)."""
    analysis = analyze_narrative_script(script_data)
    beats = []
    raw_beats = script_data.get("beats", [])
    for idx, b in enumerate(raw_beats):
        text = str(b.get("dialogue", ""))
        est_dur = max(float(b.get("duration_sec", 2.4)), (len(text.split()) / 2.6 + 0.5) if text else 2.2)
        beats.append(
            EmotionalBeat(
                beat_id=b.get("beat_id", f"{analysis['scene_id']}_b{idx + 1:02d}"),
                purpose=b.get("purpose", b.get("kind", "dialogue")),
                duration_sec=round(est_dur, 2),
                subject_id=b.get("speaker") or b.get("subject"),
                listener_id=b.get("listener"),
                start_emotion=b.get("start_emotion", b.get("emotion", "neutral")),
                end_emotion=b.get("end_emotion", b.get("emotion", "neutral")),
                subtext_note=b.get("subtext", ""),
                performance_emphasis="look_away" if b.get("subtext") else "conversational_gaze",
                camera_emphasis=b.get("camera_emphasis", "close_up" if b.get("reveal") else b.get("kind", "medium")),
                audio_emphasis="silence" if not text and b.get("pause_sec", 0) > 0.4 else "dialogue_clear",
                silence_after_sec=float(b.get("pause_sec", 0.35 if profile.allow_stillness else 0.05)),
            )
        )

    forges = discover_studio_forges()
    active_forges = [k for k, v in forges.items() if v["available"]]
    req_rigs = {c: ["gaze", "lipsync", "posture"] for c in analysis["characters"]}

    return SceneIntentManifest(
        scene_id=analysis["scene_id"],
        narrative_purpose=script_data.get("purpose", "Advance character & story arc"),
        location_id=analysis["location_id"],
        primary_characters=analysis["characters"][:2],
        secondary_characters=analysis["characters"][2:],
        starting_emotion=beats[0].start_emotion if beats else "neutral",
        ending_emotion=beats[-1].end_emotion if beats else "neutral",
        audience_knows_before=analysis["audience_knows_before"],
        revealed_during_scene=[r["fact"] for r in analysis["reveals"]],
        character_knowledge=analysis["character_knowledge"],
        emotional_beats=beats,
        visual_focal_points=list(script_data.get("focal_points", analysis["characters"][:1])),
        pacing_type=analysis["pacing_type"],
        lighting_mode=script_data.get("lighting_mode", "interior_practical" if "interior" in analysis["location_id"].lower() else "exterior_daylight"),
        required_forges=active_forges,
        required_rig_capabilities=req_rigs,
        explicit_script_facts=analysis["explicit_script_facts"],
        inferred_opportunities=analysis["inferred_opportunities"],
    )


@dataclass
class ForgeRequest:
    """Versioned contract sent from Director Forge to any specialized Forge (§25)."""

    schema_version: str = "1.0"
    production_id: str = ""
    scene_id: str = ""
    shot_id: str = ""
    target_forge: str = ""
    narrative_intent: str = ""
    requested_capability: str = ""
    parameters: dict = field(default_factory=dict)
    fallback_policy: str = "report_and_adjust"


@dataclass
class ForgeResponse:
    """Structured execution & capability report returned to Director Forge (§25)."""

    target_forge: str
    status: str  # "ok", "degraded", "rejected"
    artifacts: list = field(default_factory=list)
    supported_capabilities: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    unresolved: list = field(default_factory=list)


def resolve_creative_conflict(category, description, *, preferred_option, fallback_option, violates_canon=False, breaks_technical_validity=False):
    """Deterministic creative arbiter ranking technical validity > canon > narrative > performance > continuity (§26)."""
    if breaks_technical_validity:
        chosen = fallback_option
        driver = "technical_validity"
    elif violates_canon:
        chosen = fallback_option
        driver = "approved_canon"
    elif category in ("camera_occlusion", "rig_capability_mismatch"):
        chosen = fallback_option
        driver = "character_performance" if category == "rig_capability_mismatch" else "technical_validity"
    elif category == "dialogue_duration_conflict":
        # Never cut approved voice recordings short; expand shot duration instead (§13)
        chosen = "expand_shot_duration_to_audio"
        driver = "narrative_clarity"
    elif category == "vfx_obscures_subject":
        chosen = "attenuate_vfx_preserve_subject"
        driver = "narrative_clarity"
    else:
        chosen = preferred_option
        driver = "artistic_quality"

    return {
        "category": category,
        "description": description,
        "resolution": chosen,
        "priority_driver": driver,
        "compromise_logged": chosen != preferred_option,
    }


def get_subsystem_manifest():
    """Return a structured capability manifest across all Atelier pillars and subsystems."""
    forges = discover_studio_forges()
    return {
        "pillars": {
            "sakuga_vfx_shaders": ["effects_forge", "intensity_forge", "cel_shading"],
            "combat_temporal_motion": ["contact_motion", "temporal_sculpting", "genesis_performer"],
            "procedural_terrain_world": ["terrain_forge", "architecture_forge", "pipeline_integration"],
            "dynamic_cinema_cameras": ["camera_forge", "storyforge", "continuity_forge"],
            "multilayer_exr_ai_video": ["render_bridge", "post_forge", "edit_sequencer", "cinema_ai_manifest", "inspection_chamber"],
        },
        "subsystems": {
            "orchestration_usc": ["genesis_usc", "genesis_performer", "storyforge", "pipeline_integration"],
            "genesis_genome": ["visual_dna", "genesis_usc"],
            "virtosi_qualification": ["quality_inspector", "inspection_chamber", "edit_sequencer"],
        },
        "discovered": forges,
    }
