"""Cycle 16 (gap e): END_CARD TITLE/SUBTITLE/DISCLAIMER capture
+ render. The title block is the modern spelling of the legacy
TEXT/SECONDARY_TEXT pair; the disclaimer is small print pinned
to the foot; BACKGROUND tints the card (default black)."""

import unittest

import numpy as np
from PIL import Image

from ai_clip_studio.product_renderer import (
    _render_end_card_image, plan_shots)
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

SCRIPT = """# STUDIO SCRIPT V1
PROJECT: TEST_END_CARD
LANGUAGE: vi-VN

CHARACTER: Cô Lan
ROLE: Cô gái trẻ bán hoa
APPEARANCE: Tóc dài, áo dài vàng

LOCATION: CHO_DEM
NAME: Chợ đêm ven sông

END_CARD:
DURATION: 3.0
BACKGROUND: Black
TITLE: Tập 2 – Chiếc vòng khiến ta phải nghe lời
SUBTITLE: Hành trình mới chỉ bắt đầu.
DISCLAIMER: Tác phẩm phóng tác từ truyện cổ. Lời thoại hiện đại hóa.

SCENE 1: Chợ đêm
LOCATION: CHO_DEM
TIME_OF_DAY: Đêm
MOOD: Ấm áp
DURATION: AUTO
VISUAL: Chợ đêm rực đèn lồng.

SHOT SH01:
TYPE: ESTABLISHING
SUBJECT: Cô Lan
ACTION: Cô Lan bước vào chợ.

NARRATION [L001]: Đêm xuống, chợ hoa rực sáng.
END_SCENE
"""

TITLE = "Tập 2 – Chiếc vòng khiến ta phải nghe lời"
SUBTITLE = "Hành trình mới chỉ bắt đầu."
DISCLAIMER = "Tác phẩm phóng tác từ truyện cổ. Lời thoại hiện đại hóa."


def _ink_rows(img):
    arr = np.asarray(img).astype(int)
    bg = arr[0, 0]
    mask = np.abs(arr - bg).sum(axis=2) > 30
    ys, _ = np.nonzero(mask)
    return ys


class TestEndCardTitleBlock(unittest.TestCase):
    def test_parser_captures_title_block(self):
        doc = parse_studio_script_v1(SCRIPT)
        self.assertEqual(doc.validation_errors, [])
        card = doc.end_card
        self.assertEqual(card.title, TITLE)
        self.assertEqual(card.subtitle, SUBTITLE)
        self.assertEqual(card.disclaimer, DISCLAIMER)
        self.assertEqual(card.background, "Black")
        self.assertEqual(card.fields["TITLE"], TITLE)
        self.assertEqual(card.fields["SUBTITLE"], SUBTITLE)
        self.assertEqual(card.fields["DISCLAIMER"], DISCLAIMER)
        unsupported = " ".join(doc.unsupported_fields)
        for key in ("TITLE", "SUBTITLE", "DISCLAIMER"):
            self.assertNotIn(key, unsupported)

    def test_adapter_forwards_title_block(self):
        pkg = adapt_document(parse_studio_script_v1(SCRIPT))
        card = pkg["v1_end_card"]
        self.assertEqual(card["title"], TITLE)
        self.assertEqual(card["subtitle"], SUBTITLE)
        self.assertEqual(card["disclaimer"], DISCLAIMER)
        self.assertEqual(card["background"], "Black")

    def test_plan_shots_carries_end_card_keys(self):
        pkg = adapt_document(parse_studio_script_v1(SCRIPT))
        shots = plan_shots(
            pkg, [{"line_index": 1, "duration": 3.0,
                   "speaker": "Cô Lan", "kind": "narration",
                   "text": "Đêm xuống, chợ hoa rực sáng."}], None)
        end = [s for s in shots if s.get("kind") == "end_card"]
        self.assertEqual(len(end), 1)
        self.assertEqual(end[0]["end_card_text"], TITLE)
        self.assertEqual(end[0]["end_card_secondary"], SUBTITLE)
        self.assertEqual(end[0]["end_card_disclaimer"], DISCLAIMER)
        self.assertEqual(end[0]["end_card_background"], "Black")

    def test_legacy_text_still_wins(self):
        pkg = {"scenes": [], "shots": [], "characters": [],
               "v1_end_card": {
            "text": "Legacy", "title": "Modern",
            "secondary_text": "Old sub", "subtitle": "New sub",
            "disclaimer": "Small print", "background": "Black",
            "duration": 3.0, "duration_sec": 3.0}}
        shots = plan_shots(
            pkg, [{"line_index": 1, "duration": 3.0,
                   "speaker": "X", "kind": "narration",
                   "text": "Hi."}], None)
        end = [s for s in shots if s.get("kind") == "end_card"]
        self.assertEqual(len(end), 1)
        self.assertEqual(end[0]["end_card_text"], "Legacy")
        self.assertEqual(end[0]["end_card_secondary"], "Old sub")


class TestRenderEndCardImage(unittest.TestCase):
    def test_disclaimer_renders_at_foot(self):
        img = _render_end_card_image(TITLE, SUBTITLE, DISCLAIMER,
                                     "Black")
        self.assertEqual(img.size, (1920, 1080))
        self.assertEqual(img.getpixel((0, 0)), (0, 0, 0))
        foot = np.asarray(img)[920:, :, :].astype(int)
        self.assertGreater((np.abs(foot).sum(axis=2) > 30).sum(), 500)

    def test_empty_texts_yield_plain_frame(self):
        img = _render_end_card_image("", "")
        arr = np.asarray(img)
        self.assertTrue((arr == 0).all())

    def test_light_background_gets_dark_text(self):
        img = _render_end_card_image(TITLE, SUBTITLE, DISCLAIMER,
                                     "White")
        self.assertEqual(img.getpixel((0, 0)), (255, 255, 255))
        arr = np.asarray(img).astype(int)
        dark = (arr.sum(axis=2) < 300).sum()
        self.assertGreater(dark, 500)

    def test_unknown_background_falls_back_to_black(self):
        img = _render_end_card_image(TITLE, "", "", "Not a colour")
        self.assertEqual(img.getpixel((0, 0)), (0, 0, 0))
        img = _render_end_card_image(TITLE, "", "", "#1a2b3c")
        self.assertEqual(img.getpixel((0, 0)), (26, 43, 60))

    def test_long_title_shrinks_clear_of_disclaimer(self):
        long_title = " ".join(["Chiếc vòng khiến ta phải nghe lời"] * 8)
        img = _render_end_card_image(long_title, SUBTITLE,
                                     DISCLAIMER, "Black")
        # Disclaimer ink survives in the foot band.
        foot = np.asarray(img)[920:, :, :].astype(int)
        self.assertGreater((np.abs(foot).sum(axis=2) > 30).sum(), 500)
        # Main-block ink stays above the disclaimer zone.
        img2 = _render_end_card_image(long_title, "", "", "Black")
        ys = _ink_rows(img2)
        self.assertLess(int(ys.max()), 1080 - 180)


if __name__ == "__main__":
    unittest.main()
