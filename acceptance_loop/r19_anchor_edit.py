"""R19 follow-up: safe_frame rule 2 (every OTHER fully in or
fully out) was judged on STANDING head boxes while the lead's
box was walk-path-widened. A travelling other judged OUT at
their staging mark runs INTO the crop mid-shot and ends
half-cut (Loop 02 #19 after the R18-D1 separation: Be Ti runs
380 px left from outside the SRS crop). Widen the OTHERS boxes
by their locomotion paths too, in every branch that freezes a
cropped anchor from standing boxes. Assert-guarded.
"""
from pathlib import Path

AGENT = Path("/home/hatch/workspace/agent")


def edit(path, old, new):
    p = AGENT / path
    text = p.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path, text.count(old), old[:70])
    p.write_text(text.replace(old, new), encoding="utf-8")
    print("edited", path)


P = "ai_clip_studio/product_renderer.py"

edit(
    P,
    '''    elif _anchor_st == "close_up":
        _anchor_subjects = [_walk_path_box(
            _standing_box(_anchor_lead, _head_kind), _anchor_lead)]
        _anchor_others = [_standing_box(n, "full")
                          for n in names if n != _anchor_lead]''',
    '''    elif _anchor_st == "close_up":
        _anchor_subjects = [_walk_path_box(
            _standing_box(_anchor_lead, _head_kind), _anchor_lead)]
        _anchor_others = [_walk_path_box(
            _standing_box(n, "full"), n)
            for n in names if n != _anchor_lead]''',
)
edit(
    P,
    '''    elif _anchor_st == "medium_close_up":
        _anchor_subjects = [_walk_path_box(_standing_box(
            _anchor_lead, "full" if _anchor_tier == "full" else "mcu"),
            _anchor_lead)]
        _anchor_others = [_standing_box(n, "head")
                          for n in names if n != _anchor_lead]''',
    '''    elif _anchor_st == "medium_close_up":
        _anchor_subjects = [_walk_path_box(_standing_box(
            _anchor_lead, "full" if _anchor_tier == "full" else "mcu"),
            _anchor_lead)]
        _anchor_others = [_walk_path_box(
            _standing_box(n, "head"), n)
            for n in names if n != _anchor_lead]''',
)
edit(
    P,
    '''            _anchor_subjects = [_walk_path_box(
                _standing_box(_anchor_lead, "tight"), _anchor_lead)]
            _anchor_others = [_standing_box(n, "head")
                              for n in names if n != _anchor_lead]
    elif _anchor_st == "shot_reverse_shot":''',
    '''            _anchor_subjects = [_walk_path_box(
                _standing_box(_anchor_lead, "tight"), _anchor_lead)]
            _anchor_others = [_walk_path_box(
                _standing_box(n, "head"), n)
                for n in names if n != _anchor_lead]
    elif _anchor_st == "shot_reverse_shot":''',
)
edit(
    P,
    '''    elif _anchor_st == "shot_reverse_shot":
        _anchor_subjects = [_walk_path_box(
            _standing_box(_anchor_lead, _head_kind), _anchor_lead)]
        _anchor_others = [_standing_box(n, "head")
                          for n in names if n != _anchor_lead]''',
    '''    elif _anchor_st == "shot_reverse_shot":
        _anchor_subjects = [_walk_path_box(
            _standing_box(_anchor_lead, _head_kind), _anchor_lead)]
        # Round 19 (R18-D1 follow-up): the others' boxes are
        # walk-path-widened like the lead's -- safe_frame's
        # fully-in-or-fully-out rule must judge the TRAVELLED
        # extent, not the staging mark, or a runner judged OUT
        # runs into the crop and ends half-cut.
        _anchor_others = [_walk_path_box(
            _standing_box(n, "head"), n)
            for n in names if n != _anchor_lead]''',
)
print("ALL EDITS APPLIED")
