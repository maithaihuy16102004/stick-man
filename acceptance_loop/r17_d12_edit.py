"""R17 D12: trait-gated kitchen dressing; forest loses the skyline + gains trees."""
import pathlib

p = pathlib.Path("ai_clip_studio/environment_v2.py")
src = p.read_text()

# --- 1. Kitchen gates + table/stove/pots in _build_interior ---
old = '''    has_desk = any(w in trait_text for w in (
        "bàn", "desk", "viết", "write", "bureau", "writing"))
    has_cabinet = any(w in trait_text for w in (
        "tủ", "cabinet", "hồ sơ", "filing", "shelf", "kệ"))
    if has_desk:'''
new = '''    has_desk = any(w in trait_text for w in (
        "bàn", "desk", "viết", "write", "bureau", "writing"))
    has_cabinet = any(w in trait_text for w in (
        "tủ", "cabinet", "hồ sơ", "filing", "shelf", "kệ"))
    # R17-D12: a kitchen is not a study -- "Bàn gỗ" matched
    # has_desk and the kitchen got a writing desk + ink bottle.
    # Kitchen words draw a plain table + low stools, a corner
    # stove (+ kettle when named) and hanging pots; the writing
    # desk is skipped when the room is a kitchen.
    has_kitchen = any(w in trait_text for w in (
        "bếp", "kitchen", "stove"))
    has_pots = any(w in trait_text for w in (
        "nồi", "niêu", "chảo", "pot", "pan"))
    has_kettle = any(w in trait_text for w in (
        "ấm nước", "ấm đun", "kettle"))
    if has_kitchen:
        # Kitchen table: top + four legs, same footprint as the
        # desk so staging stays clear behind the characters.
        for j, (lx, lz) in enumerate(((0.3, -1.6), (2.1, -1.6),
                                      (0.3, -0.8), (2.1, -0.8))):
            elements.append(_el(
                f"kitchen_table_leg_{j}", "table_leg", "MG", "box",
                (lx, 0.36, lz), (0.09, 0.72, 0.09), (96, 62, 36),
                "wood",
                attachment={"parent": None, "relation": "on_ground",
                            "local_rect": None}))
        elements.append(_el(
            "kitchen_table_top", "table", "MG", "box",
            (1.2, 0.76, -1.2), (2.2, 0.08, 1.0), (122, 74, 43),
            "wood",
            attachment={"parent": "kitchen_table_leg_0",
                        "relation": "on_top", "local_rect": None}))
        for j, sx in enumerate((0.5, 1.9)):
            elements.append(_el(
                f"kitchen_stool_{j}", "stool", "MG", "box",
                (sx, 0.175, -0.35), (0.42, 0.35, 0.42),
                (96, 62, 36), "wood",
                attachment={"parent": None, "relation": "on_ground",
                            "local_rect": None}))
        # Corner wood stove: brick body + firebox + flue pipe.
        elements.append(_el(
            "kitchen_stove", "stove", "MG", "box",
            (-6.2, 0.5, -4.8), (1.4, 1.0, 0.9), (74, 58, 52),
            "brick",
            attachment={"parent": None, "relation": "on_ground",
                        "local_rect": None}))
        elements.append(_el(
            "kitchen_stove_firebox", "firebox", "MG", "box",
            (-6.2, 0.35, -4.32), (0.5, 0.4, 0.06), (28, 20, 16),
            "iron",
            attachment={"parent": "kitchen_stove",
                        "relation": "on_wall",
                        "local_rect": (0.32, 0.45, 0.68, 0.85)}))
        elements.append(_el(
            "kitchen_stove_pipe", "stove_pipe", "MG", "box",
            (-6.2, 2.2, -5.1), (0.16, 2.4, 0.16), (52, 48, 44),
            "iron",
            attachment={"parent": "kitchen_stove",
                        "relation": "on_top", "local_rect": None}))
        if has_kettle:
            elements.append(_el(
                "kitchen_kettle", "kettle", "MG", "box",
                (-6.2, 1.15, -4.8), (0.34, 0.3, 0.3), (40, 40, 44),
                "iron",
                attachment={"parent": "kitchen_stove",
                            "relation": "on_top",
                            "local_rect": None}))
    if has_pots:
        # Pots/pans hanging on the back wall: dark blobs between
        # the windows, the picture and the pilasters (x -4.6 /
        # -2.6 / +2.6, y 3.0 -- clear of every wall feature).
        for j, px in enumerate((-4.6, -2.6, 2.6)):
            elements.append(_el(
                f"hanging_pot_{j}", "hanging_pot", "BG", "blob",
                (px, 3.0, front_z), (0.55, 0.55, 0.1),
                (45, 45, 50), "iron",
                attachment={"parent": wall_id, "relation": "on_wall",
                            "local_rect": (
                                (px + 8.0 - 0.275) / 16.0,
                                (4.5 - 3.0 - 0.275) / 4.5,
                                (px + 8.0 + 0.275) / 16.0,
                                (4.5 - 3.0 + 0.275) / 4.5)}))
    if has_desk and not has_kitchen:'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

# --- 2. Forest: no distant settlement skyline ---
old = '''    elements.extend(_distant_skyline(rng, light, spec))'''
new = '''    # R17-D12: no distant settlement behind a wild forest -- the
    # houses + tower read as a village through the trees.
    if archetype_id != "FOREST":
        elements.extend(_distant_skyline(rng, light, spec))'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

# --- 3. Forest: third tree row + more undergrowth ---
old = '''    positions = [(-8.0, -14.0, 1.0), (-4.5, -12.0, 1.1), (0.5, -13.0, 1.0),
                 (4.8, -11.5, 1.15), (8.2, -13.5, 1.0), (-6.2, -7.0, 1.25),
                 (-1.8, -6.0, 1.3), (3.0, -6.6, 1.25), (6.6, -7.4, 1.2)]'''
new = '''    positions = [(-8.0, -14.0, 1.0), (-4.5, -12.0, 1.1), (0.5, -13.0, 1.0),
                 (4.8, -11.5, 1.15), (8.2, -13.5, 1.0), (-6.2, -7.0, 1.25),
                 (-1.8, -6.0, 1.3), (3.0, -6.6, 1.25), (6.6, -7.4, 1.2),
                 # R17-D12: a mid row so the treeline reads
                 # continuous instead of sparse gaps to the hills.
                 (-9.0, -9.5, 1.2), (-5.4, -9.8, 1.2), (-1.2, -9.2, 1.25),
                 (3.2, -9.6, 1.2), (7.6, -9.4, 1.2)]'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

old = '''    for i, (x, z) in enumerate([(-3.0, -4.0), (1.2, -3.4), (4.4, -4.6)]):'''
new = '''    for i, (x, z) in enumerate([(-3.0, -4.0), (1.2, -3.4), (4.4, -4.6),
                               (-6.8, -4.2), (7.0, -3.8)]):'''
assert src.count(old) == 1, src.count(old)
src = src.replace(old, new)

p.write_text(src)
print("D12 OK")
