# W8 — Independent Camera Audit (ATLAS)

Date: 2026-11-12. Auditor: ATLAS (independent of the Stage 3 and
recovery implementers). This audit closes the F9 PROVISIONAL status
from the Stage 3 delivery: the camera claims are now measured on real
rendered frames, not taken from the implementers' reports.

## Sources measured

- **A. Delivered Ep1 v2 frames** — all 2,000 PNG frames under
  `jobs/req_c4f037b79499/frames/shot_XXX/` (the exact rendered frames,
  not the re-encoded MP4). Script: `audit_phase_a.py`, data:
  `phase_a_v2_frames.json`.
- **B. Wired-code sequences** — full frame sequences for Ep1 shots
  idx 1 (close_up action), 4 (establishing narration), 10 (medium,
  furniture staging), rendered by the CURRENT code (post W1–W4) via
  `_render_shot`. Script: `audit_phase_b.py`, data:
  `sequences/phase_b_measurements.json`, frames under `sequences/`.
- **C. Head-size probes** — eye-span measurement on real video frames
  + the renderer's recorded `applied_scale` across stills at three
  durations per shot. The head-outline scan was attempted, proved
  unreliable (see §6), and its numbers were discarded.

Helpers used: `camera_planner.sky_band_mad`, `frame_mad`,
`head_width_stability` (B's audit helpers, not the implementers'
numbers).

## 1. The 3D camera is fixed within every shot — CONFIRMED

`shot_cam = viewpoint_for_shot(...)` is computed ONCE per shot
(`product_renderer.py`, before the frame loop) and the background
image is rendered once with it. Frame evidence on the wired code:

| Shot | Type | Sky-band MAD vs first frame (every 6th) | Verdict |
|---|---|---|---|
| 1 | close_up | 0, 0, 32.1, 37.7, 37.7, 38.3, 38.3, 31.5 | MOVES — see §3 |
| 4 | establishing | 0.0 at all 15 samples | FIXED |
| 10 | medium | 0.0, then constant 7.5 | FIXED — see §2 |

## 2. Shot 10's 7.5 step is character motion, not camera motion

The full sky band differs by a constant 7.5 after frame 6 (the
character sits; the head leaves the top band). Sky regions the
character never occupies (x 0–400 and x 1520–1920, y 0–150) measure
**MAD 0.0 at every sample** on shots 4 and 10: the background pixels
are bit-identical, so the crop is fixed and the 7.5 is the head moving
through the band. Disambiguation script output is preserved in the
audit working notes; the regions and values are stated here.

## 3. FINDING: head-framing shots TRACK THE HEAD within the shot

For `close_up`, `medium_close_up`, `extreme_close_up`,
`shot_reverse_shot`, and `reaction`, the per-frame 2D crop
(`safe_frame`) is built from LIVE head-joint boxes (`_head_box` /
`_mcu_box` / `_tight_head_box`: `cx` and `head_y` from the current
frame's joints). The crop CENTER follows the head as it moves. The
3D camera does not move, but the visible framing does — a camera move
by another name, and it violates the fixed-by-cut rule as stated.

Measured:

- **v2 shot 1** (close_up, bend to pick up the wallet): sky-band MAD
  first→mid **86.9**, first→last 1.3. The mid-shot frame pitches down
  to the ground and back (see `anomaly_sheet.png`, top row). The
  background visibly re-frames as the head drops and returns.
- **Wired shot 1**: sky-band MAD 32–38 sustained; character-free sky
  regions measure MAD 24.7–36.0, proving the BACKGROUND moves, not
  just the character. The behavior is PRESENT in the current code —
  the recovery wiring did not change it (P6 was accounting + audit;
  this audit found it).
- **Object inserts** track the prop (`_prop_xy`): the same mechanism,
  with a moving prop. On Ep1's inserts the prop barely moves, so the
  crop is effectively static there (lower-half MAD ~0.04).

Full-body framings (`medium`, `tracking`, `establishing`,
`over_the_shoulder`) use the pose-independent standing box + max
scale 1.0 (the F2 fix) and do NOT track: background MAD 0.0 (§2).

**Fix option (FLAGGED FOR MAI, not implemented):** anchor head boxes
to the STANDING head position, sized for the full range of head
motion in the shot (the F2 principle extended to head framings). The
head would then move WITHIN a fixed frame during a bend instead of
the frame following it. Trade-off: a deep bend in close_up could push
the head toward the frame edge; the fixed crop must be sized for the
motion range. This is a staging decision, not a bug fix — Mai decides.

## 4. Cuts are real viewpoint changes — 19 of 21

Cut MAD (last frame of shot N vs first frame of N+1) on the v2 video:

- 19 boundaries: MAD **7.4 – 65.8** — genuine viewpoint/framing
  changes, including OTS (43.3), SRS (45.1), and scene changes (up to
  65.8). The Stage 3 F9 claim (real per-shot viewpoints, not
  zoom-as-angle) HOLDS for these cuts.
- 2 boundaries are same-framing repeats, NOT viewpoint changes:
  - **8→9: MAD 0.74.** Shots 8 and 9 are the same object_insert
    framing rendered twice (identical first frames, MAD 0.0;
    confirmed visually in `anomaly_sheet.png`, row 3).
  - **2→3: MAD 8.99.** Shots 2 and 3 share identical framing
    (first-frame MAD 0.0; row 4 of the sheet); only the animation
    phase differs.

Near-identical first-frame pairs (MAD < 5.0): {0,2}, {0,3}, {2,3},
{8,9}, {11,12} (2.88), {18,19} (1.98). The plan generates duplicate
shots from single directives (only the first line-less directive per
scene drives action leads; the rest synthesize). The W3 accounting's
4 repeated-framing flags are consistent with this frame evidence in
kind; the frame-level duplicates are the shots listed here.

## 5. No zoom pump (F2) — CONFIRMED by three independent checks

1. **Recorded scale:** the renderer records `applied_scale` per shot:
   constant **2.6** (shot 1, close_up) and **1.0** (shots 4, 10)
   across stills rendered at three different durations/poses each.
   The scale does not climb mid-shot.
2. **Eye-span stability on real video frames** (shot 1, close_up):
   333 / 334 / 332 px across first/mid/last frames (ratio 0.003,
   `head_width_stability` ok). A zoom would scale the face; it does
   not scale.
3. **Mechanism:** head radius is fixed per shot (the Character object
   is built once) and crop-box sizes are fixed multiples of it, so
   the scale cannot drift within a shot. Only the crop CENTER moves
   (§3), which moves the head without resizing it.

## 6. Limits of this audit

- The head-OUTLINE scan (row-wise dark-cluster detection) was
  attempted on video frames and on stills and proved unreliable:
  background structures (lamp posts, wall panels, windows) merge
  with the outline, and it returned 178 px vs 380 px for the same
  shot at constant recorded scale. Those numbers are DISCARDED and
  appear nowhere as findings. Head size is established by §5 instead.
- Shot 5 (map medium) and shot 21 (end card) are frozen by design
  (lower-half MAD 0.0). Shot 5's frozen map is consistent with the
  known missing route animation, not a camera finding.
- Object inserts 7–9 are nearly frozen (lower-half MAD ~0.04): the
  insert shows a static object, not an animated one. Staging note,
  not a camera verdict.
- This audit measures the 2D renderer only. The Motion Canvas path
  has produced no frames (see the P7 blocker report).

## 7. Verdict

- F9 (real per-shot viewpoints, fixed within a shot): **PARTIALLY
  CONFIRMED.** Viewpoints genuinely change by cut (19/21), and the
  3D camera is fixed within every shot. BUT head-framing shots move
  the 2D crop within the shot (§3) — an undocumented camera move
  that must be decided by Mai before F9 can be called fully closed.
- Duplicate shots (2/3, 8/9) and near-duplicate framings (11/12,
  18/19) waste 4 of 22 shots on repeated angles; the plan_shots
  lead-generation rule is the cause (flagged with P9's overflow
  finding — same structural fix).
- The independent audit the Stage 3 delivery lacked now exists, with
  measurements, frames, and scripts preserved in this folder.
