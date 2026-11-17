# Coverage note — Subagent B: Ep1 SHOT/CAMERA directives → camera poses

Source: `jobs/req_c4f037b79499/scene_package.json`, key
`shot_directives` (17 entries, produced by the V1 adapter from the
17 SHOT/CAMERA blocks of `examples/hitler_ep01_munich_1914.studio.md`).
Neither source file was modified. Poses resolved with
`camera_planner.plan_coverage` (P6 extension).

Full machine-readable accounting: `proofs_B/camera_accounting.json`.
Human-readable table: `proofs_B/camera_accounting.md`.

## Result

- 17/17 directives mapped to a camera pose. 0 errors.
- 4 movement overrides, all documented (requested → STATIC, fixed
  within shot): SC01_SH01 (TRACKING), SC02_SH01 (DOLLY_IN),
  SC03_SH01 (DOLLY_IN), SC06_SH01 (PAN_RIGHT).
- 4 repeated-framing pairs flagged (same pose as the previous shot —
  counts as one angle, not a new one): SC01_SH03, SC04_SH01,
  SC06_SH03, SC06_SH04.
- 1 location override honored: SC05_SH01 → LOC_EUROPE_MAP.
- Frame ranges: NOT filled here — ATLAS fills them at render from
  the timeline (recorded as `frame_range: None` + note per entry).

## Map-location shots (not environments)

- SC02_SH01 (establishing, birds_eye, HISTORICAL_MAP_OVERVIEW) and
  SC05_SH01 (establishing, birds_eye, HISTORICAL_MAP_OVERVIEW +
  location_override LOC_EUROPE_MAP) are MAP shots. They must render
  through `map_renderer.render_map`, not `environment_v2`: the
  environment builder returns `map_deferred` for map-type traits.
  Historical mode currently FAILS LOUDLY (no verified 1914 dataset
  embedded — see `map_historical_failure.txt`); modern mode renders
  with the on-frame label "modern boundaries — not 1914".

## Viewpoint geometry (all poses)

- FOV constant 46°. Non-establishing radius 4.866 (same distance →
  same head size: projected head width 151.1 px at 1080p for all 13
  non-establishing poses, deviation 0.0). Establishing radius 7.5.
- OTS azimuth +28° (counterpart side), SRS azimuth ±18° by srs_side.
- Elevations: eye_level 9.46°, high_angle 32°, birds_eye 62°.

## Staging caveat

Directives carry no character positions. OTS/SRS poses in this note
use documented proof staging (Hitler x=-0.8, soldier x=+0.8). At
render time ATLAS must pass the real staging via the `scene`
argument (`character_positions` / `counterpart_x`); without it,
OTS defaults to the +x side and the subject defaults to (0, 1.2, 0).
