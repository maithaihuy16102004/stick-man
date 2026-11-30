# Local map asset library

This directory is the source cache used to initialise a local map job. A
production job copies the exact selected raster/vector files and provenance
into its own folder; renderers do not fetch mutable internet data at render
time.

- `nasa/`: NASA Blue Marble January 2004 physical imagery. It does not contain
  political borders.
- `natural_earth/`: Natural Earth 1:10m country polygons for regional closeups.
  Its default dataset follows Natural Earth's de facto worldview. A disputed
  boundary or jurisdiction-sensitive video must select and document the
  appropriate point-of-view dataset instead of silently using the default.

Historical borders, front lines, military movements and damage areas are not
derived from either source. They require a job-local sourced dataset or an
explicit `hypothetical`/`illustrative` classification.
