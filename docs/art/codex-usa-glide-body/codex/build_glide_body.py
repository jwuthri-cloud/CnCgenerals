"""Build a small original RTS glide body in Blender and export its flight pose."""

import json
import math
import os
import struct

import bpy
from mathutils import Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "glide-body.glb")
PREVIEW = os.path.join(HERE, "preview.png")
PAINT, DARK, SCORCH = range(3)
TRIANGLES = 1500


def rgb(hex_color):
    """Convert the artist's sRGB swatches to linear RGB."""
    def linear(byte):
        c = byte / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return tuple(linear(c) for c in bytes.fromhex(hex_color))


def material(name, swatch, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    rgba = (*rgb(swatch), 1.0)
    mat.diffuse_color = rgba
    mat.roughness = roughness
    shader.inputs["Base Color"].default_value = rgba
    shader.inputs["Metallic"].default_value = 0.0
    shader.inputs["Roughness"].default_value = roughness
    return mat


class Shells:
    """Indexed triangles for closed shells with a shared material palette."""

    def __init__(self):
        self.points = []
        self.faces = []
        self.shading = []
        self.sharp = set()

    def vertex(self, co):
        self.points.append(co)
        return len(self.points) - 1

    def triangle(self, a, b, c, coat, reverse=False, smooth=True):
        self.faces.append((a, c, b) if reverse else (a, b, c))
        self.shading.append((coat, smooth))

    def crease(self, a, b):
        self.sharp.add(tuple(sorted((a, b))))

    def rim(self, ring):
        for i, v in enumerate(ring):
            self.crease(ring[i - 1], v)

    def bridge(self, start, end, colors, ridges=(), flip=False):
        # Each ring starts on its centreline. Indices +k and -k lie on
        # opposite sides. Mirror the diagonals too, including the streaks.
        half = len(start) // 2
        for side in (1, -1):
            reverse = (side < 0) != flip
            for k in ridges:
                self.crease(start[side * k], end[side * k])
            for k in range(half):
                i, j = side * k, side * (k + 1)
                a, b, c, d = start[i], start[j], end[j], end[i]
                front, back = colors[k]
                self.triangle(a, b, d, front, reverse)
                self.triangle(b, c, d, back, reverse)

        # The last panel spans the flat floor or the fin's trailing edge.
        a, b = start[half], start[-half]
        c, d = end[-half], end[half]
        self.triangle(a, b, d, colors[half][0], flip)
        self.triangle(b, c, d, colors[half][1], flip)

    def cap(self, ring, center, coat, reverse=False):
        hub = self.vertex(center)
        self.rim(ring)
        for i, v in enumerate(ring):
            self.triangle(hub, ring[i - 1], v, coat, reverse, smooth=False)

    def mesh(self):
        mesh = bpy.data.meshes.new("Body")
        mesh.from_pydata(self.points, [], self.faces)
        mesh.materials.append(material("Paint", "C9C5BA", 0.64))
        mesh.materials.append(material("Dark", "282D32", 0.72))
        mesh.materials.append(material("Scorch", "49372D", 0.79))
        for face, (index, smooth) in zip(mesh.polygons, self.shading):
            face.material_index = index
            face.use_smooth = smooth
        for edge in mesh.edges:
            if tuple(sorted(edge.vertices)) in self.sharp:
                edge.use_edge_sharp = True
        mesh.update()
        if mesh.validate() or len(mesh.polygons) != TRIANGLES:
            raise ValueError("Unexpected mesh topology")
        return mesh


# Distance from nose, half-width, floor, chine and crown in game tiles.
# The tip rolls down into a broad, level floor. The crown peaks forward
# of centre and runs out into a low, clipped tail.
STATIONS = (
    (0.000, 0.0050, -0.019, -0.015, -0.010),
    (0.003, 0.0090, -0.024, -0.014, -0.005),
    (0.012, 0.0140, -0.029, -0.013,  0.003),
    (0.035, 0.0200, -0.033, -0.012,  0.014),
    (0.075, 0.0280, -0.034, -0.010,  0.028),
    (0.111, 0.0345, -0.034, -0.009,  0.038),
    (0.146, 0.0405, -0.034, -0.008,  0.046),
    (0.178, 0.0455, -0.034, -0.007,  0.052),
    (0.260, 0.0575, -0.034, -0.006,  0.061),
    (0.385, 0.0740, -0.034, -0.006,  0.064),
    (0.550, 0.0945, -0.034, -0.007,  0.055),
    (0.675, 0.1110, -0.034, -0.008,  0.044),
    (0.765, 0.1230, -0.034, -0.009,  0.035),
    (0.844, 0.1340, -0.034, -0.010,  0.028),
    (0.915, 0.1430, -0.034, -0.010,  0.023),
    (0.944, 0.1425, -0.034, -0.010,  0.021),
    (0.986, 0.1360, -0.034, -0.010,  0.019),
    (0.995, 0.1335, -0.033, -0.010,  0.018),
    (1.000, 0.1290, -0.030, -0.010,  0.016),
)

# Half-section from the spine to the bottom. Heights above and below
# the chine are fractions of the corresponding part of the section.
PROFILE = (
    (0.00, 1.000), (0.18, 0.978), (0.36, 0.900), (0.51, 0.754),
    (0.60, 0.610), (0.68, 0.460), (0.80, 0.275), (0.90, 0.147),
    (0.97, 0.060), (1.00, 0.000), (0.99, -0.32), (0.96, -0.68),
    (0.91, -0.92), (0.84, -1.00),
)


def hull_ring(shells, station, following=None):
    s = station[0]
    points = []
    for x, h in PROFILE:
        # Sweep the two edges of the burnt collar back along the shoulders.
        # Interpolate the entire section so the sweep preserves the outline.
        sweep = {0.146: 0.016, 0.178: 0.027}.get(s, 0.0)
        if sweep:
            f = sweep * x * x / (following[0] - s)
            section = [a + f * (b - a) for a, b in zip(station, following)]
        else:
            section = station
        distance, width, floor, chine, crown = section
        z = chine + h * (crown - chine if h >= 0 else chine - floor)
        points.append((x * width, distance - 0.5, z))
    points.extend([(-x, y, z) for x, y, z in points[:0:-1]])
    return [shells.vertex(p) for p in points]


def hull_colors(s):
    # Each run starts with one long triangular tip. Leave a pale channel
    # between the outer streak and the shorter one inboard of each fin.
    starts = {8: 0.550, 7: 0.675, 6: 0.765, 4: 0.844, 5: 0.944}
    colors = []
    for k in range(len(PROFILE)):
        if k >= 9 or s < 0.146:
            colors.append((DARK, DARK))
        elif s < 0.178:
            colors.append((SCORCH, SCORCH))
        else:
            onset = starts.get(k, 2.0)
            colors.append((SCORCH if s > onset else PAINT,
                           SCORCH if s >= onset else PAINT))
    return colors


def build_hull(shells):
    ring = hull_ring(shells, STATIONS[0])
    shells.cap(ring, (0, -0.5, STATIONS[0][3]), DARK, reverse=True)
    for i in range(1, len(STATIONS)):
        following = STATIONS[i + 1] if i + 1 < len(STATIONS) else None
        new_ring = hull_ring(shells, STATIONS[i], following)
        shells.bridge(ring, new_ring, hull_colors(STATIONS[i - 1][0]),
                      ridges=(5, 8, 9, 13))
        ring = new_ring

    # Turn the shell inward at the blunt stern. A scorched rim surrounds
    # a dark bevel, shallow inner wall and solid recessed back plate.
    inset = (
        (1.000, 0.108, -0.025, -0.010, 0.010),
        (0.995, 0.102, -0.023, -0.010, 0.007),
        (0.982, 0.100, -0.022, -0.010, 0.006),
    )
    for i, station in enumerate(inset):
        shells.rim(ring)
        new_ring = hull_ring(shells, station)
        colors = [(SCORCH, SCORCH) if i == 0 and k < 9 else (DARK, DARK)
                  for k in range(len(PROFILE))]
        shells.bridge(ring, new_ring, colors, ridges=(9, 13))
        ring = new_ring
    shells.cap(ring, (0, 0.482, -0.010), DARK)


# Fin sections run from a buried root to a narrow bevel at the clipped tip.
# Each row gives height, fore and aft positions, lateral offsets at those
# positions, and half-thickness. The lateral offsets produce the cant.
FIN_SECTIONS = (
    (-0.014, 0.753, 0.946, 0.096, 0.108, 0.0105),
    ( 0.006, 0.777, 0.952, 0.102, 0.114, 0.0090),
    ( 0.017, 0.795, 0.957, 0.107, 0.118, 0.0079),
    ( 0.073, 0.886, 0.980, 0.131, 0.136, 0.0056),
    ( 0.093, 0.920, 0.986, 0.139, 0.141, 0.0040),
    ( 0.098, 0.931, 0.985, 0.141, 0.142, 0.0032),
)
FIN_PROFILE = ((0, 0), (0.04, 0.62), (0.16, 1), (0.42, 0.94),
               (0.76, 0.55), (0.94, 0.32), (1, 0.20))


def build_fin(shells, side):
    outline = FIN_PROFILE + tuple((t, -r) for t, r in FIN_PROFILE[:0:-1])
    colors = [(m, m) for m in (DARK, PAINT, PAINT, PAINT, SCORCH, SCORCH, SCORCH)]
    previous = None
    for z, fore, aft, x0, x1, radius in FIN_SECTIONS:
        def point(t, r):
            x = x0 + (x1 - x0) * t + r * radius
            return (side * x, fore + t * (aft - fore) - 0.5, z)

        ring = [shells.vertex(point(t, r)) for t, r in outline]
        if previous is None:
            shells.cap(ring, point(0.4, 0), DARK, reverse=side > 0)
        else:
            shells.bridge(previous, ring, colors, ridges=(6,), flip=side < 0)
        previous = ring
    shells.cap(ring, point(0.4, 0), SCORCH, reverse=side < 0)


def build_model(scene):
    shells = Shells()
    build_hull(shells)
    for side in (-1, 1):
        build_fin(shells, side)

    root = bpy.data.objects.new("GlideBody", None)
    root.empty_display_size = 0.06
    body = bpy.data.objects.new("Body", shells.mesh())
    for obj in (root, body):
        scene.collection.objects.link(obj)
        obj.select_set(True)
    body.parent = root
    bpy.context.view_layer.objects.active = body
    bpy.context.view_layer.update()
    if abs(body.dimensions.y - 1.0) > 1e-6 or body.parent != root:
        raise ValueError("Unexpected model length or hierarchy")
    return body


def export_model():
    result = bpy.ops.export_scene.gltf(
        filepath=GLB, export_format="GLB", use_selection=True,
        export_yup=True, export_apply=True, export_materials="EXPORT",
        export_animations=False, export_cameras=False, export_lights=False,
    )
    if "FINISHED" not in result:
        raise RuntimeError("glTF export failed")

    # Inspect the exported index counts, including the material splits.
    with open(GLB, "rb") as stream:
        magic, version, _, size, tag = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, tag) != (b"glTF", 2, b"JSON"):
            raise ValueError("Invalid binary glTF header")
        doc = json.loads(stream.read(size))
    nodes = doc["nodes"]
    roots = doc["scenes"][doc.get("scene", 0)]["nodes"]
    root = nodes[roots[0]]
    children = [nodes[i] for i in root.get("children", [])]
    if (len(roots) != 1 or root["name"] != "GlideBody" or
            [n["name"] for n in children] != ["Body"] or "mesh" not in children[0]):
        raise ValueError("Unexpected glTF hierarchy")
    if sorted(m["name"] for m in doc["materials"]) != ["Dark", "Paint", "Scorch"]:
        raise ValueError("Unexpected glTF palette")
    primitives = doc["meshes"][children[0]["mesh"]]["primitives"]
    bounds = [doc["accessors"][p["attributes"]["POSITION"]] for p in primitives]
    if (abs(min(a["min"][2] for a in bounds) + 0.5) > 1e-6 or
            abs(max(a["max"][2] for a in bounds) - 0.5) > 1e-6):
        raise ValueError("Expected glTF Z bounds of -0.5 to +0.5")
    counts = [doc["accessors"][p["indices"]]["count"] for p in primitives]
    if any(p.get("mode", 4) != 4 for p in primitives) or sum(counts) != 3 * TRIANGLES:
        raise ValueError(f"Unexpected glTF triangle index counts {counts}")
    print(f"Verified {sum(counts) // 3} triangles in {GLB}")


def preview(scene, body):
    # Two linked copies share the exported mesh. The camera looks down -X,
    # so +Y is screen right and both noses point left.
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.filepath = PREVIEW
    scene.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("Sand")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    rays = tree.nodes.new("ShaderNodeLightPath")
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = (0.32, 0.36, 0.41, 1.0)
    mix.inputs[2].default_value = (*rgb("D9BE96"), 1.0)
    tree.links.new(rays.outputs["Is Camera Ray"], mix.inputs[0])
    tree.links.new(mix.outputs[0], tree.nodes["Background"].inputs["Color"])

    camera = bpy.data.objects.new("PreviewCamera", bpy.data.cameras.new("Ortho"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 1.14
    camera.location = (3, 0, 0)
    camera.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    scene.collection.objects.link(camera)
    scene.camera = camera

    sun = bpy.data.objects.new("PreviewSun", bpy.data.lights.new("WarmSun", "SUN"))
    sun.data.energy = 2.5
    sun.data.color = (1.0, 0.91, 0.78)
    sun.data.angle = math.radians(6)
    sun.rotation_euler = Vector((-0.55, 0.48, -1)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun)

    body.hide_render = True
    temporary = [camera, sun]
    try:
        # Bring the lower copy forward so the upper one cannot shade it.
        # Orthographic projection keeps both views at the same scale.
        for name, tilt, height, depth in (("Above", 50, 0.068, 0.0),
                                         ("Side", 0, -0.202, 0.6)):
            view = bpy.data.objects.new(name, body.data)
            view.rotation_euler.y = math.radians(tilt)
            view.location = (depth, 0, height)
            scene.collection.objects.link(view)
            temporary.append(view)
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("Preview render failed")
    finally:
        body.hide_render = False
        scene.camera = None
        for obj in temporary:
            bpy.data.objects.remove(obj, do_unlink=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "NONE"
    body = build_model(scene)
    export_model()
    preview(scene, body)


if __name__ == "__main__":
    main()
