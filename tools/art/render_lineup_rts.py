# Renders soldiers (or any small units) in a row at the RTS camera angle (50° down) and at game size, twice:
# the back row with the neutral TeamColor, the front row with TeamColor tinted like UnitVisual.SetTeamColor
# (army colour lerped 0.62 from a dark olive grey, times the texture).
# Usage:
#   blender -b --factory-startup --python tools/art/render_lineup_rts.py -- OUT.png PIXELS_PER_TILE MODEL.glb [...]
# ponytail: one team colour (red) and one fixed light; the camera is orthographic, the game's is a perspective one.
import math
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
out, ppt, files = args[0], float(args[1]), args[2:]
scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

ARMY = Vector((0.80, 0.16, 0.12))
tint = Vector((0.24, 0.25, 0.22)).lerp(ARMY, 0.62)
SPACING = 1.1
HEIGHT = 1.30  # ponytail: the game scales every soldier to its heightTiles, 1.30 for all of them
for row, tinted in ((0, False), (1, True)):
    for i, path in enumerate(files):
        before, acts = set(bpy.data.objects), set(bpy.data.actions)
        bpy.ops.import_scene.gltf(filepath=path, disable_bone_shape=True)
        new = [o for o in bpy.data.objects if o not in before]
        idle = [a for a in bpy.data.actions if a not in acts and a.name.split('.')[0] == 'idle']
        for o in new:
            if idle and o.type == 'ARMATURE' and o.animation_data:
                o.animation_data.action = idle[0]
            if o.parent is None:
                o.location = ((i - (len(files) - 1) / 2) * SPACING, -row * 1.6, 0)
                root = o
            if tinted and o.type == 'MESH':
                for slot in o.material_slots:
                    if slot.material and slot.material.name.split('.')[0] == 'TeamColor':
                        m = slot.material.copy(); slot.material = m
                        nt = m.node_tree
                        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
                        src = bsdf.inputs['Base Color'].links[0].from_socket if bsdf.inputs['Base Color'].links else None
                        mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
                        mul.inputs['Factor'].default_value = 1.0
                        mul.inputs['B'].default_value = (*tint, 1)
                        if src:
                            nt.links.new(src, mul.inputs['A'])
                        nt.links.new(mul.outputs['Result'], bsdf.inputs['Base Color'])
        scene.frame_set(0)
        dg = bpy.context.evaluated_depsgraph_get()
        top = max((o.evaluated_get(dg).matrix_world @ v.co).z
                  for o in new if o.type == 'MESH' for v in o.evaluated_get(dg).data.vertices)
        root.scale = (HEIGHT / top,) * 3
scene.frame_set(0)

bpy.ops.mesh.primitive_plane_add(size=200)
g = bpy.data.materials.new('ground'); g.use_nodes = True
g.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.42, 0.36, 0.27, 1)
bpy.context.object.data.materials.append(g)
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(40), 0, math.radians(35)))
bpy.context.object.data.energy = 3.5
w = bpy.data.worlds.new('w'); scene.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.55, 0.6, 0.68, 1)

scene.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'CYCLES'
width_tiles = len(files) * SPACING + 1.0
scene.render.resolution_x = int(width_tiles * ppt)
scene.render.resolution_y = int(4.2 * ppt)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam); scene.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = width_tiles
el = math.radians(50)
centre = Vector((0, -0.8, 0.6))
d = Vector((0, -math.cos(el), math.sin(el)))  # looking at the soldiers' fronts (glTF +z = Blender -y)
cam.location = centre + d * 20
cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print('render_lineup_rts: wrote', out)
