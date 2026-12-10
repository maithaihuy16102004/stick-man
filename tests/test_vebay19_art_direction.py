"""Regression and negative QA tests for VEBAY 19.0 Art Direction, Audio Balance, and Semantic Geography."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class Vebay19ArtDirectionTests(unittest.TestCase):
    def test_preset_vebay_master_enforces_v19_no_auto_memes_and_rebalanced_sfx(self):
        from engine.editorial_policy import load_preset

        preset = load_preset("vebay_master")
        prof = preset["overlay_profile"]
        sfx = preset["sfx"]
        self.assertEqual(prof.get("editorial_mode"), "v19_cinematic")
        self.assertFalse(prof.get("allow_dashboard_widgets"))
        self.assertFalse(prof.get("enable_warehouse_memes"))
        self.assertEqual(int(prof.get("max_memes_per_episode", -1)), 0)
        self.assertFalse(sfx.get("enable_meme_sfx"))
        self.assertEqual(int(sfx.get("max_meme_sfx_per_episode", -1)), 0)
        self.assertLessEqual(float(sfx["volume"]), 0.24)
        self.assertGreaterEqual(float(sfx["volume"]), 0.12)
        self.assertGreaterEqual(float(sfx["duck_ratio"]), 3.5)
        self.assertGreaterEqual(float(sfx.get("min_sfx_gap_seconds", 0.0)), 2.5)

    def test_measure_active_rms_dbfs_and_audio_balance_gate(self):
        from engine.art_direction_v19 import evaluate_artistic_and_semantic_qa
        from engine.production_pipeline import measure_active_rms_dbfs

        sr = 48000
        silent = np.zeros(sr, dtype=np.float64)
        tone = np.zeros(sr * 2, dtype=np.float64)
        t = np.arange(sr, dtype=np.float64) / sr
        tone[:sr] = 0.25 * np.sin(2.0 * np.pi * 440.0 * t)
        self.assertEqual(measure_active_rms_dbfs(silent, sr), -90.0)
        active_db = measure_active_rms_dbfs(tone, sr)
        self.assertGreater(active_db, -16.5)
        self.assertLess(active_db, -14.0)

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            rep_dir = ep / "reports"
            rep_dir.mkdir(parents=True, exist_ok=True)
            (rep_dir / "audio_stems_report.json").write_text(
                json.dumps({
                    "vo_rms_dbfs": -16.0,
                    "sfx_rms_dbfs": -19.0,
                    "sfx_to_vo_rms_db": -3.0,
                    "listening_status": "AUDIO_LISTENING_PENDING",
                }),
                encoding="utf-8",
            )
            qa_bad = evaluate_artistic_and_semantic_qa({"shots": []}, {"shots": []}, ep, {"overlay_profile": {"editorial_mode": "v19_cinematic"}})
            self.assertFalse(qa_bad["gates"]["AUDIO_BALANCE"])
            self.assertEqual(qa_bad["artistic_status"], "REVISE")
            self.assertEqual(qa_bad["publication_status"], "REVISE")

    def test_vieneu_expressive_voice_defaults_and_prosody_shaping(self):
        from engine import vieneu_provider

        self.assertEqual(vieneu_provider.DEFAULT_VOICE, "Phất Bậy")
        self.assertEqual(vieneu_provider.EXPRESSIVE_VERSION, "v23_1_keyword_pause")
        shaped = vieneu_provider._shape_expressive_narration(
            "Rộng mênh mông nhưng cực kỳ cô độc qua Egypt bên sông Nile.", shot_index=0, total_shots=3
        )
        self.assertIn(", nhưng", shaped)
        self.assertIn("Ai Cập", shaped)
        self.assertIn("sông Nin", shaped)
        hook = vieneu_provider._expressive_prosody_params("Hook?", 0, 5, 1.0)
        urgent = vieneu_provider._expressive_prosody_params("Tuyến biển bị siết hẹp khổng lồ!", 1, 5, 1.0)
        mid = vieneu_provider._expressive_prosody_params("Thực tế ở độ sâu 4.000 mét.", 2, 5, 1.0)
        mech = vieneu_provider._expressive_prosody_params("Cơ chế hợp lưu dòng chảy vì sao.", 3, 5, 1.0)
        warm = vieneu_provider._expressive_prosody_params("Khung cảnh tĩnh lặng đại dương.", 2, 5, 1.0)
        fin = vieneu_provider._expressive_prosody_params("Câu chốt.", 4, 5, 1.0)
        self.assertEqual(hook["profile"], "hook_engaging")
        self.assertEqual(urgent["profile"], "urgent_climax")
        self.assertEqual(mid["profile"], "dramatic_reveal")
        self.assertEqual(mech["profile"], "mechanism_explainer")
        self.assertEqual(warm["profile"], "documentary_warm")
        self.assertEqual(fin["profile"], "finale_payoff")
        self.assertGreater(hook["effective_speed"], fin["effective_speed"])
        self.assertLessEqual(fin["silence_p"], 0.18)

    def test_fact_deduplication_keeps_diagram_over_duplicate_widgets(self):
        from engine.art_direction_v19 import deduplicate_shot_overlays, extract_fact_numbers

        self.assertEqual(extract_fact_numbers("2.688 km và 2,8 km hoặc 30%"), {"2688", "2.8", "30%"})
        deduped = deduplicate_shot_overlays([
            {"type": "radial_stat_gauge", "text": "~400 KM", "delay": 0.1, "end": 0.6},
            {"type": "editorial_stat_hero", "value_text": "400 KM", "subtitle": "ISS", "delay": 0.1, "end": 0.7},
            {
                "type": "orbital_altitude_diagram",
                "altitude_label": "ISS BAY QUA: ~400 KM",
                "distance_label": "ĐẤT LIỀN: 2.688 KM",
                "delay": 0.2,
                "end": 0.9,
            },
            {"type": "editorial_stat_hero", "value_text": "2.688 KM", "subtitle": "CÁCH BỜ", "delay": 0.1, "end": 0.5},
        ])
        self.assertEqual([ov["type"] for ov in deduped], ["orbital_altitude_diagram"])

    def test_country_flag_default_is_subtle_outline_and_rejects_full_blanket(self):
        from unittest.mock import patch
        from engine.art_direction_v19 import evaluate_artistic_and_semantic_qa
        from engine.script_country_flags import apply_script_country_flags

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            boundary = ep / "assets" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
            boundary.parent.mkdir(parents=True, exist_ok=True)
            boundary.write_text(json.dumps({
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"ADM0_A3": "SGP", "ISO_A2": "SG", "ADMIN": "Singapore", "NAME": "Singapore", "NAME_VI": "Singapore"},
                        "geometry": {"type": "Polygon", "coordinates": [[[103.6, 1.2], [104.0, 1.2], [104.0, 1.5], [103.6, 1.5], [103.6, 1.2]]]},
                    },
                    {
                        "type": "Feature",
                        "properties": {"ADM0_A3": "MYS", "ISO_A2": "MY", "ADMIN": "Malaysia", "NAME": "Malaysia", "NAME_VI": "Malaysia"},
                        "geometry": {"type": "Polygon", "coordinates": [[[100.0, 1.3], [104.2, 1.3], [104.2, 6.5], [100.0, 6.5], [100.0, 1.3]]]},
                    },
                ],
            }), encoding="utf-8")

            def _fake_download(url: str, target: Path) -> None:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("<svg xmlns='http://www.w3.org/2000/svg' width='60' height='45'></svg>", encoding="utf-8")

            def _fake_rasterize(svg_path: Path) -> Path:
                png = svg_path.with_suffix(".png")
                Image.new("RGBA", (60, 45), (20, 90, 160, 255)).save(png)
                return png

            tl = {
                "scene": {"map_layer": {"boundary_dataset": "assets/natural_earth/ne_10m_admin_0_countries.geojson", "countries": []}},
                "shots": [{
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 180,
                    "voice": "Singapore và Malaysia kiểm soát eo biển Malacca.",
                    "visual": "Khoanh vùng Singapore và Malaysia trên bản đồ.",
                    "motion_rule": "border_trace",
                }],
            }
            with patch("engine.script_country_flags._download", side_effect=_fake_download), \
                 patch("engine.script_country_flags._rasterize", side_effect=_fake_rasterize):
                out_layer = apply_script_country_flags(ep, tl["scene"]["map_layer"], tl["shots"])
            countries = out_layer["countries"]
            self.assertTrue(countries)
            for item in countries:
                self.assertEqual(item.get("flag_render_mode"), "territory_texture")
                self.assertGreaterEqual(float(item.get("flag_territory_alpha", 0.0)), 0.45)
                self.assertLessEqual(float(item.get("flag_territory_alpha", 1.0)), 0.65)
                self.assertTrue(item.get("show_polygon_flag_texture", False))
                self.assertTrue(item.get("show_round_flag_badge", False))
                self.assertTrue(item.get("persist_after_reveal", False))

            qa_blanket = evaluate_artistic_and_semantic_qa(
                {
                    "fps": 60,
                    "scene": {
                        "map_layer": {
                            "countries": [{
                                "iso_a3": "RUS",
                                "flag_render_mode": "territory_texture",
                                "flag_territory_alpha": 0.75,
                                "reveal_shot": "SHOT_04",
                            }],
                        },
                    },
                    "shots": [],
                },
                {"shots": []},
                ep,
                {"overlay_profile": {"editorial_mode": "v19_cinematic"}},
            )
            self.assertFalse(qa_blanket["gates"]["FLAG_RESTRAINT"])
            self.assertEqual(qa_blanket["artistic_status"], "REVISE")

    def test_all_v19_primitives_render_inside_safe_zone_at_540p_720p_1080p(self):
        from engine.editorial_overlays_v18 import (
            documentary_photo_callout,
            editorial_stat_hero,
            ocean_depth_profile,
            orbital_altitude_diagram,
            river_confluence_diagram,
            strait_width_caliper,
        )
        from engine.overlay_engine import OVERLAYS

        for key in (
            "editorial_stat_hero",
            "ocean_depth_profile",
            "orbital_altitude_diagram",
            "strait_width_caliper",
            "river_confluence_diagram",
        ):
            self.assertIn(key, OVERLAYS)

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            img_path = ep / "assets" / "sample.jpg"
            img_path.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (640, 420), (35, 95, 145)).save(img_path)

            configs = [
                ("editorial_stat_hero", lambda c: editorial_stat_hero(
                    c, {"value_text": "2.688 KM", "subtitle": "XA MỌI LỤC ĐỊA", "top": 0.18, "_lifetime_t": 0.5}, 1.0, 1.0
                )),
                ("ocean_depth_profile", lambda c: ocean_depth_profile(
                    c, {"title": "MẶT CẮT ĐỘ SÂU", "depth_label": "4.000 M", "top": 0.37, "_lifetime_t": 0.6}, 1.0, 1.0
                )),
                ("orbital_altitude_diagram", lambda c: orbital_altitude_diagram(
                    c, {"altitude_label": "ISS: ~400 KM", "distance_label": "ĐẤT LIỀN: 2.688 KM", "top": 0.37, "_lifetime_t": 0.6}, 1.0, 1.0
                )),
                ("strait_width_caliper", lambda c: strait_width_caliper(
                    c, {"width_label": "PHILLIP CHANNEL · 2,8 KM", "top": 0.38, "_lifetime_t": 0.6}, 1.0, 1.0
                )),
                ("river_confluence_diagram", lambda c: river_confluence_diagram(
                    c, {"title": "HỢP LƯU NILE", "top": 0.37, "_lifetime_t": 0.6}, 1.0, 1.0
                )),
                ("documentary_photo_callout", lambda c: documentary_photo_callout(
                    c, ep, {
                        "path": "assets/sample.jpg",
                        "compose_style": "editorial_masked",
                        "asset_role": "illustrative_image",
                        "needs_illustrative_label": True,
                        "credit": "Wikimedia Commons · CC0",
                        "x": 0.21, "y": 0.40, "width": 0.58, "box_height": 0.25, "aspect": 0.58,
                        "_lifetime_t": 0.6,
                    }, 1.0, 1.0,
                )),
            ]

            for w, h in ((270, 480), (540, 960), (720, 1280), (1080, 1920)):
                for name, renderer in configs:
                    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    renderer(canvas)
                    alpha_arr = np.asarray(canvas)[..., 3]
                    self.assertGreater(int((alpha_arr > 0).sum()), 250, f"{name} drew blank at {w}x{h}")
                    ys, xs = np.nonzero(alpha_arr > 2)
                    self.assertGreaterEqual(int(xs.min()), round(w * 0.10) - 2, f"{name} left bleed at {w}x{h}")
                    self.assertLessEqual(int(xs.max()), round(w * 0.90) + 2, f"{name} right bleed at {w}x{h}")
                    self.assertGreaterEqual(int(ys.min()), round(h * 0.15) - 2, f"{name} top bleed at {w}x{h}")
                    self.assertLessEqual(int(ys.max()), round(h * 0.80) + 2, f"{name} bottom bleed at {w}x{h}")

    def test_semantic_qa_gates_reject_drift_globe_pullout_and_elnino_misuse_and_hold_listening_gate(self):
        from engine.art_direction_v19 import evaluate_artistic_and_semantic_qa

        preset = {"overlay_profile": {"editorial_mode": "v19_cinematic"}}
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            rep_dir = ep / "reports"
            rep_dir.mkdir(parents=True, exist_ok=True)
            (rep_dir / "audio_stems_report.json").write_text(
                json.dumps({
                    "vo_rms_dbfs": -16.0,
                    "sfx_rms_dbfs": -29.5,
                    "sfx_to_vo_rms_db": -13.5,
                    "listening_status": "AUDIO_LISTENING_PENDING",
                }),
                encoding="utf-8",
            )

            # Negative 1: Point Nemo drifts to Russia + injects unresearched meme + dashboard widget.
            bad_nemo = {
                "fps": 60,
                "scene": {
                    "map_layer": {
                        "shots": {
                            "SHOT_02": {"framing": {"lon_min": 30.0, "lon_max": 50.0, "lat_min": 50.0, "lat_max": 60.0}},
                        }
                    }
                },
                "shots": [{
                    "id": "SHOT_02", "start_frame": 0, "end_frame": 300,
                    "voice": "Điểm Nemo nằm giữa Nam Thái Bình Dương cách xa đất liền.",
                    "visual": "Quay khu vực Point Nemo.",
                    "overlays": [
                        {"type": "radial_stat_gauge", "text": "400 KM", "origin": "preset_injection"},
                        {"type": "meme_asset", "caption": "random meme", "origin": "preset_injection"},
                    ],
                }],
            }
            res_nemo = evaluate_artistic_and_semantic_qa(bad_nemo, {"shots": []}, ep, preset)
            self.assertFalse(res_nemo["gates"]["SEMANTIC_GEOGRAPHIC_ALIGNMENT"])
            self.assertFalse(res_nemo["gates"]["DASHBOARD_CLUTTER"])
            self.assertFalse(res_nemo["gates"]["NO_UNRESEARCHED_MEMES"])
            self.assertEqual(res_nemo["artistic_status"], "REVISE")

            # Negative 2: Malacca narrow strait pulls back to globe span > 22 deg.
            bad_malacca = {
                "fps": 60,
                "scene": {
                    "map_layer": {
                        "shots": {
                            "SHOT_02": {"framing": {"lon_min": 80.0, "lon_max": 125.0, "lat_min": -8.0, "lat_max": 16.0}},
                        }
                    }
                },
                "shots": [{
                    "id": "SHOT_02", "start_frame": 0, "end_frame": 300,
                    "voice": "Eo biển hẹp Phillip Channel chỉ rộng 2,8 km!",
                    "visual": "Zoom cận eo biển Singapore.",
                    "overlays": [{"type": "strait_width_caliper", "width_label": "2,8 KM", "origin": "v19_scientific_diagram"}],
                }],
            }
            res_malacca = evaluate_artistic_and_semantic_qa(bad_malacca, {"shots": []}, ep, preset)
            self.assertFalse(res_malacca["gates"]["SEMANTIC_GEOGRAPHIC_ALIGNMENT"])

            # Negative 3: Nile uses El Niño scientific_flow_field.
            bad_nile = {
                "fps": 60,
                "scene": {
                    "map_layer": {
                        "shots": {
                            "SHOT_01": {"framing": {"lon_min": 29.0, "lon_max": 36.0, "lat_min": 13.0, "lat_max": 18.0}},
                        }
                    }
                },
                "shots": [{
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                    "voice": "Hai nhánh sông Nile hợp lưu tại Khartoum.",
                    "visual": "Vệ tinh sông Nile.",
                    "overlays": [{"type": "scientific_flow_field", "mode": "el_nino", "origin": "v19_scientific_diagram"}],
                }],
            }
            res_nile = evaluate_artistic_and_semantic_qa(bad_nile, {"shots": []}, ep, preset)
            self.assertFalse(res_nile["gates"]["SCIENTIFIC_MECHANISM_MATCH"])

            # Positive: Clean V19 Nile timeline passes artistic gates, stays PENDING_LISTENING_REVIEW until heard.
            clean_nile = {
                "fps": 60,
                "scene": {
                    "map_layer": {
                        "countries": [{"iso_a3": "EGY", "flag_render_mode": "subtle_outline", "flag_territory_alpha": 0.16}],
                        "shots": {
                            "SHOT_01": {"framing": {"lon_min": 29.0, "lon_max": 36.0, "lat_min": 13.0, "lat_max": 18.0}},
                        },
                    }
                },
                "shots": [{
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                    "voice": "Hai nhánh sông Nile hợp lưu tại Khartoum.",
                    "visual": "Vệ tinh sông Nile.",
                    "overlays": [
                        {"type": "kinetic_headline", "text": "HỢP LƯU KHARTOUM", "origin": "v19_editorial_headline"},
                        {"type": "river_confluence_diagram", "title": "HỢP LƯU NILE TRẮNG & NILE XANH", "origin": "v19_scientific_diagram"},
                    ],
                }],
            }
            res_clean = evaluate_artistic_and_semantic_qa(clean_nile, {"shots": []}, ep, preset)
            self.assertEqual(res_clean["artistic_status"], "PASS")
            self.assertEqual(res_clean["publication_status"], "PENDING_LISTENING_REVIEW")
            self.assertEqual(res_clean["listening_status"], "AUDIO_LISTENING_PENDING")

            # Non-approved, malformed, or empty listening_status must NEVER promote to PRODUCTION_RELEASE.
            for rejected_status in ("LISTENING_REJECTED", "REJECTED", "FAILED", "REVISE"):
                (rep_dir / "audio_stems_report.json").write_text(
                    json.dumps({
                        "vo_rms_dbfs": -16.0,
                        "sfx_rms_dbfs": -29.5,
                        "sfx_to_vo_rms_db": -13.5,
                        "listening_status": rejected_status,
                    }),
                    encoding="utf-8",
                )
                res_rej = evaluate_artistic_and_semantic_qa(clean_nile, {"shots": []}, ep, preset)
                self.assertEqual(res_rej["publication_status"], "REVISE", f"{rejected_status} must force REVISE")

            for unknown_status in ("", "RANDOM_VALUE", "PENDING"):
                (rep_dir / "audio_stems_report.json").write_text(
                    json.dumps({
                        "vo_rms_dbfs": -16.0,
                        "sfx_rms_dbfs": -29.5,
                        "sfx_to_vo_rms_db": -13.5,
                        "listening_status": unknown_status,
                    }),
                    encoding="utf-8",
                )
                res_unk = evaluate_artistic_and_semantic_qa(clean_nile, {"shots": []}, ep, preset)
                self.assertEqual(res_unk["publication_status"], "PENDING_LISTENING_REVIEW", f"{unknown_status!r} leaked approval")

            # Only explicit human sign-off LISTENING_APPROVED promotes publication_status -> PRODUCTION_RELEASE.
            (rep_dir / "audio_stems_report.json").write_text(
                json.dumps({
                    "vo_rms_dbfs": -16.0,
                    "sfx_rms_dbfs": -29.5,
                    "sfx_to_vo_rms_db": -13.5,
                    "listening_status": "LISTENING_APPROVED",
                }),
                encoding="utf-8",
            )
            res_rel = evaluate_artistic_and_semantic_qa(clean_nile, {"shots": []}, ep, preset)
            self.assertEqual(res_rel["publication_status"], "PRODUCTION_RELEASE")

            # PHOTO_COMPOSITING negative vs positive: reject unmasked box, pass bright-sky radial editorial_masked photo.
            sky_ship_path = ep / "assets" / "sky_ship.jpg"
            sky_ship_path.parent.mkdir(parents=True, exist_ok=True)
            arr_sky = np.zeros((420, 640, 3), dtype=np.uint8)
            arr_sky[:210, :, :] = [235, 240, 242]   # bright overcast white-gray sky
            arr_sky[210:, :, :] = [18, 48, 86]      # darker ship hull / ocean below
            Image.fromarray(arr_sky).save(sky_ship_path)

            unmasked_tl = {
                "fps": 60,
                "scene": {"map_layer": {"shots": {}}},
                "shots": [{
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                    "voice": "Tàu chở hàng qua eo biển Singapore.",
                    "visual": "Tàu container.",
                    "overlays": [{
                        "type": "documentary_photo_callout",
                        "path": "assets/sky_ship.jpg",
                        "caption": "Container Ship",
                        "asset_role": "exact_location_evidence",
                        "x": 0.12, "y": 0.36, "width": 0.76, "box_height": 0.34, "aspect": 0.58,
                    }],
                }],
            }
            res_box = evaluate_artistic_and_semantic_qa(unmasked_tl, {"shots": []}, ep, preset)
            self.assertFalse(res_box["gates"]["PHOTO_COMPOSITING"])
            self.assertEqual(res_box["artistic_status"], "REVISE")

            masked_tl = json.loads(json.dumps(unmasked_tl))
            masked_tl["shots"][0]["overlays"][0]["compose_style"] = "editorial_masked"
            res_masked = evaluate_artistic_and_semantic_qa(masked_tl, {"shots": []}, ep, preset)
            self.assertTrue(res_masked["gates"]["PHOTO_COMPOSITING"], res_masked.get("defects"))
            self.assertEqual(res_masked["artistic_status"], "PASS")

            # Negative PHOTO_COMPOSITING 2: fail closed on missing photo path.
            missing_tl = json.loads(json.dumps(masked_tl))
            missing_tl["shots"][0]["overlays"][0]["path"] = "assets/does_not_exist.jpg"
            res_missing = evaluate_artistic_and_semantic_qa(missing_tl, {"shots": []}, ep, preset)
            self.assertFalse(res_missing["gates"]["PHOTO_COMPOSITING"])
            self.assertEqual(res_missing["artistic_status"], "REVISE")

            # Negative PHOTO_COMPOSITING 3: editorial_masked output with bright unblended sky corners fails threshold gate.
            from unittest.mock import patch
            from PIL import ImageDraw

            def _leaky_white_box(canvas, _folder, _ov, _t, _alpha):
                ImageDraw.Draw(canvas, "RGBA").rectangle((20, 150, 250, 320), fill=(240, 244, 248, 255))

            with patch("engine.editorial_overlays_v18.documentary_photo_callout", side_effect=_leaky_white_box):
                res_leaky = evaluate_artistic_and_semantic_qa(masked_tl, {"shots": []}, ep, preset)
            self.assertFalse(res_leaky["gates"]["PHOTO_COMPOSITING"])
            self.assertEqual(res_leaky["artistic_status"], "REVISE")

    def test_vietnamese_compound_number_parsing_and_intact_key_phrases(self):
        from engine.art_direction_v19 import deduplicate_shot_overlays, extract_fact_numbers
        from engine.editorial_copy import extract_key_phrases, extract_vietnamese_stat
        from engine.editorial_policy import load_preset
        import build_episode

        self.assertEqual(
            extract_vietnamese_stat("cách bờ hai nghìn sáu trăm tám mươi tám kilômét"),
            "2.688 KM",
        )
        self.assertEqual(
            extract_vietnamese_stat("dài sáu nghìn sáu trăm năm mươi kilômét"),
            "6.650 KM",
        )
        self.assertEqual(extract_fact_numbers("Ba mươi phần trăm"), {"30%"})
        dedup_pct = deduplicate_shot_overlays([
            {"type": "editorial_stat_hero", "value_text": "30% THƯƠNG MẠI", "subtitle": "ĐÔNG NAM Á"},
            {"type": "kinetic_headline", "text": "BA MƯƠI PHẦN TRĂM"},
        ])
        self.assertEqual([ov["type"] for ov in dedup_pct], ["editorial_stat_hero"])

        for sample in (
            "Người gần bạn nhất là phi hành gia trên trạm ISS bay ngang quỹ đạo bốn trăm kilômét.",
            "Còn ngay dưới đáy biển sâu bốn nghìn mét là nghĩa địa tàu vũ trụ cô độc nhất Trái Đất.",
        ):
            phrases = extract_key_phrases(sample)
            for p in phrases:
                self.assertFalse(p.casefold().startswith(("đạo ", "trụ ")), f"Truncated compound leaked: {p!r}")
                self.assertNotEqual(p.casefold().split()[-1], "bốn", f"Dangling number in phrase: {p!r}")

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            tl = {
                "episode_id": "EP_MALACCA_TRIGGER",
                "width": 1080, "height": 1920, "fps": 60, "total_frames": 600,
                "scene": {"map_layer": {}},
                "shots": [
                    {
                        "id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                        "voice": "Hơn ba mươi phần trăm thương mại biển đi qua eo biển Malacca.",
                        "visual": "Bản đồ Đông Nam Á.", "popup": "30% THƯƠNG MẠI BIỂN",
                        "overlays": [], "sfx": [],
                    },
                    {
                        "id": "SHOT_02", "start_frame": 300, "end_frame": 600,
                        "voice": "Tại Phillip Channel gần Singapore, luồng biển bị siết hẹp chỉ còn 2,8 km.",
                        "visual": "Cận cảnh kênh hẹp.", "popup": "PHILLIP CHANNEL 2,8 KM",
                        "overlays": [], "sfx": [],
                    },
                ],
            }
            out = build_episode.apply_preset_to_timeline(tl, load_preset("vebay_master"), ep)
            self.assertNotIn("strait_width_caliper", {o["type"] for o in out["shots"][0]["overlays"]})
            self.assertIn("strait_width_caliper", {o["type"] for o in out["shots"][1]["overlays"]})

    def test_apply_preset_clears_dropped_shot_sfx_cues_on_12_shot_budget(self):
        import wave
        import build_episode
        from engine.editorial_policy import load_preset

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            audio_dir = ep / "audio"
            audio_dir.mkdir(parents=True, exist_ok=True)
            shots = []
            for idx in range(1, 16):
                sid = f"SHOT_{idx:02d}"
                wav_path = audio_dir / f"{sid}.wav"
                with wave.open(str(wav_path), "wb") as w_out:
                    w_out.setnchannels(1)
                    w_out.setsampwidth(2)
                    w_out.setframerate(48_000)
                    w_out.writeframes(b"\0\0" * 4800)
                shots.append({
                    "id": sid,
                    "start_frame": (idx - 1) * 120,
                    "end_frame": idx * 120,
                    "voice": f"Giai đoạn {idx} vùng nứt gãy Đông Phi mở rộng.",
                    "visual": "Bản đồ địa lý Đông Phi 3D.",
                    "popup": f"MỐC {10 + idx} KM",
                    "scene_type": "map_studio_stage",
                    "characters": [],
                    "overlays": [],
                    "sfx": ["ship_wake", "pop"],
                })
            tl = {
                "episode_id": "EP_SFX_BUDGET_15",
                "format": "9:16",
                "width": 1080,
                "height": 1920,
                "fps": 60,
                "total_frames": 15 * 120,
                "scene": {"map_layer": {}},
                "shots": shots,
            }
            styled = build_episode.apply_preset_to_timeline(tl, load_preset("vebay_master"), ep)
            cleared_shots = [sh["id"] for sh in styled["shots"] if sh["sfx"] == []]
            self.assertTrue(cleared_shots, "Expected budget/min-gap filter to drop SFX completely on dense shots")
            for sh in styled["shots"]:
                self.assertNotIn("ship_wake", sh["sfx"])
                self.assertNotIn("pop", sh["sfx"])
            report = build_episode.audit(ep, styled)
            for row in report["rows"]:
                self.assertTrue(all(row["sfx"].values()), f"Unmaterialized SFX leaked in {row['shot']}: {row['sfx']}")

    def test_v20_voice_haidang_camera_choreography_stereo_lufs_and_mask_wipe(self):
        from PIL import Image
        import numpy as np
        from engine.art_direction_v19 import evaluate_artistic_and_semantic_qa
        from engine.editorial_engine import transition_frame
        from engine.editorial_overlays_v18 import (
            _format_countup_stat,
            _sample_quad_bezier,
            ocean_depth_profile,
            orbital_altitude_diagram,
            river_confluence_diagram,
            strait_width_caliper,
        )
        from engine.editorial_policy import load_preset

        preset = load_preset("vebay_master")
        self.assertEqual(preset["voice"]["enforce_voice_id"], "Phất Bậy")

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            audio_dir = ep / "audio"
            rep_dir = ep / "reports"
            audio_dir.mkdir(parents=True, exist_ok=True)
            rep_dir.mkdir(parents=True, exist_ok=True)
            (rep_dir / "audio_stems_report.json").write_text(
                json.dumps({
                    "vo_rms_dbfs": -16.0,
                    "sfx_rms_dbfs": -29.0,
                    "sfx_to_vo_rms_db": -13.0,
                    "listening_status": "AUDIO_LISTENING_PENDING",
                }),
                encoding="utf-8",
            )
            # Negative: non-Hải Đăng voice MUST fail VOICE_IDENTITY_HAIDANG.
            (audio_dir / "voice_config.json").write_text(
                json.dumps({"provider": "vieneu", "mode": "v3turbo", "voice_id": "Thiện Minh"}, ensure_ascii=False),
                encoding="utf-8",
            )
            (audio_dir / "tts_manifest.json").write_text(
                json.dumps({"shots": [{"shot_id": "SHOT_01", "provider": "vieneu", "voice_id": "Thiện Minh"}]}, ensure_ascii=False),
                encoding="utf-8",
            )
            bad_cam_tl = {
                "fps": 60,
                "scene": {
                    "map_layer": {
                        "shots": {
                            "SHOT_01": {"framing_end": {"lon_min": 96.0, "lon_max": 106.0, "lat_min": -3.0, "lat_max": 7.0}},
                            "SHOT_02": {"framing_end": {"lon_min": 88.0, "lon_max": 112.0, "lat_min": -10.0, "lat_max": 14.0}},
                        }
                    }
                },
                "shots": [
                    {"id": "SHOT_01", "start_frame": 0, "end_frame": 180, "voice": "Hành lang Malacca.", "overlays": []},
                    {"id": "SHOT_02", "start_frame": 180, "end_frame": 360, "camera_rule": "close_push", "voice": "Eo biển hẹp Phillip Channel.", "overlays": []},
                ],
            }
            res_bad = evaluate_artistic_and_semantic_qa(
                bad_cam_tl, {"shots": []}, ep, preset,
                media_metrics={"audio_channels": 1, "lufs_ok": False, "integrated_lufs": -15.8},
            )
            self.assertFalse(res_bad["gates"]["VOICE_IDENTITY_HAIDANG"])
            self.assertFalse(res_bad["gates"]["CAMERA_CHOREOGRAPHY"])
            self.assertFalse(res_bad["gates"]["AUDIO_BALANCE"])
            self.assertEqual(res_bad["artistic_status"], "REVISE")

            # Positive: Hải Đăng + tighter SHOT_02 + stereo 2ch + compliant LUFS -> 10/10 PASS.
            (audio_dir / "voice_config.json").write_text(
                json.dumps({"provider": "vieneu", "mode": "v3turbo", "voice_id": "Hải Đăng"}, ensure_ascii=False),
                encoding="utf-8",
            )
            (audio_dir / "tts_manifest.json").write_text(
                json.dumps({
                    "shots": [
                        {"shot_id": "SHOT_01", "provider": "vieneu", "voice_id": "Hải Đăng"},
                        {"shot_id": "SHOT_02", "provider": "vieneu", "voice_id": "Hải Đăng"},
                    ]
                }, ensure_ascii=False),
                encoding="utf-8",
            )
            good_tl = json.loads(json.dumps(bad_cam_tl))
            good_tl["scene"]["map_layer"]["shots"]["SHOT_01"]["framing_end"] = {"lon_min": 94.0, "lon_max": 110.0, "lat_min": -6.5, "lat_max": 12.5}
            good_tl["scene"]["map_layer"]["shots"]["SHOT_02"]["framing_end"] = {"lon_min": 100.3, "lon_max": 107.3, "lat_min": -3.2, "lat_max": 5.8}
            res_ok = evaluate_artistic_and_semantic_qa(
                good_tl, {"shots": []}, ep, preset,
                media_metrics={"audio_channels": 2, "lufs_ok": True, "integrated_lufs": -13.9, "true_peak_ok": True},
            )
            self.assertEqual(res_ok["artistic_status"], "PASS", res_ok.get("defects"))
            self.assertEqual(res_ok["publication_status"], "PENDING_LISTENING_REVIEW")

        # Count-up, Bézier, frosted cutaways & clean mask_wipe (no solid pure-white vertical bar).
        self.assertEqual(_format_countup_stat("2.688 KM", 0.5), "1.344 KM")
        self.assertEqual(_format_countup_stat("2,8 KM", 0.5), "1,4 KM")
        self.assertEqual(len(_sample_quad_bezier((0, 0), (10, 5), (20, 0), steps=12)), 13)

        canvas = Image.new("RGBA", (270, 480), (14, 42, 74, 255))
        for fn, ov in (
            (ocean_depth_profile, {"depth_label": "4.000 M", "subtitle": "NGHĨA ĐỊA TÀU VŨ TRỤ"}),
            (orbital_altitude_diagram, {"altitude_label": "ISS ~400 KM", "distance_label": "ĐẤT LIỀN 2.688 KM"}),
            (strait_width_caliper, {"width_label": "PHILLIP CHANNEL · 2,8 KM"}),
            (river_confluence_diagram, {"title": "HỢP LƯU KHARTOUM"}),
        ):
            frame = canvas.copy()
            fn(frame, ov, 0.85, 1.0)
            self.assertFalse(np.array_equal(np.asarray(frame), np.asarray(canvas)))

        left_im = Image.new("RGB", (270, 480), (16, 48, 86))
        right_im = Image.new("RGB", (270, 480), (96, 62, 34))
        wiped = np.asarray(transition_frame(left_im, right_im, "mask_wipe", 0.5))
        # Center wipe edge must not exceed max intensity of an optical glow (never pure 245..255 white stripe).
        self.assertLess(int(wiped[:, 133:138, :].mean()), 150)

    def test_v20_polish_no_truncated_vn_quantifiers_and_no_redundant_map_tape(self):
        import build_episode
        from engine.editorial_copy import compact_phrase, extract_key_phrases
        from engine.editorial_policy import load_preset

        self.assertNotIn("PHẦN", compact_phrase("Hơn ba mươi phần trăm thương mại đường biển", 3, 24).upper())
        self.assertEqual(compact_phrase("Hơn ba mươi phần trăm thương mại đường biển", 4, 24).lower(), "ba mươi phần trăm")
        nile_phrases = extract_key_phrases(
            "Dải xanh dài sáu nghìn sáu trăm năm mươi kilômét giữa sa mạc Sahara.",
            max_words=4, max_chars=24,
        )
        for p in nile_phrases:
            self.assertNotIn("SÁU", p.upper())
        for p in extract_key_phrases("Vệ tinh bay 28.000 km/h quanh quỹ đạo Trái Đất ở độ cao 400 km."):
            self.assertFalse(p.startswith("000"), f"Split thousands separator in phrase: {p!r}")

        from engine.visual_asset_matcher import _photo_title_is_off_topic
        self.assertTrue(_photo_title_is_off_topic("File:ISS035-E-007148 Nile - Sinai - Wide Angle View.jpg", "dong chay song nile chiem chau tho ai cap"))
        self.assertFalse(_photo_title_is_off_topic("File:ISS035-E-007148 Nile - Earth View.jpg", "tram vu tru iss bay ngang quy dao"))

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            tl = {
                "episode_id": "EP_MAP_TAPE_GUARD",
                "width": 1080, "height": 1920, "fps": 60, "total_frames": 300,
                "scene": {
                    "map_layer": {
                        "markers": [{"id": "NEMO", "label": "Điểm Nemo", "lon": -123.39, "lat": -48.88, "reveal_shot": "SHOT_01"}],
                    }
                },
                "shots": [{
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                    "voice": "Giữa Thái Bình Dương có một tọa độ cách đất liền gần nhất 2.688 kilômét.",
                    "visual": "Quả địa cầu xoay vào Điểm Nemo.",
                    "popup": "CÁCH BỜ 2.688 KM",
                    "overlays": [], "sfx": ["whoosh"],
                }],
            }
            styled = build_episode.apply_preset_to_timeline(tl, load_preset("vebay_master"), ep)
            self.assertNotIn("map_tape_label", {o["type"] for o in styled["shots"][0]["overlays"]})
            plan = json.loads((ep / "reports" / "benchmarks" / "vebay_master" / "shot_edit_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["status"], "PASS")
            self.assertLessEqual(plan["shots"][0]["max_event_gap_seconds"], 3.8)


if __name__ == "__main__":
    unittest.main()
