# Episode-agnostic video engine

Run `python build_episode.py --episode <ID>`. The ID names a folder under `episodes/`.
The entry point writes `episode_timeline.json`, checks required assets, renders a
Blender frame for every timeline frame, composites characters and graphics,
then encodes a prototype MP4 with FFmpeg. `--audit` writes the timeline and
asset audit without rendering.

## Episode input

```text
episodes/<ID>/
  script.md
  episode_config.json
  characters/<CHARACTER_ID>.png
  characters/<CHARACTER_ID>/<ACTION>.png   # optional pose library
  audio/SHOT_01.wav
  audio/sfx/<SFX_NAME>.wav       # only when declared by a shot
  audio/bgm.wav                  # only when configured
```

`script.md` needs `EPISODE_ID`, `FORMAT`, `FPS`, `SCENE_TYPE`, and contiguous
`SHOT NN — mm:ss–mm:ss` sections. Each shot contains `VOICE`, `HÌNH ẢNH`,
`POPUP`, `SFX`, `MOTION RULE`, and `CAMERA RULE` fields. Character IDs are
detected in `HÌNH ẢNH` from the filenames in `characters/`; `CHARACTERS` may
list them explicitly. The parser never writes episode content to engine code.

`episode_config.json` supplies the scene palette, geometry, camera, lights,
character placement, overlay definitions, render scale, optional BGM and SFX
offsets. Geometry templates are `planetary_cutaway`, `urban_street_parallax`,
`void_stage_explainer`, `science_laboratory`, `indoor_room`, `historical_set`,
`battlefield`, `space_station`, and `map_studio_stage`. Overlay templates are `kinetic_popup`,
`switch_panel`, `force_vectors`, and `split_screen_chart`.

## Character and environment ownership

Production episodes use `character_render_mode: STICKMAN_LIBRARY`. Blender owns
the environment, props, light, camera and projected ground anchors. It does not
create character meshes. The compositor draws the articulated character through
`ai_clip_studio.animation.character_art.draw_character_v4`, using the episode's
identity data for silhouette, hair, costume and palette.

Blender metadata supplies camera-relative `front`, `three_quarter`, `profile` or
`back` view, screen facing, elevation and distance. The stickman renderer uses
those values for viewpoint and scale while keeping both feet on the projected 3D
ground anchor. Expressive actions prefer a readable front or three-quarter face;
locomotion uses profile unless a shot explicitly requests another view.

`BLENDER_3D` character mode is rejected by the scene renderer. It remains only in
legacy source for comparison and is not reachable from the production path.

For a frame-level proof run:

```powershell
python -m engine.render_hybrid_samples episodes/<ID> --frames 15,45,75
```

This writes Blender-only scene frames, composed stickman frames, a contact sheet
and a camera/character audit under `renders/hybrid_library_review/`. It is a
visual preflight, not a Motion Canvas master export.

An optional `actions` map under `episode_config.json` gives each actor a
sorted list of `{at, action, world, target}` events for each shot. `at` is
normalized shot time, `action` selects a PNG in the pose library, `world` is
the actor's ground position in Blender coordinates, and `target` names an
interactive prop. Blender writes a projected ground anchor and prop position
for every frame. The compositor aligns the actor's feet to that anchor,
crossfades poses with anticipation, and adds a contact shadow. The audit
rejects missing poses/targets and jumps in actor world position across shots.

Shot camera entries may set `position`, `end_position`, `target`,
`end_target`, `lens`, and `end_lens`. The scene config can select orthographic
or perspective projection, multiple area lights, textured materials and
`effect_timeline` transitions for prop emission or light energy.

## NASA raster war maps

Map geography is not Blender geometry. `map_studio_stage` contains only the 3D
studio, lights and camera. `scene.map_layer.renderer: NASA_RASTER_WAR_MAP`
loads a provenance-locked equirectangular NASA raster in Pillow, crops it by
longitude/latitude and composites it as a perspective panel over the Blender
stage. The previous `geographic_map_3d` template is not registered in the
production registry.

Each shot declares `framing_start` and `framing_end` for fly-to, zoom-in,
tracking and zoom-out. War graphics are episode data: `routes` draw advance,
retreat or dashed supply arrows; `control_zones` fade in; `front_lines` reveal
along their path; `events` pulse; and `markers` carry place labels. A route is
schematic unless its provenance says otherwise. Physical NASA imagery does not
provide political or historical borders: a war episode requiring borders must
supply a verified dataset for the depicted year.

Compile and render representative evidence with:

```powershell
python build_episode.py --episode <ID> --audit
python -m engine.render_nasa_war_map_samples episodes/<ID> --frames 0,45,90,135
```

The sampler invokes Blender for the stage and Pillow for the NASA map, writes
encoded composite PNG frames and a contact sheet, then verifies the NASA source
hash, absence of Blender map geometry, route progression and zoom-in/out. It
does not claim artistic approval automatically.

## Visual engine 2.0 additions

The `science_laboratory` template now includes floor seams, cable trays,
fixtures and structural layers. Each `scene.props[]` item may choose a
parameterized `model`: `control_console`, `push_button`, `display`, `reactor`
or the compatible default `block`. Set `hero: true` to require an assembled
model with a material; Blender writes `logs/geometry_audit.json`.

For an actor with a transparent `rig_base.png`, set
`scene.character_rigs.<ID>` with normalized `shoulder`, `upper`, `lower`,
`bend`, `stroke` and `ink`. An action with `interaction: "press"` and a
`target` uses a two segment arm solved toward the target's projected contact
surface. A `push_button` moves along its vertical axis after the contact
event. `scene.character_light_id` optionally tints the 2D actor from a
named Blender light. `python -m engine.visual_qa episodes/<ID>` writes a
12 frame contact sheet, shot manifest and measured QA report.

The rig is a screen-space 2D overlay driven by a 3D point. It does not yet
solve 3D occlusion or collisions against the prop body. Visual QA lists
these as manual review requirements.

## Output and limits

Output is `renders/prototype_<N>shots.mp4`, with `logs/asset_audit.json`,
`logs/render.log`, and `logs/ffprobe.json`. The renderer checks exact frame
count, stream presence, resolution and WAV duration. It does not synthesize
missing speech or SFX. BGM is ducked against the voice when configured.

The current character/graphics compositor uses Pillow over Blender frames.
It is a prototype path and is not a Motion Canvas export. The sampled TTS
voice, art and music for a production episode must be supplied and reviewed.
