# P9 probe job (NOT a pipeline draft)

Built by probe_build_p9_job.py from real pipeline-function outputs. Line durations are 3.0 s planning estimates (no TTS); no audio mix ran (no audio_plan.json); map shots were not rendered (see the loud failure below); stills only, n_frames are planned counts.

Map-shot loud failure: MissingHistoricalMapData: No verified historical-border dataset is available for year '1914'. Known candidates: CShapes 2.0 (ETH Zürich ICR) (CC BY-NC-SA 4.0 (NonCommercial — needs a license decision before any monetised use), https://icr.ethz.ch/data/cshapes/); historical-basemaps, world_1914.geojson (A. Ourednik) (GPL-3.0; author warns: draft, verify before use, https://github.com/aourednik/historical-basemaps). To render historical mode, supply dataset_path pointing at a verified GeoJSON snapshot plus a provenance dict {dataset, source_url, license, date} and a recorded license decision. Refusing to render modern boundaries as historical.

Shots rendered as stills: 18 of 22 (3 map shots + 1 end card excluded).
