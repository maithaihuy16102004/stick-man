# R19 probes — what governs what

Read-only tester probes on delivered frames. Jobs: R19 L01
`req_020fca22ae34`, R19 L02 `req_db6a67ff9ca3`, R18 L01
`req_013ab41d5b88`, R18 L02 `req_c9c37b84b269`.

## Governing probes

- `probe_diffmap.py` → `diffmap.json`: per-shot R19-vs-R18
  frame diffs (Loop 02 all 27 shots, every frame; Loop 01
  matched shots #0/#3/#4/#6-vs-#7). Scopes all holds.
- `probe_d1_overlap.py` → `d1_overlap.json`: claims 1–2
  (head separation, #19 SRS framing).
- `probe_nod.py` → `nod.json` + `probe_nod_rimstrip.py` →
  `nod_rimstrip.json`: claim 3 (speech-locked nod). Both
  govern; they agree.
- `probe_swing2.py` → `swing2.json`: claim 5 (walk swing).
  Background-subtracted shoulder annulus, below-shoulder
  only. Governs.
- `probe_squash.py` → `squash.json`: claim 6 (strike
  squash). The head-disc cy series governs; the `foot_y`
  column is INVALID (floor clutter) — feet-planted rests on
  viewed frames.
- `probe_rimdiff_r19.py` → `rimdiff_r19.json`: R15-D1 step
  structure (Loop 01 #12 vs R18 #14).
- `probe_sit_r19.py` → `sit.json`: L02-D8 sit persistence.
- `probe_child_height_r19.py` → `child_height.json`: R17-D2
  child stature (Loop 01 tracking remapped R18 #7 → R19 #6).
- `probe_staging_r19.py` → `staging.json`: D11/D7/D3/R16-D1/
  R16-O1/D15.

## Faulty / superseded probes (do NOT govern)

- `probe_swing.py` → `swing.json`: BROKEN. v1 band sat on
  the upper arms near the shoulder pivot and the loose ink
  threshold caught environment outlines (read ~0.003H both
  rounds). Superseded by `probe_swing2.py`.
- `probe_nod_rimdiff.py` → `nod_rimdiff.json`:
  blink-confounded in the beat window (a blink pair reads
  ~1.41M). Does not govern; the cx track + rim strips govern.
- `probe_swing2.py` v1 (before the below-shoulder fix) let
  the annulus reach into the head disc; the committed script
  is the fixed version.

## Viewed crops / strips

- `swing_Linh_R18.png`, `swing_Linh_R19.png`: walk-swing
  strips (claim 5).
- `frontlean_L02s3_R18.png`, `frontlean_L02s3_R19.png`:
  byte-identical (no turn in #3 — claim 4 evidence).
- `frontlean_L01track_R18.png`, `frontlean_L01track_R19.png`:
  tracking strips.
- `contact_L01_R19.png`, `contact_L02_R19.png`: full-shot
  contact sheets (all shots, mid-frame).
