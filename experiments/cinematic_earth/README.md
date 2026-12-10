# VEBAY Cinematic Earth benchmark

Isolated renderer experiment. It does not replace the production Pillow map renderer.

```powershell
node experiments/cinematic_earth/render.mjs
```

Test A renders 5 seconds at 720×1280 and 60 fps from the verified local NASA Blue
Marble raster. The browser renderer uses a true Cesium ellipsoid camera, directional
lighting, HDR and atmospheric scattering. Acceptance remains a visual review of the
MP4 and full-size frames; a completed encode is not artistic approval.

`render_story.mjs` is the next data-driven gate. It reads
`story_config.json`, filters the requested country from the shared Natural
Earth dataset, and renders a continuous Earth rotation -> geographic fly-to ->
border/flag/pin -> route/vehicle sequence. Change the configuration and sourced
geometry, not `story.js`, for another episode.
