"""P9 recovery-state probe: build a probe job dir from REAL outputs of
the wired pipeline functions (parse -> adapt -> plan_shots -> compile
-> _render_shot stills -> camera accounting -> subtitle builder), then
run the coverage audit on it.

SCOPE (labeled, not hidden):
- No TTS ran: line durations are the 3.0 s planning estimates, so
  subtitle windows and event times are ESTIMATED, not measured. The
  audit's verbatim-text and dispatch checks do not depend on timing.
- No audio mix ran: audio_plan.json is absent, so audio cues audit as
  FAILED with missing evidence. The definitive audio audit needs a
  full pipeline render.
- Map shots (idx 5, 6, 17) are NOT rendered: they fail loudly with
  MissingHistoricalMapData by design (no verified 1914 dataset). The
  probe attempts one map shot, records the exact error, and renders
  the other 19 shots as stills.
- Stills, not full frame sequences: n_frames in the probe motion
  report are PLANNED counts (duration x 24), and the probe note says
  so. All W4 fields (action_event_ids, prop_draws, archetypes,
  fallbacks) come from the real _render_shot returns.

This is a verification harness, not a pipeline job: nothing here is
uploaded as a draft, and the probe dir is labeled PROBE.
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

REPO = Path("/home/hatch/workspace/video-16x9-v2")
sys.path.insert(0, str(REPO))
OUT = Path("/home/hatch/workspace/acceptance_loop/visual_recovery/"
           "probe_job_ep1_p9")

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.coverage_audit import audit_coverage  # noqa: E402
from ai_clip_studio.product_flow import (  # noqa: E402
    FONT_PX, phrase_windows, split_subtitle)
from ai_clip_studio.product_renderer import (  # noqa: E402
    _render_shot, _shot_location_kind, camera_accounting, plan_shots)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "frames").mkdir(exist_ok=True)
    text = (REPO / "examples/hitler_ep01_munich_1914.studio.md").read_text(
        encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0} for i in range(9)])
    for i, shot in enumerate(shots):
        shot["index"] = i
    # Stage 7a logic, verbatim: spans from the re-timed plan, compile.
    spans: dict[str, list] = {}
    for shot in shots:
        did = shot.get("directive_shot_id")
        if did:
            slot = spans.setdefault(str(did),
                                    [shot["start_sec"], shot["start_sec"]])
            slot[1] = shot["start_sec"] + float(shot["duration"])
    events, unsupported = compile_actions(package, timeline={"spans": spans})
    package["compiled_actions"] = {
        "events": events, "unsupported": unsupported,
        "spans_supplied": True, "compile_error": None}
    (OUT / "scene_package.json").write_text(
        json.dumps(package, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8")
    (OUT / "action_events.json").write_text(json.dumps(
        {"events": events, "unsupported": unsupported,
         "spans_supplied": True, "compile_error": None},
        indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    # Render stills for every non-map, non-end-card shot; attempt one
    # map shot to record the loud failure.
    shot_reports = []
    map_error = None
    map_attempted = False
    for shot in shots:
        kind = shot.get("kind")
        if kind == "end_card":
            continue
        if _shot_location_kind(shot) == "map_panel":
            if not map_attempted:
                map_attempted = True
                try:
                    _render_shot({"shot": shot, "package": package,
                                  "out_dir": str(OUT / "frames" / "map_probe"),
                                  "still_only": True})
                    map_error = "UNEXPECTED: map shot rendered without a dataset"
                except Exception as exc:  # noqa: BLE001 - the loud failure
                    map_error = f"{type(exc).__name__}: {exc}"
            continue
        result = _render_shot({"shot": shot, "package": package,
                               "out_dir": str(OUT / "frames" /
                                              f"shot_{shot['index']:03d}"),
                               "still_only": True})
        shot_reports.append({
            "index": shot["index"], "scene": shot.get("scene"),
            "kind": kind, "shot_type": shot.get("shot_type"),
            "duration": shot["duration"],
            "n_frames": round(float(shot["duration"]) * 24),
            "action_event_ids": result.get("action_event_ids", []),
            "action_dispatch_fallback":
                result.get("action_dispatch_fallback", []),
            "prop_draws": [list(d) for d in result.get("prop_draws", [])],
            "environment_archetype":
                result.get("environment_archetype"),
            "camera_position": result.get("camera_position"),
            "camera_target": result.get("camera_target"),
        })
    total_frames = sum(r["n_frames"] for r in shot_reports)
    accounting = camera_accounting(
        package, shots,
        executed={r["index"]: r for r in shot_reports})
    (OUT / "camera_accounting.json").write_text(
        json.dumps(accounting, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8")
    (OUT / "frames" / "motion_report.json").write_text(json.dumps(
        {"renderer": "probe-stills", "width": 1920, "height": 1080,
         "fps": 24, "total_frames": total_frames,
         "duration_sec": total_frames / 24.0, "shots": shot_reports,
         "camera_accounting": accounting},
        indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    # Subtitles via the real builder on estimated line windows.
    subs = []
    for shot in shots:
        if shot.get("line_index") is None or shot.get("kind") == "end_card":
            continue
        start = float(shot["start_sec"])
        end = start + float(shot["duration"])
        phrases = split_subtitle(shot["text"])
        subs.append({"line_index": shot["line_index"], "phrases": phrases,
                     "windows": phrase_windows(start, end, phrases),
                     "font_px": FONT_PX})
    subs.sort(key=lambda s: s["line_index"])
    (OUT / "subtitles.json").write_text(
        json.dumps(subs, indent=2, ensure_ascii=False), encoding="utf-8")

    (OUT / "PROBE_NOTE.md").write_text(
        "# P9 probe job (NOT a pipeline draft)\n\n"
        "Built by probe_build_p9_job.py from real pipeline-function "
        "outputs. Line durations are 3.0 s planning estimates (no TTS); "
        "no audio mix ran (no audio_plan.json); map shots were not "
        "rendered (see the loud failure below); stills only, n_frames "
        "are planned counts.\n\n"
        f"Map-shot loud failure: {map_error}\n\n"
        f"Shots rendered as stills: {len(shot_reports)} of {len(shots)} "
        f"(3 map shots + 1 end card excluded).\n",
        encoding="utf-8")

    report = audit_coverage(OUT)
    (OUT / "coverage_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("totals:", report["totals"])
    for cat, counts in report["summary"].items():
        print(f"  {cat}: {counts}")
    print("map error:", (map_error or "")[:160])


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
