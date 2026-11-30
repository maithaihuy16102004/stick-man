"""Frame-accurate local transitions and pattern interrupts.

The compositor keeps pristine composed frames.  This module writes a separate
edited sequence so Match Cut, Whip Pan, Masking and Freeze can be reviewed or
disabled without rerendering Blender/map/characters.  Audio J/L cuts are
metadata for the audio mixer; this module never pretends a visual blend edits
sound.
"""
from __future__ import annotations

import json
import math
import os
import shutil
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter


SUPPORTED_TRANSITIONS = {"hard_cut", "match_cut", "whip_pan", "masking", "speed_ramp"}


def _ease(value: float) -> float:
    value = max(0.0, min(1.0, float(value)))
    return value * value * (3 - 2 * value)


def _cover(image: Image.Image, scale: float, dx: float = 0, dy: float = 0) -> Image.Image:
    width, height = image.size
    scaled = image.resize((max(2, round(width * scale)), max(2, round(height * scale))),
                          Image.Resampling.LANCZOS)
    left = round((scaled.width - width) / 2 - dx)
    top = round((scaled.height - height) / 2 - dy)
    return scaled.crop((left, top, left + width, top + height))


def _directional_smear(image: Image.Image, pixels: int, direction: int) -> Image.Image:
    source = image.convert("RGBA")
    result = Image.new("RGBA", source.size, (0, 0, 0, 0))
    passes = 9
    for index in range(passes):
        offset = round(direction * pixels * index / max(1, passes - 1))
        layer = Image.new("RGBA", source.size, (0, 0, 0, 0))
        layer.alpha_composite(source, (offset, 0))
        layer.putalpha(layer.getchannel("A").point(lambda value: round(value / passes)))
        result.alpha_composite(layer)
    return result.convert("RGB").filter(ImageFilter.GaussianBlur(max(0.4, pixels * .018)))


def transition_frame(previous: Image.Image, current: Image.Image, kind: str,
                     progress: float, options: dict | None = None) -> Image.Image:
    options = dict(options or {})
    if kind not in SUPPORTED_TRANSITIONS:
        raise ValueError(f"unsupported transition: {kind}")
    t = _ease(progress)
    previous = previous.convert("RGB")
    current = current.convert("RGB")
    if previous.size != current.size:
        current = current.resize(previous.size, Image.Resampling.LANCZOS)
    width, height = previous.size
    if kind == "hard_cut":
        return current
    if kind == "match_cut":
        left = _cover(previous, 1.0 + .055 * t)
        right = _cover(current, 1.055 - .055 * t)
        return Image.blend(left, right, t)
    if kind == "whip_pan":
        direction = -1 if str(options.get("direction", "right")).lower() == "left" else 1
        strength = int(width * float(options.get("strength", .16)))
        left = _directional_smear(previous, strength, direction)
        right = _directional_smear(current, strength, direction)
        left = Image.new("RGB", left.size, (2, 6, 12)) if t >= 1 else left
        return Image.blend(left, right, t)
    if kind == "masking":
        mask = Image.new("L", (width, height), 0)
        edge = round(width * t)
        feather = max(4, round(width * float(options.get("feather", .025))))
        for x in range(max(0, edge - feather), min(width, edge + feather)):
            value = round(255 * (x - (edge - feather)) / max(1, feather * 2))
            mask.paste(value, (x, 0, x + 1, height))
        if edge + feather < width:
            mask.paste(0, (edge + feather, 0, width, height))
        if edge - feather > 0:
            mask.paste(255, (0, 0, edge - feather, height))
        return Image.composite(current, previous, mask)
    # speed_ramp: visual acceleration bridge; frame remapping is applied by
    # render_edited_sequence, while this adds the corresponding optical push.
    pulse = math.sin(math.pi * t)
    return _cover(Image.blend(previous, current, t), 1 + .08 * pulse)


def _frame_path(folder: Path, index: int) -> Path:
    return folder / f"frame_{index:04d}.png"


def _transition_spec(timeline: dict, shot: dict) -> dict:
    direct = dict(shot.get("transition_in") or shot.get("editorial", {}).get("transition_in") or {})
    if direct:
        return direct
    return dict((timeline.get("editorial", {}).get("transitions") or {}).get(shot["id"]) or {})


def render_edited_sequence(source_dir: Path, target_dir: Path, timeline: dict) -> dict:
    """Create an edited PNG sequence and an auditable transition report."""
    target_dir.mkdir(parents=True, exist_ok=True)
    total = int(timeline["total_frames"])
    fps = int(timeline["fps"])
    plans = []
    transition_frames: dict[int, tuple[dict, int, int]] = {}
    for shot in timeline["shots"]:
        spec = _transition_spec(timeline, shot)
        if not spec or shot["start_frame"] <= 0:
            continue
        kind = str(spec.get("kind", "hard_cut"))
        if kind not in SUPPORTED_TRANSITIONS:
            raise ValueError(f"{shot['id']}: unsupported transition {kind}")
        duration = int(spec.get("duration_frames", round(float(spec.get("duration_sec", .22)) * fps)))
        duration = max(0, min(duration, shot["end_frame"] - shot["start_frame"]))
        if kind != "hard_cut" and duration < 2:
            raise ValueError(f"{shot['id']}: {kind} needs at least two frames")
        for local in range(duration):
            transition_frames[shot["start_frame"] + local] = (spec, local, duration)
        plans.append({"shot": shot["id"], "kind": kind, "duration_frames": duration,
                      "audio_cut": spec.get("audio_cut", "none")})

    effects = list(timeline.get("editorial", {}).get("effects") or [])
    freeze_map: dict[int, int] = {}
    for effect in effects:
        if effect.get("kind") != "freeze_frame":
            continue
        start, duration = int(effect["start_frame"]), int(effect["duration_frames"])
        if not 0 <= start < total or duration <= 0:
            raise ValueError(f"invalid freeze_frame: {effect}")
        for frame in range(start, min(total, start + duration)):
            freeze_map[frame] = start

    def report_progress(frame: int) -> None:
        completed = frame + 1
        if completed == 1 or completed == total or completed % 8 == 0:
            print(f"EDIT_FRAME {completed}/{total}", flush=True)

    for frame in range(total):
        target = _frame_path(target_dir, frame)
        source_index = freeze_map.get(frame, frame)
        source = _frame_path(source_dir, source_index)
        if not source.is_file():
            raise FileNotFoundError(source)
        transition = transition_frames.get(frame)
        if not transition:
            if target.exists():
                target.unlink()
            try:
                os.link(source, target)
            except OSError:
                shutil.copy2(source, target)
            report_progress(frame)
            continue
        spec, local, duration = transition
        shot = next(item for item in timeline["shots"] if item["start_frame"] <= frame < item["end_frame"])
        previous_index = max(0, shot["start_frame"] - duration + local)
        current_index = frame
        # Accelerate source sampling near the middle of a speed ramp.
        if spec.get("kind") == "speed_ramp":
            u = local / max(1, duration - 1)
            current_index = shot["start_frame"] + min(duration - 1, round((u ** .55) * (duration - 1)))
        with Image.open(_frame_path(source_dir, previous_index)) as previous, \
                Image.open(_frame_path(source_dir, current_index)) as current:
            result = transition_frame(previous, current, str(spec.get("kind")),
                                      local / max(1, duration - 1), spec)
            if any(effect.get("kind") == "freeze_frame" and
                   int(effect["start_frame"]) <= frame < int(effect["start_frame"]) + int(effect["duration_frames"])
                   for effect in effects):
                result = ImageEnhance.Contrast(result.convert("L").convert("RGB")).enhance(1.25)
                result = _cover(result, 1.08)
            result.save(target, optimize=True)
        report_progress(frame)
    report = {"status": "PASS", "transitions": plans, "freeze_frames": len(freeze_map),
              "source_sequence": str(source_dir), "edited_sequence": str(target_dir)}
    (target_dir / "editorial_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report

