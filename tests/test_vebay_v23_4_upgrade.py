"""Comprehensive V23.4 unit tests: Geo-Accuracy Gate, 3D Globe/Cameras/Transitions, Expressive Voice & Broadcast Audio."""
from __future__ import annotations

import copy
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

from engine.audio_ducking import DuckingConfig, measure_bs1770_lra, shape_v23_4_broadcast_lra
from engine.editor_nhieuchuyen.camera_v23_4 import (
    V23_4_CAMERA_MODES,
    V23_4_TRANSITIONS,
    build_cam_v23_4_params,
    make_trajectory_fn,
)
from engine.editor_nhieuchuyen.canvases_and_widgets import apply_shot_transition
from engine.editor_nhieuchuyen.geo_accuracy_audit import (
    GeoAccuracyError,
    audit_shot_geo_accuracy,
    point_in_country_geofence,
    strip_forbidden_source_text,
)
from engine.editor_nhieuchuyen.map_tiles_and_osm import render_satellite_map_frame
from engine.editor_nhieuchuyen.renderer import _default_nc_plan, _extract_big_stat_spec
from engine.sfx_engine import SFX_GENERATORS
from engine.universal_script_parser import parse_script
from engine.vieneu_provider import (
    _expressive_prosody_params,
    _resolve_owner_mood_profile,
    normalize_vietnamese_narration,
    split_expressive_clauses,
    trim_trailing_silence,
)
from tools.clone_my_voice import _discover_mood_sources

ROOT = Path(__file__).resolve().parents[1]


def _base_valid_shot(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "shot_id": "SHOT_01",
        "timestamp": "00:00–00:05",
        "start_s": 0.0,
        "end_s": 5.0,
        "target_name": "OUTBACK · ULURU",
        "admin_region": "Northern Territory, Australia",
        "country_iso": "AUS",
        "expected_country_iso": "AUS",
        "allowed_country_isos": ["AUS"],
        "lat": -25.3444,
        "lon": 131.0369,
        "zoom_tier": "regional",
        "zoom_start": 2.6,
        "zoom_end": 5.9,
        "pitch": 48.0,
        "bearing": 4.0,
        "camera_mode": "globe_spin_dive",
        "transition_in": "none",
        "active_polygons": ["AUS"],
        "sovereignty_labels": [],
        "requires_vn_sovereignty": False,
        "pin_flags": ["au"],
        "pin_labels": ["OUTBACK · ULURU"],
        "overlay_texts": ["95% LỤC ĐỊA TRỐNG!"],
        "widget_boxes_norm": [[0.08, 0.50, 0.52, 0.63]],
    }
    row.update(overrides)
    return row


class GeoAccuracyGuardrailTests(unittest.TestCase):
    def test_valid_australia_and_baarle_episodes_pass_zero_wrong_zoom_audit(self) -> None:
        for ep_name, expected_iso in (
            ("EP_VIRAL_GEO_05_AUSTRALIA_95_TRONG_50S_V23", "AUS"),
            ("EP_VIRAL_GEO_04_BIEN_GIOI_BAARLE_50S_V23", "NLD"),
        ):
            ep_dir = ROOT / "episodes" / ep_name
            if not (ep_dir / "script.md").is_file():
                self.skipTest(f"Missing fixture script {ep_dir}")
            tl = parse_script(ep_dir)
            plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
            geo_shots = plan["geo_audit_shots"]
            report = audit_shot_geo_accuracy(geo_shots, episode_id=ep_name, write_report=False)
            self.assertEqual(report["overall_status"], "PASS", ep_name)
            self.assertIn(expected_iso, [s["country_iso"] for s in report["shots"]])

            # Check no consecutive duplicate camera_mode and rich variety
            modes = [s["camera_mode"] for s in report["shots"]]
            for a, b in zip(modes, modes[1:]):
                self.assertNotEqual(a, b, f"{ep_name}: consecutive duplicate mode {a}")
            self.assertGreaterEqual(len(set(modes)), 5, f"{ep_name}: modes used {modes}")

            # Verify no false India ("Ấn Độ Dương") or Vietnam contamination in Australia / Baarle
            all_polys = {p["id"] for m in plan["maps"] for p in (m.get("polygons") or [])} | {
                p["id"] for g in plan["globes"] for p in (g.get("polygons") or [])
            }
            self.assertNotIn("IND", all_polys)
            self.assertNotIn("VNM", all_polys)

    def test_negative_geo_accuracy_failures_raise_hard_error(self) -> None:
        self.assertTrue(point_in_country_geofence("AUS", 151.21, -33.86))
        self.assertFalse(point_in_country_geofence("AUS", 105.84, 21.02))

        # 1. Out-of-geofence coordinates
        with self.assertRaisesRegex(GeoAccuracyError, "geofence_mismatch"):
            audit_shot_geo_accuracy([_base_valid_shot(country_iso="AUS", lat=21.02, lon=105.84)], write_report=False)

        # 2. Dialogue country vs camera country mismatch
        with self.assertRaisesRegex(GeoAccuracyError, "dialogue_country_mismatch"):
            audit_shot_geo_accuracy([_base_valid_shot(expected_country_iso="JPN", allowed_country_isos=["AUS"])], write_report=False)

        # 3. Missing required field
        bad_missing = _base_valid_shot()
        del bad_missing["pitch"]
        with self.assertRaisesRegex(GeoAccuracyError, "missing_field:pitch"):
            audit_shot_geo_accuracy([bad_missing], write_report=False)

        # 4. Wrong zoom tier
        with self.assertRaisesRegex(GeoAccuracyError, "zoom_outside_facility_closeup"):
            audit_shot_geo_accuracy(
                [_base_valid_shot(camera_mode="aerial_orbit_3d", zoom_tier="facility_closeup", zoom_start=6.5, zoom_end=7.0)],
                write_report=False,
            )

        # 5. Consecutive duplicate camera_mode
        s1 = _base_valid_shot(shot_id="SHOT_01", camera_mode="aerial_orbit_3d", zoom_tier="urban", zoom_start=10.5, zoom_end=10.7)
        s2 = _base_valid_shot(shot_id="SHOT_02", camera_mode="aerial_orbit_3d", zoom_tier="urban", zoom_start=10.8, zoom_end=11.0, transition_in="whip_pan_blur")
        with self.assertRaisesRegex(GeoAccuracyError, "consecutive_duplicate_camera_mode"):
            audit_shot_geo_accuracy([s1, s2], write_report=False)

        # 6. VN overview missing full Hoàng Sa / Trường Sa sovereignty labels
        vn_shot = _base_valid_shot(
            country_iso="VNM",
            expected_country_iso="VNM",
            allowed_country_isos=["VNM"],
            lat=15.5,
            lon=108.9,
            pin_flags=["vn"],
            pin_labels=["VIỆT NAM"],
            active_polygons=["VNM"],
            requires_vn_sovereignty=True,
            sovereignty_labels=["HOÀNG SA"],
        )
        with self.assertRaisesRegex(GeoAccuracyError, "missing_vn_sovereignty_archipelago_labels"):
            audit_shot_geo_accuracy([vn_shot], write_report=False)

        # 7. Foreign shot leaking VNM
        with self.assertRaisesRegex(GeoAccuracyError, "foreign_shot_leaked_vnm"):
            audit_shot_geo_accuracy([_base_valid_shot(active_polygons=["AUS", "VNM"])], write_report=False)

        # 8. Forbidden source attribution text & out-of-Safe-Zone widget
        self.assertEqual(strip_forbidden_source_text("NASA: Ảnh vệ tinh | Theo báo cáo mới: 95%"), "95%")
        with self.assertRaisesRegex(GeoAccuracyError, "forbidden_source_text"):
            audit_shot_geo_accuracy([_base_valid_shot(overlay_texts=["Nguồn: USGS Satellite"])], write_report=False)
        with self.assertRaisesRegex(GeoAccuracyError, "widget_outside_safe_zone"):
            audit_shot_geo_accuracy([_base_valid_shot(widget_boxes_norm=[[0.02, 0.72, 0.90, 0.88]])], write_report=False)


class Camera3DAndMotionGraphicsTests(unittest.TestCase):
    def test_six_camera_modes_non_static_and_five_transitions(self) -> None:
        for idx, mode in enumerate(V23_4_CAMERA_MODES):
            tier = "globe" if mode == "orbital_pullout" else ("facility_closeup" if mode == "aerial_orbit_3d" else "regional")
            params = build_cam_v23_4_params(
                camera_mode=mode,
                zoom_tier=tier,
                lon=131.0369,
                lat=-25.3444,
                base_zoom=6.2 if tier == "regional" else 15.0,
                prev_lon=149.128,
                prev_lat=-35.298,
                prev_zoom=10.5,
                shot_idx=idx,
                country_iso="AUS",
            )
            traj = make_trajectory_fn(params)
            # Check continuity & non-static across any 0.08 (~0.4s of 5s shot) window
            samples = [traj(k / 12.0) for k in range(13)]
            deltas = [
                abs(b[0] - a[0]) + abs(b[1] - a[1]) + abs(b[2] - a[2]) + abs(b[3] - a[3]) * 0.1 + abs(b[4] - a[4]) * 0.1
                for a, b in zip(samples, samples[1:])
            ]
            self.assertTrue(all(d > 1e-4 for d in deltas), f"{mode} stalled: {deltas}")

        prev_im = Image.new("RGB", (180, 320), (14, 30, 62))
        next_im = Image.new("RGB", (180, 320), (190, 120, 42))
        for tk in V23_4_TRANSITIONS:
            mid_im = apply_shot_transition(tk, prev_im, next_im, 0.5, direction=(1.0, -0.4))
            self.assertEqual(mid_im.size, (180, 320), tk)
            self.assertNotEqual(np.asarray(mid_im).mean(), np.asarray(prev_im).mean(), tk)

    def test_big_stat_voice_sync_and_spotlight_dimmer(self) -> None:
        st = _extract_big_stat_spec(
            "Nguồn: ABS 95% DÂN SỐ!",
            "Khoảng 95% dân số chỉ sống bám sát dải ven biển.",
            shot_dur_s=5.0,
        )
        self.assertIsNotNone(st)
        self.assertEqual(st["caption"], "TỶ LỆ DÂN SỐ TẬP TRUNG")
        self.assertLess(float(st["delay"]), 0.25)
        self.assertAlmostEqual(float(st["count_up_frac"]), 0.07, places=2)
        self.assertGreaterEqual(float(st["x"]), 0.08)

        # Spotlight dimmer 0.38 darkens outer map regions while preserving focused center
        mosaic = Image.new("RGB", (512, 512), (160, 175, 190))
        meta = {"zoom": 6, "tx0": 54, "ty0": 35}
        base_scene = {
            "center": [131.0, -25.3],
            "end_center": [131.0, -25.3],
            "zoom": 6.5,
            "end_zoom": 6.5,
            "auto_phase_a_push": False,
            "pins": [{"id": "p1", "lon": 131.0, "lat": -25.3, "label": "ULURU"}],
            "water_specular": False,
            "cas_strength": 0.0,
            "contrast": 1.0,
            "brightness": 1.0,
            "sat": 0.85,
            "vignette_strength": 0.0,
            "focus_dimming": 0.0,
        }
        bright = np.asarray(render_satellite_map_frame((180, 320), mosaic, meta, {}, base_scene, 0.5).convert("RGB"))
        dim_scene = {**base_scene, "focus_dimming": 0.38}
        dimmed = np.asarray(render_satellite_map_frame((180, 320), mosaic, meta, {}, dim_scene, 0.5).convert("RGB"))
        # Top-left outer corner must darken significantly (~38%) compared to focus_dimming=0
        self.assertLess(float(dimmed[10:30, 10:30].mean()), float(bright[10:30, 10:30].mean()) * 0.78)


class VoiceProsodyAndPhoneticTests(unittest.TestCase):
    def test_v23_4_vietnamese_phonetic_rules_and_mood_ref_fallback(self) -> None:
        samples = {
            "logistics": "lô-gít-tích",
            "CEO": "xê-ê-ô",
            "VVER-1200": "Vê-vê-e-rờ một nghìn hai trăm",
            "New START": "Niu Xờ-tát",
            "Quy chế Rome": "Quy chế Rôm",
            "Funan Techo": "Phu-nan Tê-chô",
            "Kandal": "Can-đan",
            "Takeo": "Ta-keo",
            "Kampot": "Cam-pốt",
            "Kep": "Kép",
            "Tonle Sap": "Tôn-lê Sáp",
            "Baarle": "Ba-lơ",
            "Hormuz": "Hoóc-mút",
            "Suez": "Xuy-ê",
            "Bering": "Bê-ring",
            "Khasab": "Kha-sáp",
            "Qeshm": "Kê-sơm",
            "Great Dividing Range": "dãy núi Grết Đi-vai-đinh",
            "Outback": "Ao-bắc",
            "Melbourne": "Meo-bơn",
            "Canberra": "Can-be-ra",
            "Jensen Huang": "Gien-xơn Hoảng",
            "Howard Lutnick": "Hao-uốt Lút-ních",
        }
        for raw, expected in samples.items():
            out = normalize_vietnamese_narration(f"Địa danh {raw} hôm nay.")
            self.assertIn(expected, out, f"Failed phonetic mapping for {raw!r}: got {out!r}")

        with tempfile.TemporaryDirectory() as td:
            vdir = Path(td)
            (vdir / "ref_hook.wav").write_bytes(b"RIFF0000")
            (vdir / "ref_finale.wav").write_bytes(b"RIFF1111")
            found = _discover_mood_sources(vdir)
            self.assertEqual(set(found.keys()), {"hook", "finale"})

        with tempfile.TemporaryDirectory() as td:
            vdir2 = Path(td)
            import json as _json
            np.savez(vdir2 / "owner_v3turbo.npz", speaker_emb=np.ones((4,), dtype=np.float32), codes=np.ones((4,), dtype=np.int64))
            (vdir2 / "owner_ref.wav").write_bytes(b"RIFF0000")
            (vdir2 / "owner_ref_prompt.wav").write_bytes(b"RIFFPROMPT")
            (vdir2 / "owner_voice.json").write_text(_json.dumps({"active": True, "ref_sha256": "abc123", "ref_duration_sec": 9.96, "prompt_duration_sec": 9.96}), encoding="utf-8")
            with mock.patch.dict(os.environ, {"VEBAY_OWNER_VOICE_DIR": str(vdir2)}):
                prof = _resolve_owner_mood_profile("hook")
            self.assertIsNotNone(prof)
            self.assertEqual(prof["resolved_mood"], "default")
            self.assertTrue(prof["ref_prompt_wav"].endswith("owner_ref_prompt.wav"))

    def test_tiered_temperatures_speeds_loudness_and_trim_trailing_silence(self) -> None:
        # 1. Single-reference fallback keeps V23.4 tiering (0.55-0.70)
        hook_1 = _expressive_prosody_params("95% dân số Australia sống bám bờ biển!", shot_index=0, total_shots=8, three_mood_override=False)
        story_1 = _expressive_prosody_params("Vùng Outback nằm sâu trong nội địa khô hạn.", shot_index=2, total_shots=8, three_mood_override=False)
        climax_1 = _expressive_prosody_params("Cả một lục địa gần như trống trơn!", shot_index=3, total_shots=8, three_mood_override=False)
        finale_1 = _expressive_prosody_params("Bạn chọn sống ở đâu?", shot_index=7, total_shots=8, three_mood_override=False)

        self.assertGreaterEqual(hook_1["temperature"], 0.62)
        self.assertLessEqual(hook_1["temperature"], 0.70)
        self.assertEqual(hook_1["effective_speed"], 1.04)
        self.assertGreaterEqual(climax_1["temperature"], 0.62)
        self.assertEqual(climax_1["effective_speed"], 1.04)
        self.assertGreaterEqual(story_1["temperature"], 0.55)
        self.assertLessEqual(story_1["temperature"], 0.60)
        self.assertEqual(story_1["top_p"], 0.85)
        self.assertEqual(story_1["top_k"], 30)
        self.assertEqual(story_1["effective_speed"], 1.0)
        self.assertEqual(finale_1["effective_speed"], 0.96)
        self.assertGreaterEqual(hook_1["target_active_dbfs"] - story_1["target_active_dbfs"], 1.19)
        self.assertLessEqual(hook_1["target_active_dbfs"] - story_1["target_active_dbfs"], 1.55)
        self.assertGreaterEqual(climax_1["target_active_dbfs"] - story_1["target_active_dbfs"], 1.19)
        self.assertLessEqual(climax_1["target_active_dbfs"] - story_1["target_active_dbfs"], 1.55)

        # 2. Multi-mood calibrated V23.6.2 (Hook/Climax/Story/Finale in 0.40-0.45)
        hook = _expressive_prosody_params("95% dân số Australia sống bám bờ biển!", shot_index=0, total_shots=8, three_mood_override=True)
        story = _expressive_prosody_params("Vùng Outback nằm sâu trong nội địa khô hạn.", shot_index=2, total_shots=8, three_mood_override=True)
        climax = _expressive_prosody_params("Cả một lục địa gần như trống trơn!", shot_index=3, total_shots=8, three_mood_override=True)
        finale = _expressive_prosody_params("Bạn chọn sống ở đâu?", shot_index=7, total_shots=8, three_mood_override=True)
        for p_item in (hook, story, climax, finale):
            self.assertGreaterEqual(p_item["temperature"], 0.40)
            self.assertLessEqual(p_item["temperature"], 0.45)

        # Synthetic wav with main speech (0.05..0.95s) + silent gap (0.95..1.10s) + 'M.' tail glitch (1.10..1.18s) + dead silence
        sr = 48000
        t_speech = np.arange(int(0.90 * sr)) / float(sr)
        speech = 0.55 * np.sin(2.0 * math.pi * 220.0 * t_speech).astype(np.float32)
        gap = np.zeros(int(0.15 * sr), dtype=np.float32)
        glitch = (0.14 * np.sin(2.0 * math.pi * 310.0 * np.arange(int(0.08 * sr)) / float(sr))).astype(np.float32)
        dead_tail = np.zeros(int(0.25 * sr), dtype=np.float32)
        raw = np.concatenate([np.zeros(int(0.15 * sr), dtype=np.float32), speech, gap, glitch, dead_tail])

        cleaned = trim_trailing_silence(raw, sr, fade_out_ms=35.0)
        self.assertLess(len(cleaned), int(1.06 * sr))  # Stripped detached 'M.' glitch + trailing silence
        self.assertAlmostEqual(float(cleaned[-1]), 0.0, places=4)  # Clean 35ms fade-out reaches zero


class SfxAndBroadcastAudioTests(unittest.TestCase):
    def test_sfx_cues_ducking_and_lra_shaper(self) -> None:
        for cue in ("sub_boom", "ui_tick", "ping"):
            self.assertIn(cue, SFX_GENERATORS)
            fn, _ = SFX_GENERATORS[cue]
            arr = fn()
            self.assertEqual(arr.ndim, 2)
            self.assertLessEqual(float(np.max(np.abs(arr))), 0.98)
            self.assertTrue(bool(np.all(np.isfinite(arr))))

        cfg = DuckingConfig().clamped()
        self.assertEqual(cfg.bgm_attack_ms, 40.0)
        self.assertEqual(cfg.bgm_release_ms, 250.0)

        # Flat continuous multi-shot narration shaped cleanly into EBU R128 LRA [3.5, 5.0] LU
        sr = 48000
        dur_s = 24.0
        n = int(dur_s * sr)
        t = np.arange(n, dtype=np.float64) / float(sr)
        flat_vo = 0.20 * np.sin(2.0 * math.pi * 185.0 * t)
        shots = [
            {"id": f"SHOT_{i + 1:02d}", "start_frame": i * 240, "end_frame": (i + 1) * 240, "voice": "Thật chấn động!" if i == 0 else "Dải đất trải dài."}
            for i in range(6)
        ]
        tl = {"fps": 60, "shots": shots}
        shaped = shape_v23_4_broadcast_lra(flat_vo, tl, sr=sr)
        lra = measure_bs1770_lra(shaped, sr)
        self.assertGreaterEqual(lra, 3.5)
        self.assertLessEqual(lra, 5.0)


class AirportPackV23_4Tests(unittest.TestCase):
    def test_no_circular_import_from_production_pipeline(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-c", "import engine.production_pipeline; import build_episode; print('IMPORT_OK')"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("IMPORT_OK", proc.stdout)

    def test_airport_phonetics_and_vo_spec_overrides(self) -> None:
        rules = {
            "4F": "bốn ép",
            "APEC": "Ây-pếch",
            "VIP": "Víp",
            "5.000 ha": "5000 héc-ta",
            "Changi": "Chan-ghi",
            "Suvarnabhumi": "Xu-va-na-bu-mi",
            "Singapore": "Xinh-ga-po",
            "Bangkok": "Băng-cốc",
        }
        for raw_txt, exp_txt in rules.items():
            norm = normalize_vietnamese_narration(raw_txt)
            self.assertIn(exp_txt, norm, f"Missing phonetic {exp_txt!r} in {norm!r}")

        vo_txt = "Thế nhưng đầu tháng 12 năm 2026, chủ đầu tư xác nhận không kịp về đích trọn gói năm nay, nhà ga dự kiến chạy thử tới tháng 6 năm 2027!"
        vo_spec = {
            "mood": "climax",
            "speed": 1.04,
            "temperature": 0.67,
            "gain_offset_db": 1.2,
            "pause_before_phrase": "không kịp",
            "pause_before_sec": 0.16,
        }
        clauses = split_expressive_clauses(normalize_vietnamese_narration(vo_txt), shot_index=2, total_shots=7, vo_spec=vo_spec)
        self.assertGreaterEqual(len(clauses), 2)
        self.assertEqual(clauses[0]["role"], "pre_shock_setup")
        self.assertAlmostEqual(clauses[0]["pause_after_sec"], 0.16, places=2)
        self.assertTrue(clauses[1]["text"].lower().startswith("không kịp"))
        pros = _expressive_prosody_params(vo_txt, shot_index=2, total_shots=7, vo_spec=vo_spec)
        self.assertEqual(pros["effective_speed"], 1.04)
        self.assertEqual(pros["temperature"], 0.67)
        self.assertEqual(pros["target_active_dbfs"], -15.0)

    def test_all_four_airport_episodes_parse_and_pass_geo_accuracy(self) -> None:
        eps = (
            "EP_AIRPORT_01_LONG_THANH_VS_GIA_BINH_TIEN_DO_50S_V23_4",
            "EP_AIRPORT_02_GIA_BINH_VS_NOI_BAI_50S_V23_4",
            "EP_AIRPORT_03_LONG_THANH_VS_TAN_SON_NHAT_50S_V23_4",
            "EP_AIRPORT_04_VIET_NAM_DAU_CHANGI_BANGKOK_50S_V23_4",
        )
        for ep_id in eps:
            ep_dir = ROOT / "episodes" / ep_id
            tl = parse_script(ep_dir)
            self.assertEqual(len(tl["shots"]), 7, ep_id)
            plan = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
            geo_shots = plan["geo_audit_shots"]
            rep = audit_shot_geo_accuracy(geo_shots, episode_id=ep_id, write_report=False)
            self.assertEqual(rep["overall_status"], "PASS", ep_id)
            self.assertEqual(len(rep["camera_modes_used"]), 6, f"{ep_id}: {rep['camera_modes_used']}")
            self.assertGreaterEqual(len(rep["transitions_used"]), 4, f"{ep_id}: {rep['transitions_used']}")
            if ep_id.endswith("TIEN_DO_50S_V23_4"):
                self.assertEqual(plan["shots"]["SHOT_06"]["canvas"], "dual_satellite_split")
                self.assertEqual(rep["shots"][0]["sovereignty_status"], "PASS_VN_FULL")
                self.assertEqual(rep["shots"][6]["sovereignty_status"], "PASS_VN_FULL")
            elif ep_id.endswith("VS_NOI_BAI_50S_V23_4"):
                self.assertEqual(plan["shots"]["SHOT_03"]["canvas"], "dual_satellite_split")
            elif ep_id.endswith("CHANGI_BANGKOK_50S_V23_4"):
                self.assertEqual(rep["shots"][1]["country_iso"], "SGP")
                self.assertEqual(rep["shots"][1]["sovereignty_status"], "PASS_ISOLATED")
                self.assertEqual(rep["shots"][2]["country_iso"], "THA")
                self.assertEqual(rep["shots"][2]["sovereignty_status"], "PASS_ISOLATED")
                self.assertEqual(rep["shots"][0]["sovereignty_status"], "PASS_VN_FULL")
                self.assertEqual(rep["shots"][6]["sovereignty_status"], "PASS_VN_FULL")
                self.assertEqual(plan["shots"]["SHOT_06"]["widget"]["type"], "comparison_bar_card")

    def test_v23_4_visual_polish_glyphs_and_big_stat_rules(self) -> None:
        from engine.editor_nhieuchuyen.tokens import normalize_render_glyphs
        from engine.editor_nhieuchuyen.renderer import _extract_big_stat_spec

        norm = normalize_render_glyphs("CHẠY THỬ NHÀ GA → THÁNG 6/2027 • 4F")
        self.assertEqual(norm, "CHẠY THỬ NHÀ GA -> THÁNG 6/2027 | 4F")
        self.assertNotIn("→", norm)
        self.assertNotIn("•", norm)

        self.assertIsNone(
            _extract_big_stat_spec(
                "LONG THÀNH HAY GIA BÌNH CẤT CÁNH TRƯỚC?",
                "Giữa siêu cảng 5.000 ha phía Nam và cú bứt tốc ngoài Bắc...",
                is_finale_question=True,
            )
        )

        st = _extract_big_stat_spec(
            "LONG THÀNH: 5.000 HA • 88,63% HẠNG MỤC LÕI",
            "Tại Đồng Nai, đại công trường Long Thành rộng 5.000 ha, vốn giai đoạn một 109.111 tỷ đồng, đã đạt 88,63% khối lượng hạng mục lõi.",
            overlay_hint="số 88,63% chạy count-up nối đường dẫn vào tâm công trường.",
            headline="LONG THÀNH: 5.000 HA | 88,63% HẠNG MỤC LÕI",
        )
        self.assertIsNotNone(st)
        self.assertAlmostEqual(float(st["number"]), 88.63, places=2)
        self.assertEqual(st["unit"], "%")
        self.assertEqual(st["caption"], "TIẾN ĐỘ HOÀN THÀNH")
        self.assertLessEqual(len(st["caption"]), 30)


if __name__ == "__main__":
    unittest.main()
