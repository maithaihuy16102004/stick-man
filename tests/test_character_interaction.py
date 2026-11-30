import math
import unittest

from engine.character_interaction import event_frame, solve_arm


class ArmIKTest(unittest.TestCase):
    def test_hand_reaches_world_projected_target(self):
        solved = solve_arm((10, 20), (68, 73), 50, 50)
        self.assertTrue(solved["reachable"])
        self.assertLess(solved["error_px"], .001)
        self.assertAlmostEqual(math.dist(solved["shoulder"], solved["elbow"]), 50, places=3)
        self.assertAlmostEqual(math.dist(solved["elbow"], solved["wrist"]), 50, places=3)

    def test_unreachable_target_is_reported(self):
        solved = solve_arm((0, 0), (200, 0), 40, 40)
        self.assertFalse(solved["reachable"])
        self.assertGreater(solved["error_px"], 100)

    def test_event_starts_when_local_progress_reaches_threshold(self):
        self.assertEqual(event_frame(120, 180, .32), 140)


if __name__ == "__main__":
    unittest.main()
