# Production readiness audit

Audit date: 2026-11-26. The scan covered episode scripts, packages, manifests, audio, character-related files, Blender projects, encoded outputs and reports. A file count alone is not treated as production readiness; encoded outputs were probed and source packages were opened.

| Episode | Verified assets | Encoded output | Readiness decision |
|---|---|---|---|
| `EP_056` | Two script forms, character registry/sprite-related files, three WAV files, four Blender files | 10.00 s prototype/final-named MP4 | **Regression/smoke only.** No Motion Canvas production package or production manifest. The 10 s duration is valid only under an explicitly non-release profile; it is not evidence of a completed Shorts release. |
| `EP_ACCEPT_ANIM` | Script, six WAV files, character-related file, Blender scene | 14.00 s prototype | **Regression fixture.** No production package or manifest. |
| `EP_ACCEPT_CINE` | Script, eleven WAV files, character-related file, Blender scene | 12.00 s prototype | **Regression fixture.** No production package or manifest. |
| `EP_TEST_GENERIC` | Script, three WAV files, character-related file, Blender scene | 3.00 s prototype | **Smoke test.** Deliberately too small to represent a release. |
| `EP_VISUAL_2_0` | Script, ten WAV files, three character-related files, Blender scene | 10.00 s prototype | **Regression fixture.** No production package or manifest. |
| `EP_VISUAL_ACCEPTANCE` | Script, nine WAV files, character-related file, Blender scene | 8.00 s prototype | **Visual regression fixture.** No production package or manifest. |
| `EP_ODEONSPLATZ_1914` | Strict `script.json`, 30 KB Motion Canvas package with six contiguous shots, actor DNA/performance cues, 26.5 s VieNeu narration/mix, data-driven Blender architecture/camera package, Blender project and render frames, measured audio report | Production render in progress during audit | **Highest production readiness.** It is the only episode with a complete scene package and measured final mix. It was selected from evidence, not by episode ID. Release remains blocked until the official Motion Canvas MP4, manifest hashes, visual review and complete reports exist. |

## Selection rationale

`EP_ODEONSPLATZ_1914` is a 1920×1080, 30 fps, 26.5 s historical explainer profile—not a 45–80 s Shorts profile. Its duration is therefore evaluated against its declared delivery profile. The older short prototypes remain useful inputs for `SMOKE_TEST` and `REGRESSION`, but none has the package, provenance and end-to-end render evidence needed for `PRODUCTION_RELEASE`.

No episode-specific renderer path was accepted as engine logic. Episode story, architecture, camera, actor cues, timing and audio declarations remain inside the episode package; shared Python/TypeScript modules execute them.
