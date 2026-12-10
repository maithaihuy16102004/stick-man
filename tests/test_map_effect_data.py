import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from engine.map_effect_data import apply_episode_map_data

ROOT = Path(__file__).resolve().parents[1]


class MapEffectDataTests(unittest.TestCase):
    def test_factual_motion_fails_instead_of_degrading_to_zoom(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            folder = Path(temporary)
            shots = [{"id": "SHOT_01", "motion_rule": "zoom_in, route_draw"}]
            with self.assertRaisesRegex(FileNotFoundError, "route_draw"):
                apply_episode_map_data(folder, {"shots": {"SHOT_01": {}}}, shots)

    def test_safe_preflight_writes_auditable_scaffold(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            folder = Path(temporary)
            shots = [{"id": "SHOT_01", "motion_rule": "highlight, route_draw, army_advance"}]
            layer = {
                "shots": {"SHOT_01": {}},
                "markers": [{"id": "place", "lon": 1, "lat": 2,
                             "visible_shots": ["SHOT_01"]}],
            }
            result = apply_episode_map_data(folder, layer, shots, missing_policy="safe_omit")
            sidecar = json.loads((folder / "map_data.json").read_text(encoding="utf-8"))
            self.assertEqual(sidecar["status"], "NEEDS_SOURCED_GEOMETRY")
            self.assertEqual(
                {item["motion"] for item in sidecar["omissions"]},
                {"army_advance", "route_draw"},
            )
            self.assertEqual(result["effect_data_audit"]["status"], "NEEDS_SOURCED_GEOMETRY")
            self.assertTrue((folder / "reports" / "map_data_preflight.json").is_file())

    def test_verified_layers_overrides_and_nearby_marker_dedupe(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            folder = Path(temporary)
            source = folder / "source.json"
            source.write_text("[]", encoding="utf-8")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            payload = {
                "schema": "vebay.map-data.v1",
                "sources": [{
                    "id": "history", "path": "source.json", "sha256": digest,
                    "source_url": "https://example.test/source", "license": "CC0",
                    "citation": "Example source",
                }],
                "shot_overrides": {"SHOT_01": {"camera_motion": "track"}},
                "layers": {
                    "routes": [{
                        "id": "route", "fact_status": "historical", "source_id": "history",
                        "points": [[1, 1], [2, 2]], "visible_shots": ["SHOT_01"],
                    }],
                    "markers": [{
                        "id": "sourced_city", "label": "Moscow", "lon": 37.6, "lat": 55.8,
                        "fact_status": "historical", "source_id": "history",
                        "visible_shots": ["SHOT_01"],
                    }],
                },
            }
            (folder / "map_data.json").write_text(
                json.dumps(payload), encoding="utf-8"
            )
            layer = {
                "shots": {"SHOT_01": {"camera_motion": "hold"}},
                "markers": [{"id": "ai_city", "label": "Moscow", "lon": 37.6173,
                             "lat": 55.7558, "visible_shots": ["SHOT_01"]}],
            }
            result = apply_episode_map_data(
                folder, layer, [{"id": "SHOT_01", "motion_rule": "route_draw, highlight"}]
            )
            self.assertEqual(result["shots"]["SHOT_01"]["camera_motion"], "track")
            self.assertEqual([item["id"] for item in result["markers"]], ["sourced_city"])
            self.assertTrue(result["effect_data_audit"]["sources"][0]["sha256_verified"])

    def test_uncovered_effect_fails_with_shot_and_layer(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            folder = Path(temporary)
            (folder / "map_data.json").write_text(json.dumps({
                "schema": "vebay.map-data.v1", "sources": [], "layers": {},
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHOT_01:event_pulse -> events"):
                apply_episode_map_data(
                    folder, {"shots": {"SHOT_01": {}}},
                    [{"id": "SHOT_01", "motion_rule": "event_pulse"}],
                )


if __name__ == "__main__":
    unittest.main()
