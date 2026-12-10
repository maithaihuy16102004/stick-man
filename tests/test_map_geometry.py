import unittest

from engine.map_geometry import point_on_polyline, polygon_area, route_reveal, validate_map_config


class MapGeometryTest(unittest.TestCase):
    def test_validates_regions_and_routes(self):
        config = {
            "regions": [{"id": "land", "polygon": [[0, 0], [2, 0], [1, 1]], "elevation": .3}],
            "routes": [{"id": "flight", "points": [[0, 0], [2, 0]],
                        "reveal_start": .1, "reveal_end": .9}],
            "markers": [{"id": "city", "position": [0, 0]}],
        }
        validate_map_config(config)
        self.assertAlmostEqual(polygon_area(config["regions"][0]["polygon"]), 1.0)

    def test_rejects_degenerate_region(self):
        with self.assertRaisesRegex(ValueError, "zero area"):
            validate_map_config({"regions": [{"id": "flat", "polygon": [[0, 0], [1, 0], [2, 0]]}]})

    def test_reveal_holds_across_shots(self):
        route = {"id": "r", "reveal_shot": "SHOT_02", "reveal_start": .2, "reveal_end": .8}
        shots = ["SHOT_01", "SHOT_02", "SHOT_03"]
        self.assertEqual(route_reveal(route, "SHOT_01", shots, .9), 0)
        self.assertAlmostEqual(route_reveal(route, "SHOT_02", shots, .5), .5)
        self.assertEqual(route_reveal(route, "SHOT_03", shots, .1), 1)

    def test_polyline_sampling_uses_distance(self):
        point, tangent = point_on_polyline([[0, 0, 1], [1, 0, 1], [1, 3, 1]], .5)
        self.assertEqual(point, [1.0, 1.0, 1.0])
        self.assertEqual(tangent, [0.0, 1.0, 0.0])


if __name__ == "__main__":
    unittest.main()
