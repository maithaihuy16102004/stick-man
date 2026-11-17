# CYCLE_11 — V5 gap (c): CONSTRAINT consumers (parsing, gating, vetoes)

Date: 2026-11-17. Owner: cinematic-detail coding agent (3rd
generation). Status: VERIFIED (tests + V5 probe + caption frame
probe). Inscription TEXTURE RENDERING is CYCLE_12 (parse +
resolve done here; nothing draws yet).

## The gap

V5 carries machine-readable directives in CONSTRAINT bullets
that no consumer read: crawl pop-up specs (SC02_SH01), meme
slots (SC06_SH02/SC13_SH01), meme vetoes (11 shots + CHAR_011),
an inscription link (SC18_SH03 -> SC19_SH02), and the LOC_015
image ban. Character CONSTRAINT bullets were dropped entirely
by the parser.

## What was built (all general)

- **NEW `constraint_specs.py`** (stdlib-only, no package
  imports): `popup_spec`, `meme_slot`, `meme_vetoed`,
  `character_meme_veto`, `inscription_spec`,
  `forbidden_image_bans`, `title_matches_ban`,
  `parse_duration_seconds`. Unknown bullets are ignored, never
  invented. Two false positives caught by the V5 probe and
  fixed: "No meme audio required" is a medium note, not a veto;
  a meme slot's QUERY/PURPOSE/licensing bullets belong to the
  slot, not to a photo card.
- **Parser**: `CONSTRAINT` added to `CHARACTER_KEYS`; character
  CONSTRAINT bullets now land in `fields["CONSTRAINT"]` via the
  existing bullet-list mechanism (one vocabulary line).
- **Adapter**: directives gain `popup_spec` / `meme_slot` /
  `meme_veto` / `inscription`; declared characters gain
  `meme_veto`; inscription `same_as` links resolve verbatim by
  bounded fixpoint (unresolvable links flagged, never invented).
- **Crawl veto (c4)**: `fetch_reference(..., forbidden=)` parses
  FORBIDDEN image bans ("Do not use images of Marble Mountains
  in Da Nang." -> head words {marble, mountains}); banned titles
  are vetoed as candidates AND purged as cached records, on
  every path. `resolve_shot_popups` threads the matched
  location's FORBIDDEN bullets to the fetcher (fetch_fn
  contract extended; test stubs updated).
- **Pop-up specs (c1)**: `resolve_shot_popups(..., popup_specs=)`
  enriches decisions mapped to specced shots: explicit query
  replaces the derived query (query_zh joins variants),
  explicit caption replaces the card caption
  (`caption_explicit`), explicit `duration_s` overrides the
  dwell rule FOR THAT CARD ONLY (`duration_source: "script"`,
  still clipped to the shot end). `no_popup` / `reference_only`
  drop before any window/network work. Specs never CREATE
  decisions (documented limit).
- **Meme vetoes (c2/c5)**: `validate_meme_overlays` gains the
  `shot_meme_veto` guard (after bad_shot, before image load);
  `vetoed_shot_indices` computes vetoed planned shots from
  directive vetoes (by directive_shot_id) and character vetoes
  (by speaker/visible names); product_flow stage 6d wires it.
  A character veto blocks the whole shot (documented: the
  validator cannot judge whether a meme is "about" a
  character).
- **Ensemble pair signal (c5)**: "two distinct" added to
  `_PAIR_MARKERS`; CONSTRAINT text joins the PAIR scan only
  (never the ensemble scans, so "No crowd" cannot declare a
  crowd). FIXES A V5 REGRESSION: Hắc Bạch Vô Thường detected as
  None on V5 (BODY_TYPE "Two distinct slender humanoids"
  matched no marker); now `pair`. Black/white robe CONTRAST
  still open (satellite suit is an HSL shift).
- **Renderer caption bar**: records with `caption_explicit`
  draw the caption as a 1-2 line strip below the photo inside
  the white frame (30->20px, ellipsis at the floor, card
  clamped in-frame). Derived captions do not render: the
  verified caption-free card look is unchanged otherwise.

## Verification

- **474 tests OK** across 10 modules (constraint_specs 24 new,
  parser/adapter incl. 6 new spec tests, crawl incl. 2 veto
  tests, popup stage incl. 7 spec tests, meme overlays incl. 5
  veto tests, ensemble incl. 3 pair tests, product_flow, meme
  policy). `test_constraint_specs` added to r26_modules.txt
  (241 modules).
- **V5 probe**: 0 parse errors; CHAR_014 -> pair, troop ->
  ensemble; 6 popup specs (SC02_SH01 + 3 reference_only + 2
  no_popup); 2 meme slots (max 1.2s); 11 shot vetoes (spot-
  checked genuine) + 1 character veto (Như Lai); inscription
  text identical across SC18_SH03/SC19_SH02 via resolution;
  LOC_015 ban {marble, mountains}.
- **Caption frame probe**
  (`acceptance_loop/probe_popup_caption.py`): card absent at
  t=0.25 (0.0 blue) and present at t=1.5 (7.8% blue) in both
  variants; captioned still shows the 2-line Vietnamese
  caption with correct diacritics, no truncation, no face
  covered; plain control shows no strip.
  Evidence: `acceptance_loop/popup_caption_probe/captioned/shot_010/f0036.png`
  and `.../plain/shot_010/f0036.png`.

## Honest limits

- Inscription textures do not render yet (CYCLE_12).
- Script pop-up specs enrich existing decisions only; a spec
  on a shot whose line names no registry location creates no
  card (no trigger exists to time it).
- The caption strip extends below the photo rect: head
  avoidance guarantees the photo rect only.
- Character-veto enforcement is shot-level (see above).

## Files

- `ai_clip_studio/constraint_specs.py` (NEW)
- `ai_clip_studio/studio_script_v1.py`
- `ai_clip_studio/studio_script_v1_adapter.py`
- `ai_clip_studio/reference_crawl.py`
- `ai_clip_studio/reference_popups.py`
- `ai_clip_studio/meme_overlays.py`
- `ai_clip_studio/ensemble_system.py`
- `ai_clip_studio/product_flow.py`
- `ai_clip_studio/product_renderer.py`
- `ai_clip_studio/tests/test_constraint_specs.py` (NEW)
- `ai_clip_studio/tests/test_studio_script_v1.py`
- `ai_clip_studio/tests/test_studio_script_v1_adapter.py`
- `ai_clip_studio/tests/test_reference_crawl.py`
- `ai_clip_studio/tests/test_reference_popup_stage.py`
- `ai_clip_studio/tests/test_meme_overlays.py`
- `ai_clip_studio/tests/test_ensemble_system.py`
