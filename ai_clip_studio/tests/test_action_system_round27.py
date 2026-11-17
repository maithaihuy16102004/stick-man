"""Action-system phase 2 (Round 27): classifier coverage, clause
splits, veto preservation, primitive existence, knockback and
pairings.

Classifier cases are pinned from a live probe (2026-11-17): every
(EN, VN) pair below compiled to the expected type on the day it
was written. The probe also found 6 rule gaps, fixed in
action_compiler.py with justification comments there:
  * APPEAR gained bare "xuất hiện" (was vetoed as ENVIRONMENT),
  * ROLL gained directional "rolls across/along/on/down" phrases
    (bare "rolls" stays excluded: eyes/sleeves),
  * SPIN_PROP gained "xoay cây gậy/kiếm",
  * BALANCE gained pronoun variants ("regains her balance"),
  * PUSH gained _PUSH_EXCLUSIONS ("đẩy trượt" -> SLIDE),
  * HAND_OVER gained flip exclusions ("flips her hand over" is a
    flip, not a handover) + FLIP_HAND gained "flips his/her hand".
Known gap (not fixed: would need transitive-target awareness in
the rule loop): "Ana freezes Ben" classifies FREEZE on Ana
instead of IMMOBILIZE; the designed path is an IMMOBILIZE
sentence, which pairs FREEZE onto the target.
"""
from __future__ import annotations

import unittest

from ai_clip_studio.action_compiler import (
    PRIMITIVE_MAP, _classify, _normalize, compile_actions,
)
from ai_clip_studio.animation.primitives import (
    PRIMITIVES, Stickman, hit_react, standing,
)
from ai_clip_studio.product_renderer import (
    _LOCOMOTION_STEP_PX, _shrink_scale_at, _spin_angle_at,
    _swept_x_for_actor,
)
from ai_clip_studio.tests.test_action_compiler import (
    _package, _scene,
)


def _compile_one(text):
    pkg = _package([_scene("SC01_SH01", [text])])
    return compile_actions(pkg, {})


class TestPhase2Classification(unittest.TestCase):
    CASES = [
        ("Ana jumps over the rock.", "JUMP"),
        ("Ana nhảy qua tảng đá.", "JUMP"),
        ("Ana does a somersault.", "SOMERSAULT"),
        ("Ana lộn nhào một vòng.", "SOMERSAULT"),
        ("Ana rolls across the floor.", "ROLL"),
        ("Ana lăn trên sàn.", "ROLL"),
        ("Ana climbs the stairs.", "CLIMB"),
        ("Ana leo lên cầu thang.", "CLIMB"),
        ("Ana flies into the sky.", "FLY"),
        ("Ana bay lên trời.", "FLY"),
        ("Ana rides the cloud.", "RIDE"),
        ("Ana cưỡi mây.", "RIDE"),
        ("Ana steps back.", "STEP_BACK"),
        ("Ana lùi lại một bước.", "STEP_BACK"),
        ("Ana retreats from Ben.", "RETREAT"),
        ("Ana rút lui khỏi Ben.", "RETREAT"),
        ("Ana trips on the stone.", "TRIP"),
        ("Ana vấp phải hòn đá.", "TRIP"),
        ("Ana falls to the ground.", "FALL"),
        ("Ana ngã xuống đất.", "FALL"),
        ("Ana staggers forward.", "STAGGER"),
        ("Ana loạng choạng bước tới.", "STAGGER"),
        ("Ana leads Ben inside.", "LEAD"),
        ("Ana dẫn Ben vào nhà.", "LEAD"),
        ("Ana headbutts Ben.", "HEADBUTT"),
        ("Ana húc đầu vào Ben.", "HEADBUTT"),
        ("Ana pushes Ben away.", "PUSH"),
        ("Ana đẩy Ben ra.", "PUSH"),
        ("Ana grabs Ben's arm.", "GRAB"),
        ("Ana tóm lấy tay Ben.", "GRAB"),
        ("Ana grapples with Ben.", "GRAPPLE"),
        ("Ana vật lộn với Ben.", "GRAPPLE"),
        ("Ana immobilizes Ben.", "IMMOBILIZE"),
        ("Ana freezes in place.", "FREEZE"),
        ("Ana transforms into a bird.", "TRANSFORM"),
        ("Ana biến thành một con chim.", "TRANSFORM"),
        ("Ana vanishes into thin air.", "VANISH"),
        ("Ana biến mất không dấu vết.", "VANISH"),
        ("Ana appears behind Ben.", "APPEAR"),
        ("Ana xuất hiện sau lưng Ben.", "APPEAR"),
        ("Ana shrinks the staff.", "SHRINK_PROP"),
        ("Ana thu nhỏ cây gậy.", "SHRINK_PROP"),
        ("Ana eats the peach.", "EAT"),
        ("Ana ăn quả đào.", "EAT"),
        ("Ana drinks the water.", "DRINK"),
        ("Ana uống nước.", "DRINK"),
        ("Ana pours tea into the cup.", "POUR"),
        ("Ana rót trà vào chén.", "POUR"),
        ("Ana sweeps the floor.", "SWEEP"),
        ("Ana quét sân.", "SWEEP"),
        ("Ana slides the box across the floor.", "SLIDE"),
        ("Ana đẩy trượt chiếc hộp.", "SLIDE"),
        ("Ana taps the door.", "TAP"),
        ("Ana gõ cửa.", "TAP"),
        ("Ana gently touches Ben's shoulder.", "GENTLE_TOUCH"),
        ("Ana khẽ chạm vào vai Ben.", "GENTLE_TOUCH"),
        ("Ana traces a circle in the dust.", "TRACE"),
        ("Ana vẽ một vòng tròn trên cát.", "TRACE"),
        ("Ana grinds the herbs.", "GRIND"),
        ("Ana giã thuốc.", "GRIND"),
        ("Ana stirs the pot.", "STIR"),
        ("Ana khuấy nồi cháo.", "STIR"),
        ("Ana spins the staff.", "SPIN_PROP"),
        ("Ana xoay cây gậy.", "SPIN_PROP"),
        ("Ana scratches his back.", "SCRATCH"),
        ("Ana gãi lưng.", "SCRATCH"),
        ("Ana wipes her face.", "WIPE"),
        ("Ana lau mặt.", "WIPE"),
        ("Ana brushes dust off his robe.", "BRUSH_OFF"),
        ("Ana phủi bụi trên áo.", "BRUSH_OFF"),
        ("Ana bows deeply.", "BOW"),
        ("Ana cúi lạy.", "BOW"),
        ("Ana kneels down.", "KNEEL"),
        ("Ana quỳ xuống.", "KNEEL"),
        ("Ana folds her arms.", "FOLD_ARMS"),
        ("Ana khoanh tay.", "FOLD_ARMS"),
        ("Ana puts her hands on her hips.", "HANDS_ON_HIPS"),
        ("Ana chống nạnh.", "HANDS_ON_HIPS"),
        ("Ana laughs loudly.", "LAUGH"),
        ("Ana cười lớn.", "LAUGH"),
        ("Ana cries softly.", "CRY"),
        ("Ana khóc thầm.", "CRY"),
        ("Ana lies down on the bed.", "LIE_DOWN"),
        ("Ana nằm xuống giường.", "LIE_DOWN"),
        ("Ana cheers with joy.", "CHEER"),
        ("Ana reo hò vui mừng.", "CHEER"),
        ("Ana examines the map closely.", "EXAMINE"),
        ("Ana quan sát kỹ tấm bản đồ.", "EXAMINE"),
        ("Ana reads the letter.", "READ"),
        ("Ana đọc bức thư.", "READ"),
        ("Ana gestures toward the door.", "GESTURE"),
        ("Ana ra hiệu về phía cửa.", "GESTURE"),
        ("Ana counts with her fingers.", "COUNT"),
        ("Ana đếm trên đầu ngón tay.", "COUNT"),
        ("Ana surrounds Ben with the guards.", "SURROUND"),
        ("Ana vây quanh Ben.", "SURROUND"),
        ("Ana adjusts her robe.", "ADJUST"),
        ("Ana chỉnh lại áo.", "ADJUST"),
        ("Ana regains her balance.", "BALANCE"),
        ("Ana lấy lại thăng bằng.", "BALANCE"),
        ("Ana swallows hard.", "SWALLOW"),
        ("Ana nuốt nước bọt.", "SWALLOW"),
        ("Ana flips her hand over.", "FLIP_HAND"),
        ("Ana lật bàn tay.", "FLIP_HAND"),
    ]

    def test_verb_mappings(self):
        for text, expected in self.CASES:
            with self.subTest(text=text):
                events, unsupported = _compile_one(text)
                # The main event comes first; pairing verbs
                # (GRAPPLE, IMMOBILIZE, strikes) append a paired
                # reaction event after it -- asserted separately
                # in TestPairings.
                self.assertGreaterEqual(len(events), 1, unsupported)
                self.assertEqual(events[0]["action_type"], expected)


class TestPhase2Guards(unittest.TestCase):
    def test_eye_roll_and_sleeves_are_not_rolls(self):
        for text, expected in [
                ("Ana rolls her eyes.", "FACE_SHIFT"),
                ("Ana rolls up her sleeves.", "ADJUST")]:
            with self.subTest(text=text):
                events, _ = _compile_one(text)
                self.assertEqual(events[0]["action_type"], expected)

    def test_handover_survives_the_flip_exclusion(self):
        for text in ("Ana đưa sổ cho Ben.",
                     "Ben hands the letter to Ana."):
            with self.subTest(text=text):
                events, _ = _compile_one(text)
                self.assertEqual(events[0]["action_type"], "HAND_OVER")

    def test_count_on_stays_excluded(self):
        # "count on" = rely on, never the COUNT beat (the trap the
        # _COUNT_EXCLUSIONS table exists for).
        events, unsupported = _compile_one("Ana counts on Ben.")
        self.assertEqual(events, [])
        self.assertEqual(len(unsupported), 1)

    def test_smoke_appearing_stays_environment(self):
        events, _ = _compile_one("Khói xuất hiện trên bầu trời.")
        self.assertEqual(events, [])

    def test_crack_still_wins_over_appear(self):
        events, _ = _compile_one(
            "Ana xuất hiện vết nứt trên tường.")
        self.assertEqual(events[0]["action_type"], "CRACK")

    def test_camera_scoping_survives(self):
        # "looks at the camera" is a gaze, never a camera veto.
        events, _ = _compile_one("Ana looks at the camera.")
        self.assertEqual(events[0]["action_type"], "LOOK_AT")

    def test_meta_note_veto_survives(self):
        events, _ = _compile_one(
            "Không mô tả trực diện hành động nuốt trẻ em.")
        self.assertEqual(events, [])

    def test_display_verbs_stay_unsupported(self):
        events, _ = _compile_one("The title appears on screen.")
        self.assertEqual(events, [])

    def test_stone_subjects_never_lie_down(self):
        # Steal #9: bare "nằm" (LIE_DOWN) claimed stone subjects.
        # Pinned at the _classify level: the veto must fire before
        # any actor reasoning.
        for text in ("Viên đá nằm trên đe.",
                     "Tảng đá nằm bên đường.",
                     "Hòn đá nằm dưới gốc cây."):
            with self.subTest(text=text):
                got = _classify(_normalize(text), {})[0]
                self.assertIsNone(got)

    def test_intersections_are_not_falls(self):
        # Steal #10: "ngã ba/tư" are road junctions. Standing at
        # one is IDLE, never FALL.
        for text in ("An đứng giữa ngã ba phố.",
                     "An đứng ở ngã tư đường."):
            with self.subTest(text=text):
                got = _classify(_normalize(text), {})[0]
                self.assertEqual(got, "IDLE")

    def test_wukong_gesture_phrases(self):
        # Round-27 coverage additions, pinned from the V4 script:
        # "indicates PROP" is a point, "raises open hand" is a
        # raise, bare "reacts" is the reaction beat.
        for text, want in [
                ("Ana indicates the appointment.", "POINT"),
                ("Ana raises open hand.", "RAISE_HAND"),
                ("Ana reacts.", "REACT")]:
            with self.subTest(text=text):
                got = _classify(_normalize(text), {})[0]
                self.assertEqual(got, want)


class TestQuantifierStripVeto(unittest.TestCase):
    """Round-27 steal #8: bare "xuất hiện" (APPEAR) stole
    inanimate-subject sentences whose leading quantifier hid the
    subject from the sentence-initial veto ("Năm chiếc nôi...",
    "Ba biểu tượng..."). The veto now checks both the raw
    sentence and the quantifier-stripped head -- both forms are
    needed, because stripping hides classifier-led subjects
    ("hòn đá" -> "đá ...").

    Pinned at the _classify level: the compile harness only knows
    Ana/Ben, so Zeus names would fail role resolution even when
    classification is right.
    """

    STEALS = [
        "Hòn đá bọc khăn xuất hiện trở lại bằng hiệu ứng phép thuật.",
        "Một hình ảnh tiên tri cách điệu xuất hiện phía sau.",
        "Năm chiếc nôi xuất hiện lần lượt.",
        "Ba biểu tượng xuất hiện: bầu trời, biển cả và âm phủ.",
        "Một tia điện nhỏ xuất hiện trên ngón tay rồi tắt.",
    ]

    FAITHFUL = [
        "Cronus xuất hiện trong hình ảnh bóng đổ cách điệu.",
        "Năm vị thần lần lượt xuất hiện.",
        "Ba Cyclopes xuất hiện trong vùng sáng.",
        "Hades xuất hiện lại phía sau họ.",
        "Các Titan xuất hiện trên sườn núi.",
        "Những bóng dáng khổng lồ xuất hiện sau song sắt.",
    ]

    def test_inanimate_subjects_stay_unsupported(self):
        for text in self.STEALS:
            with self.subTest(text=text):
                got = _classify(_normalize(text), {})[0]
                self.assertIsNone(got)

    def test_character_subjects_still_appear(self):
        for text in self.FAITHFUL:
            with self.subTest(text=text):
                got = _classify(_normalize(text), {})[0]
                self.assertEqual(got, "APPEAR")


class TestClauseSplits(unittest.TestCase):
    def test_run_and_hold_splits(self):
        events, _ = _compile_one(
            "Ana chạy tới cửa và cầm lấy bức thư.")
        types = [e["action_type"] for e in events]
        self.assertIn("RUN", types)
        # "cầm lấy" is a pick-up, not a hold: the letter is taken,
        # not already held.
        self.assertIn("PICK_UP", types)

    def test_jump_then_grab_splits(self):
        events, _ = _compile_one(
            "Ana jumps over the rock and grabs the rope.")
        types = [e["action_type"] for e in events]
        self.assertIn("JUMP", types)
        self.assertIn("GRAB", types)


class TestPrimitiveExistence(unittest.TestCase):
    # Combat verbs live on the separate combat dispatch path in
    # the renderer, not in PRIMITIVES (see test_dead_primitive_
    # wiring, which proves _event_fn handles every mapped
    # primitive including these). face_only is an expression-only
    # pseudo-primitive with no factory.
    COMBAT_PATH = {"punch", "kick", "slash", "thrust", "throw_prop",
                   "fire_ranged", "block", "dodge", "charge",
                   "hit_react"}

    def test_every_mapped_primitive_exists_and_runs(self):
        mapped = {v[0] for v in PRIMITIVE_MAP.values()}
        mapped -= {"face_only", "hand_over"}
        mapped -= self.COMBAT_PATH
        for prim in sorted(mapped):
            with self.subTest(primitive=prim):
                self.assertIn(prim, PRIMITIVES)


class TestKnockback(unittest.TestCase):
    def _char(self):
        char = Stickman(height=560, name="T")
        standing(char, 500.0, 900.0)
        return char

    def test_zero_knockback_is_in_place(self):
        char = self._char()
        fn = hit_react(char, 0.6, from_x=300.0)
        fn(0.6)
        self.assertAlmostEqual(char.pose["root_x"], 500.0, places=6)

    def test_knockback_travels_and_holds(self):
        char = self._char()
        fn = hit_react(char, 0.6, from_x=300.0, knockback_px=70.0)
        fn(0.3)
        mid = char.pose["root_x"]
        fn(0.6)
        end = char.pose["root_x"]
        # Attacker on the left (300 < 500): shoved right, and the
        # displacement HOLDS at the end (travelling knockback).
        self.assertGreater(mid, 500.0)
        self.assertAlmostEqual(end, 570.0, places=6)

    def test_knockback_direction_follows_the_attacker(self):
        char = self._char()
        fn = hit_react(char, 0.6, from_x=800.0, knockback_px=40.0)
        fn(0.6)
        self.assertAlmostEqual(char.pose["root_x"], 460.0, places=6)


class TestSweptReplay(unittest.TestCase):
    def _window(self, primitive, params=None):
        return (0.0, 1.0, {"required_pose": {
            "primitive": primitive, "params": params or {}}})

    def test_step_back_replay_multiplies_steps(self):
        windows = [self._window("step_back", {"steps": 3,
                                              "retreat": True})]
        lo, hi = _swept_x_for_actor(windows, 500.0, 1)
        # 3 steps x 90 px, retreating against direction 1.
        self.assertAlmostEqual(lo, 230.0)
        self.assertAlmostEqual(hi, 500.0)

    def test_hit_react_replay_widens_by_knockback(self):
        windows = [self._window("hit_react",
                                {"knockback_px": 70.0})]
        lo, hi = _swept_x_for_actor(windows, 500.0, 1)
        self.assertAlmostEqual(lo, 430.0)
        self.assertAlmostEqual(hi, 570.0)

    def test_mover_steps_are_registered(self):
        for prim, step in [("jump_leap", 260.0), ("somersault", 240.0),
                           ("roll_tumble", 220.0), ("climb_steps", 200.0),
                           ("fly_hover", 340.0), ("ride_prop", 340.0),
                           ("stagger_walk", 240.0), ("lead_walk", 320.0),
                           ("surround_stance", 200.0)]:
            with self.subTest(primitive=prim):
                self.assertEqual(_LOCOMOTION_STEP_PX[prim], step)


class TestPropTracks(unittest.TestCase):
    def test_shrink_scale_eases_and_holds(self):
        windows = [(10.0, 11.0)]
        self.assertEqual(_shrink_scale_at(windows, 9.0), 1.0)
        mid = _shrink_scale_at(windows, 10.5)
        self.assertGreater(mid, 0.15)
        self.assertLess(mid, 1.0)
        self.assertAlmostEqual(_shrink_scale_at(windows, 11.0), 0.15)
        self.assertAlmostEqual(_shrink_scale_at(windows, 99.0), 0.15)

    def test_spin_angle_revolutions(self):
        windows = [(10.0, 11.0)]
        self.assertIsNone(_spin_angle_at(windows, 9.0))
        self.assertIsNone(_spin_angle_at(windows, 12.0))
        self.assertAlmostEqual(_spin_angle_at(windows, 10.0), 0.0)
        self.assertAlmostEqual(_spin_angle_at(windows, 10.5), 630.0)
        self.assertAlmostEqual(_spin_angle_at(windows, 11.0), 1260.0)


class TestPairings(unittest.TestCase):
    def test_strike_pairs_knockback_reaction(self):
        events, _ = _compile_one("Ana punches Ben.")
        reacts = [e for e in events
                  if e["action_type"] == "HIT_REACT"]
        self.assertEqual(len(reacts), 1)
        params = reacts[0]["required_pose"]["params"]
        self.assertEqual(params.get("knockback_px"), 40.0)
        self.assertEqual(reacts[0]["actor_id"], "CHAR_BEN")

    def test_immobilize_pairs_freeze(self):
        events, _ = _compile_one("Ana immobilizes Ben.")
        freezes = [e for e in events if e["action_type"] == "FREEZE"]
        self.assertEqual(len(freezes), 1)
        self.assertEqual(freezes[0]["actor_id"], "CHAR_BEN")

    def test_grapple_pairs_grappled(self):
        events, _ = _compile_one("Ana grapples with Ben.")
        held = [e for e in events if e["action_type"] == "GRAPPLED"]
        self.assertEqual(len(held), 1)
        self.assertEqual(held[0]["actor_id"], "CHAR_BEN")


if __name__ == "__main__":
    unittest.main()
