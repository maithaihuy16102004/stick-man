"""R11-5 strip verification: full _render_shot of delivered shot
#14 (Linh happy arcs, weakest gaze), then a 5-cell strip of
fixed 1x crops around her head. Read: arcs must sit at clearly
different positions across cells (fixations), not drift subtly.
"""
import json, sys
from pathlib import Path
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.action_compiler import compile_actions

JOB = Path("/home/hatch/workspace/agent/jobs/req_112d2037105e")
script = Path("/home/hatch/workspace/agent/examples/loop_test_01_fire_stone.studio.md").read_text()
package = adapt_document(parse_studio_script_v1(script))
timeline = json.loads((JOB / "timeline.json").read_text())
shots = timeline["shots"]
starts = {}
_t = 0.0
for s in shots:
    starts[id(s)] = _t
    _t += float(s["duration"])
spans = {}
for s in shots:
    sid = s.get("directive_shot_id")
    if sid:
        st = starts[id(s)]
        en = st + float(s["duration"])
        spans[sid] = [st, max(spans[sid][1], en)] if sid in spans else [st, en]
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}

idx = 14
out = Path("/home/hatch/workspace/acceptance_loop/r12_delivered_shot14")
out.mkdir(parents=True, exist_ok=True)
shot = dict(shots[idx])
shot["index"] = idx
shot["start_sec"] = starts[id(shots[idx])]
res = _render_shot({"shot": shot, "package": package,
                    "out_dir": out, "still_only": False})
(out / "result.json").write_text(json.dumps(res, indent=1, default=str))
frames = sorted(out.rglob("f*.png"))
print("n_frames:", len(frames), "names:", list(res["grip_telemetry"][0]["hands"].keys()))

from PIL import Image, ImageDraw
tele = {e["frame"]: e["hands"] for e in res["grip_telemetry"]}
mid = len(frames) // 2
# Linh: first name in telemetry order; confirm via speaker/cast below.
name = "Linh"
h = tele[mid][name]
cx, cy = h["head"]
r = h["head_r"]
print("Linh mid head:", cx, cy, "r:", r)
box = (int(cx - 1.3 * r), int(cy - 1.3 * r), int(cx + 1.3 * r), int(cy + 1.3 * r))
cells = []
picks = [5, 25, 45, 65, 80]
for fi in picks:
    f = frames[fi]
    cells.append(Image.open(f).crop(box))
W, H = cells[0].size
strip = Image.new("RGB", (W * 5 + 40, H + 30), (255, 255, 255))
d = ImageDraw.Draw(strip)
for i, c in enumerate(cells):
    strip.paste(c, (i * (W + 10), 30))
    d.text((i * (W + 10) + 5, 8), f"f{picks[i]}", fill=(0, 0, 0))
strip.save("/home/hatch/workspace/acceptance_loop/r11_gaze_s14_strip_1x.png")
# 2x version for comparison with R10 strips.
strip2 = Image.new("RGB", (W * 2 * 5 + 40, H * 2 + 30), (255, 255, 255))
d2 = ImageDraw.Draw(strip2)
for i, c in enumerate(cells):
    strip2.paste(c.resize((W * 2, H * 2), Image.LANCZOS), (i * (W * 2 + 10), 30))
    d2.text((i * (W * 2 + 10) + 5, 8), f"f{picks[i]}", fill=(0, 0, 0))
strip2.save("/home/hatch/workspace/acceptance_loop/r11_gaze_s14_strip_2x.png")
print("DONE")
