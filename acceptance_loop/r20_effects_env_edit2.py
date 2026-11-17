"""R20-3c follow-up: forge smoke births at the chimney mouth and
is flagged rising; distant artillery smoke stays static. The
rise slows so the plume stays in frame longer.
"""
from pathlib import Path

AGENT = Path("/home/hatch/workspace/agent")


def edit(path, old, new):
    p = AGENT / path
    text = p.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path, text.count(old), old[:70])
    p.write_text(text.replace(old, new), encoding="utf-8")
    print("edited", path)


edit(
    "ai_clip_studio/environment_v2.py",
    '''    elements.append(_el(
        "forge_smoke", "smoke", "BG", "blob", (-3.2, 5.3, -6.5),
        (1.4, 0.9, 0.8), (120, 112, 104), "smoke",
        extra={"suspension": "forge smoke rises from the chimney"}))''',
    '''    elements.append(_el(
        # Round 20: the centre is the chimney mouth -- the
        # animated puffs are born here (the static blob is
        # the fallback for non-animated paths). ``rises``
        # flags it for the per-frame smoke animator; distant
        # artillery smoke has no flag and stays static.
        "forge_smoke", "smoke", "BG", "blob", (-3.2, 4.7, -6.5),
        (1.4, 0.9, 0.8), (120, 112, 104), "smoke",
        extra={"suspension": "forge smoke rises from the chimney",
               "rises": True}))''',
)

edit(
    "ai_clip_studio/environment_v2.py",
    '''        vy = rng.uniform(0.020, 0.035)''',
    '''        vy = rng.uniform(0.012, 0.022)''',
)
print("ALL EDITS APPLIED")
