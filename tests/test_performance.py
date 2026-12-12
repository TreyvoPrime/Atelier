import unittest

from animation.performance import sample
from engine.spec import ROOT, digest


class PerformanceTiming(unittest.TestCase):
    def test_easing_and_holds(self):
        curve = [(1, 0), (3, 1)]
        self.assertEqual([sample(curve, t) for t in (0, 1, 2, 3, 4)], [0, 0, .5, 1, 1])
        self.assertLess(sample(curve, 1.5), .25)

    def test_approved_still_is_immutable(self):
        path = ROOT / "benchmarks/hero-final.png"
        self.assertEqual(digest(path), "0a14ae4514f26afa33511fe00bc995a5d51b41efc75e81cc17630d2155fd7f37")
