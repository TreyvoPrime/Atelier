import json
from pathlib import Path
import tempfile
import unittest

from studio.fursona import Creature, preset, field_mesh, audit, weights
from production.fursona import build


class FursonaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes={name:field_mesh(preset(name),64) for name in ("black_wolf","phoenix")}

    def test_mesh_integrity(self):
        for name,(v,f,b) in self.meshes.items():
            with self.subTest(name=name):
                r=audit(v,f,b)
                self.assertGreater(r["quads"],200)
                self.assertTrue(r["finite"])
                for key in ("boundary_edges","nonmanifold_edges","unused_vertices","degenerate_faces"):
                    self.assertEqual(r[key],0)

    def test_anatomy(self):
        wolf={b["name"] for b in self.meshes["black_wolf"][2]}
        bird={b["name"] for b in self.meshes["phoenix"][2]}
        self.assertIn("front.L.paw",wolf)
        self.assertIn("wing.R.lower",bird)
        self.assertNotIn("wing.R.lower",wolf)
        self.assertNotIn("front.L.paw",bird)

    def test_weights(self):
        for v,f,b in self.meshes.values():
            for ws in weights(v[::17],b):
                self.assertLessEqual(len(ws),3)
                self.assertAlmostEqual(sum(w for _,w in ws),1)
                self.assertTrue(all(w>=0 for _,w in ws))

    def test_determinism(self):
        v,f,b=field_mesh(preset("black_wolf"),64)
        self.assertEqual((v,f,b),self.meshes["black_wolf"])

    def test_invalid(self):
        p=preset("black_wolf")
        from dataclasses import replace
        for change in (dict(family="insect"),dict(length=float("nan")),dict(id="../bad"),
                       dict(accent=(0,2,0)),dict(spirit="yes")):
            with self.assertRaises(ValueError):
                replace(p,**change)
        with self.assertRaises(ValueError):
            field_mesh(p,101)

    def test_recipe_digest(self):
        self.assertEqual(preset("phoenix").digest(64),preset("phoenix").digest(64))
        self.assertNotEqual(preset("phoenix").digest(64),preset("phoenix").digest(65))

    def test_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"review"
            result=build(preset("black_wolf"),out,64)
            self.assertEqual(result["approval"],"unapproved")
            self.assertTrue((out/"creature.obj").is_file())
            self.assertTrue((out/"rig.json").is_file())
            self.assertEqual(json.loads((out/"manifest.json").read_text())["recipe_digest"],result["recipe_digest"])
            with self.assertRaises(FileExistsError):
                build(preset("black_wolf"),out,64)


if __name__=="__main__":
    unittest.main()
