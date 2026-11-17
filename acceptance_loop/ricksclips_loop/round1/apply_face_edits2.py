"""Remaining round-1 face edits (part 2). Same exact-match discipline."""
import py_compile
import sys

BASE = "/home/hatch/workspace/agent/"

EDITS = [
    ("ai_clip_studio/trait_derivation.py",
     """    script dialect; only the GENDER, HAIR, BODY_TYPE, MOUSTACHE and
    GLASSES fields are read""",
     """    script dialect; only the GENDER, HAIR, BODY_TYPE, MOUSTACHE,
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
