"""R20 contact sheets: mid-shot frame of every shot, both loops,
R20 (and R19 for the changed shots, side by side)."""
from pathlib import Path
import numpy as np
from PIL import Image
BASE = Path("/home/hatch/workspace/agent/jobs")
OUT = Path(__file__).resolve().parent
JOBS = {"L01": ("req_020fca22ae34", "req_c15fc20a2a07"),
        "L02": ("req_db6a67ff9ca3", "req_9525d57a99ee")}

def mid_frame(job, shot):
    d = BASE / job / "frames" / f"shot_{shot:03d}"
    files = sorted(d.glob("f*.png"))
    return Image.open(files[len(files) // 2]).convert("RGB")

def sheet(job, nshots, cols, tw=480, th=270):
    rows = (nshots + cols - 1) // cols
    canvas = Image.new("RGB", (cols * tw, rows * th), (0, 0, 0))
    for i in range(nshots):
        im = mid_frame(job, i).resize((tw, th))
        canvas.paste(im, ((i % cols) * tw, (i // cols) * th))
    return canvas

for loop, (r19, r20) in JOBS.items():
    nshots = 15 if loop == "L01" else 27
    sheet(r20, nshots, 5 if loop == "L01" else 6).save(OUT / f"contact_{loop}_R20.png")
    sheet(r19, nshots, 5 if loop == "L01" else 6).save(OUT / f"contact_{loop}_R19.png")
    print("wrote", loop)
