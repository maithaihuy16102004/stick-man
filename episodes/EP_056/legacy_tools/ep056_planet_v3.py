"""Blender 5.3 look-development scene: procedural 3D Earth cutaway."""
from pathlib import Path
import math
import random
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
scene.view_settings.view_transform='AgX'

world=bpy.data.worlds.new('deep space 050811')
scene.world=world
world.use_nodes=True
wn=world.node_tree.nodes
wl=world.node_tree.links
wb=wn.get('Background')
wb.inputs['Color'].default_value=(.00152,.00243,.0056,1)
wb.inputs['Strength'].default_value=.7
texcoord=wn.new('ShaderNodeTexCoord')
stars=wn.new('ShaderNodeTexVoronoi')
stars.inputs['Scale'].default_value=350
star_ramp=wn.new('ShaderNodeValToRGB')
star_ramp.color_ramp.elements[0].position=.014
star_ramp.color_ramp.elements[0].color=(0,0,0,1)
star_ramp.color_ramp.elements[1].position=.022
star_ramp.color_ramp.elements[1].color=(.14,.25,.36,1)
star_mix=wn.new('ShaderNodeMixRGB')
star_mix.blend_type='ADD'
star_mix.inputs[0].default_value=.25
star_mix.inputs[1].default_value=(.00152,.00243,.0056,1)
wl.new(texcoord.outputs['Generated'],stars.inputs['Vector'])
wl.new(stars.outputs['Distance'],star_ramp.inputs['Fac'])
wl.new(star_ramp.outputs['Color'],star_mix.inputs[2])
wl.new(star_mix.outputs['Color'],wb.inputs['Color'])

comp_group=bpy.data.node_groups.new('inner core bloom','CompositorNodeTree')
comp_group.interface.new_socket(name='Image',in_out='INPUT',socket_type='NodeSocketColor')
comp_group.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
cn=comp_group.nodes
cl=comp_group.links
comp_input=cn.new('NodeGroupInput')
glare=cn.new('CompositorNodeGlare')
glare.inputs['Type'].default_value='Bloom'
glare.inputs['Threshold'].default_value=1.4
glare.inputs['Quality'].default_value='High'
comp_output=cn.new('NodeGroupOutput')
cl.new(comp_input.outputs['Image'],glare.inputs['Image'])
cl.new(glare.outputs['Image'],comp_output.inputs['Image'])
scene.compositing_node_group=comp_group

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
    ramp=nodes.new('ShaderNodeValToRGB')
    if name=='crust':
        # Cut faces are sandstone; exposed outer surface is ocean/continent.
        ramp.color_ramp.elements[0].color=(.012,.045,.09,1)
        ramp.color_ramp.elements[1].color=(.16,.23,.10,1)
        rough_ramp=nodes.new('ShaderNodeValToRGB')
        rough_ramp.color_ramp.elements[0].color=(.24,.24,.24,1)
        rough_ramp.color_ramp.elements[1].color=(.82,.82,.82,1)
        links.new(noise.outputs['Fac'],rough_ramp.inputs['Fac'])
        links.new(rough_ramp.outputs['Color'],bsdf.inputs['Roughness'])
        coords=nodes.new('ShaderNodeTexCoord')
        length=nodes.new('ShaderNodeVectorMath')
        length.operation='LENGTH'
        threshold=nodes.new('ShaderNodeMapRange')
        threshold.inputs['From Min'].default_value=3.10
        threshold.inputs['From Max'].default_value=3.14
        mix=nodes.new('ShaderNodeMixRGB')
        mix.inputs[1].default_value=(.18,.14,.11,1)
        links.new(coords.outputs['Object'],length.inputs[0])
        links.new(length.outputs['Value'],threshold.inputs['Value'])
        links.new(threshold.outputs['Result'],mix.inputs[0])
        links.new(noise.outputs['Fac'],ramp.inputs['Fac'])
        links.new(ramp.outputs['Color'],mix.inputs[2])
        links.new(mix.outputs['Color'],bsdf.inputs['Base Color'])
    elif name=='mantle':
        ramp.color_ramp.elements[0].color=(.22,.025,.009,1)
        ramp.color_ramp.elements[1].color=(.95,.31,.045,1)
        links.new(noise.outputs['Fac'],ramp.inputs['Fac'])
        links.new(ramp.outputs['Color'],bsdf.inputs['Base Color'])
    elif name=='outer_core':
        wave=nodes.new('ShaderNodeTexWave')
        wave.wave_type='BANDS'
        wave.bands_direction='Z'
        wave.inputs['Scale'].default_value=7
        ramp.color_ramp.elements[0].color=(.36,.09,.015,1)
        ramp.color_ramp.elements[1].color=(1,.54,.10,1)
        links.new(wave.outputs['Color'],ramp.inputs['Fac'])
        links.new(ramp.outputs['Color'],bsdf.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.08 if name in ('crust','mantle') else .035
    bump.inputs['Distance'].default_value=.035
    links.new(noise.outputs['Fac'],bump.inputs['Height'])
    links.new(bump.outputs['Normal'],bsdf.inputs['Normal'])
    return mat

layers=[
    ('crust',3.15,(.22,.29,.31),.78,0,0),
    ('mantle',2.72,(.68,.15,.055),.58,.6,0),
    ('outer_core',1.75,(.77,.39,.13),.32,.18,.55),
    ('inner_core',.82,(1,.76,.29),.28,2.5,.25),
]

# Remove a front-facing quadrant. The solver cuts actual curved volume.
bpy.ops.mesh.primitive_cube_add(size=1,location=(2.5,-2.5,0))
cutter=bpy.context.object
cutter.name='quarter_cut_cutter'
cutter.dimensions=(5,5,8)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)

# Drill a radius-controlled vertical bore through the Earth.
bpy.ops.mesh.primitive_cylinder_add(vertices=128,radius=.17,depth=8,location=(0,0,0))
bore=bpy.context.object
bore.name='axial_tunnel_cutter'

for name,radius,color,rough,glow,metal in layers:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=radius)
    sphere=bpy.context.object
    sphere.name=name
    sphere.data.materials.append(material(name,color,rough,glow,metal))
    bpy.ops.object.shade_smooth()
    subdivision=sphere.modifiers.new('smooth sphere before cut','SUBSURF')
    subdivision.levels=2
    subdivision.render_levels=2
    bpy.context.view_layer.objects.active=sphere
    bpy.ops.object.modifier_apply(modifier=subdivision.name)
    for target in (cutter,bore):
        modifier=sphere.modifiers.new('physical_cut','BOOLEAN')
        modifier.operation='DIFFERENCE'
        modifier.solver='EXACT'
        modifier.object=target
        bpy.context.view_layer.objects.active=sphere
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    normal=sphere.modifiers.new('weighted cut-face normals','WEIGHTED_NORMAL')
    normal.keep_sharp=True

bpy.data.objects.remove(bore,do_unlink=True)

# Independent thin liner hides coplanar Boolean seams and catches warm light.
liner_outer= .169
liner_inner= .145
bpy.ops.mesh.primitive_cylinder_add(vertices=128,radius=liner_outer,depth=6.35)
liner=bpy.context.object
liner.name='smooth tunnel wall'
bpy.ops.object.shade_smooth()
bpy.ops.mesh.primitive_cylinder_add(vertices=128,radius=liner_inner,depth=6.5)
inner_cutter=bpy.context.object
mod=liner.modifiers.new('hollow bore','BOOLEAN')
mod.operation='DIFFERENCE'
mod.object=inner_cutter
bpy.context.view_layer.objects.active=liner
bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.data.objects.remove(inner_cutter,do_unlink=True)
front_cut=liner.modifiers.new('open cutaway side','BOOLEAN')
front_cut.operation='DIFFERENCE'
front_cut.solver='EXACT'
front_cut.object=cutter
bpy.ops.object.modifier_apply(modifier=front_cut.name)
bpy.data.objects.remove(cutter,do_unlink=True)
liner.data.materials.append(material('tunnel wall',(.006,.012,.019),.75,0,0))
bevel=liner.modifiers.new('rounded tunnel rims','BEVEL')
bevel.width=.035
bevel.segments=3
liner.modifiers.new('weighted wall normals','WEIGHTED_NORMAL')

def light(name,loc,power,color,size):
    bpy.ops.object.light_add(type='AREA',location=loc)
    obj=bpy.context.object
    obj.name=name
    obj.data.energy=power
    obj.data.color=color
    obj.data.shape='DISK'
    obj.data.size=size
    obj.rotation_euler=(Vector((0,0,0))-obj.location).to_track_quat('-Z','Y').to_euler()

light('warm key',(-6,-6,8),650,(1,.75,.55),7)
light('cyan rim',(4,4,6),850,(.31,.72,1),5)
light('cutaway fill',(5,-5,1),300,(1,.36,.16),4)
light('rear cyan rim',(2,5,1),1200,(.30,.68,1),3)
light('bore fill',(.2,-1,2),8,(1,.48,.19),2)

# Sparse physical star points complement the procedural World shader.
rng=random.Random(56)
star_mat=bpy.data.materials.new('distant stars')
star_mat.diffuse_color=(.35,.55,.85,1)
star_mat.use_nodes=True
star_bsdf=star_mat.node_tree.nodes.get('Principled BSDF')
star_bsdf.inputs['Emission Color'].default_value=(.38,.62,1,1)
star_bsdf.inputs['Emission Strength'].default_value=1.8
for index in range(130):
    x=rng.uniform(-7,7)
    z=rng.uniform(-10,10)
    if x*x+z*z<12:
        continue
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=rng.uniform(.008,.023),location=(x,5,z))
    star=bpy.context.object
    star.name=f'star_{index:03d}'
    star.data.materials.append(star_mat)
bpy.ops.object.camera_add(location=(6,-11,5))
camera=bpy.context.object
camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.type='ORTHO'
camera.data.ortho_scale=9
scene.camera=camera

out=Path(__file__).resolve().parents[2]/'episodes'/'EP_056'/'renders'/'planet_cutaway_v3.png'
out.parent.mkdir(parents=True,exist_ok=True)
scene.render.filepath=str(out)
bpy.ops.render.render(write_still=True)

# Keep the actual geometry and lighting editable for the episode renderer.
bpy.ops.wm.save_as_mainfile(filepath=str(out.parent.parent/'planet_boolean_v3.blend'))

# Look-development angles are diagnostic stills, not substitutes for finished shots.
for label, location, scale in (
    ('wide', (8,-12,6), 10),
    ('tunnel', (1.5,-8,6), 6.5),
    ('reverse', (-7,-10,3), 9),
):
    camera.location=location
    camera.rotation_euler=(Vector((0,0,0))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=scale
    scene.render.filepath=str(out.parent/f'planet_{label}_v3.png')
    bpy.ops.render.render(write_still=True)
