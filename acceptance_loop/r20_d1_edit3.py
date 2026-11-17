"""R20-D1 revision 2: exclude distant-backdrop kinds; record
unresolved from the FINAL staging state only.

(1) skyline elements (distant_house/house_*/tower_*) are
horizon backdrop at z ~ -20 -- characters should stand in
front of them. (2) The first version recorded unresolved
from mid-loop history, so an element cleared by a later
push stayed on the list. Now: oscillation / no-push breaks
record from the break round's coverage (positions are final
there); the success break records immovable-covered ids;
an 11th evaluation-only round records whatever 10 push
rounds could not clear.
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
    '''_DRESSING_SKIP_KINDS = frozenset({"cloud", "smoke", "steam"})''',
    '''_DRESSING_SKIP_KINDS = frozenset({
    "cloud", "smoke", "steam",
    # Distant backdrop (z ~ -20): horizon houses/towers.
    "distant_house", "house_roof", "house_chimney",
    "house_window", "distant_tower", "tower_spire",
    "tower_window"})''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''            _dress_seen: set = set()
            _dress_last_movable: list = []
            for _dround in range(10):''',
    '''            _dress_seen: set = set()
            # 10 push rounds + 1 evaluation-only round: the
            # unresolved record reflects the FINAL staging.
            for _dround in range(11):''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                _movable_covered = [
                    (_n, _r) for _n, _r in _covered
                    if _n not in _hc_anchored
                    and _n not in _hc_blocked]
                for _n, _rect in _covered:
                    if (_n, _rect) not in _movable_covered \\
                            and _rect["id"] not in _unresolved_dressing:
                        _unresolved_dressing.append(_rect["id"])
                if not _movable_covered:
                    break
                _dress_last_movable = _movable_covered
                _dpushed = False''',
    '''                if _dround == 10:
                    # Evaluation-only round: whatever 10 push
                    # rounds could not clear stays unresolved.
                    for _n, _rect in _covered:
                        if _rect["id"] not in _unresolved_dressing:
                            _unresolved_dressing.append(_rect["id"])
                    break
                _movable_covered = [
                    (_n, _r) for _n, _r in _covered
                    if _n not in _hc_anchored
                    and _n not in _hc_blocked]
                if not _movable_covered:
                    # Nothing movable left to push; elements
                    # still covered by anchored/blocked
                    # characters are unresolved.
                    for _n, _rect in _covered:
                        if _rect["id"] not in _unresolved_dressing:
                            _unresolved_dressing.append(_rect["id"])
                    break
                _dpushed = False''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''                if not _dpushed:
                    for _n, _rect in _movable_covered:
                        if _rect["id"] not in _unresolved_dressing:
                            _unresolved_dressing.append(_rect["id"])
                    break
            else:
                # Rounds exhausted with elements still
                # covered: record, never silently drop.
                for _n, _rect in _dress_last_movable:
                    if _rect["id"] not in _unresolved_dressing:
                        _unresolved_dressing.append(_rect["id"])
        _head_clearance["dressing_moves"] = _dressing_moves''',
    '''                if not _dpushed:
                    # No feasible push this round; positions
                    # are final, so the current coverage is
                    # the unresolved record.
                    for _n, _rect in _covered:
                        if _rect["id"] not in _unresolved_dressing:
                            _unresolved_dressing.append(_rect["id"])
                    break
        _head_clearance["dressing_moves"] = _dressing_moves''',
)
print("ALL EDITS APPLIED")
