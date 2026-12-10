import unittest
from pathlib import Path

from PIL import Image

from engine import overlay_engine

ROOT = Path(__file__).resolve().parents[1]
ALL_SIX_RESOLUTIONS = (
    (540, 960),
    (720, 1280),
    (1080, 1920),
    (960, 540),
    (1280, 720),
    (1920, 1080),
)


class ReferenceOverlayTests(unittest.TestCase):
    def _assert_inside_short_safe_zone(self, image: Image.Image) -> None:
        alpha = image.getchannel("A")
        bounds = alpha.getbbox()
        self.assertIsNotNone(bounds)
        left, top, right, bottom = bounds
        self.assertGreaterEqual(left, 108)
        self.assertGreaterEqual(top, 288)
        self.assertLessEqual(right, 972)
        self.assertLessEqual(bottom, 1536)

    def test_semantic_caption_wraps_long_vietnamese_inside_safe_zone(self):
        self.assertTrue(hasattr(overlay_engine, "semantic_caption"))
        canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        overlay_engine.semantic_caption(
            canvas,
            {"text": "Nhật Bản và Hàn Quốc gần nhau nhưng đường sáng này chỉ minh họa vị trí tương đối."},
            1.0,
            1.0,
        )
        self._assert_inside_short_safe_zone(canvas)

    def test_progress_hud_requires_authored_current_and_total(self):
        self.assertTrue(hasattr(overlay_engine, "progress_hud"))
        canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        with self.assertRaisesRegex(ValueError, "authored current and total"):
            overlay_engine.progress_hud(canvas, {"label": "BANG"}, 1.0, 1.0)
        overlay_engine.progress_hud(
            canvas, {"current": 7, "total": 50, "label": "BANG"}, 1.0, 1.0
        )
        self._assert_inside_short_safe_zone(canvas)

    def test_teaser_and_location_label_are_registered_and_visible(self):
        self.assertIn("teaser_strip", overlay_engine.OVERLAYS)
        self.assertIn("location_data_label", overlay_engine.OVERLAYS)
        teaser = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        overlay_engine.OVERLAYS["teaser_strip"](
            teaser, {"text": "SẮP TỚI: ĐIỂM BẤT NGỜ"}, 1.0, 1.0
        )
        self._assert_inside_short_safe_zone(teaser)
        label = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        overlay_engine.OVERLAYS["location_data_label"](
            label, {"label": "HẢI VÂN", "value": "500 M"}, 1.0, 1.0
        )
        self._assert_inside_short_safe_zone(label)

    def test_data_callout_frames_suffix_inside_card_and_safe_zone(self):
        canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        overlay_engine.data_callout(
            canvas,
            {"text": "2 QUỐC GIA", "top": 0.37, "contrast_boost": False},
            1.0,
            1.0,
        )
        self._assert_inside_short_safe_zone(canvas)
        alpha = canvas.getchannel("A")
        card_bounds = alpha.getbbox()
        self.assertIsNotNone(card_bounds)
        left, top, right, bottom = card_bounds
        # Verify suffix band (below the number) does not extend wider than the card background band.
        card_row_y = top + round(1080 * 0.03)
        row_xs = [x for x in range(left, right) if alpha.getpixel((x, card_row_y)) > 0]
        self.assertTrue(row_xs)
        card_left, card_right = min(row_xs), max(row_xs) + 1
        suffix_band = alpha.crop((0, top + round(1080 * 0.14), 1080, bottom)).getbbox()
        self.assertIsNotNone(suffix_band)
        self.assertGreaterEqual(suffix_band[0], card_left)
        self.assertLessEqual(suffix_band[2], card_right)

    def test_short_span_overlay_holds_full_opacity_and_contrast_at_midpoint(self):
        import tempfile
        from pathlib import Path
        import numpy as np
        from tools.benchmark_comparator import wcag_contrast_from_rgb_array

        bg = Image.new("RGB", (540, 960), (24, 58, 92))
        timeline = {
            "width": 540, "height": 960, "fps": 60,
            "scene": {"character_render_mode": "DISABLED"},
            "shots": [{
                "id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                "overlays": [{
                    "type": "location_data_label",
                    "label": "TRỌNG TÂM", "value": "VIỆT NAM",
                    "x": 0.10, "y": 0.545, "width": 0.42,
                    "delay": 0.85, "end": 0.95, "reveal": 0.10, "exit": 0.10,
                }],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            # Frame 270 is exact midpoint progress=0.90 of [0..300)
            rendered = overlay_engine.compose(bg, timeline, Path(tmp), {}, [0.0] * 300, 270)
            arr = np.asarray(rendered)
            x0, y0 = int(0.10 * 540), int(0.545 * 960)
            x1, y1 = int(0.52 * 540), int((0.545 + 0.17 * 540 / 960) * 960)
            ratio = wcag_contrast_from_rgb_array(arr[y0:y1, x0:x1])
            self.assertGreaterEqual(ratio, 4.5)

    def test_cinema_karaoke_segmented_hud_and_badge_icons_multi_res_safe_zone(self):
        import numpy as np
        from tools.benchmark_comparator import wcag_contrast_from_rgb_array

        style = {
            "karaoke_highlight": True,
            "badge_icons": True,
            "segmented_hud": True,
            "stroke_width_px": 4,
            "backdrop_box_alpha": 225,
            "primary_color": (255, 255, 255),
            "accent_color": (255, 214, 58),
            "secondary_color": (84, 236, 232),
            "surface_color": (5, 11, 20),
        }
        for w, h in ALL_SIX_RESOLUTIONS:
            sl, st, sr, sb = round(w * 0.10), round(h * 0.15), round(w * 0.90), round(h * 0.80)
            hud = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            overlay_engine.progress_hud(
                hud, {"current": 2, "total": 5, "label": "TIẾN ĐỘ", "style": style}, 1.0, 1.0
            )
            hb = hud.getchannel("A").getbbox()
            self.assertIsNotNone(hb, f"{w}x{h} hud empty")
            self.assertGreaterEqual(hb[0], sl)
            self.assertGreaterEqual(hb[1], st)
            self.assertLessEqual(hb[2], sr)
            self.assertLessEqual(hb[3], sb)

            cap = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            overlay_engine.semantic_caption(
                cap,
                {"text": "Eo biển Malacca chỉ rộng 2,8 km!", "_word_progress": 0.5, "style": style},
                1.0,
                1.0,
            )
            cb = cap.getchannel("A").getbbox()
            self.assertIsNotNone(cb, f"{w}x{h} caption empty")
            self.assertGreaterEqual(cb[0], sl)
            self.assertGreaterEqual(cb[1], st)
            self.assertLessEqual(cb[2], sr)
            self.assertLessEqual(cb[3], sb)
            comp = Image.alpha_composite(Image.new("RGBA", (w, h), (22, 54, 88, 255)), cap).convert("RGB")
            self.assertGreaterEqual(
                wcag_contrast_from_rgb_array(np.asarray(comp)[cb[1]:cb[3], cb[0]:cb[2]]),
                4.5,
            )

            for badge_text in ("60% TĂNG", "EO BIỂN MALACCA", "BÍ MẬT ĐỊA LÝ"):
                badge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                overlay_engine.keyword_badge(
                    badge, {"text": badge_text, "x": 0.10, "y": 0.48, "style": style}, 1.0, 1.0
                )
                bb = badge.getchannel("A").getbbox()
                self.assertIsNotNone(bb, f"{w}x{h} badge empty")
                self.assertGreaterEqual(bb[0], sl)
                self.assertGreaterEqual(bb[1], st)
                self.assertLessEqual(bb[2], sr)
                self.assertLessEqual(bb[3], sb)

            gauge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            overlay_engine.OVERLAYS["radial_stat_gauge"](
                gauge, {"value": 68, "suffix": "%", "label": "TỶ TRỌNG", "x": 0.56, "y": 0.45, "style": style}, 1.0, 1.0
            )
            gb = gauge.getchannel("A").getbbox()
            self.assertIsNotNone(gb, f"{w}x{h} gauge empty")
            self.assertGreaterEqual(gb[0], sl)
            self.assertGreaterEqual(gb[1], st)
            self.assertLessEqual(gb[2], sr)
            self.assertLessEqual(gb[3], sb)

            banner = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            overlay_engine.OVERLAYS["corridor_compare_banner"](
                banner, {"left_label": "VIỆT NAM", "right_label": "SINGAPORE", "metric": "1.100 KM", "top": 0.675, "style": style}, 1.0, 1.0
            )
            bnb = banner.getchannel("A").getbbox()
            self.assertIsNotNone(bnb, f"{w}x{h} banner empty")
            self.assertGreaterEqual(bnb[0], sl)
            self.assertGreaterEqual(bnb[1], st)
            self.assertLessEqual(bnb[2], sr)
            self.assertLessEqual(bnb[3], sb)

    def test_camera_micro_shake_shifts_without_black_edges(self):
        import tempfile
        from pathlib import Path
        import numpy as np

        rng = np.random.default_rng(11)
        bg_arr = rng.integers(35, 160, size=(960, 540, 3), dtype=np.uint8)
        bg = Image.fromarray(bg_arr)
        timeline = {
            "width": 540, "height": 960, "fps": 60,
            "scene": {"character_render_mode": "DISABLED"},
            "preset_config": {
                "animation": {"camera_micro_shake": True, "popup_easing": "easeOutBack", "overshoot": 1.2}
            },
            "shots": [{
                "id": "SHOT_01", "start_frame": 0, "end_frame": 120,
                "overlays": [{"type": "data_callout", "text": "60% TĂNG", "delay": 0.25, "end": 0.85}],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            # Frame 30 -> progress=0.25 (exact data_callout entrance punch window)
            rendered = overlay_engine.compose(bg, timeline, Path(tmp), {}, [0.2] * 120, 30)
            arr = np.asarray(rendered)
            self.assertFalse(np.array_equal(arr, bg_arr))
            # Check all 4 borders contain no black fill pixels introduced by shift crop.
            self.assertGreater(int(arr[0, :, :].min()), 20)
            self.assertGreater(int(arr[-1, :, :].min()), 20)
            self.assertGreater(int(arr[:, 0, :].min()), 20)
            self.assertGreater(int(arr[:, -1, :].min()), 20)

    def test_data_callout_keeps_plus_modifier_with_number_in_safe_zone(self):
        import numpy as np
        from tools.benchmark_comparator import wcag_contrast_from_rgb_array

        layer = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        overlay_engine.data_callout(layer, {"text": "10.000+ TÀU", "top": 0.32}, 1.0, 1.0)
        bounds = layer.getchannel("A").getbbox()
        self.assertIsNotNone(bounds)
        self.assertGreaterEqual(bounds[0], 108)
        self.assertGreaterEqual(bounds[1], 288)
        self.assertLessEqual(bounds[2], 972)
        self.assertLessEqual(bounds[3], 1536)
        comp = Image.alpha_composite(Image.new("RGBA", (1080, 1920), (16, 42, 72, 255)), layer).convert("RGB")
        self.assertGreaterEqual(
            wcag_contrast_from_rgb_array(np.asarray(comp)[bounds[1]:bounds[3], bounds[0]:bounds[2]]),
            4.5,
        )

    def test_radial_stat_gauge_and_corridor_banner_safe_contrast_multi_res(self):
        import numpy as np
        from tools.benchmark_comparator import wcag_contrast_from_rgb_array

        style = {
            "stroke_width_px": 3,
            "backdrop_box_alpha": 224,
            "surface_color": [4, 11, 20],
            "accent_color": [255, 214, 58],
            "secondary_color": [78, 232, 232],
        }
        for w, h in ALL_SIX_RESOLUTIONS:
            sl, st, sr, sb = overlay_engine._short_safe_rect((w, h))
            bright_bg = Image.new("RGBA", (w, h), (130, 165, 185, 255))

            gauge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            overlay_engine.radial_stat_gauge(
                gauge, {"text": "80% HÀNG HÓA", "x": 0.28, "y": 0.45 if w > h else 0.415, "style": style}, 1.0, 1.0
            )
            gb = gauge.getchannel("A").getbbox()
            self.assertIsNotNone(gb)
            self.assertGreaterEqual(gb[0], sl)
            self.assertGreaterEqual(gb[1], st)
            self.assertLessEqual(gb[2], sr)
            self.assertLessEqual(gb[3], sb)
            comp_g = Image.alpha_composite(bright_bg, gauge).convert("RGB")
            self.assertGreaterEqual(
                wcag_contrast_from_rgb_array(np.asarray(comp_g)[gb[1]:gb[3], gb[0]:gb[2]]),
                4.5,
            )

            banner = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            overlay_engine.corridor_compare_banner(
                banner,
                {"left_label": "THÁI BÌNH DƯƠNG", "right_label": "ẤN ĐỘ DƯƠNG", "metric": "EO BIỂN MALACCA", "top": 0.675, "_lifetime_t": 0.45, "style": style},
                1.0,
                1.0,
            )
            bb = banner.getchannel("A").getbbox()
            self.assertIsNotNone(bb)
            self.assertGreaterEqual(bb[0], sl)
            self.assertGreaterEqual(bb[1], st)
            self.assertLessEqual(bb[2], sr)
            self.assertLessEqual(bb[3], sb)
            comp_b = Image.alpha_composite(bright_bg, banner).convert("RGB")
            self.assertGreaterEqual(
                wcag_contrast_from_rgb_array(np.asarray(comp_b)[bb[1]:bb[3], bb[0]:bb[2]]),
                4.5,
            )

            head = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            overlay_engine.kinetic_headline(
                head,
                {"text": "SIÊU TÀU QUA EO BIỂN", "top": 0.258, "center": True, "borderless": True, "font_ratio": 0.050, "style": style},
                1.0,
                1.0,
            )
            hb = head.getchannel("A").getbbox()
            self.assertIsNotNone(hb)
            self.assertGreaterEqual(hb[0], sl)
            self.assertGreaterEqual(hb[1], st)
            self.assertLessEqual(hb[2], sr)
            self.assertLessEqual(hb[3], sb)
            comp_h = Image.alpha_composite(bright_bg, head).convert("RGB")
            self.assertGreaterEqual(
                wcag_contrast_from_rgb_array(np.asarray(comp_h)[hb[1]:hb[3], hb[0]:hb[2]]),
                4.5,
            )

    def test_compose_skips_semantic_caption_when_subtitles_disabled(self):
        import tempfile
        from pathlib import Path
        import numpy as np

        bg_arr = np.full((960, 540, 3), 64, dtype=np.uint8)
        bg = Image.fromarray(bg_arr)
        timeline = {
            "width": 540, "height": 960, "fps": 60,
            "scene": {"character_render_mode": "DISABLED"},
            "preset_config": {"overlay_profile": {"subtitles": False}},
            "shots": [{
                "id": "SHOT_01", "start_frame": 0, "end_frame": 120,
                "overlays": [{"type": "semantic_caption", "text": "Phụ đề bị tắt", "delay": 0.1, "end": 0.9}],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            rendered = overlay_engine.compose(bg, timeline, Path(tmp), {}, [0.2] * 120, 60)
            self.assertTrue(np.array_equal(np.asarray(rendered), bg_arr))

    def test_upgraded_vebay_master_primitives_safe_and_contrast_multi_res(self):
        import numpy as np
        from tools.benchmark_comparator import wcag_contrast_from_rgb_array

        self.assertEqual(overlay_engine._split_stat_tokens("CÁCH BỜ 2.688 KM"), ("2.688 KM", "CÁCH BỜ"))
        self.assertEqual(overlay_engine._split_stat_tokens("SÂU 4.000 MÉT"), ("4.000 MÉT", "SÂU"))
        self.assertEqual(overlay_engine._split_stat_tokens("80% HÀNG HÓA"), ("80%", "HÀNG HÓA"))

        style = {
            "stroke_width_px": 4,
            "backdrop_box_alpha": 224,
            "surface_color": [4, 11, 20],
            "accent_color": [255, 214, 58],
            "secondary_color": [78, 232, 232],
        }
        for w, h in ALL_SIX_RESOLUTIONS:
            sl, st, sr, sb = overlay_engine._short_safe_rect((w, h))
            bright_bg = Image.new("RGBA", (w, h), (132, 168, 188, 255))

            for label_txt in ("CÁCH BỜ 2.688 KM", "SÂU 4.000 MÉT"):
                gauge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                overlay_engine.radial_stat_gauge(
                    gauge, {"text": label_txt, "x": 0.72, "y": 0.45 if w > h else 0.42, "_lifetime_t": 0.65, "style": style}, 0.9, 1.0
                )
                gb = gauge.getchannel("A").getbbox()
                self.assertIsNotNone(gb)
                self.assertGreaterEqual(gb[0], sl)
                self.assertGreaterEqual(gb[1], st)
                self.assertLessEqual(gb[2], sr)
                self.assertLessEqual(gb[3], sb)
                comp_g = Image.alpha_composite(bright_bg, gauge).convert("RGB")
                self.assertGreaterEqual(
                    wcag_contrast_from_rgb_array(np.asarray(comp_g)[gb[1]:gb[3], gb[0]:gb[2]]),
                    4.5,
                )

            tape = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            overlay_engine.OVERLAYS["map_tape_label"](
                tape,
                {"text": "POINT NEMO", "x": 0.66, "y": 0.50, "pin_x": 0.54, "pin_y": 0.42, "_lifetime_t": 0.5},
                1.0,
                1.0,
            )
            tb = tape.getchannel("A").getbbox()
            self.assertIsNotNone(tb)
            self.assertGreaterEqual(tb[0], sl)
            self.assertGreaterEqual(tb[1], st)
            self.assertLessEqual(tb[2], sr)
            self.assertLessEqual(tb[3], sb)

            finale = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            overlay_engine.kinetic_headline(
                finale,
                {"text": "NƠI CÔ ĐỘC NHẤT?", "top": 0.252, "center": True, "borderless": True, "finale": True, "font_ratio": 0.052, "style": style},
                1.0,
                1.0,
            )
            fb = finale.getchannel("A").getbbox()
            self.assertIsNotNone(fb)
            self.assertGreaterEqual(fb[0], sl)
            self.assertGreaterEqual(fb[1], st)
            self.assertLessEqual(fb[2], sr)
            self.assertLessEqual(fb[3], sb)
            comp_f = Image.alpha_composite(bright_bg, finale).convert("RGB")
            self.assertGreaterEqual(
                wcag_contrast_from_rgb_array(np.asarray(comp_f)[fb[1]:fb[3], fb[0]:fb[2]]),
                4.5,
            )

    def test_compose_skips_progress_hud_when_disabled_in_preset(self):
        import tempfile
        from pathlib import Path
        import numpy as np

        bg_arr = np.full((960, 540, 3), 48, dtype=np.uint8)
        bg = Image.fromarray(bg_arr)
        timeline = {
            "width": 540, "height": 960, "fps": 60,
            "scene": {"character_render_mode": "DISABLED"},
            "preset_config": {"overlay_profile": {"subtitles": False, "show_progress_hud": False}},
            "shots": [{
                "id": "SHOT_01", "start_frame": 0, "end_frame": 120,
                "overlays": [{"type": "progress_hud", "current": 1, "total": 12, "label": "HIDE ME", "delay": 0.02, "end": 0.98}],
            }],
        }
        with tempfile.TemporaryDirectory() as tmp:
            rendered = overlay_engine.compose(bg, timeline, Path(tmp), {}, [0.2] * 120, 60)
            self.assertTrue(np.array_equal(np.asarray(rendered), bg_arr))

    def test_meme_asset_animated_gif_and_card_frame_safe_contrast_multi_res(self):
        import tempfile
        from pathlib import Path
        import numpy as np
        from tools.benchmark_comparator import wcag_contrast_from_rgb_array

        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            gif_path = ep / "assets" / "memes" / "react.gif"
            gif_path.parent.mkdir(parents=True, exist_ok=True)
            f0 = Image.new("RGBA", (180, 140), (220, 60, 60, 255))
            f1 = Image.new("RGBA", (180, 140), (60, 210, 120, 255))
            f2 = Image.new("RGBA", (180, 140), (70, 150, 240, 255))
            f0.save(gif_path, save_all=True, append_images=[f1, f2], duration=100, loop=0)

            style = {
                "surface_color": [6, 13, 24],
                "accent_color": [255, 214, 58],
                "secondary_color": [78, 232, 232],
                "backdrop_blur_radius": 6,
            }
            for w, h in ALL_SIX_RESOLUTIONS:
                sl, st, sr, sb = round(w * 0.10), round(h * 0.15), round(w * 0.90), round(h * 0.80)
                bright_bg = Image.new("RGBA", (w, h), (135, 170, 190, 255))
                ov = {"path": "assets/memes/react.gif", "x": 0.70, "y": 0.475, "width": 0.34, "max_height": 0.175, "caption": "KHÓ TIN", "style": style}
                c_early = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                overlay_engine.meme_asset(c_early, ep, {**ov, "_lifetime_t": 0.05}, 1.0, 1.0)
                c_late = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                overlay_engine.meme_asset(c_late, ep, {**ov, "_lifetime_t": 0.75}, 1.0, 1.0)
                self.assertFalse(np.array_equal(np.asarray(c_early), np.asarray(c_late)))
                mb = c_early.getchannel("A").getbbox()
                self.assertIsNotNone(mb)
                self.assertGreaterEqual(mb[0], sl)
                self.assertGreaterEqual(mb[1], st)
                self.assertLessEqual(mb[2], sr)
                self.assertLessEqual(mb[3], sb)
                comp = Image.alpha_composite(bright_bg, c_early).convert("RGB")
                self.assertGreaterEqual(wcag_contrast_from_rgb_array(np.asarray(comp)[mb[1]:mb[3], mb[0]:mb[2]]), 4.5)

    def test_documentary_photo_callout_parallax_and_location_flag_safe_contrast(self):
        import tempfile
        from pathlib import Path
        import numpy as np
        from engine.editorial_overlays_v18 import documentary_photo_callout
        from tools.benchmark_comparator import wcag_contrast_from_rgb_array

        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            photo_path = ep / "assets" / "reference_photos" / "strait.jpg"
            photo_path.parent.mkdir(parents=True, exist_ok=True)
            grad = np.zeros((600, 900, 3), dtype=np.uint8)
            grad[:, :450] = (30, 120, 210)
            grad[:, 450:] = (240, 190, 70)
            Image.fromarray(grad).save(photo_path)

            flag_path = ep / "assets" / "flags" / "EGY.png"
            flag_path.parent.mkdir(parents=True, exist_ok=True)
            flag_arr = np.zeros((60, 90, 3), dtype=np.uint8)
            flag_arr[:20, :] = (206, 17, 38)
            flag_arr[20:40, :] = (255, 255, 255)
            flag_arr[40:, :] = (10, 10, 10)
            Image.fromarray(flag_arr).save(flag_path)

            bright_bg = Image.new("RGBA", (1080, 1920), (140, 175, 195, 255))
            sl, st, sr, sb = round(1080 * 0.10), round(1920 * 0.15), round(1080 * 0.90), round(1920 * 0.80)
            ov = {
                "path": "assets/reference_photos/strait.jpg",
                "credit": "NASA Earth Observatory (Public Domain)",
                "x": 0.505, "y": 0.385, "width": 0.395, "box_height": 0.18, "aspect": 0.58,
                "pin_x": 0.492, "pin_y": 0.475,
            }
            p0 = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            p1 = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            documentary_photo_callout(p0, ep, {**ov, "_lifetime_t": 0.1}, 1.0, 1.0)
            documentary_photo_callout(p1, ep, {**ov, "_lifetime_t": 0.9}, 1.0, 1.0)
            self.assertFalse(np.array_equal(np.asarray(p0), np.asarray(p1)))
            pb = p0.getchannel("A").getbbox()
            self.assertIsNotNone(pb)
            self.assertGreaterEqual(pb[0], sl)
            self.assertGreaterEqual(pb[1], st)
            self.assertLessEqual(pb[2], sr)
            self.assertLessEqual(pb[3], sb)
            comp_p = Image.alpha_composite(bright_bg, p0).convert("RGB")
            self.assertGreaterEqual(wcag_contrast_from_rgb_array(np.asarray(comp_p)[pb[1]:pb[3], pb[0]:pb[2]]), 4.5)

            loc = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            overlay_engine.location_data_label(
                loc,
                {"label": "KHU VỰC 1", "value": "AI CẬP", "x": 0.10, "y": 0.54, "width": 0.38, "flag_path": "assets/flags/EGY.png", "_episode_folder": str(ep), "_lifetime_t": 0.6},
                1.0, 1.0,
            )
            lb = loc.getchannel("A").getbbox()
            self.assertIsNotNone(lb)
            self.assertGreaterEqual(lb[0], sl)
            self.assertLessEqual(lb[2], sr)

    def test_documentary_photo_credit_sanitizes_html_entities_and_whitespace(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        import numpy as np
        import build_episode
        from engine.editorial_overlays_v18 import documentary_photo_callout, sanitize_credit_text
        from engine.editorial_policy import load_preset

        raw_credit = "Expedition 35 Crew\n  Image &amp; NASA\tEarth &quot;Lab&quot;  "
        expected_credit = 'Expedition 35 Crew Image & NASA Earth "Lab"'
        self.assertEqual(sanitize_credit_text(raw_credit), expected_credit)

        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            photo_path = ep / "assets" / "reference_photos" / "credit_test.jpg"
            photo_path.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (640, 420), (36, 98, 162)).save(photo_path)

            for size in ALL_SIX_RESOLUTIONS:
                base_ov = {
                    "path": "assets/reference_photos/credit_test.jpg",
                    "x": 0.505, "y": 0.385, "width": 0.395,
                    "box_height": 0.18, "aspect": 0.58, "_lifetime_t": 0.5,
                }
                c_raw = Image.new("RGBA", size, (0, 0, 0, 0))
                c_clean = Image.new("RGBA", size, (0, 0, 0, 0))
                documentary_photo_callout(c_raw, ep, {**base_ov, "credit": "Crew\n  NASA &amp; Lab  "}, 1.0, 1.0)
                documentary_photo_callout(c_clean, ep, {**base_ov, "credit": "Crew NASA & Lab"}, 1.0, 1.0)
                self.assertTrue(np.array_equal(np.asarray(c_raw), np.asarray(c_clean)))

            timeline = {
                "fps": 60, "width": 1080, "height": 1920, "format": "9:16",
                "scene": {"map_layer": {"countries": [{"name": "Egypt", "iso_a3": "EGY", "reveal_shot": "SHOT_02"}]}},
                "shots": [
                    {"id": "SHOT_01", "start_frame": 0, "end_frame": 240, "voice": "Câu mở đầu gây tò mò.", "visual": "map"},
                    {"id": "SHOT_02", "start_frame": 240, "end_frame": 600, "voice": "Sông Nile nuôi sống cả Ai Cập.", "visual": "map"},
                ],
            }
            fake_photo = {
                "path": "assets/reference_photos/credit_test.jpg",
                "credit": raw_credit,
                "caption": "Nile Delta",
                "license": "Public Domain",
                "source_url": "https://commons.wikimedia.org/wiki/File:Example.jpg",
            }
            preset_cfg = load_preset("vebay_master")
            with patch("engine.visual_asset_matcher.select_reference_photo", return_value=fake_photo), \
                 patch("engine.visual_asset_matcher.select_meme_visual", return_value=None):
                out = build_episode.apply_preset_to_timeline(timeline, preset_cfg, ep)
            photo_ov = next(
                o for o in out["shots"][1]["overlays"]
                if o.get("type") == "documentary_photo_callout"
            )
            self.assertEqual(photo_ov["credit"], expected_credit)
            self.assertEqual(photo_ov["license"], "Public Domain")
            self.assertEqual(photo_ov["source_url"], "https://commons.wikimedia.org/wiki/File:Example.jpg")

    def test_documentary_photo_caption_pill_safe_and_high_contrast_multi_res(self):
        import tempfile
        from pathlib import Path
        import numpy as np
        from engine.editorial_overlays_v18 import documentary_photo_callout
        from tools.benchmark_comparator import wcag_contrast_from_rgb_array

        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            photo_path = ep / "assets" / "reference_photos" / "caption_test.jpg"
            photo_path.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (800, 520), (235, 240, 246)).save(photo_path)

            for w, h in ALL_SIX_RESOLUTIONS:
                sl, st, sr, sb = overlay_engine._short_safe_rect((w, h))
                bright_bg = Image.new("RGBA", (w, h), (150, 180, 200, 255))
                ov_base = {
                    "path": "assets/reference_photos/caption_test.jpg",
                    "credit": "NASA Earth Observatory (Public domain)",
                    "x": 0.505, "y": 0.395, "width": 0.395,
                    "box_height": 0.18, "aspect": 0.58, "_lifetime_t": 0.55,
                }
                c_no_cap = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                c_with_cap = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                documentary_photo_callout(c_no_cap, ep, ov_base, 1.0, 1.0)
                documentary_photo_callout(c_with_cap, ep, {**ov_base, "caption": "CHÂU THỔ NILE"}, 1.0, 1.0)
                self.assertFalse(np.array_equal(np.asarray(c_no_cap), np.asarray(c_with_cap)))
                bb = c_with_cap.getchannel("A").getbbox()
                self.assertIsNotNone(bb)
                self.assertGreaterEqual(bb[0], sl)
                self.assertGreaterEqual(bb[1], st)
                self.assertLessEqual(bb[2], sr)
                self.assertLessEqual(bb[3], sb)
                comp = Image.alpha_composite(bright_bg, c_with_cap).convert("RGB")
                self.assertGreaterEqual(
                    wcag_contrast_from_rgb_array(np.asarray(comp)[bb[1]:bb[3], bb[0]:bb[2]]),
                    4.5,
                )

    def test_scientific_flow_field_in_card_legend_and_high_contrast_multi_res(self):
        import numpy as np
        from engine.editorial_overlays_v18 import scientific_flow_field
        from tools.benchmark_comparator import wcag_contrast_from_rgb_array

        for w, h in ALL_SIX_RESOLUTIONS:
            sl, st, sr, sb = overlay_engine._short_safe_rect((w, h))
            cx0, cy0 = round(w * 0.11), round(h * 0.33)
            cx1, cy1 = round(w * 0.89), round(h * 0.61)
            backgrounds = (
                Image.new("RGBA", (w, h), (165, 200, 220, 255)),
                Image.new("RGBA", (w, h), (12, 24, 38, 255)),
            )
            for mode in ("el_nino", "sea_ice"):
                for ov_extra in ({}, {"y1": 0.61}):
                    flow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    scientific_flow_field(
                        flow,
                        {"x": 0.11, "y": 0.33, "x1": 0.89, "mode": mode, "_lifetime_t": 0.55, **ov_extra},
                        1.0, 1.0,
                    )
                    bb = flow.getchannel("A").getbbox()
                    self.assertIsNotNone(bb)
                    self.assertGreaterEqual(bb[0], sl)
                    self.assertGreaterEqual(bb[1], max(st, cy0))
                    self.assertLessEqual(bb[2], sr)
                    self.assertLessEqual(bb[3], min(sb, cy1 + 1))
                    for bg in backgrounds:
                        comp = Image.alpha_composite(bg, flow).convert("RGB")
                        crop = np.asarray(comp)[cy0:cy1, cx0:cx1]
                        self.assertGreaterEqual(wcag_contrast_from_rgb_array(crop), 8.0)

    def test_simultaneous_overlays_safe_zone_and_zero_overlap_all_six_resolutions(self):
        import tempfile
        from pathlib import Path
        import numpy as np

        for w, h in ALL_SIX_RESOLUTIONS:
            with self.subTest(size=(w, h)):
                landscape = w > h
                sl, st, sr, sb = overlay_engine._short_safe_rect((w, h))
                overlays = [
                    {
                        "type": "kinetic_headline",
                        "text": "EO BIỂN MALACCA",
                        "top": 0.155,
                        "center": True,
                        "borderless": True,
                        "font_ratio": 0.044 if landscape else 0.046,
                        "delay": 0.0,
                        "end": 1.0,
                    },
                    {
                        "type": "keyword_badge",
                        "text": "60% TÀU BIỂN",
                        "x": 0.10,
                        "y": 0.46,
                        "delay": 0.0,
                        "end": 1.0,
                    },
                    {
                        "type": "map_tape_label",
                        "text": "MALACCA",
                        "x": 0.68,
                        "y": 0.49,
                        "pin_x": 0.62,
                        "pin_y": 0.43,
                        "delay": 0.0,
                        "end": 1.0,
                    },
                    {
                        "type": "corridor_compare_banner",
                        "left_label": "THÁI BÌNH DƯƠNG",
                        "right_label": "ẤN ĐỘ DƯƠNG",
                        "metric": "MALACCA",
                        "top": 0.70 if landscape else 0.69,
                        "delay": 0.0,
                        "end": 1.0,
                    },
                ]
                boxes: list[tuple[str, tuple[int, int, int, int]]] = []
                for spec in overlays:
                    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    overlay_engine.OVERLAYS[spec["type"]](
                        layer, {**spec, "_lifetime_t": 0.55}, 1.0, 1.0
                    )
                    bb = layer.getchannel("A").getbbox()
                    self.assertIsNotNone(bb, f"{w}x{h} {spec['type']} rendered empty")
                    self.assertGreaterEqual(bb[0], sl)
                    self.assertGreaterEqual(bb[1], st)
                    self.assertLessEqual(bb[2], sr)
                    self.assertLessEqual(bb[3], sb)
                    boxes.append((spec["type"], bb))

                for idx, (kind_a, ba) in enumerate(boxes):
                    for kind_b, bb in boxes[idx + 1:]:
                        overlaps = (
                            min(ba[2], bb[2]) > max(ba[0], bb[0])
                            and min(ba[3], bb[3]) > max(ba[1], bb[1])
                        )
                        self.assertFalse(overlaps, f"{w}x{h} overlap between {kind_a}{ba} and {kind_b}{bb}")

                with tempfile.TemporaryDirectory() as tmp:
                    bg_arr = np.full((h, w, 3), 24, dtype=np.uint8)
                    composed = overlay_engine.compose(
                        Image.fromarray(bg_arr),
                        {
                            "width": w,
                            "height": h,
                            "fps": 60,
                            "scene": {"character_render_mode": "DISABLED"},
                            "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 60, "overlays": overlays}],
                        },
                        Path(tmp),
                        {},
                        [0.0] * 60,
                        30,
                    )
                    self.assertFalse(np.array_equal(np.asarray(composed), bg_arr))

    def test_apply_map_depth_grade_lut_is_bit_exact_to_float32_reference(self):
        import numpy as np

        rng = np.random.default_rng(12345)
        raw = rng.integers(0, 256, (180, 120, 4), dtype=np.uint8)
        canvas = Image.fromarray(raw)
        rgb_f = raw[..., :3].astype(np.float32)
        lum = 0.2126 * rgb_f[..., 0] + 0.7152 * rgb_f[..., 1] + 0.0722 * rgb_f[..., 2]

        # 1) curious_earth exact float32 formula reference
        is_ocean_ce = (rgb_f[..., 2] > rgb_f[..., 0] + 8.0) & (lum < 175.0)
        ocean_w_ce = is_ocean_ce.astype(np.float32)
        land_w_ce = 1.0 - ocean_w_ce
        ref_ce = raw.copy()
        ref_ce[..., 0] = np.clip(np.clip(rgb_f[..., 0] * 0.96 + 8.0, 0.0, 255.0) * ocean_w_ce + np.clip(rgb_f[..., 0] * 1.07 + 6.0, 0.0, 255.0) * land_w_ce, 0.0, 255.0).astype(np.uint8)
        ref_ce[..., 1] = np.clip(np.clip(rgb_f[..., 1] * 1.10 + 14.0, 0.0, 255.0) * ocean_w_ce + np.clip(rgb_f[..., 1] * 1.08 + 7.0, 0.0, 255.0) * land_w_ce, 0.0, 255.0).astype(np.uint8)
        ref_ce[..., 2] = np.clip(np.clip(rgb_f[..., 2] * 1.15 + 18.0, 0.0, 255.0) * ocean_w_ce + np.clip(rgb_f[..., 2] * 0.96 + 2.0, 0.0, 255.0) * land_w_ce, 0.0, 255.0).astype(np.uint8)
        got_ce = np.asarray(overlay_engine.apply_map_depth_grade(canvas, {"cinematic_grade": "curious_earth"}))
        self.assertEqual(int(np.max(np.abs(got_ce.astype(np.int16) - ref_ce.astype(np.int16)))), 0)

        # 2) noir_documentary exact float32 formula reference
        is_ocean_noir = (rgb_f[..., 2] > rgb_f[..., 0] + 10.0) & (lum < 150.0)
        ocean_w_n = is_ocean_noir.astype(np.float32)[..., None]
        land_w_n = 1.0 - ocean_w_n
        graded = np.empty_like(rgb_f)
        graded[..., 0] = np.clip((rgb_f[..., 0] - 26.0) * 1.18 + 24.0, 0.0, 255.0) * 0.74 * ocean_w_n[..., 0] + (rgb_f[..., 0] * 1.10) * land_w_n[..., 0]
        graded[..., 1] = np.clip((rgb_f[..., 1] - 26.0) * 1.18 + 26.0, 0.0, 255.0) * 0.88 * ocean_w_n[..., 0] + (rgb_f[..., 1] * 1.02) * land_w_n[..., 0]
        graded[..., 2] = np.clip((rgb_f[..., 2] - 26.0) * 1.18 + 30.0, 0.0, 255.0) * 1.04 * ocean_w_n[..., 0] + (rgb_f[..., 2] * 0.86) * land_w_n[..., 0]
        yy_norm = np.linspace(0.0, 1.0, 180, dtype=np.float32)[:, None, None]
        scrim = 1.0 - 0.22 * np.clip((0.24 - yy_norm) / 0.24, 0.0, 1.0) - 0.18 * np.clip((yy_norm - 0.74) / 0.26, 0.0, 1.0)
        ref_noir = raw.copy()
        ref_noir[..., :3] = np.clip(graded * scrim, 0.0, 255.0).astype(np.uint8)
        got_noir = np.asarray(overlay_engine.apply_map_depth_grade(canvas, {"cinematic_grade": "noir_documentary"}))
        self.assertEqual(int(np.max(np.abs(got_noir.astype(np.int16) - ref_noir.astype(np.int16)))), 0)

    def test_apply_map_depth_grade_rgb_canvas_without_grade_does_not_crash(self):
        rgb = Image.new("RGB", (96, 128), (35, 95, 160))
        out = overlay_engine.apply_map_depth_grade(
            rgb,
            {
                "relief_contrast": 1.15,
                "edge_dof_blur": 2.0,
                "specular_sweep": True,
                "atmospheric_particles": True,
                "shadow_vignette": 0.3,
                "cinema_hud_frame": True,
            },
            progress=0.4,
            frame_idx=12,
            fps=60,
        )
        self.assertEqual(out.mode, "RGBA")
        self.assertEqual(out.size, (96, 128))


if __name__ == "__main__":
    unittest.main()
