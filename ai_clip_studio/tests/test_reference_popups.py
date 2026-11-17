"""Reference pop-ups: contract, validation, timing, POINT events."""

import tempfile
import unittest
from pathlib import Path

from ai_clip_studio.animation.primitives import point_at
from ai_clip_studio.reference_popups import (
    CRAWL_DWELL_DEFAULT_COMPLEXITY,
    CRAWL_DWELL_MAX_S,
    CRAWL_DWELL_MIN_S,
    POPUP_MAX_S,
    POPUP_MIN_S,
    POPUP_TARGET_MARKER,
    aim_point,
    card_rect,
    image_complexity,
    popup_point_events,
    popup_query_variants,
    popup_scale_alpha,
    popup_window,
    record_window,
    validate_reference_popups,
)
from ai_clip_studio.trait_derivation import validate_trait_blocks


class TestEnrichmentValidation(unittest.TestCase):
    """validate_trait_blocks accepts the reference_popups shape."""

    def test_valid_popup_survives(self):
        cleaned, dropped = validate_trait_blocks({
            "reference_popups": [
                {"line_index": 2, "trigger": "đấu trường",
                 "query": "ancient amphitheatre", "caption": "Đấu"}]})
        self.assertEqual(len(cleaned["reference_popups"]), 1)
        self.assertEqual(
            cleaned["reference_popups"][0]["query"],
            "ancient amphitheatre")
        self.assertEqual(dropped, [])

    def test_bad_entries_dropped_with_notes(self):
        cleaned, dropped = validate_trait_blocks({
            "reference_popups": [
                {"line_index": "x", "trigger": "a", "query": "b"},
                {"line_index": 1, "trigger": "", "query": "b"},
                {"line_index": 1, "trigger": "a", "query": "  "},
                "not-an-object"]})
        self.assertEqual(cleaned["reference_popups"], [])
        self.assertEqual(len(dropped), 4)

    def test_missing_key_means_empty(self):
        cleaned, _ = validate_trait_blocks({"characters": []})
        self.assertEqual(cleaned["reference_popups"], [])

SHOTS = [
    {"text": "Tôi đứng trước đấu trường Hy Lạp cổ đại.",
     "duration": 5.0, "voice_duration": 4.0,
     "directive_shot_id": "SC01_SH01", "scene_id": "SC01",
     "scene_number": 1, "expression": "surprised"},
    {"text": "Mọi thứ thật yên bình.", "duration": 3.0,
     "voice_duration": 2.5, "directive_shot_id": "SC01_SH02",
     "scene_id": "SC01", "scene_number": 1},
]


def _popup(**overrides):
    base = {"shot_index": 0, "query": "ancient Greek amphitheatre",
            "trigger": "đấu trường Hy Lạp", "caption": "Đấu trường",
            "source": "gemini", "image_file": "ref_abc.jpg"}
    base.update(overrides)
    return base


class TestValidation(unittest.TestCase):
    def test_valid_popup_passes(self):
        valid, dropped = validate_reference_popups([_popup()], SHOTS)
        self.assertEqual(len(valid), 1)
        self.assertEqual(dropped, [])

    def test_trigger_must_appear_in_line(self):
        valid, dropped = validate_reference_popups(
            [_popup(trigger = "kim tự tháp")], SHOTS)
        self.assertEqual(valid, [])
        self.assertEqual(dropped[0]["reason"], "trigger_not_in_line")

    def test_bad_shot_index(self):
        valid, dropped = validate_reference_popups(
            [_popup(shot_index=9)], SHOTS)
        self.assertEqual(dropped[0]["reason"], "bad_shot_index")

    def test_empty_query_and_trigger(self):
        _, dropped = validate_reference_popups(
            [_popup(query="  ")], SHOTS)
        self.assertEqual(dropped[0]["reason"], "empty_query")
        _, dropped = validate_reference_popups(
            [_popup(trigger="")], SHOTS)
        self.assertEqual(dropped[0]["reason"], "empty_trigger")

    def test_one_per_shot(self):
        valid, dropped = validate_reference_popups(
            [_popup(), _popup(query="other query",
                              trigger="Hy Lạp")], SHOTS)
        self.assertEqual(len(valid), 1)
        self.assertEqual(dropped[0]["reason"], "duplicate_shot")


class TestTiming(unittest.TestCase):
    def test_window_starts_at_trigger_offset(self):
        window = popup_window(SHOTS[0]["text"], 4.0,
                              "đấu trường Hy Lạp", 5.0)
        self.assertIsNotNone(window)
        at = SHOTS[0]["text"].find("đấu trường Hy Lạp")
        expect = 4.0 * at / len(SHOTS[0]["text"])
        self.assertAlmostEqual(window[0], expect, places=3)
        # Default (unmeasured) complexity: the middle of the
        # dwell range, 3.0 s, inside the 5.0 s shot.
        self.assertAlmostEqual(window[1], expect + 3.0, places=3)

    def test_trigger_missing_returns_none(self):
        self.assertIsNone(popup_window(SHOTS[0]["text"], 4.0,
                                       "kim tự tháp", 5.0))

    def test_window_clamped_to_shot_end(self):
        window = popup_window("Ngắn.", 2.0, "Ngắn", 1.0)
        self.assertEqual(window, (0.0, 1.0))


class TestDwell(unittest.TestCase):
    """The complexity-aware dwell rule (standing criteria
    2026-11-17 15:46, superseding the CYCLE_05 rest-of-line
    5.0s-floor/8.0s-cap rule): dwell in [2.0, 4.0] s by image
    complexity, never past the shot end."""

    def test_default_complexity_mid_range(self):
        # Unmeasured image: the middle of the range, 3.0 s.
        window = popup_window("Núi Ngũ Hành đẹp lắm, ta đứng nhìn mãi.",
                              6.0, "Núi Ngũ Hành", 7.0)
        self.assertEqual(window, (0.0, 3.0))

    def test_complexity_zero_earns_floor(self):
        window = popup_window("Núi Ngũ Hành đẹp.", 6.0,
                              "Núi Ngũ Hành", 7.0, complexity=0.0)
        self.assertEqual(window, (0.0, CRAWL_DWELL_MIN_S))

    def test_complexity_one_earns_cap(self):
        window = popup_window("Núi Ngũ Hành đẹp.", 6.0,
                              "Núi Ngũ Hành", 7.0, complexity=1.0)
        self.assertEqual(window, (0.0, CRAWL_DWELL_MAX_S))

    def test_complexity_midpoint(self):
        window = popup_window("Núi Ngũ Hành đẹp.", 6.0,
                              "Núi Ngũ Hành", 7.0, complexity=0.5)
        self.assertEqual(window, (0.0, 3.0))

    def test_complexity_clamped(self):
        low = popup_window("Núi Ngũ Hành đẹp.", 6.0,
                           "Núi Ngũ Hành", 7.0, complexity=-2.0)
        high = popup_window("Núi Ngũ Hành đẹp.", 6.0,
                            "Núi Ngũ Hành", 7.0, complexity=2.0)
        self.assertEqual(low, (0.0, CRAWL_DWELL_MIN_S))
        self.assertEqual(high, (0.0, CRAWL_DWELL_MAX_S))

    def test_short_shot_clips_dwell(self):
        # The dwell cannot outlive the shot: a card never spans
        # a shot boundary.
        window = popup_window("Núi Ngũ Hành kia rồi.", 2.0,
                              "Núi Ngũ Hành", 2.5, complexity=1.0)
        self.assertEqual(window, (0.0, 2.5))

    def test_dwell_never_exceeds_cap(self):
        for voice, shot in [(3.0, 20.0), (9.0, 20.0), (15.0, 20.0)]:
            window = popup_window("Núi Ngũ Hành đẹp.", voice,
                                  "Núi Ngũ Hành", shot, complexity=1.0)
            self.assertLessEqual(window[1] - window[0], POPUP_MAX_S)

    def test_dwell_bounds_constants(self):
        self.assertEqual(CRAWL_DWELL_MIN_S, 2.0)
        self.assertEqual(CRAWL_DWELL_MAX_S, 4.0)
        self.assertEqual(POPUP_MIN_S, CRAWL_DWELL_MIN_S)
        self.assertEqual(POPUP_MAX_S, CRAWL_DWELL_MAX_S)
        self.assertEqual(CRAWL_DWELL_DEFAULT_COMPLEXITY, 0.5)

    def test_sliver_returns_none(self):
        # Trigger in the last 0.1 s of the shot: no usable card.
        text = "Một câu chuyện rất dài " + "x" * 90 + " núi Ngũ Hành"
        self.assertIsNone(popup_window(text, 1.0, "núi Ngũ Hành", 1.0))

    def test_point_hold_matches_window(self):
        # The POINT event spans exactly the card's window, so
        # the speaker keeps pointing for the whole dwell.
        shot = dict(SHOTS[0], start_sec=10.0)
        popup = _popup(window=[1.0, 6.0])
        events = popup_point_events(
            [popup], [shot], {0: "CHAR_A"}, {0: 10.0})
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["start_time"], 11.0)
        self.assertEqual(events[0]["end_time"], 16.0)

    def test_point_hold_uses_new_dwell_window(self):
        # Without a stored window the event is built from the
        # complexity-aware computed window (default complexity:
        # 3.0 s dwell), not the old 3 s cap or the superseded
        # rest-of-line rule.
        shot = dict(SHOTS[0], start_sec=0.0)
        events = popup_point_events(
            [_popup()], [shot], {0: "CHAR_A"}, {0: 0.0})
        self.assertEqual(len(events), 1)
        window = record_window(_popup(), shot)
        self.assertAlmostEqual(events[0]["start_time"], window[0],
                               places=3)
        self.assertAlmostEqual(events[0]["end_time"], window[1],
                               places=3)
        self.assertAlmostEqual(window[1] - window[0], 3.0, places=3)

    def test_consecutive_cards_never_overlap(self):
        # Windows are shot-local and one card per shot: global
        # windows of consecutive cards are disjoint by
        # construction (the next card starts in a later shot).
        shots = [
            {"text": "Ta tới núi Ngũ Hành.", "duration": 6.0,
             "voice_duration": 5.0, "start_sec": 0.0},
            {"text": "Rồi ta ra vịnh Hạ Long.", "duration": 6.0,
             "voice_duration": 5.0, "start_sec": 6.0},
        ]
        w0 = popup_window(shots[0]["text"], 5.0, "núi Ngũ Hành", 6.0)
        w1 = popup_window(shots[1]["text"], 5.0, "vịnh Hạ Long", 6.0)
        self.assertLessEqual(0.0 + w0[1], 6.0 + w1[0])


class TestEnvelope(unittest.TestCase):
    def test_outside_window_invisible(self):
        self.assertEqual(popup_scale_alpha(0.0, 1.0, 4.0), (0.6, 0.0))
        self.assertEqual(popup_scale_alpha(4.0, 1.0, 4.0), (0.6, 0.0))

    def test_mid_window_full(self):
        self.assertEqual(popup_scale_alpha(2.0, 1.0, 4.0), (1.0, 1.0))

    def test_zoom_in_ramps(self):
        _, a0 = popup_scale_alpha(1.0, 1.0, 4.0)
        s1, a1 = popup_scale_alpha(1.17, 1.0, 4.0)
        self.assertEqual(a0, 0.0)
        self.assertGreater(s1, 0.6)
        self.assertLess(s1, 1.0)
        self.assertGreater(a1, 0.0)

    def test_zoom_out_fades(self):
        s, a = popup_scale_alpha(3.85, 1.0, 4.0)
        self.assertLess(a, 1.0)
        self.assertGreater(a, 0.0)
        self.assertLess(s, 1.0)


class TestPointEvents(unittest.TestCase):
    def test_event_shape_and_marker(self):
        events = popup_point_events(
            [_popup()], SHOTS, {0: "CHAR_ZEUS"}, {0: 10.0})
        self.assertEqual(len(events), 1)
        ev = events[0]
        self.assertEqual(ev["action_type"], "POINT")
        self.assertEqual(ev["actor_id"], "CHAR_ZEUS")
        self.assertEqual(ev["target_id"], POPUP_TARGET_MARKER)
        self.assertEqual(ev["required_pose"]["primitive"], "point_at")
        self.assertEqual(ev["action_origin"], "REFERENCE_POPUP")
        self.assertEqual(ev["contact_points"][0]["target_kind"],
                         "reference_popup")
        self.assertGreaterEqual(ev["start_time"], 10.0)
        self.assertLessEqual(ev["end_time"], 15.0)

    def test_no_image_no_event(self):
        events = popup_point_events(
            [_popup(image_file=None)], SHOTS, {0: "CHAR_ZEUS"},
            {0: 10.0})
        self.assertEqual(events, [])

    def test_missing_speaker_no_event(self):
        events = popup_point_events([_popup()], SHOTS, {}, {0: 10.0})
        self.assertEqual(events, [])


class TestCardGeometry(unittest.TestCase):
    def test_card_opposite_speaker(self):
        left = card_rect(1920, 1080, 400.0, 1.5)
        right = card_rect(1920, 1080, 1500.0, 1.5)
        self.assertGreater(left[0], 960)
        self.assertLess(right[2], 960)

    def test_card_within_frame_and_clear_of_subtitles(self):
        rect = card_rect(1920, 1080, 400.0, 1.5)
        self.assertGreaterEqual(rect[0], 0)
        self.assertLessEqual(rect[2], 1920)
        self.assertLessEqual(rect[3], 1080 * 0.62 + 1)

    def test_aim_point_is_near_edge(self):
        rect = card_rect(1920, 1080, 400.0, 1.5)
        ax, ay = aim_point(rect, 400.0)
        self.assertEqual(ax, float(rect[0]))
        self.assertEqual(ay, (rect[1] + rect[3]) / 2.0)

    def test_card_avoids_heads_over_speaker_side(self):
        # Speaker center-right (default: left card), but two
        # heads stand on the left -- the card must go right.
        heads = [(300.0, 350.0, 80.0), (450.0, 360.0, 80.0)]
        rect = card_rect(1920, 1080, 1100.0, 1.5,
                         head_points=heads)
        self.assertGreater(rect[0], 960)

    def test_card_stays_opposite_speaker_when_both_sides_free(self):
        rect = card_rect(1920, 1080, 1100.0, 1.5, head_points=[])
        self.assertLess(rect[2], 960)

    def test_card_drops_lower_when_both_upper_sides_blocked(self):
        # Heads high on both sides: both upper rects hit, the
        # lower anchor is free -- the card drops, still clear
        # of the subtitle band, opposite-speaker side kept.
        heads = [(300.0, 200.0, 60.0), (1600.0, 200.0, 60.0)]
        rect = card_rect(1920, 1080, 1100.0, 1.5,
                         head_points=heads)
        clear = card_rect(1920, 1080, 1100.0, 1.5)
        self.assertGreater(rect[1], clear[1])
        self.assertLess(rect[2], 960)
        self.assertLessEqual(rect[3], 1080 * 0.62 + 1)

    def test_card_prefers_free_upper_side_over_blocked_lower(self):
        # Heads block the upper-left and the lower-left; the
        # upper-right is free and must win over any lower rect.
        heads = [(300.0, 200.0, 60.0), (300.0, 500.0, 60.0)]
        rect = card_rect(1920, 1080, 1100.0, 1.5,
                         head_points=heads)
        clear = card_rect(1920, 1080, 1100.0, 1.5)
        self.assertGreater(rect[0], 960)
        self.assertEqual(rect[1], clear[1])

    def test_fewest_hits_wins_with_tie_preference(self):
        # Every candidate covers a head: the fewest-hits rect
        # wins; the lower-left/lower-right tie resolves to the
        # opposite-speaker side (speaker right -> left).
        heads = [(300.0, 200.0, 60.0), (450.0, 200.0, 60.0),
                 (1600.0, 200.0, 60.0),
                 (300.0, 500.0, 60.0), (1600.0, 500.0, 60.0)]
        rect = card_rect(1920, 1080, 1100.0, 1.5,
                         head_points=heads)
        clear = card_rect(1920, 1080, 1100.0, 1.5)
        self.assertGreater(rect[1], clear[1])
        self.assertLess(rect[2], 960)


class TestPointAtHold(unittest.TestCase):
    """point_at raises in <=0.8s and holds for long windows."""

    def test_long_window_raises_fast_and_holds(self):
        class _Char:
            def __init__(self):
                self.hand_target_r = None
                self.poses = []

            def joints(self):
                return {"hand_r": (100.0, 500.0)}

            def set_pose(self, **kw):
                self.poses.append(kw)

        char = _Char()
        fn = point_at(char, (400.0, 300.0), 3.0)
        fn(0.0)
        self.assertEqual(char.hand_target_r, (100.0, 500.0))
        fn(0.8)
        self.assertEqual(char.hand_target_r, (400.0, 300.0))
        fn(2.5)
        self.assertEqual(char.hand_target_r, (400.0, 300.0))

    def test_short_window_unchanged(self):
        class _Char:
            def __init__(self):
                self.hand_target_r = None

            def joints(self):
                return {"hand_r": (100.0, 500.0)}

            def set_pose(self, **kw):
                pass

        char = _Char()
        fn = point_at(char, (400.0, 300.0), 0.8)
        fn(0.4)
        hx, hy = char.hand_target_r
        self.assertAlmostEqual(hx, 250.0, places=3)
        self.assertAlmostEqual(hy, 400.0, places=3)


class TestPopupQueryVariants(unittest.TestCase):
    def test_order_name_aliases_film_forms(self):
        decision = {"query": "Ngũ Hành Sơn Mountain foot",
                    "caption": "Ngũ Hành Sơn",
                    "trigger": "núi Ngũ Hành"}
        location = {"name": "Ngũ Hành Sơn",
                    "aliases": ["núi Ngũ Hành"]}
        self.assertEqual(
            popup_query_variants(decision, location),
            ["Ngũ Hành Sơn", "núi Ngũ Hành",
             "Ngũ Hành Sơn film still",
             "Ngũ Hành Sơn movie scene"])

    def test_primary_query_excluded_and_deduped(self):
        decision = {"query": "Munich City", "caption": "Munich"}
        location = {"name": "Munich", "aliases": "Munich; Munich City"}
        variants = popup_query_variants(decision, location)
        self.assertNotIn("Munich City", variants)
        self.assertEqual(variants.count("Munich"), 1)

    def test_english_name_used_when_supplied(self):
        decision = {"query": "Hoa Quả Sơn Mountain forest",
                    "caption": "Hoa Quả Sơn",
                    "english_name": "Flower Fruit Mountain"}
        variants = popup_query_variants(decision, None)
        self.assertIn("Flower Fruit Mountain", variants)
        # English name precedes the film/still forms.
        self.assertLess(variants.index("Flower Fruit Mountain"),
                        variants.index("Hoa Quả Sơn film still"))

    def test_no_location_uses_caption_for_film_forms(self):
        decision = {"query": "Xứ Mộng Mơ", "caption": "Xứ Mộng Mơ"}
        self.assertEqual(
            popup_query_variants(decision, None),
            ["Xứ Mộng Mơ film still", "Xứ Mộng Mơ movie scene"])

    def test_no_name_no_variants(self):
        self.assertEqual(popup_query_variants({"query": "q"}, None), [])
        self.assertEqual(popup_query_variants({}, {}), [])


class TestImageComplexity(unittest.TestCase):
    """image_complexity: flat ~0, busy ~1, unreadable None."""

    def _write(self, tmp, name, image):
        path = Path(tmp) / name
        image.save(path)
        return str(path)

    def test_flat_image_scores_zero(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "flat.png",
                               Image.new("RGB", (200, 150),
                                         (120, 160, 200)))
            self.assertEqual(image_complexity(path), 0.0)

    def test_noise_scores_high(self):
        import random
        from PIL import Image
        rng = random.Random(7)
        img = Image.new("L", (200, 150))
        img.putdata([rng.randint(0, 255) for _ in range(200 * 150)])
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "noise.png", img)
            score = image_complexity(path)
        self.assertIsNotNone(score)
        self.assertGreater(score, 0.8)

    def test_checkerboard_between_flat_and_noise(self):
        from PIL import Image
        img = Image.new("L", (200, 150), 0)
        px = img.load()
        for y in range(150):
            for x in range(200):
                if (x // 10 + y // 10) % 2:
                    px[x, y] = 255
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "check.png", img)
            score = image_complexity(path)
        self.assertIsNotNone(score)
        self.assertGreater(score, 0.0)
        self.assertLessEqual(score, 1.0)

    def test_missing_file_returns_none(self):
        self.assertIsNone(image_complexity("/tmp/no_such_image.png"))

    def test_non_image_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "text.txt"
            path.write_text("not an image", encoding="utf-8")
            self.assertIsNone(image_complexity(str(path)))

    def test_tiny_image_returns_none(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write(tmp, "tiny.png",
                               Image.new("RGB", (1, 1), (9, 9, 9)))
            self.assertIsNone(image_complexity(path))


if __name__ == "__main__":
    unittest.main()
