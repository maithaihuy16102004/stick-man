import pathlib
p = pathlib.Path("/home/hatch/workspace/agent/ai_clip_studio/action_compiler.py")
src = p.read_text(encoding="utf-8")
old = '''    "REACT": "REACT",
    "RELEASE_PROP": "RELEASE",
    "PLACE_ON_SURFACE": "RELEASE",
}'''
new = '''    "REACT": "REACT",
    "RELEASE_PROP": "RELEASE",
    "PLACE_ON_SURFACE": "RELEASE",
    # Combat verbs (Round 22): semantic type == compiler verb.
    "PUNCH": "PUNCH",
    "KICK": "KICK",
    "SLASH": "SLASH",
    "THRUST": "THRUST",
    "THROW": "THROW",
    "BLOCK": "BLOCK",
    "DODGE": "DODGE",
    "CHARGE": "CHARGE",
    "FIRE": "FIRE",
    "HIT_REACT": "HIT_REACT",
}'''
assert src.count(old) == 1
p.write_text(src.replace(old, new, 1), encoding="utf-8")
print("verb map extended")
