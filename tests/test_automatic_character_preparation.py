import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from engine.automatic_character_preparation import prepare_character_sheet


class AutomaticCharacterPreparationTest(unittest.TestCase):
    def test_detects_poses_and_never_self_verifies_proposed_anchors(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sheet = Image.new("RGBA", (400, 200), (255, 255, 255, 0))
            draw = ImageDraw.Draw(sheet)
            draw.ellipse((30, 20, 100, 90), fill=(255, 210, 160, 255), outline=(10, 10, 10, 255), width=4)
            draw.line((65, 90, 65, 180), fill=(10, 10, 10, 255), width=8)
            draw.ellipse((250, 20, 320, 90), fill=(255, 210, 160, 255), outline=(10, 10, 10, 255), width=4)
            draw.line((285, 90, 285, 180), fill=(10, 10, 10, 255), width=8)
            source = root / "sheet.png"; sheet.save(source)
            result = prepare_character_sheet(source, root / "prepared", "hero")
            self.assertEqual(len(result["poses"]), 2)
            self.assertEqual(result["status"], "NEEDS_REVIEW")
            self.assertFalse(result["production_eligible"])
            self.assertTrue(all(not anchor["verified"] for pose in result["poses"] for anchor in pose["anchors"].values()))

    def test_preserves_supplied_provenance_but_does_not_infer_rights(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image = Image.new("RGBA", (100, 100), (255, 255, 255, 0))
            ImageDraw.Draw(image).rectangle((20, 10, 80, 90), fill=(0, 0, 0, 255))
            source = root / "sheet.png"; image.save(source)
            result = prepare_character_sheet(source, root / "prepared", "hero", {"source": "user", "version": "1"})
            self.assertIn("rights.commercial_use", result["missing_dependencies"])


if __name__ == "__main__":
    unittest.main()
