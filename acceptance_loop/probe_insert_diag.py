"""Diagnose object_insert framing for job-5 shots 44 (SC07_SH02 staff
shrink) and 48 (SC08_SH02 brush pickup): render both fully in-process
and dump the crop/insert record + save sample frames."""
import json
import sys
from pathlib import Path

JOB = Path.home() / "workspace/agent/jobs/req_9e34a777e4a2"
OUT = Path.home() / "workspace/acceptance_loop/probe_insert_diag"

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
        print(f"=== shot {idx} {shot.get('directive_shot_id')} "
              f"type={shot.get('shot_type')} dur={shot.get('duration')} ===",
              flush=True)
        report = _render_shot({"shot": shot, "package": package,
                               "out_dir": str(OUT / f"shot_{idx}")})
        print("applied_scale:", report["applied_scale"])
        print("insert_two_pass:", report["insert_two_pass"])
        print("insert_anchor:", json.dumps(
            report["insert_anchor"], indent=1, ensure_ascii=False))
        print("crop_anchor:", json.dumps(report["crop_anchor"], indent=1))
        print("crop_notes:", report["crop_notes"])
        print("frames:", report["n_frames"], "first:",
              report["frames"][0] if report["frames"] else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
