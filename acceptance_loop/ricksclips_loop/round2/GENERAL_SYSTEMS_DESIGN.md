# Round 2 — General Systems Design (read-only prep, 2026-11-14)

Authority: Mai 15:28 (8 fixes) + 15:31 (general code only, never
per-script) + 15:34 (unlimited loop, ATLAS-invented test scripts).
Written while the targeted gate-fix re-run was in flight; NO code
was edited. All references verified by reading the merged tree.

## 0. What already exists (do not rebuild)

- 34 semantic action types (`semantic_contracts.py`), incl.
  PICK_FROM_SURFACE / PLACE_ON_SURFACE; INTERACTION_HANDS incl. BOTH.
- `SEMANTIC_TO_COMPILER_VERB` (`action_compiler.py:202`) with a
  totality assertion: keys == SEMANTIC_ACTION_TYPES, every value in
  ACTION_TYPES. Adding a type requires all three layers at once.
- Prop state machine with HELD_LEFT / HELD_RIGHT / HELD_BOTH
  (`prop_system.py:1461,1508,1525,1590,1631`) and rest kinds
  ground/pocket/surface validated against semantic initial
  locations (`validate_staging_against_semantics`, ~1690).
- Insert two-pass anchor (`product_renderer.py:4508,4542,6209`).
- Glow: `lighting.paint_energy_glow`, `GLOW_SCREEN_RADIUS_CAP`
  (`product_renderer.py:4607`), deferred screen-space halo.
- Subtitles: fixed 64px, MAX_CHARS 42, MAX_LINES 2,
  CAPTION_SAFE_BOTTOM 0.88 + lift_px (`subtitles.py`).
- TTS: `tts_cli_provider.py` maps script VOICE_IDs to VieNeu voices.

## 1. Prop-on-support rest (pedestal, table, altar — general)

Gap: ON_SURFACE + rest kind "surface" exist as STATES, but the
renderer comment says surface props "rest on the paper" — the
geometric rule that snaps a prop's bottom edge onto a support's
top surface is what is missing/weak. A pedestal is a general
support object staged by the LOCATION system, not a script hack.
Design:
- Support surfaces become staged environment anchors with a top
  edge (x-range + top y), declared from location/prop data only.
  Never invent a support: no evidence -> no placement (chain /
  boulder lesson). PLACE_ON_SURFACE destination names the support.
- Surface-rest resolution: prop bottom == support top, prop
  horizontally centered on the support's top span (clamped).
- Verify on PIXELS: render a surface-rest still, measure prop
  bottom vs support top (gap must be 0-2px), prop fully above
  the support, no float, no sink. Cases: pedestal, table, altar.

## 2. Hero prop insert grammar (general)

Current: anchor = prop median +/-170/+/-90 UNION holder-hand
median +/-120/+/-90, as one pseudo standing box. The union can
balloon (prop low + hand high) so safe_frame steps the scale
down and the prop shrinks; small props drown in the +/-170 box.
Tester: 11/13 inserts broken. Mai: close-ups prioritize the face,
not the hero prop.
Design:
- Prop-LED anchor: box centered on the prop median, sized from
  the prop's own footprint with a minimum screen share (the prop
  must occupy a readable fraction of frame width). Hands join
  only inside a BOUNDED expansion around the prop box; the face
  is never part of an insert anchor.
- Planner: a prop-focused close-up frames the prop zone, not the
  face. (Check plan_shots shot-type assignment during impl.)
- Verify on PIXELS: Ep1 pen insert #11, Zeus bolt handover #59,
  helmet insert #72 — prop + holder hand(s) readable, prop not
  tiny, no legs-only / heads-only frames.

## 3. Shielding action (general vocabulary)

Gap: no SHIELD type anywhere in production code (grep-verified).
Design: add "SHIELD" to SEMANTIC_ACTION_TYPES + a compiler verb
+ a rig primitive (arms raised/crossed in front of the torso,
body angled between threat and protected target) + resolver
phrase rules using distinctive tokens only ("che chắn", shield
phrases — never bare words) + FORBIDDEN_SEMANTIC_COMPILATIONS
entries. Totality test must stay green. Any character can shield;
the protected target comes from the script's own relations.
Verify on pixels: both arms visibly interposed, readable at
medium shot distance.

## 4. Two-hand handling (general)

Gap: HELD_BOTH exists in the state machine, but
`interaction_hand` has NO consumer in renderer/audit code
(grep: only constructed in action_compiler.py:2325). So a
BOTH-hand hold is recorded, never drawn or audited as such.
Design: renderer draws the prop centered between both hands
with both hands converged on it for HELD_BOTH; contact_audit
checks BOTH-hand contact (both hands within grip distance).
Probe current HELD_BOTH rendering FIRST (pixels + audit) before
changing anything. Applies to TAKE/HOLD/CARRY/LIFT uniformly.

## 5. Light payoff + object/machine reaction (general)

Gap: the ChatGPT session's PROP_CRACK_LIGHT /
ENVIRONMENT_GEAR_SWEEP do NOT exist in this tree (verified
absent). Glow paint exists but is not event-driven.
Design: effect executors keyed on semantic events — a prop
state-change event (crack/open/emit) drives a glow ramp on that
prop (capped radius, post-crop, localized — the deferred-glow
lesson); an environment event drives set-piece reaction (gears
accelerate, light sweeps). Telemetry records the effect per
shot so coverage can verify it. Verify on pixels: milestone
frames (before / impact / crack / glow / end) show the ramp,
annulus stays at background level.

## 6. Scene richness (general)

Direction: layered FG/MG/BG detail, materials, lighting systems
for every location (LOCATION traits drive distinct sets; never
substitute locations). Honest limit (tell Mai): the PIL code
renderer can get richer and more 3D-reading (depth, haze,
occlusion, material shading) but true photorealistic 3D needs
the Motion Canvas + Three.js path on Mai's Windows PC, still
unverified by a real frame. Do not promise photorealism from
the 2D renderer.

## 7. Captions (general)

Gap: phrases still long; default position too close to the
bottom (Mai). Current: 42 chars / 2 lines / 64px / safe 0.88.
Design: shorter split target + higher default position in
subtitles.py for EVERY script. CAUTION: shorter phrases must
not reintroduce the 9 compound time-splits or the render-wrap
splits ("năm anh/chị em", "sở/hữu") — fix phrase tiling and
render wrap TOGETHER, and re-check the subtitle lag (~1.7s).
Verify on burned frames, not records.

## 8. Voice audition (general)

Gap: waveform/RMS cannot prove naturalness (Mai). No listening
check exists in the pipeline.
Design: a general audition artifact — one fixed sample sentence
synthesized per distinct VOICE_ID in the package, packaged with
a listening sheet on Drive for Mai. No waveform-based
"naturalness" score anywhere; the record states UNVERIFIED
until Mai listens. TTS stays provider-abstracted (VieNeu on
Mai's machine, CLI provider here).

## Addendum (grounding round 2, same no-edit window)

- BOTH-hand audit: `contact_audit.audit_prop_contact` reads
  grip_telemetry (both hand joints + draws per frame) and
  measures wrist->prop-anchor distance + grip-fan engagement.
  The telemetry already carries both hands, so a BOTH-hand
  check needs no new data capture — only an audit rule that
  requires BOTH wrists within grip distance when the event's
  interaction_hand is BOTH, plus the renderer actually drawing
  the prop between both hands (probe first).
- Caption tiling: `split_subtitle` cuts at clause punctuation
  then word-packs to MAX_CHARS 42 with a max-lines guard;
  `phrase_windows` splits line time proportional to character
  count. Shortening phrases without a minimum window floor
  risks re-creating the 0.16-0.35s fragment splits, so the
  caption fix must land split target + window floor + render
  wrap together, verified on burned frames.

## Verification rule (all systems)

Round-2 verification reads RENDERED PIXELS, not telemetry or
records (tester finding, round 1). Every system lands with:
unit tests + a rendered proof (still/sheet) inspected against
an explicit pixel criterion + a full-suite green run before
any long render. No code edits while a suite run is in flight.

## Implementation status (2026-11-14)

- DONE: System 3 (SHIELD) + System 1 (prop-on-support rest).
  See MEMORY.md round-2 bullets for the evidence.
- DONE: System 2 (hero prop insert grammar). Prop-led subject
  box from geometry_footprint (margin 1.5, floor 180x110);
  pair anchoring (prop/hand pairs = hold phase); bounded hand
  expansion (one prop-box half-extent per edge); head lean
  (box translates away from the holder's head when within
  2x head_r, per-axis capped so the prop stays in the box);
  frame-edge clamp with raw median preserved; ladder top 5.0
  for object_insert (planned scale 5.0 in both SHOT_SCALE
  tables); still path uses the same box; anchor record gains
  prop footprint, box, screen_share_w, applied_scale, lean,
  clamped_to_frame. Proofs: bolt handover 5.0x, share 0.198,
  glow local, no head; pen insert 5.0x with lean (face share
  0.234 -> 0.162, eye/mouth out of frame, pen+paper central).
  23 new tests + 319 related green.
- KNOWN LIMITS found by the pixel proofs (follow-ups, not
  framing defects): (a) bowed writing poses still leave the
  head disc at the insert's top-right edge -- full exclusion
  needs pose-level head distance, not more crop shift;
  (b) bolt geometry reads small within its footprint and the
  grip fan reads as a dark blob -- prop/hand art backlog;
  (c) STAGING DEFECT exposed by the clamp record: the Zeus
  scene-10 harness insert stages Zeus at hip x = -11 (fully
  off-frame) with the legacy stone following his hand at
  x ~ -22 for all 32 frames; the insert honestly frames the
  visible sliver and records clamped_to_frame + raw_x. Cast
  staging must project inside the frame -- staging-system
  follow-up, verify on the production plan too (harness plan
  differs from the delivered job's plan).
- DONE: System 4 (two-hand handling). Compiler: "nâng" lift
  vocabulary (discontinuous "nâng...lên" + bare-"nâng" fallback
  gated by take-object nouns and lift exclusions); per-sentence
  receive-hand resolution ("nhận bằng hai tay" -> both, giver
  side never leaks); event hand="both" for the grasp/transfer/
  carry family when the sentence names both hands; one contact
  point per gripping hand. Primitives: "both" branches for
  pick_up/bend_pick/kneel_pick/put_away/carry_bag/receive_prop/
  give_to (24 px flank spread, prop follows the midpoint).
  State machine: "both" guards + HELD_BOTH + midpoint transfer
  + midpoint contact_report. Renderer: _event_fn passes "both"
  through for the both-hand primitives; the pair-fn caller now
  passes the event's receive_hand (before: always "l"); grip
  repaint covers both hands; insert pair anchoring pairs a
  "both" draw with the hands' midpoint. Contact audit measures
  EACH hand for "both" (before: silently skipped). The work
  exposed and fixed THREE deeper defects, all general: (1) the
  handover meeting point sat at NECK height (gy-180s) -- now
  elbow/chest height (gy-100s), so inserts around a handover
  frame the prop instead of two faces; (2) receive_prop was
  DEAD in the product path (_event_fn had no branch) -- now
  wired with target=None (the pair animation placed the hand);
  (3) the pair fn's end-pose hold kept re-asserting the
  receiver's hand after the pair window ended, overwriting the
  receive window every frame -- give_to now RELEASES the
  receiver once the transfer completes. Side effect, verified
  correct: 3 Zeus sentences recovered from UNSUPPORTED (Kouretes
  shields, Poseidon trident, Hecatoncheires boulders); scene
  graph pins 62->65 events, 50->53 semantic actions. 38 tests
  (incl. a full-transfer render test) + 490-test regression
  sweep green. Frame-diversity verification (4 actions x 4
  characters x 4 framings x 4 environments, all looked at):
  Cronus two-hand receive, garden two-hand lift, wallet open,
  bolt transfer -- behavior correct in all; readability limits:
  two hands merge visually at medium distance (zoom shows two
  distinct hands), small dark props (key) invisible at scale,
  bundle prop absent (undeclared in the Zeus script).
- NEW BACKLOG from the System 4 frames: (d) contact shadow
  does NOT follow a walked character (garden lift: shadow
  ellipse ~250 px left of the feet after the walk); (e) the
  "v" artifact under the feet persists (garden lift f0079);
  (f) moustache art oversized/blobby in close-up, no hair drawn
  in front view (wallet close-up); (g) two-hand readability at
  medium distance -- flank width / closer framing for two-hand
  receives; (h) receivers without a following RECEIVE_PROP
  window snap to idle after the transfer instead of freezing
  (give_to release consequence; all real scripts pair the
  events, so this is the exception case).
- DONE: System 5 (light payoff + object/machine reaction).
  Vocabulary: CRACK / ACTIVATE / EMIT (38 semantic types) with
  multi-word-only phrases, rules FIRST in _CLASSIFICATION_RULES
  (so "mở máy" beats generic OPEN); phenomenon subjects
  ("tia sét") still route to ENVIRONMENT, never to EMIT. New
  present_prop primitive (both/single hands converge to a
  presented hold at chest height, 40% rise + hold; 39 primitive
  names). New effects.py (pure): burst_envelope per type (CRACK
  silent to u=0.6, sharp rise, 0.55 sustain; ACTIVATE smoothstep
  ramp, sustain 1.0; EMIT rise/hold/ease to 0.6 sustain; u
  outside [0,1] -> 0.0); burst_color_radius (energy spec wins,
  else gold 240 px); burst_record; crack_lines (crc32-seeded,
  stable across frames, inset to the prop shape's centre 56%
  after the pixel proof showed full-footprint lines reading as
  scratches in the air); names_set_piece (lò/máy + pairs, the
  element guard is the real safety); strike_reaction (exp decay
  0.35 s at the hammer_strike_times contact moments) +
  REACTION_PAINT_FLOOR 0.02 (the decay never reaches 0; without
  the floor every post-strike frame counted as a visible
  reaction frame). Renderer: per-shot burst events + strike
  moments + ACTIVATE set-piece events; burst records painted
  after characters (same stage as the held glow) and re-derived
  post-crop in deferred inserts; crack lines in BOTH draw
  passes (rest + held); reaction overlay BEFORE characters (MG
  layer): furnace flare via paint_energy_glow + boosted sparks
  (count x (1+2r), frame x (1+2r)); effect_records in the
  result dict. Pocket-hidden props never burst; surface-resting
  props DO (the cracking-core-on-pedestal case). 22 tests incl.
  3 pixel render tests. Pixel verification (all frames READ):
  crack sheet pre/peak/end -- glow ramps at the key (warmth
  19.1 -> 68.8), local, ends with the event; cracks contained
  on the key (subtle on a small dark prop -- readability scales
  with prop size/lightness); strike sheet -- furnace flare +
  spark burst at the TRUE contact moment (frame 14, reaction
  0.78; an earlier frame-10 proof was pre-strike and its
  "warmth rise" was arm motion in the measurement box -- the
  test now uses hammer_strike_times + a character-free box);
  ACTIVATE sustain -- furnace blazing, sparks flying, Zeus
  presenting. KNOWN LIMITS: reaction overlay NOT re-derived in
  deferred insert pass 2 (set-piece out of frame); base ambient
  sparks/rain stay frozen in the static per-shot bg (only the
  reaction overlay animates); the hammer never touches the
  anvil -- the striker stands ~330 px away (staging follow-up,
  see below).
- DEAD-PRIMITIVE DEFECT found + fixed during System 5
  grounding (2026-11-14): THREE compiler-mapped primitives had
  NO _event_fn branch -- hammer_strike, crouch, shield -- so
  their events silently idled in production (every Zeus forging
  strike rendered as standing still; proven by
  action_dispatch_fallback ['SC08_SH01_ACT02'] on a product-path
  render). Fix: _event_fn branches for all three + a ctx
  "anvil" anchor (ID-preferred anvil_top element projected
  top-face centre; fallback staging-relative; no anvil drawing
  invented). Lesson, now guarded by test_dead_primitive_wiring
  (totality test: every PRIMITIVE_MAP primitive except
  face_only/hand_over returns a runnable closure): primitive-
  level proofs do NOT catch dispatch gaps -- only product-path
  renders do. receive_prop was dead the same way (fixed in
  System 4).
- NEW BACKLOG from the System 5 frames: (i) STAGING: the
  striker must be anchored AT the anvil for HAMMER_STRIKE shots
  (hammer swings in the air ~330 px from the anvil; the
  primitive clamps to arm reach and "misses honestly"); (j) the
  one-eye Cyclops trait does not reach duplicated crowd figures
  (SC08_SH01: leftmost Cyclops one-eyed, the two right figures
  two-eyed -- trait keyed by character id, crowd duplicates
  lose it); (k) the blue puddle ellipse draws under the feet
  after a bend_pick (garden CRACK end frame) instead of at the
  drop point.
- SYSTEM 6E -- EXPRESSION WIRING (general, COMPLETE 2026-11-14):
  Root cause of the tester's "ONE neutral expression only": the
  art was never broken (direct probes show clear angry/worried
  faces in all views) -- the WIRING was. The adapter mapped a
  whole named EXPRESSION string ("Zeus amused, Cronus furious")
  to ONE label and attached it to the shot's spoken lines, so
  the speaker got the wrong face and the named characters got
  none; DEFAULT_EXPRESSION was dropped by the adapter; the
  renderer defaulted every non-speaker to "neutral".
  Fix (four parts, all general): E1 synonyms in the shared
  _EXPRESSION_KEYWORDS (annoyed->angry, defeated->sad,
  amused/satisfied->happy, unimpressed->doubtful; confident,
  mischievous, arrogant, caring, gentle, regal, intelligent,
  sarcastic, protective, paranoid DELIBERATELY unmapped -- no
  honest family fit, no guessing). E2 adapter carries
  default_expression on the cast record. E3 named forms route
  to per-character EXPRESSION_HOLD events spanning the full
  shot (compile_shot_character_expressions; scene entries
  govern every shot, shot entries override per character;
  shared parser parse_character_expressions handles the colon
  form, the comma form, and the single-segment "Name expr"
  form gated on the remainder interpreting to a real
  expression; duplicates/unknown names/unnamed segments ->
  None = bare path, never a guess; events carry NO semantic
  record and are emitted AFTER the shot's body events so
  sentence-level expression windows win within their span).
  The adapter skips line attachment for ALL named forms (bare
  forms unchanged on the line/speaker path -- the two channels
  never mix). E4 renderer: the final face fallback is the
  character's interpreted default_expression instead of hard
  "neutral" (priority: split-screen > keyframes > speaker >
  default). Compile results: Zeus 65 -> 77 events (+12 EXPR),
  unsupported unchanged 91; Ep1 unchanged 52 (all bare). 26 new
  tests (test_expression_wiring) incl. a spy-render proving
  non-speakers receive their defaults; scene-graph pins
  updated (events 77, semantic actions 53). Pixel verification
  (all frames READ): SC01_SH02 Cronus doubtful + Rhea worried
  faces; SC06_SH04 Cronus angry (was neutral). KNOWN LIMITS:
  (l) Zeus/Demeter head OVERLAP at (761,406)/(766,406) in
  SC06_SH04 occludes Zeus's happy face (pre-existing staging
  backlog -- the draw-spy proves the face WAS applied);
  (m) sentence-level expression content is ignored
  (EXPRESSION_HOLD params carry the shot field, not the
  sentence's own emotion word -- "Giữ vẻ bình tĩnh" is a face
  no-op) + facial-action sentences ("mỉm cười", "Nụ cười dần
  biến mất", "phủi áo", "khoanh tay") are unsupported; (n) the
  storyboard preview no longer shows the expression label for
  named-form shots (display gap only -- the render is correct
  via events); (o) several DEFAULT_EXPRESSION first tokens have
  no honest family mapping, so those characters stay neutral
  by default (correct: no guessing).
- SYSTEM 6F -- SCENE RICHNESS (general, COMPLETE 2026-11-14):
  Audit (scene_richness_probe): the texture gate dominated detail
  loss (TRENCH 358 small-gated faces, STREET 407), and rock/sand/
  whitewash had NO painter (CAVE 100% flat, TRENCH 0 textured).
  F1: MIN_FACE_PX 40 -> 24 after an A/B on real backgrounds
  (palace/street wide frames: capitals, chimneys, sidewalk seams
  gain readable detail, no noise; t16 added almost nothing).
  F2: paint_rock (angular facets + cracks + speckle; facet
  contrast raised after the first std check showed it too
  subtle) + paint_sand (vertical relief shading + grain + fold
  seam, so each stacked bag reads rounded) + whitewash mapped
  to the plaster painter. Results: CAVE 0 -> 20 textured faces,
  TRENCH 0 -> 80/125, ISLAND 8 -> 16, unmapped -> 0 in cave/
  trench. F3: interior FG wall returns (the only archetype with
  NO foreground; room shell itself, not invented furniture) +
  second cave FG rock, narrowed 2.0 -> 1.2 m after the frame
  showed two 2.0 m rocks covering 60% of the frame. F3 ALSO
  FIXED A PRODUCTION BUG: fit_foreground_to_frustum was called
  with the ESTABLISHING camera, but the standard viewpoint
  radius is much closer, so every non-establishing shot
  rendered its foreground off-frame (proven: fitted FG bboxes
  entirely outside the shot camera's frame). Production now
  fits against the shot camera -- the forge composition test
  already fitted per shot; production contradicted its own
  tested contract. F4: point lights at the cave torch flame
  (-1.8, 1.75, -7.8, intensity 1.0) and the interior lamp shade
  (-2.5, 1.85, -2.0, intensity 0.8), positions pinned to the
  source elements by test; warm pools measured (cave wall near
  the flame R+19, G+11, B+4) and read on frames. F5 (per-
  element jitter for gated-small faces) DELIBERATELY SKIPPED:
  the remaining gated faces are sub-16px trim no texture can
  rescue, and the frames already read rich. 16 new tests
  (test_scene_richness, incl. a product-path spy pinning the
  shot-camera fit); sweeps 238 env + 166 render OK. KNOWN
  LIMITS: (p) per-face (face-centre) Lambert shading -- a big
  wall brightens UNIFORMLY from a point light, with no true
  gradient (per-pixel lighting is out of scope for this round);
  (q) trench sky ellipses + the island roof blob remain
  (pre-existing builder quirks, backlog); (r) foliage/iron
  materials stay unmapped (thin poles / blob geometry below
  readable size).
- SYSTEM 7 -- CAPTIONS (general, COMPLETE 2026-11-14):
  Three defects, one system. (a) LENGTH: MAX_CHARS 42 -> 30, so
  every phrase is a single short line (0/279 two-line phrases
  across both real scripts, measured). (b) POSITION:
  CAPTION_SAFE_BOTTOM 0.88 -> 0.84, chosen from burned frames at
  three positions across establishing/medium/OTS framings: clear
  breathing room below the caption, no figure overlap at 0.84.
  (c) COMPOUNDS: a shared glue mechanism (_glue_units) used by
  BOTH the phrase tiling (split_subtitle) and the render wrap
  (_wrap_lines) -- a 118-entry Vietnamese compound lexicon
  (longest-match 3-gram/2-gram), bare numbers gluing LEFT ("số
  16", "năm 1914"), and the ordinal/classifier prefixes "thứ/
  con/cái/chiếc" gluing RIGHT. The lexicon was built from the
  tester's 14 observed splits plus a full audit of EVERY
  phrase/wrap boundary in both real scripts (a second pass that
  caught "nói dối", "bình thường", "nữ thần", "chúng tôi",
  "hang động" and 36 more). The orphan pull-back stays as a
  backstop for unlisted compounds. (d) TIMING: _split_line_phrases
  assigned phrases to segments by EQUAL-SHARE midpoints while
  phrase_windows lays them out CHAR-PROPORTIONALLY -- that model
  mismatch was the ~1.7-2.7 s record-vs-render lag (E-S2). The
  assignment now uses char-proportional midpoints: record and
  burned phrases are IDENTICAL for Ep1 line 8, worst boundary
  divergence 0.69 s. Residual: equal segment spans still squeeze/
  stretch phrases within a segment (char-proportional shot
  durations would be a scheduler change; the uniform-rate
  assumption itself is approximate without TTS word timestamps).
  (e) FRAGMENT MERGE + SUB-FRAME GUARD (found by the full suite):
  the 30-char split stranded "rất…" (4 chars) as its own phrase,
  whose 0.026 s window in a 1 s stub line the unified timeline
  rejected (end_frame must exceed start_frame) -- 4 job tests
  failed. split_subtitle now merges fragment phrases (<= 5
  stripped chars, incl. lone closing quotes) into the neighbour
  that keeps the result within max_chars (previous preferred),
  and phrase_windows merges any window below one frame (0.042 s
  on rounded bounds) into a neighbour, so every window spans at
  least one frame by construction. ("xe buýt" joined the lexicon:
  the merge had been papering over its split.) The full suite
  also exposed 9 stale pins from Systems 3/4/6E (event counts
  62->77, planner-graph shot count 36->39, insert-anchor boxes
  from the hero grammar, the trident's genuine lift event) --
  all updated with the mechanism verified -- and one real
  classifier bug: _looks_like_expression matched substrings, so
  "của"/"nôi" false-positived on the interjections "ủa"/"ôi"
  (whole-word token-sequence matching now). Full-suite log:
  caption_full_suite2.log.
  18 new tests (test_caption_compounds: compounds, glue rules,
  fragment merge, sub-frame guard, timing model); full-suite sweep in
  caption_full_suite.log + caption_full_suite2.log. KNOWN LIMITS: (s) compounds outside
  the lexicon can still split -- the list grows from tester
  evidence; (t) the clause splitter still separates a trailing
  closing quote into its own clause on quoted input (the fragment
  merge re-joins it, so production is unaffected).
- SYSTEM 8 -- VOICE AUDITION (general, COMPLETE 2026-11-14):
  A waveform never proves naturalness, so the system now produces
  a listenable pack instead of a voice score. NEW
  ai_clip_studio/voice_audition.py: build_audition_from_job(job,
  out) reads the job's voices_manifest.json + timeline.json, takes
  each speaker's FIRST line, and converts that line's exact
  normalised WAV (the audio the draft used) to MP3 -- one sample
  per speaking voice -- plus AUDITION.md (speaker, script
  VOICE_ID, VM voice, hint, spoken text, reuse warnings verbatim,
  and the explicit statement that Mai judges; no score anywhere)
  and audition_manifest.json (provenance). Never re-synthesis:
  re-synthesis could differ from the shipped audio. Refuses
  loudly (AuditionError) on a missing manifest, a speaker with
  no line, a missing WAV, or an MP3 whose duration differs from
  the line by > 0.15 s -- never a substitute or a truncation.
  Not a pipeline stage (no job behaviour changes); the loop
  builds it after a job completes. Packs built + delivered for
  both round-1 drafts: Ep1 (2 voices: Hitler/ronan 8.4 s,
  soldier/MAI_03 1.2 s) and Zeus (4 voices, 0 reuse). 5 tests
  (test_voice_audition, incl. a real-job test). KNOWN LIMITS:
  (u) the samples are the VM stand-in voices (Meta Shortwave),
  NOT VieNeu -- the VieNeu voices on Mai's machine will sound
  different; the pack judges the VM pipeline's voices only, and
  the sheet says so; (v) one line per voice judges tone, not
  every pronunciation -- specific suspect lines are checked by
  listening to the draft itself.

ROUND-3 SYSTEMS (from the Loop 01 tester scorecard, 2026-11-14 19:22:
Camera 42, Character 55, Animation 48, Environment 50, Effects 52,
Subtitles 78, Audio 68 -- nothing at 90)

- SYSTEM 1 -- CHARACTER DISTINCTIVENESS: PALETTE + CHILD SCALE
  (general, COMPLETE 2026-11-14; full suite 2629/2630, the 1 failure triaged to a stale pin in test_insert_two_pass: the far-corner warmth assertion assumed a bare background, but Cyclopes now wears a warm pink jacket there -- 9129 pink pixels, 0 glow pixels, non-pink warmth 7.44. The assertion now counts glow-coloured pixels directly; file re-run 15/15 OK):
  Root cause (verified, not guessed): bullet-form COSTUME lists
  live in the parser's verbatim fields["COSTUME"] but the adapter
  read only the single-value char["costume"] attr, which is "" for
  bullet blocks -- so costume_text was "" for every character and
  the colour scan always fell back to DEFAULT_JACKET_COLOR
  #3a4a5f. The Loop 01 draft proved it: all three characters
  #3a4a5f despite explicit colour words.
  (a) Adapter: costume_text falls back to the joined COSTUME-family
  field lists (COSTUME, COSTUME_CIVILIAN, COSTUME_MILITARY,
  COSTUME_ADULT, COSTUME_CHILD, COSTUME_KING) when char["costume"]
  is empty. (b) trait_derivation._jacket_color_from_text rewritten:
  token-sequence scan, TEXT ORDER (the top garment is listed
  first), 2-word phrases before single words, word boundaries,
  diacritics kept ("bé" never matches "be"; the old substring
  rule let trouser "nâu" beat shirt "đỏ"). COLOR_WORDS extended
  in BOTH mirrored tables (sync test) with đỏ gạch, xám tro,
  xanh lam/lục, tím, cam, nâu đậm/nhạt, đỏ đậm, xanh nhạt.
  (c) resolve_cast_jacket_colors: script-named colours kept
  verbatim even on collision (script authoritative); default
  members take the next unused slot of DISTINCT_JACKET_PALETTE
  (16 flat colours, slot 0 = the historical default), skipping
  script-taken colours; deterministic in cast order; palette
  exhaustion wraps (bounded skip loop, no infinite loop). The
  adapter patches both the entry and render_traits and notes
  every assignment. (d) Child scale: AGE < 14 with no explicit
  scale -> scale_ratio 0.75 via the existing scale-variant
  mechanism (head ratio stays locked 0.34); height_px follows.
  Results: Loop 01 Linh #a84332 / Ông Ba #6b7280 / Bé Nam
  #2e7d4f + 0.75 scale; Ep1 Hitler #7a4a2b, soldier default;
  Zeus 13 distinct of 14 (only the script-named Zeus/Rhea white
  collision remains, honest). 14 tests
  (test_character_distinctiveness); frame-verified on two
  _render_shot frames (SC01_SH01: red Linh + shorter green Bé
  Nam; SC02_SH01: red Linh + grey Ông Ba). KNOWN LIMITS: (w)
  script-named colour collisions stay colliding (by design);
  (x) hair/beard/hat art in front view is a separate system
  (round-3 system 3); (y) the legacy planner_fallback matcher
  keeps substring semantics (tables stay mirrored; only the V1
  matcher changed).

- SYSTEM 2 -- CAMERA/BLOCKING: NO SHOT WITH CAST HIDDEN
  (diagnosis in progress 2026-11-14, read-only; code waits for the
  System 1 full suite):
  Tester evidence: OTS shot #10 (25.65-28.75s) shows only a head
  sliver; reaction segment #11 (28.75-32.19s) is an empty cave;
  the pedestal never appears in 29 sampled cave/interior frames.
  Job evidence (req_1a67b15fbcda, read, not guessed):
  (a) The pedestal EXISTS in world25d_spec.json scene 3:
  lm_pedestal_pedestal at (-5.5, 0.5, -7.0), 1x1x1, MG layer --
  far left + deep background while the action stages at center.
  Landmark placement is not action-aware.
  (b) SC03_SH01 OTS: camera (0.65, 2.0, 4.74), target (-1.6, 1.2,
  0.5), azimuth 28 deg, recorded crop_scale 1.0; ots_subject
  Linh, visible = all three cast. The camera targets Linh's
  staging position, yet the frame shows (per tester) only a head
  sliver -- so either the drawn position diverges from staging
  (a movement primitive carrying her out of frame) or the
  APPLIED crop differs from the recorded framing. The reaction
  segment targets the same subject with the standard camera and
  shows nothing at all. NEXT: reproduce both segments through
  _render_shot (harness recipe) and read applied_scale,
  crop_anchor, character_boxes + the frames before designing
  the fix. Do NOT guess the fix from the records -- the
  record-vs-visual gap is exactly what this system must close.

- SYSTEM 2 -- FG CLEARANCE: NO SHOT WITH CAST HIDDEN (general,
  COMPLETE 2026-11-14; env sweep 101 OK + render sweep 166 OK): root cause found by
  reproducing the Loop 01 cave shots through _render_shot with
  production durations: the OTS + reaction frames were covered
  by two giant blurred cave FG rocks. The frustum fit is
  azimuth-blind (it clamps |x| against a symmetric frustum, so
  under the 28deg OTS camera a fitted rock projects center-frame
  and covers the cast -- while every record said the cast was
  in-frame). Fix: NEW clear_foreground_from_subjects in
  environment_v2.py, called in _render_shot right after the fit
  with the subjects' "full" standing boxes: projects each FG
  element with the shot camera, shifts conflicting elements
  outward along world x (0.25m steps, max 24) until they clear
  every standing box + the 40% area rule; overlapping-x elements
  at similar depth move as one group (lamp/column/tree/railing
  assemblies never detach); best-effort outcome recorded in
  provenance["fg_clearance"] + result["fg_clearance"]. Frames
  READ: OTS now shows Linh (red, holding stone, by the pedestal
  block) + Ong Ba back-of-head foreground + FG rock framing the
  left edge only; reaction shows both faces + expressions; the
  medium shot (regression control) improved too. Tests:
  test_fg_clearance.py 7 tests incl. a product-path pixel
  assertion (Linh's standing box contains face pixels). KNOWN
  LIMIT: clearance is computed against the full frame, not the
  crop window -- tight-crop FG drift (Loop 01 f52) remains a
  follow-up. The pedestal's action-aware placement is a separate
  follow-up (the pedestal block IS visible in the fixed OTS
  frame, but its staging is still fixed-position).

- SYSTEM 3 -- WORN TRAITS IN FRONT VIEW (general, DONE 2026-11-14;
  24 new tests in test_worn_traits.py; derivation+adapter+render
  sweeps 207 OK + render cluster 207 OK; full suite 2661 OK; 3 product-path frames read: bun+scarf+hat+beard+
  grey hair all land in pixels; 1 real bug fixed in review:
  bare 'doi' wearing-verb matched 'quan doi' -- now requires
  the verb+hat phrase; 1 stale traits-dict pin updated): tester R2-H1 -- no hair/beard/hat/scarf/apron on any
  character. DIAGNOSIS (verified, not guessed): (a) the thin v5 hair
  cap DOES draw in production (pixel-counted: 2475/4680 dark in
  Linh's cap zone) but is identical for everyone and reads as
  outline, not hair; (b) the DATA path drops everything: HAIR
  "tied high"/"grey", FACIAL_FEATURES "Rau bac", COSTUME bullets
  "Mu mau cam"/"Khan mau vang" all collapse to hair_style="short",
  hat="none", no beard/scarf fields; (c) the ART has no beard
  drawing, no hair color, no hat color, no scarf. FIX: 3A
  derivation in trait_derivation.py (new "tied" style; hair color
  scoped to the HAIR field; beard from FACIAL_FEATURES+appearance
  with color; hat kind cap+color from hat-word+color/wearing-verb
  in the same costume segment; scarf color from scarf-word+color
  in the same segment; all word-boundary, phrase-gated, no
  guessing) + adapter copies the 5 new keys to char entries +
  renderer pass-through + Stickman kwargs + _STICKMAN_KWARGS +
  HAIR_STYLES/HATS enums. 3B art in character_art.py (hair color
  in _draw_hair; "tied" = cap + bun; NEW _draw_beard bottom cap;
  hat dome/brim in hat_color with ink outline; scarf band at the
  neck). The v5 thin cap is KEPT (reference fidelity) --
  distinctiveness comes from the added traits, not a thicker cap.

## Round 4 — "HON" (ambient life) — IMPLEMENTED 2026-11-14

Trigger: Mai 21:02 — characters have no soul, look too NPC.

Diagnosis (verified in code): life systems existed but were gated
behind explicit script sentences. blink_times came ONLY from
scripted BLINK events (blink_times_for never called in production)
=> ZERO blinks in every draft. Gaze only during LOOK_AT + dialogue,
and only the actor looked at `other` (the listener stared forward
even in dialogue) => narration shots were a forward stare. One
expression per shot, frozen. Idle breathing ~4px, below notice.
Brow geometry bug: brow baseline eye_y-0.52r + F4 hairline clamp
-0.55r left 0.044r of upward travel, so every raised brow pinned
both ends to the clamp line and drew perfectly flat.

L1 AMBIENT BLINKS: _shot_action_events merges blink_times_for
(duration, crc32(shot:name)) for EVERY declared character with
scripted BLINK events (scripted kept verbatim; ambient within
0.4s of a scripted blink suppressed). Applies in the early-return
path too (no compiled events). Deterministic, no script change.

L2 MUTUAL CONVERSATIONAL GAZE: in dialogue AND narration, the
actor looks at `other` and every other on-screen character looks
at the actor. LOOK_AT events still win. Action shots unchanged.
OTS listener still excluded (back view, no face).

L3 LISTENER NODS: narration/dialogue shots give each non-actor a
slow nod overlay (freq 0.33, amp 0.05) with a per-character phase
offset (crc32 seed), applied beside talk_nod in both frame loops.

L4 IDLE AMPLITUDE: idle() bob 3->6px, sway 6->10px, head drift
0.08->0.12, torso lean 0.02->0.03. Still a background signal.

L5 BROW ANGLES: baseline 0.52r->0.46r above the eye; table raises
rescaled to fit the clamp band (happy -0.08/-0.02, sad -0.10/+0.08,
surprised -0.10/-0.04, worried -0.08/+0.06; angry/thinking/
doubtful unchanged). Slants now survive the clamp at production
scale. No test pinned the numeric deltas (only key sets).

Verification (MOTION-based, per the round-4 rule): draw-spy probe
through _render_shot on Loop 01 SC01_SH01 (life_probe.py): Linh
gaze +0.117 / Be Nam -0.117 in all 80 frames (mutual); eye_h dips
to 0.27/0.22 (real blinks); head_look ranges 0.16/0.10 (talk +
listener nod). Blink strip life_proof/blink_strip.png READ: open
-> closed arcs -> open across 4 frames. Tests:
tests/test_ambient_life.py 11 tests (blink scheduling, brow slant
via draw.line spy, idle displacement). Targeted sweep 186 OK.

OPEN (round-4 remainder): L6 sentence-level expression changes
mid-shot (EXPRESSION_HOLD carries the shot field, not the
sentence's emotion word); gaze saccades (attention shifts between
targets within a shot); L3 overwrites head_look for listeners
running action primitives (same trade-off as talk_nod, accepted).

## Round 5 — STAGING + BEARD + APRON + HAMMER CONTACT — IMPLEMENTED 2026-11-14

Trigger: tester R4 scorecard (Camera 55, Character 76, Animation 56,
Environment 52, Effects 52, Subtitles 78, Audio 68; nothing at 90)
+ its prioritization: animation readability via staging first,
beard distance readability + apron second, environment artifacts
third, blink-seed fix fourth.

R5-1 BLINK SEED (R4-L1): _ambient_blinks seed was
crc32("{did}:{name}") -- segmentation-split shots sharing a
directive id blinked in lockstep. Seed is now
"{did}:{shot index}:{start_sec}:{name}": the rendered shot
distinguishes the schedule. Regression test in
test_ambient_life.py (split shots, same directive id -> different
schedules). 12 tests OK.

R5-2 BEARD RESHAPE (R3-H1): the old beard chord bowed DOWN 0.12r
with a heavy full-polygon ink outline -- at ~150px head size the
bowed dark line read as a wide grin. New: chord 0.50r, bow 0.02r
(nearly straight), thin ink line (0.35*out_w) along the TOP edge
only; the bottom arc needs no outline (the head outline bounds
it). Verified by direct draw probes READ at 300px AND 150px head
size: reads as a beard at both, no grin. test_worn_traits +
test_character_v3 green.

R5-3 APRON: same segment-gated derivation as the scarf ("tap de"
+ colour word in the SAME costume segment -> apron_color; no
colour -> nothing). Full wiring chain: trait_derivation ->
adapter (both cast loops + trait-overlay tuple) -> Stickman
kwarg -> _STICKMAN_KWARGS -> renderer pass-through. Art: a front
panel in the apron colour from the upper chest to mid-thigh,
inset from the torso edges, waist line at hip level; front views
only. Derivation probe: Ong Ba -> #5a3421. Direct-art probe READ
(front + profile): reads as an apron. Traits key-set pin updated
deliberately. 6 new tests (3 derivation + 3 art).

R5-4 STRIKER-AT-ANVIL STAGING (R2-A2): a HAMMER_STRIKE actor
staged on the character plane while the anvil sat ~3 units behind
it, so every strike hit air ~2m away while the contact audit
passed. New W4-early block (same pattern as furniture staging):
for every name with a hammer_strike event in _per_actor, look up
the anvil element (id "anvil_top" preferred, else kind "anvil")
in the deterministic environment package; stage the striker at
anvil_x +/- 0.9 (staying on their current side) at the anvil's
depth; facing override toward the anvil. No anvil element -> no
change, never invented. Result dict gains "anvil_staging".
Probe: Linh stages at (-0.3, -3.2, side -1) for the Loop 01
forge anvil at (0.6, -3.2). Regression test
TestStrikerStaging pins the record through _render_shot.

R5-5 HAMMER HEAD DRAW (R2-A2, the other half): staging alone did
not connect the strike. Measurement (draw-spy on hammer_strike
+ hand joints at the TRUE strike moments 0.444/1.184s for the
clipped 1.48s window -- the probe's first 0.54/1.44s samples
were recovery-phase): the strike point IS the environment anvil
anchor (871, 499); the hand reaches strike_hand; but the
renderer drew the hammer at the footprint scale with a fixed
orientation, so the DRAWN head fell ~70px short of
hammer_head_position -- while the contact audit measures the
COMPUTED head and passed. Fix, mirroring the pen's tip draw:
(1) the draw loop computes tip = hammer_head_position(hand,
facing, H, hammer_grip_angle(u)) for held hammers, with u from
the active strike span; (2) _draw_prop hammer+tip builds the
articulated _hammer_spec at screen size from the grip vector
itself (length + angle from hand->tip; the tip already encodes
facing) and paints it at scale 1.0 via the extracted
_paint_geometry_spec helper. Two bugs caught during verification:
(a) the first span source (_shot_events) carries UNCLIPPED times
(sd 1.8 vs the primitive's clipped 1.48), lagging the grip-angle
phase a full phase behind -- spans now come from _per_actor
clipped windows; (b) the probe's first contact frames sampled
recovery-phase frames (round() picks the frame BEFORE the
moment) -- contact frames are now the first frame AT or AFTER
each moment. Contact frames READ: f29 shows handle -> head ->
anvil in one vertical line with sparks at the anvil top; the
residual head gap is ~28px full-frame (the hand stops ~51px
short of strike_hand for an as-yet-unattributed IK/lean reason
-- recorded, not faked). 7 unit tests in
test_hammer_head_draw.py (face lands on tip <=5px both facings,
handle spans, carry angle, footprint draw unchanged via a
spec-derived pin, degenerate tip fallback).

OPEN (round-5 remainder, in tester order): two-hand lift
readability at production scale; SHIELD staging (protected
figure in frame, crouch/lean, shield prop drawn held); walk
travel; FG-vs-crop fit; action-aware pedestal placement + cave
identity; dotted seam; floating artifacts (sky bar, grey
sphere, furnace donut); SFX_002 + ambience beds; character_design
height record; "v" artifact + ground lines (confirmed in direct
draw_character_v4 probes -- the feet/shadow drawing); L6 +
saccades (round-4 remainder).

## Round 6 — LIFT + SHIELD + STAGING VARIATION + ENVIRONMENT + AUDIO + GLOW — IMPLEMENTED 2026-11-14

Trigger: tester R5 scorecard (Camera 55, Character 80, Animation
62, Environment 52, Effects 52, Subtitles 78, Audio 68; nothing
at 90) + its round-6 order: lift/shield acting first, identical
staging second, environment artifacts third, SFX_002 + ambience
fourth. The round-5 remainder list above is worked in that
order; L6 + saccades stay open (round-4 remainder, not re-litigated).

R6-1 TWO-HAND LIFT READABILITY: the compiler now adds
params["flank_px"] for both-hand events (the hands flank the
prop at the grip width instead of stacking on one anchor), and
the grip repaint is footprint-aware. test_two_hand_handling.py
42 tests. Frame-verified: Linh lifts with both hands flanking.

R6-2 SHIELD STAGING: SHIELD added to _TARGET_ELIGIBLE, the prop
state machine's _GRASP_ACTIONS, and the tracker's HELD_BOTH; the
compiler forces hand "both". shield() crouch deepened. Two
general fixes found by frame evidence: GEOMETRY_FOOTPRINTS
aspect fix (tall props were squashed invisible by the uniform
76x50 footprint), and staging fit in _render_shot (key
staging_fit_steps). test_shield_action 16 OK. Frame-verified:
shield held, protected figure in frame.

R6-3 IDENTICAL-STAGING VARIATION: shot field
viewpoint_azimuth_side in {None, +/-1, +/-2}; the planner
post-pass cycles sides for same-signature shots. New non-gating
audit staging_duplication_audit.py wired as product_flow stage
13f. R5 baseline reproduced exactly (14 pairs MAD<12, worst
1.60); after the fix the scene-4 cluster reads all pairs MAD
22.7-34.2. test_staging_variation.py 12 OK.

R6-4 ENVIRONMENT ARTIFACTS:
- Dotted seam FIXED: root cause was paste_textured_quad
  (paint_textures.py) — the BICUBIC perspective transform
  sampled black outside the texture at quad edges. Fix:
  _EDGE_PAD=3 edge-replication padding + an origin param on
  _perspective_coeffs. Forge floor centre-column dip 16.5 ->
  45.0; the R6 forge frame READS clean. test_paint_textures
  35 OK.
- Cave identity: CAVE ground_kind "dark_stone" -> "cave_rock"
  (paint_rock); the cave floor is now fractured rock.
- Flame/fire blobs: _draw_blob branch for kind in
  ("flame","fire"): tall -> 3 nested teardrops; wide (rx>ry)
  -> "fire bed" (outer ellipse, NO outline, 3 flame tongues,
  bright core ellipse) — kills the furnace-mouth donut of
  nested outlined ellipses. Torch flame frame-READ good.
- Cloud blobs: _draw_cloud_blob — outline REMOVED, puff
  contrast 1.25x/0.75x, plus 3 silhouette bumps beyond the
  base ellipse (steam no longer reads as a grey sphere;
  verified on a zoomed crop of quench steam sitting on the
  barrel). Cloud + dome kinds EXEMPT from the small-size
  plain-ellipse fallback in _draw_blob.
- Coal heaps: _BLOB_DOME_KINDS = ("dome","coal"); the dome
  cap highlight is now _blend(colour, white, 0.35) instead
  of _scale_color(x1.28), so the cap reads on near-black
  coal (frame-verified: cap visible, reads as heap not hole).
- Steam grounding: quench_steam centre y 1.5 -> 1.15,
  attachment on_top of quench_barrel (bottom == barrel top
  0.9 exactly); validate_attachments clean.
- Pedestal: _landmark_pedestal = 3 pieces (base /
  pedestal_trim, shaft keeping kind statue_pedestal for
  support anchors, cap / pedestal_trim; total top unchanged
  1.0m). Position-word slots in build_landmarks (centre
  words scanned before left/right; bare "phai" is a modal
  and must NOT mean right; slots [(-5.5,-7),(5.5,-7),
  (0,-8.5)], centre preferred = slot 2). "Be da o giua
  hang" stages (0.0,-8.5); frames READ centred with
  cap+shaft. The stale pin in
  test_prop_support_rest.test_pedestal_has_no_figure was
  UPDATED to the 3-piece kinds (intent preserved: no
  "statue" element, exactly one statue_pedestal).
- FG-vs-crop (final R6-4 item): root cause RE-DIAGNOSED by
  frame evidence — shots 9/17 frozen crops are actually
  scale 1.0 (full frame), so the R5 defects were NOT
  crop-zoom artifacts: (i) shot 17's column was parked by
  clearance in the INTER-SUBJECT GAP; (ii) shot 9's FG rock
  slab covered ~38% of the frame, just under the old 40%
  area rule. Fixes in environment_v2.py: visible_rect param
  (frozen crop rect, full-frame px) on fit_foreground_to_
  frustum + clear_foreground_from_subjects; new helper
  _world_x_at_pixel (28-step binary search on projection;
  None -> legacy fallback); GAP CORRIDOR rule (adjacent
  subject-box pairs with gap > 80px contribute a no-FG box
  over the gap's UPPER HALF — the eyeline band; floor-level
  FG in the gap stays allowed); area cap 40% -> 0.25 of the
  visible window. validate_fg_composition's P-S12 40% ERROR
  threshold deliberately left at 0.40 (validator = backstop,
  clearance = enforcer). Renderer wiring: the D2 freeze
  block was MOVED to just before the env build so
  _frozen_crop_rect feeds both FG passes; the frame loop
  reuses the same _frozen (single computation). Probes of
  shots 9+17 READ: shot-9 slab shrank from ~40% to ~20%
  frame width (rockFG_left pushed -1.06 -> -4.06, 12
  steps), reads as edge framing; shot-17 probe shows no
  splitting column. test_fg_clearance 10/10 (3 new
  TestFgVisibleWindowRound6 tests).

R6-5 AUDIO (SFX_002 + ambience beds): defect chain found —
location AMBIENCE traits were parsed into loc.fields but
never became cues (R5 job: total cues = 2, beds = 0,
SFX_002 unmapped "no honest synthesis mapping").
- Adapter: when GLOBAL_AUDIO field AMBIENCE_MODE ==
  "LOCATION_BASED" (free text in global_audio fields; the
  parser's AMBIENCE_MODES enum constrains cue MODE params
  only), emit one synthetic AMBIENCE cue per scene from the
  scene location's AMBIENCE trait (source_key
  "LOCATION_AMBIENCE", cue_id LOC_AMB_SCnn). An explicit
  AMBIENCE cue in the scene wins; scene AMBIENCE:NONE
  suppresses via the resolver's scene_none_flags. Verified
  on all 3 real scripts: Loop-01 -> 4 synthetic cues,
  Ep1 -> 0 (every location-AMBIENCE scene already has an
  explicit cue), Zeus -> 6, no scene carries both.
- New syntheses in audio_events.py SYNTHESIS_MAP (all
  ffmpeg-lavfi, honest method labels): stone_crack (point,
  foley, 0.6s, -12 dB; white noise bandpass 2800Hz +
  tremolo 11Hz + 50ms bandpass-4000 transient; renders RMS
  -20.2 dB / peak -3.7), crackle_bed (span, ambience, 10s,
  -22 dB; pink noise bandpass 3000Hz + tremolo 7Hz, vol
  0.14; RMS -44 dB — a quiet bed by design), drip_bed
  (span, ambience, 10s, -24 dB; sines 1400/1050Hz with
  incommensurate tremolos -> irregular pings; RMS -43 dB).
  Both beds added to BED_KINDS. Keywords in _CUE_KEYWORDS
  (crackle_bed before stone_crack so "fire crackle" wins
  over bare "crackle"; street_bed += village phrases).
  "Birds" deliberately UNMAPPED (no honest lavfi birdsong).
- Resolver verification (Loop-01 package + R5 timeline):
  6/6 cues rendered, unmapped [] — SFX_001 metal_strike,
  SFX_002 stone_crack, beds street_bed / crackle_bed /
  drip_bed / room_tone each spanning its scene.
  TestRound6Audio 7/7; regression cluster 162 OK.

R6-5 GLOW SPILL (R2-F1, the glow half): tester R5 — "The
halo washes the leg the stone rests against... No
environmental light spill from the EMIT is visible."
- The held-glow + burst halo block in _build_frame moved
  to just before joints_now (after the behind-draws): the
  halo lights the environment, the cast draws OVER it, held
  props stay crisp on top. _burst_now is computed before
  the insertion point — all closure inputs available.
- lighting.py: paint_energy_glow refactored onto a shared
  _energy_glow_overlay (48 rings, peak alpha 0.55x
  intensity — behaviour unchanged); new
  paint_energy_glow_excluding(img, record, boxes,
  feather_px=24.0) composites the halo through a feathered
  mask (255 everywhere, 0 inside boxes, GaussianBlur) so
  deferred-insert repaints cannot wash the cast. Feather
  note: an 80px test box is too small for a 24px feather
  (Gaussian bleed raises the centre); production standing
  boxes are hundreds of pixels and stay clean — verified
  by probe (feathered 80px box centre tinted, sharp mask
  exact, 160px box feathered centre exact).
- Pass-2 wiring: the two paint_energy_glow calls in the
  deferred repaint now use paint_energy_glow_excluding
  with exclusions = each character's _standing_box "full"
  rect mapped through the frozen crop (same transform as
  _screen_glow_record), computed ONCE before the pass-2
  loop. No prop-disc exclusion (a slightly pale stone is
  acceptable/glow-like; the complaint was the LEG wash).
- Frame verification: the Loop-01 object_insert shot
  (manifest index 5) mid-frame READS — the stone is a large
  pale-gold hexagon with a crack line, warm spill visible
  on the surrounding bricks, Linh's red torso and limbs
  keep saturated colour (no wash). The stone still floats
  against the torso/leg with no anvil in the tight insert
  crop (R2-C4 hero-insert staging — NOT addressed this
  round; recorded for round 7). 3 new tests in
  TestPaintEnergyGlowExcluding (empty == plain, production
  -scale box interior untouched + spill outside, world
  record raises); glow/lighting cluster 48 OK.

R6 SMALL QUEUE:
- Hat dome/brim join: the front-view bowler pieslice
  diameter sits at the box CENTRE, so the old box bottom
  (hy-0.85r) put the dome's flat edge at hy-1.30r — a 0.35r
  gap with the dome floating above the brim (visible on Be
  Nam in every R5 frame). Box bottom is now hy-0.15r, so
  the diameter lands on the brim line (hy-0.95r). Test
  TestHatDomeBrimJoin pins the column continuous; a direct
  old-geometry probe confirms 29 gap rows pre-fix (the test
  would have failed). Profile-view hat (rectangle + ellipse)
  already overlapped — untouched.
- character_design.json height record: stage 3 called
  map_character with no height, so every character read
  783 px — including a child the renderer draws at 587.
  Stage 3 now passes height_px = round(CHAR_H *
  _design_scale_ratio(c)) (HEIGHT_RATIO trait, 0.75 for a
  declared child, 1.0 otherwise, same guards as the
  renderer) and records scale_ratio. Child: 587 px, head
  ratio still 0.34. TestDesignScaleRatio 2 tests.
- Ground strokes + "v" artifact: the v4 ground strokes
  spanned a fixed +/-0.30H and read as floating scratches
  crossing the ground; the 0.03H grass tuft collapsed into
  a stray "v". Strokes now hug the FOOT SPAN (foot
  ellipses +/- small pads, slight per-stroke tilt — the
  reference hatch); the tuft is 3 blades at 0.05H left of
  the left foot, reading as grass. Frame-verified on the
  shot-0 feet crop; TestGroundStrokesHugFeet pins the
  stroke rows within foot span + 0.12H margin.
- Contact-audit honesty: the HAMMER_STRIKE interaction
  audited gap_px 0.0 (grip: wrist -> prop anchor, 0.0 by
  construction) while the drawn head sat 14px from the
  anvil. The audit NEVER measures prop-to-target contact
  (no target positions in telemetry). Every interaction
  now carries gap_measures ("grip ... NOT prop-to-target
  contact") + target_contact "NOT_MEASURED"; the module
  docstring states it plainly. AUDIT_VERSION 1 -> 2.
  Test added in test_contact_audit.py.

OPEN (round-6 remainder): L6 + saccades (round-4 remainder);
hero-insert staging — stone on the anvil with the anvil in
the insert crop (R2-C4); fingers keep/remove (open decision
with Mai — do NOT freelance); the hand stopping ~51px short
of strike_hand (unattributed IK/lean reason, R5-5 note);
walk travel re-check at production scale.

SUITE: full suite 2745 tests OK (2026-11-15 00:15 +07,
round6_full_suite_rerun.log). First run failed 11+1 on
STALE PINS, all traced to round-6 behaviour changes and
fixed in the tests (no production code changed): 9 insert
pins from the aspect-preserving GEOMETRY_FOOTPRINTS
(bolt 76x50 -> 76x156, stone 76x50 -> 76x76); the
scene-10 clamp premise retired (the staging fit pulls the
stone on-frame -- mid frame READ, stone visible at 5.0x;
the clamp path stays pinned by the direct-call test);
the hero-share contract now measures the prop's LONG
dimension (width share understates a tall prop); the
quench-steam "suspension" pin replaced by its real
on_top attachment; the blob "other kinds" pin moved from
fire (now a dedicated branch) to rock.

## Round 7 — STRIKE SAFETY + FRAMING + LIFT/SHIELD ACTING + INSERT DISCIPLINE + PEDESTAL + PACING + TUFT + BROW/BLINK + TIME-OF-DAY + HEAD CLEARANCE — IMPLEMENTED 2026-11-15

Tester order (R6 scorecard, loop01_r6_scorecard.md): camera
62, character 82, animation 62, environment 58, effects 60,
subtitles 78, audio 75. New defects R6-D1..D4. All ten
items below are general systems (no per-script code).

### 1. Striker/bystander staging + hammer-arc constraint (R6-D1)
Root cause: present_prop raised the hand still grasping
stone+hammer while Ong Ba stood in front at head height.
Three systems in product_renderer.py:
- Bystander clearance pass: _HAND_SWEEP_PRIMITIVES (12
  primitives); sweep disc (shoulder, r 0.60H) vs head disc
  (r 0.17H), margin 0.05H; bystanders pushed 0.1 world
  steps (max 40) away from the sweep actor, 40 px frame
  margin block reverts; actors/anchored/co-participants
  never move; OTS shots skip. Record: bystander_clearance.
- Hammer contact snap: at |u - HAMMER_CYCLE_STRIKE_U|
  <= 0.03 with an anvil anchor, the drawn tip extends
  along the grip axis to the anvil top_y (cap 0.08H).
  Record: hammer_contact_snaps. The ~51px hand-IK
  shortfall is unchanged and stays visible.
- Head-intrusion audit: grip telemetry draws carry "tip";
  grasped/attached/in-use prop tips checked per frame
  against every OTHER character's live head (cap 200,
  exact count). Records: head_intrusions,
  head_intrusion_count.
Probe shot #5: clearance ON -> 0 intrusions, 1 snap
(34.9px); A/B OFF -> 23 intrusions (audit sensitivity
proven). Tests: test_bystander_clearance.py (10).

### 2. Shot-type framing + retreat fix (R6 #0/#5 framing)
- Camera-text mapping bug: trait_derivation.py
  _CAMERA_SHOT_RULES mapped MEDIUM_CLOSEUP -> close_up
  (substring order). medium_close_up rule added before
  close_up. 3 stale pins re-pinned.
- Anchor-tier cap: HEAD_FRAMING_TYPES (close_up,
  extreme_close_up, reaction, medium_close_up,
  shot_reverse_shot) cap _anchor_tier at "head_hands".
  Records: anchor_tier, anchor_tier_capped.
- Headroom re-fit: _fit_radius_scale early-return
  removed + post-staging re-fit after the clearance pass
  (pullback only; radius never decreases). Records:
  camera_radius_scale, camera_pullback.
- Retreat fix (residue): legacy cue path in _render_shot
  now skips locomotion when compiled events exist for
  the span (a cue no event covers stages NOTHING) --
  this also silently fixed R6-D2 (the "insert pan" was
  Linh WALKING through the insert under the legacy
  path; verified by red-mask centroid: wall pixel-
  identical, torso travels 1550px; current probe:
  centroid 1088->1111 idle sway only).
  action_compiler._is_retreat() (whole-word tokens)
  sets params["retreat"]; _walk_direction flips walk/
  run direction. Tests: test_shot_framing_round7.py (6),
  test_action_compiler_locomotion.py.

### 3. Lift + shield acting
3a. Two-hand lift: the IK clamped_target collapsed both
hands onto the reach circle (pick_up target 320px from
the shoulder, arm reach ~155px). _grasp_target pulls
over-reach targets in along the same ray (wired into
bend_pick/kneel_pick + pick_up non-pocket path only).
Probe shot #7: hand separation 88px = 2x flank through
the span. Honest caveat: grasp-high -> hold-low arc,
not a rising lift (anvil staging does not extend to
pick_up-class events -- deliberate, follow-up if the
tester flags it).
3b. Shield: _shield_spec is now ROUND (24-gon ellipse,
slot "wood", boss + plank seams, grip at (0, -0.33r));
footprint (76,76); held shields draw at 0.34x gh (head
diameter) in the front-draws loop only; shield()
crouch root drop 36 -> 56, lean -0.20 -> -0.27, guard
hand targets lowered ~120px (old stack sat at FACE
height); protected staging from the shot camera's
forward/right vectors (world-axis offsets FAIL under
azimuth cameras), side chosen toward frame centre,
exempt from staging fit + clearance. Probe shot #10
READ: round wooden shield at head scale on the torso,
face visible, Be Nam peeking behind, knees bent.
3 stale pins re-pinned by mechanism (staging-fit
steps, shield grip, guard-pose rise).

### 4. Insert discipline (R6-D3 + stone-on-anvil + glow)
- Resting-support extraction: _REST_SUPPORT_PHRASES in
  action_compiler (resting verbs only, altar before
  pedestal); source_support_name checks the rest table
  FIRST for ANY semantic type. Bare "tren X" stays
  gated. Tests: test_prop_support_rest.py.
- Spark contact gating: STRIKE_DECAY_SEC 0.35 -> 0.10,
  REACTION_PAINT_FLOOR 0.02 -> 0.15 (effects.py).
  Visible window ~4-5 frames. Probe shot #5: pulse
  f12-17 then baseline by f18.
- HOLD-seed suppression: _build_shot_prop_machine
  skips the incoming-HOLD seed for props with a
  source_support in the shot (rest beats hold).
  Tests: TestInsertRestRound7 (3).
- Glow exclusion rework: per-frame limb-segment boxes
  (torso/arms/legs/head disc from grip telemetry) +
  46px source holes replace the standing-box exclusion
  (which covered the whole crop and erased the halo).
  paint_energy_glow_excluding gained holes=().
  Tests: test_glow_exclusion_round7.py (5). Final
  insert frame READ: glowing gold stone ON the anvil,
  halo on the wall, EMIT streaks, static crop.

### 5. Pedestal
_landmark_pedestal: total height 1.0 -> 1.4m (base
0.2 / shaft 1.2 / cap 0.15 with overhang), stone
colour blended toward warm light stone (0.45), cap
lighter (0.25). The support anchor follows the shaft
top automatically. The tester's "no stone-on-pedestal
moment" was a sampling miss (the moment existed in
R6 shot #12); frame-left placement is the azimuth -1
swing on a world-centred pedestal -- continuity
forbids per-shot moves. Test:
test_pedestal_silhouette_reads.

### 6. Sky bar + pacing
- Sky bar: branchFG (a bare axis-aligned box) removed
  from _build_countryside_road -- fit_foreground_to_
  frustum's X-only clamp pulled it into the top-right
  edge as a floating bar. A leafy overhang returns
  only as a proper diagonal branch with foliage.
- Pacing: _merge_short_shots in plan_shots (max short
  2.5s, max total 6.5s): a candidate merges into its
  predecessor when it has NO directive_shot_id, neither
  side is an insert, same scene/location/visible set/
  speaker/kind, NOT the same non-None line_index.
  Records pacing_merge on the survivor; input list
  untouched. Loop-01: 21 -> 16 shots, 58.0s preserved.
  Tests: test_pacing_merge_round7.py (11). 4 stale
  pins re-pinned (2 were item-2 residue).

### 7. Grass tuft
The "v" strokes = the 3-blade tuft in draw_character_v4
+ tufts on cave/forge stone floors. Tuft = 5 blades of
varied height/lean; outdoor-only gating via
ground_kind param (_GRASS_GROUND_KINDS =
{packed_earth, forest_floor}); renderer passes the
env ground kind. Sketch strokes unchanged. Fingers NOT
touched (open decision with Mai). Tests:
test_grass_tuft_round7.py. Frame-verified: no tufts
on cave rock; grass fans on village ground.

### 8. Child brow + blink coverage
- Blink hardening: blink_times_for gaps [2.8,5.0] ->
  [2.2,3.5], first blink [1.0,2.2]; blink_envelope
  duration 0.12 -> 0.16s. The schedule was PROVEN
  working by spy; the tester's zero-blink finding was
  a detector miss (noted as method-sensitive). 3 pins
  recomputed exactly. Coverage test: 40 seeds.
- Child brow root cause: the F4 clamp in _draw_face
  pinned BOTH brow ends to _brow_lo under upward gaze
  (both ends pushed above the band -> flat 0.0 deg).
  Fix: rigid-segment shift before the per-end clamp
  (shift whole segment down/up when it sticks out of
  the band; clamp remains the final guard). Pixel
  tests: test_brow_slant_round7.py (3) -- fit the
  brow TOP EDGE per column in a tight band around the
  eye centre (wider bands catch eye/outline).
- Listener mirroring (general): a listener with NO
  face keyframe AND NO declared default_expression
  mirrors the speaker at 0.5 (expression_library.blend,
  param-dict path so blinks/lip-sync apply). Declared
  resting face wins. Never fires for Loop-01 (all
  chars declare defaults). Tests:
  test_listener_mirror_round7.py (3).

### 9. Time-of-day palettes
- lighting.py: normalize_time_of_day no longer
  collapses morning/midday/afternoon -> "day"; 9 new
  TIME_OF_DAY_PALETTES entries (3 tods x warm/cold/
  neutral) + Vietnamese aliases. Sun position derives
  from light_direction.
- The break: derive_location_traits returned binary
  "night"/"day", collapsing the script's own labels.
  It now normalizes the exact label through
  normalize_time_of_day, falling back to the marker
  scan for free prose (night first, preserving "a dark
  night scene"). Plan: village morning / forge midday
  / cave afternoon / house dusk. 2 stale pins
  re-pinned + prose fallback pinned. Env-only render:
  morning sky (142,179,216) vs midday (109,163,220).
  Music stem: script BGM is NONE -- adding music
  needs Mai's decision (NOT invented).

### 10. Head-clearance separation (R6-D4)
Post-clearance pass: adjacent standing boxes (sorted
by cx) are pushed apart in 0.1 world steps until the
gap reaches 0.2x the smaller head radius. Anchored
characters, the OTS foreground listener, and
interaction pairs (one character's event targets the
other) never move; 40px margin blocks revert + record
unresolved. Record: head_clearance. OTS shots skip
the pass. Tests: test_head_clearance_round7.py (2):
forced overlap separates; shield pair exempt.
Shot #11 frame READ: hat brim clear of Ong Ba's head.

OPEN (round-7 remainder): L6 + saccades (round-4
remainder); fingers keep/remove + BGM (open decisions
with Mai -- do NOT freelance); the hand stopping ~51px
short of strike_hand (unattributed IK/lean reason);
walk travel re-check at production scale; shot #5
actor assignment (timeline actor = "Ong Ba" via
action_actor(), wide blast radius -- noted follow-up).

### Closeout (2026-11-15 ~03:35-05:15)
Full suite first run: 2813 tests, 10 FAIL + 16 ERROR.
Triage by mechanism: 2 REAL regressions fixed
(_env_fitted NameError from item 7's ground_kind
lookup on map/env-less shots -- init to None +
defensive lookup; pedestal shaft attachment wrongly
on_ground with bottom at 0.20 -- now on_top of the
base) + ~14 stale pins re-pinned after recomputing
from the mechanism (merge-unioned cue selectors,
pedestal top 1.4, MCU mapping, insert index->identity
selection, tod readings incl. new daytime marker
fallback, Zeus clock 64->59, lead/holder shapes).
One mis-edit landed the _env_fitted init at the wrong
`if _is_map:` (plan_shots) and broke indentation --
reverted, repaired, import verified. Re-run:
**2813 tests OK** (round7_full_suite2.log, 03:58).
Render: standard flow, job req_3ee64748a857, 62.08s,
17 shots, TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED,
Drive draft 1Cc__MUk0JVIVKsYQ-Ah6rE8fKIO3Nxv5.
Tester R7: Camera 68, Character 84, Animation 67,
Environment 64, Effects 65, Subtitles 78, Audio 75 --
nothing at 90. 9 closures (all four R6-D defects +
contact, brow, blink, sky bar, pacing). New: R7-D1
wind-up props over the ACTOR's own face, R7-D2 kneel
bottom-cut, R7-D3 shield scale-pop, R7-D4 frozen
spark streaks. Round-8 order in the scorecard
(loop01_r7_scorecard.md): self-head arc constraint,
true rising lift, MCU framing + kneel headroom,
shield acting, pedestal identity, spark burst,
saccades, residuals.

## Round 8 (2026-11-15): self-head arc, rising lift, MCU + kneel headroom, shield acting, pedestal, spark burst, saccades, residuals

Tester R7 order, 8 groups. Full suite: 2876 OK (round8_full_suite.log, 09:00).
Render: standard flow, job req_97c74b74a13f, 62.08s, 17 shots (same map as R7),
TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED, Drive draft
1W8vnEmdEBZAFKuj7juVBC83_tJwOaa74. First R8 job req_966f4b7951a0 died at 647
frames when a runtime restart killed server :8788 mid-render (jobs are
in-memory; re-queued, no code change).

### R8-1 self-head arc constraint + audit (R7-D1)
Root cause: hammer_strike raise target sits 0.143H from the head centre,
INSIDE the head disc (0.17H). A plain radial push fails: it lengthens the
shoulder distance past the IK reach limit and clamped_target pulls the hand
back INTO the disc. Fix in animation/primitives.py: HAMMER_HEAD_CLEARANCE_FRAC
0.12; _clear_own_head(pos, head, head_r, H, shoulder, reach) pushes radially
when reachable, else takes the closest clearing point ON the reach circle
(law-of-cosines boundary angle, target's side of the shoulder->head axis);
degenerate centre point pushes straight up; swallowed circle falls back to
radial push. The TIP is guarded too: tip clears O iff the hand clears O - v
(tip vector from hammer_grip_angle at HAMMER_HANDLE_FRAC*H); two passes of
(head-disc, shifted-disc) guards in hammer_strike's fn. Audit loop in
product_renderer.py no longer exempts self-heads (records carry "self").
Verified on probe shot #3: 0 intrusions (was 10 self), contact snap preserved,
min hand-head 162.8px, min tip-head 175.7px (threshold ~133.6px). Trade-off
recorded: with 0.28H arms and a 0.34H head, the wind-up reads as a side-cock,
not a high over-head raise. Tests: test_hammer_self_head_round8.py (8).

### R8-2 true rising lift (R2-A3 lift half)
Diagnosis: shoulder->rest 219.6px vs reach ~132px; _grasp_target pulled the
grasp point in; APPROACHING glide carried the stone DOWN 73px; ATTACHED sank
to waist. Three fixes: (1) _pick_staging in _render_shot after the anvil block
-- pick/bend/kneel events stage the actor beside the named support (0.9 world
side offset, support's z; source_support first pass, destination second,
placement wins; wired into all three anchored sets + facing + result dict);
(2) pick_up stoop in primitives.py -- bend from target depth below shoulder
(max 0.45H), torso lean +0.55*bend, root drop 0.16*leg*bend, recovering at
u=1; pocket/surface unchanged; (3) delayed APPROACHING glide in prop_system.py
-- prop holds still for the first half of the reach window, then glides
(u = smooth((u_raw-0.5)/0.5)), u=1 exactly at grasp. Verified probe shot #5:
stone rest (974,386) -> grasp (923,260) -> hold (925,243), y monotonic
non-increasing, hands flank 88px, head dips and recovers. Residual: grasp
point still pulled in (anvil top at knee height; a no-pull-in grasp needs a
bend_pick-depth fold -- deliberately not done). Tests: test_lift_arc_round8.py.

### R8-3 MCU framing + kneel headroom (R2-C2, R7-D2)
(A) camera_planner.py _fix_partial_others refactored into _pull_in/_push_out
closures; head framings try push-out FIRST (old order pulled in whenever the
union fit -- one cause of #3's wide MCU). (B) Kneeled-head union box in
_render_shot's D2 frozen-crop block: _HEAD_DROP_FRAC kneel_pick 0.44 /
bend_pick 0.70; head-framing kinds' foot_y = max(kind foot, standing head top
+ 2*head_r + frac*H). Two failed attempts first: expanding foot_y downward
zoomed to full frame; shifting the box down double-counted with safe_frame.
(C) Path-aware locomotion framing replaces shot-level widening: _WALK_STEP_PX
walk 320 / run 380 / mud 300; each walking character's subject box widens
ONLY by its own path union (retreat flip honored); the old full-body widening
now requires no compiled events (legacy cue fallback only). A walking
bystander no longer widens the shot. Verified on the DELIVERED-plan probe
(r8_delivered_probe.py -- plan from the R7 job's timeline.json with cumulative
start_sec; without real starts the renderer falls back to the legacy cue path
and measures a different mechanism): shot #3 scale 1.6, Linh head 330px (R7
delivered 148px), retreat stays in crop, intrusions 0. Tests:
test_framing_round8.py (10).

### R8-4 shield acting (R7-D3)
Diagnosis: detail_at holder=None until GRASPED, so the disc drew at the 76px
footprint during APPROACHING (the pop happens at the grasp instant); the
pocket rest sat at the hip, reading as materialization. Fixes: (1) front-draw
shield branch sizes from the event's actor when the machine holder is None
(scan _shot_events for the containing event) -- disc at 0.34*gh for the whole
raise; (2) shield() root drop _s(56)->_s(72) (guard targets fixed from start
pose, body drops under the shield); head drop 105->131px measured; (3)
disc-aligned protected staging REPLACES the R7 side choice: guard hand x is
computable at staging time (actor cx + facing*110*gh/560); the protected
figure's lateral offset along the camera-right axis is binary-searched (14
iters, depth actor + fwd*0.8) so its projected cx == guard x; result gains
shield_disc_alignment. Verified: residual 0.5px, disc 295-297px every frame
f24-36, Bé Nam head 17px off disc centre (R7: 82px). Tests:
test_shield_round8.py (7).

### R8-5 pedestal identity + staging + placement (R2-V1)
Pedestal rebuilt to 7 pieces: base 1.9x0.25x1.9, shaft 1.0x1.3x1.0 top 1.55,
cap 1.7x0.18x1.7 top 1.55 (SAME plane as shaft top -- rests do not move), 4
dark-trim rim bars at y 1.55-1.65 forming an open socket. New place_on_surface
primitive (hand target = surface + 0.04H above, prop follows hands until
PUT_AWAY_RELEASE_U then stays -- release position EQUALS hand position);
_event_fn routes RELEASE + destination_support to it, else hip put_away.
Place staging in SCREEN space after viewpoint resolution: projected support
box, placer solved laterally along the camera-right axis (binary search,
own depth kept). Two failed attempts: copying the support's z made a giant
placer (pullback 2.41, head 607px); keeping own z with the 0.9-world offset
landed 600px away. Support sightline pass: obstacle = support box UNION
placers' standing boxes; bystanders in front of the support depth pushed in
0.1 steps until clear (first version, support box only, stacked Ông Ba onto
Linh -- the union fixed it: 11 steps). Verified probe shot #10: hand meets
rest within 4.6px, stone rises with the hand, rest visible, heads separated.
Tests: test_pedestal_round8.py (9). Stale pins re-derived from the new
geometry (cap plane 1.55, 7 pieces, rim darkness).

### R8-6 animated spark burst (R7-D4)
Exactly ONE sparks element exists (anvil_sparks, forge builder). The frozen
texture: the static background renders ONCE per shot with spark_frame=0.
Fix: sparks excluded from both static render_environment calls (exclude_ids);
_build_frame restructured so the sparks block no longer requires paint_glow:
bursting frames draw boosted count at spark_frame fi*(1+2*reaction), ambient
frames draw base count at spark_frame fi. Furnace wash + reaction gating
UNCHANGED (STRIKE_DECAY_SEC 0.10, REACTION_PAINT_FLOOR 0.15 -- R6-D3/R7 fix
preserved). Rationale in the code comment: the ambient field is documented
forge activity; only the BURST stays gated; inserts keep animated sparks
(thin streaks, not a wash). Verified on delivered probe shot #3:
consecutive-frame streak changes 11-107, never 0; contact pulse f20-22 only.
Ambient field repeats every 18 frames (spark_lifetime) by design. Tests:
test_sparks_round8.py (8). One re-pin: reaction peak >= 0.6 not 0.9
(frame quantization: peak = exp(-dt/0.10), dt up to 1/24s).

### R8-7 micro-saccades (R4-A5)
gaze_for_target saturates at 0.12r for any target >120px away -> std ~1px.
Fix: gaze_wander(t, seed, amplitude=0.05) in expression_library.py -- 3 sine
components (0.55@0.45Hz, 0.30@1.15Hz, 0.15@2.40Hz), 6 seeded phases; amplitude
raised from 0.03 after measuring (sine-mix std = 0.4555*amplitude; 0.05 ->
~3px at r=130). Wired in _build_frame: _gaze = base + wander; seeds from
crc32("gaze:{did}:{index}:{start_sec}:{name}") (distinct domain tag from
blink seeds). Targetless stares now wander around centre; OTS listener keeps
no gaze. Verified probe shot #9: gaze std 2.46-3.29px, pixel eye-centroid std
2.50-4.16px, listeners' mean gaze still on the speaker. Tests:
test_gaze_wander_round8.py.

### R8-8 residuals
(a) Ground strokes (R2-H4): the 3 ink strokes under the feet REMOVED from
draw_character_v4. The dossier says "soft flat shadow under the feet"; the
renderer always paints the W1 soft contact shadow first, so removal leaves
exactly the reference grounding. The R6 test measured from the wrong ground
line (joint foot y 620 vs drawn ground 636.8) -- it read the feet, never the
strokes; rewritten to assert 0 dark px at drawn-ground +8/+13/+18. Grass
tuft (outdoor-only, 5 blades) unchanged. (b) Time-of-day strength (R2-V4):
root cause -- shade_with_points shaded ambient+key as a NEUTRAL factor, so
sun_color never reached a face; and the ground gradient was tod-blind.
Fixes: key_factor_for(rig, point, normal) returns the per-channel
ambient+key factor (white key -> scalar); shade_with_points uses it; the
ground gradient is lit through it; BOTH textured paths (box + gable) fold
key_factor * point_light_gain into the paste gain (irr 1.0 -- bit-identical
for white keys). A palette-strengthening experiment FAILED first (direction
dominates wall brightness; hue is the right channel) and was not adopted.
Measured: wall R/B forge 1.49->1.71, cave 1.59->1.80 midday->afternoon; floor
1.29->1.44. KNOWN DIVERGENCE (deliberate): renderer25d/lighting.py shade()
(legacy Scene25D path, non-dict/inline locations) stays GRAYSCALE -- not
changed (blast radius). Tests: test_tod_strength_round8.py + the
bit-identical test rewritten (white key == shade_color; amber key warms).
(c) Pacing: DELIBERATELY UNCHANGED. Measured: merge caps are not binding --
no non-directive shot is under 2.5s; the only mergeable pair (#14+#15) would
gain +0.2s average at the cost of a shot-type change. Shot length follows
script beats; longer shots need longer beats (content), not merger tuning.
(d) #13 gaze outlier (+111.5px, tester R7, unverified): re-checked on R7
delivered frames with a head-centre-anchored eye band -- max 47.8px, no
single-frame spikes, gaze converges. Most consistent with a tester detector
artifact; the R8 tester brief asks for an independent re-run of their
detector on both R7 and R8 frames.

### Regression triage (round-8 closeout)
13-module cluster: 186 tests, 1 failure -- test_head_clearance_round7's
overlapping-staging test. Diagnosis: under R8-5 the shot-11 pair is separated
by the sightline pass (all three anchored), so head_clearance has nobody
movable; frame-0 heads ARE clear (51px gap). Stale pin: the test now uses
shot 2 (no anchors) + a new test pins shot 11's sightline mechanism. Pass
NOT changed (exemptions deliberate). Full suite GREEN 2876 OK.

### Closeout (2026-11-15 ~09:00-09:46)
Full suite GREEN 2876 OK (round8_full_suite.log, 1336s, no triage needed --
first clean first-run since R5). Render: standard flow, job req_97c74b74a13f
(after req_966f4b7951a0 died mid-render in a runtime restart), 62.08s, 17
shots, TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED, Drive draft
1W8vnEmdEBZAFKuj7juVBC83_tJwOaa74. ATLAS delivered-frame verification matched
every probe claim (sparks 11-107 changes/frame + pulse f20-22; gaze std
2.5-4.1px by the band method -- BUT see the Bé Nam correction below).
Tester R8: Camera 74, Character 86, Animation 74, Environment 69, Effects
70, Subtitles 78, Audio 75 -- nothing at 90; no medium defect open. 9+
closures incl. all four R7-D defects, lift, shield, pedestal, MCU framing,
kneel headroom, ground strokes, tod ordering, #13 outlier closed as a
detector artifact. CORRECTION: the band-centroid gaze method is CONTAMINATED
for Bé Nam (2-3x dark fraction in his eye zone; it read 4.76px in R7 when
gaze was locked) -- the component-centroid + visual evidence governs, and
Bé Nam's gaze is LOCKED (0.9px, pixel-identical across 60 frames in #9).
Never trust the band method alone for small/dense eye zones; cross-check
with the component method + a face strip. New: R8-D1 stone on cheek during
kneel_pick (#0 f12-23, 1600-3400 stone px in the head disc) -- the headroom
fix exposed the grasp-path contact. Insert claw persists (f7 entry, frozen
f10-23). Round-9 order in the scorecard (loop01_r8_scorecard.md):
kneel_pick clearance, gaze completion, insert hand, spark burst + break
period-18, tod strength, environment detail, F9 viewpoint, residuals.

## Round 9 (2026-11-15) -- tester's round-9 order, 8 items

### R9-1 kneel_pick self-head clearance (R8-D1)
Diagnosis (delivered shot #0): the grasp point is the _grasp_target
PULLED point -- the ground rest (790,892) pulls in toward the
shoulder to (656,591), mid-air at face height; the kneeled head
dives to within 130px of it. Stone centre dist-head_r = -3..-12px
over the hold. _clear_own_head generalized with optional
clearance_px (None = hammer default, behaviour unchanged) and
applied in kneel_pick AND bend_pick fn(t) after set_pose +
head_track, using FK head/shoulder from char.joints(), reach =
0.98x arm, clearance = head_r + flank_px (or 24px) + 8px. pick_up
deliberately unguarded (no self-intrusions in any probe).
Verified: probe shot #0 intrusions 10 -> 0, worst dist-r +38.4
(was -12), stone grasped/attached within 5px of the hand; frames
read (stone clear left of the head, kneel reads). Ground targets
never engage the guard (the pulled point is the trigger).
Tests: test_kneel_head_clearance_round9 (8 OK).

### R9-2 gaze life completion -- TESTER CLAIM REFUTED, NO CODE CHANGE
CORRECTION superseding the R8 closeout note: Bé Nam's gaze is NOT
locked. The tester's 0.9px/pixel-identical reading is a detector
artifact (same family as the #13 outlier). Decisive method: eye-row
dark-mass centroid -- band x +/-0.80r, y [cy-0.25r, cy+0.20r] around
telemetry head centres mapped through crop_anchor; the band holds
only the two eyes (brows at -0.46r, ring at >=0.94r excluded).
Results, all 5 reaction shots, every head >= 2px std: #2 Bé Nam
3.35/Linh 9.42; #6 Linh 4.10/Ông Ba 4.11; #9 Bé Nam 4.04/Linh
3.77/Ông Ba 4.97; #13 Bé Nam 3.20/Linh 8.56/Ông Ba 4.36; #14 Bé
Nam 2.22/Linh 2.74/Ông Ba 2.75 (scale 1.0 -> smaller px std, as
the 0.05r wander amplitude predicts). The R8 band method AND the
R9 background check (which subtracted an absolute coordinate from
a band-relative centroid, mixing head-bob into the reading) are
both contaminated -- never use them. The eye-row method with
telemetry centres is the valid gaze detector; the tester brief
asks for a re-measure with it. Mechanism (unchanged): gaze_wander
applies to every non-OTS character every frame; seeds per
shot/character; _draw_face applies gaze to both eye types.

### R9-3 insert hand (R2-C4)
Diagnosis: shot #4's only event is EMIT ("phát sáng") -- the OBJECT's
state change, misclassified as a character action; Ông Ba's hand
travelled to 165px staging short of the stone and FROZE inside the
5x crop. Fix by primitive taxonomy, not blanket idle:
_INSERT_IDLE_PRIMITIVES = {present_prop, reach_to, point_at,
raise_hand, wave}; in _render_shot's window loop, an insert shot
with one of these primitives gets an idle window instead (recorded
in result["insert_idle_windows"]). Prop-carrying primitives are
KEPT (the handover insert asserts the bolt travels giver->receiver).
Verified: insert_idle_windows == ['SC02_SH03_ACT01'], all hands
outside the crop every frame, frame read (claw gone, glowing stone
on the anvil). Tests: test_insert_idle_round9 + insert_two_pass +
hero_prop_insert + insert_anchor_round1 (47 OK).

### R9-4 contact spark burst + period-18 break
spark_positions: per-spark lifetimes in [lifetime-3, lifetime+3]
(combined repeat LCM 15..21 = 360,360 frames). burst_positions:
12 sparks born at the element centre on a strike, outward uniform
angles, upward-biased velocity, 12-frame life, per-strike seeds;
_draw_sparks draws the burst when extra carries burst_age_frames
(streak length shrinks as it cools). Wired in _build_frame from
_strike_moments (newest-first, not gated by paint_glow). Verified:
unit spread 0 -> 0.46 -> 0.91 -> 1.64 over ages 0/3/6/11, dead at
12; probe shot #3 streak counts f20-22 = 309/659/1022 (ambient max
105), decaying over the burst window; all 12 period-18 pairs differ;
frames read (spray arcs off the anvil at f21/f26). Tests:
test_burst_round9 + sparks_round8 + testf_environment (53 OK).

### R9-5 tod strength (interiors)
Diagnosis: exteriors already swing (village wall 0.61->1.04 across
tods) but interior backdrops were FROZEN -- the archetype
light_override replaced the tod sky with fixed colours at every
hour. Fix: interior_sky_response(light_spec, base) in lighting.py
(tint 0.5+0.5*sun/255 per channel; brightness from ambient +
0.5*key_intensity vs the midday reference, clamped [0.55, 1.10])
applied to sky_top/sky_bottom overrides in build_environment. The
cave stays dark (luminance < 60 at every tod), the forge stays
warm, but midday/afternoon/dusk read differently. Measured:
forge sky R/B 1.64->1.94->2.22, cave 1.36->1.58->1.75; delivered
probe frames forge(midday) vs cave(afternoon) wall gap 0.329 (was
0.15). Tests: test_tod_interior_round9 + tod_strength + lighting
(26 OK). Palette sun_colors deliberately UNCHANGED (one change at
a time; the target was already exceeded).

### R9-6 environment detail
Two general fixes for the weakest frame (village establishing):
(1) texture_for_material maps "grass" -> paint_grass (the painter
existed but no face-texture branch used it; only the two field
boxes carry material "grass"). Fields now read as articulated
grass with tufts/flowers instead of flat colour voids. (2)
Countryside trees are trait-led: leafy _tree canopies by default,
bare crowns only when traits name a bare season ("cây trụi lá",
autumn, winter -- the W2 test's own traits keep bare). The bare
crown itself branches at five staggered heights on X and Z axes
instead of two signpost limbs (Loop-01's script says "cây trụi
lá", so its trees stay bare but branch). Leafy frame verified
(canopies read as trees with depth). Tests:
test_env_detail_round9 + environment_w2 + testf + tod (66 OK).

### R9-7 F9 real viewpoint (azimuth alternation)
Diagnosis: the viewpoint machinery was complete (viewpoint_for_shot
supports OTS/SRS/azimuth_side) but azimuth was 0.0 for 8/9 directive
shots -- R6's cycle only flipped REPEATS, and Loop-01's signatures
are all distinct. Fix in plan_shots' final pass: every eligible
shot gets a side alternating +1/-1 within its scene (18-degree 3/4
views, both on the camera side of the 180-degree line, fixed within
the shot, changing BY CUT); repeats of a staging signature escalate
to an unused side (+2/-2). Exemptions unchanged (end card,
establishing, inserts, OTS/SRS). Verified: opposite-side mediums
render the same room from genuinely different angles (left wall vs
right wall visible, furniture faces change), 0 intrusions, framing
holds. Two R6 test pins re-derived (first occurrences now carry
sides; repeats distinct, not a fixed cycle). Camera/planner
regression 105 OK. KNOWN REPORTING GAP: build_camera_accounting's
planned poses never knew about azimuth sides (R6 flips included);
the executed camera_position in each _render_shot result is the
true record.

### R9-8 residuals
(a) Subtitle cap: the fragment merge (_merge_short_phrases) joined
a dangling fragment into a near-cap neighbour (31/31/34-char
phrases) and phrase_windows joined display text for sub-frame
windows. Both fixed: the fragment merge never exceeds max_chars
(a fragment with no fitting neighbour stays standalone); sub-frame
windows STRETCH to one frame by moving the shared boundary into
the neighbour with room (chain shift to the longest window when
neither neighbour can spare it; join only when the line is too
short for every window to reach one frame). All Loop-01/Ep1/Zeus
lines split and window within cap; 86 subtitle tests OK.
(b) Bun headroom: the standing box topped at the head circle and
the camera fit checked the head circle top, so Linh's bun clipped
above the staging canvas (bun top -8 px, 89/91 frames). Fix:
_top_accessory_frac (hat 0.75r, bun/crown 0.34r, antlers 0.24r,
tuft 0.22r, horns <=0.18r, measured from the draw code; accepts
dicts and Stickmen) extends _standing_box tops (full/mcu/head;
tight and head_hands unchanged) and _fit_radius_scale fits the
silhouette top via an optional parallel top_fracs list (legacy
callers unaffected). Both fit call sites pass entry-dict fracs
(chars are built after the fit calls -- the first attempt used
chars and crashed with UnboundLocalError). Verified: worst bun
top +26.1 staging px, frame read (bun fully visible, shot still
MCU). Tests: test_top_accessory_round9 + scale_variant (40 OK).

### Closeout (2026-11-15 ~10:30-11:15)
Full suite 2922 tests, 2 failures -- BOTH stale pins from R9
behaviour changes, both re-derived with mechanism evidence:
(1) test_shot_is_the_strike_mcu crop pin [660,0,1860,675] ->
[646,0,1846,675] (R9-8 fit pullback; probe + frame read confirm
the new crop). (2) test_board_cue_implies_bus_in_render headlight:
under the R9-7 3/4 viewpoint Lan's arm occludes the headlight in
the final frame (patch mean RGB 24,34,52 = limb; background-only
render shows 400/400 bright px) -- correct depth, not a missing
light. The headlight is now asserted on a visible=[] background
render of the same shot. Test-only edits; the other 2920 passes
stand; both modules re-run green (34 OK). Render: standard flow,
job req_76dd3116401c (server restarted after a runtime restart
killed :8788), 62.08s, 17 shots, TECHNICAL_PASS /
CREATIVE_REVIEW_REQUIRED, Drive draft 1KgZTKjJEIXQuIJvhGJEg0DT4AvKUlW7u
(+QA 1EgHUpaOFdE03b98NlaQSp2Q0I1aH1nPi, manifest
1QbvlVqIToMmmtn04bqEgXH_zei9WsEH-, contact sheet
14w-ywGRLcDEPJsQkYr7-hcZRYjl0Zpjo, spec 1RWCMTF6Q1QOvC6gTV6sjnJPPNQFq0IEj).
Delivered-frame verification: subtitles 28 phrases max 30ch,
64px; spark pulse f20-24 (131/314/622/729/452) decaying; #1 grass
+ branching bare tree; #4 no claw; #11/#12 opposite viewpoints
of the same room; #3 bun fully visible; #0 stone clear of the
cheek. MAI CORRECTION 11:01 -- the R8 scores are DISTRUSTED as
inflated/lax vs RicksClips. The R9 tester brief is TIGHTENED:
absolute resemblance only, side-by-side frame evidence per
category, scores derived from the ABSENT trait list, no credit
for progress. Tester result pending at closeout write time.
Tester R9 (11:29, strict ruler): Camera 76, Character 82, Animation
74, Environment 60, Effects 66, Subtitles 84, Audio 72 -- drops are
recalibration, not regressions. Verified: R8-D1 (0 intrusions,
positive-controlled), insert claw, spark burst 13x + aperiodic, F9
(12/13 moved), subtitles + bun, Bé Nam gaze alive. NOT VERIFIED:
TOD -- identical-box gap 0.29 vs R8 0.28, #8 0px changed; the 0.329
claim used favourably-picked boxes and does NOT govern (frame-first
warning: the sky mechanism is correct in isolation but the sky is
barely visible in interior framings). Linh gaze weakest (0.95-2.48
px, happy arcs visually static in #14; telemetry-centred stds read
higher than fill-centroid stds -- visual strips govern). New:
R9-D1 #9 camera unmoved -- ROOT CAUSE: reaction shot inherits
camera_angle=over_shoulder from shared directive SC03_SH01, so the
OTS branch sets 28 deg and the azimuth==0.0 guard blocks
azimuth_side (probe-measured 28.0 deg); R9-D2 env/tod changes
barely visible at full-frame distance; R9-D3 Linh neck bar floats.
Round-10 order: (1) visible environment detail, (2) visible TOD
via wall/floor tint, (3) Linh gaze incl. happy arcs, (4) #9 angle
inheritance, (5) fingers (Mai's call) + neck bar, (6) dimensional
light, (7) pending Mai decisions.

## Round 10 (2026-11-15) -- tester's round-9 order, 6 items

### R10-1 environment detail (R9-D2)
Diagnosis: R9-6's grass texture and trait-led trees were correct in
isolation but barely visible at full-frame distance (fields 98.3%
identical to R8). The gap is GEOMETRY and sky dressing, not texture.
All in environment_v2.py; builders use ctx facade colours, so the
R10-2 tod bake flows through. (a) _sky_dressing: 3 hills + 4 clouds
for EVERY archetype (wired after extras, before negative
constraints; interior walls occlude them; rng consumed after the
builder so layouts are untouched; deterministic per seed). NO
sun/moon disc: light_direction always points from behind the camera
(frontal key for readable faces), so a visible sun would contradict
the rig. Hills are "blob" geometry -- a gable_prism hill read as a
pyramid in v2. (b) Treeline: 3 identical boxes -> 7 masses
(x -8.5..9.0, heights 0.8-1.6, widths 2.6-4.2, z -19) with 1-2
"canopy" blob crowns each (10 total, seeded). (c) _hedge rebuilt:
low core box (0.45x height, darkened) + 3 overlapping foliage blobs
(the old tall box + thin top read as a box with a disc lid); the
old {prefix}_hedge_top id is gone. (d) Bare trees: 2 upward twigs
per limb (40 total) break the signpost silhouette. (e) Road face:
texture_for_material gains "packed_earth" -> paint_plaster (the
road previously returned None -> flat tan strip). (f) Cave: 5
back-wall slabs + 6 side slabs (parented, 'overlaps' without a
parent fails validation) + 3 NARROW stalagmites (0.35 wide; the
squat version read as tents) + 2 round boulders; "boulder" joins
_BLOB_DOME_KINDS so boulders get the highlight cap (plain ellipses
read as voids). (g) Interior dressing: wainscot, dado rail, crown,
4 pilasters (avoiding windows/picture), 6 window mullions (v
measured from the TOP of the window). Visual verdicts at 100%:
village v1->v3 (twigs branch, road textured, hills rolling masses),
cave v2 (caps, spikes, stepped relief; remaining boxiness is
in-style low-poly), house (dressing + dusk warmth read immediately).
Tests: test_env_detail_round10 (8 OK). KNOWN NOTE: treeline crowns
use the leaf colour in every season, including bare/winter builds
-- the same standing as the hedgerows, which were already green in
bare builds. Whether the distant crowns read wrong in a winter
establishing shot is a delivered-frame question for the closeout
check, not a code assumption; bare-aware crown colour is recorded
as a follow-up, not fixed here.

### R10-2 tod wall/floor (R9 TOD not-verified)
Diagnosis: R9-5's sky response never reached delivered interior
frames (identical-box gap 0.29 vs R8 0.28; #8 0px changed) because
interior framings barely contain sky. Fix: interior_sky_response
generalized to tod_surface_response (same math; alias kept) and
baked into facade colours, roof and ground in build_environment
(right after the light_override loop, AFTER the trait blend; all
four spec uses replaced). Applies to all archetypes; the render-time
key tint remains as the direct-sun term on top. Measured on env
renders (identical boxes): forge wall R/B 1.542 -> 2.026 -> 2.400,
cave wall 1.640 -> 2.168 -> 2.614, house wall 1.460 -> 1.935 ->
2.352 and floor 2.278 -> 2.587 -> 3.501 (midday->afternoon->dusk);
dusk dims (forge wall lum 64->36). Tests:
test_tod_surfaces_round10 + test_tod_interior_round9 (8 OK).
Delivered-frame identical-box check (forge wall #3 f45, cave wall
#9 f44 vs R9 delivered) is owed in the closeout -- env-render
numbers do not govern.

### R10-3 Linh gaze (weakest in cast)
Diagnosis, three probes: (1) gaze PARAMETER std is nearly identical
for all three characters (0.021-0.024) -- the mechanism is even.
(2) Linh and Bé Nam both resolve default_expression -> 'surprised'
via interpret_expression; Ông Ba -> 'neutral'. Eye-size hypothesis
dead. (3) Eye-row centroid methods CONTRADICT per character
(telemetry centres inflate via head-yaw wobble; fill-centroid
underreads; narrow bands clip wide ovals). Visual strips govern:
at amplitude 0.05 the wander is near-invisible in stills for
everyone, worst for Linh's thin happy ARCS (little dark mass,
symmetric shape -- translation reads static). Fixes:
gaze_wander default amplitude 0.05 -> 0.08 (the R8 claim "std ~3px
reads as living eyes" was refuted by R9 strips); ARC_GAZE_BOOST =
1.5 in _draw_face's arc branch (eye_h <= 0.6): the arc translates
by 1.5x gaze on both axes, brows stay on the unboosted line, ovals
unboosted, zero gaze reproduces the old drawing exactly.
Mutual-gaze convergence untouched. Tests: new
test_gaze_arcs_round10 (clean band y in [-0.24r, 0], eyes only --
brows/mouth mass dilutes the centroid and failed the first version
at ratio 0.247) + re-derived test_gaze_wander_round8 (amplitude
pins 0.05->0.08, band widened to x +/-0.80r, y [-0.25r, +0.20r];
the old band emptied on Ông Ba's arcs and clipped Bé Nam's ovals).
13 OK with the angle tests. Strips: r10_gaze_faces_s9/s14 before
and after.

### R10-4 #9 angle inheritance (R9-D1)
Diagnosis: delivered shot #9 (reaction, directive SC03_SH01) had
viewpoint_azimuth_side -1 but camera_angle "over_shoulder"
inherited from the directive it shares with exempt OTS shot #8.
viewpoint_for_shot's OTS branch sets azimuth +/-28 deg; the flip
guard (azimuth_side set AND azimuth == 0.0) then blocks the side.
Probe-measured executed azimuth: 28.0 deg, identical in R8 and R9.
Leak site: plan_shots' line loop applied the directive angle to ALL
segments including progression segments (seg_idx > 0). Only
over_shoulder blocks the flip (#2/#6 inherited high_angle,
elevation-only, and flipped fine). Fix: a progression segment is a
NEW shot by cut -- it keeps elevation-only angles but never
inherits the azimuth-naming OTS angle (falls back to scene_angle,
else None). The R9-7 comment block was corrected (it had falsely
claimed no scripted angle names an azimuth). Trap: the first edit
matched the seg_directive loop's entry first (2 locations) and was
reverted; verified by grep. Verified: fresh plan_shots reproduces
the 17-shot plan with #9 at -18.0 deg, #2/#6 high_angle + -18 deg,
#15 side 2 -> 36 deg; fresh-plan _render_shot probe of #9 executed
azimuth -18.0 deg, camera [-3.08, 2.0, 5.07]; frame read (cave from
the opposite side). Tests: test_angle_inheritance_round10 (5) +
staging_variation (18 OK).

### R10-5 neck bar (R9-D3) -- fingers NOT touched
Diagnosis: the scarf was an axis-aligned horizontal bar, 1.24r wide,
centred 1.08r below the head centre -- a hairline gap under the chin
at centre, worse off-centre and under lean, ends sticking 0.62r
past a ~0.3r neck: a hovering plank. Fix: band centred 0.98r along
the head->shoulder axis (head circle overlaps its top edge, no
gap), half-width 0.40r, half-height 0.10r, corners computed
perpendicular to the head->shoulder axis (tilts with a lean;
upright case reduces to the same rectangle). Drawn after torso,
before head (unchanged). Tests: test_scarf_round10 (2 OK: upright
span < 0.95r, both ends within head_r+3 upright AND at lean 0.35,
PCA tilt > 0.12 rad under lean). Visual check read (band tucks
under the chin, tilted with the lean). FINGERS: deliberately NOT
touched -- still Mai's open decision.

### R10-6 dimensional light (pool; debris + wash deferred)
Diagnosis: the halo is a flat 2D sticker; light reads as 3D when it
lands on a surface. Fix: paint_light_pool in lighting.py -- the
halo's 48-ring gradient squashed into a floor ellipse (vertical
squash 0.38), centred on the ground line below the source, radius
x1.6, peak alpha 0.55 x intensity x 0.6 (bounced light, dimmer than
the halo). Pixel-space records only (raises on world, mirroring the
halo). Wired in _build_frame's main glow block after each
paint_energy_glow (held + burst); ground_y from a closure taking
the ground line of the character nearest the source in x (burst
records carry no holder). Deferred/insert pass: pools NOT painted
(insert crops rarely show the floor). Verified: probe shot #3
floor-band R/B 1.18 (no glow) -> 1.42, lum 84->105 at f55 (burst +
held + pool) -> 1.19 at f70; frame read (warm pool on the floor
around the anvil, wall glows, sparks fly). Tests:
test_light_pool_round10 (4 OK). DEFERRED, recorded as remaining:
burst debris with landing/persist (sparks still vanish after 12
frames); character palette wash (deliberately NOT done -- R2-F1
established the halo must not bleach the cast; the pool lights the
floor the cast stands on instead).

### Closeout (2026-11-15, in progress)
Full suite 2945 tests in 1515.6s, FAILED (failures=5) -- ALL stale
pins from R10 behaviour changes, each re-derived from the mechanism
with test-only edits, no production code changed: (1) hedge len
2 -> 4 (core + 3 lobes, R10-1). (2) Bolt-glow x bound 480 -> 768
(pool rx 1.6 x 240px record; observed 752). (3) Bolt-glow y bound
480 -> 640: the first re-pin missed that the pool sits BELOW the
halo (ground_y 479 vs source_y 264.5), so the union spans
halo-top to pool-bottom; spy probe r10_glow_probe.py measured the
records (R 240, intensity 1.0) and predicted the union
x 553-1321 / y 24.5-624.9 (768 x 600px) with the measured diff bbox
strictly inside on all four sides. (4/5) Branch 20 -> 60 (20 limbs
+ 40 twigs, R10-1) in both bare tests, and the canopy guarantee
restated to its meaning: 0 TREE canopies + 10 treeline crowns in
bare builds, 26 = 16 tree + 10 treeline in leafy builds (the old
global canopy==0 pin predates the treeline-crown family). The other
2940 passes stand; the 3 affected modules re-run green (116 OK).
Render / Drive / tester: STALE-SERVER TRAP, caught by frames. The
first R10 job (req_804d3a408559) rendered with R9 code: the server
process dated 11:00:54, before all R10 edits (11:39-11:57), and all
1478 frames hashed identical to R9 (Linh's scarf still the wide
plank). The server was restarted (PID 28060, 12:37:04) and the
standard flow re-run: job req_f28d511157dc, 62.08s, 17 shots,
TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED, script hash 1fe762f0.
Drive (TEST folder, verified by listing): draft
1uIiwykuBsssum5MPfivCcl6NDL4TsJV0 (41,608,868 bytes), QA
1AYpVxLCpOJlMa_TkMYd905pj1RVMKW5U, manifest
15rUsO2xc2oJC2qVuRZW7-_8BmB09DxEg, contact sheet
1nvwZzofqIFWKesnCXOvxZPuJg_uxzakO, spec 1dg8I6dvMSRHsle6_Vdae-EZXbOEgyo_K.
The stale job's uploads (12:35) remain as harmless duplicates --
never report them as R10. LESSON: restart :8788 after ANY code edit
before a closeout render; verify by frame hash, not by HTTP 200.
Delivered-frame verification (fresh job vs R9, identical boxes):
forge wall R/B 1.483 -> 1.538, cave wall 1.821 -> 2.240 (dimmer +
warmer), gap 0.338 -> 0.702; forge floor bake-only (f10/f30)
1.448 -> 1.508, pool spike f45 1.930 / f55 2.108, released f70
1.508 (bake and pool separated); #9 viewpoint flipped (91.9%
changed, frame read: opposite side, slabs + capped boulder);
scarf narrow + tucked in #3/#9/#11/#14; hedges lobed, twigs,
road texture, interior dressing + mullions read at full frame
(sky dressing mostly out of #1's framing -- honest limit); gaze
arcs move in the zoomed delivered #14 strip (subtle at full-frame
distance); end card pixel-identical (no unintended change).
Tester R10 (strict ruler): DISPATCHED, SCORED 2026-11-15 12:59.
Scores: Camera 78, Character 84, Animation 77, Environment 67,
Effects 70, Subtitles 84, Audio 72. Nothing >=90. ALL six R10 items
VERIFIED on delivered frames with independent boxes/methods (TOD
gap 0.325 -> 0.646 box A; #9 91.9% changed; Linh gaze std 0.95 ->
2.81, strips govern; env detail reads at full frame; pool spikes
only f45-f60; scarf 1.45r -> 0.95r, gap closed). Holds re-checked.
ONE new finding: R10-D1 (mild) -- sky dressing mostly OUT of #1's
delivered framing; horizon still a flat wall. Scorecard:
round2/tester/loop01_r10_scorecard.md; probes r10_probes/.
Round-11 order (tester): (1) distant background VISIBLE in #1
framing; (2) background richness toward photographic; (3) stronger
TOD; (4) burst debris + light play; (5) gaze readability at
full-frame distance; (6) Mai decisions only (pacing/BGM/fingers).

## Round 11 (2026-11-15) -- tester's round-10 order, 5 items

R11-1 ESTABLISHING ELEVATION CAP (R10-D1). Root cause: shot #1
declares explicit camera_angle high_angle (32 deg), which beat the
establishing eye-level default; with fov 46 the whole frustum pitched
below the horizon, so 0 px of sky reached the delivered frame (the
R10 sky dressing itself was fine -- env-only renders showed it). Same
defect in #5. Cap probe (r11_cap_probe.py, 32/18/15/12 deg): sky band
0/220/260/300 px; 18 deg clipped cloud tops, 15 deg held them fully.
ESTABLISHING_MAX_ELEV_DEG = 15.0 (camera_planner.py) + elevation_for_
angle() + viewpoint_for_shot(..., elevation_deg=None) (finite override
replaces the table elevation and disables the eye_level legacy-exact
branch; non-finite ignored). product_renderer.py: cap block in
_render_shot right after the map-frontal rule (establishing only,
skipped when _map_frontal); _fit_radius_scale and both
viewpoint_for_shot calls thread elevation_deg; result dict gains
camera_elevation_deg / _requested_deg / _capped; _camera_limitation
gains an "establishing elevation cap" elif (requested angle still
recorded as camera_angle_requested). Tests: test_establishing_cap_
round11.py, 15 OK (legacy exact (0,2.0,4.8) preserved; #1/#5 capped;
#2 reaction untouched at 32 deg; end card untouched). Delivered
probe: #1 sky band 280 px (R10: 0), frame read (sky, clouds, hills,
treeline, cottage). NOTE: motioncanvas_spec.py has its own angle
resolution (~line 708) -- cap NOT applied there (follow-up; Motion
Canvas path unverified on this VM). camera_accounting planned poses
may still report uncapped values -- _render_shot result fields govern.

R11-2 SURFACE RICHNESS. Diagnosis: texture seeds already differ per
element; the "repetitive flat" read is a SCALE problem (variation too
fine, dv~0.12, 1-2 px grain, at full-frame distance). Lever = large-
scale tonal structure. paint_textures.py: paint_brick per-row value
band random-walk [0.86, 1.08] + jitter dv 0.18 + 3% patched bricks;
paint_plaster blotches alpha 28, r 25-140 + vertical light falloff
(white top <=16 fading by 35%, black bottom <=24 from 60%);
paint_grass large clump blotches (r 40-110, alpha 20, dv 0.20) and
hard alternating bands replaced by smooth sinusoidal row modulation
(alpha = 7*(1+cos(pi*(y-1.5*band_h)/band_h))) after the hard bands
were frame-REJECTED on light fields; paint_rock facet dv 0.22, edge
factors 1.35/1.28/0.55/0.62; paint_stone (forge walls/floor are stone,
not brick -- first re-render was byte-identical and caught it) row
band walk + jitter dv 0.14 + 5% dark blocks. Hills: new
_BLOB_HILL_KINDS + _draw_hill_blob (kind was in NO blob set, drew as
a flat ellipse); first version (strata + streaks) frame-REJECTED as
towers; rewrite = 20-slice smooth vertical gradient (tone 1.22 ridge
-> 0.80 base) + flank shadow ellipse + rim arc (195-345 deg, tone
1.35) + outline. Measured: brick row-mean std 7.74, plaster std
14.70, rock std 7.81. Tests: test_surface_richness_round11.py,
48-62 OK with paint_textures/scene_richness. Frames read: #1 hills
shaded terrain, fields soft rolling rows; #5 stone per-block
variation + course banding at full-frame distance. Treeline NOT
reworked (R12 candidate: foliage face texture).

R11-3 STRONGER TOD + ROOM-WINDOW GLASS. Diagnosis: render-time key
tint was already full-strength; only the bake was weak. lighting.py:
tod_surface_response tint 0.5+0.5s -> 0.30+0.70s; brightness clamp
[0.55, 1.10] -> [0.50, 1.10]; palette suns whitened/strengthened
(midday (255,253,246) so noon near-identity survives -- R9 pin <=3/
channel holds; afternoon (255,214,150); dusk (255,178,105)). Function
level: dusk-midday R/B gap 0.325 -> 0.65. Delivered probe (#11 dusk,
identical boxes): (700,150,1100,300) R/B 1.297 -> 1.350, lum 138.1
-> 135.0; (300,150,600,300) 1.221 -> 1.263, lum 127.4 -> 124.8;
frames read warmer/dimmer but still subtle at a glance -- motivated
the glass fix. R11-3b: interior windows showed FIXED (170,195,220)
at every hour; build_environment now captures the PRE-override
outside sky and sets ctx["room_window_color"] = blend(sky_top,
sky_bottom, 0.65) (dusk (181,139,120) pink-orange, midday ~(166,202,
236), night (39,55,83)); facade window_color untouched. Tests:
test_tod_strength_round11.py (TestTodSeparation 7 + TestRoomWindow
Glass 3; the glass filter first matched R10 mullion ids -- fixed to
exact ids room_win_0/1) + R8/R9 tod suites: 52 OK.

R11-4 BURST DEBRIS. environment_v2.py: _DEBRIS_LIFETIME 44,
_DEBRIS_COUNT 6, _DEBRIS_GRAVITY 0.02, _DEBRIS_GROUND_Y 0.02.
debris_positions(el, age_frames, strike_index) -> (pos, cool_frac,
landed): seeded per fragment, ballistic arc, lands ~14-17 frames at
the anvil centre, sticks, [] outside [0, 44). _draw_debris: hot->
ember colour fading to dark (60,40,30) by cool_frac^2; landed +
cool<0.6 paints a squashed floor glow (3 nested discs blended toward
the sampled floor tone); white core when cool<0.4. _draw_sparks gains
a debris branch gated on extra["debris_age_frames"] (no keys -> no
debris, static renders unchanged). product_renderer.py: second
newest-first scan over _strike_moments sets the debris keys for
0 <= age < 44. Tests: test_debris_round11.py -- position/determinism
tests pass; the drawing tests first failed on a MASK bug (hot debris
B~152 fails a B<130 warm mask) and were rewritten as pixel-diff vs
the debris-free render (ambient streaks identical, so the diff
isolates debris exactly). Delivered probe (#3): floor-band warm
pixels f40 979 (R10: 96), f50 371 (228), f60 60 (60, expired);
frame read: ember glows at the anvil base, small but present.
Reflection/volumetrics/shadow play NOT done (follow-up).

R11-5 SACCADIC GAZE DWELL. R10 wander (amplitude 0.08, continuous
sine drift) verified alive in 2x strips but subtle at full frame:
continuous drift smears at 24 fps. gaze_wander now samples-and-holds
the sine blend: 0.25 s fixations + 0.08 s smoothstep eased saccades
(~2 frames), amplitude 0.08 -> 0.10, per-seed time offset
(0.037 * seed % 7) desynchronises characters sharing one shot clock.
Bounded (interpolation between bounded values), zero-mean, no
teleport (max frame step <= 0.11). R8 unit pins re-derived from the
mechanism (bound/mean scale with amplitude). Tests: test_gaze_dwell_
round11.py (8) + test_gaze_wander_round8.py (6, incl. on-shot spy +
pixel tests): 14 OK. Strip verification (#14 Linh arcs): first strip
showed WALL -- staging head coords used without the frozen-crop
mapping; rebuilt with the R8 mapping (crop_rect -> 1920x1080). 1x
strip read: arcs sit at clearly different positions across cells
(f5 low-centred, f25/f45 high-right, f65 low-centred, f80 mid-right)
-- fixations read as distinct looks without zoom.

SUITE: 3001 tests, OK (1247.8 s), zero failures -- no stale pins.
Server :8788 was DOWN at closeout (runtime restart); fresh server
started 13:40, HTTP 200, loaded R11 code (no stale-server incident
this round).

RENDER + TESTER (R11). Job req_112d2037105e, standard flow
(validate/analyze/preflight PASSED, 17 checks), 62.08 s, 17 shots,
TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED, script hash 1fe762f0.
Drive TEST folder: draft 1j23t3ENMw5FtTcimvbDiJ_Mtr0RCICmS
(41,318,201 bytes), QA 1K13w998VuTNBRQWkkEut8GOUwhxdAMcS,
manifest 1VvutJN4p95gh71sLGfrI7T7yDGf9fA1F, contact sheet
1x8a7hGo5Pii09g7-lpuunSKjvHSz4Njy, spec 1TS33pqjN4gOTkNVnBqIIGk2ph6-
Sxfpu. Frame-hash vs R10: 1406/1478 differ, shot_016 (end card)
identical -- fresh R11 code confirmed. Delivered-frame verification
(ATLAS, identical boxes): #1 sky 260 px (R10: 0), frame read (sky,
clouds, hills, treeline, cottage, subtitle clean); #11 TOD R/B
1.350/1.263 vs R10 1.297/1.221, dimmer; #3 debris f40 979 vs 96,
expired f60; delivered #14 strip reads distinct fixations.
Tester R11 (strict ruler), SCORED 2026-11-15 13:57. Scores: Camera
79, Character 84, Animation 78, Environment 72, Effects 72,
Subtitles 84, Audio 72. Nothing >=90. Claims 1-4 VERIFIED with
independent methods (sky 260 px all samples; richness reads at full
frame; TOD gaps cave-forge 0.646 -> 1.130, dusk-forge 0.831 -> 1.445,
window glass R/B 1.051 -> 2.033; debris +924/+883/+949 px f35-45,
zero by f60). Claim 5 PARTIAL: wander larger on all 13 tracks (Linh
#14 std 2.81 -> 3.23, method calibrated) but the dwell HOLD structure
is NOT verified in pixels (R11-D1, mild): no hold signature in the
centroid series, median step rose 0.92 -> 1.24 px; ovals read as
distinct looks, arcs remain subtle. Head sway confounds the centroid
method -- R12 needs a sway-compensated method or larger excursion.
All holds re-checked (viewpoint, scarf, intrusion 0 px, insert,
burst gating, wall MAD 0.0, subtitles, audio identical to R10;
pronunciation UNVERIFIED). NEW: R11-D2 (mild) distant layer
primitive -- smooth dome hills, flat-blob clouds. Scorecard:
round2/tester/loop01_r11_scorecard.md; probes r11_probes/.
Round-12 order (tester): (1) background richness toward
photographic; (2) stronger TOD toward reference-strength palettes;
(3) dimensional light play; (4) gaze dwell pixel verification /
larger excursion; (5) Mai decisions only (pacing/BGM/fingers).

## Round 12 (2026-11-15) -- tester's round-11 order, 4 items

R12-1 LAYERED DISTANT BACKGROUND + FOREGROUND FOLIAGE (R11-D2).
The dossier's environment trait is three depth layers: blurred
foreground, characters midground, distant city/towers/clouds.
Ours stopped at one hill row + flat-blob clouds. environment_v2.py:
_sky_dressing gains a FAR ridge row (4 sky_ridge_ blobs, z -30..-34,
haze 0.45-0.60 toward sky_bottom, tops clearing the near row in
world units -- distinct ids so the round-10 sky_hill_ pins hold);
_new _distant_skyline: 4 gabled houses + 1 tower with spire at
z -20..-24, hazed silhouettes from the archetype palette, wired
after the dressing so negative constraints apply (kinds carry
distant/house/tower tokens); new _fg_foliage: 2 dark leaf blobs
(kind canopy, layer FG) at the upper frame corners for the
round-1 blurred-FG pass (radius 6.0, already wired in the product
flow but almost never firing: outdoor locations carried 1-2 FG
elements). Gated to open archetypes (_ENCLOSED_ARCHETYPES: CAVE,
FORGE, INTERIOR_GENERIC). Sizing history: the first foliage
sizing (centres y 2.8-3.6, up to 3.8x2.8) covered a quarter of
the frame per side and read as voids -- frame-REJECTED; the
second (y 3.4-4.2, 2.2-3.0 x 1.6-2.2) reads as a soft corner
fringe. The first skyline sizing (h 1.2-2.0) hid every house
behind the treeline -- raised to h 2.2-3.2. The FG tests use the
R11-capped establishing camera: edge-framing elements are
off-frame for the close legacy camera (the pre-existing fenceFG
pattern). Floating validation: foliage carries a suspension
reason (overhanging branches). Tests: test_distant_layers_
round12.py (7). Frame read (#1 probe): layered ranges, skyline
silhouettes above the treeline, blurred corner fringe.

CONSTRAINT PLURALS (found by R12-1 tests): the whole-word token
matcher never matched plural constraints ("no houses" vs kind
distant_house -- the trailing "s" breaks the word boundary), so
the documented "no clouds"/"no houses" behaviour silently matched
nothing. _CONSTRAINT_SYNONYMS gains houses/clouds/towers/hills/
windows -> singular tokens, same phrase mechanism as the
Vietnamese entries.

R12-2 STRONGER TOD PALETTES. Diagnosis: the dusk sky gradient
was already strong in the palette, but Loop-01 has no outdoor
dusk shot -- the tod evidence is interior-bound, and the lamp
wash (fixed falloff) erased the bake contrast in dim rooms while
the shaded window glass read darker than the wall. lighting.py:
dusk warm sky (74,78,138)/(240,152,92), dusk neutral bottom
(214,158,118), afternoon warm bottom (240,214,170). environment_
v2.py: _tod_point_light scales falloff_k by 0.5/ambient clamped
[1.0, 2.5] (lamp/torch/forge pools stay local as rooms dim;
positions/intensities/colours untouched; archetype specs never
mutated). _draw_box_element: material "glass" draws UNSHADED --
a pane depicts sky/lamplight, never a shaded surface (the shaded
dusk glass (182,126,108) had muted to muddy brown). Tests:
test_tod_palettes_round12.py (5, incl. a render-level glass test).
Frames read: #11 window glass glows pink, room reads evening;
outdoor dusk env render reads sunset at a glance (purple zenith,
orange horizon). Identical-box wall R/B moved slightly DOWN
(1.350->1.335) because the lamp wash tightened -- the dusk read
now comes from the glass + the light gradient, not wall warmth.

R12-3 WINDOW LIGHT POOLS. Bright glass windows emit point lights
(id window_light_<win>, position 0.5 m in front of the pane,
colour = pane colour, intensity 1.2, falloff 0.06), computed
after negative constraints so a dropped window leaves no orphan
light. Dark glass (mean < 80) emits nothing, preserving the day
pins for street archetypes. Window lights bypass the tod falloff
scaling: the window IS the time-of-day light. First sizing
(0.5/0.12) moved the delivered floor by <1 level -- invisible;
the stronger sizing reads +11.9 R under the window, +14.5 R on
the rug, +2.8 far-left (gradient, not wash). Pin re-derived:
test_scene_richness lamp test count 1 -> 3 (lamp first, still
matching the shade; two window lights after). Tests:
test_window_lights_round12.py (4). Frame read (#11): warm rose
rug, gradient of evening light across the room. Reflections /
volumetrics / long cast shadows NOT done (follow-up).

R12-4 SACCADIC SNAP (R11-D1). The dwell hold structure was
re-measured on the R11 #14 probe with per-frame head centres
(sway-compensated, r12_gaze_hold_probe.py): median step 1.36 px,
17/85 steps < 0.5 px, longest run 4 frames -- the dwell does NOT
survive to pixels even sway-compensated, and a tight eye-only
band was worse (blinks + head rotation empty the band). R11-D1
is not a method artifact: head sway + speech + blinks move the
eye centroid ~1.3 px/frame, swamping the 2-frame eased saccades.
Fix: _GAZE_EASE_SEC 0.08 -> 0.04 (a real saccade takes 20-40 ms:
the jump lands in one frame and exceeds the noise floor) and
default amplitude 0.10 -> 0.12. No-teleport bound re-derived
from the mechanism: one frame may carry a full fixation change
(<= 2 * amplitude = 0.24), never more. R8/dwell pins re-derived
(bound/mean scale with amplitude). Tests: dwell + R8 modules
14 OK. Strip read (#14, 1x): arcs at clearly distinct positions
across cells. Whether R11-D1 closes is for the tester to judge
on the delivered render, not claimed here.

R12 CLOSEOUT (2026-11-15). Full suite 3017 tests, 2 failures,
both re-derived pins (no production-code change after the run):
canopy count 26 -> 28 (the 2 FG foliage canopies, split pinned)
and the hill-gradient test, which sampled a near hill's cap
point now legitimately occluded by a skyline silhouette --
rewritten to sample each hill in isolation via exclude_ids.
Targeted re-run of the 7 affected modules: 49 OK. Server
restarted fresh 14:33 (stale-server trap: the old process held
R11 code). Standard-flow job req_e07ea01471d1, 62.08 s, 17
shots, TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED, script hash
1fe762f0... Drive draft 1R6mp75NG90dDr-Y1jtt6LQ68LBF1hXpn
(41,548,512 bytes). Frame hash vs R11: 1406/1478 differ, end
card identical (fresh code). Delivered verification: #1 layered
ridges + skyline + FG fringe read (sky-band metric 260 -> 120 px
is a metric artifact: the upper band now holds ridges/foliage;
the frame read governs); #11 walls warmer (R/B 1.376/1.291 vs
1.350/1.263), floor pools +10.7/+11.3 R with flat far-left,
pink glass reads; #3 debris counts identical to R11; no
skyline leaks in forge/cave/house; #14 gaze excursions distinct
in the delivered strip. Tester scorecard: round2/tester/
loop01_r12_scorecard.md.

## Round 13 (tester R12 order)

R13-1 richness WITHIN layers (R11-D2, R12-D1). (a) FG foliage
becomes branch + jittered lobes (the _tree treatment): a bark
limb silhouetted at the cluster's lower edge plus 3 tone-jittered
canopy lobes per side, clustered inward so validate_fg_composition
still passes every element. (b) Hills: seeded silhouette skew
(per-side half-width 0.82-1.0) + varying flank side in
_draw_hill_blob; the rim/outline follow the skewed silhouette.
(c) Skyline: chimneys + windows per house, one tower window;
panes sit high (0.8 h, above the treeline), material "glass"
(unshaded, bright), lit warm at dusk/night (ambient < 0.40),
dark by day; kinds carry house/tower/window tokens so "no
houses"/"no towers"/"no windows" drop each part with its
parent -- this also FIXED a pre-existing R12 defect where "no
houses" left floating roofs (roof kind was token-less
gable_roof; now house_roof/tower_spire). The window-light rule
needs kind "window" exactly, so skyline panes emit no lights
(pinned). (d) Fields: grass texture rows strengthened (alpha
7 -> 16) + tufts planted along row centres (crop rows). (e)
Foliage blobs: radius-modulated bumpy silhouettes (two seeded
harmonics, +-16%) instead of perfect discs; lobes re-bounded
inside the concave dips. Verified on the #1 probe: branch
silhouetted in the corner, bumpy crowns, chimneys + windows,
skewed hills, faint crop rows; and on a dusk env render
(zoomed): lit windows glow on all four houses + the tower.

R13-2 time-of-day toward reference strength (R2-V4, gaps
stalled R11->R12 because round 12 never touched the bake
curve). tod_surface_response: tint 0.30+0.70s -> 0.20+0.80s,
plus a SKY BLEND toward sky_bottom when the sky is coloured
or dark (driver = saturation + darkness, zero for pale
daylight; up to 30%; skipped when the spec carries no sky, so
the white-sun identity stands). GREY bake: midday R/B 1.03,
morning 1.18, afternoon 1.49, dusk 2.10 (gap 1.07, was ~0.65);
night-cold 0.68 blue-dominant. Verified on the #11 probe:
walls R/B 3.05->3.45 / 2.58->2.92, pink-orange at a glance,
glass unchanged.

R13-3 cast shadows (dimensional light play beyond one room).
lighting.cast_shadow_spec: a tapered ground-plane quad from
the feet along the light's ground direction, length =
height * spread capped at 2.2 heights, None for high sun.
Characters: drawn under the contact ellipse in
_draw_character_shadow (outdoor archetypes only). Elements:
tall (>1.5 m) grounded outdoor elements cast on the shared
shadow layer in render_environment. Verified: spec geometry
pinned; dusk render test (exclude_ids) proves the quad
darkens its ground patch; #1 probe shows shadows stretching
right of both characters' feet; dusk env render shows element
shadows (subtle at alpha 0.30 over dark ground). DEFERRED:
flame/torch flicker -- the background is static per shot, so
per-frame pool flicker needs a background re-render pass;
not attempted this round.

R13-4 gaze arcs (R11-D1 narrowed to the arcs). The closed-eye
arc is now a sheared polyline: the apex moves ARC_SHEAR (0.8)
x gaze relative to the ends, so the shape leans toward the
look direction instead of translating symmetrically. Pinned:
apex-ends differential 0.0 px at gaze 0, 8.5 px at gaze 0.12.
Verified on the #14 probe strip (telemetry head centres do
NOT match probe staging -- the strip was built from a visually
located head box): arcs lean/rise/fall distinctly across
cells. Dwell verification on delivered pixels is the tester's
call.

### R13 closeout (scorecard loop01_r13_scorecard.md, probes r13_probes/)

Suite 3041 OK. Job req_2bf9db5b8327 (62.08 s, 17 shots,
TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED), Drive draft
127OqiDMABxRr6U2vzlzAUajnKV0Rpi3e. Frame-hash vs R12: 1406/1490
differ, end card (84 frames) identical. Fresh server PID 19175
(started 15:29, after all edits).

Tester STRICT: Camera 79, Character 84, Animation 81 (+2),
Environment 78 (+3), Effects 74, Subtitles 84, Audio 72 --
nothing >=90. R13-1 VERIFIED with limits (left FG branch reads;
right corner still blob-like; hills still domes in kind; crop
rows faint at full frame; sky openness unchanged 0.330 vs
0.335; dusk-lit skyline windows UNVERIFIABLE -- no outdoor dusk
shot, R13-D2). R13-2 PARTIAL (dusk R/B 3.03->3.43, dusk-forge
gap 1.55->1.83, but cave-forge FLAT 1.12 because the bake warmed
the midday control too; reads warm terracotta evening, not
pink-orange sunset with a large sun). R13-3 NOT VERIFIED: no
cast-shadow quad on ANY delivered outdoor frame (diff maps
empty below the treeline; the dark ellipse by Linh's feet is
identical in R12 -- pre-existing ground content, NOT a shadow;
ATLAS's probe reading was wrong, the frame-first rule caught
it). R13-D1 filed. Dossier nuance: character cast shadows are
NOT a reference trait (soft flat shadows only) -- R14 targets
BACKGROUND light play instead. Flicker still deferred. R13-4
VERIFIED: R11-D1 CLOSED (arc apex-vs-ends differential std
0.38->2.47, max lean 8.19 px, 10-frame visual hold + blink;
residual: shape series drifts + snaps, not flat holds + snaps).
All holds re-checked (viewpoint flip, scarf 0.95r/+5 px,
intrusion 0 px, wall MAD 0.0, debris within 8 px, subtitles
byte-identical, voices byte-identical, levels -1.5/-22.3 dB).
R12-D2 still open. Pronunciation UNVERIFIED.

R14 order (tester): (1) dimensional light in the BACKGROUND
(sun/moon, volumetrics, reflections, environment shadow play --
verified on delivered pixels, not isolated renders; do NOT
chase character cast shadows); (2) TOD toward reference
strength, SELECTIVELY (do not warm the midday control); (3)
richness continued (hills beyond domes, clouds beyond blobs,
right FG branch, fields with visible relief); (4) flame/torch
flicker; (5) arc step-structure (flat holds + snaps, probe4c
method); (6) coverage -- a future loop script with an outdoor
dusk shot.

## Round 14 (tester R13 order)

R14-1 SELECTIVE TOD. Root cause of the flat cave-forge gap
(R13 §2): the R13 sky blend reads light["sky_bottom"], but by
the time the facade/roof/ground bake runs, the interior
override has REPLACED sky_bottom with a dark warm backdrop
(forge (64,48,40) -> response), so the blend fires at 30%
toward dark-warm at EVERY hour including midday (forge wall
+0.129 R/B). Fix: tod_surface_response takes an optional
sky_rgb (default: the spec's sky_bottom); the facade/roof/
ground bake passes the OUTSIDE sky captured before the
override mutation. The interior-override computation itself
already uses the palette sky (it reads sky_bottom before the
mutation lands) and is untouched. The tint curve stays: the
midday sun is near-white, so midday returns to ~identity once
the blend source is correct; dusk keeps its strength (its
outside sky is pink-orange).

R14-2 SUN/MOON. The R10 "no sun disc" decision (frontal light
=> sun behind camera) is revisited: the dossier's defining
dusk trait is a LARGE sun, and stylised animation shows the
disc regardless of the key direction. A screen-space disc +
glow in render_environment, outdoor archetypes only, drawn
right after the sky gradient (clouds/hills pass in front):
size/colour by tod (dusk large warm, midday smaller pale,
night a pale moon), horizontal position seeded per package.
The key rig is untouched (faces stay front-lit).

R14-3 SHADOW PLUMBING (R13-D1 root cause). _build_frame
passes bg_scene.lights.key to _draw_character_shadow -- but
Scene25D is built WITHOUT lights, so that is the DEFAULT
LightRig key (0.35,-1.0,-0.3), elevation 0.92, spread 0.087:
every character cast spec returns None (154/154 logged calls
in the #1 probe). Fix: pass rig_for(_env_pkg["light"]).key --
the same rig render_environment uses -- with fallback to the
scene key when there is no env package. The contact ellipse
offset gets the true light direction too. Element quads DID
return specs but read as nothing: thin foreshortened slivers
at 0.30 x 0.5-0.8 alpha under a blur-4 pass. Fix: cast quads
go on their own layer (blur 2, alpha floor for BG) so the
directional shadow survives as a coherent darkening; verify
on DELIVERED frames via diff maps this time (the R13 failure
mode). Per the dossier, character quads are NOT tuned for:
soft flat contact shadows are the reference trait; the
element/background shadow play is the target.

R14-4 RICHNESS CONTINUED. (a) Far ridge row becomes PEAKED:
sky_ridge_* elements carry extra ridge=True; _draw_hill_blob
draws a seeded multi-peak polygon + rim when flagged, domes
otherwise. (b) Clouds: flat-bottomed underside (trapezoid
shade band with a straight base) + larger top bumps. (c) FG
right corner: the R13 branch hides inside the canopy's
projected silhouette on the right (verified on the delivered
#1 crops: left branch silhouetted, right invisible). Branch
drops to the canopy's lower edge and extends further inward
so it protrudes silhouetted on BOTH sides. (d) Fields: row
modulation alpha 16 -> 24 (pins re-derived).

R14-5 FLAME FLICKER (deferred from R13). Follows the sparks
precedent, no bg re-render: fire-kind elements join the
animated exclusion list; _build_frame draws them per frame
via a new _draw_flames with a deterministic flicker function
(3 incommensurate sines, ~7-13 Hz): flame scale/brightness
pulse + halo alpha pulse + a per-frame warm floor glow under
the flame (same flicker value), so the light plays on the
floor too.

R14-6 ARC SHEAR 0.8 -> 1.0. The gaze value is already flat
holds + snaps (gaze_wander sample-and-hold); the shape-series
drift is head-sway modulation (~1-2 px). Raising the shear
lifts the gaze signal above that floor. Arc-only, no gaze
system change; keep only if the #14 strip still reads
naturally.

### R14 implementation

R14-1 Selective TOD (lighting.tod_surface_response + the
environment bake). The R13 sky blend read light["sky_bottom"]
AFTER interior overrides replaced it with a dark warm
backdrop, so the blend fired at 30% toward dark-warm at every
hour (midday forge +0.129 R/B, cave-forge gap flat). The
function takes an optional sky_rgb; the facade/roof/ground
bake and the cloud-white computation pass the OUTSIDE sky
captured before the override mutation. GREY bake unchanged
(midday 1.032, dusk 2.097); forge midday returns to the plain-
spec value; forge dusk keeps R/B 2.46. Tests:
test_selective_tod_round14.py (4).

R14-1b Blend gating (suite fix, same round). The outside-sky
blend made the forge ground BRIGHTER at dusk than at midday
(dusk sum 191 vs midday 186: the dusk-pink blend outweighed
the dimming tint), breaking the R10 "dims at dusk" pin --
enclosed surfaces cannot see the sky, so blending them toward
any sky is unphysical. tod_surface_response gains
blend_sky=False; the bake passes it for enclosed archetypes
only (outdoor archetypes keep the outside-sky blend).
Delivered palettes now: forge ground 186 -> 118 midday ->
dusk, facade R/B 1.17 -> 2.14; cave R/B 1.28 -> 2.36; house
1.31 -> 2.40. Enclosed warmth comes from the point lights at
render time. (First cut shadowed the module _blend helper
with a local of the same name -- renamed _blend_sky.)

R14-2 Sun/moon disc (environment_v2.sun_disc_spec +
_draw_sun_disc, called from render_environment). Screen-
space, outdoor archetypes only, drawn after the sky gradient
(clouds/hills pass in front, the ground loop clips below the
horizon). Placement: the most open sky by projecting BG/MG/FG
occluders through the shot camera (_sun_clearance_top, 32
columns), seeded preference breaking near-ties; the whole
disc stays in frame. Radius by tod: dusk 0.055W (LARGE),
morning 0.038W, night a pale moon 0.030W; halo of 3 blurred
rings. Two failed placements first (fraction-of-horizon and
upper-sky seeding both hid the disc behind hills/clouds; the
clearance map fixed it). Verified on env renders: dusk sun
large in open sky, morning sun pale, night moon with a cloud
passing in front. Tests: test_sun_disc_round14.py (4).

R14-3 Shadow plumbing + cast layer. ROOT CAUSE of R13-D1:
_build_frame passed bg_scene.lights.key, but Scene25D is
built without lights, so that was the DEFAULT rig key
(elevation 0.92, spread 0.087) and all 154 logged character
cast calls returned None. _build_frame now uses
rig_for(_env_pkg["light"]).key (the render rig), falling back
to the scene key without an env package; the contact ellipse
offset gets the true sun direction too. Element quads moved
to their own blur-2 layer with the layer factor floored at
0.75 (the shared blur-4 contact layer erased them). Verified
on the #1 probe: nones 0/163, ground-band diff vs R13 5.4% of
pixels > 20 (R13: empty diff maps), soft directional shadows
visible at the characters' feet. Tests:
test_shadow_plumbing_round14.py (3).

R14-4 Richness continued. (a) Far ridge row: sky_ridge_*
carry extra ridge=True; _draw_hill_blob gains a peaked path
(seeded 4-6 gentle peaks, two-tone cap, soft outline, facet
lines). First cut (sharp spikes, hard outline) read as
cardboard triangles -- rejected on the env render. (b)
Clouds: bigger top bumps + a flat-bottomed shaded trapezoid
(the straight base edge is the cloud read). (c) FG branch:
drops toward the canopy's lower edge, extends inward, flat
"silhouette" material (the wood texture read as a plank);
both corners now show a silhouetted limb on the blurred #1
probe. (d) Field rows: paint_grass modulation alpha 16 -> 24
(band contrast 8.2 -> >8.2 measured, pins hold). One test
updated with cause: test_hills_shaded_in_env_render samples
ridge hills inside the silhouette on both sides of the cap
boundary (the dome cap sample can land on sky in a valley).
Tests: test_richness_round14.py (6).

R14-5 Flame flicker (environment_v2._draw_flames +
flame_flicker; _FLICKER_KINDS = fire/flame). Fire/flame
elements join the animated exclusion (sparks precedent) and
draw per frame before the characters: teardrop tongue + bright
core + halo + warm floor pool, all pulsing with a 3-sine
flicker (7.3/11.1/13.7 Hz, seeded per element). Verified on
the #3 probe: warm-pixel count swings 6020-9384 across 24
frames, no repeated frames; the flame reads as a proper
teardrop with core and halo in the furnace mouth. Tests:
test_flame_flicker_round14.py (4).

R14-6 Arc shear 0.8 -> 1.0 (character_art.ARC_SHEAR).
Differential at gaze 0.12: 8.5 -> 10.5 px. The #14 strip
(pixel-located head; telemetry centres are wrong) shows the
arcs leaning distinctly without distortion -- KEPT. R13 shear
tests pass unchanged (lower-bound pins).

## Round 14 closeout (2026-11-15)

Suite: 3062 tests OK (r14_suite2.log, 1327s). Job
req_b1e612da5b7c, 62.08s, 17 shots, TECHNICAL_PASS /
CREATIVE_REVIEW_REQUIRED. Drive draft
1SH9SeJuOIhV3t3ZjanPQy-SFtvJXQ34f (QA 1rt8PZRImflokHHWuaAO_c6rUipo0aH0c,
manifest 1JOLv_Vi1BfHmBhV3OYuRU71An_kLSTEG, contact
1_q5iwfjXD4WdNJUw5tRq1G8DXF3y5PRx, spec 1lwpn6Z9Ij-miaB6T7rSQhFd6ry5Qvi_p).
Frame hash vs R13: 1406/1490 differ, end card f1406-f1489
identical. First server (PID 58307) + job req_e1f5b1ac3c15
killed by a runtime restart; fresh server PID 1706 (16:59:27)
rendered this job.

Tester (strict absolute rubric): Camera 79, Character 84,
Animation 81, Environment 81 (+3), Effects 78 (+4), Subtitles
84, Audio 72. Nothing at 90. Scorecard:
round2/tester/loop01_r14_scorecard.md.
- R14-1 selective TOD VERIFIED: forge wall R/B back to the
  R12 un-warmed 1.477; cave-forge gap moves for the first
  time (1.122 -> 1.232); dusk dims. Still warm terracotta
  evening, not pink-orange sunset.
- R14-2 sun disc VERIFIED: #0 233x211px, #1 146x145, halo,
  open sky, none indoors. NEW R14-D1 (mild): #0 disc clipped
  at the top edge (bbox y0=0).
- R14-3 shadows VERIFIED; R13-D1 CLOSED. Soft directional
  patches at feet, dossier-consistent, modest.
- R14-4 richness VERIFIED with limits: ridge peaks 22 -> 43;
  cloud base edges; BOTH FG branches (R12-D1 CLOSED; right
  branch beam-straight at zoom, residual under R11-D2);
  field rows up; centre sky fraction 0.296 -> 0.350.
- R14-5 flame flicker VERIFIED: 83/91 distinct signatures
  (R13 control 5/91 frozen).
- R14-6 arc shear PARTIAL: lean 8.19 -> 9.41px, snaps 9 -> 12,
  but step-structure UNCHANGED (drift+snaps); R4-A5 residual
  OPEN.
- All holds pass. R12-D2 still open (ambience non-determinism).
  Pronunciation UNVERIFIED; no music. Volumetrics/reflections
  NOT done (no water in loop scenes; shafts too risky).

Loop Test 02 (Mai 2026-11-15 16:27 diverse-framing request):
examples/loop_test_02_brass_key.studio.md, "Chiec chia khoa
dong", 6 scenes / 12 shots / 9 lines / 0 narrator / 2 SFX,
4 new characters, 6 archetypes. Pre-render catch: SC03_SH02
birds_eye (62 deg) would have been flattened by the R10-D1
establishing cap (15 deg); GENERAL fix: explicitly requested
birds_eye exempt from the cap (no shot type defaults to
birds_eye, so the request is always explicit), test added
(test_establishing_cap_round11: 16 OK). Lantern prop removed
pre-render (kind 'lantern' has no renderer support; preflight
prop_kinds gate). Job req_b1f6b9669724, 27 timeline shots,
2123 frames, TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED.
Drive draft 188rmInebVfSPEk9ePWwhYPlsP4xBVYF6 (QA
1VpE4PdT7iwT8T9nYv_HV4EmrtARIe4-q, manifest
1212_uJA0Qyog4ZXMdS1Y5KJ_r_Q1s40U, contact
1_VZSi4SYgFWXrK_hRggwmbhyWHIrzlfL, spec
1ZOVWPS8OOjzmphjjErh4e8SflYaiig4q). Script hash 88adfcc7
(file/manifest/QA/action_events agree; the draft-response
hash 8cf64d73 matched nothing -- record-keeping only).
Coverage: round2/tester/loop02_coverage.md. Low angle and
shot-reverse-shot READ; birds-eye DOES NOT READ (L02-D1
major: upright billboard on a top-down plane); ECU content
wrong (L02-D2 major: face, not key-into-lock; both actions
unsupported); outdoor dusk PARTIALLY covered (first sunset-at-
a-glance frame #7, but windows stay dark -- lit-window half
of R13-D2 open); night moon + sea band read; night clouds
read as saucers (L02-D5); moon behind heads (L02-D6); bag
never worn (L02-D3); key dark navy (L02-D10); SIT_DOWN does
not read (L02-D8); FG trunk occludes #3 (L02-D11); kitchen
weak (L02-D12); Ba Tu same height/posture as An (L02-D13).
7 unsupported actions incl. door-trying, key-into-lock,
lock-pop, long shadow.

R15 order (tester): (1) TOD toward reference-strength
palettes, (2) background light play continued, (3) richness
continued, (4) arc step-structure, (5) sun placement margin,
(6) Loop 02 coverage defects, (7) decisions awaiting Mai.

## Round 15 (tester R14 order) — DESIGN, work started 2026-11-15

R15-1 Sun placement margin (R14-D1, mild). ROOT CAUSE
(verified in code, not yet fixed): sun_disc_spec clamps the
disc inside the FULL frame (radius + 12px), but the frozen
crop (apply_camera_anchored: crop rect + LANCZOS resize) is
applied to the composited frame afterwards, so on tight
shots (MCU, crop_scale ~2.6) a disc near the top of the full
frame lands partly outside the crop rect and clips in the
delivered frame (#0: 233x211, bbox y0=0). GENERAL FIX
(planned): pass the shot's visible rect into the environment
render (the _render_shot call sites already compute a
visible_rect for element work) and constrain sun_disc_spec
so the whole disc + halo margin lies inside the VISIBLE
region, not just the full frame. Verify on delivered #0:
disc bbox fully inside the frame with margin; no regression
on #1/#5 wide shots.

R15-2 TOD toward reference-strength palettes (tester order
1). R14 proved selectivity; the palettes still read warm
evening, not pink-orange sunset. Design TBD from the
dossier's sunset traits (sky gradient pink-orange, long
warm light, cool shadows) -- strengthen the dusk palette
itself (sky_top/sky_bottom/sun_color + bake strength for
OUTDOOR surfaces only), keeping the R14-1b enclosed
gating. Must not re-warm the midday control.

R15-3 Background light play continued (order 2): lit
windows at dusk/night (Loop 02 shows 1-2 tiny warm panes
per frame; the lit-window half of R13-D2 is open) --
investigate why window lights do not fire visibly on
EUROPEAN_STREET_1900 facades at dusk.

R15-4 Richness continued (order 3): night clouds (L02-D5
saucers), FG branch straightness (R11-D2 residual), cloud
kind still flat discs.

R15-5 Arc step-structure (order 4): R4-A5 residual -- the
gaze system drifts + snaps; the reference holds flat then
snaps. Redesign the wander hold structure (true flat holds
+ discrete saccades), keeping the R13/R14 lean.

R15-6 Loop 02 coverage defects (order 6): L02-D1 birds-eye
billboard (needs a top-down character read or an angle
policy for character shots -- DESIGN DECISION, do not
half-fix); L02-D2 ECU content (key-into-lock unsupported
actions); L02-D3 bag never worn; L02-D8 SIT_DOWN unread;
L02-D11 FG occlusion; L02-D12 kitchen dressing; L02-D13
age height/posture; L02-D6 moon-behind-heads (same visible-
rect placement family as R15-1); L02-D10 key colour.

R15-1 IMPLEMENTED (sun placement margin, R14-D1): sun_disc_spec
takes visible_rect (the frozen crop rect); the column search
is restricted to in-rect columns and cy is clamped inside the
rect (margin 12px), with a best-effort centre for rects too
short to hold the disc. render_environment passes it through;
_render_shot passes _frozen_crop_rect into the BG+MG pass.
Verified end to end on a #0 still via the cap-test probe
recipe: disc bbox 233x232, y0=20 (R14 delivered: 233x211,
y0=0, clipped). Tests: test_sun_visible_rect_round15.py (5).
Trap: the first test rect (200-615) sat below the open sky
and the disc hid behind the hill row -- the realistic MCU
rect (SHOT_SCALE 1.6 -> 1200x675, upper frame) is what
verifies the fix.

R15-2 IMPLEMENTED (dusk pink band): dusk/warm + dusk/neutral
palettes gain sky_mid (rose pink); the sky gradient
interpolates top->mid over the upper 55%, mid->bottom below.
Outdoor archetypes only (same enclosed gate as the sun
disc); the bake is untouched (sky_bottom unchanged), so no
TOD pin moves. Verified by exact pixel tests (pure-gradient
sampling away from the disc+halo) and visually on the dusk
street render: purple -> pink -> orange reads sunset.

R15-3 IMPLEMENTED (lit facade windows at dusk): window_color
now follows the dim-light rule (ambient < 0.40, same
threshold as the R13 skyline rule) instead of night-only --
dusk facades glow amber. BLOWOUT CAUGHT VISUALLY: 51 window
lights at 1.2 intensity flooded the street yellow (panes
draw unshaded, so they need no emitted light to read lit).
Fix: _WINDOW_LIGHT_CAP = 8, stride-sampled across the lit
panes, deterministic. The capped render reads: lit panes,
warm pools, no wash. One residual: a bright side-face edge
on one facade (close-range pool) -- tester to judge.
Tests: test_dusk_light_round15.py (7) + R12 window-light
tests still green.

## Round 15 continued -- investigation notes (read-only, suite running)

R15-5 Arc step-structure (R4-A5 residual) -- DESIGN, NOT YET
IMPLEMENTED. Mechanism analysis: gaze_wander is ALREADY
sample-and-hold (0.25 s dwell + 0.04 s eased saccade), and
face_dx is discrete per view (front/3-4/profile), so neither
drifts. The arc differential (apex-vs-ends) is translation-
invariant, so head sway can only reach it via (a) rasteriza-
tion jitter as the arc translates sub-pixelly, or (b) params
eye_w/eye_h modulation (blink envelope). REQUIRED FIRST
STEP: a measurement pass on delivered #14 frames -- per-
frame head centre + arc differential, correlated -- reusing
the tester probe4c_arcs method, BEFORE choosing between (a)
head-position quantization to the fixation grid, (b) longer
holds, or (c) accepting the ~1 px floor with stronger shear.
Do NOT implement blind; the R14 shear lift already assumed
(b) and the tester says the structure is unchanged.

L02-D6 Moon-behind-heads -- DESIGN: _subject_boxes is
computed in _render_shot BEFORE the bg render, so head
boxes are available. Plan: sun_disc_spec gains avoid_boxes
(full-frame head boxes, expanded); the column search
penalizes candidate windows whose disc bbox would overlap
a head box (compute the would-be cy per window, share the
cy logic between search and final placement). Same visible-
rect family as R15-1.

L02-D10 Key colour -- ROOT CAUSE FOUND: _draw_prop "key"
draws ONLY in ink (dark navy outline, no fill) -- bow,
shaft, teeth. Fix: brass fill (bow + shaft) with ink
outline. Also fixes L02-D4 (dark key reads as facial smudge
near pale faces). Check test pins on the key branch first.

L02-D8 SIT_DOWN unread -- PROBE FIRST: sit_down lowers
root_y to ground_y - _s(char, 150) with thigh/knee bends.
Tester: head height unchanged in wide shots. Possible: the
lower is too small at full-frame distance, or a later pose
overrides it, or the span does not cover the shot. Measure
head height across the SIT_DOWN span on delivered Loop-02
frames before touching the primitive.

L02-D5 Night clouds as saucers -- DESIGN: cloud_white comes
from tod_surface_response (dim at night); the R14 flat-base
edge reads as a saucer rim when the cloud is dark against a
dark sky. Fix: haze the cloud colour toward the sky colour
by TOD darkness in _sky_dressing (strong at night, none by
day) so night clouds nearly vanish into the sky.

L02-D3 Bag never worn -- PROBE FIRST: the bag branch draws
a satchel with handle; the tester reports a floating
envelope instead. Look at the Loop-02 bag frames before
deciding between a worn (shoulder) attachment and a
hand-grasp fix.

L02-D1 Birds-eye billboard + L02-D2 ECU/unsupported actions
-- DEFERRED to R16 with design to be written: L02-D1 needs
either a top-down character art path or an angle policy for
character shots (do not half-fix); L02-D2 needs new action
primitives (door-trying, key-into-lock, lock-pop) in the
action compiler.

## Round 15 continued -- implementation (2026-11-15 evening)

Suite 1 green (3075 OK, r15_suite1.log) unblocked the remaining
R15 work. Five fixes landed + two probes completed.

R15-4 Brass key (L02-D10, L02-D4): _draw_prop "key" now fills
the bow with brass (203,160,72) + ink outline; shaft/teeth get
a brass core with an ink edge. No test pinned the key pixels.
Tests: test_key_brass_round15.py (2).

R15-5 Night-cloud haze (L02-D5): _sky_dressing hazes cloud_white
toward sky_top by darkness: gate (0.35-ambient)/0.15, blend x0.85.
Dusk/warm (0.35) and day are exactly untouched; night/warm (0.25)
hazes 0.57, night-cold (0.22) 0.74. First gate (0.30/0.10) left
the night cloud 77 RGB from sky_top -- strengthened for the real
reason (clouds must nearly vanish), not to fit the test.
Tests: test_night_cloud_haze_round15.py (3).

R15-6 Moon/head avoidance (L02-D6): sun_disc_spec gains
avoid_boxes (full-frame head boxes); candidate windows whose
disc bbox would overlap a head lose _SUN_HEAD_AVOID_PENALTY
(10000, more than the whole score range). The cy computation
was extracted into _sun_cy so the scored position is the placed
one; render_environment passes avoid_boxes through; _render_shot
builds _head_boxes from staging/ground_ys/head_r (top margin 12
for hats/hair) and passes them to the BG+MG render. Staging
positions only: a walking character can still pass under the
disc mid-shot. Tests: test_sun_head_avoidance_round15.py (4);
R14 sun + R15 visible-rect tests still green (refactor-safe).

R15-7 Prop-kind longest match (L02-D3, root cause): f130 showed
An carrying an ENVELOPE, not the satchel -- derive_prop_kind
iterated PROP_KEYWORDS in dict order and "th\u01b0" (letter) claimed
"t\u00fai th\u01b0" before "t\u00fai" (bag) was checked. Fix: the longest
match wins across kinds (word count, then length, ties keep dict
order); "t\u00fai th\u01b0" + "mail bag" added to bag keywords.
"t\u00fai th\u01b0"->bag, "l\u00e1 th\u01b0"/"th\u01b0"->letter, all other
mappings verified unchanged. Regression lines in
test_trait_derivation.py. The WORN (shoulder) attachment is a
separate R16 item; the satchel now at least draws as a satchel.

R15-8 Idle fixation quantization (R15-5, arc step-structure):
MEASUREMENT FIRST, as designed. The pixel probes on delivered
#14 frames were contaminated (fixed crop caught outline/brows;
head-tracked crop switched components), so the decisive probe
was isolation (r15_gaze_isolation.py): (1) gaze_wander steps in
perfect 6-frame holds; (2) _draw_face with a FIXED head draws
arc lean in perfect 6-frame holds, corr(lean, gaze_x)=0.995 --
rasterization does not smear the steps. CONCLUSION: the
delivered drift is continuous head motion (idle sines) carrying
the arcs across sub-pixel boundaries. Fix: expression_library
gains fixation_time(t, seed) -- time quantized to the gaze grid
(holds + 0.04 s eased saccades, per-seed offset); idle() takes
gaze_seed and evaluates its sines at the quantized time; all
six _render_shot idle sites pass _gaze_seeds (incl. the _event_fn
"idle" branch via _ctx["gaze_seed"]). Default None keeps
continuous sines for tests/non-shot callers. Tests:
test_idle_fixation_round15.py (4): quantized time moves only
when gaze moves; idle root_x holds in >=5-frame runs; continuous
idle still varies.

L02-D8 SIT_DOWN probe -- MECHANISM VERIFIED, fix deferred to
R16: within timeline shot 12 (SC04_SH01, f994-1074) the head
DROPS ~150 px (f995 standing vs f1030 held) -- sit_down works.
But timeline shot 13 (same directive shot, f1074+) shows An
STANDING (f1100): POSE_HELD does not survive across timeline-shot
segments of one directive shot. The event IS listed in shot 13's
event_ids, but its span (41.43-42.23) ends before the segment.
R16 design: carry the last POSE_HELD completion pose forward as
the base pose for subsequent segments until superseded (affects
sit_down, carry_bag, hold poses). Also note: in shot 12's
close-up the sit reads as sinking out of frame, not sitting --
no seat, no visible bent knees at that framing.

Not yet investigated: L02-D11 (FG occlusion), L02-D12 (kitchen),
L02-D13 (age height/posture). L02-D1/D2 remain deferred to R16.
Side observation (f130): the contact shadow under An renders as
a BLUE ellipse (reads as a puddle) -- flag for the tester.

## Round 15 closeout (2026-11-15 evening) -- tester scorecard + Loop 02 re-check

Renders: Loop 01 job req_fda6b9c59f7e (1490 frames, 62.08s,
TECHNICAL_PASS / CREATIVE_REVIEW_REQUIRED; Drive draft
1jQWdpAmdvZ07QuKnU-shxRabmuqSCZnb, QA 10CiIVB1Xt3ZQ0lByC12PAy0zbhHhJcpu,
manifest 1CVvNNvmepPK9axn8o1kVOgO3Rjcw8P2N, contact
145Mgkz06OZC3dJknRKSvpbLX-0Ls7Zbr, spec 1hUDRmAPevKlMRzWGuzIknc584byDMc6M).
Frame hash vs R14: 1372/1490 differ; identical = end card (84) + one
34-frame action-driven window in #1 (f0158-0191, no idle fn runs
there, morning env untouched by R15 -- verified: within-R15 frames
in the window differ from each other, so it is motion, not a freeze).
Loop 02 job req_80be4e5ca4dd (2123 frames, 88.46s; Drive draft
1HDCOCKHgjjVgHjcZaqcQMpCucliv39AH, QA 1rslVgdqOYyDeyH0iT7OY_mdUEy7e1RN5,
manifest 1cw_qLoamNGxJpJajU4GlQPBB163nmCOi, contact
1cDiLN5kPhZV2vvWKmtCT1YEpFcVPOw3_, spec 1IkQ7RcpBCKLE69euCAQc9WytMe76pidY).
Frame hash vs previous Loop 02 render: 2039/2123 differ; identical =
end card only. Server restarted 19:40:57 (PID 49140) before both
renders -- fresh R15 code confirmed by hash on both.

Tester scorecard: round2/tester/loop01_r15_scorecard.md.
Loop 01 R15 scores UNCHANGED from R14 under the strict absolute
rubric: Camera 79, Character 84, Animation 81, Environment 81,
Effects 78, Subtitles 84, Audio 72. No category at 90. R15 was a
Loop 02 round: on Loop 01 only the sun-margin nit changed.

R14-D1 CLOSED: #0 disc 233x234, y0=19, fill 0.992 (was clipped).
R15-8 idle fixation quantization: NOT VERIFIED on delivered frames
(new defect R15-D1; R4-A5 stays open). Three checks agree: arc series
stats within noise (median step 0.33->0.37, snaps 12->12), oval-track
dwell LOOSENED slightly (#13 longest run 12->9), dense 12-frame face
strips read identically between rounds. The isolation-probe mechanism
does not reach delivered pixels visibly. R16 must instrument the call
path with a spy before re-tuning; no more amplitude tweaks on
isolation evidence alone.

Loop 02 re-check: round2/tester/loop02_r15_coverage.md. FIXED: L02-D4
(key smudge), L02-D6 (moon/heads), L02-D10 (brass key, 12,487 brass px
at (203,160,72)). PARTIAL: L02-D3 (bag kind fixed, tan fraction
0->0.378; worn attachment still pending), L02-D5 (cloud sky-distance
halved 33->19, saucer shape remains). Dusk street VERIFIED: pink sky
gradient (+36 R toward horizon), lit windows warm fraction 0.0009->0.301
with no blowout. STILL OPEN: L02-D1 (birds-eye billboard), L02-D2
(ECU face not key-into-lock), L02-D7 (floating props), L02-D8 (sit
does not persist #12->#13, confirmed standing at flat f1100), L02-D9
(no straw hat), L02-D11 (FG trunk hides subject in #3), L02-D12
(kitchen/forest), L02-D13 (Ba Tu same 783px height as An). NEW:
L02-D15 blue ellipse CONFIRMED -- (52,74,110), detached from feet in
#0 f60, NOT the contact shadow, archetype-specific (Loop 01 shadows
warm); L02-D16 night hut windows still dark (R13-D2 residual).
R12-D2 (bed non-determinism) still open. Audio: voices byte-identical,
pronunciation UNVERIFIED.

R16 fix list (tester order): 1) pose persistence (L02-D8, design
exists); 2) birds-eye character path (L02-D1) + ECU prop-action
framing (L02-D2) + new action primitives; 3) gaze/idle step-structure
frame-first (R15-D1/R4-A5, instrument first); 4) staging/attachment
(L02-D11/D7/D3-worn); 5) night sky + window residuals (L02-D5/D16/D15);
6) identity dressing (L02-D12/D13/D9).

## Round 16 -- DESIGN + R16-1 implemented (2026-11-15 evening)

Tester R16 order: 1) pose persistence (L02-D8); 2) birds-eye (L02-D1)
+ ECU prop-action framing (L02-D2); 3) gaze/idle frame-first
(R15-D1/R4-A5); 4) staging/attachment (L02-D11/D7/D3-worn); 5) night
sky + window residuals (L02-D5/D16/D15); 6) identity dressing
(L02-D12/D13/D9).

### R16-1 pose persistence -- DONE, verified on stills + joints

Mechanism (traced, not guessed): _shot_action_events clips compiled
events to the rendered segment and DROPS events whose clipped span is
empty (end <= start). The SIT_DOWN event (41.43-42.23) therefore never
reaches segment 13 [44.76, 48.45] of the same directive shot, and An
falls back to standing idle. _sequence_fns already holds poses WITHIN
a segment; the gap was ACROSS segments. The existing _seated_at_start
mechanism (sit_at_desk only, actor only) is the template.

Implementation (product_renderer.py):
- _HELD_POSE_PRIMITIVES = {"sit_down"} ONLY. Excluded with reasons:
  crouch returns to standing by end of duration (completion pose IS
  standing); shield is a reactive within-event hold that would read
  wrong frozen across later shots; sit_at_desk stays on the seated
  path; gestures are ambiguous across a cut.
- _HELD_POSE_CLEARING_PRIMITIVES = stand_up, stand_from_chair,
  walk_to, run_to, walk_mud, sit_at_desk. Anything else (e.g. a wave
  while seated) neither sets nor clears.
- _held_poses_at_start(all_events, scene_no, t0, id_to_name):
  same-shape cross-shot memory as _incoming_holder: trusted times
  only, same scene only (SC number), end-time order, last writer
  wins. Requires completion_state POSE_HELD for setting.
- _render_shot computes _held_at_start for ALL staged characters
  (not just the actor). Two application points, both a 1 ms
  completion-pose hold window (the seated-prefix shape):
  (a) in the _per_actor loop, when the shot does not itself carry
  the establishing event (the establishing shot animates the sit);
  the held prefix wins over the seated prefix (elif) because the
  clearing rule makes a held event postdate any sit_at_desk.
  (b) a fallback AFTER the W4 block for characters with a held pose
  but NO events in the shot (the actual L02-D8 case): a sequenced
  fn with only the hold window. Body frozen at the completion pose;
  face stays alive via expression/blink/gaze + talk/listen overlays.
- _ctx construction factored into _make_event_ctx (shared by the loop
  and the fallback, so they cannot drift). Report gains
  "held_at_start" {name: action_id}.
- Known gaps (follow-ups, not regressions): seated-at-desk chars
  with no events in a shot still stand (the seated prefix only runs
  inside the _per_actor loop); handover receivers in _pair_blocks
  with no own windows lose the held pose outside the block window;
  a sit_at_desk-then-sit_down sequence stages the floor sit at the
  chair position (theoretical; no script does this).

Verification: test_pose_persistence_round16.py (18 tests): 13 tracker
unit tests + 5 rendered-still probes on the Loop 02 package. Knee
bend ratio (hip-foot / (hip-knee + knee-foot), camera-invariant):
shot 11 (pre-sit) 0.928 unheld; shot 12 (in-shot sit) 0.700; shot 13
0.698 HELD (head/hip y identical to shot 12: 363/646 vs 363/645);
shot 14 (same scene, later directive shot) 0.699 HELD; shot 15 (next
scene) 0.975 unheld. VISUAL: r16_shot13_still/shot_013/still.png --
An seated with bent knees holding the brass key, Chu Sau standing.
RESIDUAL: no seat is drawn under her (script: "ngoi xuong bac da") --
the pose reads as a deep crouch/squat, not sitting ON a step. Seat
staging for sit_down is a follow-up design (environment/staging),
left for the R16 tester verdict.

### R16-2 DESIGN (drafted 2026-11-15, NOT yet implemented)

(a) Birds-eye character path (L02-D1, major). Root cause: the
character renderer has no top-down view. VIEWS = front /
three_quarter / profile / back (character_art.py:161); the camera
elevation pitches the ENVIRONMENT projection only, while
draw_character_v4 draws the rig joints as an upright billboard, so
at 62 deg the ground reads top-down and An stands frontal with a
full face. Precedent for the fix: the three_quarter _squash in
draw_character_v4 -- a DRAWN-space transform (joint map untouched).
Design: an elevation-driven drawn-space projection -- for each
joint, height above the character ground line foreshortens by
cos(elevation) toward the feet, and above a threshold elevation the
face drawing switches to a head-TOP rendering (cap dome / hair from
above, NO features). Open question for the prototype: whether
squash-toward-feet suffices or the head needs a toward-horizon
offset (a vertical pole's top shifts toward the horizon under the
environment projection; the billboard squash ignores that). Accept
probe: Loop 02 shot #6 still -- no face visible, cap-top reads,
body foreshortened, ground plane reads. A plain vertical squash
WITHOUT the head-top switch is explicitly rejected (a squashed
frontal face is the defect, not the fix).

(b) ECU prop-action framing (L02-D2, major). Two parts. (1)
Framing: an extreme_close_up whose directive action targets a prop
must frame the PROP ACTION (hands + prop + target), not the face --
the object_insert grammar (round 2) already frames props with hands
as context; ECU needs the same subject selection when the
directive's action names a prop. Investigation needed: where
_render_shot computes the frozen crop rect / focus point for ECU
vs object_insert, and what directive data distinguishes "ECU of
face" (expression beat) from "ECU of action" (prop beat). (2) The
action itself: key-into-lock (insert + turn) has no primitive and
no compiler vocabulary -- new primitive(s) + verb mapping, with the
lock/coop as the interaction target. The 7 unsupported Loop 02
actions are the backlog for this part.

### R16-2b ECU framing -- INVESTIGATION DONE (read-only, 2026-11-15)

Root cause (traced): the extreme_close_up anchor branch
(product_renderer ~7139) unconditionally frames
_standing_box(_anchor_lead, "tight") -- a head box. It ignores
_anchor_tier_for_shot (which already classifies compiled verbs:
ground -> "full", hand -> "head_hands", else "head"), and it has no
prop-action subject notion. The object_insert path is the only one
that frames a prop action, by DEFERRING the freeze to pass-2
telemetry (_defer_framing ~8627; _insert_subject_box grammar: prop
footprint + bounded hand expansion). Prop rests (_rests) are
computed AFTER the anchor section, so anchor-time prop boxes are
impossible -- deferral is the honest path, not a shortcut.

Forced order -- compiler FIRST, framing SECOND. The Loop 02 ECU
shot (#21, SC06_SH01) has event_ids [] and cues ['open','smile']:
its two actions are UNSUPPORTED (UNCLEAR): "Chiec chia khoa dong tra
vao o khoa chuong ga" (key slides into the coop lock) and "O khoa
bat mo" (lock pops open). With no compiled event, no framing rule
can see the action. So: (1) add the key-into-lock verb mapping +
primitive (insert + turn; lock-state change for the pop-open), with
a staged lock target -- OPEN QUESTION: the coop/lock does not exist
as a staged element today (props are key + bag; location is
COUNTRYSIDE_ROAD). The lock needs a staged anchor (prop kind or
environment support) or the insert targets empty air. (2) Then ECU
framing: an ECU whose _shot_events include a prop-manipulation
event defers framing to pass-2 telemetry with the insert grammar
(subject = prop + hands, head excluded), keeping the ECU scale
(3.4); expression ECUs (no prop events) keep the tight head box.
Other unsupported Loop 02 actions are NOT R16-2b: "thu mo tung canh
cua" (door-opening -- separate verb), and four lighting/environment
sentences (correctly unsupported as character actions).

### R16-3 gaze/idle step-structure -- MECHANISM PINNED (read-only audit, 2026-11-15)

Why R15-8 was invisible on delivered frames (R15-D1), traced end to
end -- NOT a guess. Loop 01 shot #14 (the tester arc track): kind
narration, event_ids [] -- Linh's only body motion is the fallback
idle (seeded, quantized by R15-8) PLUS the talk_nod overlay. Frame
loop order per frame: body fns run, THEN talk_nod(t) runs, THEN
_build_frame draws. nod() sets head_look = amp*sin(t*2*pi*freq) --
a CONTINUOUS sine at raw t (freq 1.1, amp 0.08 for the speaker;
listen_nods 0.33 Hz / 0.05 for listeners) -- and set_pose OVERWRITES
whatever head_look the quantized idle just set. rig.joints() places
the head from lean + head_look, so the continuous sine moves the
drawn head (and the arcs on it) EVERY frame, drowning the quantized
steps. Prediction matches the tester exactly: arc stats within
noise, dwell slightly looser (a 1.1 Hz sine replacing the 0.05 Hz
idle drift), strips identical. The quantization IS active; it is
invisible because the nod owns head_look in every narration /
dialogue shot. Other sources audited: gaze_wander is stepped (eyes
only); expression interpolation does not set head_look; the other
head_look setters are event primitives, inactive in a no-event shot.

DESIGN FORK (prototype + visual judgment required, do not decide on
paper): (a) quantize the nod overlays on the same gaze grid
(fixation_time) -- head holds still between saccades even while
talking, mouth still animates; risk: talking head reads robotic.
(b) Accept the continuous speech nod and re-target step-structure to
the EYES only -- but the arc method measures head+eyes together, so
the tester metric would need the same split. PRESCRIBED EXPERIMENT
(frame-first, before any tuning): spy-log per-frame head_look
contributions (idle value vs nod value) on shot #14; then prototype
(a) on a dense face strip and JUDGE whether talking reads better or
worse. Do not ship another amplitude tweak on isolation evidence.

RESOLVED -- fork (a) with three corrections, DONE + verified
(2026-11-15). The spy confirmed the mechanism on the real path
(87 talk-nod calls: the idle's head_look changed 28 times, the
nod's 85 -- a smooth sine erasing the dwell structure). Four
monkeypatched prototypes were then measured on delivered frames
(head rim-diff series, features + scarf masked, wall verified
static), and the naive fork (a) FAILED twice before the design
landed:
- Quantizing the 1.1 Hz nod at the 0.04 s eye ease: head holds
  appeared (18 frozen pairs) but the sine sampled every 0.25 s
  jumps up to 0.12 rad per boundary (99 deg phase steps) --
  8.6M rim-diff pops, 2.3x the control max. REJECTED.
- Longer eases (0.083/0.125 s) at 1.1 Hz: worse medians (the
  head glides half the shot) and the pops stayed. REJECTED.
- Slowing the talk nod to 0.5 Hz + 0.083 s ease, seed 0: no
  pops (max 2.9M), but only 15 frozen pairs -- the nod's grid
  (seed 0) was out of phase with the idle's grid (the actor's
  gaze seed), so the head stepped on the union of both grids.
- Shared seed (the actor's gaze seed, the one the idle and the
  eyes already use) + 0.5 Hz + 0.083 s ease: 20 frozen pairs,
  median rim diff 118K vs the control's 1.61M (13x down), max
  4.35M (combined-step frames only, no 8M pops). The step
  structure LANDS. The scarf was exonerated as a mover (small
  diffs, freezes often); the residual non-frozen pairs are the
  snappy 2-3 frame glides + listener edge slivers.
Implementation: fixation_time gains an ease_sec parameter
(default _GAZE_EASE_SEC, grid unchanged); nod() gains
gaze_seed/ease_sec/phase kwargs (no gaze_seed = the exact
historical raw sine, so the compilable nod action is untouched;
phase moves inside the sine so listeners desync without
shifting their grids); the frame loop passes each character's
own gaze seed, talk freq 1.1 -> 0.5 Hz (documented at the call
site), listen nods keep 0.33 Hz/0.05. The real tree code
reproduces the prototype numbers pair-for-pair. VISUAL:
r16_gaze_real/strip_real.png -- the face stays alive (mouth,
eyes, brows animate), no visible pop or freeze between tiles.
Verification: test_nod_quantize_round16.py, 9 tests OK
(including the delivered-frame regression test on shot #14:
frozen >= 15, median < 300K, max < 5M). The tester re-checks
the arc method on the R16 closeout render. KNOWN GAP: the nod
is still a free-running sine, not speech-locked (phrase/syllable
driven head motion is the principled follow-up, a new system,
not an R16 tweak).

### R16-2a birds-eye character path -- DONE + verified (2026-11-15)

Implemented in draw_character_v4 (elevation_deg kwarg, None = the
previous drawing exactly): drawn-space projection -- every drawn
point's height above the character ground line (max rig foot y)
scales by cos(elevation) toward the feet; the joint map is
untouched (the _squash precedent). Composes with the three_quarter
squash; dress hem / uniform skirt / apron bottom project from rig
space once (no double application); feet flatten by cos; tail
y-offsets scale via y_scale; tuft tips / cane foot use the
elevation-only helper. At >= 45 deg (_TOP_VIEW_ELEV_DEG) the head
renders from the top via _draw_head_top: hair-colour disc, cream
crown-swirl ring, bun/tuft/long-hair traits in top form, hat as
brim disc + darker-shade dome (sin(elevation) ellipse). Face,
ears, horns, beard, glasses skipped above the threshold. The
renderer passes the EXECUTED elevation (_exec_elev or
elevation_for_angle(_angle)) -- the same elevation the
environment camera renders with. No toward-horizon head shift:
the reference draws top-down figures upright-foreshortened, and
a shift without the full environment projection would break foot
grounding; the head disc occluding the upper torso at 62 deg is
the correct consequence of the un-foreshortened sphere.
Verification: test_birds_eye_round16.py, 11 tests OK (projection
ratio from rig geometry, joint map untouched, default identical,
face kept at 32 deg, crown at 45/62 deg, hat disc, tail scale,
Loop 02 shot #6 still crown-vs-R15-face). VISUAL:
r16_birdseye_still/shot_006/still.png -- genuine top-down read,
ground plane reads, no face, red hat reads as a hat (two-tone
dome fix; the flat single-colour discs read as a target). The
whorl is a full ring (an arc read as a mouth). Sweep: 314 tests
OK across character/camera/render/framing modules, no pin
failures. KNOWN GAPS: horns/crown lost in top view (no top
projection for horns); held props anchor to rig joints, so a
held prop would float above the foreshortened hand (same class
as the three_quarter squash mismatch -- no prop is held in the
birds-eye shot); the establishing crop is not elevation-aware,
so the foreshortened subject reads small (follow-up for the
tester to judge, not implemented).

### R16-2b key-into-lock + ECU prop-action framing -- DONE + verified (2026-11-15)

L02-D2 (the ECU of the brass key going into the coop lock framed
An's face): FIXED on still evidence, awaiting the R16 renders +
tester re-check (the multi-frame pass-2 path exercises the same
subject-box machinery proven on object_inserts, but the pass-2
head-lean behaviour on THIS shot is unverified until the
closeout render).

Compiler FIRST (the shot had event_ids [] -- both actions were
UNSUPPORTED, so no framing rule could see the action):
ACTION_TYPES += INSERT_KEY; PRIMITIVE_MAP INSERT_KEY =
("insert_key", 1.2, "OBJECT_STATE_CHANGED"); classification rule
before OPEN ("tra vao o khoa", "cam chia khoa vao", "van/xoay
chia khoa", "mo khoa", "insert/turn the key", "unlock the/with")
with an _INSERT_KEY_EXCLUSIONS veto ("khoa hoc", "khoa luan" --
opening a course is not a lock). No semantic_contracts change:
_disambiguate_semantic returns None for unlisted verbs
(RAISE_HAND precedent). Contact point: hand_r <-> key, 15 px
(the PICK_UP group). Unsupported Loop 02 count 7 -> 6; ACT02
("O khoa bat mo", an object-state sentence with no actor) stays
UNCLEAR honestly -- its VISUAL (the lock popping open) is
delivered by the insert event's completion articulation.

Primitive insert_key (primitives.py, registered in PRIMITIVES +
PRIMITIVE_COMPLETION + compile_actions): reach 0-45%, push-in
45-60% (a few px past the lock face along facing -- the key
slides in), one wrist-turn circle 60-100% closing back to the
inserted point; head tracks the lock throughout. Verified in
isolation: hand 231 px -> 0 px from target, turn displaces the
hand, completion holds at the inserted point.

Prop kind "lock" (PROP_KINDS + PROP_KEYWORDS + _PROP_KIND_KEYWORDS,
placed AFTER "key" in the first-match scan so "chia khoa" still
resolves to key; longest-match in derive_prop_kind protects the
same). _draw_prop "lock": brass padlock body + keyhole + a
shackle arc pivoting on its left hinge by -55 deg * open_u (the
wallet open_u precedent). NOT a geometry kind: no geometry
builder, no footprint entry (DEFAULT 76x50; the panel passes
explicit w/h). The distinct-shapes test covers it.

Renderer staging (product_renderer.py): per-actor _lock_anchors
solved from the staged shoulder + 0.82 x arm reach (reachable BY
CONSTRUCTION) + 0.12H below the shoulder; in-segment events from
_per_actor, earlier-in-scene locks from _lock_events_at_start
(the _held_poses_at_start shape: trusted times, same scene,
end-time order; nothing clears an opened lock -- no closing verb
exists yet). ctx carries lock_anchor; _event_fn's insert_key
branch uses it (the generic _target() would return the key's own
rest -- the key is already in the hand). _build_frame draws the
target assembly on the MG layer before the characters: a grounded
coop-door panel (flat wood fill like the props, slat + brace
lines; the script names "chuong ga", so the panel is faithful,
not invented) + the padlock at the anchor with open_u from
_lock_open_u (0 through approach+insert, ramping during the turn
phase, 1 after the window -- clipped window preferred, absolute
times for cross-segment locks). Report gains lock_anchors +
lock_open_u_end.

ECU framing: _PROP_ACTION_PRIMITIVES (pick_up, hold_pen,
insert_key, open/close_wallet, write_on_paper, sign_document,
hand_over, receive_prop, present_prop, bend/kneel_pick,
put_away; CARRY deliberately excluded -- a hip-centred ECU is
unproven). An ECU whose _shot_events include a prop-manipulation
event WITH a prop_id leaves _anchor_subjects None (the
object_insert pattern): multi-frame shots defer to pass 2
(_defer_framing extended; _insert_anchor_subjects/_insert_subject_box
reused at ECU scale 3.4 -- the key's hold position IS the lock
position, so no lock-anchor plumbing was needed for framing),
stills freeze from the mid-shot frame's prop position. ECUs
without a prop event keep the head-box framing (verified by the
shot-#13 control).

TWO machine defects found by the still (frame-first -- the first
still showed the key at An's side, 300 px from the lock, while
her hand drove empty to it):
1. PropStateMachine._build had no INSERT_KEY branch: the key
   stayed at its rest (the previous holder, Ba Tu, from the SC05
   handover). New branch: IN_USE for the window +
   ATTACHED_TO_HAND at end; the event actor's claim WINS over
   any holder set earlier in the shot, with a loud diagnostic
   on override.
2. SEED SHADOW: _build_shot_prop_machine seeds a HOLD for the
   incoming holder; the seed's ATTACHED marker (t0 + 0.006)
   shadowed the insert's IN_USE marker (t0) because _marker_at
   picks by time -- the key drew at Ba Tu's hand (proven by a
   transform_at spy inside the real render). Fix: skip the seed
   when a grasp/use event for the prop starts at (or spans) the
   shot start (start <= t0 + 0.01); transfers/releases keep the
   seed (their markers interpolate from the incoming hold), and
   mid-shot uses keep it for the pre-event frames. This heals
   the same shadowing for WRITE/SIGN/OPEN shots starting at t0
   when the seed holder differs from the event actor.

Verification: test_insert_key_round16.py, 24 tests OK
(classification + vetoes + registry, kind inference + lock
shape/open, primitive reach/turn/hold, _lock_events_at_start,
machine markers + override + both seed cases, the ECU still:
insert_anchor kind key at ECU scale 3.4 within 25 px of the lock
anchor, lock_open_u_end 1.0, brass + panel-wood pixel floors,
head-framing control). VISUAL:
r16_ecu_still/shot_021/still.png -- the key goes into the
padlock on the wooden door, An's hand gripping it, her face
leaning in at the top-left; Ba Tu's face intrudes at the
top-right corner (staging proximity in ECUs -- residual, tester
to judge). The still is the conservative case: pass 2 adds the
hand-pair head-lean, which the still path lacks (n_hands 0).
KNOWN GAPS: the key follows the hand after the insert (no
"left in the lock" state -- no later shot shows the key);
_incoming_holder does not track INSERT_KEY (same unmodelled
lock-state); the lock anchor does not follow a walking actor
(insert + locomotion in one shot); the panel is staged even when
the environment already has a door box (double doors possible);
"unlock the X" without a key in the sentence compiles to
INSERT_KEY (accepted: unlocking implies the key).

### R16-4 walk lean direction (Mai 2026-11-15 21:40: "sao nhan vat di bi ngua") -- DONE + verified (2026-11-15)

CAUSE (proven by joint probe, not guessed): rig.joints() applies
torso_lean and the FK arm/elbow angles as ABSOLUTE +x offsets
("lean tilts forward" is the documented intent, but the code has
no facing factor). _locomote set torso_lean = gait["lean"] raw in
all three phases while the feet correctly followed `direction`,
so a LEFT-walker leaned BACKWARD: shoulder +21.6 px and head
+37.4 px behind the hip at mid-travel, arms swinging backwards.
Right-walkers were correct. The left/right stick figures were
pixel-identical -- the pose never mirrored at all.

SAME DEFECT CLASS, also proven by probe and fixed: bend_pick
(lean 1.35 rad facing-blind: a left-facer stooped 77 deg AWAY
from the prop, head +301.5 px off-target) and kneel_pick (lean
0.82, shoulder +131.7 px away). Both already computed a facing
factor `f` for other geometry but did not apply it to the lean.

FIX (primitives.py, direction/facing-signed, general -- no
per-script content): _locomote multiplies torso_lean, arm_l/r,
elbow_l/r and head_sway_x by `direction` in anticipation,
travel and settle (the standing-hang lerp endpoints 0.08/0.15
stay unnegated, matching the standing pose -- no pop at segment
boundaries); bend_pick/kneel_pick multiply the lean by `f`.
head_track stays correct: it reads the absolute tilt from the
pose, which is now the true absolute tilt. walk_mud inherits
the _locomote fix and its balance sway is direction-signed too;
detour_walk and open_door wrap walk_to and inherit it. A
rig-level fix (facing factor inside joints()) was REJECTED:
pose-number semantics are mixed across sites (forward-intent,
absolute-intent, inherited), and the rig cannot disambiguate;
per-site fixes with probes are the safe form.

VERIFICATION: probes /tmp/walk_lean_probe.py and
/tmp/bend_lean_probe.py -- left walks/bends/kneels are now the
EXACT mirror of right ones (walk shoulder -21.6 / head -37.4 /
hand +6.4; bend shoulder -175.8 / head -301.5; kneel -131.7 /
-240.3), rightward values byte-identical to pre-fix.
tests/test_walk_lean_round16.py: 10 tests OK (travel/settle/
anticipation mirrors, run + mud mirrors, bend/kneel mirrors,
stoop-toward-target, right-walk unchanged pins). Sweep: 517 tests OK across 31 animation/locomotion/render/gaze
modules (session proc_ae7274cf3f37, 160s), ZERO failures -- no
re-pins needed (existing pins cover right-walks or
direction-agnostic properties). Delivered-frame check: VERIFIED on the R16 renders. Loop 02
Be Ti RUN leftward (SC05_SH02, shot #19, ~f1560): R15 showed
his head ~+50 px RIGHT of the hips while moving left (the
bug); R16 shows the head slightly LEFT of the hips, running
forward (5-frame global offset between R15/R16 Loop 02
numbering noted -- comparison by shot + in-shot time).
Rightward walk (Loop 02 shot #8, An) and run (shot #3)
show correct forward lean, no regression. Loop 01 walks
are front-view/depth walks (lean invisible in x) except
the tracking-shot walk, also rightward and correct.

RESIDUALS (audited, deliberately NOT changed -- no frame
evidence, small amplitude, or inherited semantics): the
standing hang (arm 0.08 / elbow 0.15 facing-blind, ~9 px --
present in every standing pose for left-facers; fixing
standing() has system-wide blast radius for an invisible
quirk); hammer_strike's relative lean delta (<=0.18 rad, strike
point is absolute -- needs its own probe); give_to's +/-0.06
handover leans (position-relative, small); turn_to's 0.10 dip;
idle sway/breathe (symmetric oscillations); head_tilt and the
data-driven pose path (param-driven -- the caller decides).
The rig convention itself (lean documented "forward" but
implemented absolute) remains architectural debt: any future
primitive that writes a forward-intent lean must sign it by
facing/direction, and the mirror test pattern in
test_walk_lean_round16.py is the regression check.

ALSO FIXED IN THIS PASS (suite R16-2 failures): trait_derivation
mirrors missed by R16-2b -- PRIMITIVE_NAMES += insert_key,
PROP_KINDS += lock, and the two count/list pins in
test_trait_derivation updated (40 primitives, 26 kinds).

## Round 16 closeout (2026-11-15 ~22:26-23:11)

Scope closed with items 1-4 (R16-1 pose persistence, R16-2a birds-eye,
R16-2b ECU key-into-lock, R16-3 gaze/idle steps, R16-4 walk lean).
Staging/attachment, night residuals and identity dressing carry to R17.

Suite: 3160 tests OK, 195 modules (r16_suite3.log; first re-run killed
by a runtime restart, /tmp wiped, server killed -- re-run clean).
Server restarted 22:26:26 PID 18434 with final R16 code.

Renders (standard flow, frame-hash verified fresh):
- Loop 01 req_91d34c59d0c3, TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED,
  Drive draft 1CgTSaNFb144ZAET7E0YwqUiwEEJPyd9Q (41,387,662 bytes),
  QA 14lhXLi_05sSe8xfg_1ERwZdtc8GbWSqQ, manifest
  1DyBy3OiRGXPF2_agnSh8oSIKeMpX9F9N, contact
  19L_IymfFwf3pc1tS1soKaJcZfd9S_CF7, spec 1kXIiG5Y_hUIjxZBPqQ7S5Fd5eP78zA4o.
  29/30 sampled frames differ vs R15 (only static end card identical).
- Loop 02 req_b0fe5da148b7, TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED,
  Drive draft 17NUwjSklRjzRtV3x7G1SpCV8I0sgTDJ0 (37,246,709 bytes),
  QA 1Hcq7Bcm2DLnYXvOcjiIiFFhrCFSxZGFs, manifest
  1GejKdGzEbwXqK7eOGsS7Xs2Af6Nekjzb, contact
  1HVFEltqxyfzM7-picNNAwRz2w8ZxsvTC, spec 1nNaJAaZirC4Pe6i5mT-tM6j_ovkSv0u4.
  30/31 sampled frames differ vs R15. 2118 frames (R15: 2123): shot #21
  is 5 frames shorter (ECU 1.4s -> 1.2s); shots #22-26 start 0.2s
  earlier; all other shot starts identical. Compare Loop 02 by shot +
  in-shot time.

Tester (strict absolute-resemblance rubric, Mai 11:01 + 22:36 restatement):
Loop 01 scores Camera 79, Character 84, Animation 82 (+1), Environment
81, Effects 78, Subtitles 84, Audio 72. NO category at 90. Only Animation
moves: the gaze step structure is the sole R16 change visible on Loop 01
frames; all other hold probes reproduce R15 exactly. Scorecard:
round2/tester/loop01_r16_scorecard.md; coverage:
round2/tester/loop02_r16_coverage.md; probes: round2/tester/r16_probes/.

R16 item verdicts on DELIVERED frames:
- R16-1 VERIFIED (head +102px drop in #13, persists #14, controls stand).
- R16-2a VERIFIED (face-fill 0.87->0.00, hat red 0->0.57, top-down read).
- R16-2b VERIFIED in kind (brass/wood/shackle beat reads; residual: Ba Tu
  face intrusion, new mild defect R16-D1).
- R16-3 PARTIAL: step structure real and visible (median 280K vs R15
  1.84M; 20/85 pairs <100K) but the exact-frozen claim does NOT reproduce
  on delivered frames (1/85 pairs at exactly 0, claimed 20; median 280K,
  claimed ~118K). A ~50-130K/pair dwell floor remains, source unisolated.
  The delivered-frame measurement governs; the isolated re-render claim
  overstated it. R15-D1 stays PARTIAL. Dwell-floor isolation is R17 item 4
  (only if pixel-frozen dwells are required).
- R16-4 VERIFIED (left run torso centroid -108px backward -> +110px
  forward, frac-forward 0.0->1.0; rightward walk/run unchanged, correct;
  travel paths identical). probe_walklean.py band-median method is
  INVALID (subtitle-contaminated); probe_lean2.py governs.

Defects: CLOSED L02-D1, D2, D8. OPEN: D3 (bag floats), D5 (saucer clouds),
D7 (floating props + 2 new instances: key #17 corner, bag #0), D9 (no
straw hat), D11 (FG trunk occludes ~70% of An in #3, major), D12, D13
(identical 783px heights), D15 (blue ellipse), D16 (hut windows dark),
R12-D2 CONFIRMED (identical inputs -> ambience + foley stems differ
run-to-run; dialogue/narration/footsteps bit-identical). Holds: D4, D6,
D10. New: R16-D1 (ECU face intrusion, mild), R16-O1 (held props overlap
faces, mild), R16-R1 (birds-eye subject small, minor). Audio
pronunciation UNVERIFIED. No regressions in any viewed frame.

R17 order (tester): 1. staging/attachment (D11, D7, D3, R16-D1, R16-O1);
2. night + identity (D5, D16, D15, D12, D13, D9); 3. R12-D2 determinism;
4. R15-D1 dwell-floor isolation; 5. ECU lock fill + birds-eye subject size.

## Round 17 -- DESIGN + R17-1 implemented (2026-11-15 night)

Tester R16 order: 1. staging/attachment (D11, D7, D3, R16-D1,
R16-O1); 2. night + identity (D5, D16, D15, D12, D13, D9);
3. R12-D2 determinism; 4. R15-D1 dwell-floor isolation;
5. ECU lock fill + birds-eye subject size.

### R17-1 FG clearance covers the locomotion swept path (L02-D11) -- DONE + verified

Cause (spy-confirmed, r17_d11_probe.py): clear_foreground_from_subjects
ran against the STATIC staging box (An: x 765-1069) and parked the FG
tree group +0.5 m beside it; An's RUN then carried her 380 px right
(hip x 1297) straight behind the trunk. The framing path had solved
the same problem in round 8 (_walk_path_box, path-aware locomotion
framing) but the FG pass never shared the replay.

Fix (product_renderer.py, general, no per-script content):
_LOCOMOTION_STEP_PX = {walk_to 320, run_to 380, walk_mud 300} is now
the single source of truth -- _event_fn uses it (behavior-identical),
and _swept_x_for_actor(windows, start_x, direction) replays the root
path in window order with the retreat flip matching _walk_direction.
_walk_path_box uses the helper (the local _WALK_STEP_PX dict is
gone); the FG subject boxes span [swept_lo - hw, swept_hi + hw].

Verification: spy shows the shot #3 subject box (765.25, 113,
1448.75, 888) and the trunk group shifted +1.25 m; An's joints
unchanged. Full-shot render: head-blob area stable 2069-2225 across
all sampled frames incl. the run (no occlusion dip); still + mid-run
frame viewed -- An fully visible, trunk at the right edge, forward
run lean. Tests: tests/test_fg_sweep_round17.py, 10 tests OK (helper
units + constant pin + spy regression + head-visibility regression).
Sweep over framing/environment/camera/locomotion/render modules: 700
tests OK across 50 modules (session proc_57012943e4e2, 613s, ZERO
failures) -- the staging batch (R17-1/2/3/4a/4b) + all dependent
pins green, no re-pins needed (the insert-key crop pin survived:
the R17-4a exclusion only shifts the pass-2 multi-frame crop).

### R17-2/R17-3 diagnosis (read-only, 2026-11-15 night) -- D7 key + D3 bag

D7 key (spy + stills, r17_d7d3_probe.py / probe2):
- Shots #11/#17 have ZERO compiled events -> _build_shot_prop_machine
  returns None (the `not shot_events` early return) -> the LEGACY
  cue path draws the shot's single prop. The legacy action-kind
  branch unconditionally uses the GROUND rest (staging + 220,
  ground_y - 6), ignoring prop_holder -- even though shot #11
  declares prop_holder=An and #17 prop_holder=Ba Tu, and the event
  history (_incoming_holder) says An holds the key at both t0s.
  Hence the key on the ground by her foot (#11) and at the
  bottom-right corner (#17, where the ground rest lands in the
  cropped interior framing). Fix: the legacy branch checks the
  holder for EVERY shot kind -- event-history holder first
  (_incoming_holder), plan_shots prop_holder only when the pid has
  no event history, ground last. Cue branches (give/bend_pick/
  take) keep precedence; dialogue behaviour unchanged.
- Shot #18 (handover) already works via the machine (ATTACHED).

D3 bag (spy + stills):
- The bag is NEVER drawn via _draw_prop in shot #0: its rest kind
  is "pocket" (hidden) and the machine draw is skipped. The dark
  box the tester read as the bag is an environment crate; the bag
  itself is invisible. In #18 the bag is not in the shot's machine
  at all. It only ever appears during CARRY windows (ATTACHED,
  hanging below the hand, no strap).
- _incoming_holder(bag) is None everywhere (CARRY does not register
  as a hold). Fix: a WORN presentation -- for bag-kind props whose
  owner is visible and which the machine did not draw this frame,
  draw a diagonal strap over the torso + the bag at the hip,
  following the owner's joints. Owner from first_actor_for_pid /
  CARRY actor. Skip at top-view elevation (the known rig-joint
  projection gap). No double draw: skip pids already in
  _machine_draws.
- Also visible in the #0 still: the L02-D15 blue ellipse at An's
  feet, detached from the contact shadow (item 2 of the R17 order).

### R17-4 diagnosis (read-only) -- R16-D1 ECU intrusion + R16-O1 face overlap

R16-D1: Ba Tu's face (75-97K px, bbox x 1588-1919) intrudes in ALL
ECU frames. _insert_anchor_subjects already leans the framing box
AWAY from the HOLDER's head (capped so the prop stays inside), but
only holder heads are collected (from prop/hand pairs). Bystander
heads are invisible to it. The pass-2 telemetry "hands" entries
carry EVERY character's joints (head + head_r), so the fix extends
the same capped lean to every non-subject head disc intersecting
the framing box. No staging change; the prop stays inside by the
existing caps.

R16-O1: held key across Ba Tu's eye (#19 f55, hand at temple, key
centred on the hand) and An's temple (#4 f40). A head-intrusion
AUDIT already exists (round 7/8, _prop_intrudes_head predicate,
holder's own head included) -- it records, never corrects. Fix: a
draw-only head-clearance shift for held small props (exclude
shield/hammer/bag): when the prop point would intrude a head disc,
shift the DRAW position radially outward from the head centre until
clear (+ margin), capped, continuous in the hand position. Apply in
the machine-draw path and the legacy path via one shared helper.

### R17 item-2 diagnosis (read-only, 2026-11-15 night) -- night + identity

D15 blue ellipse: _draw_puddle (product_renderer.py:4067) -- a RAIN
puddle -- draws whenever "bend_pick" is in the shot cues and
prop["x"] is set, with NO weather gate. The bend_pick cue leaks
scene-wide, and the legacy elif chain sets prop["x"] = staging+220
when compiled motion skips the walk branch, so a sunny street shot
gets a rain puddle at the actor's feet. FIX: gate _draw_puddle on
the shot's `rainy` flag (from the environment package). Neither
loop script mentions rain, so the puddle vanishes from both loops;
rainy shots keep the kneel-beside-it moment.

D16 hut windows dark: _build_mediterranean_island hardcodes house
window colour (40,70,120) instead of ctx["window_color"], so the
R15 lit-window rule (ambient < 0.40 -> (255,200,90)) never reaches
them. The skyline/tower windows are lit-aware; the near huts are
the only hardcoded dark glass. FIX: ctx["window_color"] at the
house window element. The window-light rule then also emits pools
from them (capped at 8).

D5 saucer clouds: _draw_cloud_blob's flat underside is
_scale_color(colour, 0.72). At night the R15 haze darkens the cloud
body toward the sky, but the multiplicative underside re-darkens
into a solid disc (sampled 31,29,29) -- a saucer, worst where it
crosses the moon (the disc draws before the elements by design).
FIX: blend the underside shade factor toward 1.0 as the cloud
colour darkens (day clouds keep 0.72, night clouds ~0.96), so the
saucer base vanishes into the body. Moon overlap then reads as a
soft puff, not a disc.

D12 kitchen: the script declares the kitchen's features (wood
table + low stools, wood stove in the corner, pots hanging on the
wall, kettle, shelf) but _build_interior only gates desk/cabinet.
"Ban go" matches has_desk, so the kitchen gets a WRITING desk.
FIX: trait-gated kitchen dressing in _build_interior -- kitchen
words ("bep", "gian bep", "kitchen", "stove") draw a plain table +
low stools (instead of the writing desk), a corner stove + kettle,
and hanging pots on the back wall; cabinet gating stays.

D12 forest: _distant_skyline is wired for EVERY archetype, so
houses + a tower stand behind the forest; the 9-tree builder is
sparse enough to show them. FIX: skip the skyline for FOREST
(denylist, minimal -- settlement archetypes keep it) + a third
tree row (z ~-9.5) and more undergrowth so the treeline reads
continuous.

D13 heights: template heights (male 560 / female 540 / child 400 /
elderly 520) never reach the render -- height_px (uniform
perspective scale at fixed staging depth) replaces them, so all
adults render at 783. FIX: a per-character height scale at
creation (template ratio x body markers: "small"/"nho"/"thap" x
0.85, "tall"/"cao" x 1.08) composing with height_px/CHAR_H. Head
ratio stays 0.34 (it scales with H). Elderly gait already leans
forward (lean 0.12); a RESTING stoop for "bent back" markers is a
separate pose change -- decide after the height fix lands.

D9 straw hat + stocky: HATS = (none, bowler, cap) -- no straw
type, and "Mu rom rong vanh" matches no hat rule (bare "mu" needs
a colour/verb). FIX: add "straw" hat type + phrase markers
("mu rom", "straw hat") + wide-brim art in draw_character_v4 and
the top-view head. "Stocky" IS in _STURDY_MARKERS (sturdy = 1.15x
widths) but 15% on a line torso is subtle -- measure shoulder/
torso widths Chú Sáu vs An in a still before changing the art.

### R17-2 legacy-path incoming hold (L02-D7) -- DONE + verified

Shots with no compiled events have no state machine, so the legacy
cue path drew the shot's prop at the ground rest, knowing nothing
about holds: the key lay by An's foot (#11) and at the frame
corner (#17). Fix: the legacy fallback now prefers the
event-history holder (_incoming_holder) over the plan prop_holder,
drawing at the holder's hand + (10, 14). Spy: key 17.2px from An's
hand in both shots; follows event history (An), not the wrong plan
holder (Ba Tu, 635px away) in #17. Stills viewed. Tests:
tests/test_legacy_hold_round17.py, 2 tests OK.

### R17-3 worn-bag presentation (L02-D3) -- DONE + verified

The bag's rest kind is "pocket", so the machine skipped drawing it
entirely (the dark box the tester saw in #0 is an environment
crate, not the bag). Fix: _worn_bag_owner possession walk
(CARRY-first default owner from t=0; HAND_OVER transfers; RELEASE
clears) + a post-draw worn block (strap from shoulder, bag at the
hip, skipped when the machine/legacy already drew it, skipped at
elevation >= 45 deg). Counts: shot #1 exactly one bag draw per
frame (machine during CARRY, worn after); shot #6 birds-eye zero.
Stills viewed (#0 strap + hip bag; #18 handover). Tests:
tests/test_worn_bag_round17.py, 12 tests OK.

### R17-4a ECU bystander exclusion (R16-D1) -- DONE + verified

First attempt (box-level lean) reverted: the 180x120 subject box
never intersected Ba Tu's head, and the crop-level geometry was
the real problem. Landed: crop-level exclusion -- median bystander
heads from grip telemetry (holders excluded), the frozen crop
rect shifted away from intruding head discs (same size, prop kept
inside with margin). Full shot #21: Ba Tu cleared in 2 shifts;
frames f0/f14/f27 viewed, her face gone, the key-into-lock beat
reads. A unit test caught a clearance off-by-one (fixed with a
final re-check). Tests: tests/test_ecu_exclusion_round17.py, 5
tests OK. FOLLOW-UP: the exclusion runs only in the pass-2
multi-frame path; still_only/storyboard previews of ECU shots can
still show the bystander (preview/delivered mismatch, no
delivered-frame defect).

### R17-4b held-prop head clearance (R16-O1) -- DONE + verified

The head-intrusion audit recorded overlaps but never corrected
them. Fix: _clear_head pushes held-prop draw positions radially
out to head_r + 0.05H + 8 (draw-only, hand untouched), in the
machine loop (held states, kinds except shield/hammer/bag) and
the legacy branch. Full renders: head_intrusion_count 0 in shots
#4 and #19; frames viewed (key beside the face, face clear).
Tests: tests/test_head_clearance_round17.py, 6 tests OK.

### R17 item 2 implementation -- DONE + verified

D15: _draw_puddle gated on `rainy` (one line; rainy already in
scope). D16: Mediterranean house windows use ctx["window_color"]
(the lit rule); night windows render (255,200,90) + light pools.
D5: TWO fixes -- the cloud underside shade blends toward 1.0 as
the colour darkens (day clouds keep 0.72), AND night cloud
elements puff toward a rounder aspect (width x0.70, height x1.44
at full haze; rng draw order preserved so day/dusk layouts are
untouched) + stronger sky haze (0.95). The first fix alone did
NOT change the visible read: the 4:1 ellipse silhouette itself
was the saucer (measured row profile: smooth ellipse, aspect
4.3). Re-rendered #14 viewed: round puffy night clouds, no
saucers. D12: trait-gated kitchen dressing in _build_interior
(table + stools + corner stove + kettle + hanging pots; writing
desk skipped when the room is a kitchen) and the forest loses
the distant settlement skyline + gains a third tree row and more
undergrowth. D13: stature from BODY_TYPE at derivation time
(small 0.85 / tall 1.08; small does NOT stack on the child
template) + template height ratios at map_character (male 1.0 /
female 0.964 / child 0.714 / elderly 0.929); rendered heights An
755 / Ba Tu 618 / Be Ti 559 / Chu Sau 783; head ratio 0.34 holds
by construction. D9: "straw" hat type (HATS + phrase markers +
straw tan #D2B48C + wide-brim/flat-crown art + generic top-view
read) and the sturdy torso taper inverts (broad shoulders).
Frame verification: stills #0 (no puddle), #4 (forest, no
houses), #11/#14 (lit windows, round clouds, straw hat), #17
(kitchen furniture, three distinct heights), #6/#21 (below).
Tests: tests/test_night_identity_round17.py, 22 tests OK.

### R17 R12-D2 determinism -- DONE + verified

Root cause: ffmpeg anoisesrc defaults to a random seed, so every
noise-based stem differed run to run. Fix: all 19 anoisesrc
inputs in the synthesis map carry :seed={seed} (fixed 20261112
in _synth_segment's format dict) + the rain bed call. Verified:
same spec twice -> byte-identical WAVs (stone_crack, street_bed,
room_tone, wind_bed, soft_rustle); distinct specs stay distinct.
Tests: tests/test_stem_determinism_round17.py, 3 tests OK.

### R17 R15-D1 dwell-floor isolation -- CLOSED (measurement artifact)

The tester's dwell floor (1/85 exact-frozen, median 280K) vs
ATLAS's probe (20/85, median 118K) is a CROP-PLACEMENT artifact:
localising the diff pixels on dwell pairs shows they live ONLY
at the MOUTH (461 diff pixels on pair f5->f6, all on the lips;
overlay viewed) -- Linh is speaking, and the mouth correctly
moves. In ATLAS's crop the mouth fell inside the masked feature
box; in the tester's it leaked past the mask's right edge. The
head/eyes/brows/hair/background are pixel-frozen between steps.
Pixel-exact frozen dwells are the WRONG criterion for a talking
shot; the criterion is head-rim stillness with the mouth
excluded. No animation change. The R17 tester brief must mask
the mouth fully.

### R17 item 5 -- measured, no change

ECU lock fill: the lock + key read large and clear in the ECU
still (padlock ~200x160px, brass key in the lock, panel
centred). No scale change. Birds-eye subject size (R16-R1): the
subject is ~17% of frame height in the establishing birds-eye --
correct for an establishing shot (street/trees/bench context is
the point); the top-down read (cap disc, no face, foreshortened
limbs) is correct. No framing change. Both recorded as
tester-judged on the R17 renders.

### R17 CLOSEOUT (2026-11-16 ~01:27)

Suite: 3220 tests, 202 modules. First full run hit 6 stale pins,
all recomputed from the R17 mechanism and re-pinned
(`r17_repin.py`, 4 modules re-verified 117 OK, no product-code
change): trait key set + "stature"; child design height 587 ->
419 (587 x 400/560); FOREST day floor 90 -> 80 (86.52 measured,
skyline artifact gone); strike-MCU crop 1px left; streak window
extended to the full anvil cluster; pulse measured against the
ambient baseline (the flash is real on all 3 contact frames:
519/305/453 new-warm px; the old min>max assertion was phase-luck
-- the R7 delivered numbers never satisfied it either). A runtime
restart killed the first suite run + the server mid-run; both
were re-run/re-started (server PID 1870, 00:04:01, R17 code).

Renders (standard-flow drivers, sequential): Loop 01
req_9c93585753df (1490 frames, TECHNICAL_PASS), Drive draft
1r0NMBe_JcLgXwQeAA-AGziaGk6EstiDh; Loop 02 req_7107b941a959
(2118 frames, TECHNICAL_PASS), Drive draft
1mJHRNLfNuH4Eul7mwEQoDijY2Aa_fVJK. Frame-hash vs R16: 29/31 and
30/31 differ -> FRESH (identical frames are static end cards).

Tester (strict absolute rubric): Loop 01 Camera 79, Character 84,
Animation 84 (+2, measurement correction only), Environment 81,
Effects 78, Subtitles 84, Audio 74 (+2, determinism closure
only). NO category at 90. VERIFIED (11): D11, D7, D3, R16-D1,
R16-O1, D15, D16, D5, D13, D9, R12-D2. PARTIAL: D12 (forest
closed; kitchen partial -- stove out of frame, pot reads as a
flat disc). CLOSED as measurement artifact: R15-D1 (dwell floor
= speaking mouth; 28/85 frozen, median 131,622 under the
corrected mask). JUDGED ACCEPTABLE: R16-R1 + ECU lock fill.
Holds all hold; NO regressions. NEW: R17-D1 (shot #15: key
static at the panel edge, ~400px from An's reaching hand, no
lock visible).

R17-D2 (found by ATLAS during closeout verification, NOT by the
tester; CORRECTED in R18 -- the first closeout note below was
wrong): character_design.json said 419 for Be Ti. ATLAS first
concluded the record alone was wrong and delivered frames were
559. WRONG: the render path applies scale_ratio through
char_scales, so delivered frames were ALSO 419 -- the adapter's
implicit child 0.75 double-counted with the R17-D13 template
ratio in BOTH. Fixed in R18 by retiring the implicit default
(children render at 783 x 400/560 = 559; explicit scales still
compose). The R17 report to Mai stated the wrong version; the
R18 report must correct it.

R18 order (tester): 1. R17-D1 key-hand attachment in #15;
2. D12 kitchen readability; 3. animation gaps (speech-locked
nod, front-view lean, wider gestures, squash/stretch);
4. effects richness; 5. polish (clouds, stocky read, elder
stoop, ECU lock size); 6. awaiting Mai (BGM, listening, fingers).
Plus R17-D2 (design record) -- small, fold into R18.

### ROUND 18 (2026-11-16; tester order: R17-D1, D12, animation gaps, effects, polish)

R18-1 cue-coverage gate (R17-D1). Shot #15 carried the
scene-leaked "give" cue while its HAND_OVER event belongs to a
later split shot; the round-7 _compiled_motion guard covered
locomotion only, so the legacy give_fn staged a phantom
handover. give_to puts the prop at the meeting point from u=0
while the hands lerp toward it, and the meeting point was
beyond An's reach, so the key sat frozen at (1293, 419) while
her hand never contacted it. Fix (product_renderer pose
section): a prop-affecting legacy pose stages only when an
event of the same family covers THIS span (HAND_OVER for give,
BEND_PICK/KNEEL_PICK for bend_pick) -- or when the package has
no compiled actions at all (free-form, where cues are the only
motion source). When an event covers the span the W4 loop owns
the pose anyway, so the gate changes nothing there. Verified:
key at An's hand + (10,14) exactly, following the idle sway;
still shows the key in her hand; #18 stays machine-owned;
free-form packages keep the legacy give. Tests:
test_cue_coverage_round18 (3). FOLLOW-UP (R18-F1, not fixed):
give_to still places the prop at the meeting point from u=0 in
free-form legacy gives; the principled fix is prop-tracking
the giver's DRAWN hand (post-IK). Only free-form shots can hit
it now.

R18-2 child-scale retirement (R17-D2, CORRECTED). The R17
closeout first claimed only the design record was wrong; the
render path applies scale_ratio through char_scales, so
delivered frames were ALSO 419: the adapter's implicit child
0.75 double-counted with the R17-D13 template ratio in both.
Fix: the implicit AGE<14 default is retired (adapter); child
smallness is the template ratio's job alone (559 at 783);
explicit scale_ratio traits still compose (0.75 -> 419,
1.8x -> 1409). Verified: cast scale_ratio None, design heights
755/618/559/783, head ratio 0.34, rendered ratio H/height_px =
400/560 exactly. Tests: test_child_scale_round18 (4). The R17
report to Mai stated the wrong version; the R18 report must
correct it.

R18 D12 kitchen readability. Diagnosis: the stove DREW (default
camera) but sat outside every subject-framed shot at x -6.2;
at -4.6 the left-staged subject occluded it and the lamp pole
projected exactly onto it. Fix: stove assembly -> x -3.9
(reads beside the subject, left half of the back wall),
cabinet -> the corner x -6.2 (kitchen only; study keeps -4.6),
lamp -> x -0.5 in kitchens (beside the table; study keeps
-2.5; has_kitchen gate hoisted above the lamp block). Pots:
new _draw_hanging_pot (body + rim arc + handle arc +
highlight; flat fill below 8px radius), dispatched in
_draw_blob before the flat-ellipse fallback. Verified: default
view reads (stove + flue + kettle, cabinet in corner, three
structured pots); shot #17 still reads (stove box + firebox
beside An, structured pot top-right, Be Ti at the corrected
559 height). Tests: test_kitchen_round18 (4).

### ROUND 18 CLOSEOUT (2026-11-16 ~03:05)

Suite: 3231 tests. Full run: 2 failures -- one stale pin
(test_child_scale_from_age, re-pinned to the retired-default
mechanism: scale_ratio None + child template, verified) and one
load-flaky audio test (test_full_stem_mix: OK in isolation and
as a 72-test module; no R18 audio change). The earlier 820-test
dependent sweep had 2 shield failures, both re-pinned from the
mechanism: the guard-crouch floor 110 -> 90 (Be Nam's corrected
height moved the OTS anchor; Ong Ba staging H 681, drop 96.6 =
0.142H, counterfactual at 0.75 reproduces 121.1) and the disc-size
test rewritten onto _draw_prop sizes (the pixel-window span is
contaminated by background timbers at the new camera; f32's 289
was contamination, the true diameter is ~232 and constant).

Renders (server restarted on R18 code, PID 21531, 02:31:35):
Loop 01 req_013ab41d5b88 (1490 frames), Loop 02 req_c9c37b84b269
(2118 frames), both TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED.
Drive: Loop 01 1g4HvHC5q5qVUqsFfE3BPruGXJcoVfwXy, Loop 02
1WeVPVut4hmzgkd00HQzaP7zuZQpURm2d. Frame-hash vs R17: Loop 01
24/31 differ; Loop 02 per-shot diffs exactly #0 (gate), #15
(gate), #16-#25 (child height + kitchen) -- all other shots
identical, no staleness, no regressions.

Tester R18: Camera 79, Character 84, Animation 84, Environment
82 (+1, D12 closure), Effects 78, Subtitles 84, Audio 74 -- NO
category at 90. VERIFIED: R17-D1 (key 1495px -> 36px from An's
figure, 0/41 frames >200px; #0 phantom stoop removed), R17-D2
(delivered frames confirmed 419 in R17, now 559; D13 CLOSED),
D12 (stove cluster 2px -> 114px, pot light px 0 -> 448, lamp
beside table). ALL holds hold. NEW: R18-D1 (minor) -- the taller
child's head disc crowds the elder's face edge ~42px in #17,
~35px in #19; faces stay readable. R19 order: R18-D1 staging
separation -> animation gaps -> effects richness -> polish ->
awaiting Mai (BGM, listening, fingers).

### ROUND 19 (2026-11-16; tester order: R18-D1, animation gaps, effects, polish)

R19-1 swept head separation (R18-D1). The R6-D4 pass separated
STATIC standing boxes, but locomotion carries the head up to
380 px from the staging mark: Loop 02 #17 (a 320 px legacy
walk, no compiled events) and #19 (a 380 px compiled run)
both put Be Ti's head on Ba Tu's face. The pass recorded no
moves because the static boxes clear by 167 px. Fix: module
helper _swept_head_range replays compiled windows via
_swept_x_for_actor, folds in the legacy cue travel (board /
run / walk, mirroring the pose section's legacy branches,
cues via _effective_cues -- `cues` is defined after the pass),
and grows both ends by the gait-lean allowance (0.09 x gh).
The pass separates swept ranges ordered by swept midpoint;
push loop, exemptions, margin block and need (0.2 x min head
radius) unchanged. Non-locomotion lean travel (bend_pick)
is NOT swept -- bends target props and pick staging plus the
sightline pass already separate those groups; extend only if
the tester finds a bend collision. Verified: #17 clear by
157 px, #19 clear by 280 px across sampled frames; #17 f27
reads beautifully. Tests: test_head_sweep_round19 (7).

R19-1b anchor OTHERS widening (follow-up found by frames).
After the separation, #19's SRS crop cut Be Ti's head at the
right edge: the pass's margin guard checks the FULL frame,
but safe_frame judged Be Ti FULLY OUT from his STANDING head
box (cx 1566, outside crop [178, 1378]) while his run carried
him INTO the crop mid-shot. The lead's anchor box was already
walk-path-widened; the others' were not. Fix: the close_up /
medium_close_up / extreme_close_up-tight / shot_reverse_shot
branches widen the OTHERS boxes with _walk_path_box too, so
safe_frame's fully-in-or-fully-out rule judges the TRAVELLED
extent. Legacy-travel shots without compiled events are
already covered by _LOCOMOTION_WIDENED_TYPES (full-frame
anchors). Verified: #19 crop re-centres on the union (focus
1176, rect [577, 1777]); Be Ti and Ba Tu fully in frame, An
fully out as in R18; f55/f83 viewed. Note: safe_frame has TWO
definitions in camera_planner.py (661 and 835); the 835 one
binds (it is the one with the scale ladder + rule 2). Tests:
in test_head_sweep_round19 (shot #19 in-frame assertion).

R19-2 speech-locked nod. The talk nod ran as a free 0.5 Hz
quantized sine over the WHOLE shot, nodding through the 0.35 s
post-voice beat while the mouth was closed. Fix: nod() takes
speech_gate=(start, end); the amplitude is gated by the real
voice segment -- the same [0, voice_duration] span
speech_mouth_envelope uses, with the same 80 ms ramps. The
gate runs on RAW time (the quantized gaze clock lags real
time by up to one dwell, which dragged the nod a quarter
second into the beat -- caught by the spy, fixed before
landing). The sine stays on the gaze grid. speech_gate=None
keeps the exact historical behaviour (compilable nod, listen
nods, all existing tests). Frame loop passes the gate to the
TALK nod only; listen nods stay ungated (reactions may
complete during the beat). Honest granularity note: the
tester asked for phrase/syllable-driven nodding, but no word
timing exists in the pipeline -- the mouth envelope docstring
explicitly refuses to fabricate it, and the nod follows the
same rule. The voice-segment gate is the strongest
speech-lock the real timing supports. Verified by spy on the
real path (Loop 01 shot #2): 28 distinct head_look values in
the voice span, exactly 0.0 in the beat. Tests:
test_speech_nod_round19 (4).

R19-3 front-view lean. The rig's x-axis is the sagittal
plane: a forward lean shifts the shoulder/head sideways by
sin(lean) x torso, which in front view slid the whole upper
body sideways while the hips stayed put. Fix (drawn-space
only, the _squash precedent, J untouched): in front view the
shoulder/head x re-centre on the hip (the head keeps its
lateral head_sway_x); the y values already carry the
cos(lean) foreshortening, so the head drops and the torso
compresses -- the correct front-view read. Profile /
three-quarter / back drawings are byte-identical. Back view
keeps the sideways shift (OTS listener, minimal lean) --
follow-up, not this round. Verified by stills (lean 0.40:
centred, head dropped ~18 px, torso compressed) and by
pixel tests. Tests: test_front_lean_round19 (5). LATENT GAP
noted for follow-up: front-view limbs are fully synthetic
(fixed offsets from the shoulder), so arm gestures (swing,
wave, give-reach) do not animate in front view at all.

R19-4 wider walk swing. Measured on the rendered Loop 01
shot #7: the walker's hands travelled 67 px (0.11H) vs the
shoulder. GAIT_DEFAULT arm_amp 0.25 -> 0.45 (the v6 value).
Resolution of the conflicting reference readings: the v6 cut
read the reference as "arms do NOT swing -- hands committed
to a task", but that governs TASK walks, which the arm_mode
system already handles (task 0.25x, restrained 0.10x,
carrying fixed); a free walk swings. Wiring arm_pose per
event (held-prop walks use task/carrying) is the follow-up;
until then every rendered walk uses the swing mode, and the
D1 per-template gait dicts remain unwired (their stride
values belong to the rig's other cycle function, not
_locomote -- do not wire them wholesale). Verified: hand
travel 131 px (0.20H), bystanders unchanged; f20/f33 viewed.
Tests: test_walk_swing_round19 (1).

R19-5 squash/stretch. A general mechanism: a `squash` pose
channel (default 0.0 in the rig pose dict; joints() ignores
it), a drawn-space projection in draw_character_v4 (heights
above the ground line scale by (1 - sq), widths by
(1 + 0.6*sq) around the hip, clamped to [-0.25, 0.35]; the
head stays a rigid circle and rides the squash, preserving
the 0.34 head ratio). sq = 0 is the exact previous drawing
(the projection early-returns). First consumer:
hammer_strike -- anticipation stretch on the downswing
(-0.3 x MAG), squash peaking ~2 frames after contact (MAG
0.08, a 2-frame rise -- intentionally fast, it IS the
impact), overshoot stretch (-0.4 x MAG), settle by the
cycle end; the envelope is continuous at every phase
boundary. Run landings / shield blocks are future consumers
of the same channel. Verified: shot #3 f13/f22 viewed
(grounded, no pops, head intact); envelope + projection
pixel tests. Tests: test_squash_round19 (4).

Effects richness and polish (tester order items 3-4) move
to R20: this round already carries five items, each with
frames and tests.

### ROUND 19 CLOSEOUT (2026-11-16 ~05:17)

Suite: 3252 tests, 1 failure -- test_scarf_round10 leaned-band
(the test measured the drawn scarf against the UNPROJECTED
rig joints; the R19 front-view remap moves the drawn neck.
Viewed: the scarf wraps the drawn neck correctly, level, under
the chin). Re-pinned honestly: the tilt assertions moved to
profile view (where a lean tilts the axis); a new front-view
test measures attachment against the DRAWN disc from pixels
and asserts the band stays level. Suite effectively GREEN at
3253 (R18: 3231; +22 = R19 modules + the scarf addition). One
full-suite run was killed by a runtime restart mid-run and
re-run cleanly (idempotent, safe to repeat).

Renders (server restarted on R19 code, PID 18861, 04:34:18):
Loop 01 req_020fca22ae34 (1426 frames), Loop 02
req_db6a67ff9ca3 (2118 frames), both
TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED. Drive: Loop 01
1CnxhXsonQ62AZoSHg7QWyg1Xq-KFidt7, Loop 02
1SrC3fohb8fkGEomUHWONnFsyiVw-g3zH. Frame-hash vs R18: Loop 02
9/31 sampled frames differ (fresh, not stale); Loop 01
incomparable by frame (see TTS re-flow below).

TTS NONDETERMINISM (new finding, R20 item 5): Loop 01's
timeline RE-FLOWED (17 shots -> 15, different split points)
because the TTS voice durations vary run-to-run (line01
617572 -> 645220 bytes; line02 615268 -> 530020). The
provider (tts_cli_provider.py) has NO cache and NO seed; the
audio-driven timeline re-splits shots from the voice spans.
Loop 02's timeline was identical this run (same starts and
durations), so the re-flow is per-run luck, not an R19 code
effect (no R19 edit touches timeline construction). The R19
Loop 01 render is a valid pipeline output; holds were
compared by scene + shot type. Fix direction (R20): pin or
cache voice durations by text+voice hash. The tester found
the re-flow introduced NO defect (all beats present,
subtitles aligned).

Tester R19: Camera 79, Character 84, Animation 86 (+2),
Environment 81 (-1), Effects 78, Subtitles 84, Audio 74 --
NO category at 90. VERIFIED (5/6): R18-D1 (#17 clear by
157 px, #19 by 276 px; CLOSED), #19 SRS framing (Be Ti fully
in frame every sampled frame, An fully out), speech-locked
nod (two instruments: disc centre-X range 13.7 px -> 0.6 px
in the beat; rim-strip diffs exactly 0 in the beat vs a
491,848 nod step in R18), wider walk swing (delivered hand
envelope 45 px -> 163 px, 0.30H, natural, bystanders still),
strike squash (head-disc dip +50.6 px 3 frames after
contact, head diameter constant, feet planted). NOT
VERIFIED: front-view lean -- NO delivered frame exercises
the turn-anticipation front view (mechanism correct in
isolation; stays UNEXERCISED on the absent list, not a
visible defect). Holds: all hold except 2 partial (D12, see
R19-D1; L02-D7, see R19-D2). 8 Loop 02 shots + Loop 01 #0
byte-identical to R18; Loop 02 audio byte-identical.

NEW DEFECTS (both side effects of R19 changes, reported
honestly): R19-D1 (regression, moderate) -- the staging
separation moved Ba Tu left (disc cx 1041 -> 867) onto the
kitchen lamp in Loop 02 #17; the lamp is hidden all 55
frames (stove + kettle hold; lamp still visible in #19).
R19-D2 (minor) -- the wider swing hides the held key behind
the worn bag at swing extremes in Loop 02 #11 (f48: 0 brass
px vs 343 px in R18). R20 order: R19-D1 (staging must not
occlude verified background elements -- general fix), R19-D2
(held props stay visible), effects richness, polish (clouds,
elder stoop, flue/kettle, R18-F1, squash beyond the strike,
a delivered turn shot for the front-view lean), voice
pinning/caching, awaiting Mai (BGM, listening, fingers).

### ROUND 20 (2026-11-16; tester order: R19-D1, R19-D2, effects richness, polish, voice pinning)

R20-D1 dressing-aware separation (R19-D1). The R19 swept head
separation moved Ba Tu onto the kitchen lamp in Loop 02 #17
(head 9 px from the shade centre; shade 80.9% face-filled, all
55 frames) -- staging passes had no environment awareness.
Fix: a dressing loop after the headroom re-fit, before
`metrics`. Module helpers: _dressing_rects (MG/BG elements,
projected; skips clouds/smoke/steam, distant-backdrop kinds,
and WALL TRIM -- self or any attachment ancestor kind in
{room_wall, wall, window, pilaster, mullion, facade}; width <
15% of W; area >= 1000 px2; margin x1.2) and
_drawn_height_factor (mirrors map_character: registry names ->
1.0, else template height/560 x stature). The loop recomputes
swept head corridors with DRAWN heights (the true root cause
of the residual false coverage: the pass used pre-template
char_metrics heights, 764 px, while the render draws 602 px),
finds characters whose corridor contains a dressing rect's
centre, and pushes 0.1 m/round (max 10 + 1 evaluation round),
away-from-element first then through it, bounded by the frame
margin and both neighbour pair-gap guards; oscillation
detection via seen states; unresolved recorded from the
break/final coverage. Records head_clearance[dressing_moves]
and [unresolved_dressing]. Verified: #17 Ba Tu total -1.2 m,
shade face_frac 0.809 -> 0.129, still viewed (lamp + pole
visible, heads separated); #19 framing holds. Tests:
test_dressing_round20 (8). Known follow-up: hanging pots are
wall trim by the ancestor rule -- a builder-set keep_visible
flag would protect them properly. Failed iterations (do not
repeat): protecting ALL small elements (wall trim chased, lamp
never targeted); moving the loop after the re-fit alone (the
re-fit does not change the camera in #17 -- the camera theory
was wrong).

R20-D2 held-prop worn-bag clearance (R19-D2). The wider R19
walk swing carries An's hand (and the key at hand+(10,14)) to
the dead centre of her worn letter bag's rect in Loop 02 #11
f48; the bag draws after the props, so the key reads 0 brass
px. Fix (the _clear_head precedent, generalized to rects):
worn-bag presentations computed once per frame from the
pre-draw joints (_worn_draws, incl. the drawn rect covering
the bag body + handle arc); held-prop DRAW positions push
radially out of every worn-bag rect (_clear_rect_radial /
_clear_worn_bags, margin 6 px) in the machine loop and the
legacy branch, with the same held-state/kind gating as
_clear_head; the worn draw block consumes the same
precomputed positions so clearance rects match drawn bags
exactly. The hand never moves. The push is continuous except
exactly at the rect centre (the _clear_head precedent);
pushed points always land outside the rect within one margin
(grid-verified, 8249 points). Known corner: when the machine
stages the bag itself the hip rect is phantom for that frame.
Tests: test_bag_clearance_round20 (9, incl. the #11 render:
no key centre inside a bag rect, brass > 100 px at f48).

R20-3a strike variety + secondary burst. burst_positions /
debris_positions were already seeded per strike_index, but
every streak drew the same straight shape. _draw_sparks now
derives per-streak tail/width/head-dot styles from each
burst's own velocity spread (_burst_streak_styles, pure
function, no tuple-shape change); debris fragments vary in
radius and cooling rate by index; burst_positions gains
secondary=True (slower, lower, wider ricochet spray, separate
seed, 6 sparks) drawn at age-6 from the primary's age/index
(no new renderer keys). Tests: TestSecondaryBurst,
TestBurstStreakStyles, TestBurstCanvas, TestDebrisVariety.

R20-3b impact ring + speed lines. In _build_frame, after the
worn-bag block (topmost, like a comic beat): an expanding
ring (3 frames) + star flash (2 frames) at the sparks
element's projected centre at each strike moment, and speed
lines trailing the hammer through the STRIKE phase
([HOLD_U, STRIKE_U] x 0.9 s) when the hammer's own drawn
position moves downward fast (machine hammer draw, else the
striker's hand_r). Anchors on real state only: no sparks
element / off-camera -> nothing. Verified on Loop 01 #3: ring
lower-band 358/273 px at f19-20, 0 elsewhere; corridor 681 px
at f18 (the STRIKE frame), <= 20 off-window; frames viewed
(f18 lines, f19 ring+star, f24 varied burst). Note: speed
lines are measurable only at the swing bottom (1 frame in
this shot); widening the window is R21 work if the tester
wants more.

R20-3c animated smoke. smoke_positions (per-puff lifetimes,
aperiodic) + _draw_smoke (one shared blurred layer) animate
rising smoke per frame before the characters. Only elements
flagged rises=True animate (forge_smoke, centre moved to the
chimney mouth y=4.7, rise slowed to 0.012-0.022/frame so the
plume stays in frame); distant artillery smoke and quench
steam keep the static blob. Verified: counterfactual still
diff 25401 px, mean lift 12.5; plume ROI brightness varies
55.0-63.8 across frames; plume viewed above the chimney in
#5. Tests: TestSmokePositions, TestSmokeCanvas,
TestStrikeRender (4 render tests).

R20-3 test fallout (honest re-pin): test_burst_round9's fixed
ROI missed the ambient field after the R20-D1 dressing loop
moved the #3 crop 42 px (counterfactual-verified). The ROI
now derives from the f24 burst centroid inside the anvil
neighbourhood; all 12 period pairs differ.

R18-F1 give_to prop tracking. The machine TRANSFERRED path
already lerps between the live hands; the legacy give_to
primitive parked the prop at the meeting point from u=0.
Fixed: the prop lerps between the DRAWN hands by u (receiver
midpoint for "both"), read from joints() after the pose/target
update. First attempt (track the hand TARGET) was wrong: when
staging exceeds combined arm reach the target over-claims by
up to 180 px while the drawn hand stalls (fixture violated
A-S7; the clamp docstring says so honestly). Tests:
test_give_prop_round20 (3, incl. the beyond-reach case).

R20-5 voice pinning. tts_cli_provider gains a
content-addressed cache (key = engine version, voice, text,
speed, normalisation params; normalised WAV stored under
~/.cache/ai_clip_studio/tts/, outside the repo; atomic
temp+rename stores, best-effort; manifest records cached vs
synthesised + hits). Seeded from the R19 job voices (16/16
lines verified by ffprobe duration vs the timeline, 0
skipped), so R20 renders reuse byte-identical audio and the
timelines match R19 exactly. CAUGHT: the P8 manifest test's
fake sine audio polluted the shared cache (2 entries) --
deleted, and the test now uses an isolated temp cache dir.
Tests: test_tts_cache_round20 (7).

Cloud puffs (polish). Wide sky clouds (aspect > 2) read as
flat ellipses: bumps scaled by ry alone. _draw_cloud_blob now
uses five bumps for aspect > 2 with heights floored at a
fraction of rx; round clouds keep the exact historical
layout. Top-edge roughness 12 px (was ~2-3). Tests:
test_cloud_puffs_round20 (2). Frames viewed (#5 top band:
scalloped edge).

DEFERRED to R21 (tester polish remainder, recorded, not
dropped): elder resting stoop (needs a sequencer-safe hook --
idle runs only when a character has no windows, so a base
lean must survive holds; investigate before implementing),
flue pipe/kettle readability, stockier read, squash consumers
beyond the strike (run landings, shield blocks), a delivered
turn shot so the R19 front-view lean can be verified,
ECU lock size (lowest), weather systems, shackle-beat
richness.

### ROUND 20 CLOSEOUT (2026-11-16)

Suite: 3301 tests. The first full run showed 1 failure + 21
errors, all from R20 code: `_smoke_els` was assigned only
inside the `elif _env_pkg is not None` branch, so env-less
shots (map shots, etc.) raised NameError in `_build_frame`
-- fixed by binding `_smoke_els: list = []` beside
`_flame_els` (the Round 7 precedent: bound on EVERY path).
The 1 failure was the stale strike-MCU crop pin, re-pinned
[645, 0, 1845, 675] -> [603, 0, 1803, 675] from the
counterfactual-verified R20-D1 42 px shift at the same 1.6
scale. Affected-module sweep: 251 tests OK. Suite
effectively GREEN at 3301.

Closeout incidents (all recovered, nothing silently
dropped). (a) DISK QUOTA: the first R20 Loop 01 job
(req_594eeca9fbbb) died mid-render with Errno 122 after 590
frames; home was at 106G, jobs/ at 87G. Freed ~73G by
deleting ONLY frames/ + flat_frames/ (regenerable PNGs)
from every job except the R19 baselines
(req_020fca22ae34, req_db6a67ff9ca3); all JSONs, voices,
storyboards and draft.mp4s kept. Grep-verified no test
reads old job frames directly (helpers re-render from
timeline.json). Home 106G -> 33G. The failed job's JSONs
are kept as evidence: voices_manifest cache 7/7 hits,
timeline 15 shots. (b) DRIVE UPLOAD: the pipeline's
auto-upload subprocess timed out (TimeoutExpired) for BOTH
R20 jobs although the renders were complete and
TECHNICAL_PASS. Manual CLI uploads worked for the 8 small
artifacts; the 2 draft.mp4 uploads were initially refused
("an equivalent connector write is already running") by a
stale guard tied to a pending approval card raised 07:45
for the pipeline's first upload attempt. Mai approved the
card 08:19:57 ("Allowed once"); immediate retries
succeeded. Lesson: a timed-out pipeline upload leaves a
stale connector-write claim until its card resolves --
retry only after the card clears, and never dodge it with
a renamed copy. (c) The hardened closeout poll
(stage-failure detection) over-flagged contact_audit and
staging_duplication_audit: both fail IDENTICALLY in R19
(2/4 interactions; 1 pair under MAD 12.0) and are
non-gating -- the pipeline proceeds past them to
creative_qa and upload. Do not treat them as regressions.

Renders (server restarted on R20 code 06:45, health 200;
TTS cache verified: R20 timelines byte-identical to R19 --
Loop 01 15 shots / 1426 frames / 59.42s, Loop 02 27 shots
/ 2118 frames / 88.25s; tester verified 7/7 + 9/9 cache
hits and byte-identical voices). Frame-hash freshness vs
R19: Loop 01 815/1426 frames differ, Loop 02 1818/2118
differ -- fresh R20 code, not stale. Loop 01 job
req_c15fc20a2a07 (Drive draft 1rJOA-gr1CcXUDlENYCuaLDMOnTYXMCS6,
QA 1GwDHcM6PfEfPeBLClrXuoxRJNqoNWtol, manifest
1kB4PGvKOTyexqsqZ0qGniuci0th6L33S, contact
1nBkgEE9nFHYN28UJs-hVOsWtdWIR7f5Z, spec
1tq_6AKqRK8ADoVUWq79o1foxhrjlpxj0). Loop 02 job
req_9525d57a99ee (Drive draft 19S1KFeE9Bd3YLtFWuhfC_gEsdWunbqmD,
QA 1q1gbbt7X9sXO1KC_vWSawHYqaBLZ9fN6, manifest
1o6NTLKouX4t_O0275495Kz16RalgkJYx, contact
1yVWH-kSouQAbXDqqLy7XTm7gl1Jo9t0J, spec
1kKLmZK-MAiuLdGL4jxX7GrbP1QarYmB8). Both
TECHNICAL_PASS/CREATIVE_REVIEW_REQUIRED (uploads manual;
job.json drive keys are null -- the IDs above are the
record).

Tester R20 (strict absolute rubric; scorecards
round2/tester/loop01_r20_scorecard.md +
loop02_r20_coverage.md; probes r20_probes/): Camera 80
(+1), Character 84, Animation 86, Environment 82 (+1),
Effects 80 (+2), Subtitles 84, Audio 75 (+1). NO category
at 90. VERIFIED on delivered frames: R19-D1 CLOSED (lamp
visible all 55 frames of #17, shade face-fill 0.791 ->
0.127, heads separated, #19 framing holds); R19-D2 CLOSED
(brass 0 -> 520 px at #11 f48); impact ring + star;
speed lines (WEAK, ~1 frame); animated smoke (decisive);
cloud puffs. PARTIAL: burst variety (within-burst only).
NOT VERIFIED: secondary burst (no wider/lower signature
on pixels), debris variety (ground-window distributions
overlap), R18-F1 (unexercised -- #15 is a one-hand grip
insert, byte-identical, not a transfer), front-view lean
(UNEXERCISED, carried). All holds re-verified
(nod/squash/rim-diff byte-identical; swing 163 -> 175 px;
child scale; shield; birds-eye; night; puddle). NEW:
R20-D1 (moderate) -- the dressing loop overshot the Loop
02 #21 ECU reframe: head fully out (face px 48,372 -> 13),
lock+key pushed +113 px to the right edge, left 60% dead
grass. R21 order (tester): R20-D1 (ECU subject-margin
guard) -> effects completion (secondary visibility,
debris variety, wider speed-line window, impact shake /
dust) -> F1 + front-lean EXERCISE shots in the invented
test script -> hanging-pot keep_visible flag -> elder
stoop -> teal oval (#12 night sky) -> #22-type face-size
floor -> carried polish -> awaiting Mai (BGM, listening,
fingers). Voice pinning/caching DONE.

### ROUND 21 (2026-11-16; tester order: R20-D1, effects completion, F1 + front-lean exercise shots)

R20-D1 -- ECU dressing skip. Diagnosis (r21_d1_probe.py, counterfactual
with _dressing_rects patched off): in Loop 02 #21 the dressing loop
pushed An +0.3 m chasing roadside dressing (bare_tree_2, treeline_2_crown0,
road_fence_2) that sits OUTSIDE the 3.4x insert crop; the lock is
world-static, so the hands decoupled from the lock, the telemetry insert
anchor shifted +76 px, the crop followed, and the head exited the frame
(face px 48,372 -> 13). Fix (r21_d1_edit.py): module helper
_deferred_insert_shot(shot, shot_events) -- True for object_insert, and
for extreme_close_up with a prop-action event (primitive in
_PROP_ACTION_PRIMITIVES + prop_id); the dressing loop skips deferred-insert
shots (insert shots frame prop+hands, not the room; follows the OTS-skip
precedent, no new report key); _ecu_prop_action rewritten through the
helper (semantically identical at every use site). Post-fix probe: render
equals the no-dressing counterfactual EXACTLY (crop focus [1119.34,
436.95], lock anchors [1117.57, 493.73]); delivered f14 face px 44,639,
brass centroid cx 1463.6, right margin 238 px (R20: 82 px); still VIEWED
(head at top, arm to the key in the padlock -- the R19 framing). Narrow:
Loop 01 #4 object_insert was byte-identical R19->R20 (loop made no moves
there); #17/#19 are not insert shots. Tests:
test_ecu_dressing_skip_round21 (6 OK); dependent sweep 144 OK.

Effects completion. (a) SECONDARY BURST -> EMBERS (environment_v2.py,
r21_effects_env_edit.py). Tester R20: the secondary drew identical
streaks in identical colours on the primary's tail (denser, not
wider/lower). Now the secondary has its OWN lifetime (24 frames vs the
primary's 12) and renders as round cooling dots via _draw_ember
(amber-hot -> deep ember, bright core while young, radius from the
burst's own speed spread via _ember_radii) -- a persistence window
(burst ages 13-29) where it is the only burst left. Primary stream
untouched (same salt/positions/age_frac). The one R20 test pinning the
12-frame secondary lifetime was updated to the new contract with a
comment. Canvas proof (ambient off): burst age 20 -> round dots
(37/46 px, aspect <= 1.33); age 30 -> nothing. Embers VIEWED on the
Loop 01 #3 render (f24: round pale dots above the anvil, distinct
from streaks). (b) DEBRIS VARIETY (same edit). The R20 per-fragment
steps (1 px, 0.1) were swamped by the uniform landed glow. New pure
_debris_style(di, strike_index): radius boost {0,2,4} (r 4/6/8 px) and
cool scale {0.5,0.75,1.0,1.25}, shifted per strike; the landed floor
glow scales with the fragment radius. Measured debris-only age 20:
areas 13..172 (ratio 13x); glow bbox 25x11 -> 57x27 (boost 0 -> 4).
(c) SPEED LINES (product_renderer overlay, r21_effects_render_edit.py).
Probe finding: the lines ALREADY fire on f16-f18 (hammer speeds
54-83 px/frame in-window; the tester R20 "1 frame" reading was the
fixed burst corridor vs the travelling hammer -- f16/f17 lines sit
above the corridor). Fix is presence, not gating: trails 0.7x -> 1.2x
speed span, strokes 2/3/2 -> 3/4/3. Hammer-centred counts: f16 595,
f17 498, f18 931 (pre: 247/356/593); f14/f19/f30 = 0. (d) GLOW PULSE +
DUST PUFF (same edit): the moment loop now drives one most-recent
strike -- glow (8f, 3 concentric warm ellipses) + dust (10f, 5 dots
fanning out/down, expanding/fading) + ring (3f) + star (2f), ring/star
drawing byte-identical in behaviour. First version was too faint
(R20 smoke lesson); presence bump applied (alphas 45/75/110, dust
alpha 150, radius 5+1.6/frame). Measured below-contact tan-lift:
f21 2142 px vs baseline ~533 (f06/f28/f48); glow halo VIEWED at f21.
NO camera shake: D2 fixed-camera rule + wall-MAD holds forbid it;
documented. Tests: test_effects_round21 (12 OK incl. 2 render tests
on Loop 01 #3); R20 effects + burst + debris 50 OK combined.

Exercise shots. (1) FRONT-VIEW LEAN: Loop 02 SC01_SH02 gained "* An
quay người lại." (ATLAS-invented script; authorized). First wording
("quay lại nhìn phía sau") falsely resolved target CHAR_CHU_SAU
("sau" in "phía sau" matched "Chú Sáu" -- mention bug class, noted);
reworded to target None, so _event_fn flips facing (new_facing is
the negation of the current facing). Compiles to TURN SC01_SH02_ACT03 (1.8-2.2 s, prim turn_to,
no target); unsupported stays 6, same IDs. Probe (r21_turn_probe.py,
spies on draw_character_v4 + resolve_view): turn_u 0.02 -> 0.98 over
f44-f52, lean peaks -0.100 at f48 (u=0.5), facing flips 1 -> -1;
EXACTLY ONE delivered frame (f48) resolves to front view (u=0.346 /
0.654 land just outside the (0.35, 0.65) front window) -- thin but
real, the first delivered exercise of the R19-3 remap. Head-disc
track: cx travels smoothly through f48 (steps within 1.5x the window
median, no slide spike), cy dips +10 px at f48. f48 VIEWED: An
front-on, both eyes, cap front, head centred over hips. Held facing
does not leak (SH02 is the last shot of SC01; D8 holds within a
scene). Tests: test_turn_exercise_round21 (3 OK; one test bug found
and fixed: the disc picker compared size against cx and picked the
sun -- the probe's (size, cx, cy) form governs). (2) F1: ARCHITECTURAL
FINDING -- legacy give_to prop tracking is UNREACHABLE on delivered
pixels in standard-flow renders: the R18 gate builds the legacy
give_fn only when HAND_OVER covers the span (where the sequence
overrides it) or the package has zero compiled events, and the prop
machine (which always exists when a HAND_OVER event exists -- pids
come from shot props AND event prop_ids) shadows the prop dict with
its TRANSFERRED lerp. No script change can exercise it on pixels.
Instead verified BY INSTRUMENTATION on a real render of timeline
shot #18 (SC05_SH01, the HAND_OVER window 58.94-60.44 -- NOTE: the
tester probed #15 for F1 in R20, but the transfer lives in #18):
give_to spy inside hand_over records prop + both drawn hands per
call -- 35 in-window calls, prop 12.3 px off the hand segment
constantly (exactly the designed below-hand offset), along-segment
progress 0.00 -> 1.00 monotonic. Test: test_give_prop_round21 (1 OK).
The tester should probe #18 (not #15) for the transfer's PIXELS at
R21 (machine TRANSFERRED lerp). F1's fix stands (correct, guarded);
its pixel path does not exist by architecture.

Deferred to R22 (tester order items 4-8): hanging-pot keep_visible
flag; elder resting stoop; teal oval (#12 night sky); #22-type
face-size floor; carried polish (flue/kettle, stockier read, squash
beyond strike, ECU lock size, weather, shackle-beat richness).

### ROUND 21 CLOSEOUT (2026-11-16 ~10:08)

Suite effectively GREEN at 3323 (1 honest skip: the coverage-audit
V2 baseline test -- its evidence, frames/motion_report.json inside
the stripped frames/ dir of job req_c4f037b79499, was removed by
the R20 quota cleanup; the baseline totals must not be re-pinned
to the stripped state; the audit logic stays covered by the 9
synthetic-job tests in the same module). The skip edit landed
AFTER the 09:06 GitHub push -- unpushed; the next push order
carries it. Renders (server restarted on R21 code, PID 20942,
09:33:52): Loop 01 req_92bfac980854 + Loop 02 req_7fb12d9d28be,
both CREATIVE_REVIEW_REQUIRED, 1920x1080 24fps, 1426f/2118f,
timelines IDENTICAL to R20 (the TURN fit inside SC01_SH02's
existing span; TTS cache 7/7 + 9/9 hits). Drive auto-upload
WORKED fully this time (draft + all 4 artifacts per job, no
manual uploads, no stale-guard incident). Frame-hash footprints
exactly as designed: Loop 01 47 frames, all inside shot #3
(strike + embers + glow/dust); Loop 02 134 frames = shot #0 turn
(78) + shot #16 object_insert skip (27, whole shot) + shot #21
ECU reframe (29 incl. the seam frame f1686, which is #21's first
frame). Tester R21: Camera 81 (+1), Character 84, Animation 87
(+1), Environment 82, Effects 82 (+2), Subtitles 84, Audio 75 --
NO category at 90. VERIFIED: R20-D1 CLOSED (face px 13 -> 48,372
= R19 exactly, brass cx 1670 -> 1506.5, margin 238 px, 27/29
frames byte-identical to R19); #16 NO REGRESSION (byte-identical
to R19, key/hands hold); debris variety; ember distinctness
(round dots, bright cores, viewed f28/f32); glow pulse (tan-lift
2213 vs baseline ~572, viewed halo); speed lines strengthened
(hammer-centred 566/542/909 vs R20 275/384/570, 0 off-window);
turn exercised (f48 genuinely front-on, +9.9 px dip) but THIN
(one frame; synthetic front-view limbs gap now visible); F1
CLOSED (transfer pixels in #18 verified; architectural claim
confirmed from code; disposition: verified by instrumentation).
PARTIAL: ember persistence (dots leave the air window by ~f34,
not the claimed 24-frame window to ~f47 -- R22-1: the dots do
NOT fall, they rise/drift out and cool dark; fix = drag +
slower cooling) and dust tail (~4 strong frames, not 10). All
holds re-verified (squash byte-identical; nod/swing/shield/
birds-eye/night/lamp/key-bag via frame identity; subtitles
byte-identical; voices + mix byte-identical -- the L01
footsteps stem diff is trailing digital silence only). NO new
defects. R20 record corrections (tester probe errors, no
retroactive score change): R20 speed lines fired on 3 frames,
not 1; R20 F1 probed the wrong shot (#15) -- the #18 transfer
was already correct in R20. R22 order: ember persistence ->
hanging-pot keep_visible -> elder stoop -> teal oval -> #22
face-size floor -> longer front hold + front-view arms -> dust
tail -> carried polish -> awaiting Mai (BGM, listening,
fingers). Cleanup (Mai's 09:36 order, during R21): freed ~10G
(jobs audio/storyboard strip 7.2G + old probe/proof frames 2.3G
+ pip cache 0.3G); home 32G -> 27G; baselines/JSONs/MP4s/
voices/TTS cache kept; product_proof MP4s still pending her
deletion decision.

### COMBAT SYSTEM (2026-11-16; Mai order 11:47 -- detailed action +
fight scenes as a GENERAL system, because her stories about other
characters include fights; Zeus SC09 is the only battle scene in her
scripts and the engine had no combat system at all)

Four wired systems, all general, no per-script code. (A) COMPILER
(action_compiler.py): ACTION_TYPES += PUNCH, KICK, SLASH, THRUST,
THROW, BLOCK, DODGE, CHARGE, FIRE, HIT_REACT; PRIMITIVE_MAP entries
(punch 0.9s, kick/slash/thrust 1.0s, throw_prop 1.1s, block 1.0s,
dodge 0.7s, charge 1.2s, fire_ranged 1.0s, hit_react 0.6s);
_CLASSIFICATION_RULES combat block placed EARLY (after EMIT, before
SIGN) so "giơ khiên đỡ" wins BLOCK over SHIELD. Word-boundary
_has_phrase matching. Vietnamese traps, all test-verified: bare
"đá" NEVER kicks (also the noun "stone" -- Loop 01 is full of "viên
đá"); bare "đâm" never thrusts; bare "lao" never charges (also the
noun "spear"); "đánh rơi" stays RELEASE; "chém gió" vetoed via
_SLASH_EXCLUSIONS ("ngồi chém gió" -> SIT_DOWN); "giơ khiên chắn"
stays SHIELD; bare "vung tay" stays UNCLEAR by design (Zeus SC09's
line remains unsupported -- the FIRE line carries that shot); bare
"né" DOES match (word-boundary) so "Các Titan tránh né." -> DODGE.
English inflections listed per file convention. BLOCK events get
hand="both". _TARGET_ELIGIBLE += PUNCH, KICK, SLASH, THRUST, THROW,
FIRE (the gate that first left punch target_id=None). (B)
PRIMITIVES (animation/primitives.py, section before compile_actions
+ elif branches inside it; source preserved at
acceptance_loop/combat_section.py): punch, kick, slash, thrust,
throw_prop, block, dodge, charge, fire_ranged, hit_react. Shared
_combat_track (piecewise-smoothstep, continuity by construction),
_combat_capture (fixed targets from start pose, inherited
lean/look), _combat_face (turn_u over anticipation, facing flips at
the midpoint -- the turn_to mechanism). COMBAT_CONTACT_U = {punch
0.45, kick 0.50, slash 0.50, thrust 0.50, throw_prop 0.55,
fire_ranged 0.50} is the single source of truth (compiler pairing,
renderer overlay, prop machine). GAIT_CHARGE = GAIT_RUN + lean
0.50/arm_amp 0.70 (same stride 0.28); dodge = _locomote wrapper +
duck overlay; kick plants the support foot via foot_target; thrust
lunges _s(45) with the REAR foot planted (rear from captured foot
positions, not a fixed side); block = both hands to a FACE-height
guard + crouch _s(45) + lean back, HOLDS (distinct from shield's
chest guard); hit_react = in-place flinch (feet planted, head_look
-0.25 snap, torso recoil sign-corrected, squash 0.08 at u=0.15,
root_x excursion _s(30) returning by u=1). Limbs clamp honestly at
98% reach. (C) HIT-REACT PAIRING (compile_actions post-pass after
the conflict check, before return): for each contact strike with a
character target_id, emit HIT_REACT on the target at [contact,
min(contact+0.6, next MOTION start)); skip if a motion event covers
the contact instant or the window < 0.2s; face-only events excluded
from covering/clipping. Provenance PLANNER_INFERRED_ACTION /
INFERRED, paired_strike_id, mechanism "hit_react_pair". THROW/FIRE
do NOT pair (projectile flight is phase 2). (D) RENDERER
(product_renderer.py): _event_fn branches (punch/slash/throw/fire
aim at _target head point; kick/thrust at the target CHEST,
head-hip midpoint, fallback head + 0.20H; block; dodge = mover,
threat from _target, fixed 90 px step away, updates ctx pos;
charge = mover, _LOCOMOTION_STEP_PX["charge"] = 380.0; hit_react
from_x = attacker's x). Framing: all 10 combat types in
_ANCHOR_GROUND_VERBS (tier "full"); DODGE/CHARGE in
_LOCOMOTION_VERBS; _swept_x_for_actor: charge exact via step table,
dodge widens BOTH bounds +-90 (documented phase-1 approximation).
Impact overlay: _impact_moments built next to _strike_moments
(hammer moments keep the EXACT old behavior -- pixel-identical for
hammer-only shots; combat moments anchor on the target chest, None
when unresolvable, never fire). Speed lines stay hammer-only.
_contact_points gets NO combat branch (no "character" target_kind
in the audit -- do not invent kinds). PROP MACHINE (prop_system.py):
SLASH/THRUST/FIRE in the IN_USE tuple (weapon stays gripped); THROW
branch: ATTACHED -> RELEASED at COMBAT_CONTACT_U["throw_prop"] with
rest_kind "surface" -> WORLD_STATIC; RELEASED travel is the existing
straight hand->rest path (no ballistic arc in phase 1).

SEMANTIC LAYER (found by the dependent sweep, fixed the same day):
resolve_semantic_action returned None for every combat sentence --
_disambiguate_semantic (allowlist), SEMANTIC_ACTION_TYPES
(semantic_contracts.py, __post_init__ rejects unknown types) and
SEMANTIC_TO_COMPILER_VERB (totality asserted by test) all lacked
the combat types, and the scene graph then rejected the records.
All three extended (identity mappings, confidence 1.0);
_SEMANTIC_BODY_PARTS gains combat entries (KICK "foot", BLOCK
"arms", DODGE/CHARGE/HIT_REACT "torso"); _resolve_semantic_target
carries compiler target_id for strike types; strikes get
spatial "contact", BLOCK gets intent "protect". Sweep re-pins,
all mechanism-verified: Zeus events 77->80, semantic actions
53->56, VOCABULARY_GAP 55->53, ROUTED 28->27, unsupported entries
91->88, preflight warnings 29->26 (the 3 SC09 lines: THROW/DODGE/
FIRE). Family-4 paraphrase "Hùng khom người né viên đá bay tới."
moved out of CROUCH (it resolves DODGE now; covered in the combat
tests). KNOWN LIMITATION (not a combat defect): the SC09 DODGE
actor resolves to CHAR_HECATONCHEIRES via the shot-subject fallback
because the Zeus script declares no display name for CHAR_TITANS
(the adapter falls back to the literal id "CHAR_TITANS", which
"Các Titan tránh né." never mentions). Pinned in
test_zeus_sc09_combat_events so an actor-resolution fix trips it
visibly. The dodge mechanic is correct; the assignment belongs to
the mention/actor-resolution system.

FRAME-FIRST FIXES (each found by VIEWING probe renders, not by
tests): (1) COMBAT STAGING. V1 probe: the fist stopped ~400 px
short (default staging slots too far apart). Fixed 0.9-unit offset
OVERLAPPED the heads. Final: camera-aware gap computed after
shot_cam binds (the anvil position runs BEFORE shot_cam exists):
gap = 0.9 x arm reach + target head radius + 30 px, in staging px
at the target's depth via char_metrics + _drawn_height_factor,
converted by px-per-unit. Attackers anchored in all four staging
sets + face the target (anvil geometry); report key
combat_staging. Instrumented: hip gap 365.7 px, fist 99 px from
the head centre vs 133 px radius (sinks into the face disc), head
clearance ~21 px at full punch lean -- the heads kiss at contact
by the reach/clearance geometry (lean closes the head gap ~84 px
while extending the fist); accepted as the close-quarters read,
documented, not tuned away. Ranged strikes stage nothing. (2)
LIVE-CHEST OVERLAY. The beat anchored on the STANDING chest, so it
floated at the chin of a crouching target. Moments now carry the
target NAME (4-tuples); the overlay resolves the live chest from
joints_now each frame, stored point as fallback. (3) _TARGET PROP
GATE. The Zeus FIRE event carries prop_id prop_lightning, and
_target()'s prop branch returned the bolt's rest at Zeus's own
hand -- the arm never extended (verified on the shot-66 frame).
Combat primitives skip the prop branch; the contact/target/other/
facing chain still applies. throw_prop's hand track is
shoulder-relative (windup/release/follow), so its regression test
asserts the FACING turn, not the hand.

FRAME EVIDENCE (all viewed): 2-character probe
(acceptance_loop/combat_probe.studio.md, Hùng/Nam): punch contact
(fist in the face, beat on the live chest), block guard, kick
contact (foot on the torso, star at contact), dodge sidestep,
hit-react flinch (squeezed eyes, rock-back). Zeus SC09 via the
delivered-shot recipe (job req_b2287c8ab641 timeline): THROW
(shot 71: rock gripped at the chest at f29, arm extended + rock
away at f38), DODGE (shot 71), FIRE (shot 66, NOT 72 -- the FIRE
event belongs to directive SC09_SH05, timeline index 66: bolt
raised above the shoulder, arm extended, glow, after the _target
fix). Stills: acceptance_loop/combat_probe_stills/ (sh01/sh02
v1+v3, zeus_*). Tests: test_combat_round22.py, 37 OK (16 VN + 9 EN
+ 7 traps classification, contact table, 10 primitive
trajectories, pairing incl. suppression cases, prop machine,
dispatch + framing, semantic records, aim gate, staging render).
Dependent sweep (15 modules, 298 tests): 4 failures, all
mechanism-verified re-pins above; 4-module re-run 109 OK. Full
suite: combat_suite1.log -- 3368 tests, 4 failures, ALL
dispositioned (step-table +charge re-pin; scene-graph Zeus
77->80 + 53->56 re-pin; semantic count 38->48 re-pin; isolation
audit HONEST SKIP -- the 2026-11-16 cleanup deleted job
req_1dd4aed1b2e1's stems, the 52-check pin is preserved and the
test re-activates if the stems regenerate). 4-module re-run 106
tests OK (skipped=1). Suite effectively GREEN; zero code
changes for the dispositions.

PHASE-1 LIMITS (honest, in the primitives header): no travelling
knockback step; no grapple/clinch; thrown props travel straight
hand->rest (no ballistic arc, landing = declared rest); THROW/FIRE
don't auto-pair hit-reacts; dodge swept-replay approximation
(+-90 px both bounds); area-target strikes (Zeus) get no impact
beat and no hit-react (no invented contact); no combat SFX yet
(the audio event engine has no punch/kick/impact specs -- the
overlay is visual-only in phase 1).

### ROUND 22 (2026-11-16; tester order: ember persistence,
hanging-pot keep_visible, elder stoop, teal oval, #22 face-size
floor, front hold + front-view arms, dust tail, carried polish)

Mai's direction (10:27 + 13:04): scene and character are the two
most important parts; scene/action/character code at maximum
detail. The combat workstream (her 11:47 order) was inserted
before items 2-8 and is documented above; Mai's push 4d08869
was merged mid-round (parser + schema/test integration fixes;
the 4 new camera movements degrade to STATIC and per-character
head ratios are ignored by the renderer -- flagged follow-ups,
not R22 items).

R22-1 EMBER PERSISTENCE. Root cause, three layers: (i) secondary
dots rise monotonically (gravity too weak vs vy); (ii) they
drift out of the burst neighbourhood and cool dark; (iii) THE
GATE: the renderer gated burst_age_frames to 0 <= age < 12
(_SPARK_BURST_LIFETIME), so the secondary's 24-frame life NEVER
rendered in the pipeline path -- it existed only in direct
canvas tests. Fixes: gate extended to DELAY + LIFETIME = 30
frames (product_renderer, + secondary imports); drag in
burst_positions, secondary branch only (_EMBER_DRAG_TAU = 8.0,
effective time TAU*(1-exp(-t/TAU)) -- displacement saturates,
primary stream byte-untouched); quadratic cooling in _draw_ember
+ bright core while age_frac < 0.6. Verification: ON-vs-OFF tau
renders in the same helper (f06 control diff 0; f32/f36/f38/f42/
f46 diffs 1194/1577/1593/1503/1326 px, were exactly 0 pre-fix);
f38 viewed: round amber dots with bright cores hovering above
the anvil. Tests: test_effects_round22 (8 OK); the stale burst
pin re-pinned honestly (ages 0..11 -> 0..29, renamed).

R22-2 HANGING-POT KEEP_VISIBLE. Mechanism: hanging pots are
built with attachment parent room_wall, so _dressing_rects'
_is_trim excluded them and the dressing loop had no knowledge
of them (probe: 0 pots in the 13 rects for #17/#19). Fix: the
builder tags pots extra={"keep_visible": True}; _dressing_rects
bypasses the trim skip for keep_visible elements. Post-fix: all
3 pots in the rects (13 -> 16) for both shots; dressing_moves
UNCHANGED (the lamp); #17 still byte-identical to pre-fix
(protection armed, zero pixel change in the helper staging).
Tests: test_keep_visible_round22 + test_dressing_round20 (14 OK).

R22-3 ELDER STOOP (rig bias, NOT a pose overlay). The prep
note's overlay design was REJECTED by probe evidence
(r22_stoop_probe.py): primitives write torso_lean/head_look
inconsistently -- idle/walk/kneel write both absolutely,
nod/look_at write head_look only, turn_to writes lean only,
sit_down/carry_bag write NEITHER, wave/shield/hammer BLEND from
the incoming pose. An additive overlay runs away during
nod/sit/carry windows; a base-tracking overlay double-counts
during blend windows. The stoop is therefore a property of the
RIG: Stickman gains lean_bias/look_bias params, joints() applies
lean = pose lean + bias, head_look = pose look + bias, head
angle = lean + head_look. Zero state, zero primitive
interaction, present in every window exactly once; staging and
head clearance read the same stooped joints the draw uses.
Derivation: _posture(body_type_text) mirrors _stature -- BODY_TYPE
markers only ("bent back", "stooped", "hunched", "còng", "gù",
"khom lưng", ...); age alone NEVER stoops. POSTURES =
("upright", "stooped"); the adapter passes "posture" in the cast
dict; map_character sets biases 0.16 / -0.16 when stooped (0.16
= _POSTURE_LEAN stooped 0.28 - upright 0.12; the look bias
compensates exactly so the face keeps its orientation while the
torso stoops). Registry instances keep locked behaviour (the
stoop code sits after the registry return). End-to-end: Bà Tư
stooped, An/Bé Tí/Chú Sáu upright. Tests: test_stoop_round22
(9 OK: marker battery + negatives, adapter passthrough, rig
bias == pose-offset joints equality, map_character biases,
primitive-invariance battery across nod/sit_down/wave/idle/
shield -- shoulder forward at every sample, head angle delta
exactly 0.0). One stale pin re-pinned honestly: the render_traits
exact-key-set test gains "posture" (same contract history as
stature). Frame verification: #17 still viewed (Bà Tư's torso
leans forward, head forward of hips, face readable; An/Bé Tí
unchanged); #18 handover viewed (stoop holds during the receive
window, key transfer reads naturally).

R22-4 TEAL OVAL = MEDITERRANEAN ROOF DOME. The oval is the
"dome" element (kind "dome", centre (3.6, 3.8, -11.2), colour
(52, 98, 168)), drawn by _draw_dome_blob as a FULL ellipse whose
lower half hung below the roofline against the sky. Fix: new
_draw_roof_dome clips at a base chord (base_frac 0.68 = roofline
from builder geometry): pieslice + the REQUIRED centre-to-chord
triangle (the pieslice alone pinches to the centre point --
proven by a failing unit test), arc outline + chord line +
highlight cap. Dispatch: kind "dome" -> _draw_roof_dome;
"coal"/"boulder" -> _draw_dome_blob unchanged. Builder tags the
island dome extra={"base_frac": 0.68}; default 0.0 = upper half.
The island builder is the ONLY kind="dome" creation in the tree.
Tests: test_roof_dome_round22 (4 OK) + test_environment_v2 (24
OK). Frame verification: #12 night + day stills viewed -- the
dome's flat base sits on the roofline in both.

R22-5 #22 FACE-SIZE FLOOR. The reaction branch framed ALL names
as subjects with no max scale, so a wide group pulled the crop
back until the lead face was 231 px (delivered R21). Mechanism:
after the fit, if the lead face at the fitted scale is below
_REACTION_FACE_FLOOR_PX (320.0, starting value -- the tester
calibrates it against reference reaction frames), refit with
the lead alone as the subject and the rest as safe_frame others
(fully in or fully out), and keep the refit only when it
enlarges the lead face. Recorded in the report as
"reaction_face_floor" {lead, face_px_before, applied,
face_px_after}. Helper measurement: #22 face 161.8 -> 258.9 px
(scale 1.0 -> 1.6; 2.6 rejected because the lead's walk-path
box does not fit, and safe_frame's fallback leaves one partial
other -- the viewed still is head-safe: Bé Tí large and whole,
Bà Tư's head whole at the edge, An fully out). Loop 01 #13
(273.6 px, refit cannot enlarge -- guard keeps the first fit)
and #14 (369.4 px, floor met) exercise the no-op paths.
Tests: test_reaction_face_floor_round22 (5 OK, incl. the
floor-disabled counterfactual).

R22-6 FRONT HOLD + FRONT-VIEW ARMS. Two findings: (1) the hold
already existed -- shot character_view flows through
resolve_view as the default view, so a front-facing shot holds
front for every frame; only the PARSER key was missing. Added
CHARACTER_VIEW to SHOT_KEYS (recorded verbatim in fields; no
schema change -- verbatimFields holds it); the adapter carries
it into shot_directives via _shot_character_view (fields-read
precedent); the renderer normalizes invalid/absent values to
the profile default; the template example shot (a character
looking at the camera) now declares CHARACTER_VIEW: front.
(2) The arms gap was real: the front-view limb block used FIXED
offsets and ignored the rig's J entirely. The projection maps
each arm's sagittal hand motion onto the frontal plane: the
hand keeps its rig HEIGHT (a raised hand rises) and its forward
extension becomes lateral SPREAD (0.11H + 0.5*ext, ext clamped
[0, 0.28H]); the elbow is the shoulder-hand midpoint with a
slight outward bow. Legs stay synthetic. J untouched; other
views keep the exact previous drawing. Tests:
test_frontview_round22 (5 OK: parser + adapter chain; wave
raises the hand in front view; reach spreads it; idle hands
stay near the body -- all pixel-measured on contrasting
canvases). Frame verification: front-hold probe (1 shot,
CHARACTER_VIEW front, WAVE 0.0-1.2s, 72 frames) -- f12 viewed
(right arm raised beside the head, waving, front-on) and f60
viewed (front hold persists past the wave, end pose held).
KNOWN PRE-EXISTING GAP, unchanged: held props track the rig
joints (J), not the drawn frontal hands, so a prop in a
front-view hand may float -- the drawn hand now tracks rig
height, which narrows but does not close it.

R22-7 DUST TAIL. The impact search gate (0 <= age < 10) capped
the dust life a second time on top of its own fade. The gate
now runs to _DUST_LIFETIME = 18 frames; glow (<8), ring (<3)
and star (<2) self-gate, so only the dust gains frames. Fade
turned tail-heavy (150 * max(0, 1-age/18)^1.5) with slower
expansion (dist 16+5*age, r 5+1.2*age). Verification: ON-vs-OFF
gate counterfactual on the Loop 01 forge shot (one strike, one
contact at frame 18): the 18-gate and 10-gate renders differ
ONLY at frames 19-35 (ages 1-17), zero elsewhere -- the tail
lives to age 17 and ends by 18, exactly the designed lifetime.
Tests: test_dust_tail_round22 (1 test, 36s: truncated 1.6s shot
rendered under both gates, diff windows asserted).

R22-8 CARRIED POLISH (PARTIAL). Stockier read: the sturdy width
scale 1.15 -> 1.25 (BODY_WIDTH_SCALE ladder slim 0.9 / standard
1.0 / sturdy 1.25 / massive 1.30 preserved; uniform thickness
rule kept -- torso, limbs, feet scale together). The #14 still
shows a slightly wider torso and thicker limbs for Chú Sáu, but
the difference is SUBTLE at delivered scale -- he still reads
mainly via hat + beard. Honest status: a step, not the
transformation; a bulk treatment (broader shoulders relative
to the head) is an R23 design task. The v3 width pin was
re-pinned with the mechanism note. CARRIED TO R23 (not
investigated): flue/kettle readability, squash beyond the
strike, ECU lock size, weather systems, shackle-beat richness,
across-strike variety.

### ROUND 22 CLOSEOUT (2026-11-16; renders running)

SUITE: r22_suite2.log -- 3399 tests in 2409s, FAILED
(failures=3, skipped=2). All 3 failures mechanism-verified,
test-only dispositions, zero code changes; module re-runs OK
(2 + 6 tests). (1) test_no_ink_below_ground_line: the sturdy
1.25 width puts 10 ink px at ground+8 -- verified as the soles'
bottom chord (ink x-range matches the drawn feet, +13 clean at
both widths); the probe now starts below the sole (13/18/23).
(2) test_dome_blob_has_highlight: the lower-right sample point
is below the chord, i.e. background by the R22-4 roof-dome
design; the base reference now samples inside the clipped dome
(x+0.5rx, y-0.1ry). (3) test_eye_centroids_vary_on_pixels: the
R22-5 refit pushed Ông Ba and Bé Nam fully out of Loop 01 #9's
crop (lead Linh 306.8 -> 498.6 px at scale 2.6) while telemetry
stayed crop-independent; the pixel assertion now scopes to
characters whose heads are inside the delivered crop, with the
speaker required in-frame. The 2 skips are the known honest
ones (coverage audit, isolation audit). Suite effectively GREEN.

SERVER: restarted on the R22 tree (PID 19849, 14:47, after the
last code edit 13:32); nothing was listening on :8788 before
(the restarts had cleared the R21 server). A pkill for the old
server self-matched again -- the bracket-pattern command line
also contained a grep whose argument matched the regex (the
dot matches "/"). Lesson restated: the pkill call must contain
ONLY the bracket pattern, nothing else.

RENDERS: Loop 01 req_51209f418a59 + Loop 02 req_d9fba13153f5,
both CREATIVE_REVIEW_REQUIRED, 1920x1080 24fps, 1426f/2118f.
Timelines IDENTICAL to R21 (15/27 shots); subtitles
byte-identical to R21. Drive auto-upload worked fully (draft +
QA + manifest + contact sheet + spec for both jobs). Frame-hash
footprint vs R21, FULLY ACCOUNTED: Loop 01 1033 differ -- #3
(sturdy + ember + dust), #5-#13 (Ông Ba sturdy; #11/#12
reaction refits), #14 frame 1341 ONLY (the single scene frame
before the 71-frame black hold; sturdy on Ông Ba's body);
#0/#1/#2 identical. Loop 02 1069 differ -- #0 exactly 1 frame
(the mid-turn front frame, R22-6 arms), #11/#14 (Chú Sáu
sturdy), #12 (dome), #13/#22/#23/#25 (reaction refits),
#17-#20 (stoop), #21 all 29 (Bà Tư staged in the ECU; her stoop
shifts the insert anchor -- tester must confirm no R20-D1
return), #24 (stoop/sturdy); #1-#10 (except #0's 1 frame),
#15/#16 inserts, #26 identical. The end-card structure was
verified, not assumed: f1342+ are a near-black hold (mean 4.8),
f1341 is the scene frame.

TESTER: R22 brief spawned (strict absolute-resemblance rubric);
scores + verdicts pending.

TESTER R22 (2026-11-16 ~15:25; scorecards loop01_r22_scorecard.md
+ loop02_r22_coverage.md; probes r22_probes/): Camera 81,
Character 85, Animation 87, Environment 83, Effects 84,
Subtitles 84, Audio 75 -- NO category at 90. Verdicts: ember
VERIFIED (dots through ~f47, gone by f49; viewed f46); pots
VERIFIED-hold (armed, no pixel change); stoop VERIFIED (head
+23-31px forward of planted feet, holds through the handover,
face readable); dome VERIFIED (bottom ratio 0.158 -> 0.747);
face floor PARTIAL (#22 lead 135 -> 216px, whole heads, but
320px NOT reached; #20 no gain); front arms VERIFIED-THIN
(1 frame f48) / hold NOT VERIFIED (no delivered front shot);
dust PARTIAL (gate to f36, strong phase only ~5-6 frames);
stocky PARTIAL (+2px torso column, imperceptible). NEW DEFECT
R22-D1 (MODERATE): Loop 02 #25 -- the face-floor refit leaves
Bé Tí's head half-cut at the right edge on all 72 frames
(d 224 -> 116px), Bà Tư out; R21 had 4 whole heads. Root cause:
the refit keep-guard checks only lead enlargement, not the
other heads' fully-in-or-fully-out status. ECU #21: no R20-D1
return (tighter, face 62,299px). Loop 01 reaction head geometry
byte-identical -- the helper-probe solo framing does NOT occur
on delivered frames. Audio: one footfall sample shifted in
#20 (stoop geometry), placements identical -- not a sync break.
R23 ORDER (tester): 1. R22-D1 refit rule-2 guard; 2. face-floor
calibration; 3. CHARACTER_VIEW front shot in the test script;
4. stocky bulk treatment; 5. dust strong phase; 6. carried
polish; 7. awaiting Mai (BGM, listening, fingers).

## ROUND 23 (2026-11-16; tester R22 order; UNPUSHED)

1. R22-D1 GUARD (DONE): the reaction refit keep-guard now
requires every other (walk-path-widened) head box to be fully
in or fully out of the refit crop, via module helper
`_box_in_or_out` (bare containment, 2px "in" inset) beside
`_deferred_insert_shot`. Deliberately NOT
`camera_planner._other_status`: its 2%/5%/2% composition
margins flag #22's fully-visible Ba Tu as partial (box 19px
inside the crop but 15px short of the 5% headroom margin), so
the v1 guard wrongly rejected BOTH #25 and #22. Spy on
`anchor_focus_for_shot`: #25 refit rect [551,0,1289,415],
straddling box cx=1314 hw=144 extends 169px past the right
edge (genuine cut); #22 Ba Tu fully inside, fails margins
only. Post-fix: #25 refit REJECTED (record `rejected:
partial_other_heads`, scale 1.0, all heads whole), #22 refit
KEPT (161.8 -> 258.9px helper, scale 1.6). Tests
`test_facefloor_guard_round23.py` 6 OK (helper edge cases +
both renders). NOTE: in helper staging the clipped name
records as 'Ba Tu' (helper staging != delivered staging);
the guard DECISION is what matters -- tester re-verifies on
delivered frames at closeout.

2. FACE-FLOOR CALIBRATION (DONE, honest restatement): a
finer refit ladder was tried and REVERTED on probe evidence.
At 2.2x the crop (491px tall) cuts the POSED head of a small
character -- the drawn head sits ~280px below the
staging-box head centre (child template + stature + pose
travel) while the staging box still "fits". At 2.0x the head
stays whole but lands inside the subtitle band (focus on
the staging head, drawn head ~280px lower). The standard
ladder (1.6x for #22, 216px delivered, both heads whole, no
subtitle overlap) is the best safe outcome until
`_standing_box` models DRAWN geometry (recorded future work;
the 280px staging/drawn discrepancy is measured, not
guessed). The 320px floor stays a TRIGGER, not a guarantee;
the ladder parameter added to safe_frame/anchor_focus was
fully reverted (no dead code). Revert verified: 11 floor +
guard tests OK; #22 scale 1.6, #25 rejected.

3. FRONT-VIEW SHOT (DONE, script): Loop 02 gains SC06_SH03
(appended last, no renumbering): MEDIUM_SHOT +
CHARACTER_VIEW: front, Chu Sau facing camera waving/laughing
while An's first-person VO closes ("...kho bau lon nhat la
ca nha ngoi an cung nhau."). QA counts updated (13 shots,
10 spoken, 6 narration). Directive verified: camera
MEDIUM_SHOT, view front. Delivered-frame proof at closeout;
the shot also evidences item 4 front-on.

4. STOCKY BULK (DONE): bulk is a silhouette property. The
torso polygon (a filled shape, not a line) gets its own
multiplier for sturdy (1.5x) / massive (1.7x) builds in
`draw_character_v4`; limb line thickness stays on the
uniform width_scale rule. Measured at staging scale: Chu
Sau sturdy torso 128px vs An slim 60px (+68px, 2.1x) in
both profile and front view -- vs the R22 +2px delta.
Probe still viewed: broad clean trapezoid, arms emerge
naturally. Test `test_stocky_bulk_round23.py` 2 OK.

5. DUST STRONG PHASE (DONE): the fade curve now holds FULL
alpha (165) for ages 0-10, then fades to zero at the
lifetime end; dots start at 7px (was 5px). Probe (ON vs
OFF, R22 fixture): mean deviation >= 40 for ages 1-15 (15
strong frames), fading at 16-17, gone by f37. R22 dust test
re-pinned twice on mechanism evidence: the tail-only window
starts at f29 (f28 age 9.76 is inside the old gate and the
flat strong phase makes both renders identical there) and
the identical window starts at f37 (the fade reaches f36 at
alpha 2, a whisper the old curve rounded to zero). New test
`test_dust_strong_round23.py` 1 OK; R22 dust test OK.

6. CARRIED POLISH (PARTIAL): across-strike burst variety
MECHANISM DONE, delivered proof DEFERRED -- the dust fan
rotates 24 degrees per impact-moment index (deterministic;
index 0 -> rotation 0, a provable no-op for single-strike
shots). The Loop 01 second strike ("Linh go bua lan nua")
was REVERTED: `_delivered_shot` re-parses the live script
and re-compiles against the frozen timeline, so the extra
strike rescheduled every strike-timing pin -- 10 suite
failures across dust/effects/sparks/turn fixtures (contact
ring 0, burst frames 10, turn count 2). A 2-strike script
needs a fixture re-base first; do not re-add without it.
The frontview adapter test was updated on mechanism
evidence (SC06_SH03 legitimately declares front).
DEFERRED to R24 (each needs its own investigation; no
unscoped change before closeout): flue/kettle readability,
squash beyond the strike, ECU lock size, weather systems,
shackle-beat richness.

R23 CLOSEOUT (2026-11-16, jobs req_b0b608a0a2d3 Loop 01 /
req_0d211163cdd4 Loop 02; both CREATIVE_REVIEW_REQUIRED,
1920x1080 24fps, Drive auto-upload full draft/QA/manifest;
server restarted 16:58 PID 20516 on R23 code; suite
effectively GREEN 3408 tests, 13 failures all
mechanism-resolved, affected files re-verified):

FRAME-HASH LESSON: framemd5 comparison is TOO SENSITIVE
across rounds -- H.264 re-encode noise (max summed dev 9,
mean 3.1, uniform over the frame) flags visually identical
frames as "differ" (Loop 02 #0: 110/122 raw, 0/122 with a
>30-dev / >200px threshold). Closeout verification now
uses a THRESHOLDED streaming comparison (sliding-window
deque; the first attempt buffered all frames and OOMed).
Thresholded result: Loop 01 content diffs ONLY #3 (dust)
+ #5-#13 (Ong Ba bulk); Loop 02 ONLY #11/#13/#14 (Chu Sau
bulk) + #21 (ECU extension) + #22-#25 (see below) + #26
(new shot). All other shots content-identical.

R23-D1 (MODERATE, new defect): Loop 02 #21 ECU key insert
grew 1.2s -> 3.4s. Mechanism: `_merge_short_shots`
(product_renderer.py) merged a 2.2s synthesized
action-lead fragment (SH03's stand/wave, no
directive_shot_id, visible set matching the ECU's) into
its predecessor, the ECU. The ECU's own events/visible
are unchanged -- same content, 2.2s longer hold -- but
the record is polluted (actor None -> 'Chu Sau',
action_text + SH03 lines, pacing_merge [2.2]) and the
crop loosened (face 63K -> 33K px at matched phase).
Tester: motion ends ~f29, f30-f81 near-frozen (dead
hold). Scene-level cue pollution ('stand'/'wave' added
to every SC06 shot's cues) shows only as sub-frame
phase offsets in #22-#24 (no stray behaviour; tester
verified). The reveal flag moved #25 -> #26 by policy
(twist = last spoken line, now SH03's); is_reveal_shot
drives NO render behaviour (only merge propagation +
metadata), so zero render impact. FIX DEFERRED to R24:
scoping the merge/fragment provenance is a broad
behaviour change; do not touch without a full-suite +
re-render plan.

R23-D2 (MODERATE, new defect): Loop 02 #26 (SC06_SH03,
the new front-view shot) stages An/Ba Tu/Be Ti but NOT
its subject Chu Sau -- SC06 `visible_characters` lacks
him, so his IDLE/WAVE events exist but are never staged
and the subtitle names an absent character. The front
HOLD is verified (141 frames, all staged characters
front-facing) but the front-view WAVE has no delivered
evidence. R24 fix (general rule): staging must derive
from the shot's event actors -- every character with
action events in a shot must be staged in it.

R23-D3 (FLAG): footstep foley placements in the #21 ECU
(0 -> 6) and static #26 hold (10). Needs a listen check;
tester cannot listen. Not defected.

TESTER R23 (strict absolute rubric; files
round2/tester/loop01_r23_scorecard.md,
loop02_r23_coverage.md, probes r23_probes/):
Camera 82 (+1), Character 86 (+1), Animation 87 (flat),
Environment 83, Effects 85 (+1), Subtitles 84, Audio 75.
NO category at 90. Item verdicts: (1) R22-D1 guard
VERIFIED -- #25 3 whole heads, 0 edge touches, all 73
frames, Be Ti max x1 1788 (131px clear); (2) face floor
PARTIAL -- #22 lead 218px (R22: 216px), 320 NOT reached,
heads whole, subtitle clear; (3) front-view shot
PARTIAL -- hold VERIFIED, wave/subject FAILED (R23-D2);
(4) bulk VERIFIED -- Chu Sau torso 117px vs An 59px
(R22: 78px), #13 133px vs 89px; (5) dust strong phase
VERIFIED -- 12 strong frames f19-f30 (tan-count >2000)
vs R22 ~5-6; (6) R23-D1 CONFIRMED -- 2.2s frozen tail +
loosened crop, no stray behaviour #22-#24; (7) burst
variety NOT VERIFIABLE (mechanism only); (8) regression
sweep CLEAN except D1/D2/D3 (Loop 01 head geometry
byte-identical; subtitles hold; mix bit-identical 0-70s;
9/9 prior voice lines cached).

R24 ORDER (tester + ATLAS): (1) R23-D2 staging-from-events
general rule, verify 4 discs + wave in #26; (2) R23-D1
cap inserts at action duration + restore R22 ECU
tightness, no >0.5s frozen tail; (3) R23-D3 suppress
footstep foley in ECUs/static holds (or listen-verify);
(4) face floor: restate honestly or reach 320px
(216/218px two rounds running); (5) verify the
front-view wave once D2 is fixed; (6) carried polish:
flue/kettle, squash beyond strike, ECU lock size (now
regressed), weather, shackle-beat, burst variety (needs
a 2-strike script + fixture re-base), beard integration,
birds-eye subject size; (7) awaiting Mai (do not
re-nag): BGM, listening verdict, fingers. `_standing_box`
drawn-geometry fix remains future work enabling finer
face-floor rungs.


## Round 24 -- R23 DEFECTS + CARRIED POLISH -- IMPLEMENTED 2026-11-16 (closeout pending)

R24 ORDER (tester + ATLAS): (1) R23-D2 staging-from-events; (2) R23-D1
merge cap + ECU tightness; (3) R23-D3 foley gate; (4) face floor:
restate or reach 320px; (5) front-view wave; (6) carried polish.
All code in ai_clip_studio/product_renderer.py and product_flow.py
unless noted. Probe lesson (critical): `_render_shot` reads events
from `package["compiled_actions"]` -- a probe MUST attach the job's
action_events.json or every event window is empty and all characters
idle. Event times are ABSOLUTE; shots carry start_sec from plan_shots'
cumulative clock (reproduced R23 exactly: SC06_SH03 starts 86.97).

### R24-1 R23-D2 staging-from-events -- DONE + frame-verified

Rule: a shot's staged cast = scene cast UNION actors of the shot's
compiled events UNION (action-lead shots only, non-insert types) the
shot's resolved cue performer. New module helper
`_shot_visible_with_actors(base_visible, nodes, id_to_name,
char_names, extra_names=())` -- unions event actors (id lookup,
display-name fallback, unknown skipped) + extra_names, appended in
char_names order; no events/extras -> base unchanged (legacy exact
no-op). `char_id_to_name` built in plan_shots from package
characters. Action-lead branch: `seg_visible` computed AFTER `st`
resolution with extra_names=[actor] only when `st not in
_NO_MERGE_SHOT_TYPES` (inserts/ECUs frame the prop, never the
performer -- the ECU crop is computed from the staged cast); used
for the _dir block and the entry's `visible`. Spoken branch:
`line_visible` (event actors only; speaker-staging DEFERRED -- no
observed failure, speakers are always staged) used for
`_progression_type(..., len(line_visible),...)` and the entry.
Tests: test_staging_from_events_round24.py (15 incl. D1 tests).
Frame proof (r24_probes/d2_probe.py): new Loop 02 plan = 29 shots;
SC06_SH03 (idx 27) stages 4 characters front-facing; Chu Sau WAVES
visibly at f025 (arm raised beside head, fingers spread, front
view) during the WAVE window; SC06_SH01/SH02 do NOT gain him
(shot-scoped).

### R24-2 R23-D1 merge cap + ECU tightness -- DONE + frame-verified

Root cause: the 2.2s "fragment" is a cue-weight fallback lead
segment (duration_source=cue_weight_fallback, NO directive_shot_id,
NO events, cues=['wave'], actor Chu Sau, visible=scene cast) that
merged into the SH01 ECU under the old guard. Fix: new
`_NO_MERGE_SHOT_TYPES = _INSERT_SHOT_TYPES | {"extreme_close_up"}`,
used ONLY in the `_merge_short_shots` guard (both directions).
Deliberately NOT added to _INSERT_SHOT_TYPES itself (the
render-time insert-idle rule must not start idling ECU gestures).
Result: ECU stays 1.20s (R22 duration restored, no pacing_merge,
no 2.2s frozen tail); the fragment renders as its own 2.20s medium
shot staging all 4 (cue performer union) and Chu Sau's cue-wave
executes (hand raised by f099; subtle at f050: 0.7s rise + his
oversize). ECU tightness restored: An's face fills the frame (R22
look) vs R23's loosened crop.

### R24-2b Brim-clip framing fix (exposed by the unmerged fragment)

Defect: the fragment rendered Chu Sau GIANT at the left edge, straw
brim clipped at x=0 (head whole, x 77-342). Two-stage cause: (1)
the staging fit's half-width was head-only; (2) the dressing /
head-clearance push moved him -0.2 world-x AFTER the fit, passing
a head-only margin check. Fix: new module helper
`_half_width_px(gh, char)` (mirror of _top_accessory_frac): head-only
`max(0.34*gh/2+20, 0.15*gh)` widened to straw brim 1.62r / other
hats 1.15r (fractions measured from animation/character_art.py draw
code; hat via _trait_value(char, "hat")). Applied at ALL FOUR
frame-margin sites: staging fit, bystander-clearance neighbour
check, head-clearance push check, dressing-push candidate check.
Neighbour-GAP math deliberately unchanged (brims may overlap in
depth). OTS listener site (_hr) deliberately left alone. Verified:
full brim inside the frame (left tip ~30px at f050/f099 idle sway,
57px at f000). Debug lesson: the fit itself worked (char_metrics:
gx 112->219->311 across 2 compressions, passed at hw_straw=253);
the clip came from the post-fit dressing push; camera-id logging
showed no re-fit triggered.

### R24-3 R23-D3 footstep foley travel gate -- DONE (tests pass; render verification owed at closeout)

Mechanism (fully traced): product_flow.footstep_placements places a
footstep SFX per recorded footfall when a character has >=3 strikes
(Phase G). footfall_times (animation/locomotion.py) counts a strike
per foot-contact run (foot within 4px of ground). Idle sway
lifts/replants feet -> long holds accumulate strikes: R23 Loop 02
#21 ECU placed 6 (bystanders 3 each), #26 hold placed 10; #23-25
also placed 9 each from sway (identical in R22, never flagged).
Discriminator MEASURED on R23 Loop 02 renders: same-foot
consecutive replant delta-x -- sway <=1.3px; real strides >=32.6px
(walks 33-373px). locomotion_direction is None even for real walk
shots -> cannot gate on it. Stance width (~170px L-R span) makes
raw x-span useless; must be SAME-FOOT deltas. Fix in product_flow.py:
FOLEY_FOOTSTEP_MIN_TRAVEL_PX = 15.0 + helper
`_footfalls_travelled(char_falls)` (max same-foot |dx| >= 15; falls
without any x keep legacy behaviour = travel assumed). Gate applied
per character in footstep_placements; per_shot records new
"suppressed_sway" count; existing unresolved logic covers
newly-silenced locomotion shots automatically. Phase G fixtures
updated (constant x=100.0 walks -> travelling x=100+60i; intent
preserved). New tests: test_foley_travel_gate_round24.py (6 tests);
18 tests incl. test_phase_g all OK. Closeout must verify
foley_sync.json: #21->0, #26->0, #23-25->0 placed, walks unchanged.

### R24-4 Face floor -- RESTATED HONESTLY (probe evidence)

R24 measurement (Loop 02 SC06_SH02, child lead Be Ti, 1.6x refit
applied): model 282.3px, drawn ~236px fill (~260px with outline),
head whole, head bottom ~6px above the subtitle band. 320px NOT
reached: the next rung would push the head into the subtitle band
or cut the posed head (R23 findings stand). The floor remains a
TRIGGER; reaching 320 needs the _standing_box drawn-geometry
rework (pose travel + projection), a framing-wide change for its
own round. Calibration comment at _REACTION_FACE_FLOOR_PX updated
with the R24 numbers. Front-view wave (order item 5): VERIFIED in
R24-1 (SC06_SH03 f025).

### R24-D4 FLAG (found in R24, NOT fixed -- for Mai's prioritization)

The SH01 ECU's event is insert_key (actor CHAR_AN, prop
chiec_chia_khoa_dong) and the R21 prop-action deferral DOES fire
(insert_two_pass=True, telemetry_median anchor kind=key, n_draws=29,
crop scale 3.4, focus (1119,437)) -- BUT the full-render crop lands
adjacent to An's face and the drawn key is occluded/not visible in
ANY checked frame (f050/f099: face + fingers at face edge, no
key/lock/chest). The STILL path shows the CORRECT shot (brass key
into padlock on the chest panel, panel-centred, lock ~200px): the
still uses the first_frame_prop anchor (crop [838,280,1403,598])
while the full render uses the telemetry_median anchor + the R17
(R16-D1) bystander-head exclusion, which shifts the rect (-178,+69)
to [660,349,1225,667] clearing Ba Tu + Be Ti. The exclusion's
comment claims the prop anchor stays inside with margin -- the
anchor IS inside the shifted rect, yet the key is not visible:
either the face disc occludes the key at the shifted crop position
(z-order: props before characters) or the pose at the checked
frames differs from the still's. Needs a pass-1/pass-2 occlusion
investigation + an exclusion constraint that keeps the prop subject
visible. Predates R24 (R22/R23 ECU also measured by face px). This
is also the "ECU lock size (regressed)" carried-polish item: R17
judged the ECU lock fill acceptable ON THE STILL; the full-render
path regressed (or was never verified).

### R24-5 Carried polish -- TRIAGED, mostly deferred

- ECU lock size: see R24-D4 above (flagged, not fixed).
- Birds-eye subject size: R17 judged ACCEPTABLE (subject ~17% of
  frame height, correct for an establishing shot; top-down read
  correct). No new defect evidence in R24; no change.
- Flue/kettle readability, squash beyond the strike, shackle-beat
  richness, beard integration: each needs its own investigation;
  no unscoped change before closeout (R23 note stands). DEFERRED.
- Across-strike burst variety: mechanism done in R23 (fan rotates
  24 deg per impact index); delivered proof needs a 2-strike script
  + fixture re-base (the reverted Loop 01 second strike broke 10
  fixtures via _delivered_shot re-parse). DEFERRED.
- Weather systems: large; DEFERRED, report honestly.

R24 CLOSEOUT (2026-11-16, jobs req_81a9776af221 Loop 01 /
req_7a5ef702f385 Loop 02; Loop 02's first job req_fb0b37a31a39 was
interrupted mid-render by a runtime restart -- server died at stage
14/25, no job.json, partial draft.mp4 -- and was re-submitted fresh;
Loop 01 completed before the restart and was NOT re-run). Server
restarted 20:05 PID 1724 on R24 code (start time after all edits).
Suite GREEN 3408 (r23_modules.txt) + 21 new R24 tests OK. Drive
auto-upload OK (Loop 01 1ZmOnLcajTOOim-kXdePF6s12ObLiqP_X, Loop 02
1r8AbaMVp1VVHsceQ5MvXOw0LqpDpn0br). Frame-diff R23->R24 (thresholded
streaming, dev>30, >200px): Loop 01 0/1426 differ -- CORRECT no-op
(all R24 video changes no-op for Loop 01 content; freshness proven
by the R24-only suppressed_sway field in foley_sync.json, 80->35
placed, no over-suppression: shots 12/13 head drift <=33px vs a
real walk's 323px); Loop 02 727/2312 differ, frames 898-2227 (the
Chu Sau + SC06 region, expected). Foley gate verified on both
renders (Loop 02 128->45, ECU/holds 0, walks kept).
TESTER R24 (strict absolute rubric; files loop01_r24_scorecard.md,
loop02_r24_coverage.md): Camera 82, Character 87, Animation 88,
Environment 83, Effects 85, Subtitles 84, Audio 76 -- NO category
at 90. D1/D2/D3 + brim-clip VERIFIED; face floor PARTIAL (234px
delivered, 320 not reached). R24-D4 REFUTED: the brass key + padlock
+ chest ARE visible in ALL 29 delivered pipeline ECU frames
(ATLAS confirmed by eye on f0014) -- the probe-render "face only"
finding was a probe-path artifact; PROBE LESSON: probe framing
findings need pipeline confirmation before being flagged. NEW:
R24-D1 (moderate-low) -- #23 face-floor refit now solos Be Ti (1
disc, all 117f; Ba Tu fully out, was a two-shot); refit spends the
partner for +16px (218->234), head clears subtitle band by ~6px.
R24-D2 (low) -- wave has no recovery: arm holds raised ~3.6s past
the window. R25 ORDER (tester): (1) R24-D1 refit must preserve the
partner / 320px needs the _standing_box rework or honest
restatement; (2) R24-D2 wave recovery; (3) carried polish unchanged;
(4) awaiting Mai (BGM, listening, fingers).

## Round 25 -- R24-D1 + R24-D2 -- IMPLEMENTED 2026-11-16 (closeout pending)

R25 ORDER (tester R24): (1) R24-D1 refit must preserve the partner;
(2) R24-D2 wave recovery; (3) carried polish unchanged (deferred,
see R24-5 triage).

### R25-1 R24-D1 partner-preserving refit guard -- DONE + frame-verified

R24's face-floor refit for Loop 02 #23 (SC06_SH02) satisfied the R23
fully-in-or-fully-out gate by pushing both An and Ba Tu fully OUT,
turning the two-shot into a Be Ti solo for +16px delivered
(218->234px, still short of 320). Fix: new helper `_box_fully_in`
(bare 2px-inset containment, same "in" branch as _box_in_or_out);
the refit is now kept only when every other head fully inside the
FIRST fit's crop stays fully inside the refit crop, else rejected
with "dropped_visible_partner" and the first fit stands. Heads
already out/straddling in the first fit impose no constraint, so
the good two-shot refit (R19 job shot 22) still applies (R22/R23
guard tests pass unmodified). Frame proof (r25_probes/d1_shot23):
wide first fit, all 3 characters readable, chest + padlock visible,
subtitle clears all heads; record rejected/dropped=[An, Ba Tu].
Tests: test_facefloor_partner_round25.py (5 tests).

### R25-2 R24-D2 wave release (v10) -- DONE + frame-verified

Root cause: `_sequence_fns` freezes a window's fn at its end pose
after the window ("gaps hold the previous window's end pose"), and
the v9 wave settles at the RAISED position -- so the arm held raised
~3.6 s past the window in SC06_SH03. The cross-shot POSE_HELD
mechanism was NOT involved (_HELD_POSE_PRIMITIVES = {sit_down}
only). Fix: the wave primitive now RELEASES -- for t > duration the
hand lowers back to the captured start over _WAVE_RELEASE_S = 0.7 s
(same as the rise, so the v6 elbow budget holds in reverse), the
sway damps out, and lean / look / elbow return to the captured
incoming values (elbow capture added alongside the v9 lean/look
capture + re-capture guards). The fn carries `_release_after` and
`_sequence_fns` advances marked fns into the release tail in the
gap and tail cases (min(t-start, duration+release)); unmarked fns
behave byte-identically (min() reduces to the old freeze). The
compiled WAVE duration stays 1.2 s (event times are cursor-
sequential; extending it would shift all later events in the
scene). In-window motion (t <= duration) is unchanged: v5/v6/v8
motion pins pass unmodified. Frame proof
(r25_probes/wave_shot27): f036 arm raised mid-wave (fingers
spread), f135 both arms down at rest. Tests:
test_wave_recovery_round25.py (7 tests: release, pose restore,
elbow budget, sequencer gap/tail, unmarked-freeze control).

## R25 closeout (2026-11-16)

Suite GREEN: 3441 tests OK (skipped=2), 235 modules (r25_modules.txt),
2490s. Server restarted fresh on R25 code (PID 24806, 21:24:05; edits
20:39). Renders: Loop 01 req_9022781f3e99 (Drive
1CBOYAJ5skyZoDNCHSE8PeQ6Yfa5yGxKD, 25/25 stages), Loop 02
req_e6108a8a5c70 (Drive 1tqABzUVz8xyuU2nN5oZ_wN1fjZrqiG_0, 23/25, 2
known non-gating audits). Frame-diff R24->R25 (thresholded streaming
diff): Loop 01 0/1426 differ (correct no-op); Loop 02 245/2312,
frames 1553-2227, exactly #19 (41) + #23 (117) + #27 (87) per the
tester diffmap — the two wave releases + the refit rejection, nothing
else. Audio sample-identical; subtitles byte-identical.

Tester R25 (strict absolute rubric): Camera 82, Character 87,
Animation 89 (+1), Environment 83, Effects 85, Subtitles 84, Audio
76. NO category at 90. R24-D1 VERIFIED FIXED: #23 shows 3 discs on
all 117 frames (An ~150px, Ba Tu ~134px, Be Ti 148px median),
315px subtitle clearance — but Be Ti's face is now 148px, further
than ever from the 320px floor; the shot reads as a group wide, not
a reaction close-up (floor still needs the _standing_box rework).
R24-D2 VERIFIED FIXED in #27 and #19 (generalizes: Ba Tu's key
lowers too). NEW DEFECT R25-D1 (low): An's raised-hand fingertips
clip the left frame edge on 84/117 frames of #23 — staging-fit
margins cover heads/hats but not gesture extremities.
