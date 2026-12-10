import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import media_warehouse
from scripts import crawl_authorized_media as crawler


class _MockResponse:
    def __init__(
        self,
        *,
        url: str,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
        chunks: list[bytes] | None = None,
        content: bytes = b"",
    ):
        self.url = url
        self.status_code = status_code
        self.headers = headers or {}
        self._chunks = chunks if chunks is not None else ([content] if content else [])
        self.content = content or b"".join(self._chunks)
        self.text = self.content.decode("utf-8", errors="replace")
        self.closed = False

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            err = requests.HTTPError(f"HTTP {self.status_code}")
            err.response = self
            raise err

    def iter_content(self, chunk_size=65536):
        yield from self._chunks

    def close(self):
        self.closed = True


class _FakeSession:
    def __init__(self, responder):
        self._responder = responder
        self.responses: list[_MockResponse] = []

    def get(self, url, **_kwargs):
        resp = self._responder(url)
        self.responses.append(resp)
        return resp


class CrawlAuthorizedMediaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        wh_root = root / "warehouse"
        self._patches = (
            patch.object(crawler, "REPORTS", root / "reports"),
            patch.object(media_warehouse, "WAREHOUSE", wh_root),
            patch.object(media_warehouse, "FILES", wh_root / "files"),
            patch.object(media_warehouse, "CATALOG", wh_root / "catalog.json"),
            patch.object(media_warehouse, "SOURCES", wh_root / "sources.json"),
        )
        for p in self._patches:
            p.start()
        crawler.initialize()

    def tearDown(self):
        for p in reversed(self._patches):
            p.stop()
        self.temp.cleanup()

    def _public_dns(self, host: str, _port: int) -> list[str]:
        if host in {"rebind.example.test", "localtest.me"}:
            return ["127.0.0.1"]
        return ["93.184.216.34"]

    def test_validate_public_http_url_and_get_block_local_and_redirects_closing_responses(self):
        for bad_url in (
            "http://127.0.0.1:8788/api/v1/system/health",
            "http://localhost/secret",
            "https://foo.localhost/asset.mp3",
            "http://10.0.0.5/internal.png",
            "http://100.64.0.1/cgnat.png",
            "http://0177.0.0.1/octal.png",
            "http://2130706433/int.png",
            "http://[64:ff9b::127.0.0.1]/nat64.png",
            "http://169.254.169.254/latest/meta-data/",
            "http://[::1]:8788/",
            "https://rebind.example.test/hit",
            "https://user:pass@example.org/secret",
            "file:///etc/passwd",
        ):
            with self.subTest(bad_url=bad_url), patch("scripts.crawl_authorized_media._resolve_host_ips", side_effect=self._public_dns):
                session = _FakeSession(lambda _u: self.fail("session.get must not run before URL validation"))
                with self.assertRaises(ValueError):
                    crawler._get(session, bad_url)
                self.assertEqual(session.responses, [])

        # HTTP 302 Location targeting loopback must be blocked BEFORE sending request to redirect target.
        requested_urls: list[str] = []

        def _redirect_responder(u: str) -> _MockResponse:
            requested_urls.append(u)
            return _MockResponse(
                url=u,
                status_code=302,
                headers={"location": "http://127.0.0.1:8788/internal"},
            )

        redirect_session = _FakeSession(_redirect_responder)
        with patch("scripts.crawl_authorized_media._resolve_host_ips", side_effect=self._public_dns):
            with self.assertRaisesRegex(ValueError, "non-public IP"):
                crawler._get(redirect_session, "https://www.myinstants.com/en/index/vn/")
        self.assertEqual(requested_urls, ["https://www.myinstants.com/en/index/vn/"])
        self.assertEqual(len(redirect_session.responses), 1)
        self.assertTrue(redirect_session.responses[0].closed)

    def test_download_import_aborts_oversized_stream_closes_response_and_tracks_provenance_dedup(self):
        row = {
            "source_id": "myinstants_vn",
            "detail_url": "https://www.myinstants.com/en/instant/pop-1/",
            "title": "Cute Pop Bell",
            "media_type": "sfx",
            "asset_url": "https://www.myinstants.com/media/sounds/pop.mp3",
        }
        tmp_dir = Path(self.temp.name) / "dl"
        tmp_dir.mkdir(parents=True, exist_ok=True)

        # Oversized stream must raise, clean temp file, and close response.
        oversized_session = _FakeSession(
            lambda u: _MockResponse(
                url=u,
                status_code=200,
                headers={"content-type": "audio/mpeg"},
                chunks=[b"A" * 64, b"B" * 64],
            )
        )
        with patch("scripts.crawl_authorized_media._resolve_host_ips", side_effect=self._public_dns), \
             patch.object(crawler, "MAX_BYTES", 80):
            with self.assertRaisesRegex(ValueError, "stream exceeds"):
                crawler._download_import(oversized_session, row, tmp_dir, known_sha256=set())
        self.assertTrue(oversized_session.responses[0].closed)
        self.assertEqual(list(tmp_dir.iterdir()), [])

        # Valid download imports with provenance and deduplicates using known_sha256 without re-listing.
        payload = b"ID3" + (b"\x11\x22\x33\x44" * 64)
        ok_session = _FakeSession(
            lambda u: _MockResponse(
                url=u,
                status_code=200,
                headers={"content-type": "audio/mpeg", "content-length": str(len(payload))},
                chunks=[payload],
            )
        )
        known: set[str] = set()
        with patch("scripts.crawl_authorized_media._resolve_host_ips", side_effect=self._public_dns), \
             patch("scripts.crawl_authorized_media.list_items", side_effect=AssertionError("must use known_sha256")):
            state1, item1 = crawler._download_import(ok_session, row, tmp_dir, known_sha256=known)
            state2, item2 = crawler._download_import(ok_session, row, tmp_dir, known_sha256=known)

        self.assertEqual(state1, "imported")
        self.assertEqual(state2, "deduplicated")
        self.assertEqual(item1["sha256"], item2["sha256"])
        self.assertIn(item1["sha256"], known)
        self.assertEqual(item1["rights_status"], "CLEARED")
        self.assertEqual(item1["license_name"], crawler.LICENSE_NAME)
        self.assertEqual(item1["source_url"], row["detail_url"])
        self.assertTrue(all(r.closed for r in ok_session.responses))

        json_p, csv_p, md_p = crawler._write_reports({"imported": 1, "deduplicated": 1}, [])
        self.assertTrue(json_p.is_file() and csv_p.is_file() and md_p.is_file())
        self.assertEqual(list(json_p.parent.glob("*.tmp")), [])

    def test_html_discovery_extracts_links_and_images_using_stdlib_parser(self):
        pages = {
            "https://www.myinstants.com/en/index/vn/": '<a href="/en/instant/ding-1/"><span>Ding!</span></a>',
            "https://www.myinstants.com/en/index/us/": "",
            "https://www.myinstants.com/en/instant/ding-1/": '<a href="/media/sounds/ding.mp3">DL</a>',
            "https://vn.memekoo.com/meme-generators": (
                '<a href="/meme-generators?page=2">2</a>'
                '<a href="/detail/cat"><img src="https://cdn.memeprod.com/user-resource-thumbnail/cat.png" alt="Cat"/></a>'
            ),
            "https://vn.memekoo.com/meme-generators?page=2": "",
            "https://vn.memekoo.com/resources": "",
            "https://vn.memekoo.com/gif-makers": "",
        }
        sess = _FakeSession(lambda u: _MockResponse(url=u, status_code=200, content=pages.get(u, "").encode("utf-8")))
        with patch("scripts.crawl_authorized_media._resolve_host_ips", side_effect=self._public_dns):
            sfx_rows = crawler._discover_myinstants(sess)
            meme_rows = crawler._discover_memekoo(sess)
        self.assertEqual(len(sfx_rows), 1)
        self.assertEqual(sfx_rows[0]["asset_url"], "https://www.myinstants.com/media/sounds/ding.mp3")
        self.assertEqual(sfx_rows[0]["title"], "Ding!")
        self.assertEqual(len(meme_rows), 1)
        self.assertEqual(meme_rows[0]["asset_url"], "https://cdn.memeprod.com/user-resource/cat.png")
        self.assertEqual(meme_rows[0]["detail_url"], "https://vn.memekoo.com/detail/cat")


if __name__ == "__main__":
    unittest.main()
