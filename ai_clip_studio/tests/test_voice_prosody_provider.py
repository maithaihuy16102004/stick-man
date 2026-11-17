"""Provider-side tests for phrase prosody (fake TTS, isolated cache).

The fake synthesizer ignores the text and always emits a 0.6 s sine,
but records every --speed it is asked for, so the tests verify the
phrase structure exactly: phrase count, per-phrase speeds, gap
durations, and cache behaviour. Real-speech verification is Mai's
listening judgment on the audition pack, never these tests.
"""
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import ai_clip_studio.tts_cli_provider as tcp

FAKE_TTS = (
    "import os, subprocess, sys\n"
    "data = sys.stdin.buffer.read()\n"
    "args = sys.argv[1:]\n"
    "out = args[args.index('--output') + 1]\n"
    "speed = args[args.index('--speed') + 1]\n"
    "log = os.environ.get('FAKE_TTS_LOG')\n"
    "if log:\n"
    "    open(log, 'a').write(speed + '\\n')\n"
    "subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi',\n"
    "                '-i', 'sine=frequency=440:duration=0.6',\n"
    "                '-q:a', '4', out], check=True)\n")


def _duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, timeout=30)
    return float(r.stdout.strip())


class TestProsodyProvider(unittest.TestCase):
    def _run(self, lines, *, prosody, cache_dir):
        with tempfile.TemporaryDirectory() as d:
            job_dir = Path(d)
            fake = job_dir / "fake_tts.py"
            fake.write_text(FAKE_TTS, encoding="utf-8")
            wrapper = job_dir / "fake_tts"
            wrapper.write_text(
                f"#!/bin/sh\nexec python3 {fake} \"$@\"\n",
                encoding="utf-8")
            wrapper.chmod(0o755)
            log = job_dir / "speeds.log"
            os.environ["FAKE_TTS_LOG"] = str(log)
            orig = tcp.TTS_BIN
            tcp.TTS_BIN = str(wrapper)
            try:
                wavs = tcp.tts_cli_provider(
                    lines, job_dir,
                    voice_hints={"Ngộ Không": "giọng nam"},
                    cache_dir=cache_dir, prosody=prosody)
                manifest = json.loads(
                    (job_dir / "voices_manifest.json").read_text(
                        encoding="utf-8"))
                speeds = (log.read_text(encoding="utf-8").split()
                          if log.exists() else [])
                blobs = [w.read_bytes() for w in wavs]
                durations = [_duration(w) for w in wavs]
            finally:
                tcp.TTS_BIN = orig
                os.environ.pop("FAKE_TTS_LOG", None)
            return manifest, speeds, blobs, durations

    def test_plain_plan_uses_whole_line_path(self):
        lines = [{"text": "Ta đi lên núi.", "speaker": "Ngộ Không"}]
        with tempfile.TemporaryDirectory() as c:
            manifest, speeds, _blobs, durations = self._run(
                lines, prosody=True, cache_dir=Path(c))
        record = manifest["lines"][0]
        self.assertNotIn("prosody", record)
        self.assertEqual(speeds, ["100"])
        self.assertAlmostEqual(durations[0], 0.6, delta=0.1)

    def test_prosody_stitches_phrases_with_gaps(self):
        lines = [{"text": "Ta là vua, giàu lắm. Thực tế: quét sân.",
                  "speaker": "Ngộ Không"}]
        with tempfile.TemporaryDirectory() as c:
            manifest, speeds, _blobs, durations = self._run(
                lines, prosody=True, cache_dir=Path(c))
        record = manifest["lines"][0]
        plan = record["prosody"]
        self.assertEqual([p["text"] for p in plan],
                         ["Ta là vua,", "giàu lắm.", "Thực tế:",
                          "quét sân."])
        # Speeds follow the plan: "thực tế" marks the line playful
        # (base 105); the final phrase settles by 4.
        self.assertEqual(speeds, [str(p["speed"]) for p in plan])
        self.assertEqual(speeds, ["105", "105", "105", "101"])
        # Gaps: comma 0.18, punchline opener 0.45, colon 0.25.
        self.assertEqual([p["gap_before_s"] for p in plan],
                         [0.0, 0.18, 0.45, 0.25])
        expected = 4 * 0.6 + 0.18 + 0.45 + 0.25
        self.assertAlmostEqual(durations[0], expected, delta=0.15)

    def test_prosody_cache_hit_returns_identical_bytes(self):
        lines = [{"text": "Ta là vua, giàu lắm. Thực tế: quét sân.",
                  "speaker": "Ngộ Không"}]
        with tempfile.TemporaryDirectory() as c:
            cache = Path(c)
            _m1, speeds1, blobs1, _d1 = self._run(
                lines, prosody=True, cache_dir=cache)
            manifest2, speeds2, blobs2, _d2 = self._run(
                lines, prosody=True, cache_dir=cache)
        self.assertTrue(manifest2["lines"][0]["cached"])
        self.assertEqual(
            hashlib.sha256(blobs1[0]).hexdigest(),
            hashlib.sha256(blobs2[0]).hexdigest())
        # Second run synthesised nothing: stitched-line cache hit.
        self.assertEqual(speeds2, [])

    def test_prosody_off_ignores_plan(self):
        lines = [{"text": "Ta là vua, giàu lắm. Thực tế: quét sân.",
                  "speaker": "Ngộ Không"}]
        with tempfile.TemporaryDirectory() as c:
            manifest, speeds, _blobs, durations = self._run(
                lines, prosody=False, cache_dir=Path(c))
        self.assertNotIn("prosody", manifest["lines"][0])
        self.assertEqual(speeds, ["100"])
        self.assertAlmostEqual(durations[0], 0.6, delta=0.1)


if __name__ == "__main__":
    unittest.main()
