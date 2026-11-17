# CYCLE_09 — V5 gap (a): MEME_MODE wiring (mode vs policy)

Date: 2026-11-17. Owner: cinematic-detail coding agent (3rd
generation). Status: VERIFIED (tests + V5 probe).

## The gap

V5 declares `MEME_MODE: NONE` in its PROJECT block. The parser
ignored the key entirely (it was not in HEADER_KEYS, PROJECT_KEYS,
or the header regex), so every document silently defaulted to
`meme_policy CONTEXTUAL / 2-per-min` -- automatic meme insertion
stayed enabled for a script that forbids it.

## The fix (general): two knobs, never confused

| Knob | Script key | Values | Gates |
|---|---|---|---|
| Mode | `MEME_MODE` | `CONTEXT_AWARE` (default), `NONE` | AUTOMATIC insertion: may the pipeline invent placements? |
| Policy | `MEME_POLICY` | `CONTEXTUAL`, `NONE`, `ALWAYS` | VALIDATION of whatever decisions exist |

`MEME_MODE: NONE` means the beat-selection producers invent
nothing; script-marked OPTIONAL_MEME slots may still appear and
pass the full policy validation. `MEME_POLICY: NONE` remains the
stronger prohibition (refuses every decision). The distinction
is documented in `docs/MEME_AND_CRAWL_POLICY.md`.

## What changed

- **Parser** (`studio_script_v1.py`): `MEME_MODES` vocabulary;
  `doc.meme_mode` (default `CONTEXT_AWARE`) + `to_dict` meta
  entry (flows to `v1_meta` automatically); `MEME_MODE` added
  to HEADER_KEYS, PROJECT_KEYS, the header regex, and BOTH
  key-dispatch sites (legacy headers + new-dialect PROJECT
  block), with V1E007 on bad values -- the same pattern as
  MEME_POLICY. (First attempt missed the vocabulary gates and
  the key still fell through; the failing tests caught it.)
- **Policy module** (`meme_crawl_policy.py`):
  `automatic_memes_allowed(meme_mode)` -- the producer gate.
  Absent mode = standing default (True); NONE = False;
  unrecognised = fail closed (False). Also fixed a stale
  "open question" comment on the meme window constants.
- **Pipeline** (`product_flow.py` stage 6d): the effective
  `meme_mode` is recorded in `meme_overlays.json` next to the
  policy provenance; the stage comment states the mode/policy
  contract.
- **Schema** (`docs/studio_script_v1.schema.json`): `memeMode`
  def + `meme_mode` meta property + required entry.

## Verification

- **232 tests OK** (`test_studio_script_v1` +
  `test_studio_script_v1_adapter` + `test_meme_crawl_policy` +
  `test_meme_overlays` + `test_product_flow`), including:
  MEME_MODE NONE in both dialects, bad value -> V1E007,
  default CONTEXT_AWARE, mode/policy independence, schema
  conformance for the new key, gate-helper cases, and the
  adapter forwarding test. Schema JSON valid.
- **V5 probe**: `doc.meme_mode == "NONE"`,
  `v1_meta.meme_mode == "NONE"`, `meme_policy` stays
  `CONTEXTUAL`, parse errors 0.

## Files

- `ai_clip_studio/studio_script_v1.py`
- `ai_clip_studio/meme_crawl_policy.py`
- `ai_clip_studio/product_flow.py`
- `ai_clip_studio/tests/test_studio_script_v1.py`
- `ai_clip_studio/tests/test_studio_script_v1_adapter.py`
- `ai_clip_studio/tests/test_meme_crawl_policy.py`
- `docs/studio_script_v1.schema.json`
- `docs/MEME_AND_CRAWL_POLICY.md`
