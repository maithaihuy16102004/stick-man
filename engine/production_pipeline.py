"""Episode-agnostic NASA map → 2D overlay → FFmpeg production path."""
from __future__ import annotations

import hashlib
import copy
import json
import math
import os
import re
import shutil
import subprocess
import threading
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from .audio_ducking import (
    _read_wav_stereo,
    evaluate_delivery_loudness,
    measure_bs1770_lufs_and_true_peak,
    mix_and_export_ducked_stems,
)
from .cinematic_earth_renderer import RENDERER_ID as CINEMATIC_EARTH_RENDERER
from .cinematic_earth_renderer import render_base_frames as render_cinematic_earth_frames
from .editorial_engine import render_edited_sequence
from .geographic_integrity import audit_geographic_integrity
from .overlay_engine import compose
from .quality_profiles import resolve_quality_profile
from .satellite_imagery import (
    finalize_satellite_encode_quality,
    finalize_satellite_frame_quality,
    prepare_satellite_imagery,
)


DEFAULT_SFX_ROLE_GAIN_DB = {
    "ambience": -15.5,
    "movement_bed": -13.5,
    "transition": -5.5,
    "foreground_accent": -3.5,
}


def measure_active_rms_dbfs(audio: np.ndarray, sample_rate: int = 48000,
                            floor_rms: float = 0.0005) -> float:
    """Measure active 50ms-block RMS level in dBFS, ignoring silent padding."""
    mono = audio.mean(axis=0) if audio.ndim == 2 else audio
    block = max(1, round(sample_rate * 0.05))
    count = max(1, len(mono) // block)
    blocks = [float(np.sqrt(np.mean(mono[i * block:(i + 1) * block] ** 2))) for i in range(count)]
    active = [val for val in blocks if val >= floor_rms]
    if not active:
        return -90.0
    rms = float(np.sqrt(np.mean(np.square(active))))
    return round(20.0 * math.log10(max(rms, 1e-6)), 2)


def _run(command: list[str], log: Path) -> None:
    with log.open("a", encoding="utf-8") as stream:
        stream.write("COMMAND " + " ".join(command) + "\n")
        stream.flush()
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
        )
        assert process.stdout
        for line in process.stdout:
            stream.write(line)
            stream.flush()
            # Propagate encoder progress to the Studio job instead of buffering.
            print(line, end="", flush=True)
        returncode = process.wait()
    if returncode:
        raise RuntimeError(f"process failed ({returncode}); see {log}")


def _master_video_encode_options(render_profile: dict) -> list[str]:
    """Return a bitrate-stable 1080p60 master profile.

    A VBR target can undershoot the hard 12 Mbps satellite floor on short,
    low-complexity sequences. CBR HRD makes the encoded master and the quality
    gate describe the same contract.
    """
    bitrate = str(render_profile.get("master_bitrate", "20M"))
    return [
        "-preset", str(render_profile["preset"]),
        "-b:v", bitrate,
        "-minrate", bitrate,
        "-maxrate", bitrate,
        "-bufsize", str(render_profile.get("master_bufsize", "40M")),
        "-x264-params", "nal-hrd=cbr:force-cfr=1:aq-mode=3:aq-strength=0.90:deblock=-1,-1",
    ]


_NVENC_PROBE_LOCK = threading.Lock()
_NVENC_PROBE_READY: bool | None = None


def _probe_nvenc_ready() -> bool:
    """Return True if NVIDIA h264_nvenc hardware encoding with HQ CBR passes a live probe."""
    global _NVENC_PROBE_READY
    mode = os.environ.get("VEBAY_VIDEO_ENCODER", "auto").strip().lower()
    if mode in {"cpu", "libx264", "software", "x264"}:
        return False
    with _NVENC_PROBE_LOCK:
        if _NVENC_PROBE_READY is not None:
            return _NVENC_PROBE_READY
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=black:s=256x256:r=60:d=0.05",
            "-frames:v", "2", "-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq",
            "-profile:v", "high", "-level:v", "4.2", "-pix_fmt", "yuv420p",
            "-rc", "cbr", "-b:v", "22M", "-minrate", "22M", "-maxrate", "22M",
            "-bufsize", "44M", "-bf", "2", "-spatial-aq", "1", "-aq-strength", "10",
            "-forced-idr", "1", "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
            "-f", "null", "-",
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
            _NVENC_PROBE_READY = res.returncode == 0
        except (OSError, subprocess.SubprocessError):
            _NVENC_PROBE_READY = False
        return _NVENC_PROBE_READY


def _nvenc_video_encode_options(render_profile: dict, *, fps: int, preview: bool) -> list[str]:
    """Return master-grade or preview hardware h264_nvenc flags preserving BT.709 High profile."""
    common = [
        "-c:v", "h264_nvenc", "-pix_fmt", "yuv420p",
        "-profile:v", str(render_profile.get("h264_profile", "high")),
        "-level:v", str(render_profile.get("h264_level", "4.2")),
        "-color_primaries", str(render_profile.get("color_primaries", "bt709")),
        "-color_trc", str(render_profile.get("color_transfer", "bt709")),
        "-colorspace", str(render_profile.get("color_space", "bt709")),
        "-g", str(int(fps) * 2),
        "-forced-idr", "1",
        "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
    ]
    if preview:
        return common + [
            "-preset", "p4", "-tune", "hq", "-rc", "vbr", "-cq", "19",
            "-b:v", "0", "-maxrate", "16M", "-bufsize", "32M",
        ]
    bitrate = str(render_profile.get("nvenc_master_bitrate", "22M"))
    bufsize = str(render_profile.get("nvenc_master_bufsize", "44M"))
    return common + [
        "-preset", "p6", "-tune", "hq", "-rc", "cbr",
        "-b:v", bitrate, "-minrate", bitrate, "-maxrate", bitrate,
        "-bufsize", bufsize, "-bf", "2", "-spatial-aq", "1", "-aq-strength", "10",
    ]


def _normalize_delivery_audio(path: Path, *, bitrate: str, duration: float,
                              log: Path) -> dict[str, float]:
    """Apply measured two-pass EBU R128 normalization and enforce terminal delivery specs."""
    null = "NUL" if os.name == "nt" else "/dev/null"
    is_v22 = os.environ.get("VEBAY_QA_PROTOCOL", "v23").strip().lower() == "v22"
    if is_v22:
        target = "I=-13.8:LRA=6.5:TP=-1.5"
        pass1_chain = f"acompressor=threshold=-18dB:ratio=2.8:attack=10:release=115:makeup=2.2dB,loudnorm={target}:print_format=json"
    else:
        target = "I=-14.0:LRA=4.15:TP=-1.5"
        pass1_chain = f"loudnorm={target}:print_format=json"
    analysis = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", pass1_chain, "-f", "null", null],
        capture_output=True, text=True, check=True,
    )
    matches = re.findall(r"\{\s*\"input_i\".*?\}", analysis.stderr, flags=re.S)
    if not matches:
        raise RuntimeError("two-pass loudness analysis returned no measurements")
    measured = json.loads(matches[-1])
    required = ("input_i", "input_lra", "input_tp", "input_thresh", "target_offset")
    if any(key not in measured for key in required):
        raise RuntimeError("two-pass loudness analysis missing required measurements")
    for key in required:
        try:
            val = float(measured[key])
        except (TypeError, ValueError) as exc:
            raise RuntimeError(f"two-pass loudness analysis returned invalid {key}={measured[key]!r}") from exc
        if not math.isfinite(val):
            raise RuntimeError(f"two-pass loudness analysis returned non-finite {key}={measured[key]!r}")
    tail_ramp = ""
    if is_v22:
        audio_filter = (
            f"acompressor=threshold=-18dB:ratio=2.8:attack=10:release=115:makeup=2.2dB,"
            f"loudnorm={target}:measured_I={measured['input_i']}:"
            f"measured_LRA={measured['input_lra']}:measured_TP={measured['input_tp']}:"
            f"measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}:"
            "linear=false:print_format=summary,alimiter=limit=0.76:attack=2:release=45:level=false"
        )
    else:
        if duration >= 0.30:
            st_fade = max(0.0, float(duration) - 0.065)
            st_mute = max(0.0, float(duration) - 0.018)
            tail_ramp = f",afade=t=out:st={st_fade:.4f}:d=0.045,volume=enable='gte(t,{st_mute:.4f})':volume=0"
        in_lra_val = float(measured["input_lra"])
        pass2_lra = max(3.8, min(4.5, round(in_lra_val + 0.15, 2))) if 3.6 <= in_lra_val <= 4.5 else 4.15
        pass2_target = f"I=-14.0:LRA={pass2_lra}:TP=-1.5"
        audio_filter = (
            f"loudnorm={pass2_target}:measured_I={measured['input_i']}:"
            f"measured_LRA={measured['input_lra']}:measured_TP={measured['input_tp']}:"
            f"measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}:"
            f"linear=true:print_format=summary,alimiter=limit=0.76:attack=2:release=45:level=false{tail_ramp}"
        )
    normalized = path.with_name(path.stem + ".normalized.mp4")
    try:
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(path), "-map", "0:v:0", "-map", "0:a:0",
            "-c:v", "copy", "-af", audio_filter, "-c:a", "aac", "-ac", "2", "-b:a", bitrate,
            "-ar", "48000", "-movflags", "+faststart", "-t", str(duration), str(normalized),
        ]
        completed = subprocess.run(command, capture_output=True, text=True)
        if completed.returncode:
            log.write_text((log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "")
                           + "\nLOUDNESS_NORMALIZATION\n" + completed.stderr,
                           encoding="utf-8")
            raise RuntimeError(f"two-pass loudness normalization failed; see {log}")
        normalized.replace(path)
    finally:
        if normalized.exists():
            try:
                normalized.unlink()
            except OSError:
                pass

    def _measure_loudness(target_path: Path) -> tuple[float, float, float]:
        meter = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(target_path),
             "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", null],
            capture_output=True, text=True, check=True,
        )
        m_list = re.findall(r"\{\s*\"input_i\".*?\}", meter.stderr, flags=re.S)
        if not m_list:
            raise RuntimeError("unable to measure normalized delivery loudness")
        m_vals = json.loads(m_list[-1])
        try:
            i_val = float(m_vals["input_i"])
            tp_val = float(m_vals.get("input_tp", -99.0))
            lra_val = float(m_vals.get("input_lra", 0.0))
        except (TypeError, ValueError) as exc:
            raise RuntimeError("delivery loudness meter returned invalid measurements") from exc
        if not (math.isfinite(i_val) and math.isfinite(tp_val) and math.isfinite(lra_val)):
            raise RuntimeError(
                f"delivery loudness meter returned non-finite measurements: "
                f"I={i_val!r}, TP={tp_val!r}, LRA={lra_val!r}"
            )
        return (i_val, tp_val, lra_val)

    # Close the loop with the exact loudnorm measurement used by benchmark verification
    # so short-form AAC delivery locks inside [-14.25, -13.45] LUFS and <= -1.15 dBTP.
    verified = False
    integrated = -99.0
    true_peak = -99.0
    lra = 0.0
    lim_ceil = 0.76
    for pass_index in range(3):
        integrated, true_peak, lra = _measure_loudness(path)
        if -14.2 <= integrated <= -13.8 and true_peak <= -1.5:
            verified = True
            break
        if -14.2 <= integrated <= -13.8:
            gain = -0.10 if integrated > -13.70 else 0.0
        else:
            gain = max(-3.5, min(3.5, -14.0 - integrated))
        if true_peak > -1.5:
            lim_ceil = round(max(0.64, min(lim_ceil - 0.04, 0.74 - 0.04 * pass_index)), 2)
            if integrated > -13.45:
                gain = min(gain, max(-2.2, -1.45 - true_peak))
        corrected = path.with_name(path.stem + f".gain{pass_index}.mp4")
        try:
            correction = subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                 "-i", str(path), "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
                 "-af", f"volume={gain:.3f}dB,alimiter=limit={lim_ceil:.2f}:attack=2:release=45:level=false{tail_ramp}",
                 "-c:a", "aac", "-ac", "2", "-b:a", bitrate, "-ar", "48000",
                 "-movflags", "+faststart", "-t", str(duration), str(corrected)],
                capture_output=True, text=True,
            )
            if correction.returncode:
                raise RuntimeError(f"delivery loudness correction failed: {correction.stderr[-500:]}")
            corrected.replace(path)
        finally:
            if corrected.exists():
                try:
                    corrected.unlink()
                except OSError:
                    pass

    if not verified:
        integrated, true_peak, lra = _measure_loudness(path)
        if not (-14.2 <= integrated <= -13.8 and true_peak <= -1.5):
            raise RuntimeError(
                f"delivery audio loudness out of spec after 3 correction passes: "
                f"I={integrated:.2f} LUFS (expected [-14.2, -13.8]), "
                f"TP={true_peak:.2f} dBTP (expected <= -1.5)"
            )
    return {
        "integrated_lufs": round(integrated, 2),
        "true_peak_dbtp": round(true_peak, 2),
        "lra_lu": round(lra, 2),
    }


def _safe(folder: Path, relative: str) -> Path:
    target = (folder / relative).resolve()
    if not target.is_relative_to(folder.resolve()):
        raise ValueError(f"asset escapes episode folder: {relative}")
    return target


def lock_timeline_to_spoken_wav(folder: Path, timeline: dict,
                                tail_padding_seconds: float = .15) -> dict:
    """Return a contiguous timeline whose shot slots contain the real speech.

    Authored shot durations are minimum visual durations.  A longer spoken WAV
    extends its shot and shifts every following shot; shorter speech never
    collapses the authored pacing.  Audio is neither truncated nor stretched.
    """
    if tail_padding_seconds < 0:
        raise ValueError("voice tail padding must be non-negative")
    locked = copy.deepcopy(timeline)
    fps = int(locked["fps"])
    cursor = 0
    records = []
    for original, shot in zip(timeline["shots"], locked["shots"]):
        wav_path = _safe(folder, f"audio/{shot['id']}.wav")
        if not wav_path.is_file():
            raise FileNotFoundError(f"missing spoken WAV for timeline lock: {wav_path}")
        with wave.open(str(wav_path), "rb") as source:
            voice_seconds = source.getnframes() / source.getframerate()
        authored_frames = int(original["end_frame"]) - int(original["start_frame"])
        speech_frames = math.ceil((voice_seconds + tail_padding_seconds) * fps)
        locked_frames = max(authored_frames, speech_frames)
        shot["start_frame"] = cursor
        shot["end_frame"] = cursor + locked_frames
        records.append({
            "shot_id": shot["id"],
            "voice_seconds": round(voice_seconds, 3),
            "authored_frames": authored_frames,
            "locked_frames": locked_frames,
            "extended_frames": max(0, locked_frames - authored_frames),
            "start_frame": cursor,
            "end_frame": cursor + locked_frames,
        })
        cursor += locked_frames
    locked["total_frames"] = cursor
    editorial = locked.get("editorial")
    if isinstance(editorial, dict):
        for effect in editorial.get("effects") or []:
            if not isinstance(effect, dict) or "start_frame" not in effect:
                continue
            authored_frame = int(effect["start_frame"])
            for original, shifted in zip(timeline["shots"], locked["shots"]):
                if int(original["start_frame"]) <= authored_frame < int(original["end_frame"]):
                    effect["start_frame"] = int(shifted["start_frame"]) + (
                        authored_frame - int(original["start_frame"]))
                    break
    locked["voice_timeline_lock"] = {
        "schema": "vebay.voice-timeline-lock.v1",
        "fps": fps,
        "tail_padding_seconds": tail_padding_seconds,
        "authored_total_frames": int(timeline["total_frames"]),
        "locked_total_frames": cursor,
        "shots": records,
    }
    report = folder / "audio" / "timeline_lock.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(locked["voice_timeline_lock"], ensure_ascii=False, indent=2),
                      encoding="utf-8")
    tts_manifest_path = folder / "audio" / "tts_manifest.json"
    if tts_manifest_path.is_file():
        tts_manifest = json.loads(tts_manifest_path.read_text(encoding="utf-8"))
        legacy_blockers = tts_manifest.pop("blockers", [])
        if legacy_blockers:
            tts_manifest["prelock_overflow_messages"] = legacy_blockers
        tts_manifest["status"] = "READY"
        tts_manifest["timeline_lock"] = {
            "path": "audio/timeline_lock.json",
            "locked_total_frames": cursor,
            "extended_shots": [item["shot_id"] for item in records if item["extended_frames"]],
        }
        tts_manifest_path.write_text(
            json.dumps(tts_manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    (folder / "episode_timeline.json").write_text(
        json.dumps(locked, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return locked


def audit(folder: Path, timeline: dict) -> dict:
    rows = []
    for shot in timeline["shots"]:
        wav = _safe(folder, f"audio/{shot['id']}.wav")
        characters = {name: _safe(folder, timeline["characters"][name]).is_file()
                      for name in shot["characters"]}
        poses = {name: {pose: _safe(folder, path).is_file() for pose, path in timeline.get("pose_library", {}).get(name, {}).items()}
                 for name in shot["characters"]}
        prop_names = {item.get("id") for item in timeline["scene"].get("props", [])}
        action_contract = {}
        for name in shot["characters"]:
            events = shot.get("actions", {}).get(name, [])
            pose_names = set(timeline.get("pose_library", {}).get(name, {}))
            valid_actions = pose_names | {"idle", "walk", "look", "point", "reach", "press", "react", "surprise", "recover"}
            action_contract[name] = all(
                0 <= float(event.get("at", 0)) <= 1
                and (not pose_names or event.get("action", "idle") in valid_actions)
                and (not event.get("target") or event["target"] in prop_names)
                and ("world" not in event or len(event["world"]) == 3)
                for event in events
            ) and events == sorted(events, key=lambda event: float(event.get("at", 0)))
        sfx = {name: _safe(folder, f"audio/sfx/{name}.wav").is_file() for name in shot["sfx"]}
        rows.append({"shot": shot["id"], "script": bool(shot["voice"] and shot["visual"]),
                     "voice": wav.is_file(), "characters": characters, "poses": poses, "sfx": sfx,
                     "action_contract": action_contract,
                     "scene_type": shot["scene_type"],
                     "overlays": [item["type"] for item in shot["overlays"]]})
    continuity = []
    tolerance = float(timeline["scene"].get("continuity_tolerance", .75))
    for previous, current in zip(timeline["shots"], timeline["shots"][1:]):
        for actor in set(previous["characters"]) & set(current["characters"]):
            before = previous.get("actions", {}).get(actor, [])
            after = current.get("actions", {}).get(actor, [])
            if before and after and "world" in before[-1] and "world" in after[0]:
                distance = math.dist(before[-1]["world"], after[0]["world"])
                continuity.append({"from": previous["id"], "to": current["id"], "actor": actor,
                                   "distance": round(distance, 4), "pass": distance <= tolerance})
    bgm = timeline.get("audio", {}).get("bgm")
    map_effects = dict(
        timeline.get("scene", {}).get("map_layer", {}).get("effect_data_audit") or {}
    )
    result = {"episode_id": timeline["episode_id"], "duration_seconds": timeline["total_frames"] / timeline["fps"],
              "resolution": [timeline["width"], timeline["height"]], "rows": rows,
              "continuity": continuity,
              "bgm": {"path": bgm, "exists": _safe(folder, bgm).is_file()} if bgm else None,
              "map_effects": {
                  "status": map_effects.get("status", "READY"),
                  "omissions": map_effects.get("omissions", []),
                  "missing_dependencies": map_effects.get("missing_dependencies", []),
                  "verified_sources": len(map_effects.get("sources", [])),
              }}
    logs = folder / "logs"
    logs.mkdir(exist_ok=True)
    (logs / "asset_audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def _envelope(folder: Path, timeline: dict) -> list[float]:
    values = [0.0] * timeline["total_frames"]
    for shot in timeline["shots"]:
        wav_path = _safe(folder, f"audio/{shot['id']}.wav")
        with wave.open(str(wav_path), "rb") as source:
            if source.getsampwidth() != 2:
                raise ValueError(f"{wav_path}: 16-bit PCM WAV required")
            audio = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32) / 32768
            channels, rate = source.getnchannels(), source.getframerate()
            if channels > 1:
                audio = audio.reshape(-1, channels).mean(axis=1)
        shot_length = (shot["end_frame"] - shot["start_frame"]) / timeline["fps"]
        if len(audio) / rate > shot_length + .1:
            raise ValueError(f"{shot['id']}: voice exceeds shot by >100 ms; retime script instead of truncating")
        rms = []
        for local in range(shot["end_frame"] - shot["start_frame"]):
            start = round(local * rate / timeline["fps"])
            end = min(len(audio), round((local + 1) * rate / timeline["fps"]))
            block = audio[start:end]
            rms.append(float(np.sqrt(np.mean(block * block))) if len(block) else 0)
        ceiling = max(float(np.percentile(rms, 92)), .01)
        for local, value in enumerate(rms):
            values[shot["start_frame"] + local] = min(1.0, value / ceiling)
    (folder / "audio" / "speech_envelope.json").write_text(
        json.dumps({"fps": timeline["fps"], "amplitude": values}), encoding="utf-8")
    return values


def render(folder: Path, timeline: dict) -> Path:
    manifest_path = folder / "production_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    mode = manifest.get("mode")
    if mode not in {"SMOKE_TEST", "REGRESSION", "PRODUCTION_RELEASE"}:
        raise ValueError(
            "production_manifest.json: mode must be SMOKE_TEST, REGRESSION, or PRODUCTION_RELEASE"
        )
    map_audit = dict(
        timeline.get("scene", {}).get("map_layer", {}).get("effect_data_audit") or {}
    )
    if mode != "SMOKE_TEST" and map_audit.get("status") == "NEEDS_SOURCED_GEOMETRY":
        raise FileNotFoundError(
            "sourced map geometry required for non-smoke render: "
            + json.dumps(map_audit.get("missing_dependencies", []), ensure_ascii=False)
        )
    report = audit(folder, timeline)
    for row in report["rows"]:
        if (not row["voice"] or not all(row["characters"].values()) or not all(row["sfx"].values())
                or any(not all(items.values()) for items in row["poses"].values())
                or not all(row["action_contract"].values())):
            raise FileNotFoundError(f"missing required assets for {row['shot']}: {row}")
    if report["bgm"] and not report["bgm"]["exists"]:
        raise FileNotFoundError(f"missing BGM: {report['bgm']['path']}")
    if any(not item["pass"] for item in report["continuity"]):
        raise ValueError(f"character blocking continuity failed: {report['continuity']}")
    # Political boundaries and every map-space motion path are verified from
    # the compiled episode data before imagery is fetched or a frame is
    # rendered.  This is deliberately inside the shared production path so a
    # frontend job cannot bypass it or fall back to an approximate overlay.
    from .geographic_integrity import ensure_vietnam_sovereignty_overlays
    ensure_vietnam_sovereignty_overlays(timeline)
    audit_geographic_integrity(folder, timeline)
    # Resolve and prefetch every imagery tile before the first final frame.
    # Preview may use its own lower delivery resolution, but it still cannot
    # render white/missing tiles or silently overzoom the source.
    exec_profile = str(timeline.get("execution_profile") or "").upper()
    is_storyboard = exec_profile == "A_STORYBOARD"
    is_low_res = exec_profile in {"B_ANIMATIC", "C_MOTION"}
    imagery_report = prepare_satellite_imagery(
        folder, timeline,
        final=(str(timeline.get("delivery_mode", "")) != "SCRIPT_PREVIEW" and exec_profile != "B_ANIMATIC"),
    )
    root = folder.parents[1]
    render_pipeline = str(timeline.get("scene", {}).get("render_pipeline", "CINEMATIC_EARTH_MAP_ONLY")).upper()
    if render_pipeline != "CINEMATIC_EARTH_MAP_ONLY":
        raise ValueError(
            "only CINEMATIC_EARTH_MAP_ONLY is supported; Blender and legacy map rendering are disabled"
        )
    expected_delivery = {"9:16": (1080, 1920), "16:9": (1920, 1080)}
    delivery = (int(timeline["width"]), int(timeline["height"]))
    expected = expected_delivery.get(str(timeline.get("format", "")))
    preview_delivery = str(timeline.get("delivery_mode", "")) == "SCRIPT_PREVIEW" or is_low_res
    if exec_profile == "B_ANIMATIC":
        expected = {"9:16": (540, 960), "16:9": (960, 540)}.get(str(timeline.get("format", "")))
    elif preview_delivery:
        expected = {"9:16": (720, 1280), "16:9": (1280, 720)}.get(str(timeline.get("format", "")))
    if expected is None or delivery != expected:
        raise ValueError(
            f"invalid delivery canvas {timeline.get('format')}: {delivery}; expected {expected}"
        )
    map_layer = dict(timeline.get("scene", {}).get("map_layer") or {})
    if str(map_layer.get("renderer", "")).upper() not in {"SATELLITE_TILE_MAP", "NASA_RASTER_WAR_MAP"}:
        raise ValueError(
            "CINEMATIC_EARTH_MAP_ONLY requires a verified NASA imagery layer "
            "compiled as SATELLITE_TILE_MAP or NASA_RASTER_WAR_MAP"
        )
    renderer_id = str(
        timeline.get("scene", {}).get("geographic_renderer")
        or map_layer.get("geographic_renderer")
        or CINEMATIC_EARTH_RENDERER
    ).upper()
    if renderer_id != CINEMATIC_EARTH_RENDERER:
        raise ValueError(
            f"unsupported geographic renderer {renderer_id}; production requires "
            f"{CINEMATIC_EARTH_RENDERER} and has no legacy fallback"
        )
    sprites = {}
    envelope = _envelope(folder, timeline)
    suffix = str(timeline.get("output_suffix") or "")
    frames = folder / "renders" / f"composed_frames{suffix}"
    frames.mkdir(parents=True, exist_ok=True)
    source_hash = hashlib.sha256((folder / "episode_timeline.json").read_bytes()
                                 + Path(__file__).read_bytes()
                                 + (root / "engine" / "quality_profiles.py").read_bytes()
                                 + (root / "engine" / "overlay_engine.py").read_bytes())
    # Smoke renders pass a deliberate in-memory subset of the compiled
    # timeline.  Hash the actual render input as well, otherwise a two-shot
    # smoke run can mark stale frames from a previous eight-shot run reusable.
    source_hash.update(json.dumps(
        timeline, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8"))
    for _engine_file in ("nasa_war_map_layer.py", "satellite_imagery.py",
                         "satellite_tile_engine.py", "imagery_providers.py",
                         "equipment_sprite_assets.py"):
        _mod_path = root / "engine" / _engine_file
        if _mod_path.is_file():
            source_hash.update(_mod_path.read_bytes())
    v23_dir = root / "engine" / "v23"
    if v23_dir.is_dir():
        for _v23_mod in sorted(v23_dir.glob("*.py")):
            source_hash.update(_v23_mod.read_bytes())
    satellite_manifest = folder / "assets" / "satellite" / "source_manifest.json"
    if satellite_manifest.is_file():
        source_hash.update(satellite_manifest.read_bytes())
    imagery_runtime = dict(map_layer.get("imagery_runtime") or {})
    cache_root = Path(str(imagery_runtime.get("cache_root", "")))
    provider_id = str(imagery_runtime.get("provider_id", ""))
    tile_format = str(imagery_runtime.get("tile_format", "jpg"))
    for plan in (imagery_runtime.get("plans") or {}).values():
        for tile in plan.get("tiles", []):
            tile_path = (cache_root / provider_id / str(tile["z"]) / str(tile["x"]) /
                         f"{tile['y']}.{tile_format}")
            if tile_path.is_file():
                source_hash.update(tile_path.read_bytes())
    source_hash.update((root / "engine" / "cinematic_earth_renderer.py").read_bytes())
    source_hash.update((root / "engine" / "cinematic_earth_web" / "runtime.js").read_bytes())
    _rm_js = root / "engine" / "cinematic_earth_web" / "route_motion.js"
    if _rm_js.is_file():
        source_hash.update(_rm_js.read_bytes())
    for relative in (map_layer.get("asset"), map_layer.get("provenance"),
                     map_layer.get("boundary_dataset")):
        if relative:
            source_hash.update(_safe(folder, str(relative)).read_bytes())
    for equipment in map_layer.get("military_assets") or []:
        if str(equipment.get("lod", "")).lower() in {"3d", "3d_sprite", "sprite"}:
            relative = str(equipment.get("sprite_path", ""))
            if not relative:
                raise FileNotFoundError(
                    f"3D equipment sprite path missing for {equipment.get('id', '<unnamed>')}")
            source_hash.update(_safe(folder, relative).read_bytes())
    source_hash.update((root / "engine" / "editorial_engine.py").read_bytes())
    if bool((timeline.get("preset_config") or {}).get("enable_3d_entities")) or timeline.get("entity3d_plan"):
        e3d_dir = root / "engine" / "entity_3d"
        if e3d_dir.is_dir():
            for _mod in sorted(e3d_dir.glob("*.py")):
                source_hash.update(_mod.read_bytes())
        for js_name in ("lighting_atmosphere.js", "cinematic_camera_runtime.js", "cinematic_camera.js", "entity3d_runtime.js"):
            _jsp = root / "engine" / "cinematic_earth_web" / js_name
            if _jsp.is_file():
                source_hash.update(_jsp.read_bytes())
        for ent in (timeline.get("entity3d_plan") or {}).get("entities") or []:
            for url_key in ("model_url", "low_lod_model_url"):
                u = str(ent.get(url_key) or "")
                if u.startswith("/episode/"):
                    source_hash.update(_safe(folder, u[len("/episode/"):]).read_bytes())
    for shot in timeline["shots"]:
        source_hash.update(_safe(folder, f"audio/{shot['id']}.wav").read_bytes())
    signature = source_hash.hexdigest()
    marker = frames / "source.sha256"
    cache_report = folder / "reports" / "render_cache.json"
    # A render can be interrupted after individual frames are written but
    # before source.sha256 is committed. Reuse that in-progress job only when
    # its recorded source signature still matches; this keeps completed frames
    # while preventing stale frames from another timeline from leaking in.
    previous_cache = {}
    if cache_report.is_file():
        try:
            previous_cache = json.loads(cache_report.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            previous_cache = {}
    resume = ((marker.is_file() and marker.read_text() == signature)
              or (previous_cache.get("signature") == signature
                  and previous_cache.get("status") == "RENDERING"))
    cache_report.parent.mkdir(parents=True, exist_ok=True)
    cache_report.write_text(json.dumps({
        "schema": "vebay.render-cache.v1", "signature": signature,
        "cache_hit": resume, "cache_miss": not resume,
        "renderer_entry_point": "engine.production_pipeline.render",
        "geographic_renderer": CINEMATIC_EARTH_RENDERER,
        "legacy_fallback_used": False,
        "status": "RENDERING",
    }, indent=2), encoding="utf-8")
    if is_storyboard:
        total = int(timeline["total_frames"])
        key_indices: list[int] = []
        for shot in timeline["shots"]:
            s0, s1 = int(shot["start_frame"]), int(shot["end_frame"])
            key_indices.append(min(s1 - 1, s0 + max(1, (s1 - s0) // 4)))
            key_indices.append(min(s1 - 1, s0 + max(1, (3 * (s1 - s0)) // 4)))
        if len(key_indices) > 8:
            step = len(key_indices) / 8.0
            key_indices = [key_indices[int(i * step)] for i in range(8)]
        key_indices = sorted(set(max(0, min(total - 1, idx)) for idx in key_indices))
        sb_base = folder / "renders" / "storyboard_base_frames"
        render_cinematic_earth_frames(folder, timeline, sb_base, frame_indices=key_indices)
        sb_dir = folder / "reports" / "storyboard_frames"
        sb_dir.mkdir(parents=True, exist_ok=True)
        for stale in sb_dir.glob("frame_*.png"):
            stale.unlink()
        for idx in key_indices:
            with Image.open(sb_base / f"frame_{idx:04d}.png") as base_img:
                src = base_img.convert("RGBA")
            frame_meta = {"render_path": CINEMATIC_EARTH_RENDERER,
                          "geographic_base_ready": True, "anchors": {}, "lighting": {}}
            compose(src, timeline, folder, sprites, envelope, idx, frame_meta).save(
                sb_dir / f"frame_{idx:04d}.png", format="PNG", compress_level=1
            )
        from PIL import ImageDraw
        cols = min(4, len(key_indices))
        rows = math.ceil(len(key_indices) / max(1, cols))
        tw, th = 270, 480
        sheet = Image.new("RGB", (cols * tw, rows * th), (8, 12, 18))
        draw = ImageDraw.Draw(sheet)
        for pos, idx in enumerate(key_indices):
            with Image.open(sb_dir / f"frame_{idx:04d}.png") as im:
                thumb = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            x, y = (pos % cols) * tw, (pos // cols) * th
            sheet.paste(thumb, (x, y))
            draw.rectangle((x + 4, y + 4, x + 150, y + 22), fill=(4, 9, 15))
            draw.text((x + 8, y + 7), f"f{idx:04d} ({idx / timeline['fps']:.1f}s)", fill=(255, 218, 82))
        sb_sheet = folder / "reports" / "storyboard_contact_sheet.png"
        sheet.save(sb_sheet)
        (folder / "reports" / "storyboard_report.json").write_text(json.dumps({
            "schema": "vebay.storyboard.v1",
            "frame_indices": key_indices,
            "contact_sheet": "reports/storyboard_contact_sheet.png",
            "status": "STORYBOARD_READY",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return sb_sheet

    base_dir_name = f"cinematic_earth_frames_{exec_profile.lower()}" if is_low_res else "cinematic_earth_frames"
    base_frames = folder / "renders" / base_dir_name
    render_cinematic_earth_frames(folder, timeline, base_frames)

    for stale_tmp in frames.glob("*.tmp.png"):
        try:
            stale_tmp.unlink()
        except OSError:
            pass
    if not resume:
        for stale_frame in frames.glob("frame_*.png"):
            suffix_num = stale_frame.stem.removeprefix("frame_")
            if suffix_num.isdigit() and int(suffix_num) >= int(timeline["total_frames"]):
                try:
                    stale_frame.unlink()
                except OSError:
                    pass
    else:
        existing_frames = sorted(frames.glob("frame_*.png"))
        for candidate in existing_frames[-24:]:
            try:
                if candidate.stat().st_size <= 0:
                    candidate.unlink()
                    continue
                with Image.open(candidate) as im:
                    im.load()
            except (OSError, SyntaxError, ValueError):
                try:
                    candidate.unlink()
                except OSError:
                    pass

    def _compose_frame(index: int) -> None:
        target = frames / f"frame_{index:04d}.png"
        if resume and target.is_file() and target.stat().st_size > 0:
            return
        base_path = base_frames / f"frame_{index:04d}.png"
        if not base_path.is_file():
            raise FileNotFoundError(f"Cinematic Earth base frame missing: {base_path}")
        with Image.open(base_path) as base_image:
            source = base_image.convert("RGBA")
        frame_meta = {"render_path": CINEMATIC_EARTH_RENDERER,
                      "geographic_base_ready": True, "anchors": {}, "lighting": {}}
        tmp_target = target.with_name(f"{target.stem}.{os.getpid()}.{threading.get_ident()}.tmp.png")
        try:
            compose(source, timeline, folder, sprites, envelope, index, frame_meta).save(
                tmp_target, format="PNG", compress_level=1
            )
            os.replace(tmp_target, target)
        finally:
            if tmp_target.is_file():
                try:
                    tmp_target.unlink()
                except OSError:
                    pass

    workers = min(10, os.cpu_count() or 4)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for completed, _ in enumerate(
                pool.map(_compose_frame, range(timeline["total_frames"])), start=1):
            # Machine-readable progress is consumed by the local Studio.  Keep
            # stdout sparse enough for long 60fps jobs while never leaving the
            # UI stuck on the preceding TTS stage.
            if completed == 1 or completed == timeline["total_frames"] or completed % 8 == 0:
                print(f"MAP_FRAME {completed}/{timeline['total_frames']}", flush=True)
    marker.write_text(signature)
    cache_report.write_text(json.dumps({
        "schema": "vebay.render-cache.v1", "signature": signature,
        "cache_hit": resume, "cache_miss": not resume,
        "renderer_entry_point": "engine.production_pipeline.render",
        "geographic_renderer": CINEMATIC_EARTH_RENDERER,
        "legacy_fallback_used": False,
        "status": "FRAMES_READY", "frames": timeline["total_frames"],
    }, indent=2), encoding="utf-8")
    finalize_satellite_frame_quality(folder, timeline, frames)

    needs_editorial = bool(timeline.get("editorial")) or any(
        shot.get("transition_in") or shot.get("editorial") for shot in timeline["shots"]
    )
    encode_frames = frames
    if needs_editorial:
        encode_frames = folder / "renders" / f"edited_frames{suffix}"
        render_edited_sequence(frames, encode_frames, timeline)

    is_v23_out = bool((timeline.get("preset_config") or {}).get("enable_v23"))
    if exec_profile == "B_ANIMATIC":
        output = folder / "renders" / ("animatic_v23_540p30.mp4" if is_v23_out else "animatic_540p30.mp4")
    elif exec_profile == "C_MOTION":
        output = folder / "renders" / ("motion_v23_720p60.mp4" if is_v23_out else "motion_720p60.mp4")
    elif exec_profile == "D_PRODUCTION":
        output = folder / "renders" / ("production_v23_1080p60.mp4" if is_v23_out else "production_1080p60.mp4")
    else:
        output = folder / "renders" / f"prototype_{len(timeline['shots'])}shots{suffix}.mp4"
    temp = output.with_suffix(".tmp.mp4")
    log = folder / "logs" / "render.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-progress", "pipe:1", "-nostats",
               "-framerate", str(timeline["fps"]),
               "-i", str(encode_frames / "frame_%04d.png")]
    duration = timeline["total_frames"] / timeline["fps"]
    profile = resolve_quality_profile(timeline)
    audio_prof = profile["audio"]
    render_prof = profile["rendering"]
    sfx_cfg = dict(timeline.get("audio", {}).get("sfx_mix") or {})
    sfx_events = list(timeline.get("audio", {}).get("sfx_events") or [])
    if not report["bgm"] and bool(sfx_cfg.get("cinema_bgm_bed", False)):
        from .original_bgm import generate_documentary_bed
        bed = generate_documentary_bed(folder, max(4.0, timeline["total_frames"] / max(1, timeline["fps"])))
        report["bgm"] = {"path": bed["path"], "exists": True}

    sfx_roles = timeline.get("audio", {}).get("sfx_roles", {})
    role_gain_db = DEFAULT_SFX_ROLE_GAIN_DB
    sfx_vol = float(sfx_cfg.get("volume", audio_prof["sfx_volume"]))
    effective_sfx_events = list(sfx_events)
    if effective_sfx_events:
        for item in effective_sfx_events:
            cue = str(item["cue"])
            ep_wav = folder / "audio" / "sfx" / f"{cue}.wav"
            lib_wav = root / "assets" / "sfx" / f"{cue}.wav"
            if not (ep_wav.is_file() or lib_wav.is_file()):
                raise FileNotFoundError(f"missing SFX WAV for event cue: {cue}")
    else:
        for shot in timeline["shots"]:
            shot_cues = timeline.get("audio", {}).get("sfx_offsets", {}).get(shot["id"], {})
            for ordinal, name in enumerate(shot.get("sfx") or []):
                wav_path = _safe(folder, f"audio/sfx/{name}.wav")
                if not wav_path.is_file():
                    raise FileNotFoundError(f"missing SFX WAV for shot cue: {name}")
                offset = float(shot_cues[name]) if name in shot_cues else min(0.36 * ordinal, 0.72)
                role = str(sfx_roles.get(shot["id"], {}).get(name, "foreground_accent"))
                effective_sfx_events.append({
                    "shot_id": shot["id"],
                    "cue": name,
                    "role": role,
                    "gain_db": role_gain_db.get(role, 0.0),
                    "at_seconds": round(shot["start_frame"] / timeline["fps"] + offset, 4),
                })

    protocol = os.environ.get("VEBAY_QA_PROTOCOL", "v23").strip().lower()
    duck_sfx = bool(sfx_cfg.get("duck_under_voice", protocol != "v22")) and bool(effective_sfx_events)
    use_dynamic_ducking = (
        protocol != "v22"
        and bool(sfx_cfg.get("duck_under_voice", True))
        and (bool(effective_sfx_events) or bool(report.get("bgm")))
        and bool(timeline.get("shots"))
    )

    audio_inputs = []
    filters = []
    dynamic_duck_res = None
    if use_dynamic_ducking:
        bgm_path = _safe(folder, report["bgm"]["path"]) if report.get("bgm") else None
        bgm_gain_db = float(timeline.get("audio", {}).get("bgm_gain_db", audio_prof.get("bgm_gain_db_default", -22.0)))
        bgm_vol = 10.0 ** (bgm_gain_db / 20.0)
        dynamic_duck_res = mix_and_export_ducked_stems(
            folder,
            timeline,
            effective_sfx_events,
            bgm_path=bgm_path,
            bgm_volume=bgm_vol,
            sfx_volume=sfx_vol,
            duck_enabled=True,
        )
        command += [
            "-i", str(dynamic_duck_res["vo_wav"]),
            "-i", str(dynamic_duck_res["sfx_wav"]),
            "-i", str(dynamic_duck_res["ambience_wav"]),
        ]
        # Pure-Side studio early-reflection depth (>340Hz) preserves mono sum (L+R)/2 verbatim while eliminating A001 dual-mono.
        filters.append(
            "[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            "asplit=2[vmid][vamb];"
            "[vamb]highpass=f=340,lowpass=f=4800,adelay=11|19,"
            "pan=stereo|c0=0.035*c0+-0.035*c1|c1=-0.035*c0+0.035*c1[vside];"
            "[vmid][vside]amix=inputs=2:weights=1 1:normalize=0[voice]"
        )
        filters.append("[2:a]highpass=f=42,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[sfx_duck]")
        filters.append("[3:a]highpass=f=85,lowpass=f=11500,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[amb_duck]")
        mix_inputs = ["[voice]", "[sfx_duck]", "[amb_duck]"]
    else:
        for shot in timeline["shots"]:
            command += ["-i", str(_safe(folder, f"audio/{shot['id']}.wav"))]
            audio_inputs.append(("voice", shot, None))

        if sfx_events:
            for item in sfx_events:
                cue = str(item["cue"])
                ep_wav = folder / "audio" / "sfx" / f"{cue}.wav"
                lib_wav = root / "assets" / "sfx" / f"{cue}.wav"
                wav_path = ep_wav if ep_wav.is_file() else lib_wav
                if not wav_path.is_file():
                    raise FileNotFoundError(f"missing SFX WAV for event cue: {cue}")
                command += ["-i", str(wav_path)]
                audio_inputs.append(("sfx_event", item, cue))
        else:
            for shot in timeline["shots"]:
                for name in shot["sfx"]:
                    command += ["-i", str(_safe(folder, f"audio/sfx/{name}.wav"))]
                    audio_inputs.append(("sfx", shot, name))
        if report["bgm"]:
            command += ["-stream_loop", "-1", "-i", str(_safe(folder, report["bgm"]["path"]))]
            audio_inputs.append(("bgm", None, None))

        voices = []
        for index, shot in enumerate(timeline["shots"], 1):
            transition = dict(shot.get("transition_in") or
                              shot.get("editorial", {}).get("transition_in") or {})
            j_cut = float(transition.get("j_cut_sec", .0)) \
                if str(transition.get("audio_cut", "")).lower() == "j_cut" else 0.0
            delay = round(max(0.0, shot["start_frame"] / timeline["fps"] - j_cut) * 1000)
            filters.append(f"[{index}:a]adelay={delay}|{delay}[voice{index}]")
            voices.append(f"[voice{index}]")
        voice_split_count = 1 + (1 if report["bgm"] else 0) + (1 if duck_sfx else 0)
        voice_mix_expr = (
            "".join(voices)
            + f"amix=inputs={len(voices)}:normalize=0,apad=pad_dur={duration},"
            + "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
        )
        if voice_split_count == 1:
            filters.append(voice_mix_expr + "[voice_dry]")
        else:
            split_labels = ["[voice_dry]"] + ([ "[voice_side]" ] if report["bgm"] else []) + ([ "[voice_sfx]" ] if duck_sfx else [])
            filters.append(voice_mix_expr + f",asplit={voice_split_count}" + "".join(split_labels))
        # Pure-Side studio early-reflection depth (>340Hz) preserves mono sum (L+R)/2 verbatim while eliminating A001 dual-mono.
        filters.append(
            "[voice_dry]asplit=2[vmid][vamb];"
            "[vamb]highpass=f=340,lowpass=f=4800,adelay=11|19,"
            "pan=stereo|c0=0.035*c0+-0.035*c1|c1=-0.035*c0+0.035*c1[vside];"
            "[vmid][vside]amix=inputs=2:weights=1 1:normalize=0[voice]"
        )

        mix_inputs = ["[voice]"]
        sfx_labels: list[str] = []
        cue_ordinal = {}
        for input_index, (kind, payload, name) in enumerate(audio_inputs, 1):
            if kind == "sfx_event":
                delay = max(0, round(float(payload["at_seconds"]) * 1000))
                role = str(payload.get("role", "foreground_accent"))
                gain_db = float(payload.get("gain_db", role_gain_db.get(role, 0.0)))
                label = f"fx{input_index}"
                filters.append(
                    f"[{input_index}:a]volume={sfx_vol},"
                    f"volume={gain_db}dB,adelay={delay}|{delay},"
                    f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[{label}]"
                )
                sfx_labels.append(f"[{label}]")
            elif kind == "sfx":
                shot = payload
                shot_cues = timeline.get("audio", {}).get("sfx_offsets", {}).get(shot["id"], {})
                ordinal = cue_ordinal.get(shot["id"], 0)
                cue_ordinal[shot["id"]] = ordinal + 1
                offset = float(shot_cues[name]) if name in shot_cues else min(.36 * ordinal, .72)
                delay = round((shot["start_frame"] / timeline["fps"] + offset) * 1000)
                label = f"fx{input_index}"
                role = str(sfx_roles.get(shot["id"], {}).get(name, "foreground_accent"))
                gain_db = role_gain_db.get(role, 0.0)
                filters.append(
                    f"[{input_index}:a]volume={sfx_vol},"
                    f"volume={gain_db}dB,adelay={delay}|{delay},"
                    f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[{label}]"
                )
                sfx_labels.append(f"[{label}]")

        if sfx_labels:
            if duck_sfx:
                filters.append(
                    "".join(sfx_labels)
                    + f"amix=inputs={len(sfx_labels)}:normalize=0,"
                    + "highpass=f=42,equalizer=f=2400:t=q:w=1.25:g=-4.0,"
                    + "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[sfx_bus]"
                )
                sfx_thresh = float(sfx_cfg.get("duck_threshold", 0.02))
                sfx_ratio = float(sfx_cfg.get("duck_ratio", 3.5))
                filters.append(
                    f"[sfx_bus][voice_sfx]sidechaincompress=threshold={sfx_thresh}:"
                    f"ratio={sfx_ratio}:attack=10:release=180[sfx_duck]"
                )
                mix_inputs.append("[sfx_duck]")
            else:
                mix_inputs.extend(sfx_labels)

        if report["bgm"]:
            index = len(audio_inputs)
            gain = float(timeline.get("audio", {}).get("bgm_gain_db", audio_prof["bgm_gain_db_default"]))
            filters.append(
                f"[{index}:a]volume={gain}dB,"
                + "highpass=f=85,equalizer=f=2400:t=q:w=1.15:g=-3.8,lowpass=f=11500,"
                + "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[bed]"
            )
            duck_expr = (
                f"sidechaincompress=threshold={audio_prof['duck_threshold']}:"
                f"ratio={audio_prof['duck_ratio']}:attack={audio_prof['duck_attack_ms']}:"
                f"release={audio_prof['duck_release_ms']}[duck]"
            )
            filters.append("[bed][voice_side]" + duck_expr)
            mix_inputs.append("[duck]")
    if protocol == "v22":
        filters.append("".join(mix_inputs) +
                       f"amix=inputs={len(mix_inputs)}:normalize=0,"
                       f"alimiter=limit=0.86[premaster]")
        filters.append("[premaster]loudnorm=I=-13.8:LRA=6.5:TP=-1.5[mix]")
    else:
        filters.append("".join(mix_inputs) +
                       f"amix=inputs={len(mix_inputs)}:normalize=0,"
                       f"alimiter=limit=0.92[mix]")
    preview_encode = str(timeline.get("delivery_mode", "")) == "SCRIPT_PREVIEW" or is_low_res
    libx264_encode = [
        "-c:v", render_prof["video_codec"], "-pix_fmt", "yuv420p",
        "-profile:v", render_prof.get("h264_profile", "high"),
        "-level:v", render_prof.get("h264_level", "4.2"),
        "-color_primaries", render_prof.get("color_primaries", "bt709"),
        "-color_trc", render_prof.get("color_transfer", "bt709"),
        "-colorspace", render_prof.get("color_space", "bt709"),
        "-g", str(int(timeline["fps"]) * 2), "-keyint_min", str(int(timeline["fps"])),
    ]
    if preview_encode:
        libx264_encode += ["-preset", render_prof.get("preview_preset", "fast"),
                           "-crf", str(render_prof["crf"])]
    else:
        # A single bitrate-stable master encode. The subsequent loudness pass
        # stream-copies video, so satellite texture is never recompressed.
        libx264_encode += _master_video_encode_options(render_prof)
    base_cmd = list(command) + ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[mix]"]
    tail_cmd = [
        "-r", str(timeline["fps"]), "-c:a", render_prof["audio_codec"], "-ac", "2", "-ar", "48000",
        "-b:a", render_prof["audio_bitrate"], "-movflags", "+faststart", "-t",
        str(timeline["total_frames"] / timeline["fps"]), str(temp),
    ]
    libx264_cmd = base_cmd + libx264_encode + tail_cmd
    use_nvenc = render_prof.get("video_codec") == "libx264" and _probe_nvenc_ready()
    print(f"ENCODE_START {timeline['total_frames']}", flush=True)
    if use_nvenc:
        nvenc_cmd = base_cmd + _nvenc_video_encode_options(
            render_prof, fps=int(timeline["fps"]), preview=preview_encode
        ) + tail_cmd
        try:
            _run(nvenc_cmd, log)
        except RuntimeError:
            with log.open("a", encoding="utf-8") as stream:
                stream.write("NVENC_RUNTIME_FALLBACK -> libx264\n")
            if temp.is_file():
                try:
                    temp.unlink()
                except OSError:
                    pass
            _run(libx264_cmd, log)
    else:
        _run(libx264_cmd, log)
    delivery_loudness = _normalize_delivery_audio(
        temp, bitrate=render_prof["audio_bitrate"],
        duration=timeline["total_frames"] / timeline["fps"],
        log=log,
    )
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,bit_rate,profile,pix_fmt,color_space,color_transfer,color_primaries",
                            "-of", "json", str(temp)], capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)
    streams = {item["codec_type"]: item for item in info["streams"]}
    video = streams.get("video", {})
    nb_frames = int(video.get("nb_frames") or 0)
    if ((video.get("width"), video.get("height")) != (timeline["width"], timeline["height"])
            or "audio" not in streams
            or (nb_frames and nb_frames != timeline["total_frames"])):
        raise RuntimeError("ffprobe rejected encoded output")
    if not preview_encode:
        video_bitrate = int(video.get("bit_rate") or 0)
        if video_bitrate and video_bitrate < 12_000_000:
            raise RuntimeError(
                f"Satellite Quality Gate rejected master bitrate {video_bitrate / 1_000_000:.2f} Mbps; "
                "minimum is 12 Mbps for 1080p60"
            )
    finalize_satellite_encode_quality(folder, info, preview=preview_encode)
    temp.replace(output)
    (folder / "logs" / "ffprobe.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    _export_audio_stems(
        folder, timeline, output, audio_inputs, audio_prof, sfx_vol, report,
        delivery_loudness=delivery_loudness,
        dynamic_duck_res=dynamic_duck_res,
    )
    # Auto-cleanup heavy intermediate PNG sequences once MP4 + stems are verified.
    if not bool(timeline.get("keep_intermediate_frames", False)):
        for temp_dir in (frames, encode_frames if needs_editorial else None):
            if temp_dir is not None and temp_dir.is_dir() and temp_dir != base_frames:
                shutil.rmtree(temp_dir, ignore_errors=True)
    return output


def _read_wav_stereo_48k(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as src:
        ch, rate = src.getnchannels(), src.getframerate()
        raw = np.frombuffer(src.readframes(src.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    if ch == 1:
        stereo = np.stack([raw, raw], axis=0)
    else:
        stereo = raw.reshape(-1, ch).T[:2]
    if rate != 48000 and stereo.shape[1] > 1:
        n_out = round(stereo.shape[1] * 48000 / rate)
        x_old = np.linspace(0.0, 1.0, stereo.shape[1])
        x_new = np.linspace(0.0, 1.0, n_out)
        stereo = np.stack([np.interp(x_new, x_old, stereo[0]), np.interp(x_new, x_old, stereo[1])], axis=0)
    return stereo


def _write_wav_stereo_48k(path: Path, stereo: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(stereo, -1.0, 1.0)
    interleaved = np.empty((clipped.shape[1] * 2,), dtype=np.int16)
    interleaved[0::2] = np.round(clipped[0] * 32767.0).astype(np.int16)
    interleaved[1::2] = np.round(clipped[1] * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(48000)
        handle.writeframes(interleaved.tobytes())


def measure_vo_pause_seconds(vo: np.ndarray, sample_rate: int = 48000) -> float:
    """Measure max silence run (50ms blocks) between first and last speech activity."""
    mono_vo = vo.mean(axis=0) if vo.ndim == 2 else vo
    block = max(1, round(sample_rate * 0.05))
    block_count = max(1, len(mono_vo) // block)
    block_rms = [
        float(np.sqrt(np.mean(mono_vo[i * block:(i + 1) * block] ** 2)))
        for i in range(block_count)
    ]
    speech_blocks = [i for i, rms in enumerate(block_rms) if rms >= 0.008]
    silence_run = 0
    max_pause_blocks = 0
    if speech_blocks:
        for i in range(speech_blocks[0], speech_blocks[-1] + 1):
            silence_run = silence_run + 1 if block_rms[i] < 0.008 else 0
            max_pause_blocks = max(max_pause_blocks, silence_run)
    else:
        max_pause_blocks = block_count
    return round(max_pause_blocks * 0.05, 2)


def _export_audio_stems(folder: Path, timeline: dict[str, Any], output_mp4: Path,
                        audio_inputs: list[tuple[str, Any, Any]],
                        audio_prof: dict[str, Any], sfx_vol: float,
                        report: dict[str, Any],
                        delivery_loudness: dict[str, Any] | None = None,
                        dynamic_duck_res: dict[str, Any] | None = None) -> None:
    """Export VO.wav, SFX.wav, AMBIENCE.wav, MASTER.wav and measure VO speech gaps."""
    stems_dir = folder / "audio" / "stems"
    stems_dir.mkdir(parents=True, exist_ok=True)
    duration = float(timeline["total_frames"]) / float(timeline["fps"])
    n_samples = max(1, round(duration * 48000))
    if dynamic_duck_res is not None:
        vo = _read_wav_stereo_48k(Path(dynamic_duck_res["vo_wav"]))
        sfx = _read_wav_stereo_48k(Path(dynamic_duck_res["sfx_wav"]))
    else:
        vo = np.zeros((2, n_samples), dtype=np.float32)
        sfx = np.zeros((2, n_samples), dtype=np.float32)
        amb = np.zeros((2, n_samples), dtype=np.float32)

        for shot in timeline["shots"]:
            transition = dict(shot.get("transition_in") or shot.get("editorial", {}).get("transition_in") or {})
            j_cut = float(transition.get("j_cut_sec", 0.0)) if str(transition.get("audio_cut", "")).lower() == "j_cut" else 0.0
            start_idx = max(0, round((shot["start_frame"] / timeline["fps"] - j_cut) * 48000))
            wav = _read_wav_stereo_48k(_safe(folder, f"audio/{shot['id']}.wav"))
            end_idx = min(n_samples, start_idx + wav.shape[1])
            if end_idx > start_idx:
                vo[:, start_idx:end_idx] += wav[:, :end_idx - start_idx]

        root = folder.parents[1]
        role_gain_db = DEFAULT_SFX_ROLE_GAIN_DB
        cue_ordinal: dict[str, int] = {}
        for kind, payload, name in audio_inputs:
            if kind == "sfx_event":
                at_sec = float(payload["at_seconds"])
                role = str(payload.get("role", "foreground_accent"))
                gain_db = float(payload.get("gain_db", role_gain_db.get(role, 0.0)))
                cue = str(payload["cue"])
                ep_wav = folder / "audio" / "sfx" / f"{cue}.wav"
                wav_path = ep_wav if ep_wav.is_file() else (root / "assets" / "sfx" / f"{cue}.wav")
            elif kind == "sfx":
                shot = payload
                shot_cues = timeline.get("audio", {}).get("sfx_offsets", {}).get(shot["id"], {})
                ordinal = cue_ordinal.get(shot["id"], 0)
                cue_ordinal[shot["id"]] = ordinal + 1
                offset = float(shot_cues[name]) if name in shot_cues else min(.36 * ordinal, .72)
                at_sec = shot["start_frame"] / timeline["fps"] + offset
                role = str(timeline.get("audio", {}).get("sfx_roles", {}).get(shot["id"], {}).get(name, "foreground_accent"))
                gain_db = role_gain_db.get(role, 0.0)
                wav_path = _safe(folder, f"audio/sfx/{name}.wav")
            else:
                continue
            gain = sfx_vol * (10.0 ** (gain_db / 20.0))
            sig = _read_wav_stereo_48k(wav_path) * gain
            start_idx = max(0, round(at_sec * 48000))
            end_idx = min(n_samples, start_idx + sig.shape[1])
            if end_idx > start_idx:
                target = amb if role in {"ambience", "movement_bed"} else sfx
                target[:, start_idx:end_idx] += sig[:, :end_idx - start_idx]

        if report.get("bgm"):
            bgm_sig = _read_wav_stereo_48k(_safe(folder, report["bgm"]["path"]))
            gain_db = float(timeline.get("audio", {}).get("bgm_gain_db", audio_prof.get("bgm_gain_db_default", -22.0)))
            bgm_gain = 10.0 ** (gain_db / 20.0)
            if bgm_sig.shape[1] > 0:
                reps = math.ceil(n_samples / bgm_sig.shape[1])
                amb += np.tile(bgm_sig, (1, reps))[:, :n_samples] * bgm_gain

        _write_wav_stereo_48k(stems_dir / "VO.wav", vo)
        _write_wav_stereo_48k(stems_dir / "SFX.wav", sfx)
        _write_wav_stereo_48k(stems_dir / "AMBIENCE.wav", amb)
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(output_mp4),
         "-ac", "2", "-ar", "48000", str(stems_dir / "MASTER.wav")],
        check=True,
    )

    # Measure speech pauses on isolated VO stem (50ms blocks) only between the
    # first and last spoken blocks so lead-in/outro pauses are not penalized.
    max_vo_pause = measure_vo_pause_seconds(vo, sample_rate=48000)
    vo_rms_dbfs = measure_active_rms_dbfs(vo, sample_rate=48000, floor_rms=0.004)
    sfx_rms_dbfs = measure_active_rms_dbfs(sfx, sample_rate=48000, floor_rms=0.0005)
    sfx_to_vo_rms_db = (
        round(sfx_rms_dbfs - vo_rms_dbfs, 2)
        if (sfx_rms_dbfs > -89.0 and vo_rms_dbfs > -89.0)
        else None
    )
    loudness = dict(delivery_loudness or {})
    int_lufs = loudness.get("integrated_lufs")
    tp_dbtp = loudness.get("true_peak_dbtp")
    if int_lufs is None or tp_dbtp is None:
        master_arr = _read_wav_stereo(stems_dir / "MASTER.wav", target_sr=48000)
        m_lufs, m_tp = measure_bs1770_lufs_and_true_peak(master_arr, 48000)
        if int_lufs is None:
            int_lufs = m_lufs
        if tp_dbtp is None:
            tp_dbtp = m_tp
    stems_map = {
        "vo": "audio/stems/VO.wav",
        "sfx": "audio/stems/SFX.wav",
        "ambience": "audio/stems/AMBIENCE.wav",
        "master": "audio/stems/MASTER.wav",
    }
    if dynamic_duck_res is not None:
        stems_map["sfx_raw"] = "audio/stems/SFX_raw.wav"

    stem_sha256: dict[str, str] = {}
    stem_sample_frames: dict[str, int] = {}
    for stem_key, rel_stem in stems_map.items():
        sp = _safe(folder, rel_stem)
        if sp.is_file():
            stem_sha256[stem_key] = hashlib.sha256(sp.read_bytes()).hexdigest()
            with wave.open(str(sp), "rb") as wf:
                stem_sample_frames[stem_key] = int(wf.getnframes())

    loudness_eval = evaluate_delivery_loudness(int_lufs, tp_dbtp)
    if dynamic_duck_res is not None:
        duck_report_path = Path(dynamic_duck_res["report_path"])
        if duck_report_path.is_file():
            duck_rep = json.loads(duck_report_path.read_text(encoding="utf-8"))
            duck_rep["integrated_lufs"] = int_lufs
            duck_rep["true_peak_dbtp"] = tp_dbtp
            duck_rep.update(loudness_eval)
            duck_rep["master_sha256"] = stem_sha256.get("master")
            duck_rep["stem_sample_frames"] = stem_sample_frames
            duck_rep["lra_lu"] = loudness.get("lra_lu")
            duck_report_path.write_text(json.dumps(duck_rep, ensure_ascii=False, indent=2), encoding="utf-8")

    (folder / "reports" / "audio_stems_report.json").write_text(json.dumps({
        "schema": "vebay.audio-stems.v1",
        "dynamic_ducking_enabled": dynamic_duck_res is not None,
        "ducking_report": "reports/audio_ducking_report.json" if dynamic_duck_res is not None else None,
        "stems": stems_map,
        "master_sha256": stem_sha256.get("master"),
        "stem_sha256": stem_sha256,
        "stem_sample_frames": stem_sample_frames,
        "max_vo_pause_seconds": max_vo_pause,
        "vo_rms_dbfs": vo_rms_dbfs,
        "sfx_rms_dbfs": sfx_rms_dbfs,
        "sfx_to_vo_rms_db": sfx_to_vo_rms_db,
        "integrated_lufs": int_lufs,
        "true_peak_dbtp": tp_dbtp,
        **loudness_eval,
        "lra_lu": loudness.get("lra_lu"),
        "listening_status": "AUDIO_LISTENING_PENDING",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
