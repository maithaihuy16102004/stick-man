"""Verify resolve_v1_cues on the Wukong V4 script with LIVE code
(parser ambience bullets + Round-28 mappings). Re-parses + adapts
the script, reuses job req_3ce33e500bb4's planned shots and measured
line durations, compiles actions fresh, and prints per-type counts
plus every unrendered cue and every partially-mapped part.
One-off verification for the 2026-11-17 SFX work.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.audio_events import resolve_v1_cues

SCRIPT = Path("/home/hatch/workspace/acceptance_loop/wukong_check/"
              "WUKONG_EP001_V4.studio.md")
JOB = Path("/home/hatch/workspace/agent/jobs/req_3ce33e500bb4")

text = SCRIPT.read_text(encoding="utf-8")
package = adapt_document(parse_studio_script_v1(text))
timeline = json.loads((JOB / "timeline.json").read_text(encoding="utf-8"))
shots = timeline["shots"]

# Timeline entries: each spoken line starts at its shot's clock
# position (mirrors _assign_line_starts).
entries = []
clock = 0.0
line_dur = {ln["line_index"]: ln["duration"] for ln in timeline["lines"]}
for shot in shots:
    li = shot.get("line_index")
    if li is not None and li not in [e["line_index"] for e in entries]:
        entries.append({"line_index": li, "start": clock,
                        "end": clock + line_dur.get(li, shot["duration"]),
                        "duration": line_dur.get(li, shot["duration"])})
    clock += shot["duration"]

events, _unsupported = compile_actions(package)
package["compiled_actions"] = {"events": events}

audio_plan = json.loads((JOB / "audio_plan.json").read_text(encoding="utf-8"))
rep = resolve_v1_cues(
    package.get("v1_audio_cues") or [],
    package=package, shots=shots, timeline_entries=entries,
    rainy_scenes=audio_plan.get("rainy_scenes") or [],
    script_text=text, compiled_events=events,
    meme_catalog=None, meme_dir=None)

print("counts:", json.dumps(rep["counts_by_type"], ensure_ascii=False))
print("total:", rep["total_cues"], "rendered:", rep["rendered_cues"],
      "unrendered:", rep["unrendered_cues"])
print("segments:", len(rep["segments"]), "| beds:", len(rep["beds"]))
for cue in rep["cues"]:
    if cue["render"] != "rendered":
        print("UNRENDERED:", cue["cue_type"], repr(cue["name"]),
              "| reasons:", cue["reasons"])
    elif cue["mapping"].get("partial"):
        print("PARTIAL:", cue["cue_type"], repr(cue["name"]),
              "| unmapped parts:", cue["mapping"]["unmapped_parts"])
    elif cue["mapping"].get("unmapped_parts"):
        print("NOTE unmapped parts on rendered cue:", cue["cue_type"],
              repr(cue["name"]), cue["mapping"]["unmapped_parts"])
# SFX segment inventory: one line per rendered SFX cue.
for seg in rep["segments"]:
    print("SEG", seg.get("cue_id"), seg.get("synth_kind"),
          f"@{seg.get('at_seconds')}", f"dur={seg.get('duration')}")
for bed in rep["beds"]:
    print("BED", bed.get("stem"), bed.get("synth_kind"),
          f"scene {bed.get('scene')}",
          f"[{bed.get('start')}, {bed.get('end')}]")
