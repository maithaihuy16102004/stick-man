# VEBAY integrated capability test prompt

Use this prompt through the normal frontend `AI_PRODUCTION_PREVIEW` job. Do not
write a custom renderer or bypass the production pipeline.

## Prompt

Create one new 15-second, 9:16, 60 fps Vietnamese geographic documentary
preview about a **civilian trans-Pacific relief corridor after a hypothetical
island emergency**. The scenario must be clearly labelled `SƠ ĐỒ MINH HỌA` and
must not represent a real military operation.

Research first. Use NASA satellite imagery, sourced country/island boundaries
and episode-local WGS84 geometry with provenance. Request only cleared assets.
Do not invent coordinates, distances, organizations, aircraft models or
historical claims.

### Required visual choreography

1. **0.0–3.2 s — geographic orientation**
   - Large cinematic Earth with little dead space.
   - C2-continuous fly-to toward the researched Pacific island region.
   - No text until the Earth is readable; then reveal a short two-line hook on
     a soft contrast plate.
   - One restrained reveal SFX only.

2. **3.2–6.5 s — identity and route setup**
   - Settle into a continuous full-frame NASA satellite view with no visible
     horizon, tile seam or resolution drop.
   - Trace the sourced territory boundary once; keep it softly illuminated.
   - Reveal a geographically anchored flag badge and location pin without
     collision.
   - Draw the first half of a sourced or explicitly illustrative flight path.

3. **6.5–10.5 s — entity-led explanation**
   - A small aircraft marker follows the already revealed path monotonically;
     never exceed 28 px at 720×1280 preview scale.
   - Add one small ship/logistics marker on a separate maritime route only if
     the researched story justifies it. Preserve screen direction.
   - Route underlay, moving entity, endpoint pulse and one numeric callout must
     behave as one coordinated visual sentence, not four simultaneous effects.
   - Use a quiet movement bed plus one arrival accent; no SFX stacking.

4. **10.5–13.5 s — evidence beat**
   - Show one relevant licensed documentary photograph as a geographic
     side-card with trim-path connector, mask reveal, color matching and subtle
     parallax.
   - Hold the image unobstructed for at least 2 seconds. Do not make it a
     detached rectangular sticker or full-screen slideshow.

5. **13.5–15.0 s — payoff**
   - Return focus to the completed map. Keep boundary, route and destination
     visible; do not remove every overlay.
   - Resolve with one concise Vietnamese conclusion and a restrained final hit.

### Required engine capabilities under test

- Cinematic Earth and NASA GIBS regional imagery.
- Tile guard-band and imagery coverage gate.
- Border trace with persistent state.
- Territory fill with authored alpha.
- Geographic flag anchor.
- Location pin and collision-safe label.
- Flight and shipping route grammar.
- Small aircraft/ship/logistics route entities.
- Route underlay, head pulse and endpoint event.
- Kinetic headline and numeric callout.
- Geographic evidence side-card with connector and parallax.
- Vietnamese TTS using the configured default voice.
- BGM ducking, movement bed, reveal cue and final accent.

### Sound constraints

- Voice remains dominant.
- BGM target: −24 to −28 dB under narration.
- Foreground SFX target: −15 to −20 dB; at most two per shot and at least
  0.75 seconds apart.
- Do not use generic whoosh/pop for every layer.
- Normalize the final preview to −14 to −13 LUFS integrated and below
  −1.0 dBTP true peak.

### Mechanical acceptance

- Exactly 900 frames, 720×1280, 60 fps CFR, 15 seconds.
- Audio and video differ by zero frames at the master clock.
- Zero black/frozen spans, missing tiles, browser errors or text overflow.
- No parent-tile upscale, no visible regional imagery boundary and no black
  globe-horizon wedge after the regional map settles.
- Aircraft/ship markers remain small, legible and on their authored paths.
- Every visible researched asset is present in the compiled schedule.

### Artistic acceptance

- One primary focal layer at a time.
- At least three distinct explanatory methods: geographic animation,
  entity-led route and evidence/data composition.
- Camera motion never substitutes for content animation.
- The final frame retains a clear visual payoff.
- Gemini review must return separate `TECHNICAL_PASS` and `ARTISTIC_REVIEW`;
  a technical pass alone does not authorize publication.

Export the preview MP4, 21-frame contact sheet, fly-to frame strip, camera
velocity report, imagery coverage report, SFX cue report, text-safe-zone
report and visual defect report. If any P0/P1 issue remains, repair and rerun
the same production job before reporting completion.
