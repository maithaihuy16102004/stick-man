# Generalized hybrid animation engine

The target is a local, data-driven 2D character × 3D scene × Motion Canvas pipeline. Episode-specific story, art, camera, motion, audio and format belong in `episodes/<ID>/script.json` (or a strict Markdown equivalent), never in renderer source. Both 1080×1920 at 9:16 and 1920×1080 at 16:9 are supported. Preserve original character identity and asset provenance.

Production order: compile and validate script; resolve character sheet and assets; synthesize or validate actual spoken WAV; lock contiguous shot frames to measured WAV duration; render character, 3D scene and graphics; mix voice, licensed/approved SFX and music; verify encoded media with `ffprobe` and inspect representative frames. No debug labels in final frames.

Do not call generated tones a Vietnamese voice. If the requested script, sheet, voice capability, rights, or render path is missing, fail with the exact missing dependency. Existing `ai_clip_studio` and `pipeline` code may be reused after verification; do not silently substitute a benchmark renderer for a Motion Canvas export.

`EP_056` is an acceptance input, not engine logic. Never fabricate its script or character sheet. Keep per-episode source, generated assets, manifests, revisions, and final video within `episodes/<ID>/`.

## Mandatory Full-HD map sharpness invariant

Gemini Tasks and Studio final prompts load [the local V6.4 contract](docs/PHAT_BAY_V6_4.md). Final duration is 90–150 seconds, default 120 seconds. Use Fenrir Vietnamese narration and Esri World Imagery throughout.

The [Phất Bậy V6.4 rules](https://docs.google.com/document/d/1uWADatInG4mBTNOEUsh_9-PBLscWBs_rK3KJ5w150g0/edit) govern VEBAY production. Use native Esri World Imagery for the global texture, regional drapes and close-ups, with `hillshade_strength = 0.0`. Reproject the z5 Web Mercator tiles for the globe. Represent latitudes outside tile coverage as no data. Use native regional tiles as the camera descends, including z7, z9, z11, z13, z15 and finer detail up to z17 as needed. Preserve `min_texel_to_pixel_ratio >= 1.0`, 4:4:4 mosaics, 1.35× supersampling for the 2.5D homography, four trilinear globe mip levels, subpixel limb antialiasing and CAS sharpening. Check global, regional and close-up frames on the same camera journey.

## Codex workflow for every VEBAY chat

At the start of each chat, read and apply `.codex-plugin/skills/using-superpowers/SKILL.md` and `.agents/skills/caveman/SKILL.md`. Use the relevant Superpowers process for the task and Caveman's concise Vietnamese response style until the user turns that style off. Keep all technical facts, media evidence, and explicit user requirements. The global Codex setup is reproducible with `scripts/install_codex_workflows.ps1`; this repository policy remains available when the Codex account changes.
