import pathlib

def replace(path, old, new, count=1):
    p = pathlib.Path(path)
    text = p.read_text()
    assert text.count(old) == count, (path, text.count(old), old[:80])
    p.write_text(text.replace(old, new))

PS = "ai_clip_studio/prop_system.py"
PR = "ai_clip_studio/product_renderer.py"
CA = "ai_clip_studio/contact_audit.py"

# 1. prop_system: shared footprint table + accessor.
replace(PS,
"""def geometry_for_prop(prop, *, H=None, state=None, **overrides):""",
"""# Drawn footprints for semantic geometry kinds (round 1). Every
# geometry kind used to squeeze into one 76x50 box: a trident spec
# 110x258px scaled to 0.19x and drew 21x50px with a ~1px shaft --
# present in telemetry, invisible on screen. Long-handled props get
# a tall footprint so they read at the scale of the characters
# holding them; compact kinds keep 76x50 (the bolt reads through its
# gold fill + glow and stays untouched, as do its verified
# measurements). The renderer (_draw_prop defaults) and the contact
# audit (_spec_shapes) share this table: one source of truth for the
# drawn size, so audit geometry never desyncs from the frame.
DEFAULT_GEOMETRY_FOOTPRINT = (76.0, 50.0)
GEOMETRY_FOOTPRINTS = {
    "trident": (76.0, 170.0),
    "staff": (76.0, 170.0),
    "sword": (76.0, 170.0),
    "hammer": (110.0, 110.0),
}


def geometry_footprint(kind):
    \"\"\"(width, height) footprint a geometry kind draws at by default.\"\"\"
    return GEOMETRY_FOOTPRINTS.get(str(kind or "").strip().lower(),
                                    DEFAULT_GEOMETRY_FOOTPRINT)


def geometry_for_prop(prop, *, H=None, state=None, **overrides):""")

# 2. Renderer: import the accessor.
replace(PR,
"""from .prop_system import (
    PropStateMachine, SemanticPropTracker, geometry_for_prop)""",
"""from .prop_system import (
    PropStateMachine, SemanticPropTracker, geometry_for_prop,
    geometry_footprint)""")

# 3. Renderer: _draw_prop defaults to the kind footprint.
replace(PR,
"""def _draw_prop(draw, x, y, kind="wallet", w=76, h=50, open_u=0.0,
               tip=None):""",
"""def _draw_prop(draw, x, y, kind="wallet", w=None, h=None, open_u=0.0,
               tip=None):""")
replace(PR,
"""    ``w``/``h`` are the wallet-scale footprint; other kinds scale
    from the same footprint so every prop reads at the same size.""",
"""    ``w``/``h`` default to the kind's footprint (geometry_footprint:
    long-handled props draw tall, everything else 76x50); explicit
    values (the insert card) always win.""")
replace(PR,
"""    kind = str(kind or "wallet").strip().lower()
    if kind not in PROP_KINDS:
        kind = "generic"
    if kind in _GEOMETRY_PROP_KINDS:""",
"""    kind = str(kind or "wallet").strip().lower()
    if kind not in PROP_KINDS:
        kind = "generic"
    if w is None or h is None:
        _fw, _fh = geometry_footprint(kind)
        if w is None:
            w = _fw
        if h is None:
            h = _fh
    if kind in _GEOMETRY_PROP_KINDS:""")

# 4. Audit: _spec_shapes uses the same footprint table.
replace(CA,
"""from .prop_system import geometry_for_prop""",
"""from .prop_system import geometry_for_prop, geometry_footprint""")
replace(CA,
"""    \"\"\"Mapped-shape helpers for one geometry kind, in the same
    construction the renderer uses (natural size -> (76, 50)
    footprint, grip contact at the origin). Returns (polygons,
    polylines, rects, bbox) in footprint-local coords with the
    grip point at (0, 0).\"\"\"
    spec = geometry_for_prop(
        {"kind": kind, "length_px": 200.0, "size_px": 170.0})
    x0, y0, x1, y1 = spec["bbox"]
    bw, bh = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    scale = min(FOOTPRINT_W / bw, FOOTPRINT_H / bh)""",
"""    \"\"\"Mapped-shape helpers for one geometry kind, in the same
    construction the renderer uses (natural size -> the kind's
    geometry_footprint, grip contact at the origin). Returns
    (polygons, polylines, rects, bbox) in footprint-local coords
    with the grip point at (0, 0).\"\"\"
    spec = geometry_for_prop(
        {"kind": kind, "length_px": 200.0, "size_px": 170.0})
    x0, y0, x1, y1 = spec["bbox"]
    bw, bh = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    _fw, _fh = geometry_footprint(kind)
    scale = min(_fw / bw, _fh / bh)""")

print("OK: footprint edits applied")
