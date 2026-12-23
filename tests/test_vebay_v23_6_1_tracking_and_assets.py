"""VEBAY V23.6.1 Tracking Lock, Single Satellite Map Lock, Split-Flap & Cloned MapEffect Asset Tests."""
from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from backend.script_preflight import validate_script_preflight
from engine.editor_nhieuchuyen.canvases_and_widgets import (
    apply_shot_transition,
    render_widget,
)
from engine.editor_nhieuchuyen.map_tiles_and_osm import (
    SINGLE_CANONICAL_MAP_LOCK,
    _paste_blocky_sprite,
    build_frame_camera_state,
    compute_sovereignty_archipelago_layout,
    is_lonlat_visible_in_frame,
    polygon_screen_centroid,
    prepare_episode_maps,
    project_lonlat_to_frame,
    render_globe_3d_frame,
    render_satellite_map_frame,
    resolve_country_iso_spec,
)
from engine.editor_nhieuchuyen.mapeffect_engine import (
    EXTRA_GEO_FX_PRESETS,
    WEATHER_PRESETS,
    build_vn_34_provinces_zones,
    clamp_asset_size_ratio,
    is_blocked_human_asset,
    rasterize_mapeffect_svg,
    render_geo_locked_weather_layer,
    render_historical_stamp_template,
    render_kinetic_text_fx,
    render_on_map_chart,
    resolve_3d_object_sprite,
)
from engine.editor_nhieuchuyen.renderer import _distill_doc_headline

ROOT = Path(__file__).resolve().parents[1]


class ClonedMapEffectAndSingleMapTests(unittest.TestCase):
    def test_cloned_mapeffect_manifest_non_human_and_svg_gradients(self) -> None:
        mpath = ROOT / "assets" / "mapeffect" / "manifest.json"
        self.assertTrue(mpath.is_file(), f"Missing cloned MapEffect manifest: {mpath}")
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        counts = manifest.get("counts") or {}
        self.assertGreaterEqual(int(counts.get("models", 0)), 35)
        self.assertGreaterEqual(int(counts.get("sprites", 0)), 35)
        self.assertGreaterEqual(int(counts.get("icons", 0)), 250)
        self.assertGreaterEqual(int(counts.get("presets", 0)), 19)

        for key in ("models", "sprites", "icons", "presets"):
            for rel_item in manifest.get(key) or []:
                self.assertFalse(
                    is_blocked_human_asset(str(rel_item)),
                    f"Blocked human item leaked in manifest[{key}]: {rel_item}",
                )

        # Cloned gradient SVGs (e.g. gold pins / holo / icon_dong) must render non-black gradient RGBs
        pins_svgs = sorted((ROOT / "assets" / "mapeffect" / "icons" / "pins_svg").glob("*.svg"))
        self.assertGreaterEqual(len(pins_svgs), 35)
        for sample_svg in pins_svgs[:5]:
            im = rasterize_mapeffect_svg(sample_svg, 96, 96)
            arr = np.asarray(im)
            nz = arr[..., 3] > 20
            self.assertGreater(int(nz.sum()), 40, sample_svg.name)
            self.assertGreater(float(arr[nz, :3].max()), 80.0, f"Gradient collapsed to black in {sample_svg.name}")

    def test_single_canonical_satellite_map_lock_ignores_shot_style_lut_changes(self) -> None:
        self.assertTrue(SINGLE_CANONICAL_MAP_LOCK)
        mosaic = Image.new("RGB", (512, 512), (48, 92, 64))
        ImageDraw.Draw(mosaic).rectangle((0, 0, 220, 512), fill=(18, 52, 94))
        meta = {"zoom": 6, "tx0": 50, "ty0": 28}
        base_cfg = {
            "center": [107.8, 16.2],
            "end_center": [107.8, 16.2],
            "zoom": 6.2,
            "end_zoom": 6.2,
            "shot_dur_s": 5.0,
            "instant_overlays": True,
            "auto_phase_a_push": False,
            "water_specular": False,
            "cas_strength": 0.0,
            "focus_dimming": 0.0,
            "spotlight_retain": 1.0,
            "brightness": 1.0,
            "contrast": 1.0,
            "sat": 1.0,
            "vignette_strength": 0.0,
        }
        im_bright = render_satellite_map_frame(
            (180, 320), mosaic, meta, {},
            {**base_cfg, "mapeffect_layers": {"map_style": "tuoi_sang"}}, 0.5,
        ).convert("RGB")
        im_dark = render_satellite_map_frame(
            (180, 320), mosaic, meta, {},
            {**base_cfg, "mapeffect_layers": {"map_style": "toi"}}, 0.5,
        ).convert("RGB")
        im_antique = render_satellite_map_frame(
            (180, 320), mosaic, meta, {},
            {**base_cfg, "mapeffect_layers": {"map_style": "ban_do_co", "map_morph": {"from_style": "toi", "to_style": "xam_xanh"}}}, 0.5,
        ).convert("RGB")
        self.assertEqual(int(np.abs(np.asarray(im_bright).astype(np.int16) - np.asarray(im_dark).astype(np.int16)).max()), 0)
        self.assertEqual(int(np.abs(np.asarray(im_bright).astype(np.int16) - np.asarray(im_antique).astype(np.int16)).max()), 0)


class SovereigntyCentroidLockAndSubpixelTrackingTests(unittest.TestCase):
    def test_hoang_sa_truong_sa_centroid_lock_under_2px_in_globe_and_perspective_3d(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "EP_SOV_LOCK"
            ep.mkdir()
            specs = [q for q in (resolve_country_iso_spec("VNM"),) if q]
            _, osm_polys = prepare_episode_maps(ep, [], specs, render_size=(540, 960))
            vnm_entry = osm_polys["VNM"]
            archs = list(vnm_entry.get("sovereign_archipelagos") or [])
            self.assertEqual(len(archs), 2)

            mosaic = Image.new("RGB", (512, 512), (16, 44, 78))
            meta = {"zoom": 6, "tx0": 50, "ty0": 27}
            cfg_3d = {
                "center": [109.5, 13.8],
                "end_center": [109.5, 13.8],
                "zoom": 5.9,
                "end_zoom": 5.9,
                "bearing_deg": 18.0,
                "end_bearing_deg": 18.0,
                "tilt_deg": 42.0,
                "end_tilt_deg": 42.0,
                "shot_dur_s": 5.0,
                "instant_overlays": True,
                "instant_flag_fill": True,
                "auto_phase_a_push": False,
                "polygons": [{"id": "VNM", "osm_id": "VNM", "flag_fill": True, "show_sovereign_archipelagos": True}],
            }
            render_satellite_map_frame((540, 960), mosaic, meta, osm_polys, cfg_3d, 0.5)
            st_3d = cfg_3d["_live_camera_state"]
            proj_3d = lambda ln, lt: project_lonlat_to_frame(ln, lt, st_3d)
            vis_3d = lambda ln, lt: is_lonlat_visible_in_frame(ln, lt, st_3d)
            mainland_ref_x, _ = proj_3d(109.15, 12.2)

            for arch in archs:
                layout = compute_sovereignty_archipelago_layout(arch, proj_3d, vis_3d, (540, 960))
                self.assertIsNotNone(layout)
                cent = polygon_screen_centroid(layout["oval_pts"])
                lbl_c = layout["label_center"]
                drift = math.hypot(lbl_c[0] - cent[0], lbl_c[1] - cent[1])
                self.assertLessEqual(drift, 2.0, f"3D archipelago label drifted {drift:.3f}px from oval centroid")
                self.assertGreater(lbl_c[0], mainland_ref_x + 15.0, "Archipelago label leaked west onto mainland!")

            cfg_globe = {
                "projection": "globe",
                "center": [109.5, 14.5],
                "end_center": [109.5, 14.5],
                "range_km": 4200.0,
                "end_range_km": 4200.0,
                "tilt_deg": 38.0,
                "end_tilt_deg": 38.0,
                "heading_deg": -20.0,
                "end_heading_deg": -20.0,
                "shot_dur_s": 5.0,
                "instant_overlays": True,
                "auto_phase_a_push": False,
                "polygons": [{"id": "VNM", "osm_id": "VNM", "flag_fill": True, "show_sovereign_archipelagos": True}],
            }
            render_globe_3d_frame((540, 960), osm_polys, cfg_globe, 0.5)
            st_gl = cfg_globe["_live_camera_state"]
            proj_gl = lambda ln, lt: project_lonlat_to_frame(ln, lt, st_gl)
            vis_gl = lambda ln, lt: is_lonlat_visible_in_frame(ln, lt, st_gl)
            for arch in archs:
                layout = compute_sovereignty_archipelago_layout(arch, proj_gl, vis_gl, (540, 960))
                self.assertIsNotNone(layout)
                cent = polygon_screen_centroid(layout["oval_pts"])
                lbl_c = layout["label_center"]
                drift = math.hypot(lbl_c[0] - cent[0], lbl_c[1] - cent[1])
                self.assertLessEqual(drift, 2.0, f"Globe archipelago label drifted {drift:.3f}px from oval centroid")

        # Also validate build_frame_camera_state consistency across modes
        st_flat = build_frame_camera_state("flat_2d", (540, 960), cur_lon=106.0, cur_lat=21.0, mz=10, world_cx=200.0, world_cy=200.0, crop_w=540.0, crop_h=960.0)
        sx0, sy0 = project_lonlat_to_frame(106.0, 21.0, st_flat)
        self.assertTrue(math.isfinite(sx0) and math.isfinite(sy0))

    def test_ground_pin_unclamped_outside_safe_zone_and_subpixel_sprite_monotonicity(self) -> None:
        # 1. Ground pin placed at y ~ 0.78*h (outside 20%..68% safe-zone) must NOT be erased or clamped to 0.68
        mosaic = Image.new("RGB", (512, 512), (20, 42, 70))
        meta = {"zoom": 10, "tx0": 810, "ty0": 448}
        cfg_pin = {
            "center": [105.85, 21.03],
            "end_center": [105.85, 21.03],
            "zoom": 10.5,
            "end_zoom": 10.5,
            "shot_dur_s": 5.0,
            "instant_overlays": True,
            "auto_phase_a_push": False,
            "water_specular": False,
            "cas_strength": 0.0,
            "focus_dimming": 0.0,
            "spotlight_retain": 1.0,
            "vignette_strength": 0.0,
            "pins": [{"id": "low_ground_pin", "lon": 105.85, "lat": 20.89, "label": "DIEM MOC"}],
        }
        out_coords: dict[str, tuple[float, float]] = {}
        im = render_satellite_map_frame((360, 640), mosaic, meta, {}, cfg_pin, 0.8, out_pin_coords=out_coords)
        px, py = out_coords["low_ground_pin"]
        self.assertGreater(py, 640 * 0.68 + 8, f"Ground anchor should remain below safe_b! Got y={py}")
        patch = np.asarray(im.crop((round(px) - 8, round(py) - 8, round(px) + 9, round(py) + 9)).convert("RGB"))
        self.assertGreater(int(patch[..., 0].max()), 200, "Ground pin dot outside 68% should remain visible")

        # 2. Sub-pixel sprite compositing moves center-of-mass monotonically across 0.25px steps
        spr = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        ImageDraw.Draw(spr).ellipse((8, 8, 24, 24), fill=(250, 204, 21, 255))
        x_means: list[float] = []
        for cx_val in (100.0, 100.25, 100.5, 100.75):
            layer = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
            _paste_blocky_sprite(layer, spr, cx_val, 110.0, 32.0, shadow=False)
            alpha = np.asarray(layer, dtype=np.float64)[..., 3]
            xs = np.arange(220, dtype=np.float64)[None, :]
            x_means.append(float((alpha * xs).sum() / max(1.0, alpha.sum())))
        for a, b in zip(x_means, x_means[1:]):
            self.assertGreater(b, a + 0.15, f"Sub-pixel sprite failed monotonic advance: {x_means}")


class SplitFlapVoronoiTransitionAndCleanTextTests(unittest.TestCase):
    def test_split_flap_counter_voronoi_34_anti_zoom_replay_and_clean_text(self) -> None:
        # 1. Shared Split-Flap Counter (#0B1220 card + #F59E0B amber digits) for big_stat & column chart
        cv = Image.new("RGBA", (540, 960), (14, 24, 40, 255))
        render_widget(
            cv,
            {"type": "editorial_big_stat", "number": 318, "unit": "DOANH NGHIỆP", "caption": "QUY MÔ TRIỂN LÃM", "instant": True},
            content_top=220,
            t_shot=0.8,
            photos={},
        )
        arr = np.asarray(cv.convert("RGB"))
        amber_px = (arr[..., 0] > 210) & (arr[..., 1] > 120) & (arr[..., 2] < 45)
        navy_px = (arr[..., 0] < 20) & (arr[..., 1] < 30) & (arr[..., 2] < 48)
        self.assertGreater(int(amber_px.sum()), 120)
        self.assertGreater(int(navy_px.sum()), 3000)

        cv_col = Image.new("RGBA", (540, 960), (14, 24, 40, 255))
        render_on_map_chart(
            cv_col,
            {"chart_type": "column", "title": "THỐNG KÊ", "rows": [{"label": "DOANH NGHIỆP", "value": 318}, {"label": "QUỐC GIA", "value": 37}]},
            content_top=220,
            t_shot=0.85,
        )
        arr_c = np.asarray(cv_col.convert("RGB"))
        self.assertGreater(int(((arr_c[..., 0] > 210) & (arr_c[..., 1] > 120) & (arr_c[..., 2] < 45)).sum()), 120)

        # 2. 34 Voronoi provinces clipped to VNM mainland, non-highlighted transparent interior, gold border
        z34 = build_vn_34_provinces_zones("Hà Nội")
        self.assertEqual(len(z34), 34)
        self.assertEqual(z34[-1]["name"], "Hà Nội")
        self.assertEqual(z34[0]["fill_alpha"], 0.0)
        self.assertEqual(z34[0]["color"], "#F59E0B")
        self.assertGreater(z34[-1]["fill_alpha"], 0.18)

        # 3. Anti-zoom-replay: speed_ramp_zoom must NOT shrink incoming next_frame < 1.0 (zero border frame flash)
        prev_im = Image.new("RGB", (180, 320), (15, 25, 45))
        next_im = Image.new("RGB", (180, 320), (20, 120, 210))
        ImageDraw.Draw(next_im).rectangle((0, 0, 179, 8), fill=(250, 204, 21))
        trans_late = apply_shot_transition("speed_ramp_zoom", prev_im, next_im, 0.92)
        self.assertGreater(int(np.asarray(trans_late)[2, 90, 0]), 180, "Incoming top strip must not shrink inset!")

        # 4. Zero hud_decode cipher scramble & intact compound "7 CÂY SỐ"
        hk = {"headline": "VIỆT NAM 34 TỈNH", "is_first_shot": True, "shot_dur_s": 5.0}
        cv_t = Image.new("RGBA", (540, 960), (10, 18, 32, 255))
        for ts in (0.04, 0.08, 0.12, 0.5):
            eff_h = {"headline": "VIỆT NAM 34 TỈNH"}
            render_kinetic_text_fx(cv_t, {**hk, **eff_h}, top_y=220, t_shot=ts, preset="hud_decode")
        src_mod = (ROOT / "engine" / "editor_nhieuchuyen" / "mapeffect_engine" / "motion_fx_and_typo.py").read_text(encoding="utf-8")
        self.assertNotIn("01XZ94KT", src_mod)

        dl = _distill_doc_headline(
            "Chỉ cách Hồ Gươm khoảng 7 cây số qua cầu Chương Dương, khu triển lãm trải rộng gần 124 nghìn mét vuông.",
            "3D · STRESS-TEST CHỐNG DOUBLE ZOOM",
        )
        self.assertNotIn("STRESS", dl)
        self.assertNotIn("DOUBLE ZOOM", dl)
        self.assertTrue(dl.endswith("7 CÂY SỐ"), f"Compound '7 CÂY SỐ' broken in headline: {dl!r}")

        dl_biz = _distill_doc_headline(
            "Ngay sát bên là 318 doanh nghiệp từ 37 quốc gia cùng hội tụ.",
            "Biểu đồ cột & Callout vàng",
        )
        self.assertEqual(dl_biz, "SÁT BÊN LÀ 318 DOANH NGHIỆP")

        dl_mat = _distill_doc_headline(
            "Toàn bộ mặt bằng chia làm 7 phân khu trưng bày trong nhà và ngoài trời.",
        )
        self.assertEqual(dl_mat, "TOÀN BỘ MẶT BẰNG")


class ChatbotCatalogAndPreflightSyncTests(unittest.TestCase):
    def test_chatbot_catalogs_single_map_zero_human_and_owner_voice(self) -> None:
        master_p = ROOT / "assets" / "mapeffect" / "vebay_v23_6_chatbot_asset_catalog.json"
        compact_p = ROOT / "assets" / "mapeffect" / "vebay_v23_6_chatbot_prompt_pack.json"
        rules_p = ROOT / "rules.md"
        tpl_p = ROOT / "assets" / "mapeffect" / "presets" / "templates.json"
        doc_p = ROOT / "assets" / "mapeffect" / "presets" / "doc_chu.json"
        pol_p = ROOT / "assets" / "mapeffect" / "presets" / "single_canonical_map_policy.json"

        self.assertTrue(master_p.is_file(), f"Missing {master_p}")
        self.assertTrue(compact_p.is_file(), f"Missing {compact_p}")
        self.assertLess(compact_p.stat().st_size, 25 * 1024, "Compact prompt pack JSON should fit < 25 KB")

        master_txt = master_p.read_text(encoding="utf-8")
        compact_txt = compact_p.read_text(encoding="utf-8")
        rules_txt = rules_p.read_text(encoding="utf-8")
        self.assertNotIn("Hải Đăng", master_txt)
        self.assertNotIn("Hải Đăng", compact_txt)
        self.assertNotIn("Hải Đăng", rules_txt)

        master = json.loads(master_txt)
        compact = json.loads(compact_txt)
        tpl = json.loads(tpl_p.read_text(encoding="utf-8"))
        doc_chu = json.loads(doc_p.read_text(encoding="utf-8"))
        pol = json.loads(pol_p.read_text(encoding="utf-8"))

        self.assertTrue(master["hard_rules"]["single_map_lock"]["enabled"])
        self.assertTrue(pol.get("single_canonical_map_lock"))
        self.assertEqual(master["hard_rules"]["owner_voice_lock"]["voice_label"], "Giọng chính chủ (Phất Bậy)")
        self.assertEqual(doc_chu.get("voice_label"), "Giọng chính chủ (Phất Bậy)")
        self.assertIn("SINGLE_CANONICAL_MAP_LOCK", rules_txt)
        self.assertIn("Giọng chính chủ (Phất Bậy)", compact_txt)

        # Ensure group "nk" (Nhân khẩu hình người) is stripped from allowed_groups and no human asset leaked
        allowed_nhom = {g.get("nhom") for g in (tpl.get("allowed_groups") or [])}
        self.assertNotIn("nk", allowed_nhom)
        self.assertEqual(len(allowed_nhom), 18)

        tags = master["tags_and_engine_ids"]
        for mid in tags["moving_objects_3d"]["ids"]:
            self.assertFalse(is_blocked_human_asset(mid), f"Blocked human key in moving_objects_3d: {mid}")
        for m in tags["moving_objects_3d"]["vebay_blender_3d_non_human"]:
            self.assertFalse(is_blocked_human_asset(m["id"]), f"Blocked human VEBAY 3D asset: {m['id']}")
        for ic in tags["icon_dong_and_stroke_100"]["engine_ids"]:
            self.assertFalse(is_blocked_human_asset(ic), f"Blocked human icon key: {ic}")

    def test_ep_showcase_script_preflight_valid_zero_errors_10_shots(self) -> None:
        ep = ROOT / "episodes" / "EP_SHOWCASE_V23_5_2_FULL_MAPEFFECT_GIA_LAM_2026"
        md = (ep / "script.md").read_text(encoding="utf-8")
        res = validate_script_preflight(ep, md, root=ROOT, auto_fix=False)
        self.assertTrue(res["valid"], f"Expected valid preflight, got errors={res['errors']}")
        self.assertEqual(res["errors"], [])
        self.assertEqual(res["summary"]["shot_count"], 10)

    def test_20json_gia_lam_script_compilation_and_3d_glb_lookup(self) -> None:
        from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import composite_sprite_with_sun_shadow, resolve_3d_object_sprite
        from engine.universal_script_parser import parse_script
        from tools.qa_release_gate import run_pre_render_qa_gate

        ep = ROOT / "episodes" / "EP_DEF_VN_2026_GIA_LAM_V23_6_1"
        self.assertTrue((ep / "script.md").is_file(), f"Missing staged script: {ep / 'script.md'}")

        tl = parse_script(ep)
        self.assertEqual(tl["episode_id"], "EP_DEF_VN_2026_GIA_LAM_V23_6_1")
        self.assertEqual(len(tl["shots"]), 7)

        sh1, sh2, sh3, sh4, sh5, sh6, sh7 = tl["shots"]
        self.assertEqual(sh1["mapeffect_spec"]["text_fx"], "word_pop_gold")
        self.assertEqual(sh1["mapeffect_spec"]["attach_countries"], ["VNM", "USA", "RUS"])
        self.assertEqual([m["asset_id"] for m in sh1["mapeffect_spec"]["moving_objects_3d"]], ["may-bay-phan-luc", "may-bay-phan-luc"])
        self.assertTrue(all(not m.get("stationary") and m.get("heading_lock") == "tangent_screen_bearing" for m in sh1["mapeffect_spec"]["moving_objects_3d"]))
        self.assertEqual(sh2["mapeffect_spec"]["auto_zoning_directive"]["admin_level"], "province_2025_34")
        self.assertTrue(any(p.get("preset") == "icon_net_ve" and p.get("variant") == "net-ghim-ban-do" and p.get("anchor_hint") == "hanoi_center" for p in sh2["mapeffect_spec"]["pin_directives"]))
        self.assertTrue(sh3["mapeffect_spec"]["zoning_glow"]["enabled"])
        self.assertEqual([m["asset_id"] for m in sh3["mapeffect_spec"]["moving_objects_3d"]], ["nha-ga-san-bay", "cau-day-vang"])
        self.assertEqual(str(sh3["mapeffect_spec"].get("photo_callout_style") or "").lower(), "ca_congnghe")
        self.assertEqual(str(sh3["mapeffect_spec"].get("photo_entry_fx") or "").lower(), "sabervao")
        self.assertEqual(sh3["v23_4_spec"]["inset_card"]["card_caption"], "7 phân khu · Khu trải nghiệm 11.000 m²")
        self.assertEqual([m["asset_id"] for m in sh4["mapeffect_spec"]["moving_objects_3d"]], ["tiem_kich_su30", "tiem_kich_su30"])
        self.assertTrue(all(not m.get("stationary") and m.get("heading_lock") == "tangent_screen_bearing" for m in sh4["mapeffect_spec"]["moving_objects_3d"]))
        self.assertEqual(sh4["mapeffect_spec"]["weather_preset"], "may_troi")
        self.assertEqual([m["asset_id"] for m in sh5["mapeffect_spec"]["moving_objects_3d"]], ["dai-bac", "xe_tang"])
        self.assertEqual(sh5["mapeffect_spec"]["radar_radius_km"], 360.0)
        self.assertEqual(sh5["mapeffect_spec"]["pin_directives"][0]["label"], "RADAR RV-02 · 360 KM")
        self.assertEqual(sh5["v23_4_spec"]["inset_card"]["card_caption"], "18,3 tấn · Chạy 70 km/h · Bơi 11,5 km/h")
        self.assertEqual(sh6["asset_url"], "", "Split-Flap-owned SHOT_06 must not load L6 press photo")
        self.assertEqual([r["label"] for r in sh6["mapeffect_spec"]["chart_spec"]["rows"]], ["DOANH NGHIỆP", "QUỐC GIA", "KHÍ TÀI"])
        self.assertEqual([p.get("anchor_hint") for p in sh6["mapeffect_spec"]["pin_directives"]], ["north", "south"])
        self.assertEqual(sh7["sfx"], ["breath_swell"])
        self.assertNotIn("hnm.1cdn.vn", json.dumps(sh7, ensure_ascii=False))

        from PIL import Image
        for aid in ("nha-ga-san-bay", "cau-day-vang", "dai-bac", "may-bay-phan-luc"):
            spr_3d = resolve_3d_object_sprite(aid, size_px=96, heading_deg=45.0)
            self.assertEqual(spr_3d.size, (96, 96))
            self.assertGreater(int(np.asarray(spr_3d)[..., 3].max()), 150)
            if aid == "may-bay-phan-luc":
                rim_layer = Image.new("RGBA", (140, 140), (0, 0, 0, 0))
                composite_sprite_with_sun_shadow(rim_layer, spr_3d, 70.0, 70.0, altitude=0.7, rim_glow=True)
                self.assertGreater(int(np.asarray(rim_layer)[..., 3].max()), 150)

        pre_rep = run_pre_render_qa_gate(ep)
        self.assertTrue(pre_rep["gates"]["geo_accuracy_and_sovereignty"]["passed"], pre_rep["blocked_reasons"])
        self.assertTrue(pre_rep["gates"]["safe_zone_and_camera_diversity"]["passed"], pre_rep["blocked_reasons"])
        self.assertIn("claim_source_table", pre_rep)
        self.assertFalse(any("forbidden_source_attribution" in e for e in pre_rep["blocked_reasons"]), pre_rep["blocked_reasons"])

    def test_v23_6_2_tangent_heading_lock_and_zero_title_clip(self) -> None:
        from PIL import Image
        from engine.editor_nhieuchuyen.canvases_and_widgets import render_widget
        from engine.editor_nhieuchuyen.mapeffect_engine.motion_fx_and_typo import render_kinetic_text_fx
        from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import evaluate_polyline_screen_pose

        def proj(lon: float, lat: float) -> tuple[float, float]:
            return (270.0 + (lon - 105.0) * 120.0, 480.0 - (lat - 21.0) * 120.0)

        pts_east = [[104.0, 21.0], [105.0, 21.0], [106.0, 21.0]]
        pts_north = [[105.0, 20.0], [105.0, 21.0], [105.0, 22.0]]
        pts_ne = [[104.0, 20.0], [105.0, 21.0], [106.0, 22.0]]
        _, _, h_e = evaluate_polyline_screen_pose([proj(ln, lt) for ln, lt in pts_east], 0.5)
        _, _, h_n = evaluate_polyline_screen_pose([proj(ln, lt) for ln, lt in pts_north], 0.5)
        _, _, h_ne = evaluate_polyline_screen_pose([proj(ln, lt) for ln, lt in pts_ne], 0.5)
        self.assertLessEqual(abs((h_e - 0.0 + 180.0) % 360.0 - 180.0), 12.0)
        self.assertLessEqual(abs((h_n - 270.0 + 180.0) % 360.0 - 180.0), 12.0)
        self.assertLessEqual(abs((h_ne - 315.0 + 180.0) % 360.0 - 180.0), 12.0)

        c_mid = Image.new("RGBA", (540, 960), (10, 14, 24, 255))
        c_end = Image.new("RGBA", (540, 960), (10, 14, 24, 255))
        headline = "123.800 M² · 7 PHÂN KHU TRƯNG BÀY"
        render_kinetic_text_fx(c_mid, {"headline": headline, "is_first_shot": True, "shot_dur_s": 7.0}, top_y=192, t_shot=0.35, preset="split_reveal")
        render_kinetic_text_fx(c_end, {"headline": headline, "is_first_shot": True, "shot_dur_s": 7.0}, top_y=192, t_shot=0.75, preset="split_reveal")
        arr_mid = np.asarray(c_mid)
        arr_end = np.asarray(c_end)
        bright_end = np.max(arr_end[192:320, :, :3], axis=2) > 150
        xs = np.where(bright_end)[1]
        self.assertGreater(len(xs), 50)
        x_tail = int(xs.max())
        tail_end = np.max(arr_end[192:320, max(0, x_tail - 12) : x_tail + 1, :3], axis=2) > 150
        tail_mid = np.max(arr_mid[192:320, max(0, x_tail - 12) : x_tail + 1, :3], axis=2) > 150
        self.assertGreaterEqual(int(tail_mid.sum()), int(tail_end.sum() * 0.90))

        ph = Image.new("RGB", (320, 200), (45, 90, 145))
        cv = Image.new("RGBA", (540, 960), (12, 18, 28, 255))
        render_widget(
            cv,
            {
                "type": "side_photo_card",
                "photo_id": "p1",
                "quote_lead": "SÂN BAY GIA LÂM",
                "quote": "7 phân khu · Khu trải nghiệm 11.000 m²",
                "callout_style": "ca_congnghe",
                "entry_fx": "sabervao",
                "x": 0.46,
                "y": 0.39,
                "width": 0.37,
                "aspect": 0.62,
                "show_window": [0.05, 0.80],
            },
            t_shot=0.40,
            content_top=192,
            photos={"p1": ph},
        )
        card_arr = np.asarray(cv)[440:580, 248:450, :3]
        bright_footer_px = int((np.min(card_arr, axis=2) > 185).sum())
        self.assertGreater(bright_footer_px, 40, "Card subtitle must render bright #F8FAFC glyphs")


class V2362AssetSizeLockAndDualScriptsTests(unittest.TestCase):
    def test_asset_size_lock_clamping_all_categories(self) -> None:
        self.assertAlmostEqual(clamp_asset_size_ratio("moving_vehicle", 0.02, 10.0), 0.06, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("moving_vehicle", 0.25, 10.0), 0.09, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("moving_vehicle", 0.04, 14.0), 0.08, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("moving_vehicle", 0.19, 14.0), 0.11, places=4)

        self.assertAlmostEqual(clamp_asset_size_ratio("building_3d", 0.03, 11.0), 0.07, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("building_3d", 0.22, 11.0), 0.11, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("building_3d", 0.05, 13.5), 0.11, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("building_3d", 0.30, 13.5), 0.18, places=4)

        self.assertAlmostEqual(clamp_asset_size_ratio("pin_icon", 0.01, 10.0), 0.06, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("pin_icon", 0.15, 10.0), 0.08, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("pin_icon", 0.02, 13.0), 0.07, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("pin_icon", 0.15, 13.0), 0.09, places=4)

        self.assertAlmostEqual(clamp_asset_size_ratio("card", 0.20, 11.0), 0.34, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("card", 0.65, 11.0), 0.42, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("card", 0.20, 13.5), 0.36, places=4)
        self.assertAlmostEqual(clamp_asset_size_ratio("card", 0.65, 13.5), 0.44, places=4)

        # Split-Flap Counter must dock strictly inside x: 44%..84% and never leak default title
        cv = Image.new("RGBA", (540, 960), (12, 18, 30, 255))
        base = np.asarray(cv).copy()
        render_on_map_chart(
            cv,
            {
                "chart_type": "column",
                "title": "",
                "width_ratio": 0.38,
                "rows": [
                    {"label": "GIỜ PHONG TỎA", "value": 72},
                    {"label": "CỬA NGÕ CHÍNH", "value": 18},
                    {"label": "VÀNH ĐAI (KM)", "value": 100},
                ],
            },
            content_top=192,
            t_shot=0.60,
            cur_zoom=11.5,
        )
        diff = np.abs(np.asarray(cv)[..., :3].astype(np.int16) - base[..., :3].astype(np.int16)).max(axis=2) > 10
        xs = np.where(diff)[1]
        self.assertGreater(len(xs), 100)
        self.assertGreaterEqual(int(xs.min()), round(540 * 0.42), f"Left edge leaked outside right zone: {xs.min()}")
        self.assertLessEqual(int(xs.max()), round(540 * 0.85), f"Right edge exceeded Safe-Zone: {xs.max()}")

    def test_battle_tank_16dir_sprite_and_historical_stamp_and_dong_song(self) -> None:
        self.assertTrue((ROOT / "assets" / "3d" / "models" / "vebay_mil_battle_tank.glb").is_file())
        self.assertTrue((ROOT / "assets" / "3d" / "sprites" / "vebay_mil_battle_tank_16dir.png").is_file())
        spr_t = resolve_3d_object_sprite("tank", heading_deg=0.0, size_px=96)
        spr_x = resolve_3d_object_sprite("xe_tang", heading_deg=90.0, size_px=96)
        self.assertEqual(spr_t.mode, "RGBA")
        self.assertEqual(spr_x.mode, "RGBA")
        self.assertGreater(int(np.asarray(spr_t)[..., 3].max()), 120)
        self.assertGreater(int(np.asarray(spr_x)[..., 3].max()), 120)

        # Historical milestone stamp (ls_moc) renders cleanly in top-right Safe-Zone
        cv_st = Image.new("RGBA", (540, 960), (10, 14, 22, 255))
        base_st = np.asarray(cv_st).copy()
        render_historical_stamp_template(
            cv_st,
            {"preset": "ls_moc", "text": "17/09/1944", "asset_size_ratio": 0.28, "is_first_shot": True, "shot_dur_s": 8.0},
            content_top=240,
            t_shot=0.45,
            shot_dur_s=8.0,
        )
        diff_st = np.abs(np.asarray(cv_st)[..., :3].astype(np.int16) - base_st[..., :3].astype(np.int16)).max(axis=2) > 15
        self.assertGreater(int(diff_st.sum()), 120)

        # dong_song renders while keeping len(WEATHER_PRESETS) == 8
        self.assertEqual(len(WEATHER_PRESETS), 8)
        self.assertIn("dong_song", EXTRA_GEO_FX_PRESETS)
        cv_w = Image.new("RGBA", (540, 960), (10, 14, 22, 255))
        base_w = np.asarray(cv_w).copy()
        render_geo_locked_weather_layer(
            cv_w,
            (540, 960),
            [{"kind": "dong_song", "region_type": "polygon", "points": [[106.6, 10.7], [106.8, 10.7], [106.8, 10.9], [106.6, 10.9]], "intensity": 0.9}],
            lambda ln, lt: (270.0 + (ln - 106.7) * 600.0, 480.0 - (lt - 10.8) * 600.0),
            0.55,
        )
        self.assertGreater(int(np.abs(np.asarray(cv_w)[..., :3].astype(np.int16) - base_w[..., :3].astype(np.int16)).max()), 40)

    def test_zombie_tphcm_and_market_garden_pre_render_qa_gate_pass(self) -> None:
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from engine.universal_script_parser import parse_script
        from tools.qa_release_gate import run_pre_render_qa_gate

        for ep_id in ("EP_WHATIF_ZOMBIE_TPHCM_72H_V23_6_2", "EP_HISTORY_MARKET_GARDEN_1944_V23_6_2"):
            ep_dir = ROOT / "episodes" / ep_id
            pre = run_pre_render_qa_gate(ep_dir)
            self.assertTrue(pre["gates"]["geo_accuracy_and_sovereignty"]["passed"], pre["blocked_reasons"])
            self.assertTrue(pre["gates"]["safe_zone_and_camera_diversity"]["passed"], pre["blocked_reasons"])
            self.assertFalse(any("forbidden_source_attribution" in e for e in pre["blocked_reasons"]), pre["blocked_reasons"])
            tl = parse_script(ep_dir)
            plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
            self.assertEqual(len(tl["shots"]), 7)
            for mo in (sh for m in plan["maps"] for sh in ((m.get("mapeffect_layers") or {}).get("moving_objects_3d") or [])):
                self.assertFalse(is_blocked_human_asset(str(mo.get("asset_id") or "")))

            if ep_id == "EP_WHATIF_ZOMBIE_TPHCM_72H_V23_6_2":
                self.assertTrue(plan["geo_audit_shots"][0]["requires_vn_sovereignty"])
                sh2_me = plan["maps"][0].get("mapeffect_layers") or {}  # maps[0] corresponds to SHOT_01..SHOT_02
                all_w = [w.get("kind") for m in plan["maps"] for w in ((m.get("mapeffect_layers") or {}).get("weather") or [])]
                self.assertIn("dong_song", all_w)
                self.assertIn("lua_khoi", all_w)
                self.assertNotIn("QUY MÔ TRIỂN LÃM", json.dumps(plan["maps"], ensure_ascii=False))
            else:
                # World episode isolation + 4-stop routing + Eindhoven/Arnhem pins + ls_moc stamp
                for sh_a in plan["geo_audit_shots"]:
                    self.assertNotEqual(sh_a["country_iso"], "VNM")
                    self.assertNotIn("VNM", sh_a["active_polygons"])
                    self.assertEqual(sh_a["sovereignty_labels"], [])
                maps_by_id = {m["id"]: m for m in plan["maps"]}
                g1_me = (plan["globes"][0].get("mapeffect_layers") or {})
                self.assertEqual((g1_me.get("historical_stamp") or {}).get("text"), "17/09/1944")
                m2_me = (maps_by_id["sig_map_shot_02"].get("mapeffect_layers") or {})
                rt_pts = (m2_me.get("real_routes") or [{}])[0].get("points") or []
                self.assertGreaterEqual(len(rt_pts), 6)
                pin_lbls = [p.get("label") for p in (m2_me.get("pins_v2") or [])]
                self.assertEqual(pin_lbls, ["EINDHOVEN", "ARNHEM"])

    def test_hormuz_v23_6_2_generic_parser_layout_thumb_and_phonetics(self) -> None:
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from engine.universal_script_parser import parse_script
        from engine.vieneu_provider import normalize_vietnamese_narration
        from tools.generate_thumbnail_v2 import audit_thumbnail_layout
        from tools.qa_release_gate import run_pre_render_qa_gate

        ep_dir = ROOT / "episodes" / "EP_GEOPOL_HORMUZ_2026_V23_6_2"
        if not (ep_dir / "script.md").is_file():
            self.skipTest("Hormuz episode script.md not present yet")
        pre = run_pre_render_qa_gate(ep_dir)
        self.assertTrue(pre["gates"]["geo_accuracy_and_sovereignty"]["passed"], pre["blocked_reasons"])
        self.assertTrue(pre["gates"]["safe_zone_and_camera_diversity"]["passed"], pre["blocked_reasons"])
        self.assertFalse(any("forbidden_source_attribution" in e for e in pre["blocked_reasons"]), pre["blocked_reasons"])
        tl = parse_script(ep_dir)
        self.assertEqual(len(tl["shots"]), 7)
        plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")

        # Strict world isolation: 0 VNM polygons or sovereignty labels across all 7 shots
        for sh_a in plan["geo_audit_shots"]:
            self.assertNotEqual(sh_a["country_iso"], "VNM")
            self.assertNotIn("VNM", sh_a["active_polygons"])
            self.assertEqual(sh_a["sovereignty_labels"], [])

        maps_by_id = {m["id"]: m for m in plan["maps"]}
        g1 = plan["globes"][0]
        g1_polys = [p.get("id") for p in (g1.get("polygons") or [])]
        self.assertIn("IRN", g1_polys)
        self.assertIn("OMN", g1_polys)
        g1_me = g1.get("mapeffect_layers") or {}
        self.assertEqual(len(g1_me.get("radar_coverages") or []), 1)
        self.assertEqual((g1_me.get("radar_coverages") or [{}])[0].get("variant"), "concentric_pulse")
        self.assertEqual(len(g1_me.get("pins_v2") or []), 1)
        self.assertEqual((g1_me.get("pins_v2") or [{}])[0].get("preset"), "tam_ngam")
        self.assertEqual((g1_me.get("pins_v2") or [{}])[0].get("label"), "")

        m2_me = maps_by_id["sig_map_shot_02"].get("mapeffect_layers") or {}
        m2_pins = m2_me.get("pins_v2") or []
        self.assertEqual([p.get("label") for p in m2_pins], ["IRAN (BANDAR ABBAS)", "OMAN (MUSANDAM)"])
        self.assertEqual(len(m2_me.get("real_routes") or []), 2)

        m3_objs = (maps_by_id["sig_map_shot_03"].get("mapeffect_layers") or {}).get("moving_objects_3d") or []
        self.assertEqual(len(m3_objs), 3)
        self.assertEqual(len({tuple(o["points"][0]) for o in m3_objs}), 3)

        m4_me = maps_by_id["sig_map_shot_04"].get("mapeffect_layers") or {}
        self.assertEqual((m4_me.get("weather") or [{}])[0].get("region_type"), "point")
        self.assertLess((m4_me.get("weather") or [{}])[0].get("radius_km", 99.0), 5.0)

        m5_me = maps_by_id["sig_map_shot_05"].get("mapeffect_layers") or {}
        self.assertEqual((m5_me.get("radar_coverages") or [{}])[0].get("variant"), "sector_cone")
        self.assertEqual((m5_me.get("pins_v2") or [{}])[0].get("label"), "LUỒNG ĐIỀU PHỐI IRAN")

        m6_me = maps_by_id["sig_map_shot_06"].get("mapeffect_layers") or {}
        self.assertEqual(len((m6_me.get("chart") or {}).get("rows") or []), 3)
        self.assertEqual([p.get("label") for p in (m6_me.get("pins_v2") or [])], ["ĐIỂM NGHẼN HORMUZ"])
        self.assertEqual(maps_by_id["sig_map_shot_06"].get("routes"), [])

        for k_ph, exp_ph in (("Hormuz", "Hoóc-mút"), ("Iran", "I-ran"), ("Oman", "Ô-man"), ("Tehran", "Tê-hê-ran"), ("Washington", "Oa-sinh-tơn")):
            self.assertIn(exp_ph, normalize_vietnamese_narration(k_ph))

        # Verify Thumbnail V2 authored word-budget check accepts Hormuz 2-line Hero Text
        t_audit = audit_thumbnail_layout({
            "width": 1080,
            "height": 1920,
            "text_block_count": 1,
            "headline": "NẮM CỔ HỌNG DẦU MỎ MỸ – IRAN ĐỐI ĐẦU TẠI HORMUZ",
            "lines": ["NẮM CỔ HỌNG DẦU MỎ", "MỸ – IRAN ĐỐI ĐẦU TẠI HORMUZ"],
            "authored_hero_lines": True,
            "word_count": 12,
            "line_count": 2,
            "line_height_ratio": 1.25,
            "line_boxes": [[100, 1140, 980, 1260], [90, 1300, 990, 1420]],
            "text_block_box": [90, 1140, 990, 1420],
            "has_opaque_text_box": False,
            "badge_count": 0,
            "sovereignty_leak": False,
        })
        self.assertTrue(t_audit["passed"], f"Hormuz thumbnail layout audit failed: {t_audit['failures']}")

    def test_libya_med_v23_6_2_arc_semantic_routing_split_flap_and_phonetics(self) -> None:
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from engine.universal_script_parser import parse_script
        from engine.vieneu_provider import normalize_vietnamese_narration
        from tools.generate_thumbnail_v2 import audit_thumbnail_layout
        from tools.qa_release_gate import run_pre_render_qa_gate

        ep_dir = ROOT / "episodes" / "EP_GEOPOL_LIBYA_MED_2026_V23_6_2"
        if not (ep_dir / "script.md").is_file():
            self.skipTest("Libya episode script.md not present yet")
        pre = run_pre_render_qa_gate(ep_dir)
        self.assertTrue(pre["gates"]["geo_accuracy_and_sovereignty"]["passed"], pre["blocked_reasons"])
        self.assertTrue(pre["gates"]["safe_zone_and_camera_diversity"]["passed"], pre["blocked_reasons"])
        self.assertFalse(any("forbidden_source_attribution" in e for e in pre["blocked_reasons"]), pre["blocked_reasons"])
        tl = parse_script(ep_dir)
        self.assertEqual(len(tl["shots"]), 7)
        plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")

        # Strict world isolation: 0 VNM polygons or sovereignty labels across all 7 shots
        for sh_a in plan["geo_audit_shots"]:
            self.assertNotEqual(sh_a["country_iso"], "VNM")
            self.assertNotIn("VNM", sh_a["active_polygons"])
            self.assertEqual(sh_a["sovereignty_labels"], [])

        maps_by_id = {m["id"]: m for m in plan["maps"]}
        g1 = plan["globes"][0]
        g1_polys = [p.get("id") for p in (g1.get("polygons") or [])]
        self.assertIn("LBY", g1_polys)
        self.assertIn("UKR", g1_polys)
        g1_me = g1.get("mapeffect_layers") or {}
        g1_rt = (g1_me.get("real_routes") or [{}])[0]
        self.assertEqual(g1_rt.get("color"), "red")
        self.assertGreater(g1_rt["points"][0][1], 42.0)
        self.assertLess(g1_rt["points"][-1][1], 35.0)

        m2_me = maps_by_id["sig_map_shot_02"].get("mapeffect_layers") or {}
        self.assertEqual([p.get("label") for p in (m2_me.get("pins_v2") or [])], ["BENGHAZI · LIBYA"])
        self.assertEqual((m2_me.get("radar_coverages") or [{}])[0].get("variant"), "concentric_pulse")

        m3_me = maps_by_id["sig_map_shot_03"].get("mapeffect_layers") or {}
        m3_objs = m3_me.get("moving_objects_3d") or []
        self.assertEqual(len(m3_objs), 2)
        self.assertTrue(all(o.get("asset_id") == "tau-cho-hang" for o in m3_objs))
        self.assertTrue(all(o.get("heading_lock") == "tangent_screen_bearing" for o in m3_objs))
        self.assertEqual(len({tuple(o["points"][0]) for o in m3_objs}), 2)
        self.assertEqual((m3_me.get("weather") or [{}])[0].get("kind"), "lua_khoi")
        self.assertEqual((m3_me.get("weather") or [{}])[0].get("region_type"), "point")
        self.assertLess((m3_me.get("weather") or [{}])[0].get("radius_km", 99.0), 5.0)
        self.assertEqual((m3_me.get("historical_stamp") or {}).get("text"), "22/11/2026")

        m4_me = maps_by_id["sig_map_shot_04"].get("mapeffect_layers") or {}
        m4_objs = m4_me.get("moving_objects_3d") or []
        self.assertEqual((m4_objs[0] if m4_objs else {}).get("heading_lock"), "tangent_screen_bearing")
        m4_pins = m4_me.get("pins_v2") or []
        self.assertEqual(len(m4_pins), 2)
        self.assertTrue(all(p.get("preset") == "tam_ngam" and p.get("label") == "" for p in m4_pins))
        self.assertGreater(abs(m4_pins[0]["lat"] - m4_pins[1]["lat"]), 0.01)

        m5_me = maps_by_id["sig_map_shot_05"].get("mapeffect_layers") or {}
        self.assertEqual(len(m5_me.get("real_routes") or []), 2)
        m5_jet = (m5_me.get("moving_objects_3d") or [{}])[0]
        self.assertEqual(m5_jet.get("asset_id"), "may-bay-phan-luc")
        self.assertEqual(m5_jet.get("heading_lock"), "tangent_screen_bearing")
        self.assertLess(m5_jet["points"][-1][1], m5_jet["points"][0][1])
        self.assertEqual((m5_me.get("weather") or [{}])[0].get("kind"), "may_troi")

        m6_me = maps_by_id["sig_map_shot_06"].get("mapeffect_layers") or {}
        m6_rows = (m6_me.get("chart") or {}).get("rows") or []
        self.assertEqual(len(m6_rows), 3)
        self.assertEqual(m6_rows[1].get("display"), "07")
        self.assertEqual(m6_rows[2].get("display"), "02")
        self.assertEqual([p.get("label") for p in (m6_me.get("pins_v2") or [])], ["BENGHAZI"])

        m7_pins = (maps_by_id["sig_map_shot_07"].get("mapeffect_layers") or {}).get("pins_v2") or []
        self.assertEqual(m7_pins[0].get("label"), "ĐỊA TRUNG HẢI")

        for k_ph, exp_ph in (
            ("Benghazi", "Ben-ga-di"),
            ("Libya", "Li-bi"),
            ("Merkuri", "Méc-ku-ri"),
            ("Angara", "An-ga-ra"),
            ("Ukraine", "U-crai-na"),
            ("Kyiv", "Ki-ép"),
            ("Moscow", "Mát-xcơ-va"),
        ):
            self.assertIn(exp_ph, normalize_vietnamese_narration(k_ph))

        t_audit = audit_thumbnail_layout({
            "width": 1080,
            "height": 1920,
            "text_block_count": 1,
            "headline": "ĐÁNH CHÌM TÀU NGA Ở LIBYA MẶT TRẬN MỚI CÁCH 1.500 KM",
            "lines": ["ĐÁNH CHÌM TÀU NGA Ở LIBYA", "MẶT TRẬN MỚI CÁCH 1.500 KM"],
            "authored_hero_lines": True,
            "word_count": 12,
            "line_count": 2,
            "line_height_ratio": 1.25,
            "line_boxes": [[100, 1140, 980, 1260], [90, 1300, 990, 1420]],
            "text_block_box": [90, 1140, 990, 1420],
            "has_opaque_text_box": False,
            "badge_count": 0,
            "sovereignty_leak": False,
        })
        self.assertTrue(t_audit["passed"], f"Libya thumbnail layout audit failed: {t_audit['failures']}")

    def test_system_wide_60fps_lock_and_suwalki_gap_nato_v23_6_2(self) -> None:
        from engine.delivery_policy import DELIVERY_FPS, PREVIEW_FPS
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from engine.universal_script_parser import parse_script
        from engine.vieneu_provider import normalize_vietnamese_narration
        from tools.generate_thumbnail_v2 import audit_thumbnail_layout
        from tools.qa_release_gate import run_pre_render_qa_gate

        self.assertEqual(DELIVERY_FPS, 60)
        self.assertEqual(PREVIEW_FPS, 60)
        master_cat = json.loads((ROOT / "assets" / "mapeffect" / "vebay_v23_6_chatbot_asset_catalog.json").read_text(encoding="utf-8"))
        compact_cat_p = ROOT / "assets" / "mapeffect" / "vebay_v23_6_chatbot_prompt_pack.json"
        compact_cat = json.loads(compact_cat_p.read_text(encoding="utf-8"))
        self.assertLess(compact_cat_p.stat().st_size, 25 * 1024)
        self.assertEqual(master_cat["hard_rules"]["fps_lock"]["fps"], 60)
        self.assertEqual(compact_cat["fps_lock"], 60)

        ep_dir = ROOT / "episodes" / "EP_GEOPOL_SUWALKI_GAP_NATO_V23_6_2"
        self.assertTrue((ep_dir / "script.md").is_file(), "Suwalki script.md must exist")
        pre = run_pre_render_qa_gate(ep_dir)
        self.assertTrue(pre["gates"]["geo_accuracy_and_sovereignty"]["passed"], pre["blocked_reasons"])
        self.assertTrue(pre["gates"]["safe_zone_and_camera_diversity"]["passed"], pre["blocked_reasons"])
        self.assertEqual(pre["claim_source_table"]["status"], "PASS")
        self.assertEqual(pre["blocked_reasons"], ["sig_map_shot_05:entity[0]:appropriate_military_aircraft_model_required"])
        tl = parse_script(ep_dir)
        self.assertEqual(int(tl["fps"]), 60)
        self.assertEqual(len(tl["shots"]), 7)
        plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")

        for sh_a in plan["geo_audit_shots"]:
            self.assertNotEqual(sh_a["country_iso"], "VNM")
            self.assertNotIn("VNM", sh_a["active_polygons"])
            self.assertEqual(sh_a["sovereignty_labels"], [])

        maps_by_id = {m["id"]: m for m in plan["maps"]}
        g1 = plan["globes"][0]
        g1_polys = [p.get("id") for p in (g1.get("polygons") or [])]
        for iso_req in ("POL", "LTU", "RUS"):
            self.assertIn(iso_req, g1_polys)
        g1_pins = (g1.get("mapeffect_layers") or {}).get("pins_v2") or []
        self.assertEqual(len(g1_pins), 1)
        self.assertEqual(g1_pins[0].get("preset"), "tam_ngam")
        self.assertEqual(g1_pins[0].get("label"), "")

        m2_me = maps_by_id["sig_map_shot_02"].get("mapeffect_layers") or {}
        m2_pins = m2_me.get("pins_v2") or []
        self.assertEqual([p.get("label") for p in m2_pins], ["KALININGRAD (NGA)", "BELARUS"])
        self.assertLess(m2_pins[0]["lon"], m2_pins[1]["lon"])
        self.assertEqual(len(m2_me.get("auto_zones") or []), 3)

        m3_me = maps_by_id["sig_map_shot_03"].get("mapeffect_layers") or {}
        m3_rts = m3_me.get("real_routes") or []
        self.assertEqual(len(m3_rts), 1)
        self.assertGreater(m3_rts[0]["points"][-1][1], m3_rts[0]["points"][0][1])
        m3_objs = m3_me.get("moving_objects_3d") or []
        self.assertEqual(len(m3_objs), 1)
        self.assertEqual(m3_objs[0].get("asset_id"), "xe-container")
        self.assertEqual(m3_objs[0].get("heading_lock"), "tangent_screen_bearing")
        self.assertGreater(m3_objs[0]["points"][-1][1], m3_objs[0]["points"][0][1])

        m4_me = maps_by_id["sig_map_shot_04"].get("mapeffect_layers") or {}
        m4_objs = m4_me.get("moving_objects_3d") or []
        tanks = [o for o in m4_objs if "tank" in str(o.get("asset_id") or "") or "xe_tang" in str(o.get("asset_id") or "")]
        barriers = [o for o in m4_objs if o.get("asset_id") == "hang-rao-bien-gioi"]
        self.assertEqual(len(tanks), 2)
        self.assertTrue(all(t.get("formation") == "pincer_converge" for t in tanks))
        self.assertTrue(all(bool(t.get("rim_glow")) for t in tanks))
        self.assertGreater(tanks[0]["points"][-1][0], tanks[0]["points"][0][0])
        self.assertLess(tanks[1]["points"][-1][0], tanks[1]["points"][0][0])
        self.assertEqual(len(barriers), 1)
        self.assertTrue(barriers[0].get("stationary"))
        self.assertTrue(bool(barriers[0].get("rim_glow")))
        m4_routes = m4_me.get("real_routes") or []
        self.assertEqual(len(m4_routes), 2)
        self.assertTrue(all(str(rt.get("color") or "").upper() == "#EF4444" for rt in m4_routes))

        from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import resolve_3d_object_sprite
        import numpy as np
        tank_spr = resolve_3d_object_sprite("xe_tang", heading_deg=15.0, size_px=120)
        tank_arr = np.asarray(tank_spr, dtype=np.float32)
        tank_rgb = tank_arr[tank_arr[..., 3] > 20.0, :3]
        tank_luma = float(np.mean(0.299 * tank_rgb[:, 0] + 0.587 * tank_rgb[:, 1] + 0.114 * tank_rgb[:, 2]))
        self.assertGreaterEqual(tank_luma, 65.0)

        m5_me = maps_by_id["sig_map_shot_05"].get("mapeffect_layers") or {}
        self.assertEqual((m5_me.get("radar_coverages") or [{}])[0].get("variant"), "sector_cone")
        self.assertGreaterEqual((m5_me.get("radar_coverages") or [{}])[0].get("radius_km", 0.0), 100.0)
        self.assertEqual([p.get("label") for p in (m5_me.get("pins_v2") or [])], ["HẠM ĐỘI BALTIC"])
        self.assertEqual((m5_me.get("moving_objects_3d") or [{}])[0].get("asset_id"), "may-bay-phan-luc")

        m6_me = maps_by_id["sig_map_shot_06"].get("mapeffect_layers") or {}
        m6_rows = (m6_me.get("chart") or {}).get("rows") or []
        self.assertEqual(len(m6_rows), 3)
        self.assertEqual(m6_rows[1].get("display"), "06")
        self.assertEqual([p.get("label") for p in (m6_me.get("pins_v2") or [])], ["SUWALKI"])

        m7_pins = (maps_by_id["sig_map_shot_07"].get("mapeffect_layers") or {}).get("pins_v2") or []
        self.assertEqual(m7_pins[0].get("label"), "SUWALKI 65 KM")

        for k_ph, exp_ph in (
            ("Suwalki", "Xu-oan-ki"),
            ("NATO", "Na-tô"),
            ("Kaliningrad", "Ca-li-nin-grát"),
            ("Belarus", "Bê-la-rút"),
            ("Baltic", "Ban-tích"),
            ("Estonia", "Ép-xtô-ni-a"),
            ("Latvia", "Lát-vi-a"),
            ("Litva", "Lít-va"),
            ("Vilnius", "Vin-ni-út"),
            ("Riga", "Ri-ga"),
            ("Tallinn", "Ta-lin"),
        ):
            self.assertIn(exp_ph, normalize_vietnamese_narration(k_ph))

        t_audit = audit_thumbnail_layout({
            "width": 1080,
            "height": 1920,
            "text_block_count": 1,
            "headline": "TỬ HUYỆT 65 KM CỦA NATO CẮT ĐỨT 3 NƯỚC BALTIC?",
            "lines": ["TỬ HUYỆT 65 KM CỦA NATO", "CẮT ĐỨT 3 NƯỚC BALTIC?"],
            "authored_hero_lines": True,
            "word_count": 11,
            "line_count": 2,
            "line_height_ratio": 1.25,
            "line_boxes": [[100, 1140, 980, 1260], [90, 1300, 990, 1420]],
            "text_block_box": [90, 1140, 990, 1420],
            "has_opaque_text_box": False,
            "badge_count": 0,
            "sovereignty_leak": False,
        })
        self.assertTrue(t_audit["passed"], f"Suwalki thumbnail layout audit failed: {t_audit['failures']}")

    def test_kabul_islamabad_durand_2026_v23_6_2_60fps_alphanumeric_split_flap_and_phonetics(self) -> None:
        from engine.universal_script_parser import parse_script
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from engine.vieneu_provider import normalize_vietnamese_narration
        from tools.generate_thumbnail_v2 import audit_thumbnail_layout
        from tools.qa_release_gate import run_pre_render_qa_gate

        ep_dir = ROOT / "episodes" / "EP_GEOPOL_KABUL_ISLAMABAD_2026_V23_6_2"
        tl = parse_script(ep_dir)
        self.assertEqual(tl["fps"], 60)
        self.assertEqual(len(tl["shots"]), 7)
        pre = run_pre_render_qa_gate(ep_dir)
        self.assertTrue(pre["gates"]["geo_accuracy_and_sovereignty"]["passed"], pre["blocked_reasons"])
        self.assertTrue(pre["gates"]["safe_zone_and_camera_diversity"]["passed"], pre["blocked_reasons"])
        self.assertFalse(any("forbidden_source_attribution" in e for e in pre["blocked_reasons"]), pre["blocked_reasons"])

        plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
        maps_by_id = {m["id"]: m for m in plan.get("maps", []) if isinstance(m, dict) and m.get("id")}

        g1 = plan["globes"][0]
        g1_polys = {p.get("id") for p in (g1.get("polygons") or [])}
        self.assertEqual(g1_polys & {"PAK", "AFG"}, {"PAK", "AFG"})
        m1_me = maps_by_id["sig_map_shot_01"].get("mapeffect_layers") or {}
        self.assertEqual(set(m1_me.get("attach_countries") or []), {"PAK", "AFG"})
        self.assertEqual((m1_me.get("pins_v2") or [{}])[0].get("preset"), "tam_ngam")

        m2_me = maps_by_id["sig_map_shot_02"].get("mapeffect_layers") or {}
        self.assertEqual(len(m2_me.get("real_routes") or []), 1)
        m2_pins = m2_me.get("pins_v2") or []
        self.assertEqual([p.get("label") for p in m2_pins], ["KABUL", "ISLAMABAD"])
        self.assertLess(m2_pins[0]["lon"], m2_pins[1]["lon"])

        m3_me = maps_by_id["sig_map_shot_03"].get("mapeffect_layers") or {}
        m3_jets = [o for o in (m3_me.get("moving_objects_3d") or []) if o.get("asset_id") == "may-bay-phan-luc"]
        self.assertEqual(len(m3_jets), 2)
        self.assertTrue(all(j["points"][-1][0] < j["points"][0][0] for j in m3_jets))
        m3_wx = m3_me.get("weather") or []
        self.assertEqual(len(m3_wx), 1)
        self.assertEqual(m3_wx[0].get("kind"), "lua_khoi")
        self.assertEqual(m3_wx[0].get("region_type"), "point")

        m4_me = maps_by_id["sig_map_shot_04"].get("mapeffect_layers") or {}
        m4_objs = m4_me.get("moving_objects_3d") or []
        barriers = [o for o in m4_objs if o.get("asset_id") == "hang-rao-bien-gioi"]
        cannons = [o for o in m4_objs if o.get("asset_id") == "dai-bac"]
        self.assertEqual(len(barriers), 1)
        self.assertEqual(len(cannons), 1)
        self.assertNotEqual((barriers[0]["lon"], barriers[0]["lat"]), (cannons[0]["lon"], cannons[0]["lat"]))
        m4_pins = m4_me.get("pins_v2") or []
        self.assertEqual(len(m4_pins), 1)
        self.assertEqual(m4_pins[0].get("label"), "ĐÈO KHYBER")
        self.assertGreater(m4_pins[0]["lat"], barriers[0]["lat"])

        m5_me = maps_by_id["sig_map_shot_05"].get("mapeffect_layers") or {}
        m5_objs = m5_me.get("moving_objects_3d") or []
        self.assertEqual(m5_objs[0].get("asset_id"), "xe-container")
        self.assertEqual(m5_objs[0].get("formation"), "queue_line")
        self.assertEqual((m5_me.get("radar_coverages") or [{}])[0].get("variant"), "sector_cone")
        self.assertEqual([p.get("label") for p in (m5_me.get("pins_v2") or [])], ["CỬA NGÕ BỊ KHÓA"])

        m6_me = maps_by_id["sig_map_shot_06"].get("mapeffect_layers") or {}
        m6_rows = (m6_me.get("chart") or {}).get("rows") or []
        self.assertEqual(len(m6_rows), 3)
        self.assertEqual(m6_rows[0].get("value"), 2640.0)
        self.assertEqual(m6_rows[1].get("display"), "02")
        self.assertEqual(m6_rows[2].get("display"), "CAO")
        self.assertEqual([p.get("label") for p in (m6_me.get("pins_v2") or [])], ["TUYẾN DURAND"])

        m7_pins = (maps_by_id["sig_map_shot_07"].get("mapeffect_layers") or {}).get("pins_v2") or []
        self.assertEqual([p.get("label") for p in m7_pins], ["NAM Á 2027", ""])
        self.assertEqual(m7_pins[1].get("preset"), "huy_hieu_luc_giac")

        for k_ph, exp_ph in (
            ("Hindu Kush", "Hin-đu Cút"),
            ("Pakistan", "Pa-ki-xtan"),
            ("Afghanistan", "Áp-ga-ni-xtan"),
            ("Taliban", "Ta-li-ban"),
            ("Kabul", "Ca-bun"),
            ("Islamabad", "I-xla-ma-bát"),
            ("Durand", "Đu-ran"),
            ("Khyber", "Khai-bơ"),
            ("TTP", "Tê-tê-pê"),
        ):
            self.assertIn(exp_ph, normalize_vietnamese_narration(k_ph))

        t_audit = audit_thumbnail_layout({
            "width": 1080,
            "height": 1920,
            "text_block_count": 1,
            "headline": "CỰU ĐỒNG MINH TRỞ MẶT CHẢO LỬA BIÊN GIỚI 2.640 KM",
            "lines": ["CỰU ĐỒNG MINH TRỞ MẶT", "CHẢO LỬA BIÊN GIỚI 2.640 KM"],
            "authored_hero_lines": True,
            "word_count": 11,
            "line_count": 2,
            "line_height_ratio": 1.25,
            "line_boxes": [[100, 1140, 980, 1260], [90, 1300, 990, 1420]],
            "text_block_box": [90, 1140, 990, 1420],
            "has_opaque_text_box": False,
            "badge_count": 0,
            "sovereignty_leak": False,
        })
        self.assertTrue(t_audit["passed"], f"Kabul-Islamabad thumbnail layout audit failed: {t_audit['failures']}")

    def test_song_ma_240km_60fps_v23_6_2_coastal_radar_press_cards_and_sovereignty(self) -> None:
        from engine.universal_script_parser import parse_script
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from tools.generate_thumbnail_v2 import audit_thumbnail_layout
        from tools.qa_release_gate import run_pre_render_qa_gate

        ep_dir = ROOT / "episodes" / "EP_DEF_VN_2026_SONG_MA_240KM_60FPS_V23_6_2"
        tl = parse_script(ep_dir)
        self.assertEqual(tl["fps"], 60)
        self.assertEqual(len(tl["shots"]), 7)
        pre = run_pre_render_qa_gate(ep_dir)
        self.assertTrue(pre["gates"]["geo_accuracy_and_sovereignty"]["passed"], pre["blocked_reasons"])
        self.assertTrue(pre["gates"]["safe_zone_and_camera_diversity"]["passed"], pre["blocked_reasons"])
        self.assertEqual(pre["claim_source_table"]["status"], "PASS")
        self.assertEqual(pre["visual_context_errors"], [])
        self.assertEqual(
            pre["blocked_reasons"],
            [
                "SHOT_03.jpg:subject_place_date_review_required",
                "SHOT_04.jpg:subject_place_date_review_required",
                "SHOT_05.jpg:subject_place_date_review_required",
            ],
        )

        plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
        maps_by_id = {m["id"]: m for m in plan.get("maps", []) if isinstance(m, dict) and m.get("id")}
        shots_by_id = dict(plan.get("shots") or {})

        # SHOT_01: sovereign archipelagos + 12/2026 MM/YYYY stamp
        g1_polys = plan["globes"][0].get("polygons") or []
        self.assertTrue(any(p.get("show_sovereign_archipelagos") for p in g1_polys))
        m1_me = maps_by_id["sig_map_shot_01"].get("mapeffect_layers") or {}
        self.assertEqual((m1_me.get("historical_stamp") or {}).get("text"), "12/2026")

        # SHOT_02: 80 km cyan concentric_pulse anchored at Da Nang coast
        m2_rad = (maps_by_id["sig_map_shot_02"].get("mapeffect_layers") or {}).get("radar_coverages") or []
        self.assertEqual(len(m2_rad), 1)
        self.assertEqual((m2_rad[0]["lon"], m2_rad[0]["lat"]), (108.25, 16.08))
        self.assertEqual(m2_rad[0]["radius_km"], 80.0)
        self.assertEqual(m2_rad[0]["variant"], "concentric_pulse")
        self.assertEqual(m2_rad[0]["color"], "cyan")

        # SHOT_03: 240 km amber sector_cone anchored at Da Nang coast + clean side_photo_card
        m3_rad = (maps_by_id["sig_map_shot_03"].get("mapeffect_layers") or {}).get("radar_coverages") or []
        self.assertEqual(len(m3_rad), 1)
        self.assertEqual((m3_rad[0]["lon"], m3_rad[0]["lat"]), (108.25, 16.08))
        self.assertEqual(m3_rad[0]["radius_km"], 240.0)
        self.assertEqual(m3_rad[0]["variant"], "sector_cone")
        self.assertEqual(m3_rad[0]["azimuth_deg"], 335.0)
        self.assertEqual(m3_rad[0]["color"], "amber")
        w3 = shots_by_id["SHOT_03"].get("widget") or {}
        self.assertEqual(w3.get("type"), "side_photo_card")
        self.assertEqual(w3.get("width"), 0.38)
        self.assertIn("VSM-02", w3.get("quote_lead") or "")
        self.assertEqual(w3.get("quote"), "")

        # SHOT_04: coastal_launcher + offshore_target + amber missile arc + locked reticle & fire
        m4_me = maps_by_id["sig_map_shot_04"].get("mapeffect_layers") or {}
        m4_objs = m4_me.get("moving_objects_3d") or []
        launchers = [o for o in m4_objs if o.get("asset_id") == "xe-container"]
        targets = [o for o in m4_objs if o.get("asset_id") == "tau-cho-hang"]
        self.assertEqual(len(launchers), 1)
        self.assertEqual(launchers[0].get("placement_hint"), "coastal_launcher")
        self.assertEqual(len(targets), 1)
        self.assertEqual(targets[0].get("placement_hint"), "offshore_target")
        tgt_pts = targets[0]["points"]
        tgt_mid = (round((tgt_pts[0][0] + tgt_pts[-1][0]) * 0.5, 5), round((tgt_pts[0][1] + tgt_pts[-1][1]) * 0.5, 5))
        m4_routes = m4_me.get("real_routes") or []
        self.assertEqual(len(m4_routes), 1)
        self.assertEqual(m4_routes[0].get("color"), "amber")
        m4_pins = m4_me.get("pins_v2") or []
        self.assertEqual(m4_pins[0].get("preset"), "tam_ngam")
        self.assertEqual((m4_pins[0]["lon"], m4_pins[0]["lat"]), tgt_mid)
        m4_wx = m4_me.get("weather") or []
        self.assertEqual(m4_wx[0].get("kind"), "lua_khoi")
        self.assertEqual(tuple(m4_wx[0]["center"]), tgt_mid)
        w4 = shots_by_id["SHOT_04"].get("widget") or {}
        self.assertEqual(w4.get("width"), 0.38)

        # SHOT_05: 100 km concentric_pulse radar + jet + split_upper/split_lower clear of right card
        m5_me = maps_by_id["sig_map_shot_05"].get("mapeffect_layers") or {}
        m5_rad = m5_me.get("radar_coverages") or []
        self.assertEqual(m5_rad[0]["radius_km"], 100.0)
        self.assertEqual(m5_rad[0]["variant"], "concentric_pulse")
        self.assertEqual((m5_me.get("moving_objects_3d") or [{}])[0].get("asset_id"), "may-bay-phan-luc")
        m5_pins = m5_me.get("pins_v2") or []
        self.assertEqual([p.get("label") for p in m5_pins], ["TIA CHỚP 70 KM", "S-125-VT 100 KM"])
        self.assertTrue(all(p["lon"] <= 105.89 for p in m5_pins))
        self.assertEqual((shots_by_id["SHOT_05"].get("widget") or {}).get("width"), 0.36)

        # SHOT_06: Split-Flap Counter (240, 70, 100) + left-side VCS-01 pin
        m6_me = maps_by_id["sig_map_shot_06"].get("mapeffect_layers") or {}
        m6_rows = (m6_me.get("chart") or {}).get("rows") or []
        self.assertEqual([r.get("value") for r in m6_rows], [240.0, 70.0, 100.0])
        m6_pins = m6_me.get("pins_v2") or []
        self.assertEqual([p.get("label") for p in m6_pins], ["TRƯỜNG SƠN VCS-01"])
        self.assertLess(m6_pins[0]["lon"], maps_by_id["sig_map_shot_06"]["center"][0])

        t_audit = audit_thumbnail_layout({
            "width": 1080,
            "height": 1920,
            "text_block_count": 1,
            "headline": "TÊN LỬA SÔNG MÃ 240 KM MÔ PHỎNG TẦM BẮN BIỂN ĐÔNG",
            "lines": ["TÊN LỬA SÔNG MÃ 240 KM", "MÔ PHỎNG TẦM BẮN BIỂN ĐÔNG"],
            "authored_hero_lines": True,
            "word_count": 11,
            "line_count": 2,
            "line_height_ratio": 1.25,
            "line_boxes": [[95, 1140, 985, 1260], [90, 1300, 990, 1420]],
            "text_block_box": [90, 1140, 990, 1420],
            "has_opaque_text_box": False,
            "badge_count": 0,
            "sovereignty_leak": False,
        })
        self.assertTrue(t_audit["passed"], f"Song Ma thumbnail layout audit failed: {t_audit['failures']}")

    def test_phu_quoc_apec_2027_60fps_v23_6_2_templates_donut_wave_and_voice_moods(self) -> None:
        from PIL import Image

        from engine.editor_nhieuchuyen.mapeffect_engine import (
            EXTRA_GEO_FX_PRESETS,
            render_callout_layer,
            render_geo_locked_weather_layer,
            render_historical_stamp_template,
            render_on_map_chart,
            render_template_popup_layer,
        )
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from engine.universal_script_parser import parse_script
        from tools.generate_thumbnail_v2 import audit_thumbnail_layout

        ep_dir = ROOT / "episodes" / "EP_INFRA_VN_2026_PHU_QUOC_APEC_60FPS_V23_6_2"
        if not (ep_dir / "script.md").is_file():
            self.skipTest("Phu Quoc APEC script.md not staged locally")

        tl = parse_script(ep_dir)
        self.assertEqual(int(tl["fps"]), 60)
        self.assertEqual(len(tl["shots"]), 10)
        expected_moods = [
            "hook", "story", "story", "hook", "climax",
            "story", "climax", "story", "climax", "finale",
        ]
        self.assertEqual(
            [str((sh.get("v23_4_vo") or {}).get("mood") or "") for sh in tl["shots"]],
            expected_moods,
        )
        self.assertIn("song_bien", EXTRA_GEO_FX_PRESETS)

        from tools.qa_release_gate import run_pre_render_qa_gate
        pre = run_pre_render_qa_gate(ep_dir)
        self.assertTrue(pre["passed"], f"Phu Quoc pre_render QA failed: {pre['blocked_reasons']}")

        plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
        shots_by_id = plan["shots"]
        self.assertEqual(len(shots_by_id), 10)

        # No fake auto big_stat cards on dense MapEffect shots
        for sid, sh_cfg in shots_by_id.items():
            wdg = sh_cfg.get("widget")
            if isinstance(wdg, dict):
                self.assertNotEqual(wdg.get("type"), "editorial_big_stat", f"Unexpected fake big_stat on {sid}: {wdg}")

        # SHOT_01..10 key directives compile accurately
        sh1_me = shots_by_id["SHOT_01"]["mapeffect_layers"]
        self.assertEqual((sh1_me.get("template_popup") or {}).get("preset"), "thongbao")
        self.assertEqual(sh1_me.get("text_fx"), "impact_slam")

        sh2_me = shots_by_id["SHOT_02"]["mapeffect_layers"]
        self.assertEqual((sh2_me.get("historical_stamp") or {}).get("mode"), "timeline_ribbon")
        self.assertIn("→", str((sh2_me.get("historical_stamp") or {}).get("text") or ""))
        self.assertEqual(sh2_me.get("text_fx"), "typewriter_tactical")

        sh3_me = shots_by_id["SHOT_03"]["mapeffect_layers"]
        self.assertEqual((sh3_me.get("chart") or {}).get("type"), "donut")
        self.assertEqual([r.get("value") for r in (sh3_me["chart"].get("rows") or [])], [11.0, 10.0])
        self.assertTrue(sh3_me.get("auto_zones"))

        sh4_me = shots_by_id["SHOT_04"]["mapeffect_layers"]
        self.assertEqual((sh4_me.get("moving_objects_3d") or [{}])[0].get("asset_id"), "may-bay-phan-luc")
        self.assertEqual((shots_by_id["SHOT_04"].get("widget") or {}).get("type"), "side_photo_card")

        sh5_me = shots_by_id["SHOT_05"]["mapeffect_layers"]
        self.assertEqual((sh5_me.get("moving_objects_3d") or [{}])[0].get("asset_id"), "nha-ga-san-bay")
        self.assertTrue((sh5_me.get("callout") or {}).get("coexist_with_photo_card"))
        self.assertEqual((sh5_me.get("callout") or {}).get("anchor_side"), "left")
        self.assertEqual((shots_by_id["SHOT_05"].get("widget") or {}).get("type"), "side_photo_card")

        sh6_me = shots_by_id["SHOT_06"]["mapeffect_layers"]
        self.assertTrue(sh6_me.get("real_routes"))
        self.assertGreaterEqual(len(sh6_me["real_routes"][0].get("points") or []), 2)
        self.assertEqual(len(sh6_me.get("moving_objects_3d") or []), 2)
        self.assertEqual((sh6_me.get("callout") or {}).get("style"), "elbow_leader_text")

        sh8_me = shots_by_id["SHOT_08"]["mapeffect_layers"]
        self.assertEqual((sh8_me.get("chart") or {}).get("type"), "column")
        self.assertEqual([r.get("value") for r in (sh8_me["chart"].get("rows") or [])], [22000.0, 21860.0, 9000.0])
        self.assertEqual((sh8_me.get("weather") or [{}])[0].get("kind"), "song_bien")

        self.assertEqual((shots_by_id["SHOT_09"].get("widget") or {}).get("template_style"), "pc_bao")
        self.assertEqual((shots_by_id["SHOT_10"]["mapeffect_layers"].get("template_popup") or {}).get("preset"), "yt")

        # Smoke render new visuals (donut, timeline_ribbon, song_bien, thongbao/yt popups, left-coexist ca_congNghe)
        canvas = Image.new("RGBA", (540, 960), (8, 16, 30, 255))
        proj = lambda ln, lt: (270.0 + (ln - 103.98) * 3000.0, 480.0 - (lt - 10.15) * 3000.0)
        render_geo_locked_weather_layer(canvas, canvas.size, [{"kind": "song_bien", "region_type": "point", "center": [103.97, 10.14], "radius_km": 6.0}], proj, 0.5)
        render_on_map_chart(canvas, sh3_me["chart"], content_top=260, t_shot=0.6)
        render_historical_stamp_template(canvas, sh2_me["historical_stamp"], content_top=260, t_shot=0.6)
        render_template_popup_layer(canvas, sh1_me["template_popup"], content_top=260, t_shot=0.6)
        render_callout_layer(canvas, sh5_me["callout"], project_fn=proj, content_top=260, t_shot=0.6)

        t_audit = audit_thumbnail_layout({
            "width": 1080,
            "height": 1920,
            "text_block_count": 1,
            "headline": "PHÚ QUỐC ĐÓN APEC 2027 21 DỰ ÁN · 186.000 TỶ",
            "lines": ["PHÚ QUỐC ĐÓN APEC 2027", "21 DỰ ÁN · 186.000 TỶ"],
            "authored_hero_lines": True,
            "word_count": 10,
            "line_count": 2,
            "line_height_ratio": 1.25,
            "line_boxes": [[95, 1140, 985, 1260], [90, 1300, 990, 1420]],
            "text_block_box": [90, 1140, 990, 1420],
            "has_opaque_text_box": False,
            "badge_count": 0,
            "sovereignty_leak": False,
        })
        self.assertTrue(t_audit["passed"], f"Phu Quoc thumbnail layout audit failed: {t_audit['failures']}")

    def test_great_wall_walk_848_days_60fps_v23_6_2_crackwall_charts_and_popups(self) -> None:
        from PIL import Image

        from engine.editor_nhieuchuyen.mapeffect_engine import (
            render_on_map_chart,
            render_template_popup_layer,
            resolve_3d_object_sprite,
        )
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan
        from engine.universal_script_parser import parse_script
        from tools.generate_thumbnail_v2 import audit_thumbnail_layout

        ep_dir = ROOT / "episodes" / "EP_WHATIF_WALK_GREAT_WALL_DAY_BY_DAY_60FPS_V23_6_2"
        if not (ep_dir / "script.md").is_file():
            self.skipTest("Great Wall 848-day script.md not staged locally")

        # Cloned MapEffect object asset crackwall.png must exist locally and resolve without placeholder
        crack_png = ROOT / "assets" / "mapeffect" / "objects" / "crackwall.png"
        self.assertTrue(crack_png.is_file(), f"Missing cloned crackwall asset: {crack_png}")
        spr_cw = resolve_3d_object_sprite("crackwall", size_px=96)
        spr_vn = resolve_3d_object_sprite("vet_nut", size_px=96)
        self.assertEqual(spr_cw.size, (96, 96))
        self.assertEqual(spr_vn.size, (96, 96))

        tl = parse_script(ep_dir)
        self.assertEqual(int(tl["fps"]), 60)
        self.assertEqual(len(tl["shots"]), 12)
        expected_moods = [
            "hook", "story", "hook", "climax", "story", "climax",
            "climax", "hook", "story", "climax", "story", "finale",
        ]
        self.assertEqual(
            [str((sh.get("v23_4_vo") or {}).get("mood") or "") for sh in tl["shots"]],
            expected_moods,
        )

        plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
        shots_by_id = plan["shots"]
        self.assertEqual(len(shots_by_id), 12)

        # World China episode must never leak VNM sovereignty polygons or labels
        for sh_a in (plan.get("geo_audit_shots") or []):
            self.assertNotEqual(sh_a.get("country_iso"), "VNM")
            self.assertEqual(sh_a.get("sovereign_labels") or [], [])

        for sid, sh_cfg in shots_by_id.items():
            wdg = sh_cfg.get("widget")
            if isinstance(wdg, dict):
                self.assertNotEqual(wdg.get("type"), "editorial_big_stat", f"Unexpected fake big_stat on {sid}: {wdg}")

        self.assertTrue(shots_by_id["SHOT_01"]["mapeffect_layers"].get("real_routes"))
        self.assertEqual((shots_by_id["SHOT_01"]["mapeffect_layers"].get("template_popup") or {}).get("preset"), "thongbao")
        self.assertEqual((shots_by_id["SHOT_02"]["mapeffect_layers"].get("moving_objects_3d") or [{}])[0].get("asset_id"), "hang-rao-bien-gioi")
        self.assertEqual((shots_by_id["SHOT_02"]["mapeffect_layers"].get("weather") or [{}])[0].get("kind"), "song_bien")
        self.assertEqual((shots_by_id["SHOT_02"].get("widget") or {}).get("type"), "side_photo_card")

        sh3_ch = shots_by_id["SHOT_03"]["mapeffect_layers"].get("chart") or {}
        self.assertEqual(sh3_ch.get("type"), "horizontal_bar")
        self.assertEqual([r.get("value") for r in (sh3_ch.get("rows") or [])], [5.0, 2.5, 1.5])

        self.assertEqual((shots_by_id["SHOT_04"]["mapeffect_layers"].get("callout") or {}).get("anchor_side"), "right")
        self.assertEqual((shots_by_id["SHOT_05"].get("widget") or {}).get("type"), "side_photo_card")
        self.assertEqual((shots_by_id["SHOT_05"]["mapeffect_layers"].get("callout") or {}).get("anchor_side"), "left")
        self.assertTrue((shots_by_id["SHOT_05"]["mapeffect_layers"].get("callout") or {}).get("coexist_with_photo_card"))

        sh6_mo = shots_by_id["SHOT_06"]["mapeffect_layers"].get("moving_objects_3d") or []
        self.assertEqual(sh6_mo[0].get("asset_id"), "vet_nut")
        self.assertTrue(sh6_mo[0].get("stationary"))
        self.assertTrue(shots_by_id["SHOT_06"]["mapeffect_layers"].get("real_routes"))

        sh7_ch = shots_by_id["SHOT_07"]["mapeffect_layers"].get("chart") or {}
        self.assertEqual(sh7_ch.get("type"), "line")
        self.assertEqual(len(sh7_ch.get("rows") or []), 5)

        # Current SHOT_08 script: Ghim bảng tên (left) + baonb press clipping card (right), no pc_so popup.
        sh8_me = shots_by_id["SHOT_08"]["mapeffect_layers"]
        self.assertEqual(sh8_me.get("photo_card_style"), "baonb")
        sh8_pin_lbls = [str(p.get("label") or "") for p in (sh8_me.get("pin_directives") or [])]
        self.assertIn("GIA DỤC QUAN · 41,7%", sh8_pin_lbls)
        self.assertEqual((shots_by_id["SHOT_08"].get("widget") or {}).get("type"), "side_photo_card")

        self.assertEqual((shots_by_id["SHOT_10"]["mapeffect_layers"].get("chart") or {}).get("type"), "column")
        self.assertEqual([r.get("value") for r in (shots_by_id["SHOT_10"]["mapeffect_layers"]["chart"].get("rows") or [])], [21196.0, 8851.0, 848.0])
        self.assertEqual((shots_by_id["SHOT_12"]["mapeffect_layers"].get("template_popup") or {}).get("preset"), "cmt")

        canvas = Image.new("RGBA", (540, 960), (8, 16, 30, 255))
        render_on_map_chart(canvas, sh3_ch, content_top=260, t_shot=0.7)
        render_on_map_chart(canvas, sh7_ch, content_top=260, t_shot=0.7)
        render_template_popup_layer(canvas, shots_by_id["SHOT_12"]["mapeffect_layers"]["template_popup"], content_top=260, t_shot=0.7)

        t_audit = audit_thumbnail_layout({
            "width": 1080,
            "height": 1920,
            "text_block_count": 1,
            "headline": "ĐI BỘ VẠN LÝ TRƯỜNG THÀNH NGÀY 1 → NGÀY 848 MỚI TỚI",
            "lines": ["ĐI BỘ VẠN LÝ TRƯỜNG THÀNH", "NGÀY 1 → NGÀY 848 MỚI TỚI"],
            "authored_hero_lines": True,
            "word_count": 12,
            "line_count": 2,
            "line_height_ratio": 1.24,
            "line_boxes": [[80, 1140, 1000, 1260], [90, 1300, 990, 1420]],
            "text_block_box": [80, 1140, 1000, 1420],
            "has_opaque_text_box": False,
            "badge_count": 0,
            "sovereignty_leak": False,
        })
        self.assertTrue(t_audit["passed"], f"Great Wall thumbnail layout audit failed: {t_audit['failures']}")


if __name__ == "__main__":
    unittest.main()
