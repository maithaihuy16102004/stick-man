# Tọa Độ Xưa — motion reference for VEBAY

Reviewed public 720×1280/60 fps samples (analysis only):

- `dMzkjHfx1gU` — Vietnam FIR and air routes.
- `cxQ1bsZW9Aw` — Biển Hồ T’Nưng / Pleiku.
- `LwRuQmywIMU` — Đa Nhim hydropower.

## Reusable editorial findings

1. The geographic approach resolves in roughly 2–3 seconds. The camera then
   holds or drifts subtly while the content layers carry the explanation.
2. A static map is not rescued by continuous zoom. Borders, polygons, routes,
   measurements, archive imagery and diagrams enter as coordinated beats.
3. Close regional frames are shown only after detailed imagery is ready. A
   parent tile must not be captured and enlarged as if it were final detail.
4. The opening globe fills the vertical composition. Empty black space is a
   deliberate margin, not the majority of the frame.
5. Persistent geographic state matters: the selected territory remains clear
   while later routes and evidence build on it instead of resetting the map.

## Engine policy derived from the review

- Default globe-to-region travel window: 3%–32% of a shot, overridable by
  episode data.
- Interpolate camera range in logarithmic space with eased velocity.
- Warm descendant imagery at bounded LOD checkpoints before capture.
- Reserve the post-travel hold for narrative animation and slight drift only.
- Keep this policy episode-agnostic; episode coordinates and timings remain in
  the episode timeline.

These observations describe visible editing behaviour. They do not claim
knowledge of the channel's private software or production workflow.
