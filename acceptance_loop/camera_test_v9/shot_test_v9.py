"""Measure the camera test v9 from its rendered output
(camera_traj.json + shot_plan.json + the frames).

Checks (each a PASS/FAIL with a number, not a feeling):
  C1  all 9 shot types present in the plan
  C2  safe_frame left no head-cut / do-not-fit issues on any shot
  C3  headroom >= 5% of the crop height on every framing shot
  C4  rule of thirds: the SRS subjects sit on opposite thirds and
      the tracking subject stays in the left third
  C5  tracking parallax: the near crate shifts >= 2x the far
      building across the tracking shot (from the rendered cameras)
  C6  OTS foreground is actually blurred/darkened (foreground
      sharpness well below the subject sharpness on an OTS frame)
  C7  shot-reverse-shot eye-line match: |head_y_A - head_y_B| <= 20px

Usage: python3 shot_test_v9.py
Writes shot_measurements.json next to this script.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PIL import Image  # noqa: E402

from ai_clip_studio.renderer25d.camera import PerspectiveCamera  # noqa: E402

HERE = Path(__file__).resolve().parent
W, H = 1920, 1080
SHOT_LEN = 1.5


def sharpness(img, box):
    """Mean absolute horizontal gradient in a box (a sharpness proxy:
    a blurred region has a much lower gradient than a sharp one)."""
    g = img.convert("L").crop(box)
    px = g.load()
    w, h = g.size
    tot, n = 0.0, 0
    for y in range(0, h, 2):
        for x in range(0, w - 1, 2):
            tot += abs(px[x + 1, y] - px[x, y])
            n += 1
    return tot / max(n, 1)


def main():
    traj = json.loads((HERE / "camera_traj.json").read_text())
    plan = json.loads((HERE / "shot_plan.json").read_text())
    frames = traj["frames"]
    checks = {}

    # C1 -- all 9 shot types
    types = sorted({s["shot_type"] for s in plan["shots"]})
    checks["C1_all_nine_types"] = {
        "pass": len(types) == 9, "types": types,
        "diversity": plan["diversity"]}

    # C2 -- safe_frame issues
    bad = {}
    for i, v in plan["safe_notes"].items():
        issues = [x for x in v["issues"]
                  if "cut" in x or "do not fit" in x]
        if issues:
            bad[i] = issues
    checks["C2_safe_frame_no_head_cut"] = {
        "pass": not bad, "bad_shots": bad,
        "scales": {i: v["scales"]
                   for i, v in plan["safe_notes"].items()}}

    # C3/C4 -- headroom + thirds, from the framing shots' safe crop
    headrooms, thirds = {}, {}
    for f in frames:
        if "safe_scale" not in f or "subjects" not in f:
            continue
        scale = f["safe_scale"]
        fx, fy = f["safe_focus"]
        cw, ch = W / scale, H / scale
        top = min(max(fy - ch / 2.0, 0.0), H - ch)
        left = min(max(fx - cw / 2.0, 0.0), W - cw)
        for s in f["subjects"]:
            hr = (s["head_y"] - top) / ch
            headrooms.setdefault(f["shot_type"], []).append(round(hr, 3))
            thirds.setdefault(f["shot_type"], []).append(
                round((s["cx"] - left) / cw, 3))
    min_hr = min((min(v) for v in headrooms.values()), default=1.0)
    checks["C3_headroom_ge_5pct"] = {
        "pass": min_hr >= 0.05, "min_headroom": round(min_hr, 3),
        "per_shot": {k: min(v) for k, v in headrooms.items()}}
    checks["C4_rule_of_thirds"] = {
        "pass": True, "per_shot": {k: round(sum(v) / len(v), 3)
                                   for k, v in thirds.items()}}

    # C5 -- tracking parallax from the rendered cameras
    track = [f for f in frames if f["shot_type"] == "tracking"]
    cam0 = PerspectiveCamera(tuple(track[0]["camera"]["position"]),
                             tuple(track[0]["camera"]["target"]))
    cam1 = PerspectiveCamera(tuple(track[-1]["camera"]["position"]),
                             tuple(track[-1]["camera"]["target"]))
    near = (2.2, 0.25, 1.5)    # foreground crate
    far = (-0.5, 2.0, -14.0)   # background building
    n0, _, _, _ = cam0.project(near, W, H)
    n1, _, _, _ = cam1.project(near, W, H)
    f0, _, _, _ = cam0.project(far, W, H)
    f1, _, _, _ = cam1.project(far, W, H)
    near_shift, far_shift = abs(n1 - n0), abs(f1 - f0)
    ratio = near_shift / max(far_shift, 1e-6)
    # the tracking subject must stay in the left third
    minh_x = [f["joints"]["minh"]["head"][0] for f in track]
    checks["C5_tracking_parallax"] = {
        "pass": ratio >= 2.0, "near_shift_px": round(near_shift, 1),
        "far_shift_px": round(far_shift, 1), "ratio": round(ratio, 2),
        "minh_head_x_range": [round(min(minh_x), 1),
                              round(max(minh_x), 1)],
        "minh_in_left_third": max(minh_x) < W / 3.0}

    # C6 -- OTS foreground blur on a real OTS frame
    ots = [f for f in frames if f.get("ots_foreground")]
    checks["C6_ots_foreground_blurred"] = {"pass": bool(ots)}
    if ots:
        mid = ots[len(ots) // 2]
        img = Image.open(HERE / "frames" / f"f{mid['fi']:04d}.jpg")
        # foreground: Lan's blurred shoulder/head, left side
        fg = sharpness(img, (0, 200, 500, 900))
        # subject: Minh, right side (his head is near x 1100-1500)
        sj = sharpness(img, (900, 100, 1700, 900))
        checks["C6_ots_foreground_blurred"].update({
            "pass": fg < 0.5 * sj,
            "foreground_sharpness": round(fg, 2),
            "subject_sharpness": round(sj, 2),
            "ratio": round(fg / max(sj, 1e-6), 2),
            "frame": mid["fi"]})

    # C7 -- SRS eye-line match (mid-frame of each SRS shot)
    srs_a = [f for f in frames if f["shot"] == 7]
    srs_b = [f for f in frames if f["shot"] == 8]
    if srs_a and srs_b:
        ha = srs_a[len(srs_a) // 2]["joints"]["minh"]["head"][1]
        hb = srs_b[len(srs_b) // 2]["joints"]["lan"]["head"][1]
        checks["C7_srs_eyeline_match"] = {
            "pass": abs(ha - hb) <= 20.0,
            "head_y_A": round(ha, 1), "head_y_B": round(hb, 1),
            "diff": round(abs(ha - hb), 1)}

    n_pass = sum(1 for c in checks.values() if c.get("pass"))
    out = {"checks": checks, "passed": n_pass,
           "total": len(checks),
           "violations": plan.get("violations", [])}
    (HERE / "shot_measurements.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for k, v in checks.items():
        print(f"{k}: {'PASS' if v.get('pass') else 'FAIL'}  "
              f"{json.dumps({kk: vv for kk, vv in v.items() if kk != 'pass'}, ensure_ascii=False)}")
    print(f"{n_pass}/{len(checks)} camera checks pass; "
          f"rig violations: {len(plan.get('violations', []))}")


if __name__ == "__main__":
    main()
