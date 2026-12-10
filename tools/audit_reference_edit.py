"""Audit a compiled reference edit plan and its encoded MP4 evidence."""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageStat


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SAFE_BOUNDS = (.10, .15, .90, .80)
MAX_INACTIVITY_SECONDS = 2.5


def compile_timeline_plan(timeline: dict[str, Any]) -> dict[str, Any]:
    """Compile an episode timeline into the same plan audited with its MP4."""
    from engine.director_animation_compiler import compile_reference_edit_plan

    overlays = {
        str(shot["id"]): copy.deepcopy(list(shot.get("overlays") or []))
        for shot in timeline.get("shots") or []
    }
    map_layer = dict(timeline.get("scene", {}).get("map_layer") or {})
    return compile_reference_edit_plan(timeline, overlays, map_layer)


def audit_plan(plan: dict[str, Any]) -> dict[str, Any]:
    if plan.get("schema") != "vebay.reference-edit-plan.v1":
        raise ValueError("reference edit plan schema missing or unsupported")
    issues: list[str] = []
    checks: list[dict[str, Any]] = []
    for shot in plan.get("shots") or []:
        shot_id = str(shot.get("id") or "UNKNOWN")
        allowed = list(shot.get("allowed_interval_seconds") or [0, MAX_INACTIVITY_SECONDS])
        allowed_max = float(allowed[1])
        gap = float(shot.get("max_event_gap_seconds") or 0)
        shot_issues: list[str] = []
        if gap > allowed_max + 1e-6:
            shot_issues.append("visual_event_gap")
        if gap > MAX_INACTIVITY_SECONDS + 1e-6:
            shot_issues.append("principal_picture_inactivity")
        if shot.get("status") == "FAIL":
            shot_issues.extend(str(value) for value in shot.get("violations") or [])

        for item in shot.get("layout") or []:
            bounds = item.get("bounds")
            if not isinstance(bounds, list) or len(bounds) != 4:
                shot_issues.append(f"layout_bounds_missing:{item.get('type', 'unknown')}")
                continue
            left, top, right, bottom = map(float, bounds)
            if (left < SAFE_BOUNDS[0] - 1e-6 or top < SAFE_BOUNDS[1] - 1e-6
                    or right > SAFE_BOUNDS[2] + 1e-6 or bottom > SAFE_BOUNDS[3] + 1e-6
                    or left >= right or top >= bottom):
                shot_issues.append(f"unsafe_layout:{item.get('type', 'unknown')}")

        for event in shot.get("events") or []:
            if event.get("type") != "route_reveal":
                continue
            payload = dict(event.get("payload") or {})
            if not str(payload.get("type") or "").strip():
                shot_issues.append("route_missing_semantic_type")
            if not str(payload.get("start_label") or "").strip() or not str(
                    payload.get("end_label") or "").strip():
                shot_issues.append("route_missing_endpoints")

        shot_issues = list(dict.fromkeys(shot_issues))
        issues.extend(f"{shot_id}:{value}" for value in shot_issues)
        checks.append({"shot_id": shot_id, "max_event_gap_seconds": gap,
                       "allowed_max_seconds": allowed_max,
                       "status": "PASS" if not shot_issues else "FAIL",
                       "issues": shot_issues})
    return {"status": "PASS" if not issues else "FAIL", "issues": issues,
            "shot_checks": checks}


def _rate(value: str) -> float:
    numerator, denominator = value.split("/", 1)
    return float(numerator) / max(float(denominator), 1e-9)


def probe_video(path: Path) -> dict[str, Any]:
    command = ["ffprobe", "-v", "error", "-show_entries",
               "format=duration:stream=codec_type,width,height,avg_frame_rate,sample_rate,channels",
               "-of", "json", str(path)]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    payload = json.loads(result.stdout)
    video = next(stream for stream in payload["streams"] if stream["codec_type"] == "video")
    audio = next((stream for stream in payload["streams"] if stream["codec_type"] == "audio"), None)
    return {"duration_seconds": float(payload["format"]["duration"]),
            "width": int(video["width"]), "height": int(video["height"]),
            "fps": _rate(video["avg_frame_rate"]),
            "audio_sample_rate": int(audio["sample_rate"]) if audio else None,
            "audio_channels": int(audio["channels"]) if audio else None}


def sample_frames(video: Path, target: Path, interval_seconds: float = .5) -> list[Path]:
    target.mkdir(parents=True, exist_ok=True)
    for stale in target.glob("frame_*.png"):
        stale.unlink()
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video),
               "-vf", f"fps=1/{interval_seconds}", str(target / "frame_%04d.png")]
    subprocess.run(command, check=True)
    return sorted(target.glob("frame_*.png"))


def audit_frames(frames: list[Path], interval_seconds: float = .5) -> dict[str, Any]:
    if len(frames) < 2:
        return {"status": "FAIL", "issues": ["insufficient_sampled_frames"], "frame_count": len(frames)}
    issues: list[str] = []
    images = [Image.open(path).convert("L").resize((180, 320), Image.Resampling.BILINEAR)
              for path in frames]
    black_frames = []
    contrast = []
    change = []
    for index, image in enumerate(images):
        stats = ImageStat.Stat(image)
        contrast.append(float(stats.stddev[0]))
        if float(stats.mean[0]) < 4.0 and float(stats.stddev[0]) < 3.0:
            black_frames.append(index)
        if index:
            difference = ImageChops.difference(images[index - 1], image)
            change.append(float(ImageStat.Stat(difference).mean[0]))
    if black_frames:
        issues.append("black_frames")
    if min(contrast) < 5.0:
        issues.append("low_contrast_frame")
    unchanged_limit = max(1, math.ceil(MAX_INACTIVITY_SECONDS / interval_seconds))
    run = 0
    longest = 0
    for score in change:
        run = run + 1 if score < .35 else 0
        longest = max(longest, run)
    if longest >= unchanged_limit:
        issues.append("encoded_visual_inactivity")
    return {"status": "PASS" if not issues else "FAIL", "issues": issues,
            "frame_count": len(frames), "black_frame_indices": black_frames,
            "minimum_luma_stddev": round(min(contrast), 3),
            "mean_frame_change": round(statistics.fmean(change), 3),
            "longest_unchanged_seconds": round(longest * interval_seconds, 3)}


def audit_audio(video: Path) -> dict[str, Any]:
    command = ["ffmpeg", "-hide_banner", "-i", str(video), "-af",
               "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "NUL"]
    result = subprocess.run(command, capture_output=True, text=True)
    text = result.stderr
    def value(name: str) -> float | None:
        match = re.search(rf'"{name}"\s*:\s*"([^\"]+)"', text)
        return float(match.group(1)) if match else None
    integrated, true_peak, lra = value("input_i"), value("input_tp"), value("input_lra")
    issues = []
    if integrated is None or true_peak is None:
        issues.append("audio_measurement_unavailable")
    else:
        if not -15.0 <= integrated <= -13.0:
            issues.append("integrated_loudness_out_of_range")
        if true_peak > -1.0:
            issues.append("true_peak_above_minus_1_dbtp")
    return {"status": "PASS" if not issues else "FAIL", "issues": issues,
            "integrated_lufs": integrated, "true_peak_dbtp": true_peak, "lra": lra}


def audit_encoded_video(video: Path, plan: dict[str, Any], frames_dir: Path,
                        *, expected_width: int, expected_height: int,
                        expected_fps: float) -> dict[str, Any]:
    media = probe_video(video)
    media_issues = []
    if media["width"] != expected_width or media["height"] != expected_height:
        media_issues.append("delivery_resolution_mismatch")
    if abs(media["fps"] - expected_fps) > .01:
        media_issues.append("delivery_fps_mismatch")
    sampled = sample_frames(video, frames_dir, .5)
    report = {"schema": "vebay.reference-edit-audit.v1",
              "plan": audit_plan(plan), "media": {**media, "issues": media_issues,
                                                     "status": "PASS" if not media_issues else "FAIL"},
              "frames": audit_frames(sampled, .5), "audio": audit_audio(video)}
    report["status"] = "PASS" if all(
        report[key]["status"] == "PASS" for key in ("plan", "media", "frames", "audio")
    ) else "FAIL"
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("plan", type=Path, nargs="?")
    parser.add_argument("--timeline", type=Path)
    parser.add_argument("--plan-output", type=Path)
    parser.add_argument("--frames-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--fps", type=float, default=60.0)
    args = parser.parse_args()
    if bool(args.plan) == bool(args.timeline):
        parser.error("provide exactly one of plan or --timeline")
    plan = (json.loads(args.plan.read_text(encoding="utf-8")) if args.plan
            else compile_timeline_plan(json.loads(args.timeline.read_text(encoding="utf-8"))))
    if args.plan_output:
        args.plan_output.parent.mkdir(parents=True, exist_ok=True)
        args.plan_output.write_text(
            json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    report = audit_encoded_video(args.video, plan,
                                 args.frames_dir, expected_width=args.width,
                                 expected_height=args.height, expected_fps=args.fps)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": report["status"], "output": str(args.output)}, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
