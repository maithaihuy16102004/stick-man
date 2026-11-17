# License Verdict — historical-basemaps world_1914.geojson: REJECTED

Date: 2026-11-12 20:56 (+07). Verdict owner: ATLAS (licensing verification).
Evidence: Subagent B, `acceptance_loop/map_research/VERIFICATION_EVIDENCE.md`
(provenance chain, quoted license text, 16-polity accuracy table, geometry
checks). ATLAS independently re-verified the decisive license facts below
against the inspection clone before deciding.

## Dataset

- Repository: https://github.com/aourednik/historical-basemaps
- File: `geojson/world_1914.geojson` (1,324,797 bytes, 177 features)
- HEAD inspected: `4b5039e50d8d2464b065bd76ad6086cd4597108d`
- SHA-256: `5adf01da9a7c25c97d89236a90abe7c79ebe04f9dfe01f0cb975775172ad0caf`

## Verdict: REJECTED for the commercial production path

`verification_status: REJECTED`. The dataset must NOT enter
`assets/maps/` or any commercial production asset library. The
`MissingHistoricalMapData` gate stays in force; the Hitler Ep01
re-render remains correctly blocked on the map scene until a VERIFIED
dataset enters the registry.

## Grounds (either sufficient alone)

### (a) License / provenance unverifiable — DECISIVE

ATLAS independently verified on 2026-11-12:

- The repo `LICENSE` file is the standard unmodified GPL-3.0 text. It
  does not state what it applies to — nothing says it covers the
  geographic data as opposed to the repository's code/scripts.
- Grep of `README.md` + `CONTRIBUTING.md` for license/copyright/public
  domain/creative commons/attribution: ZERO matches. No data-license
  statement exists anywhere in the repo. No per-file header in the
  GeoJSON. No source/license/provenance key in any feature's properties.
- README Credits: the project is "basemaps collected, adapted and
  converted from diverse sources, sometimes only available through the
  wayback machine", including "anonymous students from the ThinkQuest
  Team C006628". No source list, URL, version, or license for any
  underlying source. The license status of the underlying sources is
  unestablished, so no commercial-use / modification / redistribution
  right can be asserted.
- Author's own warning (README, verbatim): "It is __work in progress__:
  verify the maps by comparison to other sources before using in
  academic work."

Per Mai's rule — "Do not assume that a GPL repository automatically
guarantees that every included dataset is correctly licensed. If
licensing cannot be verified, reject the dataset and research another
candidate" — the dataset is rejected. Software licensing (GPL-3.0 text
present) was kept separate from geographical data licensing (no
evidence) throughout.

### (b) Confirmed historical defect

Eastern Thrace: five probe points (Edirne, Edirne-east/west, Thrace
interior, Bosphorus west bank) fall inside the `Bulgaria` polygon,
when the Treaty of Constantinople (29 September 1913, after the Second
Balkan War) restored Eastern Thrace to the Ottoman Empire — confirmed
by two independent references (Wikipedia "Treaty of Constantinople
(1913)" + Springer, İçduygu & Sert, citing Anderson & Hershey 1918).
The file's border reflects the First Balkan War outcome, not the 1914
situation. The author also warns of a 20 km coordinate shift in places.
Geometry must NOT be hand-fixed by inventing borders.

Accuracy otherwise: all 16 required polities present with
period-appropriate names; no modern Germany/Austria/Poland borders;
31/36 first-round probes + 6/6 coastal re-probes correct. The accuracy
picture does not overcome ground (a).

## What could change this verdict

(i) A written statement from the repository author that the GeoJSON
data is released under a named license permitting commercial use,
modification, and redistribution (or a public-domain dedication),
covering the 1914 file specifically; or (ii) identification of the
original source dataset(s) with a verifiable commercial-compatible
license covering the geometries used. Contacting the author requires
Mai's approval (outward communication) — proposed, not acted on.

## Next candidates (research in flight, B2; ATLAS decides each verdict)

1. OpenHistoricalMap (CC0 lead — coverage + license-tag + accuracy
   verification required). 2. Wikimedia "Blank map of Europe 1914.svg"
   (CC BY-SA 2.5, drawing source). 3. REGIS 1870–2020 (dataset license
   unverified). 4. Atlas Pi (provenance unverified; may derive from
   this rejected dataset). See `map_research/NEXT_CANDIDATES_DRAFT.md`.
   No candidate enters the repo until its license is verified.
