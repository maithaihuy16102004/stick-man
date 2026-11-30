"""Create original, consistent articulated test poses with grounded feet."""
from pathlib import Path
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parent / "characters" / "ACTOR_A"
root.mkdir(parents=True, exist_ok=True)
ink = (19, 17, 19, 255)
skin = (255, 229, 191, 255)
shirt = (226, 174, 57, 255)
sash = (108, 66, 42, 255)

poses = {
    "idle": {"lean": 0, "arms": [((147, 245), (92, 355), (75, 403)), ((215, 245), (267, 344), (276, 397))],
             "legs": [((165, 390), (141, 490), (132, 590)), ((203, 390), (222, 490), (234, 590))], "mouth": "smile"},
    "walk": {"lean": 8, "arms": [((155, 245), (111, 330), (135, 365)), ((225, 245), (280, 310), (257, 362))],
             "legs": [((170, 390), (130, 475), (109, 590)), ((210, 390), (247, 468), (254, 573))], "mouth": "smile"},
    "look": {"lean": 5, "arms": [((152, 245), (108, 345), (111, 402)), ((220, 245), (272, 325), (253, 351))],
             "legs": [((170, 390), (145, 488), (137, 590)), ((208, 390), (226, 488), (236, 590))], "mouth": "small"},
    "reach": {"lean": 13, "arms": [((160, 245), (129, 342), (125, 397)), ((230, 245), (280, 180), (318, 165))],
             "legs": [((176, 390), (151, 490), (143, 590)), ((216, 390), (236, 488), (244, 590))], "mouth": "small"},
    "press": {"lean": 18, "arms": [((165, 245), (131, 345), (131, 395)), ((235, 245), (292, 170), (327, 150))],
             "legs": [((181, 390), (151, 493), (146, 590)), ((221, 390), (242, 489), (250, 590))], "mouth": "focus"},
    "react": {"lean": -4, "arms": [((144, 245), (78, 172), (67, 112)), ((211, 245), (277, 171), (299, 107))],
             "legs": [((161, 390), (135, 480), (124, 590)), ((200, 390), (232, 478), (252, 590))], "mouth": "open"},
    "point": {"lean": 9, "arms": [((155, 245), (105, 338), (96, 405)), ((224, 245), (278, 196), (324, 184))],
              "legs": [((171, 390), (146, 492), (139, 590)), ((210, 390), (234, 491), (244, 590))], "mouth": "smile"},
    "rig_base": {"lean": 5, "arms": [((152, 245), (108, 345), (111, 402))],
                 "legs": [((170, 390), (145, 488), (137, 590)), ((208, 390), (226, 488), (236, 590))], "mouth": "focus"},
}

for name, pose in poses.items():
    image = Image.new("RGBA", (360, 640), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    lean = pose["lean"]
    for upper, knee, foot in pose["legs"]:
        draw.line((upper, knee, foot), fill=ink, width=15, joint="curve")
        draw.ellipse((foot[0] - 21, foot[1] - 7, foot[0] + 20, foot[1] + 13), fill=ink)
    draw.rounded_rectangle((145 + lean, 216, 220 + lean, 401), radius=32,
                           fill=shirt, outline=ink, width=9)
    draw.polygon([(148 + lean, 335), (218 + lean, 268), (218 + lean, 285), (154 + lean, 354)], fill=sash)
    for shoulder, elbow, hand in pose["arms"]:
        draw.line((shoulder, elbow, hand), fill=ink, width=13, joint="curve")
        draw.ellipse((hand[0] - 10, hand[1] - 10, hand[0] + 10, hand[1] + 10), fill=ink)
    cx = 183 + lean
    draw.ellipse((cx - 69, 63, cx + 69, 201), fill=skin, outline=ink, width=9)
    draw.polygon([(cx - 64, 101), (cx - 50, 58), (cx - 19, 38), (cx + 14, 53),
                  (cx + 36, 40), (cx + 63, 77), (cx + 64, 108), (cx + 20, 76),
                  (cx - 22, 92)], fill=ink)
    draw.ellipse((cx - 24, 126, cx - 16, 134), fill=ink)
    draw.ellipse((cx + 21, 126, cx + 29, 134), fill=ink)
    mouth = pose["mouth"]
    if mouth == "open":
        draw.ellipse((cx - 9, 151, cx + 13, 178), fill=ink)
    elif mouth == "focus":
        draw.line((cx - 8, 164, cx + 14, 161), fill=ink, width=5)
    elif mouth == "small":
        draw.arc((cx - 11, 151, cx + 14, 174), 20, 140, fill=ink, width=4)
    else:
        draw.arc((cx - 18, 144, cx + 19, 177), 15, 162, fill=ink, width=5)
    image.save(root / f"{name}.png")
    print(name, flush=True)
