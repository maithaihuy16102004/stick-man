"""CLI exit-code regression tests for tools/benchmark_comparator.py."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class BenchmarkComparatorCliTests(unittest.TestCase):
    def _run_main_with_status(self, fake_status: str) -> tuple[int, Path]:
        import tools.benchmark_comparator as bc

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            video = tmp / "sample.mp4"
            video.write_bytes(b"ftypmp42")
            plan = tmp / "plan.json"
            preset = tmp / "preset.json"
            rubric = tmp / "rubric.json"
            frames_dir = tmp / "frames"
            frames_dir.mkdir(parents=True, exist_ok=True)
            output = tmp / "out" / "report.json"
            plan.write_text(json.dumps({"shots": []}), encoding="utf-8")
            preset.write_text(json.dumps({"name": "vebay_master"}), encoding="utf-8")
            rubric.write_text(json.dumps({"total_points": 100, "pass_score": 100}), encoding="utf-8")

            fake_report = {
                "schema": "vebay.benchmark-report.v1",
                "preset": "vebay_master",
                "video": str(video),
                "total_score": 100.0 if fake_status == "PASS" else 72.0,
                "max_score": 100.0,
                "status": fake_status,
                "artistic_semantic_review": {
                    "artistic_status": "PASS" if fake_status != "FAIL" else "FAIL",
                    "publication_status": "APPROVED" if fake_status == "PASS" else "PENDING_HUMAN_REVIEW",
                },
            }
            argv = [
                "benchmark_comparator.py",
                str(video),
                "--plan",
                str(plan),
                "--preset",
                str(preset),
                "--rubric",
                str(rubric),
                "--frames-dir",
                str(frames_dir),
                "--output",
                str(output),
            ]
            with mock.patch.object(bc, "compare_benchmark", return_value=fake_report):
                with mock.patch.object(sys, "argv", argv):
                    code = bc.main()
            self.assertTrue(output.is_file())
            written = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(written["status"], fake_status)
            return code, output

    def test_main_returns_zero_on_pass(self):
        code, _ = self._run_main_with_status("PASS")
        self.assertEqual(code, 0)

    def test_main_returns_one_on_fail_and_pending_without_name_error(self):
        for status in ("FAIL", "PENDING_HUMAN_REVIEW", "PENDING_LISTENING_REVIEW"):
            with self.subTest(status=status):
                code, _ = self._run_main_with_status(status)
                self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
