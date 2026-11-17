"""W8 independent camera audit, Phase A: the delivered Ep1 v2 frames.

Measures, with camera_planner's own helpers, on the actual rendered
PNG frames under jobs/req_c4f037b79499/frames/shot_XXX/ (NOT the MP4,
no re-encode loss):
  1. within-shot fixed camera: sky-band MAD ~0 while the lower frame
     changes (character animates);
  2. cut MAD at every shot boundary: a real viewpoint change reads
     large; a repeated framing reads ~0;
  3. pairwise first-frame MAD: which rendered shots share (near-)
     identical framing, to check the accounting's repeated-framing
     flags against frame evidence.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/video-16x9-v2")

from PIL import Image  # noqa: E402

from ai_clip_studio.camera_planner import (  # noqa: E402
    frame_mad, sky_band_mad)

JOB = Path("/home/hatch/workspace/video-16x9-v2/jobs/req_c4f037b79499")
OUT = Path("/home/hatch/workspace/acceptance_loop/camera_audit")
OUT.mkdir(parents=True, exist_ok=True)

LOWER_HALF = (0, 540, 1920, 1080)


def load(shot_idx: int, frame_idx: int) -> Image.Image:
    path = JOB / "frames" / f"shot_{shot_idx:03d}" / f"f{frame_idx:04d}.png"
    return Image.open(path).convert("RGB")


def main() -> None:
    motion = json.loads((JOB / "frames" / "motion_report.json").read_text())
    shots = sorted(motion["shots"], key=lambda r: r["index"])
    print(f"{len(shots)} shots, {motion['total_frames']} frames")

    within = []
    for rep in shots:
        idx, n = rep["index"], rep["n_frames"]
        if n < 3:
            continue
        first, mid, last = load(idx, 0), load(idx, n // 2), load(idx, n - 1)
        within.append({
            "shot": idx, "scene": rep["scene"],
            "shot_type": rep["shot_type"],
            "sky_first_mid": round(sky_band_mad(first, mid), 3),
            "sky_first_last": round(sky_band_mad(first, last), 3),
            "lower_first_mid": round(frame_mad(first, mid, LOWER_HALF), 3),
            "lower_first_last": round(frame_mad(first, last, LOWER_HALF), 3),
        })
    for row in within:
        print("within shot %(shot)2d %(shot_type)-18s sky %(sky_first_mid)6.3f/"
              "%(sky_first_last)6.3f  lower %(lower_first_mid)6.3f/"
              "%(lower_first_last)6.3f" % row)

    cuts = []
    for a, b in zip(shots, shots[1:]):
        last_a = load(a["index"], a["n_frames"] - 1)
        first_b = load(b["index"], 0)
        cuts.append({
            "boundary": f"{a['index']}->{b['index']}",
            "scenes": f"{a['scene']}->{b['scene']}",
            "types": f"{a['shot_type']}->{b['shot_type']}",
            "cut_mad": round(frame_mad(last_a, first_b), 3),
        })
    for row in cuts:
        print("cut %(boundary)-7s %(scenes)-5s %(types)-32s MAD %(cut_mad)7.3f"
              % row)

    firsts = {rep["index"]: load(rep["index"], 0) for rep in shots}
    pairs = []
    indices = sorted(firsts)
    for i, a in enumerate(indices):
        for b in indices[i + 1:]:
            mad = frame_mad(firsts[a], firsts[b])
            if mad < 5.0:
                pairs.append({"shots": [a, b], "mad": round(mad, 3)})
    print("near-identical first-frame pairs (MAD < 5.0):", pairs)

    (OUT / "phase_a_v2_frames.json").write_text(json.dumps(
        {"within_shot": within, "cuts": cuts, "identical_pairs": pairs},
        indent=2), encoding="utf-8")
    print("wrote phase_a_v2_frames.json")


if __name__ == "__main__":
    main()
