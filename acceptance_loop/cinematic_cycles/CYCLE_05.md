# CYCLE_05 — Pop-up card dwell (HIGH-priority redirect, 2026-11-17 14:27)

**Note on numbering:** this cycle was executed out of order — Mai watched the
crawl proof and ordered the dwell fix NEXT, ahead of the in-progress CYCLE_04
ensemble work. CYCLE_04 (ensemble/crowd system) is still in progress;
its note will be written when it checkpoints. This note covers the dwell
change set only.

## The order

Mai watched the crawl proof (job `req_cf3236eb80d3`, delivered 14:20) and
judged the pop-up cards appear/disappear TOO FAST — viewers cannot absorb
the photo. General fix ordered: longer dwell, verified by re-render + frame
sequence; Mai judges the re-render.

## The old rule (defect)

`popup_window` in `ai_clip_studio/reference_popups.py` capped every card at
`POPUP_MAX_S = 3.0`. In the proof job the shot-3 card window was
`[1.017, 4.017]` — exactly the cap — and vanished mid-line while Minh was
still talking about the place.

## The new rule (general, in `popup_window`)

Dwell = the REST of the spoken line, with a floor and a cap, bounded by the
shot end:

- `start` = trigger offset scaled by measured voice duration (unchanged).
- Speech occupies `[0, voice_duration]` inside the shot, so the card stays
  until the speaker finishes the line: `end = max(speech_end, start + floor)`.
- `POPUP_MIN_S = 5.0` — the absorb floor: ~1 s to notice the card + ~2.5 s
  to look at the photo + ~1.5 s to connect it to the narration. Applies
  whenever the shot allows; a short shot clips the card at the cut.
- `POPUP_MAX_S = 8.0` — the cap: beyond 8 s a static card overstays and
  fights narration that has moved on.
- `end = min(end, start + POPUP_MAX_S, shot_duration)`. A card never spans
  a shot boundary; one card per shot (validation) + shot-local windows
  means windows can never overlap — the next card's start is always in a
  later shot.
- The `< 0.2 s` sliver rule (no usable card) is unchanged.

No other module needed changes: the POINT event already spans the full
record window (`popup_point_events`), `point_at` raises in ≤0.8 s and HOLDS
for the whole window, the renderer pastes the card per frame from
`record_window` + `popup_scale_alpha`, and the pop SFX anchors at the window
START only. One docstring touch in `animation/primitives.py` (the "3 s
pop-up point" example now says "long pop-up point").

## Tests

Updated 2 assertions that encoded the old 3.0 s cap
(`test_window_starts_at_trigger_offset`, `test_trigger_segment_wins`) and
added `TestDwell` (9 tests) in `test_reference_popups.py`: rest-of-line
dwell, floor honored when the shot allows, cap honored, short-shot clip,
dwell never exceeds cap, sliver → None, POINT hold == window (stored and
computed), consecutive cards never overlap (global windows disjoint).

- `test_reference_popups` + `test_reference_popup_stage`: **66 tests OK**
- `test_animation_primitives` + `test_dead_primitive_wiring` +
  `test_primitives_recovery`: **36 tests OK**

## Verification render (fresh code, no Drive upload)

The server draft endpoint hardcodes `upload=True` with no API knob, and the
redirect forbids uploading — so the re-render ran the IDENTICAL pipeline
in-process via `run_product_job(upload=False)` (the documented test-run
path), in a fresh process (fresh code by construction). The server was
still restarted per protocol (pkill alone, then a separate start; 200 on
root). Driver: `~/workspace/acceptance_loop/dwell_proof_driver.py`.
Job dir: `~/workspace/agent/jobs/dwell_proof_01/` (job id `dwell_proof_01`).

- Status `CREATIVE_REVIEW_REQUIRED`, errors `[]`, 1920×1080 24fps,
  38.91 s, 17,059,621 bytes.
- New windows: shot 1 `[2.38, 3.32]` dwell 0.94 (UNCHANGED — honest
  shot-end clip); shot 3 `[1.017, 5.23]` dwell **4.213** (was 3.0, now
  runs to the shot end); shot 9 `[2.593, 3.16]` dwell 0.567 (UNCHANGED —
  honest shot-end clip). Same 2 honest `crawl_no_image` drops
  (Hoa Quả Sơn). No burned subtitles (frames confirm).

Frame-hash freshness check vs the old proof job (`req_cf3236eb80d3`),
same global timestamps, thresholded diff (dev >30):

| t (global) | old vs new | pixels dev>30 |
|---|---|---|
| 10.5 (pre-card control) | byte-identical | 0 |
| 11.5 (in-window, both) | byte-identical | 0 |
| 13.0 (mid-window, both) | byte-identical | 0 |
| 14.2 (past OLD end 14.007) | DIFFER | 186,284 |
| 14.9 (near NEW end 15.22) | DIFFER | 186,364 |
| 15.3 (next shot control) | byte-identical | 0 |

Eye-check of `new_14.2.png` and `new_14.9.png`: the Ngũ Hành Sơn photo
card is fully visible at full scale/alpha and Minh's right arm stays
extended, pointing at the card, head turned toward it — the POINT hold
matches the card's actual window across the full dwell.

Frame evidence: `~/workspace/acceptance_loop/dwell_proof_frames/`
(`new_*.png` / `old_*.png` at 10.5/11.5/13.0/14.2/14.9/15.3).

## Files

- `ai_clip_studio/reference_popups.py` (dwell rule + constants + docs)
- `ai_clip_studio/animation/primitives.py` (docstring only)
- `ai_clip_studio/tests/test_reference_popups.py` (TestDwell + update)
- `ai_clip_studio/tests/test_reference_popup_stage.py` (assertion update)

## Known limits (honest)

- Short shots still clip cards below the 5 s floor (shots 1/9 above):
  a card cannot outlive its shot, by design. If Mai still finds THOSE
  cards too fast, the lever is the segment planner (longer segments),
  not the window rule — not attempted here, no order for it.
- The dwell floor extends the card into the shot's trailing pause when
  the trigger is late in a long shot; that is the intended absorb time.
