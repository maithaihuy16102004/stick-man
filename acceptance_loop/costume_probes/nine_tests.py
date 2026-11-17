"""The 9 costume render tests from Mai's V4 spec (TEST_BEFORE_FULL_RENDER).

Real V4 shots (via plan_shots + the live compiler) for T1/T2/T3/T5/T6,
plus a synthetic 3-shot probe script (character + prop blocks copied
VERBATIM from the V4 file; only CHAR_001's COSTUME_CHANGE lines are
replaced by a single SCENE 1: WK05 change, documented in the probe
header) for T4/T7/T8 -- the V4 script stages no staff combat and
CHAR_013 never shares a shot with anyone.

T9 (all-14 lineup) is covered by the design-sheet lineup; this script
does not re-render it.

Writes stills/frames + report.json under
acceptance_loop/costume_probes/nine_tests/.

Run: cd ~/workspace/agent && PYTHONPATH=~/workspace/agent python3 \
  ~/workspace/acceptance_loop/costume_probes/nine_tests.py
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/agent")

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.costume_system import resolve_package_costumes  # noqa: E402
from ai_clip_studio.product_renderer import _render_shot, plan_shots  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402

V4 = Path("/home/hatch/workspace/acceptance_loop/wukong_check/"
          "WUKONG_EP001_V4.studio.md")
OUT = Path("/home/hatch/workspace/acceptance_loop/costume_probes/nine_tests")
PROBE_SCRIPT = Path("/home/hatch/workspace/acceptance_loop/costume_probes/"
                    "wukong_synth_probe.studio.md")


def _extract_block(text, header):
    start = text.index(header)
    nxt = text.find("\n## ", start + len(header))
    return text[start:nxt if nxt != -1 else len(text)].strip() + "\n"


def build_probe_script(v4_text):
    """Assemble the synthetic probe script from verbatim V4 blocks."""
    blocks = []
    for cid in ("CHAR_001", "CHAR_003", "CHAR_009", "CHAR_010",
                "CHAR_013"):
        blocks.append(_extract_block(v4_text, f"## CHARACTER: {cid}"))
    blocks.append(_extract_block(v4_text, "## PROP: PROP_004"))
    blocks.append(_extract_block(v4_text, "## LOCATION: LOC_002"))
    body = "\n\n".join(blocks)
    # CHAR_001's 13 V4 changes reference SC01..SC21, which do not
    # exist in this 1-scene probe. Keep exactly one probe-only
    # change so every probe shot wears WK05 (the hero state under
    # test). This edit is probe-only; the V4 file is untouched.
    kept = False
    lines = []
    for line in body.splitlines():
        if line.startswith("COSTUME_CHANGE:"):
            if not kept:
                lines.append("COSTUME_CHANGE: SCENE 1: WK05")
                kept = True
            continue
        lines.append(line)
    body = "\n".join(lines) + "\n"
    header = """# SYNTHETIC PROBE -- NOT A STORY SCRIPT. Character/prop/
# location blocks copied verbatim from WUKONG_EP001_V4.studio.md.
# CHAR_001's COSTUME_CHANGE lines replaced by one probe-only
# "SCENE 1: WK05" change (V4 scene numbers do not exist here).
# Rendered via _render_shot probes only, never a pipeline draft.

## PROJECT

PROJECT_ID: WUKONG_SYNTH_PROBE_01
TITLE: Probe -- WK05 combat + silhouettes
EPISODE: PROBE-01
GENRE: Animated Short Story
LANGUAGE: vi-VN
STORYTELLING_MODE: FIRST_PERSON_ROLEPLAY
PRIMARY_CHARACTER: CHAR_001
EXTERNAL_NARRATOR: NONE
PLATFORM: YouTube
ASPECT_RATIO: 16:9
RESOLUTION: 1920x1080
FPS: 24
DURATION_MODE: AUDIO_DRIVEN

## VISUAL_STYLE

STYLE: Premium Stylized 2.5D Cartoon Animation
QUALITY_REFERENCE: Ricks Clips
HEAD_RATIO: 0.34
HEAD_RATIO_DEFAULT: 0.34
HEAD_RATIO_MODE: CHARACTER_SPECIFIC
BODY_STYLE: Fully articulated cartoon body
OUTLINE: Clean, rounded, consistent

"""
    scenes = """
## SCENE: SC01

LOCATION: LOC_002
TITLE: Probe staging
STORY_PURPOSE: Costume render tests T4/T7/T8.

### SHOT: SC01_SH01

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_010
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: P001
SPEAKER: CHAR_001
TEXT: "Thử gậy đây."

ACTION:
- Mandatory: CHAR_001 slashes CHAR_010 with Như Ý Kim Cô Bổng.

### SHOT: SC01_SH02

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_001, CHAR_013
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: P002
SPEAKER: CHAR_001
TEXT: "Đối mặt."

ACTION:
- Mandatory: CHAR_001 and CHAR_013 stand facing each other.

### SHOT: SC01_SH03

CAMERA: MEDIUM_TWO_SHOT
SUBJECT: CHAR_003, CHAR_009
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: P003
SPEAKER: CHAR_001
TEXT: "Hai vị tiên."

ACTION:
- Mandatory: CHAR_003 and CHAR_009 stand facing each other.
"""
    return header + body + scenes


def _attach_compiled(package, shots):
    spans = {}
    clock = 0.0
    for s in shots:
        did = s.get("directive_shot_id")
        if did:
            span = spans.setdefault(str(did), [clock, clock])
            span[1] = clock + float(s["duration"])
        clock += float(s["duration"])
    events, unsupported = compile_actions(
        package, timeline={"spans": spans})
    package["compiled_actions"] = {
        "events": events, "unsupported": unsupported,
        "spans_supplied": True, "compile_error": None,
    }
    return events, unsupported


def _render(package, shot, out_dir, still_only):
    out_dir.mkdir(parents=True, exist_ok=True)
    return _render_shot({"shot": shot, "package": package,
                         "out_dir": str(out_dir),
                         "still_only": still_only})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    v4_text = V4.read_text(encoding="utf-8")

    # ---- Real V4 shots -------------------------------------------
    package = adapt_document(parse_studio_script_v1(v4_text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0}
                  for i in range(54)])
    for i, s in enumerate(shots):
        s["index"] = i
    events, unsupported = _attach_compiled(package, shots)
    report["v4_events"] = len(events)
    report["v4_unsupported"] = len(unsupported)
    by_id = {s.get("directive_shot_id"): s for s in shots}
    for test_id, shot_id in (
            ("T1_WK01_SC02_SH01", "SC02_SH01"),
            ("T2a_WK04_hat_on_SC10_SH02", "SC10_SH02"),
            ("T2b_WK04_hat_off_SC11_SH01", "SC11_SH01"),
            ("T3_WK05_hero_SC09_SH02", "SC09_SH02"),
            ("T5_cloud_ride_SC06_SH03", "SC06_SH03"),
            ("T6_WK06_restraint_SC01_SH01", "SC01_SH01")):
        shot = by_id[shot_id]
        res = _render(package, shot, OUT / test_id, True)
        report[test_id] = {
            "shot": shot_id,
            "costume_variants": shot.get("costume_variants"),
            "still": str(OUT / test_id / ("shot_%03d" % shot["index"])
                         / "still.png"),
            "frames_written": res.get("frames_written"),
        }
        print("rendered", test_id, "->",
              report[test_id]["still"])

    # ---- Synthetic probe -----------------------------------------
    probe_text = build_probe_script(v4_text)
    PROBE_SCRIPT.write_text(probe_text, encoding="utf-8")
    pdoc = parse_studio_script_v1(probe_text)
    print("probe parse errors:", pdoc.validation_errors)
    ppackage = adapt_document(pdoc)
    plan = resolve_package_costumes(ppackage)
    report["probe_costume_states"] = plan["states"]
    report["probe_costume_gaps"] = plan["gaps"]
    loc = (ppackage.get("scenes") or [{}])[0].get("location") or {}
    pshots = []
    for i, directive in enumerate(ppackage["shot_directives"]):
        shot = dict(directive)
        shot["directive_shot_id"] = directive.get("shot_id")
        shot["duration"] = 3.0
        shot["start_sec"] = 3.0 * i
        shot["index"] = 100 + i
        shot["kind"] = "action"
        shot["scene"] = directive.get("scene", "SC01")
        shot["speaker"] = None
        shot["actor"] = None
        shot["text"] = ""
        shot["v1_location"] = loc.get("v1_location")
        shot["time_of_day"] = loc.get("time_of_day", "day")
        shot["mood"] = loc.get("mood", "warm")
        variants = {}
        for name, per_shot in plan["by_name"].items():
            art = per_shot.get(shot["directive_shot_id"])
            if art is not None:
                variants[name] = art
        if variants:
            shot["costume_variants"] = variants
        pshots.append(shot)
    pevents, pun = _attach_compiled(ppackage, pshots)
    report["probe_events"] = [
        {"type": e["action_type"], "actor": e["actor_id"],
         "target": e.get("target_id"), "prop": e.get("prop_id"),
         "start": e["start_time"], "end": e["end_time"],
         "primitive": (e.get("required_pose") or {}).get("primitive")}
        for e in pevents]
    report["probe_unsupported"] = [
        {"text": u.get("directive_text"), "category": u.get("category")}
        for u in pun]
    print("probe events:", json.dumps(report["probe_events"], indent=1))
    # T4: full frames, strike frame extracted at the SLASH contact.
    res = _render(ppackage, pshots[0], OUT / "T4_staff_combat", False)
    report["T4_staff_combat"] = {
        "frames_written": res.get("frames_written"),
        "out_dir": str(OUT / "T4_staff_combat"),
    }
    print("rendered T4 ->", report["T4_staff_combat"])
    for test_id, shot in (("T7_erlang_silhouette", pshots[1]),
                          ("T8_bodhi_laojun_silhouette", pshots[2])):
        res = _render(ppackage, shot, OUT / test_id, True)
        report[test_id] = {
            "still": str(OUT / test_id / ("shot_%03d" % shot["index"])
                         / "still.png"),
            "frames_written": res.get("frames_written"),
        }
        print("rendered", test_id)
    (OUT / "report.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False),
        encoding="utf-8")
    print("report:", OUT / "report.json")


if __name__ == "__main__":
    main()
