# v4 — Real frame-by-frame animation (Eiffel Tower)

Render method: **code renderer, frame-by-frame** (`render_v4.py` + `rig.py`
+ `backgrounds.py`), 514 frames at 24 fps, 1920x1080. NOT a slideshow, NOT
Ken Burns, NOT AI-generated clips (0 clips from media.generate_video).

## Why not Motion Canvas (priority 1)?

Tried first, timeboxed, by a separate check (2026-11-11):
- Minimal Motion Canvas 3.17.2 project in `/tmp/mc-test`: `npm install`
  OK, Vite dev server started (port 9000), puppeteer-core script ready.
- **Blocked:** the only browser on this VM, `/opt/meta-chromium/chrome`
  (Muse Browser 157), cannot launch as a puppeteer executable:
  `ERROR: chrome/app/chrome_main_delegate.cc:1283 — Hatch WebGL domain
  policy is required for browser startup` (verified by direct run).
  No other chromium/google-chrome binary exists on the VM
  (`which chromium google-chrome` → nothing). The vite process was also
  killed under memory pressure (~400 MB free of 8 GB).
- Consequence: Motion Canvas render must run on Mai's Windows machine
  with real Chrome. The pipeline now auto-detects Chrome instead of
  trusting the hard-coded Windows path — see
  `ai_clip_studio/chrome_detect.py` (launch-probed, unit-tested).

## What v4 renders

- **Rig:** V51 12-joint stickman (headRatio 0.146, torso 0.32H, hip height
  0.43H so legs never stretch — bone-length invariant enforced by an IK
  reach clamp in `rig.py`, tested in
  `ai_clip_studio/tests/test_animation_primitives.py`).
- **Actions per shot:** SH01 walk + point at the tower; SH02 walk-in,
  envelope handoff (IK hands converge, envelope follows the hands),
  dealer counts money + nods, Lustig gestures; SH03 walk + train slides
  in, steam, board + wave from the window; SH04 look around, shrug,
  hands cover face; SH05 walk-in + point again, second dealer throws
  hands up.
- **Motion evidence:** `out/motion_report.json` — mean joint displacement
  px/frame per shot (SH01 18.6, SH02 4.2, SH03 18.8, SH04 2.4, SH05 10.8;
  all > 1.5 threshold) + per-frame-diff. A shot with no joint movement
  FAILS the render (checked before encoding).
- **Audio:** `audio_v4.py` — real TTS narration reused from v3
  (avocado_v2:MAI_03, 1.00x, measured 3.552/3.768/3.600/3.792/3.792 s,
  timeline 21.404 s, no truncation); 7 REAL catalog SFX files
  (taco_bell_bong, money_soundfx, whoosh_sfx, whoosh_wind, vine_boom,
  sad_violin, anime_wow — all ffprobe-verified); footsteps/paper/train
  chug synthesised and disclosed; real BGM
  (documentary_thoughtful.mp3) ducked -14 dB under narration.
  Stems: narration / foley / memes / ambience / music / master_mix.
- **Encode:** `encode_v4.py` — H.264 High 12 Mbps, AAC 192k, loudnorm
  -14 LUFS, faststart; package + contact sheet; technical evaluator
  must pass (0 errors) before the video is scored.

## Files

- `rig.py` — 12-joint rig + 2-bone IK + walk cycle
- `backgrounds.py` — procedural Paris / hotel / station backgrounds
- `render_v4.py` — choreography + frame loop + motion measurement
- `audio_v4.py` — stems + master mix
- `encode_v4.py` — FFmpeg encode + package + contact sheet
- `out/eiffel_16x9_v4.mp4`, `out/eiffel_16x9_v4_evaluation.json`
- `package_v4.json`
