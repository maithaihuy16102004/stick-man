# CYCLE_12 — Inscription texture rendering (V5 gap (c), part 3)

Date: 2026-11-17. Requirement: an inscription declared in one shot
(SC18_SH03: "Inscription: 齊天大聖到此一遊.", "Store inscription
texture for SC19.") must render IDENTICALLY in the later shot that
references it (SC19_SH02: "Exact same inscription as SC18_SH03.").
Parsing + same_as resolution landed in CYCLE_11 (constraint_specs);
this cycle adds the texture store, the renderer paste, and frame
proof. General system only: any script may declare inscriptions on
any prop surface; nothing here names Wukong, the pillar, or the
finger.

## What was built

1. NEW `ai_clip_studio/inscription_textures.py` (stdlib + Pillow
   only, no package imports):
   - `resolve_cjk_font()` — env `AI_CLIP_CJK_FONT` override, then
     Noto CJK Linux paths, then Windows/macOS faces; cached;
     index 0 of TTCs. Returns None when no CJK font exists.
   - `render_inscription_texture(text, size=96, ink, font)` —
     tightly-cropped RGBA texture, deterministic. None for blank
     text or no font: never tofu, never a crash.
   - `get_inscription_texture(...)` — module cache keyed by
     (text, size, ink, font) returning the SAME object, so
     cross-shot identity is structural, not hoped for.
   - `clear_texture_cache()`.
   - CJK fonts verified present on the VM: NotoSerifCJK /
     NotoSansCJK Regular + Bold TTCs under
     /usr/share/fonts/opentype/noto/.
2. `plan_shots` attaches `shot["inscription"]` from directives:
   only specs WITH resolved text attach; an unresolvable same_as
   leaves no key and the renderer draws nothing (never an
   invented inscription). Packages without inscriptions render
   exactly as before.
3. `_render_shot` setup resolves the anchor + texture into
   closure vars: anchor = first PROP id in
   `shot["directive_subject"]`, resolved to machine pid
   candidates (raw PROP id + v1_props NAME + matching
   `package["props"]` id — the PROP-id/slug duality; see below),
   falling back to the first entry of `shot["props"]`. No
   text/anchor/texture → no inscription.
4. `_build_frame` computes the paste per frame from the anchor's
   machine draw (centre + kind + state + shrink scale) and
   pastes in the matching depth pass: behind characters when the
   anchor state is WORLD_STATIC, in front otherwise. The paste
   re-creates the ImageDraw handle afterwards (same pattern as
   the card/overlay pastes).
5. `_prop_ink_fit(kind, w, h)` — measures the prop's VISIBLE
   shape by rendering the kind once on a temp layer and reading
   the ink bbox; returns (width fraction, centre-x fraction,
   centre-y fraction), clamped to sane ranges. The inscription
   scales to 90% of the visible width and centres on the ink
   centre, so the text reads as written ON the prop instead of
   overflowing kinds whose shape fills only part of the
   footprint box. Cached per kind per shot.

## Diagnosis story (probe failed 0-diff three times)

The probe (`acceptance_loop/probe_inscription.py`, diff method:
render candidate shots with/without inscription, diff frame 6;
then twin renders with the same text, assert full-frame
identity) returned `changed=0` on every candidate through two
probe revisions. The renderer was innocent each time; the probe
was wrong:

1. First revision used slug subjects (`như_ý_kim_cô_bổng`) —
   the anchor regex never matched a PROP id. Fixed by mapping
   slug → PROP id via package props name → v1_props id.
2. Second revision matched candidates by TIME overlap with the
   shot window — but `_shot_action_events` filters events by
   `shot_id == directive_shot_id`, so no events reached the
   probe shots at all (`action_event_ids: []`, machine draws
   empty). Fixed by matching on directive shot id.
3. Third revision matched by shot id but picked WALK events,
   which merely mention a prop and leave it pocketed
   (`prop_machine: True`, `prop_draws: []`). Fixed by
   prioritising staging verbs (PICK_UP/HOLD/PLACE/GRASP/
   SHRINK_PROP/EAT/DRINK/PRESENT/...). The probe now also prints
   `prop_draws` from the render report for diagnosis.

Lesson recorded: `_render_shot` probes must respect the
renderer’s own event-selection rules (shot_id match + staging
verbs), and the report’s `prop_draws` / `action_event_ids` fields
diagnose staging without renderer changes.

## Verification

- Unit: `test_inscription_textures.py` (8 tests: font resolves,
  CJK ink coverage >5%, Latin renders, blank → None, same inputs
  → identical bytes, different text → different bytes, cache
  identity) + `test_prop_ink_fit.py` (5 tests: book fills box,
  staff narrow, generic partial, unknown kind falls back,
  degenerate size clamps) — 13 OK. Regression slice
  (constraint_specs, prop_kinds, renderer_geometry_props,
  prop_support_rest) — 96 tests, 1 failure found and fixed
  during the cycle (degenerate-size fraction clamp in
  `_prop_ink_fit`; re-run green).
- plan_shots path: direct probe on the job-3 package — 121
  shots; resolved spec attached to exactly SC03_SH02’s shots;
  unresolved same_as left no key on SC03_SH01; no other shot
  gained a key.
- Frame probe (`acceptance_loop/probe_inscription.py`): shot 44
  PROP_005 (sổ_sinh_tử, SHRINK_PROP → IN_USE): machine draws
  `[('sổ_sinh_tử', 'IN_USE')]`, diff vs plain = 1399 changed
  pixels in bbox (918,293)-(1137,342), a compact strip on the
  prop. Twin renders with the same text are byte-identical
  (`twin frames identical: True`).
- Eye check:
  `acceptance_loop/inscription_probe/twin_a/shot_044/f0006.png`
  — real CJK glyphs (not tofu) sit inside the prop outline; the
  gripping hand occludes the middle of the text (correct depth:
  the paste precedes the grip repaint). The shot is an extreme
  close-up, so the prop — and the text — is small; legibility
  at this scale is limited by the shot framing, not the
  texture. The first fit attempt (85% of footprint) overflowed
  the visible shape; the ink-fit fix corrected it (bbox
  287×59 → 219×49).

## Honest limits

- Spinning anchors keep unrotated inscriptions (the V5 anchors
  are at-rest surfaces; rotation-aware paste not attempted).
- Inscriptions on very narrow props (staff: 10.5% visible width)
  render small — horizontal text cannot fit a thin rod. No
  vertical-text layout exists.
- The probe anchors the inscription on a job-3 (V4) shot with a
  synthetic spec; the V5 SC18→SC19 pair itself is verified only
  at the directive/spec level (CYCLE_11) until the V5 closeout
  render.
- No CJK font on a machine → no inscription drawn (silent, by
  design) rather than tofu. The VM and Mai’s PC both have Noto
  CJK per the font search paths; a font-missing environment
  would lose inscriptions without an error. Flagged, not
  fixed: a warning would need a diagnostics channel the
  renderer does not currently surface per shot.

## Files

- NEW `ai_clip_studio/inscription_textures.py`
- NEW `ai_clip_studio/tests/test_inscription_textures.py`
- NEW `ai_clip_studio/tests/test_prop_ink_fit.py`
- `ai_clip_studio/product_renderer.py` (import, plan_shots
  attachment, `_prop_ink_fit`, `_render_shot` setup,
  `_build_frame` paste)
- Probe: `acceptance_loop/probe_inscription.py` (acceptance
  tooling, rides the push as usual)

## Standing-order note (2026-11-17 15:46)

This cycle completed under the prior rules; no superseded rule
touches inscription rendering. The standing order’s
complexity-aware crawl dwell (2–4s) and narrowed meme window
(0.5–1.5s) are CYCLE_13 work.
