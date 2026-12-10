"""Tests for the markdown-heading dialect of STUDIO SCRIPT V1
(SPEC SS2.3b): ``## CHARACTER:`` / ``## SCENE:`` / ``### SHOT:``
headings, ``---`` separators, ``-`` bullets, NARRATION_CONTINUATION
+ SYNC_ANCHOR continuation shots, EXPRESSION bullet lists, and
per-shot TRANSITION declarations.

The Wukong EP001 script Mai supplied (examples/wukong_ep001.studio.md)
is the real-world fixture: it must parse with zero errors.
"""
from __future__ import annotations

import os
import unittest

from ai_clip_studio.studio_script_v1 import parse_studio_script_v1

MARKDOWN_MINIMAL = """# STUDIO SCRIPT V1

## PROJECT

PROJECT_ID: MD_TEST
TITLE: Markdown dialect test
LANGUAGE: vi-VN
STORYTELLING_MODE: FIRST_PERSON_ROLEPLAY
PRIMARY_CHARACTER: CHAR_HERO
EXTERNAL_NARRATOR: NONE

## CHARACTER: CHAR_HERO

NAME: Anh Hung
ROLE: Protagonist
VOICE: NONE
HEAD_RATIO: 0.34

## LOCATION: LOC_HOME

NAME: Nha
TYPE: Interior
ENVIRONMENT:
- Table in foreground
- Window in background

---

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
TEXT: "Toi di ve nha. Vay ma cuoi cung, toi gap mot con meo."

ACTION:
- Mandatory: CHAR_HERO walks and waves.

EXPRESSION:
- Proud, then embarrassed

SFX: NONE
VFX: NONE
TRANSITION: CUT

### SHOT: SC01_SH02

CAMERA: MEDIUM_SHOT
SUBJECT: CHAR_HERO
CAMERA_MOTION: STATIC_ANCHORED

NARRATION_CONTINUATION: L001
SYNC_ANCHOR: "Vay ma cuoi cung"

ACTION:
- Mandatory: CHAR_HERO stops and looks back.

EXPRESSION:
- Surprised

SFX: NONE
VFX: NONE
TRANSITION: FADE_TO_BLACK

# END STUDIO SCRIPT V1
"""


class TestMarkdownDialect(unittest.TestCase):
    def test_minimal_document_parses_clean(self):
        doc = parse_studio_script_v1(MARKDOWN_MINIMAL)
        self.assertEqual(doc.validation_errors, [])
        self.assertEqual(len(doc.scenes), 1)
        self.assertEqual(len(doc.characters), 1)
        self.assertEqual(len(doc.locations), 1)
        self.assertEqual(len(doc.spoken_lines), 1)
        self.assertEqual(len(doc.scenes[0].shots), 2)

    def test_continuation_shot_synthesizes_trigger(self):
        doc = parse_studio_script_v1(MARKDOWN_MINIMAL)
        shot = doc.scenes[0].shots[1]
        self.assertEqual(shot.trigger_line_id, "L001")
        self.assertEqual(shot.trigger, 'L001 — "Vay ma cuoi cung"')

    def test_expression_bullets_and_mandatory_strip(self):
        doc = parse_studio_script_v1(MARKDOWN_MINIMAL)
        shot = doc.scenes[0].shots[0]
        self.assertEqual(shot.expression, "Proud, then embarrassed")
        self.assertEqual(shot.action, "CHAR_HERO walks and waves.")

    def test_environment_bullets_attach(self):
        doc = parse_studio_script_v1(MARKDOWN_MINIMAL)
        self.assertEqual(doc.locations[0].fields["ENVIRONMENT"],
                         ["Table in foreground", "Window in background"])

    def test_per_shot_transitions_last_wins(self):
        doc = parse_studio_script_v1(MARKDOWN_MINIMAL)
        self.assertEqual(doc.scenes[0].transition, "FADE_TO_BLACK")

    def test_same_shot_conflicting_transition_errors(self):
        text = MARKDOWN_MINIMAL.replace(
            "TRANSITION: CUT\n\n### SHOT: SC01_SH02",
            "TRANSITION: CUT\nTRANSITION: DISSOLVE\n\n### SHOT: SC01_SH02")
        doc = parse_studio_script_v1(text)
        self.assertEqual(len(doc.validation_errors), 1)
        self.assertEqual(doc.validation_errors[0].code, "V1E006")

    def test_plain_comments_and_unknown_headings_skipped(self):
        text = ("# just a comment\n## Random notes here\n"
                + MARKDOWN_MINIMAL)
        doc = parse_studio_script_v1(text)
        self.assertEqual(doc.validation_errors, [])
        self.assertEqual(len(doc.scenes), 1)

    def test_snapshot_hash_covers_raw_text(self):
        import hashlib
        doc = parse_studio_script_v1(MARKDOWN_MINIMAL)
        self.assertEqual(
            doc.snapshot_hash,
            hashlib.sha256(MARKDOWN_MINIMAL.encode("utf-8")).hexdigest())


class TestWukongFixture(unittest.TestCase):
    def test_wukong_ep001_parses_clean(self):
        path = os.path.join(os.path.dirname(__file__), "..", "..",
                            "examples", "wukong_ep001.studio.md")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        doc = parse_studio_script_v1(text)
        self.assertEqual(doc.validation_errors, [])
        self.assertEqual(len(doc.scenes), 21)
        self.assertEqual(
            sum(len(s.shots) for s in doc.scenes), 76)
        self.assertEqual(len(doc.spoken_lines), 67)
        self.assertEqual(len(doc.characters), 14)
        self.assertEqual(len(doc.locations), 16)
        self.assertEqual(len(doc.props), 22)
        sfx = [c for c in doc.audio_cues if c.cue_type == "SFX"]
        self.assertEqual(len(sfx), 19)
        cont = [x for s in doc.scenes for x in s.shots
                if x.trigger_line_id]
        self.assertEqual(len(cont), 9)
        self.assertEqual(doc.scenes[20].transition, "FADE_TO_BLACK")
        self.assertTrue(all(x.expression for s in doc.scenes
                            for x in s.shots))


if __name__ == "__main__":
    unittest.main()
