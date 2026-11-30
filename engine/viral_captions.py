"""Local Faster-Whisper word alignment and single-line ASS captions."""
from __future__ import annotations

import json
import re
from pathlib import Path


class CaptionDependencyError(RuntimeError):
    pass


def align_words(wav_path: Path, *, model: str = "turbo", language: str = "vi") -> list[dict]:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise CaptionDependencyError(
            "missing dependency: faster-whisper; install it locally or supply reviewed word timestamps JSON") from exc
    if not wav_path.is_file():
        raise FileNotFoundError(f"spoken WAV missing: {wav_path}")
    whisper = WhisperModel(model, device="auto", compute_type="int8")
    segments, _ = whisper.transcribe(str(wav_path), language=language, word_timestamps=True)
    words = []
    for segment in segments:
        for word in segment.words or []:
            text = str(word.word).strip()
            if text:
                words.append({"text": text, "start": float(word.start), "end": float(word.end),
                              "probability": float(word.probability)})
    if not words:
        raise RuntimeError("faster-whisper returned no word timestamps")
    return words


def semantic_draft_groups(words: list[dict], max_chars: int = 34,
                          max_duration: float = 2.8) -> list[list[dict]]:
    """Create a conservative draft; final semantic review remains required."""
    groups, current = [], []
    for word in words:
        trial = " ".join([item["text"] for item in current] + [word["text"]])
        duration = float(word["end"]) - float(current[0]["start"]) if current else 0
        boundary = bool(current and re.search(r"[.!?…,:;]$", current[-1]["text"]))
        if current and (boundary or len(trial) > max_chars or duration > max_duration):
            groups.append(current)
            current = []
        current.append(word)
    if current:
        groups.append(current)
    return groups


def _ass_time(seconds: float) -> str:
    total = max(0, round(float(seconds) * 100))
    hours, total = divmod(total, 360000)
    minutes, total = divmod(total, 6000)
    secs, centis = divmod(total, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def words_to_ass(words: list[dict], *, width: int = 1080, height: int = 1920,
                 font: str = "Arial", font_size: int = 76) -> str:
    groups = semantic_draft_groups(words)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Viral,{font},{font_size},&H00FFFFFF,&H0000D7FF,&H00101010,&H88000000,-1,0,0,0,100,100,0,0,1,7,2,2,70,70,250,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for group in groups:
        start, end = float(group[0]["start"]), float(group[-1]["end"])
        parts = []
        for word in group:
            duration_cs = max(1, round((float(word["end"]) - float(word["start"])) * 100))
            safe = str(word["text"]).replace("{", "(").replace("}", ")")
            parts.append(r"{\k" + str(duration_cs) + r"\t(0,120,\fscx116\fscy116)}" + safe)
        events.append(
            f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Viral,,0,0,0,," + " ".join(parts)
        )
    return header + "\n".join(events) + "\n"


def build_ass(wav_path: Path, output: Path, *, model: str = "turbo",
              language: str = "vi", width: int = 1080, height: int = 1920) -> dict:
    words = align_words(wav_path, model=model, language=language)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(words_to_ass(words, width=width, height=height), encoding="utf-8-sig")
    sidecar = output.with_suffix(".words.json")
    sidecar.write_text(json.dumps({"method": "faster-whisper", "model": model,
                                   "language": language, "semantic_review": "PENDING",
                                   "words": words}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ass": str(output), "words": str(sidecar), "count": len(words),
            "semantic_review": "PENDING"}

