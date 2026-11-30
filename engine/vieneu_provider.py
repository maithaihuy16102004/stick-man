"""Real, local VieNeu-TTS provider for VEBAY episode packages.

This module never creates placeholder tones.  It calls the installed ``vieneu``
library, writes 16-bit PCM WAV files, measures their real duration, and records
the exact model/voice provenance beside the generated audio.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import shutil
import subprocess
import threading
import uuid
import wave
from pathlib import Path
from typing import Any

from .universal_script_parser import parse_script

SUPPORTED_MODES = ("v3nano", "v3turbo")
DEFAULT_MODE = "v3nano"
DEFAULT_VOICE = "Anh Khôi"
_ENGINES: dict[str, Any] = {}
_LOCK = threading.RLock()


class VieNeuError(RuntimeError):
    """An actionable local VieNeu-TTS configuration or synthesis error."""


def package_status() -> dict[str, Any]:
    spec = importlib.util.find_spec("vieneu")
    if spec is None:
        return {"ready": False, "provider": "vieneu", "detail": "Thiếu thư viện vieneu; chạy SETUP_VEBAY.bat"}
    try:
        version = importlib.metadata.version("vieneu")
    except importlib.metadata.PackageNotFoundError:
        version = "unknown"
    cached: list[str] = []
    try:
        from huggingface_hub import scan_cache_dir

        cached = sorted(
            repo.repo_id for repo in scan_cache_dir().repos
            if repo.repo_id in {"pnnbao-ump/VieNeu-TTS-v3-Nano", "pnnbao-ump/VieNeu-TTS-v3-Turbo"}
        )
    except Exception:
        pass
    return {
        "ready": True,
        "provider": "vieneu",
        "version": version,
        "default_mode": DEFAULT_MODE,
        "cached_models": cached,
        "detail": f"VieNeu-TTS {version} · local · {DEFAULT_MODE}",
    }


def _engine(mode: str = DEFAULT_MODE):
    if mode not in SUPPORTED_MODES:
        raise VieNeuError(f"VieNeu-TTS mode không hỗ trợ: {mode}; chọn {', '.join(SUPPORTED_MODES)}")
    status = package_status()
    if not status["ready"]:
        raise VieNeuError(status["detail"])
    with _LOCK:
        if mode not in _ENGINES:
            try:
                from vieneu import Vieneu

                kwargs = {"device": "cpu"}
                if mode == "v3turbo":
                    kwargs.update({"backend": "onnx", "precision": "fp32"})
                _ENGINES[mode] = Vieneu(mode=mode, **kwargs)
            except Exception as exc:
                raise VieNeuError(f"Không khởi tạo được VieNeu-TTS {mode}: {exc}") from exc
        return _ENGINES[mode]


def list_voices(mode: str = DEFAULT_MODE) -> list[dict[str, str]]:
    try:
        entries = _engine(mode).list_preset_voices()
    except VieNeuError:
        raise
    except Exception as exc:
        raise VieNeuError(f"Không đọc được preset voice của VieNeu-TTS {mode}: {exc}") from exc
    return [{"id": voice_id, "label": label} for label, voice_id in entries]


def _pcm16(source: Path, target: Path, speed: float) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise VieNeuError("Thiếu ffmpeg để chuẩn hóa VieNeu WAV thành PCM 16-bit")
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(source)]
    if abs(speed - 1.0) > 0.001:
        command += ["-filter:a", f"atempo={speed:.4f}"]
    command += ["-ac", "1", "-c:a", "pcm_s16le", str(target)]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise VieNeuError(f"ffmpeg không chuẩn hóa được VieNeu WAV: {result.stderr[-800:]}")


def wav_info(path: Path) -> dict[str, Any]:
    try:
        with wave.open(str(path), "rb") as source:
            frames, rate = source.getnframes(), source.getframerate()
            return {
                "duration_seconds": round(frames / rate, 3),
                "sample_rate": rate,
                "channels": source.getnchannels(),
                "sample_width": source.getsampwidth(),
            }
    except (wave.Error, OSError) as exc:
        raise VieNeuError(f"VieNeu tạo WAV không hợp lệ: {path}: {exc}") from exc


def synthesize(text: str, output: Path, *, mode: str = DEFAULT_MODE,
               voice: str = DEFAULT_VOICE, speed: float = 1.0) -> dict[str, Any]:
    text = text.strip()
    if not text:
        raise VieNeuError("Không có lời thoại để tạo giọng")
    if not 0.5 <= speed <= 2.0:
        raise VieNeuError("Tốc độ giọng phải nằm trong khoảng 0.5–2.0")
    voices = {item["id"] for item in list_voices(mode)}
    if voice not in voices:
        raise VieNeuError(f"Voice '{voice}' không tồn tại trong VieNeu-TTS {mode}")
    output.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex[:10]
    raw = output.with_name(f"{output.stem}.vieneu.{token}.raw.wav")
    normalized = output.with_name(f"{output.stem}.vieneu.{token}.pcm.wav")
    try:
        with _LOCK:
            engine = _engine(mode)
            audio = engine.infer(text=text, voice=voice, apply_watermark=True)
            engine.save(audio, raw)
        _pcm16(raw, normalized, speed)
        info = wav_info(normalized)
        if info["sample_width"] != 2:
            raise VieNeuError("VieNeu WAV phải là PCM 16-bit sau chuẩn hóa")
        normalized.replace(output)
    finally:
        raw.unlink(missing_ok=True)
        normalized.unlink(missing_ok=True)
    return {
        "path": str(output), "provider": "vieneu", "library_version": package_status().get("version"),
        "mode": mode, "voice_id": voice, "speed": speed, "text": text, **wav_info(output),
    }


def load_config(folder: Path) -> dict[str, Any]:
    path = folder / "audio" / "voice_config.json"
    defaults = {"provider": "vieneu", "mode": DEFAULT_MODE, "voice_id": DEFAULT_VOICE, "speed": 1.0}
    if path.is_file():
        values = json.loads(path.read_text(encoding="utf-8"))
        defaults.update({key: values[key] for key in defaults if key in values})
    return defaults


def save_config(folder: Path, values: dict[str, Any]) -> dict[str, Any]:
    config = load_config(folder)
    config.update(values)
    if config["provider"] != "vieneu":
        raise VieNeuError("Provider production hiện được hỗ trợ là vieneu")
    if config["mode"] not in SUPPORTED_MODES:
        raise VieNeuError(f"VieNeu-TTS mode không hỗ trợ: {config['mode']}")
    config["speed"] = float(config["speed"])
    if not 0.5 <= config["speed"] <= 2.0:
        raise VieNeuError("Tốc độ giọng phải nằm trong khoảng 0.5–2.0")
    directory = folder / "audio"
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "voice_config.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
    return config


def synthesize_episode(folder: Path) -> dict[str, Any]:
    timeline = parse_script(folder)
    config = load_config(folder)
    evidence: list[dict[str, Any]] = []
    timeline_extensions: list[dict[str, Any]] = []
    total_shots = len(timeline["shots"])
    for shot_index, shot in enumerate(timeline["shots"], start=1):
        print(f"TTS_SHOT_START {shot_index}/{total_shots} {shot['id']}", flush=True)
        output = folder / "audio" / f"{shot['id']}.wav"
        result = synthesize(shot["voice"], output, mode=config["mode"], voice=config["voice_id"], speed=config["speed"])
        slot = (shot["end_frame"] - shot["start_frame"]) / timeline["fps"]
        result["relative_path"] = output.relative_to(folder).as_posix()
        result["shot_id"] = shot["id"]
        result["slot_seconds"] = round(slot, 3)
        if result["duration_seconds"] > slot + 0.1:
            timeline_extensions.append({
                "shot_id": shot["id"],
                "voice_seconds": result["duration_seconds"],
                "declared_slot_seconds": round(slot, 3),
                "required_extension_seconds": round(result["duration_seconds"] - slot, 3),
            })
        evidence.append(result)
        print(f"TTS_SHOT {shot_index}/{total_shots} {shot['id']}", flush=True)
    manifest = {
        "status": "READY_FOR_TIMELINE_LOCK", "provider": "vieneu",
        "config": config, "shots": evidence,
        "timeline_extensions": timeline_extensions,
        "policy": "preserve spoken WAV and extend contiguous shot timeline; never truncate voice",
    }
    target = folder / "audio" / "tts_manifest.json"
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate real VieNeu-TTS WAV files for a VEBAY episode")
    parser.add_argument("episode", type=Path)
    args = parser.parse_args()
    print(json.dumps(synthesize_episode(args.episode.resolve()), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
