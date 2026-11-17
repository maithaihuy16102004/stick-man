"""Framing audit (v6 round): run CameraPlanner.validate_framing() over
  1. motion test v5 framing (static wide camera, subjects from
     audit_v5_traj.json per segment mid-frame),
  2. Eiffel v5 shot list (v4/v5/out/shot_report.json, subjects rebuilt
     by re-running render_v4.POSE_FNS at each shot's mid-time),
  3. Chiec Vi v4 shot list (round4/shot_report.json, subjects rebuilt
     by re-running render_cv.SCENES at each shot's mid-time).

validate_framing() flags ANY subject crossing a crop edge -- including
one fully outside the crop, which is legitimate for an object insert.
So issues are reported only for subjects whose bounding box PARTIALLY
overlaps the crop (a half-cut head/body); a subject cleanly out of
frame is not an error.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
sys.path.insert(0, "/home/hatch/workspace/acceptance_loop/v4")
sys.path.insert(0, "/home/hatch/workspace/acceptance_loop/test_chiec_vi_trong_mua")

from ai_clip_studio.camera_planner import CameraPlanner  # noqa: E402

ACC = Path.home() / "workspace/acceptance_loop"
W, H = 1920, 1080


def subject_from_joints(J, head_r):
    xs = [v[0] for k, v in J.items()
          if isinstance(v, (tuple, list)) and len(v) == 2]
    cx = J["hip"][0]
    return {
        "cx": cx,
        "head_y": J["head"][1] - head_r,
        "foot_y": max(J["foot_l"][1], J["foot_r"][1]),
        "half_w": max(abs(x - cx) for x in xs) + 10,
    }


def crop_rect(shot, focus_xy):
    scale = float((shot or {}).get("camera", {}).get("scale") or 1.6)
    scale = max(1.0, scale)
    cw, ch = W / scale, H / scale
    cx, cy = focus_xy
    left = min(max(cx - cw / 2.0, 0.0), W - cw)
    top = min(max(cy - ch / 2.0, 0.0), H - ch)
    return left, top, left + cw, top + ch


def partial_overlap(subj, rect):
    l, t, r, b = rect
    sl, st = subj["cx"] - subj["half_w"], subj["head_y"]
    sr, sb = subj["cx"] + subj["half_w"], subj["foot_y"]
    inter = max(0.0, min(r, sr) - max(l, sl)) * max(0.0, min(b, sb) - max(t, st))
    area = max(1.0, (sr - sl) * (sb - st))
    return 0.0 < inter / area < 1.0


def check(shot, focus_xy, subjects, *, ignore_feet=False):
    """validate_framing() with the shot's INTENDED subjects only, and
    with the shot-type interpretation applied:

    * establishing (1.0x): everything must fit -- all issues count.
    * medium / tracking (1.6x, subject_full): a medium shot is
      waist-up by design, so "feet cut at bottom" is EXPECTED and
      not a defect. Head cuts and side cuts ARE defects.
    * reaction (2.6x, subject_head): head framing -- feet out is
      expected; head/side cuts are defects.
    * object_insert (3.4x): the OBJECT is the subject; a character
      is only a defect when HALF-cut (partial overlap), never when
      cleanly out of frame.
    "subjects do not fit" is reported once per shot, not once per
    subject.
    """
    issues, fixed = CameraPlanner.validate_framing(
        shot, focus_xy, subjects, frame_w=W, frame_h=H)
    rect = crop_rect(shot, focus_xy)
    kept = []
    seen_fit = False
    for i, s in enumerate(subjects):
        for iss in issues:
            if iss.startswith("subjects do not fit"):
                if not seen_fit:
                    kept.append(iss)
                    seen_fit = True
                continue
            if not iss.startswith(f"subject {i}:"):
                continue
            if ignore_feet and "feet cut" in iss:
                continue
            if not partial_overlap(s, rect):
                continue
            kept.append(iss)
    return kept, fixed


# ---------------------------------------------------------------- 1. motion test v5
print("=" * 72)
print("1. MOTION TEST v5 (static wide camera, scale 1.0)")
traj = json.loads((ACC / "motion_test_v5/audit_v5_traj.json").read_text())
gy, ch_h = traj["ground_y"], traj["char_h"]
head_r = ch_h * 0.34 / 2
for seg in ("walk", "run", "kneel_pick", "walk_hold", "handover", "wave"):
    fr = [f for f in traj["frames"] if f["segment"] == seg]
    if not fr:
        seg = "bend_pick"
        fr = [f for f in traj["frames"] if f["segment"] == seg]
    mid = fr[len(fr) // 2]
    subs = [subject_from_joints(mid["joints"][n], head_r)
            for n in ("minh", "lan")]
    issues, _ = check({"shot_type": "establishing",
                       "camera": {"scale": 1.0}}, (960, 540), subs)
    print(f"  {seg:10s} t={mid['t']:.2f}s: {'OK' if not issues else issues}")

# ---------------------------------------------------------------- 2. Eiffel v5
print("=" * 72)
print("2. EIFFEL v5 (14 shots)")
import render_v4 as E  # noqa: E402

e_shots = json.loads(
    (ACC / "v4/v5/out/shot_report.json").read_text())["shots"]
for sh in e_shots:
    t_mid = (sh["start"] + sh["end"]) / 2
    si = sh["scene_number"] - 1
    lt = t_mid - E.SHOTS[si][0]
    chars, prop = E.POSE_FNS[si](lt)
    J = {}
    for char, _mood in chars:
        J.setdefault(char.name, []).append(char.joints())
    head_r_e = 0.17 * 560

    def head_of(name, idx=0):
        e = J.get(name) or []
        return e[min(idx, len(e) - 1)]["head"] if e else (960, 540)

    def shoulder_of(name, idx=0):
        e = J.get(name) or []
        return e[min(idx, len(e) - 1)]["shoulder"] if e else (960, 600)

    ft = sh.get("focus_target") or "two_shot_center"
    fc = sh.get("focus_char") or "lustig"
    if ft == "object":
        focus = (prop[1][0], prop[1][1]) if prop and prop[0] == "envelope" else (960, 540)
    elif ft == "subject_head":
        if sh.get("subject") == "receiver":
            focus = head_of("dealer")
        elif fc == "dealer2":
            focus = J["dealer"][1]["head"] if len(J.get("dealer", [])) > 1 else head_of("dealer")
        else:
            focus = head_of(fc)
    elif ft == "subject_full":
        focus = shoulder_of(fc if fc != "dealer2" else "dealer")
    else:
        lh, dh = head_of("lustig"), head_of("dealer")
        focus = ((lh[0] + dh[0]) / 2, (lh[1] + dh[1]) / 2)
    # intended subjects: the focused character (single-subject shots),
    # both characters (two-shot), or the object (inserts -- characters
    # only count when half-cut, checked separately below).
    subs = []
    if ft == "object":
        if prop and prop[0] == "envelope":
            ex, ey = prop[1]
            subs = [{"cx": ex, "head_y": ey - 30, "foot_y": ey + 30,
                     "half_w": 60}]
        else:
            subs = []
    elif ft == "two_shot_center":
        for name, entries in J.items():
            for e in entries:
                subs.append(subject_from_joints(e, head_r_e))
    else:
        who = fc if fc != "dealer2" else "dealer"
        idx = 1 if fc == "dealer2" and len(J.get("dealer", [])) > 1 else 0
        e = J.get(who) or []
        if e:
            subs = [subject_from_joints(e[min(idx, len(e) - 1)], head_r_e)]
    ignore_feet = sh["shot_type"] in ("medium", "tracking", "reaction")
    issues, fixed = check(sh, focus, subs, ignore_feet=ignore_feet)
    # inserts: a half-cut CHARACTER is a defect even though the
    # object is the subject
    if ft == "object":
        rect = crop_rect(sh, focus)
        for name, entries in J.items():
            for e in entries:
                sj = subject_from_joints(e, head_r_e)
                if partial_overlap(sj, rect):
                    issues.append(
                        f"{name} half-cut in insert "
                        f"(head_y={sj['head_y']:.0f}, cx={sj['cx']:.0f})")
    tag = f"SH{sh['scene_number']:02d} {sh['shot_type']:>14} x{(sh['camera']['scale'])}"
    print(f"  {tag} {sh['start']:5.2f}-{sh['end']:5.2f}s: "
          f"{'OK' if not issues else issues}")

# ---------------------------------------------------------------- 3. Chiec Vi v4
print("=" * 72)
print("3. CHIEC VI v4 (22 shots)")
import render_cv as C  # noqa: E402

cv_shots = json.loads(
    (ACC / "test_chiec_vi_trong_mua/round4/shot_report.json").read_text())["shots"]
package = json.loads(
    (ACC / "test_chiec_vi_trong_mua/round4/package.json").read_text())
timeline = json.loads(
    (ACC / "test_chiec_vi_trong_mua/round4/timeline.json").read_text())
events = timeline["events"]
scene_events = {}
for scene in package["scenes"]:
    n = scene["number"]
    scene_events[n] = {
        "lead": scene["action_lead_sec"],
        "lines": [e for e in events if e["kind"] == "line" and e["scene"] == n],
        "start": next(e["start"] for e in events
                      if e["kind"] == "lead" and e["scene"] == n),
    }
chars = C.make_characters(package)
for sh in cv_shots:
    t_mid = (sh["start"] + sh["end"]) / 2
    scene_no = sh["scene_number"]
    se = scene_events[scene_no]
    t_local = t_mid - se["start"]
    props = {"wallet": (None, None, "hidden"), "wallet_open": 0.0,
             "photo": (None, None, "hidden"), "bag_open": 0.0,
             "bus_x": 2500.0, "door_u": 0.0, "lan_boarding": 0.0}
    C.SCENES[scene_no](t_local, se, chars, props)
    Jm = chars["Minh"].joints()
    Jl = chars["Lan"].joints() if "Lan" in chars else None
    head_r_m = 0.17 * chars["Minh"].H
    head_r_l = 0.17 * chars["Lan"].H if Jl is not None else head_r_m
    ft = sh.get("focus_target") or "two_shot_center"
    active_line = None
    for line in se["lines"]:
        if line["start"] <= t_mid <= line["end"]:
            active_line = line
    if ft == "object":
        px, py, _ = props["photo"] if props["photo"][2] in ("seen", "held") else props["wallet"]
        focus = (px if px is not None else 960, py if py is not None else 540)
    elif ft == "subject_head":
        if sh.get("subject") == "receiver" and Jl is not None:
            focus = Jl["head"]
        elif active_line and active_line["speaker"] in chars:
            focus = chars[active_line["speaker"]].joints()["head"]
        elif Jl is not None and scene_no in (2, 3):
            focus = Jl["head"]
        else:
            focus = Jm["head"]
    elif ft == "subject_full":
        if active_line and active_line["speaker"] in chars:
            focus = chars[active_line["speaker"]].joints()["shoulder"]
        else:
            focus = Jm["shoulder"]
    else:
        focus = ((Jm["head"][0] + Jl["head"][0]) / 2,
                 (Jm["head"][1] + Jl["head"][1]) / 2) if Jl is not None else Jm["head"]
    if ft == "object":
        px, py, _ = props["photo"] if props["photo"][2] in ("seen", "held") else props["wallet"]
        if px is not None:
            subs = [{"cx": px, "head_y": py - 30, "foot_y": py + 30,
                     "half_w": 60}]
        else:
            subs = []
    elif ft == "two_shot_center":
        subs = [subject_from_joints(Jm, head_r_m)]
        if Jl is not None:
            subs.append(subject_from_joints(Jl, head_r_l))
    else:
        if sh.get("subject") == "receiver" and Jl is not None:
            subs = [subject_from_joints(Jl, head_r_l)]
        elif active_line and active_line["speaker"] in chars:
            who = chars[active_line["speaker"]]
            subs = [subject_from_joints(
                who.joints(), head_r_m if who is chars["Minh"] else head_r_l)]
        elif Jl is not None and scene_no in (2, 3):
            subs = [subject_from_joints(Jl, head_r_l)]
        else:
            subs = [subject_from_joints(Jm, head_r_m)]
    ignore_feet = sh["shot_type"] in ("medium", "tracking", "reaction")
    issues, fixed = check(sh, focus, subs, ignore_feet=ignore_feet)
    if ft == "object":
        rect = crop_rect(sh, focus)
        for name, Jx, hr in (("Minh", Jm, head_r_m),
                             ("Lan", Jl, head_r_l)):
            if Jx is None:
                continue
            sj = subject_from_joints(Jx, hr)
            if partial_overlap(sj, rect):
                issues.append(
                    f"{name} half-cut in insert "
                    f"(head_y={sj['head_y']:.0f}, cx={sj['cx']:.0f})")
    tag = f"S{scene_no:02d} {sh['shot_type']:>14} x{(sh['camera']['scale'])}"
    print(f"  {tag} {sh['start']:6.2f}-{sh['end']:6.2f}s: "
          f"{'OK' if not issues else issues}")
