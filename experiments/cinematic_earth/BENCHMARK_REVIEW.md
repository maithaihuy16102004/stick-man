# VEBAY Cinematic Earth — Test A review

## Scope

This is an isolated renderer benchmark. It does not replace the production
renderer. The production switch remains blocked until the geographic overlay
and camera-continuity tests also pass.

## Reference observations

The following GeoGlobeTales Shorts were inspected directly on 2026-12-02:

- `How a Tiny Island Got Richer Than the USA` — the map stays as the visual
  base while a large entity label, satellite evidence and captions carry the
  narrative beat.
- `Longest Flight in the World vs Shortest Flight` — route, endpoints, plane
  icon and distance values form one coordinated motion system. Camera movement
  supports those objects; it is not the only animation.

These observations describe visible editing only. They do not claim which
software or renderer the channel uses.

## Implemented motion grammar

- 18-degree apparent Earth rotation over five seconds with smootherstep
  acceleration and deceleration.
- Independent restrained 3-degree camera orbit plus a shallow dolly.
- One continuous geocentric camera; no shot reset and no raster-scale zoom.
- Camera-relative grazing key light to preserve a soft terminator while the
  Earth turns.
- NASA/GSFC SVS 8192 x 4096 Earth-and-cloud raster with a recorded checksum and
  credit in `assets/source.json`.

Cesium keeps WGS84 geometry fixed. The apparent planet spin is therefore
implemented as a longitude-relative camera transform, rather than rotating the
globe object and detaching future borders, routes and GeoJSON from the Earth.

## Render evidence

- Output: `output/test_a_cesium_earth_5s.mp4`
- Contact sheet: `output/test_a_cesium_contact.jpg`
- Technical target: 720 x 1280, 60 fps, 300 contiguous frames, 5.0 seconds.
- Baseline: `output/test_a_pillow_baseline_5s.mp4`

## Visual review

Pass:

- Earth rotation is visible across the sampled frames.
- The first frame contains a fully resident globe; there is no black startup
  frame.
- The globe fills the vertical composition without cropping its limb.
- No hard synthetic blue halo or bloom clipping is present.
- Continents, oceans and cloud bands remain readable during the move.

Still open before production integration:

- Test B must prove that borders, country fill and flag anchoring remain locked
  to the surface throughout the same camera move.
- Test C must prove that route trim paths and moving objects follow WGS84
  geometry without sliding or crossing the rear hemisphere.
- The 1080 x 1920 final profile must be rendered only after the 720 x 1280
  motion tests are artistically accepted.

## Decision

Continue with CesiumJS for Test B. Do not replace the production renderer yet.
The visual result and real ellipsoid camera are materially more suitable for
the requested cinematic Earth workflow than the legacy Pillow sphere, but the
geographic overlay contract is not yet proven.

## Test B/C update

`output/test_bc_globe_flyto_route_8s.mp4` now proves the continuous sequence:
Earth rotation -> fly-to -> one country trace/fill -> flag/pins -> geodesic route
trim -> moving vehicle. All target, timing, style and route data live in
`story_config.json`; the renderer has no Norway-specific branch.

The first render exposed a deterministic-export bug: with Cesium's default loop
disabled, `DataSourceDisplay` was not being advanced, so imagery and camera
rendered while geographic entities were absent. The renderer now ticks and
updates the data source on every exported frame. Two visual repair passes then
reduced border glow and simplified only the display stroke to avoid a noisy
fjord coastline. Source geometry and the country fill remain unchanged.

This is a technical/motion proof, not production approval. It still uses one
global 8192-pixel NASA beauty raster; regional delivery must use verified NASA
tile LOD before 1080 x 1920 integration. The route is explicitly schematic and
there is no audio in this isolated visual test.
