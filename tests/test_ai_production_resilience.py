import json
import tempfile
import unittest
from pathlib import Path

from engine.ai_production_orchestrator import _substitute_unavailable_auxiliary_assets
from engine.original_sfx_kit import resolve_scripted_cues


class AssetResilienceTests(unittest.TestCase):
    def test_missing_required_photo_becomes_audited_map_graphic(self):
        with tempfile.TemporaryDirectory() as directory:
            episode = Path(directory)
            (episode / "ai").mkdir()
            director = {"plan": {
                "asset_requests": [{"id": "archive_photo", "kind": "historical_photo",
                                    "required": True}],
                "beats": [{"id": "beat_01", "graphics": [{
                    "kind": "photo_popup", "asset_id": "archive_photo",
                    "target": "Berlin 1948", "style": "slide",
                    "presentation": "side_card", "transition_out": "fade_to_map",
                }]}],
            }}
            research = {"assets": [{"id": "archive_photo", "kind": "historical_photo",
                                     "status": "MISSING", "required": True,
                                     "reason": "no licensed candidate"}]}

            blockers = _substitute_unavailable_auxiliary_assets(episode, director, research)

            self.assertEqual(blockers, [])
            graphic = director["plan"]["beats"][0]["graphics"][0]
            self.assertEqual(graphic["kind"], "data_callout")
            self.assertIsNone(graphic["asset_id"])
            self.assertFalse(director["plan"]["asset_requests"][0]["required"])
            report = json.loads((episode / "reports" / "asset_substitutions.json").read_text())
            self.assertEqual(report["changes"][0]["asset_id"], "archive_photo")

    def test_missing_factual_boundary_remains_a_blocker(self):
        with tempfile.TemporaryDirectory() as directory:
            episode = Path(directory)
            (episode / "ai").mkdir()
            director = {"plan": {
                "asset_requests": [{"id": "boundary_1948", "kind": "boundary",
                                    "required": True}],
                "beats": [],
            }}
            research = {"assets": [{"id": "boundary_1948", "kind": "boundary",
                                     "status": "MISSING", "required": True}]}

            blockers = _substitute_unavailable_auxiliary_assets(episode, director, research)

            self.assertEqual(blockers, ["boundary_1948"])
            self.assertTrue(director["plan"]["asset_requests"][0]["required"])

    def test_authored_sfx_names_are_resolved_before_render(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            record = resolve_scripted_cues(
                output,
                {"cinematic_final_hit", "atmospheric_tail", "aircraft_propeller_loop"},
            )
            self.assertEqual(record["unsupported"], [])
            self.assertTrue((output / "cinematic_final_hit.wav").is_file())
            self.assertTrue((output / "atmospheric_tail.wav").is_file())
            self.assertTrue((output / "aircraft_propeller_loop.wav").is_file())

    def test_unknown_authored_sfx_fails_during_compile_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(FileNotFoundError, "unsupported scripted SFX semantics"):
                resolve_scripted_cues(Path(directory), {"unclassifiable_custom_noise_xyz"})

    def test_maritime_sfx_semantics_are_supported_globally(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            cues = {"ocean_ambience", "wireless_telegraph", "naval_engine_loop",
                    "ship_creak", "distant_naval_battle"}
            record = resolve_scripted_cues(output, cues)
            self.assertEqual(record["unsupported"], [])
            for cue in cues:
                self.assertGreater((output / f"{cue}.wav").stat().st_size, 44)


if __name__ == "__main__":
    unittest.main()
