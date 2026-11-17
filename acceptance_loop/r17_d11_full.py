"""R17-1 verification: render Loop 02 shot #3 FULL, measure head
visibility across the run, and save frames for viewing."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

AGENT = Path.home() / "workspace" / "agent"
sys.path.insert(0, str(AGENT))
OUT = Path.home() / "workspace" / "acceptance_loop" / "r17_d11_full"
OUT.mkdir(parents=True, exist_ok=True)

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.animation.character_art import STYLE_LOCK

JOB = AGENT / "jobs" / "req_b0fe5da148b7"
text = (AGENT / "examples" / "loop_test_02_brass_key.studio.md").read_text(encoding="utf-8")
package = adapt_document(parse_studio_script_v1(text))
timeline = json.loads((JOB / "timeline.json").read_text(encoding="utf-8"))
shots = timeline["shots"]
starts, _t = {}, 0.0
for s in shots:
    starts[id(s)] = _t
    _t += float(s["duration"])
spans = {}
for s in shots:
    sid = s.get("directive_shot_id")
    if sid:
        st, en = starts[id(s)], starts[id(s)] + float(s["duration"])
        spans[sid] = [min(spans[sid][0], st), max(spans[sid][1], en)] if sid in spans else [st, en]
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}
shot = dict(shots[3])
shot["index"] = 3
shot["start_sec"] = starts[id(shots[3])]
rep = _render_shot({"shot": shot, "package": package,
                    "out_dir": str(OUT), "still_only": False})
crop = (rep["crop_anchor"] or {})["crop_rect"]
x0, y0, x1, y1 = [float(v) for v in crop]
sx, sy = 1920.0 / (x1 - x0), 1080.0 / (y1 - y0)
print("crop:", crop, "frames:", len(list((OUT / "shot_003").glob("f*.png"))))
print("joints head:", rep["joints_last_frame"]["An"]["head"])

# Head annulus face-fill on every 12th frame, using the LAST-frame
# head as the anchor is wrong while she runs -- instead measure the
# face-fill inside a FIXED screen band where her head travels is
# also wrong. Robust proxy: for each sampled frame, find the head
# disc (largest near-white coherent blob in the upper half) and
# report its area; occlusion by the trunk would cut it.
_hex = STYLE_LOCK["face_fill"].lstrip("#")
face = np.array([int(_hex[i:i + 2], 16) for i in (0, 2, 4)], dtype=int)
for f in sorted((OUT / "shot_003").glob("f*.png"))[::12]:
    a = np.asarray(Image.open(f).convert("RGB")).astype(int)
    mask = (np.abs(a - face).sum(axis=2) < 40)
    upper = mask[:550, :]
    # largest connected component via simple flood on downsampled mask
    small = upper[::4, ::4]
    seen = np.zeros_like(small, dtype=bool)
    best = 0
    ys, xs = np.where(small & ~seen)
    # BFS over components (small grid, fine)
    from collections import deque
    H, W = small.shape
    for yy, xx in zip(ys.tolist(), xs.tolist()):
        if seen[yy, xx]:
            continue
        q = deque([(yy, xx)])
        seen[yy, xx] = True
        n = 0
        while q:
            cy, cx = q.popleft()
            n += 1
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < H and 0 <= nx < W and small[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        best = max(best, n)
    print(f.name, "head-blob px(downsampled):", best)
print("saved to", OUT)
