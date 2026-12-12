# Renders a quay row meeting a short bridge over water at -5.25 (river kit check).
# Usage: blender -b --factory-startup --python quay_scene.py -- MODELS_DIR OUT.png
# MODELS_DIR holds quay-wall.glb, quay-wall-steps.glb, quay-corner.glb, bridge-arches-short.glb.
import math, os, sys
import bpy
from mathutils import Vector

d, out = sys.argv[sys.argv.index('--') + 1:][:2]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

def put(name, x, y, rot=0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(d, name + '.glb'))
    for o in set(bpy.data.objects) - before:
        if o.parent is None:
            o.location = (x, y, 0)
            o.rotation_mode = 'XYZ'
            o.rotation_euler = (0, 0, math.radians(rot))

# Land row y -0.5..0.5, water toward -y (glTF +Z of each piece faces Blender -y).
for x in (0.5, 1.5, 2.5):
    put('quay-wall', x, 0)
put('quay-wall-steps', 4.0, 0)
for x in (5.5, 6.5):
    put('quay-wall', x, 0)
put('bridge-arches-short', 10.0, -3.0)  # end tile at y -0.5..0.5; its far end tile (y -6.5..-5.5) stands alone
for x in (13.5, 14.5, 15.5):
    put('quay-wall', x, 0)
put('quay-corner', 16.5, 0)  # water on -y and +x
for y in (1.0, 2.0, 3.0):
    put('quay-wall', 16.5, y, 90)  # face toward +x

def plane(name, lo, hi, z, rgb):
    bpy.ops.mesh.primitive_plane_add(size=1, location=((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, z))
    p = bpy.context.object
    p.scale = (hi[0] - lo[0], hi[1] - lo[1], 1)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*rgb, 1)
    bsdf.inputs['Roughness'].default_value = 0.35 if name == 'water' else 0.9
    p.data.materials.append(m)

srgb = lambda h: tuple(((int(h[i:i + 2], 16) / 255) ** 2.2) for i in (0, 2, 4))
plane('water', (-10, -20), (30, 10), -5.25, srgb('56645E'))
plane('street', (0, 0.5), (16.0, 8), -0.002, srgb('6E6A63'))

scene = bpy.context.scene
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(40), 0, math.radians(30)))
bpy.context.object.data.energy = 3.0
bpy.context.object.data.angle = math.radians(12)
w = bpy.data.worlds.new('w'); scene.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.62, 0.66, 0.72, 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.1
for engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT', 'CYCLES'):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        pass
scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
scene.collection.objects.link(cam); scene.camera = cam
cam.data.lens = 35
target = Vector((8.5, -1.5, -2.5))
az, el, dist = math.radians(-35), math.radians(50), 26
direction = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
cam.location = target + direction * dist
cam.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
