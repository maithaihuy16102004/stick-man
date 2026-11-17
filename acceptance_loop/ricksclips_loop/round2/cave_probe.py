"""Reproduce the Loop 01 cave shots (SC03_SH01 OTS + reaction
segment) through _render_shot with the PRODUCTION line durations,
so the planner segmentation matches the delivered draft. Dumps the
render records + mid-frames for diagnosis."""
import json
import tempfile
from pathlib import Path

from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot, plan_shots
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

OUT = Path.home() / "workspace/acceptance_loop/ricksclips_loop/round2/cave_probe"
OUT.mkdir(parents=True, exist_ok=True)
JOB = Path.home() / "workspace/agent/jobs/req_1a67b15fbcda"

tl = json.loads((JOB / "timeline.json").read_text(encoding="utf-8"))
lines = [{"line_index": ln["line_index"], "duration": ln["duration"]}
         for ln in tl["lines"]]
print("line durations:", [(l["line_index"], round(l["duration"], 2)) for l in lines])

text = Path("examples/loop_test_01_fire_stone.studio.md").read_text(encoding="utf-8")
package = adapt_document(parse_studio_script_v1(text))
shots = plan_shots(package, lines)
for i, s in enumerate(shots):
    s["index"] = i
spans = {}
clock = 0.0
for s in shots:
    did = s.get("directive_shot_id")
    if did:
        span = spans.setdefault(str(did), [clock, clock])
        span[1] = clock + float(s["duration"])
    clock += float(s["duration"])
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {
    "events": events, "unsupported": unsupported,
    "spans_supplied": True, "compile_error": None,
}

for s in shots:
    if s.get("directive_shot_id") not in ("SC03_SH01", "SC03_SH02"):
        continue
    print("==", s["directive_shot_id"], "seg", s.get("segment_index"),
          "type", s["shot_type"], "speaker", s.get("speaker"),
          "dur", round(float(s["duration"]), 2))
    with tempfile.TemporaryDirectory() as tmp:
        r = _render_shot({"shot": s, "package": package, "out_dir": tmp})
        frames = sorted(Path(tmp).rglob("*.png"))
        mid = frames[len(frames) // 2]
        fname = f"{s['directive_shot_id']}_seg{s.get('segment_index')}_{s['shot_type']}.png"
        (OUT / fname).write_bytes(mid.read_bytes())
        print("  frames:", len(frames), "->", fname)
        print("  camera:", [round(v, 2) for v in r["camera_position"]],
              "applied_scale:", r.get("applied_scale"),
              "anchor_tier:", r.get("anchor_tier"))
        print("  crop_anchor:", r.get("crop_anchor"))
        print("  character_boxes:", r.get("character_boxes"))
        print("  crop_notes:", r.get("crop_notes"))
