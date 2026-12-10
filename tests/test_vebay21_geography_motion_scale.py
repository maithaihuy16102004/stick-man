"""Positive and negative QA regression tests for VEBAY 21.0 (Path Fidelity, Geolocation, Scale, Payoff, Track B Codex QA)."""
from __future__ import annotations

import hashlib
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

RIVERS_SRC = ROOT / "library" / "maps" / "natural_earth" / "ne_10m_rivers_lake_centerlines.geojson"
COUNTRIES_SRC = ROOT / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
DISPUTED_SRC = ROOT / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_disputed_areas.geojson"


class Vebay21GeographyMotionScaleTests(unittest.TestCase):
    def test_river_path_fidelity_gate_rejects_shortcut_and_accepts_natural_earth(self):
        from engine.geographic_integrity import audit_geographic_integrity
        from engine.hydrography_paths import extract_stitched_river_centerline

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            ne_dir = ep / "assets" / "natural_earth"
            ne_dir.mkdir(parents=True, exist_ok=True)
            b_bytes = COUNTRIES_SRC.read_bytes()
            r_bytes = RIVERS_SRC.read_bytes()
            d_bytes = DISPUTED_SRC.read_bytes()
            (ne_dir / COUNTRIES_SRC.name).write_bytes(b_bytes)
            (ne_dir / RIVERS_SRC.name).write_bytes(r_bytes)
            (ne_dir / DISPUTED_SRC.name).write_bytes(d_bytes)

            true_nile = extract_stitched_river_centerline(
                RIVERS_SRC,
                ["Nile", "Rosetta Branch"],
                start_point=(32.490, 15.635),
                end_point=(30.399, 31.443),
                simplify_deg=0.012,
            )
            base_tl = {
                "scene": {
                    "map_layer": {
                        "boundary_dataset": f"assets/natural_earth/{COUNTRIES_SRC.name}",
                        "boundary_provenance": {
                            "source_url": "https://www.naturalearthdata.com/",
                            "license": "Public domain",
                            "sha256": hashlib.sha256(b_bytes).hexdigest(),
                        },
                        "disputed_areas_dataset": f"assets/natural_earth/{DISPUTED_SRC.name}",
                        "disputed_areas_provenance": {
                            "source_url": "https://www.naturalearthdata.com/",
                            "license": "Public domain",
                            "sha256": hashlib.sha256(d_bytes).hexdigest(),
                        },
                        "rivers_dataset": f"assets/natural_earth/{RIVERS_SRC.name}",
                        "routes": [{
                            "id": "NILE_MAIN_NORTH",
                            "type": "river",
                            "smooth": False,
                            "fact_status": "verified",
                            "source_url": "https://www.naturalearthdata.com/",
                            "river_names": ["Nile", "Rosetta Branch"],
                            "points": true_nile,
                        }],
                    }
                }
            }
            rep_ok = audit_geographic_integrity(ep, base_tl)
            self.assertEqual(rep_ok["status"], "PASS")
            self.assertLessEqual(rep_ok["river_path_fidelity"]["NILE_MAIN_NORTH"]["max_deviation_km"], 3.0)

            # Negative: coarse straight shortcut cutting across Sahara desert (> 50 km error) MUST fail.
            bad_tl = json.loads(json.dumps(base_tl))
            bad_tl["scene"]["map_layer"]["routes"][0]["points"] = [
                [32.49, 15.635], [31.20, 23.00], [30.40, 31.44]
            ]
            with self.assertRaises(ValueError) as ctx:
                audit_geographic_integrity(ep, bad_tl)
            self.assertIn("deviates", str(ctx.exception))

            # Negative: smooth=True on river route MUST fail.
            smooth_tl = json.loads(json.dumps(base_tl))
            smooth_tl["scene"]["map_layer"]["routes"][0]["smooth"] = True
            with self.assertRaises(ValueError) as ctx2:
                audit_geographic_integrity(ep, smooth_tl)
            self.assertIn("Chaikin", str(ctx2.exception))

    def test_malacca_smoothed_shipping_lane_passes_post_chaikin_sea_clearance(self):
        from engine.geographic_integrity import audit_geographic_integrity

        malacca_data = json.loads(
            (ROOT / "episodes" / "EP_V19_PREVIEW_B_MALACCA" / "map_data.json").read_text(encoding="utf-8")
        )
        route = next(r for r in malacca_data["layers"]["routes"] if r["id"] == "MALACCA_SHIPPING_LANE")
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            ne_dir = ep / "assets" / "natural_earth"
            ne_dir.mkdir(parents=True, exist_ok=True)
            b_bytes = COUNTRIES_SRC.read_bytes()
            d_bytes = DISPUTED_SRC.read_bytes()
            (ne_dir / COUNTRIES_SRC.name).write_bytes(b_bytes)
            (ne_dir / DISPUTED_SRC.name).write_bytes(d_bytes)
            tl = {
                "scene": {
                    "map_layer": {
                        "boundary_dataset": f"assets/natural_earth/{COUNTRIES_SRC.name}",
                        "boundary_provenance": {
                            "source_url": "https://www.naturalearthdata.com/",
                            "license": "Public domain",
                            "sha256": hashlib.sha256(b_bytes).hexdigest(),
                        },
                        "disputed_areas_dataset": f"assets/natural_earth/{DISPUTED_SRC.name}",
                        "disputed_areas_provenance": {
                            "source_url": "https://www.naturalearthdata.com/",
                            "license": "Public domain",
                            "sha256": hashlib.sha256(d_bytes).hexdigest(),
                        },
                        "routes": [route],
                    }
                }
            }
            rep = audit_geographic_integrity(ep, tl)
            self.assertEqual(rep["status"], "PASS")
            self.assertEqual(rep["checks"]["shipping_routes_checked"], 1)

    def test_photo_geolocation_rejects_fabricated_pin_and_planet_labs_map_on_map(self):
        from engine.art_direction_v19 import evaluate_artistic_and_semantic_qa
        from engine.editorial_policy import load_preset
        from engine.visual_asset_matcher import _photo_title_is_off_topic, _resolve_photo_geolocation

        self.assertTrue(
            _photo_title_is_off_topic("File:Nile River Valley, Egypt by Planet Labs.jpg Planet Labs", "song nile")
        )
        cls_reg, lon_r, lat_r = _resolve_photo_geolocation(
            {"title": "File:Felucca boats on the Nile in Egypt.jpg"},
            {"id": "SHOT_03", "voice": "Dòng chảy sông Nile ở Ai Cập.", "visual": "Sông Nile"},
            {"countries": []},
        )
        self.assertEqual(cls_reg, "REGIONAL_DOCUMENTARY_EVIDENCE")
        self.assertIsNone(lon_r)
        self.assertIsNone(lat_r)

        cls_ex, lon_e, lat_e = _resolve_photo_geolocation(
            {"title": "File:Cairo Nile.jpg", "capture_lon": 31.23, "capture_lat": 30.04},
            {"id": "SHOT_03", "voice": "Sông Nile"},
            {"countries": []},
        )
        self.assertEqual(cls_ex, "EXACT_GEOLOCATED_EVIDENCE")
        self.assertAlmostEqual(lon_e, 31.23)

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            p = ep / "assets" / "photo.jpg"
            p.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (640, 420), (24, 62, 102)).save(p)
            tl = {
                "fps": 60,
                "scene": {"map_layer": {"shots": {}}},
                "shots": [{
                    "id": "SHOT_03", "start_frame": 0, "end_frame": 300,
                    "voice": "Sông Nile ở Ai Cập.",
                    "visual": "Dòng sông",
                    "overlays": [{
                        "type": "documentary_photo_callout",
                        "path": "assets/photo.jpg",
                        "compose_style": "editorial_masked",
                        "geolocation_class": "REGIONAL_DOCUMENTARY_EVIDENCE",
                        "pin_x": 0.52,
                        "pin_y": 0.42,
                        "x": 0.16, "y": 0.44, "width": 0.68, "box_height": 0.30, "aspect": 0.54,
                    }],
                }],
            }
            res = evaluate_artistic_and_semantic_qa(tl, {"shots": []}, ep, load_preset("vebay_master"))
            self.assertFalse(res["gates"]["PHOTO_COMPOSITING"])

    def test_linear_scale_mapper_and_final_visual_payoff_and_smooth_transition(self):
        from engine.editorial_engine import transition_frame
        from engine.editorial_overlays_v18 import map_linear_scale, orbital_altitude_diagram
        from engine.overlay_engine import OVERLAYS, compose

        self.assertAlmostEqual(map_linear_scale(330.0, 0.0, 4000.0, 100.0, 300.0), 116.5, places=3)

        # Verify orbital diagram renders without exception with compressed-scale note
        c = Image.new("RGBA", (540, 960), (8, 18, 34, 255))
        orbital_altitude_diagram(
            c,
            {"altitude_label": "ISS: ~400 KM", "distance_label": "ĐẤT LIỀN: 2.688 KM", "top": 0.37, "_lifetime_t": 0.6},
            1.0,
            1.0,
        )
        self.assertGreater(int((np.asarray(c)[..., 3] > 0).sum()), 200)

        # Verify impact_zoom at t=0.49..0.51 cross-blends smoothly instead of hard snapping at 0.5
        a = Image.new("RGB", (180, 320), (20, 40, 80))
        b = Image.new("RGB", (180, 320), (180, 120, 40))
        mid_pre = np.asarray(transition_frame(a, b, "impact_zoom", 0.49)).astype(np.float32)
        mid_post = np.asarray(transition_frame(a, b, "impact_zoom", 0.51)).astype(np.float32)
        raw_snap = float(np.abs(np.asarray(b, dtype=np.float32) - np.asarray(a, dtype=np.float32)).mean())
        self.assertLess(float(np.abs(mid_post - mid_pre).mean()), raw_snap * 0.25)

        # Verify hold + end=1.0 renders non-empty payoff on exact last frame (progress ~ 0.996)
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            bg = Image.new("RGB", (540, 960), (6, 16, 30))
            tl = {
                "width": 540, "height": 960, "fps": 30,
                "scene": {"map_layer": {"asset": "x"}, "character_render_mode": "DISABLED"},
                "shots": [{
                    "id": "SHOT_03", "start_frame": 0, "end_frame": 300,
                    "scene_type": "map_studio_stage",
                    "overlays": [{
                        "type": "editorial_stat_hero",
                        "value_text": "4.000 M",
                        "subtitle": "NGHĨA ĐỊA TÀU VŨ TRỤ",
                        "top": 0.155,
                        "delay": 0.05,
                        "end": 1.0,
                        "transition_out": "hold",
                    }],
                }],
            }
            out_last = compose(bg, tl, ep, {}, [0.2] * 300, 299, {"geographic_base_ready": True})
            diff_last = float(np.abs(np.asarray(out_last, dtype=np.float32) - np.asarray(bg, dtype=np.float32)).mean())
            self.assertGreater(diff_last, 2.0, "Final frame dropped closing visual payoff onto bare background")

    def test_track_b_codex_qa_fixes_cache_infer_and_mono_gate(self):
        from unittest.mock import patch
        from engine.art_direction_v19 import evaluate_artistic_and_semantic_qa
        from engine.cinematic_earth_renderer import build_runtime_config
        from engine.editorial_policy import load_preset
        from engine.vieneu_provider import _infer_accepts_kwarg
        from tools import benchmark_comparator as bc

        def fn_basic(text, voice, apply_watermark=True):
            return text

        def fn_expressive(text, voice, apply_watermark=True, temperature=0.5, silence_p=0.1):
            return text

        self.assertFalse(_infer_accepts_kwarg(fn_basic, "temperature"))
        self.assertTrue(_infer_accepts_kwarg(fn_expressive, "temperature"))
        self.assertTrue(_infer_accepts_kwarg(fn_expressive, "silence_p"))

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            # 1) Cache fingerprint reflects country flag changes
            (ep / "assets" / "nasa").mkdir(parents=True, exist_ok=True)
            (ep / "assets" / "natural_earth").mkdir(parents=True, exist_ok=True)
            (ep / "assets" / "flags").mkdir(parents=True, exist_ok=True)
            img_p = ep / "assets" / "nasa" / "world.jpg"
            Image.new("RGB", (128, 64), (10, 20, 40)).save(img_p)
            b_p = ep / "assets" / "natural_earth" / "countries.geojson"
            m_p = ep / "assets" / "natural_earth" / "mask.geojson"
            geo = json.dumps({"type": "FeatureCollection", "features": []})
            b_p.write_text(geo, encoding="utf-8")
            m_p.write_text(geo, encoding="utf-8")
            flag_p = ep / "assets" / "flags" / "sgp.png"
            Image.new("RGBA", (32, 24), (200, 0, 0, 255)).save(flag_p)
            tl_rt = {
                "width": 540, "height": 960, "fps": 30, "total_frames": 30,
                "scene": {
                    "map_layer": {
                        "globe_asset": "assets/nasa/world.jpg",
                        "boundary_dataset": "assets/natural_earth/countries.geojson",
                        "render_boundary_dataset": "assets/natural_earth/mask.geojson",
                        "render_boundary_sha256": hashlib.sha256(m_p.read_bytes()).hexdigest(),
                        "countries": [{
                            "id": "SGP", "iso_a3": "SGP",
                            "flag_path": "assets/flags/sgp.png",
                        }],
                        "shots": {"SHOT_01": {"projection": "equirectangular"}},
                    }
                },
                "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 30, "motion_rule": "hold"}],
            }
            cfg1 = build_runtime_config(ep, tl_rt)
            Image.new("RGBA", (32, 24), (0, 200, 0, 255)).save(flag_p)
            cfg2 = build_runtime_config(ep, tl_rt)
            self.assertNotEqual(cfg1["input_fingerprints"], cfg2["input_fingerprints"])

            # 2) Missing voice_config.json with existing SHOT_01.wav fails VOICE_IDENTITY_HAIDANG
            audio_dir = ep / "audio"
            audio_dir.mkdir(parents=True, exist_ok=True)
            (audio_dir / "SHOT_01.wav").write_bytes(b"RIFF")
            qa = evaluate_artistic_and_semantic_qa(
                {"fps": 60, "scene": {"map_layer": {}}, "shots": []},
                {"shots": []},
                ep,
                load_preset("vebay_master"),
            )
            self.assertFalse(qa["gates"]["VOICE_IDENTITY_HAIDANG"])

            # 3) Mono & None media_channels fail full audio delivery points
            frames_dir = ep / "frames"
            frames_dir.mkdir(parents=True, exist_ok=True)
            frame_paths = []
            for idx in range(12):
                fp = frames_dir / f"frame_{idx:04d}.png"
                im = Image.new("RGB", (180, 320), (idx * 14 + 8, 22, 48))
                # High-contrast hero region matching layout bounds [0.15, 0.16, 0.85, 0.28]
                from PIL import ImageDraw
                dr = ImageDraw.Draw(im)
                dr.rectangle((26, 50, 154, 90), fill=(4, 9, 18))
                dr.rectangle((45 + (idx % 4), 60, 135, 80), fill=(250, 245, 230))
                im.save(fp)
                frame_paths.append(fp)
            vid_p = ep / "mono.mp4"
            vid_p.write_bytes(b"mp4")
            preset_obj = load_preset("vebay_master")
            rubric_obj = json.loads((ROOT / "benchmark_rubric.json").read_text(encoding="utf-8"))
            plan = {
                "profile": "vebay_master",
                "animation": preset_obj["animation"],
                "transitions": preset_obj["transitions"],
                "sfx_events": [{"cue": "whoosh", "at_seconds": 0.25}],
                "shots": [{
                    "id": "SHOT_01",
                    "phase": "hook",
                    "start_seconds": 0.0,
                    "end_seconds": 3.0,
                    "max_event_gap_seconds": 2.5,
                    "layout": [{"type": "editorial_stat_hero", "bounds": [0.15, 0.16, 0.85, 0.28], "start_seconds": 0.1, "end_seconds": 2.9, "easing": "easeOutCubic"}],
                    "events": [{"type": "hook_open", "at_seconds": 0.25, "source": "hook"}],
                }],
            }
            samples = np.zeros(48000 * 3, dtype=np.float32)
            samples[11000:13000] = 0.2
            with patch.object(bc, "_probe_media", return_value={
                     "duration_seconds": 3.0, "size_bytes": 1_500_000,
                     "width": 1080, "height": 1920, "fps": 60.0,
                     "video_bitrate_mbps": 12.0, "audio_sample_rate": 48000, "audio_channels": 1,
                 }), \
                 patch.object(bc, "_measure_loudness", return_value={"integrated_lufs": -14.0, "true_peak_dbtp": -2.0}), \
                 patch.object(bc, "_decode_audio_mono", return_value=samples), \
                 patch.object(bc, "sample_frames_at_interval", return_value=frame_paths):
                rep_mono = bc.compare_benchmark(
                    vid_p, plan, preset_obj, rubric_obj, frames_dir,
                    cleanup_frames=False,
                    timeline={"fps": 60, "shots": [], "scene": {"map_layer": {}}},
                    episode_folder=ep,
                )
            self.assertLess(rep_mono["pillars"]["av_sync_and_sfx"]["score"], 20.0)

            # 4) Missing audio_channels (None) fails closed instead of passing stereo check
            with patch.object(bc, "_probe_media", return_value={
                     "duration_seconds": 3.0, "size_bytes": 1_500_000,
                     "width": 1080, "height": 1920, "fps": 60.0,
                     "video_bitrate_mbps": 12.0, "audio_sample_rate": 48000, "audio_channels": None,
                 }), \
                 patch.object(bc, "_measure_loudness", return_value={"integrated_lufs": -14.0, "true_peak_dbtp": -2.0}), \
                 patch.object(bc, "_decode_audio_mono", return_value=samples), \
                 patch.object(bc, "sample_frames_at_interval", return_value=frame_paths):
                rep_none = bc.compare_benchmark(
                    vid_p, plan, preset_obj, rubric_obj, frames_dir,
                    cleanup_frames=False,
                    timeline={"fps": 60, "shots": [], "scene": {"map_layer": {}}},
                    episode_folder=ep,
                )
            self.assertLess(rep_none["pillars"]["av_sync_and_sfx"]["score"], 20.0)

            # 5) PENDING_LISTENING_REVIEW never yields benchmark status == PASS even at 100 technical score
            (audio_dir / "voice_config.json").write_text(
                json.dumps({"provider": "vieneu", "mode": "v3turbo", "voice_id": "Hải Đăng"}),
                encoding="utf-8",
            )
            (audio_dir / "tts_manifest.json").write_text(
                json.dumps({
                    "provider": "vieneu",
                    "expressive_version": "v21_haidang_expressive_2",
                    "shots": [{"shot_id": "SHOT_01", "provider": "vieneu", "mode": "v3turbo", "voice_id": "Hải Đăng"}],
                }),
                encoding="utf-8",
            )
            fake_plan_100 = {
                "profile": "vebay_master",
                "animation": preset_obj["animation"],
                "transitions": preset_obj["transitions"],
                "map_visuals": preset_obj["map_visuals"],
                "typography": preset_obj["typography"],
                "sfx_events": [{"cue": "whoosh", "at_seconds": 0.25}],
                "shots": [{
                    "id": "SHOT_01",
                    "phase": "hook",
                    "start_seconds": 0.0,
                    "end_seconds": 3.0,
                    "max_event_gap_seconds": 2.5,
                    "layout": [{"type": t, "bounds": [0.15, 0.16, 0.85, 0.28], "start_seconds": 0.1, "end_seconds": 2.9, "easing": "easeOutCubic"}
                               for t in (preset_obj["overlay_profile"].get("required_types") or ["editorial_stat_hero"])],
                    "events": [{"type": "hook_open", "at_seconds": 0.25, "source": "hook"}],
                }],
            }
            with patch.object(bc, "_probe_media", return_value={
                     "duration_seconds": 3.0, "size_bytes": 4_500_000,
                     "width": 1080, "height": 1920, "fps": 60.0,
                     "video_bitrate_mbps": 12.0, "audio_sample_rate": 48000, "audio_channels": 2,
                 }), \
                 patch.object(bc, "_measure_loudness", return_value={"integrated_lufs": -14.0, "true_peak_dbtp": -2.0}), \
                 patch.object(bc, "_decode_audio_mono", return_value=samples), \
                 patch.object(bc, "sample_frames_at_interval", return_value=frame_paths), \
                 patch("engine.art_direction_v19.evaluate_artistic_and_semantic_qa", return_value={
                     "artistic_status": "PASS", "publication_status": "PENDING_LISTENING_REVIEW",
                     "listening_status": "AUDIO_LISTENING_PENDING", "defect_count": 0, "defects": [],
                 }):
                rep_pub = bc.compare_benchmark(
                    vid_p, fake_plan_100, preset_obj, rubric_obj, frames_dir,
                    cleanup_frames=False,
                    timeline={"fps": 60, "shots": [], "scene": {"map_layer": {}}},
                    episode_folder=ep,
                )
            self.assertNotEqual(rep_pub["status"], "PASS")
            self.assertEqual(rep_pub["status"], "PENDING_LISTENING_REVIEW")

            # 6) _radial_scrim reaches zero on border and compute_equal_area_shapes emits no DeprecationWarning
            from engine.editorial_overlays_v18 import _radial_scrim, compute_equal_area_shapes
            scrim = _radial_scrim((540, 960), 270, 220, 180, 75, 136)
            sc_alpha = np.asarray(scrim)[..., 3]
            self.assertEqual(int(sc_alpha[:, 0].max()), 0)
            self.assertEqual(int(sc_alpha[:, -1].max()), 0)
            self.assertEqual(int(sc_alpha[0, :].max()), 0)
            import warnings
            ne_countries = ROOT / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
            if ne_countries.is_file():
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always", DeprecationWarning)
                    compute_equal_area_shapes(str(ne_countries), "SGP", "MYS")
                shapely_deps = [w for w in caught if "shapely" in str(w.message).lower()]
                self.assertEqual(shapely_deps, [])


if __name__ == "__main__":
    unittest.main()
