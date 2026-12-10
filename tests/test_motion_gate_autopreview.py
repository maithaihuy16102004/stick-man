from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from engine import ai_production_orchestrator as orchestrator


def _assert_full_render_runs_missing_motion_preview_before_production(tmp_path: Path) -> None:
    episode = tmp_path / "episodes" / "EP_TEST"
    episode.mkdir(parents=True)
    calls = []

    def fake_run(folder, *, preview, trace, quality_mode):
        calls.append(preview)
        if preview:
            gate = folder / "reports" / "motion_test_gate.json"
            gate.parent.mkdir(parents=True)
            gate.write_text('{"status":"PASS"}', encoding="utf-8")
        return folder / "renders" / "output.mp4"

    with patch.object(orchestrator, "_run", side_effect=fake_run), patch.object(
        orchestrator, "_require_motion_test_gate", side_effect=lambda folder: (
            {"status": "PASS"} if (folder / "reports/motion_test_gate.json").is_file()
            else (_ for _ in ()).throw(RuntimeError("MOTION_TEST_REQUIRED: preview missing"))
        )
    ):
        orchestrator.run(episode, preview=False)

    assert calls == [True, False]


class MotionGateAutoPreviewTest(unittest.TestCase):
    def test_full_render_runs_missing_motion_preview_before_production(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            _assert_full_render_runs_missing_motion_preview_before_production(Path(directory))
