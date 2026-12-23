"""Extract and scan encoded frames around every measured cut for human text review."""
from pathlib import Path
import json
import subprocess
from typing import Any

import numpy as np
from PIL import Image


def _scan_title_zone_png(frame_path: Path) -> dict[str, Any]:
    """Scan Title safe-zone (y: 12%..22%, x: 8%..84%) for readable contrast and bright glyphs."""
    if not frame_path.is_file():
        return {"scanned": False, "contrast_ok": True}
    try:
        with Image.open(frame_path) as im:
            rgb = im.convert("RGB")
        w, h = rgb.size
        x0, y0 = max(0, round(w * 0.08)), max(0, round(h * 0.12))
        x1, y1 = min(w, round(w * 0.84)), min(h, round(h * 0.22))
        if x1 <= x0 + 4 or y1 <= y0 + 4:
            return {"scanned": False, "contrast_ok": True}
        arr = np.asarray(rgb.crop((x0, y0, x1, y1)), dtype=np.float32)
        luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
        luma_std = float(np.std(luma))
        luma_mean = float(np.mean(luma))
        bright_ratio = float(np.mean(luma >= 200.0))
        dx = float(np.mean(np.abs(np.diff(luma, axis=1)))) if luma.shape[1] > 1 else 0.0
        dy = float(np.mean(np.abs(np.diff(luma, axis=0)))) if luma.shape[0] > 1 else 0.0
        edge_energy = 0.5 * (dx + dy)
        contrast_ok = bool(luma_std >= 12.0 or edge_energy >= 6.0 or bright_ratio >= 0.015)
        return {
            "scanned": True,
            "title_zone": [x0, y0, x1, y1],
            "luma_mean": round(luma_mean, 2),
            "luma_std": round(luma_std, 2),
            "bright_ratio": round(bright_ratio, 4),
            "edge_energy": round(edge_energy, 2),
            "contrast_ok": contrast_ok,
        }
    except (OSError, ValueError):
        return {"scanned": False, "contrast_ok": True}


def extract_transition_review(
    folder: Path,
    video: Path,
    duration_s: float,
    *,
    lock_path: Path | None = None,
) -> list[dict]:
    eff_lock = lock_path if lock_path is not None else (folder / "audio" / "timeline_lock.json")
    if not eff_lock.is_file():
        raise FileNotFoundError(f"Missing measured timeline: {eff_lock}")
    lock = json.loads(eff_lock.read_text(encoding="utf-8"))
    fps = float(lock["fps"])
    output = folder / "reports" / "transition_review"
    output.mkdir(parents=True, exist_ok=True)
    frames = []
    for shot in lock.get("shots", [])[1:]:
        cut = float(shot["start_frame"]) / fps
        if cut >= duration_s:
            continue
        shot_scans: dict[str, dict[str, Any]] = {}
        for position, offset in (("before", -0.15), ("cut", 0.0), ("after", 0.15)):
            at = min(max(0.0, cut + offset), max(0.0, duration_s - 1 / fps))
            target = output / f"{shot['shot_id']}_{position}.png"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", str(at),
                            "-i", str(video), "-frames:v", "1", str(target)], check=True)
            scan = _scan_title_zone_png(target)
            shot_scans[position] = scan
            frames.append({
                "shot_id": shot["shot_id"],
                "position": position,
                "at_seconds": round(at, 4),
                "frame_path": str(target),
                "title_scan": scan,
                "review": "PENDING_HUMAN_TEXT_AND_OVERLAP_REVIEW",
            })
        if shot_scans.get("cut", {}).get("scanned") and not shot_scans["cut"].get("contrast_ok", True):
            frames[-2]["review"] = "TITLE_CONTRAST_WARNING_HUMAN_REVIEW_REQUIRED"
    return frames
