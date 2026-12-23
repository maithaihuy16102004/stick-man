"""Focused regression tests for shared raster/mesh quality and release reuse."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import (
    _fit_native_sprite, rasterize_3d_mesh_sprite,
)
from engine.editor_nhieuchuyen.mapeffect_engine.motion_fx_and_typo import render_template_popup_layer
from tools.batch_render_v23_5 import _is_resume_ready
from engine.editor_nhieuchuyen.canvases_and_widgets import compute_cut_safe_text_alpha


class VisualQualityContract(unittest.TestCase):
    def test_title_is_fully_visible_for_middle_88_percent(self):
        for duration in (0.6, 1.0, 2.5, 8.0):
            for u in np.linspace(0.06, 0.94, 89):
                self.assertAlmostEqual(compute_cut_safe_text_alpha(float(u), duration, trans_in_s=0.5), 1.0)

    def test_small_source_stays_native(self):
        source = Image.new("RGBA", (16, 8), (255, 0, 0, 255))
        result = _fit_native_sprite(source, 128)
        self.assertEqual(result.getbbox(), (56, 60, 72, 68))

    def test_mesh_bearing_is_continuous_and_tint_is_in_cache_key(self):
        vertices = np.array([[-1, 0, 0], [1, 0, 0], [0, 1, 0.4]], dtype=np.float32)
        faces = np.array([[0, 1, 2]], dtype=np.int32)
        with patch("engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d._load_mesh_normalized", return_value=(vertices, faces)):
            a = rasterize_3d_mesh_sprite("quality_test.glb", 128, heading_deg=0)
            b = rasterize_3d_mesh_sprite("quality_test.glb", 128, heading_deg=4)
            c = rasterize_3d_mesh_sprite("quality_test.glb", 128, heading_deg=0, base_rgb=(255, 0, 0))
        self.assertNotEqual(a.tobytes(), b.tobytes())
        self.assertNotEqual(a.tobytes(), c.tobytes())
        alpha = np.asarray(a)[..., 3]
        self.assertTrue(np.any((alpha > 0) & (alpha < 255)))

    def test_placeholder_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "placeholder"):
            render_template_popup_layer(Image.new("RGBA", (1080, 1920)),
                                        {"text": "THẢO LUẬN CUỐI TẬP..."}, content_top=200, t_shot=0.5)

    def test_legacy_pass_cannot_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "old.json"
            p.write_text('{"status":"PASS"}', encoding="utf-8")
            record = {k: str(p) for k in ("video_path", "thumbnail_jpg", "report_path", "contact_sheet_jpg")}
            record["status"] = "PASS"
            self.assertFalse(_is_resume_ready({"preview": record}, mode="preview"))


class BroadcastGradeContractTests(unittest.TestCase):
    def test_pbr_glb_multi_color_and_directional_nose_silhouettes(self) -> None:
        from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import rasterize_3d_mesh_sprite

        for rel in (
            "assets/mapeffect/models/tau-cho-hang.glb",
            "assets/mapeffect/models/may-bay-phan-luc.glb",
            "assets/mapeffect/models/xe-container.glb",
        ):
            model_path = Path(rel)
            self.assertTrue(model_path.exists(), f"Missing model {rel}")
            spr_0 = rasterize_3d_mesh_sprite(model_path, size_px=128, heading_deg=0.0, tilt_deg=32.0)
            spr_90 = rasterize_3d_mesh_sprite(model_path, size_px=128, heading_deg=90.0, tilt_deg=32.0)
            self.assertIsNotNone(spr_0)
            self.assertIsNotNone(spr_90)
            arr0 = np.asarray(spr_0)
            arr90 = np.asarray(spr_90)
            opaque = arr0[arr0[..., 3] > 20]
            self.assertGreater(len(opaque), 200)
            luma_std = float(np.std(opaque[:, :3].astype(np.float32)))
            self.assertGreater(luma_std, 14.0, f"{rel} rendered flat shading")
            channel_spread = float(np.max(np.max(opaque[:, :3], axis=1) - np.min(opaque[:, :3], axis=1)))
            min_spread = 15.0 if "may-bay-phan-luc" in rel else 35.0
            self.assertGreaterEqual(channel_spread, min_spread, f"{rel} rendered flat monochrome instead of PBR material")
            mean_diff = float(np.mean(np.abs(arr0[..., :3].astype(np.float32) - arr90[..., :3].astype(np.float32))))
            self.assertGreater(mean_diff, 4.0, f"{rel} 0 deg vs 90 deg rotation looks indistinguishable")
            h_mid = arr0.shape[1] // 2
            left_alpha = float(arr0[:, :h_mid, 3].sum())
            right_alpha = float(arr0[:, h_mid:, 3].sum())
            diff_lr = abs(left_alpha - right_alpha) / max(1.0, left_alpha + right_alpha)
            self.assertLess(diff_lr, 0.75, f"{rel} off-center pivot broken")
            ys0, xs0 = np.where(arr0[..., 3] > 20)
            span_x0 = int(xs0.max() - xs0.min())
            span_y0 = int(ys0.max() - ys0.min())
            ys90, xs90 = np.where(arr90[..., 3] > 20)
            span_x90 = int(xs90.max() - xs90.min())
            span_y90 = int(ys90.max() - ys90.min())
            self.assertGreater(span_x0 / max(1, span_y0), span_x90 / max(1, span_y90) * 1.05, f"{rel} nose axis not along +X at 0 deg")

    def test_frosted_glass_panel_blurs_high_freq_backdrop(self) -> None:
        from engine.editor_nhieuchuyen.tokens import draw_frosted_glass_panel

        w, h = 240, 160
        backdrop_arr = np.zeros((h, w, 4), dtype=np.uint8)
        for x in range(w):
            if (x // 4) % 2 == 0:
                backdrop_arr[:, x] = (240, 120, 20, 255)
            else:
                backdrop_arr[:, x] = (20, 190, 255, 255)
        backdrop = Image.fromarray(backdrop_arr)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw_frosted_glass_panel(backdrop, layer, (20, 20, 220, 140), radius=12, blur_px=13.0)
        out = np.asarray(layer)
        interior = out[40:120, 40:200, :3].astype(np.float32)
        orig = backdrop_arr[40:120, 40:200, :3].astype(np.float32)
        blur_hf = float(np.mean(np.abs(np.diff(interior, axis=1))))
        orig_hf = float(np.mean(np.abs(np.diff(orig, axis=1))))
        self.assertLess(blur_hf, orig_hf * 0.35, "Frosted glass did not blur high-frequency backdrop stripes")

        black_bg = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        black_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw_frosted_glass_panel(black_bg, black_layer, (20, 20, 220, 140), radius=12, blur_px=13.0)
        black_interior = np.asarray(black_layer)[40:120, 40:200, :3].astype(np.float32)
        self.assertGreater(float(np.mean(np.abs(interior - black_interior))), 15.0, "Frosted panel did not transmit backdrop color")
        alpha = out[..., 3]
        self.assertTrue(bool(np.any((alpha > 0) & (alpha < 255))), "Rounded corner SSAA mask missing")

    def test_wrap_text_prevents_single_word_orphan(self) -> None:
        from PIL import ImageDraw
        from engine.editor_nhieuchuyen.tokens import get_font, wrap_text

        img = Image.new("RGBA", (600, 200), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        font = get_font(34, "bold")
        sample = "CẬN CẢNH ĐOÀN XE TĂNG TIẾN VÀO TRUNG TÂM"
        words = sample.split()
        checked = False
        for mw in range(220, 480, 12):
            lines = wrap_text(draw, sample, font, mw, max_lines=4)
            if len(lines) >= 2 and all(draw.textbbox((0, 0), ln, font=font)[2] <= mw + 2 for ln in lines):
                checked = True
                if len(words) >= 4:
                    self.assertGreaterEqual(len(lines[-1].split()), 2, f"1-word orphan produced at max_width={mw}: {lines}")
        self.assertTrue(checked)

    def test_active_episodes_image_sources_have_full_provenance(self) -> None:
        from tools.qa_release_gate import _audit_image_sources

        eps = (
            "EP_INFRA_VN_2026_PHU_QUOC_APEC_60FPS_V23_6_2",
            "EP_DEF_VN_2026_SONG_MA_240KM_60FPS_V23_6_2",
            "EP_GEOPOL_SUWALKI_GAP_NATO_V23_6_2",
        )
        for eid in eps:
            ep_dir = Path("episodes") / eid
            if ep_dir.exists():
                errs = _audit_image_sources(ep_dir)
                self.assertEqual(errs, [], f"{eid} provenance audit errors: {errs}")
        # Press-crawl images without verified rights/date must stay BLOCKED (never auto-filled).
        gw_dir = Path("episodes") / "EP_WHATIF_WALK_GREAT_WALL_DAY_BY_DAY_60FPS_V23_6_2"
        if gw_dir.exists():
            gw_errs = _audit_image_sources(gw_dir)
            self.assertTrue(all(":missing_" in e for e in gw_errs), gw_errs)

    def test_nine_crawl_photo_card_styles_and_min_width_34pct(self) -> None:
        from PIL import Image, ImageDraw
        from engine.editor_nhieuchuyen.canvases_and_widgets import (
            CRAWL_PHOTO_CARD_STYLES,
            canonical_photo_card_style,
            compute_widget_bounds,
            render_widget,
        )
        from engine.editor_nhieuchuyen.mapeffect_engine.motion_fx_and_typo import render_historical_stamp_template

        self.assertEqual(canonical_photo_card_style("baotn_vi"), "baotn")
        self.assertEqual(canonical_photo_card_style("baonb_en"), "baonb")
        expected_styles = (
            "baotn",
            "baonb",
            "pc_bao",
            "hl_framephoto",
            "hl_stackphoto",
            "lc_photo",
            "ls_hoso",
            "ls_anh",
            "editorial_glass_card",
        )
        for style in expected_styles:
            self.assertIn(style, CRAWL_PHOTO_CARD_STYLES)
            self.assertEqual(canonical_photo_card_style(style), style)

        sample_photo = Image.new("RGB", (640, 400), (26, 62, 114))
        ImageDraw.Draw(sample_photo).rectangle((80, 70, 560, 330), fill=(214, 152, 46))
        for style in expected_styles:
            canvas = Image.new("RGBA", (1080, 1920), (14, 24, 42, 255))
            before_bytes = canvas.tobytes()
            widget = {
                "type": "side_photo_card",
                "photo_id": "p1",
                "card_style": style,
                "width": 0.20,
                "title": "TÍT BÁO",
                "caption": "Chi tiết",
                "source_label": "BÁO",
                "date_label": "12/2026",
                "anchor_xy": (140, 420),
            }
            render_widget(canvas, widget, content_top=240, t_shot=0.5, photos={"p1": sample_photo})
            self.assertNotEqual(canvas.tobytes(), before_bytes, f"Card style {style} did not draw")

        bounds = compute_widget_bounds((1080, 1920), {"type": "side_photo_card", "width": 0.20}, 240)
        self.assertIsNotNone(bounds)
        assert bounds is not None
        self.assertGreaterEqual(bounds[2] - bounds[0], int(round(1080 * 0.34)) - 1)

        stamp_canvas = Image.new("RGBA", (1080, 1920), (14, 24, 42, 255))
        render_historical_stamp_template(
            stamp_canvas,
            {"text": "2024 → 2026 → 2028", "mode": "timeline_ribbon", "asset_size_ratio": 0.16, "shot_dur_s": 5.0},
            content_top=240,
            t_shot=0.5,
        )
        diff_mask = np.any(np.asarray(stamp_canvas)[..., :3] != np.array([14, 24, 42], dtype=np.uint8), axis=2)
        ys, xs = np.where(diff_mask)
        self.assertTrue(len(xs) > 0)
        self.assertGreaterEqual(int(xs.max() - xs.min() + 1), int(round(1080 * 0.34)))

    def test_fit_raster_no_upscale_and_white_bg_diagram_filter(self) -> None:
        from PIL import Image, ImageDraw
        from engine.editor_nhieuchuyen.canvases_and_widgets import (
            detect_white_background_diagram,
            fit_raster_no_upscale,
            render_widget,
        )

        small_img = Image.new("RGB", (120, 90), (40, 90, 160))
        fitted, scale = fit_raster_no_upscale(small_img, 400, 300, zoom_req=1.15)
        self.assertEqual(fitted.size, (400, 300))
        self.assertLessEqual(scale, 1.0)

        white_diag = Image.new("RGB", (320, 200), (255, 255, 255))
        ImageDraw.Draw(white_diag).line((40, 100, 280, 100), fill=(30, 30, 30), width=4)
        self.assertTrue(detect_white_background_diagram(white_diag)["is_white_diagram"])

        sat_photo = Image.new("RGB", (320, 200), (28, 46, 74))
        ImageDraw.Draw(sat_photo).rectangle((40, 40, 280, 160), fill=(92, 118, 86))
        self.assertFalse(detect_white_background_diagram(sat_photo)["is_white_diagram"])

        c_glb = Image.new("RGBA", (1080, 1920), (14, 24, 42, 255))
        widget = {
            "type": "side_photo_card",
            "photo_id": "white_diag",
            "card_style": "editorial_glass_card",
            "width": 0.38,
            "title": "NHÀ GA",
            "caption": "Mô hình 3D",
            "white_bg_diagram_detected": True,
            "glb_preview_asset_id": "nha-ga-san-bay",
        }
        render_widget(c_glb, widget, content_top=240, t_shot=0.5, photos={"white_diag": white_diag})
        arr = np.asarray(c_glb)[..., :3]
        bright_white_card = ((arr[:, 400:, 0] >= 245) & (arr[:, 400:, 1] >= 245) & (arr[:, 400:, 2] >= 245)).sum()
        self.assertLess(int(bright_white_card), 3000)

    def test_code_sha256_stale_invalidation_thumb_8w_and_transition_scan(self) -> None:
        import json
        import tempfile
        from PIL import Image, ImageDraw
        from engine.delivery_policy import DELIVERY_FPS, DELIVERY_POLICY_VERSION, compute_code_sha256
        from tools.qa_release_gate import _audit_render_report_gates, validate_release_report
        from tools.transition_review import _scan_title_zone_png

        digest_real = compute_code_sha256()
        self.assertEqual(len(digest_real), 64)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "engine").mkdir()
            (root / "tools").mkdir()
            (root / "engine" / "sample.py").write_text("X = 1\n", encoding="utf-8")
            (root / "tools" / "t.py").write_text("Y = 2\n", encoding="utf-8")
            h1 = compute_code_sha256(root)
            (root / "engine" / "sample.py").write_text("X = 2\n", encoding="utf-8")
            h2 = compute_code_sha256(root)
            self.assertNotEqual(h1, h2)

            vid = root / "out.mp4"
            vid.write_bytes(b"fake_mp4_payload")
            import hashlib
            vid_sha = hashlib.sha256(b"fake_mp4_payload").hexdigest()
            rep_ok = {
                "status": "PASS",
                "video_sha256": vid_sha,
                "code_sha256": digest_real,
                "delivery_policy_version": DELIVERY_POLICY_VERSION,
                "delivery_fps": DELIVERY_FPS,
                "checked_at_utc": "2026-12-11T00:00:00+00:00",
            }
            self.assertEqual(validate_release_report(rep_ok, vid)["status"], "PASS")
            stale_code = validate_release_report({**rep_ok, "code_sha256": "0" * 64}, vid)
            self.assertEqual(stale_code["status"], "STALE / RECHECK_REQUIRED")
            self.assertIn("code_sha256_mismatch", stale_code["reason"])
            stale_vid = validate_release_report({**rep_ok, "video_sha256": "f" * 64}, vid)
            self.assertEqual(stale_vid["status"], "STALE / RECHECK_REQUIRED")
            self.assertIn("video_sha256_mismatch", stale_vid["reason"])

            ep = root / "EP_TEST"
            (ep / "reports").mkdir(parents=True)
            (ep / "script.md").write_text(
                "* **Mã tập:** `EP_TEST`\n\n### SHOT_01 (00:00–00:08) — Test\n"
                "* **Camera:** `lat: 10.0, lon: 106.0, zoom: 10.0 -> 11.0`\n"
                "* **VO:** \"Thử nghiệm kiểm tra khoảng chết tám giây.\"\n",
                encoding="utf-8",
            )
            (ep / "reports" / "nc_render_report.json").write_text(
                json.dumps({
                    "fps": 60,
                    "photo_warnings": [{"shot_id": "SHOT_01", "photo_id": "p1", "reason": "white_background_diagram_rejected"}],
                    "visual_events": [{"shot_id": "SHOT_01", "at_seconds": 0.0}],
                }),
                encoding="utf-8",
            )
            errs, audit = _audit_render_report_gates(ep)
            self.assertEqual(audit["white_bg_rejected"], 1)
            self.assertTrue(any("white_background_diagram_rejected" in e for e in errs))
            self.assertTrue(any("dead_visual_interval_gt_2_5s" in e for e in errs))

            png_path = root / "cut.png"
            fr = Image.new("RGB", (540, 960), (10, 18, 32))
            ImageDraw.Draw(fr).rectangle((80, 130, 420, 185), fill=(250, 250, 250))
            fr.save(png_path)
            scan = _scan_title_zone_png(png_path)
            self.assertTrue(scan["scanned"])
            self.assertTrue(scan["contrast_ok"])

    def test_v23_6_2_great_wall_multibeat_parser_and_2line_title_draw(self) -> None:
        import tempfile
        from PIL import Image
        from engine.universal_script_parser import parse_script
        from engine.editor_nhieuchuyen.canvases_and_widgets import draw_section_header
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan

        md_sample = "\n".join([
            "# KỊCH BẢN MẪU V23.6.2",
            "* **Mã tập:** `EP_GW_SAMPLE_V23_6_2`",
            "",
            "| Shot | Thành phần | Nguồn / Mã Asset | Ghi chú kiểm chứng |",
            "| :--- | :--- | :--- | :--- |",
            "| `SHOT_02` | `hl_framephoto` | `https://cdn.nhandan.vn/a.jpg` | Báo Nhân Dân (`200 OK`) — Lão Long Đầu, Sơn Hải Quan |",
            "",
            "## THUMBNAIL V2 ĐỀ XUẤT",
            "* **Nền:** Bản đồ vệ tinh 3D.",
            "* **Hero Text (Đúng `8` từ · 2 dòng):**",
            "  * Dòng 1: **`ĐI BỘ TRƯỜNG THÀNH`** (`#FACC15` · 4 từ)",
            "  * Dòng 2: **`NGÀY 1 ĐẾN 848`** (`#FFFFFF` · 4 từ)",
            "",
            "## TOÀN VĂN VOICE",
            "> **SHOT_01 (Hook · Nhóm A · 00:00–00:12 · 1.00x · +1.2 dB):** Khoan đã! Hai mươi mốt nghìn cây số?",
            "> **SHOT_02 (Ngày 1 · Nhóm C · 00:12–00:24 · 0.98x):** Ngày đầu tại Sơn Hải Quan có sóng biển.",
            "> **SHOT_03 (Ngày 2 · Nhóm B · 00:24–00:36 · 0.98x):** Bão cát và dốc đá cao bảy mươi độ!",
            "",
            "### `SHOT_01` (`00:00–00:12`) — Hook",
            "* **Camera:** `lat: 39.5000, lon: 108.0000, country_iso: cn`, `zoom: 4.00 -> 4.90`, `camera_mode: globe_spin_dive`, `transition_in: none`.",
            "* **Ref giọng (`mood: hook`):** `Urgent hook.`",
            "* **Title (`hieu_ung_chu: stamp`, `hieu_ung_dong: saberVao`, `hold >= 88%`):**",
            "  * Dòng 1: `ĐI BỘ TRƯỜNG THÀNH`",
            "  * Dòng 2: **`21.196 KM MẤT BAO LÂU?`**",
            "* **Nhịp Beat bám `word_timings`:**",
            "  * *Beat 1 (`0–3.5s`):* Cờ `cn` + vẽ `zoning_glow` toàn tuyến.",
            "  * *Beat 2 (`3.5–8.5s`):* Bật `templates: thongbao` (`38% W` bên phải): `GREAT WALL WALK · 21.196 KM`.",
            "* **Âm thanh (`am_thanh`):** `/sfx/SFX132/09_Impacts_and_Hits/Dark_Impact.wav`.",
            "",
            "### `SHOT_02` (`00:12–00:24`) — Sơn Hải Quan",
            "* **Camera:** `lat: 39.9675, lon: 119.7918, country_iso: cn, feature_type: facility_closeup`, `zoom: 12.60 -> 13.40`, `camera_mode: parabolic_fly_to`, `transition_in: speed_ramp_zoom`.",
            "* **Ref giọng (`mood: story`):** `Crisp story.`",
            "* **Title (`hieu_ung_chu: kt_go`, `hieu_ung_dong: moman`):**",
            "  * Dòng 1: `NGÀY 1 · SƠN HẢI QUAN`",
            "  * Dòng 2: **`LÃO LONG ĐẦU RA BIỂN`**",
            "* **Nhịp Beat bám `word_timings`:**",
            "  * *Beat 1 (`0–4s`):* Khóa điểm Lão Long Đầu, đặt `.GLB hang-rao-bien-gioi` bám mép bờ biển.",
            "  * *Beat 2 (`4–9.5s`):* Bật khung **Ghim ảnh (`call_out: hl_framephoto`, `38% W` bên phải, `xoa_nen_media: off`)** với ảnh Nhân Dân `200 OK` + `Sóng biển` mảnh `opacity <= 0.25`.",
            "* **Âm thanh (`am_thanh`):** `/sfx/SFX132/04_Success_and_Rewards/Card_Slide.wav`.",
            "",
            "### `SHOT_03` (`00:24–00:36`) — Cao trào",
            "* **Camera:** `lat: 40.1800, lon: 119.4500, country_iso: cn, feature_type: regional`, `zoom: 11.40 -> 12.20`, `camera_mode: corridor_tracking`, `transition_in: whip_pan_blur`.",
            "* **Ref giọng (`mood: climax`):** `Heavy climax.`",
            "* **Title (`hieu_ung_chu: ticker`, `hieu_ung_dong: kinhPhan`):**",
            "  * Dòng 1: `NGÀY 2–3 · DỐC 70 ĐỘ`",
            "  * Dòng 2: **`TỤT CÒN 15–20 KM/NGÀY`**",
            "* **Nhịp Beat bám `word_timings`:**",
            "  * *Beat 1 (`0–3.5s`):* Bật `Lốc xoáy` nhẹ trên vùng sa mạc.",
            "  * *Beat 2 (`3.5–10s`):* Bật **Biểu đồ ngang (`bieu_do: ngang`, `38% W` bên phải)**: `Đường bằng: 5 km/h` · `Thành tu sửa: 2,5 km/h`.",
            "* **Âm thanh (`am_thanh`):** `/sfx/SFX132/05_Alerts_and_Errors/Urgent_Beep.wav`.",
        ])
        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "EP_GW_SAMPLE_V23_6_2"
            ep.mkdir()
            (ep / "script.md").write_text(md_sample, encoding="utf-8")
            with patch("engine.script_link_assets.resolve_script_images", return_value=[]):
                tl = parse_script(ep)
            self.assertEqual(tl["fps"], 60)
            self.assertEqual(len(tl["shots"]), 3)
            self.assertEqual(
                tl["editorial"]["thumbnail_v2_spec"]["lines"],
                ["ĐI BỘ TRƯỜNG THÀNH", "NGÀY 1 ĐẾN 848"],
            )
            self.assertEqual(tl["shots"][0]["mapeffect_spec"]["title_lines"], ["ĐI BỘ TRƯỜNG THÀNH", "21.196 KM MẤT BAO LÂU?"])
            self.assertEqual(tl["shots"][0]["mapeffect_spec"]["template_popup"]["preset"], "thongbao")
            self.assertEqual(tl["shots"][1]["asset_url"], "https://cdn.nhandan.vn/a.jpg")
            self.assertEqual(tl["shots"][1]["mapeffect_spec"]["photo_card_style"], "hl_framephoto")
            self.assertEqual(tl["shots"][1]["mapeffect_spec"]["moving_objects_3d"][0]["asset_id"], "hang-rao-bien-gioi")
            self.assertEqual(tl["shots"][2]["mapeffect_spec"]["chart_spec"]["chart_type"], "horizontal_bar")
            plan = _default_nc_plan(tl, ep, preset_name="vebay_signature")
            self.assertEqual(
                plan["shots"]["SHOT_01"]["header"]["title_lines"],
                ["ĐI BỘ TRƯỜNG THÀNH", "21.196 KM MẤT BAO LÂU?"],
            )
            c_hdr = Image.new("RGBA", (1080, 1920), (10, 18, 32, 255))
            top_after = draw_section_header(
                c_hdr,
                plan["shots"]["SHOT_01"]["header"],
                top_y=216,
                t_shot=0.5,
            )
            self.assertGreater(top_after, 260)

    def test_zoom_antipixelation_lod_bridge_flags_water_and_thumb_isolation(self) -> None:
        import json
        from engine.editor_nhieuchuyen.map_tiles_and_osm import (
            _bake_geo_flag_clusters,
            _compute_lod_plan,
            _is_esri_placeholder_rgb,
            prepare_episode_maps,
            render_satellite_map_frame as render_map_25d_frame,
        )

        # 1. Esri gray placeholder detector rejects uniform neutral gray + dark text noise, passes textured tiles
        pl_arr = np.full((256, 256, 3), 216, dtype=np.uint8)
        pl_arr[110:140, 40:210] = 150
        self.assertTrue(_is_esri_placeholder_rgb(Image.fromarray(pl_arr)))
        sea_arr = np.full((256, 256, 3), (14, 42, 84), dtype=np.uint8)
        sea_arr[80:90, 80:90] = (40, 120, 60)
        self.assertFalse(_is_esri_placeholder_rgb(Image.fromarray(sea_arr)))

        # 2. _compute_lod_plan inserts intermediate bridge LOD tiers on steep multi-zoom dives
        spec_dive = {
            "id": "dive_test",
            "center": [105.8, 21.0],
            "end_center": [105.9, 21.1],
            "zoom": 4.6,
            "end_zoom": 11.4,
            "tilt_deg": 45.0,
            "end_tilt_deg": 45.0,
            "camera_duration": 0.94,
        }
        tiers = _compute_lod_plan(spec_dive, (1080, 1920))
        tier_zooms = sorted({int(t[1]) for t in tiers})
        self.assertGreaterEqual(len(tier_zooms), 3)
        for z_a, z_b in zip(tier_zooms, tier_zooms[1:]):
            self.assertLessEqual(z_b - z_a, 4)

        # 3. render_map_25d_frame keeps high-zoom child LOD instead of starving to base
        base_meta = {"id": "m", "zoom": 8, "tx0": 0, "ty0": 0, "tx1": 1, "ty1": 1, "lod_ids": ["m__lod1"], "sha256": "base_" + "0" * 16}
        child_meta = {"id": "m__lod1", "zoom": 12, "tx0": 0, "ty0": 0, "tx1": 15, "ty1": 15, "t_range": [0.0, 1.0], "sha256": "child_" + "1" * 16}
        base_im = Image.new("RGB", (512, 512), (10, 30, 180))
        child_im = Image.new("RGB", (4096, 4096), (220, 130, 20))
        frame = render_map_25d_frame(
            (360, 640),
            base_im,
            base_meta,
            {},
            {"center": [-179.297, 85.0], "end_center": [-179.297, 85.0], "zoom": 8.0, "end_zoom": 8.0, "no_global_scrim": True, "water_specular": False, "focus_dimming": 0.0, "vignette_strength": 0.0},
            0.5,
            loaded_mosaics={"m__lod1": child_im},
            mosaic_metas={"m__lod1": child_meta},
        )
        c_px = frame.getpixel((180, 320))
        self.assertGreater(c_px[0], c_px[2])

        # 4. _bake_geo_flag_clusters produces hi-res (>2560px) 2x-SSAA clusters for wide countries
        chn_flag = Path("assets/flags/CHN.png")
        if chn_flag.is_file():
            geom_wide = json.dumps({"type": "Polygon", "coordinates": [[[80.0, 20.0], [122.0, 20.0], [122.0, 44.0], [80.0, 44.0], [80.0, 20.0]]]})
            clusters = _bake_geo_flag_clusters(str(chn_flag), geom_wide)
            self.assertEqual(len(clusters), 1)
            rgba = clusters[0]["rgba"]
            self.assertGreaterEqual(max(rgba.shape[0], rgba.shape[1]), 2560)
            a_ch = rgba[..., 3]
            self.assertTrue(np.any((a_ch > 0) & (a_ch < 255)))

        # 5. prepare_episode_maps(..., cleanup_stale=False) retains pre-existing map files and merges source.json
        with tempfile.TemporaryDirectory() as td:
            ep = Path(td)
            tdir = ep / "assets" / "satellite_tiles"
            tdir.mkdir(parents=True)
            keep_jpg = tdir / "map_episode_main.jpg"
            keep_jpg.write_bytes(b"keep")
            (tdir / "source.json").write_text(json.dumps({"files": [{"path": "map_episode_main.jpg", "sha256": "abc"}]}), encoding="utf-8")
            prepare_episode_maps(ep, [], [], cleanup_stale=False)
            self.assertTrue(keep_jpg.is_file())

    def test_v23_6_2_all_12_scripts_parse_and_context_clean(self) -> None:
        from engine.universal_script_parser import parse_script
        from engine.editor_nhieuchuyen.renderer import _default_nc_plan

        scratch_dir = Path(r"C:\Users\Administrator\.gemini\antigravity\brain\5ae93391-076f-4b9b-9020-0eba32ef6e9b\scratch")
        expected = [
            ("ep_geopol_whatif_red_sea_cables_cut_60fps_v23_6_2", 10),
            ("ep_whatif_escape_global_mafia_route_60fps_v23_6_2", 11),
            ("ep_sci_fi_rp_zombie_new_york_60fps_v23_6_2", 9),
            ("ep_sci_fi_rp_last_in_tokyo_72h_60fps_v23_6_2", 9),
            ("ep_sci_fi_rp_alien_invasion_7_days_60fps_v23_6_2", 9),
            ("ep_sci_fi_rp_london_time_loop_24h_60fps_v23_6_2", 9),
            ("ep_sci_fi_rp_48h_earth_surge_escape_60fps_v23_6_2", 9),
            ("ep_dyk_whittier_alaska_one_building_town_60fps_v23_6_2", 9),
            ("ep_dyk_gibraltar_airport_runway_highway_crossing_60fps_v23_6_2", 9),
            ("ep_dyk_diomede_islands_tomorrow_yesterday_21_hours_60fps_v23_6_2", 9),
            ("ep_dyk_rjukan_norway_giant_sun_mirrors_60fps_v23_6_2", 9),
            ("ep_dyk_oresund_bridge_disappears_under_sea_60fps_v23_6_2", 9),
        ]
        if not all((scratch_dir / f"{eid}.md").is_file() for eid, _ in expected):
            self.skipTest("12-episode scratch markdown files not present in this environment")
        # Parser must keep user thumbnail lines verbatim (no silent rewrite); over-budget headlines are
        # left to Gate 5 to BLOCK honestly. Known author over-budget headlines (syllable count > 8):
        known_thumb_over_budget = {
            "ep_dyk_gibraltar_airport_runway_highway_crossing_60fps_v23_6_2",  # SÂN BAY KỲ LẠ / Ô TÔ DỪNG CHỜ MÁY BAY = 10
            "ep_dyk_oresund_bridge_disappears_under_sea_60fps_v23_6_2",  # CÂY CẦU KỲ LẠ / BIẾN MẤT GIỮA BIỂN KHƠI = 9
        }
        over_budget: set[str] = set()
        with patch("engine.script_link_assets.resolve_script_images", return_value=[]):
            for eid_low, n_exp in expected:
                with tempfile.TemporaryDirectory() as td:
                    ep = Path(td) / eid_low.upper()
                    ep.mkdir()
                    (ep / "script.md").write_text((scratch_dir / f"{eid_low}.md").read_text(encoding="utf-8"), encoding="utf-8")
                    tl = parse_script(ep)
                    self.assertEqual(len(tl["shots"]), n_exp, eid_low)
                    self.assertEqual(tl["fps"], 60, eid_low)
                    tv2 = (tl.get("editorial") or {}).get("thumbnail_v2_spec") or {}
                    self.assertEqual(len(tv2.get("lines") or []), 2, eid_low)
                    if sum(len(ln.split()) for ln in tv2["lines"]) > 8:
                        over_budget.add(eid_low)
                    plan = _default_nc_plan(tl, ep, preset_name="vebay_signature")
                    for s in tl["shots"]:
                        sid = s["id"]
                        sh_p = plan["shots"][sid]
                        me_p = sh_p.get("mapeffect_layers") or {}
                        self.assertEqual(me_p.get("context_errors") or [], [], f"{eid_low} {sid}")
                        self.assertGreaterEqual(len((sh_p.get("header") or {}).get("title_lines") or []), 2, f"{eid_low} {sid}")
                        if isinstance(me_p.get("chart"), dict):
                            self.assertTrue(bool(me_p["chart"].get("rows")), f"{eid_low} {sid} empty chart")
        self.assertEqual(over_budget, known_thumb_over_budget)

    def test_qa_release_gate_uses_wav_locked_timeline_frames(self) -> None:
        import json
        from tools.qa_release_gate import _audit_render_report_gates

        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "EP_WAV_LOCK_QA"
            (ep / "reports").mkdir(parents=True)
            (ep / "script.md").write_text(
                "* **Mã tập:** `EP_WAV_LOCK_QA`\n\n### SHOT_01 (00:00–00:12) — Hook\n"
                "* **Camera:** `lat: 39.5, lon: 108.0, zoom: 4.0 -> 4.9`\n"
                "* **VO:** \"Khoan đã.\"\n",
                encoding="utf-8",
            )
            (ep / "episode_timeline.json").write_text(
                json.dumps({
                    "fps": 60,
                    "total_frames": 300,
                    "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 300}],
                }),
                encoding="utf-8",
            )
            (ep / "reports" / "nc_render_report.json").write_text(
                json.dumps({
                    "fps": 60,
                    "total_frames": 300,
                    "photo_warnings": [],
                    "visual_events": [
                        {"shot_id": "SHOT_01", "at_seconds": 0.2},
                        {"shot_id": "SHOT_01", "at_seconds": 2.4},
                        {"shot_id": "SHOT_01", "at_seconds": 4.6},
                    ],
                }),
                encoding="utf-8",
            )
            errs, audit = _audit_render_report_gates(ep)
            # 5.0s WAV-locked window -> max gap 2.2s (PASS); stale 12s script window would yield 7.4s gap.
            self.assertEqual(audit["dead_visual_gaps"], [])
            self.assertFalse(any("dead_visual_interval_gt_2_5s" in e for e in errs))

    def test_perf_osrm_decimation_lod_dedup_and_badge_free_context(self) -> None:
        from engine.editor_nhieuchuyen.mapeffect_engine.real_routing import _decimate_geo_polyline
        from engine.editor_nhieuchuyen.map_tiles_and_osm import _compute_lod_plan, _sample_equirect_bilinear
        from engine.entity_3d.visual_context import entity_context_errors

        raw_20k = [[-60.0 + i * 0.0005, -3.1 + 0.2 * np.sin(i * 0.01)] for i in range(20000)]
        dec = _decimate_geo_polyline(raw_20k, max_points=360)
        self.assertLessEqual(len(dec), 360)
        self.assertGreater(len(dec), 40)
        self.assertAlmostEqual(dec[0][0], raw_20k[0][0], places=4)
        self.assertAlmostEqual(dec[-1][0], raw_20k[-1][0], places=4)

        spec_tilt = {
            "id": "tilt_dedup",
            "center": [-55.51, -1.91],
            "end_center": [-55.51, -1.91],
            "zoom": 10.6,
            "end_zoom": 11.4,
            "tilt_deg": 48.0,
            "end_tilt_deg": 53.0,
            "camera_duration": 1.0,
        }
        tiers = _compute_lod_plan(spec_tilt, (1080, 1920))
        child_boxes = [(t[1], t[3], t[4], t[5], t[6]) for t in tiers[1:]]
        self.assertEqual(len(child_boxes), len(set(child_boxes)), f"Duplicate child LOD boxes: {tiers}")
        self.assertLessEqual(len(child_boxes), 3)

        errs = entity_context_errors({
            "asset_id": "cau-day-vang",
            "stationary": True,
            "illustrative_model": True,
            "model_path": __file__,
            "identity_label": "",
        })
        self.assertEqual(errs, [])

        arr = np.zeros((32, 64, 3), dtype=np.uint8)
        arr[:, :, 0] = np.arange(64, dtype=np.uint8)[None, :] * 4
        arr[:, :, 1] = np.arange(32, dtype=np.uint8)[:, None] * 8
        u_test = np.array([-0.25, 0.0, 31.5, 63.5, 64.0], dtype=np.float32)
        v_test = np.array([10.0, 10.0, 15.25, 10.0, 10.0], dtype=np.float32)
        smp = _sample_equirect_bilinear(arr, u_test, v_test)
        self.assertEqual(smp.shape, (5, 3))
        self.assertTrue(np.isfinite(smp).all())
        self.assertAlmostEqual(float(smp[1, 0]), 0.0, places=2)
        self.assertAlmostEqual(float(smp[4, 0]), 0.0, places=2)

    def test_cached_mosaic_reuse_refreshes_stale_t_range_for_sharpness(self):
        import hashlib, io, json, tempfile
        from pathlib import Path
        from unittest.mock import patch
        from PIL import Image
        from engine.editor_nhieuchuyen.map_tiles_and_osm import _compute_lod_plan, prepare_episode_maps

        spec = {
            "id": "cache_tr_test",
            "center": [-58.5, -3.1],
            "end_center": [-58.5, -3.1],
            "zoom": 6.2,
            "end_zoom": 7.2,
            "tilt_deg": 12.0,
            "end_tilt_deg": 18.0,
            "cx_range": [0.34, 0.5, 0.66],
            "cy_range": [0.4, 0.5],
            "provider": "eox_s2",
            "camera_duration": 1.0,
        }
        tiers = _compute_lod_plan(spec, (1080, 1920))
        self.assertGreaterEqual(len(tiers), 2)
        lod1_id, z1, tr1, tx0, ty0, tx1, ty1 = tiers[1]

        with tempfile.TemporaryDirectory() as td:
            ep = Path(td)
            tiles_dir = ep / "assets" / "satellite_tiles"
            tiles_dir.mkdir(parents=True, exist_ok=True)
            im = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256), (20, 40, 60))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=96, subsampling=0)
            jpg_bytes = buf.getvalue()
            (tiles_dir / f"map_{lod1_id}.jpg").write_bytes(jpg_bytes)
            stale_meta = {
                "id": lod1_id,
                "path": f"map_{lod1_id}.jpg",
                "meta_path": f"map_{lod1_id}.meta.json",
                "zoom": z1,
                "tx0": tx0,
                "ty0": ty0,
                "tx1": tx1,
                "ty1": ty1,
                "t_range": [0.0, 0.05],
                "width": im.width,
                "height": im.height,
                "providers": ["eox_s2"],
                "grid_sig": {"z": z1, "tx0": tx0, "ty0": ty0, "tx1": tx1, "ty1": ty1, "pref": "eox_s2", "q": 97, "sub": 0, "v": "fhd_v2"},
                "subsampling": "4:4:4",
                "sha256": hashlib.sha256(jpg_bytes).hexdigest(),
            }
            (tiles_dir / f"map_{lod1_id}.meta.json").write_text(json.dumps(stale_meta), encoding="utf-8")
            with patch(
                "engine.editor_nhieuchuyen.map_tiles_and_osm.fetch_tile",
                side_effect=lambda z, x, y, preferred_provider="auto": (Image.new("RGB", (256, 256), (20, 40, 60)), "eox_s2"),
            ):
                m_meta, _ = prepare_episode_maps(ep, [spec], [], render_size=(1080, 1920), cleanup_stale=True)
            self.assertEqual(m_meta[lod1_id]["t_range"], [float(tr1[0]), float(tr1[1])])
            self.assertGreaterEqual(float(m_meta[spec["id"]]["min_texel_to_pixel_ratio"]), 1.0)


if __name__ == "__main__":
    unittest.main()
