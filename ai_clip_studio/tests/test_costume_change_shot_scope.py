"""Tests for shot-scoped COSTUME_CHANGE (V4 extension, SPEC SS5.1):

``COSTUME_CHANGE: SHOT <id>: <outfit>`` records a costume state change
that takes effect at the named shot and persists until the next
change (like a scene-scoped change that starts mid-scene). Scene
scope (``SCENE <n>:``) is unchanged. Resolution semantics
(carry-forward) belong to the consumer; the parser records the
entry and validates existence + uniqueness.
"""
from __future__ import annotations

import unittest

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1


def _doc(costume_lines: str) -> str:
    return f"""# STUDIO SCRIPT V1

## PROJECT

PROJECT_ID: CC_TEST
TITLE: Costume change scope test
LANGUAGE: vi-VN
STORYTELLING_MODE: FIRST_PERSON_ROLEPLAY
PRIMARY_CHARACTER: CHAR_HERO
EXTERNAL_NARRATOR: NONE

## CHARACTER: CHAR_HERO

NAME: Anh Hung
ROLE: Protagonist
VOICE: NONE
HEAD_RATIO: 0.34
COSTUME:
- Everyday clothes
{costume_lines}

## LOCATION: LOC_HOME

NAME: Nha
TYPE: Interior

## SCENE: SC01

TITLE: Mo dau
LOCATION: LOC_HOME
CHARACTERS: CHAR_HERO

### SHOT: SC01_SH01

CAMERA: CLOSE_UP
SUBJECT: CHAR_HERO
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L001
SPEAKER: CHAR_HERO
TEXT: "Toi di ve nha."

### SHOT: SC01_SH02

CAMERA: CLOSE_UP
SUBJECT: CHAR_HERO
CAMERA_MOTION: STATIC_ANCHORED

NARRATION:
LINE_ID: L002
SPEAKER: CHAR_HERO
TEXT: "Toi thay ao moi."
"""


class TestShotScopedCostumeChange(unittest.TestCase):
    def test_shot_scope_parses(self):
        doc = parse_studio_script_v1(
            _doc("COSTUME_CHANGE: SHOT SC01_SH02: WK02\n"))
        self.assertEqual(doc.validation_errors, [])
        changes = doc.characters[0].costume_changes
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["shot_id"], "SC01_SH02")
        self.assertEqual(changes[0]["outfit"], "WK02")
        self.assertNotIn("scene_number", changes[0])

    def test_scene_and_shot_scopes_coexist(self):
        doc = parse_studio_script_v1(
            _doc("COSTUME_CHANGE: SCENE 1: WK01\n"
                 "COSTUME_CHANGE: SHOT SC01_SH02: WK02\n"))
        self.assertEqual(doc.validation_errors, [])
        self.assertEqual(len(doc.characters[0].costume_changes), 2)

    def test_unknown_shot_is_v1e018(self):
        doc = parse_studio_script_v1(
            _doc("COSTUME_CHANGE: SHOT SC99_SH09: WK02\n"))
        self.assertTrue(
            any(e.code == "V1E018" for e in doc.validation_errors), doc.validation_errors)

    def test_duplicate_shot_is_v1e006(self):
        doc = parse_studio_script_v1(
            _doc("COSTUME_CHANGE: SHOT SC01_SH02: WK02\n"
                 "COSTUME_CHANGE: SHOT SC01_SH02: WK03\n"))
        self.assertTrue(
            any(e.code == "V1E006" for e in doc.validation_errors), doc.validation_errors)

    def test_malformed_form_is_v1e019(self):
        doc = parse_studio_script_v1(
            _doc("COSTUME_CHANGE: WK02\n"))
        self.assertTrue(
            any(e.code == "V1E019" for e in doc.validation_errors), doc.validation_errors)


if __name__ == "__main__":
    unittest.main()
