"""Build the V23 artifact/editorial QA pack from a REAL rendered MP4.

The pack is the only evidence the Artifact and Editorial reviewers are allowed
to judge from. Everything is derived from decoded pixels/samples of the video;
nothing is read from renderer intent except optional timeline semantics.

Example:
    python tools/build_editorial_qa_pack.py --video episodes/X/renders/final.mp4 \
        --output reports/qa_runs/<run_id>/iter_01/artifact_pack \
        --run-id <run_id> --iteration 1 --episode-dir episodes/X

Metrics are warning signals. Hard guardrail flags are emitted only for
unambiguous pixel facts (frozen picture, camera-only motion, sustained clutter)
and always carry timecodes plus the nearest saved frame.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_v23_common as C  # noqa: E402

PACK_VERSION = "v23.1-pack"
ANALYSIS_HZ = 10.0
ANALYSIS_WIDTH = 180

THRESHOLDS: dict[str, float] = {
    # per-sample pixel classification (uint8 deltas on blurred analysis frames)
    "pixel_delta": 25.0,
    "static_raw_mean": 0.6,
    "static_changed_frac": 0.002,
    "cut_changed_frac": 0.45,
    "cut_hist_corr": 0.70,
    "content_resid_frac": 0.004,
    "camera_shift_px": 0.25,
    "camera_scale_dev": 0.002,
    "camera_rot_rad": 0.002,
    # blank frames
    "black_mean": 18.0,
    "white_mean": 240.0,
    "blank_std": 6.0,
    # guardrails
    "hard_static_streak_s": 4.5,
    "hook_min_meaningful_changes": 2,
    "hook_passive_max_s": 1.8,
    "body_passive_max_s": 2.8,
    "shot_internal_beat_max_gap_s": 4.5,
    "camera_only_max_content_frac": 0.08,
    "camera_only_min_camera_frac": 0.50,
    "clutter_components": 10,
    "clutter_window_s": 3.0,
    "clutter_window_content_frac": 0.70,
    "visual_mode_max_share": 0.45,
    # audio
    "silence_db": -45.0,
    "silence_streak_s": 1.0,
    "clip_level": 0.999,
    "vo_active_db": -40.0,
    "sfx_mask_margin_db": 3.0,
    "bgm_mask_margin_db": 6.0,
    "loudness_min_lufs": -21.0,
    "loudness_max_lufs": -9.0,
    "true_peak_max_dbtp": -0.1,
}


# --------------------------------------------------------------------- utils
def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and proc.returncode != 0:
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr[-2000:]}")
    return proc


def _fraction(text: str | None) -> float:
    if not text or text in ("0/0", "N/A"):
        return 0.0
    if "/" in text:
        num, den = text.split("/", 1)
        try:
            return float(num) / float(den) if float(den) else 0.0
        except ValueError:
            return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def probe(video: Path) -> dict:
    proc = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)])
    data = json.loads(proc.stdout)
    vstreams = [s for s in data.get("streams", []) if s.get("codec_type") == "video"]
    astreams = [s for s in data.get("streams", []) if s.get("codec_type") == "audio"]
    sstreams = [s for s in data.get("streams", []) if s.get("codec_type") == "subtitle"]
    if not vstreams:
        raise RuntimeError(f"no video stream in {video}")
    v = vstreams[0]
    fps = _fraction(v.get("avg_frame_rate")) or _fraction(v.get("r_frame_rate"))
    fmt_duration = float(data.get("format", {}).get("duration") or 0.0)
    v_duration = float(v.get("duration") or 0.0) or fmt_duration
    info = {
        "format_duration_s": fmt_duration,
        "video": {
            "codec": v.get("codec_name"),
            "width": int(v.get("width") or 0),
            "height": int(v.get("height") or 0),
            "fps": round(fps, 6),
            "nb_frames": int(v.get("nb_frames") or 0) or None,
            "duration_s": v_duration,
            "pix_fmt": v.get("pix_fmt"),
        },
        "audio": None,
        "subtitle_streams": len(sstreams),
    }
    if astreams:
        a = astreams[0]
        info["audio"] = {
            "codec": a.get("codec_name"),
            "channels": int(a.get("channels") or 0),
            "channel_layout": a.get("channel_layout"),
            "sample_rate": int(a.get("sample_rate") or 0),
            "duration_s": float(a.get("duration") or 0.0) or fmt_duration,
        }
    return info


def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.ImageFont:
    if mono:
        candidates = ["consolab.ttf", "consola.ttf", "DejaVuSansMono-Bold.ttf", "DejaVuSansMono.ttf"]
    elif bold:
        candidates = ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"]
    else:
        candidates = ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf"]
    windir = os.environ.get("WINDIR", r"C:\Windows")
    for name in candidates:
        for base in (Path(windir) / "Fonts", Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts")):
            path = base / name
            if path.exists():
                return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size=size)


def rel(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


# ----------------------------------------------------------- video analysis
@dataclass
class SavedFrame:
    kind: str  # frame | hook
    index: int
    target_t: float
    frame_index: int
    t: float
    path: str = ""


@dataclass
class Sample:
    t: float
    raw_mean: float
    changed_frac: float
    resid_frac: float
    hist_corr: float
    cam_shift: float
    cam_scale_dev: float
    cam_rot: float
    inlier_ratio: float
    components: int
    text_like: bool
    centroid: tuple[float, float] | None = None
    cls: str = "static"


@dataclass
class VideoAnalysis:
    fps: float
    frame_count: int
    duration: float
    width: int
    height: int
    frame_pts: list[float] = field(default_factory=list)
    luma_mean: list[float] = field(default_factory=list)
    luma_std: list[float] = field(default_factory=list)
    samples: list[Sample] = field(default_factory=list)
    saved: list[SavedFrame] = field(default_factory=list)


def _targets(duration: float, step: float, limit: float | None = None) -> list[float]:
    end = duration if limit is None else min(duration, limit + 1e-6)
    out, k = [], 0
    while True:
        t = round(k * step, 6)
        if t > end + 1e-9 or t >= duration:
            break
        out.append(t)
        k += 1
    return out


def _probe_frame_pts(video: Path) -> list[float | None]:
    proc = run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "frame=best_effort_timestamp_time",
        "-of", "csv=p=0", str(video),
    ], check=False)
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    pts: list[float | None] = []
    last_valid = 0.0
    for raw in proc.stdout.splitlines():
        token = raw.strip().split(",")[0].strip()
        if not token or token == "N/A":
            pts.append(None)
            continue
        try:
            val = float(token)
        except ValueError:
            pts.append(None)
            continue
        if math.isfinite(val) and val >= 0.0:
            if val < last_valid:
                val = last_valid
            last_valid = val
            pts.append(val)
        else:
            pts.append(None)
    return pts


def _global_motion(prev: np.ndarray, cur: np.ndarray):
    pts = cv2.goodFeaturesToTrack(prev, maxCorners=300, qualityLevel=0.01, minDistance=4, blockSize=5)
    if pts is not None and len(pts) >= 15:
        try:
            nxt, status, _err = cv2.calcOpticalFlowPyrLK(prev, cur, pts, None, winSize=(15, 15), maxLevel=3)
            if nxt is not None and status is not None:
                good = status.reshape(-1) == 1
                if int(good.sum()) >= 12:
                    matrix, inliers = cv2.estimateAffinePartial2D(
                        pts[good], nxt[good], method=cv2.RANSAC, ransacReprojThreshold=1.0,
                        maxIters=2000, confidence=0.99)
                    if matrix is not None and inliers is not None and float(inliers.mean()) >= 0.5:
                        return matrix, float(inliers.mean())
        except cv2.error:
            pass
    # Fallback 1 for smooth low-corner zoom/rotation/pan: intensity ECC affine alignment
    if float(prev.std()) >= 2.0 and float(cur.std()) >= 2.0:
        try:
            warp = np.eye(2, 3, dtype=np.float32)
            crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 40, 1e-3)
            cc, warp = cv2.findTransformECC(prev, cur, warp, cv2.MOTION_AFFINE, crit, None, 3)
            if math.isfinite(cc) and cc >= 0.75:
                # warp maps cur -> prev in findTransformECC; invert 2x3 to map prev -> cur
                inv = cv2.invertAffineTransform(warp)
                return inv.astype(np.float64), float(cc)
        except cv2.error:
            pass
    # Fallback 2: FFT phase correlation for pure translation
    try:
        (dx, dy), response = cv2.phaseCorrelate(prev.astype(np.float32), cur.astype(np.float32))
        if math.isfinite(dx) and math.isfinite(dy) and response >= 0.15:
            mat = np.array([[1.0, 0.0, float(dx)], [0.0, 1.0, float(dy)]], dtype=np.float64)
            return mat, max(0.5, min(1.0, float(response)))
    except cv2.error:
        pass
    return None, 0.0


def _residual_stats(mask: np.ndarray, h: int, w: int) -> tuple[int, bool, tuple[float, float] | None]:
    components, text_like = 0, False
    if mask.any():
        dil = cv2.dilate(mask.astype(np.uint8), np.ones((3, 3), np.uint8))
        n, _labels, stats, _cent = cv2.connectedComponentsWithStats(dil, connectivity=8)
        min_area = max(6, int(0.0004 * h * w))
        boxes = [stats[i] for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= min_area]
        components = len(boxes)
        if boxes:
            text_like = all(
                b[cv2.CC_STAT_HEIGHT] <= 0.08 * h and b[cv2.CC_STAT_WIDTH] >= 2.5 * b[cv2.CC_STAT_HEIGHT]
                for b in boxes)
    centroid = None
    if mask.any():
        ys, xs = np.nonzero(mask)
        centroid = (float(xs.mean()) / w, float(ys.mean()) / h)
    return components, text_like, centroid


def _compare(prev: np.ndarray, cur: np.ndarray, t: float) -> Sample:
    th = THRESHOLDS
    h, w = cur.shape
    raw = cv2.absdiff(cur, prev)
    raw_mean = float(raw.mean())
    changed_frac = float((raw > th["pixel_delta"]).mean())
    hp = cv2.calcHist([prev], [0], None, [32], [0, 256])
    hc = cv2.calcHist([cur], [0], None, [32], [0, 256])
    hist_corr = float(cv2.compareHist(hp, hc, cv2.HISTCMP_CORREL))
    if not math.isfinite(hist_corr):
        hist_corr = 1.0
    shift = scale_dev = rot = 0.0
    inlier_ratio = 0.0
    resid = raw
    valid = np.ones_like(cur, dtype=bool)
    gm_matrix = None
    gm_inl = 0.0
    if changed_frac >= th["static_changed_frac"] or raw_mean >= th["static_raw_mean"]:
        gm_matrix, gm_inl = _global_motion(prev, cur)
        if gm_matrix is not None and gm_inl >= 0.5:
            inlier_ratio = gm_inl
            a, b = gm_matrix[0, 0], gm_matrix[1, 0]
            scale = math.hypot(a, b)
            shift = float(math.hypot(gm_matrix[0, 2], gm_matrix[1, 2]))
            scale_dev = float(abs(scale - 1.0))
            rot = float(abs(math.atan2(b, a)))
            warped = cv2.warpAffine(prev, gm_matrix, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            ones = cv2.warpAffine(np.full_like(prev, 255), gm_matrix, (w, h), flags=cv2.INTER_NEAREST,
                                  borderMode=cv2.BORDER_CONSTANT, borderValue=0)
            valid = cv2.erode(ones, np.ones((5, 5), np.uint8)) > 0
            resid = cv2.absdiff(cur, warped)
        pts = cv2.goodFeaturesToTrack(prev, maxCorners=300, qualityLevel=0.01, minDistance=4, blockSize=5)
        if pts is not None and len(pts) >= 16:
            try:
                nxt, status, _err = cv2.calcOpticalFlowPyrLK(prev, cur, pts, None, winSize=(15, 15), maxLevel=3)
                if nxt is not None and status is not None:
                    good = status.reshape(-1) == 1
                    if int(good.sum()) >= 16:
                        H, h_inl = cv2.findHomography(pts[good], nxt[good], cv2.RANSAC, 1.5)
                        if H is not None and h_inl is not None and np.all(np.isfinite(H)) and float(h_inl.mean()) >= 0.55:
                            det2 = float(H[0, 0] * H[1, 1] - H[0, 1] * H[1, 0])
                            persp = abs(float(H[2, 0])) * w + abs(float(H[2, 1])) * h
                            if 0.5 <= det2 <= 2.0 and persp <= 0.15:
                                warped_h = cv2.warpPerspective(prev, H, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                                ones_h = cv2.warpPerspective(np.full_like(prev, 255), H, (w, h), flags=cv2.INTER_NEAREST,
                                                             borderMode=cv2.BORDER_CONSTANT, borderValue=0)
                                valid_h = cv2.erode(ones_h, np.ones((5, 5), np.uint8)) > 0
                                if valid_h.any():
                                    resid_h = cv2.absdiff(cur, warped_h)
                                    cur_mean = float(resid[valid].mean()) if valid.any() else float(resid.mean())
                                    if float(resid_h[valid_h].mean()) < cur_mean:
                                        resid = resid_h
                                        valid = valid_h
                                        inlier_ratio = max(inlier_ratio, float(h_inl.mean()))
                                        shift = max(shift, float(math.hypot(float(H[0, 2]), float(H[1, 2]))))
                                        scale_dev = max(scale_dev, abs(math.hypot(float(H[0, 0]), float(H[1, 0])) - 1.0))
                                        rot = max(rot, abs(math.atan2(float(H[1, 0]), float(H[0, 0]))))
            except cv2.error:
                pass
    mask = (resid > th["pixel_delta"]) & valid
    valid_count = max(1, int(valid.sum()))
    resid_frac = float(mask.sum()) / valid_count
    is_static = changed_frac < th["static_changed_frac"] and raw_mean < th["static_raw_mean"]
    is_cut = (
        changed_frac >= th["cut_changed_frac"] and resid_frac >= 0.35
        and (hist_corr < th["cut_hist_corr"] or resid_frac >= 0.55)
    )
    if not is_static and not is_cut:
        # 2-layer composite compensation: screen-locked 2D HUD overlays (raw ~ 0) over moving 3D map camera.
        best_resid = raw.copy()
        best_valid = np.ones_like(cur, dtype=bool)
        has_cam = False
        if gm_matrix is not None and gm_inl >= 0.5:
            a, b = gm_matrix[0, 0], gm_matrix[1, 0]
            sh_a = float(math.hypot(gm_matrix[0, 2], gm_matrix[1, 2]))
            sd_a = float(abs(math.hypot(a, b) - 1.0))
            rt_a = float(abs(math.atan2(b, a)))
            if sh_a > th["camera_shift_px"] or sd_a > th["camera_scale_dev"] or rt_a > th["camera_rot_rad"]:
                wa = cv2.warpAffine(prev, gm_matrix, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                oa = cv2.warpAffine(np.full_like(prev, 255), gm_matrix, (w, h), flags=cv2.INTER_NEAREST,
                                    borderMode=cv2.BORDER_CONSTANT, borderValue=0)
                va = cv2.erode(oa, np.ones((5, 5), np.uint8)) > 0
                if va.any():
                    best_resid = np.minimum(raw, cv2.absdiff(cur, wa))
                    best_valid = va
                    has_cam = True
        pts2 = cv2.goodFeaturesToTrack(prev, maxCorners=360, qualityLevel=0.008, minDistance=4, blockSize=5)
        if pts2 is not None and len(pts2) >= 16:
            try:
                nxt2, st2, _ = cv2.calcOpticalFlowPyrLK(prev, cur, pts2, None, winSize=(15, 15), maxLevel=3)
                if nxt2 is not None and st2 is not None:
                    good2 = st2.reshape(-1) == 1
                    if int(good2.sum()) >= 16:
                        p0 = pts2[good2].reshape(-1, 2)
                        p1 = nxt2[good2].reshape(-1, 2)
                        disp = np.hypot(p1[:, 0] - p0[:, 0], p1[:, 1] - p0[:, 1])
                        subsets = [np.ones(len(disp), dtype=bool)]
                        mov = disp >= 0.35
                        if int(mov.sum()) >= 16:
                            subsets.append(mov)
                        for sub in subsets:
                            H2, h2_inl = cv2.findHomography(p0[sub], p1[sub], cv2.RANSAC, 2.0)
                            if H2 is not None and h2_inl is not None and np.all(np.isfinite(H2)) and float(h2_inl.mean()) >= 0.45:
                                det2 = float(H2[0, 0] * H2[1, 1] - H2[0, 1] * H2[1, 0])
                                persp = abs(float(H2[2, 0])) * w + abs(float(H2[2, 1])) * h
                                sh_h = float(math.hypot(float(H2[0, 2]), float(H2[1, 2])))
                                sd_h = abs(math.hypot(float(H2[0, 0]), float(H2[1, 0])) - 1.0)
                                rt_h = abs(math.atan2(float(H2[1, 0]), float(H2[0, 0])))
                                if 0.5 <= det2 <= 2.0 and persp <= 0.22 and (
                                        sh_h > th["camera_shift_px"] or sd_h > th["camera_scale_dev"] or rt_h > th["camera_rot_rad"]):
                                    wh = cv2.warpPerspective(prev, H2, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                                    oh = cv2.warpPerspective(np.full_like(prev, 255), H2, (w, h), flags=cv2.INTER_NEAREST,
                                                             borderMode=cv2.BORDER_CONSTANT, borderValue=0)
                                    vh = cv2.erode(oh, np.ones((5, 5), np.uint8)) > 0
                                    if vh.any():
                                        rh = np.minimum(raw, cv2.absdiff(cur, wh))
                                        if float(rh[vh].mean()) < float(best_resid[best_valid].mean()):
                                            best_resid = rh
                                            best_valid = vh
                                            inlier_ratio = max(inlier_ratio, float(h2_inl.mean()))
                                            shift = max(shift, sh_h)
                                            scale_dev = max(scale_dev, sd_h)
                                            rot = max(rot, rt_h)
                                            has_cam = True
            except cv2.error:
                pass
        if has_cam:
            mask = (best_resid > th["pixel_delta"]) & best_valid
            resid_frac = float(mask.sum()) / max(1, int(best_valid.sum()))
    components, text_like, centroid = _residual_stats(mask, h, w)
    sample = Sample(t, raw_mean, changed_frac, resid_frac, hist_corr, shift, scale_dev, rot,
                    inlier_ratio, components, text_like, centroid)
    if is_static:
        sample.cls = "static"
    elif is_cut:
        sample.cls = "cut"
    elif resid_frac >= th["content_resid_frac"]:
        sample.cls = "content"
    elif shift > th["camera_shift_px"] or scale_dev > th["camera_scale_dev"] or rot > th["camera_rot_rad"]:
        sample.cls = "camera"
    else:
        sample.cls = "static"
    return sample


def analyze_video(video: Path, info: dict, out_dir: Path | None, frame_step: float,
                  hook_step: float, hook_duration: float, max_height: int = 960) -> VideoAnalysis:
    fps = info["video"]["fps"] or 30.0
    duration = info["video"]["duration_s"] or info["format_duration_s"]
    raw_pts = _probe_frame_pts(video)
    pts_list: list[float] = []
    for k_pt, pval in enumerate(raw_pts):
        if pval is not None:
            pts_list.append(pval)
        else:
            pts_list.append((pts_list[-1] + 1.0 / max(fps, 1.0)) if pts_list else (k_pt / max(fps, 1.0)))
    if pts_list and len(pts_list) >= 2:
        duration = max(duration, pts_list[-1] + 1.0 / max(fps, 1.0))
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV cannot decode {video}")
    analysis = VideoAnalysis(fps=fps, frame_count=0, duration=duration,
                             width=info["video"]["width"], height=info["video"]["height"])
    wanted: dict[int, list[SavedFrame]] = {}
    pts_arr = np.asarray(pts_list, dtype=np.float64) if pts_list else None
    if out_dir is not None:
        for kind, step, limit in (("frame", frame_step, None), ("hook", hook_step, hook_duration)):
            for k, t in enumerate(_targets(duration, step, limit)):
                if pts_arr is not None and pts_arr.size:
                    pos = int(np.searchsorted(pts_arr, t))
                    cand = [c for c in (pos - 1, pos) if 0 <= c < pts_arr.size]
                    idx = min(cand, key=lambda c: abs(float(pts_arr[c]) - t))
                    actual_t = float(pts_arr[idx])
                else:
                    idx = int(round(t * fps))
                    actual_t = idx / fps
                wanted.setdefault(idx, []).append(SavedFrame(kind, k, t, idx, actual_t))
        (out_dir / "frames").mkdir(parents=True, exist_ok=True)
        (out_dir / "hook_frames").mkdir(parents=True, exist_ok=True)
    sample_every = 1.0 / ANALYSIS_HZ
    next_sample_t = 0.0
    prev_small: np.ndarray | None = None
    idx = 0
    last_t = 0.0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        t = float(pts_list[idx]) if idx < len(pts_list) else idx / fps
        last_t = t
        analysis.frame_pts.append(t)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        h0, w0 = gray.shape
        aw = ANALYSIS_WIDTH if w0 >= ANALYSIS_WIDTH else w0
        ah = max(2, int(round(h0 * aw / w0)))
        small = cv2.GaussianBlur(cv2.resize(gray, (aw, ah), interpolation=cv2.INTER_AREA), (3, 3), 0)
        analysis.luma_mean.append(float(small.mean()))
        analysis.luma_std.append(float(small.std()))
        if t + 0.5 / fps >= next_sample_t:
            if prev_small is not None:
                analysis.samples.append(_compare(prev_small, small, round(t, 4)))
            prev_small = small
            next_sample_t += sample_every
            while next_sample_t <= t:
                next_sample_t += sample_every
        if idx in wanted and out_dir is not None:
            img = frame
            if img.shape[0] > max_height:
                scale = max_height / img.shape[0]
                img = cv2.resize(img, (int(round(img.shape[1] * scale)), max_height), interpolation=cv2.INTER_AREA)
            for sf in wanted[idx]:
                ms = int(round(sf.t * 1000))
                sub = "frames" if sf.kind == "frame" else "hook_frames"
                prefix = "frame" if sf.kind == "frame" else "hook"
                path = out_dir / sub / f"{prefix}_{sf.index:04d}_{ms:07d}ms.jpg"
                cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
                sf.path = rel(path, out_dir)
                analysis.saved.append(sf)
        idx += 1
    cap.release()
    analysis.frame_count = idx
    if idx == 0:
        raise RuntimeError(f"decoded zero frames from {video}")
    decoded_duration = (last_t + 1.0 / fps) if pts_list else (idx / fps)
    if not duration or abs(decoded_duration - duration) > 2.0 / fps:
        analysis.duration = decoded_duration
    analysis.saved.sort(key=lambda s: (s.kind, s.index))
    return analysis


# ------------------------------------------------------------ metric layers
def _runs(samples: list[Sample], predicate) -> list[tuple[int, int]]:
    runs, start = [], None
    for i, s in enumerate(samples):
        if predicate(s):
            if start is None:
                start = i
        elif start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(samples) - 1))
    return runs


def _run_span(samples: list[Sample], run_: tuple[int, int]) -> tuple[float, float]:
    step = 1.0 / ANALYSIS_HZ
    start = max(0.0, samples[run_[0]].t - step)
    end = samples[run_[1]].t
    return start, end


class FrameIndex:
    def __init__(self, saved: list[SavedFrame]):
        self.saved = sorted(saved, key=lambda s: s.t)

    def nearest_frame(self, t: float) -> SavedFrame | None:
        if not self.saved:
            return None
        return min(self.saved, key=lambda s: (abs(s.t - t), s.kind != "frame"))

    def nearest(self, t: float) -> str:
        best = self.nearest_frame(t)
        return best.path if best else ""

    def nearest_pair(self, t: float) -> tuple[str, str]:
        best = self.nearest_frame(t)
        if best is None:
            return C.format_timecode(t), ""
        return C.format_timecode(best.t), best.path


def blank_runs(analysis: VideoAnalysis) -> list[dict]:
    th = THRESHOLDS
    fps = analysis.fps
    flags = []
    n = len(analysis.luma_mean)
    kinds = []
    for m, s in zip(analysis.luma_mean, analysis.luma_std):
        if s < th["blank_std"] and m < th["black_mean"]:
            kinds.append("black")
        elif s < th["blank_std"] and m > th["white_mean"]:
            kinds.append("white")
        else:
            kinds.append(None)
    nonblank_count = sum(1 for k in kinds if k is None)
    pts = analysis.frame_pts
    default_dt = 1.0 / max(fps, 1.0)
    i = 0
    while i < n:
        if kinds[i] is None:
            i += 1
            continue
        j = i
        while j + 1 < n and kinds[j + 1] == kinds[i]:
            j += 1
        start_t = pts[i] if i < len(pts) else (i * default_dt)
        if j + 1 < len(pts):
            end_t = pts[j + 1]
        elif j < len(pts):
            step_last = (pts[j] - pts[j - 1]) if j >= 1 and pts[j] > pts[j - 1] else default_dt
            end_t = pts[j] + step_last
        else:
            end_t = (j + 1) * default_dt
        at_edge = start_t < 0.3 or end_t > analysis.duration - 0.5
        # intentional fade: luma ramps gradually over >= 4 frames into the blank run (no single-step jump)
        ramp = False
        if i >= 4:
            seq = np.array(analysis.luma_mean[i - 4:i + 1])
            steps = -np.diff(seq) if kinds[i] == "black" else np.diff(seq)
            total = float(steps.sum())
            ramp = bool(total > 20 and float(steps.max()) <= 0.6 * total and int((steps > 2).sum()) >= 3)
        duration = end_t - start_t
        max_edge_s = min(0.25, 0.2 * max(analysis.duration, 1e-6))
        intentional = (
            nonblank_count > 0
            and duration < 0.5 * max(analysis.duration, 1e-6)
            and ((at_edge and duration <= max_edge_s) or (ramp and duration <= min(1.0, 0.35 * analysis.duration)))
        )
        flags.append({
            "kind": kinds[i], "start_s": round(start_t, 3), "end_s": round(end_t, 3),
            "frames": j - i + 1, "duration_s": round(duration, 3),
            "at_edge": at_edge, "fade_ramp": ramp, "likely_intentional": intentional,
        })
        i = j + 1
    return flags


def scene_metrics(analysis: VideoAnalysis, fidx: FrameIndex, hook_duration: float,
                  timeline: dict | None) -> tuple[dict, list[dict], dict]:
    th = THRESHOLDS
    samples = analysis.samples
    step = 1.0 / ANALYSIS_HZ
    total = max(1, len(samples))
    counts = {c: sum(1 for s in samples if s.cls == c) for c in ("static", "camera", "content", "cut")}
    text_only = sum(1 for s in samples if s.cls == "content" and s.text_like)
    fractions = {c: round(v / total, 4) for c, v in counts.items()}

    # meaningful events: runs of content/cut (gap of one sample merged); text-only runs excluded
    def is_change(s: Sample) -> bool:
        return s.cls == "cut" or (s.cls == "content" and not s.text_like)

    raw_runs = _runs(samples, is_change)
    merged: list[list[int]] = []
    for a, b in raw_runs:
        if merged and a - merged[-1][1] <= 2:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    events = []
    for a, b in merged:
        start, end = _run_span(samples, (a, b))
        cut_idx = [i for i in range(a, b + 1) if samples[i].cls == "cut"]
        events.append({"start_s": round(start, 3), "end_s": round(end, 3), "type": "cut" if cut_idx else "content",
                       "timecode": C.format_timecode(start), "frame_path": fidx.nearest(start)})
        for extra in cut_idx:
            if extra == a:
                continue
            t0 = samples[extra].t - step
            events.append({"start_s": round(t0, 3), "end_s": round(samples[extra].t, 3), "type": "cut",
                           "timecode": C.format_timecode(t0), "frame_path": fidx.nearest(t0)})
        # a long run whose change region jumps elsewhere (counter -> flag -> label) holds several beats
        anchor = next((samples[i].centroid for i in range(a, b + 1) if samples[i].centroid), None)
        for i in range(a + 1, b + 1):
            s = samples[i]
            if s.cls != "content" or s.text_like or not s.centroid or not anchor:
                continue
            if math.hypot(s.centroid[0] - anchor[0], s.centroid[1] - anchor[1]) > 0.2:
                t0 = s.t - step
                events.append({"start_s": round(t0, 3), "end_s": round(s.t, 3), "type": "region_shift",
                               "timecode": C.format_timecode(t0), "frame_path": fidx.nearest(t0)})
                anchor = s.centroid
    events.sort(key=lambda e: e["start_s"])
    hook_events = [e for e in events if e["start_s"] < hook_duration]

    static_runs = [_run_span(samples, r) for r in _runs(samples, lambda s: s.cls == "static")]
    passive_runs = [_run_span(samples, r) for r in _runs(
        samples, lambda s: s.cls in ("static", "camera") or (s.cls == "content" and s.text_like))]
    camera_runs = [_run_span(samples, r) for r in _runs(samples, lambda s: s.cls == "camera")]
    longest_static = max((e - s for s, e in static_runs), default=0.0)

    flags: list[dict] = []

    def add_flag(code: str, severity: str, start: float, end: float, detail: str, **metrics) -> None:
        tc, fp = fidx.nearest_pair(start)
        flags.append({
            "id": f"G{len(flags) + 1:03d}", "code": code, "severity": severity,
            "start_s": round(start, 3), "end_s": round(end, 3),
            "timecode": tc, "frame_path": fp,
            "detail": detail, "metrics": metrics,
        })

    for s0, e0 in static_runs:
        if e0 - s0 >= th["hard_static_streak_s"]:
            add_flag("static_streak", "hard", s0, e0,
                     f"Picture frozen for {e0 - s0:.1f}s (no pixel change at all).", seconds=round(e0 - s0, 2))
    content_frac = (counts["content"] + counts["cut"]) / total
    camera_frac = counts["camera"] / total
    if content_frac < th["camera_only_max_content_frac"] and camera_frac >= th["camera_only_min_camera_frac"]:
        add_flag("camera_motion_only", "hard", 0.0, analysis.duration,
                 "Almost all motion is explained by a global pan/zoom/rotation of the same picture; "
                 "no content changes. Zoom/pan alone is not visual variety.",
                 content_fraction=round(content_frac, 4), camera_fraction=round(camera_frac, 4))
    win = max(1, int(round(th["clutter_window_s"] * ANALYSIS_HZ)))
    i = 0
    while i + win <= len(samples):
        window = samples[i:i + win]
        comps = sorted(s.components for s in window if s.cls == "content")
        content_share = len(comps) / win
        if comps and content_share >= th["clutter_window_content_frac"] and \
                comps[len(comps) // 2] >= th["clutter_components"]:
            j = i + win
            while j < len(samples) and samples[j].cls == "content" and samples[j].components >= th["clutter_components"]:
                j += 1
            start, end = samples[i].t - step, samples[j - 1].t
            add_flag("focal_clutter", "hard", start, end,
                     "Sustained many simultaneous independent changes (event spam / competing focal points).",
                     median_components=int(comps[len(comps) // 2]), content_share=round(content_share, 3))
            i = j
        else:
            i += 1
    if len(hook_events) < th["hook_min_meaningful_changes"]:
        add_flag("hook_low_change", "soft", 0.0, min(hook_duration, analysis.duration),
                 f"Only {len(hook_events)} meaningful visual change(s) in the first {hook_duration:.1f}s "
                 "(camera drift and subtitle-only changes excluded).", count=len(hook_events))
    for s0, e0 in passive_runs:
        hook_part = max(0.0, min(e0, hook_duration) - s0)
        if s0 < hook_duration and hook_part > th["hook_passive_max_s"]:
            add_flag("passive_streak_hook", "soft", s0, e0,
                     f"Passive stretch (static / camera-only / subtitle-only) of {hook_part:.1f}s inside the hook.",
                     seconds=round(hook_part, 2))
        elif e0 - s0 > th["body_passive_max_s"]:
            add_flag("passive_streak_body", "soft", s0, e0,
                     f"Passive stretch (static / camera-only / subtitle-only) of {e0 - s0:.1f}s.",
                     seconds=round(e0 - s0, 2))

    # shots: timeline when available, otherwise detected cuts
    shots = []
    if timeline and timeline.get("shots"):
        shots = [{"id": s["id"], "start_s": s["start_s"], "end_s": s["end_s"], "source": "timeline"}
                 for s in timeline["shots"]]
    else:
        bounds = [0.0] + [e["start_s"] for e in events if e["type"] == "cut"] + [analysis.duration]
        for k in range(len(bounds) - 1):
            if bounds[k + 1] - bounds[k] > 0.05:
                shots.append({"id": f"DET_{k + 1:02d}", "start_s": round(bounds[k], 3),
                              "end_s": round(bounds[k + 1], 3), "source": "detected_cuts"})
    starts = [e["start_s"] for e in events]
    for shot in shots:
        length = shot["end_s"] - shot["start_s"]
        shot["duration_s"] = round(length, 3)
        inner = [t for t in starts if shot["start_s"] < t < shot["end_s"]]
        marks = [shot["start_s"]] + inner + [shot["end_s"]]
        gap = max(b - a for a, b in zip(marks, marks[1:]))
        shot["internal_events"] = len(inner)
        shot["max_gap_s"] = round(gap, 3)
        if length > th["shot_internal_beat_max_gap_s"] and gap > th["shot_internal_beat_max_gap_s"]:
            add_flag("long_shot_no_internal_beat", "soft", shot["start_s"], shot["end_s"],
                     f"Shot {shot['id']} lasts {length:.1f}s with a {gap:.1f}s gap without a meaningful visual beat.",
                     shot=shot["id"], max_gap_s=round(gap, 2))

    if timeline:
        modes = timeline.get("visual_mode_seconds", {})
        total_t = sum(modes.values()) or 1.0
        for mode, secs in modes.items():
            if secs / total_t > th["visual_mode_max_share"] and len(modes) >= 1 and total_t > 6.0:
                add_flag("visual_mode_dominance", "soft", 0.0, analysis.duration,
                         f"Visual mode '{mode}' occupies {secs / total_t:.0%} of the timeline.",
                         mode=mode, share=round(secs / total_t, 3))
        for dup in timeline.get("duplicate_visual_numbers", []):
            add_flag("duplicate_text", "soft", dup["start_s"], dup["end_s"],
                     f"Number '{dup['token']}' repeated across {dup['count']} visual text elements in {dup['shot']}.",
                     token=dup["token"], shot=dup["shot"])

    metrics = {
        "analysis_hz": ANALYSIS_HZ,
        "sample_count": len(samples),
        "class_fractions": fractions,
        "text_only_change_fraction": round(text_only / total, 4),
        "meaningful_event_count": len(events),
        "meaningful_events_per_10s": round(len(events) / max(analysis.duration, 1e-6) * 10.0, 3),
        "hook_meaningful_events": len(hook_events),
        "longest_static_streak_s": round(longest_static, 3),
        "longest_passive_streak_s": round(max((e - s for s, e in passive_runs), default=0.0), 3),
        "camera_only_runs": len(camera_runs),
        "median_motion_px": round(float(np.median([s.cam_shift for s in samples])) if samples else 0.0, 4),
        "mean_resid_frac": round(float(np.mean([s.resid_frac for s in samples])) if samples else 0.0, 5),
        "shots": shots,
        "timeline_semantics": {k: v for k, v in (timeline or {}).items() if k != "shots"} if timeline else None,
    }
    visual_events = {
        "events": events,
        "static_runs": [{"start_s": round(s, 3), "end_s": round(e, 3)} for s, e in static_runs],
        "passive_runs": [{"start_s": round(s, 3), "end_s": round(e, 3)} for s, e in passive_runs],
        "camera_runs": [{"start_s": round(s, 3), "end_s": round(e, 3)} for s, e in camera_runs],
    }
    return metrics, flags, visual_events


# --------------------------------------------------------------- timeline
def load_timeline(path: Path | None, video_duration: float) -> dict | None:
    if not path or not path.exists():
        return None
    data = C.load_json(path)
    fps = float(data.get("fps") or 0) or 30.0
    shots = []
    modes: dict[str, float] = {}
    map_only = 0.0
    dup: list[dict] = []
    subtitles = []
    for shot in data.get("shots", []):
        start = float(shot.get("start_frame", 0)) / fps
        end = float(shot.get("end_frame", 0)) / fps
        length = max(0.0, end - start)
        scene_type = str(shot.get("scene_type") or "unknown")
        policy = str(shot.get("character_policy") or "")
        chars = shot.get("characters") or []
        is_map_only = ("map_only" in policy) or (("map" in scene_type) and not chars)
        mode = "map_only" if is_map_only else (f"character:{scene_type}" if chars else scene_type)
        modes[mode] = modes.get(mode, 0.0) + length
        if is_map_only:
            map_only += length
        shots.append({"id": shot.get("id"), "start_s": round(start, 3), "end_s": round(end, 3), "mode": mode,
                      "scene_type": scene_type, "characters": len(chars)})
        if shot.get("voice"):
            subtitles.append({"start_s": round(start, 3), "end_s": round(end, 3), "text": shot["voice"],
                              "source": "timeline_voice"})
        texts = []
        if shot.get("popup"):
            texts.append(str(shot["popup"]))
        for ov in shot.get("overlays") or []:
            for key in ("value_text", "subtitle", "label", "text", "headline"):
                if ov.get(key):
                    texts.append(str(ov[key]))
        token_count: dict[str, int] = {}
        for text in texts:
            for token in set(re.findall(r"\d[\d.,]*", text)):
                token_count[token] = token_count.get(token, 0) + 1
        for token, count in token_count.items():
            if count >= 2:
                dup.append({"token": token, "count": count, "shot": shot.get("id"),
                            "start_s": round(start, 3), "end_s": round(end, 3)})
    total_frames = data.get("total_frames")
    return {
        "source": str(path),
        "fps": fps,
        "total_frames": total_frames,
        "duration_s": round(float(total_frames) / fps, 4) if total_frames else (shots[-1]["end_s"] if shots else None),
        "shots": shots,
        "visual_mode_seconds": {k: round(v, 3) for k, v in modes.items()},
        "map_only_seconds": round(map_only, 3),
        "map_only_share": round(map_only / max(video_duration, 1e-6), 4),
        "duplicate_visual_numbers": dup,
        "subtitles": subtitles,
    }


def parse_srt(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    cues = []
    pattern = re.compile(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().splitlines()
        for k, line in enumerate(lines):
            m = pattern.search(line)
            if m:
                g = [int(x) for x in m.groups()]
                start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
                end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
                cues.append({"start_s": round(start, 3), "end_s": round(end, 3),
                             "text": " ".join(lines[k + 1:]).strip(), "source": "srt"})
                break
    return cues


# ------------------------------------------------------------------- audio
def _window_db(x: np.ndarray, sr: int, win_s: float = 0.05) -> np.ndarray:
    hop = max(1, int(sr * win_s))
    n = len(x) // hop
    if n == 0:
        return np.array([-120.0])
    frames = x[: n * hop].reshape(n, hop)
    rms = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1))
    return 20 * np.log10(np.maximum(rms, 1e-6))


def _streaks(mask: np.ndarray, win_s: float, min_s: float) -> list[tuple[float, float]]:
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if (i - start) * win_s >= min_s:
                out.append((start * win_s, i * win_s))
            start = None
    if start is not None and (len(mask) - start) * win_s >= min_s:
        out.append((start * win_s, len(mask) * win_s))
    return out


def _onsets(db: np.ndarray, win_s: float, floor_db: float) -> list[float]:
    out, last = [], -1e9
    for i in range(3, len(db)):
        ref = float(np.mean(db[i - 3:i]))
        if db[i] > floor_db and db[i] - ref > 9.0 and (i * win_s - last) > 0.15:
            out.append(round(i * win_s, 3))
            last = i * win_s
    return out


def ebur128(path: Path) -> dict:
    proc = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true",
                "-f", "null", "-"], check=False)
    text = proc.stderr
    summary = text[text.rfind("Summary:"):] if "Summary:" in text else ""

    def grab(pattern: str) -> float | None:
        m = re.search(pattern, summary)
        if not m:
            return None
        try:
            value = float(m.group(1))
        except ValueError:
            return None
        return value if math.isfinite(value) else None

    return {
        "integrated_lufs": grab(r"I:\s*(-?[\d.]+|-inf)\s*LUFS"),
        "loudness_range_lu": grab(r"LRA:\s*(-?[\d.]+)\s*LU"),
        "true_peak_dbtp": grab(r"True peak:\s*Peak:\s*(-?[\d.]+|-inf)\s*dBFS"),
    }


def analyze_audio(video: Path, info: dict, tmp_dir: Path, stems_dir: Path | None, duration: float,
                  visual_event_starts: list[float]) -> tuple[dict, np.ndarray | None, int]:
    import soundfile as sf

    th = THRESHOLDS
    if not info.get("audio"):
        return {"available": False, "reason": "no audio stream"}, None, 0
    tmp_dir.mkdir(parents=True, exist_ok=True)
    wav = tmp_dir / "audio_f32.wav"
    channels = info["audio"]["channels"] or 2
    proc = run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vn", "-ac", str(channels), "-ar", "48000",
                "-c:a", "pcm_f32le", str(wav)], check=False)
    if proc.returncode != 0 or not wav.exists() or wav.stat().st_size == 0:
        return {"available": False, "reason": "audio stream decode failed or empty"}, None, 0
    try:
        data, sr = sf.read(str(wav), always_2d=True, dtype="float32")
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "reason": f"unreadable audio stream: {exc}"}, None, 0
    if data.size == 0 or sr <= 0 or data.shape[0] < max(1, sr // 20):
        return {"available": False, "reason": "empty decoded audio stream"}, None, 0
    mono = data.mean(axis=1)
    win = 0.05
    db = _window_db(mono, sr, win)
    silence = _streaks(db < th["silence_db"], win, 0.3)
    mid_silence = [(s, e) for s, e in silence
                   if e - s >= th["silence_streak_s"] and s > 0.3 and e < duration - 1.0]
    clip_runs = 0
    for ch in range(data.shape[1]):
        hot = np.abs(data[:, ch]) >= th["clip_level"]
        if hot.any():
            edges = np.diff(np.concatenate([[0], hot.astype(np.int8), [0]]))
            starts, ends = np.where(edges == 1)[0], np.where(edges == -1)[0]
            clip_runs += int(np.sum((ends - starts) >= 3))
    dual_mono = None
    if data.shape[1] == 2 and np.std(data[:, 0]) > 1e-5 and np.std(data[:, 1]) > 1e-5:
        corr = float(np.corrcoef(data[:, 0], data[:, 1])[0, 1])
        dual_mono = bool(corr > 0.999)
    loud = ebur128(wav)
    sample_peak = float(np.max(np.abs(data))) if data.size else 0.0
    active_mask = db > th["silence_db"]
    mod_depth_db = float(np.std(db[active_mask])) if int(active_mask.sum()) >= 4 else 0.0
    speech_band_ratio = 0.0
    if mono.size >= 2048:
        spec_pow = np.abs(np.fft.rfft(mono[: min(mono.size, sr * 20)].astype(np.float64))) ** 2
        freqs = np.fft.rfftfreq(min(mono.size, sr * 20), d=1.0 / sr)
        tot_pow = float(spec_pow[freqs >= 40.0].sum())
        if tot_pow > 0.0:
            speech_band_ratio = float(spec_pow[(freqs >= 250.0) & (freqs <= 3800.0)].sum() / tot_pow)
    metrics: dict[str, Any] = {
        "available": True,
        "channels": int(data.shape[1]),
        "sample_rate_analyzed": sr,
        "source_sample_rate": info["audio"]["sample_rate"],
        "duration_s": round(len(mono) / sr, 4),
        "sample_peak_dbfs": round(20 * math.log10(max(sample_peak, 1e-9)), 2),
        **loud,
        "clipped_runs": clip_runs,
        "dual_mono": dual_mono,
        "silence_streaks": [{"start_s": round(s, 3), "end_s": round(e, 3)} for s, e in silence],
        "mid_silence_streaks_over_threshold": [{"start_s": round(s, 3), "end_s": round(e, 3)}
                                               for s, e in mid_silence],
        "active_ratio": round(float(np.mean(active_mask)), 4),
        "speech_band_ratio": round(speech_band_ratio, 4),
        "syllable_mod_depth_db": round(mod_depth_db, 3),
        "stems": None,
    }
    if stems_dir and stems_dir.exists():
        files = {p.stem.upper(): p for p in stems_dir.glob("*.wav")}
        stems: dict[str, Any] = {"dir": str(stems_dir), "found": sorted(files)}
        series = {}
        for key in ("VO", "SFX", "BGM", "MUSIC", "AMBIENCE"):
            if key in files:
                sdata, ssr = sf.read(str(files[key]), always_2d=True, dtype="float32")
                series[key] = _window_db(sdata.mean(axis=1), ssr, win)
        if "VO" in series:
            vo = series["VO"]
            active = vo > th["vo_active_db"]
            stems["vo_active_ratio"] = round(float(np.mean(active)), 4)
            for key, margin, label in (("SFX", th["sfx_mask_margin_db"], "sfx"),
                                       ("BGM", th["bgm_mask_margin_db"], "bgm"),
                                       ("MUSIC", th["bgm_mask_margin_db"], "bgm"),
                                       ("AMBIENCE", th["bgm_mask_margin_db"], "ambience")):
                if key not in series:
                    continue
                other = series[key]
                n = min(len(other), len(vo))
                mask = active[:n] & (other[:n] > vo[:n] - margin)
                stems[f"{label}_masking_vo_seconds"] = round(float(mask.sum()) * win, 3)
                stems[f"{label}_masking_vo_windows"] = [
                    {"start_s": round(s, 3), "end_s": round(e, 3)} for s, e in _streaks(mask, win, 0.2)][:50]
        if "SFX" in series:
            onsets = _onsets(series["SFX"], win, -45.0)
            stems["sfx_onsets_s"] = onsets
            stems["sfx_events_per_10s"] = round(len(onsets) / max(duration, 1e-6) * 10, 3)
            if onsets and visual_event_starts:
                aligned = sum(1 for o in onsets if min(abs(o - v) for v in visual_event_starts) <= 0.15)
                stems["sfx_visual_alignment_ratio"] = round(aligned / len(onsets), 4)
            else:
                stems["sfx_visual_alignment_ratio"] = None
        metrics["stems"] = stems
    return metrics, mono, sr


# --------------------------------------------------------------- drawing
def _time_ticks(draw: ImageDraw.ImageDraw, width: int, y0: int, height: int, duration: float, x_pad: int) -> None:
    step = 1.0 if duration <= 30 else (2.0 if duration <= 60 else 5.0)
    f = font(14)
    t = 0.0
    while t <= duration + 1e-6:
        x = x_pad + int((width - 2 * x_pad) * t / max(duration, 1e-6))
        draw.line([(x, y0), (x, y0 + height)], fill=(70, 70, 80), width=1)
        draw.text((x + 2, y0 + height + 2), f"{t:.0f}s", fill=(200, 200, 200), font=f)
        t += step


def draw_waveform(mono: np.ndarray, sr: int, audio: dict, out: Path, duration: float) -> None:
    width, height, pad = 1600, 360, 20
    img = Image.new("RGB", (width, height + 60), (16, 16, 22))
    draw = ImageDraw.Draw(img)
    draw.text((pad, 6), f"WAVEFORM  I={audio.get('integrated_lufs')} LUFS  TP={audio.get('true_peak_dbtp')} dBTP  "
                        f"clipped_runs={audio.get('clipped_runs')}", fill=(230, 230, 230), font=font(18, True))
    top, h = 40, height - 20
    for s in audio.get("silence_streaks", []):
        x0 = pad + int((width - 2 * pad) * s["start_s"] / duration)
        x1 = pad + int((width - 2 * pad) * s["end_s"] / duration)
        draw.rectangle([x0, top, max(x0 + 1, x1), top + h], fill=(60, 20, 20))
    cols = width - 2 * pad
    per = max(1, len(mono) // cols)
    mid = top + h // 2
    for c in range(cols):
        seg = mono[c * per:(c + 1) * per]
        if seg.size == 0:
            break
        lo, hi = float(seg.min()), float(seg.max())
        color = (240, 60, 60) if max(abs(lo), abs(hi)) >= THRESHOLDS["clip_level"] else (90, 200, 255)
        draw.line([(pad + c, mid - int(hi * h / 2)), (pad + c, mid - int(lo * h / 2))], fill=color)
    _time_ticks(draw, width, top, h, duration, pad)
    img.save(out)


def _colormap(v: np.ndarray) -> np.ndarray:
    stops = np.array([[0, 0, 4], [60, 15, 110], [180, 40, 110], [250, 120, 40], [252, 250, 160]], dtype=np.float32)
    v = np.clip(v, 0, 1) * (len(stops) - 1)
    lo = np.floor(v).astype(int)
    hi = np.minimum(lo + 1, len(stops) - 1)
    frac = (v - lo)[..., None]
    return (stops[lo] * (1 - frac) + stops[hi] * frac).astype(np.uint8)


def draw_spectrogram(mono: np.ndarray, sr: int, out: Path, duration: float) -> None:
    from scipy.signal import stft

    width, height, pad = 1600, 420, 20
    _f, _t, z = stft(mono, fs=sr, nperseg=1024, noverlap=512)
    mag = np.abs(z)
    db = 20 * np.log10(np.maximum(mag, 1e-9))
    db = db - db.max()
    norm = (np.clip(db, -90, 0) + 90) / 90
    max_bin = int(len(_f) * min(1.0, 12000 / (sr / 2)))
    norm = norm[:max_bin][::-1]
    rgb = _colormap(norm)
    spec = Image.fromarray(rgb).resize((width - 2 * pad, height - 40), Image.BILINEAR)
    img = Image.new("RGB", (width, height + 30), (16, 16, 22))
    img.paste(spec, (pad, 40))
    draw = ImageDraw.Draw(img)
    draw.text((pad, 8), "SPECTROGRAM 0-12 kHz (log magnitude, -90..0 dB)", fill=(230, 230, 230), font=font(18, True))
    _time_ticks(draw, width, 40, height - 40, duration, pad)
    img.save(out)


def _thumb(path: Path, tw: int, th_: int) -> Image.Image:
    im = Image.open(path).convert("RGB")
    im.thumbnail((tw, th_), Image.LANCZOS)
    canvas = Image.new("RGB", (tw, th_), (0, 0, 0))
    canvas.paste(im, ((tw - im.width) // 2, (th_ - im.height) // 2))
    return canvas


def draw_sheet(frames: list[SavedFrame], pack: Path, out: Path, title: str, canary: str | None, cols: int,
               thumb_w: int, aspect: float, safe_zone: dict | None = None) -> None:
    thumb_h = int(round(thumb_w / aspect))
    label_h = 26
    header = 128 if canary else 56
    rows = max(1, math.ceil(len(frames) / cols))
    gap = 8
    width = cols * thumb_w + (cols + 1) * gap
    height = header + rows * (thumb_h + label_h + gap) + gap
    sheet = Image.new("RGB", (width, height), (24, 24, 30))
    draw = ImageDraw.Draw(sheet)
    draw.text((gap, 10), title, fill=(235, 235, 235), font=font(22, True))
    if canary:
        n_chars = len(canary)
        pad_x = 12
        box_gap = 8
        banner_x0 = gap
        banner_x1 = min(width - gap, gap + 700)
        banner_y0, banner_y1 = 42, 118
        draw.rectangle([banner_x0, banner_y0, banner_x1, banner_y1], fill=(255, 232, 0), outline=(0, 0, 0), width=3)
        lbl_font = font(26, bold=True, mono=True)
        lbl_text = "QA CODE:"
        draw.text((banner_x0 + pad_x, banner_y0 + 23), lbl_text, fill=(0, 0, 0), font=lbl_font)
        lbl_box = draw.textbbox((0, 0), lbl_text, font=lbl_font)
        lbl_w = lbl_box[2] - lbl_box[0]
        cells_x0 = banner_x0 + pad_x + lbl_w + 14
        max_cells_w = max(120, banner_x1 - cells_x0 - pad_x)
        cell_w = min(56, max(20, (max_cells_w - box_gap * max(0, n_chars - 1)) // max(1, n_chars)))
        cell_h = 60
        cell_y0 = banner_y0 + (banner_y1 - banner_y0 - cell_h) // 2
        char_font = font(min(44, max(20, int(cell_h * 0.72))), bold=True, mono=True)
        for ci, ch in enumerate(canary):
            cx0 = cells_x0 + ci * (cell_w + box_gap)
            cx1 = cx0 + cell_w
            draw.rectangle([cx0, cell_y0, cx1, cell_y0 + cell_h], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
            cb = draw.textbbox((0, 0), ch, font=char_font)
            tx = cx0 + (cell_w - (cb[2] - cb[0])) // 2 - cb[0]
            ty = cell_y0 + (cell_h - (cb[3] - cb[1])) // 2 - cb[1]
            draw.text((tx, ty), ch, fill=(0, 0, 0), font=char_font)
    lab = font(16, True)
    for k, sf in enumerate(frames):
        r, c = divmod(k, cols)
        x = gap + c * (thumb_w + gap)
        y = header + r * (thumb_h + label_h + gap)
        thumb = _thumb(pack / sf.path, thumb_w, thumb_h)
        if safe_zone:
            d = ImageDraw.Draw(thumb)
            top = int(thumb_h * safe_zone["top"])
            bottom = int(thumb_h * (1 - safe_zone["bottom"]))
            side = int(thumb_w * safe_zone["side"])
            d.rectangle([side, top, thumb_w - side - 1, bottom], outline=(0, 255, 255), width=2)
        sheet.paste(thumb, (x, y))
        draw.rectangle([x, y + thumb_h, x + thumb_w, y + thumb_h + label_h], fill=(0, 0, 0))
        tag = f"{'F' if sf.kind == 'frame' else 'H'}{sf.index:04d}"
        draw.text((x + 6, y + thumb_h + 4), f"{C.format_timecode(sf.t)} {tag}", fill=(255, 255, 255), font=lab)
    sheet.save(out, quality=95, subsampling=0)


def load_safe_zone(width: int = 1080, height: int = 1920, allow_fallback: bool = False) -> dict:
    try:
        sys.path.insert(0, str(C.ROOT))
        from engine.editorial_policy import POLICY  # type: ignore

        top_f, bot_f, side_f = float(POLICY.top_safe_zone), float(POLICY.bottom_safe_zone), float(POLICY.side_safe_zone)
        source = "engine.editorial_policy.POLICY"
    except Exception as exc:  # noqa: BLE001 - only test fixtures may fall back
        if not allow_fallback:
            raise RuntimeError(f"engine.editorial_policy.POLICY required in production safe-zone build: {exc}") from exc
        top_f, bot_f, side_f = 0.15, 0.20, 0.10
        source = "fallback_defaults"

    def _box(w: int, h: int) -> dict:
        x0, y0 = int(round(w * side_f)), int(round(h * top_f))
        x1, y1 = int(round(w * (1.0 - side_f))), int(round(h * (1.0 - bot_f)))
        return {"width": w, "height": h, "x0": x0, "y0": y0, "x1": x1, "y1": y1,
                "safe_w": max(0, x1 - x0), "safe_h": max(0, y1 - y0)}

    return {
        "top": top_f, "bottom": bot_f, "side": side_f, "source": source,
        "pixel_box": _box(width, height),
        "multi_res_boxes": {f"{rw}x{rh}": _box(rw, rh) for rw, rh in ((540, 960), (720, 1280), (1080, 1920))},
    }


# ---------------------------------------------------------------- the pack
def build_sheets(analysis: VideoAnalysis, pack: Path, seed: str, salt: str, prefix: str, title: str,
                 page_size: int, safe_zone: dict | None, include_pages: bool = True) -> dict[str, str]:
    """Return {sheet_relpath: canary_hash}."""
    aspect = analysis.width / max(1, analysis.height)
    portrait = aspect < 1.0
    full = [s for s in analysis.saved if s.kind == "frame"]
    hook = [s for s in analysis.saved if s.kind == "hook"]
    hashes: dict[str, str] = {}

    def make(frames, relpath, sheet_title, cols, tw, sz=None):
        out = pack / relpath
        out.parent.mkdir(parents=True, exist_ok=True)
        code = C.derive_canary(seed, relpath)
        draw_sheet(frames, pack, out, f"[{relpath}]  {sheet_title}", code, cols, tw, aspect, sz)
        hashes[relpath] = C.canary_hash(code, salt)

    overview = full
    if len(full) > 100:
        idx = np.linspace(0, len(full) - 1, 100).round().astype(int)
        overview = [full[i] for i in sorted(set(idx.tolist()))]
    step = (full[1].t - full[0].t) if len(full) > 1 else 0.0
    make(overview, f"{prefix}contact_sheet.jpg", f"{title} - overview, one frame every {step:.2f}s",
         10 if portrait else 6, 150 if portrait else 250)
    if hook:
        make(hook, f"{prefix}hook_contact_sheet.jpg", f"{title} - HOOK 0-3s detail", 8 if portrait else 4,
             190 if portrait else 380)
    if include_pages:
        pages = [full[i:i + page_size] for i in range(0, len(full), page_size)]
        for p, frames in enumerate(pages, start=1):
            make(frames, f"{prefix}contact_pages/page_{p:02d}.jpg", f"{title} - detail page {p}/{len(pages)}",
                 5 if portrait else 3, 300 if portrait else 520)
        if safe_zone:
            if hook:
                make(hook, f"{prefix}safezone_pages/safezone_hook.jpg",
                     f"{title} - SAFE ZONE HOOK 0-3s (every 0.20s, cyan box = text-safe area)",
                     8 if portrait else 4, 190 if portrait else 380, safe_zone)
            for p, frames in enumerate(pages, start=1):
                make(frames, f"{prefix}safezone_pages/safezone_{p:02d}.jpg",
                     f"{title} - SAFE ZONE guide (cyan box = text-safe area) page {p}/{len(pages)}",
                     5 if portrait else 3, 300 if portrait else 520, safe_zone)
    return hashes


def register_disposable(run_dir: Path, path: Path, kind: str, run_id: str) -> None:
    registry = run_dir / "disposables.json"
    data = C.load_json(registry) if registry.exists() else {"run_id": run_id, "entries": []}
    entry = {"path": str(path.resolve()), "kind": kind, "disposable": True, "created_by_run": run_id}
    if entry not in data["entries"]:
        data["entries"].append(entry)
    C.write_json(registry, data)


def _link_or_copy(src: Path, dst: Path) -> None:
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _sanitize_argv(argv: list[str]) -> list[str]:
    out: list[str] = []
    redact_next = False
    for tok in argv:
        if redact_next:
            out.append("<REDACTED>")
            redact_next = False
        elif tok == "--canary-seed":
            out.append(tok)
            redact_next = True
        elif tok.startswith("--canary-seed="):
            out.append("--canary-seed=<REDACTED>")
        else:
            out.append(tok)
    return out


def _validate_target_pack(target_pack: Path, force: bool, run_id: str, iteration: int) -> None:
    expected_iter = f"iter_{iteration:02d}"
    if target_pack.name != "artifact_pack" or target_pack.parent.name != expected_iter:
        raise ValueError(f"--output must match .../{expected_iter}/artifact_pack (got {target_pack})")
    if C.has_reparse_ancestor(target_pack, target_pack.anchor):
        raise ValueError(f"refusing symlink/junction in output path: {target_pack}")
    if target_pack == C.ROOT or C.is_within(C.ROOT, target_pack):
        raise ValueError(f"refusing unsafe output path: {target_pack}")
    qa_runs_root = (C.ROOT / "reports" / "qa_runs").resolve()
    if not C.is_test_mode():
        expected_pack = (qa_runs_root / run_id / expected_iter / "artifact_pack").resolve()
        if os.path.normcase(str(target_pack)) != os.path.normcase(str(expected_pack)):
            raise ValueError(f"production --output must equal {expected_pack} (got {target_pack})")
    if target_pack.exists():
        if not target_pack.is_dir():
            raise FileExistsError(f"{target_pack} exists and is not a directory")
        if any(target_pack.iterdir()):
            if not force:
                raise FileExistsError(f"{target_pack} already exists and is non-empty; use a new iteration directory")
            mf_path = target_pack / "manifest.json"
            if not mf_path.exists():
                raise ValueError(f"refusing --force on directory without pack manifest.json: {target_pack}")
            old_mf = C.load_json(mf_path)
            if old_mf.get("run_id") != run_id or old_mf.get("iteration") != iteration:
                raise ValueError(
                    f"refusing --force across mismatched run/iteration "
                    f"(existing={old_mf.get('run_id')}/iter_{old_mf.get('iteration')}, requested={run_id}/{iteration})")


def build_pack(args: argparse.Namespace) -> Path:
    video = Path(args.video).resolve()
    if not video.exists():
        raise FileNotFoundError(f"video not found: {video}")
    target_pack = Path(args.output).resolve()
    run_id = C.validate_run_id(args.run_id or f"ADHOC_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}")
    _validate_target_pack(target_pack, args.force, run_id, args.iteration)
    run_dir = target_pack.parent
    run_dir.mkdir(parents=True, exist_ok=True)
    seed = args.canary_seed or secrets.token_hex(16)
    canary_salt = secrets.token_hex(8)
    pack_nonce = secrets.token_hex(16)

    episode_dir = Path(args.episode_dir).resolve() if args.episode_dir else None
    timeline_path = Path(args.timeline).resolve() if args.timeline else (
        episode_dir / "episode_timeline.json" if episode_dir else None)
    if args.stems_dir:
        stems_dir = Path(args.stems_dir).resolve()
    elif episode_dir:
        stems_dir = episode_dir / "audio" / "stems"
        if not stems_dir.exists() and (episode_dir / "audio").exists():
            stems_dir = episode_dir / "audio"
    else:
        stems_dir = None

    pack = target_pack.with_name(f".artifact_pack_staging_{secrets.token_hex(6)}")
    pack.mkdir(parents=True, exist_ok=False)
    pending_disposables: list[tuple[str, str]] = []
    sealed_payload: dict | None = None
    sealed_path = run_dir / "blind_ab_identity.sealed.json"
    try:
        info = probe(video)
        analysis = analyze_video(video, info, pack, args.frame_step, args.hook_frame_step, args.hook_duration)
        fidx = FrameIndex(analysis.saved)
        timeline = load_timeline(timeline_path, analysis.duration)
        metrics, flags, visual_events = scene_metrics(analysis, fidx, args.hook_duration, timeline)
        blanks = blank_runs(analysis)
        for b in blanks:
            mid_t = (b["start_s"] + b["end_s"]) / 2.0
            b["timecode"], b["frame_path"] = fidx.nearest_pair(mid_t)
        visual_events["blank_runs"] = blanks

        audio, mono, sr = analyze_audio(video, info, pack / "_tmp", stems_dir, analysis.duration,
                                        [e["start_s"] for e in visual_events["events"]])
        if audio.get("available"):
            for s in audio["mid_silence_streaks_over_threshold"]:
                tc, fp = fidx.nearest_pair(s["start_s"])
                flags.append({"id": f"G{len(flags) + 1:03d}", "code": "silence_streak", "severity": "soft",
                              "start_s": s["start_s"], "end_s": s["end_s"], "timecode": tc,
                              "frame_path": fp,
                              "detail": f"Audio silent for {s['end_s'] - s['start_s']:.1f}s mid-video.", "metrics": {}})
            stems = audio.get("stems") or {}
            if stems.get("sfx_masking_vo_seconds", 0) > 0.5:
                first = (stems.get("sfx_masking_vo_windows") or [{"start_s": 0, "end_s": 0}])[0]
                tc, fp = fidx.nearest_pair(first["start_s"])
                flags.append({"id": f"G{len(flags) + 1:03d}", "code": "sfx_masking_vo", "severity": "soft",
                              "start_s": first["start_s"], "end_s": first["end_s"],
                              "timecode": tc, "frame_path": fp,
                              "detail": f"SFX within {THRESHOLDS['sfx_mask_margin_db']:.0f} dB of VO for "
                                        f"{stems['sfx_masking_vo_seconds']:.1f}s while VO is active.", "metrics": {}})
            draw_waveform(mono, sr, audio, pack / "waveform.png", analysis.duration)
            draw_spectrogram(mono, sr, pack / "spectrogram.png", analysis.duration)
        else:
            for name, label in (("waveform.png", "NO AUDIO STREAM"), ("spectrogram.png", "NO AUDIO STREAM")):
                img = Image.new("RGB", (1600, 200), (40, 0, 0))
                ImageDraw.Draw(img).text((20, 80), label, fill=(255, 255, 255), font=font(36, True))
                img.save(pack / name)
        if (pack / "_tmp").exists():
            for f in (pack / "_tmp").iterdir():
                pending_disposables.append((rel(f, pack), "pack_temp_audio"))

        safe_zone = load_safe_zone(analysis.width, analysis.height, allow_fallback=bool(args.canary_seed))
        canaries = build_sheets(analysis, pack, seed, canary_salt, "", video.name, args.page_size, safe_zone)

        if args.subtitles:
            subtitles = {"available": True, "source": str(Path(args.subtitles).resolve()),
                         "cues": parse_srt(Path(args.subtitles))}
        elif timeline and timeline.get("subtitles"):
            subtitles = {"available": True, "source": timeline["source"], "cues": timeline["subtitles"],
                         "note": "Shot-level VO text from timeline; burned-in subtitle pixels are not OCR'd."}
        else:
            subtitles = {"available": False, "cues": [],
                         "reason": "no --subtitles file, no timeline voice text"
                                   + (f", {info['subtitle_streams']} embedded subtitle stream(s) not extracted"
                                      if info["subtitle_streams"] else "")}

        baseline_info = None
        if args.baseline:
            baseline = Path(args.baseline).resolve()
            if not baseline.exists():
                raise FileNotFoundError(f"baseline not found: {baseline}")
            b_info = probe(baseline)
            rng = secrets.SystemRandom() if not args.canary_seed else None
            candidate_is_a = (rng.random() < 0.5) if rng else (int(C.sha256_text(seed)[:2], 16) % 2 == 0)
            letters = {"candidate": "A" if candidate_is_a else "B", "baseline": "B" if candidate_is_a else "A"}
            ab_dir = pack / "blind_ab"
            b_clip_dir = ab_dir / f"clip_{letters['baseline']}"
            b_analysis = analyze_video(baseline, b_info, b_clip_dir, args.frame_step, args.hook_frame_step,
                                       args.hook_duration)
            for sf in b_analysis.saved:
                sf.path = rel(b_clip_dir / sf.path, pack)
            b_metrics, b_flags, _b_events = scene_metrics(b_analysis, FrameIndex(b_analysis.saved),
                                                          args.hook_duration, None)
            cand_metrics_no_tl, cand_flags_no_tl, _ = scene_metrics(analysis, fidx, args.hook_duration, None)
            for role, an in (("candidate", analysis), ("baseline", b_analysis)):
                letter = letters[role]
                canaries.update(build_sheets(an, pack, seed, canary_salt, f"blind_ab/{letter}_", f"CLIP {letter}",
                                             args.page_size, None, include_pages=False))
            sealed_payload = {
                "run_id": run_id,
                "pack_nonce": pack_nonce,
                "identity": {letters["candidate"]: "candidate", letters["baseline"]: "baseline"},
                "candidate_sha256": C.sha256_file(video),
                "baseline_sha256": C.sha256_file(baseline),
                "nonce": secrets.token_hex(8),
            }
            sealed_text = json.dumps(sealed_payload, ensure_ascii=False, indent=2) + "\n"
            sealed_sha = C.sha256_text(sealed_text)
            keys = ("hook_meaningful_events", "meaningful_events_per_10s", "longest_static_streak_s",
                    "longest_passive_streak_s", "mean_resid_frac")
            comparison = {
                "note": "Non-blind metric deltas for DEV. Blind reviewers must not read this file.",
                "candidate": {k: cand_metrics_no_tl[k] for k in keys},
                "baseline": {k: b_metrics[k] for k in keys},
                "candidate_hard_flags": [f["code"] for f in cand_flags_no_tl if f["severity"] == "hard"],
                "baseline_hard_flags": [f["code"] for f in b_flags if f["severity"] == "hard"],
                "baseline_video": str(baseline), "baseline_sha256": sealed_payload["baseline_sha256"],
            }
            C.write_json(pack / "baseline_comparison.json", comparison)
            baseline_info = {
                "sealed_identity_file": sealed_path.name,
                "sealed_identity_sha256": sealed_sha,
                "sheets": sorted(k for k in canaries if k.startswith("blind_ab/")),
                "clip_durations": {
                    letters["candidate"]: round(analysis.duration, 4),
                    letters["baseline"]: round(b_analysis.duration, 4),
                },
                "clip_frame_times": {
                    letters["candidate"]: sorted({round(s.t, 4) for s in analysis.saved}),
                    letters["baseline"]: sorted({round(s.t, 4) for s in b_analysis.saved}),
                },
            }

        frames_meta = [{"kind": s.kind, "index": s.index, "target_t": s.target_t, "frame_index": s.frame_index,
                        "t": round(s.t, 4), "timecode": C.format_timecode(s.t), "path": s.path}
                       for s in analysis.saved]
        scene = dict(metrics)
        scene["guardrail_flags"] = flags
        scene["thresholds"] = THRESHOLDS
        scene["frames"] = frames_meta
        C.write_json(pack / "scene_metrics.json", scene)
        C.write_json(pack / "audio_metrics.json", audio)
        C.write_json(pack / "subtitle_timeline.json", subtitles)
        C.write_json(pack / "visual_events.json", visual_events)

        hook_count = sum(1 for s in analysis.saved if s.kind == "hook")
        required = ["contact_sheet.jpg", "waveform.png", "spectrogram.png",
                    "scene_metrics.json", "audio_metrics.json", "subtitle_timeline.json", "visual_events.json"]
        if hook_count:
            required.insert(1, "hook_contact_sheet.jpg")
        if args.baseline:
            required.append("baseline_comparison.json")
        file_hashes = {}
        for p in sorted(pack.rglob("*")):
            if p.is_file() and "_tmp" not in p.parts and p.name != "manifest.json":
                file_hashes[rel(p, pack)] = C.sha256_file(p)
        pages = sorted(k for k in canaries if k.startswith("contact_pages/"))
        safe_pages = sorted(k for k in canaries if k.startswith("safezone_pages/"))
        ed_sheets = ["contact_sheet.jpg"] + (["hook_contact_sheet.jpg"] if hook_count else []) + pages
        manifest = {
            "pack_version": PACK_VERSION,
            "schema_version": C.SCHEMA_VERSION,
            "run_id": run_id,
            "iteration": args.iteration,
            "pack_nonce": pack_nonce,
            "test_mode": bool(args.canary_seed),
            "created_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
            "command_line": [sys.executable] + _sanitize_argv(sys.argv),
            "video": {
                "path": str(video), "sha256": C.sha256_file(video), "size_bytes": video.stat().st_size,
                "mtime": video.stat().st_mtime, "duration_s": round(analysis.duration, 4),
                "decoded_frames": analysis.frame_count, "width": analysis.width, "height": analysis.height,
                "fps": analysis.fps, "codec": info["video"]["codec"],
            },
            "probe": info,
            "audio": {"channels": (info.get("audio") or {}).get("channels"),
                      "sample_rate": (info.get("audio") or {}).get("sample_rate"),
                      "expect_mono": bool(args.expect_mono)},
            "inputs": {"episode_dir": str(episode_dir) if episode_dir else None,
                       "timeline": str(timeline_path) if timeline_path and timeline_path.exists() else None,
                       "stems_dir": str(stems_dir) if stems_dir and stems_dir.exists() else None,
                       "subtitles": args.subtitles},
            "params": {"frame_step": args.frame_step, "hook_frame_step": args.hook_frame_step,
                       "hook_duration": args.hook_duration, "page_size": args.page_size,
                       "analysis_hz": ANALYSIS_HZ},
            "safe_zone": safe_zone,
            "frame_count": {"frames": sum(1 for s in analysis.saved if s.kind == "frame"),
                            "hook_frames": hook_count},
            "canary_salt": canary_salt,
            "canary_hashes": canaries,
            "required_canaries": {
                "editorial": ed_sheets,
                "artifact_visual": safe_pages,
                "blind_ab": baseline_info["sheets"] if baseline_info else [],
            },
            "hard_flag_codes": sorted({f["code"] for f in flags if f["severity"] == "hard"}),
            "required_files": required,
            "file_sha256": file_hashes,
            "baseline": baseline_info,
        }
        missing = [r for r in required if not (pack / r).exists()]
        if missing:
            raise RuntimeError(f"pack incomplete, missing: {missing}")
        C.write_json(pack / "manifest.json", manifest)

        old_backup: Path | None = None
        if target_pack.exists():
            old_backup = target_pack.with_name(f".artifact_pack_old_{secrets.token_hex(6)}")
            os.replace(target_pack, old_backup)
        try:
            os.replace(pack, target_pack)
        except Exception:
            if old_backup and old_backup.exists() and not target_pack.exists():
                os.replace(old_backup, target_pack)
            raise
        if old_backup and old_backup.exists():
            shutil.rmtree(old_backup, ignore_errors=True)
    except Exception:
        shutil.rmtree(pack, ignore_errors=True)
        raise

    if sealed_payload is not None:
        C.write_json(sealed_path, sealed_payload)
    for rel_disp, kind in pending_disposables:
        register_disposable(run_dir, target_pack / rel_disp, kind, run_id)
    return target_pack


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Build the VEBAY V23 artifact/editorial QA pack from a real MP4.")
    p.add_argument("--video", required=True)
    p.add_argument("--baseline")
    p.add_argument("--output", required=True)
    p.add_argument("--run-id")
    p.add_argument("--iteration", type=int, default=1)
    p.add_argument("--frame-step", type=float, default=0.75)
    p.add_argument("--hook-frame-step", type=float, default=0.20)
    p.add_argument("--hook-duration", type=float, default=3.0)
    p.add_argument("--page-size", type=int, default=15)
    p.add_argument("--episode-dir")
    p.add_argument("--timeline")
    p.add_argument("--stems-dir")
    p.add_argument("--subtitles")
    p.add_argument("--canary-seed", help="TEST ONLY (requires VEBAY_QA_TEST_MODE=1): deterministic canaries.")
    p.add_argument("--expect-mono", action="store_true", help="Allow mono master audio by immutable pack policy.")
    p.add_argument("--force", action="store_true", help="Replace an existing artifact_pack directory.")
    args = p.parse_args(argv)
    for fname in ("frame_step", "hook_frame_step", "hook_duration"):
        if not math.isfinite(getattr(args, fname)):
            p.error(f"--{fname.replace('_', '-')} must be finite")
    if not (0.05 <= args.frame_step <= 5.0 and 0.05 <= args.hook_frame_step <= 1.0):
        p.error("frame steps out of range")
    if not (0.2 <= args.hook_duration <= 15.0):
        p.error("--hook-duration must be in 0.2..15.0")
    if not (1 <= args.page_size <= 60):
        p.error("--page-size must be in 1..60")
    if not 1 <= args.iteration <= C.MAX_ITERATIONS:
        p.error(f"--iteration must be 1..{C.MAX_ITERATIONS}")
    if args.run_id:
        try:
            C.validate_run_id(args.run_id)
        except ValueError as exc:
            p.error(str(exc))
    if args.canary_seed and not C.is_test_mode():
        p.error("--canary-seed is locked unless VEBAY_QA_TEST_MODE=1")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    pack = build_pack(args)
    manifest = C.load_json(pack / "manifest.json")
    print(json.dumps({"pack": str(pack), "video_sha256": manifest["video"]["sha256"],
                      "duration_s": manifest["video"]["duration_s"],
                      "frames": manifest["frame_count"], "hard_flags": manifest["hard_flag_codes"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
