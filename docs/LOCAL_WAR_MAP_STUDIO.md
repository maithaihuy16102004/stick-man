# Local War Map Studio

The map system is reusable local infrastructure. A Korea, Europe, Vietnam or
fictional script is input data; no conflict, country, character, route or
attack is hard-coded into renderer source.

## Ownership

| Layer | Owner |
|---|---|
| Physical Earth imagery | NASA Blue Marble raster |
| Country borders | Natural Earth 1:10m or a job-supplied sourced GeoJSON |
| Globe, routes, fronts, zones, top-down vehicles | Pillow/numpy map compositor |
| Stick characters | repository stickman library |
| Stations, streets, rooms, battlefield sets | Blender |
| Transitions, captions, final graphics | frame editorial engine / Motion Canvas / FFmpeg |

Blender must not draw map geography. NASA imagery must not be described as a
political-border source.

## Drop-in local workflow

```powershell
python local_map_studio.py doctor
python local_map_studio.py compile --script D:\my-job\script.md `
  --map-data D:\my-job\map_data.json `
  --output D:\my-job\compiled_map_plan.json --strict
python local_map_studio.py sample --output D:\my-job\map_engine_review
```

`compile` reads the supplied Markdown without changing it. It produces a data
plan, not an episode-specific renderer. If a script asks for a border, attack,
aircraft, bomb, tank, troop advance, captured area, front or damage radius
without sourced coordinates, strict mode stops and prints the exact missing
`map_data.events.SHOT_XX.<primitive>` dependency.

## `map_data.json`

```json
{
  "sources": [{
    "id": "operation_source",
    "url": "https://authoritative.example/report",
    "retrieved": "YYYY-MM-DD",
    "license": "usage decision recorded here"
  }],
  "events": {
    "SHOT_03": {
      "aircraft_fly": {
        "fact_status": "hypothetical",
        "path": [[127.1, 39.1], [128.0, 38.4]],
        "source_id": null
      },
      "bomb_drop": {
        "fact_status": "hypothetical",
        "target": [127.7, 38.5],
        "source_id": null
      }
    }
  }
}
```

Allowed `fact_status` values:

- `historical`: requires a source link or citation;
- `hypothetical`: visibly described as a scenario, never as a real event;
- `illustrative`: schematic explanation, never a surveyed movement.

## Map animation primitives

- Camera: `reveal`, `zoom_in`, `zoom_out`, `pan`, `hold`.
- Geography: `highlight`, `reveal_boundary`, `route_draw`, `front_advance`.
- Events: `event_pulse`, `warning_pulse`, `expand`, `flash`, `ripple`,
  `dim_lights`.
- Military: `aircraft_fly`, `bomb_drop`, `tank_advance`, `troops_spread`,
  `territory_capture`.

Military equipment is not built from photographed side-view stickers. The
local renderer draws a coherent top-down vector set for `tank`, `apc`,
`rocket_artillery`, `artillery`, `aircraft`, `helicopter` and `warship`.
Tracks, wheels, launcher tubes, decks, turrets, rotors and contact shadows are
drawn at high resolution and downsampled. Every design points east in source
space, then rotates continuously to the tangent of its Catmull-Rom path.
Helicopter rotors use `animation_phase` and therefore animate at the map's
60fps clock.

```json
{
  "id": "unit_01",
  "kind": "rocket_artillery",
  "path": [[126.0, 40.3], [126.7, 38.3]],
  "progress_t": 0.5,
  "fact_status": "hypothetical",
  "lod": "topdown",
  "asset_width": 180,
  "body_color": [72, 92, 64],
  "accent_color": [246, 194, 72]
}
```

`lod: auto` keeps a compact tactical silhouette at continental/world scale and
switches to the detailed top-down design for a regional crop. `lod: topdown`
forces the detailed asset. `design` may select a registered design without
putting episode-specific drawing code in the renderer.

### Optional 3D equipment sprites

Blender remains forbidden for map geography, terrain, cities and battle
scenes. It may be used offline to render transparent, near-top-down sprites
for exactly three equipment kinds: `tank`, `aircraft`, and `ship`. The map
compositor remains the production renderer and places those sprites at real
geographic coordinates.

Generate the reusable episode-local assets:

```powershell
python -c "from pathlib import Path; from engine.equipment_sprite_assets import build_equipment_library; build_equipment_library(Path(r'episodes/EP_ID/assets/equipment_3d'))"
```

Then reference the generated PNG and immutable hash from episode data:

```json
{
  "id": "asset_tank_01",
  "kind": "tank",
  "fact_status": "illustrative",
  "lod": "3d_sprite",
  "sprite_path": "assets/equipment_3d/tank_3d.png",
  "sprite_sha256": "<sha256 from assets/equipment_3d/manifest.json>",
  "path": [[126.0, 40.3], [126.7, 38.3]],
  "reveal_shot": "SHOT_03",
  "asset_width": 150
}
```

Production validation rejects missing files, hash drift, path escape, and any
3D kind outside the three-item allowlist. A generic generated sprite is an
illustration, not evidence that a specific historical model was present. A
historical use therefore still requires episode-level sourcing and review.

Routes use Catmull-Rom interpolation through authored points and reveal by arc
length. Territory spread uses a feathered distance field inside an authored
polygon; it cannot create or enlarge that polygon itself.

The map animation clock is always evaluated at 60fps. Because one MP4 cannot
switch frame rate between shots, any job containing map shots is promoted to a
constant 60fps delivery. The plan retains `requested_fps` and records the
override reason instead of silently claiming that a 30fps export is 60fps.

## Quality policy

- Archive the NASA 21600×10800 master and its hash.
- Use the job-local master or an explicitly declared proxy.
- Use Natural Earth 10m vectors for regional closeups; review worldview and
  disputed-boundary policy per job.
- Render graphics at 2× when practical and downsample with Lanczos.
- Keep borders, labels and icons vector-sharp at final delivery size.
- Never mix side-view equipment with a top-down map camera. Equipment heading
  must follow the path tangent; visually inspect the first, middle and final
  animation frames.
- Reject missing provenance, checksum mismatch, invalid lat/lon, broken
  framing, unsupported motion, unsourced historical movement and modern
  borders presented as historical.
- Inspect a chronological contact sheet and representative full-resolution
  frames; an encoded MP4 alone is not visual approval.

## Editorial system

The separate edited-frame cache supports `match_cut`, `whip_pan`,
`speed_ramp`, `masking`, `hard_cut` and `freeze_frame`. `audio_cut: j_cut` can
lead the next spoken WAV by an explicit `j_cut_sec`. `l_cut` preserves the
previous ambience/tail; it does not stretch narration.

## SFX and meme assets

`library/audio/original_sfx/` contains deterministic procedural transition,
impact, alert and designed vehicle cues. They contain no speech and are not
claimed to be recordings of real vehicles or weapons. A job may replace them
with a licensed recording and must retain URL, author, license and SHA-256.

`library/memes/original/` contains original graphic reaction templates. It
does not clone YouTube, film, anime or game footage. Scraped catalog entries
without asset-specific rights are not production-ready. Meme density is a
maximum of one contextual insert every 15–20 seconds, never a quota; important
combat, civilian harm and emotional climaxes veto comedy.

## Captions

`engine/viral_captions.py` aligns real spoken WAV with local Faster-Whisper and
generates single-line ASS word highlighting. If Faster-Whisper is absent it
fails with the exact dependency or accepts supplied reviewed timestamps.
Automatic grouping is marked `semantic_review: PENDING`.

No generated tone is called Vietnamese narration. Production requires real
spoken WAV measured before final shot timing.

## Local visual evidence

```powershell
python -m engine.render_topdown_military_samples --output output\topdown_military_samples
python -m engine.render_war_motion_clip --output output\topdown_war_motion_60fps --seconds 1
python -m engine.render_equipment_map_preview --episode episodes\EP_EQUIPMENT_SPRITE_ACCEPTANCE --seconds 2
python -m engine.equipment_story_renderer --episode episodes\EP_EQUIPMENT_STORY_ACCEPTANCE
```

The equipment-story acceptance renderer reads all geography, event timing,
labels, overlays, flags, source records, audio cues and routes from the
episode-local `story.json`. Map equipment is hard-limited to 14% of delivery
width and to the three approved 3D sprite classes. Regional NASA proxies keep
60fps local rendering practical while retaining explicit geographic bounds;
the globe proxy remains a world projection derived from the same locked NASA
master.

The first command produces seven full-resolution frames plus a contact sheet.
The second produces a real encoded 60fps MP4 and an `ffprobe` audit report.
