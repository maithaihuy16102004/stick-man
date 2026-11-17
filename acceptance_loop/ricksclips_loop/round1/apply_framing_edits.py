"""RicksClips loop round 1: map framing (D2/D4) + action-aware anchors
(D1). Exact-match discipline."""
import py_compile
import sys

BASE = "/home/hatch/workspace/agent/"

EDITS = [
    # --- subtitles.py: lift_px -------------------------------------
    ("ai_clip_studio/subtitles.py",
     '''def draw_phrase(draw, phrase, width=1920, height=1080, font_px=FONT_PX,
                fill="white", y=None):
    """Draw ONE phrase centred near the bottom, at the FIXED font size
    (never shrunk), with a black outline for legibility. Returns the
    (x, y, font_size) used -- font_size is always ``font_px`` (64)."""
    font = get_font(font_px)
    lines = _wrap_lines(phrase, font)
    line_h = int(font_px * 1.22)
    total_h = len(lines) * line_h
    y0 = (height - 40 - total_h) if y is None else y''',
     '''def draw_phrase(draw, phrase, width=1920, height=1080, font_px=FONT_PX,
                fill="white", y=None, lift_px=0.0):
    """Draw ONE phrase centred near the bottom, at the FIXED font size
    (never shrunk), with a black outline for legibility. Returns the
    (x, y, font_size) used -- font_size is always ``font_px`` (64).
    ``lift_px`` raises the block above the default bottom margin
    (map shots lift clear of the attribution band)."""
    font = get_font(font_px)
    lines = _wrap_lines(phrase, font)
    line_h = int(font_px * 1.22)
    total_h = len(lines) * line_h
    y0 = (height - 40 - total_h - lift_px) if y is None else y'''),
    # --- product_renderer.py: constants -----------------------------
    ("ai_clip_studio/product_renderer.py",
     '''SHOT_SCALE = {
    "establishing": 1.0, "medium": 1.6, "close_up": 2.6,
    "reaction": 2.6, "object_insert": 3.4, "tracking": 1.6,
    "medium_close_up": 1.6, "graphic_insert": 1.0,
}''',
     '''SHOT_SCALE = {
    "establishing": 1.0, "medium": 1.6, "close_up": 2.6,
    "reaction": 2.6, "object_insert": 3.4, "tracking": 1.6,
    "medium_close_up": 1.6, "graphic_insert": 1.0,
}

# Map-shot subtitle lift (RicksClips loop round 1, D4): map_renderer
# burns the CC BY attribution at H-104 (22 px font) and the boundary
# note at H-40, while subtitles end at H-40 by default -- so they
# cover both. Map shots lift the subtitle block 80 px: its bottom
# clears the attribution band by 16 px.
_MAP_SUBTITLE_LIFT_PX = 80.0

# Anchor tiers (RicksClips loop round 1, D1): a head-only anchor
# crops hand actions out of the frame (the Ep1 opening: a 2.6x
# close_up showed only a giant head while the wallet action played
# below the crop). Shots staging hand-level interactions anchor
# head -> waist; shots staging ground-level actions anchor the full
# body. The safe_frame ladder steps the scale down until the anchor
# fits; the shot TYPE is unchanged. Compiled verbs decide; legacy
# cue names are the fallback when the shot has no compiled events.
_ANCHOR_HAND_VERBS = frozenset((
    "TAKE_OUT", "TAKE_FROM_POCKET", "TAKE", "OPEN", "CLOSE",
    "OPEN_WALLET", "CLOSE_WALLET", "GIVE", "HAND_OVER",
    "RECEIVE_PROP", "HOLD", "HOLD_PEN", "CARRY", "PUT_AWAY",
    "RELEASE", "RELEASE_PROP", "PLACE_ON_SURFACE", "HAMMER_STRIKE",
    "POINT", "RAISE_HAND", "SIGN", "WRITE", "REACH", "GRAB",
    "PUSH", "PULL", "WAVE"))
_ANCHOR_GROUND_VERBS = frozenset((
    "PICK_FROM_GROUND", "BEND_PICK", "PICK_UP", "KNEEL_PICK",
    "KNEEL", "CROUCH", "DROP"))
_ANCHOR_HAND_CUES = frozenset((
    "give", "take", "put_away", "hold", "carry", "open", "close",
    "receive", "hand_over", "point", "hammer", "write", "sign",
    "raise_hand", "wave", "reach", "grab", "push", "pull"))
_ANCHOR_GROUND_CUES = frozenset((
    "bend_pick", "pick_up", "kneel", "kneel_pick", "crouch",
    "drop"))'''),
    # --- product_renderer.py: tier helper ---------------------------
    ("ai_clip_studio/product_renderer.py",
     '''def _render_shot(args: dict) -> dict:''',
     '''def _anchor_tier_for_shot(shot_events, shot) -> str:
    """Framing anchor tier: "head" (face only), "head_hands"
    (head -> waist, hand-level interactions stay in frame), or
    "full" (ground-level actions: the whole body + ground contact
    stay in frame). Ground wins over hand. Compiled verbs are
    authoritative; cue names are consulted only when the shot has
    no compiled events in its span (a discarded cue stages nothing
    and must not widen the frame)."""
    verbs = {str(e.get("action_type", "")).upper()
             for e in shot_events or []}
    if verbs & _ANCHOR_GROUND_VERBS:
        return "full"
    if verbs & _ANCHOR_HAND_VERBS:
        return "head_hands"
    if verbs:
        return "head"
    cues = {str(c).lower() for c in (shot.get("action_cues") or [])}
    if cues & _ANCHOR_GROUND_CUES:
        return "full"
    if cues & _ANCHOR_HAND_CUES:
        return "head_hands"
    return "head"


def _render_shot(args: dict) -> dict:'''),
    # --- product_renderer.py: map predicate + cast suppression ------
    ("ai_clip_studio/product_renderer.py",
     '''    _visible = shot.get("visible")
    if _visible is None:
        _visible = [str(c["name"]) for c in package["characters"]]
    _costume_overrides = shot.get("costume_overrides") or {}
    _char_by_name = {str(c["name"]): (i, c)
                     for i, c in enumerate(package["characters"])}
    names = [n for n in _char_by_name if n in _visible]''',
     '''    # D2 (RicksClips loop round 1): a full-frame map background
    # has no ground plane -- no character is staged on it. The
    # predicate calls the same selection build_environment uses
    # (select_archetype -> _select_archetype_detail), so it agrees
    # with the scene build's _is_map by construction. The map shot
    # is a graphic insert; the character-free scene-2 behaviour
    # becomes the rule for every map shot.
    _v1_loc = shot.get("v1_location")
    _shot_is_map = (isinstance(_v1_loc, dict)
                    and select_archetype(_v1_loc)[0] == "MAP")
    _visible = shot.get("visible")
    if _visible is None:
        _visible = [str(c["name"]) for c in package["characters"]]
    _costume_overrides = shot.get("costume_overrides") or {}
    _char_by_name = {str(c["name"]): (i, c)
                     for i, c in enumerate(package["characters"])}
    names = [n for n in _char_by_name if n in _visible]
    _map_suppressed = _shot_is_map and len(names) > 0
    if _shot_is_map:
        names = []'''),
    # --- product_renderer.py: has_prop suppression ------------------
    ("ai_clip_studio/product_renderer.py",
     '''    has_prop = any(c in cues for c in ("bend_pick", "give", "take")) \\
        or bool(shot.get("props")) and bool(shot.get("prop_holder"))''',
     '''    has_prop = any(c in cues for c in ("bend_pick", "give", "take")) \\
        or bool(shot.get("props")) and bool(shot.get("prop_holder"))
    if _shot_is_map:
        # D2: no staged props on a full-frame map either (map
        # annotations come from the map spec, not the prop system).
        has_prop = False'''),
    # --- product_renderer.py: prop machine suppression --------------
    ("ai_clip_studio/product_renderer.py",
     '''    (_prop_machine, _machine_pids, _machine_kinds,
     _machine_rest_kinds, _prop_diagnostics) = _build_shot_prop_machine(
         package, shot, _shot_events, _rests, _rest_kinds,
         _pocket_anchors, _id_to_name, _name_to_id, set(names), _t0)''',
     '''    (_prop_machine, _machine_pids, _machine_kinds,
     _machine_rest_kinds, _prop_diagnostics) = _build_shot_prop_machine(
         package, shot, _shot_events, _rests, _rest_kinds,
         _pocket_anchors, _id_to_name, _name_to_id, set(names), _t0)
    if _shot_is_map:
        # D2: the machine is built (diagnostics stay honest) but
        # draws nothing -- a holderless prop must not float on the
        # map. The machine object is nulled; diagnostics are kept.
        _prop_machine, _machine_pids, _machine_kinds = None, [], {}
        _machine_rest_kinds = {}'''),
    # --- product_renderer.py: head_hands standing box ---------------
    ("ai_clip_studio/product_renderer.py",
     '''        if _kind == "mcu":
            return {"cx": _cx, "head_y": _hc - _hr,
                    "foot_y": _hc + 2.8 * _hr, "half_w": _hr + 40}''',
     '''        if _kind == "mcu":
            return {"cx": _cx, "head_y": _hc - _hr,
                    "foot_y": _hc + 2.8 * _hr, "half_w": _hr + 40}
        if _kind == "head_hands":
            # D1: head -> waist, plus headroom for a raised hand
            # (a full overhead reach peaks ~0.8 head-radii above
            # the head top). Chest/pocket-level props and raised
            # hands stay inside the anchor.
            return {"cx": _cx, "head_y": _hc - 1.9 * _hr,
                    "foot_y": float(ground_ys[_n]
                                    - 0.45 * float(char_heights[_n])),
                    "half_w": max(_hr + 30,
                                  0.15 * float(char_heights[_n]))}'''),
    # --- product_renderer.py: tier-aware anchor branches ------------
    ("ai_clip_studio/product_renderer.py",
     '''    _anchor_st = shot["shot_type"]
    _anchor_lead = (actor if actor in names else
                    (names[0] if names else None))
    _anchor_max_scale = None''',
     '''    _anchor_st = shot["shot_type"]
    _anchor_lead = (actor if actor in names else
                    (names[0] if names else None))
    _anchor_max_scale = None
    # D1: the anchor tier follows the shot's staged actions.
    _anchor_tier = _anchor_tier_for_shot(_shot_events, shot)
    _head_kind = {"head": "head", "head_hands": "head_hands",
                  "full": "full"}[_anchor_tier]'''),
    ("ai_clip_studio/product_renderer.py",
     '''    elif _anchor_st == "close_up":
        _anchor_subjects = [_standing_box(_anchor_lead, "head")]
        _anchor_others = [_standing_box(n, "full")
                          for n in names if n != _anchor_lead]
    elif _anchor_st == "medium_close_up":
        _anchor_subjects = [_standing_box(_anchor_lead, "mcu")]
        _anchor_others = [_standing_box(n, "head")
                          for n in names if n != _anchor_lead]''',
     '''    elif _anchor_st == "close_up":
        _anchor_subjects = [_standing_box(_anchor_lead, _head_kind)]
        _anchor_others = [_standing_box(n, "full")
                          for n in names if n != _anchor_lead]
    elif _anchor_st == "medium_close_up":
        _anchor_subjects = [_standing_box(
            _anchor_lead, "full" if _anchor_tier == "full" else "mcu")]
        _anchor_others = [_standing_box(n, "head")
                          for n in names if n != _anchor_lead]'''),
    ("ai_clip_studio/product_renderer.py",
     '''    elif _anchor_st == "shot_reverse_shot":
        _anchor_subjects = [_standing_box(_anchor_lead, "head")]
        _anchor_others = [_standing_box(n, "head")
                          for n in names if n != _anchor_lead]''',
     '''    elif _anchor_st == "shot_reverse_shot":
        _anchor_subjects = [_standing_box(_anchor_lead, _head_kind)]
        _anchor_others = [_standing_box(n, "head")
                          for n in names if n != _anchor_lead]'''),
    ("ai_clip_studio/product_renderer.py",
     '''    elif _anchor_st == "reaction":
        _anchor_subjects = [_standing_box(n, "head") for n in names]
        _anchor_others = []''',
     '''    elif _anchor_st == "reaction":
        _anchor_subjects = [_standing_box(n, _head_kind) for n in names]
        _anchor_others = []'''),
    # --- product_renderer.py: subtitle lift, main path --------------
    ("ai_clip_studio/product_renderer.py",
     '''            for w in windows:
                if w["start"] <= t < w["end"] or (
                        t >= duration - 1 / FPS and w is windows[-1]):
                    draw_phrase(d, w["phrase"])
                    break''',
     '''            for w in windows:
                if w["start"] <= t < w["end"] or (
                        t >= duration - 1 / FPS and w is windows[-1]):
                    draw_phrase(d, w["phrase"], lift_px=(
                        _MAP_SUBTITLE_LIFT_PX if _is_map else 0.0))
                    break'''),
    # --- product_renderer.py: subtitle lift, pass 2 -----------------
    ("ai_clip_studio/product_renderer.py",
     '''                for _w2 in windows:
                    if _w2["start"] <= _t2 < _w2["end"] or (
                            _t2 >= duration - 1 / FPS
                            and _w2 is windows[-1]):
                        draw_phrase(_d2, _w2["phrase"])
                        break''',
     '''                for _w2 in windows:
                    if _w2["start"] <= _t2 < _w2["end"] or (
                            _t2 >= duration - 1 / FPS
                            and _w2 is windows[-1]):
                        draw_phrase(_d2, _w2["phrase"], lift_px=(
                            _MAP_SUBTITLE_LIFT_PX if _is_map else 0.0))
                        break'''),
    # --- product_renderer.py: report fields -------------------------
    ("ai_clip_studio/product_renderer.py",
     '''        "applied_scale": float(safe_shot["camera"]["scale"]),''',
     '''        "applied_scale": float(safe_shot["camera"]["scale"]),
        "anchor_tier": _anchor_tier,
        "characters_suppressed_for_map": bool(_map_suppressed),
        "subtitle_lift_px": (
            _MAP_SUBTITLE_LIFT_PX if _is_map else 0.0),'''),
]


def main():
    touched = set()
    for rel, old, new in EDITS:
        path = BASE + rel
        text = open(path, encoding="utf-8").read()
        n = text.count(old)
        if n != 1:
            print(f"ABORT: {rel}: match count {n} for {old[:60]!r}")
            sys.exit(1)
        open(path, "w", encoding="utf-8").write(text.replace(old, new))
        touched.add(path)
        print(f"OK {rel}: {old[:50]!r}")
    for path in sorted(touched):
        py_compile.compile(path, doraise=True)
    print("COMPILE_OK", len(touched), "files,", len(EDITS), "edits")


if __name__ == "__main__":
    main()
