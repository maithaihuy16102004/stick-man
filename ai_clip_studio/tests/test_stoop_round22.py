"""Round 22: resting elder stoop.

Posture derives from BODY_TYPE markers only (never age alone),
rides the rig as a geometry bias (lean_bias/look_bias in
joints()), and survives every primitive form -- a pose overlay
cannot do this (r22_stoop_probe.py: nod/look_at write one
channel, sit_down/carry_bag write neither, wave/shield/hammer
blend from the incoming pose).
"""
import unittest
from pathlib import Path

from ai_clip_studio.animation.rig import Stickman
from ai_clip_studio.animation import primitives as prim
from ai_clip_studio.animation.character_art import head_orientation_angle
from ai_clip_studio.product_renderer import map_character
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document
from ai_clip_studio.trait_derivation import _posture

AGENT = Path(__file__).resolve().parent.parent.parent
GY = 500.0


class TestPostureDerivation(unittest.TestCase):
    def test_markers(self):
        for text in ("Small, bent back", "bent back", "stooped",
                     "hunched", "lưng còng", "lưng gù",
                     "khom lưng", "bà già còng"):
            with self.subTest(text=text):
                self.assertEqual(_posture(text), "stooped")

    def test_no_markers(self):
        for text in ("", "Small, energetic", "Stocky, broad shoulders",
                     "72 years old", "Tall and upright", "Small"):
            with self.subTest(text=text):
                self.assertEqual(_posture(text), "upright")


class TestRigBias(unittest.TestCase):
    def test_defaults_zero(self):
        rig = Stickman(height=560)
        self.assertEqual(rig.lean_bias, 0.0)
        self.assertEqual(rig.look_bias, 0.0)

    def test_bias_equals_pose_offset(self):
        # Geometry with a bias == geometry with the same values in
        # the pose: the bias is exactly a resting-posture offset.
        biased = Stickman(height=560, lean_bias=0.16, look_bias=-0.16)
        plain = Stickman(height=560)
        for rig in (biased, plain):
            rig.pose.update({"root_x": 500.0, "root_y": GY,
                             "facing": 1, "torso_lean": 0.12,
                             "head_look": 0.05})
        plain.pose["torso_lean"] = 0.28
        plain.pose["head_look"] = -0.11
        self.assertEqual(biased.joints(), plain.joints())

    def test_head_angle_compensated(self):
        rig = Stickman(height=560, lean_bias=0.16, look_bias=-0.16)
        rig.pose.update({"torso_lean": 0.12, "head_look": 0.0})
        self.assertAlmostEqual(head_orientation_angle(rig), 0.12)

    def test_stoop_survives_all_primitive_forms(self):
        # Nod writes look only, sit_down writes neither, wave
        # blends from the incoming pose: the shoulder must stay
        # forward of the unbiased twin at every sample, and the
        # head angle must match the twin exactly (full look
        # compensation) at every sample.
        def _pair(factory):
            a = Stickman(height=560, lean_bias=0.16, look_bias=-0.16)
            b = Stickman(height=560)
            for rig in (a, b):
                rig.pose.update({"root_x": 500.0, "root_y": GY,
                                 "ground_y": GY, "facing": 1})
            return a, factory(a), b, factory(b)

        cases = [
            ("nod", lambda c: prim.nod(c, 2.0)),
            ("sit_down", lambda c: prim.sit_down(c, 2.0, GY)),
            ("wave", lambda c: prim.wave(c, 2.0)),
            ("idle", lambda c: prim.idle(c, 2.0, GY)),
            ("shield", lambda c: prim.shield(c, 2.0)),
        ]
        for name, factory in cases:
            with self.subTest(primitive=name):
                a, fa, b, fb = _pair(factory)
                for i in range(9):
                    t = i * 0.25
                    fa(t)
                    fb(t)
                    ja, jb = a.joints(), b.joints()
                    self.assertGreater(
                        ja["shoulder"][0], jb["shoulder"][0])
                    self.assertAlmostEqual(
                        head_orientation_angle(a),
                        head_orientation_angle(b), places=9)


class TestMapCharacterStoop(unittest.TestCase):
    def test_stooped_char_gets_bias(self):
        rig = map_character(
            {"name": "Ba Tu Test", "template": "elderly",
             "posture": "stooped", "stature": 0.85,
             "body_variant": "standard"},
            index=0, height_px=783)
        self.assertEqual(rig.lean_bias, 0.16)
        self.assertEqual(rig.look_bias, -0.16)

    def test_upright_char_no_bias(self):
        rig = map_character(
            {"name": "An Test", "template": "female",
             "posture": "upright", "stature": 1.0,
             "body_variant": "standard"},
            index=0, height_px=783)
        self.assertEqual(rig.lean_bias, 0.0)
        self.assertEqual(rig.look_bias, 0.0)


class TestAdapterPassthrough(unittest.TestCase):
    def test_loop02_postures(self):
        text = (AGENT / "examples" / "loop_test_02_brass_key.studio.md"
                ).read_text()
        doc = parse_studio_script_v1(text)
        self.assertTrue(doc.is_valid)
        pkg = adapt_document(doc)
        got = {c["name"]: c.get("posture") for c in pkg["characters"]}
        self.assertEqual(got["Bà Tư"], "stooped")
        for name in ("An", "Bé Tí", "Chú Sáu"):
            self.assertEqual(got[name], "upright")
