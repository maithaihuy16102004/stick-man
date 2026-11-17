"""R20-D1 revision 3: run the dressing loop AFTER the headroom
re-fit, with the FINAL camera.

The pre-fit camera overestimates head discs (764 px vs 602 px
rendered in Loop 02 #17), inventing a wedge between the lamp
shade and the stove pipe that does not exist at render time:
Ba Tu ping-ponged between them and the shade was recorded
unresolved though the delivered frame shows it clear. The
re-fit only changes the camera radius (vertical headroom);
dressing moves are lateral-only and metrics/staging read
world_xs after the re-fit, so moving the loop below the
re-fit is safe. Line surgery with assertions.
"""
from pathlib import Path

p = Path("/home/hatch/workspace/agent/ai_clip_studio/product_renderer.py")
lines = p.read_text(encoding="utf-8").split("\n")

# 0. Remove the DRESS2 debug print (4 lines: print + 3 continuations).
dbg = [i for i, l in enumerate(lines) if "DRESS2 round" in l]
assert len(dbg) == 1, dbg
i = dbg[0]
assert lines[i].strip().startswith('print("DRESS2 round"'), lines[i]
# The print spans 4 lines (print + xs + covered + corr).
assert '"corr"' in lines[i + 3], lines[i + 3]
del lines[i:i + 4]
print("debug print removed")

# 1. Locate the dressing block: comment start -> unresolved assignment end.
start = [i for i, l in enumerate(lines)
         if l.startswith("        # Round 20 (R19-D1): dressing occlusion.")]
assert len(start) == 1, start
start = start[0]
exempt = [i for i, l in enumerate(lines)
          if l.startswith('        _head_clearance["exempt"]')]
assert len(exempt) == 1, exempt
exempt = exempt[0]
block = lines[start:exempt]
assert block[-2].strip().startswith(
    '_head_clearance["unresolved_dressing"]'), block[-2]
assert block[-1].strip() == "_unresolved_dressing", block[-1]
assert all(l == "" or l.startswith("        ") for l in block), "indent"
# Split: comment+inits+rect-computation | loop | assignments.
loop_at = [j for j, l in enumerate(block)
           if l == "        if _dress_rects:"]
assert len(loop_at) == 1, loop_at
loop_at = loop_at[0]
assign_at = [j for j, l in enumerate(block)
             if l.startswith('        _head_clearance["dressing_moves"]')]
assert len(assign_at) == 1, assign_at
assign_at = assign_at[0]
loop_lines = block[loop_at:assign_at]
assert loop_lines[0] == "        if _dress_rects:"
del lines[start:exempt]
print(f"cut {len(block)} lines")

# 2. Default _dress_pkg before the pass if-block (OTS shots
# never run the inside-if build; the guard below reads it).
hc = [i for i, l in enumerate(lines)
      if l.startswith("    _head_clearance: dict = ")]
assert len(hc) == 1, hc
hc = hc[0]
assert lines[hc + 2].startswith(
    '    if shot.get("shot_type") != "over_the_shoulder":'), lines[hc + 2]
lines[hc + 2:hc + 2] = [
    "    # Round 20 (R19-D1): default for OTS shots, whose",
    "    # pass block (and its staging package build) is skipped.",
    "    _dress_pkg = None",
]
print("default inserted")

# 3. Insert the moved block before `metrics = ...`.
met = [i for i, l in enumerate(lines)
       if l.startswith("    metrics = {n: char_metrics(")]
assert len(met) == 1, met
met = met[0]
new_block = [
    "    # Round 20 (R19-D1): dressing occlusion runs AFTER the",
    "    # headroom re-fit so corridors and element rects use the",
    "    # FINAL camera. The pre-fit camera overestimates head",
    "    # discs (764 px vs 602 px rendered in Loop 02 #17) and",
    "    # invents wedges between elements that are actually",
    "    # clear. Lateral-only moves: the re-fit's vertical",
    "    # headroom is unaffected, and metrics/staging below read",
    "    # the final world_xs.",
    "    _dressing_moves: dict = {}",
    "    _unresolved_dressing: list = []",
    '    if (shot.get("shot_type") != "over_the_shoulder"',
    "            and _dress_pkg is not None):",
    "        _dress_rects = []",
    "        try:",
    "            _dress_rects = _dressing_rects(",
    "                _dress_pkg, shot_cam, W, H)",
    "        except Exception:",
    "            _dress_rects = []",
] + loop_lines + [
    '    _head_clearance["dressing_moves"] = _dressing_moves',
    '    _head_clearance["unresolved_dressing"] = _unresolved_dressing',
]
lines[met:met] = new_block
print(f"inserted {len(new_block)} lines before metrics")

p.write_text("\n".join(lines), encoding="utf-8")
print("MOVED OK")
