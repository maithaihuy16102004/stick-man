"""R24 (R23-D2): staging-from-events.

A character with compiled action events in a shot must be staged in
that shot, even when the scene's CHARACTERS list omits them. In R23,
SC06_SH03's IDLE/WAVE events named CHAR_CHU_SAU, but SC06's
visible_characters listed only An / Bà Tư / Bé Tí, so shot #26
rendered the front-view wave with no Chú Sáu on screen. The union is
shot-scoped: the actor joins only the shots whose events name them.
"""

import unittest
from pathlib import Path

from ai_clip_studio.product_renderer import (
    _shot_visible_with_actors,
    plan_shots,
)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

AGENT = Path(__file__).resolve().parent.parent.parent
SCRIPT = AGENT / "examples" / "loop_test_02_brass_key.studio.md"

ID_TO_NAME = {"CHAR_AN": "An", "CHAR_BA_TU": "Bà Tư",
              "CHAR_BE_TI": "Bé Tí", "CHAR_CHU_SAU": "Chú Sáu"}
NAMES = ["An", "Bà Tư", "Bé Tí", "Chú Sáu"]


class TestShotVisibleWithActors(unittest.TestCase):
    def test_event_actor_joins_shot(self):
        nodes = [{"actor_id": "CHAR_CHU_SAU", "verb": "WAVE"}]
        self.assertEqual(
            _shot_visible_with_actors(["An", "Bà Tư", "Bé Tí"],
                                      nodes, ID_TO_NAME, NAMES),
            ["An", "Bà Tư", "Bé Tí", "Chú Sáu"])

    def test_actor_already_present_is_not_duplicated(self):
        nodes = [{"actor_id": "CHAR_AN", "verb": "IDLE"}]
        self.assertEqual(
            _shot_visible_with_actors(["An", "Bà Tư"], nodes,
                                      ID_TO_NAME, NAMES),
            ["An", "Bà Tư"])

    def test_no_events_returns_base_unchanged(self):
        self.assertEqual(
            _shot_visible_with_actors(["An"], [], ID_TO_NAME, NAMES),
            ["An"])
        self.assertEqual(
            _shot_visible_with_actors(["An"], None, ID_TO_NAME, NAMES),
            ["An"])

    def test_unknown_actor_id_is_skipped(self):
        nodes = [{"actor_id": "CHAR_GHOST", "verb": "WAVE"}]
        self.assertEqual(
            _shot_visible_with_actors(["An"], nodes, ID_TO_NAME, NAMES),
            ["An"])

    def test_display_name_actor_id_resolves(self):
        nodes = [{"actor_id": "Chú Sáu", "verb": "WAVE"}]
        self.assertEqual(
            _shot_visible_with_actors(["An"], nodes, ID_TO_NAME, NAMES),
            ["An", "Chú Sáu"])

    def test_new_actors_append_in_char_order(self):
        nodes = [{"actor_id": "CHAR_CHU_SAU", "verb": "WAVE"},
                 {"actor_id": "CHAR_BA_TU", "verb": "IDLE"}]
        self.assertEqual(
            _shot_visible_with_actors(["An"], nodes, ID_TO_NAME, NAMES),
            ["An", "Bà Tư", "Chú Sáu"])

    def test_extra_names_join_shot(self):
        # R24 (R23-D1): a lead shot stages its cue performer.
        self.assertEqual(
            _shot_visible_with_actors(["An", "Bà Tư", "Bé Tí"], [],
                                      ID_TO_NAME, NAMES,
                                      extra_names=["Chú Sáu"]),
            ["An", "Bà Tư", "Bé Tí", "Chú Sáu"])

    def test_unknown_extra_name_is_skipped(self):
        self.assertEqual(
            _shot_visible_with_actors(["An"], [], ID_TO_NAME, NAMES,
                                      extra_names=["Ghost", None]),
            ["An"])


class TestStagingFromEventsLoop02(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        doc = parse_studio_script_v1(SCRIPT.read_text(encoding="utf-8"))
        cls.pkg = adapt_document(doc)
        n_lines = sum(len(sc["lines"]) for sc in cls.pkg["scenes"])
        timeline = [{"line_index": i + 1, "duration": 0.65}
                    for i in range(n_lines)]
        cls.legacy_shots = plan_shots(cls.pkg, timeline)
        graph = {
            "shots": {"SC06_SH03": {
                "event_ids": ["SC06_SH03_ACT01",
                              "SC06_SH03_ACT02"]}},
            "events": {
                "SC06_SH03_ACT01": {
                    "action_id": "SC06_SH03_ACT01",
                    "actor_id": "CHAR_CHU_SAU", "verb": "IDLE",
                    "start_time": 0.0, "end_time": 1.0},
                "SC06_SH03_ACT02": {
                    "action_id": "SC06_SH03_ACT02",
                    "actor_id": "CHAR_CHU_SAU", "verb": "WAVE",
                    "start_time": 1.0, "end_time": 2.2},
            },
        }
        cls.graph_shots = plan_shots(cls.pkg, timeline,
                                     scene_graph=graph)

    def test_sh03_shots_stage_chu_sau(self):
        sh03 = [s for s in self.graph_shots
                if s.get("directive_shot_id") == "SC06_SH03"]
        self.assertTrue(sh03, "no SC06_SH03 shots planned")
        for shot in sh03:
            self.assertIn("Chú Sáu", shot["visible"],
                          f"shot {shot.get('shot_type')} lacks Chú Sáu")

    def test_other_sc06_shots_do_not_gain_chu_sau(self):
        others = [s for s in self.graph_shots
                  if s.get("directive_shot_id")
                  in ("SC06_SH01", "SC06_SH02")]
        self.assertTrue(others, "no SC06_SH01/SH02 shots planned")
        for shot in others:
            self.assertNotIn("Chú Sáu", shot["visible"],
                             "shot-scoped union leaked into "
                             f"{shot.get('directive_shot_id')}")

    def test_legacy_planning_unchanged(self):
        sh03 = [s for s in self.legacy_shots
                if s.get("directive_shot_id") == "SC06_SH03"]
        self.assertTrue(sh03, "no SC06_SH03 shots planned (legacy)")
        for shot in sh03:
            self.assertNotIn("Chú Sáu", shot["visible"])


class TestEcuMergeCapRound24(unittest.TestCase):
    """R24 (R23-D1): the pacing merge must never extend an ECU, and
    the unmerged lead fragment stages its cue performer."""

    @classmethod
    def setUpClass(cls):
        import unittest.mock as mock

        import ai_clip_studio.product_renderer as pr

        doc = parse_studio_script_v1(SCRIPT.read_text(encoding="utf-8"))
        pkg = adapt_document(doc)
        n_lines = sum(len(sc["lines"]) for sc in pkg["scenes"])
        timeline = [{"line_index": i + 1, "duration": 0.65}
                    for i in range(n_lines)]
        graph = {
            "shots": {"SC06_SH03": {
                "event_ids": ["SC06_SH03_ACT01",
                              "SC06_SH03_ACT02"]}},
            "events": {
                "SC06_SH03_ACT01": {
                    "action_id": "SC06_SH03_ACT01",
                    "actor_id": "CHAR_CHU_SAU", "verb": "IDLE",
                    "start_time": 0.0, "end_time": 1.0},
                "SC06_SH03_ACT02": {
                    "action_id": "SC06_SH03_ACT02",
                    "actor_id": "CHAR_CHU_SAU", "verb": "WAVE",
                    "start_time": 1.0, "end_time": 2.2},
            },
        }
        with mock.patch.object(pr, "_merge_short_shots",
                               lambda shots: list(shots)):
            cls.pre_merge = plan_shots(pkg, timeline,
                                       scene_graph=graph)
        cls.merged = plan_shots(pkg, timeline, scene_graph=graph)

    def _ecu(self, shots):
        hits = [s for s in shots
                if s.get("directive_shot_id") == "SC06_SH01"
                and s["kind"] == "action"]
        self.assertEqual(len(hits), 1, "expected one SH01 ECU")
        return hits[0]

    def _fragment(self, shots):
        hits = [s for s in shots
                if s["scene"] == 6 and s["kind"] == "action"
                and not s.get("directive_shot_id")]
        self.assertEqual(len(hits), 1, "expected one lead fragment")
        return hits[0]

    def test_ecu_keeps_its_own_duration(self):
        self.assertEqual(self._ecu(self.merged)["duration"],
                         self._ecu(self.pre_merge)["duration"])
        self.assertNotIn("pacing_merge", self._ecu(self.merged))

    def test_fragment_survives_as_its_own_shot(self):
        frag = self._fragment(self.merged)
        self.assertEqual(frag["duration"],
                         self._fragment(self.pre_merge)["duration"])
        self.assertEqual(frag["shot_type"], "medium")

    def test_fragment_stages_its_performer(self):
        frag = self._fragment(self.merged)
        self.assertEqual(frag.get("actor"), "Chú Sáu")
        self.assertIn("Chú Sáu", frag["visible"])

    def test_ecu_does_not_stage_the_performer(self):
        # Inserts/ECUs frame the prop; the performer stays out so
        # the crop is computed from the staged cast alone.
        self.assertNotIn("Chú Sáu", self._ecu(self.merged)["visible"])


if __name__ == "__main__":
    unittest.main()
