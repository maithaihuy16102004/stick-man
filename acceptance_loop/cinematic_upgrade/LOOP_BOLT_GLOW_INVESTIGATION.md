# LOOP INVESTIGATION — Bolt readability + glow wash (2026-11-13, read-only)

## Observed (production frames, job req_a15b3f41660e, shots 62)

- The two-pass crop now centers the bolt in hand (framing fixed).
- The bolt reads as a SMALL DARK blob with a thin yellow zigzag, not a
  bright lightning bolt. The golden glow washes the frame at the
  insert's ~3.4x crop zoom (worst on the last frame).

## Facts from the code

1. Bolt core is NOT dark by design: `_bolt_spec` core slot fill is
   gold-emissive base (232, 190, 60); halo slot is the emissive color.
   The dark appearance must come from the DRAW, not the spec colors:
   - `_draw_geometry_prop` draws every polygon with an INK outline
     width=3, unscaled. The bolt spec (length 200) scales to the
     76x50 default footprint at 0.25x, so a 3px outline is
     proportionally 12px at spec scale — the outline dominates the
     thin zigzag ribbon.
   - The grip-finger repaint draws dark finger strokes OVER the prop
     at the grip point (by design: fingers wrap the shaft). At this
     size the fingers cover much of the bolt's middle.
   - The footprint is kind-blind: every machine draw uses w=76,h=50.
     The bolt's bbox is tall (length 200), so it renders ~50px tall
     and ~15-20px wide in staging pixels.
2. Glow is painted PRE-crop on the staging image
   (`paint_energy_glow`: 48-ring radial gradient, peak alpha
   0.55*intensity, radius intensity-scaled from the record). The
   insert crop zoom magnifies the halo ~3.4x, hence the wash. The
   glow record's radius is produced by the state machine in pixel
   space; the crop scale is not known at paint time for deferred
   (insert) shots.

## Fix candidates (NOT yet implemented — needs an experiment)

- A. Kind-aware footprints: taller footprint for the bolt (and other
  tall kinds) so the zigzag reads at staging size. Risk: oversized
  bolt in full-frame shots — measure both framings first.
- B. Scale the polygon outline width with the footprint scale
  (e.g. max(1, round(3*scale))) so thin geometry keeps its fill
  visible at small sizes. General rule, affects all geometry kinds
  — needs a geometry-sheet re-check.
- C. Glow: scale radius/alpha by 1/crop-scale for cropped shots
  (screen-space-constant halo), or paint the glow post-crop for
  deferred inserts. Needs care: the freeze happens in the loop for
  inserts, after _build_frame paints the glow.
- D. Reduce global glow peak alpha — REJECTED as a first move: it
  would dim the full-frame forge glow that reads well.

## Next step

Build a small proof: render the bolt at 3 footprint sizes x 2 outline
widths on a still, plus the same insert shot, and compare side by
side. Do NOT change the catalog colors — the spec colors are correct;
the draw/scale path is the suspect.
