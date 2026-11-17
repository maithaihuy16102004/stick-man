# Phase G — Audio / Action Synchronization

Date: 2026-11-12. Owner: ATLAS. Directive §10.

## 1. What was already honest

`resolve_v1_cues` already refused invented times: unresolvable
triggers are recorded unrendered with a V1E022 reason, and
scene-start fallbacks are recorded as fallbacks. The gap was
intra-shot timing: the resolver placed SFX at shot/line starts
because action timestamps were unavailable to it. The action
compiler HAS those times (measured spans, same shot clock) — the
audio stage just never received them.

## 2. Semantic anchors (audio_events.py)

- `TRIGGER_ACTION_MAP`: SNAKE_CASE triggers (PROP_WALLET_OPEN,
  PROP_HANDOVER, PROP_PICK_UP, PEN_WRITE, ...) map to compiler
  action types. Tokens with no action verb (DOOR_*, LIGHTNING_*)
  are deliberately absent — no invented semantic time.
- `_semantic_anchor`: matches the token's action type to a
  compiled event in the cue's shot (else its scene), and anchors
  the sound at the event's CONTACT moment: grasp/transfer/release
  fractions are the shared constants from
  `animation/primitives.py` (PICK_UP_GRASP_U 0.45,
  HAND_OVER_TRANSFER_U 0.60, PUT_AWAY_RELEASE_U 0.55, HOLD_PEN
  0.40); everything else anchors at the event start.
- Segments carry `anchor_method` + `anchor_event_id`; the per-cue
  report carries the full resolution. Without compiled events,
  behaviour is byte-identical to before (pinned by test).
- `product_flow` now passes the compiled events (stage 7a runs
  before the sfx_music stage, same clock).

**Fixed defect, stated plainly:** in the delivered Ep1 v2 draft,
SFX_001 (wallet opening) resolved to 7.0 s — the LINE start, ~6 s
after the wallet actually opens at 1.165 s — because the plan
shots carry `directive_shot_id`, which `_owning_shot` does not
check, so resolution fell to the LINE_ID anchor. The semantic
anchor puts it at 1.165 s. (The `_owning_shot` gap itself is
pre-existing and untouched; the anchor supersedes it for mapped
tokens.)

## 3. Footfall recording (product_renderer.py)

`_render_shot` records per-character foot positions per frame and
computes strike times with `animation.locomotion.footfall_times`
(the Phase A function) into the shot report's `footfalls` field
(shot-relative times, with character + foot). Multi-frame renders
only; stills record none. The times come from the rendered
frames' own joints — the same motion the viewer sees.

## 4. Foley footstep stage (product_flow.py, stage 10b)

`sync_foley_footsteps` runs after the renderer, before ffmpeg:

- Placements from reports: only characters with >= 3 strikes per
  shot (a standstill records 2 and is ignored). A shot whose plan
  carries a locomotion direction but recorded too few strikes is
  reported unresolved — no footsteps invented.
- Sounds from `synth_sfx.footstep` (3 seeded variants, cycled).
  Verification: properties only — 0.22 s exact, peak 0.9 (no
  clip), decay ratio 0.016, centroid 774 Hz, deterministic,
  seed-sensitive (tests in test_synth_sfx.py). **Human listening
  verification is pending** and is recorded as such on every
  foley report; a listenable sample goes to Mai with the next
  delivery.
- Restraint: the footsteps stem must satisfy absolute bounds
  (peak <= -12 dBFS, dialogue-window RMS <= -30 dBFS) with up to
  3 attenuation attempts; the combined mix peak must stay <= -1
  dBFS or the original mix is kept and the omission reported.
- The pre-foley mix is kept as `mix_pre_foley.wav`; when nothing
  is placed, the mix is byte-identical. Full record in
  `foley_sync.json` per job.

## 5. Unresolved / deferred

- DOOR_* / LIGHTNING_* triggers: no action verb exists, so no
  semantic anchor; they keep the recorded-fallback behaviour.
  Lightning sound at the lightning VFX event needs VFX timing in
  the package, which does not exist.
- Legacy (non-V1) action-cue events still place at scene start by
  documented design; the V1 path is the primary path.
- Vietnamese narration / VieNeu: unchanged by this phase. The VM
  provider remains the labelled stand-in (P8); VieNeu runs on
  Mai's Windows machine. Spoken text is immutable throughout.
- The foley stage adds sounds AFTER the mix's relative restraint
  loop; its bounds are absolute (see §4), not a re-verification
  of the whole mix.
