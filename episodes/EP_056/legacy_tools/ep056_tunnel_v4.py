"""Refine only EP_056's tunnel material in the saved Blender 5.3 scene."""
from pathlib import Path

import bpy

root = Path(__file__).resolve().parents[2] / "episodes" / "EP_056"
source = root / "planet_boolean_v3.blend"
bpy.ops.wm.open_mainfile(filepath=str(source))
scene = bpy.context.scene
liner = bpy.data.objects["smooth tunnel wall"]
assert liner.type == "MESH"

# Boolean generated faces had material index zero, which was an empty slot.
# That made the entire tunnel render with Blender's bright default material.
mat = bpy.data.materials.get("tunnel wall")
assert mat is not None
liner.data.materials.clear()
liner.data.materials.append(mat)
for face in liner.data.polygons:
    face.material_index = 0

nodes = mat.node_tree.nodes
links = mat.node_tree.links
bsdf = nodes.get("Principled BSDF")
assert bsdf is not None
bsdf.inputs["Base Color"].default_value = (.012, .018, .021, 1)
bsdf.inputs["Roughness"].default_value = .88
bsdf.inputs["Metallic"].default_value = 0
bsdf.inputs["Emission Strength"].default_value = 0
bsdf.inputs["Specular IOR Level"].default_value = .14

# Fine sediment grain gives the liner some detail without banded highlights.
noise = next((node for node in nodes if node.bl_idname == "ShaderNodeTexNoise"), None)
if noise is not None:
    noise.inputs["Scale"].default_value = 28
    noise.inputs["Detail"].default_value = 2
bump = next((node for node in nodes if node.bl_idname == "ShaderNodeBump"), None)
if bump is not None:
    bump.inputs["Strength"].default_value = .035
    bump.inputs["Distance"].default_value = .008

bevel = next((modifier for modifier in liner.modifiers if modifier.type == "BEVEL"), None)
if bevel is not None:
    bevel.width = .015
    bevel.segments = 3

out = root / "renders" / "planet_cutaway_v4.png"
scene.render.filepath = str(out)
bpy.ops.wm.save_as_mainfile(filepath=str(root / "planet_boolean_v4.blend"))
bpy.ops.render.render(write_still=True)
print(f"V4 tunnel faces={len(liner.data.polygons)}, material_slots={len(liner.data.materials)}")
