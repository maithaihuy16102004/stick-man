import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from . import media_warehouse
from .media_warehouse import generate_starter_pack
from .overlay_engine import meme_asset
from .script_media_resolver import resolve_timeline_media


class ScriptMediaResolverTests(unittest.TestCase):
    def setUp(self) -> None:
        self._wh_temp = tempfile.TemporaryDirectory()
        wh_root = Path(self._wh_temp.name) / "media_warehouse"
        self._patches = (
            patch.object(media_warehouse, "WAREHOUSE", wh_root),
            patch.object(media_warehouse, "FILES", wh_root / "files"),
            patch.object(media_warehouse, "CATALOG", wh_root / "catalog.json"),
            patch.object(media_warehouse, "SOURCES", wh_root / "sources.json"),
        )
        for p in self._patches:
            p.start()

    def tearDown(self) -> None:
        for p in reversed(self._patches):
            p.stop()
        self._wh_temp.cleanup()
    def test_script_intents_stage_labeled_assets(self):
        generate_starter_pack()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / "EP_AUTO_MEDIA_TEST"
            folder.mkdir()
            timeline = {
                "episode_id": folder.name, "fps": 30, "audio": {},
                "content_policy": {"automatic_memes": True},
                "shots": [{
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 150,
                    "voice": "Chiếc vali tăng tốc khiến Minh hoảng hốt.",
                    "visual": "Minh chạy rồi va chạm và ngơ ngác.",
                    "popup": "", "sfx": [], "overlays": [],
                }],
            }
            report = resolve_timeline_media(folder, timeline)
            shot = timeline["shots"][0]
            self.assertEqual(report["status"], "READY")
            self.assertIn("sfx:impact", shot["media_labels"])
            self.assertIn("meme:impact", shot["media_labels"])
            self.assertTrue(shot["sfx"])
            self.assertTrue((folder / "audio" / "sfx" / f"{shot['sfx'][0]}.wav").is_file())
            overlay = next(item for item in shot["overlays"] if item["type"] == "meme_asset")
            canvas = Image.new("RGBA", (320, 568), (20, 20, 20, 255))
            meme_asset(canvas, folder, overlay, 1.0, 1.0)
            self.assertIsNotNone(canvas.getbbox())

    def test_automatic_memes_are_opt_in(self):
        generate_starter_pack()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / "EP_NO_AUTO_MEME"
            folder.mkdir()
            timeline = {
                "episode_id": folder.name, "fps": 30, "audio": {},
                "content_policy": {"automatic_memes": False},
                "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 90,
                           "voice": "Một phát hiện bất ngờ xuất hiện.", "visual": "Reveal.",
                           "popup": "", "sfx": [], "overlays": []}],
            }
            resolve_timeline_media(folder, timeline)
            self.assertFalse(any(item["type"] == "meme_asset"
                                 for item in timeline["shots"][0]["overlays"]))


if __name__ == "__main__":
    unittest.main()
