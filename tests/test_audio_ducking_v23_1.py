"""Phase 2 & 2B unit and negative tests for dynamic SFX ducking, expressive pause, and preflight hints."""

from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from backend.script_preflight import _suggest_safe_sentence_split, validate_script_preflight
from engine.audio_ducking import (
    DELIVERY_LUFS_RANGE,
    DELIVERY_TRUE_PEAK_CEILING_DBTP,
    DuckingConfig,
    _write_wav_stereo_16,
    apply_dynamic_ducking,
    build_ducking_report,
    evaluate_delivery_loudness,
    mix_and_export_ducked_stems,
)
from engine.vieneu_provider import (
    DEFAULT_PAUSE_PARAMS,
    EXPRESSIVE_VERSION,
    _tts_cache_key,
    split_expressive_clauses,
    voice_outputs_current,
)

ROOT = Path(__file__).resolve().parents[1]


def _sine(freq_hz: float, dur_s: float, sr: int = 48000, amp: float = 0.2) -> np.ndarray:
    t = np.arange(int(round(dur_s * sr)), dtype=np.float64) / float(sr)
    sig = amp * np.sin(2.0 * np.pi * freq_hz * t)
    return np.column_stack([sig, sig])


class TestAudioDuckingAndExpressivePauseV231(unittest.TestCase):
    def test_config_clamps_engineering_bounds(self) -> None:
        cfg = DuckingConfig(
            sfx_reduction_db=-12.0,
            sfx_attack_ms=2.0,
            sfx_release_ms=500.0,
            j_cut_exempt_s=0.40,
        ).clamped()
        self.assertGreaterEqual(cfg.sfx_reduction_db, -6.0)
        self.assertLessEqual(cfg.sfx_reduction_db, -4.0)
        self.assertGreaterEqual(cfg.sfx_attack_ms, 8.0)
        self.assertLessEqual(cfg.sfx_attack_ms, 20.0)
        self.assertGreaterEqual(cfg.sfx_release_ms, 100.0)
        self.assertLessEqual(cfg.sfx_release_ms, 220.0)
        self.assertLessEqual(cfg.j_cut_exempt_s, 0.14)

    def test_noise_floor_does_not_duck_and_speech_ducks_sfx_without_masking(self) -> None:
        sr = 48000
        dur = 4.0
        n = int(dur * sr)
        rng = np.random.default_rng(42)
        noise_vo = rng.normal(0.0, 0.0008, size=(n, 2))  # ~ -62 dBFS floor
        sfx = np.zeros((n, 2), dtype=np.float64)
        sfx[int(1.0 * sr):int(2.5 * sr)] = _sine(900.0, 1.5, sr=sr, amp=0.14)

        res_idle = apply_dynamic_ducking(noise_vo, sfx, cfg=DuckingConfig())
        self.assertEqual(res_idle["sidechain"]["active_vo_intervals"], [])
        self.assertAlmostEqual(float(np.min(res_idle["sidechain"]["sfx_gr_db"])), 0.0, places=3)

        # Now real speech-band VO (950 Hz + 1600 Hz @ -19 dBFS) overlaps SFX (~ -18 dBFS raw)
        vo = np.zeros((n, 2), dtype=np.float64)
        vo[int(0.8 * sr):int(2.8 * sr)] = (
            _sine(950.0, 2.0, sr=sr, amp=0.11) + _sine(1600.0, 2.0, sr=sr, amp=0.07)
        )
        sfx[int(1.0 * sr):int(2.5 * sr)] = (
            _sine(1100.0, 1.5, sr=sr, amp=0.14) + _sine(220.0, 1.5, sr=sr, amp=0.08)
        )
        amb = _sine(160.0, dur, sr=sr, amp=0.04)
        bgm = _sine(260.0, dur, sr=sr, amp=0.04)
        res = apply_dynamic_ducking(vo, sfx, amb_audio=amb, bgm_audio=bgm, cfg=DuckingConfig())

        min_sfx_gr = float(np.min(res["sidechain"]["sfx_gr_db"]))
        min_amb_gr = float(np.min(res["sidechain"]["amb_gr_db"]))
        min_bgm_gr = float(np.min(res["sidechain"]["bgm_gr_db"]))
        self.assertLessEqual(min_sfx_gr, -4.0)
        self.assertGreaterEqual(min_sfx_gr, -6.0)
        self.assertGreater(min_amb_gr, min_sfx_gr)  # ambience ducks gentler than foreground SFX
        self.assertLess(min_bgm_gr, -1.5)

        timeline = {
            "fps": 30,
            "total_frames": int(dur * 30),
            "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": int(dur * 30)}],
        }
        report = build_ducking_report(
            res,
            timeline,
            [{"shot_id": "SHOT_01", "cue": "ship_horn", "role": "foreground_accent", "at_seconds": 1.0}],
            integrated_lufs=-13.8,
            true_peak_dbtp=-1.5,
        )
        for key in (
            "active_vo_intervals",
            "sfx_overlap_intervals",
            "gain_reduction_curve",
            "max_gain_reduction_db",
            "mean_gain_reduction_db",
            "sfx_mask_duration_s",
            "sfx_masking_vo",
            "pre_sfx_to_vo_rms_db",
            "post_sfx_to_vo_rms_db",
            "integrated_lufs",
            "true_peak_dbtp",
            "cue_alignment",
        ):
            self.assertIn(key, report)
        self.assertFalse(report["sfx_masking_vo"])
        self.assertLess(report["post_sfx_to_vo_rms_db"], report["pre_sfx_to_vo_rms_db"] - 4.0)

    def test_j_cut_and_breath_gap_exemptions(self) -> None:
        sr = 48000
        dur = 4.0
        n = int(dur * sr)
        vo = np.zeros((n, 2), dtype=np.float64)
        # Speech from 0.25..1.40s, then breath gap 1.40..2.10s, then speech 2.10..3.60s
        vo[int(0.25 * sr):int(1.40 * sr)] = _sine(900.0, 1.15, sr=sr, amp=0.14)
        vo[int(2.10 * sr):int(3.60 * sr)] = _sine(900.0, 1.50, sr=sr, amp=0.14)
        sfx = _sine(1000.0, dur, sr=sr, amp=0.05)

        res = apply_dynamic_ducking(
            vo,
            sfx,
            cfg=DuckingConfig(),
            shot_boundaries_s=[0.0],
        )
        gr = res["sidechain"]["sfx_gr_db"]
        times = res["sidechain"]["times_s"]
        # During lead-in J-cut window (<0.12s) and mid breath gap (~1.75s), GR must stay released near 0 dB
        jcut_gr = float(np.mean(gr[times <= 0.12]))
        gap_gr = float(np.max(gr[(times >= 1.65) & (times <= 1.90)]))
        speech_gr = float(np.min(gr[(times >= 0.45) & (times <= 1.20)]))
        self.assertGreater(jcut_gr, -0.5)
        self.assertGreater(gap_gr, -1.0)
        self.assertLessEqual(speech_gr, -4.0)

    def test_expressive_keyword_pause_and_guards(self) -> None:
        self.assertEqual(EXPRESSIVE_VERSION, "v23_1_keyword_pause")
        malacca_shot2 = (
            "Tại khúc cua Phillip Channel gần Xin-ga-po, "
            "cả tuyến đường biển khổng lồ bị siết hẹp chỉ còn hai phẩy tám kilômét!"
        )
        clauses = split_expressive_clauses(malacca_shot2, shot_index=1, total_shots=3)
        self.assertEqual(len(clauses), 2)
        self.assertEqual(clauses[0]["role"], "pre_shock_setup")
        self.assertTrue(clauses[0]["text"].endswith("bị siết hẹp,"))
        self.assertGreaterEqual(clauses[0]["pause_after_sec"], 0.12)
        self.assertLessEqual(clauses[0]["pause_after_sec"], 0.18)
        self.assertTrue(clauses[1]["text"].startswith("chỉ còn hai phẩy tám kilômét"))

        # Comparative "hơn" must NOT split awkwardly
        comparative = "Tuyến kênh mới được đào rộng hơn hai lần so với hành lang cũ."
        comp_clauses = split_expressive_clauses(comparative)
        self.assertEqual(len(comp_clauses), 1)

        # Existing comma before shock phrase avoids redundant duplicate split
        punct_guarded = "Lưu lượng tàu qua eo biển này rất lớn, chỉ còn vài giờ mỗi ngày."
        self.assertEqual(len(split_expressive_clauses(punct_guarded)), 1)

        # Proper noun sequence must not be split
        proper = "Thuyền trưởng dừng tại Cảng Chỉ Còn Tên Cũ hôm nay."
        self.assertEqual(len(split_expressive_clauses(proper)), 1)

        # Long un-punctuated sentence (>=16 words) inserts 1 controlled syntactic predicate breath pause
        long_hook = (
            "Tới hai mươi ba phẩy bảy phần trăm hàng hóa đường biển toàn cầu "
            "phải đi qua một hành lang hẹp ở Đông Nam Á."
        )
        hook_clauses = split_expressive_clauses(long_hook, shot_index=0, total_shots=3)
        self.assertEqual(len(hook_clauses), 2)
        self.assertEqual(hook_clauses[0]["role"], "pre_shock_setup")
        self.assertGreaterEqual(hook_clauses[0]["pause_after_sec"], 0.12)
        self.assertLessEqual(hook_clauses[0]["pause_after_sec"], 0.18)
        self.assertTrue(hook_clauses[1]["text"].startswith("phải đi qua"))

        # Cache key must change when pause_params change
        prosody = {"profile": "wow_exclamation", "effective_speed": 1.02, "temperature": 0.93, "silence_p": 0.1}
        k1 = _tts_cache_key(mode="v3turbo", voice="Hải Đăng", shaped_text=malacca_shot2, prosody=prosody, shot_index=1, total_shots=3)
        k2 = _tts_cache_key(
            mode="v3turbo",
            voice="Hải Đăng",
            shaped_text=malacca_shot2,
            prosody=prosody,
            shot_index=1,
            total_shots=3,
            pause_params={**DEFAULT_PAUSE_PARAMS, "shock_pause_default_sec": 0.17},
        )
        self.assertNotEqual(k1, k2)

        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            (ep / "audio").mkdir(parents=True)
            (ep / "audio" / "SHOT_01.wav").write_bytes(b"RIFF" + b"\x00" * 60)
            (ep / "script.md").write_text(
                "EPISODE_ID: TEST\nFPS: 30\nSIZE: 540x960\n\n## SHOT 01 — 00:00–00:03\nVOICE: Xin chào.\n",
                encoding="utf-8",
            )
            (ep / "audio" / "tts_manifest.json").write_text(
                json.dumps({
                    "expressive_version": EXPRESSIVE_VERSION,
                    "phonetic_engine_version": "v23_haidang_phonetics_1",
                    "pause_params": {**DEFAULT_PAUSE_PARAMS, "shock_pause_default_sec": 0.17},
                    "config": {"provider": "vieneu", "mode": "v3turbo", "voice_id": "Hải Đăng", "speed": 1.0},
                    "shots": [{"shot_id": "SHOT_01", "text": "Xin chào."}],
                }),
                encoding="utf-8",
            )
            # Mismatched pause_params in manifest must invalidate current status
            self.assertFalse(voice_outputs_current(ep))

    def test_preflight_sentence_word_warnings_preserve_names_and_units(self) -> None:
        long_20 = (
            "Tại Phillip Channel gần Singapore, tuyến hàng hải bị siết hẹp "
            "khiến tàu lớn chỉ chạy 2,8 kilômét mỗi giờ."
        )
        # Verify strictly 19..24 words
        self.assertGreater(len(long_20.split()), 18)
        self.assertLessEqual(len(long_20.split()), 24)
        hint = _suggest_safe_sentence_split(long_20)
        self.assertIsNotNone(hint)
        self.assertIn("Phillip Channel", hint["before_fragment"])
        self.assertIn("2,8 kilômét", hint["before_fragment"] + " " + hint["after_fragment"])
        self.assertNotIn("2,8", hint["before_fragment"].split()[-1])

        over_25 = (
            "Gần một phần tư lượng hàng hóa đi biển của cả thế giới buộc phải chen chúc qua eo biển này "
            "khiến chỉ cần một sự cố nhỏ cũng làm tê liệt toàn cầu."
        )
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_PREFLIGHT_TEST"
            ep.mkdir(parents=True)
            md = (
                "EPISODE_ID: EP_PREFLIGHT_TEST\n"
                "TITLE: Test\n"
                "FPS: 30\n"
                "SIZE: 540x960\n\n"
                "## SHOT 01 — 00:00–00:05\n"
                f"VOICE: {long_20}\n"
                "VISUAL: Bản đồ eo biển Singapore.\n"
                "MOTION: fly_to\n"
                "POPUP: eo biển hẹp\n"
                "SFX: whoosh\n\n"
                "## SHOT 02 — 00:05–00:12\n"
                f"VOICE: {over_25}\n"
                "VISUAL: Bản đồ tuyến hàng hải.\n"
                "MOTION: reveal\n"
                "POPUP: 25% hàng biển\n"
                "SFX: tick\n"
            )
            res = validate_script_preflight(ep, md, root=ROOT, auto_fix=False)
            codes = {(w["shot"], w["code"], w.get("severity")) for w in res["warnings"] if "VOICE_SENTENCE_OVER" in w["code"]}
            self.assertIn(("SHOT_01", "VOICE_SENTENCE_OVER_18_WORDS", "warning"), codes)
            self.assertIn(("SHOT_02", "VOICE_SENTENCE_OVER_24_WORDS", "high"), codes)

    def test_missing_or_corrupt_sfx_cue_fails_closed_and_lufs_measured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ep = root / "episodes" / "EP_TEST_DUCK_T006_T007"
            (ep / "audio" / "sfx").mkdir(parents=True)
            _write_wav_stereo_16(ep / "audio" / "SHOT_01.wav", _sine(920.0, 2.5, amp=0.18), sr=48000)
            tl = {
                "fps": 30,
                "total_frames": 75,
                "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 75}],
            }

            with self.assertRaises(FileNotFoundError) as ctx:
                mix_and_export_ducked_stems(
                    ep,
                    tl,
                    [{"shot_id": "SHOT_01", "cue": "nonexistent_sfx_cue_xyz", "role": "foreground_accent", "at_seconds": 0.4}],
                )
            self.assertIn("nonexistent_sfx_cue_xyz", str(ctx.exception))

            bad_wav = ep / "audio" / "sfx" / "corrupt_cue.wav"
            bad_wav.write_bytes(b"NOT_A_VALID_RIFF_WAV_FILE")
            with self.assertRaises(ValueError):
                mix_and_export_ducked_stems(
                    ep,
                    tl,
                    [{"shot_id": "SHOT_01", "cue": "corrupt_cue", "role": "foreground_accent", "at_seconds": 0.4}],
                )

            good_wav = ep / "audio" / "sfx" / "valid_pop.wav"
            _write_wav_stereo_16(good_wav, _sine(1100.0, 0.35, amp=0.22), sr=48000)
            res = mix_and_export_ducked_stems(
                ep,
                tl,
                [{"shot_id": "SHOT_01", "cue": "valid_pop", "role": "foreground_accent", "at_seconds": 0.5}],
            )
            rep = json.loads(Path(res["report_path"]).read_text(encoding="utf-8"))
            self.assertIsNotNone(rep["integrated_lufs"])
            self.assertIsNotNone(rep["true_peak_dbtp"])
            self.assertTrue(math.isfinite(float(rep["integrated_lufs"])))
            self.assertTrue(math.isfinite(float(rep["true_peak_dbtp"])))
            self.assertGreater(float(rep["integrated_lufs"]), -45.0)
            self.assertLessEqual(float(rep["true_peak_dbtp"]), 0.0)

    def test_canonical_loudness_thresholds_and_telemetry_stem_binding(self) -> None:
        import hashlib
        import subprocess
        from tools.run_qa_v23 import _measure_wav_loudnorm, verify_episode_telemetry

        self.assertEqual(DELIVERY_LUFS_RANGE, (-14.2, -13.8))
        self.assertEqual(DELIVERY_TRUE_PEAK_CEILING_DBTP, -1.5)

        # Boundary negatives required for T002 (-20.0 LUFS and -0.5 dBTP)
        self.assertFalse(evaluate_delivery_loudness(-20.0, -1.5)["lufs_within_range"])
        self.assertFalse(evaluate_delivery_loudness(-14.0, -0.5)["true_peak_ok"])

        dummy_res = apply_dynamic_ducking(
            _sine(900.0, 1.0, sr=48000, amp=0.14),
            _sine(1100.0, 1.0, sr=48000, amp=0.05),
            amb_audio=np.zeros((48000, 2), dtype=np.float64),
            cfg=DuckingConfig(),
        )
        rep_quiet = build_ducking_report(dummy_res, {"fps": 30, "shots": []}, [], integrated_lufs=-20.0, true_peak_dbtp=-1.5)
        self.assertEqual(rep_quiet["loudness_target_lufs"], [-14.2, -13.8])
        self.assertEqual(rep_quiet["true_peak_ceiling_dbtp"], -1.5)
        self.assertFalse(rep_quiet["lufs_within_range"])
        rep_hot = build_ducking_report(dummy_res, {"fps": 30, "shots": []}, [], integrated_lufs=-14.0, true_peak_dbtp=-0.5)
        self.assertFalse(rep_hot["true_peak_ok"])

        # Real short episode stem + MP4 verification for T003
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "EP_TEST_TELEMETRY_BINDING"
            (ep / "audio" / "stems").mkdir(parents=True)
            (ep / "reports").mkdir(parents=True)
            (ep / "renders").mkdir(parents=True)
            sr = 48000
            sig = _sine(880.0, 2.0, sr=sr, amp=0.22)
            for name in ("VO.wav", "SFX.wav", "AMBIENCE.wav"):
                _write_wav_stereo_16(ep / "audio" / "stems" / name, sig, sr=sr)
            master_wav = ep / "audio" / "stems" / "MASTER.wav"
            # Normalize MASTER.wav cleanly into [-16.0, -12.5] LUFS, TP <= -1.0
            subprocess.run(
                [
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(ep / "audio" / "stems" / "VO.wav"),
                    "-af", "loudnorm=I=-14.0:TP=-1.5:LRA=7",
                    "-ac", "2", "-ar", "48000", str(master_wav),
                ],
                check=True,
            )
            vid_mp4 = ep / "renders" / "animatic_540p30.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=#0E2A47:s=64x64:r=30:d=2.0",
                    "-i", str(master_wav),
                    "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    str(vid_mp4),
                ],
                check=True,
            )
            recomp_lufs, recomp_tp = _measure_wav_loudnorm(master_wav)
            master_sha = hashlib.sha256(master_wav.read_bytes()).hexdigest()
            (ep / "reports" / "satellite_quality_report.json").write_text(
                json.dumps({"status": "PASS", "readiness": {"loaded_tile_count": 4, "missing_tile_count": 0, "failed_tile_count": 0}, "shots": []}),
                encoding="utf-8",
            )
            duck_base = {
                "sfx_masking_vo": False,
                "integrated_lufs": recomp_lufs,
                "true_peak_dbtp": recomp_tp,
                "master_sha256": master_sha,
                **evaluate_delivery_loudness(recomp_lufs, recomp_tp),
            }
            stems_base = {
                "master_sha256": master_sha,
                "integrated_lufs": recomp_lufs,
                "true_peak_dbtp": recomp_tp,
                **evaluate_delivery_loudness(recomp_lufs, recomp_tp),
            }
            (ep / "reports" / "audio_ducking_report.json").write_text(json.dumps(duck_base), encoding="utf-8")
            (ep / "reports" / "audio_stems_report.json").write_text(json.dumps(stems_base), encoding="utf-8")

            res_ok = verify_episode_telemetry(ep, vid_mp4)
            self.assertTrue(res_ok["multires_ok"])
            self.assertEqual(res_ok["audio_master_wav_sha256"], master_sha)

            # Stale hash must fail
            bad_duck = dict(duck_base, master_sha256="0" * 64)
            (ep / "reports" / "audio_ducking_report.json").write_text(json.dumps(bad_duck), encoding="utf-8")
            with self.assertRaises(AssertionError):
                verify_episode_telemetry(ep, vid_mp4)
            (ep / "reports" / "audio_ducking_report.json").write_text(json.dumps(duck_base), encoding="utf-8")

            # Mismatched video duration (>0.10s) must fail
            short_mp4 = ep / "renders" / "short.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=#0E2A47:s=64x64:r=30:d=1.2",
                    "-f", "lavfi", "-i", "sine=f=880:r=48000:d=1.2",
                    "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    str(short_mp4),
                ],
                check=True,
            )
            with self.assertRaises(AssertionError):
                verify_episode_telemetry(ep, short_mp4)

            # Truncated SFX stem must fail sample-count check
            _write_wav_stereo_16(ep / "audio" / "stems" / "SFX.wav", _sine(880.0, 1.0, sr=sr, amp=0.22), sr=sr)
            with self.assertRaises(AssertionError):
                verify_episode_telemetry(ep, vid_mp4)


if __name__ == "__main__":
    unittest.main()
