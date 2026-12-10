"""PRO MAX 'Doc chu' Speech-Synced Cues (Locked Owner Voice Phat Bay) & 'Am thanh' 16 SFX Sound Engine."""
from __future__ import annotations

import math
import re
import struct
import wave
from pathlib import Path
from typing import Any

from ..tokens import ROOT

SFX_CACHE_DIR = ROOT / "cache" / "mapeffect_sfx"

MAPEFFECT_SFX_CATALOG: dict[str, dict[str, Any]] = {
    "whoosh_fast": {"kind": "whoosh", "dur_s": 0.34, "f0": 420.0, "f1": 110.0, "gain": 0.48},
    "radar_ping": {"kind": "ping", "dur_s": 0.42, "f0": 1320.0, "f1": 1320.0, "gain": 0.42},
    "pen_stroke_draw": {"kind": "brush", "dur_s": 0.28, "f0": 1800.0, "f1": 900.0, "gain": 0.30},
    "typewriter_tick": {"kind": "tick", "dur_s": 0.08, "f0": 2400.0, "f1": 950.0, "gain": 0.38},
    "pin_drop_pop": {"kind": "pop", "dur_s": 0.14, "f0": 680.0, "f1": 1120.0, "gain": 0.45},
    "stamp_impact": {"kind": "thud", "dur_s": 0.32, "f0": 145.0, "f1": 48.0, "gain": 0.65},
    "sub_boom": {"kind": "boom", "dur_s": 0.68, "f0": 95.0, "f1": 34.0, "gain": 0.72},
    "count_up_tick": {"kind": "tick", "dur_s": 0.06, "f0": 1850.0, "f1": 1450.0, "gain": 0.32},
    "camera_shutter": {"kind": "click", "dur_s": 0.11, "f0": 2600.0, "f1": 720.0, "gain": 0.40},
    "glitch_burst": {"kind": "buzz", "dur_s": 0.18, "f0": 820.0, "f1": 340.0, "gain": 0.36},
    "rain_ambience": {"kind": "noise", "dur_s": 0.85, "f0": 1200.0, "f1": 1200.0, "gain": 0.26},
    "thunder_crack": {"kind": "boom", "dur_s": 0.75, "f0": 160.0, "f1": 42.0, "gain": 0.68},
    "wind_howl": {"kind": "wind", "dur_s": 0.72, "f0": 320.0, "f1": 480.0, "gain": 0.34},
    "jet_flyby": {"kind": "whoosh", "dur_s": 0.56, "f0": 680.0, "f1": 160.0, "gain": 0.52},
    "ship_horn_low": {"kind": "horn", "dur_s": 0.68, "f0": 118.0, "f1": 112.0, "gain": 0.50},
    "chime_reveal": {"kind": "ping", "dur_s": 0.52, "f0": 1046.5, "f1": 1568.0, "gain": 0.42},
}


def compute_speech_sync_cues(vo_text: str, duration_s: float) -> dict[str, Any]:
    """Compute syllable/punctuation-weighted timing cues for numbers & clauses ('Doc chu' PRO MAX sync)."""
    txt = str(vo_text or "").strip()
    dur = max(0.5, float(duration_s or 4.0))
    if not txt:
        return {"duration_s": dur, "word_count": 0, "number_cues": [], "clause_cues": []}

    tokens = re.findall(r"\S+", txt)
    weights: list[float] = []
    for tok in tokens:
        base_w = max(1.0, len(re.sub(r"[^\wÀ-ỹ]", "", tok)) * 0.45)
        pause = 2.4 if tok.endswith((".", "!", "?")) else (1.5 if tok.endswith((",", ";", ":", "—")) else 0.35)
        weights.append(base_w + pause)

    tot_w = max(1e-3, sum(weights))
    cum = 0.0
    number_cues: list[dict[str, Any]] = []
    clause_cues: list[dict[str, Any]] = []
    cur_clause_start = 0.0
    cur_clause_words: list[str] = []

    for tok, w_i in zip(tokens, weights):
        t_start = dur * (cum / tot_w)
        cum += w_i
        t_end = dur * (cum / tot_w)
        cur_clause_words.append(tok)
        if re.search(r"\d", tok):
            number_cues.append({
                "token": tok,
                "t_sec": round(t_start, 3),
                "u_norm": round(t_start / dur, 4),
            })
        if tok.endswith((".", "!", "?", ",", ";", ":")) or tok == tokens[-1]:
            clause_cues.append({
                "text": " ".join(cur_clause_words),
                "t_start": round(cur_clause_start, 3),
                "t_end": round(t_end, 3),
                "u_start": round(cur_clause_start / dur, 4),
                "u_end": round(t_end / dur, 4),
            })
            cur_clause_words = []
            cur_clause_start = t_end

    return {
        "duration_s": round(dur, 3),
        "word_count": len(tokens),
        "number_cues": number_cues,
        "clause_cues": clause_cues,
    }


def synthesize_mapeffect_voiceover(
    text: str,
    out_wav: str | Path,
    *,
    mood: str = "story",
    sample_rate: int = 48000,
) -> dict[str, Any]:
    """Synthesize 'Doc chu' speech strictly using locked Northern owner voice (Phat Bay), never fallback preset."""
    from engine.vieneu_provider import get_owner_voice_config, synthesize_line

    cfg = get_owner_voice_config()
    if not bool(cfg.get("owner_voice_active")):
        raise RuntimeError("Owner voice lock required for MapEffect 'Doc chu' speech synthesis")
    out_p = Path(out_wav)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    res = synthesize_line(text, out_p, mood=mood)
    cues = compute_speech_sync_cues(text, float(res.get("duration_s") or 3.0))
    return {"wav_path": str(out_p), "tts": res, "sync_cues": cues, "owner_voice_active": True}


def ensure_mapeffect_sfx_wav(sfx_id: str, *, sample_rate: int = 48000) -> Path:
    """Synthesize and cache deterministic 48kHz stereo WAV for each of 16 PRO MAX SFX presets."""
    sid = str(sfx_id or "whoosh_fast").strip().lower()
    if sid not in MAPEFFECT_SFX_CATALOG:
        sid = "whoosh_fast"
    spec = MAPEFFECT_SFX_CATALOG[sid]
    SFX_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    out_p = SFX_CACHE_DIR / f"{sid}.wav"
    if out_p.is_file() and out_p.stat().st_size > 256:
        return out_p

    dur = float(spec["dur_s"])
    n_samples = max(640, round(dur * sample_rate))
    f0, f1 = float(spec["f0"]), float(spec["f1"])
    gain = float(spec["gain"])
    kind = str(spec["kind"])

    pcm = bytearray()
    phase = 0.0
    seed = sum((i + 1) * ord(ch) for i, ch in enumerate(sid)) * 97 + 13
    for i in range(n_samples):
        u = i / float(max(1, n_samples - 1))
        seed = (seed * 1664525 + 1013904223) & 0xFFFFFFFF
        noise = ((seed >> 16) / 32768.0) - 1.0
        freq = f0 + (f1 - f0) * u
        phase += math.tau * freq / sample_rate

        if kind in {"whoosh", "wind"}:
            env = math.sin(math.pi * u) ** 1.4
            sig = (noise * 0.65 + math.sin(phase) * 0.35) * env
        elif kind in {"ping"}:
            env = math.exp(-u * 5.2) * min(1.0, u * 40.0)
            sig = (math.sin(phase) + 0.35 * math.sin(phase * 2.0)) * env
        elif kind in {"tick", "pop", "click"}:
            env = math.exp(-u * 11.0)
            sig = (math.sin(phase) * 0.72 + noise * 0.28) * env
        elif kind in {"thud", "boom"}:
            env = math.exp(-u * 5.5) * min(1.0, u * 55.0)
            sig = (math.sin(phase) + 0.25 * math.sin(phase * 0.5) + 0.12 * noise) * env
        elif kind == "horn":
            env = math.sin(math.pi * min(1.0, u * 1.15)) ** 0.6
            sig = (0.75 * math.sin(phase) + 0.25 * math.sin(phase * 1.5)) * env
        elif kind == "noise":
            env = math.sin(math.pi * u) ** 0.75
            sig = noise * 0.55 * env
        else:  # brush / buzz
            env = math.sin(math.pi * u)
            sig = (0.5 * noise + 0.5 * math.sin(phase)) * env

        val = max(-32767, min(32767, round(sig * gain * 22000.0)))
        pcm.extend(struct.pack("<hh", val, val))

    tmp = out_p.with_suffix(".tmp.wav")
    with wave.open(str(tmp), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))
    tmp.replace(out_p)
    return out_p


def auto_extract_mapeffect_sfx_events(layer_cfg: dict[str, Any], shot_dur_s: float = 5.0) -> list[dict[str, Any]]:
    """Derive non-clipping (-20..-24 dB) SFX events aligned with MapEffect shot overlays."""
    if not isinstance(layer_cfg, dict):
        return []
    events: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(sfx_id: str, t_rel: float, db: float = -21.0) -> None:
        if sfx_id in seen:
            return
        seen.add(sfx_id)
        wav = ensure_mapeffect_sfx_wav(sfx_id)
        events.append({"sfx_id": sfx_id, "t_sec": round(max(0.0, t_rel), 3), "gain_db": db, "wav_path": str(wav)})

    for sfx_req in (layer_cfg.get("sound_fx") or []):
        if isinstance(sfx_req, dict) and sfx_req.get("sfx_id"):
            _add(str(sfx_req["sfx_id"]), float(sfx_req.get("t_sec", 0.08)), float(sfx_req.get("gain_db", -21.0)))
        elif isinstance(sfx_req, str) and sfx_req.strip():
            _add(sfx_req.strip(), 0.08, -21.0)

    if layer_cfg.get("stroke_icons"):
        _add("pen_stroke_draw", 0.06, -22.0)
    if layer_cfg.get("radar_coverages"):
        _add("radar_ping", 0.12, -22.0)
    if layer_cfg.get("pins_v2"):
        _add("pin_drop_pop", 0.08, -21.5)
    if layer_cfg.get("chart"):
        _add("count_up_tick", 0.20, -23.0)
    if layer_cfg.get("weather"):
        w_kind = str((layer_cfg["weather"][0] or {}).get("kind", "")).lower() if isinstance(layer_cfg["weather"], list) and layer_cfg["weather"] else ""
        _add("thunder_crack" if "giong" in w_kind else ("rain_ambience" if "mua" in w_kind else "wind_howl"), 0.18, -23.0)
    for m3d in (layer_cfg.get("moving_objects_3d") or []):
        aid = str((m3d or {}).get("asset_id", "")).lower()
        if any(k in aid for k in ("may_bay", "tiem_kich", "ten_lua", "uav", "tau_con_thoi")):
            _add("jet_flyby", 0.15, -21.0)
        elif "tau" in aid:
            _add("ship_horn_low", 0.22, -23.0)
    return events[:4]
