"""Cycle 17: first-person primary resolution + shot-subject
fallback. The primary identity resolves from PRIMARY_CHARACTER,
a NARRATION_ROLE: FIRST_PERSON character, or the PROTAGONIST id
(in that order); the compiler honours the adapter's enabled
flag; a solo shot's SUBJECT resolves otherwise-actorless
sentences before first-person elision; object-state types
never take a fallback actor."""

import unittest

from ai_clip_studio.action_compiler import (
    _first_person_info, _normalize, _shot_subject_ids,
    compile_actions, resolve_sentence_roles)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import (
    _detect_first_person, adapt_document)

SCRIPT = """# STUDIO SCRIPT V1
## PROJECT
PROJECT_ID: TEST_PRIMARY
STORY_MODE: FIRST_PERSON_ROLEPLAY
PROTAGONIST: CHAR_001
EXTERNAL_NARRATOR: NONE
LANGUAGE: vi-VN

## CHARACTER: CHAR_001
NAME: Tôn Ngộ Không
ROLE: PROTAGONIST
NARRATION_ROLE: FIRST_PERSON

## CHARACTER: CHAR_002
NAME: Sư Phụ
ROLE: MASTER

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
- Wukong looks directly toward camera.
"""


class TestParserPrimarySignals(unittest.TestCase):
    def test_protagonist_story_mode_narration_role_captured(self):
        doc = parse_studio_script_v1(SCRIPT)
        self.assertEqual(doc.validation_errors, [])
        self.assertEqual(doc.protagonist, "CHAR_001")
        self.assertEqual(doc.storytelling_mode,
                         "FIRST_PERSON_ROLEPLAY")
        char = [c for c in doc.characters if c.id == "CHAR_001"][0]
        self.assertEqual(char.fields["NARRATION_ROLE"],
                         "FIRST_PERSON")
        self.assertEqual(doc.to_dict()["meta"]["protagonist"],
                         "CHAR_001")
        self.assertEqual(doc.to_dict()["meta"]["storytelling_mode"],
                         "FIRST_PERSON_ROLEPLAY")

    def test_unknown_protagonist_is_v1e018(self):
        bad = SCRIPT.replace("PROTAGONIST: CHAR_001",
                             "PROTAGONIST: CHAR_999")
        doc = parse_studio_script_v1(bad)
        codes = [e.code for e in doc.validation_errors]
        self.assertIn("V1E018", codes)


class TestDetectFirstPerson(unittest.TestCase):
    def _data(self, **overrides):
        data = {"meta": {}, "characters": []}
        data.update(overrides)
        return data

    def test_primary_beats_narrator_beats_protagonist(self):
        chars = [{"id": "CHAR_001", "name": "Narrator",
                  "fields": {"NARRATION_ROLE": "FIRST_PERSON"}},
                 {"id": "CHAR_002", "name": "Lead", "fields": {}}]
        fp = _detect_first_person(self._data(
            meta={"primary_character": "CHAR_002",
                  "protagonist": "CHAR_002"},
            characters=chars))
        self.assertEqual(fp["primary_character"], "CHAR_002")
        fp = _detect_first_person(self._data(
            meta={"protagonist": "CHAR_002"}, characters=chars))
        # The narrator wins over a non-narrating protagonist:
        # first-person pronouns refer to the narrator.
        self.assertEqual(fp["primary_character"], "CHAR_001")
        self.assertTrue(fp["enabled"])
        fp = _detect_first_person(self._data(
            meta={"protagonist": "CHAR_002",
                  "external_narrator": "NONE"},
            characters=[{"id": "CHAR_002", "name": "Lead",
                         "fields": {}}]))
        self.assertEqual(fp["primary_character"], "CHAR_002")

    def test_protagonist_alone_does_not_enable(self):
        fp = _detect_first_person(self._data(
            meta={"protagonist": "CHAR_002"},
            characters=[{"id": "CHAR_002", "name": "Lead",
                         "fields": {}}]))
        self.assertFalse(fp["enabled"])
        self.assertEqual(fp["primary_character"], "CHAR_002")

    def test_narrator_role_enables(self):
        fp = _detect_first_person(self._data(characters=[
            {"id": "CHAR_001", "name": "Narrator",
             "fields": {"NARRATION_ROLE": "FIRST_PERSON"}}]))
        self.assertTrue(fp["enabled"])
        self.assertEqual(fp["primary_character"], "CHAR_001")


class TestAdapterPrimaryIdentity(unittest.TestCase):
    def test_v1_first_person_resolves_to_identity(self):
        pkg = adapt_document(parse_studio_script_v1(SCRIPT))
        fp = pkg["v1_first_person"]
        self.assertTrue(fp["enabled"])
        self.assertEqual(fp["primary_character"], "CHAR_001")
        self.assertEqual(fp["storytelling_mode"],
                         "FIRST_PERSON_ROLEPLAY")

    def test_elision_compiles_unmentioned_sentence(self):
        pkg = adapt_document(parse_studio_script_v1(SCRIPT))
        events, unsupported = compile_actions(pkg)
        looks = [e for e in events
                 if "looks directly" in (e.get("directive_text") or "")]
        self.assertEqual(len(looks), 1)
        self.assertEqual(looks[0]["actor_id"], "CHAR_001")


class TestFirstPersonInfo(unittest.TestCase):
    def test_enabled_flag_honoured(self):
        info = _first_person_info({
            "v1_first_person": {"enabled": True,
                                "primary_character": "CHAR_001",
                                "storytelling_mode": None}})
        self.assertTrue(info["enabled"])
        self.assertEqual(info["primary_character"], "CHAR_001")

    def test_first_truthy_primary_wins(self):
        info = _first_person_info({
            "v1_first_person": {"enabled": True,
                                "primary_character": "CHAR_001"},
            "meta": {"storytelling_mode": "FIRST_PERSON_ROLEPLAY",
                     "primary_character": None}})
        self.assertEqual(info["primary_character"], "CHAR_001")

    def test_mode_fallback_without_flag(self):
        info = _first_person_info({
            "meta": {"storytelling_mode": "FIRST_PERSON_ROLEPLAY",
                     "primary_character": "CHAR_002"}})
        self.assertTrue(info["enabled"])
        self.assertEqual(info["primary_character"], "CHAR_002")


class TestShotSubjectFallback(unittest.TestCase):
    CHAR_MAP = {_normalize("Tôn Ngộ Không"): "CHAR_001",
                _normalize("CHAR_001"): "CHAR_001",
                _normalize("Sư Phụ"): "CHAR_002",
                _normalize("CHAR_002"): "CHAR_002"}

    def test_single_subject_beats_primary_elision(self):
        roles = resolve_sentence_roles(
            "Master raises hand in blessing",
            char_map=self.CHAR_MAP, extras=[],
            primary_character="CHAR_001",
            first_person_enabled=True,
            shot_subject_ids=["CHAR_002"])
        self.assertEqual(roles["actor_id"], "CHAR_002")

    def test_multi_subject_does_not_fire(self):
        roles = resolve_sentence_roles(
            "Master raises hand in blessing",
            char_map=self.CHAR_MAP, extras=[],
            primary_character="CHAR_001",
            first_person_enabled=True,
            shot_subject_ids=["CHAR_001", "CHAR_002"])
        self.assertEqual(roles["actor_id"], "CHAR_001")

    def test_carry_beats_subject(self):
        roles = resolve_sentence_roles(
            "stands on grass",
            char_map=self.CHAR_MAP, extras=[],
            primary_character="CHAR_001",
            first_person_enabled=True, carry_actor="CHAR_002",
            shot_subject_ids=["CHAR_001"])
        self.assertEqual(roles["actor_id"], "CHAR_002")

    def test_object_state_skips_all_fallbacks(self):
        roles = resolve_sentence_roles(
            "Immortal stone begins cracking",
            char_map=self.CHAR_MAP, extras=[],
            action_type="CRACK",
            primary_character="CHAR_001",
            first_person_enabled=True, carry_actor="CHAR_001",
            shot_subject_ids=["CHAR_001"])
        self.assertIsNone(roles["actor_id"])

    def test_object_state_with_mention_still_resolves(self):
        roles = resolve_sentence_roles(
            "Tôn Ngộ Không cracks the stone",
            char_map=self.CHAR_MAP, extras=[],
            action_type="CRACK",
            primary_character="CHAR_001",
            first_person_enabled=True)
        self.assertEqual(roles["actor_id"], "CHAR_001")


class TestShotSubjectIds(unittest.TestCase):
    CHAR_MAP = {_normalize("CHAR_001"): "CHAR_001",
                _normalize("CHAR_002"): "CHAR_002",
                _normalize("Tôn Ngộ Không"): "CHAR_001"}

    def test_mixed_subject_skips_locations(self):
        shot = {"fields": {"SUBJECT": "CHAR_001, LOC_015"}}
        self.assertEqual(_shot_subject_ids(shot, self.CHAR_MAP),
                         ["CHAR_001"])

    def test_name_form_and_dedup(self):
        shot = {"subject": "Tôn Ngộ Không, CHAR_001"}
        self.assertEqual(_shot_subject_ids(shot, self.CHAR_MAP),
                         ["CHAR_001"])

    def test_empty_and_missing(self):
        self.assertEqual(_shot_subject_ids({}, self.CHAR_MAP), [])
        self.assertEqual(_shot_subject_ids(None, self.CHAR_MAP), [])


if __name__ == "__main__":
    unittest.main()
