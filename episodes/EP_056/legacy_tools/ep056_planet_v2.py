"""Blender 5.3 proof: nested 3D spheres with a Boolean cutaway and axial bore."""
from pathlib import Path
import math
import bpy
from mathutils import Vector

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.render.engine='BLENDER_EEVEE'
scene.render.resolution_x=1080
scene.render.resolution_y=1920
scene.render.resolution_percentage=100
scene.render.film_transparent=False
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGB'
scene.world.color=(.008,.015,.035)
scene.view_settings.view_transform='AgX'

def material(name, color, roughness, emission=0, metallic=0):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    links=mat.node_tree.links
    bsdf=nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value=(*color,1)
    bsdf.inputs['Roughness'].default_value=roughness
    bsdf.inputs['Metallic'].default_value=metallic
    bsdf.inputs['Emission Color'].default_value=(*color,1)
    bsdf.inputs['Emission Strength'].default_value=emission
    noise=nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=8 if name!='crust' else 17
    noise.inputs['Detail'].default_value=5
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.18 if name in ('crust','mantle') else .07
    bump.inputs['Distance'].default_value=.075
    links.new(noise.outputs['Fac'],bump.inputs['Height'])
    links.new(bump.outputs['Normal'],bsdf.inputs['Normal'])
    return mat

layers=[
    ('crust',3.15,(.22,.29,.31),.78,0,0),
    ('mantle',2.72,(.68,.15,.055),.58,.35,0),
    ('outer_core',1.75,(.77,.39,.13),.32,.18,.55),
    ('inner_core',.82,(1,.76,.29),.28,.8,.25),
]

# Remove a front-facing quadrant. The solver cuts actual curved volume.
bpy.ops.mesh.primitive_cube_add(size=1,location=(2.5,-2.5,0))
cutter=bpy.context.object
cutter.name='quarter_cut_cutter'
cutter.dimensions=(5,5,8)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)

# Drill a radius-controlled vertical bore through the Earth.
bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.14,depth=8,location=(0,0,0))
bore=bpy.context.object
bore.name='axial_tunnel_cutter'

for name,radius,color,rough,glow,metal in layers:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96,ring_count=64,radius=radius)
    sphere=bpy.context.object
    sphere.name=name
    sphere.data.materials.append(material(name,color,rough,glow,metal))
    for target in (cutter,bore):
        modifier=sphere.modifiers.new('physical_cut','BOOLEAN')
        modifier.operation='DIFFERENCE'
        modifier.solver='EXACT'
        modifier.object=target
        bpy.context.view_layer.objects.active=sphere
        bpy.ops.object.modifier_apply(modifier=modifier.name)

bpy.data.objects.remove(cutter,do_unlink=True)
bpy.data.objects.remove(bore,do_unlink=True)

def light(name,loc,power,color,size):
    bpy.ops.object.light_add(type='AREA',location=loc)
    obj=bpy.context.object
    obj.name=name
    obj.data.energy=power
    obj.data.color=color
    obj.data.shape='DISK'
    obj.data.size=size
    obj.rotation_euler=(Vector((0,0,0))-obj.location).to_track_quat('-Z','Y').to_euler()

light('warm key',(-6,-6,8),1100,(1,.75,.55),7)
light('cyan rim',(4,4,6),1500,(.31,.72,1),5)
light('cutaway fill',(5,-5,1),650,(1,.36,.16),4)
bpy.ops.object.camera_add(location=(6,-11,5))
camera=bpy.context.object
camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.type='ORTHO'
camera.data.ortho_scale=9
scene.camera=camera

out=Path(__file__).resolve().parents[2]/'episodes'/'EP_056'/'renders'/'planet_boolean_v2.png'
out.parent.mkdir(parents=True,exist_ok=True)
scene.render.filepath=str(out)
bpy.ops.render.render(write_still=True)

# Keep the actual geometry and lighting editable for the episode renderer.
bpy.ops.wm.save_as_mainfile(filepath=str(out.parent.parent/'planet_boolean_v2.blend'))

# Look-development angles are diagnostic stills, not substitutes for finished shots.
for label, location, scale in (
    ('wide', (8,-12,6), 10),
    ('cutaway', (4,-9,2), 7.5),
    ('tunnel', (1.5,-8,6), 6.5),
    ('reverse', (-7,-10,3), 9),
):
    camera.location=location
    camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=scale
    scene.render.filepath=str(out.parent/f'planet_{label}_v2.png')
    bpy.ops.render.render(write_still=True)
