"""R18-1 (R17-D1) cue-coverage gate + R18-2 (R17-D2) child-scale
retirement. Assert-guarded: nothing is written unless every
replacement matches exactly once.
"""
from pathlib import Path

AGENT = Path("/home/hatch/workspace/agent")


def edit(path, old, new):
    p = AGENT / path
    text = p.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path, text.count(old), old[:70])
    p.write_text(text.replace(old, new), encoding="utf-8")
    print("edited", path)


# --- R18-1: gate prop-affecting legacy poses on same-family event
# coverage in THIS span (product_renderer pose section). ---
edit(
    "ai_clip_studio/product_renderer.py",
    """        _compiled_motion = bool(_shot_events)
        if "board" in cues and not _compiled_motion:""",
    """        _compiled_motion = bool(_shot_events)
        # Round 18 (R17-D1): the round-7 _compiled_motion guard
        # covered locomotion only, so a scene-leaked "give" cue
        # staged a phantom handover in a split shot whose
        # handover event belongs to a later span (Loop 02 #15:
        # the key sat at the unreachable meeting point while
        # An's hand never contacted it). A prop-affecting legacy
        # pose stages only when an event of the same family
        # covers THIS span -- or when the package has no compiled
        # actions at all (free-form, where cues are the only
        # motion source). When an event covers the span, the W4
        # loop owns the pose anyway, so the gate changes nothing
        # there.
        _shot_types = {e.get("action_type") for e in _shot_events}
        _give_covered = (not _compiled_all) or (
            "HAND_OVER" in _shot_types)
        _pick_covered = (not _compiled_all) or bool(
            {"BEND_PICK", "KNEEL_PICK"} & _shot_types)
        if "board" in cues and not _compiled_motion:""",
)
edit(
    "ai_clip_studio/product_renderer.py",
    """        elif "bend_pick" in cues:
            prop_x, prop_y = ax + 220, ground_ys[actor] - 6""",
    """        elif "bend_pick" in cues and _pick_covered:
            prop_x, prop_y = ax + 220, ground_ys[actor] - 6""",
)
edit(
    "ai_clip_studio/product_renderer.py",
    """        elif "give" in cues and other is not None:""",
    """        elif "give" in cues and other is not None \\
                and _give_covered:""",
)

# --- R18-2: retire the implicit child 0.75 scale default. Since
# R17-D13 the template ratio (child 400/560) reaches the render
# through map_character AND through char_scales, the adapter's
# implicit 0.75 double-counted: children rendered at
# 783 x 0.75 x 400/560 = 419 instead of the designed 559.
# Explicit scale_ratio traits still compose on top. ---
edit(
    "ai_clip_studio/studio_script_v1_adapter.py",
    """        if scale_value is None and not (is_narrator or is_extra):
            # Declared child, no explicit scale: 3/4 adult height.
            age_match = re.search(r"\\d+", _field_text(fields, "AGE"))
            if age_match and 1 <= int(age_match.group(0)) < CHILD_AGE_MAX:
                scale_value = CHILD_SCALE_RATIO
                v1_notes.append(
                    f"character {name!r}: AGE {age_match.group(0)} "
                    f"-> child scale {CHILD_SCALE_RATIO} (no explicit "
                    f"scale declared; head ratio stays locked)")""",
    """        # Round 18 (R17-D2): NO implicit child scale. The old
        # default (AGE < 14 -> 0.75) double-counted once R17-D13
        # put the template ratio (child 400/560) into the render:
        # children came out at 783 x 0.75 x 400/560 = 419
        # instead of the designed 559. Child smallness is now
        # the template ratio's job alone; an explicit
        # scale_ratio trait still composes on top of it.""",
)
edit(
    "ai_clip_studio/studio_script_v1_adapter.py",
    """# A declared child (AGE < 14, no explicit scale) renders at 3/4
# adult height -- the same scale_ratio mechanism as the Titan
# scale variant, driven by the script's own AGE field. The head
# ratio stays locked at 0.34; only the whole-figure height scales.
CHILD_SCALE_RATIO = 0.75
CHILD_AGE_MAX = 14""",
    """# RETIRED in round 18 (R17-D2): a declared child used to get an
# implicit 0.75 scale_ratio, which double-counted once R17-D13
# put the template ratio into the render. Kept for reference;
# nothing reads them anymore.
CHILD_SCALE_RATIO = 0.75
CHILD_AGE_MAX = 14""",
)
print("ALL EDITS APPLIED")
