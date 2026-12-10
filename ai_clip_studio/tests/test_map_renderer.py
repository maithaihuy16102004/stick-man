"""Unit tests for ai_clip_studio.map_renderer (stdlib unittest).

Run:  python3 -m unittest discover -s ai_clip_studio/tests -v
from ~/workspace/agent/
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ai_clip_studio.map_renderer import (
    DATASETS,
    MODERN_BOUNDARY_NOTE,
    MapSpecError,
    MissingHistoricalMapData,
    _project,
    _route_points_up_to,
    load_dataset,
    parse_svg_paths,
    render_map,
)

EUROPE_FRAMING = {"lon_min": -12, "lon_max": 45,
                  "lat_min": 34, "lat_max": 72}


class TestModernMode(unittest.TestCase):
    def test_modern_renders_real_polygons(self):
        img, rep = render_map({"mode": "modern", "size": (480, 270),
                               "framing": EUROPE_FRAMING})
        self.assertEqual(img.size, (480, 270))
        self.assertGreater(rep["regions_count"], 40)
        self.assertIn("Germany", rep["regions_drawn"])
        self.assertIn("France", rep["regions_drawn"])
        self.assertFalse(rep["rectangular_cards"])

    def test_modern_boundary_note_everywhere(self):
        _, rep = render_map({"mode": "modern", "size": (480, 270),
                             "framing": EUROPE_FRAMING})
        self.assertEqual(rep["boundary_note"], MODERN_BOUNDARY_NOTE)
        self.assertIn("Public domain", rep["dataset"]["license"])
        self.assertIn("Natural Earth", rep["dataset"]["dataset"])

    def test_highlight_and_labels(self):
        _, rep = render_map({
            "mode": "modern", "size": (480, 270),
            "framing": EUROPE_FRAMING,
            "highlight": [{"region": "Germany", "color": (232, 180, 90)}],
            "labels": [{"text": "Đức", "region": "Germany"},
                       {"text": "Paris", "lon": 2.35, "lat": 48.86}]})
        self.assertIn("Đức", rep["labels_drawn"])
        self.assertIn("Paris", rep["labels_drawn"])
        # No duplicate default label for an explicitly labelled region.
        self.assertNotIn("Germany", rep["labels_drawn"])

    def test_dataset_registry_has_provenance(self):
        entry = DATASETS["natural_earth_110m_europe"]
        self.assertEqual(entry["status"], "embedded")
        self.assertEqual(entry["coverage"], "modern")
        data = load_dataset("natural_earth_110m_europe")
        self.assertEqual(len(data["features"]), 51)
        self.assertIn("provenance", data)


class TestHistoricalMode(unittest.TestCase):
    def test_missing_dataset_fails_loudly(self):
        with self.assertRaises(MissingHistoricalMapData) as ctx:
            render_map({"mode": "historical", "year": 1914})
        message = str(ctx.exception)
        self.assertIn("CShapes", message)
        self.assertIn("historical-basemaps", message)
        self.assertIn("CC BY-NC-SA", message)

    def test_supplied_dataset_renders_with_provenance(self):
        geojson = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"NAME": "Test Empire"},
                "geometry": {"type": "Polygon", "coordinates": [[
                    [0, 0], [10, 0], [10, 8], [0, 8], [0, 0]]]},
            }],
        }
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as fh:
            json.dump(geojson, fh)
            path = fh.name
        img, rep = render_map({
            "mode": "historical", "year": 1914, "dataset_path": path,
            "provenance": {"dataset": "Test fixture",
                           "source_url": "fixture",
                           "license": "fixture-only"},
            "size": (480, 270),
            "framing": {"lon_min": -2, "lon_max": 12,
                        "lat_min": -2, "lat_max": 10}})
        self.assertIn("Test Empire", rep["regions_drawn"])
        self.assertEqual(rep["dataset"]["license"], "fixture-only")
        self.assertIn("1914", rep["boundary_note"])

    def test_unverified_historical_dataset_flagged(self):
        geojson = {"type": "FeatureCollection", "features": [{
            "type": "Feature", "properties": {"NAME": "X"},
            "geometry": {"type": "Polygon", "coordinates": [[
                [0, 0], [5, 0], [5, 5], [0, 5], [0, 0]]]},
        }]}
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as fh:
            json.dump(geojson, fh)
            path = fh.name
        _, rep = render_map({
            "mode": "historical", "year": 1914, "dataset_path": path,
            "size": (320, 180),
            "framing": {"lon_min": -1, "lon_max": 6,
                        "lat_min": -1, "lat_max": 6}})
        self.assertIn("unverified", rep["dataset"]["license"])


class TestSuppliedMode(unittest.TestCase):
    def test_svg_paths_render(self):
        img, rep = render_map({
            "mode": "supplied", "size": (480, 270),
            "svg_paths": [{"region": "Testland",
                           "d": "M 0 0 L 10 0 L 10 8 L 0 8 Z"}],
            "framing": {"lon_min": -2, "lon_max": 12,
                        "lat_min": -2, "lat_max": 10}})
        self.assertIn("Testland", rep["regions_drawn"])

    def test_svg_unsupported_command_rejected(self):
        with self.assertRaises(MapSpecError):
            parse_svg_paths([{"region": "X",
                              "d": "M 0 0 C 1 1 2 2 3 3 Z"}])

    def test_svg_degenerate_polygon_rejected(self):
        with self.assertRaises(MapSpecError):
            parse_svg_paths([{"region": "X", "d": "M 0 0 L 1 1 Z"}])

    def test_supplied_needs_geometry(self):
        with self.assertRaises(MapSpecError):
            render_map({"mode": "supplied"})

    def test_unknown_mode_rejected(self):
        with self.assertRaises(MapSpecError):
            render_map({"mode": "3d"})

    def test_bad_framing_rejected(self):
        with self.assertRaises(MapSpecError):
            render_map({"mode": "modern", "framing": {"lon_min": 0}})


class TestRouteAndProjection(unittest.TestCase):
    def test_route_progress_from_timeline_sync(self):
        _, rep = render_map({
            "mode": "modern", "size": (480, 270),
            "framing": EUROPE_FRAMING,
            "route": {"points": [[0, 50], [10, 50]],
                      "timeline_sync": {"t": 3.0, "duration": 12.0}}})
        self.assertEqual(rep["route"]["progress_t"], 0.25)
        self.assertTrue(rep["route"]["schematic"])

    def test_route_progress_clamped(self):
        _, rep = render_map({
            "mode": "modern", "size": (480, 270),
            "framing": EUROPE_FRAMING,
            "route": {"points": [[0, 50], [10, 50]],
                      "progress_t": 2.5}})
        self.assertEqual(rep["route"]["progress_t"], 1.0)

    def test_route_subpolyline(self):
        pts = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
        start = _route_points_up_to(pts, 0.0)
        self.assertEqual(start, [pts[0]])
        half = _route_points_up_to(pts, 0.5)
        self.assertEqual(half[-1], (10.0, 0.0))
        full = _route_points_up_to(pts, 1.0)
        self.assertEqual(full, pts)

    def test_projection_monotonic_and_centred(self):
        size = (1920, 1080)
        x0, _ = _project(-12, 50, EUROPE_FRAMING, size)
        x1, _ = _project(45, 50, EUROPE_FRAMING, size)
        self.assertLess(x0, x1)
        _, y_south = _project(0, 34, EUROPE_FRAMING, size)
        _, y_north = _project(0, 72, EUROPE_FRAMING, size)
        self.assertGreater(y_south, y_north)  # north is up
        # The map is centred: equal margins left/right.
        self.assertAlmostEqual(x0, size[0] - x1, delta=2.0)


class TestNasaRasterWarMap(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.raster = Path(self.temp.name) / "world.jpg"
        # Equirectangular fixture: ocean-like base with distinct hemispheres.
        image = Image.new("RGB", (720, 360), (14, 50, 88))
        for x in range(360):
            for y in range(80, 280):
                image.putpixel((x, y), (42, 96, 54))
        image.save(self.raster)
        self.provenance = {
            "source_url": "https://science.nasa.gov/fixture",
            "credit_line": "NASA Earth Observatory",
            "sha256": "fixture-sha256",
        }
        self.boundaries = Path(self.temp.name) / "countries.geojson"
        self.boundaries.write_text(json.dumps({
            "type": "FeatureCollection", "features": [{
                "type": "Feature",
                "properties": {"ADMIN": "Fixtureland", "ADM0_A3": "FIX"},
                "geometry": {"type": "Polygon", "coordinates": [[
                    [0, 0], [20, 0], [20, 20], [0, 20], [0, 0],
                ]]},
            }],
        }), encoding="utf-8")

    def test_raster_map_owns_geography_not_blender(self):
        image, report = render_map({
            "mode": "nasa_raster", "raster_path": str(self.raster),
            "provenance": self.provenance, "size": [480, 240],
            "framing": {"lon_min": -180, "lon_max": 180, "lat_min": -90, "lat_max": 90},
            "routes": [{"id": "advance", "type": "advance", "points": [[10, 20], [60, 40]],
                        "progress_t": .5, "color": [255, 70, 30]}],
            "markers": [{"lon": 10, "lat": 20, "label": "A"}],
        })
        self.assertEqual(image.size, (480, 240))
        self.assertEqual(report["render_source"], "PIL raster compositor")
        self.assertFalse(report["blender_map_geometry"])
        self.assertEqual(report["routes"][0]["progress_t"], .5)
        self.assertIn("A", report["labels_drawn"])

    def test_war_map_control_zone_front_and_event(self):
        _, report = render_map({
            "mode": "nasa_raster", "raster_path": str(self.raster),
            "provenance": self.provenance, "size": [480, 240],
            "framing": {"lon_min": -20, "lon_max": 80, "lat_min": 0, "lat_max": 50},
            "control_zones": [{"id": "zone_a", "polygon": [[0, 5], [20, 5], [20, 20], [0, 20]]}],
            "front_lines": [{"id": "front_a", "points": [[10, 5], [20, 30]]}],
            "events": [{"id": "impact_a", "lon": 15, "lat": 18, "progress_t": .6}],
        })
        self.assertEqual(report["control_zones"], [{"id": "zone_a", "progress_t": 1.0}])
        self.assertEqual(report["front_lines"], [{"id": "front_a", "progress_t": 1.0}])
        self.assertEqual(report["events"], ["impact_a"])

    def test_raster_requires_provenance(self):
        with self.assertRaisesRegex(MapSpecError, "provenance"):
            render_map({"mode": "nasa_raster", "raster_path": str(self.raster)})

    def test_globe_projection_is_nasa_not_blender(self):
        image, report = render_map({
            "mode": "nasa_raster", "raster_path": str(self.raster),
            "provenance": self.provenance, "size": [360, 640],
            "projection": "globe", "center_lon": 120, "center_lat": 30,
        })
        self.assertEqual(image.size, (360, 640))
        self.assertEqual(report["projection"], "globe")
        self.assertFalse(report["blender_map_geometry"])

    def test_vectors_splines_spread_and_military_assets(self):
        _, report = render_map({
            "mode": "nasa_raster", "raster_path": str(self.raster),
            "provenance": self.provenance, "size": [480, 360],
            "framing": {"lon_min": -5, "lon_max": 30, "lat_min": -5, "lat_max": 30},
            "boundary_dataset_path": str(self.boundaries),
            "boundary_provenance": {"dataset": "fixture", "source_url": "fixture",
                                    "license": "fixture", "sha256": "fixture"},
            "countries": [{"iso_a3": "FIX", "color": [200, 40, 40]}],
            "routes": [{"id": "curve", "points": [[0, 0], [8, 13], [20, 20]],
                        "progress_t": .7, "smooth": True}],
            "territory_spreads": [{"id": "spread", "polygon": [[0, 0], [20, 0], [20, 20], [0, 20]],
                                   "origin": [5, 5], "progress_t": .65,
                                   "fact_status": "hypothetical"}],
            "military_assets": [
                {"id": "plane", "kind": "aircraft", "path": [[0, 20], [10, 14], [20, 8]],
                 "drop_target": [18, 6], "progress_t": .8, "fact_status": "hypothetical"},
                {"id": "tank", "kind": "tank", "path": [[0, 2], [10, 8]],
                 "progress_t": .5, "fact_status": "hypothetical"},
            ],
        })
        self.assertEqual(report["countries_drawn"][0]["adm0_a3"], "FIX")
        self.assertGreater(report["routes"][0]["render_points"],
                           report["routes"][0]["authored_points"])
        self.assertEqual(report["territory_spreads"][0]["fact_status"], "hypothetical")
        self.assertEqual({item["kind"] for item in report["military_assets"]},
                         {"aircraft", "tank"})

    def test_flag_texture_is_clipped_to_sourced_country_polygon(self):
        flag = Path(self.temp.name) / "flag.png"
        texture = Image.new("RGB", (300, 180), (210, 30, 40))
        ImageDraw.Draw(texture).rectangle((0, 90, 300, 180), fill=(20, 80, 190))
        texture.save(flag)
        _, report = render_map({
            "mode": "nasa_raster", "raster_path": str(self.raster),
            "provenance": self.provenance, "size": [480, 360],
            "framing": {"lon_min": -5, "lon_max": 30, "lat_min": -5, "lat_max": 30},
            "boundary_dataset_path": str(self.boundaries),
            "boundary_provenance": {"dataset": "fixture", "source_url": "fixture",
                                    "license": "fixture", "sha256": "fixture"},
            "countries": [{"iso_a3": "FIX", "flag_path": str(flag),
                           "flag_sha256_verified": True, "flag_reveal_t": .65,
                           "flag_alpha": 170}],
        })
        country = report["countries_drawn"][0]
        self.assertTrue(country["flag_clipped"])
        self.assertEqual(country["flag_reveal_t"], .65)

    def test_medium_lod_draws_procedural_topdown_vehicle(self):
        _, report = render_map({
            "mode": "nasa_raster", "raster_path": str(self.raster),
            "provenance": self.provenance, "size": [480, 360],
            "framing": {"lon_min": -5, "lon_max": 20, "lat_min": -5, "lat_max": 20},
            "military_assets": [{
                "id": "tank_drawn", "kind": "tank",
                "path": [[0, 2], [10, 8]], "progress_t": .5,
                "fact_status": "hypothetical", "lod": "topdown", "asset_width": 140,
            }],
        })
        rendered = report["military_assets"][0]
        self.assertEqual(rendered["render_mode"], "procedural_topdown")
        self.assertEqual(rendered["design"], "tank_modern")

    def test_topdown_lod_rejects_unknown_kind(self):
        with self.assertRaisesRegex(MapSpecError, "no top-down military design"):
            render_map({
                "mode": "nasa_raster", "raster_path": str(self.raster),
                "provenance": self.provenance, "size": [480, 360],
                "framing": {"lon_min": -5, "lon_max": 20, "lat_min": -5, "lat_max": 20},
                "military_assets": [{
                    "id": "unknown", "kind": "unknown_vehicle",
                    "path": [[0, 2], [10, 8]], "progress_t": .5,
                    "fact_status": "hypothetical", "lod": "topdown",
                }],
            })


if __name__ == "__main__":
    unittest.main()
