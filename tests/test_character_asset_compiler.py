import json
import tempfile
import unittest
from pathlib import Path

from engine.character_asset_compiler import analyze_character_requirements, compile_character_assets, compile_episode_characters, discover_character_assets


class CharacterAssetCompilerTest(unittest.TestCase):
    def manifest(self, root, level="STATIC_2D", *, views=None, layers=None, anchors=None, expressions=None, features=None, rights=None):
        groups = {"views": views or {"front": "front.png"}, "layers": layers or {}, "expressions": expressions or {}}
        for group in groups.values():
            for value in group.values():
                path = value.get("path") if isinstance(value, dict) else value
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes(b"verified-artwork")
        data = {"character_id": "hero", "asset_level": level, "format": "layered_png",
                "provenance": {"source": "artist package", "version": "v1"},
                "rights": rights or {"copyright_owner": "artist", "license": "original", "commercial_use": True, "internal_preview": True},
                "views": groups["views"], "layers": groups["layers"], "anchors": anchors or {},
                "expressions": groups["expressions"], "features": features or {}}
        target = root / "character_assets.json"
        target.write_text(json.dumps(data), encoding="utf-8")
        return target

    def req(self, level="STATIC_2D", views=None, parts=None, anchors=None, expressions=None):
        return {"minimum_level": level, "views": views or ["front"], "parts": parts or [],
                "anchors": anchors or [], "expressions": expressions or []}

    def test_static_2d_requires_only_shot_view(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.assertEqual(compile_character_assets(root, self.manifest(root), self.req())["asset_level"], "STATIC_2D")

    def test_cutout_2d_validates_only_used_parts_and_anchors(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            manifest = self.manifest(root, "CUTOUT_2D", layers={"head": "head.png"}, anchors={"head": {"point": [20, 30], "verified": True}})
            self.assertEqual(compile_character_assets(root, manifest, self.req("CUTOUT_2D", parts=["head"], anchors=["head"]))["status"], "VERIFIED")

    def test_multiview_missing_view_fails_without_substitute(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            with self.assertRaisesRegex(ValueError, "missing shot-required views: profile"):
                compile_character_assets(root, self.manifest(root, "MULTIVIEW_2D"), self.req("MULTIVIEW_2D", ["front", "profile"]))

    def test_rigged_2d_rejects_unverified_anchor_geometry(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            manifest = self.manifest(root, "RIGGED_2D", layers={"head": "head.png"}, anchors={"head": {"point": [1, 2], "verified": False}})
            with self.assertRaisesRegex(ValueError, "unverified or invalid anchor geometry: head"):
                compile_character_assets(root, manifest, self.req("RIGGED_2D", parts=["head"], anchors=["head"]))

    def test_25d_character_capability_is_supported(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.assertEqual(compile_character_assets(root, self.manifest(root, "2.5D_CHARACTER"), self.req("2.5D_CHARACTER"))["asset_level"], "2.5D_CHARACTER")

    def test_feature_mismatch_does_not_invent_brows(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            with self.assertRaisesRegex(ValueError, "declares brows absent"):
                compile_character_assets(root, self.manifest(root, features={"brows": False}, layers={"brows": "brows.png"}))

    def test_license_separates_internal_and_commercial_scope(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            rights = {"copyright_owner": "archive", "license": "research_only", "internal_preview": True, "commercial_use": False}
            manifest = self.manifest(root, rights=rights)
            compile_character_assets(root, manifest, release_mode="REGRESSION")
            with self.assertRaisesRegex(ValueError, "license not approved for commercial production"):
                compile_character_assets(root, manifest)

    def test_shot_capability_mismatch_rejects_static_acting(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            with self.assertRaisesRegex(ValueError, "requires RIGGED_2D, provides STATIC_2D"):
                compile_character_assets(root, self.manifest(root), self.req("RIGGED_2D"))

    def test_shot_analysis_uses_camera_action_and_interaction(self):
        package = {"primary_pov_character_id": "hero", "actors": [{"character_id": "hero", "performance_cues": [
            {"time": 1, "action": "WALK"}, {"time": 3, "action": "CLUTCH_PROP", "eyeline": "SIGN"}]}],
            "shots": [{"id": "wide", "time_range": [0, 2], "story_purpose": "protagonist walks"},
                      {"id": "ots", "time_range": [2, 4], "shot_type": "OVER_THE_SHOULDER", "story_purpose": "protagonist reaction"}]}
        required = analyze_character_requirements(package, "hero")
        self.assertEqual(required["minimum_level"], "RIGGED_2D")
        self.assertIn("three_quarter_back", required["views"])
        self.assertIn("prop_attachment", required["anchors"])

    def test_identity_mismatch_remains_blocked(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            manifest = self.manifest(root)
            package = {"actors": [{"id": "different", "character_asset_manifest": manifest.name}], "shots": [{"id": "only", "characters": ["different"]}]}
            with self.assertRaisesRegex(ValueError, "manifest character_id mismatch: hero"):
                compile_episode_characters(root, package, "PRODUCTION_RELEASE")

    def test_discovery_finds_references_before_missing_conclusion(self):
        with tempfile.TemporaryDirectory() as t:
            repo = Path(t); episode = repo / "episodes" / "EP_TEST"; episode.mkdir(parents=True); (repo / "assets").mkdir()
            (repo / "assets" / "hero.png").write_bytes(b"candidate")
            self.assertEqual(discover_character_assets(episode, "char_hero")["candidates"][0]["path"], "assets/hero.png")

    def test_missing_manifest_reports_shot_aware_dependency(self):
        with tempfile.TemporaryDirectory() as t:
            package = {"actors": [{"id": "historical_lead"}], "shots": [{"id": "only", "characters": ["historical_lead"]}]}
            with self.assertRaisesRegex(ValueError, r"required level STATIC_2D, views \['front'\]"):
                compile_episode_characters(Path(t), package, "PRODUCTION_RELEASE")

    def test_smoke_test_may_omit_character_package(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(compile_episode_characters(Path(t), {"actors": []}, "SMOKE_TEST"), [])


if __name__ == "__main__":
    unittest.main()
