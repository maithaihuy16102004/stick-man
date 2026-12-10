import json
import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine import editorial_overlays_v18 as ov18
from engine import geographic_integrity, overlay_engine
from engine.sfx_engine import materialize_episode_sfx
from tools.vebay18_benchmark import audit_camera_continuity


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_EP = ROOT / "episodes" / "EP_QA10_01_JAPAN_KOREA"


class Vebay18NegativeTests(unittest.TestCase):
    def test_missing_boundary_dataset_is_explicitly_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_NEG_01"
            ep.mkdir()
            timeline = {"scene": {"map_layer": {"countries": [{"name": "Japan", "iso_a3": "JPN"}]}}}
            with self.assertRaisesRegex(ValueError, "GEOGRAPHIC_INTEGRITY_FAILED"):
                geographic_integrity.audit_geographic_integrity(ep, timeline)

    def test_shipping_route_crossing_non_canal_land_fails_while_panama_canal_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_NEG_02"
            (ep / "assets" / "natural_earth").mkdir(parents=True)
            ne_src = SAMPLE_EP / "assets" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
            ne_dst = ep / "assets" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
            shutil.copy2(ne_src, ne_dst)
            sample_tl = json.loads((SAMPLE_EP / "episode_timeline.json").read_text(encoding="utf-8"))
            prov = dict(sample_tl["scene"]["map_layer"]["boundary_provenance"])

            base_layer = {
                "boundary_dataset": "assets/natural_earth/ne_10m_admin_0_countries.geojson",
                "boundary_provenance": prov,
                "countries": [],
            }
            # Non-canal land crossing across central South America MUST fail
            bad_tl = {"scene": {"map_layer": {**base_layer, "routes": [{
                "id": "bad_ship", "type": "shipping", "fact_status": "verified", "source_id": "natural_earth_country",
                "points": [[-82.0, -5.0], [-75.0, -5.0], [-50.0, -5.0], [-30.0, -5.0]],
            }]}}}
            with self.assertRaisesRegex(ValueError, "crosses land"):
                geographic_integrity.audit_geographic_integrity(ep, bad_tl)

            # Documented Panama Canal passage MUST pass
            panama_tl = {"scene": {"map_layer": {**base_layer, "routes": [{
                "id": "panama_pass", "type": "shipping", "fact_status": "verified", "source_id": "natural_earth_country",
                "canal_corridors": ["panama_canal"],
                "points": [[-81.0, 10.5], [-79.92, 9.35], [-79.55, 8.92], [-80.5, 7.2]],
            }]}}}
            rep = geographic_integrity.audit_geographic_integrity(ep, panama_tl)
            self.assertEqual(rep["status"], "PASS")

    def test_unsupported_overlay_and_missing_sfx_fail_loudly(self):
        canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 255))
        tl = {
            "width": 1080, "height": 1920, "fps": 60,
            "scene": {"character_render_mode": "DISABLED", "map_layer": {"asset": "x"}},
            "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 60,
                       "scene_type": "map_studio_stage", "overlays": [{"type": "nonexistent_fx"}]}],
        }
        with self.assertRaisesRegex(ValueError, "unsupported overlay type"):
            overlay_engine.compose(canvas, tl, SAMPLE_EP, {}, [0.0] * 60, 10, {"geographic_base_ready": True})
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                materialize_episode_sfx(Path(tmp), {"definitely_missing_cue_xyz"}, ROOT)

    def test_documentary_photo_rejects_escape_and_missing_file(self):
        canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 255))
        with self.assertRaises(FileNotFoundError):
            ov18.documentary_photo_callout(canvas, SAMPLE_EP, {"path": "../../etc/passwd"}, 1.0, 1.0)
        with self.assertRaises(FileNotFoundError):
            ov18.documentary_photo_callout(canvas, SAMPLE_EP, {"path": "assets/missing_photo.jpg"}, 1.0, 1.0)

    def test_camera_continuity_flags_globe_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_NEG_CAM"
            (ep / "reports").mkdir(parents=True)
            tl = {
                "fps": 60,
                "scene": {"map_layer": {"shots": {
                    "SHOT_01": {"projection": "globe", "range_start": 18000000},
                    "SHOT_02": {"projection": "globe", "range_start": 20000000},
                }}},
                "shots": [
                    {"id": "SHOT_01", "start_frame": 0, "end_frame": 180},
                    {"id": "SHOT_02", "start_frame": 180, "end_frame": 360},
                ],
            }
            rep = audit_camera_continuity(ep, tl)
            self.assertEqual(rep["status"], "FAIL")
            self.assertTrue(any("Globe reset" in d["defect"] for d in rep["defects"]))

    def test_camera_continuity_matches_30fps_trace_by_shot_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_NEG_CAM_30FPS"
            (ep / "reports").mkdir(parents=True)
            tl = {
                "fps": 60,
                "scene": {"map_layer": {"shots": {
                    "SHOT_01": {"projection": "globe", "range_start": 19000000, "framing_end": {"lon_min": 0, "lon_max": 20, "lat_min": 40, "lat_max": 55}},
                    "SHOT_02": {"projection": "equirectangular", "framing_start": {"lon_min": 0, "lon_max": 20, "lat_min": 40, "lat_max": 55}},
                }}},
                "shots": [
                    {"id": "SHOT_01", "start_frame": 0, "end_frame": 180},
                    {"id": "SHOT_02", "start_frame": 180, "end_frame": 360},
                ],
            }
            # Simulated 30fps browser trace where SHOT_02 starts at rendered frame 90 (not 180)
            (ep / "reports" / "cinematic_earth_browser.json").write_text(json.dumps({
                "camera_trace": [
                    {"frame": 89, "shot": "SHOT_01", "lon": 10.0, "lat": 47.5, "range": 3500000},
                    {"frame": 90, "shot": "SHOT_02", "lon": 48.0, "lat": 47.5, "range": 3500000},
                ]
            }), encoding="utf-8")
            rep = audit_camera_continuity(ep, tl)
            self.assertEqual(rep["status"], "FAIL")
            self.assertTrue(any(d["frame"] == 90 and "SHOT_02 boundary" in d["defect"] for d in rep["defects"]))

            # Smooth handoff at frame 90 passes
            (ep / "reports" / "cinematic_earth_browser.json").write_text(json.dumps({
                "camera_trace": [
                    {"frame": 89, "shot": "SHOT_01", "lon": 10.0, "lat": 47.5, "range": 3500000},
                    {"frame": 90, "shot": "SHOT_02", "lon": 10.2, "lat": 47.6, "range": 3520000},
                ]
            }), encoding="utf-8")
            rep_ok = audit_camera_continuity(ep, tl)
            self.assertEqual(rep_ok["status"], "PASS")

    def test_equal_area_projection_gives_true_australia_vs_greenland_ratio(self):
        ne = SAMPLE_EP / "assets" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
        shapes = ov18.compute_equal_area_shapes(str(ne), "AUS", "GRL")
        ratio = shapes["AUS"]["area_km2"] / shapes["GRL"]["area_km2"]
        # True area ratio is ~3.55 (Australia ~7.69M km2 vs Greenland ~2.16M km2)
        self.assertGreater(ratio, 3.2)
        self.assertLess(ratio, 3.9)

    def test_new_v18_overlays_render_within_safe_zone(self):
        for fn, cfg in (
            (ov18.map_tape_label, {"text": "SILFRA RIFT", "x": 0.5, "y": 0.4, "pin_x": 0.48, "pin_y": 0.52}),
            (ov18.tectonic_divergence, {"x": 0.5, "y": 0.45}),
            (ov18.scientific_flow_field, {"mode": "el_nino", "_lifetime_t": 0.6}),
            (ov18.timezone_calendar_gag, {"_lifetime_t": 0.7}),
            (ov18.canal_lock_diagram, {"_lifetime_t": 0.55}),
        ):
            canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            fn(canvas, cfg, 1.0, 1.0)
            bounds = canvas.getchannel("A").getbbox()
            self.assertIsNotNone(bounds, fn.__name__)
            self.assertGreaterEqual(bounds[0], 100, fn.__name__)
            self.assertGreaterEqual(bounds[1], 280, fn.__name__)
            self.assertLessEqual(bounds[2], 980, fn.__name__)
            self.assertLessEqual(bounds[3], 1545, fn.__name__)

    def test_v18_and_caption_overlays_scale_cleanly_to_540p_animatic(self):
        from engine.overlay_engine import (
            data_callout, keyword_badge, location_data_label, progress_hud, semantic_caption, teaser_strip,
        )
        lane_sets = [
            [
                ("hud", progress_hud, {"current": 1, "total": 3, "label": "CÔNG TRÌNH THẾ KỶ", "top": 0.155}),
                ("teaser", teaser_strip, {"text": "TỐC ĐỘ ĐƯỜNG SẮT HÀNG ĐẦU CHÂU Á", "top": 0.268}),
                ("callout", data_callout, {"text": "320 KM/H", "top": 0.34}),
                ("badge", keyword_badge, {"text": "DU HÀNH XUYÊN THỜI GIAN!", "x": 0.10, "y": 0.445}),
                ("loc", location_data_label, {"label": "RÚT NGẮN CUNG CỰC", "value": "TIẾT KIỆM ~1.800 KM", "x": 0.10, "y": 0.545, "width": 0.38}),
                ("caption", semantic_caption, {"text": "CẢ HAI LỤC ĐỊA ĐỀU ĐỨNG SÁT ĐƯỜNG ĐỔI NGÀY QUỐC TẾ", "top": 0.68, "style": {"mode": "editorial_documentary"}}),
            ],
            [
                ("map_tape", ov18.map_tape_label, {"text": "76° BẮC · ĐƯỜNG NGẮN NHẤT TRÊN CẦU", "x": 0.5, "y": 0.22}),
                ("tectonic", ov18.tectonic_divergence, {"x": 0.5, "y": 0.45, "disclosure": "SƠ ĐỒ MINH HỌA: TÁCH GIÃN ~2,5 CM/NĂM"}),
                ("caption", semantic_caption, {"text": "VẾT NỨT GIỮA HAI LỤC ĐỊA ĐANG TÁCH DẦN", "top": 0.68, "style": {"mode": "editorial_documentary"}}),
            ],
        ]
        for w, h in ((540, 960), (720, 1280), (1080, 1920)):
            safe_x0, safe_y0 = int(0.10 * w) - 4, int(0.15 * h) - 4
            safe_x1, safe_y1 = int(0.90 * w) + 4, int(0.80 * h) + 4
            for set_idx, items in enumerate(lane_sets):
                boxes: list[tuple[str, tuple[int, int, int, int]]] = []
                for label, fn, cfg in items:
                    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    fn(canvas, cfg, 1.0, 1.0)
                    bbox = canvas.getchannel("A").getbbox()
                    self.assertIsNotNone(bbox, f"{w}x{h} set={set_idx} {label} empty")
                    self.assertGreaterEqual(bbox[0], safe_x0, f"{w}x{h} {label} left {bbox}")
                    self.assertGreaterEqual(bbox[1], safe_y0, f"{w}x{h} {label} top {bbox}")
                    self.assertLessEqual(bbox[2], safe_x1, f"{w}x{h} {label} right {bbox}")
                    self.assertLessEqual(bbox[3], safe_y1, f"{w}x{h} {label} bottom {bbox}")
                    boxes.append((label, bbox))
                for idx, (la, ba) in enumerate(boxes):
                    for lb, bb in boxes[idx + 1:]:
                        overlap = (min(ba[2], bb[2]) > max(ba[0], bb[0])) and (min(ba[3], bb[3]) > max(ba[1], bb[1]))
                        self.assertFalse(overlap, f"{w}x{h} set={set_idx} overlap {la} {ba} vs {lb} {bb}")

    def test_documentary_photo_provenance_rejects_escape_and_missing_license(self):
        from tools.vebay18_benchmark import check_documentary_photo_assets
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_PROV_NEG"
            (ep / "assets" / "photos").mkdir(parents=True)
            Image.new("RGB", (800, 800), (20, 40, 60)).save(ep / "assets" / "photos" / "good.jpg")
            (ep / "assets" / "photos" / "corrupt.jpg").write_bytes(b"not-an-image")
            outside = Path(tmp) / "escape.jpg"
            Image.new("RGB", (800, 800), (10, 20, 30)).save(outside)

            def tl(overlay):
                return {"shots": [{"id": "SHOT_01", "overlays": [overlay]}]}

            self.assertTrue(check_documentary_photo_assets(ep, tl({
                "type": "documentary_photo_callout", "path": "assets/photos/good.jpg",
                "credit": "NASA", "license": "Public domain",
            })))
            self.assertFalse(check_documentary_photo_assets(ep, tl({
                "type": "documentary_photo_callout", "path": "../escape.jpg",
                "credit": "NASA", "license": "Public domain",
            })))
            self.assertFalse(check_documentary_photo_assets(ep, tl({
                "type": "documentary_photo_callout", "path": "assets/photos/corrupt.jpg",
                "credit": "NASA", "license": "Public domain",
            })))
            self.assertFalse(check_documentary_photo_assets(ep, tl({
                "type": "documentary_photo_callout", "path": "assets/photos/good.jpg",
                "credit": "NASA",
            })))
            self.assertFalse(check_documentary_photo_assets(ep, tl({
                "type": "documentary_photo_callout", "path": "assets/photos/good.jpg",
                "credit": "NASA", "license": "unknown",
            })))


if __name__ == "__main__":
    unittest.main()
