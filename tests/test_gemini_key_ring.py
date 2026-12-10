import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch

from ai_clip_studio.gemini_client import GeminiClient, api_key_ring


class _Response:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class GeminiKeyRingTests(unittest.TestCase):
    def test_ring_parses_json_and_deduplicates_primary(self):
        with patch.dict(os.environ, {
            "GEMINI_API_KEY": "primary-key-material-12345",
            "GEMINI_API_KEYS": json.dumps([
                "primary-key-material-12345", "backup-key-material-67890"]),
        }, clear=False):
            self.assertEqual(api_key_ring(), [
                "primary-key-material-12345", "backup-key-material-67890"])

    @patch("ai_clip_studio.gemini_client.time.sleep", return_value=None)
    @patch("ai_clip_studio.gemini_client.urllib.request.urlopen")
    def test_generate_rotates_to_second_key_after_quota(self, urlopen, _sleep):
        quota = urllib.error.HTTPError(
            "https://example.invalid", 429, "quota", {}, io.BytesIO(b"{}"))
        urlopen.side_effect = [quota, quota, _Response({
            "candidates": [{"finishReason": "STOP", "content": {
                "parts": [{"text": "{\"ok\":true}"}]}}],
            "usageMetadata": {"totalTokenCount": 3},
        })]
        with patch.dict(os.environ, {
            "GEMINI_API_KEY": "primary-key-material-12345",
            "GEMINI_API_KEYS": json.dumps([
                "primary-key-material-12345", "backup-key-material-67890"]),
        }, clear=False):
            text, usage, model = GeminiClient(timeout=1).generate_json(
                "test", model="gemini-3.5-flash-lite")
        self.assertEqual(text, '{"ok":true}')
        self.assertEqual(model, "gemini-3.5-flash-lite")
        self.assertEqual(usage["credential_slot"], 2)
        self.assertEqual(urlopen.call_count, 3)


if __name__ == "__main__":
    unittest.main()
