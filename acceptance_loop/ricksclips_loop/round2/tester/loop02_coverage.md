# Loop Test 02 — Coverage Assessment (independent tester, read-only)

**Job:** `req_b1f6b9669724` · **Draft:** `~/workspace/agent/jobs/req_b1f6b9669724/draft.mp4`
(43,934,314 bytes, 1920×1080, 24fps, 88.46s, 2123 flat frames, TECHNICAL_PASS /
CREATIVE_REVIEW_REQUIRED) · **Drive draft:** `188rmInebVfSPEk9ePWwhYPlsP4xBVYF6`
**Script:** `agent/examples/loop_test_02_brass_key.studio.md` — ATLAS-invented,
STUDIO SCRIPT V1, first-person, Vietnamese, 16:9. 6 scenes / 12 directive shots /
27 timeline shots / 9 spoken lines / 4 characters / 6 locations.
**Rubric:** same STRICT ABSOLUTE resemblance-to-reference ruler as the R14
scorecard. This document is COVERAGE, not a second scorecard: no separate 0–100
scores are issued here — the R14 scorecard remains the measurement of record.
Verdicts below are READ / DOES-NOT-READ on delivered frames, with frame evidence.

## Identity check

- Script hash: file, job `script.txt`, manifest, QA report and `action_events.json`
  ALL agree on sha256 `88adfcc7f7c5287ecf69c11acd3b8f3ef21d2cecd2eb62dcc5cbff624074f133`.
  NOTE: the task brief cited `8cf64d73…` — that hash matches nothing in the job;
  the brief value was wrong, the job is self-consistent. No defect.
- Planner v1, no Gemini enrichment. 29 compiled action events, 7 unsupported,
  `compile_error: None`. `mp4_verification.json`: failures `[]`.
- Voices: 4 (An / Chú Sáu / Bà Tư / Bé Tí), Meta Shortwave VM stand-ins, NOT
  VieNeu — same stand-in status as Loop 01. Pronunciation UNVERIFIED (tester
  cannot listen). Audio stems present: narration, dialogue, ambience, foley,
  footsteps, mix.
- Subtitles: 9 cues, max phrase 30 chars — same short-phrase discipline as Loop 01.

## Shot map (27 timeline shots)

| # | Type | Directive | Location / TOD | Dur |
|---|------|-----------|----------------|-----|
| 0 | tracking | SC01_SH02 | shophouse street, morning | 5.10 |
| 1–2 | establishing, medium | SC01_SH01 | shophouse street, morning | 3.62, 3.98 |
| 3 | medium | SC02_SH02 | forest clearing, afternoon | 5.20 |
| 4–5 | medium, close_up | SC02_SH01 | forest, afternoon (LOW_ANGLE) | 3.46, 3.80 |
| 6 | establishing | SC03_SH02 | old town, dusk (BIRDS_EYE) | 0.80 |
| 7–10 | medium, establishing, tracking, medium | SC03_SH01 (+synth) | old town, dusk (HIGH_ANGLE) | 3.20–2.64 |
| 11–14 | medium, close_up, reaction, medium | SC04_SH01/02 (+synth) | seaside, night | 4.00–5.39 |
| 15–17 | object_insert ×2, medium | (synth) | kitchen, dusk | 1.70, 1.13, 2.27 |
| 18–19 | shot_reverse_shot ×2 | SC05_SH01/02 | kitchen, dusk | 3.95, 3.52 |
| 20 | reaction | SC05_SH02 | kitchen, dusk | 3.86 |
| 21 | extreme_close_up | SC06_SH01 | farmyard, morning | 1.40 |
| 22–25 | reaction, reaction, medium, reaction | SC06_SH02 (+synth) | farmyard, morning | 4.86–2.70 |
| 26 | establishing | end card, day | 3.00 | |

Camera accounting (executed): low_angle camera y=0.5 (below eye 2.0); birds_eye
y=7.8, z=3.5 (~62°); high_angle establishing positions give ~15° (cap applied);
SRS pair at x −3.1 vs +2.7 (opposite sides); tracking executed STATIC (documented
static-by-design); ECU executed eye_level, scale via crop. All movement STATIC.

## 1. Framing diversity — 3 read, 1 partial, 2 do not read

| Angle | Shot | Verdict | Evidence |
|---|---|---|---|
| low_angle | #4, #5 (SC02_SH01) | **READS** | #4 f41: camera below eye level, An looms, canopy overhead, sun in frame, horizon low. #5 f45: closer crop, same upward read. |
| birds_eye 62° | #6 (SC03_SH02) | **DOES NOT READ — L02-D1** | Ground plane fills the frame from above (cobbles, foreshortened lamp post) but An stands as an UPRIGHT FRONTAL BILLBOARD — full face, vertical body — pasted on the top-down plane. Environment says top-down; character says frontal. The mismatch is stark at full-frame distance. |
| shot_reverse_shot ×2 | #18, #19 (SC05) | **READS** | #18 f47: An large at left facing right toward Bà Tư; #19 f42: camera from the opposite side, Bà Tư large at left, eyeline reversed, background flipped, An behind camera. Opposite sides + complementary framing + consistent screen direction. Handover beat reads in #18 (arm extended toward Bà Tư). |
| extreme_close_up | #21 (SC06_SH01) | **SCALE READS, CONTENT WRONG — L02-D2** | Framing IS extreme close-up (head fills frame) — but of An's FACE, not the scripted key-into-lock beat. No key, no lock, no coop visible. The climactic "key opens the coop" beat has no visual. Both key/lock actions are unsupported (see §6). |
| high_angle establishing | #1, #8 | **READS** | #1 f43: gentle downward look down the paved street, An small at centre. #8 f31: downward look over the cobbled old-town street, An small at right. The 15° cap keeps both gentle, not dramatic — reads as establishing, not as a steep angle. |
| tracking | #0 (SC01_SH02) | **DOES NOT READ as tracking** | STATIC by design (documented). An walks in place; background does not travel; no parallax. Reads as a static medium of a walk cycle. Not filed as a defect (known design decision) — but the TRACKING directive label over-promises what the frame delivers. |

## 2. Outdoor dusk coverage (R13-D2) — sun: COVERED; lit windows: STILL ABSENT

- **Large dusk sun — YES.** #7 f38: sun disc 211px wide (visible portion, half-set
  behind the ground plane), fill 0.84, with halo, low at left, orange
  (255,240,205→orange). #8 f31: sun behind the rooftops, "setting behind the
  roofs" reads literally. #7 at a glance reads SUNSET: purple-pink gradient sky
  (sky box median (85,83,135), R/B 0.63) + orange sun + warm facades. This is the
  closest any delivered frame has come to the reference pink-orange-purple dusk.
- **TOD on the new archetype — behaves.** Facade boxes: dusk #7 (91,70,45)
  R/B 2.02 vs morning #1 (158,140,108) R/B 1.46 — dusk is warmer AND darker
  (lum 91 vs 158). Dusk dims and warms, consistent with R14-1.
- **Skyline/facade windows LIT? — NO.** Dusk #7 window panes sample dark blue-grey
  (66,72,88), R/B 0.75 — unlit. Exactly ONE warm pane exists in the frame
  (248,173,102), R/B 2.43, tiny, in a far building. Night #12 windows are dark
  blue (42,69,116), R/B 0.36, with one dim warm pane. The overwhelming read at
  dusk and night is DARK windows. **R13-D2 remains OPEN on the lit-window half:**
  Loop 02 exercised the outdoor-dusk sun; the warm-lit-window state is still
  essentially absent.
- Dusk shadows: #7 shows a soft directional patch at An's feet extending right —
  soft, dossier-consistent, modest. No long dusk shadows anywhere (see §6: the
  long-shadow directive was ENVIRONMENT-routed and did not render).

## 3. Night (SC04) — READS, with two artifacts

- **Moon disc — YES.** #12 f40: 184×184px pale disc, halo, open sky, top-right.
  #14/#11: moon present with halo. No disc indoors (kitchen shots clean). ✓
- **Sea band — YES.** Thin teal band at the horizon behind the huts in #11/#12/#14.
  Reads as water; thin, no wave detail, no moon reflection.
- **Character readability — YES.** Pale faces pop against the dark navy sky;
  bodies read (blue jacket / white shirt). No readability failure.
- **L02-D5 (moderate): night clouds read as dark floating saucers.** A dark oval
  with a pale spot floats in every night shot (#11/#12/#14, top-centre/right) and
  reads as a UFO/balloon, not a cloud. In #12 f10 it sits directly adjacent to
  An's red cap, reading as a strange object attached to her head. Flat disc-clouds
  with shaded bases do not survive the night palette.
- **L02-D6 (mild): moon placed directly behind characters' heads.** #11: moon halo
  behind An's cap; #14: moon directly behind Chú Sáu's head (reads as a halo and
  hides his hat — see L02-D9). Sun/moon placement ignores character positions
  (R14-D1 class: placement margin covers the frame edge, not the subject).
- Lit windows at night: same as dusk — dark, 1–2 tiny warm panes (see §2).

## 4. Archetype identity — 4 distinct, 1 partial, 1 weak

- **Shophouse street (morning) — DISTINCT.** Tall narrow facades, coloured awnings
  (red/blue/yellow/green), doors, stone-tile paving, lamp posts, planters. #0/#1.
- **Forest clearing (afternoon) — PARTIAL.** Trees, canopy, clearing floor and sun
  read as forest — but the background reuses the VILLAGE SKYLINE: houses with
  chimneys stand behind the trees in #3/#4/#5. The clearing reads as "village
  edge," weakening the forest identity. (Folded into L02-D12.)
- **Old town (dusk) — DISTINCT.** Tall shophouses, cobblestone street, purple dusk,
  setting sun. Clearly a different place from the morning street (taller, denser,
  cobbled, dusk). #6–#10.
- **Seaside (night) — DISTINCT.** Low huts, blue doors, sea band, moon, boardwalk
  ground. Clearly a different place. #11–#14.
- **Kitchen (dusk) — WEAK — L02-D12.** Warm interior, wooden floor, rug, furniture,
  pink-paned window — but NOTHING says kitchen: no stove, pots, table setting or
  utensils. Reads as the same generic interior vocabulary as Loop 01's house.
  No location substitution (it is an interior, correctly), but the kitchen
  identity is undressed.
- **Farmyard (morning) — DISTINCT.** Dirt yard, fence, field rows, coop structure
  in the background, mountains. #21–#25.
- No wrong-archetype reads (no interior rendered as exterior or vice versa).

## 5. New characters — 4 distinct people, trait gaps, NO trait leak

| Character | Distinct? | Traits present | Traits absent / weak |
|---|---|---|---|
| An, 19F | YES | Red cap ✓, blue jacket ✓, bob hair (minimal black tuft) ◐ | **L02-D3:** mail bag NEVER worn — no cross-body bag on her torso in any frame; the mail prop renders as a floating envelope (L02-D7). |
| Bà Tư, 72F | YES | Grey bun ✓, purple áo bà ba ✓, brown shawl band ✓, warm smile arcs ✓ | **L02-D13:** "small, bent back" absent — same height and upright posture as An (character_design: 783px, scale 1.0, same as An). Age reads only via bun + costume. |
| Bé Tí, 8M | YES | Child scale 0.75 / 587px ✓, yellow shirt ✓, energetic poses ✓ | None observed. Reads as a child in every shared frame (#17/#18/#22). |
| Chú Sáu, 45M | YES | Beard band ✓ (dark band across lower face), white shirt ✓ | **L02-D9:** straw hat ABSENT — no wide brim visible in #11/#14 (moon behind his head in #14 hides the head-top entirely). "Stocky, broad shoulders" not visibly distinct — same slim stick limbs as An. |

- **No trait leak observed:** cap only on An, bun only on Bà Tư, beard only on
  Chú Sáu, child scale only on Bé Tí, in every shared frame checked (#17/#18/
  #19/#22, #11/#14). Identity separation holds on the new cast.
- Head ratio 0.34 on all four (character_design.json). No ratio violation.
- **L02-D4 (mild): the key reads as a facial smudge when held near the face.**
  #4 f41: the raised key sits at An's right brow as a small dark squiggle.
  #19 f42: the received key reads as a dark mark on Bà Tư's cheek. Away from the
  face (#3 f38, #22) the key reads as a key.

## 6. Unsupported actions — 7 of 36 (29 compiled + 7 unsupported)

| ID | Directive text | Category | Visible consequence |
|---|---|---|---|
| SC02_SH01_ACT03 | Ánh nắng xuyên qua tán lá (sunlight through leaves) | UNCLEAR | No light-shaft/volumetric effect in #4/#5. Sun disc present; "through leaves" does not render. |
| SC03_SH01_ACT02 | An thử mở từng cánh cửa (tries each door) | UNCLEAR | **Visible action gap.** #8/#9/#10: An walks/stands mid-street; no door interaction while the subtitle says "Tôi thử nó trên mọi cánh cửa." |
| SC03_SH01_ACT03 | Mặt trời lặn sau mái nhà (sun sets behind roofs) | UNCLEAR | Partially covered by the R14-2 sun disc sitting behind rooftops in #8 — the beat reads via placement, not via action. |
| SC03_SH02_ACT02 | Bóng của An đổ dài trên đá lát (long shadow) | ENVIRONMENT | **Not rendered.** #6 shows only a soft patch at An's feet; no long shadow across the stones. (Dusk light should throw long shadows generally — none anywhere.) |
| SC04_SH01_ACT02 | Ánh trăng hắt lên chiếc chìa khóa (moonlight on key) | UNCLEAR | No moonlight glint on the key in #11–#14. Moon disc present; key-light interaction absent. |
| SC06_SH01_ACT01 | Chìa khóa tra vào ổ khóa chuồng gà (key into coop lock) | UNCLEAR | **Visible action gap — L02-D2.** #21 shows An's face; the key/lock beat has no visual. |
| SC06_SH01_ACT02 | Ổ khóa bật mở (lock pops open) | UNCLEAR | Same — no lock, no pop, no visual. |

Compiled actions that DO read: KNEEL_PICK (#1 f43, kneel + reach reads clearly),
CARRY/HOLD (partially — prop floats, L02-D7), RAISE_HAND (#4, arm up; key tiny),
HAND_OVER + RECEIVE_PROP (#18, arm extended; key tiny), WAVE (#19/#20, Bà Tư),
RUN (Bé Tí #20, An #3 — read via pose), CROUCH (compiled 13.9–14.7s, #3 f38 —
**cannot be judged: subject occluded, L02-D11**), NOD, POINT, SHRUG, LOOK_AT,
WALK (all read at pose level).

**L02-D8 (moderate): SIT_DOWN does not read.** SC04_SH01_ACT01 compiles as
SIT_DOWN (41.43–42.23s, #12 frames 0–19). At #12 f10 (mid-sit) a leg bend is
visible, but head height is unchanged vs f40 and the closeup crops the body; in
the wider night shots (#11, #14) An stands throughout. The subtitle says "ngồi
bên bờ biển" (sitting by the sea) while she reads as standing. The sit beat does
not land on delivered frames.

**L02-D7 (moderate): floating detached props.** The envelope/mail prop hovers
mid-air at waist/head height, detached, in #0 f61 and #1 f43 (floating envelope
beside An's face during the kneel). The key floats unheld in the #15 insert, lies
on the ground beside An's foot while "held" in #11 f48, and appears as a tiny
floating icon at the frame edge in #17 f27. Props sit at world anchors instead
of in hands / on bodies.

**L02-D10 (mild): the brass key renders dark navy, never brass/gold** — in hand,
on the ground, and in the #15 insert (large dark silhouette). The "đồng" (brass)
material never reads.

## 7. R14 fix groups on this script — behaviour vs Loop 01

| Fix group | Loop 02 behaviour |
|---|---|
| R14-1 Selective TOD | BEHAVES. Dusk facades warmer + darker than morning (R/B 2.02 vs 1.46, lum 91 vs 158); night dims; kitchen interior dusk warm; purple dusk sky. No regression; no new TOD artifact. |
| R14-2 Sun/moon disc | BEHAVES, with placement limits. Discs on ALL outdoor archetypes (street, forest, old town, farmyard, night moon); none indoors. Large dusk sun reads. Limits: disc behind characters' heads (L02-D6); #8 sun half-occluded by roofs (reads as setting — acceptable). |
| R14-3 Shadows | BEHAVES. Soft directional patches at feet on street, dusk, night, farmyard — soft, dossier-consistent, modest, same character as Loop 01 R14. No long shadows (see §6). One odd artifact: a dark DIAMOND-shaped shadow patch on the clearing floor in #3 f38 — reads as a floating diamond, not a cast shadow. (Mild; folded here, no separate ID.) |
| R14-4 Richness | BEHAVES. Peaked ridge visible (#5, #22); clouds with shaded bases (day: fine; night: saucers, L02-D5); FG branches both corners (#1, #8); field rows (#22); bumpy foliage (#4/#5). Forest FG trunk occludes subject in #3 (L02-D11) — richness layer vs staging conflict. |
| R14-5 Flame flicker | NOT EXERCISED. No fire/flame elements in this script (no forge/cave/torch). No verdict possible from Loop 02. |
| R14-6 Arc shear | NOT MEASURED here (coverage scope). Closed-eye arcs appear and read (#5 happy arcs, #17 Bà Tư smile arcs). No arc-strip measurement was run on Loop 02. |

## New defects (L02-D1…)

| ID | Severity | Defect | Evidence |
|---|---|---|---|
| L02-D1 | major | Birds-eye: character is an upright billboard on a top-down plane; angle does not read | #6 f9 |
| L02-D2 | major | ECU shows An's face, not the key-in-lock beat; climax beat has no visual | #21 f16; SC06_SH01_ACT01/02 unsupported |
| L02-D3 | moderate | An's mail bag never worn; no cross-body bag on torso in any frame | #0/#1/#4/#18 |
| L02-D4 | mild | Key reads as facial smudge when held near the face | #4 f41, #19 f42 |
| L02-D5 | moderate | Night clouds read as dark floating saucers/UFOs; one collides with An's cap | #11/#12/#14 |
| L02-D6 | mild | Sun/moon placed directly behind characters' heads | #11 f48, #14 f64, #12 f10 |
| L02-D7 | moderate | Floating detached props (envelope hovers; key floats / lies on ground while "held") | #0 f61, #1 f43, #11 f48, #15 f20, #17 f27 |
| L02-D8 | moderate | SIT_DOWN does not read; "sitting by the sea" reads as standing | #12 f10/f40, #11, #14 |
| L02-D9 | mild | Chú Sáu's straw hat absent; sturdy build not visibly distinct | #11 f48, #14 f64 |
| L02-D10 | mild | Brass key renders dark navy, never brass/gold | #3/#11/#15 |
| L02-D11 | moderate | FG trunk occludes the subject; crouch beat hidden behind the tree | #3 f38 |
| L02-D12 | mild | Kitchen undressed (generic interior); forest background reuses village skyline | #17/#18; #3/#4/#5 |
| L02-D13 | mild | Bà Tư "small, bent back" absent — same height/posture as An | #17/#18/#22 |
| L02-D14 | script hygiene | SC03_SH02 duplicated verbatim in the script file (SHOT/CAMERA/ACTION twice); planner produced one 0.8s shot — no render harm | script lines ~752–778 |

**R13-D2 status:** PARTIALLY COVERED — outdoor-dusk sun exercised and reads (#7);
warm-lit-window state STILL ABSENT (windows dark at dusk/night). Remains open.

## Coverage verdict

Loop 02 proves the engine generalises across 6 locations, 4 new characters and 6
directive angles on one pipeline run — with no location substitution, no trait
leak, and the R14 fix groups behaving on new archetypes. The framing-diversity
goal is PARTLY met: low angle and shot-reverse-shot read; high-angle establishing
reads (gentle); birds-eye and the ECU content and tracking do NOT read as
directed. The two major gaps (L02-D1 birds-eye billboard, L02-D2 ECU content)
are staging/framing-system gaps, not per-script issues: the character renderer
has no top-down view, and the ECU planner frames the subject instead of the
scripted prop action. The unsupported-action count (7) includes 3 visible
character-action gaps (door-trying, key-into-lock ×2) that the story's climax
depends on. Dusk is the strongest new evidence: #7 is the first delivered frame
that reads sunset at a glance — while its windows stay dark, keeping R13-D2 open.

**Strongest frames:** #7 f38 (dusk sun + purple sky), #18/#19 (SRS pair),
#22 f58 (three distinct characters in the farmyard), #12 f40 (moon + sea band).
**Weakest frames:** #6 f9 (billboard), #21 f16 (wrong ECU subject),
#3 f38 (subject behind tree), #12 f10 (saucer-cloud at cap).
