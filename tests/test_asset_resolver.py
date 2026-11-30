import json
import tempfile
import unittest
from pathlib import Path

from engine.asset_resolver import resolve_scene_assets


class AssetResolverTest(unittest.TestCase):
    def test_rejects_unknown_license(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            model = root / "prop.glb"
            model.write_bytes(b"asset")
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps({"assets": [{
                "id": "prop", "semantic": "notice_pillar", "path": str(model),
                "license": "unknown", "polygon_count": 100,
            }]}), encoding="utf-8")
            result = resolve_scene_assets([{"semantic": "notice_pillar"}], catalog, root / "cache")
            self.assertEqual(result["status"], "FAIL")
            self.assertIn("commercially approved", result["missing"][0]["reason"])


if __name__ == "__main__":
    unittest.main()
