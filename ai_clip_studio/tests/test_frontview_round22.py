"""Round 22: front-facing shots hold, and front-view arms follow
the rig.

CHARACTER_VIEW is a shot key (front / three_quarter / profile /
back); the renderer already honoured it as the resolve_view
default, only the parser key was missing. Front-view arms used
to be fixed hanging offsets that ignored every gesture; they now
project the rig's hand motion onto the frontal plane (height
from the rig, forward extension as lateral spread) while the
legs stay synthetic.
"""
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from ai_clip_studio.animation.rig import Stickman
from ai_clip_studio.animation import primitives as prim
from ai_clip_studio.animation.character_art import draw_character_v4
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

AGENT = Path(__file__).resolve().parent.parent.parent
BG = (120, 130, 150)
GY = 679.0


def _char():
    ch = Stickman(height=560, name="front_test", hat=None,
                  moustache=False)
    ch.suit = "#172033"
    ch.set_pose(root_x=960.0, root_y=GY, facing=1, torso_lean=0.0,
                head_look=0.0, bob=0.0)
    return ch


def _draw_front(fn):
    """Pose the rig with fn(t) at its best frame, draw front view,
    return (ink mask, joints). Ink = dark pixels on the
    contrasting background."""
    ch = _char()
    fn(ch, 2.0)
    img = Image.new("RGB", (1920, 1080), BG)
    d = ImageDraw.Draw(img)
    joints = draw_character_v4(d, ch, expression="neutral",
                               view="front")
    arr = np.asarray(img).astype(int).sum(axis=2)
    return arr < 200, joints


def _idle(ch, dur):
    prim.idle(ch, dur, GY)(1.0)


def _wave_peak(ch, dur):
    # Sample the wave; keep the frame with the highest right hand.
    fn = prim.wave(ch, dur)
    best, best_y = None, None
    for i in range(25):
        fn(i * 0.08)
        y = ch.joints()["hand_r"][1]
        if best_y is None or y < best_y:
            best_y, best = y, dict(ch.pose)
    ch.pose.update(best)


def _punch_contact(ch, dur):
    fn = prim.punch(ch, (1250.0, GY - 200.0), dur)
    fn(0.45 * dur)


class TestCharacterViewKey(unittest.TestCase):
    def test_parser_accepts_and_records(self):
        text = (AGENT / "examples"
                / "loop_test_02_brass_key.studio.md").read_text()
        lines = text.split("\n")
        for i, ln in enumerate(lines):
            if ln.startswith("SHOT: SC01_SH01"):
                lines.insert(i + 1, "CHARACTER_VIEW: front")
                break
        doc = parse_studio_script_v1("\n".join(lines))
        self.assertTrue(doc.is_valid)
        shot = doc.to_dict()["scenes"][0]["shots"][0]
        self.assertEqual(shot["fields"].get("CHARACTER_VIEW"), "front")

    def test_adapter_carries_view_to_directives(self):
        text = (AGENT / "examples"
                / "loop_test_02_brass_key.studio.md").read_text()
        lines = text.split("\n")
        for i, ln in enumerate(lines):
            if ln.startswith("SHOT: SC01_SH01"):
                lines.insert(i + 1, "CHARACTER_VIEW: front")
                break
        pkg = adapt_document(parse_studio_script_v1("\n".join(lines)))
        directives = {d["shot_id"]: d.get("character_view")
                      for d in pkg["shot_directives"]}
        self.assertEqual(directives["SC01_SH01"], "front")
        # Round 23: SC06_SH03 declares CHARACTER_VIEW: front in
        # the script itself (the delivered front-view shot), so
        # it is exempt from the "all others None" check.
        self.assertEqual(directives["SC06_SH03"], "front")
        for shot_id, view in directives.items():
            if shot_id not in ("SC01_SH01", "SC06_SH03"):
                self.assertIsNone(view)


class TestFrontViewArms(unittest.TestCase):
    def test_wave_raises_hand_in_front_view(self):
        idle_ink, _ = _draw_front(_idle)
        wave_ink, joints = _draw_front(_wave_peak)
        sh_y = joints["shoulder"][1]
        head_top = joints["head"][1] - 95.0
        # Lateral to the head, above the shoulder: the raised arm
        # crosses this region only while waving.
        region = np.s_[int(head_top) - 20:int(sh_y) - 30, 1070:1300]
        self.assertEqual(int(idle_ink[region].sum()), 0)
        self.assertGreater(int(wave_ink[region].sum()), 200)

    def test_reach_spreads_hand_in_front_view(self):
        idle_ink, _ = _draw_front(_idle)
        punch_ink, joints = _draw_front(_punch_contact)
        sh_y = int(joints["shoulder"][1])
        band = np.s_[sh_y - 50:sh_y + 150, 1010:1500]
        idle_right = int(np.where(idle_ink[band].any(axis=0))[0].max())
        punch_right = int(np.where(punch_ink[band].any(axis=0))[0].max())
        self.assertGreater(punch_right, idle_right + 40)

    def test_idle_hands_stay_near_body(self):
        ink, joints = _draw_front(_idle)
        sh_y = int(joints["shoulder"][1])
        band = np.s_[sh_y - 50:sh_y + 150, 1010:1500]
        cols = np.where(ink[band].any(axis=0))[0]
        # The hanging hand stays close: no ink beyond the old
        # 0.11H spread plus a small sway margin.
        self.assertLess(int(cols.max()), int(0.11 * 560) + 90)
