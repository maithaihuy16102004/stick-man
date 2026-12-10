# VEBAY professional map motion design

This document records global renderer rules. It is not episode logic.

## Evidence reviewed

- Cesium `BillboardGraphics`: billboard width/height are screen pixels;
  `scaleByDistance`, `pixelOffsetScaleByDistance`, depth testing and distance
  visibility are native controls.
  <https://cesium.com/downloads/cesiumjs/releases/1.89/Build/Documentation/BillboardGraphics.html>
- Mapbox symbol layers: icons and labels are first-class map layers and
  `icon-size` changes the rendered pixel size.
  <https://docs.mapbox.com/style-spec/reference/layers/>
- Adobe write-on/Trim Paths: the visible stroke end and the moving subject
  must share the same progress value rather than animating independently.
  <https://www.youtube.com/watch?v=ETitVEP9Yac>
- Eye-tracking research on animated cartographic symbols: shape and movement
  type jointly affect visual search; motion velocity is a meaningful
  preattentive variable.
  <https://pmc.ncbi.nlm.nih.gov/articles/PMC10875601/>

## Global production rules

1. A scripted route is a three-part visual sentence: origin, moving entity,
   and destination. Missing any one part fails preview approval.
2. The moving entity and trim-path end use one normalized progress value.
   A route may never appear fully drawn at the first visible frame unless the
   script explicitly requests a pre-existing network.
3. Aircraft, ships, logistics vehicles and units use screen-space symbols.
   Effective symbol size targets roughly 50–64 px on a portrait master, with
   a dark figure/ground halo and a small distance-dependent scale adjustment.
4. One to four trailing pulses may reinforce direction. Pulses trail the
   vehicle; they never run ahead of the trim path.
5. Route color encodes semantics consistently: cyan for flight, warm amber for
   maritime flow. A dark underlay protects contrast over snow, clouds and sea.
6. The camera establishes the geographic frame, then holds or performs only a
   motivated route-follow drift. Camera zoom is not a substitute for route
   animation.
7. Preview selection prioritizes shots containing moving route entities. A
   flag-only or globe-only preview cannot approve a production containing
   aircraft, ships or ground movement.
8. Geography remains authoritative: the sidecar owns WGS84 points and source
   provenance; the compiler owns presentation timing. Merging one must never
   erase the other.

## QA evidence required before delivery

- Contact sheet sampled through the whole shot.
- Full-resolution frames during aircraft and ship movement.
- Timeline contains `reveal_shot`, `reveal_start`, `reveal_end`,
  `marker_kind`, and `head_marker` for each moving route.
- Geographic integrity report passes.
- Final media passes CFR, sync, black-frame and loudness gates.
- Artistic review must not be represented as release-ready when it says
  `REVISE`.
