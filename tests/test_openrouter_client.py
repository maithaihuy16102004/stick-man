"""Unit tests for OpenRouter error classification and key-ring fallback."""
from __future__ import annotations

import io
import json
import unittest
import urllib.error
from unittest.mock import patch

from engine import openrouter_client as oc


class _Response:
    def __init__(self, payload: dict):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self._payload).encode("utf-8")


def _http_error(code: int, message: str) -> urllib.error.HTTPError:
    body = json.dumps({"error": {"message": message}}).encode("utf-8")
    return urllib.error.HTTPError("https://openrouter.ai/api/v1/chat/completions", code, message, {}, io.BytesIO(body))


class OpenRouterClientTests(unittest.TestCase):
    def test_client_errors_do_not_mask_as_key_required_or_rotate_keys(self):
        for code, msg in (
            (400, "invalid parameter temperature"),
            (404, "model not found"),
            (422, "unprocessable request body"),
        ):
            with self.subTest(code=code):
                with patch("engine.openrouter_client.api_key_ring", return_value=["k1", "k2"]), \
                     patch("engine.openrouter_client.urllib.request.urlopen", side_effect=_http_error(code, msg)) as urlopen:
                    with self.assertRaises(oc.GeminiError) as ctx:
                        oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")
                    text = str(ctx.exception)
                    self.assertNotIn("OPENROUTER_KEY_REQUIRED", text)
                    self.assertIn(f"HTTP_{code}", text)
                    self.assertIn(msg, text)
                    self.assertEqual(urlopen.call_count, 1)

    def test_quota_and_auth_errors_rotate_keys_and_raise_key_required_when_exhausted(self):
        for bad_code in (401, 402, 403, 429):
            with self.subTest(recover_after=bad_code):
                with patch("engine.openrouter_client.api_key_ring", return_value=["k1", "k2"]), \
                     patch(
                         "engine.openrouter_client.urllib.request.urlopen",
                         side_effect=[
                             _http_error(bad_code, f"err_{bad_code}"),
                             _Response({"choices": [{"message": {"content": "ok"}}], "usage": {"total_tokens": 2}}),
                         ],
                     ) as urlopen:
                    payload, slot = oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")
                self.assertEqual(slot, 2)
                self.assertEqual(payload["choices"][0]["message"]["content"], "ok")
                self.assertEqual(urlopen.call_count, 2)

        for code_pair in ((401, 429), (402, 403)):
            with self.subTest(exhausted=code_pair):
                with patch("engine.openrouter_client.api_key_ring", return_value=["k1", "k2"]), \
                     patch(
                         "engine.openrouter_client.urllib.request.urlopen",
                         side_effect=[_http_error(code_pair[0], "auth1"), _http_error(code_pair[1], "auth2")],
                     ):
                    with self.assertRaisesRegex(oc.GeminiError, "OPENROUTER_KEY_REQUIRED"):
                        oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")

    def test_transient_and_mixed_auth_transient_errors_never_mask_as_key_required(self):
        with patch("engine.openrouter_client.api_key_ring", return_value=["k1", "k2"]), \
             patch(
                 "engine.openrouter_client.urllib.request.urlopen",
                 side_effect=[_http_error(503, "upstream busy"), _http_error(502, "bad gateway")],
             ) as urlopen:
            with self.assertRaises(oc.GeminiError) as ctx:
                oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")
        text = str(ctx.exception)
        self.assertNotIn("OPENROUTER_KEY_REQUIRED", text)
        self.assertIn("HTTP_503", text)
        self.assertIn("HTTP_502", text)
        self.assertEqual(urlopen.call_count, 2)

        with patch("engine.openrouter_client.api_key_ring", return_value=["k1", "k2"]), \
             patch(
                 "engine.openrouter_client.urllib.request.urlopen",
                 side_effect=[urllib.error.URLError("dns down"), urllib.error.URLError("timeout")],
             ) as urlopen:
            with self.assertRaises(oc.GeminiError) as ctx_url:
                oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")
        self.assertNotIn("OPENROUTER_KEY_REQUIRED", str(ctx_url.exception))
        self.assertIn("URLError", str(ctx_url.exception))
        self.assertEqual(urlopen.call_count, 2)

        # Mixed auth + transient: second key saw 503 / URLError, NOT credential exhaustion -> never emit OPENROUTER_KEY_REQUIRED.
        for second_exc, expected_tok in (
            (_http_error(503, "provider overloaded"), "HTTP_503"),
            (urllib.error.URLError("network hiccup"), "URLError"),
        ):
            with self.subTest(mixed_second=expected_tok):
                with patch("engine.openrouter_client.api_key_ring", return_value=["k1", "k2"]), \
                     patch(
                         "engine.openrouter_client.urllib.request.urlopen",
                         side_effect=[_http_error(401, "invalid key"), second_exc],
                     ) as urlopen:
                    with self.assertRaises(oc.GeminiError) as ctx_mix:
                        oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")
                mix_txt = str(ctx_mix.exception)
                self.assertNotIn("OPENROUTER_KEY_REQUIRED", mix_txt)
                self.assertIn("HTTP_401", mix_txt)
                self.assertIn(expected_tok, mix_txt)
                self.assertEqual(urlopen.call_count, 2)

    def test_malformed_http_200_json_and_schema_raise_gemini_error(self):
        class _RawResponse:
            def __init__(self, raw: bytes):
                self._raw = raw
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                return self._raw

        with patch("engine.openrouter_client.api_key_ring", return_value=["k1"]), \
             patch("engine.openrouter_client.urllib.request.urlopen", return_value=_RawResponse(b"{bad json")):
            with self.assertRaises(oc.GeminiError) as ctx:
                oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")
        self.assertNotIn("OPENROUTER_KEY_REQUIRED", str(ctx.exception))
        self.assertIn("InvalidJSON", str(ctx.exception))

        for bad_raw in (
            b"[]",
            b"123",
            b'{"choices": "not-list"}',
            b'{"choices": [123]}',
            b'{"choices": [{"message": "not-a-dict"}]}',
            b'{"choices": [{"message": {"content": "ok"}}], "usage": {"prompt_tokens": "not-an-int"}}',
            b'{"choices": [{"message": {"content": "ok"}}], "usage": "bad-usage"}',
            b'{"choices": [{"message": {"tool_calls": "not-list"}}]}',
            b'{"choices": [{"message": {"tool_calls": [{"function": {"name": "search", "arguments": "{}"}}]}}]}',
            b'{"choices": [{"message": {"tool_calls": [{"id": "c1", "function": "not-dict"}]}}]}',
            b'{"choices": [{"message": {"tool_calls": [{"id": "c1", "function": {"name": "search", "arguments": "{bad"}}]}}]}',
        ):
            with self.subTest(bad_raw=bad_raw):
                with patch("engine.openrouter_client.api_key_ring", return_value=["k1"]), \
                     patch("engine.openrouter_client.urllib.request.urlopen", return_value=_RawResponse(bad_raw)):
                    with self.assertRaises(oc.GeminiError):
                        oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")

        for direct_bad_usage in (
            {"usage": "bad"},
            {"usage": {"prompt_tokens": "not-an-int"}},
            {"usage": {"prompt_tokens": "2"}},
            {"usage": {"prompt_tokens": -1}},
            {"usage": {"completion_tokens": 1.9}},
            {"usage": {"total_tokens": 1e309}},
            {"usage": {"total_tokens": ""}},
            {"usage": {"completion_tokens": True}},
            {"usage": {"total_tokens": {"nested": 1}}},
        ):
            with self.subTest(direct_bad_usage=direct_bad_usage):
                with self.assertRaises(oc.GeminiError):
                    oc._usage(direct_bad_usage)

        with self.assertRaises(oc.GeminiError):
            oc._text({"choices": [{"message": "not-a-dict"}]})

        client = oc.GeminiClient(api_key="k1")
        for bad_tool_msg in (
            {"choices": [{"message": {"tool_calls": [{"id": "", "function": {"name": "f", "arguments": "{}"}}]}}]},
            {"choices": [{"message": {"tool_calls": [{"id": "c1", "function": {"name": "f", "arguments": "[]"}}]}}]},
            {"choices": [{"message": {"tool_calls": [{"id": "c1", "function": "bad"}]}}]},
        ):
            with self.subTest(bad_tool_msg=bad_tool_msg):
                with patch("engine.openrouter_client._call", return_value=(bad_tool_msg, 1)):
                    with self.assertRaises(oc.GeminiError):
                        client.generate_json_with_tools("q", declarations=[{"name": "f"}], executor=lambda _n, _a: {})

        for bad_req in (
            b"{bad-json",
            b"[]",
            json.dumps({"generationConfig": {"maxOutputTokens": "NaN"}, "contents": []}).encode("utf-8"),
            json.dumps({"generationConfig": {"maxOutputTokens": -5}, "contents": []}).encode("utf-8"),
            json.dumps({"generationConfig": {"maxOutputTokens": 12.5}, "contents": []}).encode("utf-8"),
            json.dumps({"contents": [{"parts": [{"inline_data": {"mime_type": "image/png"}}]}]}).encode("utf-8"),
        ):
            with self.subTest(bad_req=bad_req):
                with self.assertRaises(oc.GeminiError):
                    oc.request_json_with_key_ring("https://openrouter.ai/api/v1/chat/completions", data=bad_req, explicit_key="k1")

    def test_remote_disconnected_rotates_and_http_error_closes_fp(self):
        import http.client

        err_400 = _http_error(400, "bad param")
        with patch("engine.openrouter_client.api_key_ring", return_value=["k1"]), \
             patch("engine.openrouter_client.urllib.request.urlopen", side_effect=err_400):
            with self.assertRaises(oc.GeminiError) as ctx:
                oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")
        self.assertTrue(err_400.fp.closed)
        self.assertIsNotNone(ctx.exception.__cause__)

        with patch("engine.openrouter_client.api_key_ring", return_value=["k1", "k2"]), \
             patch(
                 "engine.openrouter_client.urllib.request.urlopen",
                 side_effect=[
                     http.client.RemoteDisconnected("closed"),
                     _Response({"choices": [{"message": {"content": "ok"}}], "usage": {"total_tokens": 2}}),
                 ],
             ) as urlopen:
            payload, slot = oc._call([{"role": "user", "content": "hi"}], model="openrouter/free")
        self.assertEqual(slot, 2)
        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual(payload["choices"][0]["message"]["content"], "ok")


if __name__ == "__main__":
    unittest.main()
