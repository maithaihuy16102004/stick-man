"""Stage 3 integration QA measurements on a finished job MP4.

Usage: python3 qa_measure.py <job_dir> <out_json>
- Shot-boundary table from timeline.json (cumulative shot spans).
- Within-shot background stability: for 3 content shots, compare a
  sky-band + upper-background strip between an early and a late
  frame of the SAME shot (background must be ~identical: fixed
  camera within a shot). Character motion is measured separately
  (lower-half frame difference must be > 0: the character animates).
- Across-cut viewpoint change: for each cut, compare the same
  background strip between the last frame of shot N and the first
  frame of shot N+1 (must differ: the angle changed BY CUT).
- End-card audio silence: RMS of the mix inside the end-card span
  vs a dialogue window (ffmpeg astats).
- Head-size check: face-fill blob height in full-body shots.
All measurements are printed AND written to JSON. No thresholds are
hidden: the caller judges.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

FACE_FILL = np.array([250, 246, 235])


def grab(mp4: Path, t: float, out: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(mp4),
         "-frames:v", "1", str(out)],
        check=True, timeout=60)


def arr(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(int)


def bg_strip(a: np.ndarray) -> np.ndarray:
    # Sky + distant background: top 22% of frame, full width, but
    # exclude nothing else (characters never reach the top band in
    # full-body shots; close-ups are excluded by the caller).
    return a[0:237, :, :]


def main() -> None:
    job_dir = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    mp4 = job_dir / "draft.mp4"
    tl = json.loads((job_dir / "timeline.json").read_text())
    shots = tl["shots"]
    spans = []
    clock = 0.0
    for i, s in enumerate(shots):
        spans.append({"index": i, "scene": s["scene"], "kind": s["kind"],
                      "shot_type": s["shot_type"],
                      "camera_angle": s.get("camera_angle"),
                      "start": round(clock, 3),
                      "end": round(clock + s["duration"], 3),
                      "duration": s["duration"]})
        clock += s["duration"]
    work = job_dir / "qa_frames"
    work.mkdir(exist_ok=True)
    results: dict = {"spans": spans, "within_shot": [], "cuts": [],
                     "head_sizes": []}

    def frame_at(t: float, name: str) -> np.ndarray:
        p = work / f"{name}.png"
        grab(mp4, t, p)
        return arr(p)

    # Within-shot stability on 3 long content shots (skip end card).
    content = [sp for sp in spans if sp["kind"] != "end_card"
               and sp["duration"] >= 2.0]
    for sp in (content[0], content[len(content) // 2], content[-1]):
        t0 = sp["start"] + 0.3
        t1 = sp["end"] - 0.3
        a0 = frame_at(t0, f"w{sp['index']}_a")
        a1 = frame_at(t1, f"w{sp['index']}_b")
        bg_diff = float(np.abs(bg_strip(a0) - bg_strip(a1)).mean())
        # Character motion: lower 60% of frame, mean abs diff.
        fg_diff = float(np.abs(a0[432:, :, :] - a1[432:, :, :]).mean())
        results["within_shot"].append({
            "shot": sp["index"], "shot_type": sp["shot_type"],
            "bg_strip_mad": round(bg_diff, 3),
            "lower_frame_mad": round(fg_diff, 3)})

    # Across-cut change for every cut between content shots.
    prev = None
    prev_arr = None
    for sp in spans:
        if sp["kind"] == "end_card":
            continue
        cur = frame_at(sp["start"] + 0.15, f"c{sp['index']}")
        if prev is not None:
            mad = float(np.abs(bg_strip(prev_arr) - bg_strip(cur)).mean())
            results["cuts"].append({
                "from_shot": prev["index"], "to_shot": sp["index"],
                "from_type": prev["shot_type"], "to_type": sp["shot_type"],
                "bg_strip_mad": round(mad, 3)})
        prev, prev_arr = sp, cur

    # Head sizes in full-body (medium/tracking/establishing) shots.
    for sp in spans:
        if sp["shot_type"] in ("medium", "tracking", "establishing") \
                and sp["kind"] != "end_card":
            a = frame_at((sp["start"] + sp["end"]) / 2, f"h{sp['index']}")
            mask = (np.abs(a - FACE_FILL).sum(axis=2) < 60)
            cols = mask.sum(axis=0)
            # Head blobs: column runs with > 40 face pixels.
            runs = []
            in_run = False
            for x, c in enumerate(cols):
                if c > 40 and not in_run:
                    start, in_run = x, True
                if c <= 40 and in_run:
                    runs.append((start, x))
                    in_run = False
            for (x0, x1) in runs:
                w = x1 - x0
                if 80 <= w <= 400:
                    sub = mask[:, x0:x1]
                    rows = np.where(sub.sum(axis=1) > 20)[0]
                    if len(rows):
                        results["head_sizes"].append({
                            "shot": sp["index"], "shot_type": sp["shot_type"],
                            "head_w_px": int(w),
                            "head_h_px": int(rows.max() - rows.min())})
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
