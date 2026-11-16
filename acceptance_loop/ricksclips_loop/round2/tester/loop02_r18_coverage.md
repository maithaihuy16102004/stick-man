# Loop 02 — R18 Coverage (independent tester)

**Job:** R18 `req_c9c37b84b269` (2118 flat frames, TECHNICAL_PASS)
vs R17 control `req_7107b941a959`. **Drive draft (R18):**
`1WeVPVut4hmzgkd00HQzaP7zuZQpURm2d`.
**Method:** delivered frames only, compared by SHOT + in-shot time
(never global frame number). Scripts, subtitles, voice stems,
events/unsupported IDs are identical both rounds (`identity.json`).
Verdicts: VERIFIED / PARTIAL / OPEN / JUDGED, each with frame
evidence + measurements. R17 defect state is in
`loop02_r17_coverage.md`.

## 1. R18 fix verifications

### R17-D1 key–hand attachment (#15) — VERIFIED (was OPEN, mild-moderate)

Shot #15, all 41 frames (`d1_key.json`, `d1_key_followup.json`):
the brass key's distance to An's figure (nearest blue-top pixel)
collapses from median **1495.3px** in R17 (41/41 frames > 200px,
key frozen at the panel edge ~(1666, 205), travel 11×15px) to
median **36.3px** in R18 (0/41 frames > 200px, key at ~(872–912,
539–563), travel 41×24px tracking the hand sway). Viewed f0/f20/f40:
the key rests in An's hand beside the worn bag in every frame; the
phantom reach is gone. (Method note: the first distance metric —
nearest ink pixel — was confounded: the wood panel's own ink
outlines sit ~19px from the floating key in R17. Key-to-figure
distance discriminates; the follow-up JSON records it.)

Shot #0 side check — VERIFIED, no regression: the gate also blocks
the phantom legacy bend_pick at the head of #0. R17 f0 shows An
hunched in a forward stoop, arm reaching down toward the key; R18
f0 shows an upright walk from the first frame (65K differing px at
f0–f7, decaying to walk-bob noise; head-cy/extent tracks equivalent
within 4px over the full 122 frames — `shot0_gate.json`). Viewed
f0/f60/f90 both rounds: bag at hip, key in hand, no bend remains.

Residual (polish, not a defect): the key sits across An's fingers
rather than gripped. The R18-F1 follow-up (give_to prop tracking
the giver's hand until transfer) is carried, unchanged.

### R17-D2 child-scale retirement / D13 — VERIFIED at the CORRECTED expectation (was wrongly reported in R17)

The R17 closeout claimed the delivered frames were correct at 559
while only the design record said 419. That was false: R17's
design record AND delivered frames were both 419 (the adapter's
implicit child 0.75 double-counted with the template ratio). R18
retires the implicit default, and the delivered frames now match
the corrected expectation:

- Design record (`identity.json`, `child_height.json`): Bé Tí
  419 (scale 0.75) → **559** (scale 1.0); An 755, Bà Tư 618,
  Chú Sáu 783 unchanged; head ratio 0.34 all characters. Loop 01:
  Bé Nam 419 → 559, Linh 755, Ông Ba 727 unchanged.
- Delivered Loop 02 #17 f27: Bé Tí disc 136→**182** (+34%),
  extent 538→**678** (+26%); An/Bà Tư pixel-identical (182/872,
  180/768). Delivered #22 f58: Bé Tí disc 108→**228**; An 231→368,
  Bà Tư 173→276 (tighter framing this round — ratios govern:
  Bé Tí/An 0.47→0.62, design 0.74 at equal depth). Delivered
  Loop 01 #1 f38: Bé Nam disc 74→100, extent 515→596; #7 f34:
  disc 136→181, extent 561→710; adults identical.
- Viewed: Bé Tí's head now reaches Bà Tư's shoulder in #17/#18;
  three distinct heights read in #20/#22/#23/#24; Bé Nam reads as
  a child in Loop 01 #1/#7.

Caveat (stated plainly): #22 f58 in R18 shows a FOURTH face-colour
disc (cx 1632, diam 232) — the sun disc matches the face mask
(|255−247|+|244−243|+|214−232| = 27 < 40). The three character
discs are the ones reported above. D13 is CLOSED at the corrected
expectation. The R18-D1 crowding below is the height fix's side
effect, filed separately.

### D12 kitchen — VERIFIED (was PARTIAL; forest half already closed in R17)

Shot #17 f27 (`kitchen.json`, viewed + zoomed crops):

- **Stove in frame:** brick-colour cluster in the stove zone
  (x400–820, y440–620) grows from a 2px speckle (21 brick px) in
  R17 to a coherent 114px cluster (802 brick px) in R18. Viewed:
  the brick stove box + dark firebox read beside An at ~(520–700,
  505–575), with the slatted front and the cabinet in the corner.
  The stove was out of frame / occluded in R17.
- **Hanging pots read as pots:** light pixels (rim + highlight)
  inside the pot bbox grow 0→448. Viewed + zoomed
  (`kitchen_pot_R18.png`): the pot shows a handle arc above the
  body, a rim arc across the upper belly, and a highlight — it
  reads unmistakably as a hanging pot, not the flat dark disc of
  R17. The second pot reads the same way in #19 f55.
- **Lamp beside the table:** viewed — the lamp shade + pole now
  stand beside the table at x~860 (R17: behind An at x~550).
  (The shade-colour probe found no match in either round — the
  drawn shade is darker than the (255,220,140) target; the lamp
  verdict rests on the viewed frames, stated as such.)
- #18 f40 (SRS handover) and #20 f30 (kitchen wide) read correctly
  with table + stools + rug; the stove is out of those framings by
  camera direction, not by defect. #22 f58 (outdoor) is unaffected.

Residuals (minor, not defects): the flue pipe is not discernible
in #17's framing (thin dark line against the brown wall — the pipe
probe is confounded by a vertical wall edge present in both
rounds, longest run 380px at x687 in both); the kettle is subtle
at shot distance. D12 is CLOSED; pipe/kettle readability joins the
polish list.

## 2. Holds — all re-verified, no regressions

| Fix | R18 evidence |
|-----|--------------|
| L02-D11 FG sweep | #3 f38: trunk x1766–1866, figure x1302–1516, overlap 0 (`defects.json`, identical to R17). Viewed: An fully visible mid-run. |
| L02-D7 legacy hold | #17 f27: key (374,595), d/diam 1.63, 205.6px below head — identical to R17 (`staging.json`). |
| L02-D3 worn bag | Bag + strap at hip in #0 f60, #1, #18 f40 (viewed); hip-window components present, counts equivalent to R17 with the same street-texture confound, stated in R17 (`staging.json`, `defects.json`). |
| R16-D1 ECU exclusion | Corner face-fill all 29 frames of #21: 0.0000 max/mean, 0 frames > 2% — identical to R17 (`staging.json`). Viewed #21 f0: no bystander face. |
| R16-O1 head clearance | #4 f40: 1.64r, identical. #19 f55: nearest key 1.75r (R17: 1.80r), all pairs ≥ 1.67r (`staging.json`). |
| D15 puddle gate | No blue ellipse in any viewed #0 frame; puddle-colour count stable (2917→2781, background match, no ellipse component). |
| D16 lit windows | Warm windows (viewed #11 f48, #14 f64) + ground light pools; unchanged from R17. |
| D5 rounder night clouds | Cloud aspects identical to R17 (#12/#13 byte-identical; #14 mains ~2.0–2.4 with 2 saucers at 8.1/5.9 — `night_identity.json`). |
| D13 heights | See §1 — corrected expectation met. |
| D9 straw hat + sturdy taper | Brim ratio 2.43 (#11) / 2.58 (#14), taper 1.92/1.90 — byte-identical to R17 (`night_identity.json`, `followup.json`). |
| R12-D2 determinism | 18/18 noise specs seeded; 5/5 re-synthesized specs bit-identical twice; distinct specs differ (`determinism.json`). |
| R15-D1 gaze steps | Rim-diff, corrected mouth-masked criterion: 27/85 frozen pairs, median 130,693, wall_max 0 — equivalent to R17 (28/85, 131,622, wall 0). The R17 control run crashed on its wall patch (see scorecard note); the R18 measurement completed. |
| L02-D8 pose persistence | Sit discs identical in #11/#13/#14 (`sit.json`, `followup.json`); #17 changes only via Bé Tí's height. |
| L02-D1 birds-eye | Byte-identical to R17: face_frac 0.0, red_frac 0.55–0.56, extent/diam 4.09–4.12 (`birdseye.json`). |
| L02-D2 ECU lock | Lock body 116×79/62/61px, brass 7540/3759/3752px — same sizes as R17; shackle beat reads (diag 0→1010→173, above 0→155→1206). The ECU crop shifted (lock cx 1364→1544) because the bystander exclusion re-computed against the taller Bé Tí — benign reframing, lock still well-framed, face_px 115K→45K (less of An's own face in frame). |
| Walk lean | Torso-centroid: frac_forward 1.0 in #19/#8/#3 (`lean2.json`); #19 proxy 62→104 (magnitude up, direction unchanged); #8/#3 byte-identical. |
| D12 forest | corr 0.166, peaks 23 vs 42 — identical (`night_identity.json`, `defects.json`). |

Audio holds: narration/dialogue/ambience/voices byte-identical;
mix peak/RMS identical; footsteps differ as expected from the
changed footfall frames (see scorecard); Loop 02 foley stem padded
to full length with a byte-identical prefix + silent tail (benign).

## 3. New defects

### R18-D1 (minor): taller child crowds the elder's head disc in close shared framings

Bé Tí's corrected disc (182px) + unchanged staging x now overlaps
Bà Tư's face edge in two close shots:

- #17 f27: centres 139px apart (1041 vs 1180), radii sum 181px →
  **~42px overlap** (R17: ~5px). Viewed: Bé Tí's disc edge crosses
  Bà Tư's right cheek; both faces' features stay readable.
- #19 f55: Bé Tí's head centre moved up ~200px (taller stance);
  discs overlap **~35px** (R17: none). Viewed: the two discs touch
  at the cheek; both faces readable.

No overlap in the wider framings (#18, #20, #22, #23, #24) or in
Loop 01 (#1, #7 — separations 173px+ vs radii sums ≤117px).
Suggested direction: staging separation for close two-shots when a
child stands beside an elder (minimum head-disc gap), or a slight
depth offset. Faces remain readable, so this stays minor.

**No other new defect was found.** The full shot scan (#0–#26
sampled, plus Loop 01 #0/#1/#3/#7/#8/#14/#16) shows no other
R18-introduced anomaly.

## 4. Carried observations (NOT new defects — unchanged from R17)

- **#19 key at the lamp stand:** the key sits at (465, 629) beside
  the lamp pole, not visibly in Bà Tư's hand — byte-identical
  coordinates in R17 and R18 (`staging.json` O1 rows). Pre-existing
  staging read, not an R18 change; not filed.
- **Teal oval in night shots** (#11, #14): carried oddity from R17,
  unchanged, not a defect per R17.
- **R18-F1** (give_to prop sits at the meeting point from u=0):
  carried follow-up; reachable only in free-form give shots now.
- **ECU lock size / birds-eye subject size:** judged acceptable in
  R17; unchanged.

## 5. Fix order for R19 (tester recommendation)

1. R18-D1 staging separation (#17/#19).
2. Animation gaps: speech-locked nod, front-view lean, wider
   gestures, squash/stretch.
3. Effects richness: bursts, layered flame, smoke/dust.
4. Polish: cloud puff structure, stockier read, optional elder
   stoop, ECU lock size, flue pipe/kettle readability in #17;
   R18-F1 give_to hand-tracking.
5. Awaiting Mai: BGM, listening verdict, fingers.

## Probes

All under `round2/tester/r18_probes/` (see the Loop 01 scorecard
for the full list). R18-specific: `probe_d1_key.py` (+
`d1_key_followup.json`, key-to-figure distance),
`probe_shot0_gate.py`, `probe_child_height.py`, `probe_kitchen.py`.
Viewed crops: `kitchen_stove_R18.png`, `kitchen_pot_R18.png`
(R18 #17 f27 zooms, in the probes directory).
