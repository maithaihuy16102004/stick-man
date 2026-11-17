"""R17 item-2 frame verification: stills for the affected Loop 02 shots."""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

AGENT = Path("/home/hatch/workspace/agent")
JOB = AGENT / "jobs" / "req_b0fe5da148b7"
OUT = Path("/home/hatch/workspace/acceptance_loop/r17_item2_stills")

text = (AGENT / "examples" / "loop_test_02_brass_key.studio.md").read_text(
    encoding="utf-8")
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
        spans[sid] = [min(spans[sid][0], st), max(spans[sid][1], en)] \
            if sid in spans else [st, en]
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {
    "events": events, "unsupported": unsupported,
    "spans_supplied": True, "compile_error": None}
for i, sh in enumerate(shots):
    sh["index"] = i
    sh["start_sec"] = starts[id(sh)]

for idx in (0, 4, 11, 14, 17, 22):
    sh = shots[idx]
    out = OUT / f"shot_{idx:03d}"
    out.mkdir(parents=True, exist_ok=True)
    _render_shot({"shot": sh, "package": package,
                  "out_dir": str(out), "still_only": True})
    print(idx, sh.get("directive_shot_id"), sh.get("kind"),
          "->", out / f"shot_{idx:03d}" / "still.png")
