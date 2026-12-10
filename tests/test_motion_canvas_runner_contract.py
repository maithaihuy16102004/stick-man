import unittest
from pathlib import Path


class MotionCanvasRunnerContractTest(unittest.TestCase):
    def test_runner_has_no_fixed_port_episode_or_user_profile(self):
        source = (Path(__file__).parents[1] / "scripts" / "motion_canvas_render_runner.mjs").read_text(encoding="utf-8")
        self.assertIn("freePort()", source)
        self.assertIn("createBrowserContext", source)
        self.assertIn("VITE_VEBAY_EPISODE_ID", source)
        self.assertNotIn("localhost:9000", source)
        self.assertNotIn("EP_ODEONSPLATZ_1914", source)
        self.assertNotIn("--user-data-dir=C:", source)


if __name__ == "__main__":
    unittest.main()
