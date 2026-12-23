"""Real, local VieNeu-TTS provider for VEBAY episode packages.

This module never creates placeholder tones.  It calls the installed ``vieneu``
library, writes 16-bit PCM WAV files, measures their real duration, and records
the exact model/voice provenance beside the generated audio.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import threading
import time
import unicodedata
import uuid
import wave
from pathlib import Path
from typing import Any

import numpy as np

from .universal_script_parser import parse_script

SUPPORTED_MODES = ("v3nano", "v3turbo")
DEFAULT_MODE = "v3turbo"
OWNER_VOICE_ID = "Phất Bậy"
OWNER_VOICE_DISPLAY = "Giọng chính chủ (Phất Bậy)"
OWNER_VOICE_PROFILE = "owner_cloned_v3turbo"
BUILTIN_PRESET_VOICE = "Hải Đăng"
DEFAULT_VOICE = OWNER_VOICE_ID
OWNER_VOICE_ALIASES: frozenset[str] = frozenset({
    OWNER_VOICE_ID,
    OWNER_VOICE_DISPLAY,
    OWNER_VOICE_PROFILE,
    "owner_cloned_voice",
    BUILTIN_PRESET_VOICE,
})
OWNER_MOOD_PROFILES: tuple[str, ...] = ("hook", "story", "finale")
OPTIONAL_MOOD_PROFILES: tuple[str, ...] = ("climax",)
ALL_OWNER_MOOD_PROFILES: tuple[str, ...] = ("hook", "climax", "story", "finale")
_OWNER_MOOD_PRIORITY: dict[str, tuple[str, ...]] = {
    "hook": ("hook", "climax", "story", "default", "finale"),
    "climax": ("climax", "hook", "story", "default", "finale"),
    "story": ("story", "default", "finale", "hook", "climax"),
    "finale": ("finale", "story", "default", "hook", "climax"),
}
EXPRESSIVE_VERSION = "v23_1_keyword_pause"
PHONETIC_ENGINE_VERSION = "v23_4_broadcast_warm_2_5"
OWNER_DEFAULT_REF_TEXT = (
    "67 tỷ đô cho 1.541 km đường sắt, 350 km mỗi giờ của Việt Nam, "
    "siêu tuyến nối thẳng từ Hà Nội vào tới Thành phố Hồ Chí Minh, đi qua 15 tỉnh thành."
)
BROADCAST_PRESENCE_FILTERS: tuple[str, ...] = (
    "highpass=f=75",
    "equalizer=f=135:width_type=o:width=1.0:g=-3.8",
    "equalizer=f=290:width_type=o:width=1.1:g=-4.8",
    "equalizer=f=1800:width_type=o:width=1.2:g=1.8",
    "equalizer=f=3600:width_type=o:width=1.2:g=3.8",
    "deesser=i=0.18:m=0.35:f=0.5:s=o",
    "acompressor=threshold=-20dB:ratio=2.5:attack=15:release=160:makeup=1.0:knee=4",
    "alimiter=limit=0.891:attack=3:release=45:level=false",
)
DEFAULT_PAUSE_PARAMS: dict[str, Any] = {
    "shock_pause_min_sec": 0.15,
    "shock_pause_default_sec": 0.16,
    "shock_pause_long_sec": 0.18,
    "shock_pause_max_sec": 0.20,
    "max_shock_pauses_per_sentence": 2,
    "max_shot_pause_overhead_sec": 0.52,
}
ROOT = Path(__file__).resolve().parents[1]
V3_TURBO_ONNX = ROOT / "cache" / "vieneu_v3turbo_onnx_update"
V3_CODEC_ONNX = ROOT / "cache" / "moss_audio_tokenizer_onnx"
TTS_CACHE_DIR = ROOT / "cache" / "vieneu_tts_wavs"
_OWNER_META_NAME = "owner_voice.json"
_RESTORE_HAIDANG_MARKER = ".restore_haidang_mode"
_TTS_CACHE_MAX_FILES = 240
_STATUS_CACHE_TTL_SEC = 60.0
_STATUS_CACHE: tuple[float, str, dict[str, Any]] | None = None
_VOICES_CACHE: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
_ENGINES: dict[str, Any] = {}
_ENGINE_OWNER_SIG: dict[tuple[str, int], str] = {}
_LOCK = threading.RLock()


def _owner_voice_dir() -> Path:
    raw = str(os.environ.get("VEBAY_OWNER_VOICE_DIR") or "").strip()
    base = Path(raw) if raw else (ROOT / "cache" / "vieneu_owner_voice")
    if _is_link_or_junction(base.parent) or (base.exists() and _is_link_or_junction(base)):
        raise VieNeuError("Thư mục owner voice không an toàn")
    return base.resolve()


def _safe_owner_file(name: str) -> Path | None:
    base = _owner_voice_dir()
    cand = base / name
    if _is_link_or_junction(cand):
        return None
    try:
        resolved = cand.resolve()
    except OSError:
        return None
    if not resolved.is_relative_to(base):
        return None
    return resolved


def _env_allow_preset_fallback() -> bool:
    return os.environ.get("VEBAY_ALLOW_PRESET_FALLBACK", "").strip().lower() in {"1", "true", "yes"}


def is_owner_voice_id(voice_id: Any) -> bool:
    return str(voice_id or "").strip() in OWNER_VOICE_ALIASES


def is_preset_haidang_restored() -> bool:
    marker = _safe_owner_file(_RESTORE_HAIDANG_MARKER)
    return bool(marker and marker.is_file() and _load_owner_meta() is None)


def default_voice_id() -> str:
    return BUILTIN_PRESET_VOICE if is_preset_haidang_restored() else OWNER_VOICE_ID


def _load_owner_meta() -> dict[str, Any] | None:
    meta_p = _safe_owner_file(_OWNER_META_NAME)
    if not meta_p or not meta_p.is_file():
        return None
    try:
        data = json.loads(meta_p.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data.get("active"):
            return None
        return data
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return None


def _profile_filenames(profile_key: str) -> dict[str, str]:
    key = str(profile_key or "default").strip().lower()
    if key == "default":
        return {
            "npz": "owner_v3turbo.npz",
            "ref_wav": "owner_ref.wav",
            "prompt_wav": "owner_ref_prompt.wav",
            "raw_stem": "owner_raw_source",
        }
    if key not in ALL_OWNER_MOOD_PROFILES:
        raise VieNeuError(f"Mood giọng clone không hợp lệ: {profile_key}")
    return {
        "npz": f"owner_{key}.npz",
        "ref_wav": f"owner_ref_{key}.wav",
        "prompt_wav": f"owner_ref_{key}_prompt.wav",
        "raw_stem": f"owner_raw_{key}",
    }


def _active_owner_profiles(meta: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    data = meta if meta is not None else _load_owner_meta()
    if not data:
        return {}
    out: dict[str, dict[str, Any]] = {}
    profiles = data.get("profiles")
    if isinstance(profiles, dict) and profiles:
        for key in (*ALL_OWNER_MOOD_PROFILES, "default"):
            entry = profiles.get(key)
            if not isinstance(entry, dict):
                continue
            npz_name = str(entry.get("npz") or _profile_filenames(key)["npz"])
            npz_p = _safe_owner_file(npz_name)
            if npz_p and npz_p.is_file():
                out[key] = {**entry, "npz": npz_name}
        return out
    turbo_p = _safe_owner_file("owner_v3turbo.npz")
    if turbo_p and turbo_p.is_file() and data.get("ref_sha256"):
        out["default"] = {
            "npz": "owner_v3turbo.npz",
            "ref_wav": "owner_ref.wav",
            "ref_sha256": str(data.get("ref_sha256") or ""),
            "ref_duration_sec": float(data.get("ref_duration_sec") or 0.0),
            "prompt_duration_sec": float(data.get("prompt_duration_sec") or 0.0),
        }
    return out


def _owner_voice_sha256() -> str:
    active = _active_owner_profiles()
    if not active:
        return ""
    if list(active.keys()) == ["default"]:
        return str(active["default"].get("ref_sha256") or "")
    pairs = sorted((k, str(v.get("ref_sha256") or "")) for k, v in active.items())
    return hashlib.sha256("|".join(f"{k}:{sha}" for k, sha in pairs).encode("utf-8")).hexdigest()


def select_owner_mood(text: str, expressive_profile: str = "", vo_spec: dict[str, Any] | None = None) -> str:
    """Route a narration beat to hook / climax / story / finale owner voice profile."""
    if isinstance(vo_spec, dict) and vo_spec.get("mood"):
        m = str(vo_spec.get("mood") or "").strip().lower()
        if m == "climax":
            return "climax"
        if m == "hook":
            return "hook"
        if m == "finale":
            return "finale"
        if m == "story":
            return "story"
    prof = str(expressive_profile or "").strip().lower()
    if prof == "urgent_climax":
        return "climax"
    if prof == "hook_engaging":
        return "hook"
    if prof in {"finale_payoff", "question_hook"} or str(text or "").strip().endswith("?"):
        return "finale"
    return "story"


def _resolve_owner_mood_profile(requested_mood: str) -> dict[str, Any] | None:
    """Resolve active owner NPZ embedding for a mood, checking ref_{mood}.wav/.txt or owner_ref_prompt.wav."""
    active = _active_owner_profiles()
    if not active:
        return None
    req = str(requested_mood or "story").strip().lower()
    if req not in _OWNER_MOOD_PRIORITY:
        req = "story"
    ref_mood_wav = _safe_owner_file(f"ref_{req}.wav")
    ref_mood_txt = _safe_owner_file(f"ref_{req}.txt") or _safe_owner_file(f"huy_{req}.txt")
    fallback_prompt = _safe_owner_file("owner_ref_prompt.wav") or _safe_owner_file("owner_ref.wav")
    prompt_txt_val = ""
    if ref_mood_txt and ref_mood_txt.is_file():
        prompt_txt_val = " ".join(ref_mood_txt.read_text(encoding="utf-8", errors="ignore").split()).strip()
    for cand in _OWNER_MOOD_PRIORITY[req]:
        info = active.get(cand)
        if not info:
            continue
        npz_p = _safe_owner_file(str(info.get("npz") or ""))
        if not npz_p or not npz_p.is_file():
            continue
        try:
            with np.load(str(npz_p)) as z:
                emb = np.asarray(z["speaker_emb"], dtype=np.float32)
                codes = np.asarray(z["codes"], dtype=np.int64) if "codes" in z else None
            return {
                "requested_mood": req,
                "resolved_mood": cand,
                "npz_name": npz_p.name,
                "ref_sha256": str(info.get("ref_sha256") or ""),
                "prompt_duration_sec": float(info.get("prompt_duration_sec") or 0.0),
                "ref_prompt_wav": str(ref_mood_wav) if (ref_mood_wav and ref_mood_wav.is_file()) else (str(fallback_prompt) if (fallback_prompt and fallback_prompt.is_file()) else ""),
                "ref_prompt_text": prompt_txt_val or str(info.get("ref_text") or ""),
                "needs_ref_encode": bool(cand != req and ref_mood_wav and ref_mood_wav.is_file()),
                "speaker_emb": emb,
                "codes": codes,
            }
        except (OSError, KeyError, ValueError):
            continue
    return None


def _validate_owner_npz(npz_path: Path) -> tuple[np.ndarray, np.ndarray | None]:
    if not npz_path.is_file():
        raise VieNeuError(f"Thiếu file giọng chính chủ: {npz_path.name}")
    try:
        with np.load(str(npz_path)) as z:
            emb = np.asarray(z["speaker_emb"], dtype=np.float32)
            codes = np.asarray(z["codes"], dtype=np.int64) if "codes" in z else None
    except (OSError, KeyError, ValueError, EOFError) as exc:
        raise VieNeuError(f"Lỗi nạp file giọng chính chủ {npz_path.name}: {exc}") from exc
    if emb.size == 0 or not bool(np.all(np.isfinite(emb))):
        raise VieNeuError(f"Đặc trưng speaker_emb trong {npz_path.name} bị hỏng hoặc rỗng")
    return emb, codes


def owner_voice_status() -> dict[str, Any]:
    """Return active 1-file or 3-mood owner voice inventory (without loading ONNX weights)."""
    active = _active_owner_profiles()
    sha = _owner_voice_sha256()
    turbo_p = _safe_owner_file("owner_v3turbo.npz")
    turbo_present = bool(turbo_p and turbo_p.is_file())
    restored = is_preset_haidang_restored()
    owner_active = bool(active and sha and turbo_present)
    three_ready = all(
        (m in active) or ((_safe_owner_file(f"ref_{m}.wav") is not None) and _safe_owner_file(f"ref_{m}.wav").is_file())
        for m in OWNER_MOOD_PROFILES
    )
    return {
        "owner_voice_active": owner_active,
        "owner_voice_locked": not restored,
        "owner_v3turbo_present": turbo_present,
        "voice_id": OWNER_VOICE_ID if not restored else BUILTIN_PRESET_VOICE,
        "voice_display": OWNER_VOICE_DISPLAY if owner_active else (BUILTIN_PRESET_VOICE if restored else OWNER_VOICE_DISPLAY),
        "voice_profile": OWNER_VOICE_PROFILE if owner_active else ("licensed_preset_haidang" if restored else "missing_owner_voice"),
        "phonetic_engine": PHONETIC_ENGINE_VERSION,
        "ref_sha256": sha,
        "owner_voice_sha256": sha,
        "three_mood_ready": three_ready,
        "active_profiles": list(active.keys()),
        "profiles": active,
        "restored_builtin_haidang": restored,
    }


def require_owner_voice(
    mode: str = DEFAULT_MODE,
    *,
    allow_preset_fallback: bool | None = None,
) -> dict[str, Any]:
    """Fail-fast gate ensuring owner voice (owner_v3turbo.npz / 3 moods) is loaded unless explicitly overridden."""
    eff_fallback = _env_allow_preset_fallback() if allow_preset_fallback is None else bool(allow_preset_fallback)
    if is_preset_haidang_restored():
        return {
            "owner_voice_active": False,
            "voice_id": BUILTIN_PRESET_VOICE,
            "voice_display": BUILTIN_PRESET_VOICE,
            "voice_profile": "licensed_preset_haidang",
            "phonetic_engine": PHONETIC_ENGINE_VERSION,
            "ref_sha256": "",
            "three_mood_ready": False,
            "active_profiles": [],
            "preset_fallback_used": True,
            "restored_builtin_haidang": True,
        }
    meta = _load_owner_meta()
    active = _active_owner_profiles(meta)
    turbo_p = _safe_owner_file("owner_v3turbo.npz")
    sha = _owner_voice_sha256()
    err_reason: str | None = None
    if not meta or not active or not sha:
        err_reason = "Thiếu cấu hình/dữ liệu giọng chính chủ trong cache/vieneu_owner_voice/owner_voice.json"
    elif not turbo_p or not turbo_p.is_file():
        err_reason = "Thiếu file cache/vieneu_owner_voice/owner_v3turbo.npz của Giọng chính chủ (Phất Bậy)"
    else:
        try:
            _validate_owner_npz(turbo_p)
            for key, entry in active.items():
                npz_p = _safe_owner_file(str(entry.get("npz") or _profile_filenames(key)["npz"]))
                if not npz_p:
                    raise VieNeuError(f"Đường dẫn profile '{key}' không an toàn")
                _validate_owner_npz(npz_p)
        except VieNeuError as exc:
            err_reason = str(exc)

    if err_reason:
        if eff_fallback:
            return {
                "owner_voice_active": False,
                "voice_id": BUILTIN_PRESET_VOICE,
                "voice_display": BUILTIN_PRESET_VOICE,
                "voice_profile": "licensed_preset_haidang",
                "phonetic_engine": PHONETIC_ENGINE_VERSION,
                "ref_sha256": "",
                "three_mood_ready": False,
                "active_profiles": [],
                "preset_fallback_used": True,
                "restored_builtin_haidang": False,
                "fallback_reason": err_reason,
            }
        raise VieNeuError(
            f"{err_reason}. Chặn silent fallback về preset '{BUILTIN_PRESET_VOICE}'! "
            "Hãy nạp lại bằng tools/clone_my_voice.py hoặc truyền rõ --allow-preset-fallback / --restore-haidang."
        )

    if mode == "v3nano":
        _ensure_nano_owner_embedding()

    return {
        "owner_voice_active": True,
        "voice_id": OWNER_VOICE_ID,
        "voice_display": OWNER_VOICE_DISPLAY,
        "voice_profile": OWNER_VOICE_PROFILE,
        "phonetic_engine": PHONETIC_ENGINE_VERSION,
        "ref_sha256": sha,
        "three_mood_ready": all(m in active for m in OWNER_MOOD_PROFILES),
        "active_profiles": list(active.keys()),
        "preset_fallback_used": False,
        "restored_builtin_haidang": False,
    }


def owner_voice_audit_fields(*, voice_source: str | None = None, owner_sha: str | None = None) -> dict[str, Any]:
    """Return canonical audit metadata describing active owner or explicit preset voice."""
    status = owner_voice_status()
    is_owner = (
        bool(status["owner_voice_active"])
        if voice_source is None
        else str(voice_source) == "owner_cloned_voice"
    )
    sha = str(owner_sha if owner_sha is not None else (status["ref_sha256"] if is_owner else "") or "")
    return {
        "owner_voice_active": bool(is_owner),
        "voice_id": OWNER_VOICE_ID if is_owner else BUILTIN_PRESET_VOICE,
        "voice_label": OWNER_VOICE_DISPLAY if is_owner else BUILTIN_PRESET_VOICE,
        "voice_profile": OWNER_VOICE_PROFILE if is_owner else "licensed_preset_haidang",
        "phonetic_engine": PHONETIC_ENGINE_VERSION,
        "ref_sha256": sha,
        "three_mood_ready": bool(status["three_mood_ready"]) if is_owner else False,
        "active_profiles": list(status["active_profiles"]) if is_owner else [],
    }


def write_voice_audit_report(
    folder: Path,
    *,
    manifest: dict[str, Any] | None = None,
    preset: str | None = None,
    extra: dict[str, Any] | None = None,
) -> Path:
    """Write <episode>/reports/Audit_Report.md recording original owner-voice provenance."""
    folder = Path(folder)
    if manifest is None:
        mpath = folder / "audio" / "tts_manifest.json"
        if mpath.is_file():
            try:
                manifest = json.loads(mpath.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                manifest = {}
    manifest = manifest if isinstance(manifest, dict) else {}
    src_hint = None
    if "owner_voice_active" in manifest:
        src_hint = "owner_cloned_voice" if manifest.get("owner_voice_active") else "licensed_preset"
    elif manifest.get("shots"):
        first_src = (manifest["shots"][0] or {}).get("voice_source") if isinstance(manifest["shots"][0], dict) else None
        if first_src:
            src_hint = str(first_src)
    sha_hint = manifest.get("ref_sha256") or manifest.get("owner_voice_sha256")
    prov = owner_voice_audit_fields(voice_source=src_hint, owner_sha=str(sha_hint or "") if sha_hint else None)
    if "owner_voice_active" in manifest:
        prov["owner_voice_active"] = bool(manifest["owner_voice_active"])
    if manifest.get("voice_profile"):
        prov["voice_profile"] = str(manifest["voice_profile"])
    if manifest.get("phonetic_engine"):
        prov["phonetic_engine"] = str(manifest["phonetic_engine"])
    if manifest.get("ref_sha256"):
        prov["ref_sha256"] = str(manifest["ref_sha256"])

    rep_dir = folder / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    target = rep_dir / "Audit_Report.md"
    bool_str = "true" if prov["owner_voice_active"] else "false"
    lines = [
        f"# VEBAY Production Audit Report — {folder.name}",
        "",
        "## Provenance Giọng Đọc & Nội Dung Gốc",
        f"- owner_voice_active = {bool_str}",
        f'- voice_profile = "{prov["voice_profile"]}"',
        f'- phonetic_engine = "{prov["phonetic_engine"]}"',
        f'- ref_sha256 = "{prov["ref_sha256"]}"',
        f'- voice_id = "{prov["voice_id"]}" ({prov["voice_label"]})',
        f'- three_mood_ready = {"true" if prov["three_mood_ready"] else "false"}',
        f'- active_profiles = {", ".join(prov["active_profiles"]) or "none"}',
    ]
    if preset:
        lines.append(f'- preset = "{preset}"')
    if extra:
        lines.extend(["", "## Render Metrics"])
        for k, v in extra.items():
            lines.append(f"- {k} = {json.dumps(v, ensure_ascii=False)}")
    lines.extend([
        "",
        "```json",
        json.dumps(prov, ensure_ascii=False, indent=2),
        "```",
        "",
    ])
    tmp = target.with_name(f".{target.stem}.{uuid.uuid4().hex[:8]}.tmp.md")
    try:
        tmp.write_text("\n".join(lines), encoding="utf-8")
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def _slice_phrase_locked_ref_prompt(
    clean_ref_wav: Path,
    prompt_wav: Path,
    *,
    min_sec: float = 8.0,
    max_sec: float = 12.0,
) -> dict[str, Any]:
    """Slice a clean 8-12s reference clip cut strictly at a sentence silence valley (never mid-word)."""
    with wave.open(str(clean_ref_wav), "rb") as src_w:
        sr = int(src_w.getframerate() or 44100)
        ch = int(src_w.getnchannels() or 1)
        sw = int(src_w.getsampwidth() or 2)
        raw_bytes = src_w.readframes(src_w.getnframes())
    if ch != 1 or sw != 2 or sr <= 0:
        raise VieNeuError(f"File ref WAV phải là mono PCM16: {clean_ref_wav}")
    pcm = np.frombuffer(raw_bytes, dtype="<i2").astype(np.float32) / 32768.0
    dur_s = pcm.size / float(sr)
    if dur_s <= max_sec:
        _copy_atomic(clean_ref_wav, prompt_wav)
        return {"prompt_duration_sec": round(dur_s, 3), "cut_method": "full_clip_complete_phrase"}

    hop = max(1, int(round(0.010 * sr)))  # 10 ms grid
    n_frames = pcm.size // hop
    if n_frames < 80:
        _copy_atomic(clean_ref_wav, prompt_wav)
        return {"prompt_duration_sec": round(dur_s, 3), "cut_method": "full_clip_complete_phrase"}
    fmat = pcm[: n_frames * hop].reshape(n_frames, hop)
    e10 = np.mean(fmat * fmat, axis=1)
    e20 = e10.copy()
    e20[1:] = 0.5 * (e10[:-1] + e10[1:])
    rms_db = 10.0 * np.log10(np.maximum(e20, 1e-12))

    p85_db = float(np.percentile(rms_db, 85))
    p15_db = float(np.percentile(rms_db, 15))
    valley_thr_db = min(p85_db - 11.0, max(p15_db + 4.0, p85_db - 16.0, -40.0))

    min_sample = int(np.ceil(min_sec * sr))
    max_sample = min(pcm.size, int(np.floor(max_sec * sr)))
    i_min = max(0, int(np.ceil(min_sec * sr / hop)))
    i_max = min(n_frames - 1, int(np.floor(max_sec * sr / hop)))

    def _find_best_run(min_run_frames: int) -> tuple[int, int] | None:
        best: tuple[float, int, int] | None = None
        fi = i_min
        while fi <= i_max:
            if rms_db[fi] > valley_thr_db:
                fi += 1
                continue
            r0 = fi
            while fi <= i_max and rms_db[fi] <= valley_thr_db:
                fi += 1
            r1 = fi - 1
            r_len = r1 - r0 + 1
            if r_len >= min_run_frames:
                run_dur = r_len * (hop / float(sr))
                mean_db = float(np.mean(rms_db[r0 : r1 + 1]))
                score = run_dur * 100.0 + (valley_thr_db - mean_db) * 2.5
                if best is None or score > best[0]:
                    best = (score, r0, r1)
        return (best[1], best[2]) if best is not None else None

    cut_method = "phrase_silence_valley"
    run = _find_best_run(6) or _find_best_run(3)
    if run is not None:
        r0, r1 = run
        cut_sample = int(round((r0 + 0.60 * (r1 - r0 + 1)) * hop))
    else:
        cut_method = "deepest_rms_minimum_in_window"
        win_f = 7
        kernel = np.ones(win_f, dtype=np.float32) / float(win_f)
        smooth_e = np.convolve(e20, kernel, mode="same")
        search_a = max(i_min + 1, min(i_max, int(round((min_sec + 0.10) * sr / hop))))
        search_b = max(search_a, min(i_max, int(round((max_sec - 0.05) * sr / hop))))
        min_idx = search_a + int(np.argmin(smooth_e[search_a : search_b + 1]))
        cut_sample = int(round(min_idx * hop))

    cut_sample = max(min_sample, min(max_sample, cut_sample))
    zc_rad = min(int(round(0.005 * sr)), max(1, (cut_sample - min_sample)))
    z_a = max(min_sample, cut_sample - zc_rad)
    z_b = min(max_sample, cut_sample + zc_rad)
    if z_b > z_a:
        local_idx = z_a + int(np.argmin(np.abs(pcm[z_a:z_b])))
        cut_sample = max(min_sample, min(max_sample, local_idx))

    sliced = pcm[:cut_sample].copy()
    fade_n = min(int(round(0.018 * sr)), sliced.size // 8)
    if fade_n > 0:
        fade = 0.5 * (1.0 + np.cos(np.pi * np.arange(fade_n, dtype=np.float32) / float(fade_n)))
        sliced[-fade_n:] *= fade
    pcm_out = np.clip(np.round(sliced * 32767.0), -32768, 32767).astype("<i2")

    prompt_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp = prompt_wav.with_name(f".{prompt_wav.stem}.{uuid.uuid4().hex[:8]}.prompt.wav")
    try:
        with wave.open(str(tmp), "wb") as dst_w:
            dst_w.setnchannels(1)
            dst_w.setsampwidth(2)
            dst_w.setframerate(sr)
            dst_w.writeframes(pcm_out.tobytes())
        os.replace(tmp, prompt_wav)
    finally:
        tmp.unlink(missing_ok=True)
    return {
        "prompt_duration_sec": round(sliced.size / float(sr), 3),
        "cut_method": cut_method,
    }


def _slice_phrase_window(
    clean_ref_wav: Path,
    out_wav: Path,
    *,
    target_start_sec: float,
    target_end_sec: float,
    min_dur_sec: float = 5.2,
    max_dur_sec: float = 7.4,
) -> dict[str, Any]:
    """Extract a phrase-bounded sub-window inside a clean 44.1 kHz ref WAV, snapping both edges to silence valleys."""
    with wave.open(str(clean_ref_wav), "rb") as src_w:
        sr = int(src_w.getframerate() or 44100)
        ch = int(src_w.getnchannels() or 1)
        sw = int(src_w.getsampwidth() or 2)
        raw_bytes = src_w.readframes(src_w.getnframes())
    if ch != 1 or sw != 2 or sr <= 0:
        raise VieNeuError(f"File ref WAV phải là mono PCM16: {clean_ref_wav}")
    pcm = np.frombuffer(raw_bytes, dtype="<i2").astype(np.float32) / 32768.0
    dur_s = pcm.size / float(sr)
    if dur_s <= max_dur_sec and target_start_sec <= 0.15:
        _copy_atomic(clean_ref_wav, out_wav)
        return {
            "prompt_duration_sec": round(dur_s, 3),
            "window_start_sec": 0.0,
            "window_end_sec": round(dur_s, 3),
            "cut_method": "full_clip_complete_phrase",
        }

    hop = max(1, int(round(0.010 * sr)))
    n_frames = pcm.size // hop
    if n_frames < 80:
        _copy_atomic(clean_ref_wav, out_wav)
        return {
            "prompt_duration_sec": round(dur_s, 3),
            "window_start_sec": 0.0,
            "window_end_sec": round(dur_s, 3),
            "cut_method": "full_clip_complete_phrase",
        }
    fmat = pcm[: n_frames * hop].reshape(n_frames, hop)
    e10 = np.mean(fmat * fmat, axis=1)
    e20 = e10.copy()
    e20[1:] = 0.5 * (e10[:-1] + e10[1:])
    rms_db = 10.0 * np.log10(np.maximum(e20, 1e-12))

    p85_db = float(np.percentile(rms_db, 85))
    p15_db = float(np.percentile(rms_db, 15))
    valley_thr_db = min(p85_db - 11.0, max(p15_db + 4.0, p85_db - 16.0, -40.0))

    def _pick_valley_sample(search_a_s: float, search_b_s: float, pos_frac: float) -> tuple[int, str]:
        lo_s = max(0.0, min(dur_s, search_a_s))
        hi_s = max(lo_s, min(dur_s, search_b_s))
        i_a = max(0, int(np.ceil(lo_s * sr / hop)))
        i_b = min(n_frames - 1, int(np.floor(hi_s * sr / hop)))
        best_run: tuple[float, int, int] | None = None
        for min_run in (6, 3):
            fi = i_a
            while fi <= i_b:
                if rms_db[fi] > valley_thr_db:
                    fi += 1
                    continue
                r0 = fi
                while fi <= i_b and rms_db[fi] <= valley_thr_db:
                    fi += 1
                r1 = fi - 1
                if (r1 - r0 + 1) >= min_run:
                    run_dur = (r1 - r0 + 1) * (hop / float(sr))
                    mean_db = float(np.mean(rms_db[r0 : r1 + 1]))
                    score = run_dur * 100.0 + (valley_thr_db - mean_db)
                    if best_run is None or score > best_run[0]:
                        best_run = (score, r0, r1)
            if best_run is not None:
                break
        if best_run is not None:
            _, r0, r1 = best_run
            samp = int(round((r0 + pos_frac * (r1 - r0 + 1)) * hop))
            method = "phrase_silence_valley"
        else:
            kernel = np.ones(7, dtype=np.float32) / 7.0
            smooth_e = np.convolve(e20, kernel, mode="same")
            min_idx = i_a + int(np.argmin(smooth_e[i_a : max(i_a + 1, i_b + 1)])) if i_b >= i_a else i_a
            samp = int(round(min_idx * hop))
            method = "deepest_rms_minimum_in_window"
        min_samp = int(round(lo_s * sr))
        max_samp = max(min_samp, min(pcm.size, int(round(hi_s * sr))))
        samp = max(min_samp, min(max_samp, samp))
        zc_rad = min(int(round(0.005 * sr)), max(0, samp - min_samp), max(0, max_samp - samp))
        if zc_rad > 2:
            samp = (samp - zc_rad) + int(np.argmin(np.abs(pcm[samp - zc_rad : samp + zc_rad])))
        return max(min_samp, min(max_samp, samp)), method

    if target_start_sec <= 0.15:
        start_sample, start_method = 0, "clip_start"
    else:
        max_start_s = max(0.0, dur_s - min_dur_sec)
        start_sample, start_method = _pick_valley_sample(
            max(0.0, target_start_sec - 1.3),
            min(max_start_s, target_start_sec + 1.3),
            0.40,
        )
    start_s = start_sample / float(sr)

    valid_end_lo = min(dur_s, start_s + min_dur_sec)
    valid_end_hi = min(dur_s, start_s + max_dur_sec)
    if target_end_sec >= dur_s - 0.15 and (dur_s - start_s) <= max_dur_sec:
        end_sample, end_method = pcm.size, "clip_end"
    else:
        cand_lo = max(valid_end_lo, target_end_sec - 1.3)
        cand_hi = min(valid_end_hi, target_end_sec + 1.3)
        if cand_hi < cand_lo + 0.15:
            cand_lo, cand_hi = valid_end_lo, valid_end_hi
        end_sample, end_method = _pick_valley_sample(cand_lo, cand_hi, 0.60)

    if end_sample <= start_sample + round(1.5 * sr):
        end_sample = min(pcm.size, start_sample + round(max_dur_sec * sr))
    sliced = pcm[start_sample:end_sample].copy()
    fade_n = min(int(round(0.018 * sr)), sliced.size // 8)
    if fade_n > 0:
        if start_sample > 0:
            fade_in = 0.5 * (1.0 - np.cos(np.pi * np.arange(fade_n, dtype=np.float32) / float(fade_n)))
            sliced[:fade_n] *= fade_in
        if end_sample < pcm.size:
            fade_out = 0.5 * (1.0 + np.cos(np.pi * np.arange(fade_n, dtype=np.float32) / float(fade_n)))
            sliced[-fade_n:] *= fade_out
    pcm_out = np.clip(np.round(sliced * 32767.0), -32768, 32767).astype("<i2")

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_wav.with_name(f".{out_wav.stem}.{uuid.uuid4().hex[:8]}.win.wav")
    try:
        with wave.open(str(tmp), "wb") as dst_w:
            dst_w.setnchannels(1)
            dst_w.setsampwidth(2)
            dst_w.setframerate(sr)
            dst_w.writeframes(pcm_out.tobytes())
        os.replace(tmp, out_wav)
    finally:
        tmp.unlink(missing_ok=True)
    return {
        "prompt_duration_sec": round(sliced.size / float(sr), 3),
        "window_start_sec": round(start_sample / float(sr), 3),
        "window_end_sec": round(end_sample / float(sr), 3),
        "cut_method": end_method if end_method != "clip_end" else start_method,
    }


def _condition_mood_prompt_prosody(src_wav: Path, dst_wav: Path, mood: str) -> None:
    """Copy natural clean Northern PCM for RVQ ref_codes so dialect stays 100% locked."""
    del mood
    _copy_atomic(src_wav, dst_wav)


def _prepare_clean_reference_wav(source_audio: Path, dst_wav: Path) -> dict[str, Any]:
    if not source_audio.is_file() or _is_link_or_junction(source_audio):
        raise VieNeuError(f"Không tìm thấy file audio mẫu: {source_audio}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise VieNeuError("Thiếu ffmpeg để chuẩn hóa audio mẫu sang PCM WAV 48 kHz")
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    raw_tmp = dst_wav.with_name(f".{dst_wav.stem}.{uuid.uuid4().hex[:8]}.raw.wav")
    tmp = dst_wav.with_name(f".{dst_wav.stem}.{uuid.uuid4().hex[:8]}.tmp.wav")
    try:
        cmd = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(source_audio),
            "-vn",
            "-filter:a", (
                "highpass=f=85,"
                "equalizer=f=135:width_type=o:width=1.1:g=-4.5,"
                "equalizer=f=285:width_type=o:width=1.2:g=-5.0,"
                "equalizer=f=2200:width_type=o:width=1.3:g=2.0,"
                "equalizer=f=3800:width_type=o:width=1.2:g=2.5"
            ),
            "-t", "40",
            "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le",
            str(raw_tmp),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode or not raw_tmp.is_file() or raw_tmp.stat().st_size <= 44:
            raise VieNeuError(f"Không đọc/chuyển đổi được file audio mẫu: {res.stderr[-500:]}")
        with wave.open(str(raw_tmp), "rb") as src_w:
            sr = int(src_w.getframerate() or 48000)
            raw_bytes = src_w.readframes(src_w.getnframes())
        pcm = np.frombuffer(raw_bytes, dtype="<i2").astype(np.float32) / 32768.0
        if pcm.size < sr * 3:
            raise VieNeuError(f"File giọng mẫu quá ngắn ({pcm.size / max(1, sr):.1f}s); cần ghi âm rõ tiếng ít nhất 5–25 giây.")

        frame_len = max(1, int(round(0.025 * sr)))
        n_frames = pcm.size // frame_len
        trimmed = pcm
        if n_frames >= 12:
            fmat = pcm[:n_frames * frame_len].reshape(n_frames, frame_len)
            rms = np.sqrt(np.mean(fmat * fmat, axis=1))
            frame_db = 20.0 * np.log10(np.maximum(rms, 1e-7))
            p10 = float(np.percentile(frame_db, 10))
            p90 = float(np.percentile(frame_db, 90))
            thr_db = max(p10 + 8.5, p90 - 21.0, -41.0)
            active = np.flatnonzero(frame_db >= thr_db)
            if active.size >= 4:
                f_start = int(active[0])
                f_end = int(active[-1])
                pad_pre = int(round(0.035 * sr))
                pad_post = int(round(0.045 * sr))
                keep_start = max(0, f_start * frame_len - pad_pre)
                keep_end = min(pcm.size, (f_end + 1) * frame_len + pad_post)
                # Compact internal silence runs > 0.45s (18 frames) down to 0.22s cleanly
                max_gap_frames = 18
                half_keep_samples = int(round(0.11 * sr))
                fade_gap_n = min(int(round(0.012 * sr)), half_keep_samples)
                pieces: list[np.ndarray] = []
                cur_s = keep_start
                fi = f_start
                while fi <= f_end:
                    if frame_db[fi] >= thr_db:
                        fi += 1
                        continue
                    g0 = fi
                    while fi <= f_end and frame_db[fi] < thr_db:
                        fi += 1
                    g1 = fi - 1
                    if (g1 - g0 + 1) > max_gap_frames:
                        cut_left = min(keep_end, g0 * frame_len + half_keep_samples)
                        cut_right = max(cut_left, (g1 + 1) * frame_len - half_keep_samples)
                        if cut_left > cur_s:
                            seg_l = pcm[cur_s:cut_left].copy()
                            if fade_gap_n > 0 and seg_l.size > fade_gap_n:
                                seg_l[-fade_gap_n:] *= np.linspace(1.0, 0.0, fade_gap_n, dtype=np.float32)
                            pieces.append(seg_l)
                        cur_s = cut_right
                if keep_end > cur_s:
                    seg_r = pcm[cur_s:keep_end].copy()
                    if pieces and fade_gap_n > 0 and seg_r.size > fade_gap_n:
                        seg_r[:fade_gap_n] *= np.linspace(0.0, 1.0, fade_gap_n, dtype=np.float32)
                    pieces.append(seg_r)
                candidate = np.concatenate(pieces) if pieces else pcm[keep_start:keep_end]
                if candidate.size >= int(round(3.0 * sr)):
                    trimmed = candidate[: int(round(30.0 * sr))]

        fade_edge = min(int(round(0.020 * sr)), trimmed.size // 8)
        if fade_edge > 0:
            trimmed = trimmed.copy()
            trimmed[:fade_edge] *= np.linspace(0.0, 1.0, fade_edge, dtype=np.float32)
            trimmed[-fade_edge:] *= np.linspace(1.0, 0.0, fade_edge, dtype=np.float32)
        peak = float(np.max(np.abs(trimmed))) if trimmed.size else 0.0
        if peak > 1e-4:
            gain = min(0.708 / peak, 16.0)
            trimmed = np.clip(trimmed * gain, -0.99, 0.99)
        pcm_out = np.clip(np.round(trimmed * 32767.0), -32768, 32767).astype("<i2")
        with wave.open(str(tmp), "wb") as dst_w:
            dst_w.setnchannels(1)
            dst_w.setsampwidth(2)
            dst_w.setframerate(sr)
            dst_w.writeframes(pcm_out.tobytes())
        info = wav_info(tmp)
        dur = float(info.get("duration_seconds") or 0.0)
        if dur < 3.0:
            raise VieNeuError(f"File giọng mẫu quá ngắn ({dur:.1f}s); cần ghi âm rõ tiếng ít nhất 5–25 giây.")
        os.replace(tmp, dst_wav)
        return info
    finally:
        raw_tmp.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)


def _apply_owner_voice_override(mode: str, eng: Any) -> None:
    preset_map = getattr(eng, "_preset_voices", None)
    if not isinstance(preset_map, dict) or BUILTIN_PRESET_VOICE not in preset_map:
        return
    if not hasattr(eng, "_vebay_builtin_haidang"):
        eng._vebay_builtin_haidang = copy.deepcopy(preset_map[BUILTIN_PRESET_VOICE])
    owner_sha = _owner_voice_sha256()
    sig = f"{_owner_voice_dir()}:{owner_sha}:{'restored' if is_preset_haidang_restored() else 'locked'}"
    key = (mode, id(eng))
    with _LOCK:
        if _ENGINE_OWNER_SIG.get(key) == sig:
            return
        builtin_base = copy.deepcopy(eng._vebay_builtin_haidang)
        preset_map[BUILTIN_PRESET_VOICE] = copy.deepcopy(builtin_base)
        if not owner_sha:
            preset_map.pop(OWNER_VOICE_ID, None)
            _ENGINE_OWNER_SIG[key] = sig
            return
        if mode == "v3turbo":
            prof = _resolve_owner_mood_profile("story")
            if prof is not None:
                owner_entry = copy.deepcopy(builtin_base)
                owner_entry.update({
                    "description": f"{OWNER_VOICE_DISPLAY} · {prof['resolved_mood']}",
                    "speaker_emb": prof["speaker_emb"],
                    "codes": prof["codes"],
                })
                preset_map[OWNER_VOICE_ID] = owner_entry
        elif mode == "v3nano":
            nano_p = _safe_owner_file("owner_v3nano.npz")
            if nano_p and nano_p.is_file():
                with np.load(str(nano_p)) as z:
                    emb = np.asarray(z["speaker_emb"], dtype=np.float32)
                    style_arr = np.asarray(z["style"], dtype=np.float32)
                owner_entry = copy.deepcopy(builtin_base)
                owner_entry.update({
                    "description": OWNER_VOICE_DISPLAY,
                    "speaker_emb": emb,
                    "style": style_arr,
                    "codes": style_arr,
                    "podcast": True,
                })
                preset_map[OWNER_VOICE_ID] = owner_entry
        _ENGINE_OWNER_SIG[key] = sig


def _ensure_nano_owner_embedding() -> None:
    if not _owner_voice_sha256():
        return
    nano_p = _safe_owner_file("owner_v3nano.npz")
    if nano_p and nano_p.is_file():
        return
    active = _active_owner_profiles()
    ref_p: Path | None = None
    for cand_key in ("story", "default", "hook", "finale"):
        entry = active.get(cand_key)
        cand_name = str((entry or {}).get("ref_wav") or _profile_filenames(cand_key)["ref_wav"])
        cand_p = _safe_owner_file(cand_name)
        if cand_p and cand_p.is_file():
            ref_p = cand_p
            break
    if ref_p is None:
        raise VieNeuError("Thiếu cache/vieneu_owner_voice/owner_ref*.wav để nạp cho v3nano")
    meta = _load_owner_meta() or {}
    eng = _engine("v3nano")
    speaker_emb, style_arr = eng.encode_reference(str(ref_p), denoise=bool(meta.get("denoise", True)))
    out_npz = _owner_voice_dir() / "owner_v3nano.npz"
    tmp = out_npz.with_name(f".{out_npz.stem}.{uuid.uuid4().hex[:8]}.tmp.npz")
    try:
        np.savez_compressed(
            str(tmp),
            speaker_emb=np.asarray(speaker_emb, dtype=np.float32),
            style=np.asarray(style_arr, dtype=np.float32),
        )
        os.replace(tmp, out_npz)
    finally:
        tmp.unlink(missing_ok=True)
    _ENGINE_OWNER_SIG.pop(("v3nano", id(eng)), None)
    _apply_owner_voice_override("v3nano", eng)


def _calibrate_northern_speaker_emb(eng: Any, speaker_emb: np.ndarray, alpha: float = 0.34) -> np.ndarray:
    """Project speaker anchor onto Northern male phonology subspace while keeping >=95% owner x-vector cosine."""
    emb = np.asarray(speaker_emb, dtype=np.float32)
    preset_map = getattr(eng, "_preset_voices", None)
    if not isinstance(preset_map, dict) or emb.size < 64:
        return emb
    flat = emb.reshape(-1)
    north_vecs: list[np.ndarray] = []
    other_vecs: list[np.ndarray] = []
    for item in preset_map.values():
        if not isinstance(item, dict):
            continue
        desc = str(item.get("description") or "")
        pe = item.get("speaker_emb")
        if pe is None:
            continue
        arr = np.asarray(pe, dtype=np.float32).reshape(-1)
        if arr.shape != flat.shape:
            continue
        if "Nam · Bắc" in desc:
            north_vecs.append(arr)
        elif "Nam · Nam" in desc or "Nam · Trung" in desc:
            other_vecs.append(arr)
    if not north_vecs or not other_vecs:
        return emb
    axis = np.mean(north_vecs, axis=0) - np.mean(other_vecs, axis=0)
    axis_norm = float(np.linalg.norm(axis))
    emb_norm = float(np.linalg.norm(flat))
    if axis_norm < 1e-6 or emb_norm < 1e-6:
        return emb
    shifted = flat + float(alpha) * emb_norm * (axis / axis_norm)
    return shifted.reshape(emb.shape).astype(np.float32)


def _encode_owner_profile(
    eng: Any,
    source_audio: Path,
    *,
    base: Path,
    profile_key: str,
    denoise: bool,
    ref_text: str = "",
    custom_names: dict[str, str] | None = None,
) -> dict[str, Any]:
    names = dict(custom_names) if custom_names else _profile_filenames(profile_key)
    src_path = Path(source_audio)
    raw_ext = src_path.suffix.lower() or ".wav"
    raw_backup = base / f"{names['raw_stem']}{raw_ext}"
    raw_backup.parent.mkdir(parents=True, exist_ok=True)
    try:
        if src_path.is_file() and not _is_link_or_junction(src_path) and src_path.resolve() != raw_backup.resolve():
            shutil.copy2(src_path, raw_backup)
    except OSError:
        pass
    ref_dst = base / names["ref_wav"]
    prompt_dst = base / names["prompt_wav"]
    ref_dst.parent.mkdir(parents=True, exist_ok=True)
    prompt_dst.parent.mkdir(parents=True, exist_ok=True)
    wav_meta = _prepare_clean_reference_wav(src_path, ref_dst)
    prompt_meta = _slice_phrase_locked_ref_prompt(ref_dst, prompt_dst, min_sec=9.0, max_sec=11.2)
    sha = hashlib.sha256(ref_dst.read_bytes()).hexdigest()
    prep_fn = getattr(getattr(eng, "engine", None), "prepare_reference", None)
    if callable(prep_fn):
        try:
            speaker_emb, _ = prep_fn(
                str(ref_dst), denoise=bool(denoise), use_ref_codes=False, max_seconds=30.0
            )
            _, ref_codes = prep_fn(
                str(prompt_dst), denoise=False, use_ref_codes=True, max_seconds=12.0
            )
        except TypeError:
            speaker_emb, ref_codes = eng.encode_reference(str(prompt_dst), denoise=False)
    else:
        speaker_emb, ref_codes = eng.encode_reference(str(prompt_dst), denoise=False)
    if speaker_emb is None:
        raise VieNeuError(f"Không trích xuất được đặc trưng giọng từ file mẫu ({profile_key})")
    speaker_emb = _calibrate_northern_speaker_emb(eng, speaker_emb, alpha=0.34)
    npz_dst = base / names["npz"]
    npz_dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_npz = npz_dst.with_name(f".{npz_dst.stem}.{uuid.uuid4().hex[:8]}.tmp.npz")
    try:
        save_kwargs: dict[str, Any] = {"speaker_emb": np.asarray(speaker_emb, dtype=np.float32)}
        if ref_codes is not None:
            save_kwargs["codes"] = np.asarray(ref_codes, dtype=np.int64)
        np.savez_compressed(str(tmp_npz), **save_kwargs)
        os.replace(tmp_npz, npz_dst)
    finally:
        tmp_npz.unlink(missing_ok=True)
    resolved_ref_text = " ".join(str(ref_text or "").split()).strip()
    if not resolved_ref_text and src_path.stem.startswith("owner_raw_source"):
        resolved_ref_text = OWNER_DEFAULT_REF_TEXT
    ref_phonemes = ""
    if resolved_ref_text:
        try:
            ref_phonemes = _phonemize_clause_preserving_emotion(normalize_vietnamese_narration(resolved_ref_text))
        except Exception:
            ref_phonemes = ""
    return {
        "mood": profile_key,
        "npz": names["npz"],
        "ref_wav": names["ref_wav"],
        "prompt_wav": names["prompt_wav"],
        "ref_duration_sec": float(wav_meta.get("duration_seconds") or 0.0),
        "prompt_duration_sec": float(prompt_meta.get("prompt_duration_sec") or 0.0),
        "cut_method": str(prompt_meta.get("cut_method") or ""),
        "ref_sha256": sha,
        "ref_text": resolved_ref_text,
        "ref_phonemes": ref_phonemes,
        "denoise": bool(denoise),
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def _blend_pooled_speaker_emb(
    base: Path,
    profile_npz_names: list[str],
    all_npz_names: list[str],
) -> None:
    """Blend unit-normalized speaker x-vectors across multi-clip recordings for stable timbre."""
    unit_vecs: list[np.ndarray] = []
    for rel_name in all_npz_names:
        npz_p = base / rel_name
        if not npz_p.is_file():
            continue
        try:
            with np.load(str(npz_p)) as z:
                vec = np.asarray(z["speaker_emb"], dtype=np.float32).reshape(-1)
        except (OSError, KeyError, ValueError):
            continue
        nrm = float(np.linalg.norm(vec))
        if nrm > 1e-6 and bool(np.all(np.isfinite(vec))):
            unit_vecs.append(vec / nrm)
    if len(unit_vecs) < 2:
        return
    pool = np.mean(unit_vecs, axis=0)
    pool_norm = float(np.linalg.norm(pool))
    if pool_norm < 1e-6:
        return
    pool_unit = pool / pool_norm
    for rel_name in profile_npz_names:
        npz_p = base / rel_name
        if not npz_p.is_file():
            continue
        try:
            with np.load(str(npz_p)) as z:
                emb_orig = np.asarray(z["speaker_emb"], dtype=np.float32)
                codes_orig = np.asarray(z["codes"], dtype=np.int64) if "codes" in z else None
        except (OSError, KeyError, ValueError):
            continue
        flat = emb_orig.reshape(-1)
        orig_nrm = float(np.linalg.norm(flat))
        if orig_nrm < 1e-6:
            continue
        blended = 0.60 * (flat / orig_nrm) + 0.40 * pool_unit
        b_nrm = float(np.linalg.norm(blended))
        if b_nrm < 1e-6:
            continue
        final_emb = (blended / b_nrm * orig_nrm).reshape(emb_orig.shape).astype(np.float32)
        tmp_p = npz_p.with_name(f".{npz_p.stem}.{uuid.uuid4().hex[:8]}.blend.npz")
        try:
            kw: dict[str, Any] = {"speaker_emb": final_emb}
            if codes_orig is not None:
                kw["codes"] = codes_orig
            np.savez_compressed(str(tmp_p), **kw)
            os.replace(tmp_p, npz_p)
        finally:
            tmp_p.unlink(missing_ok=True)


def install_owner_voice_profiles(
    sources: dict[str, Path | str],
    *,
    denoise: bool = True,
    replace_all: bool = False,
    ref_text: str = "",
    ref_texts: dict[str, str] | None = None,
    extra_clips: dict[str, list[tuple[Path | str, str]]] | None = None,
) -> dict[str, Any]:
    """Enroll one fallback or multi-mood profiles (hook / climax / story / finale) into Hải Đăng slot."""
    if not sources:
        raise VieNeuError("Cần ít nhất 1 file audio mẫu để clone giọng")
    normalized_sources: dict[str, Path] = {}
    for key, path_val in sources.items():
        k = str(key or "").strip().lower()
        if k not in {"default", *ALL_OWNER_MOOD_PROFILES}:
            raise VieNeuError(f"Mood giọng clone không hỗ trợ: {key}")
        normalized_sources[k] = Path(path_val)
    with _LOCK:
        base = _owner_voice_dir()
        base.mkdir(parents=True, exist_ok=True)
        if _is_link_or_junction(base):
            raise VieNeuError("Thư mục owner voice không an toàn")
        eng = _engine("v3turbo")
        if replace_all:
            profiles_meta: dict[str, dict[str, Any]] = {}
            for m in ALL_OWNER_MOOD_PROFILES:
                names = _profile_filenames(m)
                for fn in (names["npz"], names["ref_wav"], names["prompt_wav"]):
                    p = _safe_owner_file(fn)
                    if p and p.is_file() and m not in normalized_sources:
                        p.unlink(missing_ok=True)
        else:
            existing_meta = _load_owner_meta() or {}
            profiles_meta = dict(existing_meta.get("profiles") or {}) if isinstance(existing_meta.get("profiles"), dict) else {}
            if not profiles_meta and existing_meta.get("ref_sha256"):
                def_npz = _safe_owner_file("owner_v3turbo.npz")
                if def_npz and def_npz.is_file():
                    profiles_meta["default"] = {
                        "mood": "default",
                        "npz": "owner_v3turbo.npz",
                        "ref_wav": "owner_ref.wav",
                        "ref_sha256": str(existing_meta.get("ref_sha256") or ""),
                        "ref_duration_sec": float(existing_meta.get("ref_duration_sec") or 0.0),
                        "prompt_duration_sec": float(existing_meta.get("prompt_duration_sec") or 0.0),
                        "ref_text": str(existing_meta.get("ref_text") or ""),
                    }
        for k, src_p in normalized_sources.items():
            rt = str((ref_texts or {}).get(k) or ref_text or "").strip()
            profiles_meta[k] = _encode_owner_profile(
                eng,
                src_p,
                base=base,
                profile_key=k,
                denoise=denoise,
                ref_text=rt,
            )

        existing_bank = dict(((_load_owner_meta() or {}).get("clip_bank")) or {}) if not replace_all else {}
        clip_bank: dict[str, list[dict[str, Any]]] = {str(ck): list(cv) for ck, cv in existing_bank.items() if isinstance(cv, list)}
        extra_npz_rel: list[str] = []
        for k, p_entry in profiles_meta.items():
            if k in normalized_sources:
                clip_bank[k] = [{
                    "slot": k,
                    "source_name": normalized_sources[k].name,
                    "primary": True,
                    **p_entry,
                }]
        if extra_clips:
            for k_raw, clip_items in extra_clips.items():
                k = str(k_raw or "").strip().lower()
                if k not in {"default", *ALL_OWNER_MOOD_PROFILES}:
                    raise VieNeuError(f"Mood clip_bank không hỗ trợ: {k_raw}")
                entries = clip_bank.setdefault(k, [])
                for c_idx, (c_path, c_text) in enumerate(clip_items or [], start=1):
                    src_c = Path(c_path)
                    stem_c = f"clips/{k}_alt{c_idx}"
                    c_names = {
                        "npz": f"{stem_c}.npz",
                        "ref_wav": f"{stem_c}.wav",
                        "prompt_wav": f"{stem_c}_prompt.wav",
                        "raw_stem": f"clips/raw_{k}_alt{c_idx}",
                    }
                    c_meta = _encode_owner_profile(
                        eng,
                        src_c,
                        base=base,
                        profile_key=k,
                        denoise=denoise,
                        ref_text=str(c_text or "").strip(),
                        custom_names=c_names,
                    )
                    extra_npz_rel.append(c_names["npz"])
                    entries.append({
                        "slot": f"{k}_alt{c_idx}",
                        "source_name": src_c.name,
                        "primary": False,
                        **c_meta,
                    })

        if extra_npz_rel:
            prim_npzs = [str(v.get("npz") or "") for v in profiles_meta.values() if isinstance(v, dict) and v.get("npz")]
            _blend_pooled_speaker_emb(base, prim_npzs, [*prim_npzs, *extra_npz_rel])

        nano_old = _safe_owner_file("owner_v3nano.npz")
        if nano_old and nano_old.is_file():
            nano_old.unlink(missing_ok=True)

        primary = profiles_meta.get("story") or profiles_meta.get("default") or next(iter(profiles_meta.values()))
        def_names = _profile_filenames("default")
        def_npz_dst = base / def_names["npz"]
        need_default_repair = "default" not in profiles_meta
        if not need_default_repair and "default" not in normalized_sources:
            try:
                _validate_owner_npz(def_npz_dst)
            except VieNeuError:
                need_default_repair = True
        if need_default_repair:
            prim_npz = base / str(primary["npz"])
            if prim_npz.is_file() and prim_npz.resolve() != def_npz_dst.resolve():
                shutil.copyfile(prim_npz, def_npz_dst)
            prim_ref = base / str(primary.get("ref_wav") or "")
            def_ref_dst = base / def_names["ref_wav"]
            if prim_ref.is_file() and prim_ref.resolve() != def_ref_dst.resolve():
                shutil.copyfile(prim_ref, def_ref_dst)
            profiles_meta["default"] = {
                **primary,
                "mood": "default",
                "npz": def_names["npz"],
                "ref_wav": def_names["ref_wav"],
            }

        restore_marker = _safe_owner_file(_RESTORE_HAIDANG_MARKER)
        if restore_marker and restore_marker.is_file():
            restore_marker.unlink(missing_ok=True)

        meta_dst = base / _OWNER_META_NAME
        meta: dict[str, Any] = {
            "active": True,
            "voice_id": OWNER_VOICE_ID,
            "voice_label": OWNER_VOICE_DISPLAY,
            "voice_profile": OWNER_VOICE_PROFILE,
            "phonetic_engine": PHONETIC_ENGINE_VERSION,
            "ref_duration_sec": float(primary.get("ref_duration_sec") or 0.0),
            "prompt_duration_sec": float(primary.get("prompt_duration_sec") or 0.0),
            "ref_sha256": str(primary.get("ref_sha256") or ""),
            "ref_text": str(primary.get("ref_text") or ""),
            "denoise": bool(denoise),
            "profiles": profiles_meta,
            **({"clip_bank": clip_bank} if clip_bank else {}),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        tmp_meta = meta_dst.with_name(f".{meta_dst.stem}.{uuid.uuid4().hex[:8]}.tmp.json")
        try:
            tmp_meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp_meta, meta_dst)
        finally:
            tmp_meta.unlink(missing_ok=True)
        _ENGINE_OWNER_SIG.clear()
        for m, cached_eng in list(_ENGINES.items()):
            _apply_owner_voice_override(m, cached_eng)
        clear_runtime_caches()
    combined_sha = _owner_voice_sha256()
    return {
        "voice_id": OWNER_VOICE_ID,
        "voice_label": OWNER_VOICE_DISPLAY,
        "owner_voice_active": True,
        "voice_profile": OWNER_VOICE_PROFILE,
        "phonetic_engine": PHONETIC_ENGINE_VERSION,
        "voice_source": "owner_cloned_voice",
        "ref_duration_sec": meta["ref_duration_sec"],
        "prompt_duration_sec": meta["prompt_duration_sec"],
        "cut_method": str(primary.get("cut_method") or ""),
        "ref_sha256": combined_sha,
        "ref_text": meta["ref_text"],
        "three_mood_ready": all(m in profiles_meta for m in OWNER_MOOD_PROFILES),
        "active_profiles": list(profiles_meta.keys()),
        "profiles": profiles_meta,
        **({"clip_bank": clip_bank} if clip_bank else {}),
        "owner_voice_dir": str(base),
    }


def install_owner_voice(
    source_audio: Path,
    *,
    denoise: bool = True,
    mood: str | None = None,
    ref_text: str = "",
) -> dict[str, Any]:
    """Clone owner's recording into owner voice slot (single fallback or specific mood: hook/story/finale)."""
    if mood is None:
        return install_owner_voice_profiles({"default": Path(source_audio)}, denoise=denoise, replace_all=True, ref_text=ref_text)
    return install_owner_voice_profiles({str(mood): Path(source_audio)}, denoise=denoise, replace_all=False, ref_text=ref_text)


def restore_builtin_haidang_voice() -> dict[str, Any]:
    """Remove the owner voice override and explicitly restore built-in Hải Đăng preset."""
    with _LOCK:
        base = _owner_voice_dir()
        base.mkdir(parents=True, exist_ok=True)
        targets = [
            _OWNER_META_NAME,
            "owner_ref.wav",
            "owner_ref_prompt.wav",
            "owner_v3turbo.npz",
            "owner_v3nano.npz",
        ]
        for mood in ALL_OWNER_MOOD_PROFILES:
            names = _profile_filenames(mood)
            targets.extend([names["npz"], names["ref_wav"], names["prompt_wav"]])
        for fname in targets:
            p = _safe_owner_file(fname)
            if p and p.is_file():
                p.unlink(missing_ok=True)
        marker = _safe_owner_file(_RESTORE_HAIDANG_MARKER)
        if marker is not None:
            marker.write_text(
                json.dumps({
                    "restored_builtin_haidang": True,
                    "voice_id": BUILTIN_PRESET_VOICE,
                    "restored_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        _ENGINE_OWNER_SIG.clear()
        for m, cached_eng in list(_ENGINES.items()):
            _apply_owner_voice_override(m, cached_eng)
        clear_runtime_caches()
    return {
        "voice_id": BUILTIN_PRESET_VOICE,
        "voice_source": "licensed_preset",
        "voice_profile": "licensed_preset_haidang",
        "owner_voice_active": False,
        "restored_builtin_haidang": True,
    }


_GEOGRAPHIC_PHONETIC_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    # Longest multi-word technical, personal & geographical phrases first (VEBAY V23.5 locked)
    (re.compile(r"\bGreat\s+Dividing\s+Range\b", re.IGNORECASE), "dãy núi Grết Đi-vai-đinh"),
    (re.compile(r"\bGreat\s+Dividing\b", re.IGNORECASE), "Grết Đi-vai-đinh"),
    (re.compile(r"\bHoward\s+Lutnick\b", re.IGNORECASE), "Hao-uốt Lút-ních"),
    (re.compile(r"\bJensen\s+Huang\b", re.IGNORECASE), "Gien-xơn Hoảng"),
    (re.compile(r"\bPapua\s+New\s+Guinea\b", re.IGNORECASE), "Pa-pua Niu Ghi-nê"),
    (re.compile(r"\bHunga\s+Ha['’]apai\b", re.IGNORECASE), "Hun-ga Ha-a-pai"),
    (re.compile(r"\bBab[\s-]+el[\s-]+Mandeb\b", re.IGNORECASE), "Báp en Man-đép"),
    (re.compile(r"\bFunan\s+Techo\b", re.IGNORECASE), "Phu-nan Tê-chô"),
    (re.compile(r"\bQuy\s+chế\s+Rome\b", re.IGNORECASE), "Quy chế Rôm"),
    (re.compile(r"\bNew\s+Zealand\b", re.IGNORECASE), "Niu Di-lân"),
    (re.compile(r"\bSwitzerland\b", re.IGNORECASE), "Thụy Sĩ"),
    (re.compile(r"\bQueenstown\b", re.IGNORECASE), "Quyn-xơ-tao"),
    (re.compile(r"\bAuckland\b", re.IGNORECASE), "Óc-len"),
    (re.compile(r"\bLucerne\b", re.IGNORECASE), "Lu-xéc"),
    (re.compile(r"\bIceland\b", re.IGNORECASE), "Ai-xơ-len"),
    (re.compile(r"\bdiesel\b", re.IGNORECASE), "đi-ê-zen"),
    (re.compile(r"\bThế\s+chiến\s+III\b", re.IGNORECASE), "Thế chiến thứ ba"),
    (re.compile(r"\bHunga\s+Tonga\b", re.IGNORECASE), "Hun-ga Tôn-ga"),
    (re.compile(r"\bTonle\s+Sap\b", re.IGNORECASE), "Tôn-lê Sáp"),
    (re.compile(r"\bPoint\s+Nemo\b", re.IGNORECASE), "Poi Nê-mô"),
    (re.compile(r"\bNew\s+START\b", re.IGNORECASE), "Niu Xờ-tát"),
    (re.compile(r"\bVVER[\s-]*1200\b", re.IGNORECASE), "Vê-vê-e-rờ một nghìn hai trăm"),
    (re.compile(r"\bSuvarnabhumi\b", re.IGNORECASE), "Xu-va-na-bu-mi"),
    (re.compile(r"\bChangi\b", re.IGNORECASE), "Chan-ghi"),
    (re.compile(r"\bBangkok\b", re.IGNORECASE), "Băng-cốc"),
    (re.compile(r"\bMelbourne\b", re.IGNORECASE), "Meo-bơn"),
    (re.compile(r"\bCanberra\b", re.IGNORECASE), "Can-be-ra"),
    (re.compile(r"\bSydney\b", re.IGNORECASE), "Xít-ni"),
    (re.compile(r"\bUluru\b", re.IGNORECASE), "U-lu-ru"),
    (re.compile(r"\bEyre\b", re.IGNORECASE), "E-ơ"),
    (re.compile(r"\bTasmania\b", re.IGNORECASE), "Tát-xơ-ma-ni-a"),
    (re.compile(r"\bHormuz\b", re.IGNORECASE), "Hoóc-mút"),
    (re.compile(r"\bMusandam\b", re.IGNORECASE), "Mu-xan-đam"),
    (re.compile(r"\bBenghazi\b", re.IGNORECASE), "Ben-ga-di"),
    (re.compile(r"\bLibya\b", re.IGNORECASE), "Li-bi"),
    (re.compile(r"\bMerkuri\b", re.IGNORECASE), "Méc-ku-ri"),
    (re.compile(r"\bAngara\b", re.IGNORECASE), "An-ga-ra"),
    (re.compile(r"\bUkraine\b", re.IGNORECASE), "U-crai-na"),
    (re.compile(r"\bKyiv\b|\bKiev\b", re.IGNORECASE), "Ki-ép"),
    (re.compile(r"\bMoscow\b", re.IGNORECASE), "Mát-xcơ-va"),
    (re.compile(r"\bSuwa[łl]ki\b", re.IGNORECASE), "Xu-oan-ki"),
    (re.compile(r"\bNATO\b", re.IGNORECASE), "Na-tô"),
    (re.compile(r"\bKaliningrad\b", re.IGNORECASE), "Ca-li-nin-grát"),
    (re.compile(r"\bBelarus\b", re.IGNORECASE), "Bê-la-rút"),
    (re.compile(r"\bBaltic\b", re.IGNORECASE), "Ban-tích"),
    (re.compile(r"\bEstonia\b", re.IGNORECASE), "Ép-xtô-ni-a"),
    (re.compile(r"\bLatvia\b", re.IGNORECASE), "Lát-vi-a"),
    (re.compile(r"\bLitva\b", re.IGNORECASE), "Lít-va"),
    (re.compile(r"\bVilnius\b", re.IGNORECASE), "Vin-ni-út"),
    (re.compile(r"\bRiga\b", re.IGNORECASE), "Ri-ga"),
    (re.compile(r"\bTallinn\b", re.IGNORECASE), "Ta-lin"),
    (re.compile(r"\bHindu\s*Kush\b", re.IGNORECASE), "Hin-đu Cút"),
    (re.compile(r"\bPakistan\b", re.IGNORECASE), "Pa-ki-xtan"),
    (re.compile(r"\bAfghanistan\b", re.IGNORECASE), "Áp-ga-ni-xtan"),
    (re.compile(r"\bTaliban\b", re.IGNORECASE), "Ta-li-ban"),
    (re.compile(r"\bKabul\b", re.IGNORECASE), "Ca-bun"),
    (re.compile(r"\bIslamabad\b", re.IGNORECASE), "I-xla-ma-bát"),
    (re.compile(r"\bDurand\b", re.IGNORECASE), "Đu-ran"),
    (re.compile(r"\bKhyber\b", re.IGNORECASE), "Khai-bơ"),
    (re.compile(r"\bTTP\b", re.IGNORECASE), "Tê-tê-pê"),
    (re.compile(r"\bWashington\b", re.IGNORECASE), "Oa-sinh-tơn"),
    (re.compile(r"\bTehran\b", re.IGNORECASE), "Tê-hê-ran"),
    (re.compile(r"\bIran\b", re.IGNORECASE), "I-ran"),
    (re.compile(r"\bOman\b", re.IGNORECASE), "Ô-man"),
    (re.compile(r"\bKandal\b", re.IGNORECASE), "Can-đan"),
    (re.compile(r"\bTakeo\b", re.IGNORECASE), "Ta-keo"),
    (re.compile(r"\bKampot\b", re.IGNORECASE), "Cam-pốt"),
    (re.compile(r"\bBaarle\b", re.IGNORECASE), "Ba-lơ"),
    (re.compile(r"\bBering\b", re.IGNORECASE), "Bê-ring"),
    (re.compile(r"\bKhasab\b", re.IGNORECASE), "Kha-sáp"),
    (re.compile(r"\bQeshm\b", re.IGNORECASE), "Kê-sơm"),
    (re.compile(r"\bOutback\b", re.IGNORECASE), "Ao-bắc"),
    (re.compile(r"\bEgypt\b", re.IGNORECASE), "Ai Cập"),
    (re.compile(r"\bNile\b", re.IGNORECASE), "Nin"),
    (re.compile(r"\bSuez\b", re.IGNORECASE), "Xuy-ê"),
    (re.compile(r"\bKep\b", re.IGNORECASE), "Kép"),
    (re.compile(r"\bICAO\b", re.IGNORECASE), "I-cao"),
    (re.compile(r"\bACV\b", re.IGNORECASE), "A-xê-vê"),
    (re.compile(r"\bCEO\b", re.IGNORECASE), "xê-ê-ô"),
    (re.compile(r"\bMalacca\b", re.IGNORECASE), "Ma-lắc-ca"),
    (re.compile(r"\bGibraltar\b", re.IGNORECASE), "Gi-bơ-ran-ta"),
    (re.compile(r"\bBosphorus\b", re.IGNORECASE), "Bốt-pho"),
    (re.compile(r"\bPanama\b", re.IGNORECASE), "Pa-na-ma"),
    (re.compile(r"\bSahara\b", re.IGNORECASE), "Xa-ha-ra"),
    (re.compile(r"\bMariana\b", re.IGNORECASE), "Ma-ri-a-na"),
    (re.compile(r"\bHimalaya\b", re.IGNORECASE), "Hi-ma-lay-a"),
    (re.compile(r"\bEverest\b", re.IGNORECASE), "Ê-vơ-rét"),
    (re.compile(r"\bAmazon\b", re.IGNORECASE), "A-ma-dôn"),
    (re.compile(r"\bMekong\b", re.IGNORECASE), "Mê Kông"),
    (re.compile(r"\bTonga\b", re.IGNORECASE), "Tôn-ga"),
    (re.compile(r"\bFiji\b", re.IGNORECASE), "Phi-gi"),
    (re.compile(r"\bInternet\b", re.IGNORECASE), "In-tơ-nét"),
    (re.compile(r"\bISS\b"), "I-ét-ét"),
    (re.compile(r"\bEthiopia\b", re.IGNORECASE), "Ê-thi-ô-pi-a"),
    (re.compile(r"\bSudan\b", re.IGNORECASE), "Xu-đăng"),
    (re.compile(r"\bSingapore\b", re.IGNORECASE), "Xinh-ga-po"),
    (re.compile(r"\bMalaysia\b", re.IGNORECASE), "Ma-lai-xi-a"),
    (re.compile(r"\bIndonesia\b", re.IGNORECASE), "In-đô-nê-xi-a"),
    (re.compile(r"\bDjibouti\b", re.IGNORECASE), "Gi-bu-ti"),
    (re.compile(r"\bYemen\b", re.IGNORECASE), "Y-ê-men"),
    (re.compile(r"\bPeru\b", re.IGNORECASE), "Pê-ru"),
    (re.compile(r"\bBrazil\b", re.IGNORECASE), "Bờ-ra-xin"),
    (re.compile(r"\bChancay\b", re.IGNORECASE), "Chan-cay"),
    (re.compile(r"\blogistics\b", re.IGNORECASE), "lô-gít-tích"),
    (re.compile(r"\bcontainer\b", re.IGNORECASE), "công-ten-nơ"),
    (re.compile(r"\bmegaport\b", re.IGNORECASE), "siêu cảng"),
    (re.compile(r"\bmetro\b", re.IGNORECASE), "mê-trô"),
    (re.compile(r"\btransit\b", re.IGNORECASE), "trung chuyển"),
    (re.compile(r"\b4F\b", re.IGNORECASE), "bốn ép"),
    (re.compile(r"\bAPEC\b", re.IGNORECASE), "Ây-pếch"),
    (re.compile(r"\bVIP\b", re.IGNORECASE), "Víp"),
    (re.compile(r"\bS[\s-]*125[\s-]*VT\b", re.IGNORECASE), "Ét một hai lăm Vê Tê"),
    (re.compile(r"\bXTC[\s-]*03\b", re.IGNORECASE), "Ích Tê Xê không ba"),
    (re.compile(r"\bTN[\s-]*03\b", re.IGNORECASE), "Tê En-nờ không ba"),
    (re.compile(r"\bRV[\s-]*02\b", re.IGNORECASE), "Rờ Vê không hai"),
    (re.compile(r"\bSu[\s-]*30\b", re.IGNORECASE), "Xu ba mươi"),
    (re.compile(r"\bT[\s-]*1\b", re.IGNORECASE), "Tê một"),
    (re.compile(r"\bU[\s-]*A[\s-]*V\b|\bUAV\b", re.IGNORECASE), "U A Vê"),
    (re.compile(r"\bHIMARS\b", re.IGNORECASE), "Hai-mát"),
    (re.compile(r"\bPantsir\b", re.IGNORECASE), "Pan-xơ"),
    (re.compile(r"\bFTA\b"), "Ép-tê-a"),
    (re.compile(r"\bGDP\b"), "Gi-đi-pi"),
    (re.compile(r"\bFDI\b"), "Ép-đê-i"),
    (re.compile(r"\bASEAN\b"), "A-xê-an"),
    (re.compile(r"\bUNESCO\b"), "U-nét-cô"),
)


class VieNeuError(RuntimeError):
    """An actionable local VieNeu-TTS configuration or synthesis error."""


def _is_link_or_junction(path: Path) -> bool:
    try:
        st = path.lstat()
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def clear_runtime_caches() -> None:
    """Clear memoized package status and preset voice metadata caches."""
    global _STATUS_CACHE
    with _LOCK:
        _STATUS_CACHE = None
        _VOICES_CACHE.clear()


def package_status(*, use_cache: bool = True) -> dict[str, Any]:
    global _STATUS_CACHE
    now_mono = time.monotonic()
    owner_dir = _owner_voice_dir()
    st = owner_voice_status()
    owner_sha = str(st["owner_voice_sha256"] or "")
    restored = bool(st["restored_builtin_haidang"])
    owner_sig = f"{owner_dir}:{owner_sha}:{'restored' if restored else 'locked'}:{int(bool(st['three_mood_ready']))}"
    with _LOCK:
        if (
            use_cache
            and _STATUS_CACHE is not None
            and _STATUS_CACHE[1] == owner_sig
            and (now_mono - _STATUS_CACHE[0]) < _STATUS_CACHE_TTL_SEC
        ):
            return dict(_STATUS_CACHE[2])
    spec = importlib.util.find_spec("vieneu")
    if spec is None:
        result = {
            "ready": False,
            "provider": "vieneu",
            "default_voice": default_voice_id(),
            "owner_voice_active": False,
            "owner_voice_locked": not restored,
            "voice_profile": "missing_vieneu",
            "phonetic_engine": PHONETIC_ENGINE_VERSION,
            "ref_sha256": owner_sha,
            "detail": "Thiếu thư viện vieneu; chạy SETUP_VEBAY.bat",
        }
        with _LOCK:
            _STATUS_CACHE = (now_mono, owner_sig, dict(result))
        return result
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
    owner_active = bool(st["owner_voice_active"])
    eff_voice = default_voice_id()
    mood_tag = "3 sắc thái (hook/story/finale)" if st["three_mood_ready"] else "1-file owner_v3turbo + Broadcast EQ"
    voice_summary = f"{OWNER_VOICE_DISPLAY} · {mood_tag}" if owner_active else (
        "Hải Đăng (Preset khôi phục)" if restored else f"THIẾU {OWNER_VOICE_DISPLAY} (Fail-fast)"
    )
    result = {
        "ready": True,
        "provider": "vieneu",
        "version": version,
        "default_mode": DEFAULT_MODE,
        "phonetic_engine": PHONETIC_ENGINE_VERSION,
        "phonetic_engine_version": PHONETIC_ENGINE_VERSION,
        "cached_models": cached,
        "local_v3turbo_bundle": V3_TURBO_ONNX.is_dir() and V3_CODEC_ONNX.is_dir(),
        "default_voice": eff_voice,
        "voice_id": eff_voice,
        "voice_display": OWNER_VOICE_DISPLAY if not restored else BUILTIN_PRESET_VOICE,
        "voice_profile": st["voice_profile"],
        "owner_voice_active": owner_active,
        "owner_voice_locked": not restored,
        "fail_fast_without_owner": not _env_allow_preset_fallback() and not restored,
        "owner_v3turbo_present": st["owner_v3turbo_present"],
        "three_mood_ready": st["three_mood_ready"],
        "active_profiles": st["active_profiles"],
        "ref_sha256": owner_sha,
        "owner_voice_sha256": owner_sha,
        "restored_builtin_haidang": restored,
        "detail": f"VieNeu-TTS {version} · local · {DEFAULT_MODE} · {voice_summary}",
    }
    with _LOCK:
        _STATUS_CACHE = (now_mono, owner_sig, dict(result))
    return result


def _engine(mode: str = DEFAULT_MODE):
    if mode not in SUPPORTED_MODES:
        raise VieNeuError(f"VieNeu-TTS mode không hỗ trợ: {mode}; chọn {', '.join(SUPPORTED_MODES)}")
    status = package_status()
    if not status["ready"]:
        raise VieNeuError(status["detail"])
    with _LOCK:
        if mode not in _ENGINES:
            try:
                threads = max(2, min(8, (os.cpu_count() or 4) // 2))
                os.environ.setdefault("OMP_NUM_THREADS", str(threads))
                from vieneu import Vieneu

                kwargs = {"device": "cpu"}
                if mode == "v3turbo":
                    if not V3_TURBO_ONNX.is_dir() or not V3_CODEC_ONNX.is_dir():
                        raise VieNeuError(
                            "Thiếu bundle VieNeu v3 Turbo local: cache/vieneu_v3turbo_onnx_update "
                            "và cache/moss_audio_tokenizer_onnx"
                        )
                    # Hugging Face snapshots may symlink ONNX external data to
                    # sibling blob folders. New ONNX Runtime rejects that path.
                    # Use the verified episode-independent local bundle instead.
                    from vieneu._v3_turbo_engine.onnx_runtime_lite import OnnxV3LiteEngine

                    original_fetch = OnnxV3LiteEngine._fetch

                    def local_fetch(repo: str, files: list[str], subfolder: str | None):
                        if "MOSS-Audio-Tokenizer" in repo:
                            return V3_CODEC_ONNX
                        return original_fetch(repo, files, subfolder)

                    OnnxV3LiteEngine._fetch = staticmethod(local_fetch)
                    kwargs.update({"backend": "onnx", "precision": "fp32",
                                   "onnx_dir": str(V3_TURBO_ONNX)})
                _ENGINES[mode] = Vieneu(mode=mode, **kwargs)
            except Exception as exc:
                raise VieNeuError(f"Không khởi tạo được VieNeu-TTS {mode}: {exc}") from exc
        _apply_owner_voice_override(mode, _ENGINES[mode])
        return _ENGINES[mode]


def list_voices(mode: str = DEFAULT_MODE) -> list[dict[str, Any]]:
    try:
        eng = _engine(mode)
        st = owner_voice_status()
        owner_sha = str(st["owner_voice_sha256"] or "")
        restored = bool(st["restored_builtin_haidang"])
        cache_key: tuple[Any, ...] = (mode, id(eng), str(_owner_voice_dir()), owner_sha, restored, int(bool(st["three_mood_ready"])))
        with _LOCK:
            cached = _VOICES_CACHE.get(cache_key)
            if cached is not None:
                return [dict(item) for item in cached]
            entries = eng.list_preset_voices()
            items: list[dict[str, Any]] = []
            if not restored:
                mood_txt = "3 sắc thái" if st["three_mood_ready"] else "Khóa mặc định VEBAY"
                items.append({
                    "id": OWNER_VOICE_ID,
                    "label": f"🎙️ {OWNER_VOICE_DISPLAY} · {mood_txt}",
                    "owner_voice": True,
                    "owner_voice_active": bool(st["owner_voice_active"]),
                    "voice_profile": st["voice_profile"],
                    "phonetic_engine": PHONETIC_ENGINE_VERSION,
                    "ref_sha256": owner_sha,
                    "three_mood_ready": st["three_mood_ready"],
                    "active_profiles": st["active_profiles"],
                })
            for label, voice_id in entries:
                if voice_id == OWNER_VOICE_ID and not restored:
                    continue
                if voice_id == BUILTIN_PRESET_VOICE and not restored:
                    lbl = f"{BUILTIN_PRESET_VOICE} (Preset dự phòng · cần --allow-preset-fallback)"
                else:
                    lbl = label
                items.append({"id": voice_id, "label": lbl, "owner_voice": False})
            _VOICES_CACHE[cache_key] = [dict(item) for item in items]
            return items
    except VieNeuError:
        raise
    except Exception as exc:
        raise VieNeuError(f"Không đọc được preset voice của VieNeu-TTS {mode}: {exc}") from exc


_FORBIDDEN_VO_SOURCE_RE = re.compile(
    r"(?:(?:^|\b)(?:NASA|USGS|EOX|Esri|Wikimedia|Nguồn|Source)\s*:\s*[^.;\n]*|\bTheo\s+báo\s+cáo(?:\s+của\s+[^,.;:\n]+)?)",
    re.IGNORECASE,
)


def _number_to_vietnamese(value: int) -> str:
    digits = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")
    if value == 0:
        return digits[0]
    def group(n: int, full: bool = False) -> str:
        hundreds, rem = divmod(n, 100)
        tens, units = divmod(rem, 10)
        out = []
        if hundreds or full:
            out.extend((digits[hundreds], "trăm"))
        if tens >= 2:
            out.extend((digits[tens], "mươi"))
            if units:
                out.append("mốt" if units == 1 else "lăm" if units == 5 else digits[units])
        elif tens == 1:
            out.append("mười")
            if units:
                out.append("lăm" if units == 5 else digits[units])
        elif units:
            if hundreds or full:
                out.append("lẻ")
            out.append(digits[units])
        return " ".join(out)
    parts = []
    groups = []
    while value:
        value, remainder = divmod(value, 1000)
        groups.append(remainder)
    for i in range(len(groups) - 1, -1, -1):
        if not groups[i]:
            continue
        parts.append(group(groups[i], full=bool(parts and groups[i] < 100)))
        if i:
            parts.append(("", "nghìn", "triệu", "tỷ")[i] if i < 4 else "tỷ")
    return " ".join(parts)


_TTS_TAG_PROTECT_RE = re.compile(r"(<\|[^|]+\|>|\[[^\]\n]+\])")
_TTS_DECIMAL_COMMA_RE = re.compile(r"(?<!\d\.)(?<![\dA-Za-zÀ-ỹ_-])(\d{1,12}),(\d{1,6})(?!\d)(?!\.\d)(?![A-Za-zÀ-ỹ_-])")
_TTS_THOUSAND_DOTS_RE = re.compile(r"(?<!\d\.)(?<![\dA-Za-zÀ-ỹ_-])(\d{1,3}(?:\.\d{3})+)(?!\d)(?!\.\d)(?![A-Za-zÀ-ỹ_-])")
_TTS_INT_TOKEN_RE = re.compile(r"(?<!\d\.)(?<![\dA-Za-zÀ-ỹ_-])(\d{1,12})(?!\d)(?!\.\d)")


def _fraction_digits_to_vietnamese(frac: str) -> str:
    if len(frac) > 1 and frac.startswith("0"):
        return " ".join(_number_to_vietnamese(int(ch)) for ch in frac)
    return _number_to_vietnamese(int(frac))


def expand_numbers_to_vietnamese_words(text: Any) -> str:
    """Convert Arabic numerals into Vietnamese words before TTS G2P while keeping IPs/tags intact."""
    raw = str(text or "")
    if not raw or not any(ch.isdigit() for ch in raw):
        return raw

    parts = _TTS_TAG_PROTECT_RE.split(raw)
    for idx in range(0, len(parts), 2):
        seg = parts[idx]
        if not seg or not any(ch.isdigit() for ch in seg):
            continue
        seg = _TTS_DECIMAL_COMMA_RE.sub(
            lambda m: f"{_number_to_vietnamese(int(m.group(1)))} phẩy {_fraction_digits_to_vietnamese(m.group(2))}",
            seg,
        )
        seg = _TTS_THOUSAND_DOTS_RE.sub(
            lambda m: _number_to_vietnamese(int(m.group(1).replace(".", ""))),
            seg,
        )
        seg = _TTS_INT_TOKEN_RE.sub(
            lambda m: _number_to_vietnamese(int(m.group(1))),
            seg,
        )
        parts[idx] = seg
    return "".join(parts)


def normalize_vietnamese_narration(text: Any) -> str:
    """Normalize Vietnamese numbers, scientific units, geographic names, and strip forbidden source tags."""
    cleaned = unicodedata.normalize("NFC", str(text or ""))
    cleaned = _FORBIDDEN_VO_SOURCE_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\(\s*\)", " ", cleaned)
    cleaned = " ".join(cleaned.split()).strip(" ,;:-")
    if not cleaned:
        return ""
    cleaned = re.sub(r"\b(?:APEC|A-pếc)\b", "Ây-pếch", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bVIP\b", "Víp", cleaned, flags=re.IGNORECASE)
    # Convert decimal comma percentages & numbers before stripping thousands dots.
    cleaned = re.sub(r"(?<!\w)(\d+),(\d+)\s*%", r"\1 phẩy \2 phần trăm", cleaned)
    cleaned = re.sub(r"(?<!\w)(\d+),(\d+)(?!\w)", r"\1 phẩy \2", cleaned)
    cleaned = re.sub(
        r"(?<![.\d])\b(\d{1,3}(?:\.\d{3})+)\b(?![.\d])",
        lambda m: m.group(1).replace(".", ""),
        cleaned,
    )
    cleaned = re.sub(r"(?<=\d)\s*%", " phần trăm", cleaned)
    cleaned = re.sub(r"(?<![-\d\w])(\d+)\s*[–—-]\s*(\d+)\b(?!\s*[–—-]\s*\d)", r"\1 đến \2", cleaned)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*(?:km²|km2)\b", r"\1 ki-lô-mét vuông", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*(?:cm²|cm2)\b", r"\1 xen-ti-mét vuông", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*(?:mm²|mm2)\b", r"\1 mi-li-mét vuông", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*(?:m²|m2)\b", r"\1 mét vuông", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*(?:m³|m3)\b", r"\1 mét khối", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*km/h\b", r"\1 ki-lô-mét trên giờ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*m/s\b", r"\1 mét trên giây", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*°C\b", r"\1 độ C", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b(tỷ|triệu|nghìn)\s+USD\b", r"\1 đô la Mỹ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<=\d)\s*USD\b", " đô la Mỹ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*GWh\b", r"\1 ghi-ga-oát giờ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*MWh\b", r"\1 mê-ga-oát giờ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*kWh\b", r"\1 ki-lô-oát giờ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*GW\b", r"\1 ghi-ga-oát", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*MW\b", r"\1 mê-ga-oát", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*kW\b", r"\1 ki-lô-oát", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*kV\b", r"\1 ki-lô-vôn", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*GHz\b", r"\1 ghi-ga-héc", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*MHz\b", r"\1 mê-ga-héc", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*kHz\b", r"\1 ki-lô-héc", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*Hz\b", r"\1 héc", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*TEU\b", r"\1 tiêu", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*ha\b", r"\1 héc-ta", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*kg\b", r"\1 ki-lô-gam", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*km\b", r"\1 ki-lô-mét", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*mm\b", r"\1 mi-li-mét", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*cm\b", r"\1 xen-ti-mét", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*dm\b", r"\1 đề-xi-mét", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*nm\b", r"\1 na-nô-mét", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<![A-Za-zÀ-ỹ_])(\d+)\s*m\b(?![A-Za-z0-9_/²³])", r"\1 mét", cleaned)
    for pattern, replacement in _GEOGRAPHIC_PHONETIC_RULES:
        cleaned = pattern.sub(replacement, cleaned)
    cleaned = re.sub(r"\s+[—–]\s+", ", ", cleaned)
    return " ".join(cleaned.split()).strip()


def _shape_expressive_narration(text: str, shot_index: int = 0, total_shots: int = 1) -> str:
    """Shape punctuation and clause breathing cleanly without altering scripted meaning."""
    cleaned = normalize_vietnamese_narration(text)
    if not cleaned:
        return ""
    cleaned = re.sub(r"[?!]{2,}", lambda m: "?" if "?" in m.group(0) and re.search(
        r"\b(?:ư|sao|nào|gì|đâu|không|chăng|hả|nhỉ)\b", cleaned, re.IGNORECASE
    ) else ("!" if "!" in m.group(0) else "?"), cleaned)
    # Ensure rhetorical pivot openers breathe cleanly so VieNeu raises prosody cleanly.
    cleaned = re.sub(
        r"(^|[.!?]\s+)(Thực tế là|Thực tế|Thế nhưng|Thế rồi|Tuy nhiên|Nhưng sự thật là|Sự thật là|Đáng kinh ngạc hơn|Bất ngờ thay|Kết quả là|Chính tại đây|Ngược lại)\s+(?![,:])",
        r"\1\2, ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"(^|[.!?]\s+)(Điểm đắt giá nhất là|Điều đắt giá nhất là|Điểm đặc biệt nhất là|Điều bất ngờ nhất là|Bí mật lớn nhất là|Quan trọng nhất là)\s+(?![,:])",
        r"\1\2, ",
        cleaned,
        flags=re.IGNORECASE,
    )
    # Insert subtle breathing comma before mid-sentence dramatic conjunctions when unpunctuated,
    # while never splitting compound conjunctions like "Thế nhưng" into "Thế, nhưng".
    compound_nhung_prefixes = frozenset({"thế", "vậy", "ấy", "dẫu", "tuy", "mà"})

    def _mid_conj_comma(match: re.Match[str]) -> str:
        prev_word = match.group(1)
        conj = match.group(2)
        if conj.casefold() == "nhưng" and prev_word.casefold() in compound_nhung_prefixes:
            return match.group(0)
        return f"{prev_word}, {conj}"

    cleaned = re.sub(
        r"\b([^\s,;:.!?]+)\s+(nhưng|tuy nhiên|trái lại|thực tế|đặc biệt|chính vì vậy|đáng kinh ngạc là|kết quả là)\b",
        _mid_conj_comma,
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r",\s*,+", ",", cleaned)
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    return cleaned


_QUESTION_WORDS_RE = re.compile(
    r"\b(?:vì sao|tại sao|như thế nào|thế nào|bao nhiêu|bao lâu|có phải|phải không|đúng không|hay không|chăng|ư|nhỉ|hả)\b",
    re.IGNORECASE,
)


_COMPARATIVE_ADJ_WORDS = frozenset({
    "lớn", "nhỏ", "rộng", "hẹp", "cao", "thấp", "dài", "ngắn", "nhiều", "ít",
    "nhanh", "chậm", "mạnh", "yếu", "sâu", "xa", "gần", "tốt", "kém",
    "nặng", "nhẹ", "sáng", "tối", "trẻ", "già", "sớm", "muộn", "mau", "lâu",
})
_NUMBER_TOKENS = frozenset({
    "một", "hai", "ba", "bốn", "tư", "năm", "lăm", "sáu", "bảy", "bẩy",
    "tám", "chín", "mười", "mươi", "chục", "trăm", "nghìn", "ngàn",
    "triệu", "tỷ", "tỉ", "linh", "lẻ", "rưỡi", "phẩy", "chấm",
})
_DRAMATIC_PIVOT_CLAUSE_RE = re.compile(
    r"(?:^|,\s+)(?P<pivot>(?:thế\s+nhưng,\s+)?(?:"
    r"điểm\s+đắt\s+giá\s+nhất(?:\s+là)?|"
    r"điều\s+đắt\s+giá\s+nhất(?:\s+là)?|"
    r"nhưng\s+sự\s+thật\s+là|"
    r"nhưng\s+điều\s+bất\s+ngờ\s+nhất(?:\s+là)?|"
    r"nhưng\s+điều\s+bất\s+ngờ\s+là|"
    r"sự\s+thật\s+khó\s+tin\s+là|"
    r"thực\s+tế\s+đáng\s+kinh\s+ngạc\s+là|"
    r"đáng\s+kinh\s+ngạc\s+hơn\s+nữa"
    r"))\s*(?P<sep>[,:])\s+",
    re.IGNORECASE,
)
_LEAD_PIVOT_OPENER_RE = re.compile(
    r"^\s*(?P<opener>Thế\s+nhưng|Tuy\s+nhiên|Thực\s+tế(?:\s+là)?|Sự\s+thật\s+là|"
    r"Thế\s+rồi|Ngược\s+lại|Bất\s+ngờ\s+thay|Theo\s+bạn|"
    r"Đặc\s+biệt|Chính\s+vì\s+vậy|Kết\s+quả\s+là|Nhờ\s+đó|Nhờ\s+vậy|Nhờ\s+cùng\s+khổ\s+ray)"
    r"\s*(?P<sep>[,:])\s+(?P<rest>.+)$",
    re.IGNORECASE,
)
_SHOCK_PHRASE_RE = re.compile(
    r"(?<!\w)(?:"
    r"(?P<pivot>nhưng\s+điều\s+bất\s+ngờ\s+là|đáng\s+kinh\s+ngạc\s+là)"
    r"|(?P<quant>chỉ\s+còn|chưa\s+đến|lên\s+tới|không\s+kịp"
    r"|gấp\s+(?:hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|trăm|nghìn|ngàn|\d+(?:[.,]\d+)?)"
    r"|(?:tận|hơn)(?=\s+(?:\d|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|trăm|nghìn|ngàn|triệu|tỷ|tỉ)))"
    r")(?!\w)",
    re.IGNORECASE,
)
_LONG_PREDICATE_PIVOT_RE = re.compile(
    r"(?<!\w)(?:phải\s+đi\s+qua|buộc\s+phải|vẫn\s+phải|cũng\s+đủ(?:\s+làm|\s+khiến)?|"
    r"đủ\s+làm|đủ\s+khiến|khiến\s+cho|đã\s+làm|làm\s+rung\s+chuyển|đang\s+nắm\s+giữ)(?!\w)",
    re.IGNORECASE,
)


def resolve_pause_params(pause_params: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return bounded, normalized expressive pause configuration."""
    merged = dict(DEFAULT_PAUSE_PARAMS)
    if isinstance(pause_params, dict):
        merged.update(pause_params)
    pmin = max(0.10, min(0.24, float(merged.get("shock_pause_min_sec", 0.14))))
    pmax = max(pmin, min(0.26, float(merged.get("shock_pause_max_sec", 0.26))))
    pdef = max(pmin, min(pmax, float(merged.get("shock_pause_default_sec", 0.18))))
    plong = max(pdef, min(pmax, float(merged.get("shock_pause_long_sec", 0.22))))
    return {
        "shock_pause_min_sec": round(pmin, 3),
        "shock_pause_default_sec": round(pdef, 3),
        "shock_pause_long_sec": round(plong, 3),
        "shock_pause_max_sec": round(pmax, 3),
        "max_shock_pauses_per_sentence": max(1, min(3, int(merged.get("max_shock_pauses_per_sentence", 2)))),
        "max_shot_pause_overhead_sec": max(0.15, min(0.80, float(merged.get("max_shot_pause_overhead_sec", 0.52)))),
    }


def _strip_word_punct(token: str) -> str:
    return str(token or "").strip(".,!?;:\"'()[]{}…-–—")


def _is_capitalized_proper_token(token: str) -> bool:
    cleaned = _strip_word_punct(token)
    if not cleaned:
        return False
    return cleaned[0].isupper()


def _is_numeric_word_token(token: str) -> bool:
    cleaned = _strip_word_punct(token).casefold()
    if not cleaned:
        return False
    return bool(re.fullmatch(r"\d+(?:[.,]\d+)?", cleaned)) or cleaned in _NUMBER_TOKENS


def _split_sentence_shock_pauses(
    sentence: str,
    pause_cfg: dict[str, Any],
    remaining_budget_s: float,
    *,
    explicit_pause_phrase: str = "",
    explicit_pause_sec: float = 0.0,
) -> tuple[list[tuple[str, bool, float]], float]:
    """Split a single sentence before guarded shock phrases and dramatic pivots without breaking names."""
    max_per_sent = int(pause_cfg["max_shock_pauses_per_sentence"])
    segments: list[tuple[str, bool, float]] = []
    cur = 0
    inserted = 0

    if explicit_pause_phrase and float(explicit_pause_sec) > 0.0:
        exp_m = re.search(rf"(?<!\w){re.escape(explicit_pause_phrase.strip())}(?!\w)", sentence, re.IGNORECASE)
        if exp_m and exp_m.start() > cur:
            prefix_e = sentence[cur:exp_m.start()].rstrip()
            suffix_e = sentence[exp_m.start():].lstrip()
            if prefix_e and suffix_e and prefix_e[-1] not in {",", ";", ":", ".", "!", "?", "…", "-", "–", "—"}:
                p_exp = round(max(0.12, min(0.24, float(explicit_pause_sec))), 3)
                if p_exp <= remaining_budget_s + 1e-6:
                    segments.append((prefix_e + ",", True, p_exp))
                    cur = exp_m.start()
                    inserted += 1
                    remaining_budget_s = max(0.0, round(remaining_budget_s - p_exp, 4))

    for piv_match in _DRAMATIC_PIVOT_CLAUSE_RE.finditer(sentence):
        if inserted >= max_per_sent:
            break
        sep_pos = piv_match.end("sep")
        if sep_pos <= cur:
            continue
        setup_raw = sentence[cur:sep_pos].strip()
        if setup_raw.endswith(":"):
            setup_raw = setup_raw[:-1].rstrip() + ","
        elif not setup_raw.endswith(","):
            setup_raw = setup_raw + ","
        suffix = sentence[piv_match.end():].lstrip()
        if len(setup_raw.split()) < 4 or len(suffix.split()) < 3:
            continue
        pause_s = 0.18 if piv_match.group("sep") == ":" else 0.16
        if pause_s > remaining_budget_s + 1e-6:
            continue
        segments.append((setup_raw, True, pause_s))
        cur = piv_match.end()
        inserted += 1
        remaining_budget_s = max(0.0, round(remaining_budget_s - pause_s, 4))
        break

    for match in _SHOCK_PHRASE_RE.finditer(sentence):
        if inserted >= max_per_sent:
            break
        start = match.start()
        if start <= cur:
            continue
        prefix_raw = sentence[cur:start]
        prefix = prefix_raw.rstrip()
        suffix = sentence[start:].lstrip()
        if not prefix or not suffix:
            continue
        # Never stack on top of existing punctuation pauses
        if prefix[-1] in {",", ";", ":", ".", "!", "?", "…", "-", "–", "—"}:
            continue
        prefix_words = prefix.split()
        suffix_words = suffix.split()
        if len(prefix_words) < 3 or len(suffix_words) < 2:
            continue
        # Never split adjacent capitalized proper noun words or inside numbers
        last_pref_raw = prefix_words[-1]
        first_suf_raw = suffix_words[0]
        if _is_capitalized_proper_token(last_pref_raw) and _is_capitalized_proper_token(first_suf_raw):
            continue
        if _is_numeric_word_token(last_pref_raw):
            continue
        phrase_text = " ".join(match.group(0).split()).casefold()
        last_pref_low = _strip_word_punct(last_pref_raw).casefold()
        if phrase_text.startswith("hơn") and last_pref_low in _COMPARATIVE_ADJ_WORDS:
            continue

        is_pivot = bool(match.group("pivot"))
        pause_s = float(pause_cfg["shock_pause_long_sec"] if is_pivot else pause_cfg["shock_pause_default_sec"])
        pause_s = round(max(float(pause_cfg["shock_pause_min_sec"]), min(float(pause_cfg["shock_pause_max_sec"]), pause_s)), 3)
        if pause_s > remaining_budget_s + 1e-6:
            continue

        segments.append((prefix + ",", True, pause_s))
        cur = start
        inserted += 1
        remaining_budget_s = max(0.0, round(remaining_budget_s - pause_s, 4))

    if inserted == 0 and remaining_budget_s >= float(pause_cfg["shock_pause_default_sec"]) - 1e-6:
        sent_words = sentence.split()
        has_internal_punct = any(ch in sentence[:-1] for ch in (",", ";", ":", "—", "–"))
        if len(sent_words) >= 16 and not has_internal_punct:
            total_w = len(sent_words)
            for match in _LONG_PREDICATE_PIVOT_RE.finditer(sentence):
                start = match.start()
                if start <= cur:
                    continue
                prefix = sentence[cur:start].rstrip()
                suffix = sentence[start:].lstrip()
                if not prefix or not suffix:
                    continue
                prefix_words = prefix.split()
                suffix_words = suffix.split()
                frac = len(prefix_words) / float(max(1, total_w))
                if len(prefix_words) < 5 or len(suffix_words) < 4 or not (0.30 <= frac <= 0.72):
                    continue
                last_pref_raw = prefix_words[-1]
                first_suf_raw = suffix_words[0]
                if _is_capitalized_proper_token(last_pref_raw) and _is_capitalized_proper_token(first_suf_raw):
                    continue
                if _is_numeric_word_token(last_pref_raw):
                    continue
                pause_s = round(
                    max(float(pause_cfg["shock_pause_min_sec"]),
                        min(float(pause_cfg["shock_pause_max_sec"]), float(pause_cfg["shock_pause_default_sec"]))),
                    3,
                )
                segments.append((prefix + ",", True, pause_s))
                cur = start
                inserted += 1
                remaining_budget_s = max(0.0, round(remaining_budget_s - pause_s, 4))
                break

    tail = sentence[cur:].strip()
    if tail:
        segments.append((tail, False, 0.0))
    return segments, remaining_budget_s


def split_expressive_clauses(
    shaped_text: str,
    *,
    shot_index: int = 0,
    total_shots: int = 1,
    pause_params: dict[str, Any] | None = None,
    vo_spec: dict[str, Any] | None = None,
    three_mood_override: bool | None = None,
) -> list[dict[str, Any]]:
    """Split a normalized Vietnamese shot narration into expressive intonation clauses."""
    text = " ".join(str(shaped_text or "").split()).strip()
    if not text:
        return []
    pause_cfg = resolve_pause_params(pause_params)
    three_mood = bool(owner_voice_status().get("three_mood_ready")) if three_mood_override is None else bool(three_mood_override)
    raw_sentences = [p.strip() for p in re.split(r"(?<=[?!.…;])\s+", text) if p.strip()]
    if not raw_sentences:
        raw_sentences = [text]

    exp_phrase = normalize_vietnamese_narration(str(vo_spec.get("pause_before_phrase") or "")) if isinstance(vo_spec, dict) and vo_spec.get("pause_before_phrase") else ""
    exp_pause_s = float(vo_spec.get("pause_before_sec") or 0.0) if isinstance(vo_spec, dict) else 0.0
    exp_mood = str(vo_spec.get("mood") or "").strip().lower() if isinstance(vo_spec, dict) else ""
    exp_temp = float(vo_spec["temperature"]) if isinstance(vo_spec, dict) and vo_spec.get("temperature") is not None else None

    budget = float(pause_cfg["max_shot_pause_overhead_sec"])
    expanded_parts: list[tuple[str, bool, float, bool]] = []
    for sent in raw_sentences:
        sub_segs, budget = _split_sentence_shock_pauses(
            sent,
            pause_cfg,
            budget,
            explicit_pause_phrase=exp_phrase,
            explicit_pause_sec=exp_pause_s,
        )
        prev_was_setup = False
        for seg_text, is_setup, setup_pause_s in sub_segs:
            is_shock_reveal = prev_was_setup and not is_setup
            expanded_parts.append((seg_text, is_setup, setup_pause_s, is_shock_reveal))
            prev_was_setup = is_setup

    clauses: list[dict[str, Any]] = []
    n_parts = len(expanded_parts)
    for idx, (part, is_setup, setup_pause_s, is_shock_reveal) in enumerate(expanded_parts):
        clean = part.rstrip()
        if clean.endswith("?!"):
            clean = clean[:-2] + ("?" if _QUESTION_WORDS_RE.search(clean) else "!")
        elif clean.endswith("!?"):
            clean = clean[:-2] + "!"
        elif clean.endswith(";"):
            clean = clean[:-1] + "."
        elif clean.endswith("…"):
            clean = clean[:-1] + "."
        if not clean.endswith((".", "?", "!", ",")):
            clean += "."
        ending = clean[-1]
        low = clean.casefold()
        is_hook_or_finale = (exp_mood in {"hook", "climax", "finale"}) if exp_mood else ((shot_index == 0) or (total_shots >= 2 and shot_index >= total_shots - 1))
        if is_setup:
            role = "pre_shock_setup"
            temp_def = 0.40 if three_mood else (0.64 if is_hook_or_finale else 0.55)
            temp, top_k, top_p, gain_db = temp_def, (35 if is_hook_or_finale else 30), (0.88 if is_hook_or_finale else 0.85), -0.35
            pause_s = max(0.15, min(0.18, float(setup_pause_s)))
        elif ending == "?":
            role = "question_hook"
            temp_def = (0.44 if is_hook_or_finale else 0.43) if three_mood else (0.67 if is_hook_or_finale else 0.58)
            temp, top_k, top_p, gain_db = temp_def, (35 if is_hook_or_finale else 30), (0.88 if is_hook_or_finale else 0.85), 0.70 if is_shock_reveal else 0.45
            pause_s = 0.18 if idx < n_parts - 1 else 0.06
        elif ending == "!":
            role = "wow_exclamation"
            base_exc = (0.43 if exp_mood == "story" else 0.45) if three_mood else 0.68
            temp, top_k, top_p, gain_db = (exp_temp if (exp_mood == "story" and exp_temp is not None) else base_exc), (30 if exp_mood == "story" else 35), (0.85 if exp_mood == "story" else 0.88), 0.90 if is_shock_reveal else 0.70
            pause_s = 0.18 if idx < n_parts - 1 else 0.06
        elif is_shock_reveal:
            role = "shock_reveal"
            temp_def = (0.44 if is_hook_or_finale else 0.43) if three_mood else (0.66 if is_hook_or_finale else 0.58)
            temp, top_k, top_p, gain_db = temp_def, (35 if is_hook_or_finale else 30), (0.88 if is_hook_or_finale else 0.85), 0.60
            pause_s = 0.16 if idx < n_parts - 1 else 0.06
        elif any(kw in low for kw in ("thực tế,", "thế nhưng,", "tuy nhiên,", "thế rồi,", "đáng kinh ngạc", "bất ngờ thay", "chỉ có duy nhất")):
            role = "contrast_pivot"
            temp_def = (0.43 if is_hook_or_finale else 0.42) if three_mood else (0.65 if is_hook_or_finale else 0.57)
            temp, top_k, top_p, gain_db = (exp_temp if exp_temp is not None else temp_def), (35 if is_hook_or_finale else 30), (0.88 if is_hook_or_finale else 0.85), 0.35
            pause_s = 0.16 if idx < n_parts - 1 else 0.06
        elif (exp_mood == "finale" or (not exp_mood and total_shots >= 2 and shot_index >= total_shots - 1)) and idx == n_parts - 1:
            role = "finale_payoff"
            temp_def = 0.42 if three_mood else 0.66
            temp, top_k, top_p, gain_db = (exp_temp if exp_temp is not None else temp_def), 35, 0.88, 0.30
            pause_s = 0.06
        else:
            role = "documentary_warm"
            has_punch = bool(re.search(r"\d", low)) or any(
                w in low for w in ("tỷ", "triệu", "thẳng ra", "nước sâu", "chiến lược", "cao tốc", "biên giới", "hoàn thành")
            )
            if is_hook_or_finale:
                temp_def = (0.45 if exp_mood == "climax" else 0.44) if three_mood else 0.67
                temp, top_k, top_p, gain_db = (exp_temp if exp_temp is not None else temp_def), 35, 0.88, 0.40
            elif has_punch:
                temp_def = 0.42 if three_mood else 0.57
                temp, top_k, top_p, gain_db = (exp_temp if exp_temp is not None else temp_def), 30, 0.85, 0.15
            else:
                temp_def = 0.41 if three_mood else 0.56
                temp, top_k, top_p, gain_db = (exp_temp if exp_temp is not None else temp_def), 30, 0.85, -0.25
            pause_s = 0.16 if idx < n_parts - 1 else 0.06
        if exp_temp is not None:
            temp = max(0.35, min(0.70, float(temp)))
            if exp_mood == "story":
                top_k, top_p = 30, 0.85
            elif exp_mood in {"hook", "climax", "finale"} and not is_setup:
                top_k, top_p = 35, 0.88
        elif exp_mood == "story":
            lo_s, hi_s = (0.40, 0.44) if three_mood else (0.55, 0.58)
            temp = max(lo_s, min(hi_s, float(temp)))
            top_k, top_p = 30, 0.85
        clauses.append({
            "text": clean,
            "ending": ending,
            "role": role,
            "temperature": temp,
            "top_k": top_k,
            "top_p": top_p,
            "gain_db": gain_db,
            "pause_after_sec": round(float(pause_s), 3),
        })
    return clauses


def _phonemize_clause_preserving_emotion(clause_text: str) -> str:
    """Phonemize one clause while defeating sea_g2p's `<5 word -> '.'` override on `?`, `!`, and `,`."""
    from vieneu_utils import phonemize_text as _pt

    clean = expand_numbers_to_vietnamese_words(str(clause_text or "").strip())
    if not clean:
        return ""
    ending = clean[-1] if clean[-1] in {"?", "!", ".", ","} else ""
    if "[" in clean or "<|emotion_" in clean:
        ph = _pt.phonemize_text_with_emotions(clean)
    else:
        ph = _pt._get_pipeline().run(clean, punc_norm=(ending not in {"?", "!", ","}))
    ph = str(ph or "").strip()
    if ending in {"?", "!", ","} and ph:
        if ph[-1] in {".", ",", ";", ":"}:
            ph = ph[:-1] + ending
        elif ph[-1] not in {"?", "!", ","}:
            ph = ph + ending
    return ph


def _apply_soft_emphasis_gain(wav: np.ndarray, gain_db: float) -> np.ndarray:
    """Apply subtle headroom-safe gain boost on exclamation/question clauses."""
    arr = np.asarray(wav, dtype=np.float32)
    if arr.size == 0 or abs(gain_db) < 0.05:
        return arr
    scaled = arr * float(10.0 ** (gain_db / 20.0))
    mag = np.abs(scaled)
    # Soft-knee knee above 0.86 preserves natural crest without hard digital clipping.
    return np.where(
        mag > 0.86,
        np.sign(scaled) * (0.86 + 0.12 * np.tanh((mag - 0.86) / 0.12)),
        scaled,
    ).astype(np.float32)


def _trim_join_edge_silence(
    wav: np.ndarray,
    sr: int,
    *,
    trim_head: bool,
    trim_tail: bool,
) -> np.ndarray:
    """Trim dead padding at internal shock-pause joins so pause duration matches target 120-180ms."""
    arr = np.asarray(wav, dtype=np.float32)
    if arr.size < round(0.06 * sr) or (not trim_head and not trim_tail):
        return arr
    mag = np.abs(arr)
    peak = float(mag.max())
    if peak < 0.01:
        return arr
    thr = max(0.002, peak * 0.008)
    active = np.flatnonzero(mag >= thr)
    if active.size == 0:
        return arr
    head_margin = round(0.040 * sr)
    tail_margin = round(0.025 * sr)
    start = max(0, int(active[0]) - head_margin) if trim_head else 0
    end = min(len(arr), int(active[-1]) + 1 + tail_margin) if trim_tail else len(arr)
    if end - start < round(0.05 * sr):
        return arr
    sliced = arr[start:end].copy()
    fade_n = min(round(0.006 * sr), len(sliced) // 6)
    if fade_n > 0:
        if trim_head and start > 0:
            sliced[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
        if trim_tail and end < len(arr):
            sliced[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
    return sliced


def _expand_lead_pivot_micropause(
    wav: np.ndarray,
    sr: int,
    clause_text: str,
) -> tuple[np.ndarray, float | None]:
    """Expand a 2-3 word dramatic opener comma breath ('Thế nhưng,', 'Theo bạn,') to 200-250 ms."""
    arr = np.asarray(wav, dtype=np.float32)
    m = _LEAD_PIVOT_OPENER_RE.match(str(clause_text or ""))
    if not m or sr <= 0:
        return arr, None
    opener = m.group("opener")
    rest = m.group("rest")
    if len(opener.split()) > 4 or len(rest.split()) < 3 or arr.size < round(0.70 * sr):
        return arr, None
    peak = float(np.max(np.abs(arr)))
    if peak < 0.01:
        return arr, None
    active = np.flatnonzero(np.abs(arr) >= max(0.004, peak * 0.025))
    if active.size < round(0.55 * sr):
        return arr, None
    active_start_s = float(active[0]) / float(sr)
    active_end_s = float(active[-1]) / float(sr)
    n_syl = max(2, len(opener.split()))
    w0_s = max(0.18, active_start_s + 0.13 * n_syl)
    w1_s = min(active_end_s - 0.40, active_start_s + 0.34 * n_syl + 0.20)
    if w1_s <= w0_s + 0.10:
        return arr, None

    hop = max(1, int(round(0.010 * sr)))
    n_frames = arr.size // hop
    if n_frames < 50:
        return arr, None
    fmat = arr[: n_frames * hop].reshape(n_frames, hop)
    rms = np.sqrt(np.mean(fmat * fmat, axis=1))
    frame_db = 20.0 * np.log10(np.maximum(rms, 1e-7))
    act_f0 = max(0, int(active[0]) // hop)
    act_f1 = min(n_frames - 1, int(active[-1]) // hop)
    if act_f1 <= act_f0:
        return arr, None
    speech_p85_db = float(np.percentile(frame_db[act_f0 : act_f1 + 1], 85))
    f0 = max(act_f0 + 1, int(np.floor(w0_s * sr / hop)))
    f1 = min(act_f1 - 1, int(np.ceil(w1_s * sr / hop)))
    if f1 <= f0:
        return arr, None

    f_min = f0 + int(np.argmin(frame_db[f0 : f1 + 1]))
    min_db = float(frame_db[f_min])
    if min_db > speech_p85_db - 10.0:
        return arr, None
    valley_thr = speech_p85_db - 12.0
    g_l = f_min
    while g_l > f0 and frame_db[g_l - 1] <= valley_thr:
        g_l -= 1
    g_r = f_min
    while g_r < f1 and frame_db[g_r + 1] <= valley_thr:
        g_r += 1
    existing_gap_s = (g_r - g_l + 1) * (hop / float(sr))
    target_s = 0.24 if m.group("sep") == ":" else 0.22
    needed_s = target_s - existing_gap_s
    if needed_s <= 0.035:
        return arr, (round(min(0.25, max(existing_gap_s, 0.20)), 3) if existing_gap_s >= 0.19 else None)

    split_i = int(round((0.5 * (g_l + g_r) + 0.5) * hop))
    zc_rad = min(int(round(0.005 * sr)), split_i - 1, arr.size - split_i - 1)
    if zc_rad > 4:
        local = split_i - zc_rad + int(np.argmin(np.abs(arr[split_i - zc_rad : split_i + zc_rad])))
        split_i = local
    if split_i <= 16 or split_i >= arr.size - 16:
        return arr, None

    left = arr[:split_i].copy()
    right = arr[split_i:].copy()
    fade_n = min(int(round(0.008 * sr)), left.size // 4, right.size // 4)
    if fade_n > 0:
        left[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
        right[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
    pad = np.zeros(int(round(needed_s * sr)), dtype=np.float32)
    return np.concatenate([left, pad, right]), round(target_s, 3)


def _apply_expressive_contour_relief(wav: np.ndarray, sr: int, role: str) -> np.ndarray:
    """Disabled: preserve 100% natural 6-tone Northern Vietnamese pitch & amplitude contours."""
    del sr, role
    return np.asarray(wav, dtype=np.float32)


def _synthesize_clauses_expressive(
    engine: Any,
    clauses: list[dict[str, Any]],
    *,
    voice: str,
    speaker_emb_override: np.ndarray | None = None,
    ref_codes_override: np.ndarray | None = None,
    out_micropauses: list[float] | None = None,
) -> np.ndarray:
    """Synthesize expressive clauses individually with distinct sampling + pauses."""
    from vieneu_utils.core_utils import max_expected_frames, split_into_chunks_v2

    if speaker_emb_override is not None:
        speaker_emb = speaker_emb_override
        ref_codes = ref_codes_override
    else:
        speaker_emb, ref_codes = engine._resolve_ref(voice, None, True, True)
    sr = int(getattr(engine, "sample_rate", 48000) or 48000)
    clause_wavs: list[np.ndarray] = []
    silence_ps: list[float] = []
    active_clauses = [c for c in clauses]
    for idx, clause in enumerate(active_clauses):
        ph = _phonemize_clause_preserving_emotion(clause["text"])
        if not ph:
            continue
        sub_phs = split_into_chunks_v2(ph, max_chunk_size=256, min_chunk_size=10) if len(ph) > 256 else [ph]
        sub_wavs: list[np.ndarray] = []
        for sub in sub_phs:
            sub_text = str(getattr(sub, "text", sub) or "").strip()
            if not sub_text:
                continue
            cap = min(300, max(24, int(max_expected_frames(sub_text))))
            w = engine.engine.infer(
                phonemes=sub_text,
                speaker_emb=speaker_emb,
                ref_codes=ref_codes,
                use_ref_codes=True,
                temperature=clause["temperature"],
                top_k=clause["top_k"],
                top_p=clause["top_p"],
                max_new_frames=cap,
                repetition_penalty=1.2,
                repetition_window=64,
            )
            sub_wavs.append(np.asarray(w, dtype=np.float32))
        if not sub_wavs:
            continue
        joined_clause = np.concatenate(sub_wavs) if len(sub_wavs) > 1 else sub_wavs[0]
        if len(active_clauses) > 1:
            joined_clause = _trim_join_edge_silence(
                joined_clause,
                sr,
                trim_head=(idx > 0),
                trim_tail=(idx < len(active_clauses) - 1),
            )
        joined_clause = _apply_soft_emphasis_gain(joined_clause, float(clause["gain_db"]))
        clause_wavs.append(joined_clause)
        if idx < len(active_clauses) - 1:
            silence_ps.append(float(clause["pause_after_sec"]))
    if len(silence_ps) >= len(clause_wavs):
        silence_ps = silence_ps[: max(0, len(clause_wavs) - 1)]
    if not clause_wavs:
        return np.array([], dtype=np.float32)
    try:
        from vieneu.standard import join_audio_chunks
        combined = join_audio_chunks(clause_wavs, sr, silence_ps=silence_ps)
    except Exception:
        parts = [clause_wavs[0]]
        for i in range(1, len(clause_wavs)):
            gap_n = round(sr * (silence_ps[i - 1] if i - 1 < len(silence_ps) else 0.20))
            if gap_n > 0:
                parts.append(np.zeros(gap_n, dtype=np.float32))
            parts.append(clause_wavs[i])
        combined = np.concatenate(parts) if len(parts) > 1 else parts[0]
    if callable(getattr(engine, "_apply_watermark", None)):
        combined = engine._apply_watermark(combined)
    return np.asarray(combined, dtype=np.float32)


def _expressive_prosody_params(
    text: str,
    shot_index: int = 0,
    total_shots: int = 1,
    base_speed: float = 1.0,
    vo_spec: dict[str, Any] | None = None,
    three_mood_override: bool | None = None,
) -> dict[str, Any]:
    """Choose V23.6.2 Northern-locked prosody: multi-mood calibrated 0.40-0.45 OR 1-ref fallback."""
    raw = str(text or "")
    low = raw.casefold()
    speed_clamp = lambda factor: round(min(1.35, max(0.85, float(base_speed) * factor)), 3)
    three_mood = bool(owner_voice_status().get("three_mood_ready")) if three_mood_override is None else bool(three_mood_override)

    def _pick_p(h_val: float, f_val: float, s_val: float) -> float:
        return h_val if three_mood else 0.85

    def _pick_k() -> int:
        return 35 if three_mood else 30

    if isinstance(vo_spec, dict) and vo_spec.get("mood"):
        mood = str(vo_spec.get("mood") or "story").strip().lower()
        if mood in {"hook", "climax", "story", "finale"}:
            prof_map = {
                "hook": "hook_engaging",
                "climax": "urgent_climax",
                "story": "documentary_warm",
                "finale": "finale_payoff",
            }
            def_speed = 1.04 if mood in {"hook", "climax"} else (0.96 if mood == "finale" else 1.00)
            if three_mood:
                def_temp = 0.44 if mood == "hook" else (0.45 if mood == "climax" else (0.42 if mood == "finale" else 0.41))
                hook_db = -15.0
                fin_db = -15.8
            else:
                def_temp = 0.64 if mood in {"hook", "climax"} else (0.58 if mood == "finale" else 0.57)
                hook_db = -14.7  # +1.5 dB boost over -16.2 dBFS story baseline
                fin_db = -15.8
            eff_speed = speed_clamp(float(vo_spec.get("speed") or def_speed))
            temp = round(float(vo_spec["temperature"] if vo_spec.get("temperature") is not None else def_temp), 3)
            is_exc = mood in {"hook", "climax", "finale"}
            top_p = float(vo_spec.get("top_p") or (_pick_p(0.88, 0.88, 0.85) if is_exc else 0.85))
            top_k = int(vo_spec.get("top_k") or (_pick_k() if is_exc else 30))
            if vo_spec.get("gain_offset_db") is not None:
                target_db = round(-16.2 + float(vo_spec["gain_offset_db"]), 2)
            elif mood in {"hook", "climax"}:
                target_db = hook_db
            elif mood == "finale":
                target_db = fin_db
            else:
                target_db = -16.2
            return {
                "profile": prof_map[mood],
                "effective_speed": eff_speed,
                "temperature": temp,
                "top_p": top_p,
                "top_k": top_k,
                "target_active_dbfs": target_db,
                "silence_p": 0.18 if mood == "finale" else 0.16,
            }
    if shot_index == 0:
        return {
            "profile": "hook_engaging",
            "effective_speed": speed_clamp(1.04),
            "temperature": 0.44 if three_mood else 0.64,
            "top_p": 0.88 if three_mood else 0.85,
            "top_k": 35 if three_mood else 30,
            "target_active_dbfs": -15.0 if three_mood else -14.7,
            "silence_p": 0.16,
        }
    if total_shots >= 2 and shot_index >= total_shots - 1:
        return {
            "profile": "finale_payoff",
            "effective_speed": speed_clamp(0.96),
            "temperature": 0.42 if three_mood else 0.58,
            "top_p": 0.88 if three_mood else 0.85,
            "top_k": 35 if three_mood else 30,
            "target_active_dbfs": -15.8,
            "silence_p": 0.18,
        }
    if "!" in raw or any(kw in low for kw in (
        "khổng lồ", "rung chuyển", "siết hẹp", "cô độc", "chấn động",
        "thảm họa", "duy nhất", "cực mạnh", "đổi vận", "bứt phá mạnh",
        "thống trị", "vượt mặt", "kỷ lục", "trống trơn", "biến mất",
        "điên rồ", "giá băng", "đứng hình",
    )):
        return {
            "profile": "urgent_climax",
            "effective_speed": speed_clamp(1.04),
            "temperature": 0.45 if three_mood else 0.64,
            "top_p": 0.88 if three_mood else 0.85,
            "top_k": 35 if three_mood else 30,
            "target_active_dbfs": -15.0 if three_mood else -14.7,
            "silence_p": 0.16,
        }
    if "?" in raw:
        return {
            "profile": "question_hook",
            "effective_speed": speed_clamp(1.00),
            "temperature": 0.43 if three_mood else 0.58,
            "top_p": 0.85,
            "top_k": 30,
            "target_active_dbfs": -16.2,
            "silence_p": 0.17,
        }
    if re.search(r"\d", low) or any(
        kw in low for kw in ("nhưng", "tuy nhiên", "thực tế", "kỳ lạ", "bất ngờ", "ngược lại")
    ):
        return {
            "profile": "dramatic_reveal",
            "effective_speed": speed_clamp(1.00),
            "temperature": 0.42 if three_mood else 0.57,
            "top_p": 0.85,
            "top_k": 30,
            "target_active_dbfs": -16.2,
            "silence_p": 0.16,
        }
    if any(kw in low for kw in ("hợp lưu", "cơ chế", "quỹ đạo", "vì sao", "tại sao", "chảy")):
        return {
            "profile": "mechanism_explainer",
            "effective_speed": speed_clamp(1.00),
            "temperature": 0.41 if three_mood else 0.56,
            "top_p": 0.85,
            "top_k": 30,
            "target_active_dbfs": -16.2,
            "silence_p": 0.16,
        }
    return {
        "profile": "documentary_warm",
        "effective_speed": speed_clamp(1.00),
        "temperature": 0.41 if three_mood else 0.57,
        "top_p": 0.85,
        "top_k": 30,
        "target_active_dbfs": -16.2,
        "silence_p": 0.16,
    }


def trim_trailing_silence(
    samples: np.ndarray,
    sr: int,
    *,
    fade_out_ms: float = 35.0,
    trim_leading: bool = True,
) -> np.ndarray:
    """Trim dead silence & detached trailing hallucination bursts ('M.'/'Đ'/'am') and apply 35ms raised-cosine fade-out."""
    arr_in = np.asarray(samples)
    if arr_in.size == 0 or sr <= 0:
        return arr_in
    was_int16 = arr_in.dtype == np.int16 or arr_in.dtype == np.dtype("<i2")
    orig_ndim = arr_in.ndim
    arr = arr_in.astype(np.float32) / 32768.0 if was_int16 else arr_in.astype(np.float32)
    frames = arr.reshape(-1, 1) if orig_ndim == 1 else arr
    n_tot = int(frames.shape[0])
    if n_tot < max(8, round(0.06 * sr)):
        return arr_in

    mono_abs = np.max(np.abs(frames), axis=1)
    peak = float(mono_abs.max()) if mono_abs.size else 0.0
    if peak < 0.01:
        return arr_in

    hop = max(1, int(round(0.010 * sr)))
    n_f = n_tot // hop
    if n_f < 8:
        sliced = frames.copy()
    else:
        fmat = mono_abs[: n_f * hop].reshape(n_f, hop)
        frms = np.sqrt(np.mean(fmat * fmat, axis=1))
        thr = max(0.0025, peak * 0.012)
        act_frames = np.flatnonzero(frms >= thr)
        if act_frames.size == 0:
            sliced = frames.copy()
        else:
            f_start = int(act_frames[0])
            f_end = int(act_frames[-1])
            # Strip detached short end-artifact burst ('M.' / 'Đ' / 'am') separated by >= 80ms silence valley
            if (f_end - f_start) >= 55:
                scan_from = max(f_start + 35, f_end - 36)
                gap_run = 0
                gap_start = -1
                last_speech_before_gap = -1
                main_p80 = float(np.percentile(frms[f_start : f_end + 1], 80))
                for fi in range(f_end, scan_from - 1, -1):
                    if frms[fi] < thr * 1.4:
                        if gap_run == 0:
                            tail_slice = frms[fi + 1 : f_end + 1]
                            tail_len = int(tail_slice.size)
                            tail_max = float(tail_slice.max()) if tail_len > 0 else 0.0
                            if 1 <= tail_len <= 14 and tail_max < main_p80 * 0.48:
                                gap_start = fi
                                gap_run = 1
                            else:
                                break
                        else:
                            gap_run += 1
                    else:
                        if gap_run >= 8:
                            last_speech_before_gap = fi
                            break
                        gap_run = 0
                        gap_start = -1
                if last_speech_before_gap >= f_start and gap_run >= 8 and gap_start > last_speech_before_gap:
                    f_end = last_speech_before_gap

            pre_samp = round(0.032 * sr) if trim_leading else 0
            post_samp = round(0.022 * sr)
            s_idx = max(0, f_start * hop - pre_samp) if trim_leading else 0
            e_idx = min(n_tot, (f_end + 1) * hop + post_samp)
            if e_idx - s_idx < round(0.08 * sr):
                s_idx, e_idx = 0, n_tot
            sliced = frames[s_idx:e_idx].copy()

    fade_in_n = min(round(0.006 * sr), sliced.shape[0] // 4) if trim_leading else 0
    fade_out_n = min(round((max(5.0, float(fade_out_ms)) * 0.001) * sr), sliced.shape[0] // 3)
    if fade_in_n > 0:
        sliced[:fade_in_n] *= np.linspace(0.0, 1.0, fade_in_n, dtype=np.float32)[:, None]
    if fade_out_n > 0:
        t_u = np.arange(1, fade_out_n + 1, dtype=np.float32) / float(fade_out_n)
        ramp_out = (0.5 * (1.0 + np.cos(np.pi * t_u))).astype(np.float32)[:, None]
        sliced[-fade_out_n:] *= ramp_out

    if orig_ndim == 1:
        sliced = sliced.reshape(-1)
    if was_int16:
        return np.clip(np.round(sliced * 32767.0), -32768, 32767).astype("<i2")
    return sliced.astype(np.float32)


def _trim_wav_endpoints(path: Path, *, fade_out_ms: float = 35.0) -> None:
    """Trim dead leading/trailing synthesis silence and stray end bursts cleanly via trim_trailing_silence."""
    try:
        with wave.open(str(path), "rb") as src:
            ch = src.getnchannels()
            sw = src.getsampwidth()
            rate = src.getframerate()
            nframes = src.getnframes()
            if ch <= 0 or sw != 2 or nframes <= 0 or rate <= 0:
                return
            raw_bytes = src.readframes(nframes)
        frame_bytes = 2 * ch
        usable = (len(raw_bytes) // frame_bytes) * frame_bytes
        if usable <= 0:
            return
        pcm = np.frombuffer(memoryview(raw_bytes)[:usable], dtype="<i2")
        frames = pcm.reshape(-1, ch)
    except (wave.Error, OSError, ValueError):
        return
    if frames.shape[0] <= 0:
        return
    trimmed = trim_trailing_silence(frames, rate, fade_out_ms=fade_out_ms, trim_leading=True)
    tmp = path.with_name(f".{path.stem}.{uuid.uuid4().hex[:8]}.trim.wav")
    try:
        with wave.open(str(tmp), "wb") as dst:
            dst.setnchannels(ch)
            dst.setsampwidth(2)
            dst.setframerate(rate)
            dst.writeframes(np.asarray(trimmed, dtype="<i2").tobytes())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def _normalize_shot_vocal_loudness(wav_path: Path, target_active_dbfs: float = -15.2) -> None:
    """Lock per-shot active vocal RMS to broadcast presence level (~ -14.5 LUFS) with soft ceiling."""
    try:
        with wave.open(str(wav_path), "rb") as src:
            ch = int(src.getnchannels() or 1)
            sw = int(src.getsampwidth() or 2)
            sr = int(src.getframerate() or 48000)
            nframes = int(src.getnframes() or 0)
            if ch <= 0 or sw != 2 or sr <= 0 or nframes <= round(0.08 * sr):
                return
            raw_bytes = src.readframes(nframes)
    except (wave.Error, OSError):
        return
    frame_bytes = 2 * ch
    usable = (len(raw_bytes) // frame_bytes) * frame_bytes
    if usable <= 0:
        return
    pcm = np.frombuffer(memoryview(raw_bytes)[:usable], dtype="<i2").astype(np.float32) / 32768.0
    mono = pcm.reshape(-1, ch).mean(axis=1) if ch > 1 else pcm
    hop = max(1, int(round(0.020 * sr)))
    n_f = mono.size // hop
    if n_f < 4:
        return
    fmat = mono[: n_f * hop].reshape(n_f, hop)
    frame_e = np.mean(fmat * fmat, axis=1)
    frame_db = 10.0 * np.log10(np.maximum(frame_e, 1e-12))
    thr_db = max(-38.0, float(np.percentile(frame_db, 90)) - 18.0)
    active = frame_db >= thr_db
    if not np.any(active):
        return
    active_rms_db = 10.0 * np.log10(max(1e-12, float(np.mean(frame_e[active]))))
    gain_db = max(-4.0, min(5.5, float(target_active_dbfs) - active_rms_db))
    if abs(gain_db) < 0.15:
        return
    scaled = pcm * float(10.0 ** (gain_db / 20.0))
    mag = np.abs(scaled)
    limited = np.where(
        mag > 0.83,
        np.sign(scaled) * (0.83 + 0.07 * np.tanh((mag - 0.83) / 0.07)),
        scaled,
    )
    pcm_out = np.clip(np.round(limited * 32767.0), -32768, 32767).astype("<i2")
    tmp = wav_path.with_name(f".{wav_path.stem}.{uuid.uuid4().hex[:8]}.act.wav")
    try:
        with wave.open(str(tmp), "wb") as dst:
            dst.setnchannels(ch)
            dst.setsampwidth(2)
            dst.setframerate(sr)
            dst.writeframes(pcm_out.tobytes())
        os.replace(tmp, wav_path)
    finally:
        tmp.unlink(missing_ok=True)


def _pcm16(source: Path, target: Path, speed: float, expressive_profile: str = "") -> None:
    del expressive_profile
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise VieNeuError("Thiếu ffmpeg để chuẩn hóa VieNeu WAV thành PCM 16-bit")
    filters: list[str] = list(BROADCAST_PRESENCE_FILTERS)
    if abs(speed - 1.0) > 0.001:
        filters.append(f"atempo={speed:.4f}")
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
        "-filter:a", ",".join(filters),
        "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(target),
    ]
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
    except (wave.Error, OSError, ZeroDivisionError) as exc:
        raise VieNeuError(f"VieNeu tạo WAV không hợp lệ: {path}: {exc}") from exc


def _infer_accepts_kwarg(infer_fn: Any, kw: str) -> bool:
    """Return True if VieNeu infer callable explicitly declares parameter or **kwargs."""
    try:
        import inspect

        params = inspect.signature(infer_fn).parameters
    except (TypeError, ValueError):
        return False
    if kw in params:
        return True
    return any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())


def _tts_cache_key(
    *,
    mode: str,
    voice: str,
    shaped_text: str,
    prosody: dict[str, Any],
    shot_index: int = 0,
    total_shots: int = 1,
    pause_params: dict[str, Any] | None = None,
    owner_voice_sha256: str = "",
    vo_spec: dict[str, Any] | None = None,
    three_mood_override: bool | None = None,
) -> str:
    resolved_pause = resolve_pause_params(pause_params)
    clauses = split_expressive_clauses(
        shaped_text,
        shot_index=shot_index,
        total_shots=total_shots,
        pause_params=resolved_pause,
        vo_spec=vo_spec,
        three_mood_override=three_mood_override,
    )
    payload = {
        "provider": "vieneu",
        "mode": mode,
        "voice_id": voice,
        **({"owner_voice_sha256": owner_voice_sha256} if owner_voice_sha256 else {}),
        "expressive_version": EXPRESSIVE_VERSION,
        "phonetic_engine_version": PHONETIC_ENGINE_VERSION,
        "presence_sig": hashlib.sha256((",".join(BROADCAST_PRESENCE_FILTERS) + ":north_lock_v4_23_4").encode("utf-8")).hexdigest()[:12],
        "pause_params": resolved_pause,
        "profile": prosody["profile"],
        "effective_speed": prosody["effective_speed"],
        "temperature": prosody["temperature"],
        "top_p": prosody.get("top_p", 0.85),
        "top_k": prosody.get("top_k", 30),
        "target_active_dbfs": prosody.get("target_active_dbfs", -16.2),
        "silence_p": prosody["silence_p"],
        "clauses": [
            (c["role"], c["ending"], round(float(c["pause_after_sec"]), 3), round(float(c["gain_db"]), 3), c["text"])
            for c in clauses
        ],
        "shaped_text": shaped_text,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _copy_atomic(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.stem}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def _prune_tts_cache(cache_dir: Path) -> None:
    try:
        entries = [
            p for p in cache_dir.iterdir()
            if p.is_file() and p.suffix.lower() == ".wav" and not _is_link_or_junction(p)
        ]
    except OSError:
        return
    if len(entries) <= _TTS_CACHE_MAX_FILES:
        return
    entries.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in entries[_TTS_CACHE_MAX_FILES:]:
        try:
            stale.unlink(missing_ok=True)
        except OSError:
            pass


def synthesize(text: str, output: Path, *, mode: str = DEFAULT_MODE,
               voice: str = DEFAULT_VOICE, speed: float = 1.0,
               shot_index: int = 0, total_shots: int = 1,
               pause_params: dict[str, Any] | None = None,
               vo_spec: dict[str, Any] | None = None,
               use_cache: bool = True,
               allow_preset_fallback: bool | None = None) -> dict[str, Any]:
    text = text.strip()
    if not text:
        raise VieNeuError("Không có lời thoại để tạo giọng")
    if not 0.5 <= speed <= 2.0:
        raise VieNeuError("Tốc độ giọng phải nằm trong khoảng 0.5–2.0")
    raw_voice = str(voice or default_voice_id()).strip() or default_voice_id()
    owner_sha = ""
    voice_source = "licensed_preset"
    resolved_voice = raw_voice
    if is_owner_voice_id(raw_voice):
        gate = require_owner_voice(mode=mode, allow_preset_fallback=allow_preset_fallback)
        if gate["owner_voice_active"]:
            resolved_voice = OWNER_VOICE_ID
            owner_sha = str(gate["ref_sha256"] or "")
            voice_source = "owner_cloned_voice"
        else:
            resolved_voice = BUILTIN_PRESET_VOICE
            owner_sha = ""
            voice_source = "licensed_preset"
    voices = {item["id"] for item in list_voices(mode)}
    if resolved_voice not in voices:
        if resolved_voice == BUILTIN_PRESET_VOICE and OWNER_VOICE_ID in voices and not allow_preset_fallback:
            raise VieNeuError(f"Thiếu preset '{BUILTIN_PRESET_VOICE}' trong VieNeu-TTS {mode}")
        raise VieNeuError(f"Voice '{resolved_voice}' không tồn tại trong VieNeu-TTS {mode}")
    voice_profile = OWNER_VOICE_PROFILE if voice_source == "owner_cloned_voice" else "licensed_preset_haidang"
    owner_active = voice_source == "owner_cloned_voice"
    resolved_pause = resolve_pause_params(pause_params)
    shaped = _shape_expressive_narration(text, shot_index=shot_index, total_shots=total_shots)
    spoken_for_tts = expand_numbers_to_vietnamese_words(shaped)
    use_multi_mood_low_temp = bool(owner_active and owner_voice_status().get("three_mood_ready"))
    prosody = _expressive_prosody_params(
        text, shot_index=shot_index, total_shots=total_shots, base_speed=speed, vo_spec=vo_spec,
        three_mood_override=use_multi_mood_low_temp,
    )
    requested_mood = select_owner_mood(text, prosody["profile"], vo_spec=vo_spec)
    owner_profile = _resolve_owner_mood_profile(requested_mood) if (owner_active and mode == "v3turbo" and owner_sha) else None
    if owner_active and mode == "v3turbo" and owner_profile is None:
        eff_fb = _env_allow_preset_fallback() if allow_preset_fallback is None else bool(allow_preset_fallback)
        if not eff_fb:
            raise VieNeuError("Lỗi nạp đặc trưng owner_v3turbo.npz / mood .npz (fail-fast)")
        resolved_voice = BUILTIN_PRESET_VOICE
        owner_sha = ""
        voice_source = "licensed_preset"
        voice_profile = "licensed_preset_haidang"
        owner_active = False
    resolved_mood = str(owner_profile["resolved_mood"]) if owner_profile else ("default" if owner_sha else "preset")
    cache_owner_sha = (
        f"{resolved_mood}:{owner_profile['ref_sha256']}"
        if owner_profile and owner_profile.get("ref_sha256")
        else owner_sha
    )
    clauses = split_expressive_clauses(
        shaped,
        shot_index=shot_index,
        total_shots=total_shots,
        pause_params=resolved_pause,
        vo_spec=vo_spec,
        three_mood_override=use_multi_mood_low_temp,
    )
    clause_roles = [str(c.get("role") or "") for c in clauses]
    shock_pauses = [
        round(float(c["pause_after_sec"]), 3)
        for c in clauses
        if c.get("role") == "pre_shock_setup"
    ]
    micropauses: list[float] = []
    cache_dir = TTS_CACHE_DIR
    cache_key = _tts_cache_key(
        mode=mode,
        voice=resolved_voice,
        shaped_text=f"{shaped}|numv1:{spoken_for_tts}" if spoken_for_tts != shaped else shaped,
        prosody=prosody,
        shot_index=shot_index,
        total_shots=total_shots,
        pause_params=resolved_pause,
        owner_voice_sha256=cache_owner_sha,
        vo_spec=vo_spec,
        three_mood_override=use_multi_mood_low_temp,
    )
    cache_safe = not _is_link_or_junction(cache_dir.parent) and not _is_link_or_junction(cache_dir)
    cached_wav = cache_dir / f"{cache_key}.wav"
    if use_cache and cache_safe and cached_wav.is_file() and not _is_link_or_junction(cached_wav):
        try:
            if cached_wav.resolve().is_relative_to(cache_dir.resolve()) and cached_wav.stat().st_size > 44:
                c_info = wav_info(cached_wav)
                if c_info["sample_width"] == 2 and c_info["sample_rate"] == 48000 and c_info["duration_seconds"] > 0.02:
                    _copy_atomic(cached_wav, output)
                    return {
                        "path": str(output), "provider": "vieneu", "library_version": package_status().get("version"),
                        "mode": mode, "voice_id": resolved_voice, "voice_source": voice_source,
                        "owner_voice_active": owner_active,
                        "voice_profile": voice_profile,
                        "phonetic_engine": PHONETIC_ENGINE_VERSION,
                        "ref_sha256": owner_sha,
                        "owner_mood_requested": requested_mood,
                        "owner_mood_resolved": resolved_mood,
                        **({"owner_voice_sha256": owner_sha} if owner_sha else {}),
                        "watermark": True, "speed": speed, "text": text, "shaped_text": shaped,
                        "tts_spoken_text": spoken_for_tts,
                        "expressive_version": EXPRESSIVE_VERSION,
                        "phonetic_engine_version": PHONETIC_ENGINE_VERSION,
                        "pause_params": resolved_pause,
                        "shock_pause_count": len(shock_pauses),
                        "shock_pauses_sec": shock_pauses,
                        "micropause_pivots_sec": [],
                        "expressive_profile": prosody["profile"],
                        "temperature": prosody["temperature"],
                        "silence_p": prosody["silence_p"],
                        "effective_speed": prosody["effective_speed"],
                        "clauses_count": len(clauses),
                        "clause_roles": clause_roles,
                        "cache_hit": True,
                        **wav_info(output),
                    }
        except (VieNeuError, OSError):
            pass

    output.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex[:10]
    raw = output.with_name(f"{output.stem}.vieneu.{token}.raw.wav")
    normalized = output.with_name(f"{output.stem}.vieneu.{token}.pcm.wav")
    try:
        with _LOCK:
            engine = _engine(mode)
            engine_voice = resolved_voice
            preset_map = getattr(engine, "_preset_voices", None)
            if isinstance(preset_map, dict) and engine_voice not in preset_map and BUILTIN_PRESET_VOICE in preset_map:
                engine_voice = BUILTIN_PRESET_VOICE
            can_clause_infer = (
                callable(getattr(engine, "_resolve_ref", None))
                and hasattr(getattr(engine, "engine", None), "infer")
                and bool(clauses)
            )
            eff_emb = owner_profile["speaker_emb"] if owner_profile else None
            eff_codes = owner_profile["codes"] if owner_profile else None
            if owner_profile and owner_profile.get("needs_ref_encode") and owner_profile.get("ref_prompt_wav"):
                enc_fn = getattr(engine, "encode_reference", None)
                ref_p_str = str(owner_profile["ref_prompt_wav"])
                if callable(enc_fn) and Path(ref_p_str).is_file():
                    try:
                        enc_codes = enc_fn(ref_p_str)
                        if enc_codes is not None:
                            eff_codes = np.asarray(enc_codes, dtype=np.int64)
                    except Exception:
                        pass
            if can_clause_infer:
                audio = _synthesize_clauses_expressive(
                    engine,
                    clauses,
                    voice=engine_voice,
                    speaker_emb_override=eff_emb,
                    ref_codes_override=eff_codes,
                    out_micropauses=micropauses,
                )
            else:
                if owner_profile and isinstance(preset_map, dict):
                    base_slot = copy.deepcopy(preset_map.get(engine_voice) or preset_map.get(BUILTIN_PRESET_VOICE) or {})
                    base_slot.update({
                        "speaker_emb": eff_emb,
                        "codes": eff_codes,
                    })
                    preset_map[engine_voice] = base_slot
                infer_kwargs: dict[str, Any] = {
                    "text": spoken_for_tts,
                    "voice": engine_voice,
                    "apply_watermark": True,
                }
                if _infer_accepts_kwarg(engine.infer, "temperature"):
                    infer_kwargs["temperature"] = prosody["temperature"]
                if _infer_accepts_kwarg(engine.infer, "top_p"):
                    infer_kwargs["top_p"] = float(prosody.get("top_p", 0.85))
                if _infer_accepts_kwarg(engine.infer, "top_k"):
                    infer_kwargs["top_k"] = int(prosody.get("top_k", 30))
                if _infer_accepts_kwarg(engine.infer, "silence_p"):
                    infer_kwargs["silence_p"] = prosody["silence_p"]
                audio = engine.infer(**infer_kwargs)
            engine.save(audio, raw)
        _trim_wav_endpoints(raw, fade_out_ms=20.0)
        pcm_fn = getattr(_pcm16, "side_effect", None)
        pcm_target = pcm_fn if callable(pcm_fn) else _pcm16
        if _infer_accepts_kwarg(pcm_target, "expressive_profile"):
            _pcm16(raw, normalized, prosody["effective_speed"], expressive_profile=prosody["profile"])
        else:
            _pcm16(raw, normalized, prosody["effective_speed"])
        _trim_wav_endpoints(normalized, fade_out_ms=35.0)
        _normalize_shot_vocal_loudness(normalized, target_active_dbfs=float(prosody.get("target_active_dbfs", -16.2)))
        info = wav_info(normalized)
        if info["sample_width"] != 2:
            raise VieNeuError("VieNeu WAV phải là PCM 16-bit sau chuẩn hóa")
        normalized.replace(output)
        if use_cache and not _is_link_or_junction(cache_dir.parent):
            cache_dir.mkdir(parents=True, exist_ok=True)
            if not _is_link_or_junction(cache_dir):
                _copy_atomic(output, cached_wav)
                _prune_tts_cache(cache_dir)
    finally:
        raw.unlink(missing_ok=True)
        normalized.unlink(missing_ok=True)
    combined_pauses = [*shock_pauses, *micropauses]
    return {
        "path": str(output), "provider": "vieneu", "library_version": package_status().get("version"),
        "mode": mode, "voice_id": resolved_voice, "voice_source": voice_source,
        "owner_voice_active": owner_active,
        "voice_profile": voice_profile,
        "phonetic_engine": PHONETIC_ENGINE_VERSION,
        "ref_sha256": owner_sha,
        "owner_mood_requested": requested_mood,
        "owner_mood_resolved": resolved_mood,
        **({"owner_voice_sha256": owner_sha} if owner_sha else {}),
        "watermark": True, "speed": speed, "text": text, "shaped_text": shaped,
        "tts_spoken_text": spoken_for_tts,
        "expressive_version": EXPRESSIVE_VERSION,
        "phonetic_engine_version": PHONETIC_ENGINE_VERSION,
        "presence_sig": hashlib.sha256((",".join(BROADCAST_PRESENCE_FILTERS) + ":north_lock_v4_23_4").encode("utf-8")).hexdigest()[:12],
        "pause_params": resolved_pause,
        "shock_pause_count": len(combined_pauses),
        "shock_pauses_sec": combined_pauses,
        "micropause_pivots_sec": micropauses,
        "expressive_profile": prosody["profile"],
        "temperature": prosody["temperature"],
        "top_p": prosody.get("top_p", 0.85),
        "top_k": prosody.get("top_k", 30),
        "target_active_dbfs": prosody.get("target_active_dbfs", -16.2),
        "silence_p": prosody["silence_p"],
        "effective_speed": prosody["effective_speed"],
        "clauses_count": len(clauses),
        "clause_roles": clause_roles,
        "cache_hit": False,
        **wav_info(output),
    }


def load_config(folder: Path) -> dict[str, Any]:
    st = owner_voice_status()
    eff_voice = default_voice_id()
    defaults: dict[str, Any] = {
        "provider": "vieneu",
        "mode": DEFAULT_MODE,
        "voice_id": eff_voice,
        "voice_label": st["voice_display"],
        "owner_voice_active": bool(st["owner_voice_active"]),
        "voice_profile": st["voice_profile"],
        "phonetic_engine": PHONETIC_ENGINE_VERSION,
        "speed": 1.0,
    }
    audio_dir = folder / "audio"
    path = audio_dir / "voice_config.json"
    if (
        _is_link_or_junction(folder)
        or _is_link_or_junction(audio_dir)
        or _is_link_or_junction(path)
        or not path.is_file()
    ):
        return defaults
    try:
        folder_resolved = folder.resolve()
        resolved = path.resolve()
        if not resolved.is_relative_to(folder_resolved):
            return defaults
        values = json.loads(resolved.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError, TypeError, json.JSONDecodeError):
        return defaults
    if not isinstance(values, dict):
        return defaults
    if values.get("provider") == "vieneu":
        defaults["provider"] = "vieneu"
    if values.get("mode") in SUPPORTED_MODES:
        defaults["mode"] = str(values["mode"])
    raw_voice = values.get("voice_id")
    if isinstance(raw_voice, str) and raw_voice.strip() and "\x00" not in raw_voice:
        vid = raw_voice.strip()
        if st["owner_voice_active"] and not is_preset_haidang_restored() and is_owner_voice_id(vid):
            vid = OWNER_VOICE_ID
        defaults["voice_id"] = vid
    raw_speed = values.get("speed")
    if raw_speed is not None and not isinstance(raw_speed, bool):
        try:
            spd = float(raw_speed)
            if 0.5 <= spd <= 2.0:
                defaults["speed"] = spd
        except (TypeError, ValueError):
            pass
    if is_owner_voice_id(defaults["voice_id"]):
        defaults["owner_voice_active"] = bool(st["owner_voice_active"])
        defaults["voice_profile"] = st["voice_profile"]
        defaults["voice_label"] = OWNER_VOICE_DISPLAY if st["owner_voice_active"] else defaults["voice_id"]
    else:
        defaults["owner_voice_active"] = False
        defaults["voice_profile"] = "licensed_preset_haidang"
        defaults["voice_label"] = defaults["voice_id"]
    return defaults


def save_config(folder: Path, values: dict[str, Any]) -> dict[str, Any]:
    config = load_config(folder)
    config.update(values)
    st = owner_voice_status()
    if st["owner_voice_active"] and not is_preset_haidang_restored() and is_owner_voice_id(config.get("voice_id")):
        config["voice_id"] = OWNER_VOICE_ID
        config["voice_label"] = OWNER_VOICE_DISPLAY
        config["owner_voice_active"] = True
        config["voice_profile"] = OWNER_VOICE_PROFILE
        config["ref_sha256"] = st["ref_sha256"]
    elif is_owner_voice_id(config.get("voice_id")):
        config["owner_voice_active"] = bool(st["owner_voice_active"])
        config["voice_profile"] = st["voice_profile"]
    config["phonetic_engine"] = PHONETIC_ENGINE_VERSION
    if config["provider"] != "vieneu":
        raise VieNeuError("Provider production hiện được hỗ trợ là vieneu")
    if config["mode"] not in SUPPORTED_MODES:
        raise VieNeuError(f"VieNeu-TTS mode không hỗ trợ: {config['mode']}")
    config["speed"] = float(config["speed"])
    if not 0.5 <= config["speed"] <= 2.0:
        raise VieNeuError("Tốc độ giọng phải nằm trong khoảng 0.5–2.0")
    if _is_link_or_junction(folder):
        raise VieNeuError("Thư mục project không an toàn")
    directory = folder / "audio"
    if directory.exists() and _is_link_or_junction(directory):
        raise VieNeuError("Thư mục audio không an toàn")
    directory.mkdir(parents=True, exist_ok=True)
    if _is_link_or_junction(directory) or not directory.resolve().is_relative_to(folder.resolve()):
        raise VieNeuError("Thư mục audio không an toàn")
    target = directory / "voice_config.json"
    if target.exists() and _is_link_or_junction(target):
        raise VieNeuError("File voice_config.json không an toàn")
    temporary = target.with_name(f".{target.stem}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        temporary.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return config


def voice_outputs_current(folder: Path, timeline: dict[str, Any] | None = None) -> bool:
    """Return true only when WAVs match current text, prosody/phonetic versions, pause params and voice configuration."""
    manifest_path = folder / "audio" / "tts_manifest.json"
    if not manifest_path.is_file() or _is_link_or_junction(manifest_path):
        return False
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            return False
        if manifest.get("expressive_version") != EXPRESSIVE_VERSION:
            return False
        if manifest.get("phonetic_engine_version") != PHONETIC_ENGINE_VERSION:
            return False
        if "pause_params" in manifest and (
            not isinstance(manifest.get("pause_params"), dict)
            or resolve_pause_params(manifest.get("pause_params")) != resolve_pause_params()
        ):
            return False
        timeline = timeline or parse_script(folder)
        current_config = load_config(folder)
        recorded_config = manifest.get("config") or {}
        if any(recorded_config.get(key) != current_config.get(key)
               for key in ("provider", "mode", "voice_id", "speed")):
            return False
        st = owner_voice_status()
        is_owner = bool(st["owner_voice_active"]) and is_owner_voice_id(current_config.get("voice_id"))
        expected_owner_sha = str(st["owner_voice_sha256"] or "") if is_owner else ""
        if str(manifest.get("owner_voice_sha256") or "") != expected_owner_sha:
            return False
        if bool(manifest.get("owner_voice_active", bool(manifest.get("owner_voice_sha256")))) != is_owner:
            return False
        evidence = {str(item.get("shot_id")): item for item in manifest.get("shots", [])}
        for shot in timeline.get("shots", []):
            row = evidence.get(str(shot["id"]))
            wav = folder / "audio" / f"{shot['id']}.wav"
            if (row is None or row.get("text") != shot.get("voice") or
                    not wav.is_file() or wav.stat().st_size <= 44):
                return False
            if is_owner and row.get("owner_mood_requested") != row.get("owner_mood_resolved"):
                return False
        return len(evidence) == len(timeline.get("shots", []))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return False


def synthesize_episode(folder: Path, *, force: bool = False,
                       pause_params: dict[str, Any] | None = None,
                       allow_preset_fallback: bool | None = None) -> dict[str, Any]:
    timeline = parse_script(folder)
    config = load_config(folder)
    gate = require_owner_voice(mode=config["mode"], allow_preset_fallback=allow_preset_fallback)
    if gate["owner_voice_active"] and is_owner_voice_id(config.get("voice_id")):
        config["voice_id"] = OWNER_VOICE_ID
        config["owner_voice_active"] = True
        config["voice_profile"] = OWNER_VOICE_PROFILE
        config["phonetic_engine"] = PHONETIC_ENGINE_VERSION
        config["ref_sha256"] = gate["ref_sha256"]
    elif is_owner_voice_id(config.get("voice_id")):
        config["voice_id"] = BUILTIN_PRESET_VOICE
        config["owner_voice_active"] = False
        config["voice_profile"] = "licensed_preset_haidang"
        config["phonetic_engine"] = PHONETIC_ENGINE_VERSION
        config["ref_sha256"] = ""
    save_config(folder, config)

    resolved_pause = resolve_pause_params(pause_params)
    manifest_path = folder / "audio" / "tts_manifest.json"
    prior_manifest: dict[str, Any] = {}
    if not force and manifest_path.is_file():
        try:
            prior_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            prior_manifest = {}
    prior_cfg = prior_manifest.get("config") or {}
    prior_shots = {
        str(item.get("shot_id")): item
        for item in (prior_manifest.get("shots") or [])
        if isinstance(item, dict)
    }
    expected_owner_sha = str(gate["ref_sha256"] or "") if gate["owner_voice_active"] and is_owner_voice_id(config.get("voice_id")) else ""
    config_matches = (
        not force
        and prior_manifest.get("expressive_version") == EXPRESSIVE_VERSION
        and prior_manifest.get("phonetic_engine_version") == PHONETIC_ENGINE_VERSION
        and str(prior_manifest.get("owner_voice_sha256") or "") == expected_owner_sha
        and bool(prior_manifest.get("owner_voice_active", bool(prior_manifest.get("owner_voice_sha256")))) == bool(gate["owner_voice_active"] and expected_owner_sha)
        and isinstance(prior_manifest.get("pause_params"), dict)
        and resolve_pause_params(prior_manifest.get("pause_params")) == resolved_pause
        and all(prior_cfg.get(k) == config.get(k) for k in ("provider", "mode", "voice_id", "speed"))
    )

    evidence: list[dict[str, Any]] = []
    timeline_extensions: list[dict[str, Any]] = []
    total_shots = len(timeline["shots"])
    for shot_index, shot in enumerate(timeline["shots"], start=1):
        print(f"TTS_SHOT_START {shot_index}/{total_shots} {shot['id']}", flush=True)
        output = folder / "audio" / f"{shot['id']}.wav"
        raw_voice = str(shot["voice"] or "").strip()
        vo_spec = shot.get("v23_4_vo") if isinstance(shot.get("v23_4_vo"), dict) else None
        shaped = _shape_expressive_narration(raw_voice, shot_index=shot_index - 1, total_shots=total_shots)
        prosody = _expressive_prosody_params(
            raw_voice, shot_index=shot_index - 1, total_shots=total_shots, base_speed=config["speed"], vo_spec=vo_spec
        )
        expected_mood = select_owner_mood(raw_voice, prosody["profile"], vo_spec=vo_spec)
        prior_row = prior_shots.get(str(shot["id"])) if config_matches else None
        result: dict[str, Any] | None = None
        if (
            prior_row is not None
            and prior_row.get("text") == raw_voice
            and prior_row.get("shaped_text") == shaped
            and prior_row.get("expressive_profile") == prosody["profile"]
            and prior_row.get("effective_speed") == prosody["effective_speed"]
            and prior_row.get("temperature") == prosody["temperature"]
            and (not expected_owner_sha or (prior_row.get("owner_mood_requested") == expected_mood
                 and prior_row.get("owner_mood_resolved") == expected_mood))
            and output.is_file()
            and not _is_link_or_junction(output)
            and output.stat().st_size > 44
        ):
            try:
                info = wav_info(output)
                if info["sample_width"] == 2:
                    result = {
                        **prior_row,
                        **info,
                        "path": str(output),
                        "expressive_version": EXPRESSIVE_VERSION,
                        "phonetic_engine_version": PHONETIC_ENGINE_VERSION,
                        "owner_voice_active": bool(gate["owner_voice_active"]),
                        "voice_profile": gate["voice_profile"],
                        "phonetic_engine": PHONETIC_ENGINE_VERSION,
                        "ref_sha256": expected_owner_sha,
                        "pause_params": resolved_pause,
                        "tts_spoken_text": str(
                            prior_row.get("tts_spoken_text")
                            or expand_numbers_to_vietnamese_words(
                                prior_row.get("shaped_text")
                                or _shape_expressive_narration(shot["voice"], shot_index=shot_index - 1, total_shots=total_shots)
                            )
                        ),
                        "reused_shot_wav": True,
                    }
            except VieNeuError:
                result = None

        if result is None:
            result = synthesize(
                shot["voice"],
                output,
                mode=config["mode"],
                voice=config["voice_id"],
                speed=config["speed"],
                shot_index=shot_index - 1,
                total_shots=total_shots,
                pause_params=resolved_pause,
                vo_spec=vo_spec,
                use_cache=not force,
                allow_preset_fallback=allow_preset_fallback,
            )
        if expected_owner_sha and result.get("owner_mood_requested") != result.get("owner_mood_resolved"):
            raise VieNeuError(f"{shot['id']}: owner mood mismatch: {result.get('owner_mood_requested')} != {result.get('owner_mood_resolved')}; missing exact mood profile")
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
    is_owner_run = bool(gate["owner_voice_active"] and expected_owner_sha)
    manifest = {
        "status": "READY_FOR_TIMELINE_LOCK", "provider": "vieneu",
        "owner_voice_active": is_owner_run,
        "voice_profile": OWNER_VOICE_PROFILE if is_owner_run else "licensed_preset_haidang",
        "phonetic_engine": PHONETIC_ENGINE_VERSION,
        "ref_sha256": expected_owner_sha,
        "expressive_version": EXPRESSIVE_VERSION,
        "phonetic_engine_version": PHONETIC_ENGINE_VERSION,
        **({"owner_voice_sha256": expected_owner_sha} if expected_owner_sha else {}),
        "pause_params": resolved_pause,
        "config": config, "shots": evidence,
        "timeline_extensions": timeline_extensions,
        "policy": "preserve spoken WAV and extend contiguous shot timeline; never truncate voice",
    }
    target = folder / "audio" / "tts_manifest.json"
    tmp = target.with_name(f".{target.stem}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    write_voice_audit_report(folder, manifest=manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate real VieNeu-TTS WAV files for a VEBAY episode or single shot preview")
    parser.add_argument("episode", nargs="?", type=Path, default=None)
    parser.add_argument("--force", action="store_true", help="Force re-synthesis across all shots")
    parser.add_argument("--single-shot-output", type=Path, default=None, help="Output WAV path for single-shot VO synthesis")
    parser.add_argument("--text-file", type=Path, default=None, help="UTF-8 text file containing single-shot VO narration")
    parser.add_argument("--mode", default=DEFAULT_MODE, choices=SUPPORTED_MODES)
    parser.add_argument("--voice", default=default_voice_id())
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--shot-index", type=int, default=0)
    parser.add_argument("--total-shots", type=int, default=1)
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--allow-preset-fallback", action="store_true",
                        help="Cho phép rơi về preset Hải Đăng khi thiếu owner_v3turbo.npz")
    args = parser.parse_args()
    if args.single_shot_output is not None:
        if args.text_file is None or not args.text_file.is_file():
            raise SystemExit("--text-file is required with --single-shot-output")
        text = args.text_file.read_text(encoding="utf-8")
        res = synthesize(
            text,
            args.single_shot_output.resolve(),
            mode=args.mode,
            voice=args.voice,
            speed=float(args.speed),
            shot_index=int(args.shot_index),
            total_shots=max(1, int(args.total_shots)),
            use_cache=not bool(args.no_cache),
            allow_preset_fallback=bool(args.allow_preset_fallback),
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return
    if args.episode is None:
        raise SystemExit("episode directory is required unless --single-shot-output is passed")
    print(
        json.dumps(
            synthesize_episode(
                args.episode.resolve(),
                force=bool(args.force),
                allow_preset_fallback=bool(args.allow_preset_fallback),
            ),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
