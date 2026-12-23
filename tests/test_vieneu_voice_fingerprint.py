import json
import os
import struct
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import numpy as np

from engine import vieneu_provider
from engine.vieneu_provider import (
    BROADCAST_PRESENCE_FILTERS,
    EXPRESSIVE_VERSION,
    OWNER_VOICE_DISPLAY,
    OWNER_VOICE_ID,
    OWNER_VOICE_PROFILE,
    PHONETIC_ENGINE_VERSION,
    VieNeuError,
    _expand_lead_pivot_micropause,
    _phonemize_clause_preserving_emotion,
    _resolve_owner_mood_profile,
    _shape_expressive_narration,
    _slice_phrase_locked_ref_prompt,
    _trim_wav_endpoints,
    DEFAULT_VOICE,
    default_voice_id,
    install_owner_voice,
    install_owner_voice_profiles,
    load_config,
    normalize_vietnamese_narration,
    owner_voice_status,
    package_status,
    require_owner_voice,
    restore_builtin_haidang_voice,
    select_owner_mood,
    split_expressive_clauses,
    synthesize,
    synthesize_episode,
    voice_outputs_current,
)


def _wav(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(48_000)
        out.writeframes(b"\0\0" * 2400)


def _pcm_samples_wav(path: Path, samples: list[int], rate: int = 48_000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(struct.pack(f"<{len(samples)}h", *samples))


class VieNeuVoiceFingerprintTests(unittest.TestCase):
    def setUp(self):
        self._owner_tmp = tempfile.TemporaryDirectory()
        self._owner_env = mock.patch.dict(
            os.environ,
            {"VEBAY_OWNER_VOICE_DIR": str(Path(self._owner_tmp.name) / "owner_voice")},
            clear=False,
        )
        self._owner_env.start()
        vieneu_provider._ENGINE_OWNER_SIG.clear()

    def tearDown(self):
        vieneu_provider._ENGINE_OWNER_SIG.clear()
        self._owner_env.stop()
        self._owner_tmp.cleanup()

    def test_voice_or_text_change_invalidates_existing_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            episode = Path(tmp)
            audio = episode / "audio"
            audio.mkdir()
            config = {"provider": "vieneu", "mode": "v3turbo",
                      "voice_id": "Hải Đăng", "speed": 1.0}
            (audio / "voice_config.json").write_text(
                json.dumps(config, ensure_ascii=False), encoding="utf-8")
            timeline = {"shots": [{"id": "SHOT_01", "voice": "Xin chào"}]}
            _wav(audio / "SHOT_01.wav")
            manifest = {"config": config,
                        "expressive_version": EXPRESSIVE_VERSION,
                        "phonetic_engine_version": PHONETIC_ENGINE_VERSION,
                        "shots": [{"shot_id": "SHOT_01", "text": "Xin chào"}]}
            (audio / "tts_manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            self.assertTrue(voice_outputs_current(episode, timeline))
            (audio / "tts_manifest.json").write_text(
                json.dumps({**manifest, "expressive_version": "legacy_stale"}, ensure_ascii=False),
                encoding="utf-8",
            )
            self.assertFalse(voice_outputs_current(episode, timeline))
            (audio / "tts_manifest.json").write_text(
                json.dumps({k: v for k, v in manifest.items() if k != "phonetic_engine_version"}, ensure_ascii=False),
                encoding="utf-8",
            )
            self.assertFalse(voice_outputs_current(episode, timeline))
            (audio / "tts_manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            changed_voice = dict(config, voice_id="Thiện Minh")
            (audio / "voice_config.json").write_text(
                json.dumps(changed_voice, ensure_ascii=False), encoding="utf-8")
            self.assertFalse(voice_outputs_current(episode, timeline))
            (audio / "voice_config.json").write_text(
                json.dumps(config, ensure_ascii=False), encoding="utf-8")
            self.assertFalse(voice_outputs_current(
                episode, {"shots": [{"id": "SHOT_01", "voice": "Nội dung mới"}]}
            ))

    def test_load_config_handles_corrupt_and_non_dict_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp)
            audio = ep / "audio"
            audio.mkdir()
            (audio / "voice_config.json").write_text("{corrupt", encoding="utf-8")
            cfg1 = load_config(ep)
            self.assertEqual(cfg1["voice_id"], DEFAULT_VOICE)
            (audio / "voice_config.json").write_text("[1, 2, 3]", encoding="utf-8")
            cfg2 = load_config(ep)
            self.assertEqual(cfg2["mode"], "v3turbo")

    def test_vietnamese_phonetic_number_unit_and_ip_safety(self):
        sample = "Suez dài 193 km qua Egypt với 23,7% thương mại, 2.688 km² — kéo 4–5 giây từ sông Nile."
        norm = normalize_vietnamese_narration(sample)
        self.assertIn("Xuy-ê", norm)
        self.assertIn("193 ki-lô-mét", norm)
        self.assertIn("Ai Cập", norm)
        self.assertIn("23 phẩy 7 phần trăm", norm)
        self.assertIn("2688 ki-lô-mét vuông", norm)
        self.assertIn("4 đến 5 giây", norm)
        self.assertIn("sông Nin", norm)
        self.assertNotIn(" — ", norm)
        self.assertIn("127.0.0.1", normalize_vietnamese_narration("Server 127.0.0.1 chuẩn -14 LUFS"))

    def test_trim_wav_endpoints_removes_dead_padding_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            silent = Path(tmp) / "silent.wav"
            _wav(silent)
            before_size = silent.stat().st_size
            _trim_wav_endpoints(silent)
            self.assertEqual(silent.stat().st_size, before_size)

            corrupt = Path(tmp) / "truncated.wav"
            _wav(corrupt)
            raw_bytes = corrupt.read_bytes()
            corrupt.write_bytes(raw_bytes[:-1])  # odd byte truncation
            _trim_wav_endpoints(corrupt)  # must not raise ValueError

            padded = Path(tmp) / "padded.wav"
            rate = 16_000
            silence = [0] * round(0.45 * rate)
            tone = [12000 if (i % 2 == 0) else -12000 for i in range(round(0.40 * rate))]
            _pcm_samples_wav(padded, silence + tone + silence, rate=rate)
            _trim_wav_endpoints(padded)
            with wave.open(str(padded), "rb") as src:
                dur = src.getnframes() / rate
            self.assertGreater(dur, 0.45)
            self.assertLess(dur, 0.70)

    def test_tts_content_cache_and_incremental_episode_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ep = root / "EP_TTS_TEST"
            (ep / "audio").mkdir(parents=True)
            (ep / "script.md").write_text(
                "EPISODE_ID: EP_TTS_TEST\nFORMAT: 9:16\nFPS: 60\n\n"
                "## SHOT 01 — 00:00–00:05\nHÌNH ẢNH: Toàn cầu\nVOICE: Kênh Suez dài 193 km.\nSFX: soft_pop\n\n"
                "## SHOT 02 — 00:05–00:10\nHÌNH ẢNH: Eo biển\nVOICE: Malacca rộng lớn.\nSFX: whoosh\n",
                encoding="utf-8",
            )
            infer_calls: list[str] = []

            class _FakeEngine:
                def list_preset_voices(self):
                    return [("Hải Đăng (Nam)", "Hải Đăng")]

                def infer(self, **kwargs):
                    infer_calls.append(kwargs["text"])
                    return np.full(2400, 0.25, dtype=np.float32)

                def save(self, audio, out_path):
                    _pcm_samples_wav(Path(out_path), [6000] * 12000, rate=48_000)

            def _fake_pcm(src: Path, dst: Path, speed: float):
                _pcm_samples_wav(dst, [5000] * 12000, rate=48_000)

            fake_eng = _FakeEngine()
            cache_dir = root / "tts_cache"
            with mock.patch.object(vieneu_provider, "TTS_CACHE_DIR", cache_dir), \
                 mock.patch.object(vieneu_provider, "_engine", return_value=fake_eng), \
                 mock.patch.object(vieneu_provider, "_pcm16", side_effect=_fake_pcm):
                r1 = synthesize("Kênh Suez dài 193 km.", ep / "a1.wav", mode="v3turbo", voice="Hải Đăng", allow_preset_fallback=True)
                r2 = synthesize("Kênh Suez dài 193 km.", ep / "a2.wav", mode="v3turbo", voice="Hải Đăng", allow_preset_fallback=True)
                self.assertFalse(r1["cache_hit"])
                self.assertTrue(r2["cache_hit"])
                self.assertEqual(len(infer_calls), 1)
                self.assertIn("Xuy-ê", r1["shaped_text"])
                self.assertEqual(r1["phonetic_engine_version"], PHONETIC_ENGINE_VERSION)

                # Synthesize episode -> SHOT_01 hits content cache, SHOT_02 runs engine.infer once
                man1 = synthesize_episode(ep, allow_preset_fallback=True)
                self.assertEqual(len(infer_calls), 2)
                self.assertEqual(man1["phonetic_engine_version"], PHONETIC_ENGINE_VERSION)

                # Modify only SHOT_02 voice -> incremental synthesize_episode reuses SHOT_01 directly
                (ep / "script.md").write_text(
                    "EPISODE_ID: EP_TTS_TEST\nFORMAT: 9:16\nFPS: 60\n\n"
                    "## SHOT 01 — 00:00–00:05\nHÌNH ẢNH: Toàn cầu\nVOICE: Kênh Suez dài 193 km.\nSFX: soft_pop\n\n"
                    "## SHOT 02 — 00:05–00:10\nHÌNH ẢNH: Eo biển\nVOICE: Eo biển Malacca đổi lời mới.\nSFX: whoosh\n",
                    encoding="utf-8",
                )
                man2 = synthesize_episode(ep, allow_preset_fallback=True)
                self.assertEqual(len(infer_calls), 3)
                self.assertTrue(man2["shots"][0].get("reused_shot_wav"))

                # force=True forces fresh neural synthesis for both shots
                synthesize_episode(ep, force=True, allow_preset_fallback=True)
                self.assertEqual(len(infer_calls), 5)

    def test_expressive_clause_roles_pacific_phonetics_and_emotion_punctuation(self):
        shaped = _shape_expressive_narration(
            "Tàu cứu hộ ở đâu? Con tàu từ Papua New Guinea tới Tonga qua Fiji để nối Internet!",
            shot_index=0,
            total_shots=6,
        )
        self.assertIn("Pa-pua Niu Ghi-nê", shaped)
        self.assertIn("Tôn-ga", shaped)
        self.assertIn("Phi-gi", shaped)
        self.assertIn("In-tơ-nét", shaped)

        clauses = split_expressive_clauses(
            "Không thể tin nổi! Tàu cứu hộ ở đâu? Vệ tinh chỉ tạm thời.",
            shot_index=1,
            total_shots=6,
        )
        self.assertEqual([c["role"] for c in clauses], ["wow_exclamation", "question_hook", "documentary_warm"])
        self.assertGreater(clauses[0]["gain_db"], clauses[1]["gain_db"])
        self.assertGreater(clauses[1]["temperature"], clauses[2]["temperature"])
        self.assertGreater(clauses[0]["pause_after_sec"], clauses[2]["pause_after_sec"])

        # Short (<5-word) exclamation & question must preserve '!' and '?' against sea_g2p punc_norm overwrite.
        ph_bang = _phonemize_clause_preserving_emotion("Không thể tin nổi!")
        ph_ques = _phonemize_clause_preserving_emotion("Chỉ một sợi cáp?")
        self.assertTrue(ph_bang.endswith("!"), f"Expected trailing '!', got: {ph_bang!r}")
        self.assertTrue(ph_ques.endswith("?"), f"Expected trailing '?', got: {ph_ques!r}")

    def test_synthesize_routes_through_expressive_clause_engine_when_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ep = root / "EP_EXPR_STUB"
            ep.mkdir()
            calls: list[dict[str, float | str]] = []

            class _BackendEngine:
                def infer(self, **kwargs):
                    calls.append({
                        "phonemes": kwargs["phonemes"],
                        "temperature": kwargs["temperature"],
                        "top_k": kwargs["top_k"],
                    })
                    return np.linspace(-0.2, 0.2, 4800, dtype=np.float32)

            class _ClauseAwareEngine:
                sample_rate = 48_000

                def __init__(self):
                    self.engine = _BackendEngine()

                def list_preset_voices(self):
                    return [("Hải Đăng (Nam)", "Hải Đăng")]

                def _resolve_ref(self, voice, ref_audio, denoise, use_ref_codes):
                    return ([0.1], [1])

                def _apply_watermark(self, wav):
                    return wav

                def save(self, audio, out_path):
                    samples = [int(max(-32000, min(32000, x * 24000))) for x in audio[:12000]]
                    _pcm_samples_wav(Path(out_path), samples or [1000] * 4800, rate=48_000)

            def _fake_pcm(src: Path, dst: Path, speed: float):
                _pcm_samples_wav(dst, [5000] * 12000, rate=48_000)

            eng = _ClauseAwareEngine()
            with mock.patch.object(vieneu_provider, "TTS_CACHE_DIR", root / "tts_cache"), \
                 mock.patch.object(vieneu_provider, "_engine", return_value=eng), \
                 mock.patch.object(vieneu_provider, "_pcm16", side_effect=_fake_pcm):
                res = synthesize(
                    "Cả thế giới online nhờ đâu? Hơn 99% dữ liệu chạy dưới đáy biển đấy!",
                    ep / "shot_01.wav",
                    mode="v3turbo",
                    voice="Hải Đăng",
                    shot_index=0,
                    total_shots=4,
                    allow_preset_fallback=True,
                )
            self.assertEqual(res["clauses_count"], 2)
            self.assertEqual(res["clause_roles"], ["question_hook", "wow_exclamation"])
            self.assertEqual(len(calls), 2)
            self.assertTrue(str(calls[0]["phonemes"]).endswith("?"))
            self.assertTrue(str(calls[1]["phonemes"]).endswith("!"))
            self.assertEqual(calls[0]["top_k"], 35)
            self.assertEqual(calls[1]["top_k"], 35)
            for c_call in calls:
                self.assertGreaterEqual(float(c_call["temperature"]), 0.64)
                self.assertLessEqual(float(c_call["temperature"]), 0.70)

    def test_synthesize_handles_long_single_clause_phonechunk_split(self):
        long_text = (
            "Đây là một câu tiếng Việt rất dài nói về cáp quang biển quốc tế nối từ "
            "Papua New Guinea qua Fiji tới Tonga suốt bốn nghìn bảy trăm ki-lô-mét "
            "dưới lòng đại dương sâu thẳm khiến ai nghe cũng phải ngỡ ngàng vì độ mong manh của hạ tầng số toàn cầu!"
        )
        self.assertLessEqual(len(long_text), 500)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ep = root / "EP_LONG_CLAUSE"
            ep.mkdir()
            calls: list[str] = []

            class _BackendEngine:
                def infer(self, **kwargs):
                    ph = kwargs["phonemes"]
                    self.assert_is_str = isinstance(ph, str)
                    if not isinstance(ph, str):
                        raise TypeError(f"Expected str phonemes, got {type(ph).__name__}")
                    calls.append(ph)
                    return np.linspace(-0.2, 0.2, 4800, dtype=np.float32)

            class _ClauseAwareEngine:
                sample_rate = 48_000

                def __init__(self):
                    self.engine = _BackendEngine()

                def list_preset_voices(self):
                    return [("Hải Đăng (Nam)", "Hải Đăng")]

                def _resolve_ref(self, voice, ref_audio, denoise, use_ref_codes):
                    return ([0.1], [1])

                def _apply_watermark(self, wav):
                    return wav

                def save(self, audio, out_path):
                    _pcm_samples_wav(Path(out_path), [3000] * 4800, rate=48_000)

            def _fake_pcm(src: Path, dst: Path, speed: float):
                _pcm_samples_wav(dst, [5000] * 12000, rate=48_000)

            eng = _ClauseAwareEngine()
            with mock.patch.object(vieneu_provider, "TTS_CACHE_DIR", root / "tts_cache"), \
                 mock.patch.object(vieneu_provider, "_engine", return_value=eng), \
                 mock.patch.object(vieneu_provider, "_pcm16", side_effect=_fake_pcm):
                res = synthesize(
                    long_text,
                    ep / "long_shot.wav",
                    mode="v3turbo",
                    voice="Hải Đăng",
                    shot_index=1,
                    total_shots=4,
                    allow_preset_fallback=True,
                )
            self.assertGreaterEqual(len(calls), 2)
            self.assertEqual(res["clauses_count"], 1)
            self.assertEqual(res["clause_roles"], ["wow_exclamation"])
            self.assertTrue((ep / "long_shot.wav").is_file())

    def test_owner_3_mood_routing_fallback_phrase_window_and_micropauses(self):
        # 1. Studio EQ (135/290Hz cut, 1.8/3.6kHz presence), mild deesser & gentle 1.5:1 compression
        joined_eq = ",".join(BROADCAST_PRESENCE_FILTERS)
        for token in (
            "highpass=f=75",
            "equalizer=f=135:width_type=o:width=1.0:g=-3.8",
            "equalizer=f=290:width_type=o:width=1.1:g=-4.8",
            "equalizer=f=1800:width_type=o:width=1.2:g=1.8",
            "equalizer=f=3600:width_type=o:width=1.2:g=3.8",
            "deesser=i=0.18:m=0.35:f=0.5:s=o",
            "acompressor=threshold=-20dB:ratio=2.5:attack=15:release=160:makeup=1.0:knee=4",
        ):
            self.assertIn(token, joined_eq)

        # Loanword phonetics + measurement units + unpunctuated reveal opener comma & split
        self.assertIn("lô-gít-tích", normalize_vietnamese_narration("Biến Hải Phòng thành cửa ngõ logistics cực mạnh."))
        self.assertIn("công-ten-nơ", normalize_vietnamese_narration("Xếp container lên tàu."))
        self.assertIn("1435 mi-li-mét", normalize_vietnamese_narration("Điểm đắt giá nhất là dùng khổ ray 1.435 mm tốc độ 160 km mỗi giờ."))
        unpunct_reveal = split_expressive_clauses(
            _shape_expressive_narration("Điểm đắt giá nhất là dùng khổ ray 1.435 mm tốc độ 160 km mỗi giờ.", shot_index=3, total_shots=7),
            shot_index=3,
            total_shots=7,
        )
        self.assertEqual(len(unpunct_reveal), 2)
        self.assertEqual(unpunct_reveal[0]["role"], "pre_shock_setup")
        self.assertGreaterEqual(unpunct_reveal[0]["pause_after_sec"], 0.15)
        self.assertLessEqual(unpunct_reveal[0]["pause_after_sec"], 0.18)
        self.assertEqual(unpunct_reveal[1]["role"], "shock_reveal")
        for cl in unpunct_reveal:
            self.assertEqual(cl["top_k"], 30)
            self.assertAlmostEqual(cl["top_p"], 0.85, places=3)
            self.assertGreaterEqual(cl["temperature"], 0.54)
            self.assertLessEqual(cl["temperature"], 0.60)

        # V23.4 speed contrast (Hook/Climax 1.04x / Story 1.00x / Finale 0.96x) and no contour warp
        hook_p = vieneu_provider._expressive_prosody_params("Tuyến mới sẽ đổi vận miền Bắc!", shot_index=0, total_shots=7)
        story_p = vieneu_provider._expressive_prosody_params("Chạy qua 6 tỉnh thành thẳng ra cảng.", shot_index=2, total_shots=7)
        finale_p = vieneu_provider._expressive_prosody_params("Theo bạn thế nào?", shot_index=6, total_shots=7)
        self.assertAlmostEqual(hook_p["effective_speed"], 1.04, places=3)
        self.assertAlmostEqual(story_p["effective_speed"], 1.00, places=3)
        self.assertAlmostEqual(finale_p["effective_speed"], 0.96, places=3)

        # 2. Micro-pauses & "Thế nhưng," compound conjunction protection
        shaped_piv = _shape_expressive_narration(
            "Thế nhưng, điểm đắt giá nhất không nằm ở những con tàu khổng lồ.",
            shot_index=1,
            total_shots=4,
        )
        self.assertIn("Thế nhưng,", shaped_piv)
        self.assertNotIn("Thế, nhưng", shaped_piv)

        for piv_line, expected_sec in (
            ("Nhưng sự thật là, hơn 80% lưu lượng thương mại vẫn đi qua tuyến này.", 0.16),
            ("Điểm đắt giá nhất: mạng lưới đường sắt xuyên biên giới mới là chìa khóa.", 0.18),
        ):
            c_list = split_expressive_clauses(
                _shape_expressive_narration(piv_line, shot_index=1, total_shots=4),
                shot_index=1,
                total_shots=4,
            )
            self.assertEqual(len(c_list), 2)
            self.assertEqual(c_list[0]["role"], "pre_shock_setup")
            self.assertAlmostEqual(c_list[0]["pause_after_sec"], expected_sec, places=3)
            self.assertGreaterEqual(c_list[0]["pause_after_sec"], 0.15)
            self.assertLessEqual(c_list[0]["pause_after_sec"], 0.18)

        # Post-infer lead pivot comma valley expansion (50 ms dip -> ~220 ms breath, never cuts flat tone)
        sr = 48_000
        t1 = np.linspace(0, 0.45, int(0.45 * sr), endpoint=False, dtype=np.float32)
        t_dip = np.zeros(int(0.05 * sr), dtype=np.float32)
        t2 = np.linspace(0, 1.40, int(1.40 * sr), endpoint=False, dtype=np.float32)
        speech_like = np.concatenate([
            0.35 * np.sin(2.0 * np.pi * 160.0 * t1),
            t_dip,
            0.35 * np.sin(2.0 * np.pi * 160.0 * t2),
        ]).astype(np.float32)
        expanded, exp_sec = _expand_lead_pivot_micropause(
            speech_like, sr, "Thế nhưng, điểm đắt giá nhất nằm ở đây!"
        )
        self.assertIsNotNone(exp_sec)
        self.assertGreaterEqual(float(exp_sec), 0.20)
        self.assertLessEqual(float(exp_sec), 0.25)
        self.assertGreater(expanded.size - speech_like.size, int(0.14 * sr))

        flat_tone = 0.35 * np.sin(2.0 * np.pi * 160.0 * np.linspace(0, 1.8, int(1.8 * sr), dtype=np.float32))
        flat_out, flat_sec = _expand_lead_pivot_micropause(
            flat_tone, sr, "Thế nhưng, điểm đắt giá nhất nằm ở đây!"
        )
        self.assertIsNone(flat_sec)
        self.assertEqual(flat_out.size, flat_tone.size)

        # 3. Phrase-locked 5.5-7.5s ref_codes prompt slicer + 3-mood enrollment / fallback
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sr_ref = 44_100
            long_samples = []
            # 9.5s active speech with explicit 140 ms silence valley at 6.50s-6.64s
            n_total = int(9.5 * sr_ref)
            s_a, s_b = int(6.50 * sr_ref), int(6.64 * sr_ref)
            t_all = np.arange(n_total, dtype=np.float32) / float(sr_ref)
            sig = np.where((np.arange(n_total) >= s_a) & (np.arange(n_total) <= s_b), 0.0, 0.45 * np.sin(2.0 * np.pi * 150.0 * t_all))
            long_samples = np.clip(np.round(sig * 32767.0), -32768, 32767).astype("<i2").tolist()
            long_wav = root / "long_9_5s.wav"
            _pcm_samples_wav(long_wav, long_samples, rate=sr_ref)

            prompt_wav = root / "long_prompt.wav"
            pm = _slice_phrase_locked_ref_prompt(long_wav, prompt_wav, min_sec=5.5, max_sec=7.5)
            self.assertEqual(pm["cut_method"], "phrase_silence_valley")
            self.assertGreaterEqual(pm["prompt_duration_sec"], 6.45)
            self.assertLessEqual(pm["prompt_duration_sec"], 6.66)

            short_wav = root / "short_6_2s.wav"
            _pcm_samples_wav(short_wav, long_samples[: int(6.2 * sr_ref)], rate=sr_ref)
            pm_short = _slice_phrase_locked_ref_prompt(short_wav, root / "short_prompt.wav", min_sec=5.5, max_sec=7.5)
            self.assertEqual(pm_short["cut_method"], "full_clip_complete_phrase")
            self.assertAlmostEqual(pm_short["prompt_duration_sec"], 6.2, places=2)

            src_dir = root / "sources"
            src_dir.mkdir()
            for fname, amp_tag in (("default.wav", 9000), ("huy_hook.wav", 12000), ("huy_story.wav", 15000), ("huy_finale.wav", 18000)):
                arr_t = np.arange(int(6.3 * sr_ref), dtype=np.float32) / float(sr_ref)
                wave_s = np.clip(np.round(amp_tag * np.sin(2.0 * np.pi * 155.0 * arr_t)), -32768, 32767).astype("<i2").tolist()
                _pcm_samples_wav(src_dir / fname, wave_s, rate=sr_ref)

            infer_embs: list[tuple[float, int | None]] = []

            class _MultiRefBackend:
                def prepare_reference(self, audio_path, *, denoise=True, use_ref_codes=True, max_seconds=30.0):
                    name = Path(audio_path).name
                    tag = 1.0 if "hook" in name else (2.0 if "story" in name else (3.0 if "finale" in name else 0.5))
                    code = int(tag * 10 + (1 if use_ref_codes else 0))
                    return np.array([tag], dtype=np.float32), (np.array([code], dtype=np.int64) if use_ref_codes else None)

                def infer(self, **kwargs):
                    emb_val = float(np.asarray(kwargs["speaker_emb"]).reshape(-1)[0])
                    code_val = int(np.asarray(kwargs["ref_codes"]).reshape(-1)[0]) if kwargs.get("ref_codes") is not None else None
                    infer_embs.append((emb_val, code_val))
                    return np.linspace(-0.2, 0.2, 4800, dtype=np.float32)

            class _MultiRefEngine:
                sample_rate = 48_000

                def __init__(self):
                    self.engine = _MultiRefBackend()
                    self._preset_voices = {"Hải Đăng": {"speaker_emb": np.array([9.0], dtype=np.float32), "codes": np.array([99], dtype=np.int64)}}

                def list_preset_voices(self):
                    return [("Hải Đăng (Nam)", "Hải Đăng")]

                def _resolve_ref(self, voice, ref_audio, denoise, use_ref_codes):
                    p = self._preset_voices[voice]
                    return p["speaker_emb"], p.get("codes")

                def _apply_watermark(self, wav):
                    return wav

                def save(self, audio, out_path):
                    _pcm_samples_wav(Path(out_path), [4000] * 12000, rate=48_000)

            def _fake_pcm(src: Path, dst: Path, speed: float):
                _pcm_samples_wav(dst, [5000] * 12000, rate=48_000)

            eng = _MultiRefEngine()
            with mock.patch.object(vieneu_provider, "TTS_CACHE_DIR", root / "tts_cache"), \
                 mock.patch.object(vieneu_provider, "_engine", return_value=eng), \
                 mock.patch.object(vieneu_provider, "_pcm16", side_effect=_fake_pcm):
                # 1-file <10s fallback covers hook / story / finale safely without auto-deriving 3 moods
                install_owner_voice(src_dir / "default.wav", denoise=False)
                self.assertFalse(owner_voice_status()["three_mood_ready"])
                r_fb = synthesize("Câu mở đầu hook!", root / "fb.wav", shot_index=0, total_shots=3)
                self.assertEqual(r_fb["owner_mood_requested"], "hook")
                self.assertEqual(r_fb["owner_mood_resolved"], "default")
                self.assertEqual(infer_embs[-1], (0.5, 6))

                # Single 8-12s (or >12s sentence-sliced) recording keeps clean full Northern sentence + ref_text
                n_13 = int(13.2 * sr_ref)
                t_13 = np.arange(n_13, dtype=np.float32) / float(sr_ref)
                sig_13 = 0.45 * np.sin(2.0 * np.pi * 155.0 * t_13)
                for va, vb in ((3.5, 3.65), (5.7, 5.85), (9.85, 10.10)):
                    sig_13[int(va * sr_ref) : int(vb * sr_ref)] = 0.0
                auto_wav = src_dir / "auto_13s.wav"
                _pcm_samples_wav(auto_wav, np.clip(np.round(sig_13 * 32767.0), -32768, 32767).astype("<i2").tolist(), rate=sr_ref)
                sample_ref_text = "67 tỷ đô cho 1.541 km đường sắt của Việt Nam, đi qua 15 tỉnh thành."
                auto_res = install_owner_voice(auto_wav, denoise=False, ref_text=sample_ref_text)
                self.assertFalse(auto_res["three_mood_ready"])
                self.assertEqual(auto_res["active_profiles"], ["default"])
                self.assertGreaterEqual(auto_res["prompt_duration_sec"], 8.0)
                self.assertLessEqual(auto_res["prompt_duration_sec"], 12.0)
                self.assertEqual(auto_res["ref_text"], sample_ref_text)

                # 3-mood install routes hook / urgent_climax -> hook, narrative -> story, '?' -> finale
                enrolled = install_owner_voice_profiles({
                    "hook": src_dir / "huy_hook.wav",
                    "story": src_dir / "huy_story.wav",
                    "finale": src_dir / "huy_finale.wav",
                }, denoise=False)
                self.assertTrue(enrolled["three_mood_ready"])
                self.assertEqual(select_owner_mood("Câu mở đầu!", "hook_engaging"), "hook")
                self.assertEqual(select_owner_mood("Bùng nổ khổng lồ!", "urgent_climax"), "climax")
                self.assertEqual(select_owner_mood("Thực tế tuyến dài 1.541 km.", "dramatic_reveal"), "story")
                self.assertEqual(select_owner_mood("Theo bạn nghĩ sao?", "documentary_warm"), "finale")

                infer_embs.clear()
                r_h = synthesize("Mở đầu!", root / "h.wav", shot_index=0, total_shots=4)
                r_u = synthesize("Con tàu khổng lồ!", root / "u.wav", shot_index=1, total_shots=4)
                r_s = synthesize("Tuyến đường sắt dài 1.541 km.", root / "s.wav", shot_index=1, total_shots=4)
                r_f = synthesize("Theo bạn, nơi nào sẽ bứt phá?", root / "f.wav", shot_index=3, total_shots=4)
                self.assertEqual(r_h["owner_mood_resolved"], "hook")
                self.assertEqual(r_u["owner_mood_resolved"], "hook")
                self.assertEqual(r_s["owner_mood_resolved"], "story")
                self.assertEqual(r_f["owner_mood_resolved"], "finale")
                self.assertEqual(infer_embs, [(1.0, 11), (1.0, 11), (2.0, 21), (3.0, 31)])

    def test_locked_owner_voice_fail_fast_scan_dir_restore_and_audit(self):
        import subprocess
        import sys
        from tools import clone_my_voice

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ep = root / "EP_OWNER_LOCK"
            (ep / "audio").mkdir(parents=True)
            (ep / "script.md").write_text(
                "EPISODE_ID: EP_OWNER_LOCK\nFORMAT: 9:16\nFPS: 60\n\n"
                "## SHOT 01 — 00:00–00:05\nHÌNH ẢNH: Việt Nam\nVOICE: Kênh Suez dài 193 km!\nSFX: soft_pop\n",
                encoding="utf-8",
            )

            # 1. Global default points to Giọng chính chủ (Phất Bậy)
            self.assertEqual(DEFAULT_VOICE, "Phất Bậy")
            self.assertEqual(default_voice_id(), "Phất Bậy")
            self.assertEqual(load_config(ep)["voice_id"], "Phất Bậy")

            class _FakeLockBackend:
                def prepare_reference(self, audio_path, *, denoise=True, use_ref_codes=True, max_seconds=30.0):
                    name = Path(audio_path).name
                    tag = 1.0 if "hook" in name else (2.0 if "story" in name else (3.0 if "finale" in name else 0.7))
                    return np.array([tag], dtype=np.float32), (np.array([int(tag * 10)], dtype=np.int64) if use_ref_codes else None)

                def infer(self, **kwargs):
                    return np.linspace(-0.2, 0.2, 4800, dtype=np.float32)

            class _FakeLockEngine:
                sample_rate = 48_000

                def __init__(self):
                    self.engine = _FakeLockBackend()
                    self._preset_voices = {"Hải Đăng": {"speaker_emb": np.array([9.0], dtype=np.float32), "codes": np.array([99], dtype=np.int64)}}

                def list_preset_voices(self):
                    return [("Hải Đăng (Nam)", "Hải Đăng")]

                def _resolve_ref(self, voice, ref_audio, denoise, use_ref_codes):
                    p = self._preset_voices[voice]
                    return p["speaker_emb"], p.get("codes")

                def _apply_watermark(self, wav):
                    return wav

                def save(self, audio, out_path):
                    _pcm_samples_wav(Path(out_path), [4000] * 12000, rate=48_000)

            def _fake_pcm(src: Path, dst: Path, speed: float):
                _pcm_samples_wav(dst, [5000] * 12000, rate=48_000)

            eng = _FakeLockEngine()
            with mock.patch.object(vieneu_provider, "TTS_CACHE_DIR", root / "tts_cache"), \
                 mock.patch.object(vieneu_provider, "_engine", return_value=eng), \
                 mock.patch.object(vieneu_provider, "_pcm16", side_effect=_fake_pcm):
                # 2. Fail-fast when owner_v3turbo.npz is missing (even if voice="Hải Đăng" passed!)
                with self.assertRaises(VieNeuError):
                    require_owner_voice("v3turbo")
                with self.assertRaises(VieNeuError):
                    synthesize("Thử nghiệm fail fast.", ep / "ff1.wav")
                with self.assertRaises(VieNeuError):
                    synthesize("Thử nghiệm fail fast Hải Đăng.", ep / "ff2.wav", voice="Hải Đăng")
                with self.assertRaises(VieNeuError):
                    synthesize_episode(ep)

                # Explicit allow_preset_fallback=True unlocks Hải Đăng
                fb = synthesize("Dự phòng có cờ.", ep / "fb_ok.wav", allow_preset_fallback=True, use_cache=False)
                self.assertEqual(fb["voice_id"], "Hải Đăng")
                self.assertFalse(fb["owner_voice_active"])
                self.assertEqual(fb["voice_profile"], "licensed_preset_haidang")

                # 3. Auto-upgrade via clone_my_voice.py --scan-dir without editing config
                owner_dir = Path(os.environ["VEBAY_OWNER_VOICE_DIR"])
                owner_dir.mkdir(parents=True, exist_ok=True)
                sr_ref = 44_100
                arr_t = np.arange(int(6.3 * sr_ref), dtype=np.float32) / float(sr_ref)
                for fn, amp in (("huy_hook.wav", 11000), ("huy_story.wav", 14000), ("huy_finale.wav", 17000)):
                    wav_s = np.clip(np.round(amp * np.sin(2.0 * np.pi * 155.0 * arr_t)), -32768, 32767).astype("<i2").tolist()
                    _pcm_samples_wav(owner_dir / fn, wav_s, rate=sr_ref)

                with mock.patch.object(sys, "argv", ["clone_my_voice.py", "--scan-dir"]):
                    rc = clone_my_voice.main()
                self.assertEqual(rc, 0)
                st = owner_voice_status()
                self.assertTrue(st["owner_voice_active"])
                self.assertTrue(st["three_mood_ready"])
                self.assertTrue((owner_dir / "owner_v3turbo.npz").is_file())

                pkg = package_status(use_cache=False)
                self.assertTrue(pkg["owner_voice_active"])
                self.assertEqual(pkg["voice_id"], "Phất Bậy")
                self.assertEqual(pkg["voice_display"], OWNER_VOICE_DISPLAY)
                self.assertEqual(pkg["voice_profile"], OWNER_VOICE_PROFILE)
                self.assertEqual(pkg["phonetic_engine"], "v23_4_broadcast_warm_2_5")

                # 4. Corrupt owner_v3turbo.npz must ALSO fail-fast (no silent preset fallback)
                (owner_dir / "owner_v3turbo.npz").write_bytes(b"corrupt-npz-bytes")
                with self.assertRaises(VieNeuError):
                    require_owner_voice("v3turbo")
                with self.assertRaises(VieNeuError):
                    synthesize_episode(ep)

                # Re-scan cleanly repairs -> synthesize_episode writes manifest + Audit_Report.md
                with mock.patch.object(sys, "argv", ["clone_my_voice.py", "--scan-dir"]):
                    self.assertEqual(clone_my_voice.main(), 0)
                man = synthesize_episode(ep)
                self.assertTrue(man["owner_voice_active"])
                self.assertEqual(man["voice_profile"], "owner_cloned_v3turbo")
                self.assertEqual(man["phonetic_engine"], "v23_4_broadcast_warm_2_5")
                self.assertEqual(len(man["ref_sha256"]), 64)
                audit_md = (ep / "reports" / "Audit_Report.md").read_text(encoding="utf-8")
                self.assertIn("owner_voice_active = true", audit_md)
                self.assertIn('voice_profile = "owner_cloned_v3turbo"', audit_md)
                self.assertIn('phonetic_engine = "v23_4_broadcast_warm_2_5"', audit_md)
                self.assertIn(man["ref_sha256"], audit_md)

                # 5. --restore-haidang unlocks preset cleanly until next install
                rest = restore_builtin_haidang_voice()
                self.assertTrue(rest["restored_builtin_haidang"])
                self.assertEqual(default_voice_id(), "Hải Đăng")
                syn_rest = synthesize("Sau restore Hải Đăng.", ep / "restored.wav", use_cache=False)
                self.assertEqual(syn_rest["voice_id"], "Hải Đăng")
                self.assertFalse(syn_rest["owner_voice_active"])

    def test_four_mood_hook_climax_story_finale_clip_bank_and_low_temp(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src_dir = root / "src"
            src_dir.mkdir()
            sr_ref = 44_100
            arr = np.arange(int(6.0 * sr_ref), dtype=np.float32) / float(sr_ref)
            for name, amp in (
                ("hook_a1", 9000),
                ("hook_a2", 9500),
                ("climax_b1", 11000),
                ("climax_b2", 11500),
                ("story_c1", 8000),
                ("finale_d1", 7500),
            ):
                samp = np.clip(np.round(amp * np.sin(2.0 * np.pi * 155.0 * arr)), -32768, 32767).astype("<i2").tolist()
                _pcm_samples_wav(src_dir / f"{name}.wav", samp, rate=sr_ref)

            class _FourMoodBackend:
                def prepare_reference(self, audio_path, *, denoise=True, use_ref_codes=True, max_seconds=30.0):
                    nm = Path(audio_path).stem
                    vec = np.array([1.0, 0.2, 0.0, 0.0], dtype=np.float32) if "hook" in nm else (
                        np.array([0.0, 1.0, 0.2, 0.0], dtype=np.float32) if "climax" in nm else (
                            np.array([0.0, 0.2, 1.0, 0.0], dtype=np.float32) if "story" in nm else np.array([0.0, 0.0, 0.2, 1.0], dtype=np.float32)
                        )
                    )
                    tag = 11 if "hook" in nm else (22 if "climax" in nm else (33 if "story" in nm else 44))
                    return vec, (np.array([tag], dtype=np.int64) if use_ref_codes else None)

                def infer(self, **kwargs):
                    self.last_temp = kwargs.get("temperature")
                    return np.linspace(-0.2, 0.2, 4800, dtype=np.float32)

            class _FourMoodEngine:
                sample_rate = 48_000

                def __init__(self):
                    self.engine = _FourMoodBackend()
                    self._preset_voices = {"Hải Đăng": {"speaker_emb": np.array([9.0, 0.0, 0.0, 0.0], dtype=np.float32), "codes": np.array([99], dtype=np.int64)}}

                def list_preset_voices(self):
                    return [("Hải Đăng (Nam)", "Hải Đăng")]

                def _resolve_ref(self, voice, ref_audio, denoise, use_ref_codes):
                    p = self._preset_voices[voice]
                    return p["speaker_emb"], p.get("codes")

                def _apply_watermark(self, wav):
                    return wav

                def save(self, audio, out_path):
                    _pcm_samples_wav(Path(out_path), [4000] * 12000, rate=48_000)

            def _fake_pcm(src: Path, dst: Path, speed: float):
                _pcm_samples_wav(dst, [5000] * 12000, rate=48_000)

            eng = _FourMoodEngine()
            ref_texts = {
                "hook": "Khoan đã anh em có tin được không!",
                "climax": "Khủng khiếp hơn nữa hàng trăm triệu tấn bụi mịn!",
                "story": "Nghe thì tưởng vô lý nhưng nhìn thẳng vào bản đồ!",
                "finale": "67 tỷ đô cho 1.541 km đường sắt Việt Nam.",
            }
            extra = {
                "hook": [(src_dir / "hook_a2.wav", "Nghe thật khó tin nhưng sa mạc đang nuôi rừng Amazon.")],
                "climax": [(src_dir / "climax_b2.wav", "Chưa dừng lại ở đó mực nước biển dâng vọt!")],
            }
            with mock.patch.object(vieneu_provider, "TTS_CACHE_DIR", root / "tts_cache"), \
                 mock.patch.object(vieneu_provider, "_engine", return_value=eng), \
                 mock.patch.object(vieneu_provider, "_pcm16", side_effect=_fake_pcm):
                enrolled = install_owner_voice_profiles(
                    {
                        "hook": src_dir / "hook_a1.wav",
                        "climax": src_dir / "climax_b1.wav",
                        "story": src_dir / "story_c1.wav",
                        "finale": src_dir / "finale_d1.wav",
                    },
                    denoise=False,
                    replace_all=True,
                    ref_texts=ref_texts,
                    extra_clips=extra,
                )
                self.assertTrue(enrolled["three_mood_ready"])
                self.assertEqual(set(enrolled["active_profiles"]), {"hook", "climax", "story", "finale", "default"})
                self.assertEqual(len(enrolled["clip_bank"]["hook"]), 2)
                self.assertEqual(len(enrolled["clip_bank"]["climax"]), 2)
                self.assertEqual(select_owner_mood("Câu mở!", "urgent_climax"), "climax")

                res_c = synthesize("Không kịp nữa! Sóng thần khổng lồ tràn vào!", root / "c.wav", shot_index=2, total_shots=5, use_cache=False)
                self.assertEqual(res_c["owner_mood_resolved"], "climax")
                self.assertGreaterEqual(float(res_c["temperature"]), 0.40)
                self.assertLessEqual(float(res_c["temperature"]), 0.45)

                clauses_m = split_expressive_clauses(
                    "Nhưng sự thật là, hơn 80% dữ liệu vẫn qua eo biển này! Bạn nghĩ sao?",
                    shot_index=2,
                    total_shots=6,
                )
                self.assertTrue(all(0.40 <= float(c["temperature"]) <= 0.45 for c in clauses_m))
                for mood_name, idx in (("hook", 0), ("story", 2), ("finale", 5)):
                    pros_m = vieneu_provider._expressive_prosody_params("Phân tích bản đồ vệ tinh.", shot_index=idx, total_shots=6)
                    self.assertGreaterEqual(pros_m["temperature"], 0.40, msg=mood_name)
                    self.assertLessEqual(pros_m["temperature"], 0.45, msg=mood_name)


if __name__ == "__main__":
    unittest.main()
