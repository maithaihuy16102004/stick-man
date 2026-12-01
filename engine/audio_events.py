"""Per-episode sound plans for the VEBAY 8.5 satellite-map format.

Resolves the §9 / §4.9 tension explicitly instead of papering over it:

* The Vary frame study measured NO SFX and NO music bed — the channel's
  sound is a gated, compressed voice-over at -14 LUFS with sentence
  pauses of 0.15-0.65 s. That is the DEFAULT profile here (``vary``):
  voice-only, no cues, no BGM.
* Huy's 8.5 decision (§4.9) asks for SFX/BGM/voiceover synchronised to
  visual events. That is honoured as a per-episode choice, not a global
  default: ``cinematic`` enables only the restrained cues (route trace,
  location ping, soft pop) plus the ORIGINAL procedural bed at -23 dB;
  ``full`` additionally allows whoosh/riser/impact. Nothing here invents
  audio: every cue is one of the 11 deterministic, project-original
  signals in ``engine.original_sfx_kit`` (no recordings, no downloads),
  every bed is the ORIGINAL procedural bed in ``engine.original_bgm``,
  and sourced recordings (Openverse audio, CC commercial) may only
  replace a kit cue when the research report carries their license +
  sha256 — see ``engine.research_agent`` kinds ``sfx`` / ``bgm``.

This module is the AUDIO side only. The director/compiler emits cues
into ``timeline["shots"][*]["sfx"]`` plus
``timeline["audio"]["sfx_offsets"]`` (see
``engine.director_animation_compiler.SFX_MAP``); this module reads that
sound plan from the timeline and mixes it at the right times. It does
NOT edit the compiler: cues the compiler cannot emit yet are reported
in ``needs_compiler_cue`` so the compiler worker can close the gap
(flag/donut/ranking/headline/camera/count-up have no SFX_MAP entry
today — the visual events exist in overlays, the audio cue does not).

Sentence pauses (Vary §9.1: median 0.25-0.30 s, max 0.65 s at -40 dB)
are a SCRIPT property — VieNeu cannot change reading speed — so this
module only validates them (``check_sentence_pauses``); the script
writer owns the pauses.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48_000

#: Voice the 8.5 test episode uses. NOTE: ``engine.vieneu_provider``
#: still defaults to "Anh Khôi" — that default was not changed here
#: (out of this worker's file scope); Huy to confirm which voice is
#: the channel default before the engine default is touched.
DEFAULT_VOICE = "Hải Đăng"
DEFAULT_PROFILE = "vary"

#: Vary sentence-pause window, seconds (study §9.1; -40 dB silencedetect).
VARY_PAUSE_MIN_S = 0.15
VARY_PAUSE_MAX_S = 0.65

SOUND_PROFILES = ("vary", "cinematic", "full")

#: The 11 visual events in 8.5 §4.9 -> the 11 kit cues in
#: ``engine.original_sfx_kit.GENERATORS``. ``gain_db`` is the mix gain
#: for the cue; ``profiles`` lists the profiles where the cue may sound.
#: ``vary`` allows none of them by design (voice-only).
EVENT_CUE_MAP: dict[str, dict] = {
    "route_reveal": {"cue": "route_trace", "gain_db": -6.0,
                     "profiles": ("cinematic", "full")},
    "flag_reveal": {"cue": "location_ping", "gain_db": -8.0,
                    "profiles": ("cinematic", "full")},
    "border_reveal": {"cue": "whoosh_transition", "gain_db": -12.0,
                      "profiles": ("cinematic", "full")},
    "count_up": {"cue": "pop_ui", "gain_db": -10.0,
                 "profiles": ("cinematic", "full")},
    "donut_reveal": {"cue": "pop_ui", "gain_db": -10.0,
                     "profiles": ("cinematic", "full")},
    "ranking_bars": {"cue": "pop_ui", "gain_db": -10.0,
                     "profiles": ("cinematic", "full")},
    "camera_move": {"cue": "whoosh_transition", "gain_db": -16.0,
                    "profiles": ("cinematic", "full")},
    "image_reveal": {"cue": "pop_ui", "gain_db": -8.0,
                     "profiles": ("cinematic", "full")},
    "headline_pop": {"cue": "pop_ui", "gain_db": -8.0,
                     "profiles": ("cinematic", "full")},
    "transition": {"cue": "whoosh_transition", "gain_db": -12.0,
                   "profiles": ("cinematic", "full")},
    "territory_reveal": {"cue": "route_trace", "gain_db": -8.0,
                         "profiles": ("cinematic", "full")},
}

#: Overlay types the compiler writes into episode_config -> the visual
#: event they are, so a sound plan can be derived from overlays even
#: when the shot's sfx list does not (yet) carry the cue.
OVERLAY_EVENT_MAP = {
    "data_callout": "count_up",
    "donut_chart": "donut_reveal",
    "ranking_bars": "ranking_bars",
    "kinetic_headline": "headline_pop",
    "reference_photo": "image_reveal",
}

#: Cues the compiler's SFX_MAP can already emit (director_animation_
#: compiler.py). Anything else in EVENT_CUE_MAP needs a compiler change.
COMPILER_EMITTABLE_CUES = {
    "whoosh_transition", "pop_ui", "riser_short", "impact_low",
    "route_trace", "location_ping",
}

BGM_GAIN_DB_DEFAULT = -23.0


def check_sentence_pauses(narration: list[dict]) -> dict:
    """Validate Vary-style sentence pauses between narration lines.

    ``narration`` is a list of ``{start_sec, end_sec, text}``. The gap
    between one line's end and the next line's start must fall inside
    0.15-0.65 s. Returns ``{status, gaps, violations}`` — a violation
    is a script problem (rewrite the script / re-time the lines), never
    something the mixer fixes by stretching speech.
    """
    gaps = []
    violations = []
    for prev, nxt in zip(narration, narration[1:]):
        gap = float(nxt["start_sec"]) - float(prev["end_sec"])
        gaps.append(round(gap, 3))
        if not (VARY_PAUSE_MIN_S <= gap <= VARY_PAUSE_MAX_S):
            violations.append({"after": prev.get("text", "")[:40],
                               "gap_sec": round(gap, 3)})
    return {"status": "PASS" if not violations else "FAIL",
            "gaps_sec": gaps, "violations": violations,
            "window_sec": [VARY_PAUSE_MIN_S, VARY_PAUSE_MAX_S]}


def _shot_span(shot: dict, fps: int) -> tuple[float, float]:
    start = float(shot["start_frame"]) / fps
    duration = max(0.001, (float(shot["end_frame"]) - float(shot["start_frame"])) / fps)
    return start, duration


def build_sound_plan(timeline: dict, config: dict | None = None,
                     profile: str = DEFAULT_PROFILE) -> dict:
    """Build the timed sound plan for one timeline under ``profile``.

    Reads ``timeline["shots"][*]["sfx"]`` + ``timeline["audio"]
    ["sfx_offsets"]`` (the compiler's sound plan) and, when ``config``
    (episode_config.json) is given, the per-shot overlays, so visual
    events without a compiler cue yet are surfaced in
    ``needs_compiler_cue`` instead of being silently dropped.
    ``vary`` lists every cue as MUTED_BY_PROFILE and BGM off —
    voice-only, by design, not by omission.
    """
    if profile not in SOUND_PROFILES:
        raise ValueError(f"unknown sound profile: {profile}; choose {SOUND_PROFILES}")
    fps = int(timeline.get("fps") or 30)
    offsets = (timeline.get("audio") or {}).get("sfx_offsets") or {}
    overlays = (config or {}).get("overlays") or {}
    cues: list[dict] = []
    needs_compiler_cue: list[dict] = []
    seen: set[tuple[str, str]] = set()
    placed_times: dict[tuple[str, str], float] = {}

    def _add(event: str, shot_id: str, at_sec: float, source: str) -> None:
        mapping = EVENT_CUE_MAP[event]
        key = (shot_id, mapping["cue"])
        if key in seen:
            return
        seen.add(key)
        placed_times[key] = round(max(0.0, at_sec), 3)
        entry = {"event": event, "cue": mapping["cue"], "shot_id": shot_id,
                 "time_sec": round(max(0.0, at_sec), 3),
                 "gain_db": mapping["gain_db"], "source": source}
        if profile == "vary" or profile not in mapping["profiles"]:
            # vary is voice-only by design: the cue is listed as
            # MUTED (auditable) rather than silently dropped.
            cues.append({**entry, "status": "MUTED_BY_PROFILE"})
            return
        cues.append({**entry, "status": "PLANNED"})

    for shot in timeline.get("shots", []):
        shot_id = str(shot["id"])
        start, span = _shot_span(shot, fps)
        shot_offsets = offsets.get(shot_id) or {}
        for cue in shot.get("sfx") or []:
            event = next((name for name, spec in EVENT_CUE_MAP.items()
                          if spec["cue"] == cue), None)
            if event is None:
                continue
            _add(event, shot_id, start + float(shot_offsets.get(cue, 0.0)),
                 "timeline_shot_sfx")
        for overlay in overlays.get(shot_id) or []:
            event = OVERLAY_EVENT_MAP.get(str(overlay.get("type")))
            if event is None:
                continue
            at = start + float(overlay.get("delay", 0.0)) * span
            mapping = EVENT_CUE_MAP[event]
            if mapping["cue"] not in (shot.get("sfx") or []):
                needs_compiler_cue.append({
                    "event": event, "cue": mapping["cue"], "shot_id": shot_id,
                    "time_sec": round(max(0.0, at), 3),
                    "reason": f"overlay {overlay.get('type')} has no compiler SFX cue yet; "
                              "add the cue to director_animation_compiler.SFX_MAP",
                })
            elif abs(placed_times.get((shot_id, mapping["cue"]), at) - at) > 0.05:
                # The timeline schema carries ONE offset per (shot, cue),
                # so a second visual event sharing the cue in the same
                # shot cannot be placed at its own time today. Report
                # it instead of silently collapsing it onto the first.
                needs_compiler_cue.append({
                    "event": event, "cue": mapping["cue"], "shot_id": shot_id,
                    "time_sec": round(max(0.0, at), 3),
                    "reason": f"cue {mapping['cue']} already placed in this shot at "
                              f"{placed_times[(shot_id, mapping['cue'])]}s; one offset per "
                              "(shot, cue) in the timeline schema — needs per-event offsets",
                })
            _add(event, shot_id, at, "overlay_derived")
    cues.sort(key=lambda item: item["time_sec"])
    needs_compiler_cue.sort(key=lambda item: item["time_sec"])
    bgm = ({"mode": "off", "reason": "vary profile is voice-only (study §9)"}
           if profile == "vary" else
           {"mode": "procedural_bed",
            "generator": "engine.original_bgm.generate_documentary_bed",
            "license": "ORIGINAL", "gain_db": BGM_GAIN_DB_DEFAULT})
    return {"schema": "vebay.sound-plan.v1", "profile": profile,
            "voice": DEFAULT_VOICE, "cues": cues,
            "needs_compiler_cue": needs_compiler_cue, "bgm": bgm,
            "planned_cues": sum(1 for item in cues if item["status"] == "PLANNED"),
            "muted_cues": sum(1 for item in cues if item["status"] == "MUTED_BY_PROFILE")}


def _read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as source:
        rate, channels = source.getframerate(), source.getnchannels()
        data = np.frombuffer(source.readframes(source.getnframes()),
                             dtype=np.int16).astype(np.float32) / 32768
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def _resample(audio: np.ndarray, source_rate: int, samples: int) -> np.ndarray:
    if not len(audio) or samples <= 0:
        return np.zeros(max(0, samples), np.float32)
    positions = np.linspace(0, len(audio) - 1, samples)
    return np.interp(positions, np.arange(len(audio)), audio).astype(np.float32)


def _write_wav16(path: Path, stereo: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(stereo))) if stereo.size else 0.0
    if peak > 0.98:
        stereo = stereo * (0.98 / peak)
    data = np.int16(np.clip(stereo, -1, 1) * 32767)
    with wave.open(str(path), "wb") as sink:
        sink.setnchannels(2)
        sink.setsampwidth(2)
        sink.setframerate(SR)
        sink.writeframes(data.tobytes())


def _loudnorm_measure(path: Path) -> dict:
    null = "/dev/null"
    completed = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-filter_complex", "ebur128=peak=true", "-f", "null", null],
        capture_output=True, text=True)
    summary = completed.stderr[completed.stderr.rfind("Summary:"):]
    integrated = re.search(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", summary)
    true_peak = re.search(r"Peak:\s+(-?\d+(?:\.\d+)?) dBFS", summary)
    lra = re.search(r"LRA:\s+(-?\d+(?:\.\d+)?) LU", summary)
    if not integrated:
        raise RuntimeError(f"ebur128 measurement failed on {path}: {completed.stderr[-400:]}")
    return {"integrated_lufs": float(integrated.group(1)),
            "true_peak_dbfs": float(true_peak.group(1)) if true_peak else None,
            "lra_lu": float(lra.group(1)) if lra else None}


def mix_sound_plan(plan: dict, *, duration: float, kit_dir: Path,
                   voice_files: list[tuple[Path, float]] | None = None,
                   bgm_path: Path | None = None,
                   out_path: Path) -> dict:
    """Mix a sound plan to a loudnormed WAV and measure it.

    ``voice_files`` is ``[(wav_path, start_sec), ...]`` (real VieNeu
    speech — never generated tones passed off as voice). Kit cues are
    read from ``kit_dir/<cue>.wav`` (``engine.original_sfx_kit``).
    The BGM bed is ducked under voice; the final mix goes through
    ffmpeg ``loudnorm=I=-14:LRA=7:TP=-1.5`` (same target as
    ``engine.production_pipeline``) and is measured with ebur128.
    Returns the measurement + per-cue placement evidence.
    """
    n = max(1, round(duration * SR))
    voice = np.zeros(n, np.float32)
    for path, start_sec in voice_files or []:
        raw, rate = _read_wav(Path(path))
        target = _resample(raw, rate, round(len(raw) * SR / rate))
        start = round(float(start_sec) * SR)
        voice[start:start + len(target)] += target[:n - start]
    sfx = np.zeros(n, np.float32)
    placed = []
    for cue in plan.get("cues", []):
        if cue.get("status") != "PLANNED":
            continue
        cue_path = Path(kit_dir) / f"{cue['cue']}.wav"
        if not cue_path.is_file():
            placed.append({**cue, "placed": False, "reason": f"missing kit file {cue_path.name}"})
            continue
        raw, rate = _read_wav(cue_path)
        audio = _resample(raw, rate, round(len(raw) * SR / rate))
        gain = 10 ** (float(cue.get("gain_db", 0.0)) / 20.0)
        start = round(float(cue["time_sec"]) * SR)
        sfx[start:start + len(audio)] += audio[:n - start] * gain
        placed.append({**cue, "placed": True})
    bed = np.zeros(n, np.float32)
    if plan.get("bgm", {}).get("mode") == "procedural_bed" and bgm_path is not None:
        raw, rate = _read_wav(Path(bgm_path))
        bed = _resample(raw, rate, n)
        bed *= 10 ** (float(plan["bgm"].get("gain_db", BGM_GAIN_DB_DEFAULT)) / 20.0)
        active = np.clip(np.abs(voice) * 8, 0, 1)
        active = np.convolve(active, np.ones(2400) / 2400, mode="same")
        bed = bed * (1.0 - 0.6 * active)
    mix = voice * 0.92 + sfx * 0.9 + bed
    stereo = np.column_stack((mix, mix))
    raw_out = out_path.with_name(out_path.stem + ".premaster.wav")
    _write_wav16(raw_out, stereo)
    completed = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-i", str(raw_out), "-af", "loudnorm=I=-14:LRA=7:TP=-1.5",
         "-c:a", "pcm_s16le", "-ar", "48000", str(out_path)],
        capture_output=True, text=True)
    if completed.returncode:
        raise RuntimeError(f"loudnorm failed: {completed.stderr[-500:]}")
    measured = _loudnorm_measure(out_path)
    measured["status"] = ("PASS" if -14.0 <= measured["integrated_lufs"] <= -13.0
                          else "OUT_OF_WINDOW")
    return {"schema": "vebay.sound-mix.v1", "profile": plan.get("profile"),
            "duration_seconds": duration, "out_path": str(out_path),
            "voice_files": [str(path) for path, _ in voice_files or []],
            "cues_placed": placed, "bgm_mode": plan.get("bgm", {}).get("mode"),
            **measured}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeline", type=Path, required=True)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--profile", default=DEFAULT_PROFILE, choices=SOUND_PROFILES)
    args = parser.parse_args()
    timeline = json.loads(args.timeline.read_text(encoding="utf-8"))
    config = json.loads(args.config.read_text(encoding="utf-8")) if args.config else None
    print(json.dumps(build_sound_plan(timeline, config, args.profile),
                     ensure_ascii=False, indent=2))
