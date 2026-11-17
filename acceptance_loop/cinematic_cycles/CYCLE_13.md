# CYCLE_13 — Standing-criteria window rules (supersedes CYCLE_05/CYCLE_06 values)

Date: 2026-11-17. Mai's standing order 15:46 supersedes two
window rules. This cycle implements both, with tests, docs, and
a full-pipeline proof render. No other behaviour changes.

## 1. Crawl-card dwell: complexity-aware 2–4s (SUPERSEDES CYCLE_05)

Old rule (CYCLE_05, now stale BY RULE, not by defect): rest of
the spoken line, 5.0s floor, 8.0s cap. New rule: dwell in
[2.0, 4.0]s depending on image complexity, synced to the spoken
line (start = trigger offset, unchanged), never past shot end.

- `reference_popups.py`: `CRAWL_DWELL_MIN_S = 2.0`,
  `CRAWL_DWELL_MAX_S = 4.0` (`POPUP_MIN_S`/`POPUP_MAX_S` aliases
  track them). `popup_window(..., complexity=None)`: dwell =
  2.0 + complexity × 2.0; None → default complexity 0.5 → 3.0s;
  out-of-range complexities clamp; shot-end clip and the 0.2s
  sliver rule unchanged.
- NEW `image_complexity(path)`: mean per-pixel grayscale
  gradient on a 128px thumbnail, scaled by 0.08, clamped to
  [0, 1]; None when the file cannot be read/decoded (never
  raises). Calibration measured 2026-11-17 on the live
  reference cache: flat colour 0.000, real photos 0.011–0.041,
  white noise 0.089 — typical photos land mid-range, busy
  images approach the cap. Lazy PIL import (the module stays
  stdlib-importable).
- `resolve_shot_popups` two-pass restructure: the provisional
  window (default complexity) still gates the network call, so
  a doomed decision never fetches; after acquisition the window
  is recomputed with the fetched image's measured complexity
  (the start recomputes identically — only the end moves; an
  unmeasurable image keeps the provisional window). Records
  carry `complexity` provenance. A script-explicit
  `duration_s` (CYCLE_11) still overrides for that card only,
  applied after the recompute.
- Placement rules from the standing order (never cover the
  main character, an important action, or subtitles; insert
  only when truly adding value) are already encoded: `card_rect`
  occlusion-aware head avoidance + subtitle-band lower anchor
  (CYCLE_06), SELECTIVE crawl mode + relevance gate. No change
  needed; "important action" avoidance beyond head avoidance is
  an honest limit (the card sits in a corner; it cannot know
  which pixels an action will occupy).

## 2. Meme reaction window narrowed: 0.5–1.5s (was 0.5–2.5s)

- `meme_crawl_policy.py`: `MEME_WINDOW_MAX_S = 1.5`
  (`POLICY["meme_window_max_s"]` tracks it); module docstring
  records the 14:52 resolution and the 15:46 narrowing.
  Comment-only updates in `meme_overlays.py` (2) and
  `product_flow.py` (1). The validator enforces the new range
  with the existing `meme_window_out_of_range` reason; no
  validator logic changed.
- V5's OPTIONAL_MEME slots (max 1.2s) sit inside the new range;
  unaffected.

## 3. Docs

`docs/MEME_AND_CRAWL_POLICY.md`: POPUP_DURATION section,
two-window-rules table, and "does NOT change" section updated;
the supersession is recorded with dates. The verbatim policy
block keeps Mai's original 0.5–2.5s wording as history with the
narrowing noted (the standing-criteria entry, not the verbatim
block, is the live rule).

## Verification

- Tests: 262 OK across 6 modules
  (`test_reference_popups` incl. rewritten TestDwell + new
  TestImageComplexity, `test_reference_popup_stage` incl. new
  ComplexityDwellTest (flat → 2.0s, noise → >3.6s, missing →
  3.0s default, script duration still wins),
  `test_meme_crawl_policy`, `test_meme_overlays` (fixtures
  moved to the new range), `test_reference_crawl`,
  `test_product_flow`).
- Full-pipeline proof render `complexity_dwell_proof_01`
  (in-process `run_product_job(upload=False)`, crawl_proof_01
  script, NO Drive upload): status CREATIVE_REVIEW_REQUIRED,
  no errors, 17MB MP4. Windows: shot 1 [2.38, 3.32] dwell
  0.94s (shot-end clip), shot 3 [1.017, 4.046] dwell 3.029s
  (complexity 0.515 — exactly the photo's calibrated gradient
  0.0412/0.08), shot 9 [2.593, 3.16] dwell 0.567s (shot-end
  clip); records carry `complexity` 0.515/0.515/0.494 with
  licences intact; 2 honest `crawl_no_image` drops (Hoa Quả
  Sơn) preserved.
- Eye check: `acceptance_loop/cycle13_card_frame.png` (t=12.5,
  mid-window shot 3): photo card up, character pointing at it,
  no face covered.

## Honest limits

- Cards in very short shots still clip below the 2s floor
  (shots 1/9: 0.94s/0.57s) — the structural limit from CYCLE_05
  persists under the new rule; the lever would be longer
  segments, not attempted, no order for it.
- Complexity is a crude gradient proxy: it separates
  "glanceable" from "needs a longer look" but does not
  understand image content. A photo whose interest is a small
  detail scores low. Documented in the function docstring.
- The CYCLE_05 dwell proof render (4.213s) is stale by rule.
  Do not re-litigate it.

## Files

- `ai_clip_studio/reference_popups.py`
- `ai_clip_studio/meme_crawl_policy.py`
- `ai_clip_studio/meme_overlays.py` (comments)
- `ai_clip_studio/product_flow.py` (comment)
- `ai_clip_studio/tests/test_reference_popups.py`
- `ai_clip_studio/tests/test_reference_popup_stage.py`
- `ai_clip_studio/tests/test_meme_crawl_policy.py`
- `ai_clip_studio/tests/test_meme_overlays.py`
- `docs/MEME_AND_CRAWL_POLICY.md`
- `acceptance_loop/cycle13_crawl_proof.py` (driver)
