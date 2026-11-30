"""Episode-agnostic NASA map → 2D overlay → FFmpeg production path."""
from __future__ import annotations

import hashlib
import copy
import json
import math
import os
import re
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from .editorial_engine import render_edited_sequence
from .overlay_engine import compose
from .quality_profiles import resolve_quality_profile
from .satellite_imagery import prepare_satellite_imagery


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


def _normalize_delivery_audio(path: Path, *, bitrate: str, duration: float,
                              log: Path) -> None:
    """Apply measured two-pass EBU R128 normalization to the encoded mix."""
    null = "NUL" if os.name == "nt" else "/dev/null"
    # Aim at the middle of the accepted short-form window. AAC and short
    # programme gating can land a few tenths below the requested value.
    # FFmpeg's gated loudnorm on sub-15-second programmes lands roughly
    # 0.7–1.0 LU below the requested integrated target after AAC encoding.
    # This calibrated internal target yields a measured delivery around
    # -13.7 LUFS while the independent QA gate remains [-14, -13].
    target = "I=-12.8:LRA=7.0:TP=-1.5"
    compressor = "acompressor=threshold=-18dB:ratio=3:attack=10:release=120:makeup=3dB"
    analysis = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", f"{compressor},loudnorm={target}:print_format=json", "-f", "null", null],
        capture_output=True, text=True, check=True,
    )
    matches = re.findall(r"\{\s*\"input_i\".*?\}", analysis.stderr, flags=re.S)
    if not matches:
        raise RuntimeError("two-pass loudness analysis returned no measurements")
    measured = json.loads(matches[-1])
    required = ("input_i", "input_lra", "input_tp", "input_thresh", "target_offset")
    if any(key not in measured for key in required):
        raise RuntimeError("two-pass loudness analysis missing required measurements")
    audio_filter = (
        f"{compressor},loudnorm={target}:measured_I={measured['input_i']}:"
        f"measured_LRA={measured['input_lra']}:measured_TP={measured['input_tp']}:"
        f"measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}:"
        "linear=false:print_format=summary"
    )
    normalized = path.with_name(path.stem + ".normalized.mp4")
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(path), "-map", "0:v:0", "-map", "0:a:0",
        "-c:v", "copy", "-af", audio_filter, "-c:a", "aac", "-b:a", bitrate,
        "-ar", "48000", "-movflags", "+faststart", "-t", str(duration), str(normalized),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode:
        log.write_text((log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "")
                       + "\nLOUDNESS_NORMALIZATION\n" + completed.stderr,
                       encoding="utf-8")
        raise RuntimeError(f"two-pass loudness normalization failed; see {log}")
    normalized.replace(path)

    # Short-programme gating plus AAC can still land outside the delivery
    # window even after loudnorm. Close the loop on the encoded file itself;
    # each correction preserves video packets and keeps peaks below -1.5 dBFS.
    for pass_index in range(2):
        meter = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
             "-filter_complex", "ebur128=peak=true", "-f", "null", null],
            capture_output=True, text=True, check=True,
        )
        summary = meter.stderr[meter.stderr.rfind("Summary:"):]
        integrated_match = re.search(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", summary)
        if not integrated_match:
            raise RuntimeError("unable to measure normalized delivery loudness")
        integrated = float(integrated_match.group(1))
        if -14.0 <= integrated <= -13.0:
            break
        gain = max(-3.0, min(3.0, -13.5 - integrated))
        corrected = path.with_name(path.stem + f".gain{pass_index}.mp4")
        correction = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-i", str(path), "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
             "-af", f"volume={gain:.3f}dB,alimiter=limit=0.78:level=false",
             "-c:a", "aac", "-b:a", bitrate, "-ar", "48000",
             "-movflags", "+faststart", "-t", str(duration), str(corrected)],
            capture_output=True, text=True,
        )
        if correction.returncode:
            raise RuntimeError(f"delivery loudness correction failed: {correction.stderr[-500:]}")
        corrected.replace(path)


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
    # Resolve and prefetch every imagery tile before the first final frame.
    # Preview may use its own lower delivery resolution, but it still cannot
    # render white/missing tiles or silently overzoom the source.
    imagery_report = prepare_satellite_imagery(
        folder, timeline,
        final=not str(timeline.get("delivery_mode", "")).startswith("AI_PREVIEW_"),
    )
    root = folder.parents[1]
    render_pipeline = str(timeline.get("scene", {}).get("render_pipeline", "SATELLITE_MAP_ONLY")).upper()
    if render_pipeline not in {"SATELLITE_MAP_ONLY", "NASA_MAP_ONLY"}:
        raise ValueError(
            "only SATELLITE_MAP_ONLY is supported; 3D terrain and Blender map rendering are disabled"
        )
    expected_delivery = {"9:16": (1080, 1920), "16:9": (1920, 1080)}
    delivery = (int(timeline["width"]), int(timeline["height"]))
    expected = expected_delivery.get(str(timeline.get("format", "")))
    preview_delivery = str(timeline.get("delivery_mode", "")).startswith("AI_PREVIEW_540X960_")
    if preview_delivery:
        expected = (540, 960)
    if expected is None or delivery != expected:
        raise ValueError(
            f"invalid delivery canvas {timeline.get('format')}: {delivery}; expected {expected}"
        )
    map_layer = dict(timeline.get("scene", {}).get("map_layer") or {})
    if str(map_layer.get("renderer", "")).upper() not in {"SATELLITE_TILE_MAP", "NASA_RASTER_WAR_MAP"}:
        raise ValueError("SATELLITE_MAP_ONLY requires scene.map_layer.renderer SATELLITE_TILE_MAP")
    sprites = {}
    envelope = _envelope(folder, timeline)
    frames = folder / "renders" / "composed_frames"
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
    source_hash.update((root / "ai_clip_studio" / "map_renderer.py").read_bytes())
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
    for shot in timeline["shots"]:
        source_hash.update(_safe(folder, f"audio/{shot['id']}.wav").read_bytes())
    signature = source_hash.hexdigest()
    marker = frames / "source.sha256"
    resume = marker.is_file() and marker.read_text() == signature
    cache_report = folder / "reports" / "render_cache.json"
    cache_report.parent.mkdir(parents=True, exist_ok=True)
    cache_report.write_text(json.dumps({
        "schema": "vebay.render-cache.v1", "signature": signature,
        "cache_hit": resume, "cache_miss": not resume,
        "renderer_entry_point": "engine.production_pipeline.render",
        "status": "RENDERING",
    }, indent=2), encoding="utf-8")
    def _compose_frame(index: int) -> None:
        target = frames / f"frame_{index:04d}.png"
        if resume and target.is_file() and target.stat().st_size > 0:
            return
        source = Image.new("RGBA", (timeline["width"], timeline["height"]), (2, 6, 15, 255))
        frame_meta = {"render_path": "SATELLITE_MAP_ONLY", "anchors": {}, "lighting": {}}
        compose(source, timeline, folder, sprites, envelope, index, frame_meta).save(target)

    workers = min(8, os.cpu_count() or 4)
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
        "status": "FRAMES_READY", "frames": timeline["total_frames"],
    }, indent=2), encoding="utf-8")

    needs_editorial = bool(timeline.get("editorial")) or any(
        shot.get("transition_in") or shot.get("editorial") for shot in timeline["shots"]
    )
    encode_frames = frames
    if needs_editorial:
        encode_frames = folder / "renders" / "edited_frames"
        render_edited_sequence(frames, encode_frames, timeline)

    output = folder / "renders" / f"prototype_{len(timeline['shots'])}shots.mp4"
    temp = output.with_suffix(".tmp.mp4")
    log = folder / "logs" / "render.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-progress", "pipe:1", "-nostats",
               "-framerate", str(timeline["fps"]),
               "-i", str(encode_frames / "frame_%04d.png")]
    audio_inputs = []
    for shot in timeline["shots"]:
        command += ["-i", str(_safe(folder, f"audio/{shot['id']}.wav"))]
        audio_inputs.append(("voice", shot, None))
    for shot in timeline["shots"]:
        for name in shot["sfx"]:
            command += ["-i", str(_safe(folder, f"audio/sfx/{name}.wav"))]
            audio_inputs.append(("sfx", shot, name))
    if report["bgm"]:
        command += ["-stream_loop", "-1", "-i", str(_safe(folder, report["bgm"]["path"]))]
        audio_inputs.append(("bgm", None, None))
    filters = []
    voices = []
    for index, shot in enumerate(timeline["shots"], 1):
        transition = dict(shot.get("transition_in") or
                          shot.get("editorial", {}).get("transition_in") or {})
        j_cut = float(transition.get("j_cut_sec", .0)) \
            if str(transition.get("audio_cut", "")).lower() == "j_cut" else 0.0
        delay = round(max(0.0, shot["start_frame"] / timeline["fps"] - j_cut) * 1000)
        filters.append(f"[{index}:a]adelay={delay}|{delay}[voice{index}]")
        voices.append(f"[voice{index}]")
    duration = timeline["total_frames"] / timeline["fps"]
    filters.append("".join(voices) + f"amix=inputs={len(voices)}:normalize=0,apad=pad_dur={duration}[voice]")
    profile = resolve_quality_profile(timeline)
    audio_prof = profile["audio"]
    render_prof = profile["rendering"]
    mix_inputs = ["[voice]"]
    for input_index, (kind, shot, name) in enumerate(audio_inputs, 1):
        if kind != "sfx":
            continue
        offset = float(timeline.get("audio", {}).get("sfx_offsets", {}).get(shot["id"], {}).get(name, 0))
        delay = round((shot["start_frame"] / timeline["fps"] + offset) * 1000)
        label = f"fx{input_index}"
        filters.append(f"[{input_index}:a]volume={audio_prof['sfx_volume']},adelay={delay}|{delay}[{label}]")
        mix_inputs.append(f"[{label}]")
    if report["bgm"]:
        index = len(audio_inputs)
        gain = float(timeline.get("audio", {}).get("bgm_gain_db", audio_prof["bgm_gain_db_default"]))
        filters.append(f"[{index}:a]volume={gain}dB[bed]")
        duck_expr = (
            f"sidechaincompress=threshold={audio_prof['duck_threshold']}:"
            f"ratio={audio_prof['duck_ratio']}:attack={audio_prof['duck_attack_ms']}:"
            f"release={audio_prof['duck_release_ms']}[duck]"
        )
        filters.append("[bed][voice]" + duck_expr)
        mix_inputs.append("[duck]")
        # The voice stream is split so sidechain detection does not consume
        # the only copy needed by the final mix.
        filters[len(voices)] = "".join(voices) + f"amix=inputs={len(voices)}:normalize=0,apad=pad_dur={duration},asplit=2[voice][voice_side]"
        filters[-1] = "[bed][voice_side]" + duck_expr
    filters.append("".join(mix_inputs) +
                   f"amix=inputs={len(mix_inputs)}:normalize=0,"
                   f"alimiter=limit={audio_prof['limiter_ceiling']}[premaster]")
    # One-pass EBU R128 normalization is deterministic for the final measured
    # programme and keeps AAC overshoot safely below the Shorts ceiling. Voice,
    # SFX and BGM hierarchy is established upstream; this stage only sets the
    # delivery loudness/true peak for the complete mix.
    filters.append("[premaster]loudnorm=I=-14.0:LRA=7.0:TP=-1.5[mix]")
    preview_encode = str(timeline.get("delivery_mode", "")).startswith("AI_PREVIEW_")
    video_encode = [
        "-c:v", render_prof["video_codec"], "-pix_fmt", "yuv420p",
        "-profile:v", render_prof.get("h264_profile", "high"),
        "-level:v", render_prof.get("h264_level", "4.2"),
        "-color_primaries", render_prof.get("color_primaries", "bt709"),
        "-color_trc", render_prof.get("color_transfer", "bt709"),
        "-colorspace", render_prof.get("color_space", "bt709"),
        "-g", str(int(timeline["fps"]) * 2), "-keyint_min", str(int(timeline["fps"])),
    ]
    if preview_encode:
        video_encode += ["-preset", render_prof.get("preview_preset", "fast"),
                         "-crf", str(render_prof["crf"])]
    else:
        # A single high-quality VBR master encode. The subsequent loudness pass
        # stream-copies video, so satellite texture is never recompressed.
        video_encode += ["-preset", render_prof["preset"],
                         "-b:v", render_prof.get("master_bitrate", "16M"),
                         "-maxrate", render_prof.get("master_maxrate", "20M"),
                         "-bufsize", render_prof.get("master_bufsize", "32M")]
    command += ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[mix]"] + video_encode + [
                "-r", str(timeline["fps"]), "-c:a", render_prof["audio_codec"],
                "-b:a", render_prof["audio_bitrate"], "-movflags", "+faststart", "-t",
                str(timeline["total_frames"] / timeline["fps"]), str(temp)]
    print(f"ENCODE_START {timeline['total_frames']}", flush=True)
    _run(command, log)
    _normalize_delivery_audio(temp, bitrate=render_prof["audio_bitrate"],
                              duration=timeline["total_frames"] / timeline["fps"],
                              log=log)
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
    temp.replace(output)
    (folder / "logs" / "ffprobe.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return output
