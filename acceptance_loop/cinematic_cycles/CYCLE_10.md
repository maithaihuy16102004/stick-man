# CYCLE_10 — V5 gap (b): CONSTRAINT-bullet location overrides

Date: 2026-11-17. Owner: cinematic-detail coding agent (3rd
generation). Status: VERIFIED (tests + V5 probe).

## The gap

SC05_SH02/SC14_SH02 carry CONSTRAINT bullets ("Shot location
override: LOC_004." / LOC_011) but `shot.location_override`
stayed None: only the explicit `LOCATION_OVERRIDE:` key set it.
The bullets' own fallback ("If unsupported, split location into
separate scene") would have fragmented scenes and QA counts.

## The fix (general)

- **Parser** (`studio_script_v1.py`):
  `_constraint_location_override` reads a shot's CONSTRAINT
  bullets (list or inline string) for the first "Shot location
  override: <id-or-name>" bullet (case-insensitive lead-in, one
  trailing period stripped). The validation pass applies it to
  `shot.location_override` when no explicit LOCATION_OVERRIDE
  key set one; the existing V1E018 check then validates the
  value against declared LOCATIONs (id or NAME). Other bullets
  -- including the split-scene fallback notes -- are ignored:
  the override IS supported, so no split is needed.
- **No adapter/renderer change**: the directive already
  forwards `location_override`, and `plan_shots._apply_location`
  already resolves it against trait blocks. The parser was the
  only missing link.

## Verification

- **133 tests OK** (`test_studio_script_v1` +
  `test_studio_script_v1_adapter`): bullet override by id, by
  name, explicit key wins, unknown id -> V1E018, unrelated
  bullets leave None, and the override reaching the shot
  directive.
- **V5 probe**: parse errors 0; SC05_SH02 ->
  `location_override: LOC_004`, SC14_SH02 -> `LOC_011`.

## Files

- `ai_clip_studio/studio_script_v1.py`
- `ai_clip_studio/tests/test_studio_script_v1.py`
- `ai_clip_studio/tests/test_studio_script_v1_adapter.py`
