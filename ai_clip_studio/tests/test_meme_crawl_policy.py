"""Tests: the standing meme + crawl policy (Mai 2026-11-17 14:42).

Pins the machine-readable policy in meme_crawl_policy: the
commercial-use license allowlist, the quality floor, the
forbidden-context veto, beat kinds, the relevance gate, the
meme window range, and the fallback chain. The enforcement
wiring is pinned in test_reference_crawl (gates),
test_meme_overlays (validation) and test_reference_popups
(card placement).
"""

import unittest

from ai_clip_studio.meme_crawl_policy import (
    FALLBACK_CHAIN,
    MEME_ALLOWED_BEATS,
    MEME_FORBIDDEN_CONTEXTS,
    POLICY,
    allowed_beat_kind,
    automatic_memes_allowed,
    fallback_chain,
    forbidden_contexts_for,
    is_forbidden_context,
    license_allows_commercial,
    meets_quality_floor,
    meme_text_relevant,
    meme_window_in_range,
    next_fallback,
    normalize_beat_kind,
)


class TestPolicyValues(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(POLICY["meme_mode"], "CONTEXT_AWARE")
        self.assertEqual(POLICY["meme_density"], "LOW")
        self.assertEqual(POLICY["crawl_mode"], "SELECTIVE")
        self.assertEqual(POLICY["story_priority"], "HIGHEST")

    def test_six_allowed_beats(self):
        self.assertEqual(
            list(MEME_ALLOWED_BEATS),
            ["situational_irony", "unexpected_failure",
             "awkward_reaction", "overconfidence", "gen_z_punchline",
             "visual_comparison"])

    def test_four_forbidden_contexts(self):
        self.assertEqual(
            list(MEME_FORBIDDEN_CONTEXTS),
            ["emotional_climax", "major_plot_twist",
             "serious_character_development", "important_combat"])

    def test_meme_window_is_half_to_one_and_half_seconds(self):
        self.assertEqual(POLICY["meme_window_min_s"], 0.5)
        self.assertEqual(POLICY["meme_window_max_s"], 1.5)

    def test_quality_floor(self):
        self.assertEqual(POLICY["crawl_min_width_px"], 800)
        self.assertEqual(POLICY["crawl_min_height_px"], 400)

    def test_final_rule(self):
        self.assertIn("Story first", POLICY["final_rule"])


class TestAutomaticMemesGate(unittest.TestCase):
    def test_none_disallows_invention(self):
        self.assertFalse(automatic_memes_allowed("NONE"))
        self.assertFalse(automatic_memes_allowed("none"))
        self.assertFalse(automatic_memes_allowed("  NONE  "))

    def test_context_aware_allows(self):
        self.assertTrue(automatic_memes_allowed("CONTEXT_AWARE"))
        self.assertTrue(automatic_memes_allowed("context_aware"))

    def test_absent_mode_defaults_to_standing_default(self):
        self.assertTrue(automatic_memes_allowed(None))
        self.assertTrue(automatic_memes_allowed(""))

    def test_unrecognised_fails_closed(self):
        self.assertFalse(automatic_memes_allowed("ALWAYS"))
        self.assertFalse(automatic_memes_allowed("QUOTA"))


class TestLicenseAllowlist(unittest.TestCase):
    def test_cc_by_and_by_sa_all_versions(self):
        for lic in ("CC BY 4.0", "CC BY-SA 4.0", "CC BY 2.0",
                    "CC BY-SA 2.0", "CC BY-SA 3.0 Unported",
                    "CC BY 3.0", "by", "by-sa"):
            self.assertTrue(license_allows_commercial(lic), lic)

    def test_public_domain_and_cc0(self):
        for lic in ("CC0", "CC0 1.0", "Public domain",
                    "public domain", "PDM", "No restrictions"):
            self.assertTrue(license_allows_commercial(lic), lic)

    def test_noncommercial_rejected(self):
        for lic in ("CC BY-NC 4.0", "CC BY-NC-SA 3.0",
                    "CC BY-NC-ND 4.0", "by-nc", "by-nc-sa"):
            self.assertFalse(license_allows_commercial(lic), lic)

    def test_no_derivatives_rejected(self):
        # A card crops/rescales: ND forbids the adaptation.
        for lic in ("CC BY-ND 4.0", "by-nd", "CC BY-NC-ND 2.0"):
            self.assertFalse(license_allows_commercial(lic), lic)

    def test_gfdl_rejected(self):
        self.assertFalse(license_allows_commercial("GFDL 1.2"))
        self.assertFalse(license_allows_commercial("GFDL"))

    def test_unknown_and_empty_rejected(self):
        for lic in ("unknown", "Unknown", "", None, "none",
                    "Copyrighted", "All rights reserved",
                    "Fair use", "some random license"):
            self.assertFalse(license_allows_commercial(lic), repr(lic))

    def test_case_insensitive(self):
        self.assertTrue(license_allows_commercial("cc by-sa 4.0"))
        self.assertFalse(license_allows_commercial("CC BY-NC-SA 4.0"))


class TestQualityFloor(unittest.TestCase):
    def test_floor(self):
        self.assertTrue(meets_quality_floor(800, 400))
        self.assertTrue(meets_quality_floor(1600, 1068))
        self.assertFalse(meets_quality_floor(799, 400))
        self.assertFalse(meets_quality_floor(800, 399))

    def test_panorama_strip_rejected(self):
        self.assertFalse(meets_quality_floor(1600, 200))

    def test_bad_values_rejected(self):
        self.assertFalse(meets_quality_floor(None, 400))
        self.assertFalse(meets_quality_floor("wide", "tall"))


class TestForbiddenContexts(unittest.TestCase):
    def test_clean_scene_has_no_veto(self):
        self.assertEqual(forbidden_contexts_for(
            mood="playful", cues=["comedy"],
            text="Ta chốt kèo!"), [])
        self.assertFalse(is_forbidden_context(
            mood="warm", cues=[], text="Hello there."))

    def test_climax_from_mood(self):
        self.assertEqual(forbidden_contexts_for(mood="cao trào"),
                         ["emotional_climax"])
        self.assertEqual(forbidden_contexts_for(mood="emotional climax"),
                         ["emotional_climax"])

    def test_twist_from_cues(self):
        self.assertEqual(forbidden_contexts_for(cues=["plot twist"]),
                         ["major_plot_twist"])

    def test_reveal_flag_is_a_twist(self):
        self.assertEqual(forbidden_contexts_for(is_reveal_shot=True),
                         ["major_plot_twist"])

    def test_serious_development_from_mood(self):
        self.assertEqual(
            forbidden_contexts_for(mood="solemn backstory"),
            ["serious_character_development"])

    def test_important_combat_from_cues(self):
        self.assertEqual(
            forbidden_contexts_for(cues=["trận quyết chiến"]),
            ["important_combat"])
        self.assertEqual(
            forbidden_contexts_for(mood="final battle"),
            ["important_combat"])

    def test_explicit_phrase_vetoes_from_spoken_text(self):
        self.assertEqual(
            forbidden_contexts_for(text="Đây chính là cú twist lớn nhất."),
            ["major_plot_twist"])
        self.assertEqual(
            forbidden_contexts_for(text="Đây là cao trào của câu chuyện."),
            ["emotional_climax"])

    def test_joke_about_battle_does_not_veto(self):
        # Broad combat markers are mood/cue-only: narration may
        # joke about a fight without the scene being one.
        self.assertEqual(
            forbidden_contexts_for(
                text="Đánh cả Thiên Đình thì không sao."),
            [])
        self.assertEqual(
            forbidden_contexts_for(mood="playful",
                                   text="Trận chiến này dễ như ăn kẹo."),
            [])

    def test_multiple_contexts_in_policy_order(self):
        found = forbidden_contexts_for(
            mood="cao trào", cues=["final battle"])
        self.assertEqual(found, ["emotional_climax", "important_combat"])

    def test_word_boundaries_no_substring_hits(self):
        # "twist" inside another word must not fire.
        self.assertEqual(forbidden_contexts_for(mood="twisted humor"),
                         [])
        self.assertEqual(forbidden_contexts_for(cues=["untwist"]), [])


class TestBeatKinds(unittest.TestCase):
    def test_allowed_kinds(self):
        for kind in MEME_ALLOWED_BEATS:
            self.assertTrue(allowed_beat_kind(kind), kind)

    def test_normalization(self):
        self.assertTrue(allowed_beat_kind("Gen Z Punchline"))
        self.assertTrue(allowed_beat_kind("visual-comparison"))
        self.assertTrue(allowed_beat_kind("  awkward_reaction  "))

    def test_unlisted_kind_rejected(self):
        self.assertFalse(allowed_beat_kind("random_trending"))
        self.assertFalse(allowed_beat_kind("sad_moment"))
        self.assertFalse(allowed_beat_kind(""))
        self.assertFalse(allowed_beat_kind(None))

    def test_normalize(self):
        self.assertEqual(normalize_beat_kind("Gen Z Punchline"),
                         "gen_z_punchline")


class TestRelevanceGate(unittest.TestCase):
    def test_shared_token_passes(self):
        self.assertTrue(meme_text_relevant(
            "con khỉ cười", ["khi", "cuoi"],
            "Cả bầy khỉ cười vang."))

    def test_no_shared_token_fails(self):
        self.assertFalse(meme_text_relevant(
            "Drake Hotline Bling", ["drake", "bling"],
            "Ta leo lên cây hái đào."))

    def test_category_counts(self):
        self.assertTrue(meme_text_relevant(
            "", [], "An animal appears.", category="animal"))

    def test_short_tokens_do_not_count(self):
        # 1-2 letter folded words ("ta", "bo") are noise.
        self.assertFalse(meme_text_relevant(
            "bo", ["bo"], "Ta đi bộ về."))
        self.assertFalse(meme_text_relevant(
            "ta", [], "Ta là vua."))

    def test_empty_sides_fail(self):
        self.assertFalse(meme_text_relevant("", [], "Some text here."))
        self.assertFalse(meme_text_relevant("laugh", ["laugh"], ""))
        self.assertFalse(meme_text_relevant("", [], ""))

    def test_diacritics_folded_both_sides(self):
        self.assertTrue(meme_text_relevant(
            "khỉ", [], "Bầy KHỈ kéo đến."))

    def test_folded_tag_khi_never_matches_when(self):
        # Tags arrive folded: "khi" (from "khỉ") must not match
        # the scene word "khi" (when) on the folded side.
        self.assertFalse(meme_text_relevant(
            "", ["khi"], "Khi ta về nhà trời đã tối."))
        self.assertFalse(meme_text_relevant(
            "", ["khi"], "Khi đó mọi người im lặng."))

    def test_folded_tag_matches_folded_scene_word(self):
        self.assertTrue(meme_text_relevant(
            "", ["cuoi"], "Cả lớp cười vang."))


class TestMemeWindow(unittest.TestCase):
    def test_range(self):
        self.assertTrue(meme_window_in_range([0.5, 1.5]))
        self.assertTrue(meme_window_in_range([0.0, 0.5]))
        self.assertTrue(meme_window_in_range([1.0, 2.5]))
        self.assertTrue(meme_window_in_range([0.0, 1.5]))
        self.assertFalse(meme_window_in_range([0.0, 0.4]))
        self.assertFalse(meme_window_in_range([0.0, 1.6]))
        self.assertFalse(meme_window_in_range([0.5, 2.5]))
        self.assertFalse(meme_window_in_range([0.0, 5.0]))

    def test_malformed_rejected(self):
        self.assertFalse(meme_window_in_range(None))
        self.assertFalse(meme_window_in_range([1.0]))
        self.assertFalse(meme_window_in_range(["a", "b"]))


class TestFallbackChain(unittest.TestCase):
    def test_chain_order(self):
        self.assertEqual(
            list(fallback_chain()),
            ["original_reaction", "facial_expression",
             "camera_punch_in_cut", "comedic_pause", "sfx",
             "no_insert"])
        self.assertEqual(list(FALLBACK_CHAIN), list(fallback_chain()))

    def test_punch_in_is_a_cut(self):
        # The chain names the cut explicitly: never an in-shot zoom.
        self.assertIn("camera_punch_in_cut", fallback_chain())
        self.assertNotIn("camera_punch_in", fallback_chain())
        self.assertNotIn("zoom", fallback_chain())

    def test_next_fallback(self):
        self.assertEqual(next_fallback(None), "original_reaction")
        self.assertEqual(next_fallback("original_reaction"),
                         "facial_expression")
        self.assertEqual(next_fallback("sfx"), "no_insert")
        self.assertIsNone(next_fallback("no_insert"))
        self.assertEqual(next_fallback("bogus"), "original_reaction")


if __name__ == "__main__":
    unittest.main()
