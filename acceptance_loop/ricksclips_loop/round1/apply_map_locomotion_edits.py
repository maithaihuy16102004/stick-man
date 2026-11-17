"""RicksClips loop round 1: map framing alternation (D3) + locomotion
widening (ECU-exit). Exact-match discipline."""
import py_compile
import sys

BASE = "/home/hatch/workspace/agent/"

EDITS = [
    # --- map_renderer.py: highlight framing helper ------------------
    ("ai_clip_studio/map_renderer.py",
     '''def _auto_framing(features, pad_deg: float = 1.5) -> dict:
    lons, lats = [], []
    for feat in features:
        for ring, _ in _iter_rings(feat.get("geometry") or {}):
            for lon, lat in ring:
                lons.append(lon)
                lats.append(lat)
    if not lons:
        raise MapSpecError("no polygon coordinates for auto framing")
    return {"lon_min": min(lons) - pad_deg, "lon_max": max(lons) + pad_deg,
            "lat_min": min(lats) - pad_deg, "lat_max": max(lats) + pad_deg}''',
     '''def _auto_framing(features, pad_deg: float = 1.5) -> dict:
    lons, lats = [], []
    for feat in features:
        for ring, _ in _iter_rings(feat.get("geometry") or {}):
            for lon, lat in ring:
                lons.append(lon)
                lats.append(lat)
    if not lons:
        raise MapSpecError("no polygon coordinates for auto framing")
    return {"lon_min": min(lons) - pad_deg, "lon_max": max(lons) + pad_deg,
            "lat_min": min(lats) - pad_deg, "lat_max": max(lats) + pad_deg}


def _feature_name(feat: dict) -> str:
    props = feat.get("properties") or {}
    return str(props.get("NAME", props.get("name", "")))


def _highlight_framing(features, highlight, pad_deg: float = 1.5):
    """Framing fitting the highlighted features only.

    Returns ``(framing, matched)``: ``matched`` is False (and the
    framing is the all-features auto framing) when no feature
    matches a highlight entry. Name matching mirrors the draw loop
    (properties NAME/name, lowercased)."""
    matched = [f for f in features
               if _feature_name(f).lower() in highlight]
    if not matched:
        return _auto_framing(features, pad_deg), False
    return _auto_framing(matched, pad_deg), True'''),
    # --- map_renderer.py: framing resolution ------------------------
    ("ai_clip_studio/map_renderer.py",
     '''    framing = spec.get("framing") or "auto"
    if framing == "auto":
        framing = _auto_framing(features)
    else:
        framing = dict(framing)
        for key in ("lon_min", "lon_max", "lat_min", "lat_max"):
            if key not in framing:
                raise MapSpecError(f"framing missing {key}")

    highlight = {}
    for entry in spec.get("highlight") or []:
        name = entry.get("region", "")
        highlight[name.lower()] = {
            "color": tuple(entry.get("color", (232, 180, 90))),
            "label": entry.get("label", name),
        }''',
     '''    highlight = {}
    for entry in spec.get("highlight") or []:
        name = entry.get("region", "")
        highlight[name.lower()] = {
            "color": tuple(entry.get("color", (232, 180, 90))),
            "label": entry.get("label", name),
        }

    # Framing: explicit bounds win; "auto" fits all features;
    # "highlights" (RicksClips loop round 1, D3) fits the
    # highlighted regions so consecutive map shots can alternate
    # full/tight framings by cut. With no matching highlight it
    # falls back to "auto" and the report says so.
    framing = spec.get("framing") or "auto"
    framing_mode = "explicit"
    if framing == "auto":
        framing = _auto_framing(features)
        framing_mode = "auto"
    elif framing == "highlights":
        framing, _matched = _highlight_framing(features, highlight)
        framing_mode = "highlights" if _matched else "auto"
    else:
        framing = dict(framing)
        for key in ("lon_min", "lon_max", "lat_min", "lat_max"):
            if key not in framing:
                raise MapSpecError(f"framing missing {key}")'''),
    # --- map_renderer.py: report framing ----------------------------
    ("ai_clip_studio/map_renderer.py",
     '''    report = {
        "mode": mode,
        "year": spec.get("year"),
        "dataset": provenance,''',
     '''    report = {
        "mode": mode,
        "year": spec.get("year"),
        "framing": dict(framing),
        "framing_mode": framing_mode,
        "dataset": provenance,'''),
    # --- product_renderer.py: spec override -------------------------
    ("ai_clip_studio/product_renderer.py",
     '''    route = cfg.get("route") or shot.get("map_route")''',
     '''    # D3: a planner-assigned tight framing ("highlights") wins
    # over the registry default framing.
    if shot.get("map_framing") == "highlights":
        spec["framing"] = "highlights"
    route = cfg.get("route") or shot.get("map_route")'''),
    # --- product_renderer.py: post-pass alternation -----------------
    ("ai_clip_studio/product_renderer.py",
     '''    _clock = 0.0
    _prev_sig = None
    _prev_type = None
    for _i, _s in enumerate(shots):''',
     '''    _clock = 0.0
    _prev_sig = None
    _prev_type = None
    _map_run_key = None
    _map_run_idx = 0
    for _i, _s in enumerate(shots):'''),
    ("ai_clip_studio/product_renderer.py",
     '''        _s["repeated_framing_warning"] = (
            "same viewpoint as the previous shot"
            + (" and the same crop scale: the cut changes nothing"
               if _same_scale else
               " (crop scale differs: a framing change by cut)")
            + " — verify intent"
            if _prev_sig is not None and _sig == _prev_sig else None)
        _prev_sig, _prev_type = _sig, _s["shot_type"]''',
     '''        _s["repeated_framing_warning"] = (
            "same viewpoint as the previous shot"
            + (" and the same crop scale: the cut changes nothing"
               if _same_scale else
               " (crop scale differs: a framing change by cut)")
            + " — verify intent"
            if _prev_sig is not None and _sig == _prev_sig else None)
        # D3: consecutive map shots of one location alternate
        # full/tight framings by cut (close_up map shots are
        # always tight -- a close_up showing the full map is a
        # lie). Highlights themselves never change: only the
        # framing varies, a presentation choice.
        _loc = _s.get("v1_location")
        _is_map = (isinstance(_loc, dict)
                   and select_archetype(_loc)[0] == "MAP")
        if _is_map:
            _key = _loc.get("id") or _loc.get("location_id") or ""
            if _key != _map_run_key:
                _map_run_key, _map_run_idx = _key, 0
            if _s["shot_type"] in ("close_up", "extreme_close_up",
                                   "graphic_insert"):
                _s["map_framing"] = "highlights"
            elif _map_run_idx % 2 == 1:
                _s["map_framing"] = "highlights"
            else:
                _s["map_framing"] = "full"
            _s["map_framing_source"] = "planner:alternation"
            _map_run_idx += 1
        else:
            _map_run_key, _map_run_idx = None, 0
        _prev_sig, _prev_type = _sig, _s["shot_type"]'''),
    # --- product_renderer.py: locomotion constants ------------------
    ("ai_clip_studio/product_renderer.py",
     '''_ANCHOR_GROUND_CUES = frozenset((
    "bend_pick", "pick_up", "kneel", "kneel_pick", "crouch",
    "drop"))''',
     '''_ANCHOR_GROUND_CUES = frozenset((
    "bend_pick", "pick_up", "kneel", "kneel_pick", "crouch",
    "drop"))

# Locomotion widening (RicksClips loop round 1, ECU-exit): a moving
# subject + a frozen head-tight crop walks out of the frame (Zeus
# shot 51: extreme_close_up on a walk, the last ~1.5 s empty).
# Locomotion shots in head-anchored framings widen to the full body
# at full frame; the shot TYPE is unchanged. Same authority rule
# as the anchor tiers: compiled verbs decide, cues are the
# fallback when the shot has no compiled events.
_LOCOMOTION_VERBS = frozenset((
    "WALK", "WALK_MUD", "WALK_FAST", "RUN", "MARCH", "BOARD",
    "CLIMB"))
_LOCOMOTION_CUES = frozenset((
    "walk", "walk_fast", "run", "march", "board", "climb"))
_LOCOMOTION_WIDENED_TYPES = frozenset((
    "extreme_close_up", "close_up", "reaction",
    "shot_reverse_shot", "medium_close_up"))'''),
    # --- product_renderer.py: locomotion helper ---------------------
    ("ai_clip_studio/product_renderer.py",
     '''    cues = {str(c).lower() for c in (shot.get("action_cues") or [])}
    if cues & _ANCHOR_GROUND_CUES:
        return "full"
    if cues & _ANCHOR_HAND_CUES:
        return "head_hands"
    return "head"


def _render_shot(args: dict) -> dict:''',
     '''    cues = {str(c).lower() for c in (shot.get("action_cues") or [])}
    if cues & _ANCHOR_GROUND_CUES:
        return "full"
    if cues & _ANCHOR_HAND_CUES:
        return "head_hands"
    return "head"


def _shot_has_locomotion(shot_events, shot) -> bool:
    """True when the shot stages horizontal travel (walk/run/march/
    board/climb). Compiled verbs decide; cue names are consulted
    only when the shot has no compiled events in its span."""
    verbs = {str(e.get("action_type", "")).upper()
             for e in shot_events or []}
    if verbs:
        return bool(verbs & _LOCOMOTION_VERBS)
    cues = {str(c).lower() for c in (shot.get("action_cues") or [])}
    return bool(cues & _LOCOMOTION_CUES)


def _render_shot(args: dict) -> dict:'''),
    # --- product_renderer.py: widening computation ------------------
    ("ai_clip_studio/product_renderer.py",
     '''    _anchor_tier = _anchor_tier_for_shot(_shot_events, shot)
    _head_kind = {"head": "head", "head_hands": "head_hands",
                  "full": "full"}[_anchor_tier]''',
     '''    _anchor_tier = _anchor_tier_for_shot(_shot_events, shot)
    _head_kind = {"head": "head", "head_hands": "head_hands",
                  "full": "full"}[_anchor_tier]
    _locomotion_widened = (
        _shot_has_locomotion(_shot_events, shot)
        and _anchor_st in _LOCOMOTION_WIDENED_TYPES)'''),
    # --- product_renderer.py: widening branch -----------------------
    ("ai_clip_studio/product_renderer.py",
     '''    if not names:
        # Empty-cast shot: nothing to frame — the full frame.
        _anchor_subjects, _anchor_others = [], []
        _anchor_max_scale = 1.0
    elif _anchor_st == "close_up":''',
     '''    if not names:
        # Empty-cast shot: nothing to frame — the full frame.
        _anchor_subjects, _anchor_others = [], []
        _anchor_max_scale = 1.0
    elif _locomotion_widened:
        # ECU-exit: frame the full body at full frame so the
        # travelling subject cannot walk out of the frozen crop.
        _anchor_subjects = [_standing_box(n, "full") for n in names]
        _anchor_others = []
        _anchor_max_scale = 1.0
    elif _anchor_st == "close_up":'''),
    # --- product_renderer.py: report field --------------------------
    ("ai_clip_studio/product_renderer.py",
     '''        "anchor_tier": _anchor_tier,''',
     '''        "anchor_tier": _anchor_tier,
        "locomotion_widened": bool(_locomotion_widened),'''),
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
