"""Tests: inscription texture determinism, CJK rendering, caching."""

import unittest

from ai_clip_studio.inscription_textures import (
    clear_texture_cache,
    get_inscription_texture,
    render_inscription_texture,
    resolve_cjk_font,
)


class TestCjkFont(unittest.TestCase):
    def test_font_resolves_on_this_machine(self):
        font = resolve_cjk_font()
        self.assertIsNotNone(font)
        self.assertEqual(len(font), 2)


class TestTextureRendering(unittest.TestCase):
    def test_cjk_text_renders_ink(self):
        texture = render_inscription_texture("齊天大聖到此一遊")
        self.assertIsNotNone(texture)
        self.assertEqual(texture.mode, "RGBA")
        alpha = texture.getchannel("A")
        ink_pixels = sum(1 for v in alpha.getdata() if v > 0)
        # Real glyphs, not empty boxes: substantial ink coverage.
        self.assertGreater(
            ink_pixels, 0.05 * texture.width * texture.height)

    def test_latin_text_renders(self):
        texture = render_inscription_texture("SPQR")
        self.assertIsNotNone(texture)
        alpha = texture.getchannel("A")
        self.assertGreater(sum(1 for v in alpha.getdata() if v > 0), 0)

    def test_blank_text_is_none(self):
        self.assertIsNone(render_inscription_texture(""))
        self.assertIsNone(render_inscription_texture("   "))

    def test_same_inputs_identical_pixels(self):
        first = render_inscription_texture("齊天大聖到此一遊")
        second = render_inscription_texture("齊天大聖到此一遊")
        self.assertEqual(first.tobytes(), second.tobytes())
        self.assertEqual(first.size, second.size)

    def test_different_text_different_pixels(self):
        first = render_inscription_texture("齊天大聖到此一遊")
        second = render_inscription_texture("齊天大聖到此一遊X")
        self.assertNotEqual(first.tobytes(), second.tobytes())


class TestTextureCache(unittest.TestCase):
    def setUp(self):
        clear_texture_cache()

    def tearDown(self):
        clear_texture_cache()

    def test_same_object_for_same_text(self):
        first = get_inscription_texture("齊天大聖到此一遊")
        second = get_inscription_texture("齊天大聖到此一遊")
        self.assertIs(first, second)

    def test_different_text_different_object(self):
        first = get_inscription_texture("AAA")
        second = get_inscription_texture("BBB")
        self.assertIsNot(first, second)


if __name__ == "__main__":
    unittest.main()
