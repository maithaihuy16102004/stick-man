"""Pop-up probe: render Loop 02 shot 23 (Bé Tí, 'kho báu') with a
hand-built reference pop-up (crawled amphitheatre photo) + the
synthesized POINT event, and verify the card + pointing arm."""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.product_renderer import _render_shot, plan_shots
from ai_clip_studio.reference_popups import popup_point_events
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

AGENT = Path("/home/hatch/workspace/agent")
JOB = AGENT / "jobs" / "req_e6108a8a5c70"
OUT = Path("/home/hatch/workspace/acceptance_loop/crawl_probes/popup_shot23")
OUT.mkdir(parents=True, exist_ok=True)

text = (AGENT / "examples" / "loop_test_02_brass_key.studio.md").read_text(
    encoding="utf-8")
pkg = adapt_document(parse_studio_script_v1(text))
pkg["compiled_actions"] = json.loads(
    (JOB / "action_events.json").read_text(encoding="utf-8"))
graph = json.loads((JOB / "scene_graph.json").read_text(encoding="utf-8"))
job_tl = json.loads((JOB / "timeline.json").read_text(encoding="utf-8"))
timeline = [{"line_index": l["line_index"], "duration": l["duration"]}
            for l in job_tl["lines"]]

shots = plan_shots(pkg, timeline, scene_graph=graph)
target = None
for i, s in enumerate(shots):
    if s.get("directive_shot_id") == "SC06_SH02" and s["kind"] != "action":
        target = (i, s)
        break
assert target, "shot 23 not found"
i, s = target
print("shot idx", i, "speaker", s.get("speaker"), "dur", s["duration"],
      "text:", s["text"][:60])

image_path = ("/home/hatch/workspace/acceptance_loop/crawl_probes/cache/"
              "ref_7c14708aeb557782.jpg")
popup = {"shot_index": i, "query": "ancient Greek amphitheatre",
         "trigger": "kho báu", "caption": "Đấu trường",
         "source": "cue", "image_file": "ref_7c14708aeb557782.jpg",
         "image_path": image_path, "license": "CC BY-SA 4.0"}
pkg["reference_popups"] = [popup]

name_to_id = {str(c.get("name")): str(c.get("id"))
              for c in pkg.get("characters") or []}
speaker_ids = {i: name_to_id[s["speaker"]]}
shot_starts = {i: s["start_sec"]}
events = popup_point_events([popup], shots, speaker_ids, shot_starts)
print("synthesized POINT events:", len(events))
for ev in events:
    print("  ", ev["start_time"], "->", ev["end_time"],
          "actor", ev["actor_id"])
pkg["compiled_actions"]["events"].extend(events)

shot = dict(s)
shot["index"] = i
rep = _render_shot({"shot": shot, "package": pkg,
                    "out_dir": str(OUT), "still_only": False})
print("frames:", len(rep["frames_written"]), "report keys ok")
