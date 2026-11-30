"""Run inside Blender: blender -b -t 0 --python blender_scene_builder.py -- spec.json output.png."""
from __future__ import annotations
import json
import math
import sys
from pathlib import Path


def build(spec: dict, output: Path) -> None:
    import bpy
    from mathutils import Vector
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES' if spec.get('renderer') == 'cycles' else 'BLENDER_EEVEE'
    scene.render.resolution_x = int(spec.get('width', 1080))
    scene.render.resolution_y = int(spec.get('height', 1920))
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.film_transparent = False
    scene.world.color = (0.08, 0.11, 0.17)
    if scene.render.engine == 'CYCLES':
        scene.cycles.samples = int(spec.get('samples', 32))
    else:
        scene.render.image_settings.color_mode = 'RGBA'

    def material(name, color, roughness=.7):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bsdf = nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = (*color, 1)
        bsdf.inputs['Roughness'].default_value = roughness
        noise = nodes.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value = 14
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .13
        bump.inputs['Distance'].default_value = .045
        mat.node_tree.links.new(noise.outputs['Fac'], bump.inputs['Height'])
        mat.node_tree.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
        return mat

    def cube(name, center, size, color, roughness=.7):
        bpy.ops.mesh.primitive_cube_add(size=1, location=center)
        obj = bpy.context.object
        obj.name = name
        obj.dimensions = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.data.materials.append(material(name + '_mat', color, roughness))
        bevel = obj.modifiers.new('Soft edges', 'BEVEL')
        bevel.width = min(size)*.025
        bevel.segments = 2
        obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
        return obj

    palette = spec.get('palette', {})
    floor = tuple(palette.get('floor', (.15,.18,.23)))
    cube('ground', (0,0,-.15), (40,40,.3), floor, .85)
    kind = spec.get('scene_type', 'scientific_void_stage')
    if kind == 'deep_urban_street':
        for side in (-1,1):
            for index in range(4):
                x = side*(3.2 + index*.25)
                y = index*5-8
                height = 5 + index%3*2
                cube(f'building_{side}_{index}', (x,y,height/2), (2.5,3.5,height), (.20+.03*index,.26,.34))
                for level in range(1, int(height)):
                    cube(f'window_{side}_{index}_{level}', (x-side*1.27,y,level), (.05,.55,.45), (.9,.62,.28))
    elif kind == 'cutaway_planetary_model':
        radii = spec.get('radii', [2.8,2.3,1.4,.8])
        colors = spec.get('layer_colors', [[.27,.3,.34],[.72,.21,.08],[.5,.55,.62],[1,.67,.25]])
        for index, radius in enumerate(radii):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=radius, location=(0,0,3))
            obj=bpy.context.object; obj.name=f'planet_layer_{index}'
            obj.data.materials.append(material(obj.name+'_mat', tuple(colors[index])))
            obj.location.x = index*.55
    elif kind != 'scientific_void_stage':
        raise ValueError(f'unsupported scene_type: {kind}')
    for item in spec.get('objects', []):
        cube(item['id'], tuple(item['center']), tuple(item['size']), tuple(item.get('color', [.4,.5,.6])))

    bpy.ops.object.light_add(type='AREA', location=(2,-6,9))
    bpy.context.object.data.energy = 850
    bpy.context.object.data.shape = 'DISK'
    bpy.context.object.data.size = 7
    bpy.ops.object.camera_add(location=tuple(spec.get('camera_position', (0,-12,6))))
    camera = bpy.context.object
    target = Vector(spec.get('camera_target', (0,0,2)))
    camera.rotation_euler = (target - camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.type = 'PERSP'
    camera.data.lens = float(spec.get('lens', 35))
    scene.camera = camera
    scene.render.filepath = str(output)
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    build(json.loads(Path(args[0]).read_text(encoding='utf-8')), Path(args[1]))
