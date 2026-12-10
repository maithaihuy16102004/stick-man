import tempfile
import unittest
from pathlib import Path

from engine.gemini_tools import DirectorToolRegistry

ROOT = Path(__file__).resolve().parents[1]


class GeminiToolsTests(unittest.TestCase):
    def test_registry_executes_real_allowlisted_context_tool(self):
        root = ROOT
        with tempfile.TemporaryDirectory(dir=root / "episodes") as temporary:
            registry = DirectorToolRegistry(root, Path(temporary), {"earth_reveal", "marker"})
            result = registry.execute("inspect_production_context", {"focus": "engine"})
            self.assertIn("earth_reveal", result["camera"])
            self.assertIn("marker", result["graphics"])
            self.assertEqual(registry.calls[0]["name"], "inspect_production_context")

    def test_registry_rejects_unregistered_tool(self):
        root = ROOT
        with tempfile.TemporaryDirectory(dir=root / "episodes") as temporary:
            registry = DirectorToolRegistry(root, Path(temporary), set())
            with self.assertRaises(ValueError):
                registry.execute("run_shell", {"command": "whoami"})


if __name__ == "__main__":
    unittest.main()
