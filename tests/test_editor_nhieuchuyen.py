"""Unit and integration tests for unified @editornhieuchuyen editorial & crawl engine."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.script_preflight import build_chatgpt_prompt_pack
from engine.editorial_policy import load_preset
from engine.editor_nhieuchuyen.canvases_and_widgets import (
    draw_chapter_breadcrumb,
    draw_disclaimer_badge,
    draw_micro_citation,
    draw_section_header,
    radial_zoom_blur_transition,
    render_canvas_backdrop,
    render_widget,
)
from engine.editor_nhieuchuyen.map_tiles_and_osm import (
    prepare_episode_maps,
    render_globe_3d_frame,
    render_satellite_map_frame,
)
from engine.editor_nhieuchuyen.photo_crawler import resolve_episode_photos
from engine.editor_nhieuchuyen.renderer import _default_nc_plan, _extract_big_stat_spec, _tighten_nc_shot_frames
from engine.editor_nhieuchuyen.tokens import safe_rect
from engine.sfx_engine import materialize_episode_sfx
from tools.artifact_qa_gate import _verify_provenance_dir


class TestEditorNhieuChuyenUnified(unittest.TestCase):
    def test_preset_loads_validly(self) -> None:
        preset = load_preset("editor_nhieuchuyen")
        self.assertEqual(preset["name"], "editor_nhieuchuyen")
        self.assertEqual(preset["renderer_mode"], "editor_nhieuchuyen")
        self.assertFalse(preset["animation"]["allow_linear"])
        self.assertFalse(preset["overlay_profile"]["subtitles"])

    def test_prompt_pack_supports_editor_nhieuchuyen(self) -> None:
        pack = build_chatgpt_prompt_pack(
            root=ROOT,
            project_id="EP_TEST_NC",
            aspect="9:16",
            style="editor_nhieuchuyen",
            duration_sec=48,
            topic="Vì sao nhiều hãng bay chưa chuyển sang Long Thành?",
        )
        self.assertEqual(pack["style"], "editor_nhieuchuyen")
        self.assertIn("@editornhieuchuyen", pack["system_prompt"])
        self.assertIn("EPISODE_ID: EP_TEST_NC", pack["system_prompt"])

    def test_canvases_widgets_and_safe_zone_clamping(self) -> None:
        size = (540, 960)
        sl, st, sr, sb = safe_rect(size)
        sample_photo = Image.new("RGB", (900, 600), (42, 96, 148))
        photos = {"p1": sample_photo}
        chapters = ["VẬN HÀNH", "NGOÀI TẦM TAY", "CHẠY THỬ", "ĐƯỜNG VỀ"]

        widgets = [
            {
                "type": "icon_matrix_grid",
                "style": "blueprint_hook",
                "count": 34,
                "cols": 6,
                "icon": "airplane",
                "bottom_band": {"headline": "KHÔNG HÃNG NÀO CHUYỂN NGAY", "subtext": "BAO GIỜ CHUYỂN SANG?"},
            },
            {
                "type": "icon_matrix_grid",
                "style": "split_groups",
                "groups": [
                    {"label": "24 HÃNG", "count": 24, "cols": 6, "color": "amber"},
                    {"label": "10 HÃNG", "count": 10, "cols": 5, "color": "crimson"},
                ],
                "timeline_nodes": [
                    {"title": "24/12/2026", "subtitle": "Mở cửa", "color": "red"},
                    {"title": "MÙA ĐÔNG 2027", "subtitle": "Cuối tháng 10", "color": "amber"},
                    {"title": "HÈ 2028+", "subtitle": "Hoặc muộn hơn", "color": "gold"},
                ],
            },
            {
                "type": "framed_photo_card",
                "photo_id": "p1",
                "progress_bar": {"percent": 74.4, "color": "green"},
                "quote": "Cả ba hãng bay Việt Nam cùng xin lùi mốc mở cửa thương mại.",
            },
            {
                "type": "polaroid_portrait_card",
                "photo_id": "p1",
                "photo_credit": "Ảnh: Tư liệu",
                "accent_title": "TRỐN TRẠI",
                "sub_title": "rồi lên xe khách...",
            },
            {
                "type": "stacked_photo_cards",
                "items": [
                    {"badge": "VNA · 2027", "photo_id": "p1", "reason": "Cần nối chuyến bay quốc tế"},
                    {"badge": "VIETJET", "photo_id": "p1", "reason": "Chờ thêm hạ tầng kết nối"},
                ],
            },
            {
                "type": "horizontal_node_timeline",
                "nodes": [
                    {"title": "MỐC 1", "subtitle": "2026", "color": "red"},
                    {"title": "MỐC 2", "subtitle": "2027", "color": "amber"},
                ],
            },
            {
                "type": "dual_liquid_cups",
                "left": {"label": "TÂN SƠN NHẤT", "sublabel": "~25 triệu", "fill": 1.4, "color": "red"},
                "right": {"label": "LONG THÀNH", "sublabel": "+25 triệu/năm", "fill": 0.0, "color": "cyan"},
            },
            {
                "type": "comparison_bar_card",
                "rows": [
                    {"label": "Tân Sơn Nhất", "value": 1000, "display": "> 1.000", "color": "red"},
                    {"label": "Long Thành", "value": 366, "display": "366", "color": "amber"},
                ],
            },
            {
                "type": "staggered_checklist",
                "items": [
                    {"icon": "hourglass", "label": "NHÀ GA HÀNG HÓA"},
                    {"icon": "cargo", "label": "HẢI QUAN"},
                    {"icon": "check", "label": "KHU XE TẢI"},
                ],
                "footer": "phải chạy đồng bộ",
            },
            {
                "type": "split_flap_counters",
                "groups": [
                    {"label": "TỐI ĐA CHUYẾN / TUẦN", "value": "366", "digit_color": "white"},
                    {"label": "TRONG ĐÓ QUỐC TẾ", "value": "74", "digit_color": "red"},
                ],
                "note": "Kế hoạch ban đầu (24/12/2026)",
            },
            {
                "type": "numbered_option_card",
                "number": 1,
                "title": "MỞ 24/12",
                "subtitle": "khi nhà ga còn đang thi công",
            },
        ]

        modes = ["dark_blueprint_grid", "warm_cream_paper", "blurred_photo_backdrop"]
        for i, wdg in enumerate(widgets):
            mode = "warm_cream_paper" if wdg["type"] == "icon_matrix_grid" and wdg.get("style") == "split_groups" else modes[i % len(modes)]
            base = render_canvas_backdrop(size, mode, photo_img=sample_photo, t_shot=0.75)
            composed = base.copy()
            top_y = draw_chapter_breadcrumb(composed, chapters, active_index=i % 4, t_shot=0.75)
            content_top = draw_section_header(
                composed,
                {"pill": "TRƯỚC MỐC 24/12", "headline": "34 HÃNG BAY XIN LÙI", "italic": i % 2 == 0},
                top_y=top_y, t_shot=0.75, dark_canvas=(mode != "warm_cream_paper"),
            )
            render_widget(composed, wdg, content_top=content_top, t_shot=0.75, photos=photos, dark_canvas=(mode != "warm_cream_paper"))
            draw_micro_citation(composed, "Ảnh: Wikimedia Commons", dark_canvas=(mode != "warm_cream_paper"), t_shot=0.75)
            diff = ImageChops.difference(base.convert("RGB"), composed.convert("RGB"))
            bbox = diff.getbbox()
            self.assertIsNotNone(bbox, f"widget {wdg['type']} rendered blank")
            # Every UI/widget diff pixel stays inside safe_rect!
            self.assertGreaterEqual(bbox[0], sl)
            self.assertGreaterEqual(bbox[1], st)
            self.assertLessEqual(bbox[2] - 1, sr)
            self.assertLessEqual(bbox[3] - 1, sb)

        # Satellite map + 2D headlight vehicle + radial zoom blur transition
        mosaic = Image.new("RGB", (1024, 1536), (26, 62, 84))
        m_meta = {"zoom": 10, "tx0": 814, "ty0": 480}
        polys = {
            "zone1": {
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[106.6, 10.75], [106.95, 10.75], [106.95, 10.9], [106.6, 10.9], [106.6, 10.75]]],
                }
            }
        }
        map_frame = render_satellite_map_frame(
            size, mosaic, m_meta, polys,
            {
                "center": [106.78, 10.82],
                "zoom": 10.0,
                "polygons": [{"id": "zone1", "color": "amber"}],
                "routes": [{"points": [[106.65, 10.78], [106.82, 10.82], [106.94, 10.81]], "color": "yellow", "vehicle": "bus"}],
                "pins": [{"lon": 106.66, "lat": 10.78, "label": "TSN · 7–8 KM", "style": "yellow_tag"}],
            },
            t_shot=0.65,
        )
        blended = radial_zoom_blur_transition(base, map_frame, 0.5)
        self.assertEqual(blended.size, size)

    def test_auto_plan_and_photo_provenance_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_TEST_NC"
            ep.mkdir(parents=True)
            src_img = ep / "raw.png"
            Image.new("RGB", (960, 640), (30, 80, 120)).save(src_img)
            recs = resolve_episode_photos(
                ep,
                [
                    {"id": "p1", "local_path": str(src_img), "license": "CC0-1.0", "source_url": "https://commons.wikimedia.org/", "credit": "Ảnh: Test"},
                    {"id": "missing_opt", "queries": ["nonexistent_xyz_12345"], "optional": True},
                ],
            )
            self.assertIn("p1", recs)
            self.assertNotIn("missing_opt", recs)
            cdir = ep / "assets" / "crawled_photos"
            files = [f for f in cdir.iterdir() if f.is_file() and f.name != "source.json"]
            self.assertTrue(_verify_provenance_dir(cdir, files))

            timeline = {
                "fps": 60,
                "shots": [
                    {"id": "SHOT_01", "voice": "34 hãng bay quốc tế được hỏi: có chuyển ngay không?", "popup": "34 HÃNG BAY", "sfx": []},
                    {"id": "SHOT_02", "voice": "Hơn 40 triệu khách quá tải ở Tân Sơn Nhất.", "popup": "> 40 TRIỆU", "sfx": []},
                    {"id": "SHOT_03", "voice": "Từ TP.HCM tới Long Thành dài khoảng 40 km.", "popup": "CÁCH 40 KM", "sfx": []},
                    {"id": "SHOT_04", "voice": "Tối đa 366 chuyến mỗi tuần giai đoạn đầu!", "popup": "366 CHUYẾN", "sfx": []},
                ],
                "scene": {"map_layer": {"markers": [{"lon": 106.7, "lat": 10.78, "name": "TP.HCM"}], "countries": []}},
            }
            plan = _default_nc_plan(timeline, ep)
            self.assertEqual(len(plan["chapters"]), 4)
            self.assertEqual(plan["shots"]["SHOT_01"]["canvas"], "dark_blueprint_grid")
            self.assertEqual(plan["shots"]["SHOT_02"]["canvas"], "warm_cream_paper")
            self.assertEqual(plan["shots"]["SHOT_03"]["canvas"], "satellite_map")
            self.assertEqual(plan["shots"]["SHOT_04"]["widget"]["type"], "split_flap_counters")

            # Verify _tighten_nc_shot_frames tightens overlong script holds and syncs timeline_lock.json
            (ep / "audio").mkdir(parents=True, exist_ok=True)
            for sid in ("SHOT_01", "SHOT_02"):
                with wave.open(str(ep / "audio" / f"{sid}.wav"), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(b"\x00\x00" * 24000)
            tl_tight = _tighten_nc_shot_frames(
                ep,
                {
                    "fps": 60,
                    "total_frames": 600,
                    "shots": [
                        {"id": "SHOT_01", "start_frame": 0, "end_frame": 300},
                        {"id": "SHOT_02", "start_frame": 300, "end_frame": 600},
                    ],
                },
            )
            lock_doc = json.loads((ep / "audio" / "timeline_lock.json").read_text(encoding="utf-8"))
            self.assertLess(tl_tight["total_frames"], 600)
            self.assertEqual(lock_doc["locked_total_frames"], tl_tight["total_frames"])

    def test_signature_fusion_globe_widgets_antimeridian_and_sfx(self) -> None:
        sig = load_preset("vebay_signature")
        self.assertEqual(sig["name"], "vebay_signature")
        self.assertEqual(sig["renderer_mode"], "vebay_signature")
        self.assertTrue(sig["sfx"]["cinema_bgm_bed"])
        pack = build_chatgpt_prompt_pack(
            root=ROOT,
            project_id="EP_TEST_SIG",
            aspect="9:16",
            style="vebay_signature",
            duration_sec=50,
            topic="Tuyến cáp quang biển Thái Bình Dương",
        )
        self.assertEqual(pack["style"], "vebay_signature")
        self.assertIn("VEBAY SIGNATURE", pack["system_prompt"])

        size = (540, 960)
        sl, st, sr, sb = safe_rect(size)
        sample_photo = Image.new("RGB", (640, 420), (45, 92, 138))
        photos = {"sample": sample_photo}
        base = render_canvas_backdrop(size, "dark_blueprint_grid", t_shot=0.5)

        mech_modes = ("network_redundancy", "ice_albedo", "ionosphere_gps", "leo_drag", "power_grid_gic")
        for idx, mode in enumerate(mech_modes):
            composed = base.copy()
            render_widget(
                composed,
                {
                    "type": "science_mechanism_card",
                    "mode": mode,
                    "title": f"CƠ CHẾ {mode}",
                    "caveat": "SƠ ĐỒ MINH HỌA · KHÔNG THEO TỶ LỆ",
                    "restored": idx == 0,
                },
                content_top=st + 30,
                t_shot=0.65,
                photos=photos,
                dark_canvas=True,
            )
            draw_disclaimer_badge(composed, "KỊCH BẢN GIẢ ĐỊNH", t_shot=0.65)
            bbox = ImageChops.difference(base.convert("RGB"), composed.convert("RGB")).getbbox()
            self.assertIsNotNone(bbox, f"science_mechanism_card:{mode} blank")
            self.assertGreaterEqual(bbox[0], sl)
            self.assertGreaterEqual(bbox[1], st)
            self.assertLessEqual(bbox[2] - 1, sr)
            self.assertLessEqual(bbox[3] - 1, sb)

        side_composed = base.copy()
        render_widget(
            side_composed,
            {
                "type": "side_photo_card",
                "photo_id": "sample",
                "quote_lead": "CÁP QUANG DƯỚI BIỂN",
                "quote": "Tàu sửa chữa hoạt động ngoài khơi.",
                "credit": "Ảnh minh họa: NASA / Commons",
                "anchor_norm": [0.35, 0.35],
            },
            content_top=st + 30,
            t_shot=0.7,
            photos=photos,
            dark_canvas=True,
        )
        sbbox = ImageChops.difference(base.convert("RGB"), side_composed.convert("RGB")).getbbox()
        self.assertIsNotNone(sbbox)
        self.assertGreaterEqual(sbbox[0], sl)
        self.assertGreaterEqual(sbbox[1], st)
        self.assertLessEqual(sbbox[2] - 1, sr)
        self.assertLessEqual(sbbox[3] - 1, sb)

        # 3D shaded-relief NASA globe + space weather + terminator + inset
        pins_3d: dict[str, tuple[float, float]] = {}
        globe = render_globe_3d_frame(
            size,
            {},
            {
                "center": [-96.0, 26.0],
                "end_center": [-92.0, 28.0],
                "globe_scale": 0.41,
                "end_globe_scale": 0.44,
                "day_night_terminator": {"sun_lon": -110.0, "sun_lat": 15.0},
                "space_weather": {
                    "sun_glow": True,
                    "cme_range": [0.0, 1.0],
                    "ionosphere": True,
                    "hf_waves": True,
                    "magnetosphere": True,
                    "auroral_oval": True,
                },
                "pins": [{"id": "us", "lon": -96.0, "lat": 38.0, "label": "CENTRAL U.S.", "style": "yellow_tag"}],
                "inset_map": {"box": [0.12, 0.56, 0.38, 0.18], "center": [-96.0, 38.0], "span_lon": 20.0, "title": "STUDY AREA"},
            },
            t_shot=0.72,
            out_pin_coords=pins_3d,
        )
        self.assertEqual(globe.size, size)
        self.assertIn("us", pins_3d)

        # Satellite map continuity features: gap, patch, pulses, shifting zone, warship, inset
        mosaic = Image.new("RGB", (1024, 1536), (18, 48, 76))
        m_meta = {"zoom": 4, "tx0": 13, "ty0": 7}
        sat_frame = render_satellite_map_frame(
            size,
            mosaic,
            m_meta,
            {},
            {
                "center": [178.5, -19.5],
                "zoom": 4.2,
                "zones": [{"shape": "ellipse", "center": [178.0, -20.0], "rx_deg": 4.0, "ry_deg": 2.0, "color": "cyan", "slide_lat": [0.0, -2.0], "old_outline_dashed": True}],
                "routes": [{"points": [[175.0, -18.0], [178.4, -18.1], [184.8, -21.1]], "color": "cyan", "gap_range": [0.46, 0.56], "patch_range": [0.46, 0.56], "pulses": True, "vehicle": "warship"}],
                "fleet_markers": [{"lon": 179.0, "lat": -19.0, "color": "coral", "count": 2, "event_pulse": True}],
                "pins": [{"id": "tonga", "lon": 184.8, "lat": -21.1, "label": "TONGA", "style": "amber_badge"}],
            },
            t_shot=0.6,
        )
        self.assertEqual(sat_frame.size, size)

        # Antimeridian + Natural Earth offline + SFX materialization (sfx_<hex> & semantic cues)
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_TEST_SIG"
            ep.mkdir(parents=True)
            dummy_tile = Image.new("RGB", (256, 256), (16, 48, 82))
            fetched_coords: list[tuple[int, int, int]] = []

            def _fake_fetch(z: int, x: int, y: int, *, preferred_provider: str = "auto"):
                fetched_coords.append((z, x % (2 ** z), y))
                return dummy_tile, "nasa_gibs"

            with patch("engine.editor_nhieuchuyen.map_tiles_and_osm.fetch_tile", side_effect=_fake_fetch):
                metas, polys = prepare_episode_maps(
                    ep,
                    [{"id": "pac", "center": [178.0, -18.0], "zoom": 3.0, "provider": "nasa_gibs"}],
                    [{"id": "kor", "label": "HÀN QUỐC", "ne_iso_a3": "KOR"}],
                    render_size=(540, 960),
                )
            self.assertIn("pac", metas)
            self.assertLessEqual(metas["pac"]["zoom"], 4)
            self.assertTrue(any(fx == 0 or fx == (2 ** fz) - 1 for fz, fx, _ in fetched_coords))
            self.assertIn("kor", polys)
            cues_ok = materialize_episode_sfx(ep, ["sfx_7be838090293", "wireless_telegraph", "naval_engine_loop", "map_border_draw"], ROOT)
            self.assertEqual(len(cues_ok), 4)
            for cname in cues_ok:
                self.assertTrue((ep / "audio" / "sfx" / f"{cname}.wav").is_file())


    def test_2_5d_perspective_homography_and_flag_fill(self) -> None:
        from PIL import Image
        from engine.editor_nhieuchuyen.map_tiles_and_osm import render_satellite_map_frame

        mosaic = Image.new("RGB", (1024, 1024), (22, 48, 74))
        for gx in range(0, 1024, 64):
            for gy in range(0, 1024, 64):
                col = (44, 88, 120) if ((gx // 64 + gy // 64) % 2 == 0) else (18, 38, 62)
                for px in range(gx, min(1024, gx + 62)):
                    mosaic.putpixel((px, gy), col)
                    mosaic.putpixel((px, min(1023, gy + 1)), col)

        with tempfile.TemporaryDirectory() as tmp:
            flag_p = Path(tmp) / "jp.png"
            flag_img = Image.new("RGBA", (128, 96), (245, 245, 245, 255))
            from PIL import ImageDraw
            ImageDraw.Draw(flag_img).ellipse((40, 24, 88, 72), fill=(210, 30, 48, 255))
            flag_img.save(flag_p)

            mmeta = {"id": "m1", "zoom": 5, "tx0": 27, "ty0": 11, "width": 1024, "height": 1024, "sha256": "test"}
            polys = {
                "jpn": {
                    "id": "jpn",
                    "label": "NHẬT BẢN",
                    "flag_iso2": "jp",
                    "flag_png": str(flag_p),
                    "geometry": {"type": "Polygon", "coordinates": [[[135.0, 33.0], [142.0, 33.0], [142.0, 39.0], [135.0, 39.0], [135.0, 33.0]]]},
                }
            }
            base_cfg = {
                "center": [138.5, 36.0],
                "end_center": [138.5, 36.0],
                "zoom": 5.8,
                "end_zoom": 5.8,
                "bearing_deg": 0.0,
                "tilt_deg": 0.0,
                "polygons": [{"id": "jpn", "osm_id": "jpn", "flag_fill": True, "color": "cyan", "delay": 0.0}],
                "pins": [{"id": "tokyo", "lon": 139.7, "lat": 35.7, "label": "TOKYO", "flag_iso2": "jp", "style": "white_pill", "delay": 0.0}],
            }
            top_down = render_satellite_map_frame((540, 960), mosaic, mmeta, polys, base_cfg, 0.8)

            persp_cfg = {**base_cfg, "bearing_deg": 24.0, "end_bearing_deg": 24.0, "tilt_deg": 22.0, "end_tilt_deg": 22.0, "map_cy": 0.40}
            pins_out: dict[str, tuple[float, float]] = {}
            tilted = render_satellite_map_frame((540, 960), mosaic, mmeta, polys, persp_cfg, 0.8, out_pin_coords=pins_out)

            no_flag_cfg = {**persp_cfg, "polygons": [{"id": "jpn", "osm_id": "jpn", "flag_fill": False, "color": "cyan", "delay": 0.0}]}
            tilted_no_flag = render_satellite_map_frame((540, 960), mosaic, mmeta, polys, no_flag_cfg, 0.8)

            self.assertEqual(tilted.size, (540, 960))
            self.assertIn("tokyo", pins_out)
            self.assertLess(pins_out["tokyo"][1], 960 * 0.50)
            self.assertNotEqual(top_down.tobytes(), tilted.tobytes())
            self.assertNotEqual(tilted.tobytes(), tilted_no_flag.tobytes())

    def test_macro_globe_floor_signature_plan_and_vietnam_guardrail(self) -> None:
        from engine.editor_nhieuchuyen.map_tiles_and_osm import prepare_episode_maps, render_globe_3d_frame
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan

        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            with self.assertRaises(ValueError):
                prepare_episode_maps(ep, [], [{"id": "vn_bad", "ne_iso_a3": "VNM"}])
            with self.assertRaises(ValueError):
                prepare_episode_maps(ep, [], [{"id": "vn_flag", "flag_iso2": "vn"}])

        # Enforce min_sharp_range_km=3800 on globe_3d unless explicitly bypassed
        pins_floor: dict[str, tuple[float, float]] = {}
        pins_clamped: dict[str, tuple[float, float]] = {}
        g_low = {"center": [138.0, 36.0], "range_km": 600.0, "pitch_deg": -50.0, "pins": [{"id": "t", "lon": 144.0, "lat": 38.0, "delay": 0.0}]}
        g_ref = {"center": [138.0, 36.0], "range_km": 3800.0, "pitch_deg": -50.0, "pins": [{"id": "t", "lon": 144.0, "lat": 38.0, "delay": 0.0}]}
        render_globe_3d_frame((360, 640), {}, g_low, 0.8, out_pin_coords=pins_clamped)
        render_globe_3d_frame((360, 640), {}, g_ref, 0.8, out_pin_coords=pins_floor)
        self.assertAlmostEqual(pins_clamped["t"][0], pins_floor["t"][0], places=1)
        self.assertAlmostEqual(pins_clamped["t"][1], pins_floor["t"][1], places=1)

        tl = {
            "fps": 60,
            "shots": [
                {"id": f"SHOT_0{i}", "voice": f"Cảnh {i} nói về 1200 km tuyến đường.", "popup": f"MỤC {i}"}
                for i in range(1, 7)
            ],
            "scene": {"map_layer": {"markers": [{"lon": 139.7, "lat": 35.7, "label": "TOKYO"}]}},
        }
        sig_plan = _default_nc_plan(tl, Path("."), preset_name="vebay_signature")
        self.assertTrue(sig_plan["globes"])
        self.assertGreaterEqual(sig_plan["globes"][0]["range_km"], 3800.0)
        self.assertTrue(sig_plan["maps"])
        self.assertGreater(sig_plan["maps"][0]["tilt_deg"], 0.0)

    def test_wow_script_parser_vortex_and_science_modes(self) -> None:
        from engine.universal_script_parser import parse_script

        md = "\n".join(
            [
                "EPISODE_ID: EP_WOW_TEST",
                "## SHOT 01 (00:00 - 00:06)",
                "SCENE_TYPE: globe_3d",
                "MOTION_RULE: Rung chấn mượt 43s",
                "CAMERA_RULE: Orbit 4200 km",
                "IMAGE_URL: none",
                "VOICE: Đập Tam Hiệp chứa 39 tỉ tấn nước.",
                "HÌNH ẢNH: Địa cầu 3D xoay về châu Á với đập Tam Hiệp.",
                "POPUP: 39 TỈ TẤN",
                "SFX: soft_pop",
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            ep_dir = Path(tmp) / "EP_WOW_TEST"
            ep_dir.mkdir()
            p = ep_dir / "script.md"
            p.write_text(md, encoding="utf-8")
            parsed = parse_script(ep_dir)
            self.assertEqual(parsed["episode_id"], "EP_WOW_TEST")
            shot = parsed["shots"][0]
            self.assertEqual(shot["asset_url"], "")
            self.assertEqual(shot["motion_rule"], "Rung chấn mượt 43s")
            self.assertEqual(shot["source_scene_type"], "globe_3d")

        # Dual-core SAA split ellipse + 3-layer vortex rings
        g_split = {
            "center": [-44.0, -24.0],
            "range_km": 4600.0,
            "pitch_deg": -28.0,
            "zones": [
                {
                    "shape": "ellipse",
                    "center": [-44.0, -24.0],
                    "rx_deg": 10.0,
                    "ry_deg": 6.5,
                    "split_lon": [0.0, 8.5],
                    "vortex_rings": True,
                    "color": "orange",
                    "delay": 0.0,
                }
            ],
        }
        img_early = render_globe_3d_frame((360, 640), {}, g_split, 0.08)
        img_late = render_globe_3d_frame((360, 640), {}, g_split, 0.95)
        self.assertNotEqual(img_early.tobytes(), img_late.tobytes())

        # Three new V23 science_mechanism_card modes inside safe_rect
        size = (540, 960)
        sl, st, sr, sb = safe_rect(size)
        base = render_canvas_backdrop(size, "dark_blueprint_grid", t_shot=0.7)
        for sci_mode in ("basin_evaporation", "rotational_inertia", "radiation_belt_dip"):
            wdg = {"type": "science_mechanism_card", "mode": sci_mode}
            c1 = base.copy()
            c2 = base.copy()
            render_widget(c1, wdg, content_top=st + 120, t_shot=0.25, photos={}, dark_canvas=True)
            render_widget(c2, wdg, content_top=st + 120, t_shot=1.10, photos={}, dark_canvas=True)
            diff = ImageChops.difference(base.convert("RGB"), c2.convert("RGB"))
            bbox = diff.getbbox()
            self.assertIsNotNone(bbox, f"{sci_mode} rendered blank")
            self.assertGreaterEqual(bbox[0], sl)
            self.assertGreaterEqual(bbox[1], st)
            self.assertLessEqual(bbox[2] - 1, sr)
            self.assertLessEqual(bbox[3] - 1, sb)
            self.assertNotEqual(c1.tobytes(), c2.tobytes())

    def test_full_hd_map_sharpness_close_and_far_mandatory_rule(self) -> None:
        from unittest.mock import patch
        import numpy as np
        from engine.editor_nhieuchuyen.map_tiles_and_osm import (
            _load_nasa_earth_mipmaps,
            _sample_rgba_bilinear,
        )

        # 1. NASA Earth equirectangular 4-level mipmaps & subpixel bilinear RGBA sampling
        mips, _relief = _load_nasa_earth_mipmaps()
        self.assertEqual(len(mips), 4)
        sample_patch = np.zeros((4, 4, 4), dtype=np.float32)
        sample_patch[:, 2:, :] = 255.0
        interp = _sample_rgba_bilinear(sample_patch, np.array([[1.5]]), np.array([[1.5]]))
        self.assertAlmostEqual(float(interp[0, 0, 3]), 127.5, places=1)
        self.assertAlmostEqual(float(interp[0, 0, 0]), 127.5, places=1)

        # 2. Hermetic multi-LOD satellite preparation & 2.5D close-up Full-HD sharpness
        seen_fetches: list[tuple[int, str]] = []
        import io

        yy, xx = np.mgrid[0:256, 0:256]
        grid_mask = ((xx % 12) < 2) | ((yy % 12) < 2)
        checker = (((xx // 12) + (yy // 12)) % 2) == 0
        raw_cache: dict[tuple[int, int, int], bytes] = {}

        def _fake_fetch_bytes(provider: str, z: int, x: int, y: int) -> bytes:
            seen_fetches.append((int(z), str(provider)))
            key = (int(z) % 3, int(x) % 4, int(y) % 4)
            cached = raw_cache.get(key)
            if cached is not None:
                return cached
            arr = np.zeros((256, 256, 3), dtype=np.uint8)
            base_r = 45 + ((x * 37 + z * 19) % 70)
            base_g = 90 + ((y * 41 + z * 23) % 85)
            base_b = 70 + (((x ^ y) * 29) % 85)
            arr[:, :, 0] = np.where(checker, min(255, base_r + 55), base_r)
            arr[:, :, 1] = np.where(checker, min(255, base_g + 65), base_g)
            arr[:, :, 2] = np.where(checker, min(255, base_b + 50), base_b)
            arr[grid_mask] = (235, 215, 70)
            buf = io.BytesIO()
            Image.fromarray(arr).save(buf, format="PNG", compress_level=0)
            raw = buf.getvalue()
            raw_cache[key] = raw
            return raw

        spec = {
            "id": "dam_fhd",
            "center": [110.992, 30.822],
            "end_center": [111.003, 30.824],
            "zoom": 7.2,
            "end_zoom": 13.6,
            "tilt_deg": 25.0,
            "end_tilt_deg": 27.0,
            "provider": "eox_s2",
        }
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_SHARP_TEST"
            ep.mkdir(parents=True)
            with patch("engine.editor_nhieuchuyen.map_tiles_and_osm._fetch_tile_bytes", side_effect=_fake_fetch_bytes):
                metas, _polys = prepare_episode_maps(ep, [spec], render_size=(1080, 1920))

            self.assertIn("dam_fhd", metas)
            meta = metas["dam_fhd"]
            self.assertTrue(meta.get("lod_ids"), "Multi-LOD tiers must be generated for large zoom delta")
            self.assertGreaterEqual(max(meta.get("zoom_tiers") or [0]), 14)
            self.assertEqual(meta.get("subsampling"), "4:4:4")
            self.assertGreaterEqual(float(meta.get("min_texel_to_pixel_ratio", 0.0)), 1.0)
            high_z_provs = [p for z, p in seen_fetches if z >= 12]
            self.assertTrue(high_z_provs and all(p == "esri_world" for p in high_z_provs))

            loaded: dict[str, Image.Image] = {}
            try:
                for mid, mmeta in metas.items():
                    self.assertEqual(mmeta.get("subsampling"), "4:4:4")
                    with Image.open(mmeta["abs_path"]) as im_f:
                        loaded[mid] = im_f.convert("RGB")

                scene_cfg = dict(spec)
                frame_lod = render_satellite_map_frame(
                    (1080, 1920),
                    loaded["dam_fhd"],
                    meta,
                    {},
                    scene_cfg,
                    t_shot=1.0,
                    loaded_mosaics=loaded,
                    mosaic_metas=metas,
                )
                frame_base_only = render_satellite_map_frame(
                    (1080, 1920),
                    loaded["dam_fhd"],
                    meta,
                    {},
                    scene_cfg,
                    t_shot=1.0,
                    loaded_mosaics=None,
                    mosaic_metas=None,
                )
                self.assertEqual(frame_lod.size, (1080, 1920))

                def _grad_energy(img: Image.Image) -> float:
                    g = np.asarray(img.convert("L"), dtype=np.float32)
                    return float(np.abs(np.diff(g, axis=1)).mean() + np.abs(np.diff(g, axis=0)).mean())

                self.assertGreater(_grad_energy(frame_lod), _grad_energy(frame_base_only) * 2.2)

                # 3. Close-up 3D globe unlocks <3800 km range with draped detail mosaic & smooth horizon limb AA
                g_cfg = {
                    "center": [110.998, 30.823],
                    "range_km": 1500.0,
                    "globe_scale": 0.45,
                    "pins": [
                        {"id": "p1", "lon": 110.7, "lat": 30.6, "label": "P1", "style": "yellow_tag"},
                        {"id": "p2", "lon": 111.3, "lat": 31.0, "label": "P2", "style": "yellow_tag"},
                    ],
                }
                pins_det: dict[str, tuple[float, float]] = {}
                pins_far: dict[str, tuple[float, float]] = {}
                g_det = render_globe_3d_frame(
                    (720, 1280),
                    {},
                    g_cfg,
                    0.5,
                    loaded_mosaics={"dam_fhd": loaded["dam_fhd"]},
                    mosaic_metas={"dam_fhd": meta},
                    out_pin_coords=pins_det,
                )
                render_globe_3d_frame(
                    (720, 1280),
                    {},
                    g_cfg,
                    0.5,
                    loaded_mosaics=None,
                    mosaic_metas=None,
                    out_pin_coords=pins_far,
                )
                sep_det = abs(pins_det["p2"][0] - pins_det["p1"][0]) + abs(pins_det["p2"][1] - pins_det["p1"][1])
                sep_far = abs(pins_far["p2"][0] - pins_far["p1"][0]) + abs(pins_far["p2"][1] - pins_far["p1"][1])
                self.assertGreater(sep_det, sep_far * 1.6)
                self.assertGreater(_grad_energy(g_det), 0.1)
            finally:
                loaded.clear()

        # Limb anti-aliasing transition check on sunlit whole-globe horizon
        g_limb = render_globe_3d_frame(
            (540, 960),
            {},
            {"center": [0.0, 0.0], "globe_scale": 0.38, "range_km": 9000.0},
            0.5,
        )
        col_luma = np.asarray(g_limb.convert("L"), dtype=np.float32)[:480, 270]
        bg_floor = float(col_luma[:12].mean())
        interior = float(col_luma[col_luma > bg_floor + 20.0][:8].mean())
        mid_aa = np.where((col_luma > bg_floor + 3.0) & (col_luma < interior - 3.0))[0]
        self.assertGreaterEqual(len(mid_aa), 1, f"Expected sub-pixel limb AA pixels between {bg_floor:.1f} and {interior:.1f}")


    def test_40_blender_sprites_and_strict_vehicle_context_rules(self) -> None:
        from engine.editor_nhieuchuyen.renderer import _infer_episode_transport_domain, _pick_shot_vehicle_and_prop

        sprite_manifest = ROOT / "assets" / "3d" / "sprites" / "manifest.json"
        self.assertTrue(sprite_manifest.is_file(), "Missing Blender 3D sprite sheet manifest")
        data = json.loads(sprite_manifest.read_text(encoding="utf-8"))
        assets = {str(it["asset_id"]): it for it in (data.get("items") or []) if isinstance(it, dict) and it.get("asset_id")}
        self.assertGreaterEqual(len(assets), 40)
        for aid in ("vebay_veh_highspeed_train", "vebay_veh_oil_tanker", "vebay_infra_brick_townhouses", "vebay_infra_rail_station"):
            self.assertIn(aid, assets)
            rel_p = ROOT / str(assets[aid]["path"])
            self.assertTrue(rel_p.is_file(), f"Missing sprite sheet file {rel_p}")

        # Metadata "ảnh vệ tinh" must NOT hijack railway/maritime shoots into satellite vehicles
        self.assertEqual(
            _infer_episode_transport_domain("tuyến đường sắt bắc nam khổ 1.435mm 350 km/h", "ep_audit26_01"),
            "vebay_veh_highspeed_train",
        )
        v_rail, p_rail = _pick_shot_vehicle_and_prop(
            "đoàn tàu cao tốc hướng về ga ngọc hồi hà nội",
            "đường sắt bắc nam",
            "ep_audit26_01",
            "vebay_veh_highspeed_train",
            "vehicle",
        )
        self.assertEqual((v_rail, p_rail), ("vebay_veh_highspeed_train", "vebay_infra_rail_station"))

        self.assertEqual(
            _pick_shot_vehicle_and_prop("eo biển hormuz tàu chở dầu lng", "hormuz", "ep_geo26_03", "vebay_veh_oil_tanker", "vehicle")[0],
            "vebay_veh_oil_tanker",
        )
        self.assertEqual(
            _pick_shot_vehicle_and_prop("pheasant island bidasoa", "đảo chia đôi", "ep_new_01", "", "arch"),
            ("", "vebay_infra_brick_townhouses"),
        )
        self.assertEqual(
            _pick_shot_vehicle_and_prop("lò phản ứng chernobyl mất điện", "loài người biến mất", "ep_series_bm_01", "", "arch"),
            ("", "vebay_infra_nuclear_geothermal"),
        )

    def test_vietnam_sovereignty_chn_clip_and_link_image_floor(self) -> None:
        import io
        from unittest.mock import patch
        from engine.editor_nhieuchuyen.map_tiles_and_osm import _extract_natural_earth_entry
        from engine.script_link_assets import resolve_script_images

        with self.assertRaises(ValueError):
            _extract_natural_earth_entry("VNM", {"ne_iso_a3": "VNM"})

        vnm = _extract_natural_earth_entry("VNM", {"ne_iso_a3": "VNM", "include_sovereign_archipelagos": True})
        self.assertIsNotNone(vnm)
        arch_ids = {str(a.get("id")) for a in (vnm.get("sovereign_archipelagos") or [])}
        self.assertEqual(arch_ids, {"hoang_sa", "truong_sa"})
        self.assertEqual(vnm.get("flag_iso2"), "vn")

        chn = _extract_natural_earth_entry("CHN", {"ne_iso_a3": "CHN"})
        self.assertIsNotNone(chn)
        for poly in (chn.get("geometry") or {}).get("coordinates") or []:
            for ring in poly:
                for pt in ring:
                    self.assertGreaterEqual(float(pt[1]), 18.04)

        def _make_jpeg_bytes(w_px: int, h_px: int) -> bytes:
            buf = io.BytesIO()
            Image.new("RGB", (w_px, h_px), (40, 120, 180)).save(buf, format="JPEG")
            return buf.getvalue()

        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_LINK_TEST"
            ep.mkdir(parents=True)
            shots = [{
                "id": "SHOT_04",
                "asset_url": "https://live.staticflickr.com/4144/5187320081_2920d7f68a_o.jpg",
                "asset_license": "PUBLIC-DOMAIN",
                "asset_credit": "NASA Earth Observatory",
                "asset_caption": "Arctic ice",
                "overlays": [],
            }]

            def _fake_fetch(url: str, _limit: int):
                return _make_jpeg_bytes(540, 451), "image/jpeg"

            with patch("engine.script_link_assets._fetch", side_effect=_fake_fetch):
                recs = resolve_script_images(ep, shots)
            self.assertEqual(len(recs), 1)
            self.assertEqual(recs[0]["credit"], "NASA Earth Observatory")
            self.assertEqual((recs[0]["width"], recs[0]["height"]), (540, 451))

            # Too tiny (<400px short edge) must still reject cleanly
            shots[0]["asset_url"] = "https://example.org/tiny.jpg"
            with patch("engine.script_link_assets._fetch", return_value=(_make_jpeg_bytes(320, 240), "image/jpeg")):
                with self.assertRaises(ValueError):
                    resolve_script_images(ep, shots)

    def test_v23_3_cinematic_editorial_map_and_safe_zone(self) -> None:
        import numpy as np
        from engine.editor_nhieuchuyen.map_tiles_and_osm import render_satellite_map_frame
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from engine.editor_nhieuchuyen.tokens import SAFE_B_RATIO, SAFE_L_RATIO, SAFE_R_RATIO, SAFE_T_RATIO, render_text_sprite

        # 1. Strict multi-platform 9:16 Safe-Zone ratios (8%..84% x, 20%..68% y)
        self.assertEqual((SAFE_L_RATIO, SAFE_R_RATIO, SAFE_T_RATIO, SAFE_B_RATIO), (0.08, 0.84, 0.20, 0.68))
        for res in ((540, 960), (720, 1280), (1080, 1920)):
            sl, st, sr, sb = safe_rect(res)
            self.assertAlmostEqual(sl / res[0], 0.08, delta=0.005)
            self.assertAlmostEqual((res[0] - 1 - sr) / res[0], 0.16, delta=0.005)
            self.assertAlmostEqual(st / res[1], 0.20, delta=0.005)
            self.assertAlmostEqual(sb / res[1], 0.68, delta=0.005)

        # 2. Single-keyword editorial accent highlighting (#FFD400 / #FF4D4F) + white
        sp_gold = render_text_sprite("1.541 KM ĐƯỜNG SẮT VIỆT NAM", 420, start_size=36, highlight_keyword=True)
        arr_g = np.asarray(sp_gold)
        self.assertTrue(np.any((arr_g[..., 0] > 235) & (arr_g[..., 1] > 195) & (arr_g[..., 2] < 45) & (arr_g[..., 3] > 200)), "Expected #FFD400 highlight pixels")
        self.assertTrue(np.any((arr_g[..., 0] > 230) & (arr_g[..., 1] > 230) & (arr_g[..., 2] > 230) & (arr_g[..., 3] > 200)), "Expected white typography pixels")

        sp_coral = render_text_sprite("LƯU LƯỢNG TÀU GIẢM 95%", 420, start_size=36, highlight_keyword=True)
        arr_c = np.asarray(sp_coral)
        self.assertTrue(np.any((arr_c[..., 0] > 235) & (arr_c[..., 1] < 105) & (arr_c[..., 2] < 105) & (arr_c[..., 3] > 200)), "Expected #FF4D4F coral alert pixels")

        # 3. Big Stat Count-Up inside safe_rect & Side Photo Card auto-retract back to map
        size = (540, 960)
        sl, st, sr, sb = safe_rect(size)
        base = render_canvas_backdrop(size, "dark_blueprint_grid", t_shot=0.5)
        s_early = base.copy()
        s_late = base.copy()
        stat_w = {"type": "editorial_big_stat", "number": 1541, "unit": "KM", "caption": "ĐƯỜNG SẮT BẮC NAM", "anchor_xy": (310, 460)}
        render_widget(s_early, stat_w, content_top=st + 40, t_shot=0.08, photos={}, dark_canvas=True)
        render_widget(s_late, stat_w, content_top=st + 40, t_shot=0.70, photos={}, dark_canvas=True)
        self.assertNotEqual(s_early.tobytes(), s_late.tobytes())
        bbox_s = ImageChops.difference(base.convert("RGB"), s_late.convert("RGB")).getbbox()
        self.assertIsNotNone(bbox_s)
        self.assertGreaterEqual(bbox_s[0], sl)
        self.assertGreaterEqual(bbox_s[1], st)
        self.assertLessEqual(bbox_s[2] - 1, sr)
        self.assertLessEqual(bbox_s[3] - 1, sb)

        photo_d = {"p1": Image.new("RGB", (800, 500), (60, 120, 180))}
        p_dwell = base.copy()
        p_retracted = base.copy()
        photo_w = {"type": "side_photo_card", "photo_id": "p1", "quote_lead": "HORMUZ", "show_window": [0.04, 0.50], "retract_to_map": True}
        render_widget(p_dwell, photo_w, content_top=st + 40, t_shot=0.35, photos=photo_d, dark_canvas=True)
        render_widget(p_retracted, photo_w, content_top=st + 40, t_shot=0.78, photos=photo_d, dark_canvas=True)
        self.assertIsNotNone(ImageChops.difference(base.convert("RGB"), p_dwell.convert("RGB")).getbbox())
        self.assertIsNone(ImageChops.difference(base.convert("RGB"), p_retracted.convert("RGB")).getbbox(), "Photo card must smoothly retract back to map after 2-3s")

        # 4. Focus dimming (~22-28%), flat-ocean ripple/specular breakup & animated route arrowhead
        ocean_mosaic = Image.new("RGB", (1024, 1024), (16, 44, 86))
        m_meta = {"id": "sea1", "zoom": 8, "tx0": 200, "ty0": 110, "width": 1024, "height": 1024, "sha256": "sea_test"}
        poly_box = {"zone": {"geometry": {"type": "Polygon", "coordinates": [[[106.0, 10.2], [107.4, 10.2], [107.4, 11.4], [106.0, 11.4], [106.0, 10.2]]]}}}
        sea_off = render_satellite_map_frame(size, ocean_mosaic, m_meta, poly_box, {"center": [106.7, 10.8], "zoom": 8.0, "end_zoom": 8.0, "water_specular": False, "focus_dimming": 0.0}, 0.5)
        sea_fx = render_satellite_map_frame(size, ocean_mosaic, m_meta, poly_box, {
            "center": [106.7, 10.8], "zoom": 8.0, "end_zoom": 8.0,
            "water_specular": True, "focus_dimming": 0.25, "vignette_strength": 0.12,
            "polygons": [{"id": "zone", "focus": True, "flag_fill": False, "color": "amber"}],
            "routes": [{"points": [[106.2, 10.5], [107.1, 11.0]], "animated_arrow": True, "color": "gold"}],
            "pins": [{"id": "p", "lon": 106.7, "lat": 10.8, "label": "SÀI GÒN", "style": "editorial_tag", "hud_ring": True}],
        }, 0.5)
        arr_fx = np.asarray(sea_fx.convert("RGB"))
        # Center ocean region inside focal box must have rich ripple/specular variance (not flat uniform RGB)
        self.assertGreater(float(np.std(arr_fx[420:540, 220:320, 2])), 1.2)
        self.assertNotEqual(sea_off.tobytes(), sea_fx.tobytes())

        # 5. Signature plan keeps pure map/globe, zero bottom citations, Big Stat & focus flags
        tl_vn = {
            "episode_id": "EP_TEST_V23_3",
            "fps": 60,
            "shots": [
                {"id": f"SHOT_0{i}", "start_frame": (i - 1) * 300, "end_frame": i * 300,
                 "voice": "67,34 tỷ đô cho 1.541 km đường sắt Bắc Nam Việt Nam qua 23 ga.", "popup": "1.541 KM · 350 KM/H!"}
                for i in range(1, 8)
            ],
            "scene": {"map_layer": {}},
        }
        plan_vn = _default_nc_plan(tl_vn, Path("."), preset_name="vebay_signature")
        for sid_k, scfg in plan_vn["shots"].items():
            self.assertIn(scfg["canvas"], {"satellite_map", "globe_3d"}, f"{sid_k} must stay pure map/globe")
            self.assertFalse(scfg.get("citation"), f"{sid_k} must remove bottom citation pill")
            self.assertFalse(scfg.get("disclaimer"), f"{sid_k} must remove bottom disclaimer pill")
            self.assertTrue((scfg.get("header") or {}).get("highlight_keyword"), f"{sid_k} must use 1-keyword highlighting")
        for gspec in plan_vn["globes"]:
            self.assertTrue(gspec.get("instant_overlays"))
            for p_it in gspec.get("polygons") or []:
                if p_it.get("flag_fill", False) and p_it.get("id") == "VNM":
                    self.assertTrue(p_it.get("show_sovereign_archipelagos", False))

    def test_three_camera_zoom_and_country_lock_rules(self) -> None:
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from engine.universal_script_parser import parse_script

        with tempfile.TemporaryDirectory(dir=ROOT) as td:
            ep_dir = Path(td) / "EP_TEST_3_RULES"
            ep_dir.mkdir(parents=True, exist_ok=True)
            script_md = "\n".join([
                "EPISODE_ID: EP_TEST_3_RULES",
                "FORMAT: 9:16",
                "FPS: 30",
                "SCENE_TYPE: map_studio_stage",
                "",
                "## SHOT 01 — 00:00–00:04",
                "VOICE: Đập Tam Hiệp ở Trung Quốc là con đập thủy điện khổng lồ với công suất vượt xa nhiều quốc gia.",
                "HÌNH ẢNH: Mở địa cầu phóng thẳng vào Đập Tam Hiệp trên sông Trường Giang, Trung Quốc.",
                "POPUP: ĐẬP TAM HIỆP",
                "CAMERA RULE: wide_establish",
                "",
                "## SHOT 02 — 00:04–00:09",
                "VOICE: Nhìn sát thân đập chắn ngang hẻm núi dài hơn hai ki-lô-mét.",
                "HÌNH ẢNH: [ZOOM: SÁT CÔNG TRÌNH] soi rõ thân đập và các cửa xả tràn.",
                "POPUP: 2.309 MÉT",
                "CAMERA RULE: slow_push_in",
                "",
                "## SHOT 03 — 00:09–00:14",
                "VOICE: Trên đường băng sân bay Gia Lâm giữa Hà Nội, dấu tích lịch sử vẫn còn nguyên vẹn.",
                "HÌNH ẢNH: [ZOOM: SÁT CÔNG TRÌNH] nhìn thẳng xuống đường băng sân bay Gia Lâm.",
                "POPUP: SÂN BAY GIA LÂM",
                "",
                "## SHOT 04 — 00:14–00:19",
                "VOICE: Soi tiếp xuống bến cảng Cái Mép nơi tàu container cập bến mỗi ngày.",
                "HÌNH ẢNH: Cảng Cái Mép nhìn rõ cầu cảng và container.",
                "POPUP: CẢNG CÁI MÉP",
                "CAMERA RULE: overhead_locked",
                "",
                "## SHOT 05 — 00:19–00:24",
                "VOICE: Cách đó nửa vòng Trái Đất, đảo Pheasant chỉ dài 200m đổi chủ mỗi sáu tháng giữa Pháp và Tây Ban Nha.",
                "HÌNH ẢNH: Zoom sát đảo nhỏ 200m trên sông Bidasoa.",
                "POPUP: ĐẢO PHEASANT 200M",
                "CAMERA RULE: slow_push_in",
                "",
                "## SHOT 06 — 00:24–00:29",
                "VOICE: Dãy núi Trường Sơn chạy dọc dải đất hình chữ S đầy hiểm trở.",
                "HÌNH ẢNH: Camera xoay nhẹ 3D khoe địa hình dãy núi hùng vĩ.",
                "POPUP: ĐỊA HÌNH TRƯỜNG SƠN",
                "CAMERA RULE: gentle_orbit",
                "",
                "## SHOT 07 — 00:29–00:34",
                "VOICE: Nhìn tổng thể Việt Nam và vùng Biển Đông cùng hai quần đảo tiền tiêu.",
                "HÌNH ẢNH: Toàn cảnh Việt Nam, Biển Đông, Hoàng Sa và Trường Sa rõ nét.",
                "POPUP: BIỂN ĐÔNG · VIỆT NAM",
                "CAMERA RULE: pull_back_context",
                "",
            ])
            (ep_dir / "script.md").write_text(script_md, encoding="utf-8")
            tl = parse_script(ep_dir)

            # Rule 1 + Rule 2 in parser: [ZOOM: SÁT CÔNG TRÌNH] parsed & no silent gentle_orbit default
            sh3 = tl["shots"][2]
            self.assertEqual(sh3["zoom_mode"], "facility_closeup")
            self.assertEqual(sh3["preferred_provider"], "esri_world")
            self.assertNotEqual(sh3["camera_rule"], "gentle_orbit")

            plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
            maps_by_id = {m["id"]: m for m in plan["maps"]}
            globes_by_id = {g["id"]: g for g in plan["globes"]}
            sc = plan["shots"]

            # Rule 3a: SHOT_01 foreign China story uses globe_spin_dive around Dam (lat ~30.82) & never pulls to VNM
            g_id1 = sc["SHOT_01"].get("globe_id") or sc["SHOT_01"].get("hybrid_globe_id")
            self.assertTrue(g_id1 and g_id1 in globes_by_id, sc["SHOT_01"])
            g1 = globes_by_id[g_id1]
            self.assertAlmostEqual(float(g1["end_center"][1]), 30.8231, delta=1.5)
            self.assertNotIn("VNM", [p["id"] for p in g1.get("polygons") or []])
            self.assertEqual(g1["cam_v23_4"]["camera_mode"], "globe_spin_dive")

            # Rule 1 & Rule 2 & Rule 3b: SHOT_02..05 closeups -> Esri Z13.5-Z16.5, exact target coords, no VNM archipelagos
            prev_cm = g1["cam_v23_4"]["camera_mode"]
            for sid, exp_lon, exp_lat in (
                ("SHOT_02", 111.0031, 30.8231),
                ("SHOT_03", 105.8861, 21.0410),
                ("SHOT_04", 107.0147, 10.5067),
                ("SHOT_05", -1.7652, 43.3435),
            ):
                m_cfg = maps_by_id[sc[sid]["map_id"]]
                self.assertEqual(m_cfg["provider"], "esri_world", sid)
                self.assertGreaterEqual(float(m_cfg["end_zoom"]), 13.5, sid)
                self.assertLessEqual(float(m_cfg["end_zoom"]), 16.5, sid)
                self.assertAlmostEqual(float(m_cfg["end_center"][0]), exp_lon, delta=0.05, msg=sid)
                self.assertAlmostEqual(float(m_cfg["end_center"][1]), exp_lat, delta=0.05, msg=sid)
                self.assertEqual(m_cfg["polygons"], [], f"{sid} closeup must stay clean without archipelago/flag smears")
                cur_cm = m_cfg["cam_v23_4"]["camera_mode"]
                self.assertNotEqual(cur_cm, prev_cm, f"Consecutive duplicate camera_mode on {sid}: {cur_cm}")
                prev_cm = cur_cm

            # Rule 2: SHOT_06 uses 3D pitch > 0 & bearing rotation (no consecutive duplicate)
            m6 = maps_by_id[sc["SHOT_06"]["map_id"]]
            self.assertGreater(float(m6["tilt_deg"]), 0.0)
            self.assertNotEqual(float(m6["bearing_deg"]), float(m6["end_bearing_deg"]))
            self.assertNotEqual(m6["cam_v23_4"]["camera_mode"], prev_cm)

            # Rule 3c: SHOT_07 Vietnam + East Sea overview enables Hoàng Sa / Trường Sa overlays
            s7_map_or_globe = globes_by_id[sc["SHOT_07"]["globe_id"]] if sc["SHOT_07"].get("globe_id") else maps_by_id[sc["SHOT_07"]["map_id"]]
            vnm_p = next((p for p in (s7_map_or_globe.get("polygons") or []) if p.get("id") == "VNM"), None)
            self.assertIsNotNone(vnm_p)
            self.assertTrue(vnm_p.get("show_sovereign_archipelagos"), s7_map_or_globe)
            ga7 = next(g for g in plan["geo_audit_shots"] if g["shot_id"] == "SHOT_07")
            self.assertIn("Quần đảo Hoàng Sa (Việt Nam)", ga7["sovereignty_labels"])
            self.assertIn("Quần đảo Trường Sa (Việt Nam)", ga7["sovereignty_labels"])

            # V23.4 transitions replace monotonic hard cuts with contextual whip/speed_ramp/globe_arc/split/beacon
            ep_dir2 = Path(td) / "EP_HARDCUT"
            ep_dir2.mkdir(parents=True, exist_ok=True)
            (ep_dir2 / "script.md").write_text(
                "\n".join([
                    "EPISODE_ID: EP_HARDCUT",
                    "FORMAT: 9:16",
                    "FPS: 30",
                    "SCENE_TYPE: map_studio_stage",
                    "",
                    "## SHOT 01 — 00:00–00:04",
                    "VOICE: Khám phá Hà Nội từ trên cao.",
                    "HÌNH ẢNH: Toàn cảnh Việt Nam từ địa cầu.",
                    "POPUP: HÀ NỘI",
                    "",
                    "## SHOT 02 — 00:04–00:08",
                    "VOICE: Nhìn vào sân bay Gia Lâm bên bờ sông Hồng.",
                    "HÌNH ẢNH: [ZOOM: SÁT CÔNG TRÌNH] sân bay Gia Lâm.",
                    "POPUP: SÂN BAY GIA LÂM",
                    "CAMERA RULE: slow_push_in",
                    "",
                    "## SHOT 03 — 00:08–00:12",
                    "VOICE: Ngay sát đường băng là ga Ngọc Hồi trọng điểm.",
                    "HÌNH ẢNH: [ZOOM: SÁT CÔNG TRÌNH] ga Ngọc Hồi.",
                    "POPUP: GA NGỌC HỒI",
                    "CAMERA RULE: overhead_locked",
                    "",
                    "## SHOT 04 — 00:12–00:16",
                    "VOICE: Toàn cảnh Việt Nam và Biển Đông kết nối.",
                    "HÌNH ẢNH: Toàn cảnh Việt Nam Biển Đông Hoàng Sa Trường Sa.",
                    "POPUP: VIỆT NAM",
                    "",
                ]),
                encoding="utf-8",
            )
            plan2 = _default_nc_plan(parse_script(ep_dir2), ep_dir2, preset_name="vebay_signature")
            self.assertIn(plan2["shots"]["SHOT_02"]["transition_in"]["kind"], {"speed_ramp_zoom", "globe_arc", "whip_pan_blur", "split_compare_wipe", "beacon_match_cut"})
            self.assertIn(plan2["shots"]["SHOT_03"]["transition_in"]["kind"], {"speed_ramp_zoom", "globe_arc", "whip_pan_blur", "split_compare_wipe", "beacon_match_cut"})

    def test_v23_3_big_stat_date_guard_area_units_and_side_photo_window(self) -> None:
        # 1. Calendar dates ("tháng 7 năm 2025", "Ngày 12 tháng 6") must not produce bogus stats like "7 NĂM"
        self.assertIsNone(_extract_big_stat_spec("BỎ HẲN CẤP HUYỆN!", "Từ tháng 7 năm 2025, sáp nhập xong."))
        self.assertIsNone(_extract_big_stat_spec("461/465 DUYỆT!", "Ngày 12 tháng 6 năm 2025, 461/465 duyệt."))

        # 2. Area units ("km vuông") must format as KM² and use contextual popup caption
        stat_area = _extract_big_stat_spec("AN GIANG 5 TRIỆU DÂN!", "An Giang mới rộng 9.888 km vuông với 5 triệu dân.")
        self.assertIsNotNone(stat_area)
        self.assertEqual(stat_area["unit"], "KM²")
        self.assertEqual(stat_area["caption"], "DIỆN TÍCH LÃNH THỔ")
        self.assertNotEqual(stat_area["caption"], "AN GIANG 5 TRIỆU DÂN!")
        self.assertNotIn("CHIỀU DÀI TOÀN TUYẾN", stat_area["caption"])

        # 3. Contextual speed ("350 km một giờ") & percentage ("9,01%", "28,3%") outrank "9 tháng"
        stat_spd = _extract_big_stat_spec("CHỌN TÀU HAY MÁY BAY?", "Tàu 350 km một giờ chạy thật.")
        self.assertIsNotNone(stat_spd)
        self.assertEqual(stat_spd["unit"], "KM/H")
        stat_gdp = _extract_big_stat_spec("GDP 9 THÁNG TĂNG 9,01%!", "Cả 9 tháng năm 2026, tăng trưởng GDP Việt Nam ước đạt 9,01%.")
        self.assertIsNotNone(stat_gdp)
        self.assertEqual(stat_gdp["unit"], "%")
        self.assertAlmostEqual(float(stat_gdp["number"]), 9.01, places=2)
        stat_pct = _extract_big_stat_spec("MỚI CHI 790/2.793 TỶ!", "Khoản vốn mới giải ngân đạt 28,3%.")
        self.assertIsNotNone(stat_pct)
        self.assertEqual(stat_pct["unit"], "%")
        self.assertAlmostEqual(float(stat_pct["number"]), 28.3, places=1)

        # 3b. Macro multi-nation globe pins ("ĐÔNG NAM Á", "BẮC CỰC") must not receive a single foreign flag badge
        tl_sea = {
            "episode_id": "EP_TEST_SEA_FLAG",
            "fps": 60,
            "shots": [
                {
                    "id": "SHOT_01",
                    "start_frame": 0,
                    "end_frame": 300,
                    "voice": "Cả 5 cường quốc hội tụ về Đông Nam Á.",
                    "visual": "[ZOOM: ĐỊA CẦU | Bán cầu Đông] Từ Washington, Moscow cùng hội tụ về Đông Nam Á.",
                    "popup": "ĐỦ CẢ 5 CƯỜNG QUỐC!",
                }
            ],
            "scene": {"map_layer": {}},
        }
        plan_sea = _default_nc_plan(tl_sea, Path("."), preset_name="vebay_signature")
        for g_pin in (plan_sea["globes"][0].get("pins") or []):
            if "ĐÔNG NAM Á" in str(g_pin.get("label") or "").upper():
                self.assertFalse(g_pin.get("flag_iso2"), f"Macro label must not get single foreign flag: {g_pin}")

        # 3c. Viral Geo units (HA, M³, °C, MW, TR. EUR) & foreign countries (AUS, DEU, PRY, BRA) + year guard
        self.assertEqual(_extract_big_stat_spec("LẤN BIỂN 2.870 HA!", "Mọc lên siêu đảo lấn biển 2.870 ha.")["unit"], "HA")
        self.assertEqual(_extract_big_stat_spec("24.000 TẤN THÉP KHỦNG!", "Đổ 68.000 mét khối bê tông trong 6 năm.")["unit"], "M³")
        self.assertEqual(_extract_big_stat_spec("CHI PHÍ 501 TRIỆU EURO!", "Tổng chi phí 501 triệu euro.")["unit"], "TR. EUR")
        self.assertEqual(_extract_big_stat_spec("NẮNG NÓNG CHẠM 50 ĐỘ!", "Nhiệt độ chạm 50°C.")["unit"], "°C")
        self.assertIsNone(_extract_big_stat_spec("CHỐT TỪ NĂM 1843!", "Xác lập năm 1843."))
        self.assertIsNone(_extract_big_stat_spec("CẦU THÔNG XE 6/2029!", "Mục tiêu thông xe tháng 6 năm 2029."))

        tl_world_geo = {
            "episode_id": "EP_VIRAL_GEO_TEST",
            "fps": 60,
            "shots": [
                {"id": "SHOT_01", "start_frame": 0, "end_frame": 300, "voice": "95% diện tích Australia trống rỗng.", "visual": "[ZOOM: ĐỊA CẦU | Lục địa Australia] Lục địa Australia.", "popup": "95% TRỐNG RỖNG!"},
                {"id": "SHOT_02", "start_frame": 300, "end_frame": 600, "voice": "Cầu nước Magdeburg tại Đức.", "visual": "[ZOOM: SÁT CÔNG TRÌNH | Cầu nước Magdeburg, Đức] Zoom sát.", "popup": "CẦU NƯỚC ĐỨC!"},
                {"id": "SHOT_03", "start_frame": 600, "end_frame": 900, "voice": "Đập Itaipu cấp 90% điện Paraguay.", "visual": "[ZOOM: CẤP KHU VỰC | Đập thủy điện Itaipu, Paraguay] Lưới điện Paraguay.", "popup": "90% ĐIỆN PARAGUAY!"},
            ],
            "scene": {"map_layer": {}},
        }
        plan_wg = _default_nc_plan(tl_world_geo, Path("."), preset_name="vebay_signature")
        iso_wg = {q["id"] for q in (plan_wg.get("osm_queries") or [])}
        self.assertTrue({"AUS", "DEU", "PRY"}.issubset(iso_wg), iso_wg)
        self.assertNotIn("VNM", iso_wg)

        # 4. side_photo_card shows visibly at t=0.25 and t=0.50 when body_director delay guard applies
        with tempfile.TemporaryDirectory() as td:
            ep_dir = Path(td) / "EP_PHOTO_WIN"
            (ep_dir / "assets" / "script_links").mkdir(parents=True, exist_ok=True)
            im_path = ep_dir / "assets" / "script_links" / "SHOT_02.jpg"
            Image.new("RGB", (900, 600), (210, 70, 50)).save(im_path)
            tl = {
                "episode_id": "EP_PHOTO_WIN",
                "fps": 30,
                "shots": [
                    {
                        "id": "SHOT_01",
                        "start_frame": 0,
                        "end_frame": 120,
                        "voice": "Bản đồ 34 tỉnh mới.",
                        "visual": "[ZOOM: CẤP KHU VỰC | Toàn cảnh Việt Nam & Biển Đông] Bản đồ Việt Nam.",
                        "popup": "TỪ 63 CÒN 34 TỈNH!",
                    },
                    {
                        "id": "SHOT_02",
                        "start_frame": 120,
                        "end_frame": 300,
                        "voice": "Nhà Quốc hội bên Quảng trường Ba Đình thông qua nghị quyết.",
                        "visual": "[ZOOM: SÁT CÔNG TRÌNH | Nhà Quốc hội, Quảng trường Ba Đình, Hà Nội] Zoom sát Nhà Quốc hội.",
                        "popup": "461/465 DUYỆT!",
                        "asset_url": "https://upload.wikimedia.org/wikipedia/commons/d/dc/National_Assembly_Building_of_Vietnam_2.jpg",
                        "asset_license": "Wikimedia Commons CC-BY-SA",
                        "resolved_image": str(im_path),
                    },
                ],
                "scene": {"map_layer": {}},
            }
            plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
            w2 = plan["shots"]["SHOT_02"]["widget"]
            self.assertEqual(w2["type"], "side_photo_card")
            self.assertLessEqual(float(w2.get("delay", 1.0)), 0.14)
            self.assertGreaterEqual(float(w2["show_window"][1]), 0.70)

            size = (540, 960)
            sl, st, sr, sb = safe_rect(size)
            base = render_canvas_backdrop(size, "dark_blueprint_grid", t_shot=0.25)
            for t_test in (0.25, 0.50):
                frm = base.copy()
                render_widget(frm, dict(w2), content_top=st + 40, t_shot=t_test, photos={w2["photo_id"]: Image.open(im_path).convert("RGB")}, dark_canvas=True)
                bbox = ImageChops.difference(base.convert("RGB"), frm.convert("RGB")).getbbox()
                self.assertIsNotNone(bbox, f"side_photo_card invisible at t={t_test}")
                self.assertGreaterEqual(bbox[0], sl)
                self.assertGreaterEqual(bbox[1], st)
                self.assertLessEqual(bbox[2] - 1, sr)
                self.assertLessEqual(bbox[3] - 1, sb)


if __name__ == "__main__":
    unittest.main()
