"""Unit and integration tests for the procedural stickman animation engine."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from engine.character_animator import extract_character_parts, render_animated_character
from engine.overlay_engine import compose
from engine.quality_profiles import resolve_quality_profile


class CharacterAnimatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = resolve_quality_profile()
        self.root = Path(__file__).resolve().parents[1]

    def test_decomposes_real_stickman_identities(self) -> None:
        for rel in (
            "episodes/EP_VISUAL_2_0/characters/ACTOR_A/rig_base.png",
            "episodes/EP_TEST_GENERIC/characters/USER_A.png",
        ):
            path = self.root / rel
            if not path.is_file():
                continue
            with Image.open(path) as img:
                parts = extract_character_parts(img)
                self.assertTrue(parts.decomposed, f"expected clean decomposition for {rel}")
                self.assertGreater(parts.head_clean.width, 10)
                self.assertGreater(parts.torso_clean.height, 10)

    def test_walk_cycle_and_lipsync_produce_real_motion(self) -> None:
        path = self.root / "episodes/EP_VISUAL_2_0/characters/ACTOR_A/rig_base.png"
        with Image.open(path) as sprite:
            c1 = Image.new("RGBA", (400, 600), (20, 30, 40, 255))
            c2 = Image.new("RGBA", (400, 600), (20, 30, 40, 255))
            render_animated_character(
                c1, sprite, 200, 520, 120, "walk", None, 0.0, 0.2, "right",
                frame=0, fps=30, amplitude=0.0, profile=self.profile,
            )
            render_animated_character(
                c2, sprite, 200, 520, 120, "walk", None, 0.0, 0.5, "right",
                frame=7, fps=30, amplitude=0.9, profile=self.profile,
            )
            diff = np.abs(np.array(c1, dtype=np.int16) - np.array(c2, dtype=np.int16))
            changed_pixels = int((diff.max(axis=2) > 15).sum())
            self.assertGreater(changed_pixels, 300, "walk cycle + lip sync must produce visible frame-to-frame motion")

    def test_map_only_compose_rejects_legacy_character_timeline(self) -> None:
        path = self.root / "episodes/EP_VISUAL_2_0/characters/ACTOR_A/rig_base.png"
        sprite = Image.open(path).convert("RGBA")
        self.addCleanup(sprite.close)
        bg = Image.new("RGB", (1080, 1920), (12, 24, 34))
        timeline = {
            "episode_id": "EP_UNIT",
            "width": 1080,
            "height": 1920,
            "fps": 30,
            "scene": {
                "character_positions": {"ACTOR_A": {"x": 0.4, "y": 0.72, "width": 0.2}},
            },
            "shots": [{
                "id": "SHOT_01",
                "start_frame": 0,
                "end_frame": 60,
                "characters": ["ACTOR_A"],
                "actions": {"ACTOR_A": [
                    {"at": 0.0, "action": "idle"},
                    {"at": 0.5, "action": "press", "target": "btn", "interaction": "press"},
                ]},
                "overlays": [{"type": "kinetic_popup", "text": "HỆ THỐNG KÍCH HOẠT", "delay": 0.0}],
            }],
        }
        meta = {
            "anchors": {"ACTOR_A": {"x": 0.38, "y": 0.72, "distance": 6.0}},
            "props": {"btn": {"x": 0.55, "y": 0.52}},
            "lighting": {"color": [0.4, 0.9, 1.0], "gain": 0.18},
        }
        with self.assertRaisesRegex(ValueError, "map-only compositor rejects character"):
            compose(bg, timeline, Path("."), {"ACTOR_A": {"rig_base": sprite}}, [0.6] * 60, 30, meta)

    def test_expressive_emotions_produce_distinct_faces(self) -> None:
        from engine.character_design import EMOTION_LIBRARY
        path = self.root / "episodes/EP_VISUAL_2_0/characters/ACTOR_A/rig_base.png"
        with Image.open(path) as sprite:
            renders = {}
            for emo_name in ("neutral", "shocked", "happy", "angry"):
                c = Image.new("RGBA", (300, 450), (0, 0, 0, 0))
                render_animated_character(
                    c, sprite, 150, 400, 100, "idle", None, 0.0, 0.0, "right",
                    frame=0, fps=30, amplitude=0.0, profile=self.profile,
                    emotion_override=EMOTION_LIBRARY[emo_name],
                )
                renders[emo_name] = np.array(c)

            # Compare neutral vs shocked face differences
            diff_shocked = np.abs(renders["neutral"].astype(np.int16) - renders["shocked"].astype(np.int16))
            self.assertGreater(int((diff_shocked > 20).sum()), 50, "shocked emotion must visibly alter face from neutral")

            # Compare neutral vs angry face differences
            diff_angry = np.abs(renders["neutral"].astype(np.int16) - renders["angry"].astype(np.int16))
            self.assertGreater(int((diff_angry > 20).sum()), 40, "angry emotion must visibly alter face from neutral")

    def test_personality_profiles_alter_poses(self) -> None:
        from engine.character_design import PersonalityProfile
        from engine.character_animator import _action_pose_params
        p_normal = _action_pose_params("idle", 0.0, 0, 30, 0.0, self.profile["animation"],
                                       PersonalityProfile(idle_stance="relaxed"))
        p_confident = _action_pose_params("idle", 0.0, 0, 30, 0.0, self.profile["animation"],
                                         PersonalityProfile(idle_stance="confident"))
        self.assertNotEqual(p_normal["torso_lean"], p_confident["torso_lean"],
                            "confident personality should have different lean than relaxed")



if __name__ == "__main__":
    unittest.main()
