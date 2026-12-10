import unittest

from engine.gemini_asset_generator import _normalize_longitude_window
from ai_clip_studio.map_renderer import _validate_world_framing


class GeminiMapDirectionTests(unittest.TestCase):
    def test_normalizes_positive_dateline_window_without_losing_span(self):
        self.assertEqual(_normalize_longitude_window(150, 205), (125.0, 180.0))

    def test_normalizes_wrapped_dateline_window_without_losing_span(self):
        self.assertEqual(_normalize_longitude_window(160, -155), (135.0, 180.0))

    def test_normalizes_alaska_window_against_western_edge(self):
        self.assertEqual(_normalize_longitude_window(-205, -145), (-180.0, -120.0))

    def test_preserves_regular_window(self):
        self.assertEqual(_normalize_longitude_window(5, 35), (5.0, 35.0))

    def test_renderer_defensively_fits_compiler_drift_at_dateline(self):
        framing = _validate_world_framing({
            "lon_min": 159.75, "lon_max": 181.25,
            "lat_min": -55.0, "lat_max": -25.0,
        })
        self.assertEqual(framing["lon_max"], 180.0)
        self.assertAlmostEqual(framing["lon_max"] - framing["lon_min"], 21.5)


if __name__ == "__main__":
    unittest.main()
