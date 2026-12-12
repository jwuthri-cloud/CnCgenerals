# The street-props line-up: the 14 props on a 1-tile grid around the game's tank, in true game scale.
# Usage (from the repo root):
#   blender -b --factory-startup --python docs/art/codex-paris-street/lineup.py -- OUT.png TANK.glb:LENGTH PROP.glb ...
# Props keep their size (1 unit = 1 tile); the tank is scaled so its longer side is LENGTH. Grid of 5 columns,
# 2.6 tiles apart, the tank first; one 50° view under an overcast sky on grey ground.
# ponytail: fixed grid and camera; add per-prop labels if a review needs them.
import math
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
out, specs = args[0], args[1:]
scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

STEP, COLS = 2.6, 5
for i, spec in enumerate(specs):
    path, _, length = spec.partition(':')
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    pivot = bpy.data.objects.new('pivot', None)
    scene.collection.objects.link(pivot)
    for o in new:
        if o.parent is None:
            o.parent = pivot
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == 'MESH' for c in o.bound_box]
    sx = max(p.x for p in pts) - min(p.x for p in pts)
    sy = max(p.y for p in pts) - min(p.y for p in pts)
    if length:
        s = float(length) / max(sx, sy)
        pivot.scale = (s, s, s)
    pivot.location = ((i % COLS) * STEP, -(i // COLS) * STEP, 0)

# Ground with a 1-tile grid (a checker of two greys), sun, sky.
rows = math.ceil(len(specs) / COLS)
cx, cy = (COLS - 1) * STEP / 2, -(rows - 1) * STEP / 2
bpy.ops.mesh.primitive_plane_add(size=60, location=(cx, cy, 0))
mat = bpy.data.materials.new('ground')
mat.use_nodes = True
nt = mat.node_tree
checker = nt.nodes.new('ShaderNodeTexChecker')
checker.inputs['Scale'].default_value = 60
checker.inputs['Color1'].default_value = (0.30, 0.31, 0.32, 1)
checker.inputs['Color2'].default_value = (0.26, 0.27, 0.28, 1)
nt.links.new(checker.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
bpy.context.object.data.materials.append(mat)
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(40), 0, math.radians(35)))
bpy.context.object.data.energy = 2.5
bpy.context.object.data.angle = math.radians(20)
world = bpy.data.worlds.new('w')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.62, 0.66, 0.72, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.1

for engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT', 'CYCLES'):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        pass
scene.render.resolution_x, scene.render.resolution_y = 1920, 1200
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type = 'ORTHO'
cam.data.ortho_scale = COLS * STEP + 1.0
az, el = math.radians(-25), math.radians(50)
d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
centre = Vector((cx, cy, 0.4))
cam.location = centre + d * 30
cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print('lineup: wrote', out)
