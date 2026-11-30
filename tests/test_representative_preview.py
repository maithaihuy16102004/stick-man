import unittest

from engine.ai_production_orchestrator import _preview_timeline


class RepresentativePreviewTests(unittest.TestCase):
    def test_preview_includes_required_evidence_and_richest_map_beat(self):
        shots = [
            {"id": "SHOT_01", "start_frame": 0, "end_frame": 180,
             "motion_rule": "hold", "overlays": []},
            {"id": "SHOT_02", "start_frame": 180, "end_frame": 390,
             "motion_rule": "beach_sector_reveal, route_progress, landing_marker_move",
             "overlays": [{"type": "data_callout"}]},
            {"id": "SHOT_03", "start_frame": 390, "end_frame": 630,
             "motion_rule": "hold", "overlays": [
                 {"type": "reference_photo", "path": "assets/research/evidence.jpg"}
             ]},
        ]
        timeline = {"fps": 30, "width": 1080, "height": 1920,
                    "shots": shots, "total_frames": 630,
                    "scene": {"map_layer": {}}}
        result = _preview_timeline(timeline, {"assets/research/evidence.jpg"})
        self.assertEqual(result["fps"], 60)
        self.assertEqual([shot["id"] for shot in result["shots"]], ["SHOT_02", "SHOT_03"])
        self.assertEqual(result["shots"][0]["start_frame"], 0)
        self.assertEqual(result["shots"][0]["end_frame"], result["shots"][1]["start_frame"])
        self.assertEqual(result["total_frames"], 900)
        self.assertEqual(result["delivery_mode"], "AI_PREVIEW_540X960_60FPS")
        self.assertEqual(result["preview_selection"]["strategy"],
                         "required_evidence_plus_richest_map_beat")


if __name__ == "__main__":
    unittest.main()
