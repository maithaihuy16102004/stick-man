"""Save a blink strip: frames around Linh's first scheduled blink in
SC01_SH01, cropped on her face, plus the full frames."""
import json, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot, plan_shots, _shot_action_events
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

JOB = Path.home() / "workspace/agent/jobs/req_b3aad2858eb6"
tl = json.loads((JOB / "timeline.json").read_text(encoding="utf-8"))
lines = [{"line_index": ln["line_index"], "duration": ln["duration"]}
         for ln in tl["lines"]]
text = Path("examples/loop_test_01_fire_stone.studio.md").read_text(encoding="utf-8")
package = adapt_document(parse_studio_script_v1(text))
shots = plan_shots(package, lines)
for i, s in enumerate(shots):
    s["index"] = i
spans = {s["directive_shot_id"]: (s["start_sec"], s["start_sec"] + s["duration"])
         for s in shots if s.get("directive_shot_id")}
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}
target = next(s for s in shots if s.get("directive_shot_id") == "SC01_SH01"
              and s["shot_type"] == "establishing")
_, _, _, blinks, _, _ = _shot_action_events(package, target, target["duration"])
print("blink schedules:", blinks)
bt = blinks["Linh"][0]
print("Linh first blink at local t =", bt)
with tempfile.TemporaryDirectory() as tmp:
    res = _render_shot({"shot": target, "package": package, "out_dir": tmp})
    frames = sorted(Path(tmp).rglob("*.png"))
    print("frames:", len(frames))
    # Frame index = round(t * 24); blink dip midpoint at bt + 0.06.
    picks = {"open (t=bt-0.25)": bt - 0.25, "closing (bt+0.03)": bt + 0.03,
             "closed (bt+0.06)": bt + 0.06, "open (bt+0.25)": bt + 0.25}
    out = Path.home() / "workspace/acceptance_loop/ricksclips_loop/round2/life_proof"
    out.mkdir(parents=True, exist_ok=True)
    # Face crop: Linh's head is upper-left in this establishing shot;
    # use the full frame scaled + a fixed face-region crop found from
    # the first frame's bright head blob is overkill -- crop the
    # region where Linh's head reads in the earlier probe frame.
    strip = Image.new("RGB", (4 * 480, 300), (30, 30, 34))
    d = ImageDraw.Draw(strip)
    for i, (label, t) in enumerate(picks.items()):
        fi = max(0, min(len(frames) - 1, int(round(t * 24))))
        im = Image.open(frames[fi])
        crop = im.crop((480, 120, 960, 420)).resize((480, 300))
        strip.paste(crop, (i * 480, 0))
        d.text((i * 480 + 10, 280), label, fill=(240, 240, 240))
    strip.save(out / "blink_strip.png")
    print("strip saved")
