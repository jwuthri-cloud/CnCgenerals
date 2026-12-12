# Renders a street row of the Haussmann kit to check that the modules tile.
# Usage: blender -b --factory-startup --python street_row.py -- MODELS_DIR OUT_DIR
# MODELS_DIR holds paris-<model>-codex/<model>.glb. Writes street-row.png (50° game view) and street-row-front.png.
# ponytail: fixed layout and cameras; this is a review picture, not a placer.
import math
import os
import sys

import bpy
from mathutils import Vector

models_dir, out_dir = sys.argv[sys.argv.index('--') + 1:][:2]
os.makedirs(out_dir, exist_ok=True)
scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

# (model, x centre, y centre, yaw degrees). Blender axes: street fronts face -y; the row runs along x.
# Corner fronts are -y and +x; yaw -90 turns them to -x and -y (the left end of the row).
ROW = [
    ('corner', -5.5, 0, -90), ('facade-2-shops', -3.5, 0, 0), ('facade-2-doors', -1.5, 0, 0),
    ('facade-2-damaged', 0.5, 0, 0), ('facade-1', 2.0, 0, 0), ('facade-2-ruin', 3.5, 0, 0),
    ('corner-damaged', 5.5, 0, 0),
    # side streets: facades turned to face -x (left) and +x (right), behind the corners
    ('facade-2-doors', -5.5, 2, -90), ('facade-2-shops', 5.5, 2, 90),
    # block interior
    ('roof-fill', -3.5, 2, 0), ('roof-fill', -1.5, 2, 0), ('roof-fill', 0.5, 2, 0), ('roof-fill', 2.5, 2, 0),
    ('roof-fill', 3.5, 2, 0),  # overlaps the one before by 1 tile: the block is 9 wide
]
for model, x, y, yaw in ROW:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(models_dir, f'paris-{model}-codex', f'{model}.glb'))
    new = [o for o in bpy.data.objects if o not in before]
    for r in [o for o in new if o.parent is None]:
        r.location = (x, y, 0)
        r.rotation_mode = 'XYZ'
        r.rotation_euler = (r.rotation_euler.x, r.rotation_euler.y, math.radians(yaw))

bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
mat = bpy.data.materials.new('asphalt')
mat.use_nodes = True
mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.07, 0.075, 0.08, 1)
bpy.context.object.data.materials.append(mat)
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(40), 0, math.radians(30)))
bpy.context.object.data.energy = 3.0
bpy.context.object.data.angle = math.radians(10)
world = bpy.data.worlds.new('w')
scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.6, 0.64, 0.7, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.1
for engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT', 'CYCLES'):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        pass
scene.render.resolution_x, scene.render.resolution_y = 1600, 900
scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
scene.collection.objects.link(cam)
scene.camera = cam
target = Vector((0, 0.5, 1.0))
for name, az, el, dist in (('street-row', -20, 50, 15), ('street-row-front', -15, 14, 18)):
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.location = target + d * dist
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 35
    scene.render.filepath = os.path.join(out_dir, name + '.png')
    bpy.ops.render.render(write_still=True)
print('street_row: wrote', out_dir)
