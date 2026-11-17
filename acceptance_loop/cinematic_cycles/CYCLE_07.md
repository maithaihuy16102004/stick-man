# CYCLE_07 — Nine generic props -> real drawable kinds + two general fixes

Date: 2026-11-17. Owner: cinematic-detail coding agent (3rd
generation). Status: VERIFIED (tests + V4 preflight + eye-checked
contact sheet).

## The defect

The 480p review draft's preflight failed `prop_kinds`: 9
script-declared props resolved to the "generic" box-with-X. The
draft shipped with the advisory bypass; the fix-all order
required real drawable kinds.

## What changed (all general systems)

### Seven new prop kinds (33 total)

`trait_derivation.PROP_KINDS` + `product_renderer.PROP_KINDS`
(sync test updated), keyword rows in BOTH `PROP_KEYWORDS` and
`_PROP_KIND_KEYWORDS` (same vocabulary/order, appended AFTER the
everyday kinds), and seven hand-drawn `_draw_prop` branches in
the character line language (INK outline, flat fill, relative
coordinates, bottoms at the footprint bottom):

| Kind | Keywords (excerpt) | Shape |
|---|---|---|
| peach | quả đào, đào tiên, đào, peach, fruit | round fruit, cleft, stem, leaf |
| raft | bè gỗ, bè, raft | 5 lashed logs, end rings |
| gourd | hồ lô tiên đan, hồ lô, gourd | double bulb, waist band, stopper |
| furnace | lò bát quái, lò, furnace | bronze cauldron, rim, lid, 3 legs, fire glow |
| cloud | cân đẩu vân, mây, cloud | puff cluster, flat bottom |
| plaque | bảng chức quan, bảng, plaque | hanging lacquer board, gold glyph bars |
| pill | tiên đan, kim đan, elixir, pill | gold orb, highlight, sparkles |

Plus: `book` gains sổ/ledger/notebook/register ("Sổ sinh tử"
is a ledger). `_SIMPLE_PROP_BOTTOM` gains all seven kinds (0.5);
the pill orb is centred at +0.16h with radius 0.34h so its
measured bottom is exactly the footprint bottom.

### Ordering rules (the subtle part)

- `derive_prop_kind` breaks equal-length ties by dict order and
  `infer_prop_kind` is first-match, so container rows precede
  content rows: "Giỏ đào" stays `bag` (the basket is the
  drawable identity), "hồ lô tiên đan" is `gourd` (its 3-word
  compound beats the 2-word "tiên đan" in derive; the gourd row
  precedes the pill row in infer).
- Exact orthography, no folding: "đào" (peach) never matches
  "đao" (blade). Both directions tested.
- The renderer's bag row gains "giỏ" (trait_derivation already
  had it) so both inferences agree on baskets.

### Fix 1: `_safe_rounded_rectangle` Pillow crash (general)

Pillow's `rounded_rectangle` crashes when exactly one box
dimension is <= 1 px even at radius 0: the full_x/full_y
corner-join logic reassigns the zero radius and builds an
inverted inner rectangle. The furnace rim at shrink sizes hit
it (1.68 x 0.32 px). The guard now draws `draw.rectangle`
directly when the clamped radius is 0 -- the degradation its
docstring always promised. Normal sizes (r > 0) are unchanged.
Regression test added (FakeDraw + the tiny-size `_draw_prop`
sweep, which now includes all seven new kinds).

### Fix 2: PRIMITIVE_NAMES sync (pre-existing Phase-2 drift)

`test_primitives_match_registry` was failing: the registry has
91 primitives, `PRIMITIVE_NAMES` still listed 40 -- Phase 2
added 51 primitives without updating the list, so
`_clean_directive` silently DROPPED directives naming Phase-2
primitives (somersault, ride_prop, ...). The literal is now
generated from the authoritative registry (91 names, verified
equal by the sync test) and the count assertion updated. This
failure predates cycle 7; no cycle-7 change touches primitives.

## Verification

- **136 tests OK** across `test_prop_kinds`,
  `test_trait_derivation`, `test_prop_small_sizes`,
  `test_engine_stage3_locations_props` (distinct-shapes test
  now covers all 33 kinds), `test_prop_support_rest`
  (measured-bottom test covers all 33 kinds),
  `test_renderer_geometry_props` (13 geometry kinds untouched).
  51 more OK on re-run after the cloud redraw.
- **V4 preflight**: `prop_kinds: True - 19 prop(s), all kinds
  renderable` on the real `WUKONG_EP001_V4.studio.md` package.
  All 9 previously-generic props resolve; `giỏ_đào` stays bag;
  Zeus/Ep1 adapter pins unchanged.
- **Eye check**: `acceptance_loop/cycle07_props_sheet.png` --
  all seven shapes read at default footprint and are distinct
  from each other and from generic. The first cloud draft
  scribbled (full arcs + near-white fill); redrawn with
  top-only arcs and a blue-grey fill, re-verified by eye and
  by the distinct-shapes/bottom tests.

## Files

- `ai_clip_studio/trait_derivation.py` (kinds, keywords,
  PRIMITIVE_NAMES sync)
- `ai_clip_studio/product_renderer.py` (kinds, keywords,
  7 shapes, _SIMPLE_PROP_BOTTOM, _safe_rounded_rectangle)
- `ai_clip_studio/tests/test_trait_derivation.py`
- `ai_clip_studio/tests/test_prop_kinds.py`
- `ai_clip_studio/tests/test_prop_small_sizes.py`
