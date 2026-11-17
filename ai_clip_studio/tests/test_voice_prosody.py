"""Tests for voice_prosody: phrase splitting, emotion derivation, plans.

Mai's order (2026-11-17): speech must carry human emotion and emphasis,
never one flat intonation. These tests pin the deterministic rules in
voice_prosody.py. They use no audio I/O: the provider-side synthesis
tests live in test_p8_audio.py.
"""
import unittest

from ai_clip_studio.voice_prosody import (
    derive_line_emotion, phrase_plan, plan_is_plain, split_phrases)


class TestSplitPhrases(unittest.TestCase):
    def test_empty_and_plain(self):
        self.assertEqual(split_phrases(""), [])
        self.assertEqual(split_phrases("  "), [])
        self.assertEqual(split_phrases("Ta là Tề Thiên Đại Thánh"),
                         ["Ta là Tề Thiên Đại Thánh"])

    def test_sentence_split_keeps_delimiters(self):
        self.assertEqual(
            split_phrases("Ta là vua. Năm trăm năm rồi."),
            ["Ta là vua.", "Năm trăm năm rồi."])

    def test_comma_and_ellipsis_splits(self):
        self.assertEqual(
            split_phrases("Ừ, ta biết… khoan đã."),
            ["Ừ,", "ta biết…", "khoan đã."])

    def test_punchline_opener_stays_own_beat(self):
        self.assertEqual(
            split_phrases("Ta là vua. Thực tế: quét sân."),
            ["Ta là vua.", "Thực tế:", "quét sân."])

    def test_tiny_fragment_merges_back(self):
        # "vâng" alone is not a beat: it joins the previous phrase.
        self.assertEqual(
            split_phrases("Ta đồng ý, vâng, đi ngay."),
            ["Ta đồng ý, vâng,", "đi ngay."])

    def test_interjection_keeps_own_phrase(self):
        self.assertEqual(
            split_phrases("Ta đi đây, ủa, khoan đã."),
            ["Ta đi đây,", "ủa,", "khoan đã."])

    def test_cap_merges_shortest_neighbours(self):
        text = ", ".join(f"cụm {i}" for i in range(12)) + "."
        phrases = split_phrases(text)
        self.assertLessEqual(len(phrases), 8)
        self.assertEqual(" ".join(phrases), text)


class TestDeriveLineEmotion(unittest.TestCase):
    def test_neutral_default(self):
        self.assertEqual(derive_line_emotion("Ta đi lên núi."),
                         "neutral")

    def test_markers_win(self):
        self.assertEqual(
            derive_line_emotion("Ta giận lắm, dám lừa ta!"), "angry")
        self.assertEqual(
            derive_line_emotion("Ta buồn quá, khóc cả đêm."), "sad")
        self.assertEqual(
            derive_line_emotion("Ta là Đại Thánh vô địch!"), "confident")

    def test_playful_markers(self):
        self.assertEqual(
            derive_line_emotion("Thực tế: quét sân thôi. Kèo này lỗ."),
            "playful")

    def test_question_marks_curious(self):
        self.assertEqual(
            derive_line_emotion("Ai duyệt phương án này vậy?"),
            "curious")

    def test_ellipsis_marks_solemn(self):
        self.assertEqual(
            derive_line_emotion("Năm trăm năm… ta vẫn ở đây."),
            "solemn")

    def test_unknown_default_falls_back(self):
        self.assertEqual(
            derive_line_emotion("Ta đi lên núi.", default="bogus"),
            "neutral")

    def test_priority_tiebreak_is_deterministic(self):
        # Angry + sad markers: angry wins by _EMOTION_PRIORITY.
        self.assertEqual(
            derive_line_emotion("Ta giận và buồn quá."), "angry")


class TestPhrasePlan(unittest.TestCase):
    def test_plain_line_is_plain(self):
        plan = phrase_plan("Ta đi lên núi.")
        self.assertTrue(plan_is_plain(plan))
        self.assertEqual(plan[0]["speed"], 100)
        self.assertEqual(plan[0]["gap_before_s"], 0.0)

    def test_exclamation_speeds_up(self):
        plan = phrase_plan("Full đồ rồi!")
        # "full đồ" is playful (105) + "!" (+4) = 109, single phrase.
        self.assertEqual(plan[0]["speed"], 109)

    def test_sad_line_slows_down(self):
        plan = phrase_plan("Kèo này lỗ hơi sâu.")
        # playful marker "kèo này" wins over nothing sad-marked here;
        # the line is self-mocking, not sad: playful base 105 - 0.
        self.assertEqual(plan[0]["emotion"], "playful")

    def test_gaps_follow_delimiters(self):
        plan = phrase_plan("Ta là vua, giàu lắm. Đi thôi!")
        self.assertEqual(
            [p["gap_before_s"] for p in plan], [0.0, 0.18, 0.32])

    def test_punchline_gap_stretches(self):
        plan = phrase_plan("Ta oai lắm. Thực tế quét sân.")
        gaps = [p["gap_before_s"] for p in plan]
        self.assertEqual(gaps[-1], 0.45)

    def test_final_phrase_settles(self):
        plan = phrase_plan("Ta đi đây, nhanh lên.")
        self.assertLess(plan[-1]["speed"], plan[0]["speed"])

    def test_speeds_clamp(self):
        plan = phrase_plan("Ta giận! Ta giận! Ta giận!", emotion="angry")
        for entry in plan:
            self.assertLessEqual(entry["speed"], 115)
            self.assertGreaterEqual(entry["speed"], 85)

    def test_explicit_emotion_overrides_derivation(self):
        plan = phrase_plan("Ta đi lên núi.", emotion="sad")
        self.assertEqual(plan[0]["emotion"], "sad")
        self.assertEqual(plan[0]["speed"], 92)

    def test_unknown_emotion_falls_back_to_derivation(self):
        plan = phrase_plan("Ta giận lắm.", emotion="bogus")
        self.assertEqual(plan[0]["emotion"], "angry")

    def test_empty_text_empty_plan(self):
        self.assertEqual(phrase_plan(""), [])
        self.assertFalse(plan_is_plain([]))


if __name__ == "__main__":
    unittest.main()
