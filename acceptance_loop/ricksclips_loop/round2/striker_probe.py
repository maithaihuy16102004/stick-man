"""Round-5 striker staging: render the Loop 01 hammer-strike shot,
measure hand-to-anvil distance at strike moments, save frames."""
import json, tempfile, math
from pathlib import Path
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot, plan_shots
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

JOB = Path.home() / "workspace/agent/jobs/req_763858905567"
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
strikes = [e for e in events
           if (e.get("required_pose") or {}).get("primitive") == "hammer_strike"]
print("strike events:", [(e["shot_id"], e.get("actor_id"),
      round(e["start_time"], 2), round(e["end_time"], 2)) for e in strikes])
did = strikes[0]["shot_id"]
target = next(s for s in shots if s.get("directive_shot_id") == did
              and s["start_sec"] <= strikes[0]["start_time"] < s["start_sec"] + s["duration"])
print("shot:", did, target["shot_type"], "start", target["start_sec"], "dur", round(target["duration"], 2))
out = Path.home() / "workspace/acceptance_loop/ricksclips_loop/round2/striker_proof"
out.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    res = _render_shot({"shot": target, "package": package, "out_dir": tmp})
    frames = sorted(Path(tmp).rglob("*.png"))
    print("frames:", len(frames), "staging:", res.get("anvil_staging", res.keys()))
    # Save mid-strike frames: strike moments from hammer_strike_times.
    from ai_clip_studio.animation.primitives import hammer_strike_times, HAMMER_CYCLE_SEC
    ev = strikes[0]
    local_start = ev["start_time"] - target["start_sec"]
    dur = ev["end_time"] - ev["start_time"]
    cycles = max(1, int(round(dur / HAMMER_CYCLE_SEC)))
    times = [local_start + t for t in hammer_strike_times(dur, cycles)]
    print("strike moments (local):", [round(t, 2) for t in times])
    for k, t in enumerate(times[:3]):
        fi = max(0, min(len(frames) - 1, int(round(t * 24))))
        import shutil
        shutil.copy(frames[fi], out / f"strike_{k}_t{t:.2f}.png")
    shutil.copy(frames[len(frames)//2], out / "mid.png")
print("saved to", out)
