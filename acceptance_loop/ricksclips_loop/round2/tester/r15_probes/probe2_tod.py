"""R15 probe 2: TOD identical boxes R15 vs R14 + room-window glass.

Boxes chosen by THIS tester from reading the delivered frames
(#11 f50 read in full; #3 f45 and #9 f44 read in R14's pass and
re-verified here via saved crops). Every box is checked by crop
inspection to be plain wall/floor/glass in BOTH rounds.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

R15 = Path("/home/hatch/workspace/agent/jobs/req_fda6b9c59f7e/frames")
R14 = Path("/home/hatch/workspace/agent/jobs/req_b1e612da5b7c/frames")
OUT = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round2/tester/r15_probes")

# (name, shot, frame, x0, y0, x1, y1)
BOXES = [
    ("dusk_wall_mid", 11, 50, 600, 150, 850, 300),    # plaster, #11
    ("dusk_wall_left", 11, 50, 60, 150, 280, 350),    # side wall, #11
    ("dusk_floor", 11, 50, 100, 800, 400, 950),       # wood floor, #11
    ("dusk_window_glass", 11, 50, 1560, 120, 1650, 210),  # upper pane
    ("forge_wall", 3, 45, 1200, 150, 1600, 280),      # brick, #3
    ("forge_floor", 3, 5, 700, 1000, 950, 1060),      # glow-free floor
    ("cave_wall_A", 9, 44, 600, 30, 850, 130),        # cave wall, #9
    ("cave_floor", 9, 44, 600, 950, 950, 1050),       # cave floor, #9
    ("village_wall", 2, 40, 1300, 100, 1600, 250),    # facade, #2 morning
]


def stats(arr, box):
    x0, y0, x1, y1 = box
    b = arr[y0:y1, x0:x1].astype(float)
    return {"R": round(float(b[:, :, 0].mean()), 1),
            "G": round(float(b[:, :, 1].mean()), 1),
            "B": round(float(b[:, :, 2].mean()), 1),
            "R/B": round(float(b[:, :, 0].mean() / b[:, :, 2].mean()), 3),
            "lum": round(float(b.mean()), 1)}


def main():
    res = {}
    for name, shot, fi, x0, y0, x1, y1 in BOXES:
        row = {}
        for label, job in (("R14", R14), ("R15", R15)):
            fp = job / f"shot_{shot:03d}" / f"f{fi:04d}.png"
            arr = np.asarray(Image.open(fp).convert("RGB"))
            row[label] = stats(arr, (x0, y0, x1, y1))
            # Save crop for verification (4x for small boxes).
            crop = Image.open(fp).convert("RGB").crop((x0, y0, x1, y1))
            crop = crop.resize((crop.width * 3, crop.height * 3),
                               Image.NEAREST)
            crop.save(OUT / f"tod_{name}_{label}.png")
        row["d_R/B"] = round(row["R15"]["R/B"] - row["R14"]["R/B"], 3)
        row["d_lum"] = round(row["R15"]["lum"] - row["R14"]["lum"], 1)
        res[name] = row
        print(f"{name}: R14 R/B={row['R14']['R/B']} lum={row['R14']['lum']} "
              f"-> R15 R/B={row['R15']['R/B']} lum={row['R15']['lum']} "
              f"(d={row['d_R/B']}, dlum={row['d_lum']})", flush=True)
    # Cross-tod gaps within each round (same boxes, same method).
    for label in ("R14", "R15"):
        gap = (res["cave_wall_A"][label]["R/B"]
               - res["forge_wall"][label]["R/B"])
        gap2 = (res["dusk_wall_mid"][label]["R/B"]
                - res["forge_wall"][label]["R/B"])
        print(f"{label}: cave-forge wall gap={gap:.3f}, "
              f"dusk-forge wall gap={gap2:.3f}")
        res[f"gap_{label}"] = {"cave_forge": round(gap, 3),
                               "dusk_forge": round(gap2, 3)}
    json.dump(res, open(OUT / "s_tod.json", "w"), indent=1)


if __name__ == "__main__":
    main()
