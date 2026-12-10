import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from engine.geographic_integrity import audit_geographic_integrity
from engine.director_animation_compiler import _sequence_focal_overlays
from engine.map_effect_data import apply_episode_map_data


class GeographicIntegrityTests(unittest.TestCase):
    def test_focal_overlays_are_sequenced_instead_of_stacked(self):
        overlays = {"SHOT_01": [
            {"type": "data_callout", "delay": .04, "end": .84, "reveal": .18},
            {"type": "kinetic_headline", "delay": .08, "end": .92, "reveal": .18},
            {"type": "flag_badge", "delay": .02, "end": .98},
        ]}

        _sequence_focal_overlays(overlays)

        callout, headline, badge = overlays["SHOT_01"]
        self.assertLessEqual(callout["end"], headline["delay"])
        self.assertGreaterEqual(headline["delay"], .26)
        self.assertEqual(badge["delay"], .02)

    def _episode(self):
        temporary = tempfile.TemporaryDirectory()
        folder = Path(temporary.name)
        relative = "assets/boundaries.geojson"
        boundary = folder / relative
        boundary.parent.mkdir(parents=True)
        payload = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"ADMIN": "Norway", "ADM0_A3": "NOR"},
                    "geometry": {"type": "Polygon", "coordinates": [[
                        [4.0, 58.0], [12.0, 58.0], [12.0, 71.0],
                        [4.0, 71.0], [4.0, 58.0],
                    ]]},
                },
                {
                    "type": "Feature",
                    "properties": {"ADMIN": "Testland", "ADM0_A3": "TST"},
                    "geometry": {"type": "Polygon", "coordinates": [[
                        [20.0, 0.0], [30.0, 0.0], [30.0, 10.0],
                        [20.0, 10.0], [20.0, 0.0],
                    ]]},
                },
            ],
        }
        boundary.write_text(json.dumps(payload), encoding="utf-8")
        digest = hashlib.sha256(boundary.read_bytes()).hexdigest()
        disputed_relative = "assets/disputed.geojson"
        disputed = folder / disputed_relative
        disputed.write_text(json.dumps({
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"BRK_NAME": "Test Disputed"},
                "geometry": {"type": "Polygon", "coordinates": [[
                    [40.0, 40.0], [41.0, 40.0], [41.0, 41.0],
                    [40.0, 41.0], [40.0, 40.0],
                ]]},
            }],
        }), encoding="utf-8")
        disputed_digest = hashlib.sha256(disputed.read_bytes()).hexdigest()
        flag_relative = "assets/norway_flag.svg"
        flag_file = folder / flag_relative
        flag_file.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
        flag_digest = hashlib.sha256(flag_file.read_bytes()).hexdigest()
        timeline = {"scene": {"map_layer": {
            "boundary_dataset": relative,
            "boundary_provenance": {
                "source_url": "https://example.test/boundaries.geojson",
                "license": "test fixture",
                "sha256": digest,
            },
            "disputed_areas_dataset": disputed_relative,
            "disputed_areas_provenance": {
                "source_url": "https://example.test/disputed.geojson",
                "license": "test fixture",
                "sha256": disputed_digest,
            },
            "countries": [{"name": "Norway", "iso_a3": "NOR", "flag_path": flag_relative, "flag_sha256": flag_digest}],
            "routes": [{
                "id": "flight_1", "type": "flight_path",
                "fact_status": "illustrative", "schematic": True,
                "disclosure_label": "SƠ ĐỒ MINH HỌA",
                "points": [[2.0, 55.0], [14.0, 55.0]],
            }],
            "markers": [{"id": "oslo", "lon": 10.75, "lat": 59.91}],
        }}}
        return temporary, folder, timeline

    def test_verified_country_checksum_and_wgs84_geometry_pass(self):
        temporary, folder, timeline = self._episode()
        self.addCleanup(temporary.cleanup)
        report = audit_geographic_integrity(folder, timeline)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["checks"]["boundary_checksum_verified"])

    def test_pseudo_country_or_duplicate_polygon_fails(self):
        temporary, folder, timeline = self._episode()
        self.addCleanup(temporary.cleanup)
        timeline["scene"]["map_layer"]["countries"].append(
            {"name": "Norway Flag Badge", "iso_a3": "NOR"}
        )
        with self.assertRaisesRegex(ValueError, "GEOGRAPHIC_INTEGRITY_FAILED"):
            audit_geographic_integrity(folder, timeline)

    def test_illustrative_route_requires_visible_disclosure(self):
        temporary, folder, timeline = self._episode()
        self.addCleanup(temporary.cleanup)
        route = timeline["scene"]["map_layer"]["routes"][0]
        route.pop("disclosure_label")
        with self.assertRaisesRegex(ValueError, "visible schematic disclosure"):
            audit_geographic_integrity(folder, timeline)

    def test_shipping_middle_leg_cannot_cross_land(self):
        temporary, folder, timeline = self._episode()
        self.addCleanup(temporary.cleanup)
        timeline["scene"]["map_layer"]["routes"] = [{
            "id": "bad_shipping", "type": "shipping_flow",
            "fact_status": "illustrative", "schematic": True,
            "disclosure_label": "SƠ ĐỒ MINH HỌA",
            "points": [[15.0, 5.0], [19.0, 5.0], [31.0, 5.0], [35.0, 5.0]],
        }]
        with self.assertRaisesRegex(ValueError, "crosses land"):
            audit_geographic_integrity(folder, timeline)

    def test_sidecar_geometry_preserves_compiled_route_animation(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        (folder / "map_data.json").write_text(json.dumps({
            "schema": "vebay.map-data.v1",
            "sources": [],
            "layers": {"routes": [{
                "id": "route_1", "type": "flight",
                "fact_status": "illustrative", "schematic": True,
                "disclosure_label": "SƠ ĐỒ MINH HỌA",
                "points": [[10.0, 60.0], [8.0, 50.0]],
                "visible_shots": ["SHOT_01"],
            }]},
        }), encoding="utf-8")
        layer = {"routes": [{
            "id": "route_1", "type": "flight",
            "fact_status": "illustrative", "schematic": True,
            "disclosure_label": "SƠ ĐỒ MINH HỌA",
            "points": [[0.0, 0.0], [1.0, 1.0]],
            "visible_shots": ["SHOT_01"],
            "reveal_shot": "SHOT_01", "reveal_start": .12,
            "reveal_end": .72, "marker_kind": "aircraft",
            "head_marker": True, "entity_scale": .82,
        }]}
        merged = apply_episode_map_data(
            folder, layer,
            [{"id": "SHOT_01", "motion_rule": "route_draw"}],
            missing_policy="strict",
        )
        route = merged["routes"][0]
        self.assertEqual(route["points"], [[10.0, 60.0], [8.0, 50.0]])
        self.assertEqual(route["marker_kind"], "aircraft")
        self.assertEqual(route["reveal_start"], .12)
        self.assertEqual(route["reveal_end"], .72)


if __name__ == "__main__":
    unittest.main()
