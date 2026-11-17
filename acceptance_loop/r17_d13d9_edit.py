"""R17 D13 (stature + template height scale) + D9 (straw hat + sturdy taper)."""
import pathlib

# --- 1. trait_derivation: HATS, straw markers, stature ---
p = pathlib.Path("ai_clip_studio/trait_derivation.py")
src = p.read_text()

old = 'HATS = ("none", "bowler", "cap")'
new = 'HATS = ("none", "bowler", "cap", "straw")'
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

old = '_HAT_MARKERS = ("bowler", "mũ nồi", "mũ quả dưa", "mũ phớt")'
new = '''_HAT_MARKERS = ("bowler", "mũ nồi", "mũ quả dưa", "mũ phớt")
# R17-D9: a straw hat is named by its material phrase, not by a
# colour word -- "Mũ rơm rộng vành" names no colour, so the
# segment rule never fired and the hat vanished. The phrase is
# specific enough to imply wearing, like the bowler markers.
_STRAW_HAT_MARKERS = ("mũ rơm", "mũ cói", "straw hat")
_STRAW_HAT_COLOR = "#D2B48C"'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

old = '''    if _has_any_word(scan, _HAT_MARKERS):
        hat_kind, hat_color = "bowler", None
    else:
        hat_kind, hat_color = _hat_from_segments(_segments)'''
new = '''    if _has_any_word(scan, _HAT_MARKERS):
        hat_kind, hat_color = "bowler", None
    elif _has_any_word(scan, _STRAW_HAT_MARKERS):
        hat_kind, hat_color = "straw", _STRAW_HAT_COLOR
    else:
        hat_kind, hat_color = _hat_from_segments(_segments)'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

# _stature helper next to _body_variant.
old = '''def _template(scan_text: str, gender: str, fields) -> str:'''
new = '''_SMALL_STATURE_MARKERS = ("small", "nhỏ", "thấp", "lùn", "petite",
                           "dáng nhỏ", "bé nhỏ", "short stature")
_TALL_STATURE_MARKERS = ("tall", "cao lớn", "cao", "khổng lồ", "to cao")


def _stature(body_type_text: str) -> float:
    """Height scale from the BODY_TYPE field only (R17-D13).

    The field is ABOUT the body, so bare words are safe here --
    the whole-scan rules must never see them ("short black hair"
    is not a short character). Small bodies render 15% shorter,
    tall bodies 8% taller; the template scale composes with this
    in the renderer. Default 1.0.
    """
    text = _norm(body_type_text or "")
    if _has_any_word(text, _SMALL_STATURE_MARKERS):
        return 0.85
    if _has_any_word(text, _TALL_STATURE_MARKERS):
        return 1.08
    return 1.0


def _template(scan_text: str, gender: str, fields) -> str:'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

old = '''        "body_variant": _body_variant(
            scan, _field_text(fields, "BODY_TYPE")),'''
new = '''        "body_variant": _body_variant(
            scan, _field_text(fields, "BODY_TYPE")),
        "stature": _stature(_field_text(fields, "BODY_TYPE")),'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)
p.write_text(src)

# --- 2. Adapter: pass stature through to the cast dict ---
p = pathlib.Path("ai_clip_studio/studio_script_v1_adapter.py")
src = p.read_text()
old = '''            "body_variant": render_traits["body_variant"],'''
new = '''            "body_variant": render_traits["body_variant"],
            "stature": render_traits["stature"],'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)
p.write_text(src)

# --- 3. product_renderer: TEMPLATES import, height scale, straw hat ---
p = pathlib.Path("ai_clip_studio/product_renderer.py")
src = p.read_text()

old = '''from .animation.character_art import (
    EXPRESSION_NAMES, EXPRESSIONS, LEGACY_MOOD_TO_EXPRESSION, VIEWS,
    draw_character_v4, draw_grip_fingers, make_character,
    make_character_instance, resolve_view,
)'''
new = '''from .animation.character_art import (
    EXPRESSION_NAMES, EXPRESSIONS, LEGACY_MOOD_TO_EXPRESSION, TEMPLATES,
    VIEWS,
    draw_character_v4, draw_grip_fingers, make_character,
    make_character_instance, resolve_view,
)'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

old = '''    kwargs = {
        "template": template,
        "name": name,
        "suit": char.get("jacket_color") or PALETTE[index % len(PALETTE)],
        "body_variant": body,
        "height": height,
    }'''
new = '''    # R17-D13: the template heights (male 560 / female 540 /
    # child 400 / elderly 520) never reached the render -- the
    # uniform perspective height replaced them, so every adult
    # rendered at 783px. The rendered height composes the
    # perspective height with the template ratio and the
    # script-derived stature (BODY_TYPE "small" -> 0.85). The
    # head ratio stays 0.34: the head scales WITH the height.
    # Locked registry instances above keep their locked heights.
    _tmpl_h = TEMPLATES[template]["height"] / TEMPLATES["male"]["height"]
    try:
        _stature = float(char.get("stature") or 1.0)
    except (TypeError, ValueError):
        _stature = 1.0
    height = int(round(height * _tmpl_h * _stature))
    kwargs = {
        "template": template,
        "name": name,
        "suit": char.get("jacket_color") or PALETTE[index % len(PALETTE)],
        "body_variant": body,
        "height": height,
    }'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

old = '''    if char.get("hat") in ("bowler", "cap", "none"):'''
new = '''    if char.get("hat") in ("bowler", "cap", "straw", "none"):'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)
p.write_text(src)

# --- 4. character_art: straw hat branch + sturdy torso taper ---
p = pathlib.Path("ai_clip_studio/animation/character_art.py")
src = p.read_text()

old = '''        _hat = getattr(char, "hat", None)
        if _hat and _hat != "none":
            _hat_c = _hex(getattr(char, "hat_color", None) or ink)
            draw.line([(hx - r * 1.15, hy - r * 0.95),
                       (hx + r * 1.15, hy - r * 0.95)],
                      fill=_hat_c, width=max(3, int(out_w * 0.8)))
            # The pieslice diameter sits at the box CENTRE, so the
            # box bottom must be hy-0.15r for the dome's flat edge to
            # land on the brim line (hy-0.95r). The old box bottom
            # (hy-0.85r) put the diameter at hy-1.30r — a 0.35r gap
            # with the dome floating above the brim.
            draw.pieslice([hx - r * 0.62, hy - r * 1.75,
                           hx + r * 0.62, hy - r * 0.15],
                          180, 360, fill=_hat_c, outline=ink,
                          width=max(2, int(out_w * 0.6)))'''
new = '''        _hat = getattr(char, "hat", None)
        if _hat and _hat != "none":
            _hat_c = _hex(getattr(char, "hat_color", None) or ink)
            if _hat == "straw":
                # R17-D9: a wide-brim straw hat -- a flat brim
                # slab far wider than the head plus a low
                # flat-topped crown, distinct from the domed
                # cap/bowler. The brim reads at full-frame
                # distance; the crown sits ON the brim line.
                draw.ellipse([hx - r * 1.62, hy - r * 1.08,
                              hx + r * 1.62, hy - r * 0.82],
                             fill=_hat_c, outline=ink,
                             width=max(2, int(out_w * 0.6)))
                draw.polygon([
                    (hx - r * 0.52, hy - r * 0.95),
                    (hx + r * 0.52, hy - r * 0.95),
                    (hx + r * 0.44, hy - r * 1.50),
                    (hx - r * 0.44, hy - r * 1.50),
                ], fill=_shade(_hat_c, 0.88), outline=ink)
            else:
                draw.line([(hx - r * 1.15, hy - r * 0.95),
                           (hx + r * 1.15, hy - r * 0.95)],
                          fill=_hat_c, width=max(3, int(out_w * 0.8)))
                # The pieslice diameter sits at the box CENTRE, so the
                # box bottom must be hy-0.15r for the dome's flat edge to
                # land on the brim line (hy-0.95r). The old box bottom
                # (hy-0.85r) put the diameter at hy-1.30r — a 0.35r gap
                # with the dome floating above the brim.
                draw.pieslice([hx - r * 0.62, hy - r * 1.75,
                               hx + r * 0.62, hy - r * 0.15],
                              180, 360, fill=_hat_c, outline=ink,
                              width=max(2, int(out_w * 0.6)))'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

old = '''    if view == "three_quarter":
        # The 3/4 body turns toward the viewer: the torso reads
        # narrower as well as the limbs sitting closer in.
        w_top *= 0.80
        w_bot *= 0.80'''
new = '''    if view == "three_quarter":
        # The 3/4 body turns toward the viewer: the torso reads
        # narrower as well as the limbs sitting closer in.
        w_top *= 0.80
        w_bot *= 0.80
    if getattr(char, "body_variant", "standard") == "sturdy":
        # R17-D9: a stocky build reads broad-shouldered. The
        # reference taper (narrow shoulders, wider hips) is
        # inverted for sturdy bodies so the shoulders carry
        # the width; slim/standard keep the reference taper.
        w_top, w_bot = w_bot, w_top'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)
p.write_text(src)

print("D13+D9 OK")
