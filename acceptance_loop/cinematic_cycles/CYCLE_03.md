# CYCLE_03 — Redirect #1b + #5: crawl-only pop-ups + 30s crawl proof draft

Date: 2026-11-17. Owner: cinematic-detail coding agent. Status: VERIFIED
(proof job req_cf3236eb80d3, 934 frames, 38.92s, 1920x1080 24fps,
CREATIVE_REVIEW_REQUIRED).

## What changed (all general systems, no per-script/per-character code)

### Crawl-only rewire (redirect #1 item 1)
`ai_clip_studio/reference_crawl.py`:
- `fetch_reference` takes `query_variants=None`. Per-attempt
  logic extracted into `_fetch_single_query`; attempts are the
  primary query + deduped variants in order. Cache key + record
  `"query"` use the ATTEMPT text (honest provenance); the
  relevance gate ALWAYS uses the PRIMARY query + trigger (never
  a variant's generic "film still"/"movie scene" suffixes).
  First record wins, in order.

`ai_clip_studio/reference_popups.py`:
- `deterministic_place_decisions` no longer emits a `fictional`
  key; the `is_fictional_location` import/call is gone.
- NEW `popup_query_variants(decision, location=None)`: ordered
  variants AFTER the primary query -- (1) registry location
  canonical name, (2) `english_name` from decision/location data
  IF supplied (never translated/invented; no English-name field
  exists in the current schema -- verified by grep), (3)
  location aliases in order, (4) `"{name} film still"`,
  `"{name} movie scene"` (last resort). Dedupes normalized
  forms, drops empties, excludes the primary query.
- `resolve_shot_popups`: `illustrate_fn` param REMOVED, fictional
  branch REMOVED. ALL decisions go through
  `fetch_fn(query, cache_dir, trigger=..., query_variants=...)`;
  a `fictional` flag on a decision is ignored metadata. Failures
  drop ONLY with `crawl_no_image` (reasons `fictional_place_*`
  and `illustration_failed` are gone).
- `reference_illustration.py` stays in the tree (general
  capability) but NOTHING in the pop-up flow calls it (verified:
  no `illustrate_fn` references remain anywhere in the package).

`ai_clip_studio/product_flow.py` stage 6b: `illustrate_location`
import + `illustrate_fn` arg removed; comment rewritten
crawl-only.

### Diacritic-aware relevance gate (found by proof run 1)
`ai_clip_studio/reference_crawl.py`:
- Job req_e8bfb7fea8e7 showed "Hoa khổ qua" (bitter-melon
  flowers) passing for "Hoa Quả Sơn": folding merges DISTINCT
  short words ("quả" -> "qua"), sharing "hoa"+"qua" with the
  trigger. NEW: `_fold_diacritics` (extracted),
  `_content_tokens_exact` (Unicode words, diacritics preserved;
  stopwords dropped on exact OR folded form),
  `_has_diacritics` (any non-ASCII letter), `_gate_rule`
  (count rule + single-token-name rule).
- `title_is_relevant`: folded 2-token rule unchanged for ASCII
  titles. When the title preserves diacritics, a 2-token folded
  match of only short words is collision-prone: the title must
  then match EXACTLY, or share THREE folded tokens, or share a
  folded token of 4+ letters (collisions concentrate in 1-3
  letter words; "café" still matches "cafe"). The exact regime
  also saves "đ"-initial names folding drops ("Đà Lạt").

### Photo-over-map ranking (found by proof run 1)
`ai_clip_studio/reference_crawl.py`:
- NEW `_looks_like_map(title)`: folded title matches
  map/maps/diagram/diagrams (word-boundary) or "ban do"
  ("bản đồ", with đ->d since đ does not fold). Passing
  candidates are ranked photos-first, maps last; maps are
  NEVER rejected (a map of the named place still wins when no
  photo passes). The ungated legacy path keeps first-match
  order. Cache contract unchanged: cached titles are
  re-validated against the current gate on hit (stale
  irrelevant entries purged + re-fetched), so ranking applies
  to fresh searches; a relevant cached map persists until its
  entry is purged (observed in run 2, purged surgically for
  run 3 -- one manifest entry + file, no code change).

### Segment-boundary trigger fallback (found by proof run 1)
`ai_clip_studio/reference_popups.py`:
- Job req_e8bfb7fea8e7 dropped "Vịnh Hạ Long" as
  `trigger_not_in_line`: the planner split the line mid-phrase
  ("...Vịnh Hạ" / "Long...") so no single segment contained the
  trigger. `resolve_shot_popups` now falls back to the line's
  JOINED segment texts (same join the deterministic pass uses),
  maps to the segment where the trigger STARTS, and computes
  the window from the trigger prefix present in that segment
  (via `window_trigger_by_shot`, no record-shape change).
- `validate_reference_popups` had the SAME bug (it re-checked
  the full trigger against the single segment): it now checks
  the trigger against the joined text of the record's line
  (falls back to the single shot text when the record carries
  no line_index).

### Stored-window consumption (found by proof run 3)
`ai_clip_studio/reference_popups.py` + `product_renderer.py`:
- Job req_8841ed3637fd recorded the Vịnh Hạ Long card but the
  renderer and `popup_point_events` BOTH recomputed the window
  from the single segment's text + full trigger, got None, and
  skipped the card AND the POINT event. NEW `record_window
  (popup, shot)`: the record's stored `window` (computed with
  full line context) wins when well-formed; recompute only when
  absent/malformed (hand-built records, backward compat). Both
  consumers use it; the renderer import switched from
  `popup_window` to `record_window`. Layering fixed: resolve
  computes, consumers consume.

### Proof script (feature-proof fixture, not a Mai story)
`examples/crawl_proof_01.studio.md` (NEW): PROJECT_ID
ATLAS_CRAWL_PROOF_01, 3 scenes / 5 shots / 5 narration lines,
FIRST_PERSON_ROLEPLAY. Registry LOCATIONs: LOC_NGU_HANH
("Ngũ Hành Sơn", ALIASES "núi Ngũ Hành", real), LOC_HOA_QUA
("Hoa Quả Sơn", mythological, fictional), LOC_HA_LONG ("Vịnh
Hạ Long", real). 5 deterministic decisions. Content-purpose
header states it was invented by ATLAS for this feature proof
only. The e2e script popup_e2e_01 was NOT reused: it declares
no registry LOCATIONs, so pop-ups depend on Gemini judgment;
the new script makes decisions deterministic.

## Why general
Every mechanism above is driven by script/location/decision
DATA through the shared crawl/gate/resolution/renderer paths:
query variants from registry + decision fields, gate rules from
title orthography, ranking from title semantics, segment
fallback from line/segment structure, window consumption from
the record contract. No per-script, per-text, or per-character
code. The proof script is a fixture exercising the general
flow; no production code references it.

## Tests
- 123 OK across `test_reference_crawl`,
  `test_reference_popups`, `test_reference_popup_stage`,
  `test_reference_illustration` (0.9s). New: 4 gate tests
  (folded collision rejected, long folded match, mixed
  orthography, đ-initial exact), 3 fetch tests (photo over
  map, map-only fallback, map-title detection), 4 variant
  tests, 5 `popup_query_variants` tests, 2 segment-boundary
  resolution tests, 5 `record_window`/POINT tests, 5 crawl-only
  resolution tests (rewritten from the illustration tests).
- 30 OK `test_product_flow` (stage 6b wiring).
- The validator fix was caught by the segment tests
  themselves (first run: 6 failures -- validator re-check,
  đ-folding, ungated order -- all fixed, re-run green).

## Frame evidence (proof runs, server :8788, fresh code each run)
- Run 1 req_e8bfb7fea8e7: exposed the gate false positive
  (`flat_frames/f0676.png` -- bitter-melon flower card) and the
  segment drop; map card at `f0300.png`. No burned subtitles.
- Run 2 req_6180c3f0a812: Hạ Long resolves (beach photo);
  Hoa Quả Sơn honestly dropped; Ngũ Hành still the cached map.
- Run 3 req_8841ed3637fd: Ngũ Hành photo card at
  `flat_frames/f0300.png` (coastal view from the mountain,
  character pointing); exposed the stored-window bug (shot 9
  card absent at `f0831.png`).
- Run 4 req_cf3236eb80d3 (FINAL): 3 crawl records with
  provider/license, 0 illustrated, 2 honest `crawl_no_image`
  drops (Hoa Quả Sơn, fictional, no passing still/photo).
  `flat_frames/f0831.png` -- Hạ Long beach photo card + Minh
  POINTING at it (sha256 `91035b90...` vs run 3 `015e3347...`,
  differs exactly where the fix applies);
  `flat_frames/f0300.png` hash-IDENTICAL to run 3
  (`5968d577...`, no regression on non-spanning cards).
  3 POPUP_POINT events incl. SC03_SH01_S009. No burned
  subtitles; `subtitles.srt` sidecar present. 934 frames.
- Run 4 was re-queued after a runtime SIGTERM killed the
  server + poller mid-run (req_c11e86de3434 lost, no job dir);
  no code changed between the restart and the re-queue.
- DISCLOSURE: the pipeline's standard flow auto-uploaded all
  four proof drafts to the Drive TEST folder (run 4 file
  `1iNCuZ4GyKQYNvz5DKubGyblOC424D3Gc`). No manual upload was
  made; the parent verifies/uploads per redirect #5.

## Redirect effects recorded this cycle
- Redirect #4b (emotion recipe decided, then APPROVED by Mai
  2026-11-17 13:54): temperature 0.8 default + bracket cues
  ONLY at punchline/beat line-ends, per-line emotion mapping,
  general config knobs. Queued with the VieNeu provider
  (redirects #3/#4); no code yet. Prep noted: `tts_cli_provider`
  contract + `voice_prosody.derive_line_emotion` / punchline
  beat rules are the integration points.
- Redirect #6 (SFX audibility + meme placement, queued AFTER
  this proof): mix rebalance (stems: narration -21.0 dB mean
  vs foley -41.2 dB; verify by stem measurements) + visual/audio
  meme placement producers (memekoo catalog 1,739 entries
  verified; FLAG: memekoo_templates_68837 is 13668x8184 px --
  overlay loader must cap/downscale). Scoped read-only:
  `SPEC_AUDIO_DEFAULTS` bus gains + `INTENSITY_OFFSETS` +
  per-event gains in `audio_events.py`, mixer restraint loop.

## Remaining gaps
- Plural stemming: English plural titles ("Marble Mountains")
  do not match singular query tokens ("mountain") -- recall
  limitation in the gate, NOT a correctness defect. Follow-up
  candidate; not done in this cycle.
- The shared reference cache still holds the known-wrong
  "North American Indians" entry (query "Five hundred years
  stone mountain", key eeccbf49...). Harmless: any hit
  re-validates against the current gate and purges it. Left
  in place deliberately (the purge path is the tested
  behavior).
- The proof script's environments are generic (cave-like
  interior for a mountain path in f0300) -- environment
  archetype fidelity is defect-2 / cinematic-A work, not this
  cycle's scope.
