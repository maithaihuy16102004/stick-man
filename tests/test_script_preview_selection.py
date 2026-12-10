"""Preview selection preserves the timing of scripted editorial events."""
from __future__ import annotations

import unittest

from build_episode import select_editorial_preview


class ScriptPreviewSelectionTests(unittest.TestCase):
    def test_rebases_editorial_effects_with_selected_shots(self) -> None:
        shots = []
        for index in range(3):
            shots.append({"id": f"SHOT_0{index + 1}", "start_frame": index * 420,
                          "end_frame": (index + 1) * 420, "voice": "lời kể",
                          "sfx": ["pop_ui"], "overlays": []})
        shots[1]["overlays"] = [{"type": "reference_photo", "path": "assets/photo.jpg"}]
        shots[2]["overlays"] = [{"type": "comparison_bars"}]
        timeline = {"fps": 60, "format": "9:16", "width": 1080, "height": 1920,
                    "total_frames": 1260, "shots": shots,
                    "scene": {"map_layer": {"routes": [{"visible_shots": ["SHOT_02"]}]}},
                    "editorial": {"effects": [
                        {"kind": "freeze_frame", "start_frame": 60, "duration_frames": 12},
                        {"kind": "freeze_frame", "start_frame": 480, "duration_frames": 12},
                    ]}}

        result = select_editorial_preview(timeline)

        self.assertEqual(result["preview_selection"]["shot_ids"], ["SHOT_02", "SHOT_03"])
        self.assertEqual([(s["start_frame"], s["end_frame"]) for s in result["shots"]],
                         [(0, 420), (420, 840)])
        self.assertEqual(result["editorial"]["effects"],
                         [{"kind": "freeze_frame", "start_frame": 60, "duration_frames": 12}])
        self.assertEqual(timeline["editorial"]["effects"][1]["start_frame"], 480)


if __name__ == "__main__":
    unittest.main()
