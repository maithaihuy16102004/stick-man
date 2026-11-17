# CYCLE_02 — Redirect #1a: no burned-in subtitles (burn_subtitles, default OFF)

Date: 2026-11-17. Owner: cinematic-detail coding agent. Status: VERIFIED.

## What changed (all general systems, no per-script/per-character code)

### Renderer: `burn_subtitles` flag, default OFF
`ai_clip_studio/product_renderer.py`:
- `_render_shot` reads `burn_subtitles` from the job dict
  (`args.get("burn_subtitles", False)`, same pattern as
  `still_only`). Both burn-in sites are gated: the frame-loop
  `draw_phrase` site and the pass-2 deferred-framing site.
  When off, no subtitle text is painted on any frame.
- `render_product_video(..., burn_subtitles=False)` and
  `render_storyboard_stills(..., burn_subtitles=False)` plumb
  the flag into every shot job.
- The shot report records `"burn_subtitles"`, and the parity
  `"captions"` metrics are populated only when burn-in is on
  (they describe what is ON the frames; with burn off the
  sidecar, not the frames, carries subtitles).
- Untouched: end-card text, map notes, pop-up card text, meme
  text (not subtitles); card/meme subtitle-zone avoidance
  stays (harmless).

### SRT sidecar exporter (new, general)
`ai_clip_studio/subtitles.py`: `format_srt_timestamp`,
`windows_to_srt`, `subs_to_srt`. The SRT carries the SAME
timing-accurate phrase windows the renderer burns (when on)
and the MP4 verifier validates -- timing is never re-derived
from text. One cue per window, continuous numbering, LF line
endings, zero-duration windows stretched to one frame.

### Pipeline wiring
`ai_clip_studio/product_flow.py`:
- Stage 9 writes `subtitles.srt` next to `subtitles.json`.
- Stage 10 passes `burn_subtitles=bool(job.config.get(
  "burn_subtitles", False))` to the renderer and the stills.
- Stage 14 subtitle evidence follows the flag: burn-on keeps
  the `frame_inspection` shape (font sizes + max lines);
  burn-off uses `sidecar_only` (`burn_subtitles: False`,
  phrase count, max_lines, sidecar name, and
  `timing_validated` computed from the stage-12b verifier's
  subtitle records: all lines "measured", no "subtitle line"
  failures).
`ai_clip_studio/server.py`: job config accepts
`burn_subtitles` (default False).

### QA gate contract
`ai_clip_studio/qa_gates.py`: `_validate_evidence` accepts a
second `subtitle_readability` evidence shape,
`type: "sidecar_only"`, requiring `burn_subtitles: False`, a
positive phrase count, max_lines/lines_per_phrase, a sidecar
file name, and `timing_validated: True`. A sidecar claim
without timing validation is insufficient evidence. The
`frame_inspection` branch is unchanged. Module docstring
rule (d) updated.

## Why general
A job-config flag + a sidecar exporter + a QA evidence shape.
No script text, character, or shot appears in any decision.
Mai adds subtitles herself on YouTube from the SRT; the
pipeline still produces and validates the timing file.

## Tests (all green, final code)
- 50 OK: `test_subtitles` (incl. 6 new SRT tests) +
  `test_qa_gates` (incl. 4 new sidecar-contract tests).
- 4 OK: new `test_burn_subtitles` (default-off paints no
  white subtitle text in the caption band while the burn-on
  render does; frames identical above the band; explicit-off
  == default; report flag + captions gating; entry-point
  plumbing).
- 245 OK (1 skipped): wider set (`test_product_flow`,
  `test_mp4_verifier`, `test_subtitle_cap_round9`,
  `test_caption_compounds`, `test_framing_round1`,
  `test_language_and_framing`, `test_ricks_parity`,
  `test_reference_popup_stage`, `test_engine_stage3_camera`,
  `test_unified_timeline`, `test_plan_shots_v2`,
  `test_semantic_regression_matrix`, `test_coverage_audit`).
- 168 OK: CYCLE_01 render set re-run against the burn-change
  code (no regressions).

## Frame evidence
- `probe_insert_recompile/shot_48/shot_048/f0032.png`
  (pass-2 insert site): red brush readable, NO subtitle text
  (previously showed "Ta tưởng thế là giải quyết").
- `probe_insert_staging2/shot_48/shot_048/f0000.png`
  (frame-loop site): NO subtitle text at the bottom.
- SRT on real job-5 data: 54 lines -> 215 cues, timestamps
  and phrases verbatim from `subtitles.json` windows.

## Redirects noted this cycle
- REDIRECT #4 (2026-11-17 13:40, voice casting + emotion):
  queued WITH redirect #3 (VieNeu provider). Knobs to build:
  per-phrase temperature (default 0.4, expressive to ~0.8,
  driven by the general `derive_line_emotion` mapping);
  synthesis-time bracket cues only at general prosody beat
  positions, never in script text or SRT; general cast map.
  Mai confirmed Ngộ Không keeps Thiện Minh; emotion-variant
  audition rendering for her comparison; defaults must be
  calibratable without code edits. No voice code in this cycle.
- REDIRECT #5 (2026-11-17 13:43, 30s crawl proof draft):
  crawl-only rewire first, then an immediate ~30s standard-
  flow proof render (fictional + real places, crawl records
  with provider/license, zero illustrated). Jumped ahead of
  the defect batch; the batch resumes after the proof.

## Known follow-ups (not this cycle)
- `ricks_parity.py` `_score_captions` reads plan caption
  metrics; with burn off there are none to score. The
  scorecard's subtitle dimension needs a sidecar mode.
  Tester-side tool, out of this change set's scope.
- The storyboard preview endpoint (`server.py` stills) uses
  the default (no burn-in). Intended.
