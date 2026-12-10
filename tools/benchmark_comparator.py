"""Benchmark comparator & 100-point rubric scorer for rendered Shorts MP4s."""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageStat
from scipy import signal


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _srgb_to_linear(channel: np.ndarray) -> np.ndarray:
    c = channel.astype(np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def wcag_contrast_from_rgb_array(rgb: np.ndarray) -> float:
    """Measure local WCAG 2.1 contrast ratio for both light-on-dark and dark-on-light cards."""
    if rgb.size == 0:
        return 0.0
    r = _srgb_to_linear(rgb[..., 0])
    g = _srgb_to_linear(rgb[..., 1])
    b = _srgb_to_linear(rgb[..., 2])
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    dark_plate_ratio = (float(np.percentile(lum, 97.5)) + 0.05) / (float(np.percentile(lum, 15.0)) + 0.05)
    bright_plate_ratio = (float(np.percentile(lum, 85.0)) + 0.05) / (float(np.percentile(lum, 2.5)) + 0.05)
    return max(dark_plate_ratio, bright_plate_ratio)


def sample_frames_at_interval(video: Path, target: Path, interval: float = 0.25) -> list[Path]:
    target.mkdir(parents=True, exist_ok=True)
    for stale in target.glob("frame_*.png"):
        stale.unlink()
    fps_expr = f"fps={1.0 / interval:.6g}"
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video), "-vf", fps_expr, str(target / "frame_%04d.png"),
    ]
    subprocess.run(cmd, check=True)
    return sorted(target.glob("frame_*.png"))


def build_contact_sheet(frames: list[Path], output: Path, interval: float = 0.25,
                        cols: int = 8) -> Path:
    if not frames:
        raise ValueError("no frames to build contact sheet")
    rows = math.ceil(len(frames) / cols)
    tw, th = 216, 384
    sheet = Image.new("RGB", (cols * tw, rows * th), (8, 12, 18))
    draw = ImageDraw.Draw(sheet)
    for idx, frame_path in enumerate(frames):
        with Image.open(frame_path) as img:
            thumb = img.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x = (idx % cols) * tw
        y = (idx // cols) * th
        sheet.paste(thumb, (x, y))
        draw.rectangle((x + 4, y + 4, x + 128, y + 22), fill=(4, 9, 15))
        draw.text((x + 8, y + 7), f"{idx * interval:05.2f}s", fill=(255, 218, 82))
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    return output


def _probe_media(video: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries",
        "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,avg_frame_rate,bit_rate,sample_rate,channels,nb_frames",
        "-of", "json", str(video),
    ]
    res = subprocess.run(cmd, check=True, capture_output=True, text=True)
    payload = json.loads(res.stdout)
    video_s = next(s for s in payload["streams"] if s["codec_type"] == "video")
    audio_s = next((s for s in payload["streams"] if s["codec_type"] == "audio"), None)
    num, den = video_s["avg_frame_rate"].split("/", 1)
    fps = float(num) / max(float(den), 1e-9)
    v_bitrate = int(video_s.get("bit_rate") or payload["format"].get("bit_rate") or 0)
    return {
        "duration_seconds": float(payload["format"]["duration"]),
        "size_bytes": int(payload["format"]["size"]),
        "width": int(video_s["width"]),
        "height": int(video_s["height"]),
        "fps": fps,
        "video_bitrate_mbps": round(v_bitrate / 1_000_000.0, 3),
        "audio_sample_rate": int(audio_s["sample_rate"]) if audio_s else None,
        "audio_channels": int(audio_s["channels"]) if audio_s else None,
    }


def _decode_audio_mono(video: Path, sample_rate: int = 48000) -> np.ndarray:
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-i", str(video), "-ac", "1", "-ar", str(sample_rate),
        "-f", "f32le", "pipe:1",
    ]
    res = subprocess.run(cmd, check=True, capture_output=True)
    return np.frombuffer(res.stdout, dtype=np.float32)


def _measure_loudness(video: Path) -> dict[str, float | None]:
    null = "NUL" if os.name == "nt" else "/dev/null"
    cmd = [
        "ffmpeg", "-hide_banner", "-i", str(video), "-af",
        "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", null,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    def _val(key: str) -> float | None:
        m = re.search(rf'"{key}"\s*:\s*"([^\"]+)"', res.stderr)
        return float(m.group(1)) if m else None
    return {
        "integrated_lufs": _val("input_i"),
        "true_peak_dbtp": _val("input_tp"),
        "lra": _val("input_lra"),
    }


def analyze_av_sync(audio: np.ndarray, event_times: list[float], *,
                    sample_rate: int = 48000, window_sec: float = 0.15) -> dict[str, Any]:
    """Check whether each authored event_start has a measurable audio transient nearby."""
    if not event_times:
        return {"event_count": 0, "matched_count": 0, "sync_hit_rate": 0.0, "events": []}
    if audio.size == 0:
        return {"event_count": len(event_times), "matched_count": 0, "sync_hit_rate": 0.0, "events": []}
    sos = signal.butter(3, 800.0 / (sample_rate * 0.5), btype="highpass", output="sos")
    hp = signal.sosfilt(sos, audio.astype(np.float64))
    hop = int(sample_rate * 0.025)
    n_hops = max(1, len(audio) // hop)
    rms_env = np.array([
        float(np.sqrt(np.mean(audio[i * hop:(i + 1) * hop] ** 2)))
        for i in range(n_hops)
    ])
    hp_env = np.array([
        float(np.sqrt(np.mean(hp[i * hop:(i + 1) * hop] ** 2)))
        for i in range(n_hops)
    ])
    rms_floor = max(1e-5, float(np.percentile(rms_env, 20)))
    hp_floor = max(1e-5, float(np.percentile(hp_env, 20)))
    matches = []
    hits = 0
    for t in event_times:
        i0 = max(0, int((t - window_sec) / 0.025))
        i1 = min(n_hops, int((t + window_sec) / 0.025) + 1)
        if i1 <= i0:
            i0 = max(0, min(n_hops - 1, int(t / 0.025)))
            i1 = min(n_hops, i0 + 1)
        rms_peak = float(np.max(rms_env[i0:i1]))
        hp_peak = float(np.max(hp_env[i0:i1]))
        matched = (rms_peak >= rms_floor * 1.45) or (hp_peak >= hp_floor * 1.45)
        if matched:
            hits += 1
        matches.append({
            "at_seconds": round(float(t), 3),
            "rms_ratio": round(rms_peak / rms_floor, 2),
            "hp_ratio": round(hp_peak / hp_floor, 2),
            "matched": bool(matched),
        })
    return {
        "event_count": len(event_times),
        "matched_count": hits,
        "sync_hit_rate": round(hits / len(event_times), 3),
        "events": matches,
    }


def _boxes_overlap(a: list[float], b: list[float], eps: float = 0.002) -> bool:
    return (min(a[2], b[2]) - max(a[0], b[0]) > eps) and (min(a[3], b[3]) - max(a[1], b[1]) > eps)


def compare_benchmark(video: Path, plan: dict[str, Any], preset: dict[str, Any],
                      rubric: dict[str, Any], frames_dir: Path,
                      contact_sheet: Path | None = None,
                      *, cleanup_frames: bool = True,
                      timeline: dict[str, Any] | None = None,
                      episode_folder: Path | None = None) -> dict[str, Any]:
    """Evaluate a rendered MP4 against a preset and 100-point benchmark rubric."""
    interval = float(rubric.get("sample_interval_seconds", 0.25))
    safe_bounds = tuple(float(v) for v in rubric.get("safe_bounds", [0.10, 0.15, 0.90, 0.80]))
    frames = sample_frames_at_interval(video, frames_dir, interval)
    if contact_sheet is not None:
        build_contact_sheet(frames, contact_sheet, interval)

    media = _probe_media(video)
    loudness = _measure_loudness(video)
    audio_samples = _decode_audio_mono(video, 48000)

    # Frame analysis on 0.25s sampled frames.
    gray = [Image.open(p).convert("L").resize((180, 320), Image.Resampling.BILINEAR) for p in frames]
    black_indices: list[int] = []
    changes: list[float] = []
    for idx, img in enumerate(gray):
        st = ImageStat.Stat(img)
        if float(st.mean[0]) < 4.0 and float(st.stddev[0]) < 3.0:
            black_indices.append(idx)
        if idx > 0:
            diff = ImageChops.difference(gray[idx - 1], img)
            changes.append(float(ImageStat.Stat(diff).mean[0]))
    run = 0
    longest_run = 0
    for score in changes:
        run = run + 1 if score < 0.30 else 0
        longest_run = max(longest_run, run)
    longest_unchanged = round(longest_run * interval, 3)
    mean_change = round(statistics.fmean(changes), 3) if changes else 0.0
    active_fraction = round(sum(1 for c in changes if c >= 0.30) / max(1, len(changes)), 3)

    # 1. Visual Density & Pacing (20 pts)
    pacing_cfg = preset["pacing"]
    shots = list(plan.get("shots") or [])
    gap_ok = bool(shots) and all(
        float(s.get("max_event_gap_seconds", 99.0))
        <= float(pacing_cfg["hook_max_gap_seconds"] if s.get("phase") == "hook" else pacing_cfg["body_max_gap_seconds"]) + 1e-6
        for s in shots
    )
    inactivity_ok = longest_unchanged <= float(pacing_cfg["max_inactivity_seconds"]) + 1e-6
    no_black_ok = len(black_indices) == 0
    p1_checks = rubric["pillars"]["visual_density_and_pacing"]["checks"]
    p1_score = (
        (p1_checks["plan_event_gap_within_preset"] if gap_ok else 0)
        + (p1_checks["encoded_inactivity_within_preset"] if inactivity_ok else 0)
        + (p1_checks["zero_black_frames"] if no_black_ok else 0)
    )

    # 2. Motion Smoothness & Easing (20 pts)
    anim_cfg = dict(plan.get("animation") or {})
    layout_easings = [str(item.get("easing") or "") for s in shots for item in (s.get("layout") or [])]
    nonlinear_ok = (
        anim_cfg.get("allow_linear") is False
        and bool(anim_cfg.get("popup_easing"))
        and bool(anim_cfg.get("camera_easing"))
        and all(e.lower() != "linear" for e in layout_easings)
    )
    multi_shot_transitions = [s.get("transition_in") for s in shots[1:]]
    expected_trans = str(preset["transitions"]["default"])
    trans_ok = all(
        isinstance(t, dict) and str(t.get("kind") or "") not in {"", "hard_cut"}
        for t in multi_shot_transitions
    ) if multi_shot_transitions else True
    smooth_motion_ok = mean_change >= 1.2 and active_fraction >= 0.55
    p2_checks = rubric["pillars"]["motion_smoothness_and_easing"]["checks"]
    p2_score = (
        (p2_checks["nonlinear_easing_declared"] if nonlinear_ok else 0)
        + (p2_checks["non_hard_cut_transition"] if trans_ok else 0)
        + (p2_checks["smooth_encoded_motion"] if smooth_motion_ok else 0)
    )

    # 3. AV Sync & SFX (20 pts)
    sfx_events = list(plan.get("sfx_events") or [])
    if sfx_events:
        event_times = [float(item["at_seconds"]) for item in sfx_events]
    else:
        event_times = [
            float(ev["at_seconds"]) for s in shots for ev in (s.get("events") or [])
            if not str(ev.get("source") or "").endswith(":exit")
        ]
    av_cfg = rubric["pillars"]["av_sync_and_sfx"]
    sync_report = analyze_av_sync(audio_samples, event_times,
                                  window_sec=float(av_cfg.get("sync_window_seconds", 0.15)))
    sync_ok = sync_report["event_count"] > 0 and sync_report["sync_hit_rate"] >= float(av_cfg.get("min_sync_hit_rate", 0.85))
    l_min, l_max = av_cfg.get("lufs_range", [-15.0, -13.0])
    lufs = loudness.get("integrated_lufs")
    tp = loudness.get("true_peak_dbtp")
    lufs_ok = lufs is not None and (l_min <= lufs <= l_max)
    tp_ok = tp is not None and (tp <= float(av_cfg.get("true_peak_max_dbtp", -1.0)))
    ch_val = media.get("audio_channels")
    media_channels_ok = (ch_val is not None) and (int(ch_val) == 2)
    p3_checks = av_cfg["checks"]
    p3_score = (
        (p3_checks["event_transient_sync"] if sync_ok else 0)
        + (p3_checks["loudness_within_range"] if (lufs_ok and media_channels_ok) else 0)
        + (p3_checks["true_peak_compliant"] if tp_ok else 0)
    )

    # 4. Visual Contrast & Safe-Zone (20 pts)
    safe_issues: list[str] = []
    overlap_issues: list[str] = []
    contrast_samples: list[dict[str, Any]] = []
    min_contrast = float(rubric["pillars"]["visual_contrast_and_safe_zone"].get("min_wcag_contrast", 4.5))
    rgb_cache: dict[int, np.ndarray] = {}
    for s in shots:
        s_start = float(s.get("start_seconds", 0.0))
        s_end = float(s.get("end_seconds", s_start + 5.0))
        items = list(s.get("layout") or [])
        for idx, item in enumerate(items):
            b = item.get("bounds")
            if not isinstance(b, list) or len(b) != 4:
                safe_issues.append(f"{s['id']}:{item.get('type')}:missing_bounds")
                continue
            if (b[0] < safe_bounds[0] - 1e-4 or b[1] < safe_bounds[1] - 1e-4
                    or b[2] > safe_bounds[2] + 1e-4 or b[3] > safe_bounds[3] + 1e-4):
                safe_issues.append(f"{s['id']}:{item.get('type')}:{b}")
            # Overlap check against later items active concurrently.
            i_start = float(item.get("start_seconds", s_start))
            i_end = float(item.get("end_seconds", s_end))
            for other in items[idx + 1:]:
                ob = other.get("bounds")
                if not isinstance(ob, list) or len(ob) != 4:
                    continue
                o_start = float(other.get("start_seconds", s_start))
                o_end = float(other.get("end_seconds", s_end))
                if min(i_end, o_end) - max(i_start, o_start) > 0.08:
                    if _boxes_overlap(b, ob):
                        overlap_issues.append(f"{s['id']}:{item.get('type')}<->{other.get('type')}")
            # WCAG contrast check at midpoint of active window on real decoded frame.
            mid_t = 0.5 * (i_start + i_end)
            f_idx = min(len(frames) - 1, max(0, round(mid_t / interval)))
            if f_idx not in rgb_cache:
                with Image.open(frames[f_idx]) as im:
                    rgb_cache[f_idx] = np.asarray(im.convert("RGB"))
            arr = rgb_cache[f_idx]
            h, w, _ = arr.shape
            x0, y0 = max(0, int(b[0] * w)), max(0, int(b[1] * h))
            x1, y1 = min(w, int(b[2] * w)), min(h, int(b[3] * h))
            ratio = wcag_contrast_from_rgb_array(arr[y0:y1, x0:x1])
            contrast_samples.append({
                "shot_id": s["id"], "type": item.get("type"),
                "at_seconds": round(f_idx * interval, 2),
                "wcag_contrast": round(ratio, 2),
            })

    safe_ok = not safe_issues
    overlap_ok = not overlap_issues
    contrast_ok = bool(contrast_samples) and all(c["wcag_contrast"] >= min_contrast for c in contrast_samples)
    p4_checks = rubric["pillars"]["visual_contrast_and_safe_zone"]["checks"]
    p4_score = (
        (p4_checks["safe_zone_bounds"] if safe_ok else 0)
        + (p4_checks["zero_element_overlap"] if overlap_ok else 0)
        + (p4_checks["wcag_contrast_pass"] if contrast_ok else 0)
    )

    # 5. Delivery & Style Fidelity (20 pts)
    d_cfg = rubric["pillars"]["delivery_and_style_fidelity"]
    delivery_ok = (
        media["width"] == int(d_cfg["expected_width"])
        and media["height"] == int(d_cfg["expected_height"])
        and abs(media["fps"] - float(d_cfg["expected_fps"])) <= 0.05
        and media["video_bitrate_mbps"] >= float(d_cfg["min_bitrate_mbps"])
        and media["audio_sample_rate"] == 48000
    )
    rendered_types = {str(item.get("type")) for s in shots for item in (s.get("layout") or [])}
    required_types = set((preset.get("overlay_profile") or {}).get("required_types") or [])
    map_vis = dict(plan.get("map_visuals") or {})
    typo_cfg = dict(plan.get("typography") or {})
    allowed_trans = {
        str(k) for k in (preset["transitions"].get("transition_cycle") or [expected_trans]) if str(k).strip()
    } or {expected_trans}
    trans_match = all(
        isinstance(t, dict) and str(t.get("kind") or "") in allowed_trans
        for t in multi_shot_transitions
    ) if multi_shot_transitions else True
    style_ok = (
        str(plan.get("profile")) == str(preset.get("name"))
        and required_types <= rendered_types
        and float(map_vis.get("relief_contrast", 1.0)) > 1.0
        and float(map_vis.get("shadow_vignette", 0.0)) > 0.0
        and bool(typo_cfg.get("drop_shadow"))
        and int(typo_cfg.get("stroke_width_px", 0)) >= 3
        and trans_match
    )
    p5_checks = d_cfg["checks"]
    p5_score = (
        (p5_checks["delivery_media_specs"] if delivery_ok else 0)
        + (p5_checks["preset_style_elements"] if style_ok else 0)
    )

    from engine.art_direction_v19 import evaluate_artistic_and_semantic_qa

    ep_dir = episode_folder
    if ep_dir is None:
        for cand in (video.parent, video.parent.parent, frames_dir.parent.parent.parent):
            if (cand / "episode_timeline.json").is_file() or (cand / "reports" / "audio_stems_report.json").is_file():
                ep_dir = cand
                break
        else:
            ep_dir = video.parent

    tl = timeline
    if tl is None:
        tl_file = ep_dir / "episode_timeline.json"
        if tl_file.is_file():
            try:
                tl = json.loads(tl_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                tl = {}
        else:
            tl = {}

    is_v23_mode = (
        bool(preset.get("enable_v23"))
        or str((tl or {}).get("editorial_mode") or "") == "v23_story_performance"
        or str(((preset.get("overlay_profile") or {}).get("editorial_mode") or "")) == "v23_story_performance"
    )
    media_m = {
        "audio_channels": media.get("audio_channels"),
        "lufs_ok": lufs_ok,
        "integrated_lufs": lufs,
        "true_peak_ok": tp_ok,
        "true_peak_dbtp": tp,
        "preview_mode": bool(media.get("width", 0) < 1080 or media.get("fps", 0) < 55),
    }
    story_review: dict[str, Any] | None = None
    hook_strip_rel: str | None = None
    if is_v23_mode:
        from engine.v23.engagement_qa import build_hook_contact_strip, evaluate_v23_engagement_qa

        if contact_sheet is not None:
            hook_strip_path = contact_sheet.parent / "hook_contact_strip.png"
            build_hook_contact_strip(video, hook_strip_path)
            hook_strip_rel = (
                hook_strip_path.resolve().relative_to(ROOT).as_posix()
                if hook_strip_path.resolve().is_relative_to(ROOT)
                else hook_strip_path.as_posix()
            )
        story_review = evaluate_v23_engagement_qa(
            tl, plan, ep_dir, preset,
            frames=frames, sample_interval_s=interval, video=video, media_metrics=media_m,
        )
        artistic_review = story_review.pop("editorial_semantic_quality")
    else:
        artistic_review = evaluate_artistic_and_semantic_qa(
            tl, plan, ep_dir, preset, media_metrics=media_m,
        )
    total_score = float(p1_score + p2_score + p3_score + p4_score + p5_score)
    preview_mode = bool(media.get("width", 0) < 1080 or media.get("fps", 0) < 55)
    tech_status = "PASS" if total_score >= float(rubric.get("pass_score", 100)) else "FAIL"
    art_ok = (artistic_review is None) or (artistic_review.get("artistic_status") == "PASS")
    story_ok = (story_review is None) or (story_review.get("status") == "PASS")
    pub_status = None if artistic_review is None else artistic_review.get("publication_status")
    if is_v23_mode:
        if tech_status == "PASS" and art_ok and story_ok and story_review and story_review.get("human_visual_review") == "APPROVED" and pub_status == "APPROVED":
            final_status = "PASS"
        elif tech_status == "PASS" and art_ok and story_ok:
            final_status = "PENDING_HUMAN_REVIEW"
        else:
            final_status = "FAIL"
    else:
        if tech_status == "PASS" and art_ok and pub_status in {None, "APPROVED"}:
            final_status = "PASS"
        elif tech_status == "PASS" and art_ok and pub_status == "PENDING_LISTENING_REVIEW":
            final_status = "PENDING_LISTENING_REVIEW"
        else:
            final_status = "FAIL"
    video_resolved = video.resolve()
    video_rel = (
        video_resolved.relative_to(ROOT).as_posix()
        if video_resolved.is_relative_to(ROOT)
        else video.as_posix()
    )
    report = {
        "schema": "vebay.benchmark-report.v1",
        "preset": preset.get("name"),
        "video": video_rel,
        "total_score": total_score,
        "max_score": float(rubric.get("total_points", 100)),
        "status": final_status,
        "technical_compliance": {
            "score": total_score,
            "max_score": float(rubric.get("total_points", 100)),
            "status": tech_status,
            "preview_mode": preview_mode,
            "preview_pillars_ok": bool(
                preview_mode
                and p1_score == 20
                and p2_score == 20
                and p3_score == 20
                and p4_score == 20
                and style_ok
                and media_channels_ok
            ),
        },
        "artistic_semantic_review": artistic_review,
        "editorial_semantic_quality": artistic_review,
        **({"story_performance_quality": story_review} if story_review is not None else {}),
        **({"hook_contact_strip": hook_strip_rel} if hook_strip_rel else {}),
        "pillars": {
            "visual_density_and_pacing": {
                "score": p1_score,
                "max": 20,
                "gap_ok": gap_ok,
                "inactivity_ok": inactivity_ok,
                "no_black_ok": no_black_ok,
                "max_shot_gaps": [s.get("max_event_gap_seconds") for s in shots],
                "longest_unchanged_seconds": longest_unchanged,
            },
            "motion_smoothness_and_easing": {
                "score": p2_score,
                "max": 20,
                "nonlinear_ok": nonlinear_ok,
                "transition_ok": trans_ok,
                "smooth_motion_ok": smooth_motion_ok,
                "mean_frame_change": mean_change,
                "active_fraction": active_fraction,
            },
            "av_sync_and_sfx": {
                "score": p3_score,
                "max": 20,
                "sync_ok": sync_ok,
                "lufs_ok": lufs_ok,
                "true_peak_ok": tp_ok,
                "loudness": loudness,
                "sync": sync_report,
            },
            "visual_contrast_and_safe_zone": {
                "score": p4_score,
                "max": 20,
                "safe_ok": safe_ok,
                "overlap_ok": overlap_ok,
                "contrast_ok": contrast_ok,
                "safe_issues": safe_issues,
                "overlap_issues": overlap_issues,
                "min_measured_contrast": round(min((c["wcag_contrast"] for c in contrast_samples), default=0.0), 2),
                "contrast_samples": contrast_samples,
            },
            "delivery_and_style_fidelity": {
                "score": p5_score,
                "max": 20,
                "delivery_ok": delivery_ok,
                "style_ok": style_ok,
                "media": media,
                "rendered_types": sorted(rendered_types),
                "missing_required_types": sorted(required_types - rendered_types),
            },
        },
    }
    if cleanup_frames and frames_dir.is_dir():
        import shutil as _shutil
        _shutil.rmtree(frames_dir, ignore_errors=True)
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--preset", type=Path, required=True)
    parser.add_argument("--rubric", type=Path, default=ROOT / "benchmark_rubric.json")
    parser.add_argument("--frames-dir", type=Path, required=True)
    parser.add_argument("--contact-sheet", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeline", type=Path)
    parser.add_argument("--episode-folder", type=Path)
    args = parser.parse_args()

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    preset = json.loads(args.preset.read_text(encoding="utf-8"))
    rubric = json.loads(args.rubric.read_text(encoding="utf-8"))
    timeline_data = json.loads(args.timeline.read_text(encoding="utf-8")) if args.timeline and args.timeline.is_file() else None
    report = compare_benchmark(
        args.video, plan, preset, rubric, args.frames_dir, args.contact_sheet,
        timeline=timeline_data, episode_folder=args.episode_folder,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    art = report.get("artistic_semantic_review") or {}
    print(json.dumps({
        "preset": report["preset"],
        "status": report["status"],
        "total_score": report["total_score"],
        "artistic_status": art.get("artistic_status"),
        "publication_status": art.get("publication_status"),
        "output": str(args.output),
    }, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
