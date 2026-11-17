"""R19 animation gap 1: speech-locked talk nod.

The talk nod ran as a free 0.5 Hz sine over the WHOLE shot,
nodding through the 0.35 s post-voice beat while the mouth was
closed. Gate its amplitude by the real voice segment -- the
same [0, voice_duration] span speech_mouth_envelope uses, with
the same 80 ms ramps -- evaluated at the quantized gaze-grid
time so the R16-3 step structure is preserved. speech_gate=None
keeps the exact historical behaviour (compilable nod action,
listen nods, all existing tests). Assert-guarded.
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
    "ai_clip_studio/animation/primitives.py",
    '''def nod(char, duration, freq=1.1, amp=0.10, gaze_seed=None,
        ease_sec=0.083, phase=0.0):
    """Repeated head nod (agreement / counting).

    With ``gaze_seed`` given (round 16, R15-D1), the sine is
    evaluated at the gaze fixation grid shared with the idle
    and the eyes, so the head holds pixel-flat between
    saccades instead of drifting every frame: the continuous
    talk nod overwrote the quantized idle's head_look on
    every frame (spy-logged on Loop 01 shot #14: the idle
    changed 28 times across 87 calls, the nod 85). The head
    ease (default 2 frames) is longer than the eye saccade
    ease (1 frame): a head jump inside a single frame pops.
    ``phase`` shifts the sine without shifting the grid, so
    listeners desync from the speaker while each head stays
    on its own gaze grid. Without ``gaze_seed`` the behaviour
    is exactly the historical raw-time sine (the compilable
    nod action and every other caller).
    """
    if gaze_seed is None:
        def fn(t):
            char.set_pose(head_look=amp * math.sin(
                (float(t) + phase) * 2 * math.pi * freq))
            return char
    else:
        from ..expression_library import fixation_time

        def fn(t):
            t_q = fixation_time(float(t), gaze_seed,
                                ease_sec=ease_sec)
            char.set_pose(head_look=amp * math.sin(
                (t_q + phase) * 2 * math.pi * freq))
            return char
    return fn''',
    '''def nod(char, duration, freq=1.1, amp=0.10, gaze_seed=None,
        ease_sec=0.083, phase=0.0, speech_gate=None):
    """Repeated head nod (agreement / counting).

    With ``gaze_seed`` given (round 16, R15-D1), the sine is
    evaluated at the gaze fixation grid shared with the idle
    and the eyes, so the head holds pixel-flat between
    saccades instead of drifting every frame: the continuous
    talk nod overwrote the quantized idle's head_look on
    every frame (spy-logged on Loop 01 shot #14: the idle
    changed 28 times across 87 calls, the nod 85). The head
    ease (default 2 frames) is longer than the eye saccade
    ease (1 frame): a head jump inside a single frame pops.
    ``phase`` shifts the sine without shifting the grid, so
    listeners desync from the speaker while each head stays
    on its own gaze grid. Without ``gaze_seed`` the behaviour
    is exactly the historical raw-time sine (the compilable
    nod action and every other caller).

    ``speech_gate`` (round 19): a (start, end) voice segment
    gating the amplitude -- the head nods only while speech
    is happening, still during the post-voice beat, with the
    same 80 ms attack/release ramps ``speech_mouth_envelope``
    uses. The gate is evaluated at the effective (quantized)
    time so the step structure survives. ``None`` (default)
    is ungated, exactly the historical behaviour.
    """
    def _gate(t):
        if speech_gate is None:
            return 1.0
        start, end = speech_gate
        ramp = 0.08
        attack = min(1.0, max(0.0, (t - start) / ramp))
        release = min(1.0, max(0.0, (end - t) / ramp))
        return min(attack, release)

    if gaze_seed is None:
        def fn(t):
            t = float(t)
            char.set_pose(head_look=_gate(t) * amp * math.sin(
                (t + phase) * 2 * math.pi * freq))
            return char
    else:
        from ..expression_library import fixation_time

        def fn(t):
            t_q = fixation_time(float(t), gaze_seed,
                                ease_sec=ease_sec)
            char.set_pose(head_look=_gate(t_q) * amp * math.sin(
                (t_q + phase) * 2 * math.pi * freq))
            return char
    return fn''',
)

edit(
    "ai_clip_studio/product_renderer.py",
    '''        talk_nod = nod(chars[actor], duration, freq=0.5, amp=0.08,
                       gaze_seed=_gaze_seeds.get(actor, 0))''',
    '''        # Round 19: the talk nod is gated by the real voice
        # segment -- the same span the mouth envelope uses --
        # so the head nods while speech is happening and holds
        # still through the post-voice beat.
        talk_nod = nod(chars[actor], duration, freq=0.5, amp=0.08,
                       gaze_seed=_gaze_seeds.get(actor, 0),
                       speech_gate=(0.0, float(shot.get(
                           "voice_duration", duration))))''',
)
print("ALL EDITS APPLIED")
