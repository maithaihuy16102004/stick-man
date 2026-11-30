"""One Blender 3D cutaway asset for EP_056; view and story remain data-driven upstream."""
from pathlib import Path
import bpy, math
from mathutils import Vector

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
scene.render.engine='BLENDER_EEVEE'
scene.render.resolution_x=1080; scene.render.resolution_y=1920
scene.render.resolution_percentage=100
scene.render.film_transparent=True
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
scene.world.color=(.025,.035,.065)

def mat(name,color,rough=.6,emit=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Emission Color'].default_value=(*color,1)
    p.inputs['Emission Strength'].default_value=emit
    noise=m.node_tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=7
    bump=m.node_tree.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.08
    bump.inputs['Distance'].default_value=.04
    m.node_tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
    m.node_tree.links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return m

ocean=mat('ocean',(.025,.13,.31),.37)
crust=mat('crust',(.16,.38,.35),.78)
mantle=mat('mantle',(.82,.22,.045),.7,.22)
outer=mat('outer core',(.98,.48,.08),.38,.45)
inner=mat('inner core',(1,.82,.28),.25,.75)
bpy.ops.mesh.primitive_uv_sphere_add(segments=96,ring_count=48,radius=3.05,location=(0,0,0))
globe=bpy.context.object;globe.name='Earth volume';globe.data.materials.append(ocean)

def annulus(name,rin,rout,z,material):
    verts=[];faces=[];n=128
    for r in (rin,rout):
        for i in range(n):
            a=2*math.pi*i/n
            verts.append((r*math.cos(a),r*math.sin(a),z))
    for i in range(n): faces.append((i,(i+1)%n,n+(i+1)%n,n+i))
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    obj=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)

annulus('exposed crust',2.82,3.04,3.05,crust)
annulus('mantle cutaway',1.65,2.82,3.06,mantle)
annulus('outer core cutaway',.78,1.65,3.07,outer)
annulus('inner core cutaway',0,.78,3.08,inner)

# A physical dark channel crossing the visible section.
channel=mat('tunnel wall',(.012,.018,.027),.85)
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,3.14))
tunnel=bpy.context.object;tunnel.name='diametral tunnel';tunnel.dimensions=(.28,6.14,.07)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
tunnel.data.materials.append(channel)

bpy.ops.object.light_add(type='AREA',location=(-4,4,9))
bpy.context.object.data.energy=850;bpy.context.object.data.size=7
bpy.ops.object.light_add(type='AREA',location=(4,-3,7))
bpy.context.object.data.energy=500;bpy.context.object.data.size=5
bpy.ops.object.camera_add(location=(0,-.4,14))
cam=bpy.context.object
target=Vector((0,0,0))
cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type='ORTHO';cam.data.ortho_scale=10.1
scene.camera=cam
out=Path(__file__).resolve().parents[2]/'episodes'/'EP_056'/'renders'/'planet_cutaway.png'
out.parent.mkdir(parents=True,exist_ok=True)
scene.render.filepath=str(out)
bpy.ops.render.render(write_still=True)
