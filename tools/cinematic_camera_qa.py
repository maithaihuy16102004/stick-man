"""Fail-closed 20-metric Cinematic Camera Director QA analyzer & A/B visual sheet generator."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.entity_3d.cinematic_camera_director import COMPLEX_TRANSITIONS

HERO_RIGS = frozenset({
    "orbital_follow",
    "leading_three_quarter",
    "side_tracking",
    "rear_chase",
    "foreground_parallax_pass",
    "entity_pass_wipe",
    "turntable_scale_reveal",
})

REQUIRED_METRIC_KEYS: Tuple[str, ...] = (
    "same_composition_streak_seconds",
    "top_down_duration_ratio",
    "camera_rig_diversity",
    "shot_scale_diversity",
    "pitch_variance",
    "heading_variance",
    "foreground_parallax_presence",
    "depth_layer_count",
    "entity_screen_coverage",
    "hero_entity_visibility",
    "transition_repetition",
    "camera_velocity_spike",
    "camera_jerk",
    "terrain_collision",
    "model_camera_intersection",
    "horizon_clipping",
    "entity_depth_error",
    "long_shot_no_internal_beat",
    "passive_streak_body",
    "focal_clutter",
)


def _ang_diff_deg(a: float, b: float) -> float:
    return ((float(b) - float(a) + 540.0) % 360.0) - 180.0


def _haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r_km = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(((lon2 - lon1 + 540.0) % 360.0) - 180.0)
    a = math.sin(dp * 0.5) ** 2 + math.cos(p1) * math.cos(p2) * (math.sin(dl * 0.5) ** 2)
    return 2.0 * r_km * math.asin(min(1.0, math.sqrt(max(0.0, a))))


def _detect_telemetry_shot_replays(
    frames: Sequence[Dict[str, Any]],
    camera_plan: Optional[Dict[str, Any]],
) -> List[str]:
    plan_beats_by_shot: Dict[str, List[Dict[str, Any]]] = {}
    if isinstance(camera_plan, dict):
        for sh in camera_plan.get("camera_plan") or camera_plan.get("shots") or []:
            if isinstance(sh, dict) and sh.get("shot_id"):
                plan_beats_by_shot[str(sh["shot_id"])] = list(sh.get("camera_beats") or [])

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for fr in frames:
        sid = str(fr.get("shot") or fr.get("shot_id") or "")
        if sid:
            grouped.setdefault(sid, []).append(fr)

    shots_pts: List[List[Dict[str, Any]]] = []
    for sid, sframes in grouped.items():
        n_f = len(sframes)
        beats = plan_beats_by_shot.get(sid) or []
        pts_for_shot: List[Dict[str, Any]] = []
        for frac in (0.20, 0.50, 0.80):
            idx = min(n_f - 1, max(0, int(round((n_f - 1) * frac))))
            fr = sframes[idx]
            if str(fr.get("phase_role") or "") == "settle" and idx > 0:
                idx = max(0, int(round((n_f - 1) * 0.68)))
                fr = sframes[idx]
            pitch = math.degrees(float(fr.get("pitch"))) if "pitch" in fr and abs(float(fr.get("pitch") or 0)) <= math.pi else float(fr.get("pitch_deg") or -45.0)
            hdg = math.degrees(float(fr.get("heading"))) if "heading" in fr and abs(float(fr.get("heading") or 0)) <= 2 * math.pi + 0.05 else float(fr.get("heading_deg") or 0.0)
            rng = max(1.0, float(fr.get("range") or fr.get("range_m") or 1000.0))
            lon = fr.get("lon")
            lat = fr.get("lat")
            tgt = str(fr.get("target_mode") or "")
            az_off = fr.get("azimuth_offset_deg")
            hero_hdg = fr.get("hero_heading_deg")
            b_idx = min(len(beats) - 1, max(0, int(round((len(beats) - 1) * frac)))) if beats else 0
            q_beat = beats[b_idx] if beats else {}
            if not tgt and q_beat:
                tgt = str(q_beat.get("target_mode") or "geo")
            if (lon is None or lat is None) and q_beat:
                lon = q_beat.get("lon")
                lat = q_beat.get("lat")
            if az_off is None and hero_hdg is not None:
                az_off = _ang_diff_deg(float(hero_hdg), hdg)
            elif az_off is None and q_beat.get("azimuth_offset_deg") not in (None, 0, 0.0):
                az_off = q_beat.get("azimuth_offset_deg")
            dom_tok = ""
            bid = str(q_beat.get("beat_id") or "")
            if len(bid.split("_")) >= 3:
                dom_tok = bid.rsplit("_", 2)[1]
            pts_for_shot.append({
                "shot_id": sid,
                "frac": frac,
                "target_mode": tgt or "geo",
                "dom_tok": dom_tok,
                "lon": float(lon) if lon is not None else None,
                "lat": float(lat) if lat is not None else None,
                "range_m": rng,
                "heading_deg": hdg % 360.0,
                "pitch_deg": pitch,
                "az_or_hdg": float(az_off) if az_off is not None else (hdg % 360.0),
                "has_rel_az": az_off is not None,
            })
        shots_pts.append(pts_for_shot)

    violations: List[str] = []
    for i in range(len(shots_pts)):
        pts_a = shots_pts[i]
        for j in range(i + 1, len(shots_pts)):
            pts_b = shots_pts[j]
            flagged = False
            for sa in pts_a:
                if flagged:
                    break
                ma = sa["target_mode"] in ("hero_entity", "hero_wipe")
                for sb in pts_b:
                    mb = sb["target_mode"] in ("hero_entity", "hero_wipe")
                    if not ma and not mb:
                        if sa["lon"] is None or sa["lat"] is None or sb["lon"] is None or sb["lat"] is None:
                            continue
                        dist_km = _haversine_km(sa["lon"], sa["lat"], sb["lon"], sb["lat"])
                        dist_thresh = max(360.0, 0.15 * min(sa["range_m"], sb["range_m"]) / 1000.0)
                        rng_log_diff = abs(math.log2(max(1.0, sa["range_m"]) / max(1.0, sb["range_m"])))
                        hdg_diff = abs(_ang_diff_deg(sa["heading_deg"], sb["heading_deg"]))
                        pit_diff = abs(sa["pitch_deg"] - sb["pitch_deg"])
                        if dist_km < dist_thresh and rng_log_diff < 0.42 and hdg_diff < 28.0 and pit_diff < 11.5:
                            violations.append(
                                f"shot_replay_violation(geo): {sa['shot_id']}@{int(sa['frac']*100)}%~"
                                f"{sb['shot_id']}@{int(sb['frac']*100)}% "
                                f"dist={dist_km:.0f}km<{dist_thresh:.0f}km, d_rng={rng_log_diff:.2f}, d_hdg={hdg_diff:.1f}deg, d_pit={pit_diff:.1f}deg"
                            )
                            flagged = True
                            break
                    elif ma and mb and (sa["has_rel_az"] and sb["has_rel_az"]):
                        az_diff = abs(_ang_diff_deg(sa["az_or_hdg"], sb["az_or_hdg"]))
                        pit_diff = abs(sa["pitch_deg"] - sb["pitch_deg"])
                        rng_log_diff = abs(math.log2(max(1.0, sa["range_m"]) / max(1.0, sb["range_m"])))
                        is_mid = (abs(sa["frac"] - 0.50) < 0.05 and abs(sb["frac"] - 0.50) < 0.05)
                        if (az_diff < 30.0 and pit_diff < 9.5 and rng_log_diff < 0.32) or (
                            j == i + 1 and is_mid and sa["dom_tok"] and sa["dom_tok"] == sb["dom_tok"] and az_diff < 45.0 and pit_diff < 14.0
                        ):
                            violations.append(
                                f"shot_replay_violation(hero): {sa['shot_id']}@{int(sa['frac']*100)}%~"
                                f"{sb['shot_id']}@{int(sb['frac']*100)}% "
                                f"d_az={az_diff:.1f}deg, d_pit={pit_diff:.1f}deg, d_rng={rng_log_diff:.2f}"
                            )
                            flagged = True
                            break
    return violations


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    import os
    windir = os.environ.get("WINDIR", r"C:\Windows")
    names = ["arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "DejaVuSans.ttf"]
    for name in names:
        for base in (Path(windir) / "Fonts", Path("/usr/share/fonts/truetype/dejavu")):
            p = base / name
            if p.is_file():
                return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def analyze_video_motion_and_parallax(
    video_path: Optional[Path],
    out_heatmap_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Sample real decoded MP4 frames to compute temporal motion heatmap and depth-band parallax score."""
    if not video_path or not video_path.is_file():
        return {
            "analyzed": False,
            "parallax_band_dispersion": 0.0,
            "mean_frame_diff": 0.0,
            "motion_heatmap_path": None,
        }
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return {
            "analyzed": False,
            "parallax_band_dispersion": 0.0,
            "mean_frame_diff": 0.0,
            "motion_heatmap_path": None,
        }
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    step_frames = max(1, int(round(fps / 6.0)))
    prev_gray: Optional[np.ndarray] = None
    diffs: List[float] = []
    band_dispersions: List[float] = []
    strip_cols: List[np.ndarray] = []

    frame_idx = 0
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        if frame_idx % step_frames == 0:
            small = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (135, 240), interpolation=cv2.INTER_AREA)
            if prev_gray is not None:
                delta = cv2.absdiff(small, prev_gray).astype(np.float32)
                diffs.append(float(delta.mean()))
                # Vertical strip average over row bands for temporal heatmap
                strip_cols.append(delta.mean(axis=1))
                # Measure flow disparity between upper/mid/lower depth bands
                try:
                    flow = cv2.calcOpticalFlowFarneback(prev_gray, small, None, 0.5, 2, 13, 2, 5, 1.1, 0)
                    mag = np.hypot(flow[..., 0], flow[..., 1])
                    b_top = float(mag[:80, :].mean())
                    b_mid = float(mag[80:160, :].mean())
                    b_bot = float(mag[160:, :].mean())
                    band_dispersions.append(max(abs(b_mid - b_top), abs(b_mid - b_bot)))
                except cv2.error:
                    pass
            prev_gray = small
        frame_idx += 1
    cap.release()

    heatmap_rel: Optional[str] = None
    if out_heatmap_path is not None and strip_cols:
        mat = np.stack(strip_cols, axis=1)  # (240, T)
        norm = np.clip(mat / max(8.0, float(np.percentile(mat, 98))), 0.0, 1.0)
        u8 = (norm * 255.0).astype(np.uint8)
        colored = cv2.applyColorMap(cv2.resize(u8, (960, 260), interpolation=cv2.INTER_NEAREST), cv2.COLORMAP_TURBO)
        out_heatmap_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out_heatmap_path), colored, [cv2.IMWRITE_JPEG_QUALITY, 90])
        heatmap_rel = str(out_heatmap_path)

    return {
        "analyzed": True,
        "sample_pairs": len(diffs),
        "mean_frame_diff": round(float(np.mean(diffs)) if diffs else 0.0, 3),
        "parallax_band_dispersion": round(float(np.percentile(band_dispersions, 85)) if band_dispersions else 0.0, 3),
        "motion_heatmap_path": heatmap_rel,
    }


def extract_hero_frames(
    video_path: Path,
    telemetry_frames: Sequence[Dict[str, Any]],
    out_dir: Path,
) -> List[str]:
    """Extract 4-6 full-resolution PNG frames covering diverse camera rigs & transitions."""
    if not video_path.is_file():
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    for stale in out_dir.glob("hero_*.png"):
        stale.unlink(missing_ok=True)

    # Pick representative indices spanning first hook, hero close, oblique/skim, diagram/evidence, and payoff
    total_tel = len(telemetry_frames)
    picks: List[Tuple[int, str]] = []
    seen_rigs: set[str] = set()
    if total_tel > 0:
        # 1. Early hero hook frame (~0.3s)
        f0 = min(total_tel - 1, max(1, int(round(0.30 * 30))))
        picks.append((int(telemetry_frames[f0].get("frame", f0)), str(telemetry_frames[f0].get("rig") or "hook")))
        seen_rigs.add(str(telemetry_frames[f0].get("rig") or ""))
        # 2..5 Diverse rig midpoints
        rig_buckets: Dict[str, List[int]] = {}
        for row in telemetry_frames:
            rg = str(row.get("rig") or "unknown")
            rig_buckets.setdefault(rg, []).append(int(row.get("frame", 0)))
        for rg, flist in rig_buckets.items():
            if rg in seen_rigs or not flist:
                continue
            mid_f = flist[len(flist) // 2]
            picks.append((mid_f, rg))
            seen_rigs.add(rg)
            if len(picks) >= 5:
                break
        # Last payoff frame near -0.5s
        f_end = int(telemetry_frames[max(0, total_tel - 15)].get("frame", max(0, total_tel - 15)))
        if all(abs(f_end - pf) >= 18 for pf, _ in picks):
            picks.append((f_end, str(telemetry_frames[max(0, total_tel - 15)].get("rig") or "payoff")))
    else:
        cap_tmp = cv2.VideoCapture(str(video_path))
        n_tot = int(cap_tmp.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        cap_tmp.release()
        if n_tot > 0:
            for frac, tag in ((0.03, "hook"), (0.28, "body_a"), (0.55, "body_b"), (0.76, "accent"), (0.94, "payoff")):
                picks.append((min(n_tot - 1, int(round(frac * n_tot))), tag))

    picks = picks[:6]
    cap = cv2.VideoCapture(str(video_path))
    saved: List[str] = []
    for k, (f_idx, tag) in enumerate(picks, start=1):
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, f_idx))
        ok, frame = cap.read()
        if not ok:
            continue
        safe_tag = "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in tag)[:28]
        out_p = out_dir / f"hero_{k:02d}_f{f_idx:04d}_{safe_tag}.png"
        cv2.imwrite(str(out_p), frame)
        saved.append(str(out_p))
    cap.release()
    return saved


def build_ab_comparison_sheet(
    baseline_mp4: Path,
    candidate_mp4: Path,
    out_path: Path,
    *,
    step_s: float = 0.75,
) -> Optional[Path]:
    """Render side-by-side vertically paired timeline strip comparing Old Baseline (top) vs New Candidate (bottom)."""
    if not baseline_mp4.is_file() or not candidate_mp4.is_file():
        return None
    cap_old = cv2.VideoCapture(str(baseline_mp4))
    cap_new = cv2.VideoCapture(str(candidate_mp4))
    if not cap_old.isOpened() or not cap_new.isOpened():
        cap_old.release()
        cap_new.release()
        return None

    fps_old = float(cap_old.get(cv2.CAP_PROP_FPS) or 30.0)
    n_old = int(cap_old.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps_new = float(cap_new.get(cv2.CAP_PROP_FPS) or 30.0)
    n_new = int(cap_new.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    dur_s = min(n_old / max(1.0, fps_old), n_new / max(1.0, fps_new))

    times: List[float] = []
    t = 0.0
    while t < dur_s - 0.05 and len(times) < 20:
        times.append(round(t, 2))
        t += step_s
    if not times:
        cap_old.release()
        cap_new.release()
        return None

    tw, th = 162, 288
    cols = min(8, len(times))
    groups = math.ceil(len(times) / cols)
    pair_gap = 6
    group_gap = 18
    pad_x, pad_y = 14, 14
    hdr_h = 46
    lbl_h = 22
    w_tot = pad_x * 2 + cols * tw + max(0, cols - 1) * 8
    pair_h = th * 2 + lbl_h * 2 + pair_gap
    h_tot = hdr_h + pad_y * 2 + groups * pair_h + max(0, groups - 1) * group_gap

    canvas = Image.new("RGB", (w_tot, h_tot), (16, 20, 26))
    draw = ImageDraw.Draw(canvas)
    f_hdr = _font(18, bold=True)
    f_lbl = _font(12, bold=True)
    draw.text((pad_x, 12), f"A/B COMPARISON ({step_s:.2f}s step)  |  TOP ROW: OLD BASELINE   vs   BOTTOM ROW: NEW V23.2 CANDIDATE", font=f_hdr, fill=(248, 250, 252))

    for idx, ts in enumerate(times):
        g = idx // cols
        c = idx % cols
        x0 = pad_x + c * (tw + 8)
        y0 = hdr_h + pad_y + g * (pair_h + group_gap)

        cap_old.set(cv2.CAP_PROP_POS_FRAMES, min(n_old - 1, int(round(ts * fps_old))))
        ok_o, fr_o = cap_old.read()
        cap_new.set(cv2.CAP_PROP_POS_FRAMES, min(n_new - 1, int(round(ts * fps_new))))
        ok_n, fr_n = cap_new.read()

        if ok_o:
            im_o = Image.fromarray(cv2.cvtColor(cv2.resize(fr_o, (tw, th), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
            canvas.paste(im_o, (x0, y0))
        draw.rectangle((x0, y0 + th, x0 + tw, y0 + th + lbl_h), fill=(48, 30, 34))
        draw.text((x0 + 4, y0 + th + 4), f"OLD  {ts:05.2f}s", font=f_lbl, fill=(255, 190, 190))

        y_new = y0 + th + lbl_h + pair_gap
        if ok_n:
            im_n = Image.fromarray(cv2.cvtColor(cv2.resize(fr_n, (tw, th), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB))
            canvas.paste(im_n, (x0, y_new))
        draw.rectangle((x0, y_new + th, x0 + tw, y_new + th + lbl_h), fill=(18, 52, 46))
        draw.text((x0 + 4, y_new + th + 4), f"NEW  {ts:05.2f}s", font=f_lbl, fill=(140, 255, 215))

    cap_old.release()
    cap_new.release()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(str(out_path), quality=92)
    return out_path


def evaluate_episode_camera_qa(
    *,
    telemetry_frames: Sequence[Dict[str, Any]],
    fps: float = 30.0,
    camera_plan: Optional[Dict[str, Any]] = None,
    scene_metrics: Optional[Dict[str, Any]] = None,
    video_path: Optional[Path] = None,
    baseline_video_path: Optional[Path] = None,
    out_dir: Optional[Path] = None,
    require_video_checks: bool = False,
) -> Dict[str, Any]:
    """Evaluate all 20 required camera/3D/composition QA metrics fail-closed."""
    frames = list(telemetry_frames or [])
    n = len(frames)
    fps = max(1.0, float(fps or 30.0))
    total_s = n / fps
    failures: List[str] = []

    if n < 2:
        return {
            "passed": False,
            "failures": ["insufficient_camera_telemetry_frames"],
            "metrics": {k: None for k in REQUIRED_METRIC_KEYS},
        }

    rigs_seen: set[str] = set()
    scales_seen: set[str] = set()
    pitches: List[float] = []
    headings: List[float] = []
    depth_counts: List[int] = []
    fg_parallax_frames = 0
    top_down_frames = 0
    hero_fracs_at_hero: List[float] = []
    all_hero_fracs: List[float] = []
    terrain_collisions = 0
    model_intersections = 0
    horizon_clips = 0
    waterline_errors = 0
    overzoom_frames = 0
    velocity_spikes = 0
    max_jerk = 0.0
    gimbal_flips = 0

    # Composition streak tracker
    streak_frames = 0
    max_streak_frames = 0
    anchor_row = frames[0]

    # Transition cooldown / repetition
    complex_events: List[Tuple[float, str]] = []
    prev_tr = ""

    # Compute first derivatives on continuous segments for velocity spike & jerk
    vel_p: List[Optional[float]] = []
    vel_h: List[Optional[float]] = []
    vel_r: List[Optional[float]] = []

    for i, fr in enumerate(frames):
        rig = str(fr.get("rig") or fr.get("intent") or "")
        scale = str(fr.get("shot_scale") or "")
        pitch = math.degrees(float(fr.get("pitch"))) if "pitch" in fr and abs(float(fr.get("pitch") or 0)) <= math.pi else float(fr.get("pitch_deg") or -45.0)
        hdg = math.degrees(float(fr.get("heading"))) if "heading" in fr and abs(float(fr.get("heading") or 0)) <= 2 * math.pi + 0.05 else float(fr.get("heading_deg") or 0.0)
        rng = max(1.0, float(fr.get("range") or fr.get("range_m") or 1000.0))

        if rig:
            rigs_seen.add(rig)
        if scale:
            scales_seen.add(scale)
        pitches.append(pitch)
        headings.append(hdg % 360.0)
        depth_counts.append(int(fr.get("depth_layer_count") or (2 if fr.get("foreground_parallax") else 1)))
        if fr.get("foreground_parallax") or rig == "foreground_parallax_pass":
            fg_parallax_frames += 1
        if pitch <= -64.0 or rig == "nadir_evidence":
            top_down_frames += 1

        hfrac = float(fr.get("hero_screen_height_frac") or 0.0)
        if hfrac > 0.0:
            all_hero_fracs.append(hfrac)
        if rig in HERO_RIGS and fr.get("target_mode") in ("hero_entity", "hero_wipe"):
            hero_fracs_at_hero.append(hfrac)

        if bool(fr.get("terrain_collision")) or (fr.get("cam_alt_m") is not None and float(fr["cam_alt_m"]) < 20.0):
            terrain_collisions += 1
        if bool(fr.get("model_camera_intersection")):
            model_intersections += 1
        if bool(fr.get("horizon_clipping")) or pitch > -11.0:
            horizon_clips += 1
        if abs(float(fr.get("hero_waterline_error_m") or 0.0)) > 2.5:
            waterline_errors += 1
        if bool(fr.get("effective_raster_overzoom")):
            overzoom_frames += 1

        # Track complex transition events
        tr_type = str(fr.get("transition_type") or "")
        tr_active = str(fr.get("transition_active") or "")
        tr_tok = tr_active or (tr_type if tr_type in COMPLEX_TRANSITIONS else "")
        if tr_tok and tr_tok in COMPLEX_TRANSITIONS and tr_tok != prev_tr:
            complex_events.append((i / fps, tr_tok))
        prev_tr = tr_tok

        # Composition hold streak tracking
        is_same_comp = (
            str(fr.get("shot") or fr.get("shot_id") or "") == str(anchor_row.get("shot") or anchor_row.get("shot_id") or "")
            and rig == str(anchor_row.get("rig") or anchor_row.get("intent") or "")
            and scale == str(anchor_row.get("shot_scale") or "")
            and abs(pitch - (math.degrees(float(anchor_row.get("pitch"))) if "pitch" in anchor_row and abs(float(anchor_row.get("pitch") or 0)) <= math.pi else float(anchor_row.get("pitch_deg") or -45.0))) < 4.5
            and abs(_ang_diff_deg(hdg, math.degrees(float(anchor_row.get("heading"))) if "heading" in anchor_row and abs(float(anchor_row.get("heading") or 0)) <= 2 * math.pi + 0.05 else float(anchor_row.get("heading_deg") or 0.0))) < 12.0
            and abs(math.log2(rng / max(1.0, float(anchor_row.get("range") or anchor_row.get("range_m") or 1000.0)))) < 0.45
        )
        if is_same_comp and not fr.get("is_camera_cut"):
            streak_frames += 1
        else:
            max_streak_frames = max(max_streak_frames, streak_frames)
            streak_frames = 1
            anchor_row = fr

        if i > 0:
            prev = frames[i - 1]
            same_shot = str(fr.get("shot") or fr.get("shot_id") or "") == str(prev.get("shot") or prev.get("shot_id") or "")
            is_cut = bool(fr.get("is_camera_cut")) or str(fr.get("rig") or "") != str(prev.get("rig") or "") or not same_shot
            if is_cut:
                vel_p.append(None)
                vel_h.append(None)
                vel_r.append(None)
            else:
                p0 = pitches[i - 1]
                h0 = headings[i - 1]
                r0 = max(1.0, float(prev.get("range") or prev.get("range_m") or 1000.0))
                dp = pitch - p0
                dh = _ang_diff_deg(h0, hdg)
                dr = math.log(rng / r0)
                ang_speed = math.hypot(dp, dh) * fps
                if ang_speed > 260.0 or abs(dr) * fps > 4.2:
                    velocity_spikes += 1
                if abs(dh) > 125.0 and abs(pitch) < 82.0:
                    gimbal_flips += 1
                vel_p.append(dp)
                vel_h.append(dh)
                vel_r.append(dr)

    max_streak_frames = max(max_streak_frames, streak_frames)
    same_comp_streak_s = round(max_streak_frames / fps, 3)

    for k in range(2, len(vel_p)):
        if vel_p[k] is None or vel_p[k - 1] is None or vel_p[k - 2] is None:
            continue
        acc1_p = vel_p[k - 1] - vel_p[k - 2]
        acc2_p = vel_p[k] - vel_p[k - 1]
        acc1_h = vel_h[k - 1] - vel_h[k - 2]
        acc2_h = vel_h[k] - vel_h[k - 1]
        j = math.hypot(acc2_p - acc1_p, acc2_h - acc1_h)
        if j > max_jerk:
            max_jerk = j

    # Heading span & variance (exact minimum covering circular arc + std around circular mean)
    sin_m = float(np.mean([math.sin(math.radians(h)) for h in headings]))
    cos_m = float(np.mean([math.cos(math.radians(h)) for h in headings]))
    mean_ang = math.degrees(math.atan2(sin_m, cos_m))
    diffs_to_mean = [abs(_ang_diff_deg(mean_ang, h)) for h in headings]
    sorted_hdgs = sorted({float(h) % 360.0 for h in headings})
    if len(sorted_hdgs) >= 2:
        circ_gaps = [sorted_hdgs[i + 1] - sorted_hdgs[i] for i in range(len(sorted_hdgs) - 1)]
        circ_gaps.append(360.0 - sorted_hdgs[-1] + sorted_hdgs[0])
        heading_span_deg = round(max(0.0, 360.0 - max(circ_gaps)), 2)
    else:
        heading_span_deg = 0.0
    heading_std_deg = round(float(np.std(diffs_to_mean)), 2) if diffs_to_mean else 0.0

    pitch_std_deg = round(float(np.std(pitches)), 2)
    pitch_range_deg = round(float(max(pitches) - min(pitches)), 2)

    # Complex transition repetition: two consecutive identical complex transitions or < 4.5s apart
    tr_rep = 0
    for (t_a, k_a), (t_b, k_b) in zip(complex_events, complex_events[1:]):
        if k_a == k_b or (t_b - t_a) < 4.5:
            tr_rep += 1

    scale_tiers: set[str] = set()
    for sc in scales_seen:
        if sc == "wide":
            scale_tiers.add("wide")
        elif sc == "medium":
            scale_tiers.add("medium")
        elif sc in ("medium_close", "close"):
            scale_tiers.add("close")

    is_map_only = bool((camera_plan or {}).get("map_only_mode")) or (
        isinstance(camera_plan, dict)
        and "entities" in camera_plan
        and len(camera_plan.get("entities") or []) == 0
    )
    hero_peak_frac = round(max(hero_fracs_at_hero) if hero_fracs_at_hero else (max(all_hero_fracs) if all_hero_fracs else 0.0), 4)
    hero_med_frac = round(float(np.median(hero_fracs_at_hero)) if hero_fracs_at_hero else (float(np.median(all_hero_fracs)) if all_hero_fracs else 0.0), 4)
    hero_visible = True if is_map_only else bool(hero_peak_frac >= 0.12)

    # Pack guardrail flags
    flags = list((scene_metrics or {}).get("guardrail_flags") or (scene_metrics or {}).get("flags") or [])
    long_no_beat = int((scene_metrics or {}).get("long_shot_no_internal_beat", 0))
    passive_body = int((scene_metrics or {}).get("passive_streak_body", 0))
    focal_clutter_cnt = int((scene_metrics or {}).get("focal_clutter", 0))
    for fl in flags:
        code = str((fl or {}).get("code") or "")
        if code == "long_shot_no_internal_beat":
            long_no_beat += 1
        elif code == "passive_streak_body":
            passive_body += 1
        elif code == "focal_clutter":
            focal_clutter_cnt += 1

    vid_stats = analyze_video_motion_and_parallax(
        video_path,
        out_heatmap_path=(out_dir / "motion_heatmap.jpg") if out_dir else None,
    )
    if out_dir and video_path and video_path.is_file():
        hero_paths = extract_hero_frames(video_path, frames, out_dir / "hero_frames")
    else:
        hero_paths = []
    ab_sheet_path = None
    if out_dir and video_path and baseline_video_path:
        ab_sheet_path = build_ab_comparison_sheet(baseline_video_path, video_path, out_dir / "ab_contact_sheet.jpg", step_s=0.65)

    top_down_ratio = round(top_down_frames / max(1, n), 4)
    rig_div = len(rigs_seen)
    scale_div = max(len(scale_tiers), len(scales_seen)) if len(scale_tiers) >= 3 else len(scale_tiers)
    fg_parallax_ok = bool(fg_parallax_frames > 0 and (not vid_stats["analyzed"] or vid_stats["parallax_band_dispersion"] > 0.02))
    depth_min = min(depth_counts) if depth_counts else 1
    depth_max = max(depth_counts) if depth_counts else 1

    # Fail-closed evaluations
    if same_comp_streak_s > 2.8:
        failures.append(f"same_composition_streak_seconds={same_comp_streak_s} > 2.8")
    if top_down_ratio > 0.55:
        failures.append(f"top_down_duration_ratio={top_down_ratio} > 0.55")
    if rig_div < 3:
        failures.append(f"camera_rig_diversity={rig_div} < 3 ({sorted(rigs_seen)})")
    if len(scale_tiers) < 3:
        failures.append(f"shot_scale_diversity={len(scale_tiers)} < 3 ({sorted(scales_seen)})")
    if pitch_std_deg < 6.0 or pitch_range_deg < 20.0:
        failures.append(f"pitch_variance insufficient: std={pitch_std_deg}, range={pitch_range_deg}")
    if heading_span_deg < 24.0:
        failures.append(f"heading_variance insufficient: span={heading_span_deg} < 24")
    if not fg_parallax_ok:
        failures.append("foreground_parallax_presence=False")
    if depth_max < 2:
        failures.append(f"depth_layer_count max={depth_max} < 2")
    if (not is_map_only) and not (0.12 <= hero_peak_frac <= 0.36):
        failures.append(f"entity_screen_coverage peak={hero_peak_frac} outside [0.12, 0.36]")
    if not hero_visible:
        failures.append("hero_entity_visibility=False")
    if tr_rep > 0:
        failures.append(f"transition_repetition={tr_rep} > 0")
    if velocity_spikes > 0:
        failures.append(f"camera_velocity_spike={velocity_spikes} > 0")
    if gimbal_flips > 0 or max_jerk > 28.0:
        failures.append(f"camera_jerk excessive: max_jerk={max_jerk:.2f}, gimbal_flips={gimbal_flips}")
    if terrain_collisions > 0:
        failures.append(f"terrain_collision={terrain_collisions} > 0")
    if model_intersections > 0:
        failures.append(f"model_camera_intersection={model_intersections} > 0")
    if horizon_clips > 0:
        failures.append(f"horizon_clipping={horizon_clips} > 0")
    if waterline_errors > 0 or (require_video_checks and overzoom_frames > 3):
        failures.append(f"entity_depth_error: waterline={waterline_errors}, overzoom={overzoom_frames}")
    if long_no_beat > 0:
        failures.append(f"long_shot_no_internal_beat={long_no_beat} > 0")
    if passive_body > 0:
        failures.append(f"passive_streak_body={passive_body} > 0")
    if focal_clutter_cnt > 0:
        failures.append(f"focal_clutter={focal_clutter_cnt} > 0")
    replay_pairs = _detect_telemetry_shot_replays(frames, camera_plan)
    if replay_pairs:
        failures.extend(replay_pairs)

    metrics = {
        "same_composition_streak_seconds": same_comp_streak_s,
        "shot_replay_violations": len(replay_pairs),
        "shot_replay_pairs": replay_pairs,
        "top_down_duration_ratio": top_down_ratio,
        "camera_rig_diversity": rig_div,
        "rigs_used": sorted(rigs_seen),
        "shot_scale_diversity": len(scale_tiers),
        "scales_used": sorted(scales_seen),
        "pitch_variance": {"std_deg": pitch_std_deg, "range_deg": pitch_range_deg, "min_deg": round(min(pitches), 2), "max_deg": round(max(pitches), 2)},
        "heading_variance": {"std_deg": heading_std_deg, "span_deg": heading_span_deg},
        "foreground_parallax_presence": fg_parallax_ok,
        "depth_layer_count": {"min": depth_min, "max": depth_max},
        "entity_screen_coverage": {"hero_peak_frac": hero_peak_frac, "hero_median_at_hero_beats": hero_med_frac},
        "hero_entity_visibility": hero_visible,
        "transition_repetition": tr_rep,
        "camera_velocity_spike": velocity_spikes,
        "camera_jerk": {"max_continuous_deg_per_f2": round(max_jerk, 3), "gimbal_flips": gimbal_flips},
        "terrain_collision": terrain_collisions,
        "model_camera_intersection": model_intersections,
        "horizon_clipping": horizon_clips,
        "entity_depth_error": {"waterline_errors": waterline_errors, "effective_raster_overzoom_frames": overzoom_frames},
        "long_shot_no_internal_beat": long_no_beat,
        "passive_streak_body": passive_body,
        "focal_clutter": focal_clutter_cnt,
    }
    return {
        "schema": "vebay.camera-qa.v1",
        "passed": len(failures) == 0,
        "failures": failures,
        "duration_s": round(total_s, 3),
        "frame_count": n,
        "metrics": metrics,
        "video_analysis": vid_stats,
        "hero_frames": hero_paths,
        "ab_contact_sheet": str(ab_sheet_path) if ab_sheet_path else None,
        "camera_plan_summary": (camera_plan or {}).get("summary") if isinstance(camera_plan, dict) else None,
    }


def _load_json_if(path: Optional[Path]) -> Dict[str, Any]:
    if not path or not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--episode-dir", type=Path, required=True)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--pack", type=Path, required=False, default=None)
    ap.add_argument("--baseline", type=Path, required=False, default=None)
    ap.add_argument("--out", type=Path, required=False, default=None)
    args = ap.parse_args(argv)

    ep_dir = args.episode_dir.resolve()
    out_dir = (args.out or (ep_dir / "reports" / "camera_qa")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    telemetry = _load_json_if(ep_dir / "reports" / "camera_telemetry.json")
    plan = _load_json_if(ep_dir / "reports" / "camera_plan.json")
    if not isinstance(plan, dict) or (not plan.get("map_only_mode") and not plan.get("entities")):
        tl_meta = _load_json_if(ep_dir / "episode_timeline.json")
        e3d = tl_meta.get("entity3d_plan") if isinstance(tl_meta.get("entity3d_plan"), dict) else {}
        if not plan and e3d:
            plan = dict(e3d)
        if isinstance(plan, dict) and (
            bool(tl_meta.get("map_only_3d_globe"))
            or bool(e3d.get("map_only_mode"))
            or (
                isinstance(e3d.get("entities"), list)
                and len(e3d["entities"]) == 0
                and bool(tl_meta.get("enable_cinematic_map"))
            )
        ):
            plan = dict(plan)
            plan["map_only_mode"] = True
    scene_metrics = _load_json_if((args.pack / "scene_metrics.json") if args.pack else None)
    ev_flags = _load_json_if((args.pack / "visual_events.json") if args.pack else None)
    if args.pack and (args.pack / "scene_metrics.json").is_file() and isinstance(ev_flags, dict):
        # scene_metrics from pack holds guardrail metrics directly; flags are in manifest/guardrails or scene_metrics
        pass
    # Also load guardrail flags from pack manifest / scene_metrics if packed under artifact_pack
    if args.pack and (args.pack / "manifest.json").is_file():
        manifest = _load_json_if(args.pack / "manifest.json")
        if isinstance(manifest.get("guardrail_flags"), list):
            scene_metrics = dict(scene_metrics)
            scene_metrics["flags"] = manifest["guardrail_flags"]

    frames = list(telemetry.get("frames") or [])
    if not frames:
        brow = _load_json_if(ep_dir / "reports" / "cinematic_earth_browser.json")
        frames = list(brow.get("camera_trace") or [])
    fps = float(telemetry.get("fps") or 30.0)

    res = evaluate_episode_camera_qa(
        telemetry_frames=frames,
        fps=fps,
        camera_plan=plan,
        scene_metrics=scene_metrics,
        video_path=args.video.resolve(),
        baseline_video_path=args.baseline.resolve() if args.baseline else None,
        out_dir=out_dir,
        require_video_checks=True,
    )
    out_json = out_dir / "qa_metrics.json"
    out_json.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    (ep_dir / "reports" / "qa_metrics.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"passed": res["passed"], "failures": res["failures"], "metrics": res["metrics"]}, ensure_ascii=False, indent=2))
    return 0 if res["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
