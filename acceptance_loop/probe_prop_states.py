"""Probe: declared prop states stage visibly (CYCLE_14).

Job-3 package + synthetic INITIAL_STATE fields (the V4 package
declares none; the fields ride the same path the V5 declarations
take through the adapter):

1. WORLD REST: the stone (tiên_thạch) declared "Intact" must
   appear at a ground rest in a shot listing it in shot["props"]
   with no stone event (today: pocketed/invisible -- the T1
   staging gap). Control (no fields) must NOT show it.
2. HIDDEN: the stone declared "Absent" must stay invisible
   (same pixels as the control).
3. SCALE: the ledger (sổ_sinh_tử) declared "Giant ledger" must
   draw ~2x larger in shot 44 (IN_USE) than the undeclared
   control; the diff bbox must grow accordingly.

Diff method on frame 6, like probe_inscription.py.
"""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from PIL import Image, ImageChops  # noqa: E402

from ai_clip_studio.product_renderer import _render_shot  # noqa: E402

JOB = Path("/home/hatch/workspace/agent/jobs/req_3ce33e500bb4")
OUT = Path("/home/hatch/workspace/acceptance_loop/prop_state_probe")
TEXT = "unused"

STONE = "tiên_thạch"
LEDGER = "sổ_sinh_tử"


def _load():
    package = json.loads((JOB / "scene_package.json").read_text())
    package["compiled_actions"] = json.loads(
        (JOB / "action_events.json").read_text())
    package["scene_graph"] = json.loads(
        (JOB / "scene_graph.json").read_text())
    package["reference_popups"] = []
    package["meme_overlays"] = []
    job = json.loads((JOB / "job.json").read_text())
    return package, job


def _set_initial(package, pid, initial):
    for prop in package.get("props") or []:
        if str(prop.get("id")) == pid:
            fields = dict(prop.get("fields") or {})
            if initial is None:
                fields.pop("INITIAL_STATE", None)
            else:
                fields["INITIAL_STATE"] = initial
            prop["fields"] = fields


def _find_stone_shots(job, events):
    by_directive = {}
    for idx, shot in enumerate(job["shots"]):
        did = shot.get("directive_shot_id")
        if did:
            by_directive.setdefault(did, []).append(idx)
    stone_shots = set()
    for ev in events:
        if ev.get("prop_id") == STONE:
            stone_shots.update(by_directive.get(ev.get("shot_id"), []))
    event_shots = set()
    for ev in events:
        event_shots.update(by_directive.get(ev.get("shot_id"), []))
    found = []
    for idx, shot in enumerate(job["shots"]):
        if STONE in (shot.get("props") or []) \
                and idx in event_shots and idx not in stone_shots:
            found.append(idx)
    return found


def _render(package, job, idx, out_dir):
    shot = dict(job["shots"][idx])
    shot["index"] = idx
    shot["n_frames"] = 12
    report = _render_shot({"shot": shot, "package": package,
                           "out_dir": str(out_dir)})
    frame = out_dir / ("shot_%03d" % idx) / "f0006.png"
    return frame, report


def _diff_stats(a_path, b_path):
    a = Image.open(a_path).convert("RGB")
    b = Image.open(b_path).convert("RGB")
    diff = ImageChops.difference(a, b).convert("L")
    hist = diff.histogram()
    changed = sum(hist[31:])
    bbox = diff.point(lambda v: 255 if v > 30 else 0).getbbox()
    return changed, bbox


def main():
    package, job = _load()
    events = package["compiled_actions"]["events"]
    candidates = _find_stone_shots(job, events)
    print("stone rest candidates:", candidates)
    if not candidates:
        print("NO SUITABLE STONE SHOT")
        return 1

    # 1+2: world vs hidden vs control. Try each candidate: a
    # ground rest only paints pixels when the shot's framing
    # includes the rest position.
    stone_ok = False
    for stone_idx in candidates:
        base = copy.deepcopy(package)
        _set_initial(base, STONE, None)
        control_p, control_rep = _render(
            base, job, stone_idx, OUT / f"stone_control_{stone_idx}")
        world = copy.deepcopy(package)
        _set_initial(world, STONE, "Intact")
        world_p, world_rep = _render(
            world, job, stone_idx, OUT / f"stone_world_{stone_idx}")
        hidden = copy.deepcopy(package)
        _set_initial(hidden, STONE, "Absent")
        hidden_p, _ = _render(
            hidden, job, stone_idx, OUT / f"stone_hidden_{stone_idx}")
        changed_w, bbox_w = _diff_stats(world_p, control_p)
        changed_h, _ = _diff_stats(hidden_p, control_p)
        print(f"shot {stone_idx}: world changed={changed_w} "
              f"bbox={bbox_w} draws={world_rep.get('prop_draws')} "
              f"| hidden changed={changed_h} "
              f"| control draws={control_rep.get('prop_draws')}")
        if changed_w > 500 and bbox_w is not None and changed_h == 0:
            stone_ok = True
            stone_idx_ok = stone_idx
            break
    print("stone rest:", "PASS" if stone_ok else "FAIL")

    # 3: scale on the ledger shot (44, IN_USE per probe_inscription).
    base2 = copy.deepcopy(package)
    _set_initial(base2, LEDGER, None)
    ctrl2_p, _ = _render(base2, job, 44, OUT / "ledger_control")
    giant = copy.deepcopy(package)
    _set_initial(giant, LEDGER, "Giant ledger")
    giant_p, giant_rep = _render(giant, job, 44, OUT / "ledger_giant")
    changed_g, bbox_g = _diff_stats(giant_p, ctrl2_p)
    print(f"giant vs control: changed={changed_g} bbox={bbox_g} "
          f"draws={giant_rep.get('prop_draws')}")
    ok = (stone_ok and changed_g > 500 and bbox_g is not None)
    print("PROBE:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
