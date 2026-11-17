# P0: Narration misplacement bug — found, fixed, regression-tested

Date: 2026-11-12 20:16 (+07). Found by ATLAS during the audio timeline audit
ordered in Mai's 20:10 directive. No user action caused it; it is a
Phase B regression in ATLAS's own planner change.

## Symptom (measured, not inferred)

Cross-correlation of each TTS line WAV against the rendered stems of job
req_b741afd59822 (Ep1 re-render, failed later at the map scene):

| Line | Kind | Expected onset | Measured onset | Error |
|------|------|----------------|----------------|-------|
| L1 | narration | 7.48 s | 14.00 s | +6.52 s |
| L2 | narration | 18.35 s | 24.43 s | +6.08 s |
| L3 | narration | 31.37 s | 37.73 s | +6.36 s |
| L8 | narration | 54.79 s | 62.80 s | +8.01 s |
| L9 | narration | 69.53 s | 77.51 s | +7.98 s |
| L4–L7 | dialogue | — | — | 0.00 s (exact) |

Expected onset = shot-clock start of the line's first segment + the line
WAV's own leading silence. Every narration line started at its LAST
segment's start. The final line's computed end (77.07 + 10.632 = 87.70 s)
ran past the stem end (83.57 s): its tail was truncated in the mix.

## Root cause (proven in code)

`ai_clip_studio/product_flow.py`, inside `run_product_job`: the loop that
assigns `entry["start"]` / `entry["end"]` from the shot clock ran once per
SHOT and overwrote the entry on every visit. Before Phase B each line had
exactly one shot, so the overwrite was harmless (the v2 job
req_c4f037b79499 has zero repeated line_index values — immune by
construction). Phase B splits long lines into 2–5 s segments, so each
narration entry was overwritten with its last segment's start.

## Fix

New helper `_assign_line_starts(shots, timeline_entries)`:

- First segment wins: start = first segment's shot-clock start,
  end = start + measured voice duration (one uninterrupted narration).
- A timeline entry with no shot raises RuntimeError loudly instead of
  leaving voice unplaced.
- The inline loop in `run_product_job` now calls the helper.

Regression tests added to `ai_clip_studio/tests/test_phase_g.py`
(`TestLineStartAssignment`, 2 tests): the real Ep1 job clock
(L1 start 7.0 / end 16.792, L9 start 69.09 / end 79.722, L4 unchanged
43.71 / 45.63, every line ending within the shot clock) + the
missing-line raise. Targeted run: 6 tests OK (2 new + 4 semantic-anchor
tests). Full suite runs at integration (subagents A/B are editing).

## Impact

- The Zeus full draft (job req_e0b777f729a5, already rendered) has the
  same misplacement on its 32 narration lines. Its fix loop now covers:
  one-clock QA fix + foley headroom + this placement fix + re-mux.
  No frame re-render is needed; frames are unaffected.
- The Ep1 resume uses the fixed code. MP4-level voice-placement
  verification runs on the resumed render (no MP4 exists for the
  failed job).
- SFX line anchors that used line starts move earlier to the true line
  starts (correct behaviour). Semantic action anchors (Phase G) are
  unaffected.
