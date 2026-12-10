import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from ai_clip_studio.map_renderer import render_map
from engine.intelligent_director import _geometry_catalog
from engine.visualization_manifest import build_visualization_manifest


class GeographicVisualizationV82Tests(unittest.TestCase):
    def test_geometry_catalog_exposes_ids_not_model_coordinates(self):
        with tempfile.TemporaryDirectory() as tmp:
            episode = Path(tmp)
            (episode / "map_data.json").write_text(json.dumps({
                "status": "READY",
                "sources": [{"id": "source_a", "source_url": "https://example.test/a",
                             "license": "CC BY 4.0"}],
                "layers": {"routes": [{"id": "route_a", "type": "pipeline",
                                         "fact_status": "verified", "source_id": "source_a",
                                         "points": [[1, 2], [3, 4], [5, 6]]}]},
            }), encoding="utf-8")
            catalog = _geometry_catalog(episode)
            route = catalog["layers"]["routes"][0]
            self.assertEqual(route["id"], "route_a")
            self.assertEqual(route["coordinate_count"], 3)
            self.assertNotIn("points", route)

    def test_one_manifest_supports_war_and_infrastructure_semantics(self):
        with tempfile.TemporaryDirectory() as tmp:
            episode = Path(tmp)
            layer = {
                "effect_data_audit": {"sources": [{
                    "id": "history", "source_url": "https://example.test/history",
                    "citation": "archive", "license": "CC BY", "sha256_verified": True,
                }]},
                "routes": [
                    {"id": "landing", "type": "naval_landing", "fact_status": "historical",
                     "source_id": "history", "points": [[-1, 50], [0, 49]],
                     "start_label": "A", "end_label": "B"},
                    {"id": "pipeline", "type": "pipeline", "fact_status": "illustrative",
                     "points": [[50, 25], [55, 24]], "disclosure_label": "SƠ ĐỒ MINH HỌA"},
                ],
            }
            events = [
                {"id": "e1", "kind": "route", "status": "COMPILED", "beat_id": "b1",
                 "shot_id": "SHOT_01", "payload": {"geometry_id": "landing", "at": 1,
                 "duration": 2, "visualization_type": "naval_landing", "direction": "forward"}},
                {"id": "e2", "kind": "route", "status": "COMPILED", "beat_id": "b2",
                 "shot_id": "SHOT_02", "payload": {"geometry_id": "pipeline", "at": 3,
                 "duration": 2, "visualization_type": "pipeline_flow", "direction": "forward"}},
            ]
            manifest = build_visualization_manifest(episode, layer, events)
            self.assertEqual(len(manifest["events"]), 2)
            self.assertEqual({item["visualization_type"] for item in manifest["events"]},
                             {"naval_landing", "pipeline_flow"})
            self.assertEqual(manifest["events"][1]["disclosure_label"], "SƠ ĐỒ MINH HỌA")

    def test_shared_renderer_reports_glow_pulses_and_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            raster = Path(tmp) / "map.jpg"
            Image.new("RGB", (640, 360), (58, 83, 68)).save(raster)
            image, report = render_map({
                "mode": "nasa_raster", "raster_path": str(raster),
                "provenance": {"source_url": "https://example.test/map",
                               "credit_line": "test", "sha256": "test"},
                "size": [360, 640],
                "framing": {"lon_min": 0, "lon_max": 10, "lat_min": 0, "lat_max": 10},
                "routes": [{"id": "flow", "points": [[1, 8], [5, 5], [9, 2]],
                            "type": "pipeline", "progress_t": 1, "pulse_phase": .4,
                            "flow_pulses": 3, "glow_profile": "subtle",
                            "start_label": "START", "end_label": "END",
                            "fact_status": "illustrative", "schematic": True}],
            })
            self.assertEqual(image.size, (360, 640))
            route = report["routes"][0]
            self.assertEqual(route["flow_pulses"], 3)
            self.assertEqual(route["glow_profile"], "subtle")
            self.assertTrue(route["endpoints_labelled"])


if __name__ == "__main__":
    unittest.main()
