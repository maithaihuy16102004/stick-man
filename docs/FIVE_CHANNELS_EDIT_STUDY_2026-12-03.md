# VEBAY: five-channel editing study (2026-12-03)

## Method and limits

I inspected two public Shorts from each requested channel, sampling frames at seven-second intervals across each video. Copies under `cache/reference_five_channels/` are private research material and are not production assets. Contact sheets show composition and visual-state changes; they do not establish exact easing curves, cut times, isolated SFX, loudness, TTS model or creators' project software. Those details need playback and audio inspection before stronger claims. This is a ten-video sample, not an exhaustive audit of all uploads.

| Channel | Samples | Visual editing observed | Transfer to VEBAY |
| --- | --- | --- | --- |
| [TooManyTabs / 2MTabs](https://www.youtube.com/@2MTabs/shorts) | [Lake](https://www.youtube.com/shorts/NWKFthd7fSc), [Arctic railway](https://www.youtube.com/shorts/Il6YChMceKY) | Satellite geography changes to an explanatory diorama or historical tableau when the narration changes causal question. Large number and place label occupy distinct moments; water, rail and human-scale objects explain mechanism. | Give each map beat a specific object, diagram or measure. Do not keep moving the camera over an otherwise unchanged map. |
| [Geovexia](https://www.youtube.com/@Geovexia/shorts) | [Netherlands](https://www.youtube.com/shorts/zAqf0y2wk4U), [Sahara scenario](https://www.youtube.com/shorts/-jUiyr5fHoo) | Country fill, date, barrier cross-section and coastline reveal act as separate explanatory states. The hypothetical Sahara clip uses cartoon personification and labeled scenario graphics. | Keep factual and hypothetical geometry explicitly separated; reveal a sourced polygon once, then add relevant infrastructure/metric layers. |
| [Ouranos](https://www.youtube.com/@OuranosSky/shorts) | [Two Earths](https://www.youtube.com/shorts/01Tdc9Fj9X8), [Planet](https://www.youtube.com/shorts/8kO8Xv_y6d0) | Negative space, lighting and one large moving space object carry the story. A change from planet to spacecraft or telescope is a change of visual subject, not merely camera scale. | Use the globe for geographic orientation; resolve to a closer information view. Do not borrow its space-fantasy treatment for factual terrestrial maps. |
| [WhereWhys](https://www.youtube.com/@wherewhys/shorts) | [Storm coast](https://www.youtube.com/shorts/SK7yRtDDgbg), [Elephant railway](https://www.youtube.com/shorts/LszHmD5jfyk) | Satellite fly-in gives way to an explanatory scene, archival image, or action reconstruction. The storm clip includes visible NASA credit. The railway clip shows a route and then animals interacting with the obstacle. | Link evidence imagery to its spoken clause; show archive material long enough to read. A route needs a visible traveller and arrival event. |
| [GeoGlobeTales](https://www.youtube.com/@GeoGlobeTales/shorts) | [Nauru](https://www.youtube.com/shorts/jW0QR07SykY), [UK](https://www.youtube.com/shorts/X4xOSvcREyI) | Nauru alternates island scale, character tableau, documentary imagery and a travel route. UK keeps country shapes and colors stable while flags, dates and symbolic objects explain political change. | Preserve geography across shots; stage one new claim at a time, with map layer, object and text coordinated. |

## Gap against current VEBAY preview

The local 6-second `prototype_1shots.mp4` sampled today is 720×1280 at 60 fps. It has NASA imagery, a cyan route and a headline, but the only visible route traveller is a dot. The authored `map_data.json` calls this route `shipping` and supplies Busan/Bering/Rotterdam endpoint labels, yet `marker_kind` was absent, so the renderer used `arrowhead`. The screen also lacks the comparison and mechanism states requested by later shots; a one-shot preview cannot prove those later states exist. The script-only parser previously gave every popup the same `kinetic_popup` style regardless of count-up and headline rules.

| Priority | Gap | Engine action | Source of truth |
| --- | --- | --- | --- |
| 1 | Ship/aircraft/vehicle becomes a generic point | Choose a route head from authored route `type`; show start and end labels at the appropriate reveal progress | `map_data.json`, no inferred coordinates |
| 2 | One popup style across beats | Select number count-up or headline from authored `MOTION RULE` and `POPUP` | `script.md` |
| 3 | Route line can show through the far side of globe | Let Cesium depth-test the route and traveller | Camera and WGS84 geometry |
| 4 | Preview contract fixed to portrait | Accept both 720×1280 and 1280×720 script previews | Script `FORMAT` |
| 5 | Later beats still require diagrams, evidence image and comparison | Author structured episode data for infographic values, cleared photo, exact image placement and SFX timing; render from that data, then inspect actual MP4 | Script and provenance manifest |

## Script-only design

Production uses one `build_episode.py` path from the Studio UI. `script.md` owns spoken words, shot timing and editorial intent; `map_data.json` owns WGS84 coordinates, source provenance and route semantics; `episode_config.json` owns authored overlay and audio placement. The engine may derive presentation from those authored fields, but it must not invent historical or geographic facts or pull arbitrary media merely to fill a beat. VieNeu remains the local speech synthesizer. No Gemini or OpenRouter planning call belongs in this render path.

The acceptance proof is a Studio-triggered preview and direct inspection of actual frames and audio, then a full export if the preview earns it. A technical pass alone is not an artistic pass.
