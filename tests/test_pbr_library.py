"""Tests for Atelier Medieval Materials PBR registry and cinematic anime shader integration."""
import unittest

import bpy

from studio.pbr_library import (
    build_pbr_material,
    ensure_mesh_uvs,
    load_pbr_manifest,
    replace_simplistic_materials,
)


class TestPBRLibrary(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def test_manifest_registers_all_15_materials(self):
        reg = load_pbr_manifest()
        self.assertEqual(len(reg), 15)
        for name in ("Ivory_Plaster", "Palace_Marble", "Antique_Bronze", "Burgundy_Cloth", "Aged_Leather"):
            self.assertIn("BaseColor", reg[name]["maps"], f"Missing BaseColor for {name}")
            self.assertIn("NormalGL", reg[name]["maps"], f"Missing NormalGL for {name}")
            self.assertIn("Roughness", reg[name]["maps"], f"Missing Roughness for {name}")

    def test_build_pbr_and_anime_variants(self):
        mat_pbr = build_pbr_material("Ivory_Plaster", variant="pbr", profile="realistic_pbr")
        mat_anime = build_pbr_material("Ivory_Plaster", variant="cinematic_anime", profile="cinematic_anime")
        self.assertEqual(mat_pbr["atelier_pbr_variant"], "pbr")
        self.assertEqual(mat_anime["atelier_pbr_variant"], "cinematic_anime")
        self.assertEqual(mat_anime["atelier_material_class"], "stone")
        self.assertTrue(any(n.type == "NORMAL_MAP" for n in mat_anime.node_tree.nodes))
        self.assertTrue(any(n.type == "MAPPING" for n in mat_anime.node_tree.nodes))
        self.assertTrue(any(n.type == "HUE_SAT" for n in mat_anime.node_tree.nodes))

    def test_replace_simplistic_materials_and_uvs(self):
        bpy.ops.mesh.primitive_cube_add(size=2.0)
        obj = bpy.context.active_object
        while obj.data.uv_layers:
            obj.data.uv_layers.remove(obj.data.uv_layers[0])
        old_mat = bpy.data.materials.new("RadawnPlaster")
        old_mat.use_nodes = True
        obj.data.materials.append(old_mat)

        replaced = replace_simplistic_materials([obj], profile="cinematic_anime", variant="cinematic_anime")
        self.assertEqual(len(replaced), 1)
        self.assertEqual(replaced[0][2], "Ivory_Plaster")
        self.assertTrue(len(obj.data.uv_layers) > 0)
        self.assertEqual(obj.data.materials[0]["atelier_pbr_source"], "Ivory_Plaster")


if __name__ == "__main__":
    unittest.main()
