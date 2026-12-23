"""Measured narration anchors for the shared voice-led editor."""
from __future__ import annotations

import hashlib
import json
import re
import wave
import math
import numpy as np
from pathlib import Path
from typing import Any


def _terms(text: str) -> list[str]:
    return re.findall(r"\b(?:\d[\d.,]*|[A-ZÀ-Ỹ][\wÀ-ỹ-]+)\b", text or "")


def transcribe_shot_wav(wav: Path, expected_text: str, start_s: float, model: Any) -> dict[str, Any]:
    """ASR word timestamps are measured from the rendered WAV, never inferred from script length."""
    if not wav.is_file():
        raise FileNotFoundError(f"Missing spoken WAV: {wav}")
    # Decode PCM directly: timestamps need the waveform, not a container decoder.
    with wave.open(str(wav), "rb") as source:
        if source.getsampwidth() != 2:
            raise RuntimeError(f"Expected signed PCM16 narration WAV: {wav}")
        rate, channels = source.getframerate(), source.getnchannels()
        waveform = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    waveform = waveform.reshape(-1, channels).mean(axis=1)
    if rate != 16000:
        from scipy.signal import resample_poly
        divisor = math.gcd(rate, 16000)
        waveform = resample_poly(waveform, 16000 // divisor, rate // divisor).astype(np.float32)
    segments, _ = model.transcribe(waveform, language="vi", word_timestamps=True, vad_filter=False, beam_size=1)
    words = [{"word": str(w.word).strip(), "start_s": round(start_s + float(w.start), 3),
              "end_s": round(start_s + float(w.end), 3)}
             for seg in segments for w in (seg.words or []) if str(w.word).strip()]
    heard = " ".join(w["word"] for w in words)
    expected = _terms(expected_text)
    heard_fold = heard.casefold()
    flags = [{"term": term, "reason": "asr_term_not_matched", "start_s": round(start_s, 3),
              "end_s": words[-1]["end_s"] if words else round(start_s + len(waveform) / 16000, 3),
              "time_precision": "whole_shot_review_window", "requires_human_listening": True}
             for term in expected if term.casefold() not in heard_fold]
    return {"word_timings": words, "asr_text": heard, "suspected_terms": flags}


def build_voice_edit_report(folder: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Voice-led edit requires faster-whisper with word_timestamps support") from exc
    model = WhisperModel("small", device="cpu", compute_type="int8")
    shots = {}
    for shot in timeline.get("shots", []):
        sid = str(shot["id"])
        wav = folder / "audio" / f"{sid}.wav"
        result = transcribe_shot_wav(wav, str(shot.get("voice") or ""),
                                     float(shot["start_frame"]) / float(timeline["fps"]), model)
        result["wav_sha256"] = hashlib.sha256(wav.read_bytes()).hexdigest()
        shots[sid] = result
    report = {"method": "faster_whisper_small_word_timestamps", "shots": shots}
    path = folder / "reports" / "voice_edit_timeline.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
