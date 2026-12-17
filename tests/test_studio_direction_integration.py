"""Integration tests for studio/direction.py pacing, 9:16 safe-zone, and hit-stop checks."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from studio.direction import validate


def _base_plan(**extra):
    plan = {
        "fps": 24,
        "blocking": {"hero": [0, 0, 0]},
        "shots": [
            {
                "id": "shot-001",
                "subject": "hero",
                "seconds": 1.2,
                "lens": 50,
                "movement": "static",
                "transition": "cut",
                "eye": [0.0, -3.0, 1.5],
                "aim": [0.0, 0.0, 1.4],
            },
            {
                "id": "shot-002",
                "subject": "hero",
                "seconds": 0.9,
                "lens": 28,
                "movement": "push",
                "distance": 0.5,
                "transition": "cut",
                "eye": [1.8, -2.5, 1.6],
                "aim": [0.0, 0.0, 1.4],
            },
        ],
    }
    plan.update(extra)
    return plan


class TestStudioDirectionIntegration(unittest.TestCase):
    def test_action_asl_warning_triggered_only_when_sluggish(self) -> None:
        fast = _base_plan(pacing="action")
        self.assertEqual([w for w in validate(fast) if "ASL" in w[1]], [])

        slow = _base_plan(pacing="action")
        slow["shots"][0]["seconds"] = 3.5
        slow["shots"][1]["seconds"] = 2.8
        warnings = validate(slow)
        self.assertTrue(any("Action ASL exceeds 2.2s" in w[1] for w in warnings))

    def test_vertical_9x16_safe_zone_warning(self) -> None:
        plan = _base_plan(delivery_format="vertical_social")
        plan["shots"][0]["subject_box"] = [0.15, 0.14, 0.72, 0.65]
        self.assertEqual([w for w in validate(plan) if "safe zone" in w[1]], [])

        plan["shots"][1]["subject_box"] = [0.15, 0.05, 0.92, 0.80]
        warnings = validate(plan)
        self.assertTrue(any(w[0] == "shot-002" and "safe zone" in w[1] for w in warnings))

    def test_hitstop_validation(self) -> None:
        ok = _base_plan()
        ok["shots"][0]["hitstop_frames"] = 4
        self.assertEqual([w for w in validate(ok) if "Hit-stop" in w[1]], [])

        long_hs = _base_plan()
        long_hs["shots"][0]["hitstop_frames"] = 12
        warnings = validate(long_hs)
        self.assertTrue(any("Hit-stop hold exceeds 8 frames" in w[1] for w in warnings))

        bad_hs = _base_plan()
        bad_hs["shots"][0]["hitstop_frames"] = -2
        with self.assertRaises(ValueError):
            validate(bad_hs)


if __name__ == "__main__":
    unittest.main()
