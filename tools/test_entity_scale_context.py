"""Acceptance contracts for shared geographic model scale and context."""
import unittest
import tempfile
import json
from pathlib import Path
from PIL import Image
from unittest.mock import patch

from engine.entity_3d.visual_context import (
    meters_per_pixel, resolve_entity_scale, bank_for_turn, weather_allowed,
    validate_route_context,
    geo_at_screen_progress, schedule_voice_beats,
)


class EntityScaleContextTests(unittest.TestCase):
    def test_mercator_resolution_and_latitude(self):
        self.assertAlmostEqual(meters_per_pixel(0, 0), 156543.033928, places=5)
        self.assertAlmostEqual(meters_per_pixel(60, 12), meters_per_pixel(0, 12) / 2)

    def test_close_scale_uses_camera_projection(self):
        # One pixel per meter east/west, half that north/south.
        project = lambda lon, lat: (lon * 111319.490793, lat * 55659.745397)
        result = resolve_entity_scale(zoom=15, latitude=0, longitude=0,
                                      physical_span_m=80, project_fn=project, frame_width=1080)
        self.assertEqual(result.mode, "physical")
        self.assertAlmostEqual(result.size_px, 80, places=3)
        self.assertEqual(result.label, "")
        self.assertAlmostEqual(result.elevation_deg, 30, places=4)

    def test_macro_and_readability_floor_are_disclosed(self):
        macro = resolve_entity_scale(zoom=12, latitude=10, physical_span_m=30, frame_width=1080)
        self.assertEqual(macro.mode, "locator")
        self.assertEqual(macro.label, "")
        close = resolve_entity_scale(zoom=12.5, latitude=10, physical_span_m=5, frame_width=1080)
        self.assertTrue(close.enlarged)
        self.assertEqual(close.label, "")

    def test_unknown_dimensions_never_claim_real_scale(self):
        result = resolve_entity_scale(zoom=16, latitude=10, frame_width=1080)
        self.assertEqual(result.mode, "locator")
        self.assertIn("physical_span_m", result.blockers)

    def test_bank_handles_heading_wrap_and_limit(self):
        self.assertLess(abs(bank_for_turn(359, 1, .2)), 12)
        self.assertEqual(bank_for_turn(0, 100, .1), 12)
        self.assertEqual(bank_for_turn(100, 0, .1), -12)

    def test_weather_needs_narration_region_and_cloud_clearance(self):
        region = {"kind": "mua", "center": [105, 10], "radius_km": 2}
        self.assertFalse(weather_allowed(region, "Sân bay mới mở cửa.")[0])
        self.assertTrue(weather_allowed(region, "Mưa lớn làm gián đoạn giao thông.")[0])
        self.assertFalse(weather_allowed({"kind": "mua"}, "Mưa lớn.")[0])
        cloud = {**region, "kind": "may_troi", "satellite_clouds_present": True}
        self.assertFalse(weather_allowed(cloud, "Mây trên đảo.")[0])
        self.assertFalse(weather_allowed(region, "Mua máy bay mới, bao phủ vùng biển.")[0])
        self.assertFalse(weather_allowed({**region, "kind": "unknown"}, "Mưa lớn.")[0])

    def test_attack_route_requires_evidence_or_hypothetical_label(self):
        self.assertTrue(validate_route_context({"semantic": "attack", "points": [[1, 2], [2, 3]]}))
        self.assertFalse(validate_route_context({"semantic": "attack", "scenario": "hypothetical"}))
        self.assertFalse(validate_route_context({"semantic": "attack", "source_url": "https://example.org/report", "effective_date": "2026-12-01"}))

    def test_camera_crossing_scale_boundary_is_continuous(self):
        a = resolve_entity_scale(zoom=12.49999, latitude=10, physical_span_m=40, frame_width=1080)
        b = resolve_entity_scale(zoom=12.50001, latitude=10, physical_span_m=40, frame_width=1080)
        self.assertLess(abs(a.size_px - b.size_px), .01)

    def test_geo_head_matches_screen_arc_length(self):
        lon, lat = geo_at_screen_progress([(0, 0), (1, 0), (2, 0)],
                                          [(0, 0), (10, 0), (110, 0)], .5)
        self.assertAlmostEqual(lon, 1.45)
        self.assertEqual(lat, 0)

    def test_civilian_military_resolve_different_geometry(self):
        from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import _lookup_3d_spec
        self.assertNotEqual(_lookup_3d_spec("may_bay")["glb"], _lookup_3d_spec("tiem_kich_su30")["glb"])

    def test_weather_respects_title_exclusion(self):
        from engine.editor_nhieuchuyen.mapeffect_engine.geo_locked_weather import render_geo_locked_weather_layer
        im = Image.new("RGBA", (200, 400))
        weather = [{"kind": "mua", "center": [0, 0], "radius_km": 20}]
        render_geo_locked_weather_layer(im, im.size, weather, lambda x,y: (100+x*300,200+y*300), .6,
                                       narration="Mưa lớn.", protected_boxes=[(0,0,200,200)])
        self.assertIsNone(im.crop((0,0,200,200)).getbbox())
        self.assertIsNotNone(im.getbbox())

    def test_beats_retime_actual_map_objects(self):
        layers = {"moving_objects_3d": [{"asset_id": "may_bay"}], "real_routes": [{"points": [[0,0],[1,1]]}],
                  "weather": [{"kind": "may_troi"}], "chart": {"type": "bar"}}
        result = schedule_voice_beats(layers, .42, .86)
        self.assertEqual(result["moving_objects_3d"][0]["delay"], .42)
        self.assertAlmostEqual(result["moving_objects_3d"][0]["duration"], .44)
        self.assertEqual(result["weather"], [])
        self.assertNotIn("delay", layers["moving_objects_3d"][0])

    def test_invalid_aircraft_does_not_suppress_radar(self):
        result = schedule_voice_beats({"moving_objects_3d": [{"asset_id": "may_bay", "aircraft_class": "unresolved_military"}],
                                       "radar_coverages": [{"radius_km": 240}]}, .3, .8)
        self.assertFalse(result["moving_objects_3d"])
        self.assertTrue(result["radar_coverages"])

    def test_topdown_projection_gives_topdown_model(self):
        result = resolve_entity_scale(zoom=15, latitude=0, longitude=0, physical_span_m=50,
                                      frame_width=1080, project_fn=lambda x,y: (x*10000,-y*10000))
        self.assertAlmostEqual(result.elevation_deg, 90, places=4)

    def test_automatic_sea_vehicle_needs_surface_evidence(self):
        from engine.entity_3d.visual_context import audit_visual_context
        errors = audit_visual_context({"max_zoom": 10, "real_routes": [{"mode": "duong_bien", "vehicle": "tau_container"}]})
        self.assertTrue(any("route_surface_unverified" in e for e in errors))

    def test_image_review_hash_changes_with_voice(self):
        from engine.editorial_evidence import shot_evidence_sha256
        self.assertNotEqual(shot_evidence_sha256({"voice": "Đây là 2026", "asset_caption": ""}),
                            shot_evidence_sha256({"voice": "Đây là 2017", "asset_caption": ""}))

    def test_press_cdn_does_not_invent_provenance(self):
        from engine.script_link_assets import _infer_press_provenance
        result = _infer_press_provenance("https://cdnchinhphu.vn/2026/11/22/test.jpg", {"title": "Sân bay"}, "editorial")
        self.assertFalse(any(result.values()))

    def test_claim_cannot_reuse_verified_different_text(self):
        from engine.editorial_evidence import build_claim_table
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            (folder / "assets").mkdir()
            evidence = {"claims": [{"shot": "S1", "claim": "Tầm bắn 80 km", "verified": True,
                                     "source": "https://example.org", "effective_date": "2026-01-01", "supporting_excerpt": "80 km"}]}
            (folder / "assets" / "claims_verified.json").write_text(json.dumps(evidence), encoding="utf-8")
            result = build_claim_table(folder, [{"id": "S1", "voice": "Tầm bắn 240 km."}])
            self.assertEqual(result["status"], "RECHECK_REQUIRED")

    def test_mapeffect_glb_priority_and_illustrative_buildings(self):
        from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import _lookup_3d_spec, filter_non_human_assets
        from engine.entity_3d.visual_context import entity_context_errors
        self.assertEqual(_lookup_3d_spec("may_bay")["glb"], "may-bay-phan-luc")
        self.assertEqual(_lookup_3d_spec("may_bay")["physical_span_m"], 37.0)
        metro = _lookup_3d_spec("ga-metro-tren-cao")
        self.assertEqual(metro["glb"], "ga-metro-tren-cao")
        self.assertEqual(metro["physical_span_m"], 280.0)
        self.assertEqual(_lookup_3d_spec("tiem_kich_su30")["glb"], "vebay_mil_fighter_jet")
        kept = filter_non_human_assets([
            {"asset_id": "nha-ga-san-bay", "model_path": r"d:\stick-man\assets\mapeffect\models\nha-ga-san-bay.glb"},
            {"asset_id": "stickman", "model_path": ""},
        ])
        self.assertEqual([x["asset_id"] for x in kept], ["nha-ga-san-bay"])
        self.assertIn("unverified_building_location", entity_context_errors({"asset_id": "nha_hien_dai", "stationary": True}))
        self.assertEqual(
            entity_context_errors({
                "asset_id": "nha-ga-san-bay", "stationary": True, "illustrative_model": True,
                "model_path": r"d:\stick-man\assets\mapeffect\models\nha-ga-san-bay.glb",
                "identity_label": "MÔ HÌNH 3D MINH HỌA",
            }),
            [],
        )

    def test_natural_earth_surface_mask_checks(self):
        from engine.editor_nhieuchuyen.renderer import _point_on_land_ne, _point_near_land_ne
        self.assertTrue(_point_near_land_ne(103.9931, 10.1697))
        self.assertFalse(_point_on_land_ne(109.003, 16.345))

    def test_label_dedup_4zone_collision_and_weather_opacity_cap(self):
        from PIL import Image
        import numpy as np
        from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import render_moving_objects_3d_layer
        from engine.editor_nhieuchuyen.mapeffect_engine.pins_and_markers import render_pins_and_markers_layer
        from engine.editor_nhieuchuyen.mapeffect_engine.geo_locked_weather import (
            MAX_WEATHER_OPACITY,
            render_geo_locked_weather_layer,
        )
        from engine.entity_3d.visual_context import weather_allowed

        proj = lambda lon, lat: (270.0 + (lon - 105.8) * 100.0, 480.0 - (lat - 21.0) * 100.0)
        obj_cfg = [{
            "asset_id": "nha-ga-san-bay",
            "lon": 105.8,
            "lat": 21.0,
            "stationary": True,
            "illustrative_model": True,
            "model_path": r"d:\stick-man\assets\mapeffect\models\nha-ga-san-bay.glb",
            "identity_label": "MÔ HÌNH 3D MINH HỌA",
        }]
        c_with_pill = Image.new("RGBA", (540, 960), (0, 0, 0, 0))
        boxes_with: list[tuple[int, int, int, int]] = []
        render_moving_objects_3d_layer(
            c_with_pill,
            c_with_pill.size,
            obj_cfg,
            proj,
            0.55,
            cur_zoom=13.5,
            suppress_secondary_disclosure_pills=False,
            out_object_boxes=boxes_with,
        )
        c_no_pill = Image.new("RGBA", (540, 960), (0, 0, 0, 0))
        boxes_sup: list[tuple[int, int, int, int]] = []
        render_moving_objects_3d_layer(
            c_no_pill,
            c_no_pill.size,
            obj_cfg,
            proj,
            0.55,
            cur_zoom=13.5,
            suppress_secondary_disclosure_pills=True,
            out_object_boxes=boxes_sup,
        )
        self.assertTrue(boxes_sup)
        n_with = int((np.asarray(c_with_pill)[..., 3] > 20).sum())
        n_no = int((np.asarray(c_no_pill)[..., 3] > 20).sum())
        self.assertGreater(n_with, n_no)

        # Primary label dedup & AABB collision avoidance on pins
        c_pin_free = Image.new("RGBA", (540, 960), (0, 0, 0, 0))
        render_pins_and_markers_layer(
            c_pin_free,
            c_pin_free.size,
            [{"preset": "ghim_bang_ten", "variant": "vi-tri-du-an", "lon": 105.8, "lat": 21.0, "label": "SÂN BAY GIA LÂM"}],
            proj,
            0.55,
        )
        self.assertIsNotNone(c_pin_free.getbbox())
        c_pin_sup = Image.new("RGBA", (540, 960), (0, 0, 0, 0))
        render_pins_and_markers_layer(
            c_pin_sup,
            c_pin_sup.size,
            [{"preset": "ghim_bang_ten", "variant": "vi-tri-du-an", "lon": 105.8, "lat": 21.0, "label": "SÂN BAY GIA LÂM", "hide_if_collides": True}],
            proj,
            0.55,
            occupied_boxes=[(60, 200, 480, 620)],
            suppress_duplicate_primary_labels=True,
        )
        self.assertLess(int((np.asarray(c_pin_sup)[..., 3] > 20).sum()), int((np.asarray(c_pin_free)[..., 3] > 20).sum()))
        c_holo_free = Image.new("RGBA", (540, 960), (0, 0, 0, 0))
        render_pins_and_markers_layer(
            c_holo_free,
            c_holo_free.size,
            [{"preset": "ghim_hologram", "lon": 105.8, "lat": 21.0, "label": "RADAR 360 KM"}],
            proj,
            0.55,
        )
        c_holo_col = Image.new("RGBA", (540, 960), (0, 0, 0, 0))
        render_pins_and_markers_layer(
            c_holo_col,
            c_holo_col.size,
            [{"preset": "ghim_hologram", "lon": 105.8, "lat": 21.0, "label": "RADAR 360 KM", "hide_if_collides": True}],
            proj,
            0.55,
            occupied_boxes=[(40, 180, 500, 640)],
        )
        self.assertLess(int((np.asarray(c_holo_col)[..., 3] > 20).sum()), int((np.asarray(c_holo_free)[..., 3] > 20).sum()))

        # Weather gating & <= 0.30 opacity ceiling
        self.assertLessEqual(MAX_WEATHER_OPACITY, 0.30)
        ok_sea, _ = weather_allowed(
            {"kind": "song_bien", "points": [[0, 0], [1, 0], [1, 1]], "surface": "water"},
            "Tuyến cảng biển quốc tế",
        )
        bad_sea, bad_reason = weather_allowed(
            {"kind": "song_bien", "points": [[0, 0], [1, 0], [1, 1]], "surface": "water"},
            "Đường cao tốc trên cạn",
        )
        self.assertTrue(ok_sea)
        self.assertFalse(bad_sea)
        self.assertEqual(bad_reason, "weather_not_in_narration")
        c_weather = Image.new("RGBA", (320, 480), (0, 0, 0, 0))
        render_geo_locked_weather_layer(
            c_weather,
            c_weather.size,
            [{"kind": "song_bien", "center": [0, 0], "radius_km": 30, "surface": "water"}],
            lambda x, y: (160 + x * 240, 240 + y * 240),
            0.65,
            narration="Tàu rời cảng biển ra khơi.",
        )
        self.assertIsNotNone(c_weather.getbbox())
        self.assertLessEqual(int(np.asarray(c_weather)[..., 3].max()), 80)

    def test_voice_driven_multibeat_no_dead_gap_and_tts_number_expansion(self):
        from engine.entity_3d.visual_context import build_voice_driven_beat_schedule
        from engine.vieneu_provider import expand_numbers_to_vietnamese_words, normalize_vietnamese_narration

        words = [
            {"word": "Từ", "start_s": 0.1, "end_s": 0.3},
            {"word": "khu", "start_s": 1.8, "end_s": 2.1},
            {"word": "cảng", "start_s": 3.4, "end_s": 3.8},
            {"word": "3300", "start_s": 4.9, "end_s": 5.3},
            {"word": "mét", "start_s": 6.6, "end_s": 7.0},
            {"word": "xong", "start_s": 8.0, "end_s": 8.3},
        ]
        sched = build_voice_driven_beat_schedule(
            words,
            0.0,
            8.5,
            {"real_routes": [{"points": [[0, 0], [1, 1]]}], "moving_objects_3d": [{"asset_id": "may_bay"}]},
            max_dead_gap_s=2.5,
        )
        self.assertEqual(sched["beat_cadence_fps"], 60)
        self.assertLessEqual(sched["max_dead_gap_s"], 2.5)
        self.assertTrue(sched["visual_beat_events"])
        times = sorted(ev["rel_s"] for ev in sched["visual_beat_events"]) + [8.5]
        for a, b in zip(times, times[1:]):
            self.assertLessEqual(b - a, 2.5 + 1e-6)

        self.assertIn("ba nghìn ba trăm", expand_numbers_to_vietnamese_words("Chiều dài 3.300 mét."))
        self.assertIn("mười tám phẩy ba", expand_numbers_to_vietnamese_words("Tốc độ 18,3 tấn."))
        ip_kept = expand_numbers_to_vietnamese_words("[shock] Máy chủ 127.0.0.1 <|emotion_excited|> 100.")
        self.assertIn("127.0.0.1", ip_kept)
        self.assertIn("[shock]", ip_kept)
        self.assertIn("<|emotion_excited|>", ip_kept)
        self.assertIn("một trăm", ip_kept)

        norm = normalize_vietnamese_narration("APEC VIP Kaliningrad Suwałki Belarus")
        self.assertIn("Ây-pếch", norm)
        self.assertIn("Víp", norm)
        self.assertIn("Ca-li-nin-grát", norm)
        self.assertIn("Xu-oan-ki", norm)
        self.assertIn("Bê-la-rút", norm)


if __name__ == "__main__":
    unittest.main()
