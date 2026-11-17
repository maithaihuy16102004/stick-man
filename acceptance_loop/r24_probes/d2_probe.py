"""R24-D2 probe: re-plan Loop 02 with the staging-from-events rule and
render the SC06_SH03 front shot + the SC06_SH01 ECU to verify:
(1) Chú Sáu is staged in the SH03 shot (4 characters, wave visible);
(2) the SH03 action-lead fragment no longer merges into the ECU
    (different casts) so the ECU keeps its R22 duration/tightness.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.product_renderer import _render_shot, plan_shots
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

AGENT = Path("/home/hatch/workspace/agent")
JOB = AGENT / "jobs" / "req_0d211163cdd4"
OUT = Path("/home/hatch/workspace/acceptance_loop/r24_probes/d2_shot26")
OUT.mkdir(parents=True, exist_ok=True)

text = (AGENT / "examples" / "loop_test_02_brass_key.studio.md").read_text(
    encoding="utf-8")
pkg = adapt_document(parse_studio_script_v1(text))
# The render reads compiled events from package["compiled_actions"]
# (product_flow attaches it from the action compile). Without it,
# every event window is empty and all characters idle -- the probe
# must carry the real compile or it proves nothing about motion.
pkg["compiled_actions"] = json.loads(
    (JOB / "action_events.json").read_text(encoding="utf-8"))
graph = json.loads((JOB / "scene_graph.json").read_text(encoding="utf-8"))
job_tl = json.loads((JOB / "timeline.json").read_text(encoding="utf-8"))
timeline = [{"line_index": l["line_index"], "duration": l["duration"]}
            for l in job_tl["lines"]]

shots = plan_shots(pkg, timeline, scene_graph=graph)
print(f"planned shots: {len(shots)} "
      f"(R23 job had {len(job_tl['shots'])})")
for i, s in enumerate(shots):
    if s["scene"] == 6:
        print(f"  idx={i} dir={s.get('directive_shot_id')} "
              f"kind={s['kind']} type={s['shot_type']} "
              f"dur={s['duration']:.2f} visible={s['visible']} "
              f"actor={s.get('actor')} ev={s.get('event_ids')}")
json.dump(shots, open(OUT / "plan.json", "w", encoding="utf-8"),
          indent=1, ensure_ascii=False)

# Render the SH03 spoken shot and the SH01 ECU, full frames.
targets = {}
for i, s in enumerate(shots):
    did = s.get("directive_shot_id")
    if did == "SC06_SH03" and s["kind"] != "action":
        targets.setdefault("sh03_spoken", (i, s))
    if did == "SC06_SH01":
        targets.setdefault("sh01_ecu", (i, s))
    if s["scene"] == 6 and s["kind"] == "action" and not did:
        targets.setdefault("fragment", (i, s))
for name, (i, s) in targets.items():
    shot = dict(s)
    shot["index"] = i
    rep = _render_shot({"shot": shot, "package": pkg,
                        "out_dir": str(OUT / name)})
    print(name, "frames:", rep["n_frames"], "dir:",
          OUT / name / f"shot_{i:03d}")
    frames = sorted((OUT / name / f"shot_{i:03d}").glob("*.png"))
    n = len(frames)
    for frac, tag in ((0, "f000"), (0.25, "f025"), (0.5, "f050"),
                      (0.75, "f075"), (0.99, "f099")):
        src = frames[min(n - 1, int(frac * n))]
        dst = OUT / f"{name}_{tag}.png"
        dst.write_bytes(src.read_bytes())
        print("  check frame:", dst.name)
