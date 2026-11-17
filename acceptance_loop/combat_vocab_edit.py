import pathlib
p = pathlib.Path("/home/hatch/workspace/agent/ai_clip_studio/semantic_contracts.py")
src = p.read_text(encoding="utf-8")
old = '''    # Release destinations (regression matrix, 2026-11-12): the
    # transition table already used RELEASE_PROP; the vocabulary
    # now names it, plus PLACE_ON_SURFACE -- a put-down is neither
    # a pocketing (PUT_AWAY) nor a drop (RELEASE_PROP).
    "RELEASE_PROP", "PLACE_ON_SURFACE",
})'''
new = '''    # Release destinations (regression matrix, 2026-11-12): the
    # transition table already used RELEASE_PROP; the vocabulary
    # now names it, plus PLACE_ON_SURFACE -- a put-down is neither
    # a pocketing (PUT_AWAY) nor a drop (RELEASE_PROP).
    "RELEASE_PROP", "PLACE_ON_SURFACE",
    # Combat / action verbs (Round 22, Mai's combat-system order):
    # strikes, guards, evasions and the paired hit reaction. Each
    # has a compiler mapping (PRIMITIVE_MAP) and a primitive.
    "PUNCH", "KICK", "SLASH", "THRUST", "THROW",
    "BLOCK", "DODGE", "CHARGE", "FIRE", "HIT_REACT",
})'''
assert src.count(old) == 1
p.write_text(src.replace(old, new, 1), encoding="utf-8")
print("vocabulary extended")
