"""Tests for constraint_specs: CONSTRAINT-bullet interpretation."""

import unittest

from ai_clip_studio.constraint_specs import (
    bullet_list,
    character_meme_veto,
    forbidden_image_bans,
    inscription_spec,
    meme_slot,
    meme_vetoed,
    parse_duration_seconds,
    popup_spec,
    title_matches_ban,
)


class TestBulletList(unittest.TestCase):
    def test_none_and_empty(self):
        self.assertEqual(bullet_list(None), [])
        self.assertEqual(bullet_list(""), [])
        self.assertEqual(bullet_list([]), [])

    def test_list_and_inline(self):
        self.assertEqual(bullet_list(["a", " b "]), ["a", "b"])
        self.assertEqual(bullet_list("No meme."), ["No meme."])


class TestParseDuration(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(parse_duration_seconds("2s"), 2.0)
        self.assertEqual(parse_duration_seconds("1.2s."), 1.2)
        self.assertEqual(parse_duration_seconds("2 seconds"), 2.0)
        self.assertEqual(parse_duration_seconds("500ms"), 0.5)

    def test_unparseable_is_none(self):
        self.assertIsNone(parse_duration_seconds("ACTION_DURATION"))
        self.assertIsNone(parse_duration_seconds(""))
        self.assertIsNone(parse_duration_seconds(None))
        self.assertIsNone(parse_duration_seconds("0s"))


class TestPopupSpec(unittest.TestCase):
    def test_crawl_popup_bullets(self):
        spec = popup_spec([
            "Optional crawl popup.",
            "QUERY: Huaguoshan Lianyungang Jiangsu mountain landscape.",
            "PURPOSE: Show real location associated with the legend.",
            "CAPTION: Hoa Quả Sơn, Liên Vân Cảng – địa danh gắn với truyền thuyết.",
            "POPUP_DURATION: 2s.",
            "Use only verified commercially usable image.",
            "Do not replace animated mountain with photograph.",
            "Skip popup if suitable image unavailable.",
        ])
        self.assertEqual(
            spec["query"],
            "Huaguoshan Lianyungang Jiangsu mountain landscape")
        self.assertEqual(spec["duration_s"], 2.0)
        self.assertEqual(
            spec["caption"],
            "Hoa Quả Sơn, Liên Vân Cảng – địa danh gắn với truyền thuyết")
        self.assertTrue(spec["commercial_only"])
        self.assertTrue(spec["skip_if_unavailable"])
        self.assertNotIn("no_popup", spec)

    def test_reference_only(self):
        spec = popup_spec([
            "CRAWL_REFERENCE_ONLY.",
            "QUERY: Traditional Sun Wukong phoenix crown golden chain armor lotus silk cloud boots.",
            "QUERY_ZH: 孙悟空 凤翅紫金冠 锁子黄金甲 藕丝步云履.",
            "No popup.",
        ])
        self.assertTrue(spec["reference_only"])
        self.assertTrue(spec["no_popup"])
        self.assertIn("phoenix crown", spec["query"])
        self.assertTrue(spec["query_zh"].startswith("孙悟空"))

    def test_no_crawl_veto(self):
        spec = popup_spec(["No crawl.", "Preserve dramatic pause."])
        self.assertTrue(spec["no_popup"])

    def test_unrelated_bullets_yield_none(self):
        self.assertIsNone(popup_spec(["No meme.", "Preserve pause."]))
        self.assertIsNone(popup_spec([]))
        self.assertIsNone(popup_spec(None))

    def test_maximum_duration_alone_is_not_a_popup_spec(self):
        # A bare "Maximum duration" bullet belongs to a meme slot,
        # never to a crawl card: only POPUP_DURATION overrides dwell.
        self.assertIsNone(popup_spec(["Maximum duration 1.2s."]))

    def test_slot_query_bullets_do_not_become_card_specs(self):
        # A meme slot's QUERY/PURPOSE/licensing bullets belong to
        # the slot's image search, not to a photo card.
        self.assertIsNone(popup_spec([
            "OPTIONAL_MEME_002.",
            "QUERY: Monkey eating peach funny reaction public domain.",
            "PURPOSE: Reinforce absurdity.",
            "Skip if no suitable licensed image.",
            "No meme audio required.",
        ]))

    def test_slot_shot_no_popup_still_vetoes_cards(self):
        spec = popup_spec(["OPTIONAL_MEME_001.", "No popup."])
        self.assertEqual(spec, {"no_popup": True})


class TestMemeSlot(unittest.TestCase):
    def test_slot_001(self):
        spec = meme_slot([
            "OPTIONAL_MEME_001.",
            "Preferred original caption: VÒNG THỬ VIỆC.",
            "Optional crawl query: funny monkey sweeping courtyard public domain.",
            "Insert only if genuinely improves punchline.",
            "Maximum duration 1.2s.",
            "No unrelated office footage.",
            "No watermark.",
            "Do not cover subtitles or character face.",
        ], shot_id="SC06_SH02")
        self.assertEqual(spec["slot_id"], "OPTIONAL_MEME_001")
        self.assertEqual(spec["shot_id"], "SC06_SH02")
        self.assertEqual(spec["fallback_caption"], "VÒNG THỬ VIỆC")
        self.assertEqual(spec["max_duration_s"], 1.2)
        self.assertEqual(
            spec["crawl_query"],
            "funny monkey sweeping courtyard public domain")

    def test_slot_002_fallback_caption_in_text(self):
        spec = meme_slot([
            "OPTIONAL_MEME_002.",
            "QUERY: Monkey eating peach funny reaction public domain.",
            "Preferred fallback: Original Wukong reaction with caption AI DUYỆT?",
            "Maximum popup duration: 1.2s.",
        ], shot_id="SC13_SH01")
        self.assertEqual(spec["slot_id"], "OPTIONAL_MEME_002")
        self.assertEqual(spec["fallback_caption"], "AI DUYỆT?")
        self.assertEqual(spec["max_duration_s"], 1.2)
        self.assertEqual(
            spec["crawl_query"],
            "Monkey eating peach funny reaction public domain")

    def test_no_slot_marker_no_slot(self):
        self.assertIsNone(meme_slot(["Maximum duration 1.2s."]))
        self.assertIsNone(meme_slot([]))


class TestMemeVeto(unittest.TestCase):
    def test_shot_veto_forms(self):
        self.assertTrue(meme_vetoed(["No meme."]))
        self.assertTrue(meme_vetoed(["No unrelated meme."]))
        self.assertTrue(meme_vetoed(["No comedy insert."]))
        self.assertTrue(meme_vetoed(["No exaggerated comedy."]))

    def test_footage_rule_is_not_a_veto(self):
        # A meme slot shot may forbid unrelated footage without
        # vetoing its own slot.
        self.assertFalse(meme_vetoed(["No unrelated office footage."]))
        self.assertFalse(meme_vetoed(["No watermark."]))
        self.assertFalse(meme_vetoed([]))

    def test_medium_note_is_not_a_veto(self):
        # "No meme audio required" scopes the medium (visual-only
        # insert), it must not veto the shot's own meme slot.
        self.assertFalse(meme_vetoed(["No meme audio required."]))
        self.assertFalse(meme_vetoed([
            "OPTIONAL_MEME_002.",
            "No meme audio required.",
            "Never interrupt fruit interaction.",
        ]))

    def test_character_veto(self):
        self.assertTrue(character_meme_veto([
            "Respectful religious representation.",
            "No meme distortion.",
            "No exaggerated comedy applied to this character.",
        ]))
        self.assertFalse(character_meme_veto(["Calm, compassionate."]))


class TestInscriptionSpec(unittest.TestCase):
    def test_declaration(self):
        spec = inscription_spec([
            "Inscription: 齊天大聖到此一遊.",
            "Vietnamese subtitle: Tề Thiên Đại Thánh đã tới đây.",
            "Store inscription texture for SC19.",
            "Identical inscription required.",
            "Do not reveal fingers yet.",
            "No meme.",
        ])
        self.assertEqual(spec["text"], "齊天大聖到此一遊")
        self.assertEqual(spec["subtitle"], "Tề Thiên Đại Thánh đã tới đây")
        self.assertEqual(spec["store_for"], ["SC19"])
        self.assertTrue(spec["identical_required"])
        self.assertNotIn("same_as", spec)

    def test_same_as_link(self):
        spec = inscription_spec([
            "Exact same inscription as SC18_SH03.",
            "Do not replace with unrelated text.",
            "No meme.",
        ])
        self.assertEqual(spec["same_as"], "SC18_SH03")
        self.assertNotIn("text", spec)

    def test_no_inscription_no_spec(self):
        self.assertIsNone(inscription_spec(["No meme."]))
        self.assertIsNone(inscription_spec([]))


class TestForbiddenBans(unittest.TestCase):
    def test_marble_mountains_ban(self):
        bans = forbidden_image_bans([
            "Do not use images of Marble Mountains in Da Nang.",
            "Do not present a real location as verified mythological prison.",
        ])
        self.assertEqual(len(bans), 1)
        self.assertTrue(title_matches_ban(
            "Marble Mountains, Da Nang, Vietnam", bans))
        self.assertTrue(title_matches_ban("Marble Mountains", bans))
        self.assertFalse(title_matches_ban("Da Nang beach", bans))
        self.assertFalse(title_matches_ban("Ha Long Bay", bans))

    def test_presentation_rule_produces_no_ban(self):
        self.assertEqual(forbidden_image_bans([
            "Do not present a real location as verified.",
            "Modern objects, modern architecture.",
        ]), [])

    def test_empty_bans_match_nothing(self):
        self.assertFalse(title_matches_ban("Anything", []))
        self.assertFalse(title_matches_ban("Anything", None))


if __name__ == "__main__":
    unittest.main()
