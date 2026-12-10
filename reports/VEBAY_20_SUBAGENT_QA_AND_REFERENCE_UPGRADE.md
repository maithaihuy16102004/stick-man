# VEBAY 20.0 — Subagent Editorial QA & Surpass-Reference Engineering Upgrade

## 1. Permanent Skills & Dedicated Subagents Created
- **Editorial & Audio QA Skill & Subagent:**
  - Skill: [`d:/stick-man/.agents/skills/vebay-editorial-qa/SKILL.md`](file:///d:/stick-man/.agents/skills/vebay-editorial-qa/SKILL.md)
  - Custom subagent: `vebay_editorial_qa` (`conversationId: bb31ed75-a0bc-4c4c-8c50-40dff98951af`), grounded directly in the ChatGPT quality audit ([`https://chatgpt.com/share/6b13e6e7-1340-83ec-9b8c-ebde7bf5f60f`](https://chatgpt.com/share/6b13e6e7-1340-83ec-9b8c-ebde7bf5f60f) & `"VEBAY — Audit chất lượng edit thực tế"`).
  - Enforces 11 weighted editorial categories (`0–10`, passing bar `>= 8.5`), rejecting dashboard clutter, duplicated stats, blanket flags, unresearched memes, broken photo borders/sky slabs/map-on-map insets, off-topic/static camera dives, label collisions inside 3D cutaways, non-Hải Đăng voice synthesis, and mono/unbalanced mixes.
- **Reference Mastery Skill & Subagent:**
  - Skill: [`d:/stick-man/.agents/skills/vebay-reference-mastery/SKILL.md`](file:///d:/stick-man/.agents/skills/vebay-reference-mastery/SKILL.md)
  - Custom subagent: `vebay_reference_researcher` (`conversationId: 63761ae4-785a-4cf6-b121-b634fb7aaef7`), synthesizing `@GeoGlobeTales`, `@VaryKhamPha`, and `@MapMath` into data-driven 3D staging, spline geometry, frosted cutaways, atmospheric photo integration, expressive Hải Đăng (`VieNeuAI`) storytelling voice, and stereo `-14 LUFS` audio mastering.

---

## 2. Mandatory Expressive Voice & Broadcast Audio Mastering (`Hải Đăng · VieNeuAI`)
- **Strict Speaker Enforcement (`engine/vieneu_provider.py`, `presets/vebay_master.json`, `build_episode.py`, `engine/art_direction_v19.py`):**
  - Locked `DEFAULT_VOICE = "Hải Đăng"`, `"provider": "vieneu"`, `"mode": "v3turbo"`, `"enforce_voice_id": "Hải Đăng"`, `"expressive": true`.
  - Upgraded `EXPRESSIVE_VERSION = "v20_haidang_expressive_1"` with 6-beat narrative prosody (`hook_engaging`, `urgent_climax`, `dramatic_reveal`, `mechanism_explainer`, `documentary_warm`, `finale_payoff`) and broadcast vocal FFmpeg chain (`highpass=78Hz`, `160Hz +2.1dB`, `340Hz -1.6dB`, `2950Hz +2.3dB`, `6700Hz -2.2dB` de-ess, `11kHz +1.1dB` air, `2.5:1` comp, `0.89` ceiling, `48kHz`).
  - Verified `"voice_id": "Hải Đăng"` on all shots across `EP_V19_PREVIEW_A_POINT_NEMO`, `EP_V19_PREVIEW_B_MALACCA`, and `EP_V19_PREVIEW_C_NILE` in `audio/tts_manifest.json`.
- **Stereo & Vocal-First Mix (`engine/production_pipeline.py`, `engine/sfx_engine.py`, `engine/original_bgm.py`):**
  - Stereo `2 ch` (`48000 Hz`), `2.4 kHz` vocal pocket EQ carve on BGM and SFX buses, 3-act stereo evolving score (`<120 Hz` centered sub-bass + stereo harmonics), Haas SFX stereo width with soft `tanh` warmth, closed-loop loudness normalization targeting `[-14.25, -13.45] LUFS`.
  - Measured outputs: **Point Nemo** `-14.01 LUFS` / `-1.54 dBTP` / SFX-to-VO `-11.18 dB`; **Malacca** `-13.83 LUFS` / `-1.57 dBTP` / SFX-to-VO `-12.99 dB`; **Nile** `-13.93 LUFS` / `-2.16 dBTP` / SFX-to-VO `-11.17 dB`.

---

## 3. Core V20 Visual, Staging & Editorial Fixes Across 3 QA Rounds
1. **Frosted Glassmorphic 3D Cutaways & Label Occlusion (`engine/editorial_overlays_v18.py`, `engine/cinematic_earth_web/runtime.js`):**
   - Frosted blurred stage panels (`_apply_frosted_stage`) for `ocean_depth_profile`, `orbital_altitude_diagram`, `strait_width_caliper`, and `river_confluence_diagram`.
   - `cutaway_windows` occlusion suppression in `runtime.js` (widened to `±0.10` fade margin, threshold `0.02`) eliminating underlying Cesium marker/label bleed during fades.
   - Added Eiffel `330 M · EIFFEL` silhouette, ISS orbital arc + rising telemetry ping, Strait harbor beacons + two-way cargo ship scale, and curved 12-segment Bézier tributary/main-stem flows (`river_confluence_diagram`).
2. **Hero Stat Count-Ups & Zero Truncated Copy (`engine/editorial_overlays_v18.py`, `engine/editorial_copy.py`, `engine/director_animation_compiler.py`, `build_episode.py`):**
   - Eased `_format_countup_stat` reveal on `editorial_stat_hero` with a 2-beat divider/subtitle lock (`0.28..0.46`), zero redundant center `map_tape_label` pills on map-active `v19_cinematic` shots (`shot_has_map_reveal`), and mid-shot marker/country reveal pacing (`<= 3.136s <= 3.8s`).
   - Fixed `_compact_words_clean` & `extract_key_phrases` to prevent truncated Vietnamese quantifiers (`"BA MƯƠI PHẦN"`, `"DẢI XANH DÀI SÁU"`) and thousands-dot splitting (`"28.000"`).
3. **Subject-Aware Photo Compositing & Orbital Map Filtering (`engine/editorial_overlays_v18.py`, `engine/visual_asset_matcher.py`, `build_episode.py`, `engine/art_direction_v19.py`):**
   - `_select_subject_crop_top` + tight 4:3 crop (`1.30x`) + cool overcast sky dissolve (`cool_overcast` + `smooth_tex`) removed the bright white sky dome above `YANG MING LINE` in Malacca `SHOT_03`.
   - Filtered orbital astronaut map photos on non-space shots (`_ORBITAL_MAP_PHOTO_PATTERNS`), replacing Nile `SHOT_03`'s black-space crescent inset with [`File:Nile River Valley, Egypt by Planet Labs.jpg`](https://commons.wikimedia.org/wiki/File:Nile_River_Valley,_Egypt_by_Planet_Labs.jpg) (`Planet Labs, Inc.`, `CC BY-SA 4.0`) + sourced golden `pin_x`/`pin_y` leader pins.
   - Removed the vertical pale wipe stripe from `mask_wipe` (`engine/editorial_engine.py`), removed the dark circle behind Cesium ships/satellites (`runtime.js`), and added `subtle_outline` boundaries (`SGP`+`MYS` in Malacca; `EGY`+`SDN`+`ETH` in Nile).

---

## 4. Verified Results (Unit Tests, Benchmarks & Round 3 `vebay_editorial_qa`)
- **Automated Unit Tests (`python -m unittest discover -s tests`):** **`263/263 OK`** (`66.146s`, run `task-5966` after final edit); `node --check engine/cinematic_earth_web/runtime.js` `OK`; `py_compile` `OK`.
- **`vebay_editorial_qa` Round 3 Verdict:** **`QA_SUBAGENT_APPROVED`** (0 blocking defects; all 11 editorial categories scored `8.6–9.1/10` per preview).

| Metric | EP_V19_PREVIEW_A (Point Nemo) | EP_V19_PREVIEW_B (Malacca) | EP_V19_PREVIEW_C (Nile) |
|---|---|---|---|
| Benchmark Score (`540p30` preview) | **`90.0 / 100`** (`[20,20,20,20,10]`) | **`90.0 / 100`** (`[20,20,20,20,10]`) | **`90.0 / 100`** (`[20,20,20,20,10]`) |
| Artistic QA Gates (`10/10`) | `PASS` (`0` defects) | `PASS` (`0` defects) | `PASS` (`0` defects) |
| Voice Identity | `Hải Đăng` (`vieneu` / `v3turbo`) | `Hải Đăng` (`vieneu` / `v3turbo`) | `Hải Đăng` (`vieneu` / `v3turbo`) |
| Max Shot Event Gaps (`<= 3.8s`) | `[2.4, 1.845, 1.635]` (`gap_ok`) | `[2.4, 1.8, 1.635]` (`gap_ok`) | `[3.136, 1.8, 1.635]` (`gap_ok`) |
| Audio (`ch`, `LUFS`, `dBTP`, `SFX/VO`) | `2ch`, `-14.01`, `-1.54`, `-11.18 dB` | `2ch`, `-13.83`, `-1.57`, `-12.99 dB` | `2ch`, `-13.93`, `-2.16`, `-11.17 dB` |
| Camera GSD & `overzoom` | `1980.7 -> 1366.0 -> 813.9 m` (`false`) | `1646.9 -> 845.0 -> 721.3 m` (`false`) | `1523.6 -> 715.1 -> 687.6 m` (`false`) |
| Subagent 11-Category Range | `8.6 – 9.0 / 10` | `8.8 – 9.0 / 10` | `8.8 – 9.1 / 10` |

## 5. Honest Pending Gates (No Rubber-Stamping)
1. **Resolution Gate (`10/20` on Delivery Pillar):** Current renders are `--profile B` `540x960 @ 30fps` previews; promoting `benchmark_comparator` to `100.0/100` requires final `--profile D` (`1080x1920 @ 60fps`) production render.
2. **Human Ear Sign-Off (`AUDIO_LISTENING_PENDING`):** All 3 previews preserve `listening_status: "AUDIO_LISTENING_PENDING"` (`publication_status: "PENDING_LISTENING_REVIEW"`) until human listening confirms `LISTENING_APPROVED`.
3. **Independent Codex CLI QA (`codex_fallback.ps1`):** Execution attempt (`task-5833`) exited with code `1` due to OpenAI account usage quota exhaustion (`ERROR: You've hit your usage limit ... try again at Dec 10th, 2026 3:54 PM`). Re-run `.\scripts\codex_fallback.ps1 exec --skip-git-repo-check ...` once Codex quota resets.
