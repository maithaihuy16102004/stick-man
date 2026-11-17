"""Reference pop-up product_flow stage: line->shot resolution, crawl,
POINT synthesis unification, pop SFX segments, pop synth recipe."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from ai_clip_studio.audio_events import SYNTHESIS_MAP
from ai_clip_studio.product_flow import (
    _popup_pop_segments,
    _reference_cache_dir,
    _synth_segment,
)
from ai_clip_studio.reference_popups import (
    POPUP_MAX_S,
    popup_point_events,
    record_window,
    resolve_shot_popups,
    resolve_speaker_ids,
)


def _shots():
    # Line 1 spans two segment shots; the trigger lives in the 2nd.
    return [
        {"line_index": 1, "text": "Tôi rời làng từ sáng sớm",
         "duration": 3.0, "voice_duration": 2.8, "start_sec": 0.0,
         "speaker": "CHAR_A", "scene_number": 1,
         "directive_shot_id": "SC01_SH01"},
        {"line_index": 1, "text": "để leo lên núi Ngũ Hành xem mặt trời",
         "duration": 4.0, "voice_duration": 3.6, "start_sec": 3.0,
         "speaker": "CHAR_A", "scene_number": 1,
         "directive_shot_id": "SC01_SH02"},
        {"line_index": 2, "text": "Ở đó tôi gặp một ông lão",
         "duration": 3.0, "voice_duration": 2.5, "start_sec": 7.0,
         "speaker": "CHAR_A", "scene_number": 1,
         "directive_shot_id": "SC01_SH03"},
    ]


def _manifest(query="Marble Mountains Da Nang"):
    return {"query": query, "file": "ref_abc.jpg",
            "provider": "commons", "title": "Marble Mountains",
            "image_url": "https://example.invalid/x.jpg",
            "page_url": "https://example.invalid/p",
            "license": "CC BY-SA 4.0", "author": "Someone",
            "width": 1200, "height": 800,
            "sha256": "0" * 64, "fetched_at": "2026-11-16T00:00:00"}


class ResolveShotPopupsTest(unittest.TestCase):
    def test_trigger_spanning_segments_maps_to_start_segment(self):
        # Job req_e8bfb7fea8e7: "Vịnh Hạ Long" split across two
        # segment shots dropped as trigger_not_in_line. A trigger
        # spanning the boundary maps to the segment where it
        # STARTS, with the window from the in-segment prefix.
        records, dropped = resolve_shot_popups(
            [{"line_index": 1, "trigger": "sáng sớm để leo",
              "query": "Morning climb", "source": "gemini"}],
            _shots(), fetch_fn=lambda q, d, trigger=None, query_variants=None, forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache")
        self.assertEqual(dropped, [])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["shot_index"], 0)
        # "sáng sớm" starts at char 16 of 24 in segment 0.
        self.assertAlmostEqual(records[0]["window"][0], 2.8 * 16 / 24,
                               places=2)
        self.assertEqual(records[0]["window"][1], 3.0)

    def test_spanning_trigger_uses_in_segment_prefix(self):
        # Trigger starting at the last word of segment 0: the
        # window still opens in segment 0, at the prefix offset.
        records, dropped = resolve_shot_popups(
            [{"line_index": 1, "trigger": "sớm để leo lên",
              "query": "Morning climb", "source": "gemini"}],
            _shots(), fetch_fn=lambda q, d, trigger=None, query_variants=None, forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache")
        self.assertEqual(dropped, [])
        self.assertEqual(records[0]["shot_index"], 0)
        self.assertAlmostEqual(records[0]["window"][0], 2.8 * 21 / 24,
                               places=2)

    def test_trigger_segment_wins(self):
        records, dropped = resolve_shot_popups(
            [{"line_index": 1, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains Da Nang", "source": "gemini"}],
            _shots(), fetch_fn=lambda q, d, trigger=None, query_variants=None, forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache")
        self.assertEqual(dropped, [])
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["shot_index"], 1)
        self.assertEqual(rec["image_path"], "/tmp/popup_cache/ref_abc.jpg")
        self.assertEqual(rec["image_file"], rec["image_path"])
        self.assertEqual(rec["license"], "CC BY-SA 4.0")
        self.assertEqual(rec["author"], "Someone")
        # Window: trigger offset in segment 2 text, voice 3.6s.
        # Dwell rule: rest of the line + absorb floor, capped by
        # the 4.0 s shot end.
        self.assertEqual(len(rec["window"]), 2)
        self.assertGreater(rec["window"][0], 0.0)
        self.assertEqual(rec["window"][1], 4.0)
        self.assertLessEqual(rec["window"][1] - rec["window"][0],
                             POPUP_MAX_S)

    def test_trigger_not_in_any_segment_drops(self):
        records, dropped = resolve_shot_popups(
            [{"line_index": 2, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains", "source": "gemini"}],
            _shots(), fetch_fn=lambda q, d, trigger=None, query_variants=None, forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache")
        self.assertEqual(records, [])
        self.assertEqual(dropped[0]["reason"], "trigger_not_in_line")

    def test_line_without_shots_drops(self):
        records, dropped = resolve_shot_popups(
            [{"line_index": 9, "trigger": "x", "query": "y",
              "source": "gemini"}],
            _shots(), fetch_fn=lambda q, d, trigger=None, query_variants=None, forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache")
        self.assertEqual(records, [])
        self.assertEqual(dropped[0]["reason"], "line_has_no_shots")

    def test_bad_line_index_drops(self):
        records, dropped = resolve_shot_popups(
            [{"line_index": 0, "trigger": "x", "query": "y",
              "source": "gemini"}],
            _shots(), fetch_fn=lambda q, d, trigger=None, query_variants=None, forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache")
        self.assertEqual(dropped[0]["reason"], "bad_line_index")

    def test_trigger_passed_to_fetch_fn(self):
        seen = {}

        def _capture(query, cache_dir, trigger=None, query_variants=None, forbidden=None):
            seen["query"] = query
            seen["trigger"] = trigger
            seen["query_variants"] = query_variants
            return _manifest(query)

        records, dropped = resolve_shot_popups(
            [{"line_index": 1, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains Vietnam"}],
            _shots(), fetch_fn=_capture, cache_dir="/tmp/popup_cache")
        self.assertEqual(len(records), 1)
        # The relevance gate needs the spoken trigger, not just
        # the English query: the gate compares candidate titles
        # against both.
        self.assertEqual(seen["trigger"], "núi Ngũ Hành")
        self.assertEqual(seen["query"], "Marble Mountains Vietnam")
        # Crawl-only contract: the fetcher always receives the
        # variant list (possibly empty for a bare Gemini
        # decision with no registry location).
        self.assertIsInstance(seen["query_variants"], list)

    def test_crawl_failure_drops_never_raises(self):
        def _boom(query, cache_dir, trigger=None, query_variants=None, forbidden=None):
            raise RuntimeError("network down")
        records, dropped = resolve_shot_popups(
            [{"line_index": 1, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains", "source": "gemini"}],
            _shots(), fetch_fn=_boom, cache_dir="/tmp/popup_cache")
        self.assertEqual(records, [])
        self.assertEqual(dropped[0]["reason"], "crawl_no_image")

    def test_crawl_none_drops(self):
        records, dropped = resolve_shot_popups(
            [{"line_index": 1, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains", "source": "gemini"}],
            _shots(), fetch_fn=lambda q, d, trigger=None, query_variants=None, forbidden=None: None,
            cache_dir="/tmp/popup_cache")
        self.assertEqual(records, [])
        self.assertEqual(dropped[0]["reason"], "crawl_no_image")

    def test_duplicate_shot_second_drops(self):
        records, dropped = resolve_shot_popups(
            [{"line_index": 1, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains", "source": "gemini"},
             {"line_index": 1, "trigger": "mặt trời",
              "query": "Sunrise", "source": "gemini"}],
            _shots(), fetch_fn=lambda q, d, trigger=None, query_variants=None, forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache")
        self.assertEqual(len(records), 1)
        self.assertEqual(len(dropped), 1)
        self.assertEqual(dropped[0]["reason"], "duplicate_shot")


class PopupPointEventsImageGateTest(unittest.TestCase):
    def test_image_path_only_record_gets_event(self):
        shots = _shots()
        events = popup_point_events(
            [{"shot_index": 1, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains", "source": "gemini",
              "image_path": "/tmp/popup_cache/ref_abc.jpg"}],
            shots, {1: "CHAR_A"}, {1: 3.0})
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["action_type"], "POINT")
        self.assertEqual(events[0]["target_id"], "REFERENCE_POPUP")
        self.assertEqual(events[0]["actor_id"], "CHAR_A")
        self.assertGreater(events[0]["start_time"], 3.0)

    def test_no_image_no_event(self):
        events = popup_point_events(
            [{"shot_index": 1, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains", "source": "gemini"}],
            _shots(), {1: "CHAR_A"}, {1: 3.0})
        self.assertEqual(events, [])

    def test_spanning_trigger_with_stored_window_gets_event(self):
        # Regression (job req_8841ed3637fd): the Vịnh Hạ Long
        # card's trigger spans two segments, so recomputing the
        # window from the shot text returns None and the POINT
        # event (and the card) never fired. The stored window
        # -- computed with full line context -- must win.
        shots = [
            {"line_index": 5, "text": "Hè năm sau, tôi sẽ đi Vịnh Hạ",
             "duration": 3.16, "voice_duration": 3.0, "start_sec": 31.73,
             "speaker": "CHAR_A", "scene_number": 3,
             "directive_shot_id": "SC03_SH01"},
        ]
        events = popup_point_events(
            [{"shot_index": 0, "trigger": "Vịnh Hạ Long",
              "query": "Vịnh Hạ Long Bay", "source": "deterministic",
              "image_path": "/tmp/popup_cache/ref_x.jpg",
              "window": [2.593, 3.16]}],
            shots, {0: "CHAR_A"}, {0: 31.73})
        self.assertEqual(len(events), 1)
        self.assertAlmostEqual(events[0]["start_time"], 31.73 + 2.593,
                               places=2)
        self.assertAlmostEqual(events[0]["end_time"], 31.73 + 3.16,
                               places=2)

    def test_segments_of_one_directive_shot_get_distinct_ids(self):        # Regression (job req_11397cf0d347): line 23 splits into
        # segments 49/50 of SC08_SH03, one card each. Both POINT
        # events must survive with distinct ids, or the scheduler
        # rejects the job as a duplicate interval id.
        shots = [
            {"line_index": 23,
             "text": "Long Vương với âm phủ kiện lên trời.",
             "duration": 4.0, "voice_duration": 3.6, "start_sec": 0.0,
             "speaker": "CHAR_A", "scene_number": 8,
             "directive_shot_id": "SC08_SH03"},
            {"line_index": 23,
             "text": "Thiên Đình không đánh ngay.",
             "duration": 4.0, "voice_duration": 3.6, "start_sec": 4.0,
             "speaker": "CHAR_A", "scene_number": 8,
             "directive_shot_id": "SC08_SH03"},
        ]
        events = popup_point_events(
            [{"shot_index": 0, "trigger": "âm phủ",
              "query": "Âm phủ", "image_path": "/tmp/x/a.png"},
             {"shot_index": 1, "trigger": "Thiên Đình",
              "query": "Thiên đình", "image_path": "/tmp/x/b.png"}],
            shots, {0: "CHAR_A", 1: "CHAR_A"}, {0: 0.0, 1: 4.0})
        self.assertEqual(len(events), 2)
        ids = [e["action_id"] for e in events]
        self.assertEqual(len(set(ids)), 2)
        self.assertTrue(all(i.startswith("SC08_SH03_S") for i in ids))


class TestRecordWindow(unittest.TestCase):
    def test_stored_window_wins_over_recompute(self):
        shot = {"text": "Hè năm sau, tôi sẽ đi Vịnh Hạ",
                "duration": 3.16, "voice_duration": 3.0}
        self.assertEqual(
            record_window({"trigger": "Vịnh Hạ Long",
                           "window": [2.593, 3.16]}, shot),
            (2.593, 3.16))

    def test_missing_window_recomputes(self):
        shot = {"text": "Đứng trên đỉnh núi Ngũ Hành, tôi thấy sương.",
                "duration": 5.0, "voice_duration": 4.5}
        win = record_window({"trigger": "núi Ngũ Hành"}, shot)
        self.assertIsNotNone(win)
        self.assertGreater(win[0], 0.0)

    def test_malformed_window_recomputes(self):
        shot = {"text": "Đứng trên đỉnh núi Ngũ Hành, tôi thấy sương.",
                "duration": 5.0, "voice_duration": 4.5}
        for bad in ([3.0, 1.0], ["x", 2.0], [1.0], "soon", None):
            win = record_window({"trigger": "núi Ngũ Hành",
                                 "window": bad}, shot)
            self.assertIsNotNone(win, bad)
            self.assertGreater(win[0], 0.0)

    def test_no_window_no_trigger_match_returns_none(self):
        shot = {"text": "Ở đó tôi gặp một ông lão",
                "duration": 3.0, "voice_duration": 2.5}
        self.assertIsNone(
            record_window({"trigger": "Vịnh Hạ Long"}, shot))


class PopupPopSegmentsTest(unittest.TestCase):
    def test_segment_shape_and_timing(self):
        records, _ = resolve_shot_popups(
            [{"line_index": 1, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains", "source": "gemini"}],
            _shots(), fetch_fn=lambda q, d, trigger=None, query_variants=None, forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache")
        segs = _popup_pop_segments(
            records, _shots(),
            {"bus_gains": {"foley_gain_db": -12.0}})
        self.assertEqual(len(segs), 1)
        seg = segs[0]
        # at = shot start (3.0) + window start.
        self.assertAlmostEqual(
            seg["at_seconds"], 3.0 + records[0]["window"][0], places=3)
        self.assertEqual(seg["synth_kind"], "pop")
        self.assertEqual(seg["event_type"], "popup_pop")
        self.assertEqual(seg["category"], "foley")
        self.assertEqual(seg["sfx"], "POP")
        self.assertEqual(seg["source"], "reference_popup")
        self.assertEqual(seg["cue_id"], "POPUP_L1")
        self.assertEqual(seg["shot_id"], "SC01_SH02")
        self.assertEqual(seg["scene"], 1)
        self.assertEqual(seg["duration"], 0.25)
        self.assertAlmostEqual(seg["end_seconds"],
                               seg["at_seconds"] + 0.25, places=3)
        self.assertIn("method", seg)
        self.assertIn("anchor_method", seg)

    def test_no_records_no_segments(self):
        self.assertEqual(_popup_pop_segments([], _shots(), {}), [])

    def test_cache_dir_layout(self):
        cache = _reference_cache_dir()
        self.assertEqual(cache.name, "reference_cache")
        self.assertEqual(cache.parent.name, "assets")


class PopSynthRecipeTest(unittest.TestCase):
    def test_pop_spec_renders_audible_wav(self):
        spec = SYNTHESIS_MAP["pop"]
        self.assertEqual(spec["category"], "foley")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "pop.wav"
            _synth_segment(spec, spec["duration_default"], out)
            self.assertTrue(out.exists())
            self.assertGreater(out.stat().st_size, 1000)
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries",
                 "format=duration", "-of", "json", str(out)],
                capture_output=True, text=True, timeout=30)
            dur = float(json.loads(probe.stdout)["format"]["duration"])
            self.assertAlmostEqual(dur, 0.25, places=1)


class TestResolveSpeakerIds(unittest.TestCase):
    """Pop-up defect 1: stage 7a passed speaker NAMES as actor_id;
    the renderer groups by character ID, so the POINT events never
    rendered. The resolver maps names to IDs through the cast."""

    _CAST = [
        {"identity_id": "CHAR_MINH", "id": "minh", "name": "Minh"},
        {"identity_id": "CHAR_LAN", "id": "lan", "name": "Lan"},
        {"id": "narrator_slug", "name": "Người kể"},
    ]

    def test_name_maps_to_identity_id(self):
        shots = [{"speaker": "Minh"}, {"speaker": "Lan"}]
        self.assertEqual(resolve_speaker_ids(shots, self._CAST),
                         {0: "CHAR_MINH", 1: "CHAR_LAN"})

    def test_id_passes_through_unchanged(self):
        # A speaker value that already is a character's resolved id
        # (identity_id, or the slug id when no identity_id exists)
        # passes through; a shadowed slug is not a valid speaker.
        shots = [{"speaker": "CHAR_MINH"},
                 {"speaker": "narrator_slug"}]
        self.assertEqual(resolve_speaker_ids(shots, self._CAST),
                         {0: "CHAR_MINH", 1: "narrator_slug"})

    def test_slug_id_fallback_when_no_identity_id(self):
        shots = [{"speaker": "Người kể"}]
        self.assertEqual(resolve_speaker_ids(shots, self._CAST),
                         {0: "narrator_slug"})

    def test_unknown_and_missing_speakers_skipped(self):
        shots = [{"speaker": "Không ai"}, {"speaker": ""}, {}, {"speaker": None}]
        self.assertEqual(resolve_speaker_ids(shots, self._CAST), {})

    def test_point_event_carries_the_resolved_id(self):
        shots = _shots()
        shots[1]["speaker"] = "Minh"
        ids = resolve_speaker_ids(shots, self._CAST)
        events = popup_point_events(
            [{"shot_index": 1, "trigger": "núi Ngũ Hành",
              "image_path": "/tmp/x.jpg"}],
            shots, ids, {1: 3.0})
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["actor_id"], "CHAR_MINH")


class PopupSpecConsumptionTest(unittest.TestCase):
    def _decision(self):
        return [{"line_index": 1, "trigger": "núi Ngũ Hành",
                 "query": "Marble Mountains Vietnam",
                 "caption": "Ngũ Hành Sơn",
                 "location_id": "LOC_015"}]

    def test_explicit_query_replaces_derived_query(self):
        seen = {}

        def _capture(query, cache_dir, trigger=None,
                     query_variants=None, forbidden=None):
            seen["query"] = query
            return _manifest(query)

        records, dropped = resolve_shot_popups(
            self._decision(), _shots(), fetch_fn=_capture,
            cache_dir="/tmp/popup_cache",
            popup_specs={"SC01_SH02": {
                "query": "Huaguoshan Lianyungang mountain"}})
        self.assertEqual(dropped, [])
        self.assertEqual(seen["query"], "Huaguoshan Lianyungang mountain")
        self.assertEqual(records[0]["query"],
                         "Huaguoshan Lianyungang mountain")

    def test_explicit_duration_overrides_dwell_for_one_card(self):
        records, dropped = resolve_shot_popups(
            self._decision(), _shots(),
            fetch_fn=lambda q, d, trigger=None, query_variants=None,
            forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache",
            popup_specs={"SC01_SH02": {"duration_s": 2.0}})
        self.assertEqual(dropped, [])
        window = records[0]["window"]
        self.assertAlmostEqual(window[1] - window[0], 2.0, places=2)
        self.assertEqual(records[0]["duration_source"], "script")

    def test_explicit_caption_overrides_and_flags(self):
        records, _ = resolve_shot_popups(
            self._decision(), _shots(),
            fetch_fn=lambda q, d, trigger=None, query_variants=None,
            forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache",
            popup_specs={"SC01_SH02": {
                "caption": "Hoa Quả Sơn, Liên Vân Cảng"}})
        self.assertEqual(records[0]["caption"],
                         "Hoa Quả Sơn, Liên Vân Cảng")
        self.assertTrue(records[0]["caption_explicit"])

    def test_no_popup_drops_without_fetch(self):
        calls = []

        def _capture(query, cache_dir, trigger=None,
                     query_variants=None, forbidden=None):
            calls.append(query)
            return _manifest(query)

        _, dropped = resolve_shot_popups(
            self._decision(), _shots(), fetch_fn=_capture,
            cache_dir="/tmp/popup_cache",
            popup_specs={"SC01_SH02": {"no_popup": True}})
        self.assertEqual(calls, [])
        self.assertEqual([d["reason"] for d in dropped],
                         ["shot_no_popup"])

    def test_reference_only_drops_without_fetch(self):
        _, dropped = resolve_shot_popups(
            self._decision(), _shots(),
            fetch_fn=lambda q, d, trigger=None, query_variants=None,
            forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache",
            popup_specs={"SC01_SH02": {"reference_only": True}})
        self.assertEqual([d["reason"] for d in dropped],
                         ["reference_only"])

    def test_forbidden_bullets_threaded_to_fetch(self):
        seen = {}

        def _capture(query, cache_dir, trigger=None,
                     query_variants=None, forbidden=None):
            seen["forbidden"] = forbidden
            return _manifest(query)

        locations = [{"id": "LOC_015", "name": "Ngũ Hành Sơn",
                      "forbidden": [
                          "Do not use images of Marble Mountains in Da Nang."]}]
        resolve_shot_popups(
            self._decision(), _shots(), fetch_fn=_capture,
            cache_dir="/tmp/popup_cache", locations=locations)
        self.assertEqual(seen["forbidden"], [
            "Do not use images of Marble Mountains in Da Nang."])

    def test_spec_for_unmapped_shot_is_inert(self):
        records, dropped = resolve_shot_popups(
            self._decision(), _shots(),
            fetch_fn=lambda q, d, trigger=None, query_variants=None,
            forbidden=None: _manifest(q),
            cache_dir="/tmp/popup_cache",
            popup_specs={"SC99_SH99": {"no_popup": True}})
        self.assertEqual(dropped, [])
        self.assertEqual(len(records), 1)


class ComplexityDwellTest(unittest.TestCase):
    """The fetched image's measured complexity sets the dwell
    (second pass in resolve_shot_popups); an unmeasurable image
    keeps the default 3.0 s window."""

    def _shots(self):
        return [{"line_index": 1,
                 "text": "núi Ngũ Hành hiện ra trước mắt",
                 "duration": 8.0, "voice_duration": 6.0,
                 "start_sec": 0.0, "speaker": "CHAR_A",
                 "scene_number": 1,
                 "directive_shot_id": "SC01_SH01"}]

    def _resolve(self, tmp, filename):
        manifest = dict(_manifest(), file=filename)
        records, dropped = resolve_shot_popups(
            [{"line_index": 1, "trigger": "núi Ngũ Hành",
              "query": "Marble Mountains Da Nang",
              "source": "gemini"}],
            self._shots(),
            fetch_fn=lambda q, d, trigger=None, query_variants=None,
            forbidden=None: manifest,
            cache_dir=tmp)
        self.assertEqual(dropped, [])
        self.assertEqual(len(records), 1)
        return records[0]

    def test_flat_image_earns_floor(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            Image.new("RGB", (200, 150),
                      (120, 160, 200)).save(Path(tmp) / "flat.png")
            rec = self._resolve(tmp, "flat.png")
        self.assertEqual(rec["window"], [0.0, 2.0])
        self.assertEqual(rec["complexity"], 0.0)

    def test_noise_image_earns_near_cap(self):
        import random
        from PIL import Image
        rng = random.Random(7)
        img = Image.new("L", (200, 150))
        img.putdata([rng.randint(0, 255) for _ in range(200 * 150)])
        with tempfile.TemporaryDirectory() as tmp:
            img.save(Path(tmp) / "noise.png")
            rec = self._resolve(tmp, "noise.png")
        self.assertGreater(rec["complexity"], 0.8)
        self.assertAlmostEqual(rec["window"][0], 0.0, places=3)
        self.assertGreater(rec["window"][1], 3.6)
        self.assertLessEqual(rec["window"][1], 4.0)

    def test_missing_image_keeps_default_dwell(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec = self._resolve(tmp, "absent.jpg")
        self.assertEqual(rec["window"], [0.0, 3.0])
        self.assertNotIn("complexity", rec)

    def test_script_duration_still_wins_over_complexity(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            Image.new("RGB", (200, 150),
                      (120, 160, 200)).save(Path(tmp) / "flat.png")
            manifest = dict(_manifest(), file="flat.png")
            records, dropped = resolve_shot_popups(
                [{"line_index": 1, "trigger": "núi Ngũ Hành",
                  "query": "Marble Mountains Da Nang",
                  "source": "gemini"}],
                self._shots(),
                fetch_fn=lambda q, d, trigger=None,
                query_variants=None, forbidden=None: manifest,
                cache_dir=tmp,
                popup_specs={"SC01_SH01": {"duration_s": 2.5}})
        self.assertEqual(dropped, [])
        self.assertEqual(records[0]["window"], [0.0, 2.5])
        self.assertEqual(records[0]["duration_source"], "script")


if __name__ == "__main__":
    unittest.main()
