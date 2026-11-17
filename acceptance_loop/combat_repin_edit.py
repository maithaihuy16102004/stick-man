"""Mechanism-verified re-pins for the combat system (Round 22).

Zeus SC09's 3 combat lines now compile (THROW/DODGE/FIRE) and resolve
semantic records. Every new number below was recomputed from the
mechanism AND matched against actual output before this edit:
events 77->80, semantic actions 53->56, VOCABULARY_GAP 55->53,
ROUTED 28->27, unsupported entries 91->88, preflight warnings 29->26.
"""
import pathlib

ROOT = pathlib.Path("/home/hatch/workspace/agent/ai_clip_studio/tests")

# --- 1. Family 4: the dodge sentence is no longer a CROUCH sentence.
p = ROOT / "test_semantic_regression_matrix.py"
src = p.read_text(encoding="utf-8")
old = '''    PARAPHRASES = (
        ("Hùng cúi người tránh cành cây.", "CROUCH"),
        ("Hùng khom người né viên đá bay tới.", "CROUCH"),'''
new = '''    # Round 22: "Hùng khom người né viên đá bay tới." left this
    # family -- "né" is a dodge verb, so it resolves DODGE now
    # (covered in test_combat_round22.TestCombatSemanticRecords).
    # The crouch-vs-pickup discrimination this family guards is
    # unchanged: no paraphrase below compiles to a pickup.
    PARAPHRASES = (
        ("Hùng cúi người tránh cành cây.", "CROUCH"),'''
assert src.count(old) == 1
p.write_text(src.replace(old, new, 1), encoding="utf-8")

# --- 2. Zeus event/semantic counts.
p = ROOT / "test_semantic_role_resolution.py"
src = p.read_text(encoding="utf-8")
old = '''        # 77 = 62 (regression matrix) + 3 "nâng" lifts + 12
        # EXPRESSION_HOLD events; semantic actions 53 = 50 + 3 lifts.
        self.assertEqual(len(events), 77)
        self.assertEqual(len(resolve_semantic_actions(package)), 53)'''
new = '''        # 80 = 77 + 3 combat (SC09 THROW/DODGE/FIRE, Round 22);
        # 77 = 62 (regression matrix) + 3 "nâng" lifts + 12
        # EXPRESSION_HOLD events. Semantic actions 56 = 53 + 3:
        # combat types resolve SemanticActions (vocabulary +
        # disambiguation + SEMANTIC_TO_COMPILER_VERB all total).
        self.assertEqual(len(events), 80)
        self.assertEqual(len(resolve_semantic_actions(package)), 56)'''
assert src.count(old) == 1
p.write_text(src.replace(old, new, 1), encoding="utf-8")

# --- 3. Preflight detail string.
p = ROOT / "test_preflight_semantic.py"
src = p.read_text(encoding="utf-8")
old = '''            # expression holds carry no semantic record).
            expected = "52 events" if "hitler" in name else "77 events"'''
new = '''            # expression holds carry no semantic record). Round 22:
            # Zeus 80/56 -- the 3 SC09 combat lines compile and
            # resolve semantic records (warnings 29 -> 26).
            expected = "52 events" if "hitler" in name else "80 events"'''
assert src.count(old) == 1
p.write_text(src.replace(old, new, 1), encoding="utf-8")

# --- 4. Unsupported-classification counts.
p = ROOT / "test_error_propagation.py"
src = p.read_text(encoding="utf-8")
old = '''        # 91 now: the 3 "nâng" lifts classify as events. The staged'''
new = '''        # 88 now (Round 22): the 3 SC09 combat lines classify as
        # events -- THROW and FIRE leave VOCABULARY_GAP, DODGE leaves
        # ROUTED. 91 before: the 3 "nâng" lifts classify as events.
        # The staged'''
assert src.count(old) == 1
src = src.replace(old, new, 1)
old = '''        self.assertEqual(result["counts"], {
            "VOCABULARY_GAP": 55, "CONSTRAINT": 5, "ROUTED": 28,
            "EXPRESSION_STAGED": 3})
        self.assertEqual(len(result["entries"]), 91)'''
new = '''        self.assertEqual(result["counts"], {
            "VOCABULARY_GAP": 53, "CONSTRAINT": 5, "ROUTED": 27,
            "EXPRESSION_STAGED": 3})
        self.assertEqual(len(result["entries"]), 88)'''
assert src.count(old) == 1
p.write_text(src.replace(old, new, 1), encoding="utf-8")
print("4 re-pin edits applied")
