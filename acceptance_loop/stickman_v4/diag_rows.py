"""Diagnostic: print ink runs per row to understand reference structure."""
import numpy as np
from PIL import Image
from pathlib import Path

img = Image.open(Path.home() / "workspace/user/media_library/image/image.png").convert("RGB")
arr = np.asarray(img).astype(np.float32)
lum = arr.mean(axis=2)
ink = lum < 150

def runs(row):
    out, s = [], None
    for x, v in enumerate(row):
        if v and s is None:
            s = x
        elif not v and s is not None:
            out.append((s, x - 1))
            s = None
    if s is not None:
        out.append((s, len(row) - 1))
    return out

for y in range(120, 920, 20):
    rs = runs(ink[y])
    print(f"y={y:3d}: {[(a, b, b - a + 1) for a, b in rs]}")
