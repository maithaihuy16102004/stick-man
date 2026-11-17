"""Silhouette distinctiveness: render Minh/Lan/Lustig front view, threshold
dark pixels into masks, compute pairwise IoU (whole / head / body)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "workspace/video-16x9-v2"))
from PIL import Image, ImageDraw
from ai_clip_studio.animation.character_art import make_character_instance, draw_character_v4
import numpy as np

H = 560
chars = {n: make_character_instance(n, height=H) for n in ("minh", "lan", "lustig")}
masks = {}
for name, ch in chars.items():
    img = Image.new("RGB", (600, 700), (255, 255, 255))
    d = ImageDraw.Draw(img, "RGBA")
    ch.set_pose(root_x=300, root_y=620, facing=1, thigh_l=0.05, thigh_r=-0.05,
                knee_l=0.1, knee_r=0.1, arm_l=0.05, arm_r=0.05,
                elbow_l=0.15, elbow_r=0.15, bob=0.0, torso_lean=0.0)
    ch.hand_target_l = None; ch.hand_target_r = None
    draw_character_v4(d, ch, expression="neutral", view="front")
    arr = np.array(img).sum(axis=2) < 400  # dark ink pixels
    masks[name] = arr
    rows = np.where(arr.any(1))[0]; cols = np.where(arr.any(0))[0]
    print(f"{name}: silhouette px {arr.sum()}, rows {rows[0]}..{rows[-1]}, cols {cols[0]}..{cols[-1]}")

def iou(a, b):
    return (a & b).sum() / (a | b).sum()
for a in masks:
    for b in masks:
        if a < b:
            print(f"IoU({a},{b}) whole={iou(masks[a], masks[b]):.3f} "
                  f"head={iou(masks[a][:260], masks[b][:260]):.3f} "
                  f"body={iou(masks[a][260:], masks[b][260:]):.3f}")
