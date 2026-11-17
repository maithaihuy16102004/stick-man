"""Staging-truth probe: render job-5 shots 44 and 48 as plain medium
shots (no insert crop) so the full staging plane is visible: where is
the prop, where is the hand, is the prop occluded by the body?"""
import json
import sys
from pathlib import Path

JOB = Path.home() / "workspace/agent/jobs/req_9e34a777e4a2"
OUT = Path.home() / "workspace/acceptance_loop/probe_insert_staging"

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
    for idx in (44, 48):
        shot = dict(job["shots"][idx])
        shot["index"] = idx
        shot["shot_type"] = "medium"
        report = _render_shot({"shot": shot, "package": package,
                               "out_dir": str(OUT / f"shot_{idx}")})
        print(idx, "medium frames:", report["n_frames"],
              "scale:", report["applied_scale"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
