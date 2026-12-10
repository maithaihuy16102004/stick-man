---
name: vebay-editorial-qa
description: Blind 4-lens VEBAY 22.0 ("Curious Earth") documentary editorial, independent round country flag badges, playful bright typography/vectors, hydrography/path fidelity, scientific scale, motion continuity, mandatory Hải Đăng (VieNeuAI) voice identity, and audio QA methodology.
---

# VEBAY 22.0 Blind Multi-Lens QA Protocol ("Curious Earth")

Use this skill whenever reviewing rendered VEBAY episodes, previews, contact sheets, manifests, or audio stems. Never approve a video merely because automated unit tests pass.

## 1. Blind Isolation Rule (Mandatory)

1. Reviewers MUST NOT inspect `benchmark_report.json` `total_score`, internal pass/fail badges, or producer claims before completing independent frame-by-frame inspection.
2. Inspect ONLY raw visual/audio artifacts and primary data manifests in order:
   - Encoded MP4 metadata (`ffprobe`), `contact_sheet.png`, and dense decoded sample frames (boundaries, mid-shot peaks, final frame).
   - `script.md`, `map_data.json`, `reports/geographic_integrity.json`, `reports/satellite_quality_report.json`, `reports/map_render_report.json`.
   - `audio/voice_config.json`, `audio/tts_manifest.json`, `reports/audio_stems_report.json`.

## 2. Four Independent Reviewer Lenses (100-Point Rubric, Target >= 85/100)

Evaluate and score separately across 4 specialist lenses (max **100 points**):

### Lens 1 — `GEOGRAPHIC_&_FLAG_REVIEWER` (30 pts)
- **Geographic Accuracy, Zero Overzoom & Path Fidelity (15 pts):** River centerlines (`RIVER_PATH`) trace real Natural Earth 10m bends (`max_deviation_km <= 5.0`); shipping lanes stay cleanly in open water; geodesic measurements match cited anchors; `satellite_quality_report.json` proves `overzoom == false` across all camera keyframes and `unloaded_tiles == 0` in `map_render_report.json`.
- **Independent Round National Flag Badges & Bounds (15 pts):** For any episode showcasing sovereign territories (`Malacca`: Singapore & Malaysia; `Nile`: Ai Cập, Sudan, Ethiopia; `Suez`: Ai Cập), circular non-distorted round flag medallions + readable `#FFFDF5` cream pill labels MUST appear cleanly anchored with leader stems inside safe zones without colliding with coastlines/names or blanketing territory polygons with stretched textures. Point Nemo MUST NOT fabricate national sovereignty flags over international ocean.

### Lens 2 — `MOTION_REVIEWER` (25 pts)
- **Temporal Pacing, Gentle `SOFT_POP` & Continuity (15 pts):** Clean `SOFT_POP` spring entrance (`0.15 -> 1.12 -> 0.96 -> 1.0`), no abrupt 1-frame luminance/camera jumps across cuts, zero dead visual holds `> 2.5s`, persistent flags remain smooth across continuous shots without re-popping.
- **Foreground Vector Craft & Final Visual Payoff (10 pts):** Explorer boat (`Point Nemo`), container ships (`Malacca`, `Suez`), satellites, mini astronaut, water droplets, and closing conclusions remain clearly visible right to the final frame (`end = 1.0`, `transition_out = "hold"`).

### Lens 3 — `CURIOUS_EARTH_ART_DIRECTION` (25 pts)
- **Bright Palette, Youth/Kids Typography & Vector Charm (15 pts):** Sunny sky-azure oceans + warm sunlit terrain (NOT murky charcoal TV-news noir vignette), friendly Sentence-case `Baloo 2` display headings (`"Xa đất liền đến mức nào?"`), playful toybook vector characters (`astronaut`, `explorer boat`, `blue whale`, `cargo ship`, `2x10 cargo pictogram`, `water droplets`, `oasis`), zero stretched polygon blankets, and `>= 4.5:1` WCAG contrast (especially dark ink cream pills over Sahara sand!).
- **Cutaway Hygiene & Scientific Scale Honesty (10 pts):** Active foreground cutaways suppress 100% of underlying route/label/flag bleed; `ocean_depth_profile` preserves linear 1:1 Eiffel `330 m / 4.000 m` scale (any magnified view is explicitly labeled `SOI 12X` in a separate badge!); `orbital_altitude_diagram` discloses compressed orbital scale; UNCTAD `23,7%`, NOAA `2.688 km`, Suez `193 km` carry full honest context.

### Lens 4 — `AUDIO_REVIEWER` (20 pts)
- **Hải Đăng Expressive Voice & Phonetics (10 pts):** `audio/voice_config.json` & ALL shots in `tts_manifest.json` enforce `"provider": "vieneu"` + `"voice_id": "Hải Đăng"` with natural warmth and curiosity; proper Vietnamese phonetics (`Ai Cập`, `Sông Nin`, `Xuy-ê`).
- **Warm Playful Audio Mastering & Listening Gate (10 pts):** Stereo `48 kHz` (`audio_channels == 2`), integrated loudness `[-15.0, -13.0] LUFS`, true peak `<= -1.0 dBTP`, `sfx_to_vo_rms_db <= -6.0 dB`, playful musical SFX (`soft_pop`, `marimba_accent`, `water_plop`, `tiny_chime`, `soft_swoosh`), zero unresearched meme audio, and `publication_status == "PENDING_LISTENING_REVIEW"`.

## 3. Non-Negotiable Rejection Triggers (`QA_SUBAGENT_REVISE`, P0/P1)

Flag P0 (critical) or P1 (major) with exact `frame`/`timestamp` if ANY occurs:
- **P0 Missing round national flags on country-focused episode**: E.g. `Malacca` missing Singapore/Malaysia circular flag badges, `Nile` missing Ai Cập/Sudan/Ethiopia badges, or `Suez` missing Ai Cập badge; OR stretched polygon flag texture masking coastlines.
- **P0 Overzoom or unloaded satellite tiles**: Any shot with `overzoom: true` or `unloaded_tiles > 0`.
- **P0 River/shipping path deviation or Voice identity violation**: Shortcut cutting desert/land, fabricated EXIF pin, or any voice other than **Hải Đăng (`VieNeuAI`)**.
- **P1 Low contrast over bright terrain / cutaway bleed / scale distortion**: Unreadable yellow/white labels directly over Sahara sand without cream/dark pill, underlying map pins/routes bleeding into a cutaway diagram, or linear depth scale distorted without separate loupe disclosure.
- **P1 TV-news noir regression or missing final payoff**: Heavy dark charcoal scrims + harsh all-caps shout headlines replacing Curious Earth Sentence case, or blank end frame.

## 4. Verdict Format

Report separate scores for all 4 lenses, sum to `/100` per episode, list exact `P0`/`P1`/`P2` timestamped findings (or confirmed verified frames if clean), and end with exactly one token on its own line:
- `QA_SUBAGENT_APPROVED` — ONLY when every episode scores `>= 85/100`, `0` P0/P1 defects exist, and **Hải Đăng (`VieNeuAI`)** + stereo `[-15.0, -13.0] LUFS` are verified.
- `QA_SUBAGENT_REVISE` — whenever score `< 85/100` or any P0/P1 defect remains.

## 5. Post-Delivery & Drive Upload Disk Hygiene (Mandatory)

Immediately after QA approval and Google Drive upload, do NOT leave intermediate frame dumps or superseded draft MP4s on disk (`disk_guard.py --check` alone is insufficient). Always run:
```powershell
python tools/disk_guard.py --cleanup --purge-drafts --clean-system-temp
```
and remove temporary files under `<appDataDir>/brain/<conversation-id>/scratch/`, verifying freed GBs on `C:` and `D:` while keeping final shipped `.mp4`, `contact_sheet.png`, `reports/*.json`, `audio/`, `assets/`, and source scripts intact.
