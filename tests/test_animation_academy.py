import tempfile
import unittest
from pathlib import Path
from production import animation_academy as a

class AnimationAcademyTests(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            c=a.generate(d)
            self.assertEqual(sum(len(g["candidates"]) for g in c.values()),36)
            with self.assertRaises(ValueError):
                a.fit(d)
            with self.assertRaises(ValueError):
                a.choose(d,"unseen-turn","take-01","take-02")
            for group,winner,loser in (
                ("straight","take-02","take-01"),
                ("straight","take-02","take-03"),
                ("turn","take-02","take-01"),
                ("turn","take-05","take-06"),
                ("run","take-02","take-03")):
                a.choose(d,group,winner,loser)
            with self.assertRaises(ValueError):
                a.choose(d,"straight","take-01","take-02")
            model=a.fit(d)
            self.assertEqual(model["labels"],5)
            self.assertEqual(len(model["weights"]),6)
            frozen=a.predict(d)
            self.assertEqual(set(frozen["scores"]),{"unseen-turn","unseen-trot"})
            a.choose(d,"unseen-turn","take-02","take-01")
            self.assertEqual(a.grade(d)["comparisons"],1)
            with self.assertRaises(ValueError):
                a.predict(d)
            with self.assertRaises(ValueError):
                a.generate(d)
