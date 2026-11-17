"""A2 proof (a): semantic prop geometry sheet.

All 6 briefed instances (Zeus bolt, Poseidon trident, Hades helmet,
Cyclops hammer, Hitler wallet, Hitler pen) rendered through the
ENGINE geometry system (geometry_for_prop + draw_prop_geometry),
with open/closed + lit/unlit states. Palette is the STAGING catalog
(testf_a2_proof_common.PROOF_MATERIALS) -- labelled on the sheet.
Sizes are sheet-only scale choices (H / length_px inputs), labelled
in the JSON. The grip point (spec origin) is marked red; other
contact points are marked blue.

Outputs: prop_geometry_sheet.png, prop_geometry_sheet.json.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.expanduser("~/workspace/agent"))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "proofs"))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from ai_clip_studio.prop_system import (  # noqa: E402
    draw_prop_geometry,
    geometry_for_prop,
    spec_world_contact_points,
)
from testf_a2_proof_common import proof_materials_for  # noqa: E402

OUT = HERE
W, H = 1920, 1080
TITLE_H = 64
COLS, ROWS = 4, 2
CELL_W, CELL_H = W // COLS, (H - TITLE_H) // ROWS
INK = (23, 32, 51)
CELL_BG = (245, 247, 250)
GRID = (200, 208, 218)
GRIP_MARK = (220, 30, 30)
CONTACT_MARK = (30, 90, 220)


def _font(size):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


# (label, prop dict, H, state, angle_deg)
CELLS = [
    ("Zeus bolt — LIT", {"id": "prop_lightning", "kind": "bolt",
                         "length_px": 260,
                         "energy": {"color": (170, 205, 255),
                                    "radius_px": 240,
                                    "ramp_sec": 0.4}},
     560, None, 0.0),
    ("Zeus bolt — UNLIT", {"id": "prop_lightning", "kind": "bolt",
                           "length_px": 260},
     560, {"lit": False}, 0.0),
    ("Hitler wallet — CLOSED", {"id": "prop_wallet", "kind": "wallet",
                                "length_px": 260, "height_px": 160},
     560, None, 0.0),
    ("Hitler wallet — OPEN", {"id": "prop_wallet", "kind": "wallet",
                              "length_px": 260, "height_px": 160},
     560, {"open_u": 1.0}, 0.0),
    ("Poseidon trident", {"id": "prop_trident", "kind": "trident"},
     560, None, 0.0),
    ("Hades helmet", {"id": "prop_helmet", "kind": "helmet",
                      "size_px": 300},
     560, None, 0.0),
    ("Cyclops hammer", {"id": "prop_hammer", "kind": "hammer"},
     1600, None, 0.0),
    ("Hitler pen", {"id": "prop_pen", "kind": "pen"},
     2400, None, 0.0),
]


def main():
    img = Image.new("RGB", (W, H), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, TITLE_H], fill=(20, 28, 40))
    draw.text((24, 16),
              "SEMANTIC PROP GEOMETRY — A2 PROOF SHEET  |  palette: "
              "STAGING ONLY (B2 catalog owns production materials)",
              fill=(240, 244, 248), font=_font(26))
    facts = []
    for idx, (label, prop, h_value, state, angle) in enumerate(CELLS):
        spec = geometry_for_prop(prop, H=h_value, state=state)
        materials = proof_materials_for(spec)
        col, row = idx % COLS, idx // COLS
        x0, y0 = col * CELL_W, TITLE_H + row * CELL_H
        draw.rectangle([x0, y0, x0 + CELL_W - 1, y0 + CELL_H - 1],
                       fill=CELL_BG, outline=GRID, width=2)
        # Center the bbox in the drawing area (upper 360px).
        bbox = spec["bbox"]
        bcx = 0.5 * (bbox[0] + bbox[2])
        bcy = 0.5 * (bbox[1] + bbox[3])
        cx, cy = x0 + CELL_W / 2, y0 + 190
        ox, oy = cx - bcx, cy - bcy
        report = draw_prop_geometry(draw, spec, ox, oy, angle,
                                    materials)
        # Non-grip contacts first, grip last so the red dot is
        # never hidden under a coincident contact.
        contacts = spec_world_contact_points(spec, ox, oy, angle)
        for name, (px, py) in contacts.items():
            if name == "grip":
                continue
            draw.ellipse([px - 6, py - 6, px + 6, py + 6],
                         fill=CONTACT_MARK, outline=(255, 255, 255),
                         width=2)
        gx, gy = contacts["grip"]
        draw.ellipse([gx - 6, gy - 6, gx + 6, gy + 6],
                     fill=GRIP_MARK, outline=(255, 255, 255), width=2)
        draw.text((x0 + 16, y0 + CELL_H - 118), label,
                  fill=INK, font=_font(24))
        draw.text(
            (x0 + 16, y0 + CELL_H - 86),
            f"family={spec['family']}  parts={len(spec['parts'])}",
            fill=(70, 80, 95), font=_font(19))
        draw.text(
            (x0 + 16, y0 + CELL_H - 60),
            f"slots={','.join(spec['material_slots'])}",
            fill=(70, 80, 95), font=_font(19))
        draw.text(
            (x0 + 16, y0 + CELL_H - 34),
            f"bbox={bbox[2] - bbox[0]:.0f}x{bbox[3] - bbox[1]:.0f}px  "
            f"red=grip  blue=contacts",
            fill=(120, 130, 145), font=_font(18))
        facts.append({
            "label": label, "kind": spec["kind"],
            "family": spec["family"],
            "parts": [p["name"] for p in spec["parts"]],
            "material_slots": spec["material_slots"],
            "state": spec["state"],
            "bbox_px": [round(v, 1) for v in bbox],
            "contact_points": {k: [round(v, 1) for v in pt]
                               for k, pt in
                               spec["contact_points"].items()},
            "size_inputs": {"H": h_value, "state": state,
                            "length_px": prop.get("length_px"),
                            "size_px": prop.get("size_px")},
            "draw_report": {k: (round(v, 1) if isinstance(v, float)
                                else v)
                            for k, v in report.items()
                            if k != "bbox"},
        })
    png = os.path.join(OUT, "prop_geometry_sheet.png")
    img.save(png)
    record = {
        "proof": "A2 (a) semantic prop geometry sheet",
        "palette": "STAGING ONLY (testf_a2_proof_common.PROOF_MATERIALS)",
        "cells": facts,
    }
    with open(os.path.join(OUT, "prop_geometry_sheet.json"),
              "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2, ensure_ascii=False)
    print(f"sheet -> {png}")
    for fact in facts:
        print(fact["label"], "| parts:", len(fact["parts"]),
              "| slots:", fact["material_slots"])


if __name__ == "__main__":
    main()
