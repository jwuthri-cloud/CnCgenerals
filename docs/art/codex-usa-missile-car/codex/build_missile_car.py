"""Build an original, nonfunctional RTS vehicle mesh in Blender 5.3.1.

Run with --background --factory-startup --python build_missile_car.py.
Coordinates in the construction routines are in tiles, with -Y forward.
"""

import json
import math
import os
import struct
import traceback
from array import array
from math import cos, pi, sin, radians

import bpy
from mathutils import Euler, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "missile-car.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "UsaMissileCar"
PIVOT = (0.0, 0.119, 0.416)
AXLES = (-0.639, -0.213, 0.213, 0.639)
TYRE_Z = 0.155
SIZE = 1024
PAINT, DARK, METAL, CANVAS, GLASS, TEAM = range(6)
# Name, sRGB, roughness, metallic
FINISHES = (
    ("Paint",     "B19A74", 0.81, 0.00),
    ("Dark",      "2E2F2C", 0.84, 0.04),
    ("Metal",     "53534B", 0.57, 0.48),
    ("Canvas",    "5E6146", 0.85, 0.00),
    ("Glass",     "1C2B30", 0.39, 0.18),
    ("TeamColor", "808080", 0.80, 0.00),
)


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def linear_rgb(code):
    def channel(c):
        v = c / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return tuple(channel(c) for c in bytes.fromhex(code))


def reset():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for collection in (bpy.data.meshes, bpy.data.materials):
        for item in list(collection):
            if not item.users:
                collection.remove(item)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    scene.unit_settings.scale_length = 1.0
    return scene


def shader_for(material):
    if material.node_tree is None:
        material.use_nodes = True
    return next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def make_materials():
    materials = []
    for name, color, roughness, metal in FINISHES:
        mat = bpy.data.materials.new(name)
        shader = shader_for(mat)
        rgba = (*linear_rgb(color), 1.0)
        mat.diffuse_color = rgba
        shader.inputs["Base Color"].default_value = rgba
        shader.inputs["Roughness"].default_value = roughness
        shader.inputs["Metallic"].default_value = metal
        materials.append(mat)
    return materials


def identity(p):
    return Vector(p)


def frame(center, pitch=0.0, roll=0.0, yaw=0.0):
    origin = Vector(center)
    rotation = Euler((pitch, roll, yaw), 'XYZ').to_matrix()
    return lambda p: origin + rotation @ Vector(p)


def rectangle(x, y, width, length, clip=0.0):
    """Counterclockwise outline with optional straight corner cuts."""
    a, b = width * 0.5, length * 0.5
    c = clip
    if c:
        check(0 < c < min(a, b), "Invalid corner cut")
        outline = [(-a+c, -b), (a-c, -b), (a, -b+c), (a, b-c),
                   (a-c, b), (-a+c, b), (-a, b-c), (-a, -b+c)]
    else:
        outline = [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [(x+u, y+v) for u, v in outline]


class Part:
    """One mesh per game node. Sections share vertices within each solid."""

    def __init__(self, name, origin=(0, 0, 0)):
        self.name = name
        self.origin = Vector(origin)
        self.vertices = []
        self.faces = []
        self.styles = []

    def loft(self, rows, bands, caps=None, smooth=()):
        # Infer winding separately for each solid, including mirrored parts.
        rings = [[Vector(p) for p in row] for row in rows]
        n = len(rings[0])
        check(n >= 3 and all(len(row) == n for row in rings), "Bad section")
        if isinstance(bands, int):
            bands = [bands] * (len(rings)-1)
        check(len(bands) == len(rings)-1, "Incorrect band count")
        if caps is None:
            caps = (bands[0], bands[-1])
        normal = Vector((0, 0, 0))
        travel = Vector((0, 0, 0))
        for i in range(n):
            normal += (rings[0][i] - rings[0][0]).cross(
                rings[0][(i+1) % n] - rings[0][0])
            # Use the initial tangent. An arch bends through half a turn.
            travel += rings[1][i] - rings[0][i]
        flip = normal.dot(travel) < 0
        start = len(self.vertices)
        self.vertices.extend(p for ring in rings for p in ring)

        def face(indices, material, soft=False):
            self.faces.append(tuple(reversed(indices)) if flip else tuple(indices))
            self.styles.append((material, soft))

        face(list(range(start+n-1, start-1, -1)), caps[0])
        for k, material in enumerate(bands):
            base = start + k*n
            for i in range(n):
                j = (i+1) % n
                finish = material if isinstance(material, int) else material[i]
                face([base+i, base+j, base+n+j, base+n+i], finish, k in smooth)
        last = start + (len(rings)-1)*n
        face(list(range(last, last+n)), caps[1])

    def slab(self, sections, bands, xf=identity, caps=None):
        # (z, center x, center y, width, length, corner cut)
        self.loft([[xf((u, v, z)) for u, v in rectangle(x, y, w, l, c)]
                   for z, x, y, w, l, c in sections], bands, caps)

    def box(self, center, size, material, clip=0.0, xf=identity):
        x, y, z = center
        w, l, h = size
        self.slab([(z+dz*h, x, y, w, l, clip) for dz in (-0.5, 0.5)],
                  material, xf)

    def tube(self, a, b, radius, material, count=8, xf=identity, caps=None):
        a, b = xf(a), xf(b)
        axis = (b-a).normalized()
        u = axis.orthogonal().normalized() * radius
        v = axis.cross(u)
        offsets = [u*cos(i*2*pi/count) + v*sin(i*2*pi/count) for i in range(count)]
        self.loft([[p+d for d in offsets] for p in (a, b)], material, caps,
                  smooth=(0,) if count >= 12 else ())

    def emit(self, materials, root):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([tuple(v-self.origin) for v in self.vertices], [], self.faces)
        for mat in materials:
            mesh.materials.append(mat)
        for poly, (material, soft) in zip(mesh.polygons, self.styles):
            poly.material_index = material
            poly.use_smooth = soft
        mesh.update()
        check(not mesh.validate(verbose=True), self.name + " had invalid geometry")
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = root
        obj.location = self.origin
        return obj

    def triangles(self):
        return sum(len(f)-2 for f in self.faces)


def build_wheels(wheels):
    # The tread is flat at six o'clock. Each chevron is a single solid
    # across the tyre, making its shadow legible in the small side portrait.
    sectors = 20
    profile = ((0.245, 0.119), (0.259, 0.144), (0.352, 0.144),
               (0.369, 0.133), (0.381, 0.107), (0.380, 0.091),
               (0.373, 0.084), (0.382, 0.079), (0.379, 0.067),
               (0.369, 0.059))
    for s in (-1, 1):
        for y in AXLES:
            def ring(x, radius, n):
                return [(s*x, y+radius*sin(2*pi*i/n), TYRE_Z+radius*cos(2*pi*i/n))
                        for i in range(n)]

            wheels.loft([ring(x, r, sectors) for x, r in profile],
                        [DARK]*6 + [METAL, PAINT, METAL], (DARK, PAINT),
                        smooth=(0, 1, 2, 3, 4))
            for i in range(sectors):
                a = 2*pi*i/sectors
                tread = [(0.253, -0.019), (0.306, -0.006), (0.360, -0.019),
                         (0.360, 0.010), (0.306, 0.023), (0.253, 0.010)]
                wheels.loft([[(s*x, y+sin(a)*r+cos(a)*t, TYRE_Z+cos(a)*r-sin(a)*t)
                              for x, t in tread] for r in (0.137, 0.155)], DARK)
            wheels.loft([ring(0.368, 0.037, 12), ring(0.388, 0.037, 12),
                         ring(0.396, 0.029, 12)], [METAL, PAINT])
            for i in range(6):
                a = 2*pi*i/6
                cy, cz = y+0.050*sin(a), TYRE_Z+0.050*cos(a)
                wheels.tube((s*0.368, cy, cz), (s*0.379, cy, cz), 0.007, DARK, 6)


# Longitudinal stations. The last two columns describe the shoulder bevel.
# y, outside half-width, soffit height, belt height, deck half-width, deck z
ARMOUR = (
    (-1.000, 0.292, 0.206, 0.224, 0.256, 0.237),
    (-0.825, 0.382, 0.251, 0.286, 0.302, 0.310),
    (-0.770, 0.382, 0.292, 0.314, 0.301, 0.333),
    (-0.710, 0.382, 0.323, 0.335, 0.300, 0.358),
    (-0.535, 0.382, 0.337, 0.348, 0.300, 0.404),
    ( 0.807, 0.382, 0.337, 0.348, 0.300, 0.404),
    ( 0.940, 0.367, 0.280, 0.334, 0.288, 0.386),
    ( 0.990, 0.329, 0.234, 0.305, 0.272, 0.346),
)


def station(y):
    for a, b in zip(ARMOUR, ARMOUR[1:]):
        if a[0] <= y <= b[0]:
            f = (y - a[0]) / (b[0] - a[0])
            return tuple(u+(v-u)*f for u, v in zip(a, b))
    raise ValueError("Outside hull")


def build_armour(hull):
    # A narrow, chamfered belly leaves a full-depth recess behind each tyre.
    lower = ((-0.997, 0.251, 0.199, 0.204, 0.217),
             (-0.841, 0.241, 0.125, 0.149, 0.260),
             (-0.681, 0.239, 0.087, 0.127, 0.344),
             ( 0.741, 0.239, 0.087, 0.127, 0.351),
             ( 0.925, 0.242, 0.128, 0.162, 0.291),
             ( 0.989, 0.245, 0.201, 0.216, 0.248))
    hull.loft([[(-w+0.048, y, z), (w-0.048, y, z), (w, y, k),
                (w, y, top), (-w, y, top), (-w, y, k)]
               for y, w, z, k, top in lower], PAINT)
    hull.loft([[(-w, y, z), (w, y, z), (w, y, belt), (d, y, top),
                (-d, y, top), (-w, y, belt)]
               for y, w, z, belt, d, top in ARMOUR], PAINT)

    arch = [(-0.174, 0.153), (-0.165, 0.214), (-0.130, 0.275),
            (-0.078, 0.313), (-0.040, 0.327), (0.040, 0.327),
            (0.078, 0.313), (0.130, 0.275), (0.165, 0.214), (0.174, 0.153)]
    sill = [(-0.983, 0.197), (-0.855, 0.145)]
    for y in AXLES:
        sill.extend((y+dy, z) for dy, z in arch)
    sill.extend([(0.912, 0.145), (0.985, 0.197)])
    for s in (-1, 1):
        cheeks = []
        for y, z in sill:
            _, w, high, _, _, _ = station(y)
            cheeks.append([(s*x, y, h) for x, h in (
                (0.235, z), (w-0.002, z), (w-0.002, high+0.004),
                (0.235, high+0.004))])
        hull.loft(cheeks, PAINT)
        for y in AXLES:
            lip = []
            for dy, z in arch:
                lip.append([(s*x, y+dy*k, TYRE_Z+(z-TYRE_Z)*k)
                            for x, k in ((0.375, 1), (0.400, 1),
                                         (0.400, 1.078), (0.375, 1.078))])
            hull.loft(lip, PAINT)
        for y in (-0.426, 0.0, 0.426):
            hull.box((s*0.383, y, 0.222), (0.012, 0.056, 0.126), CANVAS)
            hull.box((s*0.389, y, 0.262), (0.014, 0.072, 0.013), METAL)

        # Four separated tintable cheek plates follow the slope of each side.
        slope = math.atan2(0.056, 0.082)
        for y in (-0.360, -0.040, 0.280, 0.600):
            panel = frame((s*0.343, y, 0.379), roll=s*slope)
            hull.box((0, 0, 0), (0.083, 0.301, 0.009), TEAM, 0.014, panel)
            for end in (-1, 1):
                hull.box((s*0.020, end*0.127, 0.006),
                         (0.012, 0.017, 0.006), METAL, xf=panel)

    # Fixed race at the deck. All moving parts start at the upper bearing.
    hull.tube((0, PIVOT[1], 0.401), PIVOT, 0.202, DARK, 24)
    hull.tube((0, PIVOT[1], 0.405), (0, PIVOT[1], 0.412), 0.208, PAINT, 24)


def grab(part, x, y, z, width):
    for s in (-1, 1):
        part.box((x+s*width/2, y, z+0.006), (0.008, 0.010, 0.016), METAL)
    part.box((x, y, z+0.014), (width+0.008, 0.010, 0.006), METAL)


def build_bow(hull):
    # The driver's left is +X when seated facing -Y.
    hull.slab([(0.375, 0.148, -0.487, 0.243, 0.248, 0.045),
               (0.416, 0.148, -0.480, 0.225, 0.222, 0.043)], PAINT)
    hull.box((0.148, -0.469, 0.419), (0.194, 0.178, 0.009), DARK, 0.042)
    hull.box((0.148, -0.469, 0.425), (0.188, 0.172, 0.010), PAINT, 0.040)
    grab(hull, 0.148, -0.421, 0.430, 0.064)
    for i in (-1, 0, 1):
        scope = frame((0.148+i*0.066, -0.563+abs(i)*0.016, 0.429),
                      yaw=i*radians(24))
        hull.box((0, 0, 0), (0.060, 0.039, 0.032), PAINT, xf=scope)
        hull.box((0, -0.020, 0.001), (0.050, 0.005, 0.020), GLASS, xf=scope)
        hull.box((0, -0.003, 0.017), (0.063, 0.046, 0.006), METAL, xf=scope)

    # Recessed louvres on the other half of the front deck.
    hull.box((-0.148, -0.399, 0.405), (0.232, 0.226, 0.010), PAINT, 0.020)
    hull.box((-0.148, -0.401, 0.411), (0.194, 0.162, 0.005), DARK)
    for i in range(7):
        hull.box((-0.148, -0.468+i*0.0225, 0.416), (0.198, 0.013, 0.008), CANVAS)

    # A slung cable follows the changing rake of the glacis.
    path = []
    for i in range(17):
        u = (i-8)/8
        y = -0.933 + 0.146*u*u
        path.append(Vector((0.177*u, y, station(y)[5]+0.010)))
    sections = []
    for i, p in enumerate(path):
        axis = (path[min(16, i+1)]-path[max(0, i-1)]).normalized()
        u = axis.cross(Vector((0, 0, 1))).normalized()
        v = axis.cross(u)
        sections.append([p+0.007*(cos(k*pi/3)*u+sin(k*pi/3)*v) for k in range(6)])
    hull.loft(sections, METAL, smooth=range(16))
    for index, s in ((0, -1), (-1, 1)):
        end = path[index]
        hull.tube(end, end.lerp(path[1 if index == 0 else -2], 0.68),
                  0.011, DARK, 6)
        hull.tube(end-Vector((0, 0, 0.019)), end+Vector((0, 0, 0.013)),
                  0.017, CANVAS, 8)
        # Angular headlight guards, inset lens and dark side stays.
        light = frame((s*0.244, -0.822, 0.325))
        hull.box((0, 0, 0), (0.080, 0.074, 0.049), PAINT, xf=light)
        hull.box((0, -0.038, 0), (0.068, 0.007, 0.039), METAL, xf=light)
        hull.box((0, -0.042, 0), (0.055, 0.004, 0.025), GLASS, xf=light)
        for j in (-1, 1):
            hull.box((j*0.038, -0.047, 0.004), (0.007, 0.014, 0.063), METAL, xf=light)
        hull.box((0, -0.020, 0.035), (0.086, 0.070, 0.007), PAINT, xf=light)
        hull.box((0, -0.049, 0.001), (0.005, 0.007, 0.058), METAL, xf=light)


def build_stern(hull):
    # Tie-down straps wrap over the two olive panniers and meet the latches.
    for s in (-1, 1):
        x = s*0.157
        hull.box((x, 0.665, 0.443), (0.244, 0.221, 0.083), CANVAS, 0.020)
        hull.box((x, 0.665, 0.489), (0.253, 0.229, 0.018), CANVAS, 0.018)
        for j in (-1, 1):
            sx = x+j*0.073
            hull.box((sx, 0.665, 0.500), (0.017, 0.229, 0.008), PAINT)
            for side in (-1, 1):
                hull.box((sx, 0.665+side*0.114, 0.457),
                         (0.017, 0.009, 0.091), PAINT)
            hull.box((sx, 0.784, 0.471), (0.025, 0.009, 0.028), METAL)
        hull.box((s*0.245, 0.993, 0.275), (0.086, 0.010, 0.039), DARK)
        hull.box((s*0.244, 0.998, 0.275), (0.057, 0.004, 0.018), METAL)

    grille = frame((0, 0.868, 0.396), pitch=-math.atan2(0.018, 0.133))
    hull.box((0, 0, 0.002), (0.452, 0.105, 0.010), DARK, xf=grille)
    for i in range(-7, 8):
        hull.box((i*0.030, 0, 0.009), (0.015, 0.109, 0.009), PAINT, xf=grille)
    # Whip and rubber mounting boot sit behind the moving assembly.
    x, y = -0.264, 0.814
    hull.tube((x, y, 0.400), (x, y, 0.434), 0.028, CANVAS)
    hull.tube((x, y, 0.434), (x, y, 0.464), 0.015, DARK)
    hull.tube((x, y, 0.463), (x, y+0.041, 0.649), 0.0033, METAL, 6)


def build_pod(turret, s):
    # All details are solid exterior shapes. Each paired opening is a shallow
    # inset with a darker return and back face for readability from above.
    pod = frame((s*0.258, 0.077, 0.524), pitch=radians(-9.5))

    def surround(y, x, w, h, cut):
        return [pod((u, y, v)) for u, v in rectangle(x, 0, w, h, cut)]

    turret.loft([surround(y, 0, 0.189, 0.099, 0.010)
                 for y in (-0.238, 0.231)], PAINT, (DARK, METAL))
    for j in (-1, 1):
        x = j*0.0455
        turret.loft([surround(y, x, width, width, 0.003)
                     for y, width in ((-0.237, 0.089), (-0.262, 0.089),
                                      (-0.267, 0.081), (-0.267, 0.067),
                                      (-0.243, 0.064))],
                    [CANVAS, PAINT, METAL, DARK], (DARK, DARK))
        turret.box((x, 0.232, 0), (0.080, 0.009, 0.079), DARK, xf=pod)
        turret.box((x, -0.001, 0.051), (0.079, 0.433, 0.006), PAINT, xf=pod)
    for y in (-0.184, 0.163):
        turret.loft([surround(y+dy, 0, 0.201, 0.115, 0.014)
                     for dy in (-0.014, 0.014)], CANVAS)
        turret.box((s*0.102, y, 0.008), (0.010, 0.036, 0.029), METAL, xf=pod)
    turret.box((0, -0.005, 0.053), (0.009, 0.445, 0.008), METAL, xf=pod)
    # Short supporting arm, inset bearing and external pivot plate.
    turret.box((s*0.160, 0.119, 0.486), (0.094, 0.140, 0.061), PAINT)
    turret.tube((s*0.141, 0.119, 0.514), (s*0.187, 0.119, 0.514), 0.051, METAL, 12)
    turret.tube((s*0.348, 0.119, 0.514), (s*0.362, 0.119, 0.514), 0.044, DARK, 12)
    turret.tube((s*0.362, 0.119, 0.514), (s*0.370, 0.119, 0.514), 0.033, PAINT, 8)
    turret.tube((s*0.370, 0.119, 0.514), (s*0.375, 0.119, 0.514), 0.014, METAL, 6)


def build_turret(turret):
    y = PIVOT[1]
    turret.tube(PIVOT, (0, y, 0.439), 0.182, PAINT, 24)
    # Keep the front and rear faces tan between the grey side panels.
    sides = (PAINT, TEAM, TEAM, TEAM, PAINT, TEAM, TEAM, TEAM)
    turret.slab([(0.431, 0, y, 0.314, 0.375, 0.064),
                 (0.459, 0, y, 0.350, 0.429, 0.068),
                 (0.541, 0, y, 0.304, 0.388, 0.051),
                 (0.551, 0, y, 0.290, 0.373, 0.046)],
                [PAINT, sides, PAINT], caps=(PAINT, PAINT))
    turret.box((0, y, 0.553), (0.278, 0.362, 0.009), TEAM, 0.041)
    for s in (-1, 1):
        build_pod(turret, s)
        # Stylized clusters of capped smoke dischargers at the front corners.
        turret.box((s*0.096, -0.085, 0.479), (0.090, 0.039, 0.035), PAINT)
        for j in (-1, 0, 1):
            x = s*(0.095+j*0.029)
            a = (x, -0.095, 0.482)
            b = (x+s*j*0.006, -0.136, 0.523)
            turret.tube(a, b, 0.013, METAL, 8, caps=(DARK, DARK))
        for k in (-1, 1):
            turret.box((s*0.113, y+0.120*k, 0.559), (0.012, 0.017, 0.007), METAL)

    # Flush round access cover and a forward-looking armoured sight hood.
    x, hy = 0.045, 0.190
    turret.tube((x, hy, 0.556), (x, hy, 0.563), 0.075, METAL, 16)
    turret.tube((x, hy, 0.563), (x, hy, 0.570), 0.068, TEAM, 16)
    grab(turret, x, hy+0.025, 0.570, 0.050)
    turret.slab([(0.555, -0.048, 0.023, 0.139, 0.117, 0.018),
                 (0.574, -0.048, 0.023, 0.116, 0.097, 0.012)], PAINT)
    turret.box((-0.048, 0.025, 0.597), (0.108, 0.086, 0.050), METAL, 0.010)
    turret.box((-0.048, -0.020, 0.598), (0.090, 0.008, 0.036), GLASS)
    turret.box((-0.048, 0.018, 0.625), (0.123, 0.109, 0.013), PAINT, 0.010)
    for dx in (-0.054, 0.054):
        turret.box((-0.048+dx, 0.017, 0.598), (0.010, 0.098, 0.050), PAINT)


def select_only(objects):
    for obj in list(bpy.context.selected_objects):
        obj.select_set(False)
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def unwrap(parts, objects):
    """Smart-project all solids together, without moving the turret origin."""
    mesh = bpy.data.meshes.new("Layout")
    scratch = bpy.data.objects.new("Layout", mesh)
    bpy.context.scene.collection.objects.link(scratch)
    try:
        vertices, faces = [], []
        for part in parts:
            offset = len(vertices)
            vertices.extend(tuple(p) for p in part.vertices)
            faces.extend(tuple(offset+i for i in face) for face in part.faces)
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        mesh.uv_layers.new(name="UVMap")
        select_only([scratch])
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        status = bpy.ops.uv.smart_project(angle_limit=radians(63),
                                         margin_method='FRACTION',
                                         island_margin=1.4/SIZE,
                                         correct_aspect=False)
        check('FINISHED' in status, "Smart UV Project cancelled")
        bpy.ops.object.mode_set(mode='OBJECT')
        source = mesh.uv_layers.active.uv
        # Match by vertex identity in case edit mode rotated a face's corners.
        corner_uv = {
            frozenset(poly.vertices): {
                mesh.loops[i].vertex_index: tuple(source[i].vector)
                for i in poly.loop_indices
            } for poly in mesh.polygons
        }
        offset = 0
        for obj in objects:
            target = obj.data
            uv = target.uv_layers.new(name="UVMap", do_init=False).uv
            for poly in target.polygons:
                coords = corner_uv[frozenset(offset+i for i in poly.vertices)]
                for i in poly.loop_indices:
                    uv[i].vector = coords[offset+target.loops[i].vertex_index]
            target.update()
            offset += len(target.vertices)
    finally:
        if scratch.mode == 'EDIT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(scratch, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def creases(mesh):
    """Only real hard edges receive wear, never tessellation diagonals."""
    normals, sharp = {}, set()
    for poly in mesh.polygons:
        normal = poly.normal.copy()
        for key in poly.edge_keys:
            if key in normals and normal.dot(normals[key]) < 0.81:
                sharp.add(key)
            normals[key] = normal
    return sharp


SRGB = [tuple(bytes.fromhex(item[1])) for item in FINISHES]


def texel(material, z, up, edge, index):
    # Bake albedo in sRGB bytes. No cast shadows or directional light in the map.
    seed = (index * 2654435761) & 0xffffffff
    noise = ((seed ^ (seed >> 13)) & 255) / 255.0
    dust = min(1.0, max(0.0, (0.335-z)/0.320))
    dust = dust*dust * (0.22 + 0.075*noise)
    wear = max(0.0, 1.0-edge/0.010)
    factor = 0.983 + 0.034*(noise-0.5) + 0.047*max(up, 0.0)
    if material in (PAINT, CANVAS):
        factor *= 1.0-0.115*wear*wear
        if edge < 0.0035 and noise > 0.82:
            factor *= 0.72
    elif material == GLASS:
        dust = 0.0
        factor = 1.0
    else:
        factor += 0.06*wear
    r, g, b = SRGB[material]
    factor *= 1.0-dust
    return ((round(r*factor+193*dust) << 16) |
            (round(g*factor+166*dust) << 8) | round(b*factor+123*dust))


def raster_triangle(pixels, uv, points, material, up, edges):
    """Interpolate height and distance to the nearest crease in tile space."""
    (x0, y0), (x1, y1), (x2, y2) = [(SIZE*u-0.5, SIZE*v-0.5) for u, v in uv]
    dx1, dx2 = x1-x0, x2-x0
    dy1, dy2 = y1-y0, y2-y0
    det = dx1*dy2-dx2*dy1
    if abs(det) < 1.0e-10:
        return
    a, b, c = points
    area2 = (b-a).cross(c-a).length
    altitudes = [area2/max(v.length, 1.0e-10) if sharp else None
                 for v, sharp in zip((c-b, a-c, b-a), edges)]
    ha, hb, hc = altitudes
    xlo = max(0, math.ceil(min(x0, x1, x2)))
    xhi = min(SIZE-1, math.floor(max(x0, x1, x2)))
    ylo = max(0, math.ceil(min(y0, y1, y2)))
    yhi = min(SIZE-1, math.floor(max(y0, y1, y2)))
    painted = False
    for y in range(ylo, yhi+1):
        for x in range(xlo, xhi+1):
            v = ((x-x0)*dy2 - (y-y0)*dx2) / det
            w = ((y-y0)*dx1 - (x-x0)*dy1) / det
            u = 1.0-v-w
            if min(u, v, w) < -1.0e-7:
                continue
            d = min(u*ha if ha is not None else 1.0,
                    v*hb if hb is not None else 1.0,
                    w*hc if hc is not None else 1.0)
            i = y*SIZE+x
            pixels[i] = texel(material, u*a.z+v*b.z+w*c.z, up, d, i)
            painted = True
    if not painted:
        # Narrow fittings can miss all sample centres.
        x = min(SIZE-1, max(0, round((x0+x1+x2)/3)))
        y = min(SIZE-1, max(0, round((y0+y1+y2)/3)))
        i = y*SIZE+x
        if not pixels[i]:
            pixels[i] = texel(material, (a.z+b.z+c.z)/3, up, 1.0, i)


def bake_atlas(objects, materials):
    """CPU colour bake. This path requires neither Cycles nor a render device."""
    pixels = [0] * (SIZE*SIZE)
    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        sharp = creases(mesh)
        positions = [v.co + obj.location for v in mesh.vertices]
        uv = [tuple(item.vector) for item in mesh.uv_layers.active.uv]
        for tri in mesh.loop_triangles:
            poly = mesh.polygons[tri.polygon_index]
            if poly.material_index == TEAM:
                continue
            a, b, c = tri.vertices
            edges = [tuple(sorted(pair)) in sharp for pair in ((b, c), (c, a), (a, b))]
            raster_triangle(pixels, [uv[i] for i in tri.loops],
                            [positions[i] for i in (a, b, c)], poly.material_index,
                            poly.normal.z, edges)
    check(sum(bool(p) for p in pixels) > SIZE*SIZE//20, "Empty or collapsed UV map")
    # Grow colour into unused texels to keep the mip levels free of black seams.
    for _ in range(5):
        previous = pixels[:]
        for i, color in enumerate(previous):
            if not color:
                pixels[i] = ((previous[i-1] if i % SIZE else 0) or
                             (previous[i+1] if (i+1) % SIZE else 0) or
                             (previous[i-SIZE] if i >= SIZE else 0) or
                             (previous[i+SIZE] if i+SIZE < len(pixels) else 0))
    data = array('f')
    for color in pixels:
        color = color or 0x948369
        data.extend(((color >> 16)/255, ((color >> 8) & 255)/255, (color & 255)/255, 1.0))
    image = bpy.data.images.new("Sandstone", width=SIZE, height=SIZE,
                                alpha=False, float_buffer=False)
    image.colorspace_settings.name = 'sRGB'
    image.pixels.foreach_set(data)
    image.update()
    image.pack()
    for material in materials[:TEAM]:
        tree = material.node_tree
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        node.extension = 'EXTEND'
        node.location = (-460, 260)
        tree.links.new(node.outputs["Color"], shader_for(material).inputs["Base Color"])


def flat_fallback(objects, materials):
    for mat, spec in zip(materials, FINISHES):
        tree = mat.node_tree
        for node in list(tree.nodes):
            if node.type == 'TEX_IMAGE':
                tree.nodes.remove(node)
        shader_for(mat).inputs["Base Color"].default_value = (
            *linear_rgb(spec[1]), 1.0)
    for obj in objects:
        while len(obj.data.uv_layers):
            obj.data.uv_layers.remove(obj.data.uv_layers[0])
        obj.data.update()


def write_glb(root, objects):
    select_only([root, *objects])
    bpy.context.view_layer.update()
    settings = dict(filepath=GLB, check_existing=False, export_format='GLB',
                    use_selection=True, export_yup=True, export_apply=True,
                    export_materials='EXPORT', export_image_format='JPEG',
                    export_keep_originals=False, export_texcoords=True,
                    export_normals=True, export_tangents=False,
                    export_cameras=False, export_lights=False, export_animations=False)
    supported = bpy.ops.export_scene.gltf.get_rna_type().properties
    for option in ("export_jpeg_quality", "export_image_quality"):
        if option in supported:
            settings[option] = 96
    status = bpy.ops.export_scene.gltf(**settings)
    check('FINISHED' in status, "glTF export cancelled")


def read_glb():
    with open(GLB, "rb") as stream:
        blob = stream.read()
    check(len(blob) < 3_000_000, "GLB exceeds the 3 MB limit")
    magic, version, length, count, kind = struct.unpack_from("<4sIII4s", blob)
    check((magic, version, length, kind) == (b'glTF', 2, len(blob), b'JSON'),
          "Bad GLB header or JSON chunk")
    document = json.loads(blob[20:20+count].decode("utf-8"))
    size, kind = struct.unpack_from("<I4s", blob, 20+count)
    check(kind == b'BIN\x00' and 28+count+size == length, "Invalid GLB binary chunk")
    check(len(document["buffers"]) == 1 and "uri" not in document["buffers"][0],
          "Expected one self-contained GLB buffer")
    return document, memoryview(blob)[28+count:]


def near(actual, expected, eps=1.0e-5):
    return len(actual) == len(expected) and all(
        abs(a-b) <= eps for a, b in zip(actual, expected))


def translation(node):
    # The game nodes are intentionally translation-only. Accept equivalent
    # column-major matrices as well as glTF's default TRS representation.
    if "matrix" in node:
        values = node["matrix"]
        check(near(values[:12], (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0))
              and abs(values[15]-1) < 1.0e-5, "Unexpected node matrix")
        return values[12:15]
    q = node.get("rotation", [0, 0, 0, 1])
    check(near(q[:3], (0, 0, 0)) and abs(abs(q[3])-1) < 1.0e-5
          and near(node.get("scale", [1, 1, 1]), (1, 1, 1)),
          "Unexpected rotation or scale on " + node["name"])
    return node.get("translation", [0, 0, 0])


def has_position(doc, binary, accessor, expected):
    check(accessor["componentType"] == 5126 and accessor["type"] == 'VEC3',
          "Expected uncompressed float positions")
    view = doc["bufferViews"][accessor["bufferView"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    step = view.get("byteStride", 12)
    return any(near(struct.unpack_from("<3f", binary, start+i*step), expected)
               for i in range(accessor["count"]))


def check_textures(doc, binary, baked):
    images = doc.get("images", [])
    if baked:
        check(len(images) == 1, "Expected a single shared atlas")
        image = images[0]
        check(image.get("mimeType") == "image/jpeg" and "uri" not in image,
              "Atlas must be an embedded JPEG")
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        check(bytes(binary[start:start+2]) == b'\xff\xd8', "Missing JPEG signature")
    else:
        check(not images, "Flat material fallback still has images")
    for mat in doc["materials"]:
        pbr = mat["pbrMetallicRoughness"]
        link = pbr.get("baseColorTexture")
        if mat["name"] == "TeamColor":
            check(link is None and near(pbr.get("baseColorFactor", [])[:3],
                                        linear_rgb("808080"), 0.002),
                  "TeamColor must be untextured mid-grey")
        elif baked:
            check(link is not None and link.get("texCoord", 0) == 0
                  and doc["textures"][link["index"]].get("source") == 0,
                  "Unlinked atlas on " + mat["name"])


def validate_export(expected, baked):
    doc, binary = read_glb()
    check(not doc.get("cameras") and not doc.get("animations")
          and not doc.get("skins") and
          "KHR_lights_punctual" not in doc.get("extensionsUsed", []),
          "The model may not contain cameras, lights, skins or animations")
    nodes = doc["nodes"]
    by_name = {node["name"]: i for i, node in enumerate(nodes)}
    check(len(nodes) == 4 and set(by_name) == {ROOT, "Hull", "Turret", "Wheels"},
          "Unexpected node list " + str(list(by_name)))
    root_id = by_name[ROOT]
    root = nodes[root_id]
    children = root.get("children", [])
    check(len(doc["scenes"]) == 1 and doc["scenes"][0]["nodes"] == [root_id]
          and "mesh" not in root and len(children) == 3
          and set(children) == set(range(4)) - {root_id}
          and near(translation(root), (0, 0, 0)), "Bad root or parent hierarchy")
    check(len(doc["meshes"]) == 3 and {nodes[i]["mesh"] for i in children} == {0, 1, 2},
          "Expected three independent game meshes")
    names = [mat["name"] for mat in doc["materials"]]
    check(len(names) == 6 and set(names) == {m[0] for m in FINISHES},
          "Unexpected material list " + str(names))
    check_textures(doc, binary, baked)
    minimum, maximum = [math.inf]*3, [-math.inf]*3
    used = set()
    counts = {}
    nose = False
    for child in children:
        node = nodes[child]
        name = node["name"]
        offset = translation(node)
        pivot = (PIVOT[0], PIVOT[2], -PIVOT[1]) if name == "Turret" else (0, 0, 0)
        check(not node.get("children") and near(offset, pivot), name + " pivot changed")
        counts[name] = 0
        finishes = set()
        floor = math.inf
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            check(prim.get("mode", 4) == 4, "Non-triangle primitive")
            material = names[prim["material"]]
            finishes.add(material)
            attributes = prim["attributes"]
            position = doc["accessors"][attributes["POSITION"]]
            count = doc["accessors"][prim["indices"]]["count"] if "indices" in prim else position["count"]
            check(count > 0 and count % 3 == 0, "Invalid triangle list")
            counts[name] += count//3
            if baked and material != "TeamColor":
                check("TEXCOORD_0" in attributes and "TEXCOORD_1" not in attributes,
                      "Unexpected UV layout")
            if name == "Hull" and material == "Paint":
                nose |= has_position(doc, binary, position, (0.256, 0.237, 1.000))
            for axis in range(3):
                lo = position["min"][axis] + offset[axis]
                hi = position["max"][axis] + offset[axis]
                minimum[axis] = min(minimum[axis], lo)
                maximum[axis] = max(maximum[axis], hi)
            floor = min(floor, position["min"][1] + offset[1])
        used.update(finishes)
        if name == "Wheels":
            check(abs(floor) < 0.0001, "Tyres are off the ground")
        check(("TeamColor" in finishes) == (name != "Wheels"), "Wrong team panels")
    triangles = sum(counts.values())
    check(used == set(names) and nose, "Missing finish or nose not pointing along +Z")
    check(6000 <= triangles <= 14000 and counts == expected,
          "Unexpected triangle counts " + str(counts))
    extent = [b-a for a, b in zip(minimum, maximum)]
    # glTF axes are width, height, length. Check the footprint centre as well.
    check(near(extent, (0.80, 0.65, 2.00), 0.01) and extent[1] <= 0.75
          and near(minimum, (-0.40, 0, -1.00), 0.01)
          and near(maximum, (0.40, 0.65, 1.00), 0.01),
          "Incorrect GLB bounds " + str((minimum, maximum)))
    print("Verified", GLB, os.path.getsize(GLB), "bytes,", triangles, "triangles",
          counts, "glTF bounds", minimum, maximum, "atlas" if baked else "flat")


# Everything below this point is for the inspection render only.
def sand_floor(scene):
    # A continuous sand-coloured sweep keeps the low side camera off the horizon.
    profile = [(24.0, 0.0), (-1.35, 0.0)]
    for i in range(1, 25):
        t = i*pi/48
        profile.append((-1.35-1.8*sin(t), 1.8*(1-cos(t))))
    profile.append((-3.15, 12.0))
    mesh = bpy.data.meshes.new("Sand")
    verts = [(x, y, z-0.0003) for x, z in profile for y in (-24, 24)]
    faces = [(i, i+1, i+3, i+2) for i in range(0, len(verts)-2, 2)]
    mesh.from_pydata(verts, [], faces)
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.update()
    obj = bpy.data.objects.new("Sand", mesh)
    scene.collection.objects.link(obj)

    mat = bpy.data.materials.new("Preview sand")
    shader = shader_for(mat)
    tree = mat.node_tree
    shader.inputs["Roughness"].default_value = 0.97
    coord = tree.nodes.new("ShaderNodeTexCoord")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 8.5
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.69
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    for stop, pos, code in zip(ramp.color_ramp.elements, (0.20, 0.81), ("B69A70", "E2CEAA")):
        stop.position = pos
        stop.color = (*linear_rgb(code), 1.0)
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.0016
    bump.inputs["Strength"].default_value = 0.28
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    mesh.materials.append(mat)


def light_scene(scene):
    world = bpy.data.worlds.new("Open sky")
    if world.node_tree is None:
        world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs["Color"].default_value = (0.77, 0.85, 1.0, 1.0)
    bg.inputs["Strength"].default_value = 0.42
    scene.world = world

    def light(name, kind, position, energy, color):
        data = bpy.data.lights.new(name, kind)
        data.energy = energy
        data.color = color
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = position
        obj.rotation_euler = (-Vector(position)).to_track_quat('-Z', 'Y').to_euler()
        return data

    sun = light("High sun", 'SUN', (1.8, -2.3, 4.5), 3.45, (1.0, 0.90, 0.77))
    sun.angle = radians(5)
    light("Sky fill", 'AREA', (2.2, -2.0, 1.45), 15, (0.84, 0.91, 1.0)).size = 3.6
    light("Sand bounce", 'AREA', (-1.7, 1.9, 2.5), 24, (1.0, 0.92, 0.80)).size = 2.6


def render_preview(scene, objects):
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except (TypeError, ValueError):
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.film_transparent = False
    scene.render.resolution_percentage = 100
    scene.render.resolution_y = 512
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.filepath = PREVIEW
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except (TypeError, ValueError):
        pass
    sand_floor(scene)
    light_scene(scene)
    camera = bpy.data.objects.new("Inspection", bpy.data.cameras.new("Inspection"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = 'ORTHO'
    camera.data.sensor_fit = 'HORIZONTAL'
    camera.data.clip_start = 0.01
    camera.data.clip_end = 60.0
    camera.rotation_mode = 'QUATERNION'
    bpy.context.view_layer.update()
    points = [obj.matrix_world @ vertex.co for obj in objects for vertex in obj.data.vertices]
    pixels = array('f', [0.0]) * (1024*512*4)

    def panel(left, width, azimuth, elevation):
        # Fit the actual projected vertices. The aerial view and profile
        # have quite different silhouettes, so fit each independently.
        az, el = radians(azimuth), radians(elevation)
        eye = Vector((sin(az)*cos(el), -cos(az)*cos(el), sin(el)))
        rotation = (-eye).to_track_quat('-Z', 'Y')
        inverse = rotation.inverted()
        projected = [inverse @ p for p in points]
        xs, ys = [p.x for p in projected], [p.y for p in projected]
        cx, cy = (max(xs)+min(xs))/2, (max(ys)+min(ys))/2
        camera.rotation_quaternion = rotation
        camera.location = rotation @ Vector((cx, cy, 6.0))
        camera.data.ortho_scale = 1.125*max(max(xs)-min(xs), (max(ys)-min(ys))*width/512)
        scene.render.resolution_x = width
        bpy.context.view_layer.update()
        # Write and read back the display-transformed bytes. Reuse the requested
        # preview filename so no auxiliary renders or texture files are needed.
        status = bpy.ops.render.render(write_still=True)
        check('FINISHED' in status, "Eevee render cancelled")
        panel_image = bpy.data.images.load(PREVIEW, check_existing=False)
        try:
            check(tuple(panel_image.size) == (width, 512), "Bad preview panel dimensions")
            stride = width*4
            values = array('f', [0.0]) * (stride*512)
            panel_image.pixels.foreach_get(values)
            for row in range(512):
                i = (row*1024+left)*4
                pixels[i:i+stride] = values[row*stride:(row+1)*stride]
        finally:
            bpy.data.images.remove(panel_image)

    panel(0, 480, 44, 50)
    panel(480, 544, 90, 5)
    result = bpy.data.images.new("Vehicle preview", width=1024, height=512,
                                 alpha=False, float_buffer=False)
    result.pixels.foreach_set(pixels)
    result.update()
    result.filepath_raw = PREVIEW
    result.file_format = 'PNG'
    result.save()
    with open(PREVIEW, "rb") as stream:
        header = stream.read(24)
    check(header[:8] == b'\x89PNG\r\n\x1a\n' and
          struct.unpack_from(">II", header, 16) == (1024, 512), "Invalid preview PNG")
    print("Rendered", PREVIEW)


def main():
    scene = reset()
    materials = make_materials()
    root = bpy.data.objects.new(ROOT, None)
    scene.collection.objects.link(root)
    root.empty_display_size = 0.15
    hull, wheels, turret = Part("Hull"), Part("Wheels"), Part("Turret", PIVOT)
    build_armour(hull)
    build_bow(hull)
    build_stern(hull)
    build_wheels(wheels)
    build_turret(turret)
    parts = [hull, wheels, turret]
    expected = {part.name: part.triangles() for part in parts}
    check(6000 <= sum(expected.values()) <= 14000, "Geometry outside triangle budget")
    objects = [part.emit(materials, root) for part in parts]
    bpy.context.view_layer.update()
    try:
        unwrap(parts, objects)
        bake_atlas(objects, materials)
        write_glb(root, objects)
        validate_export(expected, baked=True)
    except Exception:
        print("Textured pass failed. Retrying with the flat palette.")
        traceback.print_exc()
        flat_fallback(objects, materials)
        write_glb(root, objects)
        # A geometry, hierarchy or export error must still reach the caller.
        validate_export(expected, baked=False)
    render_preview(scene, objects)


if __name__ == "__main__":
    main()
