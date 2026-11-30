# Generalized hybrid animation engine

The target is a local, data-driven 2D character × 3D scene × Motion Canvas pipeline. Episode-specific story, art, camera, motion, audio and format belong in `episodes/<ID>/script.json` (or a strict Markdown equivalent), never in renderer source. Both 1080×1920 at 9:16 and 1920×1080 at 16:9 are supported. Preserve original character identity and asset provenance.

Production order: compile and validate script; resolve character sheet and assets; synthesize or validate actual spoken WAV; lock contiguous shot frames to measured WAV duration; render character, 3D scene and graphics; mix voice, licensed/approved SFX and music; verify encoded media with `ffprobe` and inspect representative frames. No debug labels in final frames.

Do not call generated tones a Vietnamese voice. If the requested script, sheet, voice capability, rights, or render path is missing, fail with the exact missing dependency. Existing `ai_clip_studio` and `pipeline` code may be reused after verification; do not silently substitute a benchmark renderer for a Motion Canvas export.

`EP_056` is an acceptance input, not engine logic. Never fabricate its script or character sheet. Keep per-episode source, generated assets, manifests, revisions, and final video within `episodes/<ID>/`.
