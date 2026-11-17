"""Shared framing data for the v7 audit: reconstruct the Chiec Vi v4
(22 shots) and Eiffel v5 (14 shots) shot lists with their mid-shot
focus points, intended subjects and OTHER characters (for insert
head-safety), exactly as audit_animation_v6/framing_audit.py did --
but returning structured data instead of printing, so the rubric
and the shot test can both use it.

Each entry: {"video", "shot" (shot dict), "focus" (x, y),
"subjects" [...], "others" [...]} where a subject is
{"cx", "head_y", "foot_y", "half_w"} in full-frame coords.
"subjects" are the shot's intended subjects; "others" are characters
who must NOT be half-cut (inserts) but are not the focus.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
sys.path.insert(0, "/home/hatch/workspace/acceptance_loop/v4")
sys.path.insert(0, "/home/hatch/workspace/acceptance_loop/test_chiec_vi_trong_mua")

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


def crop_rect(shot, focus_xy, scale=None):
    s = scale if scale is not None else float(
        (shot or {}).get("camera", {}).get("scale") or 1.6)
    s = max(1.0, s)
    cw, ch = W / s, H / s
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


def _eiffel_entries():
    import render_v4 as E

    e_shots = json.loads(
        (ACC / "v4/v5/out/shot_report.json").read_text())["shots"]
    out = []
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
            focus = ((prop[1][0], prop[1][1]) if prop and prop[0] == "envelope"
                     else (960, 540))
        elif ft == "subject_head":
            if sh.get("subject") == "receiver":
                focus = head_of("dealer")
            elif fc == "dealer2":
                focus = (J["dealer"][1]["head"]
                         if len(J.get("dealer", [])) > 1 else head_of("dealer"))
            else:
                focus = head_of(fc)
        elif ft == "subject_full":
            focus = shoulder_of(fc if fc != "dealer2" else "dealer")
        else:
            lh, dh = head_of("lustig"), head_of("dealer")
            focus = ((lh[0] + dh[0]) / 2, (lh[1] + dh[1]) / 2)
        subs, others = [], []
        if ft == "object":
            if prop and prop[0] == "envelope":
                ex, ey = prop[1]
                subs = [{"cx": ex, "head_y": ey - 30, "foot_y": ey + 30,
                         "half_w": 60}]
            for name, entries in J.items():
                for e in entries:
                    others.append(subject_from_joints(e, head_r_e))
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
            # the other character is an "other" (must not be half-cut)
            for name, entries in J.items():
                if name == who:
                    continue
                for e2 in entries:
                    others.append(subject_from_joints(e2, head_r_e))
        out.append({"video": "eiffel_v5", "shot": sh, "focus": focus,
                    "subjects": subs, "others": others})
    return out


def _chiec_vi_entries():
    import render_cv as C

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
    out = []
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
            px, py, _ = (props["photo"] if props["photo"][2] in ("seen", "held")
                         else props["wallet"])
            focus = (px if px is not None else 960,
                     py if py is not None else 540)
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
        subs, others = [], []
        if ft == "object":
            px, py, _ = (props["photo"] if props["photo"][2] in ("seen", "held")
                         else props["wallet"])
            if px is not None:
                subs = [{"cx": px, "head_y": py - 30, "foot_y": py + 30,
                         "half_w": 60}]
            for name, Jx, hr in (("Minh", Jm, head_r_m),
                                 ("Lan", Jl, head_r_l)):
                if Jx is not None:
                    others.append(subject_from_joints(Jx, hr))
        elif ft == "two_shot_center":
            subs = [subject_from_joints(Jm, head_r_m)]
            if Jl is not None:
                subs.append(subject_from_joints(Jl, head_r_l))
        else:
            if sh.get("subject") == "receiver" and Jl is not None:
                subs = [subject_from_joints(Jl, head_r_l)]
                others = [subject_from_joints(Jm, head_r_m)]
            elif active_line and active_line["speaker"] in chars:
                who = chars[active_line["speaker"]]
                subs = [subject_from_joints(
                    who.joints(),
                    head_r_m if who is chars["Minh"] else head_r_l)]
                other = chars["Lan"] if who is chars["Minh"] else chars["Minh"]
                if Jl is not None:
                    others = [subject_from_joints(other.joints(),
                                                  head_r_l if who is chars["Minh"]
                                                  else head_r_m)]
            elif Jl is not None and scene_no in (2, 3):
                subs = [subject_from_joints(Jl, head_r_l)]
                others = [subject_from_joints(Jm, head_r_m)]
            else:
                subs = [subject_from_joints(Jm, head_r_m)]
                if Jl is not None:
                    others = [subject_from_joints(Jl, head_r_l)]
        out.append({"video": "chiec_vi_v4", "shot": sh, "focus": focus,
                    "subjects": subs, "others": others})
    return out


def _is_placed(box):
    """False for an UNPLACED character's default pose: all joints
    stacked on one x (half_w == 10, the +10 padding only), feet below
    the frame. In Chiếc Ví v4 scene 1 Lan has not entered yet, but the
    reconstruction still reads her joints() -- a 20 px wide, 540 px
    tall sliver at the frame centre that no crop can ever frame
    correctly (it made safe_frame report 5 shots unfixable and
    inflated the partial-overlap count). A real placed character
    always has limb spread (hands +/-0.11H, feet +/-0.06H), so
    half_w >= ~50. Only drop the degenerate box, never a real one."""
    return box is not None and box.get("half_w", 0) > 15


def _drop_unplaced(entries):
    for e in entries:
        e["subjects"] = [s for s in e["subjects"] if _is_placed(s)]
        e["others"] = [o for o in e["others"] if _is_placed(o)]
    return entries


def all_entries():
    return _drop_unplaced(_eiffel_entries() + _chiec_vi_entries())


def motion_test_entries(traj_path):
    """Motion-test segments at scale 1.0, subjects from a traj file."""
    traj = json.loads(Path(traj_path).read_text())
    gy, ch_h = traj["ground_y"], traj["char_h"]
    head_r = ch_h * 0.34 / 2
    out = []
    for seg in ("walk", "run", "kneel_pick", "walk_hold", "handover", "wave"):
        fr = [f for f in traj["frames"] if f["segment"] == seg]
        if not fr:
            continue
        mid = fr[len(fr) // 2]
        subs = [subject_from_joints(mid["joints"][n], head_r)
                for n in ("minh", "lan")]
        out.append({"video": "motion_test", "segment": seg,
                    "shot": {"shot_type": "establishing",
                             "camera": {"scale": 1.0}},
                    "focus": (960, 540), "subjects": subs, "others": []})
    return _drop_unplaced(out)
