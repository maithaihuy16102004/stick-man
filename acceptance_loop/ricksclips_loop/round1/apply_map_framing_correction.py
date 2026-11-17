"""CORRECTION: the highlights bbox framing went WIDER, not tighter --
the Russian Empire's rings span to +/-180, so the matched bbox
covers the globe. The tight framing is now a window centred on the
highlight centroids (clamped into the base framing), at 60% of the
base span. Exact-match discipline."""
import py_compile
import sys

BASE = "/home/hatch/workspace/agent/"

EDITS = [
    ("ai_clip_studio/map_renderer.py",
     '''def _highlight_framing(features, highlight, pad_deg: float = 1.5):
    """Framing fitting the highlighted features only.

    Returns ``(framing, matched)``: ``matched`` is False (and the
    framing is the all-features auto framing) when no feature
    matches a highlight entry. Name matching mirrors the draw loop
    (properties NAME/name, lowercased)."""
    matched = [f for f in features
               if _feature_name(f).lower() in highlight]
    if not matched:
        return _auto_framing(features, pad_deg), False
    return _auto_framing(matched, pad_deg), True''',
     '''def _highlight_framing(features, highlight, base, zoom: float = 0.6):
    """A tighter framing centred on the highlighted regions.

    Returns ``(framing, matched)``. The window is ``zoom`` times
    the base framing's span, centred on the mean of the matched
    features' largest-ring centroids, clamped inside the base
    framing. Centroids (not polygon bboxes) are used deliberately:
    a transcontinental feature's rings span the globe, so a bbox
    fit goes wider than the full framing instead of tighter. With
    no matched feature the base framing is returned, ``matched``
    False. Name matching mirrors the draw loop (properties
    NAME/name, lowercased)."""
    centers = []
    for feat in features:
        if _feature_name(feat).lower() not in highlight:
            continue
        rings = [ring for ring, _ in _iter_rings(
            feat.get("geometry") or {}) if ring]
        if not rings:
            continue
        clon, clat = _polygon_centroid(max(rings, key=len))
        centers.append((
            min(max(clon, base["lon_min"]), base["lon_max"]),
            min(max(clat, base["lat_min"]), base["lat_max"])))
    if not centers:
        return dict(base), False
    cx = sum(c[0] for c in centers) / len(centers)
    cy = sum(c[1] for c in centers) / len(centers)
    w = (base["lon_max"] - base["lon_min"]) * zoom
    h = (base["lat_max"] - base["lat_min"]) * zoom
    lon_min = min(max(cx - w / 2, base["lon_min"]),
                  base["lon_max"] - w)
    lat_min = min(max(cy - h / 2, base["lat_min"]),
                  base["lat_max"] - h)
    return {"lon_min": lon_min, "lon_max": lon_min + w,
            "lat_min": lat_min, "lat_max": lat_min + h}, True'''),
    ("ai_clip_studio/map_renderer.py",
     '''    # Framing: explicit bounds win; "auto" fits all features;
    # "highlights" (RicksClips loop round 1, D3) fits the
    # highlighted regions so consecutive map shots can alternate
    # full/tight framings by cut. With no matching highlight it
    # falls back to "auto" and the report says so.
    framing = spec.get("framing") or "auto"
    framing_mode = "explicit"
    if framing == "auto":
        framing = _auto_framing(features)
        framing_mode = "auto"
    elif framing == "highlights":
        framing, _matched = _highlight_framing(features, highlight)
        framing_mode = "highlights" if _matched else "auto"
    else:
        framing = dict(framing)
        for key in ("lon_min", "lon_max", "lat_min", "lat_max"):
            if key not in framing:
                raise MapSpecError(f"framing missing {key}")''',
     '''    # Framing: explicit bounds win; "auto" fits all features;
    # "highlights" (RicksClips loop round 1, D3) centres a tighter
    # window on the highlighted regions so consecutive map shots
    # can alternate full/tight framings by cut. The tight window
    # derives from ``base_framing`` (the framing that would
    # otherwise apply) or the auto framing when none is given.
    # With no matching highlight the base framing applies and the
    # report says so.
    requested = spec.get("framing") or "auto"
    framing_mode = "explicit"
    if requested == "highlights":
        base = spec.get("base_framing")
        if base is None:
            base = _auto_framing(features)
            base_mode = "auto"
        else:
            base = dict(base)
            base_mode = "explicit"
        framing, _matched = _highlight_framing(features, highlight,
                                               base)
        if _matched:
            framing_mode = "highlights"
        else:
            framing, framing_mode = base, base_mode
    elif requested == "auto":
        framing = _auto_framing(features)
        framing_mode = "auto"
    else:
        framing = dict(requested)
        for key in ("lon_min", "lon_max", "lat_min", "lat_max"):
            if key not in framing:
                raise MapSpecError(f"framing missing {key}")'''),
    ("ai_clip_studio/product_renderer.py",
     '''    # D3: a planner-assigned tight framing ("highlights") wins
    # over the registry default framing.
    if shot.get("map_framing") == "highlights":
        spec["framing"] = "highlights"''',
     '''    # D3: a planner-assigned tight framing ("highlights") wins
    # over the registry default framing; the default is kept as
    # base_framing so the tight window derives from it.
    if shot.get("map_framing") == "highlights":
        if spec.get("framing"):
            spec["base_framing"] = spec.pop("framing")
        spec["framing"] = "highlights"'''),
]


def main():
    touched = set()
    for rel, old, new in EDITS:
        path = BASE + rel
        text = open(path, encoding="utf-8").read()
        n = text.count(old)
        if n != 1:
            print(f"ABORT: {rel}: match count {n} for {old[:60]!r}")
            sys.exit(1)
        open(path, "w", encoding="utf-8").write(text.replace(old, new))
        touched.add(path)
        print(f"OK {rel}: {old[:50]!r}")
    for path in sorted(touched):
        py_compile.compile(path, doraise=True)
    print("COMPILE_OK", len(touched), "files,", len(EDITS), "edits")


if __name__ == "__main__":
    main()
