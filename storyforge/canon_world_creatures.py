"""Character Canon & Reference Fidelity, Persistent World Civilizations, Supernatural Creatures, Post & Iteration Forge."""
from dataclasses import asdict, dataclass, field
import hashlib
import json
from math import radians
from pathlib import Path
from random import Random

import bpy
from mathutils import Vector
try:
    from PIL import Image, ImageStat
except ImportError:
    Image = None
    ImageStat = None

from engine.spec import ROOT
from rigging.skeleton import SecondaryMotionController, apply_semantic_skin_weights, generate_creature_skeleton
from studio.effects_forge import EffectsForge, EffectDefinition
from studio.post_process import apply_post_processing
from studio.world import fingerprint, layout


REQUIRED_REFERENCE_VIEWS = ("front", "rear", "side", "three_quarter")


def check_reference_views_consistency(view_paths: dict):
    """Detect inconsistent color palette / exposure across front, rear, side, and 3/4 character references (§3)."""
    missing = [v for v in REQUIRED_REFERENCE_VIEWS if v not in view_paths or not Path(view_paths[v]).is_file()]
    medians = {}
    for view, vp in view_paths.items():
        p = Path(vp)
        if not p.is_file():
            continue
        with Image.open(p) as im:
            rgb = im.convert("RGB").resize((64, 64))
            stat = ImageStat.Stat(rgb)
            medians[view] = [round(c, 1) for c in stat.median]

    inconsistencies = []
    if len(medians) >= 2:
        vals = list(medians.values())
        ref = vals[0]
        for vname, med in medians.items():
            diff = sum(abs(a - b) for a, b in zip(ref, med)) / 3.0
            if diff > 55.0:
                inconsistencies.append(f"View '{vname}' median palette diverges strongly from '{list(medians.keys())[0]}' (delta={diff:.1f}).")

    return {
        "complete_4_views": len(missing) == 0,
        "missing_views": missing,
        "view_medians_rgb": medians,
        "consistent": len(inconsistencies) == 0 and len(missing) == 0,
        "inconsistencies": inconsistencies,
    }


@dataclass
class CanonicalCharacter:
    """Versioned canonical character identity preserving embroidery, silhouette, rig & voice across episodes (§3)."""

    character_id: str
    display_name: str
    version: int = 1
    status: str = "draft"
    model_path: str = ""
    rig_manifest_path: str = ""
    reference_views: dict = field(default_factory=dict)
    hair_style: str = "layered"
    eye_color_hex: str = "#5b7c99"
    outfit_components: list = field(default_factory=list)
    embroidery_and_trim: list = field(default_factory=list)
    accessories: list = field(default_factory=list)
    height_m: float = 1.68
    voice_id: str = ""
    movement_profile: str = "warm_conversational"
    expression_library: list = field(default_factory=lambda: ["neutral", "warm", "sad", "determined", "surprised"])
    digest: str = ""


class CharacterCanonRegistry:
    """Stores approved canonical character definitions separately from raw source models (§3, §19)."""

    def __init__(self):
        self.characters = {}

    def register(self, char: CanonicalCharacter, *, approve=False):
        view_audit = check_reference_views_consistency(char.reference_views) if char.reference_views else {"consistent": False, "missing_views": list(REQUIRED_REFERENCE_VIEWS)}
        char.digest = fingerprint(asdict(char))
        if approve:
            char.status = "approved_canon"
        self.characters[char.character_id] = {"character": char, "reference_audit": view_audit}
        return self.characters[char.character_id]


WORLD_TIER_PROFILES = {
    "capital_prosperous": {
        "kit": "capital",
        "lighting_mode": "exterior_daylight",
        "props": ("market_stalls", "guild_banners", "stone_lanterns", "carriages", "fountain"),
        "crowd_density": "high",
        "weathering": 0.18,
    },
    "lower_district": {
        "kit": "town",
        "lighting_mode": "exterior_overcast",
        "props": ("crates", "barrels", "washing_lines", "carts", "weathered_signs"),
        "crowd_density": "medium",
        "weathering": 0.68,
    },
    "rural_hamlet": {
        "kit": "village",
        "lighting_mode": "exterior_golden_hour",
        "props": ("hay_bales", "wooden_fences", "wells", "wildflowers", "chickens"),
        "crowd_density": "low",
        "weathering": 0.52,
    },
    "wilderness_ruins": {
        "kit": "village",
        "lighting_mode": "exterior_moonlit",
        "props": ("broken_columns", "moss_boulders", "dead_trees", "fireflies"),
        "crowd_density": "none",
        "weathering": 0.85,
    },
}


class WorldCivilizationEngine:
    """Persistent Country -> Settlement -> District -> Street hierarchy with staggered NPC activity (§7, §9)."""

    def __init__(self, series_id):
        self.series_id = series_id
        self.settlements = {}

    def build_settlement(self, *, country, settlement_id, tier="capital_prosperous", seed=42, hour=11.0, weather="clear"):
        prof = WORLD_TIER_PROFILES.get(tier, WORLD_TIER_PROFILES["town" if tier == "town" else "rural_hamlet"])
        kit_kind = prof["kit"]
        spec = {
            "id": settlement_id,
            "kind": kit_kind,
            "blocks": 4 if kit_kind == "capital" else (3 if kit_kind == "town" else 2),
            "rows": 2 if kit_kind in ("capital", "town") else 1,
            "spacing": 12.0 if kit_kind == "capital" else 14.0,
            "road_width": 6.5 if kit_kind == "capital" else 4.2,
            "curve": 1.6 if kit_kind == "capital" else 2.2,
            "storeys": (2, 4) if kit_kind == "capital" else ((1, 3) if kit_kind == "town" else (1, 2)),
            "hour": float(hour),
            "weather": str(weather),
            "seed": int(seed),
            "landmark": f"{settlement_id}_plaza",
        }
        lay = layout(spec)

        # Generate varied non-synchronized NPC background schedules
        rng = Random(int(seed) + 99)
        n_npcs = 14 if prof["crowd_density"] == "high" else (7 if prof["crowd_density"] == "medium" else (3 if prof["crowd_density"] == "low" else 0))
        activities = ("walking_market", "carrying_crate", "conversing_stall", "tending_cart", "strolling")
        npcs = []
        for i in range(n_npcs):
            npcs.append({
                "npc_id": f"{settlement_id}_npc_{i + 1:02d}",
                "activity": activities[i % len(activities)],
                "phase_offset_sec": round(rng.uniform(0.0, 5.5), 2),
                "speed_scale": round(rng.uniform(0.85, 1.18), 2),
                "tint_variant": rng.randrange(8),
            })

        record = {
            "country": country,
            "settlement_id": settlement_id,
            "tier": tier,
            "lighting_mode": prof["lighting_mode"],
            "environmental_props": list(prof["props"]),
            "weathering": prof["weathering"],
            "architecture_digest": lay["source"],
            "lots": lay["lots"],
            "npcs": npcs,
            "persistent_objects": [],
        }
        self.settlements[settlement_id] = record
        return record


@dataclass
class CreatureEntity:
    """Supernatural/normal creature asset with clean separation of anatomy rig vs VFX state (§12)."""

    creature_id: str
    species: str
    anatomy_type: str = "bird"
    scale_m: float = 1.25
    is_supernatural: bool = True
    vfx_enabled: bool = True
    aura_color: list = field(default_factory=lambda: [0.28, 0.92, 0.62, 0.85])
    narrative_state: str = "present"


class SupernaturalCreatureDirector:
    """Rigs creatures properly and drives independent appearance/disappearance/illumination VFX (§12)."""

    def spawn_and_rig(self, entity: CreatureEntity, *, location=(0.0, 0.0, 0.0), visual_dna="cinematic_anime"):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.25 * entity.scale_m, location=location)
        mesh_obj = bpy.context.active_object
        mesh_obj.name = f"{entity.creature_id}_Body"
        mesh_obj.scale = (1.6, 1.1, 0.65) if entity.anatomy_type == "bird" else (0.7, 1.8, 0.75)

        rig_res = generate_creature_skeleton(
            entity.anatomy_type,
            [mesh_obj],
            name=f"{entity.creature_id}_Rig",
            scale_m=entity.scale_m,
            location=location,
        )
        if not rig_res["supported"]:
            return {"entity": asdict(entity), "supported": False, "reason": rig_res["reason"]}

        arm = rig_res["armature"]
        apply_semantic_skin_weights([mesh_obj], arm)
        SecondaryMotionController(arm).bake_frames(1, 16)

        vfx_objects = []
        if entity.is_supernatural and entity.vfx_enabled:
            fx = EffectsForge(visual_dna=visual_dna)
            aura_res = fx.spawn_particle_emitter(
                EffectDefinition(
                    effect_id=f"{entity.creature_id}_aura",
                    category="supernatural",
                    family="magical_energy",
                    source_location=list(location),
                    attachment_target=arm.name,
                    intensity=0.65,
                    scale=0.8 * entity.scale_m,
                    color_rgba=list(entity.aura_color),
                ),
                extent=(1.2 * entity.scale_m, 1.2 * entity.scale_m, 1.0 * entity.scale_m),
                frame_count=12,
            )
            vfx_objects.append(aura_res["object"].name)
            # Motivated creature illumination onto surroundings
            bpy.ops.object.light_add(type="POINT", location=(location[0], location[1], location[2] + 0.35))
            pl = bpy.context.active_object
            pl.name = f"{entity.creature_id}_SpiritLight"
            pl.parent = arm
            pl.data.energy = 85.0 * entity.scale_m
            pl.data.color = tuple(entity.aura_color[:3])
            vfx_objects.append(pl.name)

        arm["atelier_creature_id"] = entity.creature_id
        arm["atelier_creature_scale"] = entity.scale_m
        return {
            "entity": asdict(entity),
            "supported": True,
            "armature": arm,
            "mesh": mesh_obj,
            "anatomy": entity.anatomy_type,
            "bones": len(arm.data.bones),
            "vfx_objects": vfx_objects,
        }


@dataclass
class PostDeliveryConfig:
    """Primary cinematic landscape delivery profile (1920x1080 16:9 @ 24fps); portrait optional."""

    profile_name: str = "widescreen_episode"
    width: int = 1920
    height: int = 1080
    fps: int = 24
    visual_dna_style: str = "cinematic_anime"
    stems: dict = field(default_factory=lambda: {"dialogue": "", "music": "", "sfx": "", "ambience": ""})


def prepare_post_delivery(scene, cfg: PostDeliveryConfig, *, camera=None):
    """Configure scene render format, non-destructive Post Forge grading & audio stem metadata (§17)."""
    scene.render.resolution_x = int(cfg.width)
    scene.render.resolution_y = int(cfg.height)
    scene.render.fps = int(cfg.fps)
    apply_post_processing(scene, cfg.visual_dna_style, camera=camera)
    scene["atelier_delivery_profile"] = json.dumps(asdict(cfg))
    return {"resolution": [cfg.width, cfg.height], "fps": cfg.fps, "stems": list(cfg.stems.keys())}


def inspect_scene_aware_quality(*, pacing_type="dialogue", measured_motion_score=0.08, audio_present=True, grounding_ok=True, continuity_passed=True):
    """Scene-aware quality gate: intentional stillness in quiet scenes is NOT flagged as broken animation (§20)."""
    allow_still = pacing_type in ("dialogue", "emotional", "environmental")
    min_motion = 0.01 if allow_still else 0.12
    issues = []
    if not audio_present and pacing_type == "dialogue":
        issues.append("missing_dialogue_audio")
    if not grounding_ok:
        issues.append("character_grounding_defect")
    if not continuity_passed:
        issues.append("continuity_contradiction")
    if measured_motion_score < min_motion:
        issues.append("insufficient_motion_for_action_scene")
    return {
        "passed": len(issues) == 0,
        "intentional_stillness_respected": allow_still,
        "issues": issues,
        "requires_human_review": False if len(issues) == 0 else True,
    }


class IterationPipelineRunner:
    """Three-stage Iteration Forge workflow (Foundation -> Cinematic Transformation -> Precision & Polish) (§18)."""

    def __init__(self, project_id):
        self.project_id = project_id
        self.checkpoints = []

    def run_stages(self, quality_probe_fn):
        stages = ("stage_1_foundation", "stage_2_cinematic_transformation", "stage_3_precision_polish")
        final_passed = False
        for idx, st in enumerate(stages):
            res = quality_probe_fn(st)
            self.checkpoints.append({"stage": st, "step": idx + 1, "result": res})
            final_passed = bool(res.get("passed", False))
        # Never auto-approve merely because 3 stages ran (§18)
        return {
            "project_id": self.project_id,
            "stages_run": list(stages),
            "approved": final_passed,
            "checkpoints": self.checkpoints,
        }
