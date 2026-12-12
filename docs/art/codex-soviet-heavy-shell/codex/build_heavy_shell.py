"""Build an original RTS projectile, export its game mesh, then render two views."""

import json
import math
import os
import struct

import bpy
from mathutils import Euler, Matrix, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "heavy-shell.glb")
PREVIEW = os.path.join(HERE, "preview.png")
SIDES = 32
PAINT, DARK, COPPER = range(3)


def material(name, hex_rgb, metallic, roughness):
    # Blender's shader and glTF base-color factors both take linear RGB.
    def linear(byte):
        x = byte / 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4

    color = tuple(linear(x) for x in bytes.fromhex(hex_rgb)) + (1.0,)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = color
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return mat


def profile():
    # Each row gives distance along flight, radius, and the material of
    # the strip leading to the NEXT row. Equal distances form flat steps.
    rings = [
        (-0.3000, 0.0525, DARK),
        (-0.2965, 0.0560, DARK),
        (-0.2870, 0.0560, DARK),
        (-0.2855, 0.0553, PAINT),
        (-0.2360, 0.0640, PAINT),
        (-0.2290, 0.0645, PAINT),
        (-0.2110, 0.0645, COPPER),
        (-0.2110, 0.0653, COPPER),
        (-0.2090, 1.0 / 15.0, COPPER),
        (-0.1740, 1.0 / 15.0, COPPER),
        (-0.1720, 0.0653, COPPER),
        (-0.1720, 0.0645, PAINT),
        ( 0.0550, 0.0645, PAINT),
    ]

    # A circular arc tangent to the straight body at the shoulder.
    start, radius, _ = rings[-1]
    run = 0.2530 - start
    drop = radius - 0.0222
    arc_radius = (run * run + drop * drop) / (2.0 * drop)
    for i in range(1, 11):
        offset = run * i / 10.0
        r = radius - arc_radius + math.sqrt(arc_radius**2 - offset**2)
        rings.append((start + offset, r, PAINT))

    rings.extend([
        (0.2530, 0.0212, DARK),
        (0.2550, 0.0208, DARK),
        (0.2590, 0.0201, DARK),
        (0.2920, 0.0096, DARK),
        (0.2970, 0.0076, DARK),
        (0.3000, 0.0047, DARK),
    ])
    return rings


def build_shell(scene):
    root = bpy.data.objects.new("HeavyShell", None)
    root.empty_display_size = 0.08
    scene.collection.objects.link(root)

    rings = profile()
    vertices, faces, surfaces = [], [], []
    # In the XZ plane, increasing angle winds toward Blender -Y (glTF +Z).
    for distance, radius, _ in rings:
        for j in range(SIDES):
            angle = math.tau * j / SIDES
            vertices.append((radius * math.cos(angle), -distance, radius * math.sin(angle)))

    for i, (distance, _, slot) in enumerate(rings[:-1]):
        smooth = not math.isclose(distance, rings[i + 1][0], abs_tol=1e-9)
        for j in range(SIDES):
            a = i * SIDES + j
            b = i * SIDES + (j + 1) % SIDES
            faces.append((a, b, b + SIDES, a + SIDES))
            surfaces.append((slot, smooth))

    # Both end disks share their perimeter vertices with the turned surface.
    for i in (0, len(rings) - 1):
        center = len(vertices)
        vertices.append((0.0, -rings[i][0], 0.0))
        for j in range(SIDES):
            a = i * SIDES + j
            b = i * SIDES + (j + 1) % SIDES
            faces.append((center, b, a) if i == 0 else (center, a, b))
            surfaces.append((DARK, False))

    mesh = bpy.data.meshes.new("Body")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material("Paint", "4E5245", 0.10, 0.71))
    mesh.materials.append(material("Dark", "303538", 0.58, 0.56))
    mesh.materials.append(material("Copper", "8A5A3C", 0.64, 0.58))
    for face, (slot, smooth) in zip(mesh.polygons, surfaces):
        face.material_index = slot
        face.use_smooth = smooth

    # Keep the cylinder and metal rims straight across their full lengths.
    # The ogive and the shallow transition into the tail shade continuously.
    for edge in mesh.edges:
        a, b = edge.vertices
        i = a // SIDES
        if i == b // SIDES and i in {1, 2, 3, 8, 9}:
            edge.use_edge_sharp = True
    mesh.update()
    body = bpy.data.objects.new("Body", mesh)
    scene.collection.objects.link(body)
    body.parent = root
    return body


def export_shell():
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(
        filepath=GLB,
        export_format='GLB',
        export_yup=True,
        export_apply=True,
        export_materials='EXPORT',
        export_normals=True,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
    )

    # Count the actual indices across the material primitives in the GLB.
    with open(GLB, "rb") as stream:
        magic, version, _, size, chunk = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, chunk) != (b"glTF", 2, b"JSON"):
            raise ValueError("Expected a glTF 2.0 binary with a JSON header")
        doc = json.loads(stream.read(size))
    triangles = 0
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            if prim.get("mode", 4) != 4:
                raise ValueError("Expected triangle primitives")
            triangles += doc["accessors"][prim["indices"]]["count"] // 3
    if triangles != 1856:
        raise ValueError(f"Expected 1856 exported triangles, found {triangles}")
    print(f"Exported {GLB} with {triangles} triangles")


def render_preview(scene, body):
    # The export is complete. Stage two linked instances in one ortho frame.
    body.hide_render = True
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.filepath = PREVIEW
    scene.view_settings.view_transform = 'AgX'

    sky = bpy.data.worlds.new("Sand")
    sky.use_nodes = True
    background = sky.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.76, 0.565, 0.345, 1.0)
    background.inputs["Strength"].default_value = 1.0
    scene.world = sky

    def stage(name, data):
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.parent = body.parent
        return obj

    # Look down 50 degrees. Roll the frame to keep the lower view nearly
    # horizontal while exposing the flat base at the left.
    elevation = math.radians(50)
    yaw = math.radians(40)
    roll = math.atan2(math.sin(yaw) * math.sin(elevation), math.cos(yaw)) - math.radians(5)
    view = Matrix.Rotation(math.pi / 2 - elevation, 3, 'X') @ Matrix.Rotation(roll, 3, 'Z')
    camera = stage("PreviewCamera", bpy.data.cameras.new("PreviewCamera"))
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 0.80
    camera.rotation_euler = view.to_euler()
    camera.location = view @ Vector((0, 0, 2.0))
    scene.camera = camera

    side = stage("Profile", body.data)
    side.location = view @ Vector((0, 0.098, 0))
    side.rotation_euler = (view @ Matrix.Rotation(math.pi / 2, 3, 'Z')).to_euler()
    above = stage("Elevated", body.data)
    above.location = view @ Vector((0.010, -0.090, 0))
    above.rotation_euler = Euler((0, 0, math.pi / 2 + yaw))

    def light(name, kind, offset, power, color):
        lamp = stage(name, bpy.data.lights.new(name, kind))
        lamp.location = view @ Vector(offset)
        lamp.rotation_euler = (-lamp.location).to_track_quat('-Z', 'Y').to_euler()
        lamp.data.energy = power
        lamp.data.color = color
        return lamp.data

    sun = light("Sun", 'SUN', (-0.55, 0.90, 0.70), 3.2, (1.0, 0.86, 0.68))
    sun.angle = math.radians(9)
    fill = light("SkyFill", 'AREA', (0.3, -0.4, 0.7), 7.0, (0.76, 0.86, 1.0))
    fill.size = 1.2
    rim = light("Rim", 'AREA', (0.15, 0.48, -0.34), 12.0, (1.0, 0.91, 0.77))
    rim.size = 0.65
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    body = build_shell(scene)
    export_shell()
    render_preview(scene, body)


if __name__ == "__main__":
    main()
