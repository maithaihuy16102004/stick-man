# V1 OUTPUT SPEC — STUDIO SCRIPT V1 parser output contract for Phase B

**Purpose.** This document is the complete, verified contract for what the
STUDIO SCRIPT V1 parser emits, written for the Phase B adapter author. It
describes the `to_dict()` output shape field by field, the grammar the
parser actually implements, the error model, and the exact contents of the
first test vector (the Episode 01 fixture). Every structural claim below
was verified against the parser source and against a real parse run; the
fixture-derived JSON in §3 is output captured from that run, not
reconstructed by hand.

**Sources read in full (2026-11-12):**

| Source | Path |
|---|---|
| Parser (stdlib-only, ~1,930 lines) | `/home/hatch/workspace/video-16x9-v2/ai_clip_studio/studio_script_v1.py` |
| SPEC (single source of truth) | `/home/hatch/workspace/video-16x9-v2/docs/STUDIO_SCRIPT_V1_SPEC.md` |
| JSON Schema (parsed-output shape) | `/home/hatch/workspace/video-16x9-v2/docs/studio_script_v1.schema.json` |
| Template | `/home/hatch/workspace/video-16x9-v2/docs/STUDIO_SCRIPT_V1_TEMPLATE.md` |
| Documented example | `/home/hatch/workspace/video-16x9-v2/examples/hitler_ep01.studio.md` |
| Validation fixture (read-only) | `/home/hatch/workspace/video-upstream/fixtures/episode01_hitler_1914_munich/script.txt` |

**Verification performed.** Parser test file run read-only from the
working-tree root: `python3 -m unittest
ai_clip_studio.tests.test_studio_script_v1` → **86 tests, OK** (3.375 s
in this run). The fixture was parsed read-only with
`parse_studio_script_v1()`; the resulting `to_dict()` is inventoried in
§8. A small synthetic in-memory parse (no files written) was used to
verify the shapes the fixture does not exercise (SHOT, LOCATION, PROP,
GLOBAL_AUDIO, QA, OUTPUT, END_CARD, explicit LINE_IDs, VFX, NONE
semantics) and the edge behaviours flagged in §9. No server was contacted,
no render was run, no file other than this one was created or modified.

**Standing rule (non-negotiable).** Character `head_ratio` is locked to
**0.34**, valid range **0.33–0.35 inclusive**. The upstream V5.1 default
of **0.42 is never valid** in V1: a script requesting it (or any
out-of-range value) is a validation error (V1E009). No consumer may fall
back to 0.42. When `HEAD_RATIO` is omitted, the value is 0.34.

**How to read this spec.** §1–§2 cover the API and the line model.
§3 gives the complete `to_dict()` structure (one full scene in JSON plus
field tables for every other block). §4 documents every block type and
content line. §5–§7 cover format detection, the snapshot hash, LINE_IDs,
errors, strict/lenient behaviour, and `unsupported_fields`. §8 is the
exact fixture inventory (the adapter's first test vector). §9 lists
gaps, ambiguities, and parser quirks. §10 summarises SPEC §15 (planner
trait contract). §11 is a short adapter checklist derived from the above.

Conventions: "parser" means `studio_script_v1.py` as read; "SPEC" means
`STUDIO_SCRIPT_V1_SPEC.md` with section numbers as cited. Field names in
`to_dict()` output are `lower_snake_case`; script keys are
`UPPER_SNAKE_CASE`. JSON `null` is Python `None`.

---

## 1. Public API

Module: `ai_clip_studio.studio_script_v1`. Stdlib-only (`hashlib`,
`json`, `re`, `dataclasses`, `typing`). No per-story code: no story,
character, or location names are hardcoded. Run Python from the working
tree root `/home/hatch/workspace/video-16x9-v2/`.

### 1.1 Entry points

| Entry point | Signature / behaviour |
|---|---|
| `parse_studio_script_v1(text, strict=False)` | Module-level function. Returns a `StudioScriptV1Document`. Never raises on invalid content unless `strict=True`. This is the entry point the tests use (92 call sites in the test file). |
| `StudioScriptV1Parser().parse(text, strict=False)` | Class method behind the function. The parser holds no state between calls (all parse state is local to one `parse()` call), so one instance may be reused. |
| `detect_format(text)` | Returns `"studio_v1"` or `"freeform"` (see §5). The parser does **not** call it: the caller must route. Calling `parse_studio_script_v1()` on free-form text parses it as V1 (yielding V1E020/V1E023 and `unsupported_fields` entries), it does not fall back. |
| `StudioScriptV1Error` | Exception raised by strict parsing. Carries `.issue` (the `ValidationIssue`) and formats as `line {line}: [{code}] {message}`. |

There is **no** `parse_file` helper: the caller reads the file and passes
a `str`. There is no file lookup, no meme resolution, and no duration
estimation anywhere in the module (deliberate differences from the
upstream parser, stated in the module docstring).

### 1.2 Document object

`StudioScriptV1Document` (dataclass) exposes:

| Member | Meaning |
|---|---|
| `to_dict() -> dict` | The contract output. Key order is fixed: `format`, `snapshot_hash`, `is_valid`, `meta`, `characters`, `locations`, `props`, `scenes`, `global_audio`, `constraints`, `qa`, `output`, `end_card`, `unsupported_fields`, `validation_errors`, `warnings`. Nested objects come from `dataclasses.asdict`, so `to_dict()` returns fresh deep-copied plain data on every call. |
| `to_json() -> str` | `json.dumps(to_dict(), ensure_ascii=False, indent=2)`. Verified: `json.loads(doc.to_json()) == doc.to_dict()`. |
| `is_valid` (property) | `True` iff `validation_errors` is empty. `warnings` and `unsupported_fields` never affect validity. |
| `spoken_lines` (property) | All spoken lines flattened across scenes, in document order. |
| `audio_cues` (property) | All `scene.audio_cues` flattened. **Excludes** `vfx_cues`: VFX cues live only in each scene's `vfx_cues` list and are never included here. |
| `get_character(name)` | Case-insensitive lookup (trim + collapse whitespace + Unicode casefold) by declared character name. Returns `None` when absent. |
| `get_location(location_id)` | **Exact** (`==`) match on the LOCATION block id — no normalisation, unlike the scene LOCATION resolution in §4.5, which is normalised. Do not assume the two agree on oddly-cased ids. |
| `source_text` | The exact raw input string, kept on the object (`repr=False`). **Not** present in `to_dict()`/`to_json()`: a JSON consumer cannot re-derive the input text or re-verify the hash from the JSON alone (see gap G23). |
| `snapshot_hash` | SHA-256 hex of the raw input (see §6). |

### 1.3 Dataclasses (all fields appear in `to_dict()` via `asdict`)

`ValidationIssue`, `UnsupportedField`, `ScriptCharacter`,
`ScriptLocation`, `ScriptProp`, `ScriptSpokenLine`, `ScriptAudioCue`,
`StudioScriptShot`, `StudioScriptScene`, `GlobalAudio`, `QAConfig`,
`OutputConfig`, `EndCard`, `StudioScriptV1Document`. Field-by-field
documentation is in §3–§4.

### 1.4 Constants (vocabularies the adapter must match exactly)

| Constant | Values |
|---|---|
| `HEAD_RATIO_DEFAULT` / `MIN` / `MAX` | `0.34` / `0.33` / `0.35` |
| `SHOT_TYPES` | `establishing`, `medium`, `close_up`, `extreme_close_up`, `over_the_shoulder`, `reaction`, `object_insert`, `tracking`, `shot_reverse_shot` (must match `camera_planner.SHOT_TYPES`; duplicated here to stay stdlib-only) |
| `TRANSITIONS` | `CUT`, `DISSOLVE`, `FADE`, `FADE_TO_BLACK`, `MATCH_CUT`, `WIPE` |
| `CAMERA_MOVEMENTS` | `STATIC`, `PAN_LEFT`, `PAN_RIGHT`, `TILT_UP`, `TILT_DOWN`, `DOLLY_IN`, `DOLLY_OUT`, `TRACKING`, `CRANE_UP`, `CRANE_DOWN`, `HANDHELD` |
| `ASPECT_RATIOS` | `16:9`, `9:16` |
| `MEME_POLICIES` | `CONTEXTUAL`, `NONE`, `ALWAYS` |
| `PRIORITIES` | `REQUIRED`, `OPTIONAL` |
| `AMBIENCE_MODES` | `LOOP`, `ONCE` |
| `INTENSITIES` | `LOW`, `MEDIUM`, `HIGH` |
| `RESOLUTIONS` | `1920x1080`, `1280x720` |
| `FRAME_RATES` | `24`, `25`, `30` (ints) |
| `AUDIO_BUSES` | `narration`, `dialogue`, `ambience`, `foley`, `sfx`, `bgm` |
| `NARRATOR_ALIASES` | `narrator`, `người kể chuyện`, `người dẫn chuyện`, `dẫn chuyện` (normalised form; checked before character matching) |
| `NARRATOR_SPEAKER` | `"Narrator"` (canonical speaker value) |
| `PRODUCTION_TAGS_IN_SPEECH` | `LOCATION:`, `ACTION:`, `CAMERA:`, `SFX:`, `GAIN_DB:` (exactly these five; `MEME:` is not one) |
| Key tuples | `HEADER_KEYS`, `CHARACTER_KEYS`, `LOCATION_KEYS`, `PROP_KEYS`, `SHOT_KEYS`, `SCENE_KEYS`, `GLOBAL_AUDIO_KEYS`, `QA_KEYS`, `OUTPUT_KEYS`, `END_CARD_KEYS` — the recognised keys per context; anything else in that context lands in `unsupported_fields` (see §7.3). |

---

## 2. Line model (what the parser actually implements)

- **Encoding/lines.** Input is a `str`, split with `splitlines()` (LF,
  CRLF, and lone CR all split). Each line is `strip()`ped; a leading BOM
  (`\ufeff`) is stripped after the strip. Blank lines and comment lines
  (first non-whitespace character `#`) are ignored everywhere. There is
  no inline-comment syntax: `#` later in a line is part of the value.
- **Line numbers** are 1-based, counting every physical line of the raw
  input including blanks and comments. Every parsed node records its
  source `line`. Document-level errors use line `0`.
- **`KEY: value`.** The key is the text before the FIRST colon; values
  may contain further colons. Keys are case-insensitive; values preserve
  Unicode/Vietnamese verbatim apart from the line-level trim (leading /
  trailing whitespace removed, internal whitespace preserved exactly).
- **Case rules.** Keys and block-header keywords are case-insensitive.
  Enum values match case-insensitively and are stored in canonical form
  (UPPER_SNAKE_CASE, except SHOT `TYPE` which is lower_snake_case).
  `AUTO`, `NONE`, `ALL`, and booleans `true`/`false` are case-insensitive.
  Speaker/identifier matching additionally normalises by trimming,
  collapsing internal whitespace runs to one space, and Unicode
  casefolding; the stored speaker is the canonical declared CHARACTER
  name (or `Narrator`).
- **Blocks and context.** Header keys are recognised ONLY before the
  first block header (`context is None`). A block header ends the
  previous block of any kind. Lines belong to the innermost open block.
  A document-level block header inside a scene implicitly ends the
  scene. `END_SCENE` closes the current scene/shot context and resets
  context to `None`; `END_SCRIPT` does the same and otherwise carries no
  data. Neither terminator is required. Non-scene blocks may appear
  before or after scenes; references resolve over the whole document,
  so forward references are allowed.
- **SHOT context.** Lines after a `SHOT` header belong to that shot
  until the next `SHOT`/`SCENE` header, `END_SCENE`, or end of document.
  Content lines in SHOT context are scoped to the shot (`shot_id` set).
  Exceptions: `TRANSITION:` always attaches to the enclosing SCENE even
  in SHOT context; scene-only keys (`LOCATION`, `TIME_OF_DAY`, `MOOD`,
  `VISUAL`) in SHOT context go to `unsupported_fields`, not to the scene.
- **Empty values.** `KEY:` with an empty value is preserved as `""` for
  free-text fields and SCENE titles, but is an error for enum, numeric,
  boolean, and block-name fields (empty CHARACTER/LOCATION/PROP name or
  SHOT id → V1E019). An absent `PROJECT:` is "unspecified" (`null`), not
  an error.
- **Lists.** `TRAITS`, `FEATURES`, `PALETTE`, `FORBIDDEN`,
  `INTERACTION`, and SHOT `VFX` split on `;` with empty segments
  ignored. `PROP SCENES` splits on `,` (empty segments ignored).
- **Spoken text is never rewritten.** No case, punctuation, word, or
  translation changes; only the §2 line-level trim applies. Only spoken
  lines are ever TTS input; nothing else (VISUAL, ACTION, CAMERA,
  VOICE_NOTE, cues, headers, block fields) is spoken content.

---

## 3. Complete `to_dict()` structure

### 3.1 Top level

16 keys, always present, in this order. `format` is the constant
`"studio_script_v1"` (there is no separate version-number field, and the
marker line / detection path is not preserved in the output).

| Key | Type | Required? | Notes |
|---|---|---|---|
| `format` | `str` | always | Constant `"studio_script_v1"`. |
| `snapshot_hash` | `str` | always | 64 lowercase hex chars; SHA-256 of the exact raw input (see §6). |
| `is_valid` | `bool` | always | `validation_errors` empty. Check this FIRST: when `false`, individual fields may violate the enums/ranges in this spec (see §7.2). |
| `meta` | object | always | Header values (§3.2). |
| `characters` | array of character | always (may be `[]`) | Document order. |
| `locations` | array of location | always (may be `[]`) | Document order. |
| `props` | array of prop | always (may be `[]`) | Document order. |
| `scenes` | array of scene | always (may be `[]`, but then V1E020) | **Document order, not numeric order.** |
| `global_audio` | object | always | Always present with defaults even when the block is absent (§3.6). |
| `constraints` | array of `str` | always (may be `[]`) | `GLOBAL_NEGATIVE_CONSTRAINTS` lines, document order, verbatim. |
| `qa` | object | always | Always present with defaults (§3.7). |
| `output` | object | always | Always present with defaults (§3.8). |
| `end_card` | object or `null` | always | `null` when no `END_CARD:` block; consumers must not invent one (§3.9). |
| `unsupported_fields` | array | always (may be `[]`) | See §7.3. Non-fatal. |
| `validation_errors` | array | always (may be `[]`) | Sorted by line number (stable); line `0` = document-level. See §7.1. |
| `warnings` | array | always | **Always `[]` in this parser**: nothing ever appends to it (verified by source inspection). There is no warning channel in practice. |

The JSON Schema (`studio_script_v1.schema.json`, draft 2020-12,
`additionalProperties: false` everywhere) describes this shape for a
**valid** document. It is owned by the parser stream; SPEC §13 states
the SPEC wins on any conflict. Known schema-text nits are listed in §9.4.

### 3.2 `meta` (headers)

| Key | Type | Required / default | Enum / validation |
|---|---|---|---|
| `project` | `str` or `null` | optional; `null` = absent/unspecified | Free text. No upstream default is inherited. |
| `language` | `str` | default `"vi-VN"` | Free text (BCP 47 style); stored verbatim. |
| `genre` | `str` or `null` | optional; `null` = absent | Free text. |
| `visual_style` | `str` or `null` | optional; `null` = absent | Single field for the `STYLE`/`VISUAL_STYLE` alias (§4.1). There is **no** separate `style` field. |
| `aspect_ratio` | `str` | default `"16:9"` | `16:9`, `9:16` (exact match, case-sensitive); else V1E007, default kept. |
| `target_duration` | `str` | default `"AUTO"` | `"AUTO"` or a plain non-negative decimal number of seconds as a **string** (verbatim, e.g. `"12.5"`); no unit suffix; else V1E012, previous value kept. Note: unlike scene/shot durations there is **no** parsed `target_duration_seconds` field — the adapter must parse the string (gap G25). |
| `tone` | `str` or `null` | optional; `null` = absent | Free text. |
| `meme_policy` | `str` | default `"CONTEXTUAL"` | `CONTEXTUAL`, `NONE`, `ALWAYS` (case-insensitive, stored upper); else V1E007, default kept. |
| `meme_max_per_minute` | `int` | default `2` | Integer ≥ 0; else V1E008, default kept. |

Duplicate header keys → V1E006, first value kept, later occurrence
skipped. A header key appearing after the first block header is **not**
a header: it is interpreted in block context (in a scene it lands in
`unsupported_fields`; verified: `PROJECT:` inside a scene → unsupported,
`project` stays `null`).

### 3.3 `characters[]` — `ScriptCharacter`

| Key | Type | Default | Notes |
|---|---|---|---|
| `name` | `str` | (from header, required) | Display name, verbatim (trimmed). Duplicate names (normalised) → V1E001; **both** blocks are kept in the array. |
| `role` | `str` | `""` | Free text. |
| `appearance` | `str` | `""` | Free text. Prose such as "đầu tròn 42%" is just text; it is never parsed as a ratio. |
| `traits` | `str[]` | `[]` | `;`-separated, empty segments ignored, order preserved. |
| `costume` | `str` | `""` | Default outfit, free text. |
| `costume_changes` | object[] | `[]` | Each `{"scene_number": int, "outfit": str, "line": int}`. Repeatable, one per scene; same-scene repeat → V1E006 (second not recorded); bad format → V1E019; unknown scene → V1E018 at finalisation. |
| `voice` | `str` | `"AUTO"` | Kept verbatim. **No voice-id resolution is performed** (gap G2). |
| `voice_style` | `str` | `""` | Free text. |
| `head_ratio` | `float` | `0.34` | Locked range 0.33–0.35. Non-numeric → V1E008, default kept. Out of range (including 0.42) → V1E009 **and the out-of-range value is still stored** (verified: `0.42` stored with V1E009). Adapter must check `is_valid` before trusting this field. |
| `identity_id` | `str` | character `name` | Defaults to `name` at finalisation when `IDENTITY_ID` is absent/empty. Duplicate identity ids across *distinct* names → V1E001. |
| `line` | `int` | (header line) | 1-based source line of the `CHARACTER:` header. |

All CHARACTER fields except `COSTUME_CHANGE` are single-valued:
a repeat → V1E006, first value kept.

### 3.4 `locations[]` — `ScriptLocation` (all 12 environment fields)

| Key | Type | Default | Notes |
|---|---|---|---|
| `id` | `str` | (from header, required) | Block id; scenes reference it. Duplicate ids (normalised) → V1E002; both blocks kept. |
| `name` | `str` | `""` | Display name. |
| `period` | `str` | `""` | Historical period / era. |
| `geography` | `str` | `""` | Free text. |
| `architecture` | `str` | `""` | Free text. |
| `features` | `str[]` | `[]` | `;`-separated distinctive features. Must be visible in the render (SPEC §11.2). |
| `foreground` | `str` | `""` | Depth layer 1. |
| `midground` | `str` | `""` | Depth layer 2. |
| `background` | `str` | `""` | Depth layer 3. |
| `lighting` | `str` | `""` | Free text. |
| `weather` | `str` | `""` | Free text. |
| `palette` | `str[]` | `[]` | `;`-separated colours. |
| `forbidden` | `str[]` | `[]` | `;`-separated forbidden elements; must not appear in the render. |
| `line` | `int` | (header line) | 1-based source line of the `LOCATION:` header. |

All LOCATION fields are optional and single-valued (repeat → V1E006,
first kept). An absent field means "unspecified" (`""`/`[]`), never "use
another location's value". An entirely empty LOCATION block is valid.
There is no `location_keyword` or scene-package key in V1 output (gap G3).

### 3.5 `props[]` — `ScriptProp`

| Key | Type | Default | Notes |
|---|---|---|---|
| `name` | `str` | (from header, required) | Duplicate names (normalised) → V1E001; both kept. |
| `description` | `str` | `""` | Free text. |
| `owner` | `str` | `""` | Stored verbatim. `"NONE"` (any case) = belongs to no character; `""` = unspecified. Any other value must match a declared CHARACTER name (normalised) or V1E018 at the PROP header line. |
| `scenes` | `int[]` | `[]` | Comma-separated scene numbers. Empty when `all_scenes` is true, and also when the field is absent (indistinguishable — see below). Unknown scene numbers → V1E018. Bad format (non-integer part) → V1E019, list stays `[]`. |
| `all_scenes` | `bool` | `false` | `true` iff `SCENES: ALL`. When true, `scenes` is `[]` by construction. |
| `interactions` | `str[]` | `[]` | `;`-separated verbs. |
| `line` | `int` | (header line) | 1-based source line of the `PROP:` header. |

Note: an absent `SCENES` field and `SCENES: ALL` both yield
`scenes == []`; only `all_scenes` distinguishes them. All PROP fields
are single-valued (repeat → V1E006, first kept).

### 3.6 `global_audio` — `GlobalAudio` (6 buses + mix parameters)

Always present. The `buses` list is a constant. Gains accept any float
the Python `float()` constructor accepts — including `inf`/`nan`
(verified: `SFX_GAIN_DB: inf` parses valid; the SPEC's "any finite
float" is not enforced). Non-numeric → V1E008, default kept. No range
validation. Duplicate field in the block → V1E006, first kept.
Duplicate `GLOBAL_AUDIO:` block → V1E006, but the second block is still
processed and its fields overwrite the first block's (verified).

| Key | Type | Default | Bus / meaning |
|---|---|---|---|
| `narration_gain_db` | `float` | `0.0` | Narration bus. |
| `dialogue_gain_db` | `float` | `0.0` | Dialogue bus. |
| `ambience_gain_db` | `float` | `-18.0` | Ambience bus. |
| `foley_gain_db` | `float` | `-12.0` | Foley bus — **V1 defines no foley cue syntax**, so this configures a bus no script data can ever feed (SPEC §10.1, Appendix B item 3). |
| `sfx_gain_db` | `float` | `-6.0` | SFX bus. |
| `bgm_gain_db` | `float` | `-18.0` | BGM bus. |
| `bgm_ducking_db` | `float` | `-6.0` | Extra BGM attenuation during speech. |
| `master_limit_db` | `float` | `-1.0` | Final-mix ceiling. |
| `buses` | `str[]` | `["narration", "dialogue", "ambience", "foley", "sfx", "bgm"]` | Constant; informational only. |

### 3.7 `qa` — `QAConfig`

Always present with defaults. Duplicate block → V1E006 (second block
still processed, overwriting). Duplicate field → V1E006, first kept.

| Key | Type | Default | Validation |
|---|---|---|---|
| `min_score` | `float` | `8.0` | 0–10 inclusive. Non-numeric → V1E008; out of range → V1E010; either way the default (or prior valid value) is kept. |
| `require_technical` | `bool` | `true` | `true`/`false` only (case-insensitive); else V1E011, default kept. `yes`/`no`/`1`/`0` are rejected. |
| `require_creative_review` | `bool` | `true` | As above. |
| `language_gate` | `bool` | `true` | As above. |
| `max_hard_fails` | `int` | `0` | Integer ≥ 0; else V1E008, default kept. |

### 3.8 `output` — `OutputConfig`

Always present with defaults. Duplicate block → V1E006 (second block
still processed). Duplicate field → V1E006, first kept. On any invalid
value the default is kept and an error is recorded.

| Key | Type | Default | Validation |
|---|---|---|---|
| `resolution` | `str` | `"1920x1080"` | `1920x1080`, `1280x720` (exact, case-sensitive); else V1E007. |
| `fps` | `int` | `24` | `24`, `25`, `30`; parsed with `int()` so `"24.0"` fails; else V1E007. |
| `format` | `str` | `"MP4"` | `MP4` only (case-insensitive input, stored `"MP4"`); else V1E007. |
| `draft_folder` | `str` | `"drive:drafts"` | Free text (a label, not a resolved path — gap G19). |
| `master` | `str` | `"MANUAL_ONLY"` | `MANUAL_ONLY` only (case-insensitive input); **any other value → V1E017**. A Master is never automatic. |

### 3.9 `end_card` — `EndCard` or `null`

`null` when the document has no `END_CARD:` block. Duplicate block →
V1E006; the second block **replaces** the first entirely (a new object
is created). Duplicate field → V1E006, first kept.

| Key | Type | Default | Validation |
|---|---|---|---|
| `text` | `str` | `""` | Free text. |
| `duration` | `float` | `3.0` | **Seconds only; `AUTO` is rejected** (V1E012). The parser requires a **positive** plain number: `0` is rejected (V1E012, default kept) — note the SPEC §5.10 table says "non-negative"; the parser is stricter (ambiguity A1). No unit suffix. |
| `style` | `str` | `""` | Free text. |
| `line` | `int` | (header line) | 1-based source line of the `END_CARD:` header. |

### 3.10 `constraints[]` — `GLOBAL_NEGATIVE_CONSTRAINTS`

Array of verbatim strings in document order. The block accepts two line
forms only: `- <text>` and `NO: <text>`. Any other line in the block →
`unsupported_fields`. Duplicate block → V1E006; the second block's
lines are still appended. There are no ids, categories, or severities
(gap G18).

### 3.11 `validation_errors[]` / `warnings[]` — `ValidationIssue`

| Key | Type | Notes |
|---|---|---|
| `line` | `int` | 1-based source line; `0` = document-level (V1E020, V1E023 only). |
| `code` | `str` | `V1E001`–`V1E024` (see §7.1). The schema constrains the pattern to `^V1E0\d\d$`. |
| `message` | `str` | Human-readable; names the field/value involved. Messages are not a stable API — match on `code`, not on message text. |

Errors are collected from all phases and then **sorted by line**
(stable sort), so document-level (line 0) errors come first. All errors
found are reported together, not just the first. `warnings` is always
`[]` (see §3.1).

### 3.12 `scenes[]` — `StudioScriptScene`

| Key | Type | Default | Notes |
|---|---|---|---|
| `number` | `int` | (from header) | Positive integer; leading zeros allowed (`SCENE 01` → `1`). Duplicate numbers (by numeric value) → V1E003; both scenes kept. Numbers need not be consecutive. Production order is document order. |
| `title` | `str` | `""` | May be empty (the one header part allowed to be empty). |
| `line` | `int` | (header line) | 1-based source line of the `SCENE` header. |
| `location_ref` | `str` or `null` | `null` | The declared LOCATION block id (verbatim as declared) when the scene's `LOCATION:` value matches an id under §2 normalisation; otherwise `null`. Resolution happens at finalisation against ALL declared LOCATION blocks regardless of block order. |
| `location_text` | `str` | `""` | Inline free-text location when no LOCATION id matches (legacy form, kept verbatim). Empty when `location_ref` is set. Exactly one of `location_ref` / non-empty `location_text` carries the location; both empty means no `LOCATION:` line. |
| `time_of_day` | `str` | `""` | Free text. Single-valued (repeat → V1E006, first kept). |
| `mood` | `str` | `""` | Free text. Single-valued. |
| `duration` | `str` | `"AUTO"` | Verbatim: `"AUTO"` (normalised to upper) or the numeric string as written (e.g. `"12.50"` stays `"12.50"`). Single-valued. Invalid → V1E012, verbatim string kept, `duration_seconds` stays `null`. |
| `duration_seconds` | `float` or `null` | `null` | Parsed seconds when `duration` is numeric and ≥ 0; `null` for `AUTO` and for invalid values. The adapter should use this field, not parse `duration`. |
| `visual` | `str` | `""` | Free text. Single-valued. Never spoken. |
| `actions` | `str[]` | `[]` | Scene-level `ACTION:` lines, in order, verbatim. Repeatable. **Only lines outside SHOT context land here**: an `ACTION:` line inside a shot becomes that shot's `action` field instead (see §3.13). Never spoken. |
| `expressions` | object[] | `[]` | Scene-level `EXPRESSION:` lines, in order. Each `{"character": str or null, "expression": str, "line": int}`. The `character` prefix (text before the first colon) is split at parse time; a line with no colon yields `character: null`. Prefix must resolve to a declared CHARACTER or narrator alias or V1E018. Note the asymmetry with shot expressions (§3.13). Never spoken. |
| `camera` | `str` | `""` | Scene-default camera description (free text) for content outside explicit SHOTs. Single-valued. Never spoken. |
| `camera_movement` | `str` | `"STATIC"` | `CAMERA_MOVEMENTS` enum; invalid → V1E007, default kept. Single-valued. |
| `voice_note` | `str` | `""` | **Last** `VOICE_NOTE:` value seen in the scene wins — including notes written inside SHOT context, which overwrite the scene value too (verified behaviour; see gap G12). Never spoken, never passed to TTS. |
| `meme_note` | `str` | `""` | Legacy scene field (§4.9). Single-valued (repeat → V1E006, first kept). Never spoken, never discarded, never put in `unsupported_fields`. Carries no rendering effect by itself. |
| `transition` | `str` | `"CUT"` | `TRANSITIONS` enum. May appear as a scene field and/or as a content line; same value in both positions is allowed, different values → V1E006 (first wins). Invalid → V1E007, previous/default kept. Attaches to the scene even when written inside SHOT context. |
| `sfx_none` | `bool` | `false` | `true` iff `SFX: NONE` appeared in the scene. Explicit prohibition, distinct from "no SFX line". Coexisting with real SFX cues → V1E024. |
| `ambience_none` | `bool` | `false` | As above for `AMBIENCE: NONE`. |
| `bgm_none` | `bool` | `false` | As above for `BGM: NONE` / `MUSIC: NONE`. |
| `meme_none` | `bool` | `false` | As above for `MEME: NONE`. |
| `shots` | shot[] | `[]` | Shots in document order (§3.13). A scene with no shots is valid (the fixture has none at all). |
| `spoken_lines` | spoken-line[] | `[]` | All spoken lines of the scene (including shot-scoped ones), in document order (§3.14). |
| `audio_cues` | cue[] | `[]` | SFX/AMBIENCE/BGM/MEME cues in document order (§3.15). NONE lines produce no cue. |
| `vfx_cues` | cue[] | `[]` | VFX content-line cues in document order, same object shape as `audio_cues` with `cue_type: "VFX"` (§3.15). Shot-field VFX does **not** land here (it lands in `shot.vfx`). |

**Ordering caveat (important for the adapter).** Within a scene,
`actions`, `expressions`, `spoken_lines`, `audio_cues`, and `vfx_cues`
are five separate lists; the original interleaving between them (e.g.
whether an ACTION came before or after a NARRATION line) is **not**
preserved except through the per-node `line` numbers. To reconstruct
true document order across kinds, merge by `line` (gap G5).

### 3.13 `shots[]` — `StudioScriptShot`

A shot exists only inside a SCENE; a `SHOT` header outside any scene →
V1E019 and the shot is dropped. Shot ids must be unique **within** their
scene (V1E004; duplicates still appended); the same id may be reused in
another scene. All eight shot fields are single-valued within the shot
(repeat → V1E006, first kept) — including `ACTION`, `EXPRESSION`, and
`VFX`, which behave differently at scene level.

| Key | Type | Default | Notes |
|---|---|---|---|
| `id` | `str` | (from header, required) | Full trimmed remainder of the header; may contain spaces. Missing id → V1E019. |
| `line` | `int` | (header line) | 1-based source line of the `SHOT` header. |
| `type` | `str` | `""` | Normalised lower_snake `SHOT_TYPES` value. `""` when missing (→ V1E013) or unknown (→ V1E014). Input normalisation: case-insensitive, spaces/hyphens → underscores (`CLOSE-UP` → `close_up`, verified). |
| `type_raw` | `str` | `""` | `TYPE` value exactly as written. `""` only when the `TYPE` line is absent entirely — this is how V1E013 (missing) is distinguished from V1E014 (unknown). Diagnostics/review only; no pipeline stage should key off it. |
| `camera` | `str` | `""` | Free text. |
| `camera_movement` | `str` | `"STATIC"` | `CAMERA_MOVEMENTS` enum; invalid → V1E007, default kept. |
| `subject` | `str` | `""` | Stored verbatim. Must match a declared CHARACTER name, a PROP name, or a narrator alias (normalised) or V1E018 at the shot's header line. (The narrator-alias acceptance is parser behaviour beyond the SPEC §5.5 text — see §9.4.) `""` = no subject specified. |
| `duration` | `str` | `"AUTO"` | As scene `duration`: verbatim string. |
| `duration_seconds` | `float` or `null` | `null` | As scene `duration_seconds`. |
| `action` | `str` | `""` | Single string (not a list). Set by an `ACTION:` line in SHOT context **or** by the SHOT `ACTION` field — they are the same thing; the parser cannot distinguish them. |
| `expression` | `str` | `""` | **Raw string, not parsed**: `"An: lo"` stays `"An: lo"` (verified). The character prefix is validated (V1E018) but not split out, unlike scene-level expressions. The adapter must re-parse this string if it needs the prefix (gap G13). |
| `vfx` | `str[]` | `[]` | `;`-separated names from a SHOT `VFX` field line **without** a pipe segment. A `VFX:` line **with** `|` inside a shot bypasses this field and becomes a `vfx_cues` entry scoped to the shot instead. No trigger/line per name is recorded here. |
| `voice_note` | `str` | `""` | Set only by a `VOICE_NOTE:` line written **while this shot is open**. The running scene voice note is *not* copied into the shot (verified: a shot whose spoken line inherited the scene note still has `voice_note: ""`). |
| `spoken_line_ids` | `str[]` | `[]` | LINE_IDs of spoken lines written while this shot is open, in order. The spoken lines themselves live in `scene.spoken_lines` with `shot_id` set; this list is the reverse index. |

`TYPE` is the only required shot field (V1E013 when the `TYPE` line is
absent). There is no shot-duration default derivation: `AUTO` stays
`AUTO` (gap G1).

### 3.14 `spoken_lines[]` — `ScriptSpokenLine`

| Key | Type | Notes |
|---|---|---|
| `line_id` | `str` | Canonical LINE_ID, `L` + zero-padded number (`L001`, …, `L1000` keeps all digits). Unique across the document when valid; duplicates → V1E005 but both lines are still recorded with the same id. See §7.4 for the full scheme. Pattern in schema: `^L\d+$`. |
| `speaker` | `str` | Canonical declared CHARACTER name (case as declared), or `"Narrator"`. Resolution happens at finalisation, so characters declared after the scene still resolve. Undeclared speaker → V1E015, speaker kept verbatim as written. |
| `text` | `str` | Spoken text, verbatim, never rewritten. |
| `kind` | `str` | `"narration"` or `"dialogue"`. `NARRATION:` lines and narrator-alias speakers are always `"narration"` — including `DIALOGUE:` lines whose speaker is a narrator alias (alias precedence). Bare narrator lines are `"narration"`; other bare lines are `"dialogue"`. |
| `voice_note` | `str` | Snapshot of the running scene `VOICE_NOTE` at the moment the line was parsed (the most recent `VOICE_NOTE:` line in the scene, or `""`). It is **scene-scoped, not speaker-scoped**: in the fixture, Hitler's second line in Scene 2 carries Bà Chủ Nhà's voice note (see §8.4). Never spoken. |
| `scene_number` | `int` | Owning scene number. |
| `shot_id` | `str` or `null` | Containing shot id, or `null` when the line is directly in the scene. |
| `line` | `int` | 1-based source line of the spoken line. |

There is **no** voice field on a spoken line: the adapter must join
`speaker` → `characters[].voice` (and handle `Narrator` separately —
gap G2). There is no duration, timing, or subtitle-split data (gap G1/G10).

### 3.15 `audio_cues[]` / `vfx_cues[]` — `ScriptAudioCue`

One shared shape for SFX, AMBIENCE, BGM, MEME, and VFX cues. Fields
that do not apply to a cue type are empty (`""` / `null`), never omitted.

| Key | Type | Notes |
|---|---|---|
| `cue_type` | `str` | `"SFX"`, `"AMBIENCE"`, `"BGM"`, `"MEME"`, or `"VFX"`. VFX cues appear only in `vfx_cues`; the other four only in `audio_cues`. |
| `name` | `str` | Cue name = first pipe segment, verbatim (trimmed). Never resolved to a file. For VFX, one cue is emitted per `;`-separated name on the line (same `line`, same trigger). |
| `trigger` | `str` | `TRIGGER` subkey value, verbatim, or `""`. May be a LINE_ID or free action text — **the output does not distinguish the two** (no `trigger_kind` field; gap G6). Recorded verbatim at parse time; resolution is a timeline-stage concern (V1E022, never raised by the parser). |
| `priority` | `str` | SFX: `REQUIRED` (default) or `OPTIONAL`; invalid → V1E007, `REQUIRED` kept. MEME: `OPTIONAL` (default) or `REQUIRED`; invalid → V1E007, `OPTIONAL` kept. AMBIENCE/BGM/VFX: always `""`. |
| `mode` | `str` | AMBIENCE only: `LOOP` (default) or `ONCE`; invalid → V1E007, `LOOP` kept. All other types: `""`. |
| `intensity` | `str` | BGM only: `LOW`, `MEDIUM` (default), `HIGH`; invalid → V1E007, `MEDIUM` kept. All other types: `""`. |
| `gain_db` | `float` or `null` | MEME only, when `GAIN_DB:` is given; **no default** (`null` when absent). Non-numeric → V1E008, `null` kept. All other types: always `null`. |
| `scene_number` | `int` | Owning scene number. |
| `shot_id` | `str` or `null` | Containing shot id, or `null` when the cue is directly in the scene. |
| `line` | `int` | 1-based source line of the cue. |
| `source_key` | `str` | Original key as written, uppercased: `"SFX"`, `"AMBIENCE"`, `"BGM"` or `"MUSIC"` (legacy alias — the fixture's BGM cues all carry `"MUSIC"`), `"MEME"`, `"VFX"`. Diagnostics/review only; the audio stage treats `BGM` and `MUSIC` identically. |

Pipe-segment rules (shared): `<name> | SUBKEY: value | ...`; subkeys
may appear in any order; keys are case-insensitive; a subkey appearing
twice on one line → V1E006, **first** value wins; unknown subkeys →
`unsupported_fields` with key `"<CUE>.<SUBKEY>"` (e.g. `SFX.FOO`) and
the cue is still recorded; a segment without `KEY:` form is recorded
under the pseudo-subkey `__unparsed__` and likewise lands in
`unsupported_fields`. A `NONE` name with any pipe segment → V1E021,
and the NONE flag is still set (see §4.7).

Cardinality: SFX lines are unlimited per scene. AMBIENCE, BGM/MUSIC
(shared slot), and MEME allow at most **one real cue per scene**; a
second real cue → V1E006 and the cue is still recorded. NONE lines do
not count toward this limit; NONE + real cues of the same type in the
same scene → V1E024 at finalisation (error line = scene header line).

### 3.16 `unsupported_fields[]` — `UnsupportedField`

| Key | Type | Notes |
|---|---|---|
| `key` | `str` | Upper-cased key as split from the line (e.g. `FOO_BAR`, `SFX.FOO`, `STYLE` for the alias loser); `"FREE_TEXT"` for lines with no `KEY:` shape. |
| `value` | `str` | Full remainder of the line (trimmed), or the whole line for `FREE_TEXT`. |
| `line` | `int` | 1-based source line. |
| `context` | `str` | Where it appeared: `"document"`, a singleton block name (`"global_audio"`, `"constraints"`, `"qa"`, `"output"`, `"end_card"`), `"character:<name>"`, `"location:<id>"`, `"prop:<name>"`, `"scene:<n>"`, or `"shot:<id>"` (shot context wins over scene context when a shot is open). |

Full semantics in §7.3.

### 3.17 Full scene JSON (Scene 1 of the fixture, captured verbatim)

This is the complete `to_dict()["scenes"][0]` for the fixture
(§8), showing every key of a scene, a spoken line, and all four cue
types exactly as emitted. Note `location_ref: null` with inline
`location_text` (no LOCATION blocks exist in the fixture),
`camera_movement: "STATIC"` (no `CAMERA_MOVEMENT:` line was written),
`shots: []`, `expressions: []`, `vfx_cues: []`, and `source_key:
"MUSIC"` on the BGM cue.

```json
{
  "number": 1,
  "title": "Căn gác Munich và bức tranh ế ẩm",
  "line": 41,
  "location_ref": null,
  "location_text": "Căn phòng trọ số 34 Schleißheimer Straße, Munich, Mùa xuân 1914",
  "time_of_day": "Sáng",
  "mood": "Thất vọng, chua chát",
  "duration": "AUTO",
  "duration_seconds": null,
  "visual": "Căn gác xép trọ nhỏ hẹp tại Munich, ánh nắng rọi qua cửa sổ mái lên chiếc bàn gỗ chất đầy tranh màu nước vẽ cảnh Nhà thờ Đức Bà Munich.",
  "actions": [
    "Hitler buông cọ vẽ xuống bàn, bần thần nhìn bức tranh màu nước vừa hoàn thành nhưng không ai mua, thở dài não nề."
  ],
  "expressions": [],
  "camera": "Cận cảnh bức tranh màu nước vẽ Nhà thờ Frauenkirche trên bàn, sau đó lùi chậm ra trung cảnh để lộ căn gác xép chật chội.",
  "camera_movement": "STATIC",
  "voice_note": "Hitler — Giọng bàng hoàng, cay đắng, chán nản cùng cực.",
  "meme_note": "Nhấn mạnh sự chua chát khi giấc mơ họa sĩ tại Munich hoàn toàn bế tắc.",
  "transition": "DISSOLVE",
  "sfx_none": false,
  "ambience_none": false,
  "bgm_none": false,
  "meme_none": false,
  "shots": [],
  "spoken_lines": [
    {
      "line_id": "L001",
      "speaker": "Adolf Hitler",
      "text": "Vẽ cả tuần trời mà chẳng bán nổi một bức... Người Munich chỉ thích uống bia, chẳng ai thèm ngó ngàng nghệ thuật cả!",
      "kind": "dialogue",
      "voice_note": "Hitler — Giọng bàng hoàng, cay đắng, chán nản cùng cực.",
      "scene_number": 1,
      "shot_id": null,
      "line": 52
    }
  ],
  "audio_cues": [
    {
      "cue_type": "SFX",
      "name": "Paint brush set down on wooden table",
      "trigger": "Đặt cọ vẽ xuống bàn gỗ",
      "priority": "REQUIRED",
      "mode": "",
      "intensity": "",
      "gain_db": null,
      "scene_number": 1,
      "shot_id": null,
      "line": 54,
      "source_key": "SFX"
    },
    {
      "cue_type": "AMBIENCE",
      "name": "Quiet Munich attic room tone",
      "trigger": "",
      "priority": "",
      "mode": "LOOP",
      "intensity": "",
      "gain_db": null,
      "scene_number": 1,
      "shot_id": null,
      "line": 55,
      "source_key": "AMBIENCE"
    },
    {
      "cue_type": "BGM",
      "name": "Melancholic piano solo",
      "trigger": "",
      "priority": "",
      "mode": "",
      "intensity": "MEDIUM",
      "gain_db": null,
      "scene_number": 1,
      "shot_id": null,
      "line": 56,
      "source_key": "MUSIC"
    },
    {
      "cue_type": "MEME",
      "name": "ối dồi ôi",
      "trigger": "Ngay sau khi buông cọ vẽ và thở dài về tranh ế ẩm",
      "priority": "OPTIONAL",
      "mode": "",
      "intensity": "",
      "gain_db": -12.0,
      "scene_number": 1,
      "shot_id": null,
      "line": 58,
      "source_key": "MEME"
    }
  ],
  "vfx_cues": []
}
```

A SHOT object as emitted (from the synthetic verification parse, not
the fixture — the fixture has no shots) is shown here so the adapter
has a real example of every shot key, including the normalisation of
`TYPE: CLOSE-UP` → `close_up` with `type_raw` preserved:

```json
{
  "id": "SH01",
  "line": 39,
  "type": "close_up",
  "type_raw": "CLOSE-UP",
  "camera": "",
  "camera_movement": "DOLLY_IN",
  "subject": "O",
  "duration": "3",
  "duration_seconds": 3.0,
  "action": "chay",
  "expression": "An: lo",
  "vfx": ["mo", "sang"],
  "voice_note": "",
  "spoken_line_ids": ["L010"]
}
```

---

## 4. Block types and content lines (grammar → output mapping)

This section states, for each script construct, its syntax, its output
destination, and its validation. Field tables are in §3; this section
adds the grammar rules and legacy forms. SPEC section references are
given for the normative text.

### 4.1 Headers (SPEC §4) → `meta`

Keys: `PROJECT`, `LANGUAGE`, `GENRE`, `STYLE`, `VISUAL_STYLE`,
`ASPECT_RATIO`, `TARGET_DURATION`, `TONE`, `MEME_POLICY`,
`MEME_MAX_PER_MINUTE`. All optional; recognised only before the first
block header. Duplicate → V1E006, first wins.

**`STYLE` / `VISUAL_STYLE` alias rule.** Both map to the single field
`visual_style`. One present → its value. Both present with equal values
→ that value. Both present with different values → `VISUAL_STYLE` wins
regardless of order, and the `STYLE` value is recorded in
`unsupported_fields` with its own line number (verified in both orders).
There is no separate `style` field in the output, and no upstream header
defaults are inherited (`PROJECT`/`GENRE`/`VISUAL_STYLE`/`TONE` absent
means `null`).

**Duration values.** `TARGET_DURATION` accepts `AUTO` or a plain
non-negative decimal number of seconds. No unit suffix is defined:
`"30s"` is invalid (V1E012). The value is stored as a string.

### 4.2 CHARACTER (SPEC §5.1) → `characters[]`

Header: `CHARACTER: <name>`. Fields: `ROLE`, `APPEARANCE`, `TRAITS`,
`COSTUME`, `COSTUME_CHANGE` (repeatable), `VOICE`, `VOICE_STYLE`,
`HEAD_RATIO`, `IDENTITY_ID`. A character need not speak; visual-only
characters are valid. Unknown fields in the block → `unsupported_fields`
with context `character:<name>`. A header with an empty name → V1E019
and no block is opened (subsequent lines stay in the previous context).

### 4.3 LOCATION (SPEC §5.2) → `locations[]`

Header: `LOCATION: <id>`. All 12 fields optional: `NAME`, `PERIOD`,
`GEOGRAPHY`, `ARCHITECTURE`, `FEATURES`, `FOREGROUND`, `MIDGROUND`,
`BACKGROUND`, `LIGHTING`, `WEATHER`, `PALETTE`, `FORBIDDEN`. Unknown
fields → `unsupported_fields` with context `location:<id>`.

**Disambiguation.** A `LOCATION:` line inside a scene is a scene field,
not a block header. A `LOCATION:` line at document level (or in any
non-scene block context) opens a LOCATION block. The parser checks
scene context first for this header.

### 4.4 PROP (SPEC §5.3) → `props[]`

Header: `PROP: <name>`. Fields: `DESCRIPTION`, `OWNER`, `SCENES`,
`INTERACTION`. Unknown fields → `unsupported_fields` with context
`prop:<name>`.

### 4.5 SCENE (SPEC §5.4) → `scenes[]`

Header: `SCENE <n>: <title>`. Fields: `LOCATION`, `TIME_OF_DAY`, `MOOD`,
`DURATION`, `VISUAL`, `TRANSITION` (see §3.12), plus content lines
(§4.7–§4.9) and SHOT blocks (§4.6). A V1 document must contain at least
one SCENE (V1E020). Malformed headers — `SCENE:` with no number,
`SCENE <non-number>:`, `SCENE <n>` with no colon — → V1E019 and the
line is skipped (no scene opened). A `LOCATION:` value matching a
declared LOCATION id (normalised) becomes `location_ref`; anything else
stays inline `location_text` and is never an error (SPEC §11.4).

### 4.6 SHOT (SPEC §5.5) → `scene.shots[]`

Header: `SHOT <id>:` — inside a SCENE only, colon required, nothing
after the colon. Fields: `TYPE` (required), `CAMERA`,
`CAMERA_MOVEMENT`, `SUBJECT`, `DURATION`, `ACTION`, `EXPRESSION`,
`VFX`. Content lines written in SHOT context are scoped to the shot.

- `TYPE` enum: the nine `SHOT_TYPES` values (§1.4), canonical
  lower_snake_case; input is normalised (case-insensitive, spaces and
  hyphens → underscores). Missing → V1E013; unknown → V1E014. No other
  shot type may be invented; a new one requires a SPEC amendment.
- `CAMERA_MOVEMENT` enum: the eleven `CAMERA_MOVEMENTS` values (§1.4),
  canonical UPPER_SNAKE_CASE; invalid → V1E007.
- `SUBJECT` rules: stored verbatim; must resolve to a CHARACTER name, a
  PROP name, or a narrator alias, else V1E018 at the shot header line.
  The check runs at finalisation over the whole document.
- Malformed headers: `SHOT:` with no id → V1E019. A `SHOT` header with
  trailing text after the colon (`SHOT SH01: extra`) does **not** match
  the header pattern and falls through to bare-line handling, where it
  becomes a spoken line with speaker `SHOT SH01` (→ V1E015 at
  finalisation; verified). A `SHOT <id>` line with no colon lands in
  `unsupported_fields` as `FREE_TEXT`.

### 4.7 Content lines — spoken lines (SPEC §6.1–§6.2, §7)

Forms (all produce `ScriptSpokenLine` entries in `scene.spoken_lines`):

| Form | Speaker / kind |
|---|---|
| `NARRATION: <text>` | `Narrator` / `narration` |
| `NARRATION [Lnn]: <text>` and `NARRATION: [Lnn]: <text>` | As above, explicit LINE_ID (§7.4) |
| `DIALOGUE: <Speaker>: <text>` (+ `[Lnn]` variants) | Declared CHARACTER / `dialogue`, unless the speaker is a narrator alias → `Narrator` / `narration` |
| Bare `<SPEAKER>: <text>` (legacy) | As `DIALOGUE:`; cannot carry an explicit LINE_ID |

Rules:

- `DIALOGUE:` without a `<Speaker>: <text>` shape → V1E019, line not
  recorded. Empty `NARRATION:` text → V1E019, line not recorded.
- The speaker must be a declared CHARACTER (normalised match) or a
  narrator alias, else V1E015 at finalisation; the line is still
  recorded with the speaker as written.
- **Narrator-alias precedence.** Alias matching is checked before
  character matching: a bare `NGƯỜI DẪN CHUYỆN: ...` line is narration
  even though a CHARACTER of that name is declared (this is exactly
  what happens in the fixture — see §8.4).
- **Bare-line recognition (parser behaviour, read carefully).** A
  `SOMETHING: ...` line inside a scene that matches no known key is
  treated as bare dialogue only if it "looks like a name": multi-word
  pre-colon text, title-case text, or a narrator alias. A **single
  all-caps token** (e.g. `MINH: ...`) is treated as an unknown field
  key and lands in `unsupported_fields` — **even when a CHARACTER of
  that name is declared** (verified: `MINH:` → unsupported, `Minh:` →
  dialogue). A single all-caps token containing `_` is likewise an
  unknown key. A bare line with an empty value is not spoken. A line
  whose pre-colon part matches a known scene/header key is never bare
  dialogue. Any other unmatched line → `unsupported_fields`, never
  spoken text.
- Production tags inside spoken text → V1E016; the line is still
  recorded (see §7.4).

### 4.8 Content lines — non-spoken scene/shot lines

| Line | Output | Rules |
|---|---|---|
| `ACTION: <text>` | Scene: appended to `scene.actions`. Shot context: sets `shot.action` (single-valued, dup-checked). | Free text, verbatim, repeatable at scene level. Never spoken. No closed vocabulary: the animation stage owns the supported-action vocabulary (SPEC §12.3, Appendix B item 7). |
| `EXPRESSION: <Character>: <expr>` / `EXPRESSION: <expr>` | Scene: appended to `scene.expressions` as `{character, expression, line}` (`character: null` for the bare form). Shot context: sets `shot.expression` as one raw string. | Character prefix must resolve (V1E018). Never spoken. See the asymmetry note in §3.13 (gap G13). |
| `CAMERA: <text>` | Scene: `scene.camera` (default shot). Shot: `shot.camera`. | Free text, single-valued per scene/shot. Never spoken. |
| `CAMERA_MOVEMENT: <enum>` | Scene: `scene.camera_movement`. Shot: `shot.camera_movement`. | Enum (§1.4); invalid → V1E007. Single-valued. |
| `VOICE_NOTE: <text>` | Sets the running note: `scene.voice_note` (last wins) and, if a shot is open, `shot.voice_note`; every later spoken line in the scene snapshots it into its own `voice_note`. | Free text, verbatim. **Never spoken, never passed to TTS.** Multiple notes collapse to the last value at scene/shot level; only per-line snapshots preserve earlier notes (gap G12). The running note resets on scene open/close but **not** on shot open. |
| `TRANSITION: <enum>` | `scene.transition`, even in SHOT context. | See §3.12. |
| `SFX:` / `AMBIENCE:` / `BGM:` / `MUSIC:` / `MEME:` | `scene.audio_cues` entries (§3.15), or `*_none` flags for NONE lines. | Pipe-segment syntax; see §4.9. |
| `VFX:` | `scene.vfx_cues` entries. | See §4.9. A `VFX:` line without `|` in SHOT context instead sets `shot.vfx` (list of names). |
| `MEME_NOTE: <text>` | `scene.meme_note`. | See §4.9. |

Content lines outside any SCENE are recorded in `unsupported_fields`
(never applied, never spoken), except that block/header handling takes
precedence where it applies.

### 4.9 Content lines — audio/visual cues, NONE semantics, legacy forms

**Pipe syntax** (shared by SFX/AMBIENCE/BGM/MUSIC/MEME/VFX):
`<name> | SUBKEY: value | ...`. Subkey vocabularies:

| Cue | Subkeys (defaults) |
|---|---|
| `SFX:` | `TRIGGER` (none), `PRIORITY` (`REQUIRED`) |
| `AMBIENCE:` | `MODE` (`LOOP`) |
| `BGM:` / `MUSIC:` | `INTENSITY` (`MEDIUM`) |
| `MEME:` | `TRIGGER` (none), `GAIN_DB` (none — no default), `PRIORITY` (`OPTIONAL`) |
| `VFX:` | `TRIGGER` (none) |

**NONE semantics (SPEC §6.6, §10.2).** `SFX: NONE`, `AMBIENCE: NONE`,
`BGM: NONE` (or `MUSIC: NONE`), `MEME: NONE` — matched case-insensitively
on the name — set the corresponding `*_none` flag on the scene and
produce **no cue**. An explicit NONE is a prohibition that must survive
into review and the audio timeline and must forbid even pipeline-default
sounds of that kind; it is distinct from "no line present" (which also
yields no sound, but carries no author intent). Rules:

- A NONE line must not carry pipe segments; segments → V1E021, flag
  still set.
- NONE lines do not count toward the one-real-cue-per-scene limit.
- NONE + real cues of the same type in the same scene → V1E024
  (finalisation, error line = scene header line).
- There is no `VFX: NONE` form: `VFX: NONE` would be recorded as a VFX
  cue named `NONE`. (The parser's VFX handler has no NONE branch.)

**`TRIGGER` semantics.** Stored verbatim. Resolution against the
generated speech timeline (LINE_ID triggers) or the animation timeline
(action-text triggers) is a timeline-stage concern; an unresolvable
trigger is V1E022, which the parser never raises (see §7.1). A
timestamp must never be silently invented (SPEC §10.3). The no-invented-
sound rule (SPEC §10.3) is a pipeline rule, not a parse rule: the
parser adds nothing beyond scripted cues.

**`MUSIC:`** is a legacy alias of `BGM:` (SPEC §3.4, §6.8). Both keys
write BGM cues and share the one-per-scene slot. The original key is
preserved only in `source_key`.

**`MEME:`** lines are legacy cues recorded as data only: the parser
never resolves meme files and never treats a missing meme file as an
error. Rendering is governed by header `MEME_POLICY` /
`MEME_MAX_PER_MINUTE` at the audio/QA stage (SPEC §10.4): `NONE` policy
renders no meme cue; `CONTEXTUAL`/`ALWAYS` render scripted cues subject
to the per-minute rate limit against the real timeline duration;
`MEME: NONE` forbids memes in that scene under every policy.

**`MEME_NOTE:`** (SPEC §6.13) is a supported legacy scene field: the
author's justification for using — or forbidding — memes in the scene.
Stored in `scene.meme_note`, kept verbatim, never spoken, never TTS
input, never moved to `unsupported_fields`. At most one per scene
(V1E006). It does not by itself add, remove, or rate-limit any meme cue.

**`VFX:`** lines: multiple lines allowed; one line may list several
names separated by `;`, producing one cue per name. Combining `;` names
with a `TRIGGER` segment → V1E019 (a trigger applies to a single named
effect); the cues are still recorded, all carrying the trigger.

**Legacy terminators.** `END_SCENE` / `END_SCRIPT` (with or without a
trailing colon, any case) are accepted, carry no data, and produce no
nodes. `END_SCENE` closes scene/shot context; `END_SCRIPT` is a pure
no-op marker that also closes context in this implementation.

---

## 5. Format detection

`detect_format(text) -> "studio_v1" | "freeform"`. Detection scans the
whole document line by line and returns `"studio_v1"` as soon as either
condition holds; otherwise `"freeform"`.

| Condition | Matching rule |
|---|---|
| Marker line | A line whose trimmed text matches `# STUDIO SCRIPT V1` at the start (regex `^#\s*STUDIO\s+SCRIPT\s+V1\b`, case-insensitive), with trailing text allowed (e.g. `# STUDIO SCRIPT V1 — UNIVERSAL VIDEO FORMAT`). May appear anywhere; need not be first. Verified: lowercase marker and mid-document marker both detect. |
| `PROJECT:` + `SCENE <n>:` | A line starting with `PROJECT:` (case-insensitive, after trim) **and** a line matching `SCENE <n>:` (same header regex as parsing). Either alone is not enough (verified: project-only and scene-only inputs → `freeform`). Order does not matter; both may appear anywhere. |

Rules (SPEC §3): detection happens before V1 parsing; the two paths
must not be mixed for one document; a document detected as V1 stays V1
— V1 failures are reported as V1 errors and must not silently fall back
to the free-form parser. The parser itself does not enforce this: the
caller must call `detect_format` and route. The detection result is not
recorded anywhere in `to_dict()` output.

---

## 6. Snapshot hash

`snapshot_hash` is the SHA-256 digest of the **exact raw input text as
passed to the parser**, rendered as 64 lowercase hexadecimal characters:

```python
hashlib.sha256(text.encode("utf-8")).hexdigest()
```

computed **before** any parsing, trimming, or normalisation, in
`StudioScriptV1Parser.parse()` (and therefore also for
`parse_studio_script_v1()`). Consequences the adapter must honour:

- The hash covers the raw string **as received by the parser**. Line-
  ending handling (CRLF), BOM stripping, comment/blank skipping, and
  value trimming affect parsing only, never the hashed bytes. Two texts
  that parse identically but differ in whitespace, comments, line
  endings, or BOM have different hashes.
- The caller is responsible for passing the same text that was hashed
  upstream: if the frontend reads a file with a BOM-stripping or
  newline-translating decoder, the hash will differ from a hash over
  the raw file bytes. For the fixture as stored on disk (LF, no BOM,
  trailing newline), the file-bytes SHA-256 **equals** the parser's
  `snapshot_hash` (verified: both `a4d54233…8c9`, see §8.1).
- The snapshot (exact text + hash) must be used end to end, unchanged,
  through every stage; every stage records the hash it consumed; any
  edit creates a new snapshot with a new hash and full re-validation;
  stages must never mix data from two snapshots; a QA hash mismatch is
  a hard failure (SPEC §9). The planner trait contract (§10) likewise
  requires planner output to record the `snapshot_hash` consumed.
- `snapshot_hash` is present in `to_dict()` but the raw text is not
  (§1.2), so downstream verification needs the snapshot text carried
  alongside the JSON (e.g. in the job manifest).

---

## 7. Errors, LINE_IDs, unsupported fields, strict vs lenient

### 7.1 Error code table (V1E001–V1E024)

All codes are **errors** (severity: error). There is no warning severity
in this parser: `warnings` is always empty, and conditions the original
brief described as warnings (V1E018, V1E024, V1E004) are errors per the
SPEC reconciliation (SPEC Appendix A item 26). A document with ANY
validation error is invalid (`is_valid == false`) and must not proceed
to production. Every error carries a 1-based source line (0 for
document-level issues) and a message naming the field/value.

| Code | Trigger (parser behaviour) | Where raised |
|---|---|---|
| V1E001 | Duplicate CHARACTER name, PROP name, or IDENTITY_ID (normalised comparison; identity check only across distinct names) | Header line (name) / character header line (identity) |
| V1E002 | Duplicate LOCATION id (normalised) | Header line |
| V1E003 | Duplicate SCENE number (by numeric value) | Header line |
| V1E004 | Duplicate SHOT id within the same scene | SHOT header line |
| V1E005 | Duplicate LINE_ID (explicit ids, canonicalised before comparison, so `[L2]` and `[L002]` collide) | Spoken-line line |
| V1E006 | Duplicate single-valued field in the same block; duplicate header key; duplicate singleton block (GLOBAL_AUDIO, GLOBAL_NEGATIVE_CONSTRAINTS, QA, OUTPUT, END_CARD); duplicate subkey on one pipe-segment line; duplicate COSTUME_CHANGE for the same scene; second real AMBIENCE/BGM/MEME cue in a scene; TRANSITION with different values in field vs content-line position; duplicate scene/shot single-valued field | Offending line |
| V1E007 | Invalid enum value: ASPECT_RATIO, MEME_POLICY, TRANSITION, CAMERA_MOVEMENT, SFX/MEME PRIORITY, AMBIENCE MODE, BGM INTENSITY, RESOLUTION, FPS, FORMAT | Offending line |
| V1E008 | Invalid number: non-numeric value, or negative where ≥ 0 is required (MEME_MAX_PER_MINUTE, MAX_HARD_FAILS); also HEAD_RATIO / gains / MIN_SCORE / MEME GAIN_DB non-numeric. Gains accept any parseable float including negatives and `inf` (no range check). | Offending line |
| V1E009 | HEAD_RATIO outside 0.33–0.35 inclusive, including the forbidden upstream default 0.42 | HEAD_RATIO line. Value still stored (§3.3). |
| V1E010 | MIN_SCORE outside 0–10 inclusive | QA line. Default kept. |
| V1E011 | Invalid boolean (QA flags): anything other than `true`/`false` (case-insensitive) | QA line. Default kept. |
| V1E012 | Invalid duration: not `AUTO` (where allowed) nor a plain non-negative number of seconds; unit suffixes (`30s`) rejected; END_CARD DURATION rejects `AUTO` and requires a positive number | Offending line |
| V1E013 | Missing required SHOT TYPE (no `TYPE` line at all: `type == ""` and `type_raw == ""`) | SHOT header line (finalisation) |
| V1E014 | Unknown SHOT TYPE value | TYPE line. `type` stays `""`, `type_raw` keeps the value. |
| V1E015 | Undeclared speaker in a DIALOGUE or bare-speaker line | Spoken-line line (finalisation) |
| V1E016 | Production tag inside spoken text (one of the five tags in §1.4, case-insensitive substring match) | Spoken-line line. Line still recorded. |
| V1E017 | OUTPUT MASTER value other than MANUAL_ONLY | MASTER line |
| V1E018 | Unresolvable reference: PROP OWNER, SHOT SUBJECT, EXPRESSION character prefix (scene or shot), COSTUME_CHANGE scene, PROP SCENES entry | Referencing line (PROP header line for OWNER/SCENES; SHOT header line for SUBJECT; expression line for EXPRESSION). Finalisation. |
| V1E019 | Malformed syntax: block header missing name/id/number; SHOT outside a SCENE; COSTUME_CHANGE bad format; PROP SCENES bad format; malformed LINE_ID; malformed DIALOGUE form; empty spoken line; multiple VFX names + one TRIGGER; malformed SCENE header | Offending line |
| V1E020 | V1 document contains no SCENE | Line 0 (document-level) |
| V1E021 | NONE line carrying pipe segments (SFX/AMBIENCE/BGM/MEME) | NONE line. Flag still set. |
| V1E022 | Unresolvable TRIGGER (LINE_ID or action text) | **Timeline stage only — never raised by this parser.** The code mentions it only in comments (verified: no `error(... V1E022 ...)` call exists). Triggers are recorded verbatim at parse time. |
| V1E023 | V1 document contains no spoken lines | Line 0 (document-level) |
| V1E024 | NONE directive coexists with real cues of the same type in the same scene | Scene header line (finalisation) |

### 7.2 Error-value retention rules (what the output contains when invalid)

The adapter must not assume invalid documents contain defaults. The
parser follows three patterns, per field:

1. **First value wins, later occurrence skipped** (V1E006 duplicates):
   header keys, CHARACTER/LOCATION/PROP/GLOBAL_AUDIO/QA/OUTPUT/END_CARD
   single-valued fields, scene/shot single-valued fields, pipe-subkey
   duplicates, COSTUME_CHANGE same-scene repeats. Exception: duplicate
   **singleton blocks** are still processed — the second block's fields
   overwrite the first's (GLOBAL_AUDIO/QA/OUTPUT), the second END_CARD
   replaces the first, and the second constraints block appends.
   Duplicate CHARACTER/LOCATION/PROP/SCENE/SHOT declarations are all
   kept in their arrays (the error does not drop the duplicate).
2. **Default kept, invalid value discarded**: invalid enums (V1E007),
   non-numeric numbers (V1E008), out-of-range MIN_SCORE (V1E010),
   invalid booleans (V1E011), invalid OUTPUT values (V1E007/V1E017),
   invalid END_CARD DURATION (V1E012). The output looks like the field
   was never written; only `validation_errors` reveals the problem.
3. **Invalid value stored, error recorded**: HEAD_RATIO out of range
   (V1E009) — the value (e.g. `0.42`) is in the output; invalid
   scene/shot DURATION strings (V1E012) — verbatim string kept with
   `duration_seconds: null`; unknown SHOT TYPE (V1E014) — `type: ""`
   with `type_raw` kept; undeclared speakers (V1E015) — speaker kept
   verbatim; production-tag lines (V1E016) — line kept; duplicate
   LINE_IDs (V1E005) — both lines kept with the same id; second
   AMBIENCE/BGM/MEME cues (V1E006) — cue kept; VFX multi-name +
   TRIGGER (V1E019) — cues kept.

Net rule for the adapter: **check `is_valid` before consuming any
field**, and never silently repair an invalid document — surface the
errors with line numbers for the author to fix (SPEC §8.1).

### 7.3 `unsupported_fields` semantics

Recorded (never silently discarded, never fatal) for:

- Any `KEY: value` line whose key is not defined for its context
  (including header keys after the first block, scene-only keys in SHOT
  context, content lines outside a SCENE, and unknown keys inside any
  block).
- Any unknown pipe-segment subkey (key form `"<CUE>.<SUBKEY>"`), and any
  unparsed pipe segment (pseudo-subkey `__unparsed__`).
- Any other non-blank, non-comment line matching no rule (key
  `"FREE_TEXT"`, value = whole line).
- The `STYLE`-vs-`VISUAL_STYLE` loser value (§4.1).

Semantics: an unsupported field on its own does **not** fail validation;
the document may still proceed, with the unsupported data visible for
review. It must not be treated as spoken text, must not be passed to
TTS, and must not change any parsed field. The frontend review display
must surface it. `MEME_NOTE:` is **not** recorded here (defined field,
§4.9). Keys are upper-cased in the record; values keep the full line
remainder. Context strings are listed in §3.16.

### 7.4 LINE_ID scheme

- Every spoken line gets exactly one LINE_ID. Canonical form: `L` +
  number zero-padded to three digits (`L001`, `L002`, …); numbers above
  999 keep all digits (`L1000`).
- **Explicit form.** Two spellings, both accepted: bracket before the
  colon (`NARRATION [Lnn]: ...`, `DIALOGUE [Lnn]: ...`) and bracket
  after the colon (`NARRATION: [Lnn]: ...`, `NARRATION: [Lnn] ...` —
  the colon after the bracket is optional). The bracket match is
  case-insensitive (`[l001]` works). Explicit ids are normalised to
  canonical form (`[L2]` → `L002`) **before** duplicate comparison.
  Bare speaker lines cannot carry an explicit LINE_ID.
- **Automatic form.** Lines without an explicit id receive `L001`,
  `L002`, … in **document order across the whole document** (not
  per-scene). The counter starts at 1 and skips numbers already claimed
  by earlier explicit ids (verified: explicit `L003` first, then an
  auto line → `L001`, not `L004`).
- **Duplicates.** A duplicate explicit id → V1E005; the line is still
  recorded with the duplicated id. Auto ids never collide with each
  other (the counter skips claimed numbers), but an explicit id equal
  to an already-assigned auto id is a duplicate.
- **Malformed ids** (`[LX]`, `[L]`, `[L12x]`, `[L001:` missing the
  closing bracket) → V1E019 and the line is **not** recorded. Bracketed
  free text not starting with `L` (e.g. `[tiếng chuông]`) is not treated
  as an id.
- LINE_IDs are the stable keys binding spoken lines to generated speech
  timing and to `TRIGGER` references; they must be preserved unchanged
  from parse through TTS, timeline, subtitles, and QA (SPEC §7.1).

### 7.5 Strict vs lenient parse behaviour

| Mode | Behaviour |
|---|---|
| Lenient (default, `strict=False`) | Never raises on invalid content. Returns the document with all `validation_errors` collected (sorted by line), partial field values per §7.2, and `is_valid == false` when any error exists. This is the mode the frontend and pipeline should use: display all errors with line numbers before any render. |
| Strict (`strict=True`) | Parses fully (including finalisation and error sorting), then raises `StudioScriptV1Error` carrying the **first error in line-sorted order** (document-level line-0 errors first) if any error exists. Otherwise returns the document identically to lenient mode. Note: "first" means lowest line number after sorting, not first encountered during parsing. |

Neither mode raises for well-formed-but-invalid content beyond the
strict-mode error above; both compute `snapshot_hash` identically.

---

## 8. Fixture inventory — the adapter's first test vector (exact)

Source: `/home/hatch/workspace/video-upstream/fixtures/episode01_hitler_1914_munich/script.txt`
(read-only; never modified). Parsed with `parse_studio_script_v1()` from
the working-tree root. The documented example
`examples/hitler_ep01.studio.md` is a 7-line `#` preamble followed by a
body byte-identical to this fixture (verified: example lines after the
first 7 equal the fixture exactly); it parses to the same document
except for a different `snapshot_hash` and shifted line numbers.

### 8.1 Document-level facts

| Fact | Value |
|---|---|
| Raw size | 10,807 characters, 235 lines, LF line endings, no BOM, trailing newline present |
| `detect_format` | `"studio_v1"` (marker line 1: `# STUDIO SCRIPT V1 — UNIVERSAL VIDEO FORMAT`; also satisfies `PROJECT:` + `SCENE`) |
| `snapshot_hash` | `a4d542336adfc289d6d7d7adb3cb25baa63be5b06953c915d79a44736c7de8c9` (equals the SHA-256 of the file bytes) |
| `is_valid` | `true` |
| `validation_errors` / `warnings` / `unsupported_fields` | all `[]` |
| Example-file hash (for reference) | `8b698f2a57ce88ca506e408409d02a580253b3b68fcb95c057be1deeeced0fba` (same parsed content, different raw text) |
| `meta` | `project: "HITLER_EP01_MUNICH_1914"`, `language: "vi-VN"`, `genre: "Lịch sử"`, `visual_style: "Premium Stickman Cinematic B"` (via legacy `STYLE:` header), `aspect_ratio: "16:9"`, `target_duration: "AUTO"`, `tone: "Lịch sử, châm biếm sâu sắc"`, `meme_policy: "CONTEXTUAL"`, `meme_max_per_minute: 2` |
| Counts | 4 characters, **0** LOCATION blocks, **0** PROP blocks, 8 scenes, **0** shots, 10 spoken lines, 27 audio cues, 0 VFX cues, 0 expressions, 8 actions |
| `global_audio` / `qa` / `output` | All defaults (§3.6–§3.8); the fixture declares none of these blocks |
| `constraints` | `[]`; `end_card` is `null` |

Legacy forms exercised by the fixture: `STYLE:` header, bare-speaker
dialogue (all 10 spoken lines), inline free-text `LOCATION:` (all 8
scenes), `MUSIC:` alias (all 8 BGM cues), `MEME_NOTE:` (all 8 scenes),
`MEME: NONE` (5 scenes), `END_SCENE` / `END_SCRIPT` terminators.
Constructs **not** exercised (all verified separately with the synthetic
parse in §3/§7): LOCATION/PROP/SHOT blocks, GLOBAL_AUDIO/QA/OUTPUT/
END_CARD blocks, explicit LINE_IDs, `NARRATION:`/`DIALOGUE:` keys,
`TRAITS`/`COSTUME`/`COSTUME_CHANGE`/`HEAD_RATIO`/`IDENTITY_ID`,
`EXPRESSION:`, `VFX:`, `CAMERA_MOVEMENT:`, `SFX:`/`AMBIENCE:`/`BGM:`
NONE forms, duplicate/error paths.

### 8.2 Characters (4)

All four omit `TRAITS`, `COSTUME`, `COSTUME_CHANGE`, `HEAD_RATIO`, and
`IDENTITY_ID`, so all have `traits: []`, `costume: ""`,
`costume_changes: []`, `head_ratio: 0.34` (locked default), and
`identity_id` equal to their name. The prose "đầu tròn 42%" inside
`appearance` is free text and does not affect `head_ratio`.

| # | Name (`line`) | Role | Appearance | Voice | Voice style |
|---|---|---|---|---|---|
| 1 | Adolf Hitler (15) | Nhân vật chính (Chàng trai thất bại tại Munich, họa sĩ tranh màu nước 25 tuổi) | Blob-Head đầu tròn 42%, áo khoác nâu sờn vai, túi đựng tranh màu nước | vieneu-Thiện Minh | Tự sự, cay đắng, có phần mỉa mai và cuồng nhiệt ở cuối |
| 2 | Bà Chủ Nhà (21) | Bà chủ nhà trọ tại số 34 Schleißheimer Straße, Munich | Blob-Head váy dài hoa văn cũ, khăn quàng cổ xám, tạp dề Bavarian, tay chống nạnh | vieneu-Trúc Ly | Đanh đá, gắt gỏng, giục nợ tiền phòng |
| 3 | Người Bán Báo (27) | Người bán báo dạo và người đi đường tại Munich | Blob-Head mũ vải mềm, áo gi-lê len, cầm xấp báo phụ trương chiến tranh | vieneu-Phạm Tuyên | Hối hả, hô hào, dò xét người lạ |
| 4 | Người Dẫn Chuyện (33) | Kể chuyện bối cảnh lịch sử thành phố Munich năm 1914 | Không xuất hiện hình thể | vieneu-Hải Đăng | Điềm tĩnh, khách quan, sâu sắc, trang nghiêm |

Note: character 4's name matches a narrator alias, so its bare lines
become `Narrator` narration (§8.4); no spoken line in the output has
speaker `Người Dẫn Chuyện`, and its declared voice has no link to the
`Narrator` lines in the parsed output (gap G2).

### 8.3 Locations and props

**None.** `locations: []`, `props: []`. All 8 scenes carry inline
`location_text` with `location_ref: null` (§8.5). The adapter's first
test vector therefore exercises the legacy inline-location path only;
structured LOCATION behaviour must be tested with the template or a
synthetic document.

### 8.4 Spoken lines (10) — all auto-assigned LINE_IDs, document order

All lines are bare-speaker form; all have `shot_id: null`. All 10
`voice_note` values are snapshots of the single scene-level note (see
the inheritance note below the table).

| LINE_ID | Kind | Speaker (canonical) | Scene | Source line | Text (verbatim) |
|---|---|---|---|---|---|
| L001 | dialogue | Adolf Hitler | 1 | 52 | Vẽ cả tuần trời mà chẳng bán nổi một bức... Người Munich chỉ thích uống bia, chẳng ai thèm ngó ngàng nghệ thuật cả! |
| L002 | dialogue | Bà Chủ Nhà | 2 | 76 | Herr Hitler! Tiền thuê phòng tháng này cậu tính sao đây? Đã khất hai tuần rồi đấy! |
| L003 | dialogue | Adolf Hitler | 2 | 77 | Bác thông cảm... ngày mai tôi sẽ mang mấy bức tranh Nhà thờ Theatiner ra phố bán, chắc chắn sẽ trả đủ! |
| L004 | narration | Narrator | 3 | 101 | Munich năm 1914. Chàng thanh niên 25 tuổi kiếm sống bằng từng bức tranh bưu thiếp trên vỉa hè. Một cuộc đời vô danh, không tiền tài, không tương lai giữa lòng nước Đức. |
| L005 | dialogue | Người Bán Báo | 4 | 125 | Báo mới đây! Chiến tranh sắp bùng nổ rồi! Áo-Hung tổng động viên, cả châu Âu đứng trước bờ vực chiến tranh! |
| L006 | dialogue | Người Bán Báo | 5 | 149 | Này anh bạn, đi đứng kiểu gì thế? Nhìn anh... đâu phải người Munich gốc đúng không? |
| L007 | dialogue | Adolf Hitler | 5 | 150 | Xin lỗi bác... Tôi là công dân Áo, nhưng Munich mới là nhà của tôi! |
| L008 | narration | Narrator | 6 | 174 | Chuông nhà thờ Frauenkirche ngân vang khắp Munich. Lệnh tổng động viên được ban bố. Trật tự hòa bình hàng chục năm của châu Âu chính thức sụp đổ. |
| L009 | dialogue | Adolf Hitler | 7 | 198 | Chiến tranh đã đến! Đây không phải là sự hủy diệt... đây chính là giải thoát cho nước Đức và cho cả cuộc đời tôi! |
| L010 | narration | Narrator | 8 | 222 | Hitler gia nhập Trung đoàn Bộ binh Dự bị Bavaria số 16. Chàng họa sĩ thất bại trên đường phố Munich đã tìm thấy chiến trường cho số phận của mình. Một chương bi kịch đẫm máu của nhân loại chính thức bắt đầu. |

Totals: 7 dialogue, 3 narration. By speaker: Adolf Hitler 4 (L001, L003,
L007, L009), Narrator 3 (L004, L008, L010), Người Bán Báo 2 (L005, L006),
Bà Chủ Nhà 1 (L002).

**Voice-note inheritance quirk (verify in your adapter tests).** Each
scene has exactly one `VOICE_NOTE:` line, so every spoken line in a
scene carries that scene's note — including lines by a different
speaker than the note names: L003 (Hitler) carries Bà Chủ Nhà's note
("Bà Chủ Nhà — Giọng the thé, đay nghiến từng chữ."), and L007 (Hitler)
carries Người Bán Báo's note ("Người Bán Báo — Giọng hạch hỏi, nghi ngờ
người lạ mặt."). The `voice_note` on a spoken line is scene-scoped
delivery direction, not speaker-specific direction. The per-scene notes
are listed in §8.5.

### 8.5 Scenes (8) — per-scene fields

Every scene has: `duration: "AUTO"`, `duration_seconds: null`,
`camera_movement: "STATIC"` (default; no `CAMERA_MOVEMENT:` lines),
`shots: []`, `expressions: []`, `vfx_cues: []`, exactly 1 `ACTION:`
line, exactly 1 `VISUAL:`, exactly 1 `CAMERA:` (free text), exactly 1
`VOICE_NOTE:`, exactly 1 `MEME_NOTE:`, `location_ref: null`,
`sfx_none: false`, `ambience_none: false`, `bgm_none: false`.

| Scene (header line) | Title | LOCATION text | Time / Mood | Transition | Lines | Cues | `meme_none` |
|---|---|---|---|---|---|---|---|
| 1 (41) | Căn gác Munich và bức tranh ế ẩm | Căn phòng trọ số 34 Schleißheimer Straße, Munich, Mùa xuân 1914 | Sáng / Thất vọng, chua chát | DISSOLVE | 1 | 4 | false |
| 2 (65) | Tiếng gõ cửa giục tiền phòng | Căn phòng trọ số 34 Schleißheimer Straße, Munich, Tháng 5 năm 1914 | Chiều muộn / Ngượng ngùng, áp lực | CUT | 2 | 4 | false |
| 3 (90) | Góc phố Munich vắng khách | Phố cổ Munich gần Cổng Isartor, Mùa hè 1914 | Trưa nắng / Lẻ loi, chật vật | FADE | 1 | 3 | **true** |
| 4 (114) | Tiếng rao báo trước cơn bão | Quầy báo đầu phố Kaufingerstraße, Munich, Cuối tháng 7 năm 1914 | Chiều tà / Căng thẳng, bất an | CUT | 1 | 3 | **true** |
| 5 (138) | Va chạm ngượng ngùng nơi phố xá | Ngã tư Theatinerstraße, Munich, Cuối tháng 7 năm 1914 | Chiều tà / Bối rối, trớ trêu | CUT | 2 | 4 | false |
| 6 (163) | Chuông nhà thờ gióng hồi báo động | Tháp chuông Nhà thờ Frauenkirche, Munich, Ngày 1 tháng 8 năm 1914 | Hoàng hôn / Khẩn cấp, chấn động | MATCH_CUT | 1 | 3 | **true** |
| 7 (187) | Biển người tại Odeonsplatz | Quảng trường Odeonsplatz và Tượng đài Feldherrnhalle, Munich, Ngày 2 tháng 8 năm 1914 | Trưa nắng rực rỡ / Cuồng nhiệt, phấn khích cực độ | FADE | 1 | 3 | **true** |
| 8 (211) | Lời tuyên thệ dưới bóng cờ Bavaria | Doanh trại Trung đoàn Bộ binh Dự bị Bavaria số 16, Munich, Tháng 8 năm 1914 | Chiều muộn / Trang nghiêm, định mệnh lạnh lẽo | FADE_TO_BLACK | 1 | 3 | **true** |

Per-scene ACTION / CAMERA / VOICE_NOTE / MEME_NOTE texts (verbatim):

- **S1.** ACTION: `Hitler buông cọ vẽ xuống bàn, bần thần nhìn bức tranh màu nước vừa hoàn thành nhưng không ai mua, thở dài não nề.` CAMERA: `Cận cảnh bức tranh màu nước vẽ Nhà thờ Frauenkirche trên bàn, sau đó lùi chậm ra trung cảnh để lộ căn gác xép chật chội.` VOICE_NOTE: `Hitler — Giọng bàng hoàng, cay đắng, chán nản cùng cực.` MEME_NOTE: `Nhấn mạnh sự chua chát khi giấc mơ họa sĩ tại Munich hoàn toàn bế tắc.`
- **S2.** ACTION: `Bà chủ nhà trọ gõ mạnh cửa bước vào đòi tiền phòng tháng năm; Hitler giật mình vội vàng giấu cọ vẽ sau lưng phân bua.` CAMERA: `Góc hai nhân vật đối xứng (Two-shot), bà chủ nhà ở bên trái, Hitler co ro ở bên phải.` VOICE_NOTE: `Bà Chủ Nhà — Giọng the thé, đay nghiến từng chữ.` MEME_NOTE: `Tạo điểm nhấn hài hước cho tình cảnh khốn đốn nợ nần tiền trọ tại Munich.`
- **S3.** ACTION: `Hitler đứng nép bên lề đường, ôm tập tranh bưu thiếp chào mời nhưng người đi bộ Munich chỉ lướt qua thờ ơ.` CAMERA: `Góc máy ngang tầm mắt lia chậm qua dòng người Munich tấp nập, dừng lại ở vẻ mặt thất thểu của Hitler bên lề đường.` VOICE_NOTE: `Người Dẫn Chuyện — Giọng điềm đạm, nhấn mạnh vào sự bần cùng vô danh.` MEME_NOTE: `Tự sự lịch sử nghiêm túc về hoàn cảnh vô danh tại Munich, tuyệt đối không dùng meme.`
- **S4.** ACTION: `Cậu bé bán báo giơ cao tờ phụ trương mới in, Hitler đứng cạnh ngỡ ngàng đọc dòng tít lớn loan báo chiến tranh.` CAMERA: `Trung cảnh qua vai Hitler nhìn về quầy báo, đẩy nhẹ vào tiêu đề báo in đậm.` VOICE_NOTE: `Người Bán Báo — Giọng dồn dập, cấp báo, vang động cả góc phố.` MEME_NOTE: `Cột mốc thời sự lịch sử căng thẳng trước chiến tranh, không chèn meme.`
- **S5.** ACTION: `Cặp tranh rơi xáo trộn trên vỉa hè; người đi bộ Munich nhặt vội trả rồi nhìn Hitler vẻ nghi ngại dò xét thân phận.` CAMERA: `Cận cảnh cú va chạm, lia nhanh lên ánh mắt hai bên nhìn nhau sượng sùng.` VOICE_NOTE: `Người Bán Báo — Giọng hạch hỏi, nghi ngờ người lạ mặt.` MEME_NOTE: `Nhấn mạnh sự trớ trêu khi kẻ trốn quân dịch Áo lại đang chuẩn bị gia nhập quân đội Đức tại Munich.`
- **S6.** ACTION: `Tiếng chuông nhà thờ đồng loạt gióng lên từng hồi dồn dập khắp thành phố; người dân Munich ùa ra đường hoang mang.` CAMERA: `Góc máy từ thấp ngước nhìn lên hai ngọn tháp đôi Frauenkirche, lia chậm xuống dòng người đổ về trung tâm thành phố.` VOICE_NOTE: `Người Dẫn Chuyện — Giọng kịch tính, trầm hùng, báo hiệu biến cố lịch sử.` MEME_NOTE: `Khoảnh khắc bước ngoặt lịch sử trọng đại của Munich, tuyệt đối không chèn meme.`
- **S7.** ACTION: `Giữa đám đông đang reo hò cuồng nhiệt đón chào chiến tranh, Hitler đứng lẫn trong dòng người, ngước mắt nhìn lên với nụ cười sùng kính.` CAMERA: `Toàn cảnh góc rộng quảng trường, đẩy chậm vào biển người, dừng lại cận cảnh gương mặt Hitler giữa đám đông.` VOICE_NOTE: `Hitler — Giọng xúc động, phấn khích, như tìm thấy lẽ sống.` MEME_NOTE: `Cảnh lịch sử kinh điển tại Odeonsplatz Munich, giữ nguyên sự chân thực và bi tráng.`
- **S8.** ACTION: `Hitler trong bộ quân phục tân binh đứng nghiêm trang, tay cầm mũ, ánh mắt lạnh lùng nhìn thẳng về phía trước.` CAMERA: `Đổi góc máy đa dạng: Toàn cảnh doanh trại, trung cảnh hàng lính, và cận cảnh khuôn mặt băng giá của Hitler khi bước vào cuộc chiến.` VOICE_NOTE: `Người Dẫn Chuyện — Giọng đọc chậm rãi, trang nghiêm, khép lại hồi 1 đầy cảnh báo lịch sử.` MEME_NOTE: `Đoạn kết lịch sử sâu sắc và bi tráng, bảo toàn tuyệt đối tính trang nghiêm và shot variety (Rule 9 & 10).`

Per-scene VISUAL texts are the `visual` field values; S1's is shown in
full in §3.17. The remaining seven, verbatim:

- **S2:** `Cửa gỗ phòng trọ mở hé, bà chủ nhà trọ Frau Popp tay cầm sổ thu tiền, Hitler đứng co ro bên giá vẽ.`
- **S3:** `Đường phố Munich lát đá cuội cổ kính, những ngôi nhà mái ngói Bavaria đặc trưng, dòng người Munich tấp nập qua lại dưới ánh nắng.`
- **S4:** `Quầy báo đầu phố Kaufingerstraße đông đúc người tụ tập, chồng báo in tiêu đề khủng hoảng tối hậu thư chiến tranh Áo-Hung.`
- **S5:** `Góc phố đông người hối hả qua lại trước thông tin chiến tranh, Hitler ôm cặp tranh vô tình va phải người đi đường.`
- **S6:** `Hai tòa tháp củ hành xanh biểu tượng của Nhà thờ Frauenkirche in trên nền trời hoàng hôn rực lửa, đàn bồ câu tung cánh bay loạn xạ.`
- **S7:** `Biển người hàng vạn công dân Munich phủ kín quảng trường Odeonsplatz trước tượng đài Feldherrnhalle, cờ xứ Bavaria và cờ Đức tung bay rợp trời.`
- **S8:** `Sân doanh trại quân đội Munich, những tân binh xếp hàng ngay ngắn dưới lá cờ xanh trắng Bavaria, bầu trời xám lạnh.`

### 8.6 Audio/visual cues (27 audio cues, 0 VFX cues)

Every scene has exactly 1 SFX cue (all `PRIORITY: REQUIRED`, all with a
free-text Vietnamese `TRIGGER` — none uses a LINE_ID trigger), exactly 1
AMBIENCE cue (all `MODE: LOOP`), and exactly 1 BGM cue (all written as
`MUSIC:`, hence `source_key: "MUSIC"`). MEME cues appear in scenes 1, 2,
5 only (all `PRIORITY: OPTIONAL`, all `GAIN_DB: -12.0`); scenes 3, 4, 6,
7, 8 declare `MEME: NONE` (`meme_none: true`, no MEME cue). No cue has a
`shot_id` (no shots exist). No cue carries a timestamp.

| Scene | SFX name (line) / TRIGGER | AMBIENCE name (line) | BGM name (line) / INTENSITY | MEME name (line) / TRIGGER |
|---|---|---|---|---|
| 1 | Paint brush set down on wooden table (54) / Đặt cọ vẽ xuống bàn gỗ | Quiet Munich attic room tone (55) | Melancholic piano solo (56) / MEDIUM | ối dồi ôi (58) / Ngay sau khi buông cọ vẽ và thở dài về tranh ế ẩm |
| 2 | Heavy door knock on wood (79) / Khi bà chủ gõ cửa phòng trọ | Munich evening street noise (80) | Comic tension plucked strings (81) / MEDIUM | Gòi gòi tới công chuyện (83) / Ngay sau câu hỏi tiền phòng của bà chủ nhà |
| 3 | Footsteps on cobblestones and horse carriage (103) / Dòng người bước đi trên đường đá | Bustling Munich cobblestone street (104) | Somber cello drone (105) / LOW | — (NONE) |
| 4 | Rustling paper and paperboy shout (127) / Xấp báo rung lên khi rao | Distant murmuring city crowd (128) | Tense brass pulse (129) / MEDIUM | — (NONE) |
| 5 | Postcards dropping on cobblestone pavement (152) / Tranh vẽ rơi xuống đường đá cuội | Cold street wind and footsteps (153) | Comic suspense bassline (154) / MEDIUM | Among Us Role Reveal (156) / Ngay sau cái nhìn dò xét về thân phận kẻ trốn quân dịch Áo sống tại Munich |
| 6 | Cathedral bells tolling and distant sirens (176) / Khi tiếng chuông nhà thờ bắt đầu gióng | Distant church bells echo (177) | Ominous low brass fanfare (178) / HIGH | — (NONE) |
| 7 | Massive crowd roar and martial fanfare (200) / Tiếng reo hò rền vang tại Odeonsplatz | Roaring crowd cheering and flags waving (201) | Epic martial orchestral crescendo (202) / HIGH | — (NONE) |
| 8 | Military boots stamp in unison and solemn bugle call (224) / Bước chân lính dậm đều | Cold barracks wind tone (225) | Somber military horn outro (226) / HIGH | — (NONE) |

Cue totals: 8 SFX + 8 AMBIENCE + 8 BGM + 3 MEME = 27. All 27 appear in
`doc.audio_cues` (flattened property) in document order.

---

## 9. Gaps, ambiguities, and parser quirks

### 9.1 Gaps — what the downstream pipeline needs that V1 output does not directly supply

Each item names the missing derivation and where it must be decided
(adapter, planner, timeline, TTS, animation, audio, or renderer). None
of these is a parser defect: the parser deliberately supplies data only.
But the adapter must not assume any of them exist in `to_dict()`.

- **G1 — No durations anywhere except author-written numbers.** The
  parser never estimates durations. `duration_seconds` is non-null only
  when the author wrote a number; in the fixture every scene/shot
  duration is `AUTO`/`null`. The pipeline must derive all timing from
  measured TTS durations (SPEC principle 7). There is no
  per-scene/per-shot duration default, no `action_lead_sec` derivation,
  and no shot-duration rule in V1 output at all: SPEC §15.5 `duration`
  hints belong to planner directives, and the current deterministic
  planner's estimated `at_seconds` must be dropped/relabeled by the
  adapter, never treated as timeline truth (SPEC §15.4). Shot-less
  scenes (all 8 fixture scenes) additionally need a shot-derivation
  rule: one default shot per scene, or planner-derived shots from the
  free-text `camera` field — the adapter/planner must define this.
- **G2 — Voice-ID resolution is entirely downstream.** `VOICE` values
  are verbatim strings (`"AUTO"`, `"vieneu-Thiện Minh"`, …) with no
  mapping to TTS voice ids; spoken lines carry no voice field, so the
  adapter must join `speaker` → `characters[].voice` (+ `voice_style`,
  + the line's `voice_note` snapshot). The `Narrator` speaker has no
  defined voice resolution at all (SPEC Appendix B item 2): even when
  a narrator CHARACTER is declared (as in the fixture), no link from
  `Narrator` lines to that character's `VOICE` exists in the output.
  The adapter/TTS stage must define narrator voice selection explicitly
  and must keep one voice per character across scenes (SPEC §12.4).
- **G3 — No location keyword / scene-package key.** LOCATION blocks
  carry no machine key for the scene-package registry, and inline
  `location_text` is unstructured prose. SPEC §15.3 defines a planner
  `render_traits.location_keyword` with a closed 5-value set
  (`great_wall` | `eiffel_tower` | `rainy_street` | `street` |
  `generic`) as a *current limitation*, and forbids substitution: Phase
  B must compose environments from LOCATION trait data (features,
  layers, lighting, palette, forbidden) and register scene packages at
  runtime. The adapter must not map distinct locations onto one keyword.
- **G4 — No action→animation mapping.** `ACTION:`/`EXPRESSION:` texts
  are free prose with no supported vocabulary in V1, no acting-character
  field (scene actions may name characters only inside the prose), and
  no per-action timing. SPEC §15.5 defines the target shape
  (`compile_actions` directives over the 16 `PRIMITIVES` keys + V1
  provenance); unsupported actions must be reported explicitly with
  scene/shot/line, never replaced by camera moves or dropped
  (SPEC §12.3). The adapter/planner owns the mapping and the
  unsupported-action report.
- **G5 — Cross-kind ordering is recoverable only via line numbers.**
  Within a scene, actions, expressions, spoken lines, audio cues, and
  VFX cues are separate lists; interleaving is lost except through
  `line`. The adapter must merge by `line` if it needs true document
  order (e.g. action-before-line vs line-before-action), and must use
  `TRIGGER` text (not position) to attach SFX to events.
- **G6 — Triggers are untyped verbatim strings.** No field distinguishes
  a LINE_ID trigger (`L001`) from free action text, and triggers are
  never validated at parse time (V1E022 is timeline-stage only). The
  timeline stage must classify triggers, resolve them against real
  speech/animation timing, and report unresolvable ones — never invent
  timestamps.
- **G7 — No asset resolution for any cue.** SFX/AMBIENCE/BGM/MEME names
  are verbatim prose with no file ids, no asset registry keys, and no
  existence check. MEME cues are data only at parse time; meme file
  resolution, policy/rate-limit enforcement (`MEME_POLICY`,
  `MEME_MAX_PER_MINUTE` against the real duration), and the
  rendered/suppressed report are audio/QA-stage work (SPEC §10.4).
  Music has no engine event vocabulary at all (SPEC §15.7 item 4).
- **G8 — No foley authoring.** The foley bus exists only as a gain
  (§3.6). No foley cue can ever be scripted in V1; the adapter must not
  invent foley events (SPEC §10.1/§10.3).
- **G9 — No per-scene cast list.** Which characters appear in a scene
  (visually, not just as speakers) must be inferred from speakers,
  SHOT subjects, ACTION/EXPRESSION prose, and COSTUME_CHANGE entries —
  there is no explicit presence field. Crowd/background characters have
  no syntax at all. A `COSTUME_CHANGE` for a scene the character does
  not appear in is valid and has no visible effect.
- **G10 — No subtitle data beyond whole spoken lines.** Phrase-splitting
  (short phrases, one consistent font size — a standing Creative QA
  requirement) is downstream; V1 supplies whole-line `text` + LINE_IDs
  only, and subtitle splitting must preserve the words byte-for-byte
  apart from the split (SPEC §7.2).
- **G11 — No prop timing/placement.** PROP blocks give only
  description/owner/scenes/interaction-verbs. Per-scene prop placement,
  appearance/disappearance timing, and hand-object contact choreography
  must be derived by the planner/animation stages from ACTION prose and
  the `scenes` list.
- **G12 — VOICE_NOTE collapse.** Multiple `VOICE_NOTE:` lines per scene
  collapse to the last value in `scene.voice_note` (SPEC §6.12 says
  "multiple allowed and ordered", but the output keeps one string);
  only per-spoken-line snapshots preserve earlier notes, and notes
  written after the last spoken line are visible only in the scene
  field. Shot-level notes overwrite the scene field too, while the
  running scene note is not copied into `shot.voice_note`. The adapter
  should consume the per-line `voice_note` for TTS direction and treat
  the scene/shot fields as last-wins summaries.
- **G13 — Shot EXPRESSION is an unparsed string.** Scene expressions
  are `{character, expression, line}` dicts; shot `expression` is one
  raw string (`"An: lo"`). The adapter must re-split shot expressions
  on the first colon if it needs the character prefix.
- **G14 — VFX lives in two shapes.** Content-line VFX → `vfx_cues`
  (full cue objects with trigger/line/shot); shot-field VFX →
  `shot.vfx` (bare name strings, no trigger, no line). The adapter must
  read both and must not assume trigger support for shot-field VFX.
- **G15 — ACTION lives in two shapes.** Scene-level `actions` is a list;
  shot-level `action` is a single string; an `ACTION:` line inside a
  shot never appears in `scene.actions`. The adapter must read both.
- **G16 — No structured character/location traits.** `APPEARANCE`,
  `TRAITS`, `COSTUME`, LOCATION fields are free prose; the structured
  render traits (template, body variant, hair, colours, setting, mood,
  time-of-day) exist only in the SPEC §15 planner contract, derived by
  Gemini/fallback from the prose. The adapter must feed the verbatim
  prose to the planner and consume `render_traits` — it cannot read
  render traits from V1 output.
- **G17 — No end-card placement rule.** `END_CARD` supplies text,
  duration, and style only; its position ("at the end") and its
  interaction with the last scene's transition/timeline are renderer
  decisions. An absent block means no end card — the renderer must not
  invent one.
- **G18 — Constraints are unstructured strings.** No ids, categories,
  severities, or machine-checkable form. Any automated enforcement
  (e.g. forbidden-element checks in QA) must interpret prose or be
  defined in Phase B.
- **G19 — `draft_folder` is a label, not a path.** `"drive:drafts"` is
  the default free-text value; resolving it to a real Drive folder is
  pipeline configuration, not parser output.
- **G20 — No explicit "no shot" vs "default shot" signal.** A scene
  with `shots: []` may mean "author wrote no shots" (use the scene
  default camera) — there is no flag distinguishing intentional
  shot-less scenes from incomplete ones. The adapter defines the
  default-shot rule (see G1).
- **G21 — Meme rate limiting needs the real duration.** Enforcement of
  `MEME_MAX_PER_MINUTE` is impossible at parse time (no durations);
  it belongs to the audio/QA stage against the measured timeline.
- **G22 — No detection/version metadata in output.** `to_dict()` has
  the `format` constant but no marker-preservation, no detection-path
  record, and no numeric version. Consumers that need to know *how* a
  document was detected must carry that alongside the JSON.
- **G23 — Raw text is not in the JSON.** `source_text` exists only on
  the Document object. Hash re-verification and any re-parse from JSON
  alone are impossible; the snapshot text must travel with the JSON
  (job manifest).
- **G24 — `warnings` is a dead channel.** Always `[]`. Anything the
  pipeline wants to surface as non-fatal-but-noteworthy must use
  `unsupported_fields` or a Phase B mechanism; it cannot rely on
  `warnings`.
- **G25 — `target_duration` has no parsed-seconds twin.** Unlike
  scene/shot durations, the meta duration is a string only; the adapter
  must parse `"AUTO"` vs numeric itself if it consumes the target.
- **G26 — No per-character-per-scene resolution of costume.** The
  adapter must apply the rule itself: default `COSTUME` in every scene
  except scenes with a `COSTUME_CHANGE` for that character (SPEC §12.2).
  Costume changes never affect identity, proportions, face, or voice.

### 9.2 V1 supplies that have no obvious pipeline consumer (yet)

These fields are real output, but Phase B must explicitly assign them a
consumer or treat them as review/diagnostic data — the adapter should
not silently drop them from review displays:

- `constraints[]` — no automated consumer is defined; review display
  and (future) QA interpretation only.
- `meme_note` — review display only by design; explicitly no rendering
  effect (SPEC §6.13).
- `type_raw` — diagnostics/review only (shows what the author wrote
  when `type` is `""` or normalised).
- `source_key` — diagnostics/review only (`BGM` vs `MUSIC` distinction;
  audio treats both as BGM).
- `scene.voice_note` / `shot.voice_note` — TTS *direction* prose with
  no defined mapping to TTS parameters; the per-line snapshot is the
  consumable form (see G12).
- `meta.tone`, `meta.genre` — planner hints with no defined consumer
  behaviour; the planner may use them, but no stage is specified to.
- `end_card.style` — free-text styling the renderer must interpret
  without a vocabulary.
- `global_audio.foley_gain_db` — configures a bus that can never
  receive scripted cues (G8).
- `global_audio.buses` — constant informational list.
- `warnings` — always empty (G24).
- `line` numbers on every node — review/error display and cross-kind
  ordering (G5); no render-stage consumer.
- `identity_id` when it equals the name — keying/dedup value; its
  consumer is the planner trait contract (§10), not the renderer
  directly.
- `format` constant — routing label for JSON consumers.

### 9.3 Parser quirks and edge behaviours (verified, adapter must not "fix" by assumption)

- **Q1 — Single-token ALL-CAPS bare speakers are lost.** `MINH: ...`
  inside a scene lands in `unsupported_fields` even when `CHARACTER:
  Minh` is declared; `Minh: ...` parses as dialogue. Multi-word
  all-caps speakers (`ADOLF HITLER:`) work. Authors with single-word
  character names must use title/mixed case bare lines or the explicit
  `DIALOGUE:` form. The adapter should surface such `unsupported_fields`
  entries prominently in review — they are very likely intended
  dialogue.
- **Q2 — `SHOT <id>:` with trailing text becomes dialogue.** `SHOT
  SH01: extra` is parsed as a bare spoken line with speaker `SHOT
  SH01` (→ V1E015), not as a shot header or an error at the header
  itself. Only `SHOT <id>:` with nothing after the colon opens a shot.
- **Q3 — Duplicate singleton blocks overwrite.** A second
  `GLOBAL_AUDIO:`/`QA:`/`OUTPUT:` block still applies its fields over
  the first (V1E006 recorded); a second `END_CARD:` replaces the first;
  a second constraints block appends. Duplicate declarations of
  CHARACTER/LOCATION/PROP/SCENE/SHOT are all kept in the arrays.
- **Q4 — Bad block headers leave context unchanged.** A `CHARACTER:` /
  `LOCATION:` / `PROP:` header with an empty name (V1E019) opens no
  block; following field lines belong to whatever context was open
  before (or to `unsupported_fields` at document level).
- **Q5 — `get_location` is exact-match while scene resolution is
  normalised.** `doc.get_location("loc1")` returns `None` when the block
  id is `LOC1`, but a scene `LOCATION: loc1` still resolves to
  `location_ref: "LOC1"`. Adapter code should resolve via
  `location_ref`/`location_text`, not via `get_location` with
  unnormalised input.
- **Q6 — `inf`/`nan` gains parse as valid.** `float()` accepts them and
  no finiteness check exists. The adapter/audio stage should validate
  gain finiteness if it mixes with them.
- **Q7 — Strict mode raises the lowest-line error, not the first
  encountered.** Errors are line-sorted before the strict check, so a
  line-0 document error (V1E020/V1E023) is what strict mode raises even
  when later lines also err.
- **Q8 — Header keys resurrect after `END_SCENE`/`END_SCRIPT`.** Those
  terminators reset context to `None`, so a `PROJECT:` line after one
  is parsed as a header again (and a duplicate then yields V1E006).
- **Q9 — A `LOCATION:` line at document level opens a LOCATION block.**
  Only inside a scene is it a scene field. Authors placing a stray
  `LOCATION:` line before the first scene will declare a location
  block, not set a scene location.
- **Q10 — Unparsed pipe segments.** A pipe segment without `KEY:`
  shape is recorded under the pseudo-subkey `__unparsed__` and surfaces
  in `unsupported_fields` as e.g. `SFX.__unparsed__`. The cue itself is
  still recorded without that segment's data.

### 9.4 Ambiguities and SPEC/schema/parser divergences (to be settled by the coordinator, not by the adapter)

- **A1 — END_CARD DURATION 0.** SPEC §5.10's table says "non-negative
  number"; the parser requires a positive number (`0` → V1E012). The
  parser is authoritative for behaviour until the SPEC is amended.
- **A2 — VOICE_NOTE multiplicity.** SPEC §6.12 says multiple
  `VOICE_NOTE:` lines "are allowed and are ordered"; the parser stores
  one last-wins string per scene/shot plus per-line snapshots. The
  ordering of notes is only partially preserved (G12).
- **A3 — SHOT SUBJECT narrator aliases.** SPEC §5.5 says SUBJECT is "a
  CHARACTER or PROP name"; the parser also accepts narrator aliases
  without error. Treat alias subjects as valid; the SPEC text is the
  narrower statement.
- **A4 — Snapshot field name.** SPEC §13 gives `snapshot_sha256` as an
  example JSON name; the implemented field (parser + schema) is
  `snapshot_hash`. The implemented name wins (SPEC §13 says exact JSON
  names are the parser stream's decision).
- **A5 — Schema description nits** (schema text vs parser behaviour;
  the parser + SPEC win, schema descriptions should be fixed in
  Phase B): (a) `location.description` says scenes reference ids "by
  exact match" — resolution is actually normalised (§2); (b)
  `audioCue.trigger` says "A LINE_ID (validated)" — triggers are
  recorded verbatim and never validated at parse time; (c)
  `meta.target_duration` says "a positive number of seconds" — `0` is
  accepted; (d) the `shotType` enum excludes `""`, so a document with a
  missing/unknown SHOT TYPE fails schema validation even though the
  parser emits it with errors — consumers must check `is_valid` before
  schema-validating, as the schema's own description states.
- **A6 — V1E008 wording vs gains.** SPEC §8.2's V1E008 row mentions
  negative gains as errors, but §5.6 defines no range validation and
  the parser accepts negative (and infinite) gains. The parser/§5.6
  behaviour wins.
- **A7 — Narrator-alias list.** SPEC §6.2's prose lists three aliases
  but its example relies on a fourth (`NGƯỜI DẪN CHUYỆN`); the parser
  implements all four in §1.4. Effect is consistent; the SPEC list
  should be completed.
- **A8 — SPEC §3.5 scoping note is stale.** The SPEC says the fixture
  "MUST NOT be rendered without ATLAS approval" and that generality is
  proven with two unrelated scripts. Per the standing test-script
  direction, the Episode 01 script is the Story Studio test script and
  the "two unrelated scripts" generality renders are dropped unless Mai
  supplies the scripts. This spec takes no position on render approval;
  it records the fixture only as a parse-level test vector.
- **A9 — `END_SCRIPT` context reset.** SPEC §2.3 calls `END_SCRIPT` a
  "pure no-op marker"; the implementation also closes scene/shot
  context like `END_SCENE` (see Q8). Behaviourally equivalent for
  well-formed documents (nothing follows `END_SCRIPT`); only
  trailing-content edge cases differ.

### 9.5 SPEC §15 vocabulary gaps (carried forward — Phase B requirements)

SPEC §15.7 lists seven gaps found by comparing V1 output shapes with
the current planner/scene-package/primitive vocabulary. They are
restated here because the adapter sits exactly on this boundary: (1) no
V1 input adapter exists in the planner (it consumes `vi_script_parser` /
`segment_script` output); (2) no identity-keyed character traits and no
per-scene costume trait in planner output; (3) no LOCATION-id keying,
one scene package (`rainy_street_night`), no layer/palette/forbidden
consumption; (4) no music planning; (5) no special-action directives
(`action_cues` string tags + estimated lead-ins instead; `detour_walk`
and `board_vehicle` exist but are not in the `PRIMITIVES` registry);
(6) no expression vocabulary in `animation/primitives.py`; (7) the
Gemini prompt offers six shot types vs V1's nine
(`extreme_close_up`, `over_the_shoulder`, `shot_reverse_shot` missing),
and shot enrichment is keyed by spoken-line index rather than V1 SHOT
id. See §10 for the contract shapes Phase B must emit/consume.

---

## 10. SPEC §15 — Planner trait contract (summary)

SPEC §15 is a **Phase B interface requirement**, not implemented
behaviour: it defines the shapes the planner (Gemini sketcher) must
emit and the pipeline must consume. Gemini's standing role (Mai,
2026-11-12, "đặc biệt lưu ý") is sketcher: it supplies distinctive
traits — character actions, costumes, appearance; location distinctive
features; SFX; music; special actions — as structured per-script trait
data, and the general engine renders from that data. Ground-truth rule:
the parsed V1 document (`to_dict()` output) is ground truth; the
planner only enriches it; spoken lines, speakers, scene order, and
LINE_IDs always come from the parsed document, and anything the planner
invents (character, scene, shot, spoken line) must be dropped by
validation. Planner input is the V1 parsed document plus its
`snapshot_hash`; planner output must record the hash consumed, and
stages must never mix trait data from two snapshots. Output is labelled
`planner: "gemini"` (with model name) or `planner: "fallback"` (with
reason), and fallback output must stay clearly labelled, never presented
as Gemini output. Trait blocks reuse V1 `to_dict()` field names exactly;
planner-only render fields live under `render_traits` objects so neither
vocabulary is renamed. Planner output must not include `at_seconds` or
any estimated timestamp — timing comes from measured TTS durations.
Fallback output must emit the same shapes with generic traits derived
only from V1 script data. Consumption must be generic (keyed by
`identity_id`, `location_id`, `scene_number`, `shot_id`, `LINE_ID`),
with no per-story code anywhere in the consuming stages, and distinct
traits must be visibly distinct in rendered frames (visibility proof).

**Character trait blocks** (§15.2) — one per declared CHARACTER, keyed
by identity: V1 fields copied verbatim (`identity_id`, `name`, `role`,
`appearance`, `traits`, `costume`, `costume_changes`, `voice`,
`voice_style`, `head_ratio` locked 0.34) plus `actions` (special-action
directives, §15.5) and `render_traits`: `description`, `voice_hint`,
`template` (`male` | `female` | `child` | `elderly`), `body_variant`
(`slim` | `standard` | `sturdy`), `costume` (`none` | `dress` |
`uniform` — render garment shape, not the V1 costume text),
`hair_style` (`short` | `long` | `tuft` | `side_part` | `none`), `hat`
(`none` | `bowler`), `moustache_style` (`none` | `toothbrush` |
`handlebar` | `full`), `glasses` (bool), `jacket_color` (`#RRGGBB`),
`height_px`.

**Location trait blocks** (§15.3) — one per declared LOCATION, keyed by
id: `location_id`, `scene_numbers`, V1 fields verbatim (`name`,
`period`, `geography`, `architecture`, `features`, `foreground`,
`midground`, `background`, `lighting`, `weather`, `palette`,
`forbidden`) plus `render_traits`: `setting`, `location_keyword`
(`great_wall` | `eiffel_tower` | `rainy_street` | `street` | `generic`
— closed set is a current limitation, never a substitution licence),
`mood` (`warm` | `cold`), `time_of_day` (`day` | `night`). Scenes with
inline `location_text` have no trait block and must render from the
inline text.

**Audio events** (§15.4) — two lists derived only from scripted cues,
each event carrying the V1 cue fields verbatim plus the engine mapping;
no invented events; no events for explicit-NONE scenes. SFX events:
`cue_type`, `name`, `trigger`, `priority`, `scene_number`, `shot_id`,
`line`, `source_key`, `event` (vocabulary: `rain_start`,
`foot_contact`, `door_contact`, `door_rotation`, `paper_movement`,
`object_impact`, `character_reaction`; unmappable cues reported, never
dropped), `note`. Music events: `cue_type`, `name`, `intensity`,
`scene_number`, `shot_id`, `line`, `source_key`, `note` (no engine
event vocabulary exists for music yet — Phase B must define the mapping;
SFX event names must not be reused). Both honour `GLOBAL_AUDIO` gains,
six-bus mixing, `BGM_DUCKING_DB`, and `MASTER_LIMIT_DB`.

**Special-action directives** (§15.5) — one per scripted
action/expression: a `compile_actions` action dict plus V1 provenance:
`type` (must be one of the 16 `PRIMITIVES` keys: `walk_to`, `run_to`,
`turn_to`, `look_at`, `point_at`, `wave`, `reach_to`, `give_to`,
`shrug`, `cover_face`, `nod`, `sit_down`, `stand_up`, `idle`,
`bend_pick`, `kneel_pick`), `char` (identity_id), `other` (give_to
only), `start` (null — assigned by the timeline stage), `duration`
(planner hint, reconciled with speech timing), `from_x`/`to_x`/
`ground_y`, `target`, `angle_keys`, `facing`, `freq`/`amp`, `hand`,
`scene_number`, `shot_id`, `source_line`, `action_text` (V1 prose
verbatim, for review only). Unsupported actions/expressions are
reported explicitly, never replaced by camera moves or dropped.
Expression directives have no primitive vocabulary yet — the face
system owns it in Phase B.

---

## 11. Adapter checklist (derived from this spec)

1. Call `detect_format` first; route `"freeform"` elsewhere; never
   feed free-form text to the V1 parser expecting fallback (§5).
2. Parse lenient; check `is_valid` before consuming any field; display
   all `validation_errors` with line numbers + codes; never render an
   invalid document (§7.2).
3. Carry `snapshot_hash` + the raw snapshot text through every stage;
   record the consumed hash in planner output, job manifest, and QA
   artifacts; re-validate from scratch on any edit (§6).
4. Consume scenes in document order; use `duration_seconds` (not the
   verbatim `duration` string); treat all-`AUTO` timelines as
   TTS-driven; define the default-shot rule for shot-less scenes and
   the shot-duration rule explicitly (G1, G20).
5. Join spoken lines to voices via `speaker` → character `voice`;
   define narrator voice selection explicitly; use the per-line
   `voice_note` snapshot for delivery direction, not the scene field
   alone (G2, G12, §8.4).
6. Resolve scene environments via `location_ref` (structured block) or
   `location_text` (inline prose); never substitute; surface
   `features`/`foreground`/`midground`/`background`/`palette`/
   `forbidden` to the scene package; never collapse distinct locations
   onto one keyword (G3, SPEC §11).
7. Apply costume resolution per scene (default `COSTUME` except
   `COSTUME_CHANGE` scenes); key characters by `identity_id`; enforce
   `head_ratio` 0.34 and reject 0.42 everywhere downstream (G26, §3.3).
8. Merge cross-kind scene ordering by `line` where order matters;
   attach SFX via `trigger` text, classifying LINE_ID vs action-text
   triggers at the timeline stage; report unresolvable triggers as
   V1E022 (G5, G6).
9. Honour `*_none` flags as prohibitions; enforce meme policy +
   rate limit against the measured timeline; never invent sounds
   (transition whooshes, footsteps, memes) beyond scripted cues (§4.9).
10. Read both VFX shapes (`vfx_cues` + `shot.vfx`), both ACTION shapes
    (`scene.actions` + `shot.action`), and re-parse shot `expression`
    strings for character prefixes (G13–G15).
11. Surface `unsupported_fields` in review (especially Q1-style
    likely-dialogue entries); treat them as non-fatal but visible (§7.3).
12. Validate planner output against the parsed document (ground truth):
    drop invented characters/scenes/shots/lines; require the
    `snapshot_hash` echo; keep `gemini`/`fallback` labelling visible;
    drop or relabel any estimated timestamps (§10).
13. Report unsupported actions/expressions and unmapped cues explicitly
    with scene/shot/line; never substitute camera moves, backdrops, or
    invented sounds (SPEC §§11–12, §10).
14. Test the adapter against this fixture's exact expectations (§8)
    **and** against a synthetic document exercising LOCATION/PROP/SHOT/
    GLOBAL_AUDIO/QA/OUTPUT/END_CARD/explicit-LINE_ID/VFX paths, since
    the fixture covers none of those.

---

*End of V1 OUTPUT SPEC. Sources: parser, SPEC, JSON Schema, template,
and example as listed in the header; fixture parse captured 2026-11-12.
If any statement here conflicts with the SPEC, the SPEC wins and this
file must be corrected; if any statement conflicts with the parser's
observed behaviour, the parser wins for behaviour and the divergence
belongs in §9.4.*
