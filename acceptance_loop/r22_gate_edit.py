"""Round 22-1 (gate fix): the renderer gated burst_age_frames
to the PRIMARY 12-frame lifetime, so the secondary's 24-frame
life (round 21) never rendered -- _draw_sparks got no burst
extra past age 12. Extend the gate to the secondary's full
window (delay + lifetime = 30 frames). _draw_sparks already
splits primary/secondary by age; newest-strike-owns semantics
unchanged.
"""
import sys
from pathlib import Path

P = Path("/home/hatch/workspace/agent/ai_clip_studio/product_renderer.py")
src = P.read_text(encoding="utf-8")
orig = src


def rep(old, new, count=1):
    global src
    assert src.count(old) == count, (old[:60], src.count(old))
    src = src.replace(old, new)


# (1) Import the secondary constants alongside the primary one.
rep("""    _SMOKE_KINDS, _SPARK_BURST_LIFETIME,
    _draw_flames, _draw_smoke, _draw_sparks,""",
    """    _SECONDARY_BURST_DELAY, _SECONDARY_BURST_LIFETIME,
    _SMOKE_KINDS, _SPARK_BURST_LIFETIME,
    _draw_flames, _draw_smoke, _draw_sparks,""")

# (2) Extend the gate + update the comment.
rep("""                # Round 9 (R7-D4 residual): the contact burst. The
                # age window (12 frames from the latest strike
                # moment) is its own gate -- it outlives the glow
                # flash so the flying sparks arc and fade after
                # contact, and it never fires without a strike.""",
    """                # Round 9 (R7-D4 residual): the contact burst. The
                # age window is its own gate -- it outlives the glow
                # flash so the flying sparks arc and fade after
                # contact, and it never fires without a strike.
                # Round 22: the window covers the SECONDARY ember
                # spray too (delay + 24-frame life = 30 frames);
                # gating at the primary 12 left the round-21
                # persistence window unreachable in renders.""")
rep("""                    if 0 <= _age < _SPARK_BURST_LIFETIME:
                        _extra["burst_age_frames"] = _age
                        _extra["burst_strike_index"] = _si
                        break""",
    """                    if 0 <= _age < (_SECONDARY_BURST_DELAY
                                   + _SECONDARY_BURST_LIFETIME):
                        _extra["burst_age_frames"] = _age
                        _extra["burst_strike_index"] = _si
                        break""")

assert src != orig
P.write_text(src, encoding="utf-8")
print("r22 gate edit applied")
