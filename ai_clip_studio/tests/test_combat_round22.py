"""Combat / action system tests (Round 22, Mai order 2026-11-16).

Covers the four wired systems: the compiler's combat verbs (VN+EN)
with the Vietnamese homonym traps, the strike primitives' joint
trajectories, the hit-react pairing rules, the prop machine's THROW /
weapon states, and the renderer's combat dispatch + framing.
"""
from __future__ import annotations

import math
import unittest

from ai_clip_studio.action_compiler import (
    ACTION_TYPES, PRIMITIVE_MAP, _classify, _normalize, compile_actions,
)
from ai_clip_studio.animation.primitives import (
    COMBAT_CONTACT_U, COMBAT_STRIKE_PRIMITIVES,
)
from ai_clip_studio.animation import primitives as prim
from ai_clip_studio.animation.rig import Stickman, plant_feet
from ai_clip_studio.animation.primitives import standing
from ai_clip_studio.product_renderer import (
    _anchor_tier_for_shot, _event_fn, _shot_has_locomotion,
    _swept_x_for_actor,
)
from ai_clip_studio.prop_system import PropStateMachine


def _package(scenes):
    return {
        "characters": [
            {"id": "CHAR_ANA", "name": "Ana", "gender": "female",
             "template": "female", "voice_id": "V_Ana"},
            {"id": "CHAR_BEN", "name": "Ben", "gender": "male",
             "template": "male", "voice_id": "V_Ben"},
        ],
        "props": [
            {"id": "prop_rock", "name": "rock", "kind": "stone",
             "owner": ""},
            {"id": "prop_sword", "name": "sword", "kind": "sword",
             "owner": ""},
        ],
        "scenes": scenes,
    }


def _scene(scene_id, shot_id, actions):
    return {
        "id": scene_id,
        "location_id": "LOC_FIELD",
        "shots": [{
            "id": shot_id, "camera": "MEDIUM",
            "action": " ".join(actions), "expression": "",
        }],
        "v1_scene": {
            "id": scene_id,
            "shots": [{
                "id": shot_id, "camera": "MEDIUM", "expression": "",
                "fields": {"ACTION": list(actions)},
            }],
        },
    }


def _mk(x=500, facing=1, h=560):
    c = Stickman(height=h, name="t")
    c.set_pose(root_x=x, root_y=679, facing=facing)
    plant_feet(c, 679)
    return c


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


class TestCombatClassification(unittest.TestCase):
    def _type(self, sentence):
        got, _cat, _notes, _info = _classify(_normalize(sentence), {})
        return got

    def test_vietnamese_combat_verbs(self):
        cases = {
            "Ana đấm Ben.": "PUNCH",
            "Ana đánh nhau với Ben.": "PUNCH",
            "Ana đá vào Ben.": "KICK",
            "Ana tung cước.": "KICK",
            "Ana chém xuống.": "SLASH",
            "Ana vung kiếm.": "SLASH",
            "Ana đâm kiếm tới.": "THRUST",
            "Ana ném đá về phía Ben.": "THROW",
            "Ana quăng mạnh hòn đá.": "THROW",
            "Ben đỡ đòn.": "BLOCK",
            "Ben chặn đòn.": "BLOCK",
            "Ben né sang một bên.": "DODGE",
            "Ben lách người tránh.": "DODGE",
            "Ana lao tới.": "CHARGE",
            "Ana xông vào.": "CHARGE",
            "Ana phóng tia sét về phía Ben.": "FIRE",
            "Ana bắn tên.": "FIRE",
        }
        for sentence, want in cases.items():
            with self.subTest(sentence=sentence):
                self.assertEqual(self._type(sentence), want)

    def test_english_combat_verbs(self):
        cases = {
            "Ana punches Ben.": "PUNCH",
            "Ana kicks Ben.": "KICK",
            "Ana slashes with her sword.": "SLASH",
            "Ana stabs Ben.": "THRUST",
            "Ana throws a rock.": "THROW",
            "Ben blocks the blow.": "BLOCK",
            "Ben dodges aside.": "DODGE",
            "Ana charges forward.": "CHARGE",
            "Ana shoots an arrow.": "FIRE",
        }
        for sentence, want in cases.items():
            with self.subTest(sentence=sentence):
                self.assertEqual(self._type(sentence), want)

    def test_homonym_traps_stay_unharmed(self):
        # "đá" (stone) never compiles to KICK; "chém gió" (chatting)
        # never compiles to SLASH; "đánh rơi" (drop) stays RELEASE;
        # the defensive shield stays SHIELD; bare "vung tay" (arm
        # swing) stays unclassified -- it names no strike.
        self.assertEqual(self._type("Linh nhặt viên đá lên."),
                         "KNEEL_PICK")
        self.assertEqual(self._type("Viên đá nứt ra."), "CRACK")
        self.assertIsNone(self._type("Viên đá nằm trên đe."))
        self.assertEqual(self._type("An ngồi chém gió với bạn."),
                         "SIT_DOWN")
        self.assertEqual(self._type("An đánh rơi chìa khóa."),
                         "RELEASE")
        self.assertEqual(
            self._type("Ông Ba giơ khiên chắn cho Bé Nam."), "SHIELD")
        self.assertIsNone(self._type("Vung tay."))

    def test_combat_verbs_are_mapped(self):
        for action_type in ("PUNCH", "KICK", "SLASH", "THRUST", "THROW",
                            "BLOCK", "DODGE", "CHARGE", "FIRE",
                            "HIT_REACT"):
            self.assertIn(action_type, ACTION_TYPES)
            self.assertIn(action_type, PRIMITIVE_MAP)


class TestCombatContactTable(unittest.TestCase):
    def test_contact_table_covers_strike_primitives(self):
        for primitive in COMBAT_STRIKE_PRIMITIVES:
            self.assertIn(primitive, COMBAT_CONTACT_U)
        for primitive, frac in COMBAT_CONTACT_U.items():
            self.assertTrue(0.0 < frac < 1.0)
            self.assertTrue(callable(getattr(prim, primitive)),
                            primitive)
        self.assertEqual(COMBAT_CONTACT_U["throw_prop"], 0.55)


class TestCombatPrimitives(unittest.TestCase):
    def test_punch_reaches_target_and_leans(self):
        c = _mk()
        shoulder = c.joints()["shoulder"]
        target = (shoulder[0] + 150, shoulder[1] + 60)
        fn = prim.punch(c, target, 0.9)
        fn(0.45 * 0.9)
        self.assertLess(_dist(c.joints()["hand_r"], target), 12)
        self.assertGreater(c.pose["torso_lean"], 0.10)

    def test_punch_turns_toward_a_target_behind(self):
        c = _mk()
        shoulder = c.joints()["shoulder"]
        fn = prim.punch(c, (shoulder[0] - 150, shoulder[1] + 60), 0.9)
        fn(0.10)
        mid_turn = c.pose["turn_u"]
        fn(0.9)
        self.assertTrue(0.0 < mid_turn < 1.0)
        self.assertEqual(c.pose["facing"], -1)

    def test_kick_chambers_reaches_and_replants(self):
        c = _mk()
        joints0 = c.joints()
        support0 = joints0["foot_l"]
        target = (joints0["hip"][0] + 170, joints0["hip"][1] - 40)
        fn = prim.kick(c, target, 1.0, leg="r")
        fn(0.30)
        self.assertLess(c.joints()["foot_r"][1],
                        joints0["foot_r"][1] - 30)
        fn(0.50)
        self.assertLess(_dist(c.joints()["foot_r"], target), 15)
        self.assertLess(_dist(c.joints()["foot_l"], support0), 3)
        fn(1.0)
        self.assertAlmostEqual(c.joints()["foot_r"][1],
                               joints0["foot_r"][1], delta=3)

    def test_slash_winds_up_and_passes_target(self):
        c = _mk()
        joints0 = c.joints()
        target = (joints0["shoulder"][0] + 160,
                  joints0["shoulder"][1] + 80)
        fn = prim.slash(c, target, 1.0)
        fn(0.30)
        windup = c.joints()["hand_r"]
        self.assertLess(windup[1], joints0["shoulder"][1] - 60)
        fn(0.50)
        self.assertLess(_dist(c.joints()["hand_r"], target), 12)

    def test_thrust_lunges_with_rear_foot_planted(self):
        c = _mk()
        joints0 = c.joints()
        rear0 = (joints0["foot_l"] if joints0["foot_l"][0]
                 < joints0["foot_r"][0] else joints0["foot_r"])
        rear_key = ("foot_l" if rear0 == joints0["foot_l"]
                    else "foot_r")
        target = (joints0["shoulder"][0] + 170,
                  joints0["shoulder"][1] + 60)
        fn = prim.thrust(c, target, 1.0)
        fn(0.50)
        self.assertGreater(c.pose["root_x"], 525)
        self.assertLess(_dist(c.joints()[rear_key], rear0), 3)
        fn(1.0)
        self.assertAlmostEqual(c.pose["root_x"], 500, delta=3)

    def test_throw_winds_back_and_releases_forward(self):
        c = _mk()
        joints0 = c.joints()
        target = (joints0["shoulder"][0] + 300,
                  joints0["shoulder"][1] - 100)
        fn = prim.throw_prop(c, target, 1.1)
        fn(0.40 * 1.1)
        self.assertLess(c.joints()["hand_r"][0],
                        joints0["shoulder"][0] - 20)
        fn(0.55 * 1.1)
        release = c.joints()["hand_r"]
        self.assertGreater(release[0], joints0["shoulder"][0] + 40)
        self.assertLess(release[1], joints0["shoulder"][1] - 60)

    def test_block_holds_a_crouching_guard(self):
        c = _mk()
        fn = prim.block(c, 1.0)
        fn(0.5)
        hold1 = c.joints()["hand_r"]
        fn(0.9)
        self.assertLess(_dist(c.joints()["hand_r"], hold1), 2)
        self.assertGreater(c.pose["root_y"], 679 + 30)

    def test_dodge_and_charge_travel(self):
        c = _mk()
        fn = prim.dodge(c, 500, 590, 0.7, 679)
        fn(0.7)
        self.assertAlmostEqual(c.pose["root_x"], 590, delta=8)
        c = _mk()
        fn = prim.charge(c, 500, 820, 1.2, 679)
        fn(0.6)
        self.assertGreater(c.pose["torso_lean"], 0.35)
        fn(1.2)
        self.assertAlmostEqual(c.pose["root_x"], 820, delta=8)

    def test_fire_aims_and_recoils(self):
        c = _mk()
        joints0 = c.joints()
        target = (joints0["shoulder"][0] + 140, joints0["shoulder"][1])
        fn = prim.fire_ranged(c, target, 1.0)
        fn(0.35)
        self.assertLess(_dist(c.joints()["hand_r"], target), 12)
        fn(0.50)
        self.assertGreater(c.pose["squash"], 0.01)

    def test_hit_react_flinches_and_returns(self):
        c = _mk()
        fn = prim.hit_react(c, 0.6, from_x=700)
        fn(0.15 * 0.6)
        self.assertGreater(c.pose["squash"], 0.05)
        self.assertLess(c.pose["head_look"], -0.15)
        fn(0.6)
        self.assertAlmostEqual(c.pose["root_x"], 500, delta=3)
        self.assertAlmostEqual(c.pose["squash"], 0.0, delta=0.01)


class TestHitReactPairing(unittest.TestCase):
    def test_punch_pairs_a_reaction_on_the_target(self):
        pkg = _package([_scene("SC01", "SC01_SH01", ["Ana đấm Ben."])])
        events, _unsupported = compile_actions(
            pkg, timeline={"spans": {"SC01_SH01": (0.0, 3.0)}})
        punches = [e for e in events if e["action_type"] == "PUNCH"]
        self.assertEqual(len(punches), 1)
        punch = punches[0]
        self.assertEqual(punch["actor_id"], "CHAR_ANA")
        self.assertEqual(punch["target_id"], "CHAR_BEN")
        reacts = [e for e in events if e["action_type"] == "HIT_REACT"]
        self.assertEqual(len(reacts), 1)
        react = reacts[0]
        self.assertEqual(react["actor_id"], "CHAR_BEN")
        self.assertEqual(react["target_id"], "CHAR_ANA")
        self.assertEqual(react["paired_strike_id"],
                         punch["action_id"])
        contact = punch["start_time"] + 0.45 * (
            punch["end_time"] - punch["start_time"])
        self.assertAlmostEqual(react["start_time"], contact, places=2)

    def test_covering_event_suppresses_the_pairing(self):
        pkg = _package([
            _scene("SC01", "SC01_SH01", ["Ben đi bộ tới."]),
            _scene("SC02", "SC02_SH01", ["Ana đấm Ben."]),
        ])
        events, _u = compile_actions(pkg, timeline={"spans": {
            "SC01_SH01": (0.0, 3.0), "SC02_SH01": (1.0, 4.0)}})
        # Ben's walk [0, 1.6] covers the punch contact (1.405).
        self.assertEqual(
            [e for e in events if e["action_type"] == "HIT_REACT"], [])

    def test_short_gap_suppresses_the_pairing(self):
        pkg = _package([
            _scene("SC01", "SC01_SH01", ["Ana đấm Ben."]),
            _scene("SC02", "SC02_SH01", ["Ben đi bộ tới."]),
        ])
        events, _u = compile_actions(pkg, timeline={"spans": {
            "SC01_SH01": (0.0, 3.0), "SC02_SH01": (0.5, 3.5)}})
        # Ben's next event starts 0.095 s after the contact: the
        # reaction window would be under 0.2 s, so no pairing.
        self.assertEqual(
            [e for e in events if e["action_type"] == "HIT_REACT"], [])

    def test_throw_and_fire_do_not_pair(self):
        pkg = _package([_scene("SC01", "SC01_SH01", [
            "Ana ném đá về phía Ben.",
            "Ana phóng tia sét về phía Ben.",
        ])])
        events, _u = compile_actions(
            pkg, timeline={"spans": {"SC01_SH01": (0.0, 6.0)}})
        self.assertEqual(
            [e["action_type"] for e in events
             if e["action_type"] in ("THROW", "FIRE")],
            ["THROW", "FIRE"])
        self.assertEqual(
            [e for e in events if e["action_type"] == "HIT_REACT"], [])


def _machine_event(action_id, action_type, start, end,
                   prop_id="prop_rock", actor="CHAR_A", target=None):
    return {
        "action_id": action_id, "actor_id": actor,
        "action_type": action_type, "target_id": target,
        "prop_id": prop_id, "start_time": start, "end_time": end,
        "required_pose": {"pose": "x", "params": {"hand": "r"}},
        "contact_points": [],
    }


class TestCombatPropMachine(unittest.TestCase):
    _PROPS = [
        {"id": "prop_rock", "kind": "stone", "owner": ""},
        {"id": "prop_sword", "kind": "sword", "owner": "CHAR_A"},
    ]
    _STAGING = {
        "prop_rock": {"kind": "surface", "x": 500.0, "y": 800.0},
        "prop_sword": {"kind": "surface", "x": 520.0, "y": 800.0},
    }

    def test_throw_releases_at_the_release_fraction(self):
        events = [
            _machine_event("A1", "PICK_UP", 0.0, 1.0),
            _machine_event("A2", "THROW", 1.0, 2.0),
        ]
        sm = PropStateMachine(self._PROPS, events,
                              staging=self._STAGING, ground_y=1000.0)
        self.assertEqual(sm.state_at("prop_rock", 1.2),
                         "ATTACHED_TO_HAND")
        self.assertEqual(sm.state_at("prop_rock", 1.6), "RELEASED")
        self.assertEqual(sm.state_at("prop_rock", 2.0), "WORLD_STATIC")

    def test_slash_keeps_the_weapon_in_use(self):
        events = [
            _machine_event("A1", "PICK_UP", 0.0, 1.0,
                           prop_id="prop_sword"),
            _machine_event("A2", "SLASH", 1.0, 2.0,
                           prop_id="prop_sword"),
        ]
        sm = PropStateMachine(self._PROPS, events,
                              staging=self._STAGING, ground_y=1000.0)
        self.assertEqual(sm.state_at("prop_sword", 1.5), "IN_USE")
        self.assertEqual(sm.state_at("prop_sword", 2.0),
                         "ATTACHED_TO_HAND")


def _ctx():
    char = Stickman(height=560, name="Test")
    standing(char, 500.0, 900.0)
    joints0 = {
        "Test": char.joints(),
        "Other": {"head": (800.0, 500.0), "hip": (800.0, 700.0)},
    }
    return char, {
        "char": char, "name": "Test", "other_name": "Other",
        "ground_y": 900.0, "pos": {"x": 500.0}, "direction": 1,
        "facing": 1, "joints0": joints0, "rests": {},
        "id_to_name": {}, "name_to_id": {},
        "paper": {"x": 600.0, "y": 400.0, "w": 100.0, "h": 60.0},
        "desk": {"x": 600.0, "top_y": 450.0},
        "chair_x": 500.0, "seat_y": 600.0, "prop": None,
        "anvil": {"x": 700.0, "top_y": 500.0},
    }


class TestCombatEventFn(unittest.TestCase):
    def test_combat_primitives_dispatch_and_move(self):
        for primitive in ("punch", "kick", "slash", "thrust",
                          "throw_prop", "block", "dodge", "charge",
                          "fire_ranged", "hit_react"):
            with self.subTest(primitive=primitive):
                char, ctx = _ctx()
                event = {"action_type": primitive.upper(),
                         "target_id": None}
                fn = _event_fn(primitive, {"hand": "r"}, event, ctx, 1.0)
                self.assertTrue(callable(fn), primitive)
                before = dict(char.joints())
                fn(0.5)
                after = char.joints()
                moved = any(
                    _dist(before[k], after[k]) > 1.0
                    for k in ("hand_r", "hand_l", "head", "hip"))
                self.assertTrue(moved, f"{primitive} moved no joint")

    def test_dodge_steps_away_from_the_threat(self):
        _char, ctx = _ctx()
        event = {"action_type": "DODGE", "target_id": None}
        fn = _event_fn("dodge", {"hand": "r"}, event, ctx, 0.7)
        self.assertTrue(callable(fn))
        # Threat resolves to Other's head (x 800); the dodge goes
        # left, away from it: 500 -> 410.
        self.assertAlmostEqual(ctx["pos"]["x"], 410.0)

    def test_charge_advances_the_run_step(self):
        _char, ctx = _ctx()
        event = {"action_type": "CHARGE", "target_id": None}
        fn = _event_fn("charge", {"hand": "r"}, event, ctx, 1.2)
        self.assertTrue(callable(fn))
        self.assertAlmostEqual(ctx["pos"]["x"], 880.0)


class TestCombatFraming(unittest.TestCase):
    def test_fight_shots_frame_full_bodies(self):
        for action_type in ("PUNCH", "KICK", "SLASH", "THRUST", "THROW",
                            "BLOCK", "DODGE", "CHARGE", "FIRE",
                            "HIT_REACT"):
            with self.subTest(action_type=action_type):
                self.assertEqual(
                    _anchor_tier_for_shot(
                        [{"action_type": action_type}], {}), "full")

    def test_dodge_and_charge_count_as_locomotion(self):
        self.assertTrue(_shot_has_locomotion(
            [{"action_type": "CHARGE"}], {}))
        self.assertTrue(_shot_has_locomotion(
            [{"action_type": "DODGE"}], {}))

    def test_swept_replay_widens_for_dodge(self):
        windows = [(0.0, 0.7, {"required_pose": {
            "primitive": "dodge", "params": {}}})]
        lo, hi = _swept_x_for_actor(windows, 500.0, 1)
        self.assertEqual((lo, hi), (410.0, 590.0))

    def test_swept_replay_advances_for_charge(self):
        windows = [(0.0, 1.2, {"required_pose": {
            "primitive": "charge", "params": {}}})]
        lo, hi = _swept_x_for_actor(windows, 500.0, 1)
        self.assertEqual((lo, hi), (500.0, 880.0))


if __name__ == "__main__":
    unittest.main()


class TestCombatSemanticRecords(unittest.TestCase):
    """Combat sentences resolve SemanticActions (Round 22 fix).

    The first sweep exposed that resolve_semantic_action returned
    None for every combat sentence: the disambiguation allowlist,
    the contract vocabulary and SEMANTIC_TO_COMPILER_VERB all
    lacked the combat types. The scene graph then rejected the
    records until the verb map was extended. These tests pin the
    whole chain.
    """

    def _resolve(self, text, target_id=None):
        from ai_clip_studio.action_compiler import resolve_semantic_action
        return resolve_semantic_action(
            text, actor_id="CHAR_X", source_scene_id="SC01",
            source_shot_id="SC01_SH01", source_directive_id="D1",
            target_id=target_id)

    def test_dodge_sentence_resolves_dodge(self):
        # Formerly a Family-4 CROUCH paraphrase; "né" is a dodge
        # verb, and the crouch is the manner of the dodge.
        rec = self._resolve("Hùng khom người né viên đá bay tới.")
        self.assertIsNotNone(rec)
        self.assertEqual(rec.action_type, "DODGE")
        self.assertEqual(rec.body_part, "torso")
        self.assertEqual(rec.confidence, 1.0)

    def test_punch_record_carries_target_and_contact(self):
        rec = self._resolve("Ana đấm Ben.", target_id="CHAR_BEN")
        self.assertEqual(rec.action_type, "PUNCH")
        self.assertEqual(rec.target_id, "CHAR_BEN")
        self.assertEqual(rec.body_part, "hand")
        self.assertEqual(rec.spatial_relationship, "contact")

    def test_block_record_protects(self):
        rec = self._resolve("Nam đỡ đòn.")
        self.assertEqual(rec.action_type, "BLOCK")
        self.assertEqual(rec.action_intent, "protect")
        self.assertEqual(rec.body_part, "arms")

    def test_fire_record(self):
        rec = self._resolve(
            "Zeus phóng tia sét về phía chiến trường.")
        self.assertEqual(rec.action_type, "FIRE")
        self.assertEqual(rec.body_part, "hand")

    def test_vocab_and_verb_map_cover_combat(self):
        from ai_clip_studio.action_compiler import (
            SEMANTIC_TO_COMPILER_VERB,
        )
        from ai_clip_studio.semantic_contracts import (
            SEMANTIC_ACTION_TYPES,
        )
        combat = {"PUNCH", "KICK", "SLASH", "THRUST", "THROW",
                  "BLOCK", "DODGE", "CHARGE", "FIRE", "HIT_REACT"}
        self.assertTrue(combat <= SEMANTIC_ACTION_TYPES)
        self.assertTrue(combat <= set(SEMANTIC_TO_COMPILER_VERB))
        self.assertEqual(set(SEMANTIC_TO_COMPILER_VERB),
                         set(SEMANTIC_ACTION_TYPES))

    def test_zeus_sc09_combat_events(self):
        from pathlib import Path
        from ai_clip_studio.studio_script_v1 import (
            parse_studio_script_v1,
        )
        from ai_clip_studio.studio_script_v1_adapter import adapt_document
        examples = Path(__file__).resolve().parents[2] / "examples"
        pkg = adapt_document(parse_studio_script_v1(
            (examples / "zeus_ep01_fall_of_cronus.studio.md").read_text(
                encoding="utf-8")))
        events, _unsupported = compile_actions(pkg)
        combat = [e for e in events
                  if e["action_type"] in ("PUNCH", "KICK", "SLASH",
                                          "THRUST", "THROW", "BLOCK",
                                          "DODGE", "CHARGE", "FIRE",
                                          "HIT_REACT")]
        self.assertEqual(
            [(e["action_id"], e["action_type"]) for e in combat],
            [("SC09_SH03_ACT03", "THROW"),
             ("SC09_SH03_ACT04", "DODGE"),
             ("SC09_SH05_ACT03", "FIRE")])
        by_id = {e["action_id"]: e for e in combat}
        self.assertEqual(by_id["SC09_SH03_ACT03"]["actor_id"],
                         "CHAR_HECATONCHEIRES")
        self.assertEqual(by_id["SC09_SH05_ACT03"]["actor_id"],
                         "CHAR_ZEUS")
        # KNOWN LIMITATION (not a combat defect): the DODGE actor
        # resolves to CHAR_HECATONCHEIRES via the shot-subject
        # fallback because the Zeus script declares no display name
        # for CHAR_TITANS (the adapter falls back to the literal id
        # "CHAR_TITANS", which "Các Titan tránh né." never mentions).
        # The dodge mechanic is correct; the actor assignment
        # belongs to the mention/actor-resolution system. Pinned so
        # an actor-resolution fix trips this test visibly.
        self.assertEqual(by_id["SC09_SH03_ACT04"]["actor_id"],
                         "CHAR_HECATONCHEIRES")


class TestCombatAimSkipsPropRest(unittest.TestCase):
    """Strikes aim at the target, never at the held weapon's rest.

    Regression: the Zeus FIRE event carries prop_id prop_lightning,
    and _target()'s prop branch returned the bolt's rest (at Zeus's
    own hand), so fire_ranged never extended the arm. The arm must
    aim at the other character's head instead.
    """

    def test_fire_with_prop_id_aims_at_other(self):
        char, ctx = _ctx()
        ctx["rests"] = {"prop_lightning": (520.0, 850.0)}
        event = {"action_type": "FIRE", "target_id": None,
                 "prop_id": "prop_lightning"}
        fn = _event_fn("fire_ranged", {"hand": "r"}, event, ctx, 1.0)
        fn(0.5)
        hand = char.joints()["hand_r"]
        # Aiming at Other's head (800, 500): raised and extended.
        # Aiming at the bolt rest (520, 850) would leave the hand
        # down at the waist.
        self.assertGreater(hand[0], 600.0)
        self.assertLess(hand[1], 700.0)

    def test_throw_with_prop_id_faces_the_target(self):
        # throw_prop's hand track is shoulder-relative (windup /
        # release / follow-through), so the prop-rest bug shows in
        # the FACING turn, not the hand: the thrower must square
        # up toward the target, not toward the rock's own rest.
        char, ctx = _ctx()
        char.set_pose(facing=-1)
        ctx["facing"] = -1
        ctx["rests"] = {"prop_rock": (520.0, 850.0)}
        event = {"action_type": "THROW", "target_id": None,
                 "prop_id": "prop_rock"}
        fn = _event_fn("throw_prop", {"hand": "r"}, event, ctx, 1.1)
        fn(0.6)
        # Other's head is at x=800, right of the attacker: the
        # thrower turns to face it. Aiming at the rock's rest
        # (x=520, at the attacker's feet) would leave the thrower
        # facing away.
        self.assertEqual(char.joints()["facing"], 1)


class TestCombatStagingRender(unittest.TestCase):
    """End-to-end: the staging pass puts the punch on the target.

    A still_only render of a 2-character probe shot (the punch
    contact lands at duration/2). Pins the report's combat_staging
    entry and the fist-to-head distance at contact -- the v1 probe
    whiffed by ~400 px before the staging pass existed.
    """

    SCRIPT = """PROJECT_ID: COMBAT_STAGING_TEST

FORMAT: STUDIO SCRIPT V1

FIRST_PERSON_ROLEPLAY: TRUE

EXTERNAL_NARRATOR: NONE

LANGUAGE: vi-VN

ASPECT_RATIO: 16:9

HEAD_RATIO: 0.34

CHARACTER: CHAR_HUNG

NAME: Hùng

ROLE: Fighter

AGE: 24

BODY_TYPE: Sturdy

COSTUME: Red shirt

VOICE: V_Hung

CHARACTER: CHAR_NAM

NAME: Nam

ROLE: Sparring partner

AGE: 23

BODY_TYPE: Average

COSTUME: Blue shirt

VOICE: V_Nam

LOCATION: LOC_FIELD

NAME: Training field

TIME_OF_DAY: Morning

FEATURES: Open grassy field.

SCENE: SC01

LOCATION: LOC_FIELD

CHARACTERS: CHAR_HUNG, CHAR_NAM

SHOT: SC01_SH01

CAMERA: MEDIUM

CAMERA_MOVEMENT: STATIC

ACTION:

* Nam đỡ đòn.
* Hùng đấm Nam.

EXPRESSION: Focused

NARRATION:

SPEAKER: CHAR_HUNG

LINE_ID: COMBAT_STAGING_TEST

TEXT: “Tôi là Hùng.”

SFX: NONE
"""

    def test_punch_lands_on_target(self):
        import tempfile
        from unittest import mock
        from ai_clip_studio.studio_script_v1 import (
            parse_studio_script_v1,
        )
        from ai_clip_studio.studio_script_v1_adapter import (
            adapt_document,
        )
        import ai_clip_studio.product_renderer as pr
        package = adapt_document(
            parse_studio_script_v1(self.SCRIPT))
        spans = {"SC01_SH01": (0.0, 2.8)}
        events, unsupported = compile_actions(
            package, timeline={"spans": spans})
        self.assertEqual(unsupported, [])
        package["compiled_actions"] = {
            "events": events, "unsupported": unsupported,
            "spans_supplied": True, "compile_error": None}
        directive = package["shot_directives"][0]
        loc = package["scenes"][0].get("location") or {}
        shot = dict(directive)
        shot["directive_shot_id"] = directive.get("shot_id")
        shot["duration"] = 2.8
        shot["start_sec"] = 0.0
        shot["index"] = 0
        shot["kind"] = "action"
        shot["scene"] = directive.get("scene", "SC01")
        shot["speaker"] = None
        shot["actor"] = None
        shot["text"] = ""
        shot["v1_location"] = loc.get("v1_location")
        shot["time_of_day"] = loc.get("time_of_day", "day")
        shot["mood"] = loc.get("mood", "warm")
        draws = []
        orig = pr.draw_character_v4

        def spy(draw, char, *a, **k):
            joints = orig(draw, char, *a, **k)
            draws.append((char.name, joints))
            return joints

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(pr, "draw_character_v4", spy):
                res = pr._render_shot(
                    {"shot": shot, "package": package,
                     "out_dir": tmp, "still_only": True})
        staging = res.get("combat_staging") or {}
        self.assertTrue(staging, "no combat staging recorded")
        by_name = dict(draws)
        self.assertIn("Hùng", by_name)
        self.assertIn("Nam", by_name)
        fist = by_name["Hùng"]["hand_r"]
        head = by_name["Nam"]["head"]
        hip = by_name["Nam"]["hip"]
        head_r = 0.17 * abs(hip[1] - head[1]) / 0.62
        dist = _dist(fist, head)
        # The fist sinks into the face disc at contact (the v1
        # whiff measured ~400 px; the face radius is ~130 px).
        self.assertLess(dist, head_r * 1.2, f"fist-head {dist:.1f}")
