"""Reproduce the req_3ce33e500bb4 shot_044 render crash in-process.

Loads the job's own artifacts (scene package + compiled actions +
scene graph), renders shot index 44 (SC07_SH02, 20 frames -- the job
died on its 14th frame) and prints the full traceback. Frames go to a
probe dir, never the job dir.
"""
import json
import sys
import traceback
from pathlib import Path

JOB = Path.home() / "workspace/agent/jobs/req_3ce33e500bb4"
OUT = Path.home() / "workspace/acceptance_loop/probe_shot044"

sys.path.insert(0, str(Path.home() / "workspace/agent"))

from ai_clip_studio.product_renderer import _render_shot  # noqa: E402


def main() -> int:
    package = json.loads((JOB / "scene_package.json").read_text())
    package["compiled_actions"] = json.loads(
        (JOB / "action_events.json").read_text())
    package["scene_graph"] = json.loads((JOB / "scene_graph.json").read_text())
    package["reference_popups"] = json.loads(
        (JOB / "reference_popups.json").read_text())["records"]
    job = json.loads((JOB / "job.json").read_text())
    shot = dict(job["shots"][44])
    shot["index"] = 44
    shot["n_frames"] = 30  # past the shrink window end (149.44) + floor hold
    print("shot:", shot.get("directive_shot_id"), "start", shot.get("start_sec"),
          "dur", shot.get("duration"), "text", repr((shot.get("text") or "")[:50]))
    print("props:", shot.get("props"), "visible:", shot.get("visible"))
    try:
        report = _render_shot({"shot": shot, "package": package,
                               "out_dir": str(OUT)})
    except Exception:
        traceback.print_exc()
        return 1
    print("OK, frames:", report["n_frames"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
