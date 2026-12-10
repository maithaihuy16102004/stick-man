"""Tests for centralized quality profiles and validation."""
from __future__ import annotations

import unittest

from engine.quality_profiles import PROFILE_VERSION, resolve_quality_profile


class QualityProfileTest(unittest.TestCase):
    def test_defaults_and_version(self) -> None:
        profile = resolve_quality_profile()
        self.assertEqual(profile["version"], PROFILE_VERSION)
        self.assertTrue(profile["animation"]["disable_alpha_ghosting"])
        self.assertGreaterEqual(profile["motion_graphics"]["min_contrast_ratio"], 4.5)

    def test_rejects_lowering_non_negotiable_floors(self) -> None:
        with self.assertRaisesRegex(ValueError, "disable_alpha_ghosting"):
            resolve_quality_profile({"quality_profile": {"animation": {"disable_alpha_ghosting": False}}})
        with self.assertRaisesRegex(ValueError, "min_contrast_ratio"):
            resolve_quality_profile({"quality_profile": {"motion_graphics": {"min_contrast_ratio": 2.0}}})

    def test_allows_safe_artistic_overrides(self) -> None:
        profile = resolve_quality_profile({"quality_profile": {"lighting": {"rim_light_boost": 1.35}}})
        self.assertEqual(profile["lighting"]["rim_light_boost"], 1.35)


if __name__ == "__main__":
    unittest.main()
