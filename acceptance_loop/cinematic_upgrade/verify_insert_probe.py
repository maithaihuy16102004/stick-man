"""Render one real Zeus object_insert shot and report its crop vs
prop telemetry. Used 2026-11-13 to prove the frame-0 anchor
limitation (crop anchors on the prop's rest position; a mid-shot
probe frame was tried and reverted -- frame construction is
stateful, give_to latches hand starts on first call). Kept for the
RicksClips-loop two-pass/standing-hand fix iteration.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.product_flow import plan_shots
from ai_clip_studio.product_renderer import (
    _render_shot, _shot_action_events)

J = Path("/home/hatch/workspace/agent/jobs/req_ef48e0b385c0")
pkg = json.load(open(J / "scene_package.json"))
pkg["compiled_actions"] = json.load(open(J / "action_events.json"))
tl = json.load(open(J / "timeline.json"))

shots = plan_shots(pkg, tl["lines"])
shot = shots[23]
print("plan index: 23 type:", shot["shot_type"],
      "dur:", shot["duration"], "start_sec:", shot.get("start_sec"),
      "directive:", shot.get("directive_shot_id"))
(_per, _evs, _fk, _bt, _i2n, _n2i) = _shot_action_events(
    pkg, shot, float(shot["duration"]))
print("dispatched events:", [(e["action_id"], e.get("prop_id"),
      e.get("start_time"), e.get("end_time")) for e in _evs])

shot = dict(shot, index=23, n_frames=max(1, round(float(shot["duration"]) * 24)))
with tempfile.TemporaryDirectory() as tmp:
    rep = _render_shot({"shot": shot, "package": pkg,
                        "out_dir": Path(tmp)})
    print("frames written:", len(rep["frames"]))
    print("crop_anchor:", rep["crop_anchor"])
    gt = rep.get("grip_telemetry") or []
    print("telemetry frames:", len(gt))
    mid = gt[len(gt) // 2] if gt else None
    print("mid-shot draws:", mid["draws"] if mid else None)
    rect = rep["crop_anchor"]["crop_rect"]
    for d in (mid["draws"] if mid else []):
        inside = rect[0] <= d["x"] <= rect[2] and rect[1] <= d["y"] <= rect[3]
        print(f"  draw {d['pid']} ({d['x']:.0f},{d['y']:.0f}) inside crop: {inside}")
    f0 = gt[0]["draws"] if gt else []
    print("frame-0 draws:", f0)
print("OLD job rect for idx 23: [1355, 510, 1920, 828], focus [1637.6, 669.0]")
