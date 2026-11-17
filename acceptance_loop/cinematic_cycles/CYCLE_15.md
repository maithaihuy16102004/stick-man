# CYCLE_15 — V5 prop kinds: 8 new drawable kinds

Date: 2026-11-17. Discovered during CYCLE_14 verification:
V5 `prop_kinds` failed — 8 props resolved to the generic
box-with-X, including the two CYCLE_12 inscription surfaces
(the five pillars, the Buddha palm). This cycle adds the
kinds generally (CYCLE_07 pattern): vocabulary in BOTH
inference tables, legacy flat shapes in `_draw_prop`,
footprints, bottom offsets. No script ids anywhere; the
tables are vocabulary, the props are data.

## New kinds (41 total, was 33)

broom (upright straw broom: handle + bristle fan), bottle
(ceramic wine vessel: neck + round body), talisman (paper
slip: hole + red glyph strokes + cinnabar seal), pillar
(fluted column: capital + shaft + base), palm (open hand:
4 staggered fingers + thumb + pad + wrist), table (banquet
table: cloth top + dishes + legs), spear (shaft + leaf blade
+ tassel), horse (side-profile silhouette: body + neck/head
+ mane + 4 legs + tail). Footprints sized to the shape
(tall 76×170 broom/spear, 96×180 pillar, 170×120 horse,
150×70 table); all branches bottom at +0.5h.

## Ordering rules (the substance of the cycle)

- Palm BEFORE table in both tables: "bàn tay" (2 words)
  beats "bàn" (1 word) in derive's longest-match rule and
  must claim first in infer's first-match table, or every
  hand becomes furniture. Pinned by tests.
- Pillar row sits ABOVE the stone row in the RENDERER table
  only (first-match needs it; longest-match does not): a
  test caught "Cột đá" resolving to stone. Precedent:
  key-before-lock. The trait table keeps pillar in the
  cycle-15 block. The divergence is commented at both sites.
- "giáo" appears only in spear compounds: bare "giáo" would
  claim lesson plans ("giáo án"). Pinned.
- Documented edges (pinned where cheap): bare "Cột" + stone
  TYPE still resolves to stone (the name must carry the
  pillar compound); "palm" matches a hand, not a palm tree;
  "seal" matches a talisman stamp, not the animal; "bàn
  chải" (brush) is claimed by table until a brush kind adds
  the compound ahead of the table row (palm/table pattern).

## Verification

- Tests: 136 OK (`test_prop_kinds_v5` 8 new, incl. all 8 V5
  prop texts through BOTH matchers; `test_trait_derivation`
  incl. the 41-kind pin; `test_engine_stage3_locations_
  props` incl. all-pairs distinct-shapes over 41 kinds;
  `test_prop_support_rest` incl. measured bottom offsets;
  `test_prop_kinds`, `test_renderer_geometry_props`) + 43
  OK re-run after the palm redraw.
- No-steal audit over all four scripts: V4 19 props (0 new
  kinds, 0 generic), Zeus 8 (0/0), Ep1 4 (0/0), V5 24 (all
  8 new kinds exactly on their props, 0 generic).
- V5 preflight: `prop_kinds` PASS ("24 prop(s), all kinds
  renderable"); `prop_states` + `prop_state_validation`
  still PASS.
- Eye check: `acceptance_loop/cycle15_props_sheet.png` —
  all 8 read instantly at footprint size. The first palm
  draft read as a face (detached thumb, mouth-like arc);
  rebuilt with seam-hiding draw order (wrist/fingers/thumb
  first, pad over the bases) and crease lines instead of an
  arc; re-verified by sheet + the 43-test re-run.

## Honest limits

- In-context verification (kinds staged inside real V5
  shots, incl. the pillar/palm inscription surfaces at
  render scale) is deferred to the V5 closeout draft, where
  all 8 appear. The sheet proves the shapes; the draft will
  prove the staging.
- The horse is a static profile silhouette: V5's horse
  behaviours (standing/walking/eating) need action-compiler
  coverage (gap (f)), not a new shape.
- `_KIND_INFERENCE_NOUNS` (prop_system geometry fallback)
  untouched: legacy kinds have no geometry builders, and
  the fallback raises identically with or without them
  (CYCLE_07 precedent).

## Files

- `ai_clip_studio/trait_derivation.py` (PROP_KINDS, rows)
- `ai_clip_studio/product_renderer.py` (PROP_KINDS, rows,
  8 `_draw_prop` branches, bottom table)
- `ai_clip_studio/prop_system.py` (footprints)
- NEW `ai_clip_studio/tests/test_prop_kinds_v5.py`
- `ai_clip_studio/tests/test_trait_derivation.py` (41 pin)
- `acceptance_loop/cycle15_props_sheet.png` (evidence)
