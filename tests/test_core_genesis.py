"""Pure integration checks for the legacy Genesis adapter."""
import unittest
from director.genesis import compile_universal_scene, VERSION_V2
from director.score import Invalid
from studio.semantic_world import SemanticWorld, SemanticCharacter, SemanticObject


class CoreGenesisTests(unittest.TestCase):
    def test_midwalk_gaze_uses_sampled_position(self):
        world=SemanticWorld(characters=[SemanticCharacter("a",position=(0,0,0)),
                                        SemanticCharacter("b",position=(0,10,0))])
        spec={"version":VERSION_V2,"fps":24,"frames":25,"actions":[
            {"actor":"a","action":"walk","target":"b","start":1,"end":21,
             "params":{"destination":[0,8,0]}},
            {"actor":"a","action":"look","target":"b","start":11,"end":12}]}
        plan=compile_universal_scene(spec,world)
        self.assertAlmostEqual(plan.resolved_gaze["a:look:11"]["distance_m"],6)
        self.assertEqual(world.characters["a"].position,(0,0,0))

    def test_overlap_and_unknown_gaze(self):
        world=SemanticWorld(characters=[SemanticCharacter("a")])
        spec={"version":VERSION_V2,"frames":30,"actions":[
            {"actor":"a","action":"walk","target":"destination","start":1,"end":20,
             "params":{"destination":[0,4,0]}},
            {"actor":"a","action":"walk","target":"destination","start":10,"end":30,
             "params":{"destination":[0,8,0]}}]}
        with self.assertRaises(Invalid): compile_universal_scene(spec,world)
        spec["actions"]=[{"actor":"a","action":"look","target":"unknown","start":1,"end":4}]
        with self.assertRaises(Invalid): compile_universal_scene(spec,world)

    def test_fingerprint_and_unsupported(self):
        world=SemanticWorld(characters=[SemanticCharacter("a")])
        spec={"version":VERSION_V2,"frames":10,"actions":[
            {"actor":"a","action":"turn","target":"","start":1,"end":10}]}
        a=compile_universal_scene(spec,world)
        self.assertTrue(a.unsupported_cases)
        world.characters["a"].position=(1,0,0)
        b=compile_universal_scene(spec,world)
        self.assertNotEqual(a.fingerprint,b.fingerprint)
