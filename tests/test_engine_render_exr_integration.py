"""Integration tests for split 16-bit/32-bit MultiLayer EXR wiring in engine/render.py."""

from __future__ import annotations

import os
import sys
import types
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


class _FakeSocket:
    def __init__(self, name: str) -> None:
        self.name = name
        self.is_linked = False


class _FakeFormat:
    def __init__(self) -> None:
        self.file_format = ""
        self.color_depth = ""
        self.exr_codec = ""


class _FakeFileSlots:
    def __init__(self, owner: "_FakeNode") -> None:
        self._owner = owner
        self.names: list[str] = []

    def clear(self) -> None:
        self.names.clear()
        self._owner.inputs.clear()

    def new(self, slot_name: str) -> _FakeSocket:
        self.names.append(slot_name)
        sock = _FakeSocket(slot_name)
        self._owner.inputs[slot_name] = sock
        return sock


class _FakeNode:
    def __init__(self, node_type: str) -> None:
        self.type = {
            "CompositorNodeRLayers": "R_LAYERS",
            "CompositorNodeComposite": "COMPOSITE",
            "CompositorNodeOutputFile": "OUTPUT_FILE",
        }.get(node_type, node_type)
        self.name = node_type
        self.base_path = ""
        self.format = _FakeFormat()
        self.inputs: dict[str, _FakeSocket] = {}
        self.outputs: dict[str, _FakeSocket] = {}
        self.file_slots = _FakeFileSlots(self)
        if self.type == "COMPOSITE":
            self.inputs["Image"] = _FakeSocket("Image")
        if self.type == "R_LAYERS":
            for s in (
                "Image",
                "Depth",
                "Mist",
                "Normal",
                "Vector",
                "DiffCol",
                "Emit",
                "CryptoMaterial00",
                "CryptoObject00",
            ):
                self.outputs[s] = _FakeSocket(s)


class _FakeNodes:
    def __init__(self) -> None:
        self._items: list[_FakeNode] = []

    def __iter__(self):
        return iter(self._items)

    def get(self, name: str):
        return next((n for n in self._items if n.name == name), None)

    def new(self, node_type: str) -> _FakeNode:
        node = _FakeNode(node_type)
        self._items.append(node)
        return node


class _FakeLinks:
    def __init__(self) -> None:
        self.edges: list[tuple[str, str]] = []

    def new(self, out_sock: _FakeSocket, in_sock: _FakeSocket) -> None:
        out_sock.is_linked = True
        in_sock.is_linked = True
        self.edges.append((out_sock.name, in_sock.name))


class _FakeTree:
    def __init__(self) -> None:
        self.nodes = _FakeNodes()
        self.links = _FakeLinks()


class _FakeViewLayer:
    pass


class _FakeRender:
    def __init__(self) -> None:
        self.filepath = ""


class _FakeScene:
    def __init__(self) -> None:
        self.view_layers = [_FakeViewLayer()]
        self.use_nodes = False
        self.node_tree = _FakeTree()
        self.render = _FakeRender()


def _install_stubs():
    render_calls = []
    composite_calls = []

    bpy_mod = types.ModuleType("bpy")
    bpy_ops = types.ModuleType("bpy.ops")
    bpy_render = types.ModuleType("bpy.ops.render")
    bpy_render.render = lambda write_still=True: render_calls.append(write_still)
    bpy_ops.render = bpy_render
    bpy_mod.ops = bpy_ops
    sys.modules["bpy"] = bpy_mod

    for name, attr, fn in [
        ("cinematography.frame", "frame", lambda *a, **k: None),
        ("geometry.character", "import_character", lambda *a, **k: None),
        ("lighting.studio", "illuminate", lambda *a, **k: None),
        ("materials.cel", "shade", lambda *a, **k: None),
        ("engine.plate", "composite", lambda *a, **k: composite_calls.append((a, k))),
    ]:
        pkg_name = name.split(".")[0]
        if pkg_name not in sys.modules:
            sys.modules[pkg_name] = types.ModuleType(pkg_name)
        mod = types.ModuleType(name)
        setattr(mod, attr, fn)
        sys.modules[name] = mod

    return render_calls, composite_calls


class TestEngineRenderExrIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.render_calls, cls.composite_calls = _install_stubs()
        import importlib.util
        render_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "engine", "render.py"))
        spec = importlib.util.spec_from_file_location("atelier_engine_render_under_test", render_file)
        mod = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(mod)
        cls.er = mod

    def test_split_exr_passes_protect_utility_channels(self) -> None:
        scene = _FakeScene()
        primary = self.er.configure_exr_passes(scene, "/tmp/ep01_exr")

        color_node = scene.node_tree.nodes.get("AtelierEXROutput")
        data_node = scene.node_tree.nodes.get("AtelierEXRDataOutput")

        self.assertIs(primary, color_node)
        self.assertIsNotNone(data_node)

        self.assertEqual(color_node.format.file_format, "OPEN_EXR_MULTILAYER")
        self.assertEqual(color_node.format.color_depth, "16")
        self.assertEqual(color_node.format.exr_codec, "DWAA")
        self.assertEqual(set(color_node.file_slots.names), {"Combined", "Mist", "Albedo", "Emit"})
        self.assertTrue(color_node.base_path.endswith(os.path.join("ep01_exr", "color")))

        self.assertEqual(data_node.format.file_format, "OPEN_EXR_MULTILAYER")
        self.assertEqual(data_node.format.color_depth, "32")
        self.assertEqual(data_node.format.exr_codec, "ZIP")
        self.assertEqual(
            set(data_node.file_slots.names),
            {"Depth", "Normal", "Vector", "CryptoMaterial00", "CryptoObject00"},
        )
        self.assertTrue(data_node.base_path.endswith(os.path.join("ep01_exr", "data")))
        self.assertEqual(set(color_node.file_slots.names) & set(data_node.file_slots.names), set())
        self.assertTrue(scene.view_layers[0].use_pass_cryptomatte_object)
        self.assertEqual(scene.view_layers[0].pass_cryptomatte_depth, 6)

    def test_lossy_data_codec_rejected(self) -> None:
        scene = _FakeScene()
        with self.assertRaises(ValueError):
            self.er.configure_exr_passes(scene, "/tmp/ep01_exr", data_codec="DWAA")

    def test_legacy_single_file_opt_out_and_write_frame(self) -> None:
        scene = _FakeScene()
        node = self.er.configure_exr_passes(scene, "/tmp/legacy_exr", split_passes=False)
        self.assertEqual(len(node.file_slots.names), 9)
        self.assertIsNone(scene.node_tree.nodes.get("AtelierEXRDataOutput"))

        scene2 = _FakeScene()
        self.er.write_frame(scene2, "/tmp/out.png", {"exposure": 0.0}, "key", exr_dir="/tmp/ep02_exr")
        self.assertIsNotNone(scene2.node_tree.nodes.get("AtelierEXRDataOutput"))
        self.assertEqual(scene2.render.filepath, "/tmp/out.png")
        self.assertTrue(self.render_calls)
        self.assertTrue(self.composite_calls)


if __name__ == "__main__":
    unittest.main()
