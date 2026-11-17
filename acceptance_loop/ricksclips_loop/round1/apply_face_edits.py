"""Apply RicksClips loop round-1 face edits with exact-string replacement.

Every replacement asserts a unique match before writing. Run once from
~/workspace/agent. This is a work script, not engine code.
"""
import py_compile
import sys

BASE = "/home/hatch/workspace/agent/"

EDITS = [
    # ---- character_art.py ----
    ("ai_clip_studio/animation/character_art.py",
     """  shadow). The reference face has NO brows -- v4 draws brows only
  when the expression actually moves them, so the neutral face
  matches the reference exactly.""",
     """  shadow). The v4 reference face had NO brows; the RicksClips loop
  round 1 (2026-11-14, Mai: full scope incl. character) supersedes
  that: brows are always drawn, short and thick, following the
  RicksClips reference where brows carry most of the expression."""),
    ("ai_clip_studio/animation/character_art.py",
     """    symbols -- the face is eyes + brows + mouth in the same line, and
    the neutral face has no brows at all.""",
     """    symbols -- the face is eyes + brows + mouth in the same line;
    brows are always drawn (flat in neutral), short and thick."""),
    ("ai_clip_studio/animation/character_art.py",
     """    # v4: deltas are LARGER than v3 on purpose -- v3's expressions
    # were too subtle to tell apart at small size (Mai's verdict).
    # Neutral stays exactly the reference face: two eyes + a line
    # mouth, no brows (brows are only drawn when an expression moves
    # them, see _draw_face).""",
     """    # v4: deltas are LARGER than v3 on purpose -- v3's expressions
    # were too subtle to tell apart at small size (Mai's verdict).
    # RicksClips loop round 1: neutral keeps flat (zero-delta) brows,
    # but brows are DRAWN in every state -- the old browless neutral
    # is superseded (see _draw_face)."""),
    ("ai_clip_studio/animation/character_art.py",
     """    brow_w = max(3.0, 0.007 * H)
    # v4: the reference face has NO brows. Brows are only drawn when the
    # expression actually moves them, so the neutral face matches the
    # reference exactly (two eyes + a small mouth, nothing else).
    show_brows = (abs(params["brow_in"]) + abs(params["brow_out"])
                  + abs(params["brow_asym"])) > 0.05""",
     """    # RicksClips loop round 1 (2026-11-14): brows are ALWAYS drawn,
    # short and THICK -- the reference's primary expression carrier.
    # Neutral brows sit flat; expressions move them. The F4 clamp
    # below still keeps every brow end on the forehead.
    brow_w = max(4.0, 0.014 * H)"""),
    ("ai_clip_studio/animation/character_art.py",
     """        # Brow: short line above the eye; inner end carries the mood,
        # brow_asym raises exactly one brow (thinking / doubtful).
        # Skipped entirely when the expression leaves the brows flat
        # (neutral) -- the reference face has no brows.""",
     """        # Brow: short thick line above the eye; inner end carries the
        # mood, brow_asym raises exactly one brow (thinking /
        # doubtful). Always drawn, including flat neutral brows."""),
    ("ai_clip_studio/animation/character_art.py",
     """        if show_brows:
            draw.line([inner, outer], fill=ink, width=int(brow_w))""",
     """        draw.line([inner, outer], fill=ink, width=int(brow_w))"""),
    ("ai_clip_studio/animation/character_art.py",
     """    if _style == "toothbrush":
        _mw = 0.07 * r
        draw.rectangle([mx - _mw, my - 0.30 * r,
                        mx + _mw, my - 0.08 * r], fill=ink)""",
     """    if _style == "toothbrush":
        # RicksClips loop round 1: wider than tall, sitting ON the
        # mouth line -- the old tall narrow bar read as a nose in
        # close-up (QA D10). Small dark block directly above the lip.
        _mw = 0.11 * r
        draw.rectangle([mx - _mw, my - 0.16 * r,
                        mx + _mw, my - 0.02 * r], fill=ink)"""),
    ("ai_clip_studio/animation/character_art.py",
     """    elif _style == "full":
        draw.rounded_rectangle([mx - 0.35 * r, my - 0.30 * r,
                                mx + 0.35 * r, my - 0.08 * r],
                               radius=int(0.06 * r), fill=ink)""",
     """    elif _style == "full":
        draw.rounded_rectangle([mx - 0.35 * r, my - 0.28 * r,
                                mx + 0.35 * r, my - 0.02 * r],
                               radius=int(0.06 * r), fill=ink)"""),
    ("ai_clip_studio/animation/character_art.py",
     """        else:
            draw.pieslice([hx - r, hy - r, hx + r, hy + r * 0.75],
                          180, 360, fill=ink)
        return""",
     """        else:
            # RicksClips loop round 1: curved nape hairline following
            # the head circle -- the old flat pieslice chord read as
            # a solid dark disc in over-the-shoulder shots (QA D13).
            # Deeper chord + downward bow: hair dips at the nape.
            _hair_cap(draw, hx, hy, r, ink, chord=0.30, bow=-0.12)
        return"""),
    # ---- trait_derivation.py ----
    ("ai_clip_studio/trait_derivation.py",
     """_HAT_MARKERS = ("bowler", "mũ nồi", "mũ quả dưa", "mũ phớt")""",
     """_HAT_MARKERS = ("bowler", "mũ nồi", "mũ quả dưa", "mũ phớt")

# One-eye characters (general face trait): an explicit EYES field wins;
# otherwise a lexical cue in the character's own text. "cyclops" is a
# species word -- a cyclops is one-eyed by definition -- the same
# family as the species keyword scan, never a name lookup. Both
# accented and unaccented Vietnamese forms are listed because _norm
# keeps diacritics. ("one eyed": _norm turns hyphens into spaces.)
_ONE_EYE_MARKERS = ("một mắt", "mot mat", "một con mắt", "mot con mat",
                    "chỉ có một mắt", "chi co mot mat", "độc nhãn",
                    "doc nhan", "one eye", "one eyed", "single eye",
                    "cyclops", "cyclopes")"""),
    ("ai_clip_studio/trait_derivation.py",
     """    ``fields`` is the verbatim fields dict of the newer
    script dialect; only the GENDER, HAIR, BODY_TYPE, MOUSTACHE and
    GLASSES fields are read""",
     """    ``fields`` is the verbatim fields dict of the newer
    script dialect; only the GENDER, HAIR, BODY_TYPE, MOUSTACHE,
    GLASSES and EYES fields are read"""),
    ("ai_clip_studio/trait_derivation.py",
     """    glasses_field = _field_text(fields, "GLASSES").strip().lower()
    if glasses_field in ("yes", "true", "1", "đeo kính", "có"):
        glasses = True
    elif glasses_field in ("no", "false", "0", "none", "không"):
        glasses = False
    else:
        glasses = _has_any_word(scan, _GLASSES_MARKERS)""",
     """    glasses_field = _field_text(fields, "GLASSES").strip().lower()
    if glasses_field in ("yes", "true", "1", "đeo kính", "có"):
        glasses = True
    elif glasses_field in ("no", "false", "0", "none", "không"):
        glasses = False
    else:
        glasses = _has_any_word(scan, _GLASSES_MARKERS)
    # Eye count (general face trait): an explicit EYES field wins --
    # a field that says nothing about one eye means two eyes, even
    # when the scan would match (e.g. EYES: "Large expressive eyes").
    # Otherwise a lexical one-eye cue in the character's own text.
    eyes_field = _norm(_field_text(fields, "EYES"))
    if eyes_field:
        eye_count = 1 if _has_any_word(eyes_field, _ONE_EYE_MARKERS) else 2
    else:
        eye_count = 1 if _has_any_word(scan, _ONE_EYE_MARKERS) else 2"""),
    ("ai_clip_studio/trait_derivation.py",
     """        "moustache_style": moustache_style,
        "glasses": glasses,""",
     """        "moustache_style": moustache_style,
        "glasses": glasses,
        "eye_count": eye_count,"""),
    ("ai_clip_studio/trait_derivation.py",
     """    glasses = raw.get("glasses")
    if glasses is not None:
        if isinstance(glasses, bool):
            cleaned["glasses"] = glasses
        else:
            dropped.append(
                f"{who}: glasses {glasses!r} is not a boolean; dropped")
    color = raw.get("jacket_color")""",
     """    glasses = raw.get("glasses")
    if glasses is not None:
        if isinstance(glasses, bool):
            cleaned["glasses"] = glasses
        else:
            dropped.append(
                f"{who}: glasses {glasses!r} is not a boolean; dropped")
    eye_count = raw.get("eye_count")
    if eye_count is not None:
        if eye_count in (1, 2) and not isinstance(eye_count, bool):
            cleaned["eye_count"] = int(eye_count)
        else:
            dropped.append(
                f"{who}: eye_count {eye_count!r} is not 1 or 2; dropped")
    color = raw.get("jacket_color")"""),
    # ---- adapter ----
    ("ai_clip_studio/studio_script_v1_adapter.py",
     """            "glasses": render_traits["glasses"],
            # Generic visual profile (species-neutral) + its flat""",
     """            "glasses": render_traits["glasses"],
            "eye_count": render_traits["eye_count"],
            # Generic visual profile (species-neutral) + its flat"""),
    ("ai_clip_studio/studio_script_v1_adapter.py",
     """                "glasses": traits["glasses"],
                "visual_profile": dict(""",
     """                "glasses": traits["glasses"],
                "eye_count": traits.get("eye_count", 2),
                "visual_profile": dict("""),
    # ---- product_renderer.py ----
    ("ai_clip_studio/product_renderer.py",
     """    elif _has_any_word(desc, _GLASSES_PHRASES):
        kwargs["glasses"] = True
    # Species features (generic visual profile): explicit contract data""",
     """    elif _has_any_word(desc, _GLASSES_PHRASES):
        kwargs["glasses"] = True
    # Eye count (general face trait): explicit contract data only --
    # a value outside {1, 2} fails loudly, never silently defaults.
    if "eye_count" in char:
        _eye_count = char["eye_count"]
        if isinstance(_eye_count, bool) or _eye_count not in (1, 2):
            raise ValueError(
                f"unknown eye_count for {name!r}: {_eye_count!r} "
                "(expected 1 or 2)")
        kwargs["eye_count"] = int(_eye_count)
    # Species features (generic visual profile): explicit contract data"""),
]


def main():
    touched = set()
    for rel, old, new in EDITS:
        path = BASE + rel
        text = open(path, encoding="utf-8").read()
        n = text.count(old)
        if n != 1:
            print(f"ABORT: {rel}: match count {n} for {old[:60]!r}")
            sys.exit(1)
        open(path, "w", encoding="utf-8").write(text.replace(old, new))
        touched.add(path)
        print(f"OK {rel}")
    for path in sorted(touched):
        py_compile.compile(path, doraise=True)
    print("COMPILE_OK", len(touched), "files,", len(EDITS), "edits")


if __name__ == "__main__":
    main()
