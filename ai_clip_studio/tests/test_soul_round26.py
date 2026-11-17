"""Round 26 soul: phrase-gated lip sync.

The speech envelope used to run one unbroken 3.2 Hz sine across a
whole spoken line -- no closures between phrases, the mechanical
flap. phrase_spans() derives phrase spans from the line text + the
measured voice duration (real data, no invented word timings) and
feeds the existing word-gating in speech_mouth_envelope, so the
mouth closes briefly at phrase boundaries.
"""

import unittest

from ai_clip_studio.expression_library import (
    PHRASE_PAUSE_S,
    phrase_spans,
    speech_mouth_envelope,
)


def _segments(duration, words):
    return [{"start": 0.0, "end": duration, "words": words}]


class TestPhraseSpans(unittest.TestCase):
    def test_single_phrase_unchanged(self):
        self.assertEqual(phrase_spans("Tôi đi đây.", 2.0), [(0.0, 2.0)])

    def test_empty_text_unchanged(self):
        self.assertEqual(phrase_spans("", 2.0), [(0.0, 2.0)])
        self.assertEqual(phrase_spans("   ", 2.0), [(0.0, 2.0)])

    def test_zero_duration(self):
        self.assertEqual(phrase_spans("Một, hai.", 0.0), [(0.0, 0.0)])

    def test_two_phrases_gap_and_tiling(self):
        spans = phrase_spans("Chị An tìm kho báu cả ngày, hóa ra là kho báu.", 4.86)
        self.assertEqual(len(spans), 2)
        self.assertEqual(spans[0][0], 0.0)
        self.assertEqual(spans[-1][1], 4.86)
        gap = spans[1][0] - spans[0][1]
        self.assertAlmostEqual(gap, PHRASE_PAUSE_S, places=3)

    def test_shares_proportional_to_length(self):
        spans = phrase_spans("Một, hai ba bốn năm sáu.", 2.12)
        first = spans[0][1] - spans[0][0]
        second = spans[1][1] - spans[1][0]
        # Speech time 2.0s split by phrase character counts.
        p1, p2 = "Một,", "hai ba bốn năm sáu."
        total = len(p1) + len(p2)
        self.assertAlmostEqual(first, 2.0 * len(p1) / total, places=3)
        self.assertAlmostEqual(second, 2.0 * len(p2) / total, places=3)

    def test_ellipsis_and_unicode_ellipsis(self):
        spans = phrase_spans("Chờ đã... rồi đi đi.", 3.0)
        self.assertEqual(len(spans), 2)
        spans = phrase_spans("Chờ đã… rồi đi đi.", 3.0)
        self.assertEqual(len(spans), 2)

    def test_leading_dialogue_dash_stripped(self):
        spans = phrase_spans("— Tôi đi đây, mai về.", 2.0)
        self.assertEqual(len(spans), 2)

    def test_tiny_duration_caps_total_pause(self):
        spans = phrase_spans("Một, hai, ba, bốn.", 0.2)
        total_pause = sum(
            spans[i + 1][0] - spans[i][1] for i in range(len(spans) - 1))
        self.assertLessEqual(total_pause, 0.4 * 0.2 + 1e-6)
        self.assertEqual(spans[-1][1], 0.2)


class TestPhraseGatedEnvelope(unittest.TestCase):
    def test_mouth_closed_in_phrase_gap(self):
        words = phrase_spans("Một, hai ba.", 2.12)
        gap_mid = (words[0][1] + words[1][0]) / 2.0
        self.assertEqual(speech_mouth_envelope(gap_mid, _segments(2.12, words)), 0.0)

    def test_mouth_moves_inside_phrases(self):
        words = phrase_spans("Một, hai ba.", 2.12)
        mid_first = (words[0][0] + words[0][1]) / 2.0
        mid_second = (words[1][0] + words[1][1]) / 2.0
        seg = _segments(2.12, words)
        # The sine oscillates; sample the phrase and require real
        # movement somewhere inside each phrase.
        for lo, hi in ((words[0][0], words[0][1]), (words[1][0], words[1][1])):
            peak = max(speech_mouth_envelope(lo + (hi - lo) * k / 20.0, seg)
                       for k in range(21))
            self.assertGreater(peak, 0.3)
        self.assertGreater(speech_mouth_envelope(mid_first, seg), 0.0)
        self.assertGreater(speech_mouth_envelope(mid_second, seg), 0.0)

    def test_single_phrase_identical_to_ungated(self):
        text = "Tôi đi đây."
        gated = _segments(2.0, phrase_spans(text, 2.0))
        ungated = [{"start": 0.0, "end": 2.0}]
        for k in range(49):
            t = k / 24.0
            self.assertEqual(
                speech_mouth_envelope(t, gated),
                speech_mouth_envelope(t, ungated))

    def test_real_loop02_shot23_line(self):
        text = ("Chị An tìm kho báu cả ngày, hóa ra là kho báu "
                "của mấy con gà…")
        words = phrase_spans(text, 4.86)
        self.assertEqual(len(words), 2)
        gap_mid = (words[0][1] + words[1][0]) / 2.0
        seg = _segments(4.86, words)
        self.assertEqual(speech_mouth_envelope(gap_mid, seg), 0.0)
        peak = max(speech_mouth_envelope(0.1 + 0.1 * k, seg) for k in range(40))
        self.assertGreater(peak, 0.4)


if __name__ == "__main__":
    unittest.main()
