"""Probe: Cycle-18 action gaps render staged motion.

Plans the V5 package with a synthetic 3.0s-per-line timeline and
proves the Cycle-18 resolutions reach the renderer: the weak
role-title map fixes the Cycle-17 "Master ..." misattribution
(CHAR_003, not CHAR_001), "Monkeys follow" stages the troop as
WALK, "tests a weapon's weight" stages RAISE_HAND on CHAR_001
(the document-evidenced proper-name rule breaks the carry chain
that used to hand it to CHAR_004), "feeds one horse" stages REACH
with the horse prop, and the hand/grip sentence resolves to the
stone prop (never the palm). Two shots render; motion + consumed
event ids are measured, never assumed.

Timeline honesty: the first compile (no timeline) gives events
phantom sequential times from t=0, which the renderer's
_shot_action_events clips away for every shot past the first --
the first version of this probe measured that artifact (0
consumed events on SC08_SH01), not the renderer. The probe
therefore recompiles with explicit spans taken from the plan, so
every event's window lands inside its own shot's window, exactly
as the pipeline's measured timeline does.
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops

HOME = Path.home()
OUT = HOME / "workspace/acceptance_loop/cycle18_probe"
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HOME / "workspace/agent"))

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.product_renderer import (  # noqa: E402
    _render_shot, plan_shots)
from ai_clip_studio.scene_graph import build_scene_graph  # noqa: E402
from ai_clip_studio.studio_script_v1 import (  # noqa: E402
    parse_studio_script_v1)
from ai_clip_studio.studio_script_v1_adapter import (  # noqa: E402
    adapt_document)


def _load():
    text = (HOME / "workspace/acceptance_loop/wukong_check"
            / "WUKONG_EP001_V5.studio.md").read_text(encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    package["reference_popups"] = []
    package["meme_overlays"] = []
    lines = [{"line_index": i + 1, "duration": 3.0,
              "speaker": "Tôn Ngộ Không", "kind": "narration",
              "text": "Lời thoại.", "wav": ""}
             for i in range(54)]
    # First pass: plan the shots (no compiled actions needed).
    shots = plan_shots(package, lines, None)
    spans = {}
    for shot in shots:
        did = shot.get("directive_shot_id")
        if not did:
            continue
        start = float(shot.get("start_sec", 0.0))
        end = start + float(shot.get("duration", 0.0))
        if did in spans:
            old_start, old_end = spans[did]
            spans[did] = (min(old_start, start), max(old_end, end))
        else:
            spans[did] = (start, end)
    print("span directives:", len(spans))
    # Second pass: compile against the planned spans so event
    # windows land inside their shots' windows.
    events, unsupported = compile_actions(
        package, timeline={"spans": spans})
    package["compiled_actions"] = {"events": events}
    try:
        package["scene_graph"] = build_scene_graph(
            package, events, semantic_actions=[],
            unsupported=unsupported)
    except Exception as exc:  # noqa: BLE001 - probe fallback
        print("scene graph build failed (probe continues):", exc)
        package["scene_graph"] = {}
    return package, shots, events


def _find(events, shot_id, needle):
    return [e for e in events
            if e.get("shot_id") == shot_id
            and needle in (e.get("directive_text") or "")]


def _diff(a_path, b_path):
    a = Image.open(a_path).convert("RGB")
    b = Image.open(b_path).convert("RGB")
    diff = ImageChops.difference(a, b).convert("L")
    return sum(diff.histogram()[30:])


def _render(package, shots, directive_id, out_name):
    target = None
    for idx, shot in enumerate(shots):
        if shot.get("directive_shot_id") == directive_id:
            target = (idx, shot)
            break
    if target is None:
        print(f"NO {directive_id} SHOT")
        return None, 0, []
    idx, shot = target
    shot["index"] = idx
    out_dir = OUT / out_name
    report = _render_shot({"shot": shot, "package": package,
                           "out_dir": str(out_dir)})
    frames = sorted((out_dir / ("shot_%03d" % idx)).glob("f*.png"))
    motion = _diff(frames[6], frames[min(30, len(frames) - 1)]) \
        if len(frames) > 30 else 0
    print(f"{directive_id}: frames={len(frames)} motion_px={motion} "
          f"events={report.get('action_event_ids')}")
    return frames, motion, report.get("action_event_ids") or []


def main():
    package, shots, events = _load()
    print("planned shots:", len(shots))
    checks = []
    master = _find(events, "SC07_SH01", "Master demonstrates")
    print("Master demonstrates:", [(e["action_type"], e["actor_id"])
                                   for e in master])
    checks.append(bool(master)
                  and master[0]["actor_id"] == "CHAR_003")
    follow = _find(events, "SC03_SH02", "Monkeys follow him inside")
    print("Monkeys follow:", [(e["action_type"], e["actor_id"])
                              for e in follow])
    checks.append(bool(follow) and follow[0]["action_type"] == "WALK"
                  and follow[0]["actor_id"] == "CHAR_002")
    official = _find(events, "SC11_SH02", "Official casually explains")
    print("Official explains:", [(e["action_type"], e["actor_id"])
                                 for e in official])
    checks.append(bool(official)
                  and official[0]["action_type"] == "GESTURE"
                  and official[0]["actor_id"] == "CHAR_007")
    weight = _find(events, "SC08_SH01", "tests a weapon's weight")
    print("Tests weight:", [(e["action_type"], e["actor_id"],
                             e.get("prop_id")) for e in weight])
    checks.append(bool(weight)
                  and weight[0]["action_type"] == "RAISE_HAND"
                  and weight[0]["actor_id"] == "CHAR_001")
    feed = _find(events, "SC11_SH01", "feeds one horse")
    print("Feeds horse:", [(e["action_type"], e["actor_id"],
                            e.get("prop_id")) for e in feed])
    checks.append(bool(feed) and feed[0]["action_type"] == "REACH"
                  and "ngựa" in (feed[0].get("prop_id") or ""))
    grip = _find(events, "SC01_SH01", "grips a small rock")
    print("Grips rock:", [(e["action_type"], e["actor_id"],
                           e.get("prop_id")) for e in grip])
    checks.append(bool(grip) and grip[0]["actor_id"] == "CHAR_001"
                  and "thạch" in (grip[0].get("prop_id") or ""))
    bird = _find(events, "SC07_SH01",
                 "Wukong transforms briefly into a bird")
    print("Transforms bird:", [(e["action_type"], e["actor_id"])
                               for e in bird])
    checks.append(bool(bird)
                  and bird[0]["action_type"] == "TRANSFORM"
                  and bird[0]["actor_id"] == "CHAR_001")
    frames1, motion1, ids1 = _render(package, shots, "SC03_SH02",
                                     "sc03_sh02")
    checks.append(motion1 > 500 and any(
        e["action_id"] in ids1 for e in follow))
    frames2, motion2, ids2 = _render(package, shots, "SC08_SH01",
                                     "sc08_sh01")
    checks.append(motion2 > 500 and any(
        e["action_id"] in ids2 for e in weight))
    if frames1:
        print("eye check:", frames1[min(30, len(frames1) - 1)])
    if frames2:
        print("eye check:", frames2[min(30, len(frames2) - 1)])
    print("CHECKS:", checks)
    print("PROBE:", "PASS" if all(checks) else "FAIL")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
