"""Round-4 motion verification: spy on draw_character_v4 through a
product-path _render_shot and prove blinks / mutual gaze / listener
nods happen per frame. Params ARE the drawn geometry's source."""
import json, tempfile
from pathlib import Path
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot, plan_shots
import ai_clip_studio.product_renderer as pr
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
# Pick a narration establishing shot with >= 3s and >= 2 cast.
target = None
for s in shots:
    if (s.get("directive_shot_id") == "SC01_SH01"
            and s["shot_type"] == "establishing"):
        target = s
        break
print("shot:", target["directive_shot_id"], target["shot_type"],
      round(target["duration"], 2), "speaker:", target.get("speaker"),
      "cast:", target.get("cast"))

records = []
orig = pr.draw_character_v4
def spy(draw, char, expression="neutral", view="profile", palette=None,
        expression_blend=None, gaze=None, hand_grips=None):
    params = expression if isinstance(expression, dict) else None
    records.append({"name": char.name, "gaze": gaze,
                    "eye_h": params.get("eye_h") if params else None,
                    "expr": expression if isinstance(expression, str) else "params",
                    "head_look": char.pose.get("head_look")})
    return orig(draw, char, expression=expression, view=view,
                palette=palette, expression_blend=expression_blend,
                gaze=gaze, hand_grips=hand_grips)
pr.draw_character_v4 = spy
try:
    with tempfile.TemporaryDirectory() as tmp:
        res = _render_shot({"shot": target, "package": package, "out_dir": tmp})
finally:
    pr.draw_character_v4 = orig

from collections import defaultdict
by_name = defaultdict(list)
for r in records:
    by_name[r["name"]].append(r)
for name, rs in by_name.items():
    gazes = [r["gaze"] for r in rs if r["gaze"]]
    eye_hs = [r["eye_h"] for r in rs if r["eye_h"] is not None]
    looks = [r["head_look"] for r in rs if r["head_look"] is not None]
    print(f"== {name}: frames={len(rs)} gaze_frames={len(gazes)} "
          f"gaze_sample={gazes[0] if gazes else None} "
          f"eye_h_min={min(eye_hs) if eye_hs else None} "
          f"eye_h_max={max(eye_hs) if eye_hs else None} "
          f"head_look_range={(max(looks)-min(looks)) if looks else None:.3f}" if looks else
          f"== {name}: frames={len(rs)} gaze_frames={len(gazes)} eye_h n/a")
    if eye_hs:
        dips = sum(1 for e in eye_hs if e < 0.5)
        print(f"   blink-dip frames (eye_h<0.5): {dips}")
