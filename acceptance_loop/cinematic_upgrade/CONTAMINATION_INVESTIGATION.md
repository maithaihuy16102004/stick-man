# Semantic Contamination Investigation — Hitler Ep01 Scene 1

Date: 2026-11-12 20:52 (+07). Investigator: ATLAS.
Ordered by: Mai, NEXT ENGINE RECOVERY DIRECTIVE §1 (2026-11-12 20:50).
Method: compare the immutable source script against the generated scene
package, action events, and shot plan of job req_b741afd59822, plus
rendered frames. No cause assumed before proof.

## Verdict

**CONTAMINATION CONFIRMED.** The rendered scene-1 actions tell a different
story from the script: a wallet picked up from the ground (the Minh/Lan
wallet-story beats) instead of Hitler opening his own wallet from his
coat pocket. Root cause: **keyword-driven action inference** in the
shared generic verb map — NOT a cache leak, NOT stale packages, NOT the
action compiler (which produced the CORRECT events).

## 1. What the script says (verbatim, immutable source)

File: `agent/examples/hitler_ep01_munich_1914.studio.md`,
SHA-256 `709ef2f0…`, scene SC01 (lines 608–700):

- SC01_SH01: "Hitler đi bộ trên vỉa hè. Hai tay chuyển động theo bước
  chân. Người dân đi ngang tự nhiên. **Hitler hơi cúi đầu.**"
  (walks; **slightly bows his head** — thoughtful, no object, no ground)
- SC01_SH02: "Hitler dừng bước. **Lấy ví từ túi áo.** Mở ví bằng hai
  tay. Nhìn vào chiếc ví gần như trống rỗng."
  (stops; **takes the wallet FROM HIS COAT POCKET**; opens with both
  hands; looks into the nearly-empty wallet)
- SC01_SH03: "Hitler đóng ví. Cất ví vào túi. Nhìn về phía cuối con
  phố. Thở nhẹ." (closes; puts away; looks; sighs)

No rain in scene 1. No wallet on the ground. No bending to pick up.

## 2. What the pipeline generated

### 2.1 Scene package (adapter output) — WRONG cues

`jobs/req_b741afd59822/scene_package.json`, SC01:

- `action_text`: verbatim concatenation of the three directives (correct).
- `action_cues`: `['walk', 'stop', 'bend_pick', 'take', 'open',
  'put_away', 'look']` — **`bend_pick` is invented.** No directive says
  bend-to-pick-up. "Lấy ví từ túi áo" lost its source ("từ túi áo").

### 2.2 Shot plan — cues distributed to shots

`timeline.json`, lead shots 0–3: shot 0 cues `['walk']`, shot 1
`['bend_pick']`, shot 2 `['take']`, shot 3 `['put_away']`.

### 2.3 Compiled action events — CORRECT (the compiler is innocent)

`action_events.json`, SC01: WALK ×3 + HEAD_TILT (SH01), STOP + TAKE_OUT
+ OPEN_WALLET + LOOK_AT (SH02), CLOSE_WALLET + PUT_AWAY + LOOK_AT +
BREATHE (SH03). Exactly the script's actions. The compiler understood
the pocket-take; the cue path did not.

### 2.4 Rendered frames — the wrong story, visible

`frames/shot_002/f0017.png` (job req_b741afd59822, rendered before the
map-scene failure): the wallet prop lies ON THE COBBLESTONES with the
character's legs and a reaching hand — a ground pickup. The cue-driven
staging overrode the correct compiled events for these shots.
(Frame preserved as `contam_shot2_wallet_on_ground.png`; shot_001's
`bend_pick` reaction frame is a head-only frozen crop — framing defect
noted separately.)

## 3. Root cause (proven in code)

`ai_clip_studio/vi_script_parser.py`, `ACTION_VERBS`:

```python
(r"\bcúi\b|\bnhặt\b", "bend_pick"),
(r"\bnhận\b|\blấy\b", "take"),
```

- The single word "cúi" (bow/bend) maps to `bend_pick` (bend down +
  pick up from the ground). "Cúi đầu" (bow one's head) contains "cúi",
  so a thoughtful head-bow became a ground pickup. There is NO "nhặt"
  (pick up) anywhere in scene 1.
- "Lấy" maps to bare `take` with no source-object awareness; "từ túi
  áo" (from the pocket) is ignored, so the staging defaulted to the
  ground.
- `extract_action_cues` runs over the whole scene text with no phrase
  context, no directive attribution, and no provenance. The verb map
  was shaped by the wallet story's vocabulary ("cúi nhặt ví") and then
  misread a different story. This is keyword-inference overreach in a
  SHARED generic map — the contamination vector is the map itself, not
  project state.

## 4. Other hypothesized vectors — checked

| Vector | Finding |
|---|---|
| Planner fallback templates | No template text found in the chain; the cues come from `extract_action_cues` on this script's own text. NOT the cause. |
| Cross-project cache contamination | Enrichment cache `_ENRICHMENT_CACHE` is keyed by `snapshot_hash` (per-script). No shared key. NOT the cause. |
| Incorrect cache keys | Same as above; no evidence of key collision. NOT the cause. |
| Keyword-driven action inference | **PROVEN CAUSE (§3).** |
| Hook generation | Shot 0 is the hook shot but carries only `walk`; the hook did not invent the pickup. NOT the cause. |
| Action compiler overreach | Compiler output is exactly correct (§2.3). NOT the cause. |
| Shared scene state | No shared mutable scene state found in the chain; package is built per job from the snapshot. NOT the cause. |
| Incorrect project context | Job snapshot hash matches the Ep1 script (709ef2f0). NOT the cause. |
| Stale generated scene packages | Package written fresh in this job dir from this snapshot. NOT the cause. |

## 5. Second defect found in the same audit — job-level rain

`product_flow.py`: `rainy = any(scene location_keyword == "rainy_street")
or any("rain" in scene action_cues)`. Scene 6 (trench) legitimately has
rain ("mưa lạnh"), so the WHOLE 83 s job — including scene 1's Munich
street — gets a full-timeline rain bed. Scene-level weather promoted to
job level. Fix direction: per-scene beds (the bed system already
supports per-scene spans). Queued with the unified-clock work (ATLAS).

## 6. Fixes ordered / in flight

1. **A2 — phrase-aware cue extraction**: "cúi đầu" → head_tilt, never
   bend_pick; bend_pick only on explicit ground-pickup phrasing;
   "lấy … từ túi" → take_out. Regression tests on 4 texts (Hitler SC01,
   genuine ground-pickup text, Zeus forge, unseen modern story).
2. **A2 — action provenance**: 7 fields on every event/cue
   (source_script_hash, source_scene_id, source_shot_id,
   source_directive_id, action_origin, inference_reason,
   authorization_status) + classification enum + loud rejection of
   UNAUTHORIZED_STORY_CHANGE (contradiction check: inferred staging vs
   explicit directive).
3. **ATLAS — unified production clock**: one authoritative timeline;
   shot planner consumes it and never overwrites voice/action timing;
   compiled events (correct) drive staging — cue staging must not
   override them.
4. **ATLAS — cross-project isolation regression**: Hitler + Minh/Lan
   wallet story + Zeus + unseen modern story, rendered sequentially,
   verifying no character/prop/action/location/cache leakage (TEST 6).
5. **ATLAS — SFX re-anchor**: the wallet SFX anchor must attach to the
   CORRECT wallet action (OPEN_WALLET from pocket), re-verified after
   the cue fix; the 1.165 s timing was right, the staged action was
   wrong.

## 7. Honest admission

ATLAS's own audio timeline audit described the opening as "walk in rain
toward the wallet on the ground" — normalizing the contaminated actions
as if they were the story, without checking them against the script.
Mai caught the error. The provenance fields + contradiction check exist
so this class of error is caught by the pipeline, not by the user's eye.
