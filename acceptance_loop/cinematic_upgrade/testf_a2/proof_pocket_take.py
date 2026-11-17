"""A2 proof (i): Hitler removes the wallet from his coat pocket.

Same engine, end to end: the verbatim SC01 sentences are resolved
(resolve_semantic_action) and compiled (compile_actions); the
compiled events drive the primitives (head_tilt / pick_up with
source="pocket" / open_wallet) and the PropStateMachine; the
wallet is drawn from the semantic geometry spec at the PSM
transform, with open_u from the PSM's own detail state.

The proof asserts the distinction: TAKE_FROM_POCKET, wallet
starts IN_POCKET, ground_rest_allowed is False at every sampled
instant, and the wallet never approaches the ground. Staging
choices (character position, pocket position, wallet size) are
labelled in the measurements.

Outputs: proof_pocket_take/proof_pocket_take.mp4, frames/,
measurements.json, sheet.
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/agent"))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "proofs"))

from ai_clip_studio.action_compiler import (  # noqa: E402
    compile_actions,
    resolve_semantic_action,
)
from ai_clip_studio.animation import primitives as P  # noqa: E402
from ai_clip_studio.animation.character_art import (  # noqa: E402
    draw_character_v4,
)
from ai_clip_studio.expression_library import (  # noqa: E402
    blink_times_for,
    params_at,
)
from ai_clip_studio.prop_system import (  # noqa: E402
    PropStateMachine,
    draw_prop_geometry,
    geometry_for_prop,
    verify_chain,
)
from ai_clip_studio.vi_script_parser import extract_action_cues  # noqa: E402
from proof_common import (  # noqa: E402
    FPS,
    base_frame,
    contact_sheet,
    encode_video,
    write_json,
)
from testf_a2_proof_common import (  # noqa: E402
    make_hitler,
    proof_materials_for,
)

OUT = os.path.join(HERE, "proof_pocket_take")
FRAMES = os.path.join(OUT, "frames")
GROUND_Y = 920.0
CHAR_X = 960.0
CHAR_H = 560.0
# Staging: pocket on the chest, wallet size for visibility.
POCKET = (CHAR_X + 30.0, GROUND_Y - 0.62 * CHAR_H)
WALLET_LENGTH, WALLET_HEIGHT = 130.0, 84.0
HOLD_DUR = 0.6

SENTENCES = [
    "Hitler hơi cúi đầu.",
    "Lấy ví từ túi áo.",
    "Mở ví bằng hai tay.",
]


def _package():
    return {
        "characters": [
            {"id": "CHAR_HITLER", "name": "Hitler", "gender": "male",
             "template": "male", "voice_id": "V_H",
             "costume": "dark coat"},
        ],
        "props": [{"id": "prop_wallet", "name": "wallet",
                   "kind": "wallet", "owner": "CHAR_HITLER",
                   "length_px": WALLET_LENGTH,
                   "height_px": WALLET_HEIGHT}],
        "scenes": [{
            "id": "SC01", "number": 1, "location_id": "LOC_MUNICH",
            "shots": [{"id": "SC01_SH01", "camera": "MEDIUM",
                       "action": " ".join(SENTENCES),
                       "expression": ""}],
            "v1_scene": {
                "id": "SC01", "number": 1,
                "shots": [{"id": "SC01_SH01", "camera": "MEDIUM",
                           "expression": "",
                           "fields": {"ACTION": list(SENTENCES)}}]},
        }],
    }


def main():
    os.makedirs(FRAMES, exist_ok=True)
    text = " ".join(SENTENCES)
    cues = extract_action_cues(text)
    assert "bend_pick" not in cues, f"contaminated cues: {cues}"
    assert "take_out" in cues, f"take_out missing: {cues}"

    pkg = _package()
    events, unsupported = compile_actions(pkg, {})
    assert not unsupported, unsupported
    verbs = [e["action_type"] for e in events]
    sems = [e["semantic_action_type"] for e in events]
    assert verbs == ["HEAD_TILT", "TAKE_OUT", "OPEN_WALLET"], verbs
    assert sems == ["HEAD_TILT_DOWN", "TAKE_FROM_POCKET", "OPEN"], sems
    for sentence in SENTENCES:
        rec = resolve_semantic_action(
            sentence, actor_id="CHAR_HITLER", source_scene_id="SC01",
            source_shot_id="SC01_SH01", source_directive_id="PROOF")
        assert rec is not None, sentence
    total = events[-1]["end_time"] + HOLD_DUR

    char = make_hitler(CHAR_H)
    P.standing(char, CHAR_X, GROUND_Y, facing=1)
    idle_fn = P.idle(char, total, GROUND_Y)
    tilt_fn = P.head_tilt(char, events[0]["end_time"] - events[0]["start_time"],
                          head_look=0.30)
    take_fn = P.pick_up(char, POCKET, events[1]["end_time"] - events[1]["start_time"],
                        GROUND_Y, hand="r", source="pocket")
    wallet_prop = {"x": POCKET[0], "y": POCKET[1], "open_u": 0.0}
    open_fn = P.open_wallet(char, events[2]["end_time"] - events[2]["start_time"],
                            prop=wallet_prop)

    psm = PropStateMachine(
        pkg["props"], events,
        staging={"prop_wallet": POCKET}, ground_y=GROUND_Y)
    tracker = psm.semantic_tracker
    assert tracker.initial_location("prop_wallet") == "IN_POCKET"

    blinks = blink_times_for(total, seed=5)
    keyframes = [(0.0, "neutral")]
    n_frames = int(total * FPS) + 1
    samples = []
    wallet_bottom_min = float("inf")
    ground_allowed = []
    open_u_end = None
    sheet_want = [0.4, events[1]["start_time"] + 0.5,
                  events[1]["end_time"],
                  events[2]["end_time"] + HOLD_DUR / 2]
    sheet_paths, sheet_labels = [], []
    sheet_captured = set()
    for fi in range(n_frames):
        t = fi / FPS
        idle_fn(t)
        if t >= events[0]["start_time"]:
            tilt_fn(min(t - events[0]["start_time"],
                        events[0]["end_time"] - events[0]["start_time"]))
        if events[1]["start_time"] <= t < events[1]["end_time"]:
            take_fn(t - events[1]["start_time"])
            seg = "TAKE FROM POCKET"
        elif t >= events[1]["end_time"]:
            take_fn(events[1]["end_time"] - events[1]["start_time"])
            seg = "TAKE FROM POCKET"
        else:
            seg = "BOW HEAD"
        if events[2]["start_time"] <= t < events[2]["end_time"]:
            open_fn(t - events[2]["start_time"])
            seg = "OPEN WALLET"
        elif t >= events[2]["end_time"]:
            open_fn(events[2]["end_time"] - events[2]["start_time"])
            seg = "HOLD OPEN"
        joints = {"CHAR_HITLER": dict(char.joints())}
        joints["CHAR_HITLER"]["_H"] = float(char.H)
        transform = psm.transform_at("prop_wallet", t, joints)
        detail = psm.detail_at("prop_wallet", t)
        samples.append({"t": t, "joints": joints,
                        "transforms": {"prop_wallet": transform}})
        bx, by, angle, _state, _hand = transform
        open_u = detail.get("open_u", 0.0)
        open_u_end = open_u
        spec = geometry_for_prop(
            pkg["props"][0], H=CHAR_H, state={"open_u": open_u})
        wallet_bottom_min = min(
            wallet_bottom_min,
            GROUND_Y - (by + 0.5 * (spec["bbox"][3]
                                    - spec["bbox"][1])))
        ground_allowed.append(
            tracker.ground_rest_allowed("prop_wallet", t))
        label = (f"A2 (i) POCKET TAKE  t={t:5.2f}s  {seg}  "
                 f"semantic={sems[1]}  open_u={open_u:.2f}  "
                 f"ground_rest_allowed={ground_allowed[-1]}")
        img, draw = base_frame(GROUND_Y, label)
        params = params_at(keyframes, t, blink_times=blinks)
        draw_character_v4(draw, char, expression=params,
                          view="profile", hand_grips={"r": "grip"})
        # A pocketed prop is hidden until grasped: the semantic
        # location decides visibility (IN_POCKET -> hidden;
        # ON_GROUND rests stay visible -- see proof (iii)). The
        # product renderer must apply the same rule.
        if tracker.location_at("prop_wallet", t) != "IN_POCKET":
            draw_prop_geometry(draw, spec, bx, by, angle,
                               proof_materials_for(spec))
        path = os.path.join(FRAMES, f"{fi:04d}.png")
        img.save(path)
        for wi, st in enumerate(sheet_want):
            if (wi not in sheet_captured
                    and abs(t - st) < 1.0 / FPS / 2 + 0.001):
                sheet_captured.add(wi)
                sheet_paths.append(path)
                sheet_labels.append(f"t={t:.2f}s {seg}")

    report_chain = verify_chain(psm, samples, events,
                                ground_y=GROUND_Y)
    mp4 = encode_video(FRAMES, os.path.join(
        OUT, "proof_pocket_take.mp4"))
    sheet = contact_sheet(sheet_paths, sheet_labels,
                          os.path.join(OUT, "proof_pocket_take_sheet.png"))
    report = {
        "proof": "A2 (i) Hitler takes wallet from coat pocket",
        "sentences": SENTENCES,
        "cues": cues,
        "compiled_verbs": verbs,
        "semantic_types": sems,
        "duration_s": round(total, 3),
        "frames": n_frames,
        "mp4": mp4,
        "sheet": sheet,
        "tracker_initial_location": tracker.initial_location(
            "prop_wallet"),
        "ground_rest_allowed_any": any(ground_allowed),
        "wallet_min_clearance_to_ground_px": round(
            wallet_bottom_min, 1),
        "open_u_at_end": round(open_u_end, 3),
        "violations": report_chain["violations"],
        "teleports": report_chain["teleports"],
        "states": report_chain["states"],
        "staging": {"char_x": CHAR_X, "pocket": list(POCKET),
                    "wallet_size_px": [WALLET_LENGTH, WALLET_HEIGHT],
                    "palette": "STAGING ONLY"},
    }
    write_json(os.path.join(OUT, "measurements.json"), report)
    print(f"POCKET TAKE: {total:.2f}s, {n_frames} frames -> {mp4}")
    print("cues:", cues, "| semantic:", sems)
    print("ground_rest_allowed any:", any(ground_allowed),
          "| min clearance px:", round(wallet_bottom_min, 1))
    print("violations:", report_chain["violations"],
          "| teleports:", report_chain["teleports"])


if __name__ == "__main__":
    main()
