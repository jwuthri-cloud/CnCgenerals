# Renders review views of GLB models with Blender, headless.
# Usage:
#   blender -b --factory-startup --python tools/art/render_views.py -- OUT_DIR MODEL.glb[:LENGTH[:YAW]] [MODEL2.glb[:LENGTH[:YAW]] ...]
# Each model is scaled so its longer horizontal side is LENGTH (default: unchanged), set on the ground,
# turned YAW degrees about the up axis (Blender z, to face a file's front like the others),
# and the models are placed in a row along -x. Writes front34.png, side.png, top.png and rts50.png.
# ponytail: one fixed light rig and camera set; add per-model framing when a review needs it.
import math
import os
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
out_dir, specs = args[0], args[1:]
os.makedirs(out_dir, exist_ok=True)

scene = bpy.context.scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)


def world_box(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == 'MESH' for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


cursor_x = 0.0
everything = []
for spec in specs:
    path, length, yaw = (spec.split(':') + ['', ''])[:3]
    before = set(bpy.data.objects)
    actions_before = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=path, disable_bone_shape=True)
    new = [o for o in bpy.data.objects if o not in before]
    # An animated model is shown in the first frame of its idle clip, the pose the game measures.
    idle = [a for a in bpy.data.actions if a not in actions_before and a.name.split('.')[0] == 'idle']
    for o in new:
        if idle and o.type == 'ARMATURE' and o.animation_data:
            o.animation_data.action = idle[0]
    roots = [o for o in new if o.parent is None or o.parent not in new]
    pivot = bpy.data.objects.new('pivot_' + os.path.basename(path), None)
    scene.collection.objects.link(pivot)
    for r in roots:
        r.parent = pivot
    bpy.context.view_layer.update()
    lo, hi = world_box(new)
    size = hi - lo
    scale = float(length) / max(size.x, size.y) if length else 1.0
    pivot.scale = (scale, scale, scale)
    pivot.rotation_euler = (0, 0, math.radians(float(yaw or 0)))
    bpy.context.view_layer.update()
    lo, hi = world_box(new)
    width = hi.x - lo.x
    pivot.location = (cursor_x - (lo.x + hi.x) / 2 - width / 2, -(lo.y + hi.y) / 2, -lo.z)
    cursor_x -= width + 0.6
    everything += new

bpy.context.view_layer.update()
lo, hi = world_box(everything)
centre = (lo + hi) / 2
radius = (hi - lo).length / 2

# Ground, sun, sky.
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
ground = bpy.context.object
mat = bpy.data.materials.new('ground')
mat.use_nodes = True
mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.42, 0.36, 0.27, 1)
ground.data.materials.append(mat)
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(50), 0, math.radians(35)))
bpy.context.object.data.energy = 3.5
bpy.context.object.data.angle = math.radians(3)
world = bpy.data.worlds.new('w')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.55, 0.6, 0.68, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.9

for engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT', 'CYCLES'):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        pass
if scene.render.engine == 'CYCLES':
    scene.cycles.samples = 64
scene.render.resolution_x, scene.render.resolution_y = 1280, 800
scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'

cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
scene.collection.objects.link(cam)
scene.camera = cam

# glTF +z (front) imports as Blender -y. Views are named from the model's front.
views = {
    'front34': (math.radians(-55), math.radians(25), 35),  # azimuth from front (-y), elevation, lens
    'side': (math.radians(-90), math.radians(8), 35),
    'top': (0.0, math.radians(89.9), 35),
    'rts50': (math.radians(-35), math.radians(50), 35),
}
for name, (az, el, lens) in views.items():
    cam.data.lens = lens
    dist = radius * 2.3
    direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = centre + direction * dist
    cam.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = os.path.join(out_dir, name + '.png')
    bpy.ops.render.render(write_still=True)
print('render_views: wrote', out_dir)
