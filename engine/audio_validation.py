"""Validate production audio with ffprobe, EBU R128, ASR, and timeline checks."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import unicodedata
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel


def words(value: str) -> list[str]:
    value = unicodedata.normalize("NFC", value.lower())
    value = value.replace("1914", "một nghìn chín trăm mười bốn").replace("25", "hai mươi lăm")
    return re.findall(r"[\wÀ-ỹ]+", value, flags=re.UNICODE)


def word_error_rate(expected: str, actual: str) -> float:
    left, right = words(expected), words(actual)
    previous = list(range(len(right) + 1))
    for row, token in enumerate(left, 1):
        current = [row]
        for column, candidate in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[column] + 1,
                               previous[column - 1] + (token != candidate)))
        previous = current
    return previous[-1] / max(1, len(left))


def probe(path: Path) -> dict:
    result = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_name,sample_rate,channels", "-of", "json", str(path),
    ], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def load_wav_16k(path: Path) -> np.ndarray:
    """Use ndarray input because PyAV 19 removed faster-whisper's metadata_errors argument."""
    with wave.open(str(path), "rb") as source:
        rate, channels, width = source.getframerate(), source.getnchannels(), source.getsampwidth()
        raw = source.readframes(source.getnframes())
    if width != 2:
        raise ValueError(f"unsupported voice sample width: {width}")
    audio = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    if rate != 16_000:
        positions = np.linspace(0, len(audio) - 1, round(len(audio) * 16_000 / rate))
        audio = np.interp(positions, np.arange(len(audio)), audio).astype(np.float32)
    return audio


def loudness(path: Path) -> dict[str, float]:
    result = subprocess.run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
        "-filter_complex", "ebur128=peak=true", "-f", "null", "NUL",
    ], capture_output=True, text=True, check=True)
    summary = result.stderr[result.stderr.rfind("Summary:"):]
    integrated = re.search(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", summary)
    lra = re.search(r"LRA:\s+(\d+(?:\.\d+)?) LU", summary)
    peak = re.search(r"Peak:\s+(-?\d+(?:\.\d+)?) dBFS", summary)
    if not (integrated and lra and peak):
        raise RuntimeError("ffmpeg ebur128 summary could not be parsed")
    return {"integrated_lufs": float(integrated.group(1)),
            "loudness_range_lu": float(lra.group(1)),
            "true_peak_dbfs": float(peak.group(1))}


def validate(episode: Path, model_name: str = "small") -> dict:
    episode = episode.resolve()
    script = json.loads((episode / "script.json").read_text(encoding="utf-8"))
    prior_path = episode / "reports" / "audio_report.json"
    prior = json.loads(prior_path.read_text(encoding="utf-8")) if prior_path.is_file() else {}
    mix = episode / "audio" / "final_mix.wav"
    media = probe(mix)
    audio_stream = media["streams"][0]
    measured_duration = float(media["format"]["duration"])
    meters = loudness(mix)

    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    transcriptions = []
    for index, line in enumerate(script["narration"], 1):
        path = episode / "audio" / "voice_parts" / f"line_{index:02d}.wav"
        segments, info = model.transcribe(load_wav_16k(path), language="vi", beam_size=5)
        transcript = " ".join(segment.text.strip() for segment in segments).strip()
        wer = word_error_rate(line["text"], transcript)
        source_probe = probe(path)
        duration = float(source_probe["format"]["duration"])
        transcriptions.append({
            "path": str(path.relative_to(episode)), "expected": line["text"],
            "transcript": transcript, "language": info.language,
            "language_probability": round(info.language_probability, 4),
            "word_error_rate": round(wer, 4), "duration_seconds": round(duration, 3),
            "start_seconds": line["start_sec"],
            "inside_declared_slot": line["start_sec"] + duration <= line["end_sec"] + .02,
        })

    checks = {
        "duration": abs(measured_duration - float(script["duration_seconds"])) <= .02,
        "sample_rate": int(audio_stream["sample_rate"]) == 48_000,
        "channels": int(audio_stream["channels"]) == 2,
        "loudness": -18 <= meters["integrated_lufs"] <= -12,
        "clipping": meters["true_peak_dbfs"] <= -1,
        "speech_intelligibility": all(item["word_error_rate"] <= .2 for item in transcriptions),
        "timeline_sync": all(item["inside_declared_slot"] for item in transcriptions),
    }
    evidence = prior.get("evidence", {})
    evidence.update({"media_probe": media, "loudness": meters,
                     "asr_model": f"faster-whisper/{model_name}", "transcriptions": transcriptions})
    report = {
        "status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
        "evidence": evidence, "voice_provider": script["voice"]["provider"],
        "voice_model": script["voice"]["model"], "voice_id": script["voice"]["voice_id"],
    }
    prior_path.parent.mkdir(exist_ok=True)
    prior_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    parser.add_argument("--model", default="small")
    args = parser.parse_args()
    print(json.dumps(validate(args.episode, args.model), ensure_ascii=False, indent=2))
