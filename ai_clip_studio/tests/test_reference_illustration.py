"""Tests: the deterministic place pass, the crawl-only pop-up
contract, and the reference_illustration module itself.

Crawl-only rule (2026-11-17): EVERY place -- real and fictional
alike -- is crawled through the strict relevance gate (film
stills/photos for fictional places, via query variants); the
pop-up flow never illustrates. A place whose crawl finds
nothing drops honestly with ``crawl_no_image``.
``reference_illustration`` stays in the tree as a general
capability and its module tests stay; nothing in the pop-up
flow may call it.
"""
import hashlib
import tempfile
import unittest
from pathlib import Path

from ai_clip_studio.reference_illustration import (
    is_fictional_location, illustrate_location)
from ai_clip_studio.reference_popups import (
    deterministic_place_decisions, resolve_shot_popups)


def _manifest(cache, name="photo.jpg"):
    path = Path(cache) / name
    path.write_bytes(b"fake-image-bytes")
    return {"file": name, "provider": "commons", "license": "CC BY",
            "author": "A", "page_url": "https://x.example/p",
            "title": "T", "width": 800, "height": 600,
            "sha256": hashlib.sha256(b"fake-image-bytes").hexdigest()}


def _shots():
    return [
        {"line_index": 1, "text": "Ta sinh ra ở Hoa Quả Sơn.",
         "duration": 4.0, "voice_duration": 3.6},
        {"line_index": 2, "text": "Rồi ta đến Munich học vẽ.",
         "duration": 4.0, "voice_duration": 3.6},
        {"line_index": 3, "text": "Chẳng nhắc địa danh nào.",
         "duration": 4.0, "voice_duration": 3.6},
    ]


def _locations():
    return [
        {"id": "LOC_001", "name": "Hoa Quả Sơn",
         "period": "Mythological era", "type": "Mountain forest",
         "fields": {"NAME": "Hoa Quả Sơn", "YEAR": "Mythological era",
                    "TYPE": "Mountain forest",
                    "ENVIRONMENT": "Immortal stone, fruit trees"}},
        {"id": "LOC_002", "name": "Munich", "period": "1914",
         "type": "City",
         "fields": {"NAME": "Munich", "YEAR": "1914", "TYPE": "City",
                    "COUNTRY": "Germany"}},
    ]


class FictionalDetectionTest(unittest.TestCase):
    def test_mythological_period_is_fictional(self):
        self.assertTrue(is_fictional_location(
            {"period": "Mythological era", "type": "Mountain"}))

    def test_year_field_marks_fictional(self):
        self.assertTrue(is_fictional_location(
            {"fields": {"YEAR": "Mythological era"}}))

    def test_vietnamese_marker_is_fictional(self):
        self.assertTrue(is_fictional_location(
            {"type": "Núi thần thoại"}))

    def test_real_1914_location_is_not_fictional(self):
        self.assertFalse(is_fictional_location(_locations()[1]))

    def test_legendary_alone_is_not_fictional(self):
        self.assertFalse(is_fictional_location(
            {"type": "Legendary battlefield", "period": "1914"}))

    def test_empty_and_none_are_not_fictional(self):
        self.assertFalse(is_fictional_location({}))
        self.assertFalse(is_fictional_location(None))


class DeterministicPassTest(unittest.TestCase):
    def test_names_in_lines_get_decisions(self):
        decisions = deterministic_place_decisions(
            _locations(), _shots())
        by_line = {d["line_index"]: d for d in decisions}
        self.assertEqual(set(by_line), {1, 2})
        self.assertEqual(by_line[1]["trigger"], "Hoa Quả Sơn")
        self.assertEqual(by_line[1]["location_id"], "LOC_001")
        # Crawl-only: no fictional marking is emitted or
        # consulted by the pop-up flow.
        self.assertNotIn("fictional", by_line[1])
        self.assertNotIn("fictional", by_line[2])
        self.assertEqual(by_line[1]["source"], "deterministic")

    def test_query_carries_type(self):
        decisions = deterministic_place_decisions(
            _locations(), _shots())
        self.assertEqual(decisions[0]["query"],
                         "Hoa Quả Sơn Mountain forest")

    def test_existing_decision_dedupes(self):
        existing = [{"line_index": 1, "trigger": "Hoa Quả Sơn"}]
        decisions = deterministic_place_decisions(
            _locations(), _shots(), existing)
        self.assertEqual([d["line_index"] for d in decisions], [2])

    def test_short_names_skipped(self):
        decisions = deterministic_place_decisions(
            [{"id": "X", "name": "A", "period": "1914"}],
            [{"line_index": 1, "text": "a", "duration": 1.0}])
        self.assertEqual(decisions, [])

    def test_alias_form_matches_spoken_variant(self):
        locations = [{"id": "LOC_001", "name": "Ngũ Hành Sơn",
                      "period": "Mythological era",
                      "type": "Mountain foot",
                      "aliases": ["núi Ngũ Hành"]}]
        shots = [{"line_index": 49,
                  "text": "Như Lai lật tay, núi Ngũ Hành đè xuống.",
                  "duration": 4.0, "voice_duration": 3.6}]
        decisions = deterministic_place_decisions(locations, shots)
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions[0]["trigger"], "núi Ngũ Hành")
        self.assertEqual(decisions[0]["caption"], "Ngũ Hành Sơn")
        self.assertEqual(decisions[0]["query"],
                         "Ngũ Hành Sơn Mountain foot")
        self.assertNotIn("fictional", decisions[0])

    def test_name_preferred_over_alias_same_line(self):
        locations = [{"id": "LOC_001", "name": "Ngũ Hành Sơn",
                      "period": "Mythological era",
                      "aliases": ["núi Ngũ Hành"]}]
        shots = [{"line_index": 1,
                  "text": "Ngũ Hành Sơn, hay núi Ngũ Hành, đè xuống.",
                  "duration": 4.0, "voice_duration": 3.6}]
        decisions = deterministic_place_decisions(locations, shots)
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions[0]["trigger"], "Ngũ Hành Sơn")


class ResolveCrawlOnlyTest(unittest.TestCase):
    def test_fictional_place_is_crawled_never_illustrated(self):
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            def fetch_fn(query, cache_dir, trigger=None,
                         query_variants=None):
                calls.append((query, trigger,
                              list(query_variants or [])))
                return _manifest(cache_dir)

            decisions = deterministic_place_decisions(
                _locations(), _shots())
            records, dropped = resolve_shot_popups(
                decisions, _shots(), fetch_fn=fetch_fn, cache_dir=tmp,
                locations=_locations())
            # BOTH decisions go through the crawl -- the
            # mythological place exactly like the real one --
            # and both records carry crawl provenance.
            self.assertEqual(
                [c[0] for c in calls],
                ["Hoa Quả Sơn Mountain forest", "Munich City"])
            self.assertEqual(len(records), 2)
            self.assertTrue(all(r["provider"] == "commons"
                                for r in records))
            self.assertEqual(dropped, [])
            # The fictional place's crawl carries film/still
            # variants so a film still can be found.
            variants = calls[0][2]
            self.assertIn("Hoa Quả Sơn", variants)
            self.assertIn("Hoa Quả Sơn film still", variants)
            self.assertIn("Hoa Quả Sơn movie scene", variants)

    def test_crawl_failure_drops_all_kinds_honestly(self):
        with tempfile.TemporaryDirectory() as tmp:
            decisions = deterministic_place_decisions(
                _locations(), _shots())
            _, dropped = resolve_shot_popups(
                decisions, _shots(),
                fetch_fn=lambda q, c, trigger=None,
                query_variants=None: None,
                cache_dir=tmp, locations=_locations())
        reasons = {d["reason"] for d in dropped}
        self.assertEqual(reasons, {"crawl_no_image"})
        self.assertEqual(len(dropped), 2)

    def test_fictional_flag_is_ignored_metadata(self):
        # A stale fictional flag on a decision (e.g. from an
        # older enrichment) changes nothing: the decision is
        # crawled like any other, with or without a registry
        # match.
        shots = _shots() + [
            {"line_index": 4, "text": "Ta lạc vào Xứ Mộng Mơ.",
             "duration": 4.0, "voice_duration": 3.6}]
        with tempfile.TemporaryDirectory() as tmp:
            decisions = [{"line_index": 4, "trigger": "Xứ Mộng Mơ",
                          "query": "Xứ Mộng Mơ", "fictional": True}]
            records, dropped = resolve_shot_popups(
                decisions, shots,
                fetch_fn=lambda q, c, trigger=None,
                query_variants=None: _manifest(c),
                cache_dir=tmp, locations=_locations())
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["provider"], "commons")
        self.assertEqual(dropped, [])

    def test_fetch_failure_drops_never_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            def boom(query, cache_dir, trigger=None,
                     query_variants=None):
                raise RuntimeError("network down")

            decisions = deterministic_place_decisions(
                _locations(), _shots())
            _, dropped = resolve_shot_popups(
                decisions, _shots(), fetch_fn=boom,
                cache_dir=tmp, locations=_locations())
        reasons = {d["reason"] for d in dropped}
        self.assertEqual(reasons, {"crawl_no_image"})

    def test_no_locations_keeps_historical_crawl_behaviour(self):
        with tempfile.TemporaryDirectory() as tmp:
            decisions = [{"line_index": 1, "trigger": "Hoa Quả Sơn",
                          "query": "Hoa Quả Sơn"}]
            records, dropped = resolve_shot_popups(
                decisions, _shots(),
                fetch_fn=lambda q, c, trigger=None,
                query_variants=None: _manifest(c),
                cache_dir=tmp)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["provider"], "commons")
        self.assertEqual(dropped, [])


class IllustrateLocationTest(unittest.TestCase):
    def test_renders_real_png_with_provenance(self):
        location = {"id": "LOC_002", "name": "Hoa Quả Sơn",
                    "period": "Mythological era",
                    "type": "Mountain forest",
                    "features": ["Immortal stone", "fruit trees",
                                 "distant sea"],
                    "lighting": "morning sun", "weather": "clear",
                    "fields": {"TIME_OF_DAY": "morning"}}
        with tempfile.TemporaryDirectory() as tmp:
            manifest = illustrate_location(location, tmp)
            self.assertIsNotNone(manifest)
            self.assertEqual(manifest["provider"], "illustrated")
            self.assertEqual(manifest["title"], "Hoa Quả Sơn")
            path = Path(tmp) / manifest["file"]
            self.assertTrue(path.exists())
            blob = path.read_bytes()
            self.assertTrue(blob.startswith(b"\x89PNG"))
            self.assertEqual(manifest["sha256"],
                             hashlib.sha256(blob).hexdigest())
            from PIL import Image
            with Image.open(path) as img:
                self.assertEqual(img.size, (1240, 760))
            # Second call reuses the cached file.
            again = illustrate_location(location, tmp)
            self.assertEqual(again["sha256"], manifest["sha256"])
            self.assertEqual(again["file"], manifest["file"])

    def test_map_location_returns_none(self):
        location = {"id": "LOC_MAP", "name": "Bản đồ",
                    "period": "1914", "type": "Map of Europe"}
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(illustrate_location(location, tmp))


if __name__ == "__main__":
    unittest.main()
