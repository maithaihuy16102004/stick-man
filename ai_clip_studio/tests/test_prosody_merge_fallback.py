"""Phrase-merge fallback tests (fake TTS, isolated cache).

The live TTS backend deterministically rejects a few short
fragments ("quét sân." fails at every speed; the merged "quét sân.
Hóa ra ..." succeeds -- verified against the real CLI 2026-11-17).
When a phrase synthesis fails, the provider merges it with a
neighbour phrase and retries once, recording the merge. The fake
below fails exactly on a configured text so the fallback path is
exercised without the real backend.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import ai_clip_studio.tts_cli_provider as tcp

FAKE_TTS = (
    "import os, subprocess, sys\n"
    "data = sys.stdin.buffer.read().decode('utf-8')\n"
    "args = sys.argv[1:]\n"
    "out = args[args.index('--output') + 1]\n"
    "speed = args[args.index('--speed') + 1]\n"
    "log = os.environ.get('FAKE_TTS_LOG')\n"
    "if log:\n"
    "    open(log, 'a').write(speed + '|' + data + '\\n')\n"
    "fail_exact = os.environ.get('FAKE_TTS_FAIL_EXACT', '')\n"
    "fail_contains = os.environ.get('FAKE_TTS_FAIL_CONTAINS', '')\n"
    "if (fail_exact and data == fail_exact) or "
    "(fail_contains and fail_contains in data):\n"
    "    open(out, 'wb').close()\n"
    "    sys.exit(1)\n"
    "subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi',\n"
    "                '-i', 'sine=frequency=440:duration=0.6',\n"
    "                '-q:a', '4', out], check=True)\n")


def _duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, timeout=30)
    return float(r.stdout.strip())


class TestProsodyMergeFallback(unittest.TestCase):
    def _run(self, lines, *, fail_exact="", fail_contains=""):
        with tempfile.TemporaryDirectory() as d:
            job_dir = Path(d)
            fake = job_dir / "fake_tts.py"
            fake.write_text(FAKE_TTS, encoding="utf-8")
            wrapper = job_dir / "fake_tts"
            wrapper.write_text(
                f"#!/bin/sh\nexec python3 {fake} \"$@\"\n",
                encoding="utf-8")
            wrapper.chmod(0o755)
            log = job_dir / "attempts.log"
            os.environ["FAKE_TTS_LOG"] = str(log)
            os.environ["FAKE_TTS_FAIL_EXACT"] = fail_exact
            os.environ["FAKE_TTS_FAIL_CONTAINS"] = fail_contains
            orig = tcp.TTS_BIN
            tcp.TTS_BIN = str(wrapper)
            try:
                with tempfile.TemporaryDirectory() as c:
                    wavs = tcp.tts_cli_provider(
                        lines, job_dir,
                        voice_hints={"Ngộ Không": "giọng nam"},
                        cache_dir=Path(c), prosody=True)
                manifest = json.loads(
                    (job_dir / "voices_manifest.json").read_text(
                        encoding="utf-8"))
                attempts = (log.read_text(encoding="utf-8").splitlines()
                            if log.exists() else [])
                durations = [_duration(w) for w in wavs]
            finally:
                tcp.TTS_BIN = orig
                for key in ("FAKE_TTS_LOG", "FAKE_TTS_FAIL_EXACT",
                            "FAKE_TTS_FAIL_CONTAINS"):
                    os.environ.pop(key, None)
            return manifest, attempts, durations

    def test_forward_merge_on_mid_phrase_failure(self):
        # The real L012 case: phrase 2 ("quét sân.") fails, merges
        # forward with phrase 3. The 0.25s pause after "Thực tế:"
        # survives (it is phrase 2's gap_before_s); the 0.32s gap
        # between phrases 2 and 3 is dropped.
        lines = [{"text": "Thực tế: quét sân. Hóa ra muốn thành tiên "
                          "cũng phải qua vòng thử việc.",
                  "speaker": "Ngộ Không"}]
        manifest, attempts, durations = self._run(
            lines, fail_exact="quét sân.")
        record = manifest["lines"][0]
        self.assertEqual(
            record["prosody_merges"],
            ["quét sân. Hóa ra muốn thành tiên cũng phải qua vòng "
             "thử việc."])
        texts = [a.split("|", 1)[1] for a in attempts]
        self.assertEqual(texts, [
            "Thực tế:", "quét sân.",
            "quét sân. Hóa ra muốn thành tiên cũng phải qua vòng "
            "thử việc."])
        # 2 segments (0.6s each) + the surviving 0.25s gap.
        self.assertAlmostEqual(durations[0], 1.45, delta=0.15)

    def test_backward_merge_on_last_phrase_failure(self):
        lines = [{"text": "Ta là vua. Quét sân.",
                  "speaker": "Ngộ Không"}]
        manifest, attempts, durations = self._run(
            lines, fail_exact="Quét sân.")
        record = manifest["lines"][0]
        self.assertEqual(record["prosody_merges"],
                         ["Ta là vua. Quét sân."])
        texts = [a.split("|", 1)[1] for a in attempts]
        self.assertEqual(texts, ["Ta là vua.", "Quét sân.",
                                 "Ta là vua. Quét sân."])
        # One merged segment, no gap: the whole line is one phrase.
        self.assertAlmostEqual(durations[0], 0.6, delta=0.15)

    def test_merged_failure_still_raises(self):
        lines = [{"text": "Thực tế: quét sân. Hóa ra muốn thành tiên.",
                  "speaker": "Ngộ Không"}]
        with self.assertRaises(RuntimeError):
            self._run(lines, fail_contains="quét")

    def test_no_failure_records_no_merges(self):
        lines = [{"text": "Ta là vua, giàu lắm.",
                  "speaker": "Ngộ Không"}]
        manifest, _attempts, _durations = self._run(lines)
        self.assertEqual(manifest["lines"][0]["prosody_merges"], [])


if __name__ == "__main__":
    unittest.main()
