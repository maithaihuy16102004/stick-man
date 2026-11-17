# PIPELINE INTERFACE SPEC — Scene Package Contract for STUDIO SCRIPT V1 Phase B

Read-only archaeology of the working tree. One spec file; no code was
modified. All line numbers were read from the files on disk on
2026-11-12; re-verify them after any engine edit.

## Conventions

- `R` = `/home/hatch/workspace/video-16x9-v2/ai_clip_studio/` (the
  additive, improved code). All `file.py:LINE` references below are
  relative to `R` unless stated otherwise.
- "Product flow" = `server.py` + `product_flow.py` +
  `product_renderer.py`. This is the flow that actually renders video
  today. The 19-stage `orchestrator.py` / `pipeline.py::run_production`
  path is legacy: `server.py:33-36` states it is "NOT used by this
  server anymore". Where the two paths disagree, this spec documents
  the product flow first and marks the legacy behaviour separately.
- "Required" means a downstream consumer hard-indexes the key
  (`package["shots"]`, `scene["lines"]`, `line["text"]`, …) and raises
  `KeyError` if it is absent. "Optional" means every consumer uses
  `.get()` with a default. Both are stated per field; do not guess.

## Corrections to the task brief's file map

1. `plan_shots` does NOT live in `product_flow.py`. It lives in
   `product_renderer.py:364`. `product_flow.py:56-59` imports it from
   there, together with `map_character`, `render_product_video`, and
   `render_storyboard_stills`.
2. There is NO format detection / routing for STUDIO SCRIPT V1 in
   `server.py` or `product_flow.py` today. A grep for
   `studio_script_v1` over both files (and `gemini_planner.py`)
   returns nothing. The new parser `studio_script_v1.py` is currently
   referenced by no production module — only by its own tests. The
   only V1 parse call in production code is the legacy orchestrator's
   call to the UPSTREAM parser (`orchestrator.py:234` →
   `upstream.py:59-76`, `pipeline/studio_script_v1_parser.py` in
   `video-upstream/`), which is a different parser returning a
   different shape (`dict` via `.to_dict()`), and the orchestrator
   path is unused by the server. Phase B must add the routing; it
   does not exist yet. (The new parser does ship its own detector,
   `studio_script_v1.py:630` `detect_format()` — see §8.)
3. The task brief's "19 stages" belong to `orchestrator.py:44-64`
   (`STAGES`). The product flow has 15 stages
   (`product_flow.py:76-82`, `STAGES`), implemented in order by
   `run_product_job` (`product_flow.py:365`). Stage-by-stage field
   usage in §2 follows the 15 product stages.
4. `studio_script_v1.py` was studied only at the surface the task
   allowed: its module docstring, dataclass field lists
   (`studio_script_v1.py:274-460`), `detect_format()`
   (`studio_script_v1.py:630`), narrator constants
   (`studio_script_v1.py:101-113`), and the `*_none` flags
   (`studio_script_v1.py:383-386`). Its parse internals were not
   audited.

---

## 1. The scene package dict — exact shape

### 1.1 Producers

Every package consumed by the product flow is produced by exactly one
function:

- `gemini_planner.py:213` `resolve_plan(script_text, *, api_key=None)`
  → `(package, planner_label, planner_detail)`. `planner_label` is
  `"gemini"` or `"fallback"` (`gemini_planner.py:42-43`).
- Inside `resolve_plan` (`gemini_planner.py:225-235`), the script is
  classified by `vi_script_parser.py:115`
  `is_structured_vi_script()` (a `CẢNH <n>` header AND quoted speech):
  - Structured → base package from
    `planner_fallback.py:55` `deterministic_planner(script_text)`.
  - Free-form → base package from
    `gemini_planner.py:266` `_base_from_segmented(script_text)`.
- If `GEMINI_API_KEY` is set, `resolve_plan` calls Gemini
  (`gemini_planner.py:49` `_gemini_generate`, prompt built by
  `gemini_planner.py:78` `_prompt`) and overlays the enrichment with
  `gemini_planner.py:118` `_merge(base, enrichment, parsed_lines)`.
  If the key is absent or every model fails, the base package is
  returned with label `"fallback"`.
- `gemini_planner.py:200` `_ensure_hook_twist()` fills `hook`/`twist`
  from the first/last parsed line when Gemini did not supply them.
  So a package returned by `resolve_plan` ALWAYS has `hook` and
  `twist` (when there is at least one parsed line).

Verified live (read-only import + `resolve_plan` on a 2-line script
with no API key): top-level keys were exactly
`audio_events, characters, hook, locations, scenes, shots, twist`;
the scene had NO `location` key (see §1.3 — this is the single most
important shape fact for the adapter).

### 1.2 Top-level keys

| Key | Type | Required? | Producer / default | Consumers |
|---|---|---|---|---|
| `characters` | `list[dict]` | **Required.** Hard-indexed: `product_flow.py:421,428,445,489`; `server.py:424,446-448`; `product_renderer.py:384,660-661`. An empty list does not raise, but preflight check `plan_has_characters` fails (`server.py:446`) and TTS hints become `{}`. | `deterministic_planner` (`planner_fallback.py:57-76`); `_base_from_segmented` (`gemini_planner.py:270-277`); enriched by `_merge` (`gemini_planner.py:122-145`). | §2 |
| `scenes` | `list[dict]` | **Required.** Hard-indexed everywhere a package is read (`product_flow.py:409,412,422,458,464,480,512,535,561`; `server.py:223,415,444`; `product_renderer.py:390,404`). | Both base producers. | §2 |
| `shots` | `list[dict]` | **Required by `product_flow`/`server`, NOT by the renderer.** `product_flow.py:423` hard-indexes `package['shots']` (stage-2 log line — a package without `shots` raises `KeyError` and the whole job FAILS). `server.py:449-450` hard-indexes it in preflight. `plan_shots` (`product_renderer.py:364`) and `_render_shot` NEVER read `package["shots"]` — they rebuild shots from `scenes` + timeline. The `_pkg()` fixture in `tests/test_product_flow.py` (see §1.5) has no `shots` key and works with `plan_shots`, but would crash `run_product_job`. The adapter MUST emit `shots` (see §8). | Both base producers emit one action shot per scene + one shot per line (see §1.4). | §2, §8 gap G2 |
| `locations` | `list[str]` | Optional for the product flow — NO product-flow consumer reads it (grep: only `orchestrator.py:282,308-309` copies/logs it). | List of scene `setting` strings, one per scene (`planner_fallback.py:77`; `gemini_planner.py:300`). | Legacy orchestrator only. Emit it anyway for shape parity. |
| `audio_events` | `list[dict]` | Optional for the product flow — NO product-flow consumer reads it. `product_flow.py` stage 8 rebuilds audio events from `action_cues` (§7). | `planner_fallback.py:80,118-119`: one `{event, scene, at_seconds}` per action cue, `at_seconds` = estimated running clock (inaccurate by design; replaced downstream). `_base_from_segmented` (`gemini_planner.py:305-307`) emits `{event, scene: 1, at_seconds}` from `segment_script` visual events. | Legacy orchestrator only (`orchestrator.py:285`). |
| `hook` | `str` | Effectively required: preflight check `plan_has_hook_and_twist` fails without it (`server.py:451-455`); the UI displays it (`server.py:124`). Read with `.get()` so absence does not raise, but the job cannot pass preflight. | `_ensure_hook_twist` (`gemini_planner.py:200-210`): first parsed line's text, truncated to 200 chars; or Gemini's `hook` via `_merge` (`gemini_planner.py:193-194`). | Server preflight/UI only. Never read by renderer/TTS/QA. |
| `twist` | `str` | Same as `hook`. | Last parsed line's text, or Gemini's `twist` (`gemini_planner.py:195-196`). | Same as `hook`. |
| `gemini_shots` | `list[dict]` | Optional. Only present when Gemini enrichment supplied ≥1 valid shot (`gemini_planner.py:179`). | `_merge` (`gemini_planner.py:164-179`). Each entry: `{scene: int, line_index: int, shot_type: str, purpose: str≤120}`. `line_index` is the GLOBAL 1-based line number across all scenes (counted in `plan_shots`, `product_renderer.py:467-469`), NOT per-scene. | `plan_shots` only (`product_renderer.py:380-381,469-470`). See §2/§5. |
| `gemini_sfx` | `list[dict]` | Optional. Present only when Gemini supplied ≥1 valid SFX event (`gemini_planner.py:192`). **No consumer exists anywhere** — grep over `R/*.py` finds only the write site. It is dead data in the current pipeline. | `_merge` (`gemini_planner.py:180-192`). Each entry: `{event, scene, note≤120}`, `event` restricted to the 7-event vocabulary in §7. | None. See §7/§8 gap G6. |

No other top-level keys are produced or read. In particular there is
no `project`, `language`, `aspect_ratio`, `format`, `snapshot_hash`,
`props`, or `global_audio` key in the package: language/aspect live in
the job `config` / snapshot JSON (`product_flow.py:387-395`), and the
script hash lives on the `ProductJob`, not in the package.

### 1.3 `characters[]` entries

Base producers emit only 5 fields. Gemini `_merge` may add 7 more.
`map_character` (`product_renderer.py:198-253`) reads a further set.
The table merges all three; "Base" = emitted by
`deterministic_planner` / `_base_from_segmented` without Gemini.

| Field | Type | Base? | Default / derivation when absent | Read by |
|---|---|---|---|---|
| `name` | `str` | Yes, required. Hard-indexed: `product_flow.py:430,489` (`c["name"]`); `product_renderer.py:384,660` (`c["name"]`); `server.py:424,448`. Must EXACTLY equal the `speaker` strings in `lines[]` (case-sensitive; `"Minh"` ≠ `"minh"` for speaker matching, but see the registry trap below). The narrator must NOT appear here as a character (see §4). | — | Every stage |
| `description` | `str` | Yes (`""` when unknown). | `""` via `.get("description", "")` in `map_character` (`product_renderer.py:214`). Used ONLY as keyword fodder: template inference (when `template` is present-but-invalid), body-variant inference, moustache/glasses keyword detection (`product_renderer.py:216-237,243-247`). Never displayed, never spoken. | `map_character` |
| `voice_hint` | `str` | Yes (`""` when unknown). From the `Nhân vật:` list: `"giọng nam"` / `"giọng nữ"` / `"giọng kể"` / `"giọng đọc"` (`vi_script_parser.py:149-154`). | `""`. Two consumers: (a) TTS voice selection — `product_flow.py:489-490` builds `hints = {name: voice_hint}` passed to `tts_cli_provider` (§4); (b) `map_character` description-keyword inference (concatenated with `description`, `product_renderer.py:214`). | TTS (§4), `map_character` |
| `jacket_color` | `str` (`#RRGGBB`) | Yes. `deterministic_planner` derives it from colour words in `description` via `planner_fallback.py:47` `_jacket_color` + `COLOR_WORDS` (`planner_fallback.py:20-25`); fallback `"#3a4a5f"`. `_base_from_segmented` cycles 4 fixed colours (`gemini_planner.py:273`). | If falsy, `map_character` uses `PALETTE[index % 5]` (`product_renderer.py:86,231`): `#2E5FA3, #47BD75, #D9A441, #7A4A2B, #6B5B95`. Mapped to the engine `suit` kwarg. | `map_character` only |
| `height_px` | `int` | Yes (540/560 alternating, `planner_fallback.py:45,69,75`). | **IGNORED downstream.** `map_character` always builds characters at the fixed `CHAR_H` (~783 px, `product_renderer.py:66-70`) and never reads `height_px`. `product_flow.py:433-436` reports `ch.H` (the built height), not the package value. The adapter may emit it for parity; it changes nothing on screen. | None (emitted only) |
| `template` | `str` | No — Gemini-only (`_merge`, `gemini_planner.py:137-141`). | `map_character` (`product_renderer.py:215-225`): `char.get("template") or "male"`. If the value is one of `male/female/child/elderly` it is used verbatim. If it is present but NOT one of those four, keyword inference runs on `description + voice_hint` (child markers `trẻ/bé/con nít/child` → `child`; elderly markers `già/lão/ông lão/elderly` → `elderly` — checked BEFORE female because `bà lão` contains `bà`; female markers `nữ/gái/cô/bà/female` → `female`; else `male`). NOTE: when `template` is ABSENT, the default `"male"` short-circuits inference — a female character with no `template` and no Gemini enrichment renders as `male` unless her name hits the locked-instance registry (below). The engine rejects unknown templates in `make_character` (`animation/character_art.py:305-318`), but `map_character` normalises before calling it, so the engine error is unreachable from the pipeline. | `map_character` |
| `body_variant` | `str` | No — Gemini-only. | `map_character` (`product_renderer.py:226-230`): `char.get("body_variant") or "standard"`; if not in `slim/standard/sturdy`, keyword inference (`to/vạm vỡ/mập` → `sturdy`; `gầy/mảnh` → `slim`; else `standard`). Engine scale: slim 0.9 / standard 1.0 / sturdy 1.15 (`animation/character_art.py:264`, `BODY_WIDTH_SCALE` in `rig.py`). | `map_character` |
| `costume` | `str` | No — Gemini-only. | Only `"dress"` and `"uniform"` are honoured (`product_renderer.py:238-239`); any other value (including Gemini's `"none"`) is silently dropped and the template default (`"none"`) applies. | `map_character` → `make_character` |
| `hair_style` | `str` | No — Gemini-only. | Only `short/long/tuft/side_part` honoured (`product_renderer.py:240-241`); `"none"` and anything else dropped. | `map_character` |
| `hat` | `str` | No — Gemini-only. | Only `"bowler"` and `"none"` honoured (`product_renderer.py:242-243`). | `map_character` |
| `moustache_style` | `str` | No — Gemini-only. | `toothbrush/handlebar/full` → `moustache=True` + style (`product_renderer.py:244-247`). Separately, `râu`/`ria` in `description`/`voice_hint` sets `moustache=True` with the template-default style. | `map_character` |
| `glasses` | `bool` | No — Gemini-only (`_merge` requires a real `bool`, `gemini_planner.py:142-143`). | `True`, or `kính` in description text, enables glasses (`product_renderer.py:248-249`). | `map_character` |

Fields the engine supports but the package NEVER carries (no producer,
no `map_character` read): `cane`, `gait`, `skin`, `head_ratio`.
`head_ratio` is locked at 0.34 inside the engine
(`animation/character_art.py` style lock; `HEAD_RATIO` in `rig.py`).
A V1 script's per-character `head_ratio` (locked 0.33–0.35 by the V1
parser) therefore has no package field to land in and no downstream
effect — see §8 gap G7.

**Locked-instance registry trap.** `map_character`
(`product_renderer.py:208-213`) FIRST tries
`make_character_instance(key)` with `key = name.strip().lower()`.
The registry (`animation/character_art.py:267-297`,
`CHARACTER_INSTANCES`) contains exactly four keys: `minh`, `lan`,
`lustig`, `officer`. If a package character's lowercased name matches
one of these, ALL package appearance fields (`template`,
`jacket_color`, `costume`, …) are IGNORED and the registry spec wins
(only `height=CHAR_H` is overridden). Any other name falls through to
the generic build above. Consequences for the adapter: a V1 character
named e.g. "Minh" or "Lan" will silently get the registry look, not
the script's traits. This is existing behaviour, not a Phase B bug to
fix here — but the adapter's trait mapping is a no-op for those four
names, and that must be documented in the Phase B report.

### 1.4 `scenes[]` entries

| Field | Type | Required? | Producer / default | Read by |
|---|---|---|---|---|
| `number` | `int` | **Required.** Hard-indexed: `product_renderer.py:405` (`scene["number"]`); `product_flow.py:562-565` (`_scene["number"]`). 1-based, sequential in practice; `plan_shots` uses it as the shot's `scene` id and as the key of `scene_start` in `product_flow.py:555-559`. Non-sequential numbers do not raise but break the `gemini_shots` `(scene, line_index)` lookup contract. | `parse_vi_script` scene number (`vi_script_parser.py:139`); `_base_from_segmented` chunk index (`gemini_planner.py:286`). | `plan_shots`, stage 8 |
| `title` | `str` | Emitted, **never read** by any production module (grep over `R/*.py` + `R/animation/*.py` finds no `["title"]` read outside producers/tests). | Scene header text after `CẢNH <n>` (`vi_script_parser.py:139`); `f"Cảnh {n}"` in `_base_from_segmented` (`gemini_planner.py:287`). | None. Emit for parity/debugging. |
| `setting` | `str` | Optional (`.get("setting", "")`). | `Bối cảnh:` field text (`vi_script_parser.py:171-172`); `""` in `_base_from_segmented`. | Fallback setting in `plan_shots` (`product_renderer.py:407`: `loc.get("setting") or scene.get("setting", "")`), then passed to `build_scene` as the `setting` argument for rain detection (`mưa`/`rain` substring, `product_renderer.py:269-271`) and sign labels (`SIGN_LABELS`, `product_renderer.py:123-128,300-304`). Also copied into top-level `locations[]`. |
| `action_text` | `str` | Optional (`.get("action_text", "")`). | `Hành động:` field + any unquoted in-scene lines (`vi_script_parser.py:173-174,188`); `""` in `_base_from_segmented`. | `action_actor` (`product_renderer.py:148-171`) — actor resolution (§5). Stored verbatim on action shots (`product_renderer.py:444`). NOT read by TTS/subtitles/audio (cues are the machine-readable form). |
| `audio_text` | `str` | Emitted, **never read** downstream. | `Âm thanh:` field (`vi_script_parser.py:175-176`); `""` in `_base_from_segmented`. | None. The audio plan is derived from `action_cues`, never from this text (§7). |
| `animation_reqs` | `str` (parser) / `str` | Emitted, **never read** downstream (only used at parse time as extra cue-extraction input: `vi_script_parser.py:132-135` concatenates it with `action_text` for `extract_action_cues`). Note: the planner docstring in `planner_fallback.py:15` calls it a list, but the parser stores a `str` (`vi_script_parser.py:78`) and the package carries the string through unchanged. | `Yêu cầu animation:` field (`vi_script_parser.py:177-178`); `[]` in `_base_from_segmented` (`gemini_planner.py:289`) — type-inconsistent with the structured path (`""`). Nothing reads it, so the inconsistency is harmless today. | None (parse-time only). |
| `action_cues` | `list[str]` | Optional (`.get("action_cues", [])` / `or []` everywhere), but semantically load-bearing: empty → no action shots, no SFX derivation, no rain-bed trigger from cues. Every element MUST be in `SUPPORTED_CUES` or stage 5 raises (§5). | `extract_action_cues` (`vi_script_parser.py:99-113`) from action text + animation reqs; `_base_from_segmented` copies the union of `segment_script` visual-event names (`gemini_planner.py:291`) — which can include `EVENT_CUES` names like `foot_contact` that are NOT in `SUPPORTED_CUES` (see §8 gap G8). | `plan_shots`, stage 5 validation, stage 8, `_render_shot` (§5, §7). |
| `action_lead_sec` | `float` | Optional (`.get("action_lead_sec") or 0.0`, `product_renderer.py:408`; `product_flow.py:512`). | Sum of per-cue `ACTION_LEAD_SECONDS` (`planner_fallback.py:37-43,83-90`), excluding `rain`/`bus` except an arriving bus (`+3.5`); `1.0` flat in `_base_from_segmented` (`gemini_planner.py:292`). Semantics: seconds of pure action BEFORE the scene's lines; added to the timeline total (`product_flow.py:511-513`) and split across the scene's action shots by `plan_shots` (§2). `≤ 0.3` → no action shots at all (`product_renderer.py:409`). | `plan_shots`, `build_timeline` call in stage 7. |
| `lines` | `list[dict]` | **Required.** Hard-indexed: `product_flow.py:409,412,480`; `server.py:415`; `product_renderer.py:391,466` (the latter via `.get("lines", [])` in the first-appearance loop, but the main loop at line 466 uses `scene.get("lines", [])` — however `product_flow`/`server` hard-index first, so a missing `lines` still crashes the job before rendering). May be empty per scene, but the package as a whole must contain ≥1 line or stage 6 raises "no spoken lines" (`product_flow.py:486-488`) and preflight returns `has_spoken_lines: False` (`server.py:416-419`). | Parsed spoken lines, in scene order (§1.4.1). | Every downstream stage. |
| `location` | `dict` | **Optional — and ABSENT in every fallback package.** Only `_merge` adds it, and only when Gemini returns a valid `locations[]` entry for that scene (`gemini_planner.py:146-163`). Verified: the fallback `resolve_plan` output has no `location` key at all. All consumers use `.get("location", {})`. See §6 for fields/defaults. | Gemini-only. | `plan_shots`, stage 8 rain check. |

#### 1.4.1 `lines[]` entries

| Field | Type | Required? | Values / notes |
|---|---|---|---|
| `speaker` | `str` | **Required.** Hard-indexed: `product_flow.py:481` (`line["speaker"]`); `server.py:415`. Must be exactly `"narrator"` (lowercase) for narration, or a character `name` for dialogue. Any other string is treated as a dialogue speaker: it gets the default voice unless a matching character supplies a `voice_hint` (§4), is excluded from the `first_scene` narrator exception in `plan_shots` (`product_renderer.py:394`), and — if it matches no character — is simply never visible on screen (the shot's `actor` falls back to the first visible character, `product_renderer.py:743-749`). The V1 parser emits `"Narrator"` (capital N, `studio_script_v1.py:113`) — the adapter MUST normalise this to `"narrator"` (see §8 gap G1). | |
| `kind` | `str` | **Required.** Hard-indexed: `product_flow.py:482,413` (`line["kind"]`); `server.py:415`. Values: `"narration"` or `"dialogue"` ONLY. `kind` becomes the shot `kind` verbatim (`product_renderer.py:468`), drives the language-gate narration subset (`product_flow.py:412-414`), the `TimelineLine.kind` (`product_flow.py:507-509`), and the talk-nod test (`product_renderer.py:812`: `kind in ("narration", "dialogue")`). Any other value flows through unvalidated and breaks the `kind == "action"` / line-shot distinction in stage 8's clock loop (`product_flow.py:543-549`, which treats every non-`"action"` shot as a line shot). | |
| `text` | `str` | **Required.** Hard-indexed everywhere lines are read. Spoken verbatim by TTS, split into subtitle phrases, scanned for emotion words, and hashed only as part of the whole script (never individually). Must be Vietnamese for `vi-VN` productions (language gate, §2 stage 2). Empty text: TTS would synthesise an empty line (provider does not guard); `split_subtitle("")` returns `[]` (`subtitles.py:99-100`), so no subtitle windows. | |

No other line fields exist. There is no `line_id`, `voice_note`,
`shot_id`, `duration`, or `expression` on package lines — V1's
`ScriptSpokenLine` extras (§8) have nowhere to land except by
convention.

### 1.5 Planner `shots[]` entries (package-level, NOT `plan_shots` output)

Do not confuse the two shot shapes:

- **Package `shots[]`** (planner output, stored in the package):
  `{shot_id: str, scene: int, kind: str, speaker: str|None, text: str,
  action_cues: list[str], estimated_sec: float}` — emitted by
  `deterministic_planner` (`planner_fallback.py:92-112`: one `S{n}A`
  action shot per scene + one `S{n}L{k}` shot per line, `estimated_sec`
  4.0 per line) and `_base_from_segmented`
  (`gemini_planner.py:294-300`: `S{n}L{j+1}`, no action shot).
  Consumers: ONLY the stage-2 log line (`product_flow.py:423`),
  preflight `plan_has_shots` (`server.py:449-450`), and the storyboard
  GET handler (`server.py:325-328`), which zips these shots with the
  RENDERED stills to attach `text` — by position, truncated to the
  shorter list. Since `plan_shots` typically produces MORE shots than
  the package list (one per movement cue), later stills get `text:
  ""`. This is existing behaviour.
- **`plan_shots` output shots** (renderer input, rebuilt every run):
  see §2, "Animation / shot plan" row. Fields: `scene, kind, speaker,
  text, line_index, duration, voice_duration?, action_cues,
  scene_cues, actor?, action_text?, visible, shot_type, prop_holder,
  location_keyword, setting, mood, time_of_day, staging_override?`,
  plus `index` and `n_frames` added by `render_product_video`
  (`product_renderer.py:1074-1083`).

### 1.6 Annotated real example

Merged from the two authoritative fixtures — `_pkg()` in
`tests/test_product_flow.py:260-297` (the `plan_shots` contract) and
`_tiny_package()` in `tests/test_product_flow.py:66-84` (the full
package contract) — plus the verified fallback output in §1.1.
Annotations in `#` comments are NOT part of the dict.

```python
{
  # --- top level: resolve_plan() output (gemini_planner.py:213) ---
  "characters": [
    # Base producer emits ONLY these 5 fields (planner_fallback.py:59-69).
    # template/body_variant/costume/... appear ONLY after Gemini _merge.
    {"name": "Minh", "description": "", "voice_hint": "",
     "jacket_color": "#3a4a5f", "height_px": 540},
    # _tiny_package form, with the fields map_character() actually reads:
    {"name": "Lan", "description": "", "voice_hint": "giọng nữ",
     "jacket_color": "#3FA36B", "height_px": 520,
     "template": "female", "body_variant": "slim", "costume": "dress"},
  ],
  "locations": ["đường mưa"],   # list[str]; product flow never reads it
  "scenes": [
    {
      "number": 1,               # REQUIRED int, 1-based
      "title": "Cảnh 1",         # emitted, never read downstream
      "setting": "đường mưa",    # fallback for location.setting (plan_shots:407)
      "action_text": "Minh đi nhanh, tránh vũng nước, cúi nhặt chiếc ví.",
      "audio_text": "",          # emitted, never read downstream
      "animation_reqs": [],      # sic: [] here, "" in structured path; never read
      "action_cues": ["walk_fast", "stop", "bend_pick", "look"],
      #   ^ every cue MUST be in SUPPORTED_CUES (product_flow.py:84-90)
      #     or stage 5 raises RuntimeError. "stop"/"look" get no own
      #     shot (not in MOVEMENT_CUES, product_renderer.py:354).
      "action_lead_sec": 4.2,    # split across action shots by plan_shots
      "lines": [
        {"speaker": "narrator", "kind": "narration",
         "text": "Một buổi tối mưa."},
        {"speaker": "Minh", "kind": "dialogue",
         "text": "Ủa, ví của ai đây?"},
      ],
      # "location" dict: ABSENT in fallback packages; present only
      # after Gemini _merge (gemini_planner.py:146-163). Shown here in
      # the _tiny_package/_pkg form that tests use:
      "location": {"setting": "đường mưa",
                   "location_keyword": "rainy_street",
                   "mood": "warm", "time_of_day": "night"},
    },
    # ... scene 2 (give/take), scene 3 (put_away/wave/board) as in _pkg()
  ],
  # Package-level shots (planner output). REQUIRED by product_flow:423
  # and server.py:449 although plan_shots ignores them. One per line
  # (+ one action shot per scene in the structured path).
  "shots": [{"shot_id": "S1L1", "scene": 1, "kind": "dialogue",
             "speaker": "Minh", "text": "Ủa, ví của ai đây?",
             "action_cues": [], "estimated_sec": 4.0}],
  "audio_events": [],  # product flow never reads it; stage 8 rebuilds
  "hook": "Một buổi tối mưa.",   # _ensure_hook_twist: first line's text
  "twist": "Tạm biệt nhé!",      # _ensure_hook_twist: last line's text
  # "gemini_shots": [...]  # ONLY when Gemini enrichment succeeded.
  # "gemini_sfx": [...]    # ONLY when Gemini enrichment succeeded; no consumer.
}
```

`plan_shots` on the `_pkg()` fixture (verified by
`tests/test_product_flow.py:299-360`) produces: scene 1 action shots
`[walk_fast]` (tracking, actor Minh) + `[bend_pick]` (medium, actor
Minh) — `stop` and `look` produce no shots; scene 2 `[give]` + `[take]`
is NOT what happens — the test asserts scene 3 `[put_away]`, `[wave]`,
`[board]` with actors Lan/Minh/Lan, and prop-holder transitions
`bend_pick → Minh`, `give → Lan`, `put_away → None` (§5).

---

## 2. Stage-by-stage field usage (product flow, 15 stages)

`run_product_job` (`product_flow.py:365-801`). Stage numbers below are
the drawn-order comments in that function. `plan_shots` is called
TWICE with different durations (estimated, then measured) — both calls
read the same package fields.

| Stage (function) | Package fields read | Consuming function(s) | Notes |
|---|---|---|---|
| 1. Script Snapshot (`product_flow.py:386-396`) | NONE (reads `script_text` + `config` only). Writes `script.txt` + `snapshot.json` (hash, language, 16:9/1920×1080/24fps, style). | `script_hash` (`qa_gates.py:1382`, called at `product_flow.py:373`) | The snapshot does NOT store the package. |
| 2. Scene Package (`product_flow.py:398-424`) | `scenes[].lines[].text`, `scenes[].lines[].kind`, `scenes`, `characters`, `shots` (lengths only, for the log line). | `resolve_plan` (`gemini_planner.py:213`); `check_production_language` (`language_gate.py:71`, called at `product_flow.py:410-414` with ALL line texts as captions + `kind == "narration"` texts as narration). | Language gate HARD-FAILS the job on English-looking text (§4 note in code). `package["shots"]` hard-index at line 423. Writes `scene_package.json`. |
| 3. Character Design (`product_flow.py:426-440`) | `characters[]` whole dicts (passed to `map_character`); `c["name"]` for the design record. | `map_character` (`product_renderer.py:198`) — reads `name/description/voice_hint/template/body_variant/jacket_color/costume/hair_style/hat/moustache_style/glasses` (§1.3). Writes `character_design.json` with `name/template/body_variant/suit/height_px/head_ratio` from the BUILT character, not the package. | |
| 4. Rig (`product_flow.py:442-454`) | `characters[]` (same as stage 3). | `map_character` again + `standing` (`animation/primitives.py:880`) + `validate_joints` (`animation/rig.py`, imported at `product_flow.py:444`). Raises on any rig problem. | No scene/line fields involved. |
| 5. Animation — plan with ESTIMATED durations (`product_flow.py:456-476`) | `scenes[].lines` (count only — one 4.0 s estimate per line); `scenes[].action_cues` (validation); everything `plan_shots` reads (below). | `plan_shots(package, est_lines)` (`product_renderer.py:364`); `SUPPORTED_CUES` check (`product_flow.py:464-470`) raises `RuntimeError` on any unknown cue. Writes `animation_plan.json` (the estimated shot list — superseded by stage 7). | Estimated durations are `{"line_index": n, "duration": 4.0}`; `plan_shots` needs ONLY `line_index` + `duration` from each timeline entry (`product_renderer.py:379`). |
| 6. Vietnamese TTS (`product_flow.py:478-501`) | `scenes[].lines[]` → flattened to `{speaker, kind, text}` in scene order; `characters[].name` + `characters[].voice_hint` → `hints` dict. | `tts_cli_provider` (`tts_cli_provider.py:42`) → `voice_for` per line (§4); `measure_wav_duration` (`timeline.py:38`). Raises if zero lines, if any TTS call fails, or if any WAV is empty. No English fallback exists. | `kind` is carried but the provider ignores it (voice depends on speaker+hint only). |
| 7. Audio Timeline (`product_flow.py:503-531`) | `scenes[].action_lead_sec` (summed, `.get() or 0.0`); line fields via the flattened list from stage 6. | `TimelineLine` (`timeline.py:74`, `pause_after_sec=0.35` hardcoded at `product_flow.py:509` — NOT the `TimelineLine` default 0.5); `build_timeline` (`timeline.py:121`, `action_seconds=` sum, `audio_tail_sec` default 0.5); `plan_shots(package, timeline_entries)` AGAIN with measured durations — this re-timed list becomes `job.shots` and is the ONLY shot list the renderer uses. Writes `timeline.json`. | Timeline total = Σ(voice + 0.35) + Σ action leads + 0.5 tail. `plan_shots` line-shot duration = voice + `PAUSE_AFTER_SEC` 0.35 (`product_renderer.py:359,477-484`), so video length == timeline total by construction. |
| 8. SFX / Music (`product_flow.py:533-590`) | `scenes[].location.location_keyword` (rain check, `.get` chain at lines 534-535); `scenes[].action_cues` (rain check + visual-event derivation, lines 536-537, 561-565); `scenes[].number` (scene_start map, lines 555-559); shot list from stage 7 (`kind`/`duration`/`scene`/`line_index` for the clock loop, lines 541-549). | `plan_audio_events` (`audio_events.py:133`) on derived visual events; `dedupe_audio_events` (`product_flow.py:350`); `_mix_audio` (`product_flow.py:178`) — voice WAVs + optional synthesised rain bed ONLY (§7). Writes `audio_plan.json`. | `package["audio_events"]`, `package["gemini_sfx"]`, `scene["audio_text"]`, `scene["action_text"]` are NOT read here. There is no music synthesis. |
| 9. Subtitle (`product_flow.py:592-604`) | Line `text` via `timeline_entries` (from stage 6/7); NO package field is read directly in this stage. | `split_subtitle` + `phrase_windows` (`subtitles.py:87,135`) with `FONT_PX` 64; windows span `[start, end]` = voice window only (the 0.35 s beat is excluded because `end = start + voice duration`, `product_flow.py:545-547`). Writes `subtitles.json`. | The renderer re-derives phrases/windows itself per shot (§2 renderer row) — `subtitles.json` is an audit artefact, not renderer input. |
| 10. Renderer (`product_flow.py:606-639`) | Whole package (passed by reference to `render_product_video` + `render_storyboard_stills`); `config["master"]` is read later at mux, not here. | `render_product_video(package, timeline_entries, frames_dir)` (`product_renderer.py:1064`) → `plan_shots` (THIRD call, same inputs) → `_render_shot` per shot (`product_renderer.py:640`); `render_storyboard_stills` (`product_renderer.py:1045`) → `plan_shots` (fourth call) → `_render_shot(still_only=True)`. `detect_chrome` (`chrome_detect.py`) only labels the renderer; Motion Canvas is never invoked. | `_render_shot` reads, per shot: `visible`, `location_keyword/setting/mood/time_of_day`, `scene_cues/action_cues`, `actor`, `speaker`, `text`, `shot_type`, `prop_holder`, `staging_override`, `duration`, `voice_duration`, `n_frames`, `index`. Character identity comes from `package["characters"]` via `map_character` per shot. |
| 11. FFmpeg mux (`product_flow.py:641-663`) | NONE (reads rendered frames + `mix.wav` + `config["master"]` for bitrate 20M vs 12M). | `build_frame_symlinks` (`product_flow.py:157`); `ffmpeg` subprocess. Duration clamped with `-t render['duration_sec']`. | |
| 12. MP4 probe (`product_flow.py:665-679`) | NONE. | `probe_video` (`qa_gates.py:359`). Hard-raises unless 1920×1080 with an audio stream. | |
| 13. Technical QA (`product_flow.py:681-706`) | NONE directly — reads `timeline_entries` start/end windows, `job.script_hash` (twice, see §3.4), the motion report, and `job.errors`. | `TechnicalGate().run(...)` (`qa_gates.py:441-464+`); 10 checks (`qa_gates.py:458-469`): `video_valid, codec_h264, fps_24, resolution_1920x1080, has_audio, timeline_sync, audio_not_cut, script_hash_match, frames_rendered_real, pipeline_no_errors`. On failure: status `QA_FAILED`, Drive upload skipped, job returned (the rerender loop is a NEW job via the server, §3 — `MAX_RERENDER_LOOPS` at `product_flow.py:83` is defined but never referenced in `run_product_job`). | `timeline_sync` tolerance 0.6 s (per `plan_shots` docstring, `product_renderer.py:364-377`). |
| 14. Creative QA (`product_flow.py:708-738`) | NONE — all category scores are `None` (no evidence) except `subtitle_readability` (fixed-font evidence) and `audio_experience` (timing+RMS only, `pronunciation_verified: False`). | `CreativeGate().evaluate` (`qa_gates.py:831-839`); `CharacterArtGate().evaluate` (`qa_gates.py:946-962`, `human_approved=False`); `combine` (`qa_gates.py:1046`) → verdict. Creative status can therefore never be `CREATIVE_PASS` from this pipeline — verdict is `CREATIVE_REVIEW_REQUIRED` at best. Mai is the final judge. | |
| 15. Drive Upload (`product_flow.py:759-790`) | NONE (reads `job` record + artefacts). Uploads MP4 + QA report + manifest + contact sheet to `TEST_FOLDER_ID` (`product_flow.py:72`), verifying remote size == local size for each. | `GwsCliDriveClient` (`drive_uploader.py`). | Master upload is separate: `approve_master` (`product_flow.py:803-833`) re-runs the WHOLE job at master bitrate and uploads to `DRIVE_ROOT_FOLDER_ID`; it re-plans from the script text (no package reuse). |

### `plan_shots` in detail (`product_renderer.py:364-511`)

Input: `package` + `timeline: list[{"line_index": int, "duration": float}]`.
`line_index` is the GLOBAL 1-based line number in scene order; durations
are looked up by that key (`product_renderer.py:379`) with a 4.0 s
fallback clamped to ≥0.8 s (`product_renderer.py:477-484`).

Reads from the package:

- `package["characters"]` → `char_names` (`:384`). Hard-indexed.
- Per scene: `scene["number"]` (hard, `:405`); `scene.get("location",
  {})` → `location_keyword` (default `"street"`), `setting`
  (fallback `scene.get("setting", "")`), `mood` (default `"warm"`),
  `time_of_day` (default `"day"`) (`:406-407,462-465,488-491`);
  `scene.get("action_lead_sec") or 0.0` (`:408`);
  `scene.get("action_cues") or []` (`:409`);
  `scene.get("action_text", "")` (`:430,444`);
  `scene.get("lines", [])` → per line `line["text"]`
  (`expression_for`, `:474`), `line.get("kind", "narration")`,
  `line.get("speaker")`, `line.get("text", "")` (`:467-470`).
- `package.get("gemini_shots", [])` → `{(scene, line_index):
  shot_type}` (`:380-381`). Honoured ONLY if the type is in the
  renderer's 6-entry `SHOT_SCALE` (`product_renderer.py:86-90`:
  `establishing/medium/close_up/reaction/object_insert/tracking`);
  anything else (including the camera planner's `extreme_close_up`,
  `over_the_shoulder`, `shot_reverse_shot`) falls through to the
  rule-based choice (`:469-477`): first line of scene 1 →
  `establishing`; scene has `bend_pick/give/take` → `object_insert`;
  non-neutral `expression_for(text)` → `close_up`; else `medium`.
- First-appearance visibility (`:386-402`): a character is `visible`
  only from the first scene where they speak (`speaker != "narrator"`)
  or act (`action_actor` resolves them for a cue). Names with no
  appearance default to scene 1. The narrator is never visible.
- Action-shot splitting (`:409-465`): only when `lead > 0.3`. Movement
  cues (`MOVEMENT_CUES`, `:354-356`) each get one shot; durations split
  `lead` proportionally to `ACTION_LEAD_SECONDS` weights
  (`planner_fallback.py:37-43`), last shot absorbing rounding, each
  ≥0.5 s. If NO movement cue exists, one idle hold shot of the full
  lead is emitted (`:414-417`) so video length still matches the
  timeline. Shot type: `walk/walk_fast/run/board` → `tracking`;
  `give/take` → `object_insert`; everything else (incl. `bend_pick`)
  → `medium`.
- Prop-holder tracking and boarding permanence: see §5.

Output shot dicts (action shots vs line shots differ slightly; both
carry `scene, kind, speaker, text, line_index, duration, action_cues,
scene_cues, prop_holder, visible, shot_type, location_keyword,
setting, mood, time_of_day`; action shots add `actor, action_text`;
line shots add `voice_duration`; boarded shots gain
`staging_override`). `render_product_video` adds `index` + `n_frames`
(cumulative-clock frame counts, `product_renderer.py:1074-1083`).

### Legacy orchestrator field usage (for completeness — NOT the server path)

`UniversalProductionPipeline.run` (`orchestrator.py:196-320`):
stage 3 parses with the UPSTREAM V1 parser; stage 4 calls the injected
`planner(script_text) -> dict` (signature at `orchestrator.py:159`)
or the upstream Gemini director; stage 5 (`orchestrator.py:270-291`)
copies ONLY `characters/locations/scenes/shots/audio_events` (via
`.get(..., [])`) into a `scene_package` wrapper with
`project_id/script_hash/language/visual_style/aspect_ratio/render_settings`;
stages 6-8 read `characters`/`locations`/segmented visual events;
TTS/timeline/SFX/preflight all use `segment_script` output, NOT the
package's lines. The orchestrator therefore does NOT consume
`location` dicts, `action_lead_sec`, `gemini_shots`, or `hook/twist`
at all. Phase B does not need to satisfy the orchestrator — but if the
adapter is ever wired there via the injected `planner`, the same
package shape is accepted (it only `.get()`s the five keys).

---

## 3. Server flow: analyze → storyboard → preflight → draft

`server.py` — stdlib `ThreadingHTTPServer` on `127.0.0.1:8788`
(`server.py:573-599`, `DEFAULT_PORT = 8788`, `server.py:54`).
Module-level in-memory stores, guarded by `JOBS_LOCK`
(`server.py:55-57`):

- `JOBS: dict[job_id, dict]` — job records (see §3.3).
- `ANALYSES: dict[analysis_id, dict]` — analysis records (see §3.3).
- Job/analysis files live under `_jobs_root()` =
  `video-16x9-v2/jobs/` (`server.py:185-191`).

All parsing and planning happens inside `resolve_plan` — the server
NEVER calls `parse_vi_script`, `segment_script`, or any parser
directly. There is no script-text validation beyond "≥10 chars"
(`server.py:371,398,463`).

### 3.1 `POST /api/production/analyze` — `Handler.do_POST`, `server.py:368-393`

1. Read `{script}` via `_read_json` (`server.py:245-251`).
2. `package, planner, detail = resolve_plan(script)` (`:375`) — this
   is where the script text is parsed (inside `resolve_plan`, §1.1)
   and where the planner (Gemini or fallback) is invoked. Any
   exception → HTTP 500 `{"error": "analysis failed: ..."}`.
3. Allocate `analysis_id = "analysis-" + uuid4().hex[:10]` (`:381`).
4. Store the analysis record (§3.3) and start a daemon thread
   `_render_storyboard_bg(analysis_id, script)` (`:389-390`).
5. Respond 200 with `{analysis_id, script_hash, planner,
   planner_detail, package, note}`. `script_hash` here is
   `qa_gates.script_hash(script)` (`server.py:58,387`) — see §3.4 for
   the hash-function discrepancy.

### 3.2 `GET /api/production/analyze/{id}/storyboard` + background stills

`_render_storyboard_bg` (`server.py:215-235`):

1. Takes `package` from the stored analysis record.
2. Builds ESTIMATED timeline entries `{"line_index": i+1, "duration":
   4.0}` — one per line across all scenes (`:220-223`). Real TTS is
   NOT run at preview time.
3. Calls `render_storyboard_stills(package, est, out_dir)`
   (`product_renderer.py:1045`) → one mid-shot still per `plan_shots`
   shot, written under `jobs/{analysis_id}/storyboard/shot_NNN/`.
4. Stores `stills: [{shot_type, speaker, text: "", url}]` and
   `storyboard_status: "done"` (or `"failed: ..."` on exception) in
   the analysis record. Still URLs are served by the jobs storyboard
   route (`server.py:342-347`).
5. The GET handler (`server.py:318-331`) attaches shot `text` by
   zipping `stills` with `package["shots"]` positionally (see §1.5 —
   truncation caveat) and returns `{analysis_id, status, stills}`.
   The UI polls this every 3 s, up to 40 times (`server.py:129-140`).

### 3.3 `POST /api/production/preflight` — `server.py:394-458`

1. Read `{script, analysis_id?}`.
2. **Reuse-or-replan:** if `analysis_id` names a stored analysis, use
   its `package`/`planner` (`:404-410`); otherwise call
   `resolve_plan(script)` fresh (`:413-416`). NOTE: the stored
   package is trusted WITHOUT re-checking that `script` matches the
   script that was analysed — a caller can pass `analysis_id` from
   script A with the text of script B, and preflight validates A's
   plan against B's hash (the hash check itself compares the request
   to itself, §3.4, so this mismatch is not caught). The draft step
   does not share this flaw because it re-plans (§3.4).
3. Build `ProductionRequest(script_text=script)` (`:418`) — this
   computes the request hash (§3.4).
4. Flatten lines: `[TimelineLine(speaker, kind, text) for scenes/lines]`
   (`:419-420`) — NO durations, so `build_timeline(flat)`
   (`timeline.py:121`, called at `:422`) produces ESTIMATED durations
   (`estimate_speech_duration`, 11 chars/s, min 0.8 s) with the
   DEFAULT pause 0.5 s (not the product 0.35 s). Empty lines →
   immediate `{passed: False, checks: [has_spoken_lines]}` (`:416-419`).
5. Voice availability: `hints` from `package["characters"]` (`:424`);
   for each distinct speaker, `resolve_voice("vi-VN", speaker, hint)`
   (`language_gate.py:97`) is attempted and the speaker is added to
   `available` iff it does NOT raise (`:427-435`). Since
   `resolve_voice` only raises for non-`vi-VN` languages (§4), this
   loop effectively always succeeds for `vi-VN` — it cannot fail for
   an unknown speaker. (The `voice_for` import at `:422` is unused.)
6. `run_preflight(request, timeline, required_voices=<distinct
   speakers>, available_voices=<available>, script_hash_at_preflight=
   request.script_hash, allow_estimated_timeline=True)`
   (`preflight.py:53`, called at `:436-442`). Checks: `script_hash,
   language, output_config, loudness, assets, voices,
   timeline_duration, timeline_measured` (`preflight.py:70-130`).
7. Append four generic plan checks (`:443-455`): `plan_has_scenes`,
   `plan_has_characters`, `plan_has_shots`, `plan_has_hook_and_twist`
   (requires BOTH `hook` and `twist` truthy). `passed = preflight
   passed AND all appended checks passed`.
8. Respond `{passed, planner, checks}`. The UI enables TẠO DRAFT iff
   `passed` (`server.py:142-148`).

### 3.4 `POST /api/production/draft` — `server.py:460-478` + `product_flow`

1. Read `{script, language?, aspect_ratio?, analysis_id?}`.
2. `request = ProductionRequest(script_text=script)` (`:466`);
   `job_id = request.request_id` (`req_<12 hex>`,
   `production_request.py:60`).
3. `config = {language (default "vi-VN"), aspect_ratio (default
   "16:9"), analysis_id}` (`:468-470`). **`analysis_id` is stored in
   config and NEVER used again** — the draft does NOT reuse the
   analysed package. `run_product_job` re-plans from the raw script
   text. The adapter MUST therefore be deterministic: the storyboard
   package (from analyze) and the draft package (from draft) are
   produced by two independent `resolve_plan` calls and must agree,
   or the user previews one plan and receives a different video.
   (Gemini enrichment is the non-determinism risk; the fallback path
   is deterministic.)
4. Seed `JOBS[job_id] = {job_id, status: "queued", request_id,
   script_hash: request.script_hash, stages: []}` (`:471-475`) and
   start daemon thread `_run_product_job(job_id, script, config)`
   (`:476`). Respond 202 `{job_id, status: "queued", script_hash}`.
5. `_run_product_job` (`server.py:193-213`): sets status `running`,
   calls `run_product_job(script, _job_dir(job_id), config, job_id,
   on_stage=...)` (`product_flow.py:365`), which runs the 15 stages
   (§2) and re-plans via `resolve_plan` at stage 2. The `on_stage`
   callback appends live stage records to the `JOBS` entry. On return,
   `JOBS[job_id]` is REPLACED wholesale by `job.to_dict()`
   (`product_flow.py:120-136`) — see §3.5. The initial `request_id`
   field is lost in this replacement (`to_dict` has no `request_id`).
6. Related endpoints: `GET /jobs/{id}` (`server.py:348-352`, falls back
   to `jobs/{id}/job.json` via `_job_or_404`, `:291-304`);
   `GET /jobs/{id}/video` (Range-supported MP4, `:333-341`);
   `GET /jobs/{id}/artifacts` (`:354-362`);
   `POST /jobs/{id}/rerender` (`:479-501`, only for `QA_FAILED/FAILED`,
   re-reads `script.txt` from disk, new `ProductionRequest`, new job
   with `loop_of`);
   `POST /jobs/{id}/approve-master` (`:502-541`, refuses
   `QA_FAILED/FAILED/queued/running` or missing MP4, runs
   `approve_master` in a background thread);
   `POST /jobs/{id}/retry-upload` (`:543-571`, re-uploads existing MP4
   to the TEST folder with size verification).

### 3.5 Job / analysis record fields

**Analysis record** (`ANALYSES[analysis_id]`, `server.py:383-386` +
`server.py:226-235`):

```
{analysis_id, package (FULL package dict), planner, planner_detail,
 storyboard_status ("running"|"done"|"failed: ..."),
 stills: [{shot_type, speaker, text, url}]}
```

No script text and no script hash are stored in the analysis record
(the hash is returned to the caller in the analyze response only).

**Job record, initial** (`server.py:472-475`):
`{job_id, status, request_id, script_hash, stages: []}`.

**Job record, final** — `ProductJob.to_dict()` (`product_flow.py:120-136`):

```
{job_id, status, script_hash, planner, planner_detail, config, stages,
 shots (the re-timed plan_shots list), mp4: {path, size_bytes, duration_sec},
 qa: {language, technical, creative, character_art, verdict},
 drive: {file_id, url, size_bytes, folder, artifacts},
 artifacts: {script, scene_package, mp4, contact_sheet, qa_report,
             manifest, renderer_info},
 renderer_info, loops, errors, master}
```

The full `package` is NOT in the job record — it lives on disk at
`jobs/{id}/scene_package.json` (`product_flow.py:404-406`) and in
`job.package` in memory only. `job.script`, `job.timeline`, and
`job.job_dir` are likewise not serialised (except `script.txt` on
disk). Persisted copy: `jobs/{id}/job.json`, written on success
(`product_flow.py:787-788`) and on failure (`product_flow.py:798-800`).

### 3.6 Snapshot hash: computation and checking (hash chain)

There are TWO different hash functions in the codebase, and the
"chain" is only partially enforced in the product flow:

1. `compute_script_hash` (`production_request.py:42-47`):
   `sha256(NFC(strip(script)).encode("utf-8"))` — strips surrounding
   whitespace and Unicode-normalises (NFC) before hashing. Used by
   `ProductionRequest.__post_init__` (`production_request.py:68-71`)
   → `request.script_hash`. Used by: server draft/preflight/rerender
   job records, `pipeline.py`, `orchestrator.py`.
2. `script_hash` (`qa_gates.py:1382-1384`):
   `sha256(text.encode("utf-8"))` — raw text, no strip, no
   normalisation. Used by: `ProductJob.script_hash`
   (`product_flow.py:373`), the analyze response (`server.py:387`),
   and the TechnicalGate hash check (below).

**Consequence:** for a script with leading/trailing whitespace or
decomposed diacritics, the analyze response hash, the draft job's
initial hash, and the final job record hash can all DIFFER for the
same script text. The V1 parser's `snapshot_hash`
(`studio_script_v1.py` docstring: "SHA-256 hex of the exact raw input
text") matches function (2), not function (1). The adapter should NOT
try to reconcile these in Phase B (out of scope, behaviour change) —
but it must not introduce a third hash, and any V1 snapshot-hash
comparison must state which function it uses. See §8 gap G9.

**Where the hash is checked:**

- `ProductionRequest.verify_chain()` (`production_request.py:82-94`)
  and `require_hash_match()` (`production_request.py:96-105`) exist
  and implement the six-stage chain (`editor/analysis/storyboard/
  preflight/render_job/output_manifest`, `production_request.py:24-31`).
  **Neither is ever called by the server or the product flow**
  (grep: only `pipeline.py:189-245` calls `record_stage`, and it
  records the request's own hash at every stage, so it cannot fail).
  In the product flow, no stage re-hashes the script and no
  cross-stage comparison happens: the snapshot (`product_flow.py:387-395`)
  stores the hash computed once at job creation.
- `run_preflight`'s `script_hash` check (`preflight.py:70-81`)
  compares `script_hash_at_preflight` to `request.script_hash` — and
  every caller passes `request.script_hash` itself
  (`server.py:440`, `pipeline.py:195`, `orchestrator.py:403`), so the
  check is tautological in practice. It only guards against a caller
  passing a different value, which no caller does.
- `TechnicalGate.script_hash_match` (`qa_gates.py:558-573`) compares
  `expected_script_hash == actual_script_hash` — and
  `run_product_job` passes `job.script_hash` for BOTH
  (`product_flow.py:688-690`), so it is likewise tautological. It
  would only fail if a caller supplied two different hashes.
- Net: today the hash is a **provenance label**, not an enforced
  guard, in the product flow. A V1 adapter that preserves the
  `resolve_plan` choke point (§8) inherits this behaviour unchanged,
  which is the correct Phase B scope. Strengthening the chain
  (re-hashing at each stage, comparing analyze vs draft scripts) is a
  separate hardening task.

---

## 4. Voice mapping: speaker name → voice ID

Two near-identical implementations exist. The TTS stage uses one;
preflight uses the other. They agree on every input today, but they
are separate code and can drift.

### 4.1 The mapping (both implementations)

| Input condition (checked in order) | Voice ID | Constant |
|---|---|---|
| `speaker == "narrator"` (exact, lowercase) | `avocado_v2:MAI_01` | `NARRATOR_VOICE` (`tts_cli_provider.py:24`); `VI_VOICES["narrator"]` (`language_gate.py:31`) |
| `voice_hint` (lowercased) contains `"giọng nam"` OR contains `"nam"` | `avocado_v2:ronan` | `MALE_VOICE` (`tts_cli_provider.py:25`); `VI_VOICES["male"]` |
| `voice_hint` contains `"giọng nữ"` OR contains `"nữ"` | `avocado_v2:paloma` | `FEMALE_VOICE` (`tts_cli_provider.py:26`); `VI_VOICES["female"]` |
| Otherwise (any speaker, any other hint, missing hint, missing character) | `avocado_v2:MAI_03` | `DEFAULT_VOICE` (`tts_cli_provider.py:27`); `VI_VOICES["default"]` |

- `voice_for(speaker, voice_hint="")` — `tts_cli_provider.py:31-40`.
  Called by `tts_cli_provider` (`tts_cli_provider.py:59`) with
  `hints.get(speaker, "")`.
- `resolve_voice(language, speaker="narrator", voice_hint="")` —
  `language_gate.py:97-114`. Identical mapping, PLUS a language guard:
  raises `ValueError` unless `language` (stripped) is in
  `SUPPORTED_LANGUAGES = ("vi-VN", "vi")` (`language_gate.py:26`).
  There is deliberately NO English voice and NO fallback: an
  unsupported language raises instead of returning a voice. Called
  only by server preflight (`server.py:431`) and tests/affiliate code.

### 4.2 How hints reach the mapper

`product_flow.py:489-490` (stage 6):

```python
hints = {c["name"]: c.get("voice_hint", "") for c in package["characters"]}
wavs = tts_cli_provider(flat_lines, job_dir, voice_hints=hints)
```

- The hint lookup key is the character `name`, matched EXACTLY
  against the line `speaker`. A speaker with no character entry gets
  `""` → default voice `MAI_03` (unless the speaker is `"narrator"`).
- `kind` plays NO role in voice selection. A `"dialogue"` line
  spoken by `"narrator"` gets the narrator voice; a `"narration"`
  line spoken by `"Minh"` gets Minh's voice.
- The V1 parser keeps `VOICE` values verbatim (`AUTO` by default) and
  explicitly does NO voice-id assignment
  (`studio_script_v1.py` docstring). The adapter must translate V1
  `voice` / `voice_style` into a `voice_hint` string the mapper
  understands (`"giọng nam"` / `"giọng nữ"` / `""`) — or accept the
  default voice for every V1 character. There is no package field for
  a literal voice ID, and neither mapper accepts one. See §8 gap G4.

### 4.3 Traps

1. **Case-sensitive narrator.** `speaker == "narrator"` is an exact
   comparison in both mappers, in `plan_shots` visibility
   (`product_renderer.py:394`), and in the parser's speaker
   collection (`planner_fallback.py:72`, `pipeline.py:104`). The V1
   parser's narrator speaker is `"Narrator"`
   (`studio_script_v1.py:113`, `NARRATOR_SPEAKER`; aliases at
   `:106-111`). Unnormalised, a V1 narrator gets voice `MAI_03`
   (default), is treated as a visible character candidate, and fails
   the `first_scene` narrator exception. The adapter MUST map
   `"Narrator"` → `"narrator"` (and must not add a `"Narrator"`
   character entry).
2. **Substring matching on hints.** `"nam" in hint` matches ANY hint
   containing those three letters (e.g. a hypothetical `"giọng miền
   Nam"` or `"Vietnam"`), and male is checked BEFORE female, so a hint
   containing both `nam` and `nữ` resolves male. In practice hints
   come only from the controlled `giọng ...` vocabulary
   (`vi_script_parser.py:149-154`), so this is latent, not live — but
   the adapter must only emit the controlled vocabulary, never free
   V1 `voice_style` text, as `voice_hint`.
3. **Unknown speakers never fail.** There is no "unknown speaker"
   error anywhere in the product flow: unknown speakers silently get
   `MAI_03`, and preflight's voice loop (§3.3 step 5) cannot fail for
   `vi-VN`. The pipeline's philosophy here is fail-open on voice
   identity (but fail-closed on language).
4. **Synthesis parameters** (for completeness): `tts_cli_provider`
   runs `/opt/hatch/bin/tts speak --language vi --speed 100 --voice
   <id> --output <mp3> --text-stdin` per line, decodes to 48 kHz mono
   WAV via ffmpeg, and raises on any failure or undersized MP3
   (`tts_cli_provider.py:42-77`). One WAV per line, in order; files
   named `line{i:02d}_{speaker}.mp3/.wav` under `voices/`.

---

## 5. Action cue vocabulary, animation primitives, props, expressions

### 5.1 The vocabulary — three lists that must agree

| List | Location | Contents (20 cues) |
|---|---|---|
| `ACTION_VERBS` (verb → cue) | `vi_script_parser.py:44-65` | `run, walk_fast, walk, stop, bend_pick, give, take, open, put_away, take_out, wave, turn_back, smile, look, search, board, sit, stand, rain, bus` |
| `SUPPORTED_CUES` (hard gate) | `product_flow.py:84-90` | The SAME 20 cues (verified by set comparison while reading). Stage 5 raises `RuntimeError("unsupported animation cues: ...")` for any other cue (`product_flow.py:464-470`). "The pipeline never substitutes a static pose" — unknown cues are a hard job failure, not a fallback. |
| `ACTION_LEAD_SECONDS` (weights) | `planner_fallback.py:37-43` | All 20 cues with seconds: `walk 1.6, walk_fast 1.6, run 1.2, stop 0.6, bend_pick 1.2, give 1.5, take 1.0, open 0.8, put_away 1.0, take_out 1.0, wave 1.2, turn_back 0.8, smile 0.6, look 0.8, search 1.5, board 2.0, sit 0.8, stand 0.8, rain 0.0, bus 3.5`. Used for (a) computing `action_lead_sec` in `deterministic_planner` (excluding `rain`/`bus` except arriving bus, `planner_fallback.py:83-90`) and (b) splitting the lead across action shots in `plan_shots` (`product_renderer.py:421-422`, `.get(c, 1.0)` default). |

Cue extraction: `extract_action_cues` (`vi_script_parser.py:99-113`)
scans `action_text + " " + animation_reqs` with the `ACTION_VERBS`
regexes in order (first match per pattern, first-seen order
preserved), then suppresses generic `walk` when `walk_fast` or `board`
fired. Note the `give` regex requires an object:
`đưa (chiếc )?(ví|tiền|đồ|thư|phong bì)` or `trao`
(`vi_script_parser.py:50`) — a bare `đưa` does NOT produce `give`.
The `bus` regex (`xe buýt|xe`, `:64`) fires on ANY `xe`, including
`xe đạp`/`xe máy` mentions.

**Adapter consequence:** V1 scene `actions[]` are free Vietnamese
strings. The adapter must run them through `extract_action_cues`
(or an equivalent verb map) to produce `action_cues` — it must NOT
invent new cue strings, because stage 5 will reject them. Any V1
action verb with no `ACTION_VERBS` regex (e.g. `ôm`, `chạy trốn`,
`ngã`) produces NO cue and therefore no animation; that verb is
invisible to the renderer except as `action_text` for actor
resolution. See §8 gap G5.

### 5.2 Cue → shot → primitive mapping

**Step 1 — shot splitting** (`plan_shots`, `product_renderer.py:409-465`).
Only `MOVEMENT_CUES` (`product_renderer.py:354-356`, 13 cues) get
their own action shot:

```
walk, walk_fast, run, bend_pick, give, wave, turn_back, board,
sit, stand, take, search, put_away
```

The other 7 cues (`stop, open, take_out, smile, look, rain, bus`)
never get their own shot. They still appear in every shot's
`scene_cues`/`action_cues` lists and still feed stage-8 audio
derivation and the bus/rain triggers. If a scene has `lead > 0.3` but
no movement cue, ONE idle hold shot is emitted instead
(`product_renderer.py:414-417`).

**Step 2 — per-shot primitive dispatch** (`_render_shot`,
`product_renderer.py:766-799`). For `kind == "action"` shots with a
resolved `actor`, the FIRST matching branch wins (checked in this
order — action shots carry exactly one cue each from `plan_shots`, so
in practice the branch equals the shot's cue):

| Cue(s) in shot | Primitive (all in `animation/primitives.py`) | Behaviour |
|---|---|---|
| `board` | `walk_to` (`primitives.py:423`) from staging x to `sx(BUS_DOOR_X)` (`product_renderer.py:774-777`). NOTE: the dedicated `board_vehicle` (`primitives.py:542`) and `detour_walk` (`primitives.py:447`) exist but are NEVER called by the product renderer. | Walk to the bus door at world x 1.6. |
| `run` | `run_to` (`primitives.py:437`) — 380 px toward the other character (`product_renderer.py:778-780`). | |
| `walk`, `walk_fast` | `walk_to` (`primitives.py:423`) — 320 px toward the other character (`product_renderer.py:781-783`). `walk_fast` is NOT faster — same primitive, same distance. | |
| `bend_pick` | `kneel_pick` (`primitives.py:991`) to a prop point 220 px right of the actor (`product_renderer.py:784-787`). NOTE: `bend_pick` (`primitives.py:922`, the stoop) exists but is NOT used; the kneel replaced it. | Prop on ground → hand after mid-shot (§5.3). |
| `give` (and another character present) | `give_to(giver, receiver, prop, duration)` (`primitives.py:800`, `product_renderer.py:788-794`). If `other is None`, falls through to `idle`. | Prop travels giver hand → midpoint → receiver. |
| `wave` | `wave` (`primitives.py:670`, `product_renderer.py:795-796`). | |
| ANYTHING ELSE (`turn_back, sit, stand, take, search, put_away, open, take_out, stop, smile, look`, unknown) | `idle` (`primitives.py:844`, `product_renderer.py:797-798`). | **Silent idle fallback.** The dedicated `sit_down`/`stand_up` (`primitives.py:1278,1290`), `turn_to` (`:595`), `look_at` (`:631`), `reach_to` (`:772`), `point_at` (`:639`), `shrug`/`cover_face` (`:1244,1256`) primitives exist but are NEVER called by the product renderer. A `sit`/`search`/`take` action shot is therefore a character standing idle for the shot's duration, with the correct shot type and actor but no distinctive motion. |
| Non-actor characters in ANY shot | `idle(char, 99.0, GROUND_Y)` (`product_renderer.py:807-810`). | |
| Line shots (`narration`/`dialogue`) | `nod` (`primitives.py:1270`, freq 1.1, amp 0.08) layered on the actor's idle (`product_renderer.py:811-814`). No lip-sync, no gesture from the line text. | |

**The OTHER dispatch table — unused by the product flow.**
`compile_actions` (`animation/primitives.py:1311+`) + `PRIMITIVES`
(`primitives.py:1301-1308`, 16 entries: `walk_to, run_to, turn_to,
look_at, point_at, wave, reach_to, give_to, shrug, cover_face, nod,
sit_down, stand_up, idle, bend_pick, kneel_pick`) compiles
`[{type, char, start, duration, ...}]` action lists and RAISES
`ValueError` on unknown types. Nothing in `product_flow.py`,
`server.py`, or `product_renderer.py` calls it. It is engine API for
other harnesses (audit tests). Phase B must NOT route through it
unless the engine owner says so — the product renderer dispatches
directly as tabulated above.

**Facing / staging** (context for cue behaviour): `standing`
(`primitives.py:880`) initialises every character per shot
(`product_renderer.py:755-763`); the actor faces the other character,
others face the actor; narrator shots face right. Staging slots are
fixed world-x positions `STAGING_X = (-1.6, 1.2, 2.6, -3.0, 0.0)`
(`product_renderer.py:72`) by visible-character order. `bend_pick`
staging is clamped inboard (`product_renderer.py:753-754`).

### 5.3 Prop-holder logic

There is exactly ONE prop in the product renderer: a hardcoded wallet
rectangle, `_draw_prop` (`product_renderer.py:521-526`, 76×50 px,
fill `(138, 90, 43)`). No prop name, shape, colour, or identity comes
from the package. The holder state machine lives in `plan_shots`
(`product_renderer.py:403,433-440`):

| Transition (in shot order) | New `holder` | Rule |
|---|---|---|
| `bend_pick` action shot | `actor` (the picker) | `holder = actor` (`:433-434`). If `actor` is `None` (no name found in `action_text`), holder becomes `None` — the prop is never picked up. |
| `give` action shot | First character whose name ≠ actor | `holder = next(n for n in char_names if n != actor)` (`:435-437`). Only when `actor is not None`. With >2 characters this picks the FIRST non-actor, not necessarily the intended receiver — there is no receiver field. |
| `take` action shot | `actor` | `holder = actor` (`:438-439`). |
| `put_away` action shot | `None` (hidden) | `holder = None` (`:440-441`). |
| All other shots | Unchanged (carried forward) | Every shot (action AND line) records the CURRENT `holder` as its `prop_holder` (`:462,484`). |

Drawing (`_render_shot`, `product_renderer.py:738,851-882`): the prop
is drawn ONLY when `has_prop` — i.e. the shot's OWN `action_cues`
contain `bend_pick/give/take` (`:738`). This is a subtle trap: a
DIALOGUE shot inherits the scene's full `action_cues` list
(`product_renderer.py:482`), so dialogue in a `bend_pick` scene shows
the prop at the holder's hand; dialogue in a scene WITHOUT those cues
shows NO prop even if `prop_holder` is set (e.g. a later scene where
the character should still be holding the wallet). During `give`, the
prop follows the `give_to` prop dict (midpoint handover); during
`bend_pick` after mid-shot, it snaps to the actor's right hand; in
dialogue shots it sits at the holder's right hand (+10,+14 px).
`_draw_puddle` (`:528-536`) is drawn for `bend_pick` shots only.
`take` in a line shot reads the OTHER character's hand (`:869-872`).

**Adapter consequence:** V1 `PROP` blocks (`name/description/owner/
scenes/interactions`, `studio_script_v1.py:308-317`) cannot be
represented: there is no package prop field, the renderer draws one
fixed wallet, and holder transitions are driven ONLY by the four cues
above. A V1 script with a different prop (umbrella, letter, phone)
will still render a wallet — or nothing, if its actions use no
pick/give/take cue. See §8 gap G3. Do NOT try to smuggle prop data
through `action_text`: only `action_actor` reads it, and only for
actor resolution.

**Actor resolution** (`action_actor`, `product_renderer.py:148-171`):
for each cue, for each verb in `VERB_FOR_CUE`
(`product_renderer.py:136-146`: `run:[chạy]`, `walk/walk_fast:[đi,
bước(, chạy)]`, `board:[lên xe, bước lên, lên]`, `give:[đưa]`,
`bend_pick:[nhặt, cúi]`, `wave:[vẫy, chào]`, `take:[lấy, nhận]`,
`open:[mở]`, `search:[tìm, kiểm tra]`, `put_away:[cất, bỏ]`,
`sit:[ngồi]`, `stand:[đứng]`, `turn_back:[quay]`), find the verb in
`action_text` (lowercased, first occurrence) and return the character
name occurring nearest BEFORE it. Fallbacks: first name mentioned
anywhere in the text; then `None`. Cues with no `VERB_FOR_CUE` entry
(`stop, take_out, smile, look, rain, bus`) skip the verb loop and use
only the fallbacks. **The adapter MUST therefore emit `action_text`
that names the acting character BEFORE the verb** (e.g. `"Lan cất ví
vào túi"`), or actors — and hence prop holders and boarders — resolve
wrongly or to `None`. V1 `actions[]` strings should be joined (in
order) into `action_text` with character names preserved.

**Boarding permanence** (`plan_shots`, `product_renderer.py:503-511`):
once a character boards, every LATER shot gets
`staging_override: {name: BUS_DOOR_X}`; `_render_shot`
(`product_renderer.py:665-668`) stages them at the bus door forever
after. There is no "alight" transition.

### 5.4 Expression handling

- `expression_for(text)` (`product_renderer.py:190-196`): scans the
  shot's `text` against `EMOTION_PATTERNS`
  (`product_renderer.py:118-121`) — word-boundary regexes built from
  `EMOTION_WORDS` (`:103-111`) — first match wins, else `"neutral"`:
  - `vui, hạnh phúc, cười` → `happy`; `buồn, khóc` → `sad`;
    `ngạc nhiên, ủa, ôi` → `surprised`; `lo, sợ, hoảng` → `worried`;
    `tức, giận` → `angry`.
  - Word boundaries matter: `ủa` inside `của` does NOT match
    (comment at `:113-117`). Matching is on the lowercased text.
- The engine offers 8 expressions (`EXPRESSIONS`,
  `animation/character_art.py:177-220`): `neutral, happy, sad,
  surprised, worried, angry, thinking, doubtful`. `thinking` and
  `doubtful` are UNREACHABLE from the product pipeline — no emotion
  word maps to them. Unknown expression strings passed to
  `draw_character_v4` resolve via `_resolve_expression`
  (`character_art.py:420-429`) — but `expression_for` only ever
  returns the 6 mapped values, so this is moot.
- Application (`_render_shot`, `product_renderer.py:828-833`): ONLY
  the shot's `speaker` gets `expression_for(shot text)`; every other
  visible character is `"neutral"`. Action shots have `text == ""`,
  so everyone is neutral during action. Expressions are per-shot
  constants — no interpolation across a shot (the engine's
  `blend_expressions`/`expression_at`, `character_art.py:431-457`,
  are not called by the product renderer).
- `expression_for` ALSO drives shot-type selection in `plan_shots`
  (`:474`): a non-neutral line becomes `close_up` (unless an earlier
  rule fired).
- **V1 expression data has NO consumer.** V1 scene `expressions[]`
  (`{character, expression, line}`, `studio_script_v1.py:367-368`)
  and shot `expression` (`studio_script_v1.py:355`) cannot reach
  `draw_character_v4` through the package: there is no expression
  field on package lines/shots, and `expression_for` derives
  everything from spoken text. If a V1 script declares an expression
  without an emotion word in the spoken text, it will not appear on
  screen. See §8 gap G5. (Whether to extend the package with an
  explicit expression override is a Phase B design decision for the
  engine owner — the adapter alone cannot implement it without a
  renderer change.)

---

## 6. Location handling

### 6.1 Location dict fields

The `scene["location"]` dict (Gemini-only, §1.4) has exactly the four
fields `_merge` writes (`gemini_planner.py:146-163`):

| Field | Type | Allowed values (enforced by `_merge`) | Default when absent/invalid |
|---|---|---|---|
| `location_keyword` | `str` | `great_wall`, `eiffel_tower`, `rainy_street`, `street`, `generic` — anything else and the WHOLE Gemini location entry is discarded (`:153-157` check). | `"street"` (`plan_shots`, `product_renderer.py:462,488`). |
| `setting` | `str` | Free text, truncated to 120 chars by `_merge`. | `scene["setting"]` (`plan_shots:407`), else `""`. |
| `mood` | `str` | `warm` or `cold` only; anything else → `"warm"` (`:160`). | `"warm"` (`plan_shots:464,490`). |
| `time_of_day` | `str` | `day` or `night` only; anything else → `"day"` (`:161-162`). | `"day"` (`plan_shots:465,491`). |

The Gemini prompt (`_prompt`, `gemini_planner.py:78-116`) requests the
same five keywords and the same `warm/cold`, `day/night` enums — the
prompt and the validator agree. Note `"generic"` is accepted by
`_merge` but has NO special handling downstream: it falls into the
generic-street branch of `build_scene` (§6.2), identically to
`"street"` and to any unknown keyword.

V1 locations are far richer (`ScriptLocation`,
`studio_script_v1.py:290-306`: `id, name, period, geography,
architecture, features[], foreground, midground, background,
lighting, weather, palette[], forbidden[]`). NONE of these fields has
a package counterpart except via the lossy reduction to
`{location_keyword, setting, mood, time_of_day}`. In particular there
is no `period/geography/architecture/features/palette` channel to the
renderer. See §8 gap G10.

### 6.2 How a location becomes a rendered scene

`_render_shot` calls `build_scene(location_keyword, setting, mood,
time_of_day)` (`product_renderer.py:265-348`, called at `:672-674`),
which returns `(boxes, sky_top, sky_bottom, rainy)`. The boxes are
`renderer25d.scene.Box3D`s rendered ONCE per shot into a static
background via `render_frame` (`product_renderer.py:695-701`).

Branch logic (`build_scene`):

1. **Rain/night derivation** (`:269-271`): `rainy = (keyword ==
   "rainy_street") or ("mưa" in setting.lower()) or ("rain" in
   setting.lower())`. `night = (time_of_day == "night") or rainy` —
   rain FORCES night colours. Sky/ground palettes: night `(28,42,72)→
   (130,142,165)` / ground `(78,72,66)`; `mood == "cold"` (day only)
   `(90,120,160)→(170,190,210)`; else warm day `(135,180,220)→
   (200,220,240)`. `mood` has NO other effect; `time_of_day` values
   other than `"night"` (e.g. V1's free-text times) all mean day.
2. **`great_wall`** (`:278-281`): landmark boxes via
   `_boxes_from_landmark("great_wall")` (`:255-262`) →
   `landmark_boxes` (`animation/landmarks.py:667`) → 8 wall segments
   + 3 watchtowers + roofs (`great_wall_boxes`, `:46-71`), plus a
   foreground path strip.
3. **`eiffel_tower`** (`:282-288`): landmark boxes via
   `eiffel_tower_boxes` (`landmarks.py:137-161`), plus 2 Paris roof
   boxes and a path strip.
4. **Everything else** (`:289-347`) — including `rainy_street`,
   `street`, `generic`, missing keyword, and ANY unknown string: the
   generic street corner. 3 background buildings + 6 lit windows, 2
   shopfront signs (hardcoded `PHỞ` / `CÀ PHÊ`), lamp post + head,
   bench, sign post + sign (label from `SIGN_LABELS` substring match
   on `setting`: `trạm xe buýt/xe buýt` → `TRẠM XE BUÝT`, `quán cà
   phê/cà phê` → `CÀ PHÊ`, `phở` → `PHỞ`, `bánh mì` → `BÁNH MÌ`,
   `product_renderer.py:123-128,300-304`), awning slab, kerb, crate,
   path, railing. NOTE: the v9 `rainy_street_night` scene package
   (below) is NOT called here — `build_scene` inlines an older (v7)
   layout with the flat awning slab the v9 package removed. This
   duplication is a known engine wart (TEST C diagnosis); Phase B
   must not depend on which layout renders.

Post-`build_scene` dressing in `_render_shot`:

- **Bus** (`:675-694` + `_draw_bus_details`, `:564-638`): added iff
  `"bus"` or `"board"` appears in `scene_cues + action_cues` — a CUE
  trigger, not a location trigger. A `rainy_street` scene without a
  bus/board cue has no bus; a `street` scene with a `board` cue gets
  one. Bus body/wheels/door/lights are fixed world coordinates
  (`BUS_BODY_CENTER/SIZE`, `BUS_WHEEL_X`, `BUS_DOOR_X`,
  `product_renderer.py:130-134`).
- **Rain overlay** (`_draw_rain`, `:538-547`): drawn per frame iff
  `rainy` from `build_scene`. **Lamp glow** (`_lamp_glow`, `:549-562`)
  baked into the background iff `rainy`.
- The 2D landmark detail functions (`draw_great_wall_2d`,
  `draw_eiffel_tower_2d`, `draw_vietnamese_street_features`,
  `landmarks.py:73,162,506`) are NEVER called by the product
  renderer — only the 3D boxes are used. Likewise
  `environment_art.draw_layered_background` is never called by the
  product renderer.

### 6.3 Scene packages and landmarks registries (engine level)

- `LANDMARKS` (`animation/landmarks.py:632-665`): exactly 3 entries —
  `great_wall`, `eiffel_tower`, `rainy_street` (boxes `None`, 2D
  features only). `landmark_boxes(name)` (`:667-676`) RAISES
  `KeyError` for unknown names — but the product renderer only calls
  it with the two known names via `_boxes_from_landmark`, so the
  raise is unreachable from the pipeline. `landmark_features(name)`
  (`:678-679`) is unused by the product flow.
- `SCENE_PACKAGES` (`animation/scene_packages.py:118-120`): exactly 1
  entry — `rainy_street_night` (`:31-115`, 16 boxes + optional bus).
  `build_scene(package, camera, characters)` (`:123-129`) raises
  `KeyError` for unknown packages; `register_scene_package` (`:132-136`)
  allows runtime registration. **The product renderer NEVER imports
  or calls this module** (grep: no reference from
  `product_renderer.py`, `product_flow.py`, or `server.py`). It is
  used by audit/camera tests. The similarly-named
  `product_renderer.build_scene` (§6.2) is a DIFFERENT function.
  Phase B must not confuse them: registering a V1 scene package
  would have zero effect on rendered video until the product
  renderer is changed to consume it (an engine-owner decision).

### 6.4 Unknown location keywords

**Silent generic-street fallback.** Any `location_keyword` other than
`great_wall`/`eiffel_tower` — including typos, V1 location ids, and
new Gemini-invented keywords (which `_merge` would have discarded
anyway) — renders the generic street corner with sky colours derived
from `setting`/`mood`/`time_of_day` as in §6.2 step 1. No error, no
warning, no log line. The ONLY observable differences an unknown
location can produce are: rain (via `mưa`/`rain` in `setting`, or the
`rain` cue's rain-bed side effect in stage 8), night-vs-day sky, cold
vs warm sky, and the sign label. A V1 script whose location is e.g. a
1914 Munich beer hall will render as a modern Vietnamese street
corner with PHỞ/CÀ PHÊ signs unless the engine gains a location
system — the adapter cannot fix this by emitting a clever keyword.
This is the core of the V1 LOCATION-system gap (§8 gap G10) and must
be stated plainly in the Phase B report: the "never substitute
locations" directive cannot be satisfied by the adapter alone with
the current renderer.

---

## 7. Audio cue handling: SFX, ambience, music, buses

### 7.1 What the product flow actually does (stage 8)

`run_product_job` stage 8 (`product_flow.py:533-590`):

1. `rainy` = any scene has `location.location_keyword ==
   "rainy_street"` OR any scene's `action_cues` contains `"rain"`
   (`:534-537`). Note: `setting` text mentioning rain does NOT set
   this flag (unlike the renderer's `build_scene`, §6.2) — a rainy
   setting with no keyword/cue gets rain VISUALS but no rain BED.
2. Line start/end times are assigned by walking the shot list: action
   shots advance the clock; line shots take `[clock, clock+voice]`
   (`:541-549`). `total_sec = Σ shot durations + 0.5` (`:550`).
3. `scene_start[scene_number]` = clock at the scene's first shot
   (`:555-559`).
4. `visual_events` = one `{event: cue, at_seconds: scene_start,
   scene: number}` per action cue per scene (`:560-565`). This is the
   ONLY input to the audio planner. `package["audio_events"]`,
   `package["gemini_sfx"]`, `scene["audio_text"]`, and
   `scene["action_text"]` are NOT inputs (action text contributed
   only indirectly, at parse time, via cue extraction).
5. `events = plan_audio_events(visual_events, script_text=script_text)`
   (`audio_events.py:133`, called at `:567`) — NO `meme_catalog`, NO
   `dialogue_windows` passed.
6. `deduped = dedupe_audio_events(events.events)` (`product_flow.py:350-363`):
   dedupe by `(event_type, round(at_seconds, 1))`.
7. `_mix_audio(job_dir, timeline_entries, total_sec, rainy)`
   (`product_flow.py:178-237`): mixes ONLY the voice WAVs at their
   timeline offsets (via `adelay` + `amix`) plus, when `rainy`, ONE
   synthesised pink-noise rain bed (`anoisesrc`, lowpass 800 Hz,
   volume 0.10, whole duration). Pads to `total_sec` and fades out
   the last 0.5 s. Returns RMS measurements; the voice-minus-rain gap
   is recorded but NOT enforced (no failure if the bed is too loud).
8. `audio_plan.json` records `{events: plan.to_dict(), justification,
   blocked, mix, rainy}` (`:573-584`). The `events` plan is
   DOCUMENTATION — no SFX audio file is ever synthesised, resolved,
   or mixed from it.

### 7.2 `plan_audio_events` and the empty-plan result

`plan_audio_events` (`audio_events.py:133-177`) maps each visual event
through `EVENT_SFX_MAP` (`audio_events.py:35-43`):

| Visual event | SFX | Category | Gain (dB) |
|---|---|---|---|
| `foot_contact` | `FOOTSTEP` | `foley` | −18.0 |
| `door_contact` | `DOOR_KNOCK` | `foley` | −12.0 |
| `door_rotation` | `DOOR_OPEN` | `foley` | −12.0 |
| `paper_movement` | `PAPER_RUSTLE` | `foley` | −14.0 |
| `object_impact` | `IMPACT` | `foley` | −10.0 |
| `rain_start` | `RAIN_AMBIENCE` | `ambience` | −20.0 |
| `crowd murmur` (sic, with a space) | `CROWD_AMBIENCE` | `ambience` | −22.0 |
| `character_reaction` | `CONTEXTUAL_MEME` | `memes` | −12.0 (via `resolve_meme`, see below) |

Unknown events are appended to `blocked_memes` with reason
`"unknown visual event — no SFX invented"` and produce NO event
(`audio_events.py:151-157`). `character_reaction` goes through
`resolve_meme` (`audio_events.py:102-126`): refused when the script
is a serious scene (`is_serious_scene`, `:97-100`, `SERIOUS_KEYWORDS`
`:46-50`), when dialogue is active at that time, or when no meme
catalog is supplied — and the product flow supplies NO catalog, so it
is ALWAYS refused there and lands in `blocked_memes`.

**Derived fact (verify by set intersection, no run needed):**
`SUPPORTED_CUES` (§5.1, the only cue strings that can reach stage 8 —
stage 5 rejects all others) and the `EVENT_SFX_MAP` keys are
DISJOINT sets. `rain` ≠ `rain_start`; `walk` ≠ `foot_contact`; there
is no overlap at all. Therefore **in the product flow,
`plan_audio_events` ALWAYS returns zero events and puts every cue in
`blocked_memes`**. The SFX "plan" in every product `audio_plan.json`
is empty by construction. The `EVENT_CUES` vocabulary in
`pipeline.py:49-57` (`foot_contact`, `door_contact`, …) DOES match
`EVENT_SFX_MAP` — but that vocabulary only flows through the LEGACY
`pipeline.py:178` / `orchestrator.py:385` calls, never through the
product flow. This vocabulary mismatch is arguably the largest latent
defect in the audio path; Phase B should report it, not silently
"fix" it by emitting `EVENT_CUES` names as `action_cues` (stage 5
would reject them).

### 7.3 Buses, stems, ducking, music — declared but not implemented in the product flow

- `STEMS` (`audio_events.py:54-58`): `dialogue.wav, narration.wav,
  foley.wav, ambience.wav, music.wav, memes.wav, master_mix.wav`.
  `DUCKING_DB = -14.0` (`:59`). These appear ONLY in
  `AudioEventPlan.to_dict()` (`:88-95`). The product flow exports NO
  stem files: `_mix_audio` writes a single `mix.wav`
  (`audio/mix.wav`) plus the per-line voice WAVs. There is no
  dialogue/narration split (both are "voice" in one `amix`), no
  foley/music/meme stem, and no ducking (the rain bed is at a fixed
  volume, not ducked under speech — the "restraint" measurement is
  informational only).
- **Music:** no music file, synthesis, selection, or mixing exists
  anywhere in the product flow. The stage is named `sfx_music`
  (`product_flow.py:78`) but only SFX planning + the rain bed happen.
  Gemini's prompt does not request music; `_merge` has no music
  field; `plan_audio_events` has no music concept. A V1 `BGM` cue has
  nowhere to go (§8 gap G6).
- **Three incompatible bus vocabularies** exist in the tree — do not
  conflate them:
  1. `audio_events.STEMS` (7 filenames, above) — product/legacy audio.
  2. V1 `AUDIO_BUSES = (narration, dialogue, ambience, foley, sfx,
     bgm)` (`studio_script_v1.py:101`) + `GlobalAudio` gains
     (`studio_script_v1.py:394-404`: narration 0.0, dialogue 0.0,
     ambience −18.0, foley −12.0, sfx −6.0, bgm −18.0, bgm ducking
     −6.0, master limit −1.0). Parser data only; no mixer consumes it.
  3. Affiliate `AUDIO_BUSES = (voice, original, music, sfx)`
     (`affiliate/schema.py:88`) — different module, out of scope.

### 7.4 SFX NONE semantics

**There are NO `NONE` semantics in the product pipeline.** The strings
`sfx_none` / `ambience_none` / `bgm_none` / `meme_none` occur ONLY in
`studio_script_v1.py` (flags on `StudioScriptScene`, `:383-386`, set
by the parser at `:847,:870,:893,:916`) and its tests. The V1 parser
validates them: a scene declaring e.g. `SFX: NONE` AND carrying an
`SFX` cue is a validation error
(`studio_script_v1.py:1895-1905`). Nothing downstream reads the
flags: the product flow has no "suppress SFX for this scene" input,
because (per §7.2) it emits no SFX anyway, and the rain bed is driven
by location/cues, not by audio flags. The adapter CANNOT honour
`SFX: NONE` / `AMBIENCE: NONE` by emitting a package field — no such
field exists. Honouring them requires either (a) dropping the scene's
cues from stage-8 derivation (a `product_flow` change), or (b)
suppressing the rain bed for flagged scenes (a `_mix_audio` change —
currently the bed is all-or-nothing for the whole video, not
per-scene). Both are engine changes for Phase B design, not adapter
mappings. At minimum the adapter must PRESERVE the flags somewhere
lossless (e.g. a clearly-marked extra package key the current
pipeline ignores, or the Phase B report) so the information is not
silently dropped. See §8 gap G6.

---

## 8. Hook point for the "V1 parse output → package" adapter

### 8.1 The hook: `resolve_plan` in `gemini_planner.py:213`

There is exactly ONE choke point through which every script becomes a
package in the product flow:

```
server.py analyze  ─┐
server.py preflight ─┼─→ resolve_plan(script_text) ─→ (package, label, detail)
product_flow stage 2 ┘         (gemini_planner.py:213)
```

`resolve_plan` is called at `server.py:375` (analyze),
`server.py:413` (preflight fallback), and `product_flow.py:399`
(stage 2, inside `run_product_job`). No other production caller
produces packages for rendering. (`deterministic_planner` and
`_base_from_segmented` are internal to `resolve_plan`;
`orchestrator.py`'s injected `planner` is a separate, unused-by-server
injection point — see §8.4.)

**Recommended integration (minimal, backward-compatible):**

1. At the TOP of `resolve_plan` (`gemini_planner.py:213`), BEFORE the
   existing `is_structured_vi_script` classification (`:225`), add:
   ```python
   from .studio_script_v1 import detect_format  # or top-of-module import
   if detect_format(script_text) == "studio_v1":
       return v1_adapter_plan(script_text, api_key=api_key)
   ```
   `detect_format` (`studio_script_v1.py:630-654`) returns
   `"studio_v1"` iff the text has a `# STUDIO SCRIPT V1` marker line,
   OR a `PROJECT:` header together with a `SCENE <n>:` header;
   otherwise `"freeform"`. It cannot misfire on structured `CẢNH`
   scripts (different header vocabulary) — but note a free-form
   script that happens to contain `PROJECT:` + `SCENE 1:` lines WOULD
   route to V1; that is the detector's documented contract, and the
   V1 parser's own validation errors then surface (see contract
   below).
2. The adapter itself should live in a NEW module (e.g.
   `ai_clip_studio/v1_adapter.py` — new file, no existing file
   modified except the ~5-line routing addition in `gemini_planner.py`
   plus imports). It receives the RAW script text (and, optionally,
   the `api_key` passthrough) and MUST return the SAME 3-tuple
   `(package, planner_label, planner_detail)` as `resolve_plan`:
   - `package`: a dict satisfying §1 EXACTLY (all required keys, all
     value constraints). See the field-mapping table in §8.2.
   - `planner_label`: a NEW distinct label is REQUIRED — do not reuse
     `"gemini"` or `"fallback"`. Suggested: `"v1"` (or
     `"studio_script_v1"`). The label is displayed in the UI, stored
     in `job.planner` / `analysis.planner`, and written to
     `manifest.json`; reusing `"fallback"` would mislabel a
     structured parse as the local planner, and reusing `"gemini"`
     would claim a Gemini call that may not have happened. If the
     adapter ALSO calls Gemini for trait enrichment (the
     Gemini-as-sketcher role), the label/detail must say so honestly
     (e.g. label `"v1"`, detail `"STUDIO SCRIPT V1 parse + Gemini
     trait enrichment (model …)"` vs `"STUDIO SCRIPT V1 parse,
     deterministic traits (no Gemini key)"`). The existing
     `PLANNER_GEMINI`/`PLANNER_FALLBACK` constants
     (`gemini_planner.py:42-43`) are the pattern to follow; add a
     `PLANNER_V1` constant.
   - `planner_detail`: human-readable string, same role as today.
3. Inside the adapter: `StudioScriptV1Parser().parse(script_text)`
   (`studio_script_v1.py:657-665`). `parse()` never raises on invalid
   content unless `strict=True` — it returns a document with
   `validation_errors`. The adapter MUST decide, and document, the
   invalid-document policy. Recommended: if
   `document.validation_errors` is non-empty, RAISE (so analyze
   returns HTTP 500 and the job FAILS loudly, matching the pipeline's
   fail-loud philosophy) with the first error's line/code/message.
   Silently adapting an invalid document would violate the V1
   directive's validation requirements. Warnings
   (`document.warnings`) and `unsupported_fields` should be appended
   to `planner_detail` (truncated) so they are visible in the job
   record.
4. The adapter MUST be deterministic and side-effect-free: it is
   invoked at least twice per production (analyze + draft, §3.4 step
   3) and the two packages must agree. No randomness, no timestamps
   in the package, no file writes. (Gemini enrichment, if used, is
   the exception — same caveat as the existing Gemini path — and
   should be cached or avoided for the storyboard/draft pair if
   determinism is required. This is an open decision, gap G11.)

### 8.2 Adapter contract: V1 document → package field mapping

V1 document shape (from `studio_script_v1.py:274-460` dataclasses;
`to_dict()` at `:494-527`). "→" = adapter mapping. "LOSSY" / "NO
CHANNEL" = information the package cannot carry (see gaps).

| V1 source | Package target | Mapping rule |
|---|---|---|
| `doc.characters[]: ScriptCharacter` | `characters[]` | `name` → `name` verbatim. `appearance` + `traits[]` (joined) → `description`. `voice`/`voice_style` → `voice_hint`: map to `"giọng nam"` / `"giọng nữ"`-controlled vocabulary ONLY (see §4.2/G4); `AUTO`/unknown → `""`. `costume` → `costume` ONLY if it normalises to `dress`/`uniform`, else drop (renderer ignores others, §1.3) — but preserve the raw value in `description` so it is not lost silently. `head_ratio` → NO CHANNEL (engine-locked 0.34; parser already validated 0.33–0.35). `role`, `identity_id`, `costume_changes[]` → NO CHANNEL; fold `role` into `description` if desired. `jacket_color`/`template`/etc: NOT in V1 — derive `template` from `appearance`/`traits` keywords via the SAME inference `map_character` would do, OR leave absent and let `map_character` default to `male` (document the choice!); derive `jacket_color` via the existing `_jacket_color` colour-word map (`planner_fallback.py:47`) applied to `appearance` for consistency, else `"#3a4a5f"`. Emit `height_px: 540` for shape parity (ignored downstream). Gemini-as-sketcher enrichment (if implemented) fills `template/body_variant/costume/hair_style/hat/moustache_style/glasses/jacket_color` exactly as `_merge` does (§1.3) — reuse `_merge`'s allow-lists, do not invent new ones. |
| Speakers in `spoken_lines` with no `CHARACTER` block | `characters[]` (appended) | Mirror `deterministic_planner` (`planner_fallback.py:71-76`): append `{name, description: "", voice_hint: "", jacket_color: "#3a4a5f", height_px: 540}` for every non-narrator speaker. Otherwise the speaker gets the default voice AND is invisible to `first_scene` visibility logic in the intended way (they are not in `char_names`, so `visible` never includes them — a speaking character with no entry is never drawn; this matches current fallback behaviour and must be preserved, not "fixed" by the adapter inventing entries with wrong traits — but DO append the entry, as the fallback does, so the character at least renders generically). |
| `doc.scenes[]: StudioScriptScene` | `scenes[]` | `number` → `number`. `title` → `title`. `location_ref` (resolved via `doc.get_location`) or `location_text` → `setting` + `location` dict (see location row). `actions[]` (joined with spaces, in order, names preserved) → `action_text`. `actions[]` → `action_cues` via `extract_action_cues` (`vi_script_parser.py:99`) on the joined text; REJECT (raise) any cue outside `SUPPORTED_CUES` — `extract_action_cues` can only emit the 20, so this is a safety assert, not a filter. `spoken_lines[]` → `lines[]` (see line row). `audio_cues[]` → NO CHANNEL in the current package (§7/G6) — preserve via gap-G6 decision. `shots[]` → see shot row. `visual`, `camera`, `camera_movement`, `transition`, `voice_note`, `meme_note`, `expressions[]`, `vfx_cues[]`, `duration/duration_seconds` → NO CHANNEL (see gaps). `sfx_none/ambience_none/bgm_none/meme_none` → NO CHANNEL (§7.4/G6). `time_of_day`/`mood` (free text in V1) → `location.time_of_day`/`mood` ONLY after normalising to the enums (`night` iff the V1 value indicates night, else `day`; `cold` iff indicated, else `warm`) — unnormalised values are silently coerced to `day`/`warm` by `_merge`'s rules, which the adapter should replicate explicitly. |
| `doc.locations[]: ScriptLocation` + scene `location_ref` | `scene["location"]` + `locations[]` | `location_keyword`: NO V1 FIELD EXISTS. The adapter must CHOOSE: (a) map `id`/`name` to one of the 5 accepted keywords ONLY on an exact, documented match (`great_wall`/`eiffel_tower`/`rainy_street` — e.g. id contains `eiffel` → `eiffel_tower`); (b) otherwise emit `"generic"` (or omit `location` and let the renderer default to `street` — same rendering, §6.2). NEVER guess a landmark from `features[]` text — that IS location substitution, forbidden by the directive. `setting` ← `name` + `geography`/`architecture` summary (short; the renderer only substring-matches `mưa`/`rain` and sign labels in it). `mood`/`time_of_day` ← scene values (above). `period/geography/architecture/features/foreground/midground/background/lighting/weather/palette/forbidden` → NO CHANNEL (G10). Top-level `locations[]` ← one `setting` string per scene, in scene order (parity with base producers). |
| `scene.spoken_lines[]: ScriptSpokenLine` | `scene["lines[]"]` | `speaker`: `"Narrator"` → `"narrator"` (MANDATORY, §4.3 trap 1); all other speakers verbatim (must match a `characters[].name` exactly). `kind` → `kind` verbatim (`narration`/`dialogue` — V1 already normalises; assert it). `text` → `text` verbatim, NEVER rewritten (V1 Rule 2). `line_id`, `voice_note`, `shot_id`, `scene_number`, `line` → NO CHANNEL; `line_id` ordering must be preserved by list order (global line numbering in `plan_shots` is positional, §2). |
| `scene.shots[]: StudioScriptShot` | `shots[]` + `gemini_shots` | TWO targets, do not confuse (§1.5): (1) Package `shots[]`: emit one entry per V1 shot AND/OR per line in the planner shape `{shot_id, scene, kind, speaker, text, action_cues, estimated_sec}` so the `package["shots"]` hard-indexes (§1.2) succeed and preflight passes. `estimated_sec`: V1 durations are `AUTO`/audio-driven — emit `4.0` (the base producers' convention) and document that it is a placeholder the renderer ignores. (2) Shot TYPE honours: emit `gemini_shots: [{scene, line_index (GLOBAL), shot_type, purpose}]` for V1 shots that carry a spoken line, so `plan_shots` honours the declared type — BUT only the 6 types in the renderer's `SHOT_SCALE` survive (§2); `extreme_close_up`, `over_the_shoulder`, `shot_reverse_shot` fall back to rules. `camera`, `camera_movement`, `subject`, `duration`, `action`, `expression`, `vfx[]`, `voice_note` → NO CHANNEL (G5/G11). A V1 shot with no spoken line has no `line_index` and cannot be represented in `gemini_shots` — its type is lost. |
| `doc.props[]: ScriptProp` | — | NO CHANNEL (§5.3/G3). Do not emit a fake prop field; document the loss. Holder transitions remain cue-driven. |
| `doc.global_audio: GlobalAudio` | — | NO CHANNEL (§7.3/G6). Gains/buses/ducks have no mixer. |
| `doc.qa / doc.output / doc.end_card / doc.constraints / doc.meta` | — | NO CHANNEL. Output is hardcoded (1920×1080/24fps/`vi-VN`) in `product_flow`/`preflight`; QA thresholds are hardcoded in `qa_gates`; there is no end-card stage. A V1 `output` requesting anything else must either raise or be documented as ignored — the adapter must NOT silently claim compliance. |
| `hook` / `twist` | `hook`, `twist` | V1 has no hook/twist fields. Mirror `_ensure_hook_twist`: first spoken line's text → `hook`, last spoken line's text → `twist` (≤200 chars). Do not invent them. |
| `doc.snapshot_hash` | — | NO package field. The job hash is computed independently from the raw script text (§3.6). The adapter must NOT overwrite `job.script_hash`. (V1 `snapshot_hash` = raw-text SHA-256 = `qa_gates.script_hash`, so the values coincide when computed over identical text — but the adapter never sees the job record.) |

### 8.3 What must NOT change (backward compatibility)

1. **Free-form path untouched.** `is_structured_vi_script` →
   `deterministic_planner` / `_base_from_segmented` → Gemini
   `_merge` behaviour, labels, and package shapes must be
   byte-identical for every non-V1 script. The V1 branch must be
   strictly additive (early return in `resolve_plan` only).
2. **`resolve_plan` signature and 3-tuple contract.** `(package,
   planner_label, planner_detail)`. All three server/product-flow
   call sites unpack exactly three values.
3. **Package shape for existing consumers.** The adapter's package
   must satisfy every hard index in §1. Adding NEW top-level keys is
   safe (no consumer iterates unknown keys) BUT any new key the
   adapter adds for loss-preservation (e.g. `v1_none_flags`,
   `v1_locations`) must be documented as advisory-only and must not
   be read by current code — otherwise a future reader will assume it
   is honoured. Prefer keeping the package to the §1 shape and
   putting unrepresentable V1 data in the Phase B report + a
   separate artefact file, rather than inventing shadow fields the
   pipeline ignores.
4. **Planner labels `"gemini"` / `"fallback"` keep their exact
   meanings.** `"gemini"` = a real Gemini call produced (part of) the
   plan; `"fallback"` = deterministic local planner. The V1 label
   must be a third, distinct value (§8.1).
5. **Hash behaviour.** Do not change either hash function, do not add
   hash checks, do not compare V1 `snapshot_hash` against job hashes
   inside the adapter. Hash hardening is out of scope (§3.6).
6. **No changes to `server.py` routing, `product_flow.py` stages,
   `product_renderer.py`, `timeline.py`, `tts_cli_provider.py`,
   `qa_gates.py`, or any `animation/*` engine file** as part of the
   adapter integration. If a V1 feature needs one of those files
   changed (most gaps below do), that is a separate, engine-owned
   change with its own tests — the adapter must degrade honestly
   (documented loss) rather than smuggle behaviour through
   unintended channels (e.g. stuffing data into `action_text` beyond
   actor resolution, or inventing cue strings).
7. **No new dependencies.** The V1 parser is stdlib-only; the adapter
   must stay stdlib-only (the product server runs with stdlib +
   PIL/ffmpeg only).
8. **Deterministic planner / Gemini prompt untouched.** Do not extend
   `ACTION_VERBS`, `SUPPORTED_CUES`, `MOVEMENT_CUES`,
   `EVENT_SFX_MAP`, `SHOT_SCALE`, `LANDMARKS`, or `SCENE_PACKAGES`
   from the adapter. Vocabulary extensions are engine decisions with
   renderer/test consequences.

### 8.4 Rejected alternative hook points

- **`deterministic_planner` (`planner_fallback.py:55`)**: structured-
  scripts-only, returns a bare package (no label/detail), and is
  bypassed for free-form scripts. Routing V1 here would tangle the
  fallback planner's contract and still need `resolve_plan`
  changes for labelling. Worse choke point, no benefit.
- **`_base_from_segmented` (`gemini_planner.py:266`)**: free-form-only
  base builder; same objections, plus its `action_cues` can contain
  non-`SUPPORTED_CUES` event names (gap G8).
- **`segment_script` (`pipeline.py:76`)**: returns
  `SegmentedScript` (lines/visual_events/characters/sentences), not a
  package; the product flow never calls it directly (only via
  `resolve_plan`'s parsed-lines computation and the legacy path).
  Adapting here would lose scenes, locations, and shots.
- **Orchestrator injected `planner`** (`orchestrator.py:159`,
  `planner(script_text) -> dict`): the orchestrator is unused by the
  server (§3 preamble); wiring V1 there would produce no videos.
  (If Phase B later revives the orchestrator, the SAME adapter
  function can be injected — its return type should therefore be the
  package dict, with labelling handled by a thin wrapper. Design the
  adapter as `v1_to_package(doc_or_text) -> dict` + a
  `resolve_plan`-shaped wrapper, so both call sites can share it.)
- **`upstream.parse_studio_script_v1` (`upstream.py:59`)**: the OLD
  upstream parser, different shape (upstream `to_dict()`), read-only
  reference code. The new `studio_script_v1.py` supersedes it for
  Phase B. Do not route through upstream.
- **Server-level routing** (detecting V1 in `Handler.do_POST` and
  calling a different planner): rejected because the draft path
  re-plans inside `run_product_job` (§3.4), bypassing any
  server-level branch. Routing MUST live in `resolve_plan` (or
  deeper) to cover analyze, preflight, AND draft with one rule.

### 8.5 Ambiguities and gaps (numbered for the Phase B report)

- **G1 — Narrator spelling (BLOCKER if missed).** V1 `"Narrator"` vs
  pipeline `"narrator"` (§4.3). Adapter must normalise. Also: V1
  narrator aliases (`người kể chuyện`, etc.) are already normalised
  to `"Narrator"` by the parser — the adapter sees one spelling.
- **G2 — Package `shots[]` is required but semantically vestigial.**
  `run_product_job` and preflight hard-index it, but the renderer
  rebuilds shots. The adapter must emit plausible planner-shaped
  shots (§8.2) even though their `estimated_sec` values are ignored.
  Open: should V1 `SHOT` blocks map 1:1 to package shots, or should
  the adapter emit the fallback convention (1 action shot + 1 per
  line)? Either satisfies the hard indexes; the storyboard GET zip
  (§1.5) behaves differently. Recommend: mirror the fallback
  convention for predictability, and put V1 shot TYPES in
  `gemini_shots`.
- **G3 — Props have no channel.** Single hardcoded wallet + cue-driven
  holder machine (§5.3). V1 props, owners, and interactions are
  unrepresentable. Engine work required for any real prop system.
- **G4 — Voice has no ID channel.** Only `voice_hint` keyword
  vocabulary (§4). V1 `VOICE` values (e.g. specific VieNeu voice
  names) cannot be honoured; `voice_style` free text must not be
  passed through raw (substring trap, §4.3). Needs a TTS-stage
  decision if literal voice selection is required.
- **G5 — Actions/expressions beyond the 20 cues + 6 emotion words
  are invisible.** V1 free-text actions without an `ACTION_VERBS`
  regex, V1 `expressions[]`, shot `expression`, and `thinking`/
  `doubtful` expressions have no rendering path (§5.1/§5.4).
  `sit/stand/take/search/turn_back` DO produce shots but render as
  idle (§5.2) — the adapter must not promise otherwise.
- **G6 — Audio cues and NONE flags have no channel.** `gemini_sfx`
  is dead data; `package["audio_events"]` is unread; SFX vocabulary
  mismatch makes the stage-8 plan always empty (§7.2); no music, no
  stems, no per-scene audio control (§7.3/§7.4). V1 `SFX/AMBIENCE/
  BGM/MEME` cues and `*_none` flags need an audio-engine design
  decision before the adapter can honour any of them. Minimum:
  preserve them losslessly outside the package.
- **G7 — `head_ratio` / `cane` / `gait` / `skin` have no channel.**
  Engine-locked. V1 per-character `head_ratio` is validated but
  unrenderable (§1.3). No adapter action possible; document.
- **G8 — `_base_from_segmented` can emit illegal cues.** It copies
  `segment_script` visual-event names (including `foot_contact`,
  `door_contact`, …) into `action_cues` (`gemini_planner.py:291`),
  which stage 5 would reject. This affects free-form scripts with
  those verbs today, independent of V1. The adapter must NOT copy
  this pattern — only `extract_action_cues` output (or a validated
  subset) may go into `action_cues`.
- **G9 — Two hash functions.** `compute_script_hash` (strip+NFC) vs
  `qa_gates.script_hash` (raw) can disagree (§3.6); the chain is
  unenforced in the product flow. The adapter must not add a third
  variant. If Phase B compares V1 `snapshot_hash` to anything, it
  must specify which function and which exact text (raw pasted text
  vs stripped).
- **G10 — Locations cannot be distinctive.** Unknown keywords →
  generic street; V1 location richness (period, architecture,
  features, FG/MG/BG, palette, forbidden) has no channel; the v9
  scene package is unused by the product renderer (§6). The
  directive's "never substitute locations" + "distinctive traits"
  requirements need the V1 LOCATION system as ENGINE work (new scene
  builders / data-driven `build_scene`), not adapter mapping. The
  adapter's honest maximum is: exact landmark matches only, else
  `generic` + faithful `setting` text.
- **G11 — Shot types, camera movement, durations.** V1's 9 shot types
  vs the renderer's 6 honoured types (§2); `camera_movement`
  (`STATIC` default), shot/scene `duration` (`AUTO`), `transition`,
  and `camera` strings have no consumers. `plan_shots` derives all
  timing from TTS + action leads; V1 durations must be ignored (the
  directive requires audio-driven timing, which the pipeline already
  does — this gap is benign if documented). Camera movement would
  need `CameraPlanner`/`ShotDirector` integration (the engine HAS a
  9-type planner + `ShotDirector.direct`, `camera_planner.py:411,932`
  — but the product renderer does not call `plan()` or `direct()`;
  it uses only `safe_frame`/`apply_camera`).
- **G12 — Determinism across analyze/draft.** Two independent
  `resolve_plan` calls must agree (§3.4). Pure V1 parsing is
  deterministic; any Gemini trait enrichment reintroduces the
  existing non-determinism. Decide: enrich once and cache by script
  hash, enrich only in one of the two calls (divergence!), or defer
  enrichment until the engine consumes trait data. Recommend
  deferring enrichment until §8.2's trait fields have verified
  consumers — otherwise the adapter pays Gemini latency/cost for
  fields that mostly render identically.
- **G13 — `title` / `audio_text` / `animation_reqs` are write-only.**
  The adapter should still emit them (parity + debuggability), but
  must not rely on them for behaviour. Note the `animation_reqs`
  type inconsistency (`str` vs `[]`, §1.4) — emit `""` (structured
  convention).
- **G14 — Character-name collisions with the locked registry.**
  Names lowercasing to `minh/lan/lustig/officer` ignore ALL package
  appearance fields (§1.3). A V1 character named "Lan" with
  distinctive traits will render as registry Lan. This needs an
  engine-owner decision (registry precedence vs package precedence)
  before trait fidelity can be promised.

---

## Appendix A — Function index (all line numbers in `R`)

| Function | File:line | Role |
|---|---|---|
| `resolve_plan` | `gemini_planner.py:213` | **Hook point.** Script → (package, label, detail). |
| `detect_format` | `studio_script_v1.py:630` | V1 vs freeform detector. |
| `StudioScriptV1Parser.parse` | `studio_script_v1.py:665` | V1 parse (never raises unless `strict=True`). |
| `is_structured_vi_script` / `parse_vi_script` | `vi_script_parser.py:115` / `:122` | Structured `CẢNH` detection + parse. |
| `extract_action_cues` | `vi_script_parser.py:99` | Verb → cue extraction. |
| `segment_script` | `pipeline.py:76` | Generic segmentation (legacy + parsed-lines source). |
| `deterministic_planner` | `planner_fallback.py:55` | Structured → base package. |
| `_base_from_segmented` | `gemini_planner.py:266` | Free-form → base package. |
| `_merge` / `_prompt` / `_ensure_hook_twist` / `_gemini_generate` | `gemini_planner.py:118` / `:78` / `:200` / `:49` | Gemini enrichment. |
| `run_product_job` / `approve_master` | `product_flow.py:365` / `:803` | 15-stage pipeline / master gate. |
| `plan_shots` | `product_renderer.py:364` | Package + durations → shot list. |
| `map_character` / `action_actor` / `expression_for` / `build_scene` | `product_renderer.py:198` / `:148` / `:190` / `:265` | Character / actor / expression / location mapping. |
| `_render_shot` / `render_product_video` / `render_storyboard_stills` | `product_renderer.py:640` / `:1064` / `:1045` | Frame rendering. |
| `tts_cli_provider` / `voice_for` | `tts_cli_provider.py:42` / `:31` | TTS synthesis + voice map. |
| `resolve_voice` / `check_production_language` / `english_score` | `language_gate.py:97` / `:71` / `:48` | Voice map (preflight) + language gate. |
| `build_timeline` / `TimelineLine` / `measure_wav_duration` | `timeline.py:121` / `:74` / `:38` | Audio-driven timeline. |
| `plan_audio_events` / `resolve_meme` / `is_serious_scene` | `audio_events.py:133` / `:102` / `:97` | SFX planning. |
| `split_subtitle` / `phrase_windows` / `draw_phrase` | `subtitles.py:87` / `:135` / `:179` | Fixed-64px subtitles. |
| `run_preflight` | `preflight.py:53` | Preflight checks. |
| `ProductionRequest` / `compute_script_hash` | `production_request.py:51` / `:42` | Immutable request + hash chain (unenforced in product flow). |
| `TechnicalGate.run` / `CreativeGate.evaluate` / `CharacterArtGate.evaluate` / `combine` / `probe_video` / `script_hash` | `qa_gates.py:464` / `:839` / `:962` / `:1046` / `:359` / `:1382` | QA gates. |
| `Handler.do_GET` / `Handler.do_POST` / `_render_storyboard_bg` / `_run_product_job` / `main` | `server.py:306` / `:365` / `:215` / `:193` / `:573` | HTTP API. |
| `CameraPlanner.plan` / `.safe_frame` / `.apply_camera` / `ShotDirector.direct` | `camera_planner.py:415` / `:529` / `:440` / `:943` | Camera (only `safe_frame`/`apply_camera` used by product renderer). |
| `landmark_boxes` | `animation/landmarks.py:667` | Landmark 3D boxes. |
| `rainy_street_night` / `build_scene` (scene pkg) / `register_scene_package` | `animation/scene_packages.py:31` / `:123` / `:132` | Scene packages (unused by product renderer). |
| `compile_actions` / `PRIMITIVES` | `animation/primitives.py:1311` / `:1301` | Action compiler (unused by product renderer). |
| `make_character` / `make_character_instance` / `make_character_from_data` / `draw_character_v4` | `animation/character_art.py:305` / `:336` / `:347` / `:791` | Character engine. |

## Appendix B — Evidence notes

- Package shape verified three ways: (1) reading both base producers
  + `_merge`; (2) reading every hard index of package keys in
  `product_flow.py`, `server.py`, `product_renderer.py`; (3) one
  read-only `resolve_plan` call on a 2-line structured script with no
  API key, confirming top-level keys, the absence of `scene["location"]`
  in fallback output, and hook/twist derivation. No render, no server
  request, no test-suite run was performed (per task constraints).
- "Never read" / "no consumer" claims are grep results over `R/*.py`
  and `R/animation/*.py` (excluding `tests/` and `__pycache__`),
  re-checked for: `["title"]`, `audio_text`, `animation_reqs`,
  `gemini_sfx`, `sfx_none`/`ambience_none`/`bgm_none`/`meme_none`,
  `verify_chain`/`require_hash_match`, `compile_actions`,
  `scene_packages`, `detour_walk`/`board_vehicle`, `voice_for` in
  `server.py` (imported, unused).
- `SUPPORTED_CUES` == `ACTION_VERBS` cue set: compared element-wise
  while reading (`product_flow.py:84-90` vs
  `vi_script_parser.py:44-65`); both contain the same 20 strings.
- `SUPPORTED_CUES` ∩ `EVENT_SFX_MAP` keys = ∅: compared element-wise
  (`product_flow.py:84-90` vs `audio_events.py:35-43`).

*End of spec.*
