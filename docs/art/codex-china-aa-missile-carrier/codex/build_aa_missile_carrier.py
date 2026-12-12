"""Build the original 6x6 carrier in Blender 5.3.1, then check and illustrate it.

Run with factory settings. No source assets or add-ons beyond Blender's glTF
exporter are needed. Dimensions are in tiles, with the bow toward Blender -Y.
"""

from array import array
import json
from math import cos, floor, isfinite, pi, radians, sin
import os
import random
import struct
import tempfile
import traceback

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "aa-missile-carrier.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "ChinaAaMissileCarrier"
X, Y, Z = (Vector(v) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
XYZ = (X, Y, Z)
PIVOT = Vector((0, 0.058, 0.438))
CENTRES = {"Hull": Vector(), "Wheels": Vector(), "Turret": PIVOT}
TOL = 0.01
SIZE = 1024

# Hex swatches are display colours. Only the game controls the team tint.
PALETTE = {
    "Paint":     ("A8A08C", 0.81, 0.00),
    "Dark":      ("2A2B2A", 0.87, 0.00),
    "Metal":     ("51524D", 0.69, 0.44),
    "Canvas":    ("706C51", 0.91, 0.00),
    "Glass":     ("25383C", 0.53, 0.11),
    "TeamColor": ("808080", 0.80, 0.00),
}


def rgb(code):
    def linear(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return tuple(linear(v) for v in bytes.fromhex(code))


def material(name, code, roughness, metallic):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb(code), 1)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = mat.diffuse_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def link_object(name, data=None):
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def outline(z, half, front, back, dx, dy, rx=None, ry=None):
    """Eight corners of a plate with independently cropped bow and stern."""
    rx = dx if rx is None else rx
    ry = dy if ry is None else ry
    return [(-half + dx, front, z), (half - dx, front, z),
            (half, front + dy, z), (half, back - ry, z),
            (half - rx, back, z), (-half + rx, back, z),
            (-half, back - ry, z), (-half, front + dy, z)]


class Body:
    """Accumulate closed sections directly in one mesh per exported part."""

    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.colours = []

    def face(self, indices, colour):
        self.faces.append(tuple(indices))
        self.colours.append(colour)

    def loft(self, sections, colours, start=None, end=None):
        # Profiles are ordered around the axis, including the mirrored parts.
        rows = [[Vector(p) for p in row] for row in sections]
        n = len(rows[0])
        if isinstance(colours, str):
            colours = [colours] * (len(rows) - 1)
        check(len(colours) == len(rows) - 1, "Missing section colour")
        a, b, c = rows[0][:3]
        axis = sum(rows[-1], Vector()) - sum(rows[0], Vector())
        if (b - a).cross(c - a).dot(axis) < 0:
            for row in rows:
                row.reverse()
        first = len(self.vertices)
        for row in rows:
            check(len(row) == n, "Mismatched section profiles")
            self.vertices.extend(row)
        self.face(range(first + n - 1, first - 1, -1), start or colours[0])
        for j, colour in enumerate(colours):
            offset = first + j * n
            for i in range(n):
                p, q = offset + i, offset + (i + 1) % n
                self.face((p, q, q + n, p + n), colour)
        offset = first + (len(rows) - 1) * n
        self.face(range(offset, offset + n), end or colours[-1])

    def box(self, centre, size, colour, axes=XYZ, cut=0):
        u, v, w = axes
        a, b, h = (d / 2 for d in size)
        if cut:
            check(0 < cut < min(a, b), "Excessive corner cut")
            points = [(x, y) for x, y, _ in outline(0, a, -b, b, cut, cut)]
        else:
            points = [(-a, -b), (a, -b), (a, b), (-a, b)]
        o = Vector(centre)
        self.loft([[o + u * x + v * y + w * z for x, y in points]
                   for z in (-h, h)], colour)

    def turn(self, centre, axis, profile, colours, n=12, start=None, end=None):
        """Closed lathed mesh. Profile entries give axial position and radius."""
        w = Vector(axis).normalized()
        u = X if abs(w.x) < 0.9 else Y
        u = (u - w * u.dot(w)).normalized()
        v = w.cross(u)
        radial = [u * cos(2*pi*i/n) + v * sin(2*pi*i/n) for i in range(n)]
        o = Vector(centre)
        self.loft([[o + w * t + d * r for d in radial] for t, r in profile],
                  colours, start, end)

    def rod(self, a, b, radius, colour, n=8):
        delta = Vector(b) - Vector(a)
        self.turn(a, delta, [(0, radius), (delta.length, radius)], colour, n)

    def install(self, root, materials):
        origin = CENTRES[self.name]
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([tuple(v - origin) for v in self.vertices], [], self.faces)
        used = [m for m in materials if m in self.colours]
        for name in used:
            mesh.materials.append(materials[name])
        for face, colour in zip(mesh.polygons, self.colours):
            face.material_index = used.index(colour)
        mesh.update()
        mesh.calc_loop_triangles()
        print(self.name, len(mesh.loop_triangles), "triangles")
        obj = link_object(self.name, mesh)
        obj.parent = root
        obj.location = origin
        return obj


AXLES = (-0.583, 0, 0.583)


def running_gear():
    wheels = Body("Wheels")
    for y in AXLES:
        for side in (-1, 1):
            out = side * X
            o = Vector((side * 0.345, y, 0.187))
            # Rounded shoulders, an inset bead, and a dished, bolted hub.
            wheels.turn(o, out, [(-0.066, 0.124), (-0.071, 0.150),
                                 (-0.054, 0.176), (0.054, 0.176),
                                 (0.072, 0.154), (0.072, 0.116),
                                 (0.064, 0.104)], "Dark", 24)
            wheels.turn(o, out, [(0.061, 0.111), (0.074, 0.111),
                                 (0.078, 0.096), (0.066, 0.085),
                                 (0.066, 0.052), (0.077, 0.046),
                                 (0.080, 0.039)],
                        ["Metal", "Paint", "Metal", "Paint", "Metal", "Paint"],
                        16, end="Metal")
            for i in range(6):
                a = i * pi / 3
                p = o + (cos(a) * Y + sin(a) * Z) * 0.068
                wheels.turn(p, out, [(0.065, 0.009), (0.074, 0.008)], "Metal", 5)
            for i in range(24):
                a = i * pi / 12
                r = Y * sin(a) + Z * cos(a)
                tangent = Y * cos(a) - Z * sin(a)
                # Opposite tyre shoulders carry alternating diagonal tread blocks.
                skew = 0.009 if i % 2 else -0.009
                block = [(-0.060, -0.014 - skew), (0.060, -0.014 + skew),
                         (0.060, 0.014 + skew), (-0.060, 0.014 - skew)]
                wheels.loft([[o + r * h + out * x + tangent * t for x, t in block]
                             for h in (0.168, 0.187)], "Dark")
    return wheels


def chassis(h):
    h.loft([outline(0.111, 0.217, -0.766, 0.868, 0.055, 0.105, 0.04, 0.05),
            outline(0.255, 0.268, -1.000, 0.978, 0.048, 0.148, 0.036, 0.066),
            outline(0.379, 0.268, -0.856, 0.966, 0.046, 0.077, 0.04, 0.051)],
           "Paint", start="Dark")
    h.loft([outline(0.378, 0.407, -0.856, 0.966, 0.135, 0.112, 0.062, 0.051),
            outline(0.400, 0.407, -0.831, 0.966, 0.135, 0.106, 0.062, 0.051),
            outline(0.438, 0.246, -0.712, 0.925, 0.086, 0.087, 0.045, 0.047)],
           "Paint", start="Dark")
    for y in AXLES:
        h.rod((-0.31, y, 0.187), (0.31, y, 0.187), 0.057, "Dark")

    for side in (-1, 1):
        out = X * side
        h.box((side * 0.405, 0.09, 0.388), (0.019, 1.635, 0.025), "Paint")
        # Slanted lockers between the wheel arches, with recessed step treads.
        for y in (-0.2915, 0.2915):
            o = out * 0.318 + Y * y
            h.loft([[o + Vector(p) for p in outline(z, 0.074, -l, l, 0.012, 0.014)]
                    for z, l in ((0.174, 0.079), (0.282, 0.087), (0.380, 0.135))],
                   "Paint")
            h.box(o + out * 0.075 + Z * 0.280, (0.009, 0.134, 0.127), "Canvas")
            h.box(o + out * 0.083 + Z * 0.317, (0.012, 0.046, 0.013), "Metal")
            h.box(o + out * 0.071 + Z * 0.183, (0.054, 0.146, 0.019), "Dark")
        for y in (-0.796, 0.794):
            h.box((side * 0.333, y, 0.270), (0.150, 0.018, 0.226), "Dark")
            h.box((side * 0.334, y, 0.360), (0.155, 0.034, 0.039), "Paint")

        # The two banks of sloping side armour sit flush on the shoulder plane.
        along = (out * 0.161 - Z * 0.038).normalized()
        up = (out * 0.038 + Z * 0.161).normalized()
        axes = (along, Y, up)
        for y, length in ((-0.477, 0.285), (0.617, 0.274)):
            o = Vector((side * 0.3265, y, 0.419))
            h.box(o + up * 0.004, (0.135, length, 0.013), "TeamColor", axes, 0.016)
            for sign in (-1, 1):
                h.box(o + along * 0.050 + Y * (sign * (length/2 - 0.026)) + up * 0.012,
                      (0.021, 0.032, 0.007), "Metal", axes)
        for y in (-0.191, 0.102, 0.357):
            h.box((side * 0.350, y, 0.418), (0.093, 0.024, 0.016), "Paint", axes)

        # Paired rear bins with canvas lids and two hold-down straps each.
        o = Vector((side * 0.316, 0.851, 0.452))
        h.box(o, (0.157, 0.168, 0.094), "Paint", cut=0.014)
        h.box(o + Z * 0.048, (0.164, 0.172, 0.021), "Canvas", cut=0.015)
        for s in (-1, 1):
            h.box(o + Y * (s * 0.048) + Z * 0.059, (0.165, 0.016, 0.008), "Metal")
            h.box(o + Y * (s * 0.048) + out * 0.080 + Z * 0.014,
                  (0.009, 0.016, 0.088), "Metal")


def deck(h):
    # Offset raised driver's station and a hinged cover behind three dark prisms.
    offset = X * -0.077
    h.loft([[offset + Vector(p) for p in row] for row in (
        outline(0.424, 0.153, -0.755, -0.327, 0.056, 0.085),
        outline(0.497, 0.132, -0.657, -0.360, 0.043, 0.056),
        outline(0.505, 0.115, -0.642, -0.374, 0.041, 0.055))], "Paint")
    o = offset + Vector((0, -0.478, 0.508))
    h.box(o, (0.192, 0.180, 0.013), "Metal", cut=0.037)
    h.box(o + Z * 0.008, (0.181, 0.167, 0.016), "Paint", cut=0.035)
    h.box(o + Y * 0.082 + Z * 0.011, (0.090, 0.022, 0.019), "Metal")
    for i in (-1, 0, 1):
        a = i * radians(21)
        u, v = X * cos(a) + Y * sin(a), Y * cos(a) - X * sin(a)
        o = offset + Vector((0.073 * i, -0.631 + 0.017 * abs(i), 0.520))
        h.box(o, (0.065, 0.046, 0.042), "Metal", (u, v, Z))
        h.box(o - v * 0.023, (0.054, 0.009, 0.024), "Glass", (u, v, Z))
        h.box(o + Z * 0.021 - v * 0.005, (0.070, 0.058, 0.009), "Paint", (u, v, Z))
    h.turn((0.151, -0.477, 0.437), Z,
           [(0, 0.081), (0.012, 0.081), (0.021, 0.069)], ["Metal", "Paint"], 12)
    h.box((0.154, -0.476, 0.461), (0.081, 0.018, 0.013), "Metal")
    for side in (-1, 1):
        # Shadowed engine grilles with parallel louvres.
        o = Vector((side * 0.109, 0.632, 0.441))
        h.box(o, (0.202, 0.318, 0.015), "Metal", cut=0.012)
        h.box(o + Z * 0.008, (0.179, 0.295, 0.006), "Dark")
        for i in range(8):
            h.box(o + Z * 0.014 + Y * ((i - 3.5) * 0.035),
                  (0.178, 0.017, 0.012), "Canvas")
        o = Vector((side * 0.175, 0.847, 0.435))
        h.turn(o, Z, [(0, 0.038), (0.018, 0.038), (0.034, 0.021)], "Paint", 8)
        h.rod(o + Z * 0.030, o + Z * 0.075, 0.013, "Dark", 8)
        h.rod(o + Z * 0.070, o + Z * (0.301 + 0.021 * side) + Y * 0.026,
              0.0035, "Metal", 6)


def fittings(h):
    # Clipped corners carry hooded pairs of lamps behind open steel guards.
    for side in (-1, 1):
        out = X * side
        u = (out + Y * 0.49).normalized()
        v = (Y - out * 0.49).normalized()
        axes = (u, v, Z)
        o = Vector((side * 0.309, -0.810, 0.402))
        h.box(o + v * 0.010, (0.135, 0.083, 0.067), "Paint", axes, 0.012)
        for s in (-1, 1):
            p = o + u * (s * 0.029)
            h.turn(p, -v, [(0.029, 0.026), (0.043, 0.026), (0.046, 0.019)],
                   "Metal", 8, end="Glass")
            h.box(o + u * (s * 0.059) - v * 0.044, (0.008, 0.030, 0.078), "Metal", axes)
            h.box(o + Z * (s * 0.036) - v * 0.044, (0.128, 0.034, 0.008), "Metal", axes)
        h.box(o - v * 0.055, (0.009, 0.008, 0.072), "Metal", axes)

    # A shallow loop follows the rake of the glacis. End eyes and two cleats
    # stand proud of the sheet so the cable remains legible from overhead.
    def nose(x, t):
        return Vector((x, -1 + 0.144 * t - 0.006, 0.255 + 0.124 * t + 0.006))

    path = [nose(x, t) for x, t in ((-0.185, 0.81), (-0.157, 0.55),
            (-0.093, 0.36), (0, 0.29), (0.093, 0.36), (0.157, 0.55), (0.185, 0.81))]
    for a, b in zip(path, path[1:]):
        d = (b - a).normalized() * 0.003
        h.rod(a - d, b + d, 0.008, "Metal", 6)
    slope = Vector((0, 0.144, 0.124)).normalized()
    normal = X.cross(slope)
    for side in (-1, 1):
        p = nose(side * 0.185, 0.81)
        h.turn(p, normal, [(-0.017, 0.026), (0.011, 0.026), (0.013, 0.014)],
               "Metal", 8, end="Dark")
        h.box(nose(side * 0.093, 0.36), (0.021, 0.046, 0.026),
              "Paint", (X, slope, normal))

    # Close the gap between the vertical door sill and the raked lower hull.
    h.loft([outline(0.143, 0.166, 0.851, 0.958, 0.016, 0.018),
            outline(0.254, 0.183, 0.851, 0.966, 0.016, 0.018)], "Paint")
    # Rear access door, threshold and handrail.
    o = Vector((0, 0.983, 0.270))
    axes = (X, Z, Y)
    h.box(o - Y * 0.013, (0.342, 0.241, 0.045), "Metal", axes, 0.023)
    h.box(o + Y * 0.008, (0.308, 0.215, 0.017), "Paint", axes, 0.017)
    h.box((0, 0.965, 0.147), (0.364, 0.068, 0.021), "Dark")
    for s in (-1, 1):
        h.box((-0.153, 0.994, 0.270 + s * 0.069), (0.044, 0.012, 0.042), "Metal")
        h.box((0.108, 0.996, 0.270 + s * 0.040), (0.018, 0.008, 0.018), "Metal")
        h.box((0.243 * s, 0.964, 0.354), (0.091, 0.035, 0.041), "Metal")
        h.box((0.243 * s, 0.984, 0.354), (0.073, 0.009, 0.022), "Glass")
    h.box((0.108, 0.996, 0.270), (0.010, 0.008, 0.082), "Dark")


def hull():
    h = Body("Hull")
    chassis(h)
    deck(h)
    fittings(h)
    return h


def pods(t):
    a = radians(30)
    forward = -Y * cos(a) + Z * sin(a)
    up = Y * sin(a) + Z * cos(a)
    axes = (X, up, forward)
    for side in (-1, 1):
        out = X * side
        centre = Vector((side * 0.277, 0.022, 0.6425))
        # Four closed silhouettes, each with a raised collar, narrow bevel and
        # recessed dark disc. All of the detail is exterior game geometry.
        for column in (-1, 1):
            for row in (-1, 1):
                p = centre + 0.050 * (out * column + up * row)
                t.turn(p, forward,
                       [(-0.238, 0.040), (-0.236, 0.046), (-0.211, 0.046),
                        (-0.206, 0.043), (0.187, 0.043), (0.198, 0.047),
                        (0.236, 0.047), (0.241, 0.043), (0.241, 0.037),
                        (0.236, 0.035)],
                       ["Metal", "Paint", "Metal", "Paint", "Metal",
                        "Paint", "Metal", "Paint", "Metal"],
                       16, start="Canvas", end="Dark")
        for d in (-0.144, 0.128):
            p = centre + d * forward
            t.box(p, (0.198, 0.198, 0.029), "Canvas", axes, 0.023)
            t.box(p + out * 0.101, (0.009, 0.057, 0.035), "Metal", axes)
        t.box(centre - up * 0.032, (0.209, 0.143, 0.138), "TeamColor", axes, 0.018)
        p = centre - up * 0.031
        t.turn(p, out, [(-0.133, 0.064), (0.104, 0.064), (0.113, 0.056),
                        (0.113, 0.042), (0.119, 0.039)],
               ["Metal", "Metal", "Paint", "Metal"], 12, end="Paint")
        t.box(p + out * 0.120, (0.009, 0.041, 0.013), "Metal", (out, up, forward))


def radar(t):
    # A cropped, back-raked panel, a dark face with a thin surround, and a
    # ribbed back. The top edge of the surround defines the model's height.
    a = radians(17)
    front = -Y * cos(a) + Z * sin(a)
    up = Y * sin(a) + Z * cos(a)
    axes = (X, up, front)
    o = Vector((0, 0.331, 0.850 - 0.074 * cos(a) - 0.021 * sin(a)))
    t.turn((0, 0.280, 0.599), Z, [(0, 0.073), (0.033, 0.073), (0.053, 0.053)],
           ["Metal", "Paint"], 12)
    t.loft([outline(0.641, 0.043, 0.242, 0.329, 0.011, 0.011),
            outline(0.729, 0.038, 0.274, 0.356, 0.011, 0.011)], "Paint")
    t.rod((-0.066, 0.319, 0.711), (0.066, 0.319, 0.711), 0.034, "Metal", 10)
    t.box(o, (0.393, 0.148, 0.042), "Metal", axes, 0.015)
    t.box(o + front * 0.021, (0.365, 0.122, 0.008), "Dark", axes, 0.008)
    t.box(o - front * 0.024, (0.346, 0.109, 0.014), "Canvas", axes, 0.010)
    for i in range(-3, 4):
        t.box(o - front * 0.034 + X * (i * 0.049),
              (0.009, 0.111, 0.014), "Metal", axes)
    t.box(o - front * 0.042 - up * 0.021, (0.088, 0.085, 0.025), "Paint", axes, 0.009)


def turret():
    t = Body("Turret")
    t.turn(PIVOT, Z, [(-0.003, 0.215), (0.018, 0.215), (0.036, 0.190)],
           ["Dark", "Metal"], 24)
    t.loft([outline(0.465, 0.165, -0.192, 0.322, 0.061, 0.052, 0.034, 0.048),
            outline(0.505, 0.179, -0.228, 0.350, 0.060, 0.064, 0.045, 0.045),
            outline(0.603, 0.167, -0.211, 0.341, 0.053, 0.058, 0.043, 0.046),
            outline(0.632, 0.149, -0.178, 0.316, 0.047, 0.051, 0.036, 0.041)],
           "Paint")
    # Keep a broad clear roof panel for tinting at the overhead camera angle.
    t.box((0, 0.015, 0.633), (0.287, 0.357, 0.009), "Metal", cut=0.036)
    t.box((0, 0.015, 0.640), (0.275, 0.345, 0.011), "TeamColor", cut=0.032)
    for side in (-1, 1):
        out = X * side
        t.box((0.170 * side, 0.029, 0.551), (0.311, 0.089, 0.019),
              "TeamColor", (Y, Z, out), 0.014)
        # Small exposed return panels on the rear cheeks.
        u = (Y - out).normalized()
        n = (Y + out).normalized()
        t.box((0.151 * side, 0.323, 0.552), (0.055, 0.080, 0.012),
              "TeamColor", (u, Z, n), 0.007)
        for y in (-0.109, 0.139):
            t.turn((0.113 * side, y, 0.644), Z, [(0, 0.008), (0.005, 0.008)],
                   "Metal", 6)
        t.box((0.104 * side, 0.208, 0.634), (0.052, 0.020, 0.019), "Metal")
    t.box((0, -0.218, 0.556), (0.184, 0.054, 0.068), "Metal", cut=0.012)
    t.box((0, -0.245, 0.553), (0.143, 0.010, 0.038), "Glass")
    t.box((0, -0.224, 0.591), (0.197, 0.083, 0.012), "Paint", cut=0.009)
    t.box((0, 0.346, 0.550), (0.196, 0.024, 0.079), "Canvas", cut=0.008)
    for i in (-1, 0, 1):
        t.box((0, 0.360, 0.549 + i * 0.020), (0.165, 0.011, 0.009), "Metal")
    pods(t)
    radar(t)
    return t


# A renderer-independent diffuse bake. Unwrap all painted faces together so
# the three objects can share one image. The bottom 48 rows hold a dust ramp
# for the charcoal material, avoiding hundreds of tiny islands on the treads.
def smart_layout(parts):
    verts, faces, targets = [], [], []
    for obj in parts:
        mesh = obj.data
        remap = {}
        for poly in mesh.polygons:
            if mesh.materials[poly.material_index].name != "Paint":
                continue
            indices = []
            for index in poly.vertices:
                if index not in remap:
                    remap[index] = len(verts)
                    verts.append(tuple(mesh.vertices[index].co + obj.location))
                indices.append(remap[index])
            faces.append(indices)
            targets.append((obj.name, poly.index))

    guide = bpy.data.meshes.new("Atlas guide")
    temp = link_object("Atlas guide", guide)
    try:
        guide.from_pydata(verts, [], faces)
        guide.update()
        guide.uv_layers.new(name="UVMap")
        bpy.ops.object.select_all(action='DESELECT')
        temp.select_set(True)
        bpy.context.view_layer.objects.active = temp
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        result = bpy.ops.uv.smart_project(angle_limit=radians(56), margin_method='ADD',
                                          island_margin=0.003, correct_aspect=False)
        check('FINISHED' in result, "Smart UV Project was cancelled")
        bpy.ops.object.mode_set(mode='OBJECT')
        uv = guide.uv_layers.active.uv
        atlas = {}
        for poly, key, source in zip(guide.polygons, targets, faces):
            # Match corners by vertex even if edit mode rotated the first loop.
            corners = {}
            for li in poly.loop_indices:
                u, v = uv[li].vector
                corners[guide.loops[li].vertex_index] = ((4 + 1016*u) / SIZE,
                                                         (52 + 968*v) / SIZE)
            atlas[key] = [corners[i] for i in source]
    finally:
        if temp.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(temp, do_unlink=True)
        bpy.data.meshes.remove(guide)

    for obj in parts:
        mesh = obj.data
        uv = mesh.uv_layers.new(name="UVMap").uv
        for poly in mesh.polygons:
            corners = atlas.get((obj.name, poly.index))
            for j, li in enumerate(poly.loop_indices):
                if corners:
                    uv[li].vector = corners[j]
                else:
                    p = mesh.vertices[mesh.loops[li].vertex_index].co + obj.location
                    uv[li].vector = (0.025 + p.z, (24.0 + 10.0*p.y) / SIZE)
        mesh.update()


def broken_pattern():
    # Linear interpolation on a triangular grid gives long straight boundaries
    # and occasional sharp turns. A second scale breaks up long straight runs.
    rng = random.Random(6149)
    grid = [[rng.random() for _ in range(64)] for _ in range(64)]

    def field(x, y):
        i, j = floor(x), floor(y)
        u, v = x - i, y - j
        a, b = grid[j & 63], grid[(j + 1) & 63]
        i, k = i & 63, (i + 1) & 63
        if u + v <= 1:
            return (1-u-v)*a[i] + u*a[k] + v*b[i]
        return (u+v-1)*b[k] + (1-u)*b[i] + (1-v)*a[k]

    def sample(x, y, z):
        u = 4.7*x + 2.1*y + 2.8*z + 14.32
        v = 3.7*y - 0.9*x - 2.9*z + 9.73
        mask = 0.79*field(u, v) + 0.21*field(32 - 2.4*v, 2.4*u)
        hue = field(u*0.87 + 11.4, v*0.83 + 14.6)
        return int(mask * 255), int(hue * 255)
    return sample


def hard_edges(mesh):
    first = {}
    sharp = set()
    for poly in mesh.polygons:
        for key in poly.edge_keys:
            if key not in first:
                first[key] = poly.normal.copy()
            elif first[key].dot(poly.normal) < 0.86:
                sharp.add(key)
    return sharp


def rasterise(parts):
    total = SIZE * SIZE
    sample = broken_pattern()
    masks, hues = bytearray(total), bytearray(total)
    heights, wear = array('f', [-1]) * total, array('f', [0]) * total
    counts = [[0.0] * 256 for _ in range(256)]
    for obj in parts:
        mesh = obj.data
        sharp = hard_edges(mesh)
        uv = mesh.uv_layers.active.uv
        mesh.calc_loop_triangles()
        for tri in mesh.loop_triangles:
            if mesh.materials[tri.material_index].name != "Paint":
                continue
            (ax, ay), (bx, by), (cx, cy) = [
                (uv[i].vector.x * SIZE - 0.5, uv[i].vector.y * SIZE - 0.5)
                for i in tri.loops]
            det = (by-cy)*(ax-cx) + (cx-bx)*(ay-cy)
            if abs(det) < 1e-9:
                continue
            ids = tuple(tri.vertices)
            a, b, c = [mesh.vertices[i].co + obj.location for i in ids]
            double_area = (b-a).cross(c-a).length
            # Barycentric weight times altitude is the distance to an edge.
            # Internal diagonals of a triangulated plate must never show wear.
            edges = []
            for i, j in ((1, 2), (2, 0), (0, 1)):
                key = tuple(sorted((ids[i], ids[j])))
                if key in sharp:
                    length = (mesh.vertices[ids[i]].co - mesh.vertices[ids[j]].co).length
                    edges.append((double_area / max(length, 1e-9), 0.0))
                else:
                    edges.append((0.0, 1.0))
            (ha, da), (hb, db), (hc, dc) = edges
            importance = max(0.15, tri.normal.z)
            x0, x1 = max(0, floor(min(ax, bx, cx))), min(SIZE-1, floor(max(ax, bx, cx)))
            y0, y1 = max(48, floor(min(ay, by, cy))), min(SIZE-1, floor(max(ay, by, cy)))
            for py in range(y0, y1 + 1):
                for px in range(x0, x1 + 1):
                    l = ((by-cy)*(px-cx) + (cx-bx)*(py-cy)) / det
                    m = ((cy-ay)*(px-cx) + (ax-cx)*(py-cy)) / det
                    n = 1 - l - m
                    if min(l, m, n) < -1e-6:
                        continue
                    index = py*SIZE + px
                    x = a.x*l + b.x*m + c.x*n
                    y = a.y*l + b.y*m + c.y*n
                    z = a.z*l + b.z*m + c.z*n
                    mask, hue = sample(x, y, z)
                    counts[mask][hue] += importance
                    masks[index], hues[index], heights[index] = mask, hue, z
                    dist = min(l*ha + da, m*hb + db, n*hc + dc)
                    wear[index] = 0.29 * max(0.0, 1.0 - dist / 0.011) ** 2
    return masks, hues, heights, wear, counts


def percentile(hist, fraction):
    remaining = sum(hist) * fraction
    check(remaining > 0, "Empty UV raster")
    for value, count in enumerate(hist):
        remaining -= count
        if remaining <= 0:
            return value
    return 255


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t*t*(3 - 2*t)


def diffuse_pixels(parts):
    masks, hues, heights, wear, hist = rasterise(parts)
    # Aim for 40 percent disruptive paint, weighting upward faces more heavily.
    edge = percentile([sum(row) for row in hist], 0.60)
    split = percentile([sum(column) for column in zip(*hist[edge:])], 0.56)
    base, olive, brown, dust, dark = map(rgb, ("A8A08C", "4E5138", "5A4632",
                                               "B99C75", "2A2B2A"))
    rgba = array('f', [*base, 1]) * (SIZE*SIZE)
    for x in range(SIZE):
        z = (x + 0.5)/SIZE - 0.025
        amount = 0.125 * smooth((0.435 - z) / 0.415)
        for k in range(3):
            rgba[4*x+k] = dark[k] + amount * (dust[k] - dark[k])
    rgba[:48*SIZE*4] = rgba[:SIZE*4] * 48
    filled = bytearray(SIZE*SIZE)
    for i in range(48*SIZE, SIZE*SIZE):
        z = heights[i]
        if z < 0:
            continue
        filled[i] = 1
        coverage = smooth((masks[i] - edge + 5) / 10)
        mix = smooth((hues[i] - split + 7) / 14)
        dirt = 0.30 * smooth((0.49 - z) / 0.42)
        shade = 1 - wear[i]
        for k in range(3):
            camo = olive[k] + mix * (brown[k] - olive[k])
            paint = (base[k] + coverage * (camo - base[k])) * shade
            rgba[i*4+k] = paint + dirt * (dust[k] - paint)

    # Dilate into island gutters to suppress bright seams in lower mip levels.
    for _ in range(5):
        fringe = []
        for i in range(48*SIZE, SIZE*SIZE):
            if filled[i]:
                continue
            for j in (i-1, i+1, i-SIZE, i+SIZE):
                if j < SIZE*SIZE and filled[j]:
                    rgba[4*i:4*i+3] = rgba[4*j:4*j+3]
                    fringe.append(i)
                    break
        for i in fringe:
            filled[i] = 1
    return rgba


def bake(parts, materials):
    smart_layout(parts)
    pixels = diffuse_pixels(parts)
    image = bpy.data.images.new("Desert paint", width=SIZE, height=SIZE,
                                alpha=False, float_buffer=True)
    image.pixels.foreach_set(pixels)
    image.update()
    image.pack()
    for name in ("Paint", "Dark"):
        tree = materials[name].node_tree
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.location = (-420, 200)
        shader = tree.nodes.get("Principled BSDF")
        tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])


def flat_materials(parts, materials):
    for name in ("Paint", "Dark"):
        tree = materials[name].node_tree
        for node in list(tree.nodes):
            if node.type == 'TEX_IMAGE':
                tree.nodes.remove(node)
        tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (
            *rgb(PALETTE[name][0]), 1)
    for obj in parts:
        while len(obj.data.uv_layers):
            obj.data.uv_layers.remove(obj.data.uv_layers[0])


def export_glb(root, parts):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in [root, *parts]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.context.view_layer.update()
    options = dict(filepath=GLB, check_existing=False, export_format='GLB',
                   use_selection=True, export_yup=True, export_apply=True,
                   export_texcoords=True, export_normals=True, export_materials='EXPORT',
                   export_image_format='JPEG', export_keep_originals=False,
                   export_cameras=False, export_lights=False, export_animations=False)
    if "export_jpeg_quality" in bpy.ops.export_scene.gltf.get_rna_type().properties:
        options["export_jpeg_quality"] = 92
    # Keep any transient image conversion by the bundled exporter local too.
    previous = tempfile.tempdir
    try:
        tempfile.tempdir = HERE
        result = bpy.ops.export_scene.gltf(**options)
    finally:
        tempfile.tempdir = previous
    check('FINISHED' in result, "glTF export did not finish")
    with open(GLB, "rb") as f:
        blob = f.read()
    magic, version, length = struct.unpack_from("<4sII", blob)
    check(magic == b"glTF" and version == 2 and length == len(blob),
          "Invalid GLB header or length")
    count, kind = struct.unpack_from("<I4s", blob, 12)
    check(kind == b"JSON", "The GLB lacks a JSON chunk")
    doc = json.loads(blob[20:20+count].decode("utf-8"))
    size, kind = struct.unpack_from("<I4s", blob, 20+count)
    binary = memoryview(blob)[28+count:]
    check(kind == b"BIN\0" and size == len(binary), "Invalid GLB binary chunk")
    return doc, binary, length


def jpeg_dimensions(data):
    # Walk the marker segments up to the JPEG start-of-frame record.
    check(bytes(data[:2]) == b"\xff\xd8", "Packed image is not JPEG")
    i = 2
    while i + 9 < len(data):
        while data[i] == 255:
            i += 1
        marker = data[i]
        i += 1
        length = struct.unpack_from(">H", data, i)[0]
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack_from(">HH", data, i+3)
            return width, height
        check(length >= 2 and marker != 0xDA, "Missing JPEG dimensions")
        i += length
    raise ValueError("Truncated JPEG")


def check_atlas(doc, binary):
    images = doc.get("images", [])
    check(len(images) == 1, "Expected one shared atlas")
    img = images[0]
    check(img.get("mimeType") == "image/jpeg" and "uri" not in img,
          "The paint atlas must be an embedded JPEG")
    view = doc["bufferViews"][img["bufferView"]]
    start = view.get("byteOffset", 0)
    check(jpeg_dimensions(binary[start:start + view["byteLength"]]) == (SIZE, SIZE),
          "Unexpected JPEG size")
    for mat in doc["materials"]:
        if mat["name"] in ("Paint", "Dark"):
            tex = mat["pbrMetallicRoughness"]["baseColorTexture"]
            check(doc["textures"][tex["index"]]["source"] == 0, "Atlas link missing")


def node_transform(node):
    if "matrix" in node:
        m = node["matrix"]
        return Matrix([m[i:i+4] for i in range(0, 16, 4)]).transposed()
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    return Matrix.LocRotScale(Vector(node.get("translation", (0, 0, 0))),
                              Quaternion((w, x, y, z)),
                              Vector(node.get("scale", (1, 1, 1))))


def positions(doc, binary, accessor):
    # Read the exported vertices, including any interleaving and both offsets.
    # Also check the accessor bounds used by viewers to frame the asset.
    check(accessor["componentType"] == 5126 and accessor["type"] == "VEC3",
          "Expected floating point POSITION vectors")
    view = doc["bufferViews"][accessor["bufferView"]]
    stride = view.get("byteStride", 12)
    offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    low, high = accessor["min"], accessor["max"]
    for index in range(accessor["count"]):
        p = struct.unpack_from("<3f", binary, offset + index*stride)
        check(all(isfinite(p[i]) and low[i]-1e-5 <= p[i] <= high[i]+1e-5
                  for i in range(3)), "Position outside accessor bounds")
        yield Vector(p)


def verify(doc, binary, size):
    check(size < 3_000_000, "GLB must be under 3 MB")
    check(len(doc["buffers"]) == 1 and "uri" not in doc["buffers"][0],
          "Expected a single GLB buffer")
    check(not doc.get("animations") and not doc.get("cameras") and
          "KHR_lights_punctual" not in doc.get("extensionsUsed", []),
          "Unexpected animation, camera or light")
    nodes = doc["nodes"]
    names = [node["name"] for node in nodes]
    check(len(names) == 4 and set(names) == {ROOT, *CENTRES}, f"Unexpected nodes {names}")
    root_index = names.index(ROOT)
    root = nodes[root_index]
    check(doc["scenes"][doc.get("scene", 0)]["nodes"] == [root_index],
          "The carrier must be the only scene root")
    check("mesh" not in root and sorted(root["children"]) ==
          sorted(names.index(k) for k in CENTRES), "Incorrect carrier hierarchy")
    root_matrix = node_transform(root)
    check(all(abs(root_matrix[i][j] - float(i == j)) < 1e-5
              for i in range(4) for j in range(4)), "Root must have identity transform")
    check(len(doc["meshes"]) == 3, "Expected three meshes")
    materials = doc["materials"]
    labels = [m["name"] for m in materials]
    check(len(labels) == 6 and set(labels) == set(PALETTE), f"Unexpected materials {labels}")
    team = materials[labels.index("TeamColor")]["pbrMetallicRoughness"]
    colour = team.get("baseColorFactor", (1, 1, 1, 1))
    check("baseColorTexture" not in team and
          all(abs(c - rgb("808080")[0]) < 0.002 for c in colour[:3]),
          "TeamColor must remain untinted mid-grey")

    lo, hi = [float("inf")] * 3, [-float("inf")] * 3
    triangles, used = {}, set()
    for name, origin in CENTRES.items():
        node = nodes[names.index(name)]
        check(not node.get("children"), f"Unexpected children of {name}")
        world = root_matrix @ node_transform(node)
        expected = Vector((origin.x, origin.z, -origin.y))
        check((world.translation - expected).length < 1e-5, f"Incorrect pivot on {name}")
        count = 0
        bottom = float("inf")
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            check(prim.get("mode", 4) == 4, "Expected triangle primitives")
            used.add(labels[prim["material"]])
            attrs = prim["attributes"]
            pos = doc["accessors"][attrs["POSITION"]]
            entries = doc["accessors"][prim["indices"]] if "indices" in prim else pos
            check(entries["count"] % 3 == 0, "Incomplete triangle")
            count += entries["count"] // 3
            if doc.get("images") and labels[prim["material"]] in ("Paint", "Dark"):
                check("TEXCOORD_0" in attrs and "TEXCOORD_1" not in attrs,
                      "Expected one UV set")
            for v in positions(doc, binary, pos):
                p = world @ v
                bottom = min(bottom, p.y)
                for i in range(3):
                    lo[i] = min(lo[i], p[i])
                    hi[i] = max(hi[i], p[i])
        check(count > 0, f"Empty mesh {name}")
        if name == "Wheels":
            check(abs(bottom) <= 1e-5, "Tyres must meet the ground")
        triangles[name] = count

    total = sum(triangles.values())
    check(used == set(PALETTE), "Some materials are unused")
    check(6000 <= total <= 14000, f"Out of budget at {total} triangles")
    dims = [hi[i] - lo[i] for i in range(3)]
    check(all(abs(a-b) <= TOL for a, b in zip(dims, (0.85, 0.85, 2.00)))
          and hi[1] <= 0.95, f"Unexpected glTF dimensions {dims}")
    check(abs(lo[1]) < 1e-5 and abs(hi[0] + lo[0]) < 1e-5
          and abs(hi[2] + lo[2]) < 1e-5, f"Off-centre footprint {lo} to {hi}")
    print("Verified GLB", size, "bytes,", total, "triangles", triangles,
          "glTF XYZ bounds", lo, hi)


def bake_and_export(root, parts, materials):
    try:
        bake(parts, materials)
        doc, binary, size = export_glb(root, parts)
        check_atlas(doc, binary)
        check(size < 3_000_000, "Textured file is too large")
    except Exception:
        print("Texture pass failed. Retrying the GLB with flat colours.")
        traceback.print_exc()
        flat_materials(parts, materials)
        doc, binary, size = export_glb(root, parts)
        check(not doc.get("images"), "Flat export retained a texture")
    verify(doc, binary, size)


def desert(scene):
    # These props exist only after the GLB has been written and verified.
    world = bpy.data.worlds.new("Desert sky")
    world.use_nodes = True
    scene.world = world
    sky = world.node_tree.nodes.get("Background")
    sky.inputs["Color"].default_value = (0.71, 0.80, 0.92, 1)
    sky.inputs["Strength"].default_value = 0.47

    ground_mesh = bpy.data.meshes.new("Sand for preview")
    ground_mesh.from_pydata([(-42, -42, -0.0005), (42, -42, -0.0005),
                             (42, 42, -0.0005), (-42, 42, -0.0005)],
                            [], [(0, 1, 2, 3)])
    ground_mesh.update()
    link_object("Sand for preview", ground_mesh)
    sand = material("Sand for preview", "C5A678", 0.98, 0)
    ground_mesh.materials.append(sand)
    tree = sand.node_tree
    coord = tree.nodes.new("ShaderNodeTexCoord")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 8.0
    noise.inputs["Detail"].default_value = 4.0
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*rgb("AE8B61"), 1)
    ramp.color_ramp.elements[1].color = (*rgb("DEC69D"), 1)
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], tree.nodes.get("Principled BSDF").inputs["Base Color"])

    sun = link_object("Warm sun", bpy.data.lights.new("Warm sun", 'SUN'))
    sun.location = (1.35, -1.55, 3.9)
    sun.rotation_euler = sun.location.to_track_quat('Z', 'Y').to_euler()
    sun.data.color = (1.0, 0.878, 0.716)
    sun.data.energy = 3.55
    sun.data.angle = radians(6)
    fill = link_object("Sky fill", bpy.data.lights.new("Sky fill", 'AREA'))
    fill.location = (2.3, 1.5, 2.5)
    fill.rotation_euler = fill.location.to_track_quat('Z', 'Y').to_euler()
    fill.data.shape = 'DISK'
    fill.data.size = 4.0
    fill.data.energy = 48
    fill.data.color = (0.80, 0.88, 1.0)


def frame(camera, points, bearing, elevation):
    a, e = radians(bearing), radians(elevation)
    away = Vector((sin(a)*cos(e), -cos(a)*cos(e), sin(e)))
    rotation = away.to_track_quat('Z', 'Y')
    right, up = rotation @ X, rotation @ Y
    xs = [v.dot(right) for v in points]
    ys = [v.dot(up) for v in points]
    centre = right * ((min(xs) + max(xs))/2) + up * ((min(ys) + max(ys))/2)
    # In the low side view, the bottom rays must still start above the sand.
    camera.location = centre + away * (25 if elevation < 10 else 5)
    camera.rotation_euler = rotation.to_euler()
    camera.data.ortho_scale = max(max(xs)-min(xs), max(ys)-min(ys)) * 1.14


def preview(parts):
    scene = bpy.context.scene
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.use_stamp = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.render.filepath = PREVIEW
    scene.render.use_file_extension = True
    scene.view_settings.view_transform = 'AgX'
    desert(scene)
    camera = link_object("Orthographic", bpy.data.cameras.new("Orthographic"))
    camera.data.type = 'ORTHO'
    camera.data.clip_end = 120
    scene.camera = camera
    bpy.context.view_layer.update()
    points = [obj.matrix_world @ v.co for obj in parts for v in obj.data.vertices]

    # Reuse the final path for both stills. Reading back the display-referred
    # PNGs avoids depending on Render Result pixel access in background mode.
    # A three-degree elevation keeps the ground visible in the broadside view.
    combined = array('f', [0]) * (1024 * 512 * 4)
    row = 512 * 4
    for column, (bearing, elevation) in enumerate(((37, 50), (90, 3))):
        frame(camera, points, bearing, elevation)
        bpy.context.view_layer.update()
        result = bpy.ops.render.render(write_still=True)
        check('FINISHED' in result, "Eevee preview render failed")
        still = bpy.data.images.load(PREVIEW, check_existing=False)
        try:
            check(tuple(still.size) == (512, 512), "Incorrect still size")
            rgba = array('f', [0]) * (512 * row)
            still.pixels.foreach_get(rgba)
            for y in range(512):
                j = (y * 2 + column) * row
                combined[j:j+row] = rgba[y*row:(y+1)*row]
        finally:
            bpy.data.images.remove(still)

    sheet = bpy.data.images.new("Carrier views", width=1024, height=512, alpha=False)
    sheet.pixels.foreach_set(combined)
    sheet.update()
    sheet.filepath_raw = PREVIEW
    sheet.file_format = 'PNG'
    sheet.save()
    with open(PREVIEW, "rb") as f:
        header = f.read(24)
    check(header[:8] == b"\x89PNG\r\n\x1a\n" and
          struct.unpack_from(">II", header, 16) == (1024, 512),
          "Invalid combined preview")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'NONE'
    root = link_object(ROOT)
    materials = {name: material(name, *values) for name, values in PALETTE.items()}
    parts = [body.install(root, materials) for body in (hull(), running_gear(), turret())]
    bpy.context.view_layer.update()
    bake_and_export(root, parts, materials)
    preview(parts)
    print("Wrote", GLB, "and", PREVIEW)


if __name__ == "__main__":
    main()
