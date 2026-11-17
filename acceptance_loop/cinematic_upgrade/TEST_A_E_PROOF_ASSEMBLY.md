# TEST A–E Proof Assembly (§17)

Each proof below names its evidence artifact and Drive file ID (all IDs
verified by `drive files list` at upload time). Proofs C and D assemble on
the corrected full renders (§18 Zeus correction, Ep1 resume) — their
components are done and listed honestly as components, not as completed
proofs.

## TEST A — Wallet semantics (3 cases, same engine)

Prover: A2 (ATLAS-verified 2026-11-12, 198/198 owned tests).

| Case | Artifact | Drive ID | Measured evidence |
|---|---|---|---|
| Pocket take | `proof_pocket_take.mp4` (3.40s) | `1_-EOZV44zbvzxg1SjdYayMshew_1InnM` | TAKE_FROM_POCKET, ground clearance 241.5px, ground_rest_allowed False throughout, open_u 1.00 |
| Right-hand handover | `proof_handover_right.mp4` (4.49s) | `1xRDk-Ql40N_aCUQ2YTyR5PjlC5Se6pIY` | RECEIVE_PROP/RIGHT, gap 2.69px < 5px, bolt–right-hand gap 0.0px, glow holder CYCLOPS→ZEUS, no re-ramp |
| Ground pickup | `proof_ground_pickup.mp4` (1.80s) | `1xdNr-Z7HNj0cguCcVb_3ewHaPPNdxLQw` | BEND_PICK, rest gap 0.0px, grasp gap 0.0px |

Supporting: `prop_geometry_sheet.png` (`1VbKtzv3H9L7C3YFuGTcd18mQydAL30P0`),
cue before/after table `testf_a2/cue_before_after.md`
(`1I4TEpqyRk54sI2G7U5uemEy1MrUzFpSA`), A2 report
(`1iSyUaLaUtdA2CMd6LpFMovz3XH0oqW1l`).

The regression matrix (§16) extends TEST A: families 1–2 pin the same three
distinctions across 16 fresh paraphrases, and family 2 adds the
drop-then-pickup sequence (hand → ground → hand) at the state-machine level.

## TEST B — Environment isolation

Prover: B2 (ATLAS-verified 2026-11-12, 288/288 tests).

| Artifact | Drive ID | Measured evidence |
|---|---|---|
| `isolation_sequence.mp4` | `1AKfpSQZYXcj7oh6g6-U9BfrUzV9153tJ` | Munich dry → trench 4,580 rain-streak px → Munich byte-identical (SHA-256 `e52ed5a6…`) → forge glow (976,012 px differ) → Olympus, no forge light |
| `isolation_contact_sheet.png` | `1mCC1USDF9RuCMt4r1hVPgt0ti68R9_2z` | Contact sheet of the same sequence |
| `forge_pulse2_clip.mp4` | `1ga_TKQt-RUFVCCUf91jWTdBBkQpp3xoD` | Anvil-top luminance +12.77, after−before exactly 0.0 |

Supporting: B2 report (`1YbB7Sm1Ra4G4eOvyjXTQDw1K3AXMTR1I`).
The matrix extends TEST B at the product level: family 9 (scene-local
weather, incl. the audio confinement measurement in `test_unified_timeline`),
family 10 (scene-local costume), family 11 (scene-local lighting).

## TEST C — Zeus handover (forge → hammer → sparks → transfer → RIGHT-hand receive → activation → illumination)

Status: COMPONENTS DONE; assembly sequenced onto the §18 corrected Zeus
render (decision 2026-11-12). Do not present as a completed proof until the
corrected full draft exists and the sequence is verified in it.

Components, each verified:

- Forge environment: 8/8 scene-8 shots FORGE archetype (Test F inspection).
- Hammer strike: HAMMER_STRIKE events with 2 strike times per SFX_009 anchor
  (117.14s, 118.04s on the fixture clock); strike sound itself UNMAPPED (no
  honest metal-strike synth kind yet — follow-up for the audio regeneration).
- Transfer + right-hand receive: A2 handover proof (TEST A row 2) + matrix
  family 7 (Zeus receive hand "r") + family 13 (PSM transfer staging).
- Activation + illumination: energy glow wired (item 10) — bolt-only energy
  spec, golden halo verified on a real Zeus scene-8 still
  (`zeus_bolt_glow_item10.png`, Drive `1FUq39RtXjBk-k9T-E0MM9wvo5fQ_vBGC`,
  172,692 differing pixels in a 470×470 disc, region luminance 98.18 vs 63.47).
- Extras gap closed: Zeus cast 4 → 14 (Cyclopes visible).

## TEST D — Narration continuity across cuts

Status: PLAN-LEVEL DONE; rendered proof sequenced onto the Ep1 resume.

- Matrix family 12: Ep1 lines 8 and 9 (10.68s / 10.63s, one uninterrupted
  line across 4 shots each) — one frozen interval per line, 9/9 exactly-once
  in the unified timeline, phrase windows tiling.
- The P0 narration-placement bug (lines placed at their last segment's start,
  final line truncated) was found by cross-correlation, fixed
  (`_assign_line_starts`, first segment wins), and confirmed in the rendered
  Zeus MP4 by the §19 verifier (19 onset failures, +3.0 to +8.3s on narration
  lines, dialogue exact, codec delay 0.0). MP4-level verification of the FIX
  awaits the re-renders.
- Rendered proof = the §19 verifier passing on the resumed Ep1 MP4
  (onset ≤ 100ms, exactly-once, complete tails, subtitles matching speech).

## TEST E — Unseen script

Status: DONE at the front-half level (matrix capstone class, 6 tests).

Fixture: `ai_clip_studio/tests/fixtures/unseen_garden_key.studio.md`
("Chiếc chìa khóa trong vườn", 2 scenes / 5 shots / 5 lines / 1 SFX,
first-person, garden dry + shed in rain, key + letter props, drop-then-pickup
+ left-hand handover + gate opening + crouch).

Verified: parses valid → adapts cleanly (prop kinds key/letter) → preflight
4/4 (semantic_conflicts, scene_graph, prop_states, prop_kinds) → compiles to
11 events + 1 unsupported (READ, honest gap) → scene graph validates
(0 errors) → plan consumes every directive once → graph events carry the
pocket take without KNEEL_PICK and the ground pickup with KNEEL_PICK →
first-person throughout. The back half (TTS + mix + mux + MP4 verification)
runs on the real renders; the fixture's audio path is exercised by the
job-level tests with stub TTS.

## Regression matrix (§16)

Full report: `SEMANTIC_REGRESSION_MATRIX.md` (this folder; uploaded to Drive
10_QA_REPORTS). 16 families, 49 tests, 14 engine bugs found and fixed during
probing, known gaps listed honestly in the report.
