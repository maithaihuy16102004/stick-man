"""R20-D1 A/B: shot #17 with the swept head-separation pass ON
(variant A, delivered R19 behaviour) vs OFF (variant B: the
pass sees only the static range, so it moves nobody).
Saves both stills + head-overlap and lamp-region numbers.
"""
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

import ai_clip_studio.product_renderer as pr
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.tests.test_cue_coverage_round18 import (
    _delivered_shot,
)

OUT = Path("/home/hatch/workspace/acceptance_loop/r20_d1_stills")
OUT.mkdir(exist_ok=True)
FACE = np.array([247, 243, 232])


def _discs(path):
    arr = np.asarray(Image.open(path).convert("RGB")).astype(int)
    m = (np.abs(arr - FACE).sum(axis=2) < 40)
    lab, n = ndi.label(m)
    out = []
    for k in range(1, n + 1):
        ys, xs = np.nonzero(lab == k)
        if len(xs) >= 3000:
            out.append((round(xs.mean(), 1), round(ys.mean(), 1),
                        round((xs.max() - xs.min()) / 2, 1), len(xs)))
    return sorted(out), arr


def _run(tag, patch):
    package, shot = _delivered_shot(17, job="req_db6a67ff9ca3")
    with tempfile.TemporaryDirectory() as tmp:
        if patch:
            with mock.patch.object(
                    pr, "_swept_head_range",
                    lambda w, sx, d, gh, legacy_end=None: (sx, sx)):
                res = _render_shot({"shot": shot, "package": package,
                                    "out_dir": tmp, "still_only": True})
        else:
            res = _render_shot({"shot": shot, "package": package,
                                "out_dir": tmp, "still_only": True})
        still = Path(tmp) / "shot_017" / "still.png"
        Image.open(still).save(OUT / f"{tag}.png")
    discs, arr = _discs(OUT / f"{tag}.png")
    # Lamp shade region (projected centre 859.6, 356.1 in the
    # identity crop): mean colour + face-fill fraction.
    region = arr[300:420, 800:920]
    face_frac = float(
        (np.abs(region - FACE).sum(axis=2) < 40).mean())
    print(tag, "head_clearance:", res.get("head_clearance"))
    print(tag, "discs:", discs)
    print(tag, "shade-region mean:", region.mean(axis=(0, 1)).round(1),
          "face_frac:", round(face_frac, 3))


_run("A_pass_on", patch=False)
_run("B_pass_off", patch=True)
print("stills in", OUT)
