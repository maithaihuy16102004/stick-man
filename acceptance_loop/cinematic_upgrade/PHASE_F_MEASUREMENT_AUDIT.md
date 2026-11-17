# Phase F — Measurement Integrity Audit

Date: 2026-11-12. Owner: ATLAS. Directive §9.

## 1. The suspicious head measurements

The directive cites head-size reports of 136×727 px, 222×883 px and
138×719 px. A "head" box 727 px tall is not a head: it is a free
segmentation column that merged the head with the body below it
(no landmark anchor, no kind separation).

Investigation: the full tree (`agent/`, `acceptance_loop/`,
including all reports and JSON records) was searched for these
numbers — **no current code, test or artifact produces them**. They
most likely came from a trimmed audit run. The old head-outline scan
method that produced this class of number was already discarded as
unreliable during the W8 camera audit (its outputs were mutually
inconsistent) and must never be revived. No measurement in the
current pipeline uses pixel segmentation for head size.

## 2. What the QA gates actually measure (audit)

| Component | Measures | Does NOT measure |
|---|---|---|
| `TechnicalGate` | ffprobe specs, RMS windows, audio-not-cut, frames rendered | Art, camera, voice quality (forbidden evidence is rejected) |
| `CreativeGate` | Nothing by itself — validates human inspection evidence | Anything automatic |
| `CharacterArtGate` | Design-sheet + per-criterion inspection notes; human approval required | Anything automatic |
| `camera_planner.head_width_stability` | Stability of SUPPLIED head boxes (widths in, ratio out) | No box measurement itself |
| `camera_planner` MAD helpers | Pixel-difference proxies (secondary evidence only) | Viewpoint change (never the sole metric) |
| `coverage_audit` | Artifact presence per directive/action (job-dir records) | Rendered pixels |

Nothing in the shipped pipeline certifies a proportion from pixels.
That gap is what the new module closes — from the rig side.

## 3. What was built

`ai_clip_studio/qa_measurements.py` (new, ATLAS-owned) + re-exports
in `qa_gates.py` (A-S5 location) + `tests/test_qa_measurements.py`
(15 tests, all green):

- **Rig boxes, four kinds kept separate** (`BBOX_KINDS`): `head`
  (exactly the 2r×2r circle), `hair` (circle + documented
  hair/hat extents from the draw geometry), `costume` (body joints
  only, head/neck excluded), `full_character` (union, for framing
  only). `head_ratio` REJECTS non-head boxes — the contamination
  class is now a loud error, not a silent number.
- **Standing height** uses the head-circle top (hat/hair excluded),
  the reference definition of headRatio.
- **Pixel silhouette IoU** (A-S5): grayscale+threshold mask (suit
  colour OR-ed in, the v8 method), pairwise report, bar **0.78**
  adopted from the existing v8 precedent (officer–lustig ≤ 0.78;
  the Minh–Lan 0.796 reading was the defect body variants fixed).
  The module reproduces the v8 numpy mask exactly (cross-checked
  pixel for pixel in tests).
- **Camera coverage report**: from rendered shot reports only
  (recorded transforms, never pixel differences): shots, measured /
  unmeasured cuts, viewpoint changes, same-camera editorial cuts,
  location transitions, transform changes. Location identity comes
  from `(scene, environment_archetype)` — see finding 3 below.

## 4. Findings

1. **Pose-measured head ratio is ~0.349–0.351 on a natural stance,
   not 0.34.** The construction ratio is exactly 0.34
   (head_r = 0.17H, verified on a vertical-leg FK fixture), but a
   natural stance compresses the standing height: bent knees, spread
   feet, and the IK 98%-reach clamp (a deliberate bone-length
   invariant) shorten the measured height to ~0.97H. Ratio
   certification must therefore always state the pose. A standing
   ratio in [0.33, 0.36] is consistent with construction 0.34; a
   ratio quoted without a pose is meaningless.
2. **Rig boxes verify the rig, not the drawing.** A drawing bug
   could still deviate from the rig. Pixel verification remains the
   silhouette mask plus human visual review. Neither may be cited
   as the other.
3. **`location_keyword` poisons keyword-based measurement.** Every
   Ep1 shot report carries `location_keyword: "street"` (the
   adapter default), including office and trench shots. Any
   measurement keyed on it is meaningless — one more reason the
   §5.2 default fix (emit None when underived) is still owed.
4. **Hair-box extents are profile-view draw geometry**, used as an
   approximation for other views and labelled as such on the box.

## 5. Remaining limits

- The hair box does not cover every view's hat variant; a
  front-view hat audit would tighten it.
- The coverage report needs rendered reports with camera
  validations (§5.1 fields); plans without renders report
  unmeasured cuts, which is correct but not informative.
- No automated measurement certifies creative quality. That gate
  stays human.
