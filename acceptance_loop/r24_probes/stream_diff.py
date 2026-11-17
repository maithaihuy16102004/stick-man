"""Thresholded streaming frame-diff: R24 render vs R23 baseline.
Compares decoded frames one at a time (no buffering; sliding window
is unnecessary for aligned same-length videos). A frame counts as
DIFFERENT when >200 pixels deviate by >30 (any channel) -- this
filters H.264 re-encode noise (max dev 9, R23 lesson). Reports the
share of differing frames + the first/last differing frame index,
which proves the render is fresh code (stale = 0 differing frames)
and localizes the change.
"""
import subprocess
import sys

import numpy as np

W, H = 1920, 1080
FRAME = W * H * 3


def frames(path):
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo",
         "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    while True:
        buf = proc.stdout.read(FRAME)
        if len(buf) < FRAME:
            break
        yield np.frombuffer(buf, dtype=np.uint8).reshape(H, W, 3)
    proc.wait()


def main(a_path, b_path):
    n = diff = 0
    first = last = None
    max_px = 0
    ga, gb = frames(a_path), frames(b_path)
    for fa in ga:
        try:
            fb = next(gb)
        except StopIteration:
            print("B SHORTER at frame", n)
            break
        dev = np.abs(fa.astype(np.int16) - fb.astype(np.int16)).max(axis=2)
        npx = int((dev > 30).sum())
        max_px = max(max_px, npx)
        if npx > 200:
            diff += 1
            if first is None:
                first = n
            last = n
        n += 1
    extra = sum(1 for _ in gb)
    print(f"frames compared: {n}, differing: {diff} "
          f"({100.0 * diff / max(n, 1):.1f}%), max changed px: {max_px}")
    print(f"first differing frame: {first}, last: {last}, "
          f"extra frames in B: {extra}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
