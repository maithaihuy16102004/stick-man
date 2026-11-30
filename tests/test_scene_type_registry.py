import unittest

from engine.scene_type_registry import resolve_scene_type


class SceneTypeRegistryTests(unittest.TestCase):
    def test_canonical_scene_type_is_preserved(self):
        result = resolve_scene_type("map_studio_stage")
        self.assertEqual(result.canonical, "map_studio_stage")
        self.assertEqual(result.method, "canonical")

    def test_free_form_scene_has_safe_local_fallback(self):
        cases = {
            "moscow_1812_burning_city": "historical_burning_city",
            "napoleon_command_room": "indoor_room",
            "winter_retreat_1812": "battlefield",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(resolve_scene_type(source).canonical, expected)

    def test_episode_alias_overrides_free_form_classification(self):
        result = resolve_scene_type("dream_archive", {"dream_archive": "indoor_room"})
        self.assertEqual(result.canonical, "indoor_room")
        self.assertEqual(result.method, "episode_alias")

    def test_invalid_alias_target_fails_before_blender(self):
        with self.assertRaisesRegex(ValueError, "targets unsupported family"):
            resolve_scene_type("custom", {"custom": "invented_renderer"})

    def test_unknown_scene_has_actionable_compile_error(self):
        with self.assertRaisesRegex(ValueError, "scene_type_aliases"):
            resolve_scene_type("dream_quantum_bazaar")


if __name__ == "__main__":
    unittest.main()

