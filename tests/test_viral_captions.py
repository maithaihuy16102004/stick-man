import unittest

from engine.viral_captions import semantic_draft_groups, words_to_ass


class ViralCaptionTests(unittest.TestCase):
    def test_ass_has_word_karaoke_and_single_line_events(self):
        words = [
            {"text": "Nếu", "start": 0.0, "end": .25},
            {"text": "chiến", "start": .25, "end": .5},
            {"text": "tranh?", "start": .5, "end": .9},
            {"text": "Không.", "start": 1.0, "end": 1.4},
        ]
        ass = words_to_ass(words)
        self.assertIn(r"{\k25", ass)
        dialogue = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
        self.assertEqual(len(dialogue), 2)
        self.assertTrue(all("\\N" not in line for line in dialogue))
        self.assertEqual(len(semantic_draft_groups(words)), 2)


if __name__ == "__main__":
    unittest.main()
