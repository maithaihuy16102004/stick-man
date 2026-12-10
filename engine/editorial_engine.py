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
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter
import numpy as np


SUPPORTED_TRANSITIONS = {
    "hard_cut",
    "match_cut",
    "whip_pan",
    "masking",
    "speed_ramp",
    "impact_zoom",
    "cross_dissolve",
    "mask_wipe",
}


def _ease(value: float) -> float:
    """Smooth easeInOutCubic curve for optical transitions."""
    t = max(0.0, min(1.0, float(value)))
    if t < 0.5:
        return 4.0 * t * t * t
    return 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def _ease_out_back(value: float, overshoot: float = 1.70158) -> float:
    t = max(0.0, min(1.0, float(value))) - 1.0
    return 1.0 + (overshoot + 1.0) * (t ** 3) + overshoot * (t ** 2)


def _cover(image: Image.Image, scale: float, dx: float = 0, dy: float = 0) -> Image.Image:
    width, height = image.size
    scaled = image.resize((max(2, round(width * scale)), max(2, round(height * scale))),
                          Image.Resampling.LANCZOS)
    left = round((scaled.width - width) / 2 - dx)
    top = round((scaled.height - height) / 2 - dy)
    return scaled.crop((left, top, left + width, top + height))


def _directional_smear(image: Image.Image, pixels: int, direction: int) -> Image.Image:
    """Apply symmetric edge-clamped directional smear without black trailing borders."""
    arr = np.asarray(image.convert("RGB"), dtype=np.float32)
    half = max(1, round(abs(pixels) * 0.5))
    padded = np.pad(arr, ((0, 0), (half, half), (0, 0)), mode="edge")
    w = arr.shape[1]
    offsets = (-half, -(half // 2), 0, half // 2, half)
    weights = (0.12, 0.20, 0.36, 0.20, 0.12)
    acc = np.zeros_like(arr)
    for off, weight in zip(offsets, weights):
        start = half + (off * direction)
        acc += weight * padded[:, start:start + w, :]
    return Image.fromarray(np.clip(acc, 0, 255).astype(np.uint8))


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
        pulse = math.sin(math.pi * t)
        travel = width * min(.020, max(0.0, float(options.get("strength", .11))) * .15) * pulse
        scale = 1.0 + .032 * pulse
        prev_pan = _cover(previous, scale, direction * travel * t)
        curr_pan = _cover(current, scale, direction * travel * (t - 1.0))
        if t <= 0.36:
            moving = prev_pan
        elif t >= 0.64:
            moving = curr_pan
        else:
            moving = Image.blend(prev_pan, curr_pan, _ease((t - 0.36) / 0.28))
        if pulse > 0.60:
            smear_px = max(3, round(width * 0.006 * pulse))
            out = _directional_smear(moving, smear_px, direction)
            out = ImageEnhance.Contrast(out).enhance(1.0 + 0.045 * pulse)
            flash_alpha = min(0.055, (pulse - 0.60) * 0.14)
            if flash_alpha > 0.005:
                out = Image.blend(out, Image.new("RGB", out.size, (224, 244, 255)), flash_alpha)
            return out
        return moving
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
    if kind == "cross_dissolve":
        left = _cover(previous, 1.0 + 0.032 * t)
        right = _cover(current, 1.032 - 0.032 * t)
        return Image.blend(left, right, t)
    if kind == "impact_zoom":
        u = max(0.0, min(1.0, float(progress)))
        flash = max(0.0, 1.0 - abs(u - 0.5) / 0.16)
        flash_alpha = (flash * flash) * 0.045
        push = (min(1.0, u / 0.64)) ** 2.0
        prev_out = _cover(previous, 1.0 + 0.055 * push)
        settle = _ease_out_back(max(0.0, (u - 0.36) / 0.64), 1.05)
        curr_out = _cover(current, max(1.0, 1.045 - 0.045 * settle))
        if u <= 0.36:
            out = ImageEnhance.Contrast(prev_out).enhance(1.0 + 0.045 * push)
        elif u >= 0.64:
            out = ImageEnhance.Contrast(curr_out).enhance(1.0 + 0.035 * (1.0 - min(1.0, (u - 0.36) / 0.64)))
        else:
            blend_u = _ease((u - 0.36) / 0.28)
            out = Image.blend(prev_out, curr_out, blend_u)
            out = ImageEnhance.Contrast(out).enhance(1.0 + 0.040 * math.sin(math.pi * blend_u))
        if flash_alpha > 0.01:
            out = Image.blend(out, Image.new("RGB", out.size, (236, 248, 255)), flash_alpha)
        return out
    if kind == "mask_wipe":
        mask = Image.new("L", (width, height), 0)
        edge = round(width * t)
        feather = max(14, round(width * float(options.get("feather", .055))))
        for x in range(max(0, edge - feather), min(width, edge + feather)):
            frac = (x - (edge - feather)) / max(1.0, feather * 2.0)
            s_frac = frac * frac * (3.0 - 2.0 * frac)
            value = round(255 * s_frac)
            mask.paste(value, (x, 0, x + 1, height))
        if edge + feather < width:
            mask.paste(0, (edge + feather, 0, width, height))
        if edge - feather > 0:
            mask.paste(255, (0, 0, edge - feather, height))
        wiped = Image.composite(current, previous, mask)
        return wiped.convert("RGB")
    # speed_ramp: single-pass crisp optical push bridging the shot transition.
    pulse = math.sin(math.pi * t)
    out = _cover(Image.blend(previous, current, t), 1.0 + .06 * pulse)
    if pulse > 0.35:
        out = ImageEnhance.Contrast(out).enhance(1.0 + 0.06 * pulse)
    return out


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

    def report_progress(completed: int) -> None:
        if completed == 1 or completed == total or completed % 8 == 0:
            print(f"EDIT_FRAME {completed}/{total}", flush=True)

    for stale in target_dir.glob("*.tmp.png"):
        try:
            stale.unlink()
        except OSError:
            pass
    for existing in target_dir.glob("frame_*.png"):
        suffix_num = existing.stem.removeprefix("frame_")
        if suffix_num.isdigit() and int(suffix_num) >= total:
            try:
                existing.unlink()
            except OSError:
                pass

    transition_indices: list[int] = []
    copy_indices: list[int] = []
    for frame in range(total):
        source = _frame_path(source_dir, freeze_map.get(frame, frame))
        if not source.is_file():
            raise FileNotFoundError(source)
        if frame in transition_frames:
            transition_indices.append(frame)
        else:
            copy_indices.append(frame)

    for frame in copy_indices:
        target = _frame_path(target_dir, frame)
        source = _frame_path(source_dir, freeze_map.get(frame, frame))
        if target.exists() or target.is_symlink():
            target.unlink()
        try:
            os.link(source, target)
        except OSError:
            shutil.copy2(source, target)

    def _render_transition(frame: int) -> None:
        target = _frame_path(target_dir, frame)
        spec, local, duration = transition_frames[frame]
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
            tmp_target = target.with_name(f"{target.stem}.{os.getpid()}.{threading.get_ident()}.tmp.png")
            try:
                result.save(tmp_target, format="PNG", compress_level=1)
                os.replace(tmp_target, target)
            finally:
                if tmp_target.is_file():
                    try:
                        tmp_target.unlink()
                    except OSError:
                        pass

    completed = len(copy_indices)
    if completed > 0:
        report_progress(1)
        if completed != 1 and (completed == total or completed >= 8):
            report_progress(completed)
    if transition_indices:
        workers = min(8, os.cpu_count() or 4, len(transition_indices))
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            for _ in pool.map(_render_transition, transition_indices):
                completed += 1
                report_progress(completed)
    report = {"status": "PASS", "transitions": plans, "freeze_frames": len(freeze_map),
              "source_sequence": str(source_dir), "edited_sequence": str(target_dir)}
    (target_dir / "editorial_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report

