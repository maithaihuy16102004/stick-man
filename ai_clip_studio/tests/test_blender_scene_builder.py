import ast
import unittest
from pathlib import Path


class BlenderBuilderTests(unittest.TestCase):
    def test_builder_is_valid_python_and_data_driven(self):
        path = Path(__file__).parents[1] / "blender_scene_builder.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        source = path.read_text(encoding="utf-8")
        self.assertTrue(tree.body)
        self.assertIn("project[\"shots\"]", source)
        self.assertIn("material_for_image", source)
        self.assertIn("CINEMATIC_CAMERA", source)


if __name__ == "__main__":
    unittest.main()
