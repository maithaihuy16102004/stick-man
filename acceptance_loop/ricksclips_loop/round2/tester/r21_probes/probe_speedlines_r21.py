"""R21 probe: speed lines, hammer-centred, on DELIVERED frames.

Hammer positions come from a spy render of Loop 01 #3 built from
the R21 job's own timeline (same recipe as the tree's
_delivered_shot helpers, parameterized by job). The probe render
is validated against the delivered frames (pre-strike frames
must match), then the hammer trail ROI is measured on DELIVERED
frames R20 + R21.
"""
import json
import tempfile
from pathlib import Path
from unittest import mock
import numpy as np
from PIL import Image

import ai_clip_studio.product_renderer as pr
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

AGENT = Path("/home/hatch/workspace/agent")
JOBS = {"R20": "req_c15fc20a2a07", "R21": "req_92bfac980854"}
OUT = Path(__file__).resolve().parent / "speedlines_r21.json"
FACE = np.array([247, 243, 232])


def delivered_shot(index, job):
    text = (AGENT / "examples/loop_test_01_fire_stone.studio.md"
            ).read_text(encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    timeline = json.loads(
        (AGENT / "jobs" / job / "timeline.json").read_text(
            encoding="utf-8"))
    shots = timeline["shots"]
    starts, clock = {}, 0.0
    for s in shots:
        starts[id(s)] = clock
        clock += float(s["duration"])
    spans = {}
    for s in shots:
        did = s.get("directive_shot_id")
        if did:
            st = starts[id(s)]
            span = spans.setdefault(str(did), [st, st])
            span[1] = max(span[1], st + float(s["duration"]))
    events, unsupported = compile_actions(
        package, timeline={"spans": spans})
    package["compiled_actions"] = {
        "events": events, "unsupported": unsupported,
        "spans_supplied": True, "compile_error": None}
    shot = dict(shots[index])
    shot["index"] = index
    shot["start_sec"] = starts[id(shots[index])]
    return package, shot


def main():
    package, shot = delivered_shot(3, JOBS["R21"])
    tmp = tempfile.mkdtemp(prefix="r21_speed_")
    hammer = []
    orig_prop = pr._draw_prop

    def prop_spy(draw, x, y, kind="wallet", **kw):
        if kind == "hammer":
            hammer.append((float(x), float(y)))
        return orig_prop(draw, x, y, kind=kind, **kw)

    with mock.patch.object(pr, "_draw_prop", side_effect=prop_spy):
        result = _render_shot({"shot": shot, "package": package,
                               "out_dir": tmp, "still_only": False})
    out = Path(tmp) / "shot_003"
    n_frames = len(list(out.glob("f*.png")))
    print("probe frames:", n_frames, "hammer draws:", len(hammer))
    rect = result["crop_anchor"]["crop_rect"]
    scale = 1920.0 / (rect[2] - rect[0])
    print("crop_rect:", rect, "scale:", round(scale, 4))
    # Validate: probe render vs delivered, pre-strike frames.
    for fi in (6, 10, 14):
        a = np.asarray(Image.open(out / f"f{fi:04d}.png"))
        b = np.asarray(Image.open(
            AGENT / "jobs" / JOBS["R21"] / "frames" / "shot_003"
            / f"f{fi:04d}.png"))
        print(f"probe-vs-delivered f{fi}: diff px =",
              int((np.any(a != b, axis=2)).sum()))

    def trail_count(job, fi):
        sx, sy = hammer[fi]
        dx = (sx - rect[0]) * scale
        dy = (sy - rect[1]) * scale
        a = np.asarray(Image.open(
            AGENT / "jobs" / JOBS[job] / "frames" / "shot_003"
            / f"f{fi:04d}.png").convert("RGB")).astype(int)
        roi = a[max(0, int(dy - 150)):int(dy + 10),
                max(0, int(dx - 60)):int(dx + 60)]
        nearwhite = ((roi[:, :, 0] > 235) & (roi[:, :, 1] > 235)
                     & (roi[:, :, 2] > 215))
        face = (np.abs(roi - FACE).sum(axis=2) < 18)
        return int((nearwhite & ~face).sum()), round(dx, 1), round(dy, 1)

    res = {"crop_rect": rect, "scale": scale,
           "hammer_delivered": [
               {"f": fi,
                "dx": round((hammer[fi][0] - rect[0]) * scale, 1),
                "dy": round((hammer[fi][1] - rect[1]) * scale, 1)}
               for fi in range(n_frames)]}
    for job in ("R20", "R21"):
        counts = {}
        for fi in (14, 15, 16, 17, 18, 19, 20, 30):
            c, dx, dy = trail_count(job, fi)
            counts[fi] = c
            print(job, f"f{fi} hammer=({dx},{dy}) trail={c}")
        res[f"trail_{job}"] = counts
    json.dump(res, open(OUT, "w"), indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
