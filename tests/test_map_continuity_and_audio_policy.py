import tempfile
import unittest
from pathlib import Path

from engine.nasa_war_map_layer import _country_reveal
from engine.script_media_resolver import resolve_timeline_media

ROOT = Path(__file__).resolve().parents[1]


class MapContinuityAndAudioPolicyTests(unittest.TestCase):
    def test_country_border_draws_once_and_holds_after_reveal_shot(self):
        country = {"reveal_shot": "SHOT_02", "reveal_start": .2, "reveal_end": .8}
        shots = ["SHOT_01", "SHOT_02", "SHOT_03"]
        self.assertEqual(_country_reveal(country, "SHOT_01", shots, .9), 0.0)
        self.assertAlmostEqual(_country_reveal(country, "SHOT_02", shots, .5), .5)
        self.assertEqual(_country_reveal(country, "SHOT_03", shots, .0), 1.0)

    def test_legacy_auto_sfx_is_disabled_for_gemini_directed_map_shots(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            episode = Path(temporary)
            timeline = {
                "episode_id": "TEST", "fps": 60,
                "shots": [{
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 240,
                    "scene_type": "map_studio_stage", "voice": "Tuyến đường xuất hiện.",
                    "visual": "Bản đồ mở ra.", "popup": "", "sfx": [],
                    "sfx_policy": "auto", "overlays": [], "transition_in": {"kind": "whip"},
                }],
            }
            resolve_timeline_media(episode, timeline)
            self.assertEqual(timeline["shots"][0]["sfx"], [])


if __name__ == "__main__":
    unittest.main()
