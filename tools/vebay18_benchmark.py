"""Independent Section 24 100-point Artistic & Technical QA evaluator for VEBAY 18.0."""
from __future__ import annotations

import argparse
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageStat, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.benchmark_comparator import (
    _decode_audio_mono,
    _measure_loudness,
    _probe_media,
    analyze_av_sync,
    build_contact_sheet,
    sample_frames_at_interval,
    wcag_contrast_from_rgb_array,
)


def check_documentary_photo_assets(folder: Path, timeline: dict[str, Any]) -> bool:
    """Validate path confinement, image readability/resolution, and credit+license provenance."""
    assets_required = [
        o for s in timeline.get("shots") or [] for o in s.get("overlays") or []
        if o.get("type") in {"documentary_photo_callout", "reference_photo"}
    ]
    episode_root = folder.resolve()
    invalid_tokens = {"", "unknown", "n/a", "none"}
    for o in assets_required:
        rel = str(o.get("path") or "").strip()
        p = (folder / rel).resolve() if rel else None
        if not rel or p is None or not p.is_relative_to(episode_root) or not p.is_file():
            return False
        try:
            with Image.open(p) as im:
                if min(im.size) < 480 or max(im.size) < 720:
                    return False
        except (UnidentifiedImageError, OSError):
            return False
        credit = str(o.get("credit") or "").strip()
        license_val = str(o.get("license") or "").strip()
        if credit.casefold() in invalid_tokens or license_val.casefold() in invalid_tokens:
            return False
    return True


def audit_camera_continuity(folder: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    """Verify continuous geographic camera transitions and absence of globe resets."""
    browser_path = folder / "reports" / "cinematic_earth_browser.json"
    trace = []
    if browser_path.is_file():
        trace = json.loads(browser_path.read_text(encoding="utf-8")).get("camera_trace") or []

    shots = list(timeline.get("shots") or [])
    map_shots = (timeline.get("scene", {}).get("map_layer") or {}).get("shots") or {}
    defects: list[dict[str, Any]] = []
    # 1. Config-level projection check: after SHOT_01, never reset back to a distant globe.
    for idx, shot in enumerate(shots[1:], start=1):
        sid = str(shot["id"])
        cam = dict(map_shots.get(sid) or {})
        proj = str(cam.get("projection") or "").lower()
        if proj == "globe" and float(cam.get("range_start") or 0) > 12_000_000:
            defects.append({
                "timestamp": round(shot["start_frame"] / max(1, timeline["fps"]), 2),
                "frame": int(shot["start_frame"]),
                "defect": f"Globe reset on {sid} (range_start={cam.get('range_start')})",
                "module": "engine/cinematic_earth_web/runtime.js",
                "severity": "P0",
                "fix": "Maintain regional camera continuity from prior shot endpoint",
            })

    # 2. Trace-level boundary jump check on consecutive rendered frames.
    sorted_trace = sorted((row for row in trace if "frame" in row), key=lambda r: int(r["frame"]))
    by_frame = {int(row["frame"]): row for row in sorted_trace}
    first_frame_by_shot: dict[str, int] = {}
    for row in sorted_trace:
        shot_name = row.get("shot")
        if shot_name and str(shot_name) not in first_frame_by_shot:
            first_frame_by_shot[str(shot_name)] = int(row["frame"])
    trace_total_frames = (max(by_frame.keys(), default=-1) + 1) if 0 in by_frame else 0
    timeline_total_frames = max((int(s.get("end_frame", 0)) for s in shots), default=0)
    fps_scale = (
        trace_total_frames / timeline_total_frames
        if timeline_total_frames > 0 and trace_total_frames > 0
        and abs((trace_total_frames / timeline_total_frames) - round((trace_total_frames / timeline_total_frames) * 2) / 2) < 0.03
        else 1.0
    )
    trace_fps = max(1.0, float(timeline.get("fps", 60)) * fps_scale)
    for idx, shot in enumerate(shots[1:], start=1):
        b_frame = first_frame_by_shot.get(str(shot["id"]))
        if b_frame is None:
            b_frame = round(int(shot["start_frame"]) * fps_scale)
        prev = by_frame.get(b_frame - 1)
        curr = by_frame.get(b_frame)
        if prev and curr:
            dlon = abs(((float(curr["lon"]) - float(prev["lon"]) + 180.0) % 360.0) - 180.0)
            dlat = abs(float(curr["lat"]) - float(prev["lat"]))
            r_ratio = max(float(curr["range"]), 1.0) / max(float(prev["range"]), 1.0)
            if dlon > 12.0 or dlat > 12.0 or r_ratio > 2.2 or r_ratio < 0.45:
                defects.append({
                    "timestamp": round(b_frame / trace_fps, 2),
                    "frame": b_frame,
                    "defect": f"Camera discontinuity at {shot['id']} boundary (dlon={dlon:.1f}, dlat={dlat:.1f}, r_ratio={r_ratio:.2f})",
                    "module": "engine/cinematic_earth_web/runtime.js",
                    "severity": "P1",
                    "fix": "Align framing_start to prior shot framing_end or carry camera state",
                })

    report = {
        "schema": "vebay.camera-continuity.v1",
        "trace_frames": len(trace),
        "defects": defects,
        "status": "PASS" if not defects else "FAIL",
    }
    (folder / "reports" / "camera_continuity.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def evaluate_scenario(folder: Path, *, profile: str = "B",
                      video_path: Path | None = None) -> dict[str, Any]:
    """Score a scenario independently using real artifacts and frame/audio probes."""
    folder = folder.resolve()
    reports = folder / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    timeline = json.loads((folder / "episode_timeline.json").read_text(encoding="utf-8"))
    if not timeline.get("preset_config") and (folder / "episode_config.json").is_file():
        cfg = json.loads((folder / "episode_config.json").read_text(encoding="utf-8"))
        if cfg.get("preset_config"):
            timeline["preset_config"] = cfg["preset_config"]
    plan_path = reports / "reference_edit_plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path.is_file() else {"shots": []}
    geo_path = reports / "geographic_integrity.json"
    geo = json.loads(geo_path.read_text(encoding="utf-8")) if geo_path.is_file() else {"status": "MISSING"}
    stems_path = reports / "audio_stems_report.json"
    stems = json.loads(stems_path.read_text(encoding="utf-8")) if stems_path.is_file() else {}
    research_path = reports / "research_manifest.json"
    research = json.loads(research_path.read_text(encoding="utf-8")) if research_path.is_file() else {}

    cam_report = audit_camera_continuity(folder, timeline)
    defects: list[dict[str, Any]] = list(cam_report.get("defects") or [])

    if video_path is None:
        if profile == "D" and (folder / "renders" / "production_1080p60.mp4").is_file():
            video_path = folder / "renders" / "production_1080p60.mp4"
        elif profile == "C" and (folder / "renders" / "motion_720p60.mp4").is_file():
            video_path = folder / "renders" / "motion_720p60.mp4"
        elif (folder / "renders" / "animatic_540p30.mp4").is_file():
            video_path = folder / "renders" / "animatic_540p30.mp4"

    if profile == "A" or video_path is None or not video_path.is_file():
        sb_sheet = reports / "storyboard_contact_sheet.png"
        sb_ok = sb_sheet.is_file()
        qa_a = {
            "schema": "vebay.qa-report.v1",
            "episode_id": timeline.get("episode_id", folder.name),
            "profile": profile,
            "status": "STORYBOARD_READY" if sb_ok and geo.get("status") == "PASS" else "BLOCKED",
            "geographic_status": geo.get("status", "MISSING"),
            "audio_review_status": "AUDIO_LISTENING_PENDING",
            "total_score": None,
            "storyboard_contact_sheet": "reports/storyboard_contact_sheet.png" if sb_ok else None,
            "defects": defects,
        }
        for name in ("vebay18_qa_report.json", f"vebay18_qa_report_{profile}.json"):
            (reports / name).write_text(json.dumps(qa_a, ensure_ascii=False, indent=2), encoding="utf-8")
        return qa_a

    # Real MP4 measurements
    interval = 0.25
    frames_dir = folder / "renders" / f"qa_frames_{profile}"
    frames = sample_frames_at_interval(video_path, frames_dir, interval)
    sheet_path = reports / f"qa_contact_sheet_{profile}.png"
    build_contact_sheet(frames, sheet_path, interval)
    media = _probe_media(video_path)
    loudness = _measure_loudness(video_path)
    audio_samples = _decode_audio_mono(video_path, 48000)

    # 1. Frame quality & motion
    gray = [Image.open(p).convert("L").resize((180, 320), Image.Resampling.BILINEAR) for p in frames]
    black_frames = []
    changes = []
    for idx, img in enumerate(gray):
        st = ImageStat.Stat(img)
        if float(st.mean[0]) < 4.0 and float(st.stddev[0]) < 3.0:
            black_frames.append(idx)
        if idx > 0:
            changes.append(float(ImageStat.Stat(ImageChops.difference(gray[idx - 1], img)).mean[0]))
    if black_frames:
        defects.append({
            "timestamp": round(black_frames[0] * interval, 2),
            "frame": int(black_frames[0] * interval * media["fps"]),
            "defect": f"Black frames detected at indices {black_frames[:5]}",
            "module": "engine/production_pipeline.py",
            "severity": "P0",
            "fix": "Ensure Cesium base frames render non-black content",
        })
    run, longest = 0, 0
    for c in changes:
        run = run + 1 if c < 0.25 else 0
        longest = max(longest, run)
    longest_static = round(longest * interval, 2)
    mean_change = round(statistics.fmean(changes), 3) if changes else 0.0
    if longest_static > 2.5:
        defects.append({
            "timestamp": 0.0, "frame": 0,
            "defect": f"Encoded visual inactivity {longest_static}s > 2.5s",
            "module": "engine/overlay_engine.py",
            "severity": "P1",
            "fix": "Ensure meaningful visual motion or overlay progression within 2.5s",
        })

    # 2. Plan & Pacing
    shots = list(plan.get("shots") or [])
    max_gaps = [float(s.get("max_event_gap_seconds") or 0.0) for s in shots]
    pacing_ok = bool(shots) and all(g <= 2.6 for g in max_gaps)

    # 3. Audio & SFX Sync
    sfx_events = list((timeline.get("audio") or {}).get("sfx_events") or plan.get("sfx_events") or [])
    event_times = [float(e["at_seconds"]) for e in sfx_events] if sfx_events else [
        float(ev["at_seconds"]) for s in shots for ev in (s.get("events") or [])
    ]
    sync_rep = analyze_av_sync(audio_samples, event_times, window_sec=0.15)
    lufs = loudness.get("integrated_lufs")
    tp = loudness.get("true_peak_dbtp")
    lufs_ok = lufs is not None and (-15.5 <= lufs <= -12.5)
    tp_ok = tp is not None and tp <= -1.0
    if not lufs_ok or not tp_ok:
        defects.append({
            "timestamp": 0.0, "frame": 0,
            "defect": f"Audio loudness/peak out of target: LUFS={lufs}, TP={tp}",
            "module": "engine/production_pipeline.py",
            "severity": "P1",
            "fix": "Adjust loudnorm TP ceiling and limiter headroom",
        })
    (reports / "audio_sync.json").write_text(
        json.dumps({"loudness": loudness, "sync": sync_rep, "stems": stems}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 4. Safe zone, overlap, WCAG contrast
    safe_issues: list[str] = []
    overlap_issues: list[str] = []
    contrast_ratios: list[float] = []
    import numpy as np
    rgb_cache: dict[int, Any] = {}
    for s in shots:
        s0, s1 = float(s.get("start_seconds", 0.0)), float(s.get("end_seconds", 5.0))
        items = list(s.get("layout") or [])
        for idx, it in enumerate(items):
            b = it.get("bounds")
            if not b or len(b) != 4:
                continue
            if b[0] < 0.099 or b[1] < 0.149 or b[2] > 0.901 or b[3] > 0.801:
                safe_issues.append(f"{s['id']}:{it.get('type')}")
            i0, i1 = float(it.get("start_seconds", s0)), float(it.get("end_seconds", s1))
            for other in items[idx + 1:]:
                ob = other.get("bounds")
                if not ob or len(ob) != 4:
                    continue
                o0, o1 = float(other.get("start_seconds", s0)), float(other.get("end_seconds", s1))
                if min(i1, o1) - max(i0, o0) > 0.08:
                    if (min(b[2], ob[2]) - max(b[0], ob[0]) > 0.005) and (min(b[3], ob[3]) - max(b[1], ob[1]) > 0.005):
                        overlap_issues.append(f"{s['id']}:{it.get('type')}<->{other.get('type')}")
            mid_t = 0.5 * (i0 + i1)
            f_idx = min(len(frames) - 1, max(0, round(mid_t / interval)))
            if f_idx not in rgb_cache:
                with Image.open(frames[f_idx]) as im:
                    rgb_cache[f_idx] = np.asarray(im.convert("RGB"))
            arr = rgb_cache[f_idx]
            h, w, _ = arr.shape
            x0, y0 = max(0, int(b[0] * w)), max(0, int(b[1] * h))
            x1, y1 = min(w, int(b[2] * w)), min(h, int(b[3] * h))
            contrast_ratios.append(round(wcag_contrast_from_rgb_array(arr[y0:y1, x0:x1]), 2))

    if safe_issues or overlap_issues:
        defects.append({
            "timestamp": 0.0, "frame": 0,
            "defect": f"Layout issue safe={safe_issues} overlap={overlap_issues}",
            "module": "engine/overlay_engine.py",
            "severity": "P1",
            "fix": "Adjust non-overlapping safe-zone coordinates",
        })

    # 5. Asset provenance & entity check
    assets_ok = check_documentary_photo_assets(folder, timeline)
    if not assets_ok:
        defects.append({
            "timestamp": 0.0, "frame": 0,
            "defect": "Documentary photo missing, low-res, or missing attribution",
            "module": "tools/prepare_vebay18_benchmark.py",
            "severity": "P0",
            "fix": "Stage licensed >=720p photograph with attribution",
        })

    # 6. Weighted Section 24 score (100 points)
    routes = list((timeline.get("scene", {}).get("map_layer") or {}).get("routes") or [])
    overlays_used = {str(o.get("type")) for s in timeline.get("shots") or [] for o in s.get("overlays") or []}
    nonlinear_used = bool((timeline.get("preset_config") or {}).get("animation"))
    s_narrative = 15.0 if (pacing_ok and len(shots) >= 2 and float(stems.get("max_vo_pause_seconds", 0.0)) <= 1.2) else 10.0
    s_camera = 15.0 if cam_report["status"] == "PASS" else 7.0
    s_motion = 15.0 if (nonlinear_used and mean_change >= 0.8 and longest_static <= 2.5) else 9.0
    s_geo = 10.0 if geo.get("status") == "PASS" else 0.0
    s_comp = 10.0 if (not safe_issues and not overlap_issues and not black_frames) else 5.0
    s_entity = 10.0 if (routes or any(t in overlays_used for t in {"canal_lock_diagram", "equal_area_comparison", "scientific_flow_field", "tectonic_divergence", "timezone_calendar_gag"})) else 6.0
    s_typo = 5.0 if (not contrast_ratios or min(contrast_ratios) >= 4.5) else 2.5
    s_asset = 5.0 if assets_ok else 0.0
    s_sound = 10.0 if (sync_rep["sync_hit_rate"] >= 0.85 and lufs_ok and tp_ok) else 5.0
    s_payoff = 5.0 if (not black_frames and len(shots) >= 2) else 2.5

    total_score = round(s_narrative + s_camera + s_motion + s_geo + s_comp + s_entity + s_typo + s_asset + s_sound + s_payoff, 1)
    has_p0_p1 = any(d["severity"] in {"P0", "P1"} for d in defects)
    if profile == "D" and total_score >= 90.0 and not has_p0_p1 and geo.get("status") == "PASS":
        status = "PRODUCTION_CANDIDATE"
    elif profile == "C" and total_score >= 90.0 and not has_p0_p1:
        status = "MOTION_PASS"
    elif profile == "B" and total_score >= 90.0 and not has_p0_p1:
        status = "ANIMATIC_PASS"
    else:
        status = "NEEDS_REPAIR"

    (reports / "animation_execution.json").write_text(json.dumps({
        "nonlinear": nonlinear_used, "mean_frame_change": mean_change,
        "longest_static_seconds": longest_static, "max_shot_gaps": max_gaps,
        "overlays_used": sorted(overlays_used),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (reports / "entity_visibility.json").write_text(json.dumps({
        "routes": [{"id": r.get("id"), "type": r.get("type"), "marker_kind": r.get("marker_kind")} for r in routes],
        "visual_diagrams": sorted(t for t in overlays_used if t in {"canal_lock_diagram", "equal_area_comparison", "scientific_flow_field", "tectonic_divergence", "timezone_calendar_gag"}),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    qa = {
        "schema": "vebay.qa-report.v1",
        "episode_id": timeline.get("episode_id", folder.name),
        "profile": profile,
        "video": str(video_path.relative_to(folder).as_posix()),
        "media": media,
        "total_score": total_score,
        "max_score": 100.0,
        "status": status,
        "geographic_status": geo.get("status", "MISSING"),
        "camera_continuity_status": cam_report["status"],
        "audio_review_status": "AUDIO_LISTENING_PENDING",
        "weights": {
            "narrative_clarity": s_narrative,
            "camera_choreography": s_camera,
            "motion_design": s_motion,
            "geographic_accuracy": s_geo,
            "visual_composition": s_comp,
            "entity_and_route_animation": s_entity,
            "typography": s_typo,
            "documentary_asset_integration": s_asset,
            "sound_design": s_sound,
            "visual_payoff": s_payoff,
        },
        "metrics": {
            "mean_frame_change": mean_change,
            "longest_static_seconds": longest_static,
            "max_shot_gaps": max_gaps,
            "min_wcag_contrast": min(contrast_ratios, default=None),
            "loudness": loudness,
            "sync_hit_rate": sync_rep["sync_hit_rate"],
            "max_vo_pause_seconds": stems.get("max_vo_pause_seconds"),
        },
        "contact_sheet": sheet_path.relative_to(folder).as_posix(),
        "defects": defects,
    }
    for name in ("vebay18_qa_report.json", f"vebay18_qa_report_{profile}.json"):
        (reports / name).write_text(
            json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return qa


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", required=True)
    parser.add_argument("--profile", choices=("A", "B", "C", "D"), default="B")
    parser.add_argument("--video", type=Path)
    args = parser.parse_args()
    folder = ROOT / "episodes" / args.episode
    rep = evaluate_scenario(folder, profile=args.profile, video_path=args.video)
    print(json.dumps({
        "episode_id": rep["episode_id"],
        "profile": rep["profile"],
        "status": rep["status"],
        "total_score": rep.get("total_score"),
        "defects": len(rep.get("defects") or []),
    }, ensure_ascii=False))
    return 0 if rep["status"] in {"STORYBOARD_READY", "ANIMATIC_PASS", "MOTION_PASS", "PRODUCTION_CANDIDATE"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
