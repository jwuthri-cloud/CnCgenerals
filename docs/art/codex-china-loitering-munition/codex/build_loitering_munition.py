"""Build a small, original RTS flight model, export it, then light two views."""

import json
import math
import os
import struct

import bpy
from mathutils import Matrix, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "loitering-munition.glb")
PREVIEW = os.path.join(HERE, "preview.png")
PAINT, DARK, BAND = range(3)
PIVOT_Y = 0.239
EXPECTED = {"Body": 1500, "Propeller": 300}


def linear_rgba(rgb):
    """Convert the artist's sRGB swatches to scene-linear values."""
    def linear(byte):
        c = byte / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return tuple(linear(int(rgb[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)


def material(name, rgb, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = linear_rgba(rgb)
    mat.roughness = roughness
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = 0.0
    return mat


class Geometry:
    """Closed shells sharing a mesh. Coordinates here are in the root frame."""

    def __init__(self):
        self.vertices = []
        self.faces = []
        self.surface = []

    def ring(self, coords):
        first = len(self.vertices)
        self.vertices.extend(coords)
        return list(range(first, len(self.vertices)))

    def face(self, indices, color, smooth=False):
        self.faces.append(indices)
        self.surface.append((color, smooth))

    def bridge(self, a, b, colors, smooth=False):
        for i, color in enumerate(colors):
            j = (i + 1) % len(a)
            self.face((a[i], b[i], b[j], a[j]), color, smooth)

    def lathe(self, segments, profile):
        # Each row gives Y, radius and the material of the incoming strip.
        circle = [(math.cos(math.tau * i / segments),
                   math.sin(math.tau * i / segments)) for i in range(segments)]
        prev = None
        for y, radius, color in profile:
            ring = self.ring((radius * x, y, radius * z) for x, z in circle)
            if prev is None:
                self.face(ring, color)
            else:
                self.bridge(prev, ring, [color] * segments, smooth=True)
            prev = ring
        self.face(prev[::-1], profile[-1][2])

    def loft(self, degrees, section, stations, edge_colors, tip_color, mirror=False):
        # Clockwise section viewed from the outer end. Each station gives
        # radial distance, front Y, back Y, thickness and tangential offset.
        angle = math.radians(degrees)
        c, s = math.cos(angle), math.sin(angle)
        first_face = len(self.faces)
        prev = None
        for index, (r, front, back, depth, offset) in enumerate(stations):
            points = []
            for u, v in section:
                t = offset + depth * v
                x = c * r - s * t
                points.append((-x if mirror else x, front + u * (back - front),
                               s * r + c * t))
            ring = self.ring(points)
            if prev is None:
                self.face(ring, edge_colors[0])
            else:
                colors = ([tip_color] * len(section)
                          if index == len(stations) - 1 else edge_colors)
                self.bridge(prev, ring, colors)
            prev = ring
        self.face(prev[::-1], tip_color)
        if mirror:
            for i in range(first_face, len(self.faces)):
                self.faces[i] = self.faces[i][::-1]

    def object(self, name, collection, parent, materials, pivot=0.0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x, y - pivot, z) for x, y, z in self.vertices],
                         [], self.faces)
        slots = sorted({color for color, _ in self.surface})
        for color in slots:
            mesh.materials.append(materials[color])
        for polygon, (color, smooth) in zip(mesh.polygons, self.surface):
            polygon.material_index = slots.index(color)
            polygon.use_smooth = smooth
        mesh.update()
        mesh.calc_loop_triangles()
        count = len(mesh.loop_triangles)
        if count != EXPECTED[name]:
            raise RuntimeError(f"{name} has {count} triangles, expected {EXPECTED[name]}")
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        obj.parent = parent
        obj.location = (0, pivot, 0)
        return obj


def build_body():
    body = Geometry()
    # The dark glass forms the very front of the dome. The narrow light
    # stripe is part of the skin, with no overlapping sleeve or decal.
    body.lathe(24, [
        (-0.2500, 0.0040, DARK),
        (-0.2490, 0.0090, DARK),
        (-0.2464, 0.0121, DARK),
        (-0.2440, 0.0130, DARK),
        (-0.2434, 0.0144, PAINT),
        (-0.2390, 0.0193, PAINT),
        (-0.2320, 0.0239, PAINT),
        (-0.2240, 0.0264, PAINT),
        (-0.2150, 0.0276, PAINT),
        (-0.2090, 0.0278, PAINT),
        (-0.2020, 0.0278, PAINT),
        (-0.1910, 0.0278, BAND),
        ( 0.1400, 0.0278, PAINT),
        ( 0.1620, 0.0274, PAINT),
        ( 0.1820, 0.0255, PAINT),
        ( 0.2000, 0.0220, PAINT),
        ( 0.2140, 0.0168, PAINT),
        ( 0.2200, 0.0135, PAINT),
        ( 0.2220, 0.0118, PAINT),
        ( 0.2260, 0.0118, DARK),
        ( 0.2280, 0.0105, DARK),
        ( 0.2290, 0.0078, DARK),
        ( 0.2320, 0.0078, DARK),
    ])

    # One straight shoulder wing, with a wider root, clipped corners and
    # a graphite border that remains visible from either side.
    wing = [
        (0.000, 0.00), (0.040, 0.34), (0.135, 0.49), (0.330, 0.56),
        (0.947, 0.14), (1.000, 0.07), (1.000, -0.09), (0.947, -0.13),
        (0.300, -0.44), (0.135, -0.41), (0.040, -0.30),
    ]
    span = [
        (0.014, -0.043, 0.031, 0.0090, 0.010),
        (0.032, -0.032, 0.021, 0.0060, 0.010),
        (0.047, -0.030, 0.020, 0.0056, 0.010),
        (0.188, -0.030, 0.020, 0.0045, 0.010),
        (0.193, -0.030, 0.020, 0.0045, 0.010),
        (0.200, -0.024, 0.011, 0.0036, 0.010),
    ]
    trim = [DARK, DARK, PAINT, PAINT, DARK, DARK, DARK, PAINT, PAINT, DARK, DARK]
    for mirror in (False, True):
        body.loft(0, wing, span, trim, DARK, mirror=mirror)

    fin = [(0, 0), (0.2, 0.5), (1, 0.105), (1, -0.105), (0.2, -0.5)]
    tail = [
        (0.010, 0.142, 0.220, 0.0060, 0),
        (0.031, 0.152, 0.218, 0.0045, 0),
        (0.073, 0.182, 0.218, 0.0030, 0),
        (0.078, 0.190, 0.213, 0.0025, 0),
    ]
    for angle in (45, 135, 225, 315):
        body.loft(angle, fin, tail, [PAINT] * len(fin), PAINT)
    return body


def build_propeller():
    prop = Geometry()
    prop.lathe(16, [
        (0.231, 0.0086, DARK),
        (0.233, 0.0100, DARK),
        (0.241, 0.0100, DARK),
        (0.246, 0.0084, DARK),
        (0.249, 0.0054, DARK),
        (0.250, 0.0026, DARK),
    ])
    blade = [(0, 0.25), (0.26, 0.50), (0.80, 0.50),
             (1, -0.25), (0.75, -0.50), (0.20, -0.50)]
    outline = [
        (0.006, 0.2350, 0.2430, 0.007,  0.000),
        (0.018, 0.2350, 0.2430, 0.011,  0.001),
        (0.043, 0.2360, 0.2420, 0.015,  0.000),
        (0.062, 0.2365, 0.2415, 0.011, -0.003),
        (0.066, 0.2370, 0.2410, 0.006, -0.004),
    ]
    for angle in (105, 285):
        prop.loft(angle, blade, outline, [DARK] * len(blade), DARK)
    return prop


def check_glb():
    """Inspect the actual GLB JSON chunk using only the standard library."""
    with open(GLB, "rb") as stream:
        magic, version, size, n, tag = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, size, tag) != (b"glTF", 2, os.path.getsize(GLB), b"JSON"):
            raise RuntimeError("Invalid binary glTF header")
        data = json.loads(stream.read(n))

    nodes = data["nodes"]
    roots = data["scenes"][data.get("scene", 0)]["nodes"]
    if len(roots) != 1 or len(nodes) != 3:
        raise RuntimeError("Unexpected GLB node count")
    root = nodes[roots[0]]
    parts = [nodes[i] for i in root.get("children", [])]
    if root["name"] != "LoiteringMunition" or {p["name"] for p in parts} != set(EXPECTED):
        raise RuntimeError("Unexpected GLB hierarchy")
    if {m["name"] for m in data["materials"]} != {"Paint", "Dark", "Band"}:
        raise RuntimeError("Unexpected GLB materials")
    counts = {}
    for part in parts:
        total = 0
        for prim in data["meshes"][part["mesh"]]["primitives"]:
            if prim.get("mode", 4) != 4:
                raise RuntimeError("Expected triangles in the GLB")
            accessor = prim["indices"] if "indices" in prim else prim["attributes"]["POSITION"]
            total += data["accessors"][accessor]["count"] // 3
        counts[part["name"]] = total
    if counts != EXPECTED:
        raise RuntimeError(f"Unexpected exported triangle counts {counts}")
    print(f"Verified {GLB}  {counts}  total {sum(counts.values())}")


def render_preview(asset, body, band):
    # A separate scene instances the same collection twice. The camera
    # looks down -Z, so these rows map each model into the camera frame.
    studio = bpy.data.scenes.new("Preview")
    studio.render.engine = "BLENDER_EEVEE"
    studio.render.resolution_x = 1024
    studio.render.resolution_y = 512
    studio.render.resolution_percentage = 100
    studio.render.image_settings.file_format = "PNG"
    studio.render.image_settings.color_mode = "RGB"
    studio.render.filepath = PREVIEW
    studio.render.film_transparent = False
    studio.view_settings.view_transform = "AgX"
    studio.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("Skylight")
    world.use_nodes = True
    sky = world.node_tree.nodes.get("Background")
    sky.inputs["Color"].default_value = (0.70, 0.83, 1.0, 1.0)
    sky.inputs["Strength"].default_value = 0.45
    studio.world = world

    def place(name, data, location):
        obj = bpy.data.objects.new(name, data)
        studio.collection.objects.link(obj)
        obj.location = location
        return obj

    def view(name, position, yaw, elevation):
        a, e = map(math.radians, (yaw, elevation))
        right = Vector((math.sin(a), math.cos(a), 0))
        eye = Vector((math.cos(a) * math.cos(e), -math.sin(a) * math.cos(e),
                      math.sin(e)))
        obj = place(name, None, position)
        obj.instance_type = 'COLLECTION'
        obj.instance_collection = asset
        obj.rotation_euler = Matrix((right, eye.cross(right), eye)).to_euler()
        obj.color = band.diffuse_color

    view("Side", (-0.287, 0.016, 0.102), 0, 0)
    view("Elevated", (0.276, 0.022, 0.162), 22, 50)
    lens = bpy.data.cameras.new("PreviewCamera")
    lens.type = 'ORTHO'
    lens.ortho_scale = 1.15
    lens.clip_start = 0.01
    lens.clip_end = 10.0
    studio.camera = place("PreviewCamera", lens, (0, 0, 2))

    def light(name, kind, position, color, energy):
        lamp = bpy.data.lights.new(name, kind)
        lamp.energy = energy
        lamp.color = color
        obj = place(name, lamp, position)
        obj.rotation_euler = Vector(position).to_track_quat('Z', 'Y').to_euler()
        return lamp

    sun = light("Sun", 'SUN', (-0.33, 0.51, 1.0), (1, 0.83, 0.62), 3.4)
    sun.angle = math.radians(10)
    fill = light("Soft fill", 'AREA', (0.15, -0.7, 0.46), (0.81, 0.90, 1), 1.6)
    fill.shape = 'DISK'
    fill.size = 1.2

    # Reuse the band shader with per-object color for the preview floor.
    # This temporary connection is made only AFTER the GLB is on disk.
    floor_mesh = bpy.data.meshes.new("Backdrop")
    floor_mesh.from_pydata([(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)],
                           [], [(0, 1, 2, 3)])
    floor_mesh.update()
    floor_mesh.materials.append(band)
    floor = place("Backdrop", floor_mesh, (0, 0, 0))
    floor.color = linear_rgba("D9BB8C")
    old_color = tuple(body.color)
    body.color = band.diffuse_color
    tree = band.node_tree
    info = tree.nodes.new("ShaderNodeObjectInfo")
    tree.links.new(info.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    try:
        result = bpy.ops.render.render(scene=studio.name, write_still=True)
        if 'FINISHED' not in result:
            raise RuntimeError("Preview render did not finish")
    finally:
        tree.nodes.remove(info)
        body.color = old_color
        for obj in list(studio.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.scenes.remove(studio)
        bpy.data.meshes.remove(floor_mesh)
        bpy.data.cameras.remove(lens)
        bpy.data.lights.remove(sun)
        bpy.data.lights.remove(fill)
        bpy.data.worlds.remove(world)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    asset = bpy.data.collections.new("Flight model")
    scene.collection.children.link(asset)
    materials = (material("Paint", "7D8273", 0.69),
                 material("Dark", "292F30", 0.54),
                 material("Band", "B8B4A6", 0.73))
    root = bpy.data.objects.new("LoiteringMunition", None)
    root.empty_display_size = 0.035
    asset.objects.link(root)
    body = build_body().object("Body", asset, root, materials)
    build_propeller().object("Propeller", asset, root, materials, PIVOT_Y)
    bpy.context.view_layer.update()
    for obj in asset.objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    result = bpy.ops.export_scene.gltf(
        filepath=GLB, export_format='GLB', use_selection=True,
        export_yup=True, export_apply=True, export_materials='EXPORT',
        export_normals=True, export_cameras=False, export_lights=False,
        export_animations=False,
    )
    if 'FINISHED' not in result:
        raise RuntimeError("GLB export did not finish")
    check_glb()
    render_preview(asset, body, materials[BAND])


if __name__ == "__main__":
    main()
