"""Instrumented rerun of the shot_044 probe: log every _draw_prop call
(kind/w/h) and every _shrink_scale_at call, to catch the exact
arguments of the fatal call.
"""
import json
import sys
import traceback
from pathlib import Path

JOB = Path.home() / "workspace/agent/jobs/req_3ce33e500bb4"
OUT = Path.home() / "workspace/acceptance_loop/probe_shot044b"

sys.path.insert(0, str(Path.home() / "workspace/agent"))

import ai_clip_studio.product_renderer as pr  # noqa: E402

_orig_draw_prop = pr._draw_prop
_orig_shrink = pr._shrink_scale_at


def _logged_draw_prop(draw, x, y, kind="wallet", w=None, h=None,
                      open_u=0.0, tip=None):
    print(f"DRAW kind={kind!r} x={x:.1f} y={y:.1f} w={w} h={h} "
          f"open_u={open_u} tip={tip}")
    return _orig_draw_prop(draw, x, y, kind=kind, w=w, h=h,
                           open_u=open_u, tip=tip)


def _logged_shrink(windows, now, floor=0.15):
    r = _orig_shrink(windows, now, floor)
    if windows:
        print(f"SHRINK windows={windows} now={now:.3f} scale={r:.4f}")
    return r


pr._draw_prop = _logged_draw_prop
pr._shrink_scale_at = _logged_shrink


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
    shot["n_frames"] = 20
    try:
        pr._render_shot({"shot": shot, "package": package,
                         "out_dir": str(OUT)})
    except Exception:
        traceback.print_exc()
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
