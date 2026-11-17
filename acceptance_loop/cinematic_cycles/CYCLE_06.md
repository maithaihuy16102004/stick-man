# CYCLE_06 — Standing policy: MEME_AND_CRAWL_POLICY (Mai 2026-11-17 14:42)

Date: 2026-11-17. Owner: cinematic-detail coding agent (3rd
generation). Status: VERIFIED (tests + property checks; no render
needed — enforcement logic, geometry pinned by tests + a
regression property check).

## The order

Mai's standing pipeline standard: MEME_MODE CONTEXT_AWARE, DENSITY
LOW, CRAWL_MODE SELECTIVE, STORY_PRIORITY HIGHEST; allowed/forbidden
meme contexts; crawl requirements; selective meme selection; popup
duration/placement rules; the fallback chain; "story first, comedy
second, technology third." Encode as general systems, effective
immediately.

## RESOLVED during this cycle (Mai 2026-11-17 14:52)

POPUP_DURATION 0.5–2.5s applies to MEME inserts ONLY. Crawl photo
cards keep the long dwell rule (rest-of-line, 5.0s floor, 8.0s cap,
never past shot end). The two window rules are encoded separately
with distinct names in distinct modules and must never be confused:

| Rule | Constants | Module |
|---|---|---|
| Meme overlay window | `MEME_WINDOW_MIN_S` / `MEME_WINDOW_MAX_S` (0.5–2.5s) | `meme_crawl_policy.py` |
| Crawl card dwell | `CRAWL_DWELL_MIN_S` / `CRAWL_DWELL_MAX_S` (5.0s–8.0s) | `reference_popups.py` |

`POPUP_MIN_S` / `POPUP_MAX_S` remain as backward-compatible aliases
for the crawl dwell constants. `popup_window` now uses the
canonical `CRAWL_DWELL_*` names; behavior is unchanged (the dwell
tests pass unmodified). The resolution is recorded in the policy
doc, the policy module docstring, and the `reference_popups.py`
header comment.

## What changed (all general systems)

### New module `ai_clip_studio/meme_crawl_policy.py`
Self-contained (stdlib only, no package imports — no cycles).
`POLICY` dict + enforcement helpers:
- `license_allows_commercial`: allowlist = CC0, public-domain
  marks (PDM / "public domain" / Commons "No restrictions"),
  CC BY + CC BY-SA any version (Commons long names, Openverse
  short codes). Rejects NC, ND (a card crops/rescales), GFDL,
  "copyrighted", "unknown", empty, and anything unrecognised.
- `meets_quality_floor`: 800×400 px floor.
- `forbidden_contexts_for` / `is_forbidden_context`: veto
  detection from scene-level signals (mood/cues + the planner's
  structural reveal flag + explicit twist/climax phrases in the
  spoken line only). Broad combat/serious markers are mood/cue-
  only: a punchline joking about a battle does not veto.
- `allowed_beat_kind` / `normalize_beat_kind`: the six allowed
  beat kinds.
- `meme_text_relevant`: two-regime weak relevance gate — EXACT
  orthography for labels ("khỉ" matches "KHỈ", never "khi"),
  FOLDED for tags/category (where "khi" stays a stopword). The
  exact regime drops only exact-form function words: dropping on
  the folded form would kill "khỉ" itself (found by a failing
  test during this cycle, fixed in the module).
- `meme_window_in_range`: 0.5–2.5s.
- `fallback_chain` / `next_fallback`: the ordered chain; the
  punch-in step is named `camera_punch_in_cut` — a CUT to a
  tighter framing, NEVER an in-shot zoom.

### Crawl gating `ai_clip_studio/reference_crawl.py`
- License allowlist + quality floor (800×400) enforced on every
  candidate AND every cached record, gated or legacy: a cached
  NC/unknown/short record is purged and re-fetched, never
  grandfathered. `_valid_image` now checks height as well as
  width; `fetch_reference` gained a `min_height` parameter.
- The relevance gate, photo-over-map ranking, and variant rules
  are untouched.

### Meme validation `ai_clip_studio/meme_overlays.py`
- New guards in order: policy window range
  (`meme_window_out_of_range`), forbidden-context veto
  (`forbidden_context`, with the contexts recorded), relevance
  backstop (`meme_irrelevant` — labeled decisions must share a
  token with the shot's text unless the producer attested an
  allowed beat kind), no repeated templates within a job
  (`repeat_template`). `MEME_POLICY ALWAYS` is honored as
  CONTEXTUAL: every guard still applies. `density_cap` is
  documented as a MAXIMUM, never a quota target.
- `load_overlay_frames` downscales frames above 4M pixels
  (aspect preserved): the memekoo 13668×8184 template loads to
  2584×1547 instead of OOMing the renderer (verified on the real
  file: peak RSS 1.39GB transient, fits; see limits below).

### Placement `ai_clip_studio/reference_popups.py`
- `card_rect` now chooses among FOUR candidates (upper/lower
  anchor × left/right side), fewest covered heads wins, ties in
  preference order (upper opposite-speaker, upper same-side,
  lower opposite, lower same-side). The lower anchor sits just
  above the subtitle band, so a card can dodge a high row of
  heads. Subtitle clearance (upper 62%) holds for every
  candidate. Property check: 2686 random zero-hit cases, 0
  mismatches vs the old two-candidate rule — the strengthening
  is purely additive.

### Pipeline `ai_clip_studio/product_flow.py`
- Stage 6d comment rewritten (policy guards named);
  `meme_overlays.json` gains the policy provenance string.
  Stage 6b comment names the crawl gates. No behavior change
  beyond the validator/gate wiring above.

### Doc `docs/MEME_AND_CRAWL_POLICY.md`
Verbatim policy + implementation mapping + honest limits +
the resolved two-window-rules table.

## Honest limits (documented in the policy doc)

- Verified image identity, watermark detection, and misleading
  context are HUMAN-review items: the manifest records provider/
  title/page URL/license/author/sha256 so a human can review;
  the pipeline never claims verification it cannot do.
- Face avoidance is best-effort at render time: when every
  candidate rect covers a head, the fewest-hits rect wins.
  Guaranteed avoidance needs head positions the validator does
  not have; the producer mitigates via one-per-shot + density.
- The 111MP template's transient decode peaks at ~1.39GB RSS
  (one shot's overlay load). It fits this VM; a streaming
  downscale would need format-specific draft decoding and was
  not attempted.
- The fallback chain is encoded as data + helpers; the
  beat-selection producer (queued work) implements the chain,
  including the punch-in-as-cut planner contract.

## Tests

- `test_meme_crawl_policy.py` (NEW): 43 tests OK — policy
  values, license allowlist incl. NC/ND/GFDL/unknown/case,
  quality floor incl. panorama strips, forbidden contexts
  incl. the joke-about-battle negative and word boundaries,
  beat kinds, two-regime relevance incl. the khi/khỉ
  collision, window range, fallback chain incl. cut naming.
- `test_meme_overlays.py`: +12 tests (window bounds, repeat,
  forbidden veto, reveal veto, relevance pass/fail, beat-kind
  attestation, unlabeled skip, huge-image downscale).
- `test_reference_crawl.py`: +6 tests (NC skip, all-NC None,
  unknown skip, legacy-path license gate, height-floor skip,
  cached-NC purge).
- `test_reference_popups.py`: +3 tests (lower anchor, free
  upper preference, fewest-hits tie).
- Full affected set: **220 tests OK** (policy + overlays +
  popups + crawl + popup-stage + illustration) + **30 OK**
  (`test_product_flow`) + 59 OK (`test_ensemble_system`,
  re-run). Suite list `r26_modules.txt` now 240 modules
  (test_ensemble_system + test_meme_crawl_policy added, dotted
  names verified).

## Files

- `ai_clip_studio/meme_crawl_policy.py` (new)
- `ai_clip_studio/reference_crawl.py` (license + quality gates)
- `ai_clip_studio/meme_overlays.py` (policy guards + pixel cap)
- `ai_clip_studio/reference_popups.py` (4-candidate card_rect +
  CRAWL_DWELL_* canonical names + aliases)
- `ai_clip_studio/product_flow.py` (stage comments + provenance)
- `ai_clip_studio/tests/test_meme_crawl_policy.py` (new)
- `ai_clip_studio/tests/test_meme_overlays.py`
- `ai_clip_studio/tests/test_reference_crawl.py`
- `ai_clip_studio/tests/test_reference_popups.py`
- `docs/MEME_AND_CRAWL_POLICY.md` (new)
- `acceptance_loop/r26_modules.txt` (suite list)

## Remaining for the producer work (queued, item 3)

The beat-selection pass must consume this policy: classify beats
into the six allowed kinds, veto forbidden contexts from scene
data, select from the catalogs with the relevance gate, enforce
selectivity (never quota-fill), track used templates across the
job, implement the fallback chain (punch-in as a CUT), and
generate 0.5–2.5s meme windows. The audio producer shares the
beat pass and must ALSO satisfy the existing `is_serious_scene`
+ dialogue-overlap guards.
