import unittest
from pathlib import Path

from PIL import Image

from engine.overlay_engine import OVERLAYS, compose


class AreaComparisonDispatchTest(unittest.TestCase):
    def test_registered_overlay_accepts_common_compose_signature(self):
        canvas = Image.new("RGBA", (540, 960), "#101722")
        overlay = {"type": "area_comparison", "title": "DIỆN TÍCH",
                   "items": [{"label": "A", "value": 10}, {"label": "B", "value": 5}]}
        OVERLAYS["area_comparison"](canvas, overlay, .5, 1.0, {})

    def test_map_frame_compose_dispatches_area_comparison(self):
        overlay = {"type": "area_comparison", "title": "DIỆN TÍCH",
                   "delay": 0, "reveal": .1, "end": 1,
                   "items": [{"label": "A", "value": 10},
                             {"label": "B", "value": 5}]}
        timeline = {
            "width": 540, "height": 960, "fps": 60,
            "scene": {"map_layer": {"source": "NASA"}},
            "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 60,
                       "scene_type": "map_studio_stage", "overlays": [overlay]}],
        }
        background = Image.new("RGB", (540, 960), "#101722")
        frame = compose(background, timeline, Path("."), {}, [0.0] * 60, 30,
                        {"geographic_base_ready": True})
        self.assertEqual(frame.size, (540, 960))
        self.assertEqual(frame.mode, "RGB")
