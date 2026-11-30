# War-map editor contract

Use `scene.type: map_studio_stage` and
`scene.map_layer.renderer: NASA_RASTER_WAR_MAP`. Blender owns only the studio,
lighting and camera background. The compositor owns the NASA raster, geographic
crop and every war-map mark. Characters remain `STICKMAN_LIBRARY` overlays.

The full local compiler, transition, SFX, meme, caption and quality contract is
in [LOCAL_WAR_MAP_STUDIO.md](LOCAL_WAR_MAP_STUDIO.md).

## Episode data

- `asset` and `provenance` must stay inside the episode folder. The manifest
  records the exact source URL, credit line, dimensions and SHA-256.
- `shots.<SHOT_ID>.framing_start/end` are equirectangular
  `{lon_min, lon_max, lat_min, lat_max}` bounds. Interpolation creates fly-to,
  pan, zoom-in and zoom-out without renderer changes.
- `routes[]` supports `type: advance|retreat|supply`, lon/lat `points`, color,
  width and `reveal_shot/start/end`. Supply routes render dashed.
- `control_zones[]` accepts a lon/lat polygon and fades by the same reveal
  fields. `front_lines[]` draw progressively. `events[]` pulse during
  `event_shot`. `markers[]` provide map labels and per-shot visibility.
- Set `schematic: true` unless a route comes from a surveyed or documented
  source. Animation timing is not evidence that a historical movement occurred.
- `military_assets[]` uses procedural top-down designs, never side-view photo
  cutouts. Supported `kind` values are `tank`, `apc`, `rocket_artillery`,
  `artillery`, `aircraft`, `helicopter` and `warship`. Use `lod: topdown`,
  `asset_width`, `body_color`, `accent_color`, and optional `animation_phase`.

## Historical accuracy gate

NASA Blue Marble supplies physical surface imagery, not political boundaries.
Do not infer a historical border from the raster and do not show modern borders
as historical. A script about a particular war/year must provide a verified
border/front dataset with source, date, license and accuracy notes. If it is
missing, fail with the exact dependency instead of inventing geometry.

## Evidence command

```powershell
python build_episode.py --episode <ID> --audit
python -m engine.render_nasa_war_map_samples episodes/<ID> --frames 0,45,90,135
```

The report must say `blender_map_geometry_disabled: true`, retain the NASA
source hash and prove both zoom-in and zoom-out. A technical pass still needs
human review of framing, legibility, history and animation rhythm.
