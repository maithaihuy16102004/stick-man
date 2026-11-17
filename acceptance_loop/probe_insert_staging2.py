"""Medium (full-staging) view of shot 48 with FRESHLY COMPILED actions:
does the brush rest ON THE DESK at shot start (1B support fix)?
"""
import json
import sys
from pathlib import Path

JOB = Path.home() / "workspace/agent/jobs/req_9e34a777e4a2"
OUT = Path.home() / "workspace/acceptance_loop/probe_insert_staging2"

sys.path.insert(0, str(Path.home() / "workspace/agent"))

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.product_renderer import _render_shot  # noqa: E402


def main() -> int:
    package = json.loads((JOB / "scene_package.json").read_text())
    package["scene_graph"] = json.loads((JOB / "scene_graph.json").read_text())
    package["reference_popups"] = json.loads(
        (JOB / "reference_popups.json").read_text())["records"]
    job = json.loads((JOB / "job.json").read_text())
    shots = job["shots"]
    spans = {}
    for s in shots:
        sid = s.get("directive_shot_id")
        if sid:
            st = float(s["start_sec"])
            en = st + float(s["duration"])
            spans[sid] = [min(spans[sid][0], st), max(spans[sid][1], en)] \
                if sid in spans else [st, en]
    events, unsupported = compile_actions(
        package, timeline={"spans": spans})
    package["compiled_actions"] = {
        "events": events, "unsupported": unsupported,
        "spans_supplied": True, "compile_error": None}
    shot = dict(shots[48])
    shot["index"] = 48
    shot["shot_type"] = "medium"
    report = _render_shot({"shot": shot, "package": package,
                           "out_dir": str(OUT / "shot_48")})
    print("frames:", report["n_frames"])
    print("crop_notes:", report["crop_notes"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
