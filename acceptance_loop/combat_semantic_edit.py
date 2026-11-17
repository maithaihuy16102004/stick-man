"""Semantic-layer wiring for combat types (Round 22, combat system).

resolve_semantic_action returned None for every combat sentence because
_disambiguate_semantic is an explicit allowlist. Combat actions must
produce SemanticActions like every other compiled action: the scene
graph / preflight / planner consume them, and a sentence that compiles
to DODGE must resolve to DODGE, not to nothing.
"""
import pathlib

p = pathlib.Path("/home/hatch/workspace/agent/ai_clip_studio/action_compiler.py")
src = p.read_text(encoding="utf-8")
edits = []

# 1. Body parts for combat semantic types (body_part has no non-test
#    consumer; free string field on SemanticAction).
old = '''    "SHIELD": "arms",
    "CRACK": "arms",
    "ACTIVATE": "arms",
    "EMIT": "arms",
}'''
new = '''    "SHIELD": "arms",
    "CRACK": "arms",
    "ACTIVATE": "arms",
    "EMIT": "arms",
    "PUNCH": "hand",
    "SLASH": "hand",
    "THRUST": "hand",
    "THROW": "hand",
    "FIRE": "hand",
    "KICK": "foot",
    "BLOCK": "arms",
    "DODGE": "torso",
    "CHARGE": "torso",
    "HIT_REACT": "torso",
}'''
edits.append((old, new))

# 2. Allowlist: combat types resolve identity, confidence 1.0 (the
#    SHIELD/CRACK precedent). Placed before REACH so the fallthrough
#    comment still governs only the no-vocabulary types.
old = '''    if action_type == "REACH":'''
new = '''    if action_type in ("PUNCH", "KICK", "SLASH", "THRUST", "THROW",
                       "BLOCK", "DODGE", "CHARGE", "FIRE",
                       "HIT_REACT"):
        return (action_type, action_type.lower(), 1.0)
    if action_type == "REACH":'''
edits.append((old, new))

# 3. Target resolution: compiler-supplied character targets win for
#    strike types, exactly as for GIVE/HAND_OVER/LOOK_AT/TURN.
old = '''    if sem_type in ("GIVE", "HAND_OVER", "LOOK_AT", "TURN"):
        if target_id:
            return target_id'''
new = '''    if sem_type in ("GIVE", "HAND_OVER", "LOOK_AT", "TURN",
                      "PUNCH", "KICK", "SLASH", "THRUST", "THROW",
                      "FIRE", "HIT_REACT"):
        if target_id:
            return target_id'''
edits.append((old, new))

# 4a. Strikes are contact actions (HAMMER_STRIKE precedent).
old = '''    elif sem_type in ("HAMMER_STRIKE", "WRITE", "SIGN"):
        spatial = "contact"'''
new = '''    elif sem_type in ("HAMMER_STRIKE", "WRITE", "SIGN",
                        "PUNCH", "KICK", "SLASH", "THRUST"):
        spatial = "contact"'''
edits.append((old, new))

# 4b. A block protects, like a shield pose.
old = '''    intent = None
    if sem_type == "SHIELD":
        intent = "protect"'''
new = '''    intent = None
    if sem_type in ("SHIELD", "BLOCK"):
        intent = "protect"'''
edits.append((old, new))

for old, new in edits:
    assert src.count(old) == 1, f"anchor not unique: {old[:60]!r} count={src.count(old)}"
    src = src.replace(old, new, 1)
p.write_text(src, encoding="utf-8")
print("semantic wiring applied:", len(edits), "edits")
