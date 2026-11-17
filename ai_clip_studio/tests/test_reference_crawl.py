"""Reference crawl: licensed-first image fetch for pop-up visuals.

Network is stubbed: the suite must never depend on live providers.
The live smoke probe lives in acceptance_loop/crawl_probes/.
"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ai_clip_studio import reference_crawl


def _make_image(path, width=900, height=600):
    from PIL import Image
    img = Image.new("RGB", (width, height), (200, 180, 140))
    img.save(path, format="JPEG")


class TestCandidateParsing(unittest.TestCase):
    def test_commons_payload(self):
        payload = {"query": {"pages": {"1": {
            "title": "File:Arena.jpg",
            "imageinfo": [{
                "url": "https://up.wikimedia.org/a.jpg",
                "descriptionurl": (
                    "https://commons.wikimedia.org/wiki/File:Arena.jpg"),
                "width": 1200, "height": 800,
                "extmetadata": {
                    "LicenseShortName": {"value": "CC BY-SA 4.0"},
                    "Artist": {"value": "Someone"}}}]}}}}
        cands = reference_crawl._candidates_commons(payload)
        self.assertEqual(len(cands), 1)
        self.assertEqual(cands[0]["provider"], "commons")
        self.assertEqual(cands[0]["license"], "CC BY-SA 4.0")
        self.assertEqual(cands[0]["author"], "Someone")
        self.assertEqual(cands[0]["width"], 1200)

    def test_commons_prefers_thumbnail_and_strips_author_html(self):
        payload = {"query": {"pages": {"1": {
            "title": "File:Arena.jpg",
            "imageinfo": [{
                "url": "https://up.wikimedia.org/a.jpg",
                "thumburl": "https://up.wikimedia.org/thumb/a-1600.jpg",
                "thumbwidth": 1600, "thumbheight": 1067,
                "width": 5698, "height": 3983,
                "descriptionurl": "https://commons.wikimedia.org/wiki/File:Arena.jpg",
                "extmetadata": {
                    "LicenseShortName": {"value": "CC BY-SA 4.0"},
                    "Artist": {"value": (
                        '<a href="//commons.wikimedia.org/wiki/User:X"'
                        ">X</a>")}}}]}}}}
        cands = reference_crawl._candidates_commons(payload)
        self.assertEqual(cands[0]["image_url"],
                         "https://up.wikimedia.org/thumb/a-1600.jpg")
        self.assertEqual(cands[0]["width"], 1600)
        self.assertEqual(cands[0]["author"], "X")

    def test_openverse_payload(self):
        payload = {"results": [{
            "title": "Arena", "url": "https://live.staticflickr.com/a.jpg",
            "foreign_landing_url": "https://flickr.com/photos/x/1",
            "width": 1024, "height": 768,
            "license": "by", "creator": "Photog"}]}
        cands = reference_crawl._candidates_openverse(payload)
        self.assertEqual(len(cands), 1)
        self.assertEqual(cands[0]["provider"], "openverse")
        self.assertEqual(cands[0]["license"], "by")
        self.assertEqual(cands[0]["page_url"],
                         "https://flickr.com/photos/x/1")


class TestFetchReference(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name) / "cache"
        self.downloads = []

    def tearDown(self):
        self.tmp.cleanup()

    def _fake_download(self, url, dest, timeout):
        self.downloads.append(url)
        _make_image(dest)
        return True

    def _candidates(self, **overrides):
        base = {"provider": "commons", "title": "Arena",
                "image_url": "https://example.org/a.jpg",
                "page_url": "https://example.org/page",
                "width": 1200, "height": 800,
                "license": "CC BY-SA 4.0", "author": "Someone"}
        base.update(overrides)
        return [base]

    def test_photo_preferred_over_map(self):
        # Job req_e8bfb7fea8e7: the district administration map
        # won for Ngũ Hành Sơn because it came first. Both
        # candidates pass the gate; the photo must win.
        def searcher(q, limit, timeout):
            return [
                {"provider": "commons",
                 "title": "Administration map of Ngu Hanh Son District",
                 "image_url": "https://example.org/map.jpg",
                 "page_url": "https://example.org/p1",
                 "width": 1200, "height": 800,
                 "license": "CC BY-SA 4.0", "author": "Someone"},
                {"provider": "commons",
                 "title": "Ngu Hanh Son mountains view",
                 "image_url": "https://example.org/photo.jpg",
                 "page_url": "https://example.org/p2",
                 "width": 1200, "height": 800,
                 "license": "CC BY-SA 4.0", "author": "Someone"},
            ]
        with mock.patch.dict(reference_crawl._SEARCHERS,
                             {"commons": searcher}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            rec = reference_crawl.fetch_reference(
                "Ngũ Hành Sơn Mountain", self.cache,
                trigger="núi Ngũ Hành", providers=("commons",))
        self.assertIsNotNone(rec)
        self.assertEqual(rec["title"], "Ngu Hanh Son mountains view")
        self.assertEqual(self.downloads,
                         ["https://example.org/photo.jpg"])

    def test_map_used_when_only_candidate(self):
        # Deprioritized, never rejected: a map of the named
        # place is still a relevant card when nothing else
        # passes.
        def searcher(q, limit, timeout):
            return [{"provider": "commons",
                     "title": "Administration map of Ngu Hanh Son District",
                     "image_url": "https://example.org/map.jpg",
                     "page_url": "https://example.org/p1",
                     "width": 1200, "height": 800,
                     "license": "CC BY-SA 4.0", "author": "Someone"}]
        with mock.patch.dict(reference_crawl._SEARCHERS,
                             {"commons": searcher}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            rec = reference_crawl.fetch_reference(
                "Ngũ Hành Sơn Mountain", self.cache,
                trigger="núi Ngũ Hành", providers=("commons",))
        self.assertIsNotNone(rec)
        self.assertIn("map", rec["title"].lower())

    def test_looks_like_map(self):
        self.assertTrue(reference_crawl._looks_like_map(
            "Administration map of Ngu Hanh Son District"))
        self.assertTrue(reference_crawl._looks_like_map(
            "Bản đồ hành chính Quận Ngũ Hành Sơn"))
        self.assertTrue(reference_crawl._looks_like_map(
            "Mountain diagram"))
        self.assertFalse(reference_crawl._looks_like_map(
            "Ngu Hanh Son mountains view"))
        self.assertFalse(reference_crawl._looks_like_map(
            "Maple tree in autumn"))

    def test_fetch_writes_manifest_with_rights_fields(self):
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: self._candidates()}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            rec = reference_crawl.fetch_reference(
                "greek arena", self.cache, providers=("commons",))
        self.assertIsNotNone(rec)
        self.assertEqual(rec["license"], "CC BY-SA 4.0")
        self.assertEqual(rec["provider"], "commons")
        self.assertTrue((self.cache / rec["file"]).exists())
        self.assertEqual(len(rec["sha256"]), 64)
        manifest = json.loads(
            (self.cache / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest), 1)

    def test_cache_hit_skips_download(self):
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: self._candidates()}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            first = reference_crawl.fetch_reference(
                "greek arena", self.cache, providers=("commons",))
            second = reference_crawl.fetch_reference(
                "  Greek   Arena ", self.cache, providers=("commons",))
        self.assertEqual(first, second)
        self.assertEqual(len(self.downloads), 1)

    def test_undersized_candidate_skipped(self):
        cands = self._candidates(width=400) + self._candidates(
            image_url="https://example.org/big.jpg")
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: cands}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            rec = reference_crawl.fetch_reference(
                "greek arena", self.cache, providers=("commons",))
        self.assertIsNotNone(rec)
        self.assertEqual(self.downloads, ["https://example.org/big.jpg"])

    def test_provider_failure_falls_through_to_none(self):
        def boom(q, limit, timeout):
            raise RuntimeError("network down")
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": boom, "openverse": boom}):
            rec = reference_crawl.fetch_reference(
                "greek arena", self.cache)
        self.assertIsNone(rec)

    def test_failed_download_returns_none(self):
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: self._candidates()}), \
                mock.patch.object(reference_crawl, "_download",
                                  lambda u, d, t: False):
            rec = reference_crawl.fetch_reference(
                "greek arena", self.cache, providers=("commons",))
        self.assertIsNone(rec)


class TestRelevanceGate(unittest.TestCase):
    """Pop-up defect 2: the first Commons result was taken with no
    relevance check, so "Hoa Quả Sơn" got a map of South America.
    The gate compares candidate titles against the query AND the
    spoken trigger; nothing passing means no card, never a
    substitute image."""

    def test_title_gate_rejects_unrelated_map(self):
        self.assertFalse(reference_crawl.title_is_relevant(
            "1795 D'Anville Wall Map of South America",
            "Flower Fruit Mountain legend", "Hoa Quả Sơn"))

    def test_title_gate_accepts_trigger_match(self):
        # The English query shares nothing with this title; the
        # spoken trigger ("núi Ngũ Hành" -> ngu/hanh) is the
        # evidence that the Ngu Hanh Son district map is relevant.
        self.assertTrue(reference_crawl.title_is_relevant(
            "Administration map of Ngu Hanh Son District, "
            "Danang City.jpg",
            "Marble Mountains Vietnam", "núi Ngũ Hành"))

    def test_title_gate_accepts_query_match(self):
        self.assertTrue(reference_crawl.title_is_relevant(
            "File:Marble Mountains, Da Nang.jpg",
            "Marble Mountains Vietnam", "núi Ngũ Hành"))

    def test_title_gate_stopword_overlap_only_rejects(self):
        self.assertFalse(reference_crawl.title_is_relevant(
            "Map of the world",
            "Flower Fruit Mountain legend", "Hoa Quả Sơn"))

    def test_title_gate_ignores_file_prefix_and_extension(self):
        self.assertFalse(reference_crawl.title_is_relevant(
            "File:South America.jpg",
            "Flower Fruit Mountain legend", "Hoa Quả Sơn"))
        self.assertTrue(reference_crawl.title_is_relevant(
            "File:Flower Fruit Mountain.jpg",
            "Flower Fruit Mountain legend", "Hoa Quả Sơn"))

    def test_single_generic_token_does_not_pass(self):
        # Regression (job req_9e34a777e4a2): a "North American
        # Indians ... eight years of travel" illustration passed
        # for "Five hundred years stone mountain" on the lone
        # generic token "years" -- a wrong photo in shot 0. One
        # shared token is evidence only when it is the whole
        # query or the whole trigger.
        self.assertFalse(reference_crawl.title_is_relevant(
            "Illustrations of the manners, customs, and condition "
            "of the North American Indians - with letters and "
            "notes written during eight years of travel",
            "Five hundred years stone mountain", "Năm trăm năm"))

    def test_single_token_name_passes_on_its_token(self):
        self.assertTrue(reference_crawl.title_is_relevant(
            "Munich city view", "Munich", "Munich"))

    def test_folded_collision_rejected(self):
        # Regression (job req_e8bfb7fea8e7): "Hoa khổ qua"
        # (bitter-melon flowers) passed for "Hoa Quả Sơn"
        # because "quả" folds to "qua", sharing "hoa"+"qua"
        # with the trigger. A diacritic title distinguishes
        # those words; two short folded tokens are not
        # evidence about it.
        self.assertFalse(reference_crawl.title_is_relevant(
            "Hoa khổ qua",
            "Hoa Quả Sơn Mountain forest", "Hoa Quả Sơn"))

    def test_diacritic_title_long_folded_match_passes(self):
        # "café" is the same word as "cafe": a folded match
        # with a 4+ letter shared token survives even when the
        # title carries diacritics.
        self.assertTrue(reference_crawl.title_is_relevant(
            "Café de Paris",
            "Paris cafe terrace", "quán cà phê Paris"))

    def test_mixed_orthography_three_folded_tokens_pass(self):
        # The place name itself unaccented, a trailing word
        # accented: three shared folded tokens are strong
        # enough evidence despite the diacritics.
        self.assertTrue(reference_crawl.title_is_relevant(
            "Hoa Qua Son, Quảng Nam",
            "Hoa Quả Sơn Mountain forest", "Hoa Quả Sơn"))

    def test_exact_match_saves_d_initial_names(self):
        # Folding drops "đ" (not an ASCII letter), so "Đà Lạt"
        # folds to the lone token "lat"; the exact-orthography
        # comparison still sees the full two-word name.
        self.assertTrue(reference_crawl.title_is_relevant(
            "Đà Lạt", "Đà Lạt city", "Đà Lạt"))


class TestGatedFetch(TestFetchReference):
    def _bad_good(self):
        bad = self._candidates(
            title="1795 D'Anville Wall Map of South America",
            image_url="https://example.org/bad.jpg")
        good = self._candidates(
            title="Marble Mountains Da Nang",
            image_url="https://example.org/good.jpg")
        return bad + good

    def test_gated_fetch_skips_irrelevant_candidate(self):
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: self._bad_good()}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            rec = reference_crawl.fetch_reference(
                "Marble Mountains Vietnam", self.cache,
                providers=("commons",), trigger="núi Ngũ Hành")
        self.assertIsNotNone(rec)
        self.assertEqual(rec["title"], "Marble Mountains Da Nang")
        self.assertEqual(self.downloads, ["https://example.org/good.jpg"])

    def test_gated_fetch_all_irrelevant_returns_none(self):
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: self._candidates(
                    title="South America wall map",
                    image_url="https://example.org/bad.jpg")}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            rec = reference_crawl.fetch_reference(
                "Flower Fruit Mountain legend", self.cache,
                providers=("commons",), trigger="Hoa Quả Sơn")
        self.assertIsNone(rec)
        self.assertEqual(self.downloads, [])

    def test_gated_cache_hit_with_irrelevant_title_purges(self):
        # First fetch (ungated, pre-gate behavior) caches the bad
        # image; the gated re-fetch must purge it and take the
        # relevant candidate instead of reusing the stale record.
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: self._candidates(
                    title="South America wall map",
                    image_url="https://example.org/bad.jpg")}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            first = reference_crawl.fetch_reference(
                "Flower Fruit Mountain legend", self.cache,
                providers=("commons",))
        self.assertEqual(first["title"], "South America wall map")
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: self._candidates(
                    title="Flower Fruit Mountain",
                    image_url="https://example.org/good.jpg")}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            second = reference_crawl.fetch_reference(
                "Flower Fruit Mountain legend", self.cache,
                providers=("commons",), trigger="Hoa Quả Sơn")
        self.assertEqual(second["title"], "Flower Fruit Mountain")
        self.assertEqual(len(self.downloads), 2)
        manifest = json.loads(
            (self.cache / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest), 1)
        self.assertEqual(list(manifest.values())[0]["title"],
                         "Flower Fruit Mountain")

    def test_gated_cache_hit_with_relevant_title_reused(self):
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: self._candidates(
                    title="Marble Mountains Da Nang")}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            first = reference_crawl.fetch_reference(
                "Marble Mountains Vietnam", self.cache,
                providers=("commons",), trigger="núi Ngũ Hành")
            second = reference_crawl.fetch_reference(
                "Marble Mountains Vietnam", self.cache,
                providers=("commons",), trigger="núi Ngũ Hành")
        self.assertEqual(first, second)
        self.assertEqual(len(self.downloads), 1)

    def test_ungated_fetch_keeps_legacy_first_match(self):
        with mock.patch.dict(reference_crawl._SEARCHERS, {
                "commons": lambda q, limit, timeout: self._bad_good()}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            rec = reference_crawl.fetch_reference(
                "Marble Mountains Vietnam", self.cache,
                providers=("commons",))
        self.assertIsNotNone(rec)
        self.assertEqual(self.downloads, ["https://example.org/bad.jpg"])


class TestQueryVariants(TestFetchReference):
    """Crawl-only: variants broaden the search pool, never the
    gate. Every attempt is gated on the PRIMARY query + trigger."""

    def test_variant_tried_after_primary_yields_nothing(self):
        seen = []

        def searcher(q, limit, timeout):
            seen.append(q)
            if q == "Hoa Quả Sơn Mountain forest":
                return []
            return self._candidates(
                title="Hoa Qua Son Mountain",
                image_url="https://example.org/variant.jpg")

        with mock.patch.dict(reference_crawl._SEARCHERS,
                             {"commons": searcher}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            rec = reference_crawl.fetch_reference(
                "Hoa Quả Sơn Mountain forest", self.cache,
                providers=("commons",), trigger="Hoa Quả Sơn",
                query_variants=["Hoa Quả Sơn",
                                "Hoa Quả Sơn film still"])
        self.assertIsNotNone(rec)
        self.assertEqual(rec["query"], "Hoa Quả Sơn")
        self.assertEqual(self.downloads,
                         ["https://example.org/variant.jpg"])
        self.assertEqual(
            seen, ["Hoa Quả Sơn Mountain forest", "Hoa Quả Sơn"])

    def test_variant_suffix_alone_never_passes_the_gate(self):
        # The candidate's title matches ONLY the variant's
        # generic suffix ("film still") -- zero evidence about
        # the named place. The gate uses the primary query +
        # trigger, so it must reject, on every attempt.
        def searcher(q, limit, timeout):
            return self._candidates(
                title="Film still from an old movie",
                image_url="https://example.org/suffix.jpg")

        with mock.patch.dict(reference_crawl._SEARCHERS,
                             {"commons": searcher}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            rec = reference_crawl.fetch_reference(
                "Hoa Quả Sơn Mountain forest", self.cache,
                providers=("commons",), trigger="Hoa Quả Sơn",
                query_variants=["Hoa Quả Sơn film still",
                                "Hoa Quả Sơn movie scene"])
        self.assertIsNone(rec)
        self.assertEqual(self.downloads, [])

    def test_duplicate_variant_searched_once(self):
        seen = []

        def searcher(q, limit, timeout):
            seen.append(q)
            return []

        with mock.patch.dict(reference_crawl._SEARCHERS,
                             {"commons": searcher}):
            rec = reference_crawl.fetch_reference(
                "Munich City", self.cache, providers=("commons",),
                trigger="Munich",
                query_variants=["  munich   city ", "Munich",
                                "Munich film still"])
        self.assertIsNone(rec)
        self.assertEqual(seen, ["Munich City", "Munich",
                                "Munich film still"])

    def test_variant_cache_hit_reused_without_download(self):
        def searcher(q, limit, timeout):
            if "film still" in q:
                return self._candidates(
                    title="Munich film still downtown",
                    image_url="https://example.org/m.jpg")
            return []

        with mock.patch.dict(reference_crawl._SEARCHERS,
                             {"commons": searcher}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            first = reference_crawl.fetch_reference(
                "Munich City", self.cache, providers=("commons",),
                trigger="Munich",
                query_variants=["Munich film still"])
            second = reference_crawl.fetch_reference(
                "Munich City", self.cache, providers=("commons",),
                trigger="Munich",
                query_variants=["Munich film still"])
        self.assertIsNotNone(first)
        self.assertEqual(first, second)
        self.assertEqual(len(self.downloads), 1)


class TestPolicyGates(TestFetchReference):
    """Standing policy: commercial-use license allowlist + quality
    floor, enforced on candidates AND cached records, gated or
    legacy -- rights are never optional."""

    def _fetch(self, searcher, trigger="núi Ngũ Hành"):
        with mock.patch.dict(reference_crawl._SEARCHERS,
                             {"commons": searcher}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            return reference_crawl.fetch_reference(
                "Ngũ Hành Sơn Mountain", self.cache,
                providers=("commons",), trigger=trigger)

    def test_noncommercial_candidate_skipped(self):
        def searcher(q, limit, timeout):
            return (self._candidates(
                title="Ngu Hanh Son mountains",
                image_url="https://example.org/nc.jpg",
                license="CC BY-NC-SA 4.0") + self._candidates(
                title="Ngu Hanh Son mountains view",
                image_url="https://example.org/good.jpg"))
        rec = self._fetch(searcher)
        self.assertIsNotNone(rec)
        self.assertEqual(self.downloads, ["https://example.org/good.jpg"])

    def test_all_noncommercial_returns_none(self):
        def searcher(q, limit, timeout):
            return self._candidates(
                title="Ngu Hanh Son mountains",
                image_url="https://example.org/nc.jpg",
                license="CC BY-NC 4.0")
        self.assertIsNone(self._fetch(searcher))
        self.assertEqual(self.downloads, [])

    def test_unknown_license_skipped(self):
        def searcher(q, limit, timeout):
            return self._candidates(
                title="Ngu Hanh Son mountains",
                image_url="https://example.org/x.jpg",
                license="unknown")
        self.assertIsNone(self._fetch(searcher))

    def test_license_gate_applies_without_trigger(self):
        # The ungated legacy path keeps first-match ORDER, but
        # rights still apply: an NC-only pool yields nothing.
        def searcher(q, limit, timeout):
            return self._candidates(
                title="Ngu Hanh Son mountains",
                image_url="https://example.org/nc.jpg",
                license="CC BY-NC-SA 4.0")
        self.assertIsNone(self._fetch(searcher, trigger=None))

    def test_short_height_candidate_skipped(self):
        def searcher(q, limit, timeout):
            return (self._candidates(
                title="Ngu Hanh Son panorama",
                image_url="https://example.org/pano.jpg",
                width=1600, height=200) + self._candidates(
                title="Ngu Hanh Son mountains view",
                image_url="https://example.org/good.jpg"))
        rec = self._fetch(searcher)
        self.assertIsNotNone(rec)
        self.assertEqual(self.downloads, ["https://example.org/good.jpg"])

    def test_cached_noncommercial_record_purged(self):
        # Seed the cache through the legacy path with an NC
        # record by writing the manifest + file directly (the
        # fetcher itself would never store one now).
        self.cache.mkdir(parents=True, exist_ok=True)
        key = reference_crawl._query_key("Ngũ Hành Sơn Mountain")
        filename = "ref_{}.jpg".format(key)
        _make_image(self.cache / filename)
        (self.cache / "manifest.json").write_text(json.dumps({
            key: {"query": "Ngũ Hành Sơn Mountain", "file": filename,
                  "provider": "commons",
                  "title": "Ngu Hanh Son mountains",
                  "image_url": "https://example.org/nc.jpg",
                  "page_url": "https://example.org/p",
                  "license": "CC BY-NC-SA 4.0", "author": "Someone",
                  "width": 1200, "height": 800, "sha256": "x",
                  "fetched_at": "2026-01-01T00:00:00"}},
            ensure_ascii=False, indent=1), encoding="utf-8")
        rec = self._fetch(lambda q, limit, timeout: self._candidates(
            title="Ngu Hanh Son mountains view",
            image_url="https://example.org/good.jpg"))
        self.assertIsNotNone(rec)
        self.assertEqual(rec["license"], "CC BY-SA 4.0")
        self.assertEqual(self.downloads, ["https://example.org/good.jpg"])
        manifest = json.loads(
            (self.cache / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(list(manifest.values())[0]["license"],
                         "CC BY-SA 4.0")

    def _fetch_forbidden(self, searcher, forbidden):
        with mock.patch.dict(reference_crawl._SEARCHERS,
                             {"commons": searcher}), \
                mock.patch.object(reference_crawl, "_download",
                                  self._fake_download):
            return reference_crawl.fetch_reference(
                "Ngũ Hành Sơn Mountain", self.cache,
                providers=("commons",), trigger="núi Ngũ Hành",
                forbidden=forbidden)

    def test_forbidden_subject_candidate_vetoed(self):
        # The banned candidate PASSES the relevance gate (it names
        # Ngu Hanh Son) but names the FORBIDDEN subject: only the
        # veto may reject it. The clean candidate must win.
        forbidden = ["Do not use images of Marble Mountains in Da Nang."]

        def searcher(q, limit, timeout):
            return [
                self._candidates(
                    title="Marble Mountains Ngu Hanh Son Da Nang",
                    image_url="https://example.org/banned.jpg")[0],
                self._candidates(
                    title="Ngu Hanh Son mountains view",
                    image_url="https://example.org/good.jpg")[0],
            ]

        rec = self._fetch_forbidden(searcher, forbidden)
        self.assertIsNotNone(rec)
        self.assertEqual(self.downloads, ["https://example.org/good.jpg"])

    def test_forbidden_subject_cached_record_purged(self):
        # A cached record naming the banned subject is purged and
        # re-fetched, exactly like a non-commercial record: script
        # bans are not grandfathered in.
        self.cache.mkdir(parents=True, exist_ok=True)
        key = reference_crawl._query_key("Ngũ Hành Sơn Mountain")
        filename = "ref_{}.jpg".format(key)
        _make_image(self.cache / filename)
        (self.cache / "manifest.json").write_text(json.dumps({
            key: {"query": "Ngũ Hành Sơn Mountain", "file": filename,
                  "provider": "commons",
                  "title": "Marble Mountains Ngu Hanh Son",
                  "image_url": "https://example.org/banned.jpg",
                  "page_url": "https://example.org/p",
                  "license": "CC BY-SA 4.0", "author": "Someone",
                  "width": 1200, "height": 800, "sha256": "x",
                  "fetched_at": "2026-01-01T00:00:00"}},
            ensure_ascii=False, indent=1), encoding="utf-8")
        forbidden = ["Do not use images of Marble Mountains in Da Nang."]
        rec = self._fetch_forbidden(lambda q, limit, timeout: self._candidates(
            title="Ngu Hanh Son mountains view",
            image_url="https://example.org/good.jpg"), forbidden)
        self.assertIsNotNone(rec)
        self.assertEqual(rec["title"], "Ngu Hanh Son mountains view")
        self.assertEqual(self.downloads, ["https://example.org/good.jpg"])


if __name__ == "__main__":
    unittest.main()
