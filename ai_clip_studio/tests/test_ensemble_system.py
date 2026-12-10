"""Tests: ensemble / crowd staging (CYCLE_04).

One declared group (a troop, crowd, pair, or background-extras group)
renders as MANY varied bodies. These pin the detection / count /
variation rules and the renderer's ``_ensemble_staging`` wiring; the
troop-shot probe in acceptance_loop pins the pixels and the visible
body count.
"""

import unittest

from ai_clip_studio.ensemble_system import (
    ensemble_age_classes,
    ensemble_count,
    ensemble_kind,
    ensemble_member_specs,
    extras_group_char,
    extras_group_key,
    fold_text,
    is_ensemble,
    is_extra_group,
    satellite_key,
    shift_hex_color,
)


def _char(fields=None, **attrs):
    """A package-style char dict + v1 entry from verbatim fields."""
    char = {"name": "Test Char", "id": "CHAR_T01",
            "identity_id": "CHAR_T01"}
    char.update(attrs)
    v1 = {"id": "CHAR_T01", "identity_id": "CHAR_T01",
          "fields": dict(fields or {})}
    return char, v1


class TestFoldText(unittest.TestCase):
    def test_diacritics_folded(self):
        self.assertEqual(fold_text("Bầy khỉ"), "bay khi")
        self.assertEqual(fold_text("Đà Lạt"), "da lat")
        self.assertEqual(fold_text("Đoàn"), "doan")

    def test_empty_safe(self):
        self.assertEqual(fold_text(""), "")
        self.assertEqual(fold_text(None), "")


class TestDetection(unittest.TestCase):
    def test_collective_noun_phrase_in_name(self):
        char, v1 = _char({"NAME": "Bầy khỉ"})
        self.assertEqual(ensemble_kind(char, v1), "ensemble")

    def test_collective_noun_phrase_in_species(self):
        char, v1 = _char({"NAME": "Monkeys",
                          "SPECIES": "Đàn khỉ núi"})
        self.assertEqual(ensemble_kind(char, v1), "ensemble")

    def test_bare_dan_name_is_not_a_troop(self):
        # "Dan" is a name; the phrase rule needs "dan <word>".
        char, v1 = _char({"NAME": "Dan", "ROLE": "Guard captain"})
        self.assertIsNone(ensemble_kind(char, v1))

    def test_doan_surname_is_not_a_troop(self):
        char, v1 = _char({"NAME": "Đoàn Văn An",
                          "BODY_TYPE": "Tall human"})
        self.assertIsNone(ensemble_kind(char, v1))

    def test_field_boundary_never_joins_a_phrase(self):
        # "Dan" in NAME + a word in ROLE must not read as "dan <word>".
        char, v1 = _char({"NAME": "Dan",
                          "ROLE": "Monkey keeper"})
        self.assertIsNone(ensemble_kind(char, v1))

    def test_structured_marker(self):
        char, v1 = _char({"NAME": "Tiên nữ",
                          "BODY_TYPE": "Slender human ensemble"})
        self.assertEqual(ensemble_kind(char, v1), "ensemble")

    def test_troop_in_species(self):
        char, v1 = _char({"NAME": "Bầy khỉ",
                          "SPECIES": "Monkey (troop)"})
        self.assertEqual(ensemble_kind(char, v1), "ensemble")

    def test_free_text_no_identical_faces(self):
        char, v1 = _char(
            {"NAME": "Soldiers",
             "DISTINCTIVE_FEATURES": "Varied heights; no identical faces"})
        self.assertEqual(ensemble_kind(char, v1), "ensemble")

    def test_body_plural_marker(self):
        char, v1 = _char({"NAME": "Thiên binh",
                          "BODY_TYPE": "Varied human silhouettes"})
        self.assertEqual(ensemble_kind(char, v1), "ensemble")

    def test_description_only_collective_does_not_count(self):
        # Collective language in DESCRIPTION alone is not a declaration.
        char, v1 = _char({"NAME": "Old Monkey"})
        char["description"] = "Đàn khỉ sống tại Hoa Quả Sơn"
        self.assertIsNone(ensemble_kind(char, v1))

    def test_plain_single_character(self):
        char, v1 = _char({"NAME": "Tôn Ngộ Không",
                          "BODY_TYPE": "Lean monkey",
                          "AGE": "Adult"})
        self.assertIsNone(ensemble_kind(char, v1))
        self.assertFalse(is_ensemble(char, v1))

    def test_pair_markers(self):
        char, v1 = _char({"NAME": "Hắc Bạch Vô Thường",
                          "AGE": "Adult pair",
                          "BODY_TYPE": ("Two contrasting figures: tall "
                                        "black-robed, slender white-robed")})
        self.assertEqual(ensemble_kind(char, v1), "pair")

    def test_pair_from_distinctive_features(self):
        char, v1 = _char(
            {"NAME": "Twins",
             "DISTINCTIVE_FEATURES": "Always a PAIR: one black, one white"})
        self.assertEqual(ensemble_kind(char, v1), "pair")

    def test_costume_twin_blades_never_declares_a_pair(self):
        # Pair markers are checked on structured + body text only:
        # "twin" in costume text (twin blades) must not stage a pair.
        char, v1 = _char({"NAME": "Swordsman",
                          "COSTUME": "twin blades, leather cap"})
        self.assertIsNone(ensemble_kind(char, v1))

    def test_two_distinct_body_type_is_a_pair(self):
        # V5 CHAR_014 shape: BODY_TYPE "Two distinct slender
        # humanoids" declares exactly two bodies (previously
        # detected as None: "two distinct" was no marker).
        char, v1 = _char({"NAME": "Hắc Bạch Vô Thường",
                          "ROLE": "underworld_escort_group",
                          "BODY_TYPE": "Two distinct slender humanoids"})
        self.assertEqual(ensemble_kind(char, v1), "pair")

    def test_pair_from_constraint_bullets(self):
        # A CONSTRAINT bullet may declare the pair on its own:
        # "Render two distinct characters" stages two bodies even
        # when no other field says so.
        char, v1 = _char({"NAME": "Escorts",
                          "BODY_TYPE": "Slender humanoid",
                          "CONSTRAINT": ["Render two distinct characters.",
                                         "No gore."]})
        self.assertEqual(ensemble_kind(char, v1), "pair")

    def test_constraint_crowd_note_never_declares_ensemble(self):
        # CONSTRAINT text joins the PAIR scan only: a "No crowd"
        # note must never declare a crowd, and "No duplicated
        # combined body" must never declare a pair.
        char, v1 = _char({"NAME": "Escort",
                          "BODY_TYPE": "Slender humanoid",
                          "CONSTRAINT": ["No crowd scenes.",
                                         "No duplicated combined body."]})
        self.assertIsNone(ensemble_kind(char, v1))

    def test_extra_group_by_role(self):
        char, v1 = _char({"NAME": "Villagers",
                          "ROLE": "Background extras"})
        self.assertTrue(is_extra_group(char, v1))
        self.assertEqual(ensemble_kind(char, v1), "ensemble")

    def test_extra_group_by_flag(self):
        char, v1 = _char({"NAME": "Crowd"})
        char["is_extra"] = True
        self.assertTrue(is_extra_group(char, v1))
        self.assertEqual(ensemble_kind(char, v1), "ensemble")

    def test_realistic_troop_declaration(self):
        # Verbatim field values of the Wukong monkey-troop declaration.
        char, v1 = _char({
            "NAME": "Bầy khỉ",
            "AGE": "Mixed ages and genders",
            "BODY_TYPE": "Varied monkey ensemble",
            "SPECIES": "Monkey (troop)",
            "DISTINCTIVE_FEATURES": ("Varied heights, builds and faces "
                                     "by age: elder, adult, child; "
                                     "no cloned models; no identical faces"),
        })
        char["costume_variants"] = {"MK01": {"slots": {"variation": [
            "Elder, adult and child silhouettes; different fur tones"]}}}
        self.assertEqual(ensemble_kind(char, v1), "ensemble")
        self.assertEqual(ensemble_age_classes(char, v1),
                         ["elder", "child", "adult"])


class TestCount(unittest.TestCase):
    def _troop(self):
        return _char({"NAME": "Bầy khỉ",
                      "BODY_TYPE": "Varied monkey ensemble"})

    def test_pair_is_always_two(self):
        char, v1 = _char({"NAME": "Pair", "AGE": "Adult pair"})
        for shot_type in ("establishing", "medium", "close_up",
                          "extreme_close_up", "object_insert"):
            self.assertEqual(ensemble_count(char, v1, shot_type), 2)

    def test_adaptive_counts(self):
        char, v1 = self._troop()
        self.assertEqual(ensemble_count(char, v1, "establishing"), 7)
        self.assertEqual(ensemble_count(char, v1, "wide"), 7)
        self.assertEqual(ensemble_count(char, v1, "medium"), 5)
        self.assertEqual(ensemble_count(char, v1, "close_up"), 3)
        self.assertEqual(ensemble_count(char, v1, "some_new_type"), 5)

    def test_suppressed_shot_types_stage_the_lead_only(self):
        char, v1 = self._troop()
        for shot_type in ("extreme_close_up", "object_insert",
                          "graphic_insert"):
            self.assertEqual(ensemble_count(char, v1, shot_type), 1)

    def test_declared_numeric_count(self):
        char, v1 = _char({"NAME": "Guards",
                          "BODY_TYPE": "Palace troop",
                          "COUNT": "4"})
        self.assertEqual(ensemble_count(char, v1, "medium"), 4)

    def test_declared_count_clamped(self):
        char, v1 = _char({"NAME": "Army",
                          "BODY_TYPE": "Huge troop",
                          "COUNT": "50"})
        self.assertEqual(ensemble_count(char, v1, "medium"), 9)

    def test_adaptive_count_word_is_not_numeric(self):
        char, v1 = _char({"NAME": "Extras",
                          "ROLE": "Background extras",
                          "COUNT": "Adaptive"})
        self.assertEqual(ensemble_count(char, v1, "establishing"), 7)

    def test_non_ensemble_is_one(self):
        char, v1 = _char({"NAME": "Solo", "BODY_TYPE": "Tall human"})
        self.assertEqual(ensemble_count(char, v1, "establishing"), 1)

    def test_count_covers_named_age_classes(self):
        char, v1 = _char({
            "NAME": "Bầy khỉ",
            "BODY_TYPE": "Varied monkey ensemble",
            "DISTINCTIVE_FEATURES": "elder, adult, child silhouettes"})
        self.assertGreaterEqual(ensemble_count(char, v1, "close_up"), 3)


class TestAgeClasses(unittest.TestCase):
    def test_cycle_order_elder_first(self):
        char, v1 = _char({"NAME": "Troop",
                          "DISTINCTIVE_FEATURES":
                              "adult, child and elder members"})
        self.assertEqual(ensemble_age_classes(char, v1),
                         ["elder", "child", "adult"])

    def test_young_adult_is_adult_only(self):
        char, v1 = _char({"NAME": "Youths", "AGE": "young adult"})
        self.assertEqual(ensemble_age_classes(char, v1), ["adult"])

    def test_young_alone_is_child(self):
        char, v1 = _char({"NAME": "Kids", "AGE": "young monkeys"})
        self.assertEqual(ensemble_age_classes(char, v1), ["child"])

    def test_vietnamese_age_words(self):
        char, v1 = _char({"NAME": "Group",
                          "AGE": "cao tuổi, trẻ em và người lớn"})
        self.assertEqual(ensemble_age_classes(char, v1),
                         ["elder", "child", "adult"])

    def test_no_age_words_defaults_to_adult(self):
        char, v1 = _char({"NAME": "Troop", "BODY_TYPE": "Crowd"})
        self.assertEqual(ensemble_age_classes(char, v1), ["adult"])


class TestShiftHexColor(unittest.TestCase):
    def test_zero_shift_round_trips(self):
        self.assertEqual(shift_hex_color("#8B4513", 0.0, 0.0), "#8b4513")

    def test_shift_changes_the_color(self):
        self.assertNotEqual(shift_hex_color("#8B4513", 0.03, 0.08),
                            "#8b4513")

    def test_lightness_clamped(self):
        shifted = shift_hex_color("#101010", 0.0, -0.9)
        self.assertIsNotNone(shifted)
        self.assertRegex(shifted, r"^#[0-9a-f]{6}$")

    def test_unparseable_returns_none(self):
        self.assertIsNone(shift_hex_color("brown", 0.0, 0.0))
        self.assertIsNone(shift_hex_color("#12345", 0.0, 0.0))
        self.assertIsNone(shift_hex_color(None, 0.0, 0.0))
        self.assertIsNone(shift_hex_color(123, 0.0, 0.0))


class TestMemberSpecs(unittest.TestCase):
    def _troop(self):
        char, v1 = _char({
            "NAME": "Bầy khỉ",
            "BODY_TYPE": "Varied monkey ensemble",
            "DISTINCTIVE_FEATURES": "elder, adult, child; no clones",
        }, jacket_color="#8B4513", hair_color="#5A3A22",
            gender="Mixed")
        return char, v1

    def test_satellite_count_matches_total_minus_lead(self):
        char, v1 = self._troop()
        specs = ensemble_member_specs(char, v1, "establishing", 17, 0.0, 0.5)
        self.assertEqual(len(specs), 6)
        specs = ensemble_member_specs(char, v1, "medium", 20, 0.0, 0.5)
        self.assertEqual(len(specs), 4)

    def test_suppressed_and_single_yield_no_specs(self):
        char, v1 = self._troop()
        self.assertEqual(
            ensemble_member_specs(char, v1, "object_insert", 48, 0.0, 0.5),
            [])
        solo, solo_v1 = _char({"NAME": "Solo"})
        self.assertEqual(
            ensemble_member_specs(solo, solo_v1, "establishing", 1, 0.0, 0.5),
            [])

    def test_deterministic(self):
        char, v1 = self._troop()
        first = ensemble_member_specs(char, v1, "establishing", 17, 0.0, 0.5)
        second = ensemble_member_specs(char, v1, "establishing", 17, 0.0, 0.5)
        self.assertEqual(first, second)

    def test_shot_index_changes_the_staging(self):
        char, v1 = self._troop()
        a = ensemble_member_specs(char, v1, "establishing", 17, 0.0, 0.5)
        b = ensemble_member_specs(char, v1, "establishing", 18, 0.0, 0.5)
        self.assertNotEqual(a, b)

    def test_wedge_behind_the_lead_alternating_flanks(self):
        char, v1 = self._troop()
        specs = ensemble_member_specs(char, v1, "establishing", 17, 0.0, 0.5)
        for spec in specs:
            self.assertLess(spec["z"], 0.5)
        self.assertLess(specs[0]["x"], 0.0)
        self.assertGreater(specs[1]["x"], 0.0)
        self.assertLess(specs[2]["x"], 0.0)
        self.assertGreater(specs[3]["x"], 0.0)

    def test_close_framing_tightens_the_wedge(self):
        char, v1 = self._troop()
        wide = ensemble_member_specs(char, v1, "establishing", 17, 0.0, 0.5)
        close = ensemble_member_specs(char, v1, "close_up", 17, 0.0, 0.5)
        for w_spec, c_spec in zip(wide, close):
            self.assertAlmostEqual(c_spec["x"], w_spec["x"] * 0.7, places=9)

    def test_satellites_vary_never_clones(self):
        char, v1 = self._troop()
        specs = ensemble_member_specs(char, v1, "establishing", 17, 0.0, 0.5)
        self.assertGreaterEqual(len({s["template"] for s in specs}), 2)
        self.assertGreaterEqual(len({s["body_variant"] for s in specs}), 2)
        self.assertGreaterEqual(len({s["suit"] for s in specs}), 2)
        self.assertGreaterEqual(len({s["stature"] for s in specs}), 2)
        self.assertEqual(len({s["gaze_seed"] for s in specs}), len(specs))

    def test_age_classes_cycle(self):
        char, v1 = self._troop()
        specs = ensemble_member_specs(char, v1, "establishing", 17, 0.0, 0.5)
        self.assertEqual([s["age_class"] for s in specs],
                         ["elder", "child", "adult",
                          "elder", "child", "adult"])

    def test_pair_stages_one_side_by_side_satellite(self):
        char, v1 = _char({"NAME": "Pair", "AGE": "Adult pair"})
        specs = ensemble_member_specs(char, v1, "medium", 5, 1.0, 0.5)
        self.assertEqual(len(specs), 1)
        self.assertAlmostEqual(specs[0]["x"], 1.95)
        self.assertAlmostEqual(specs[0]["z"], 0.5)

    def test_suit_fallback_when_no_jacket_color(self):
        char, v1 = _char({"NAME": "Crowd", "BODY_TYPE": "Crowd"})
        specs = ensemble_member_specs(char, v1, "establishing", 1, 0.0, 0.5)
        for spec in specs:
            self.assertRegex(spec["suit"], r"^#[0-9a-f]{6}$")
        self.assertGreaterEqual(len({s["suit"] for s in specs}), 2)

    def test_satellite_key(self):
        self.assertEqual(satellite_key("Bầy khỉ", 0), "Bầy khỉ [ens 1]")
        self.assertEqual(satellite_key("Bầy khỉ", 5), "Bầy khỉ [ens 6]")


class TestExtrasGroups(unittest.TestCase):
    def test_group_key_prefers_name(self):
        self.assertEqual(
            extras_group_key({"name": "Villagers", "id": "EXT_1"}),
            "Villagers")
        self.assertEqual(
            extras_group_key({"id": "EXT_1", "identity_id": "EXT_1"}),
            "EXT_1")

    def test_group_char_is_an_extra_ensemble(self):
        entry = {
            "id": "EXT_1", "identity_id": "EXT_1", "name": "Villagers",
            "role": "Background extras",
            "fields": {"ROLE": "Background extras",
                       "COSTUME": "Simple robes",
                       "ANIMATION": "Murmuring, watching"},
        }
        char = extras_group_char(entry)
        self.assertTrue(char["is_extra"])
        self.assertEqual(char["name"], "Villagers")
        self.assertIn("Background extras", char["description"])
        self.assertIn("Simple robes", char["description"])
        self.assertEqual(ensemble_kind(char, entry), "ensemble")
        self.assertEqual(ensemble_count(char, entry, "medium"), 5)

    def test_group_char_tolerates_missing_fields(self):
        char = extras_group_char({"id": "EXT_9"})
        self.assertEqual(char["name"], "EXT_9")
        self.assertTrue(char["is_extra"])


class TestEnsembleStaging(unittest.TestCase):
    """Renderer wiring: _ensemble_staging expands shots correctly."""

    @classmethod
    def setUpClass(cls):
        from ai_clip_studio.product_renderer import _ensemble_staging
        cls._staging = staticmethod(_ensemble_staging)

    def _package(self, chars, v1_entries, extras=None):
        return {"characters": chars,
                "v1_characters": v1_entries,
                "v1_extras": extras or []}

    def test_cast_ensemble_gains_satellites(self):
        char = {"name": "Bầy khỉ", "id": "CHAR_002",
                "identity_id": "CHAR_002", "jacket_color": "#8B4513",
                "gender": "Mixed"}
        v1 = {"id": "CHAR_002", "fields": {
            "NAME": "Bầy khỉ", "BODY_TYPE": "Varied monkey ensemble",
            "DISTINCTIVE_FEATURES": "elder, adult, child"}}
        package = self._package([char], [v1])
        out = self._staging(
            package, {"shot_type": "establishing", "index": 17},
            ["Bầy khỉ"], {"Bầy khỉ": 0.0}, {"Bầy khỉ": 0.5},
            {"Bầy khỉ": (0, char)}, [], {})
        self.assertEqual(len(out["keys"]), 6)
        self.assertEqual(out["keys"][0], "Bầy khỉ [ens 1]")
        for key in out["keys"]:
            self.assertEqual(out["parents"][key], "Bầy khỉ")
            self.assertLess(out["positions"][key][1], 0.5)
            _index, varied = out["char_dicts"][key]
            self.assertNotEqual(varied["jacket_color"], "#8B4513")
            self.assertIn(varied["template"],
                          ("male", "female", "child", "elderly"))
        self.assertEqual(len({out["gaze_seeds"][k] for k in out["keys"]}), 6)

    def test_lead_art_untouched(self):
        char = {"name": "Bầy khỉ", "id": "CHAR_002",
                "identity_id": "CHAR_002", "jacket_color": "#8B4513"}
        v1 = {"id": "CHAR_002",
              "fields": {"NAME": "Bầy khỉ",
                         "BODY_TYPE": "Varied monkey ensemble"}}
        package = self._package([char], [v1])
        self._staging(
            package, {"shot_type": "establishing", "index": 17},
            ["Bầy khỉ"], {"Bầy khỉ": 0.0}, {"Bầy khỉ": 0.5},
            {"Bầy khỉ": (0, char)}, [], {})
        self.assertEqual(char["jacket_color"], "#8B4513")
        self.assertNotIn("template", char)

    def test_suppressed_shot_type_stages_nothing(self):
        char = {"name": "Bầy khỉ", "id": "CHAR_002",
                "identity_id": "CHAR_002"}
        v1 = {"id": "CHAR_002",
              "fields": {"NAME": "Bầy khỉ",
                         "BODY_TYPE": "Varied monkey ensemble"}}
        package = self._package([char], [v1])
        out = self._staging(
            package, {"shot_type": "object_insert", "index": 48},
            ["Bầy khỉ"], {"Bầy khỉ": 0.0}, {"Bầy khỉ": 0.5},
            {"Bầy khỉ": (0, char)}, [], {})
        self.assertEqual(out["keys"], [])

    def test_non_ensemble_stages_nothing(self):
        char = {"name": "Hero", "id": "CHAR_001", "identity_id": "CHAR_001"}
        v1 = {"id": "CHAR_001",
              "fields": {"NAME": "Hero", "BODY_TYPE": "Tall human"}}
        package = self._package([char], [v1])
        out = self._staging(
            package, {"shot_type": "establishing", "index": 1},
            ["Hero"], {"Hero": 0.0}, {"Hero": 0.5},
            {"Hero": (0, char)}, [], {})
        self.assertEqual(out["keys"], [])

    def test_existing_satellite_key_is_not_duplicated(self):
        char = {"name": "Bầy khỉ", "id": "CHAR_002",
                "identity_id": "CHAR_002"}
        v1 = {"id": "CHAR_002",
              "fields": {"NAME": "Bầy khỉ",
                         "BODY_TYPE": "Varied monkey ensemble"}}
        package = self._package([char], [v1])
        by_name = {"Bầy khỉ": (0, char),
                   "Bầy khỉ [ens 1]": (1, dict(char))}
        out = self._staging(
            package, {"shot_type": "establishing", "index": 17},
            ["Bầy khỉ"], {"Bầy khỉ": 0.0}, {"Bầy khỉ": 0.5},
            by_name, [], {})
        self.assertNotIn("Bầy khỉ [ens 1]", out["keys"])
        self.assertEqual(len(out["keys"]), 5)

    def test_extras_group_gains_lead_plus_satellites(self):
        hero = {"name": "Hero", "id": "CHAR_001",
                "identity_id": "CHAR_001"}
        entry = {"id": "EXT_1", "identity_id": "EXT_1",
                 "name": "Villagers", "role": "Background extras",
                 "fields": {"ROLE": "Background extras",
                            "COSTUME": "Simple robes"}}
        package = self._package([hero], [], extras=[entry])
        out = self._staging(
            package, {"shot_type": "medium", "index": 3},
            ["Hero"], {"Hero": 0.0}, {"Hero": 0.5},
            {"Hero": (0, hero)},
            [{"actor_id": "EXT_1", "semantic_type": "WATCH"}], {})
        self.assertIn("Villagers", out["keys"])
        self.assertEqual(out["parents"]["Villagers"], "Villagers")
        satellites = [k for k in out["keys"] if k != "Villagers"]
        self.assertEqual(len(satellites), 4)
        for key in satellites:
            self.assertEqual(out["parents"][key], "Villagers")

    def test_extras_group_ignored_without_events(self):
        hero = {"name": "Hero", "id": "CHAR_001",
                "identity_id": "CHAR_001"}
        entry = {"id": "EXT_1", "identity_id": "EXT_1",
                 "name": "Villagers", "role": "Background extras",
                 "fields": {"ROLE": "Background extras"}}
        package = self._package([hero], [], extras=[entry])
        out = self._staging(
            package, {"shot_type": "medium", "index": 3},
            ["Hero"], {"Hero": 0.0}, {"Hero": 0.5},
            {"Hero": (0, hero)}, [], {})
        self.assertEqual(out["keys"], [])

    def test_extras_group_already_staged_is_not_duplicated(self):
        hero = {"name": "Hero", "id": "CHAR_001",
                "identity_id": "CHAR_001"}
        entry = {"id": "EXT_1", "identity_id": "EXT_1",
                 "name": "Villagers", "role": "Background extras",
                 "fields": {"ROLE": "Background extras"}}
        package = self._package([hero], [], extras=[entry])
        out = self._staging(
            package, {"shot_type": "medium", "index": 3},
            ["Hero", "Villagers"], {"Hero": 0.0, "Villagers": 1.0},
            {"Hero": 0.5, "Villagers": 0.5},
            {"Hero": (0, hero),
             "Villagers": (1, extras_group_char(entry))},
            [{"actor_id": "EXT_1", "semantic_type": "WATCH"}], {})
        # The group is already in names: the cast-ensemble path expands
        # it (is_extra -> ensemble), the extras path adds no second lead.
        self.assertEqual(out["keys"].count("Villagers"), 0)
        self.assertEqual(len(out["keys"]), 4)

    def test_staging_is_deterministic(self):
        char = {"name": "Bầy khỉ", "id": "CHAR_002",
                "identity_id": "CHAR_002", "jacket_color": "#8B4513"}
        v1 = {"id": "CHAR_002",
              "fields": {"NAME": "Bầy khỉ",
                         "BODY_TYPE": "Varied monkey ensemble"}}
        package = self._package([char], [v1])
        args = (package, {"shot_type": "establishing", "index": 17},
                ["Bầy khỉ"], {"Bầy khỉ": 0.0}, {"Bầy khỉ": 0.5},
                {"Bầy khỉ": (0, char)}, [], {})
        self.assertEqual(self._staging(*args), self._staging(*args))


if __name__ == "__main__":
    unittest.main()
