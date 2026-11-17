"""Re-verify object_insert shots 44/48 with FRESHLY COMPILED actions
(current action_compiler, incl. the 1B article-less support fix):
the frozen job-5 action_events.json predates the fix, so the plain
probe cannot show the brush resting on the desk. Spans come from
job.json shots (same cumulative clock the pipeline used).
"""
import json
import sys
from pathlib import Path

JOB = Path.home() / "workspace/agent/jobs/req_9e34a777e4a2"
OUT = Path.home() / "workspace/acceptance_loop/probe_insert_recompile"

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
    # Show the SC08_SH02 PICK_UP event's source_support (1B check).
    for ev in events:
        if ev.get("directive_shot_id") == "SC08_SH02" and \
                ev.get("semantic_type") in ("TAKE", "PICK_FROM_SURFACE"):
            print("SC08_SH02 take event:",
                  json.dumps({k: ev.get(k) for k in
                              ("semantic_type", "source_support",
                               "text")}, ensure_ascii=False))
    for idx in (44, 48):
        shot = dict(shots[idx])
        shot["index"] = idx
        print(f"=== shot {idx} {shot.get('directive_shot_id')} "
              f"type={shot.get('shot_type')} dur={shot.get('duration')} ===",
              flush=True)
        report = _render_shot({"shot": shot, "package": package,
                               "out_dir": str(OUT / f"shot_{idx}")})
        print("applied_scale:", report["applied_scale"])
        print("insert_anchor:", json.dumps(
            report["insert_anchor"], indent=1, ensure_ascii=False))
        print("crop_notes:", report["crop_notes"])
        print("frames:", report["n_frames"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
