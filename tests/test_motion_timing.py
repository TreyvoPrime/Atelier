import unittest
from studio.motion_timing import travel_progress, swing_progress, swing_lift, step_schedule, root_progress


class MotionTimingTests(unittest.TestCase):
    def test_progress(self):
        points = [travel_progress(i / 100) for i in range(101)]
        self.assertEqual((points[0], points[-1]), (0, 1))
        self.assertTrue(all(a <= b for a, b in zip(points, points[1:])))
        self.assertAlmostEqual(points[50], 0.5)
        for i in range(101):
            self.assertAlmostEqual(points[i] + points[100-i], 1)

    def test_eases_velocity(self):
        self.assertLess(travel_progress(0.001), 0.000001)
        self.assertLess(1 - travel_progress(0.999), 0.000001)
        self.assertEqual(travel_progress(0.3, 0), 0.3)

    def test_swing(self):
        self.assertEqual(swing_progress(0), 0)
        self.assertEqual(swing_progress(1), 1)
        self.assertAlmostEqual(swing_progress(0.5), 0.5)
        self.assertAlmostEqual(swing_lift(0.5, 0.07), 0.07)
        self.assertAlmostEqual(swing_lift(1, 0.07), 0)
        self.assertLess(swing_progress(0.001), 1e-7)

    def test_root_progress(self):
        self.assertEqual(root_progress(0, 12), 0)
        self.assertEqual(root_progress(12, 12), 1)
        self.assertAlmostEqual(root_progress(3, 12), (3-0.5)/11)
        self.assertLess(root_progress(0.001, 12), 1e-8)

    def test_schedule(self):
        phases = step_schedule(1, 97, 12)
        self.assertEqual(len(phases), 97)
        self.assertEqual((phases[0], phases[-1]), (0, 12))
        self.assertLessEqual(max(b-a for a,b in zip(phases, phases[1:])), 1/3)

    def test_reject_invalid(self):
        for f, args in [(step_schedule, (1, 10, 12)),
                        (step_schedule, (1, 1, 2)),
                        (step_schedule, (1, 100, 2, 0.5)),
                        (travel_progress, (float('nan'),)),
                        (swing_lift, (0.5, -0.1))]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                f(*args)


if __name__ == '__main__':
    unittest.main()
