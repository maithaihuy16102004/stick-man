"""R20-D1 revision 4: dressing corridors use DRAWN heights.

char_metrics heights are pre-template (Ba Tu: 764 px); the
rendered figure is post-template (template ratio x stature:
602 px). The pair pass's metric-height conservatism is
harmless for gaps, but for dressing it invents coverage
(the shade "covered" by 1 px at pass time is 46 px clear
when rendered) and a false wedge with the stove pipe.
Mirror map_character's height composition exactly.
"""
from pathlib import Path

AGENT = Path("/home/hatch/workspace/agent")


def edit(path, old, new):
    p = AGENT / path
    text = p.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path, text.count(old), old[:70])
    p.write_text(text.replace(old, new), encoding="utf-8")
    print("edited", path)


edit(
    "ai_clip_studio/product_renderer.py",
    '''def _swept_head_range(windows, start_x, direction, gh,
                      legacy_end=None):''',
    '''def _drawn_height_factor(char: dict) -> float:
    """Drawn height / char_metrics height for one character.

    Mirrors map_character's height composition (R17-D13):
    generic characters render at perspective height x
    template ratio x stature; locked registry instances keep
    the conservative factor 1.0 (their heights are locked,
    and no loop script uses a registry name)."""
    key = str(char.get("name", "")).strip().lower()
    try:
        make_character_instance(key, height=CHAR_H)
        return 1.0
    except (ValueError, KeyError):
        pass
    template = char.get("template")
    if template not in VALID_TEMPLATES:
        template = infer_template(char)
    try:
        stature = float(char.get("stature") or 1.0)
    except (TypeError, ValueError):
        stature = 1.0
    return (TEMPLATES[template]["height"]
            / TEMPLATES["male"]["height"] * stature)


def _swept_head_range(windows, start_x, direction, gh,
                      legacy_end=None):''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''        _dress_rects = []
        try:
            _dress_rects = _dressing_rects(
                _dress_pkg, shot_cam, W, H)
        except Exception:
            _dress_rects = []
        if _dress_rects:''',
    '''        _dress_rects = []
        try:
            _dress_rects = _dressing_rects(
                _dress_pkg, shot_cam, W, H)
        except Exception:
            _dress_rects = []
        # Round 20 (R19-D1): corridors use DRAWN heights
        # (template ratio x stature), not the pre-template
        # char_metrics heights -- see _drawn_height_factor.
        _drawn_factors = {}
        for _n in names:
            _cd = _char_by_name.get(_n)
            _drawn_factors[_n] = (
                _drawn_height_factor(_cd[1]) if _cd else 1.0)
        if _dress_rects:''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                for _n in names:
                    _gx, _gy, _gh = char_metrics(
                        shot_cam, world_xs[_n], world_zs[_n],
                        base_scale=char_scales[_n])
                    if _gh <= 0:
                        continue
                    _legacy_end = None''',
    '''                for _n in names:
                    _gx, _gy, _gh = char_metrics(
                        shot_cam, world_xs[_n], world_zs[_n],
                        base_scale=char_scales[_n])
                    if _gh <= 0:
                        continue
                    _gh = _gh * _drawn_factors.get(_n, 1.0)
                    _legacy_end = None''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                        _cgx, _cgy, _cgh = char_metrics(
                            shot_cam, _cand, world_zs[_n],
                            base_scale=char_scales[_n])
                        _chw = max(0.34 * _cgh / 2.0 + 20.0,
                                   0.15 * _cgh)''',
    '''                        _cgx, _cgy, _cgh = char_metrics(
                            shot_cam, _cand, world_zs[_n],
                            base_scale=char_scales[_n])
                        _cgh = _cgh * _drawn_factors.get(_n, 1.0)
                        _chw = max(0.34 * _cgh / 2.0 + 20.0,
                                   0.15 * _cgh)''',
)
print("ALL EDITS APPLIED")
