"""Cycle 19: BLOCK_DRAFT gate.

- Parser captures the full QA vocabulary (16 keys added to
  QA_KEYS), so the mandate keys reach doc.qa.fields instead of
  unsupported_fields.
- The verdict function arms ONLY on the exact mandate values,
  blocks ONLY on uncovered categories (UNCLEAR / NO_ACTOR /
  unrecognised -- routed categories never block), and fails
  closed on unknown categories.
- Enforcement raises ProductionError BLOCK_DRAFT_UNSUPPORTED_
  ACTION with the uncovered list; without the mandate it is a
  no-op returning an inactive verdict.
- Preflight carries the check: Ep1 (all routed) + injected
  mandate passes active-and-clear; Zeus (31 UNCLEAR) +
  injected mandate fails with the list. Real scripts, no
  fixtures -- the mandate injection is the only seam, because
  the gate reads package QA fields and parser capture is
  tested separately.
"""

import unittest
from pathlib import Path

from ai_clip_studio.block_draft_gate import (
    evaluate_block_draft_gate, format_block_message, gate_mandate,
    qa_fields_of)
from ai_clip_studio.preflight import semantic_preflight_checks
from ai_clip_studio.production_errors import (
    BLOCK_DRAFT_UNSUPPORTED_ACTION, ProductionError,
    enforce_block_draft_gate)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

AGENT = Path(__file__).resolve().parent.parent.parent

QA_SCRIPT = """# STUDIO SCRIPT V1
## PROJECT
PROJECT_ID: TEST_GATE_QA
EXTERNAL_NARRATOR: NONE
LANGUAGE: vi-VN

## CHARACTER: CHAR_001
NAME: Anh Minh
ROLE: PROTAGONIST

## LOCATION: LOC_001
NAME: Núi

## SCENE 1: Núi
LOCATION: LOC_001

### SHOT: SC01_SH01
CAMERA: MEDIUM
SUBJECT: CHAR_001

NARRATION:
LINE_ID: L001
SPEAKER: CHAR_001
TEXT: "Ta đứng đây."

ACTION:
- Anh Minh looks around.

## QA
SCRIPT_INTEGRITY: REQUIRED
SEMANTIC_ACTION_COVERAGE: 100_PERCENT_MANDATORY
HISTORICAL_MAP_VERIFICATION: NOT_APPLICABLE
CHARACTER_IDENTITY_CONSISTENCY: REQUIRED
PROP_STATE_VALIDATION: REQUIRED
SCENE_LOCAL_WEATHER: REQUIRED
SCENE_LOCAL_AUDIO: REQUIRED
VIETNAMESE_LANGUAGE_VALIDATION: REQUIRED
SUBTITLE_SYNCHRONIZATION: REQUIRED
NARRATION_COMPLETENESS: REQUIRED
MAX_SPEECH_ONSET_ERROR: 100ms
SFX_EVENT_SYNCHRONIZATION: REQUIRED
PLACEHOLDER_GEOMETRY: FORBIDDEN
UNAUTHORIZED_STORY_CHANGES: FORBIDDEN
MANDATORY_UNSUPPORTED_ACTION: BLOCK_DRAFT
MASTER_APPROVAL: HUMAN_REQUIRED
"""

MANDATE_KEYS = (
    "SCRIPT_INTEGRITY", "SEMANTIC_ACTION_COVERAGE",
    "HISTORICAL_MAP_VERIFICATION", "CHARACTER_IDENTITY_CONSISTENCY",
    "PROP_STATE_VALIDATION", "SCENE_LOCAL_WEATHER",
    "SCENE_LOCAL_AUDIO", "VIETNAMESE_LANGUAGE_VALIDATION",
    "SUBTITLE_SYNCHRONIZATION", "NARRATION_COMPLETENESS",
    "MAX_SPEECH_ONSET_ERROR", "SFX_EVENT_SYNCHRONIZATION",
    "PLACEHOLDER_GEOMETRY", "UNAUTHORIZED_STORY_CHANGES",
    "MANDATORY_UNSUPPORTED_ACTION", "MASTER_APPROVAL",
)


def _unsupported(category, action_id="SC01_SH01_ACT01", text="He leans forward."):
    return {"action_id": action_id, "shot_id": "SC01_SH01",
            "category": category, "directive_text": text}


class TestParserQaCapture(unittest.TestCase):
    def test_all_mandate_era_keys_captured(self):
        doc = parse_studio_script_v1(QA_SCRIPT)
        self.assertEqual(doc.validation_errors, [])
        for key in MANDATE_KEYS:
            self.assertIn(key, doc.qa.fields, key)
        self.assertEqual(
            doc.qa.fields["MANDATORY_UNSUPPORTED_ACTION"],
            "BLOCK_DRAFT")
        self.assertEqual(
            doc.qa.fields["SEMANTIC_ACTION_COVERAGE"],
            "100_PERCENT_MANDATORY")
        dropped = [u.key for u in doc.unsupported_fields]
        for key in MANDATE_KEYS:
            self.assertNotIn(key, dropped, key)

    def test_adapter_forwards_qa_fields(self):
        doc = parse_studio_script_v1(QA_SCRIPT)
        package = adapt_document(doc)
        fields = qa_fields_of(package)
        self.assertEqual(fields["MANDATORY_UNSUPPORTED_ACTION"],
                         "BLOCK_DRAFT")


class TestGateMandate(unittest.TestCase):
    def test_either_key_arms_the_gate(self):
        self.assertEqual(
            gate_mandate({"MANDATORY_UNSUPPORTED_ACTION": "BLOCK_DRAFT"}),
            "MANDATORY_UNSUPPORTED_ACTION")
        self.assertEqual(
            gate_mandate(
                {"SEMANTIC_ACTION_COVERAGE": "100_PERCENT_MANDATORY"}),
            "SEMANTIC_ACTION_COVERAGE")

    def test_case_and_whitespace_tolerant(self):
        self.assertEqual(
            gate_mandate({"MANDATORY_UNSUPPORTED_ACTION": "  block_draft "}),
            "MANDATORY_UNSUPPORTED_ACTION")

    def test_other_values_and_typos_never_arm(self):
        for fields in ({}, {"MANDATORY_UNSUPPORTED_ACTION": "WARN"},
                       {"MANDATORY_UNSUPPORTED_ACTION": "BLOCK"},
                       {"SEMANTIC_ACTION_COVERAGE": "90_PERCENT"},
                       {"SEMANTIC_ACTION_COVERAGE": "100_PERCENT"},
                       {"MANDATORY_UNSUPPORTED_ACTIONS": "BLOCK_DRAFT"}):
            self.assertIsNone(gate_mandate(fields), fields)


class TestGateVerdict(unittest.TestCase):
    MANDATE = {"MANDATORY_UNSUPPORTED_ACTION": "BLOCK_DRAFT"}

    def test_inactive_never_blocks(self):
        verdict = evaluate_block_draft_gate(
            {}, [_unsupported("UNCLEAR"), _unsupported("NO_ACTOR")])
        self.assertFalse(verdict["active"])
        self.assertFalse(verdict["blocked"])
        self.assertEqual(verdict["n_uncovered"], 2)

    def test_routed_categories_never_block(self):
        entries = [_unsupported(c, action_id=f"ACT{i:02d}")
                   for i, c in enumerate(
                       ("MAP", "CAMERA", "ENVIRONMENT", "AUDIO",
                        "DIALOGUE", "COSTUME_STATE"))]
        verdict = evaluate_block_draft_gate(self.MANDATE, entries)
        self.assertTrue(verdict["active"])
        self.assertFalse(verdict["blocked"])
        self.assertEqual(verdict["n_routed"], 6)
        self.assertEqual(verdict["n_uncovered"], 0)

    def test_unclear_no_actor_and_unknown_block(self):
        for category in ("UNCLEAR", "NO_ACTOR", "MYSTERY"):
            verdict = evaluate_block_draft_gate(
                self.MANDATE, [_unsupported(category)])
            self.assertTrue(verdict["blocked"], category)
            self.assertEqual(len(verdict["uncovered"]), 1)
            self.assertEqual(verdict["uncovered"][0]["category"],
                             category)

    def test_mixed_list_blocks_on_uncovered_only(self):
        verdict = evaluate_block_draft_gate(
            self.MANDATE,
            [_unsupported("CAMERA", "ACT01"),
             _unsupported("UNCLEAR", "ACT02"),
             _unsupported("ENVIRONMENT", "ACT03")])
        self.assertTrue(verdict["blocked"])
        self.assertEqual(
            [u["action_id"] for u in verdict["uncovered"]], ["ACT02"])

    def test_format_lists_entries_and_overflow(self):
        entries = [_unsupported("UNCLEAR", action_id=f"ACT{i:02d}")
                   for i in range(12)]
        verdict = evaluate_block_draft_gate(self.MANDATE, entries)
        message = format_block_message(verdict, limit=10)
        self.assertIn("BLOCK_DRAFT", message)
        self.assertIn("12 unsupported", message)
        self.assertIn("ACT00", message)
        self.assertIn("and 2 more", message)

    def test_qa_fields_of_shapes(self):
        self.assertEqual(qa_fields_of({}), {})
        self.assertEqual(qa_fields_of({"v1_qa": {"fields": {"A": "B"}}}),
                         {"A": "B"})
        self.assertEqual(qa_fields_of({"qa": {"fields": {"A": "B"}}}),
                         {"A": "B"})
        self.assertEqual(qa_fields_of({"v1_qa": None}), {})
        self.assertEqual(qa_fields_of({"v1_qa": {"fields": "nope"}}), {})


class TestGateEnforcement(unittest.TestCase):
    def test_block_raises_production_error(self):
        package = {"v1_qa": {"fields": {
            "MANDATORY_UNSUPPORTED_ACTION": "BLOCK_DRAFT"}}}
        with self.assertRaises(ProductionError) as caught:
            enforce_block_draft_gate(
                package, [_unsupported("UNCLEAR")],
                stage="action_compile")
        error = caught.exception
        self.assertEqual(error.error_code,
                         BLOCK_DRAFT_UNSUPPORTED_ACTION)
        self.assertIn("He leans forward.", error.diagnostic_message)

    def test_no_mandate_is_a_noop(self):
        verdict = enforce_block_draft_gate(
            {}, [_unsupported("UNCLEAR")], stage="action_compile")
        self.assertFalse(verdict["active"])
        self.assertFalse(verdict["blocked"])


def _package(name):
    doc = parse_studio_script_v1(
        (AGENT / "examples" / f"{name}.studio.md").read_text(
            encoding="utf-8"))
    return adapt_document(doc)


def _mandate(package):
    package.setdefault("v1_qa", {}).setdefault("fields", {}).update({
        "MANDATORY_UNSUPPORTED_ACTION": "BLOCK_DRAFT",
        "SEMANTIC_ACTION_COVERAGE": "100_PERCENT_MANDATORY"})
    return package


class TestPreflightGateCheck(unittest.TestCase):
    def test_ep1_mandated_passes_active_and_clear(self):
        checks = semantic_preflight_checks(
            _mandate(_package("hitler_ep01_munich_1914")))
        by_name = {c.name: c for c in checks}
        gate = by_name["unsupported_action_gate"]
        self.assertTrue(gate.passed, gate.detail)
        self.assertIn("0 uncovered", gate.detail)

    def test_zeus_mandated_fails_with_the_list(self):
        checks = semantic_preflight_checks(
            _mandate(_package("zeus_ep01_fall_of_cronus")))
        by_name = {c.name: c for c in checks}
        gate = by_name["unsupported_action_gate"]
        self.assertFalse(gate.passed)
        self.assertIn("BLOCK_DRAFT_UNSUPPORTED_ACTION", gate.detail)
        self.assertIn("uncovered action(s)", gate.detail)

    def test_unmandated_scripts_pass_the_check(self):
        for name in ("hitler_ep01_munich_1914",
                     "zeus_ep01_fall_of_cronus"):
            checks = semantic_preflight_checks(_package(name))
            gate = {c.name: c for c in checks}["unsupported_action_gate"]
            self.assertTrue(gate.passed, gate.detail)
            self.assertIn("no BLOCK_DRAFT mandate", gate.detail)


if __name__ == "__main__":
    unittest.main()
