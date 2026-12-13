"""Tests for the upgraded anime environment shading, asset relinking, and visual inspector."""
import tempfile
import unittest
from pathlib import Path

import bpy
from PIL import Image

from engine.spec import read
from studio.architecture import Kit
from studio.inspector import inspect_rendered_image, inspect_stage
from studio.shading import build_texture_index, classify_role, stylize_material


class VisualPipelineTests(unittest.TestCase):
    def test_role_classification(self):
        self.assertEqual(classify_role("MI_Plaster"), "plaster")
        self.assertEqual(classify_role("MI_Brick"), "stone")
        self.assertEqual(classify_role("Bark_NormalTree"), "wood")
        self.assertEqual(classify_role("Leaves_NormalTree"), "foliage")
        self.assertEqual(classify_role("T_RoundTiles"), "roof")
        self.assertEqual(classify_role("MI_Trim_Metal"), "metal")

    def test_stylize_material_preserves_untextured_diffuse_color(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mat = bpy.data.materials.new("plaster")
        mat.diffuse_color = (0.72, 0.45, 0.21, 1.0)
        stylize_material(mat, role="plaster", quality="preview")
        self.assertTrue(mat.get("atelier_stylized"))
        node_types = {n.type for n in mat.node_tree.nodes}
        self.assertIn("SHADERTORGB", node_types)
        self.assertIn("AMBIENT_OCCLUSION", node_types)
        self.assertIn("VALTORGB", node_types)
        # Ensure procedural noise ramp preserved the warm color rather than white (0.8, 0.8, 0.8)
        ramps = [n for n in mat.node_tree.nodes if n.type == "VALTORGB"]
        colors = [tuple(el.color[:3]) for r in ramps for el in r.color_ramp.elements]
        self.assertTrue(any(c[0] > 0.55 and c[2] < 0.30 for c in colors))

    def test_kit_stylized_vs_blockout(self):
        spec = read("productions/roses/lakstin.json")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        kit_raw = Kit(spec, stylized=False)
        self.assertFalse(kit_raw.materials["plaster"].use_nodes)

        bpy.ops.wm.read_factory_settings(use_empty=True)
        kit_cel = Kit(spec, stylized=True, quality="preview")
        self.assertTrue(kit_cel.materials["plaster"].get("atelier_stylized"))

    def test_inspector_detects_magenta_and_missing_materials(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bad_png = tmp_path / "bad.png"
            good_png = tmp_path / "good.png"
            Image.new("RGB", (32, 32), (255, 0, 255)).save(bad_png)
            Image.new("RGB", (32, 32), (120, 140, 100)).save(good_png)

            bad_rep = inspect_rendered_image(bad_png)
            good_rep = inspect_rendered_image(good_png)
            self.assertGreater(bad_rep["magenta_ratio"], 0.9)
            self.assertEqual(good_rep["magenta_ratio"], 0.0)

        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        mesh = bpy.data.meshes.new("EmptyMatMesh")
        mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
        obj = bpy.data.objects.new("EmptyMatObj", mesh)
        scene.collection.objects.link(obj)
        report = inspect_stage(scene, quality="final")
        self.assertFalse(report["passed"])
        checks = {d["check"] for d in report["blocking_defects"]}
        self.assertIn("missing_materials", checks)
        self.assertIn("missing_lighting", checks)

    def test_texture_index_prefers_textures_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "FBX").mkdir()
            (root / "Textures").mkdir()
            (root / "FBX" / "T_Wood.png").write_bytes(b"fbx")
            (root / "Textures" / "T_Wood.png").write_bytes(b"tex")
            idx = build_texture_index(root)
            self.assertEqual(idx["t_wood.png"], (root / "Textures" / "T_Wood.png").resolve())


if __name__ == "__main__":
    unittest.main()
