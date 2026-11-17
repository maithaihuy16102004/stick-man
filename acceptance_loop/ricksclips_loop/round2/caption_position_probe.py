"""Burn caption-position candidates (0.88 / 0.86 / 0.84) on three
Ep1 shots of distinct framings; read the frames to choose."""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path.home() / "workspace/agent"))
from PIL import Image
from ai_clip_studio import subtitles as subs
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot, plan_shots
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

OUT = Path.home() / "workspace/acceptance_loop/ricksclips_loop/round2/caption_position"
text = (Path.home() / "workspace/agent/examples/hitler_ep01_munich_1914.studio.md").read_text(encoding="utf-8")
package = adapt_document(parse_studio_script_v1(text))
shots = plan_shots(package, [{"line_index": i + 1, "duration": 1.0} for i in range(9)])
for i, s in enumerate(shots):
    s["index"] = i
spans, clock = {}, 0.0
for s in shots:
    did = s.get("directive_shot_id")
    if did:
        span = spans.setdefault(str(did), [clock, clock])
        span[1] = clock + float(s["duration"])
    clock += float(s["duration"])
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}
# pick one shot per framing type with spoken text
picks = {}
for s in shots:
    t = s.get("shot_type")
    if s.get("text") and t in ("medium", "establishing", "over_the_shoulder") and t not in picks:
        picks[t] = s
print("picks:", {k: (v.get("directive_shot_id"), v.get("shot_type")) for k, v in picks.items()})
for pos in (0.88, 0.86, 0.84):
    subs.CAPTION_SAFE_BOTTOM = pos
    for name, shot in picks.items():
        with tempfile.TemporaryDirectory() as tmp:
            res = _render_shot({"shot": shot, "package": package, "out_dir": tmp})
            frames = sorted(Path(tmp).rglob("*.png"))
            mid = frames[len(frames) // 2]
            Image.open(mid).save(OUT / f"{name}_{pos}.png")
            print(name, pos, "frames:", len(frames), "->", mid.name)
print("done")
