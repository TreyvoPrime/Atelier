"""Unit and integration tests for Effects Forge & Intensity Forge."""
import tempfile
from pathlib import Path
import unittest

import bpy

from studio.effects_forge import (
    EFFECT_MATERIAL_FAMILIES,
    EffectDefinition,
    EffectsForge,
    EffectsVault,
    GlobalWindField,
    SharedSceneState,
    get_effect_material,
    inspect_effects_stage,
    repair_effects_stage,
    select_scene_effects,
)
from studio.intensity_forge import (
    INTENSITY_DIMENSIONS,
    PRODUCTION_PRESETS,
    CharacterEmotionalState,
    IntensityForge,
    IntensityTimeline,
    analyze_narrative_beats,
    inspect_intensity_timeline,
)
from studio.visual_dna import build_visual_dna


class EffectsAndIntensityTests(unittest.TestCase):
    def test_effects_materials_wind_water_fire_vault_and_repair(self):
        dna = build_visual_dna("fx_unit", base_style="cinematic_anime")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene

        for fam in EFFECT_MATERIAL_FAMILIES:
            m = get_effect_material(fam, visual_dna=dna)
            self.assertTrue(m.get("atelier_skip_stylize"))
            self.assertEqual(m.get("atelier_effect_family"), fam)

        # Wind field & building shelter dampening
        wind = GlobalWindField(speed=2.0, direction_deg=0.0, shelter_boxes=[{"min": (-2, -2, 0), "max": (2, 2, 5)}])
        w_open = wind.sample((10.0, 0.0, 2.0), time_sec=0.5)
        w_sheltered = wind.sample((0.0, 0.0, 2.0), time_sec=0.5)
        self.assertGreater(w_open.length, w_sheltered.length * 2.0)

        with tempfile.TemporaryDirectory() as td:
            fx = EffectsForge(scene=scene, visual_dna=dna, vault=EffectsVault(Path(td) / "v"))
            water = fx.build_animated_water_surface("Lake", location=(0, 0, 0), kind="lake", wind_field=wind, frame_count=12)
            self.assertEqual(water["atelier_water_kind"], "lake")
            fire = fx.build_fire_or_smoke_effect(EffectDefinition("camp_fire", "environmental", "fire", source_location=[2, 0, 0]), wind_field=wind, frame_count=12)
            self.assertIsNotNone(fire["light"])
            self.assertIsNotNone(fx.vault.get("camp_fire"))

            # Surface interaction: clean stone should not emit idle dust; mud should emit water/mud splash
            self.assertFalse(fx.trigger_surface_interaction("stone", (0, 0, 0))["triggered"])
            self.assertTrue(fx.trigger_surface_interaction("mud", (1, 1, 0))["triggered"])

            # Deliberately drop emitter material & elevate out of bounds -> inspect must catch, repair must fix
            fire["object"].data.materials.clear()
            fire["object"].location.z = 55.0
            bad = inspect_effects_stage(scene)
            self.assertFalse(bad["passed"])
            rep = repair_effects_stage(scene, visual_dna=dna)
            self.assertTrue(rep["repaired"])

        # Intelligent Effects Director: quiet emotional scene must restrain VFX
        quiet_fx = select_scene_effects({"location_type": "palace_interior", "quiet_dialogue": True}, visual_dna=dna)
        self.assertTrue(all(e.intensity <= 0.4 for e in quiet_fx))

    def test_intensity_multidim_curves_saturation_cast_and_coordination(self):
        self.assertEqual(len(INTENSITY_DIMENSIONS), 17)
        self.assertGreaterEqual(len(PRODUCTION_PRESETS), 10)
        dna = build_visual_dna("int_unit", base_style="cinematic_anime")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene

        # Contrast arc: peaceful -> conversation -> troubling_news -> quiet_reflection
        analysis = analyze_narrative_beats([
            {"id": "b0", "type": "peaceful_introduction", "start_sec": 0.0, "end_sec": 3.0},
            {"id": "b1", "type": "conversation", "start_sec": 3.0, "end_sec": 6.0},
            {"id": "b2", "type": "troubling_news", "start_sec": 6.0, "end_sec": 9.0},
            {"id": "b3", "type": "quiet_reflection", "start_sec": 9.0, "end_sec": 12.0},
        ], profile="dark_fantasy_drama")
        self.assertFalse(analysis["saturation"]["saturated"])

        stoic = CharacterEmotionalState("Kordian", personality="stoic", restraint=0.80)
        expressive = CharacterEmotionalState("Astera", personality="expressive", restraint=0.20)
        iforge = IntensityForge(scene=scene, visual_dna=dna)
        shared = SharedSceneState(scene=scene, visual_dna=dna, weather="clear", wind_speed=0.25)

        directives = []
        for b in analysis["beats"]:
            d = iforge.coordinate_scene(beat=b, timeline=analysis["timeline"], cast_states=(stoic, expressive), shared_state=shared)
            directives.append(d)

        # Emotional conversation / reveal must keep camera still (not shaky) and differentiate character restraint
        reveal_dir = directives[2]
        self.assertTrue(reveal_dir["quiet_emotional"])
        self.assertFalse(reveal_dir["director"]["allow_handheld_shake"])
        self.assertGreater(reveal_dir["performance"][1]["expression_strength"], reveal_dir["performance"][0]["expression_strength"])
        self.assertTrue(inspect_intensity_timeline(analysis, directives_list=directives)["passed"])

        # Adversarial intensity saturation test
        sat_analysis = analyze_narrative_beats([
            {"id": f"c{i}", "type": "climax", "start_sec": i * 2.0, "end_sec": (i + 1) * 2.0, "dimensions": {"narrative_tension": 0.95, "vfx_intensity": 0.92}}
            for i in range(4)
        ], profile="high_energy_adventure")
        self.assertFalse(inspect_intensity_timeline(sat_analysis)["passed"])


if __name__ == "__main__":
    unittest.main()
