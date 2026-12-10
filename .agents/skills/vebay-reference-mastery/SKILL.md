---
name: vebay-reference-mastery
description: Reference-channel cinematography, motion design, sound design, and surpass-reference blueprint synthesizing @GeoGlobeTales, @VaryKhamPha, and @MapMath for VEBAY.
---

# VEBAY Reference Mastery & Surpass Blueprint

Synthesizes observed craft from `@GeoGlobeTales`, `@VaryKhamPha`, `@MapMath` (plus comparative reference evidence in `docs/GEOGLOBETALES_REFERENCE_STUDY.md`, `docs/FIVE_CHANNELS_EDIT_STUDY_2026-12-03.md`, `docs/VEBAY_18_ART_DIRECTION_PLAYBOOK.md`, and `docs/PROFESSIONAL_MAP_MOTION_DESIGN.md`) into VEBAY's unified cinema documentary standard.

## 1. Pillar Matrix: What Each Reference Channel Does Best & How VEBAY Surpasses It

| Dimension | @GeoGlobeTales | @VaryKhamPha | @MapMath | VEBAY 20.0 Surpass Standard |
|---|---|---|---|---|
| **Map & Camera** | Pitched 3D globe/relief, scale cuts, persistent political states | Fast kinetic regional dives, textured atmosphere, dramatic zooms | Clean dark high-contrast thematic base for rapid quantitative focus | Real NASA GIBS shaded relief & bathymetry (`no overzoom`) + motivated `-58°..-76°` 3D tilt + `>= 2.0x` scale dive on chokepoints |
| **Routes & Rivers** | Organic vector paths revealed ahead of historical movement | Energetic glowing directional lines with punchy highlights | Bold high-contrast comparative arcs & vectors | Chaikin-smoothed organic splines + dual-layer dark underlay + luminous tapering comet trail + downstream flow pulses |
| **Vehicles & Entities** | Ships/planes clearly follow write-on progress (`1:1`) | Expressive cut-ins and crisp screen-space silhouettes | Clean abstract tokens when math dominates | Large legible SVG ships (multi-container hull + foamy V-wake), planes (swept wings + contrails), satellites (gold arrays + telemetry pulse), zero opaque backing circle |
| **Typography & Data** | Minimal editorial labels & date pins anchored to geography | Big hook numerals (`0–3s`), high-contrast kinetic callouts | Equal-area math, live count-ups, side-by-side spatial comparisons | Box-free `editorial_stat_hero` with eased count-up settling to authoritative figure, radial scrim, WCAG `>= 7.0`, zero redundant stat duplication |
| **Cutaways & Photos** | Magnifying/cutout inserts tied to terrain | Illustrated explainers & archival inserts timed to clause pivots | Geometric cross-sections & scale diagrams | Frosted Gaussian-blurred glassmorphic cutaway stages (`0%` underlying map label bleed), hairline top/bottom glow accents, smooth sky-graded perimeter-feathered `editorial_masked` documentary photography |
| **Voice & Sound** | Clean AI narration + sparse entity accents | Fast expressive Vietnamese hook pacing + risers + whip transitions | Precision ticks, clean pops, restrained music bed | Mandatory expressive **Hải Đăng (`VieNeuAI`)** (hook/dramatic/mechanism/finale beat shaping + broadcast EQ), 3-layer spatial SFX carved at `2.4 kHz` (`sfx_to_vo <= -12 dB`), closed-loop stereo `-14.0 LUFS` |

## 2. Architectural Guardrails (Non-Negotiable)

- Keep ALL visual/audio capabilities generic and data-driven inside `engine/`, `presets/vebay_master.json`, `build_episode.py`, and `engine/cinematic_earth_web/runtime.js` — never hardcode episode topics or coordinates into engine source.
- Suppress overlapping Cesium point labels (`markers` / `beaconCore`) smoothly whenever a center-stage diagram or photo occupies mid-frame, and blur the frosted stage backdrop behind diagrams so underlying terrain stays atmospheric while text never bleeds through.
- Pair every visual transition with matched audio spacing (`J-cut` speech overlap `0.14s`, min SFX gap `2.6s`, `duck_under_voice: true`) and enforce real spoken **Hải Đăng** provenance (`VOICE_IDENTITY_HAIDANG`).
