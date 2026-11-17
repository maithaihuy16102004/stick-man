# CYCLE_16 — V5 gap (e): end-card TITLE/SUBTITLE/DISCLAIMER

Date: 2026-11-17. V5's END_CARD block declares TITLE,
SUBTITLE, and DISCLAIMER; the parser dropped all three into
`unsupported_fields` and the renderer drew only the legacy
TEXT/SECONDARY_TEXT pair on a hardcoded black frame. This
cycle wires the title block generally: parse, forward,
plan, render.

## What was built

1. Parser: `TITLE`, `SUBTITLE`, `DISCLAIMER` added to
   `END_CARD_KEYS`; `EndCard` gains `title`/`subtitle`/
   `disclaimer` dataclass fields + dispatch arms; values
   also land in `fields` verbatim via `record_field`. The
   JSON schema (`docs/studio_script_v1.schema.json`,
   `endCard` def) gains the three properties + required
   entries — a schema test caught the omission before the
   checkpoint, as designed.
2. Adapter: no change needed — `v1_end_card` is the
   dataclass `asdict`, so the new fields flow through.
3. Planner: the end-card shot carries `end_card_text`
   (TEXT wins, TITLE is the modern spelling),
   `end_card_secondary` (SECONDARY_TEXT/secondary win,
   SUBTITLE is the modern spelling), plus new
   `end_card_disclaimer` and `end_card_background` keys.
4. Renderer: `_render_end_card_image(text, secondary,
   disclaimer="", background="")` — backwards-compatible
   signature, pixel-identical default path (no disclaimer,
   no background). `_end_card_background` parses named
   colours + #RRGGBB, unknown/empty → black, never a
   crash. Text colours follow background luminance (dark
   card → light text, light card → ink text). The
   disclaimer is bottom-anchored small print (28px, 24px
   past 3 lines). The main block shrinks 56→48→40 while it
   would reach the disclaimer zone (H−180), so long titles
   never overwrite the small print. `_render_shot`'s
   end-card branch passes shot keys with card-dict
   fallbacks (title/subtitle/disclaimer/background).

## Verification

- Tests: 9 new (`test_end_card_title_block`: parser
  capture + adapter forwarding + plan_shots keys + legacy
  precedence + 5 render pixel tests) + 291 regression OK
  across parser/adapter/product_flow/ai_clip_studio/audio
  modules (300 total). One schema failure found + fixed
  mid-cycle (see above).
- V5 end-to-end: parse 0 errors; title/subtitle/
  disclaimer/background captured verbatim; no title-block
  keys remain in `unsupported_fields` (the only SUBTITLE*
  mentions are subtitle-system keys in other contexts).
- Frame: `acceptance_loop/cycle16_end_card.png` — the
  exact image the renderer writes for every end-card
  frame (the branch saves it verbatim): bold title,
  grey subtitle, small-print disclaimer at the foot,
  Vietnamese diacritics correct, no overlap.

## Honest limits / deliberate non-changes

- AUDIO (`BGM_FADE_OUT`) and NARRATION (`NONE`) stay in
  `unsupported_fields` deliberately: the mix already fades
  out over the end-card span (`fade_out_sec`, `end_card_
  mute` in the mix report) and end-card shots carry no
  spoken line by construction. No new consumer is needed;
  adding the keys with no consumer would be declaration
  without behaviour. Recorded here, not hidden.
- The shrink guard floors at 40px: a pathological title
  (700+ chars) can still reach the disclaimer zone. The
  bound is documented in code; realistic titles fit.
- BACKGROUND is a flat colour field only — no image
  backgrounds, no gradients. A script naming a picture
  gets black, honestly, not a substituted image.

## Files

- `ai_clip_studio/studio_script_v1.py` (keys + fields)
- `ai_clip_studio/product_renderer.py` (plan keys, render,
  background parse, shot branch)
- `docs/studio_script_v1.schema.json` (endCard def)
- NEW `ai_clip_studio/tests/test_end_card_title_block.py`
- `acceptance_loop/cycle16_end_card.png` (evidence)
