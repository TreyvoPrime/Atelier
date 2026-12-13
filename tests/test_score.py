import unittest

from director.score import REGISTRY, Invalid, compile_score
from production.letter_score import DATA, read


class IntentTests(unittest.TestCase):
    def setUp(self):
        self.recipe = read(DATA / "score.json")
        self.bindings = read(DATA / "bindings.json")

    def compile(self):
        return compile_score(self.recipe, self.bindings)

    def cue(self, name):
        return next(c for c in self.recipe["actions"] if c["action"] == name)

    def reject(self, code):
        with self.assertRaises(Invalid) as error:
            self.compile()
        self.assertEqual(error.exception.issue["code"], code)

    def test_operator_order(self):
        reference = self.compile()
        self.recipe["actions"].reverse()
        self.assertEqual(reference, self.compile())
        self.assertEqual(set(REGISTRY), {c.action for c in reference.cues})

    def test_nonfinite(self):
        self.cue("express")["strength"] = float("nan")
        self.reject("strength")

    def test_bad_timing(self):
        self.cue("walk")["end"] = 110
        self.reject("order")

    def test_ownership_gap(self):
        self.cue("place")["start"] += 1
        self.reject("ownership")

    def test_missing_hand(self):
        del self.bindings["actors"]["Kordian"]["hand"]
        self.reject("binding")

    def test_changed_take(self):
        self.cue("speak")["end"] += 1
        self.reject("voice")

    def test_unknown(self):
        self.cue("reach")["action"] = "teleport"
        self.reject("unsupported")

    def test_no_inherited_prop(self):
        self.recipe["actions"] = [
            c for c in self.recipe["actions"] if c["action"] not in ("grasp", "place")
        ]
        self.reject("dependency")

    def test_art_change_invalidates(self):
        ref = self.compile()
        self.bindings["style"]["lighting"]["Bounce"] += 1
        self.assertNotEqual(ref.fingerprint, self.compile().fingerprint)

    def test_wrong_format(self):
        self.recipe["version"] = "future"
        self.reject("schema")

    def test_comparison_different_inputs(self):
        from director.comparison import compare

        run = {
            "operator": "fixture-a",
            "brief_sha256": "test",
            "interventions": 0,
            "custom_lines": 0,
            "execution": {
                "dependencies": {"mesh": "one"},
                "seconds": 2,
                "state": "review_only",
                "score": {"fingerprint": "plan"},
            },
        }
        second = dict(run, operator="fixture-b")
        self.assertTrue(compare([run, second])[1]["same_plan"])
        second["brief_sha256"] = "changed"
        with self.assertRaises(Invalid):
            compare([run, second])

    def test_bounded_correction(self):
        from director.comparison import corrections

        plan = corrections([(25, "freeze")], {"a": (1, 24), "b": (25, 50)}, {"b": 2})
        self.assertEqual(list(plan), ["b"])
        self.assertEqual(plan["b"]["action"], "escalate")
