"""Build, export, check, and photograph the Soviet AA Gun Track in Blender.

All coordinates in the modelling functions are in tile units in the same
ground-centred frame. Part.finish() changes them to pivot-relative coordinates.
The four meshes below are original game art, with no external assets.
"""

import json
import math
import os
import struct
from array import array
from math import cos, pi, radians, sin

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "aa-gun-track.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ATLAS_SIZE = 1024
X, Y, Z = (Vector(row) for row in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
XYZ = (X, Y, Z)
ZERO = Vector((0, 0, 0))
RING = Vector((0, 0, 0.460))
TRUNNION = Vector((0, -0.426, 0.554))
RAISE = radians(19)
REAR = 1.020
FRONT = REAR - 2.500
ROOT = "SovietAaGunTrack"
PAINT, DARK, METAL, CANVAS, GLASS, TEAM = range(6)
# Display RGB, roughness and metallic fraction. Keep the tint neutral and bare.
FINISHES = (
    ("Paint",     (78, 84, 61),  0.80, 0.07),
    ("Dark",      (37, 39, 37),  0.85, 0.05),
    ("Metal",     (63, 66, 64),  0.72, 0.53),
    ("Canvas",    (119, 102, 72), 0.86, 0.00),
    ("Glass",     (38, 53, 56),  0.54, 0.21),
    ("TeamColor", (131, 131, 131), 0.79, 0.04),
)


def linear(rgb):
    def convert(v):
        s = v / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4
    return tuple(convert(v) for v in rgb) + (1.0,)


def principled(material):
    return next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def make_materials():
    materials = []
    for name, rgb, rough, metallic in FINISHES:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.diffuse_color = linear(rgb)
        bsdf = principled(m)
        bsdf.inputs["Base Color"].default_value = linear(rgb)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
        materials.append(m)
    return materials


class Part:
    """Collect disconnected welded plates and fittings in a single mesh."""

    def __init__(self, name, pivot):
        self.name = name
        self.pivot = Vector(pivot)
        self.points = []
        self.faces = []
        self.coats = []
        self.stains = []
        self.obj = None

    def ring(self, pts):
        first = len(self.points)
        self.points.extend(tuple(p) for p in pts)
        return list(range(first, len(self.points)))

    def face(self, ids, coat):
        self.faces.append(tuple(ids))
        self.coats.append(coat if isinstance(coat, tuple) else (coat, 1.0))

    def rust(self, point, downhill, length, width):
        a = Vector(point)
        delta = Vector(downhill).normalized() * length
        self.stains.append((a, delta, width))

    def triangles(self):
        return sum(len(face) - 2 for face in self.faces)

    def finish(self, materials, parent, parent_pivot):
        mesh = bpy.data.meshes.new(self.name + " geometry")
        mesh.from_pydata([Vector(v) - self.pivot for v in self.points], [], self.faces)
        for m in materials:
            mesh.materials.append(m)
        for face, (slot, _) in zip(mesh.polygons, self.coats):
            face.material_index = slot
            face.use_smooth = False
        mesh.update()
        mesh.calc_loop_triangles()
        if len(mesh.loop_triangles) != self.triangles():
            raise RuntimeError("Unexpected triangulation in " + self.name)
        self.obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(self.obj)
        self.obj.parent = parent
        self.obj.location = self.pivot - parent_pivot


def frame_x(angle):
    return X, Y * cos(angle) + Z * sin(angle), Z * cos(angle) - Y * sin(angle)


def cross_frame(axis):
    n = Vector(axis).normalized()
    seed = X if abs(n.x) < 0.9 else Y
    u = (seed - n * n.dot(seed)).normalized()
    return u, n.cross(u), n


def outline(left, right, front, back, nose=0.0, tail=None):
    """Counterclockwise footprint with independent front and rear corner cuts."""
    if not nose:
        return [(left, front), (right, front), (right, back), (left, back)]
    tail = nose if tail is None else tail
    return [(left + nose, front), (right - nose, front),
            (right, front + nose), (right, back - tail),
            (right - tail, back), (left + tail, back),
            (left, back - tail), (left, front + nose)]


def loft(p, rows, coat, bands=None, start=None, end=None):
    rings = [p.ring(row) for row in rows]
    n = len(rings[0])
    if any(len(r) != n for r in rings) or (bands is not None and len(bands) != len(rings) - 1):
        raise ValueError("Mismatched sections in " + p.name)
    p.face(rings[0][::-1], coat if start is None else start)
    for k, (lo, hi) in enumerate(zip(rings, rings[1:])):
        material = coat if bands is None else bands[k]
        for i in range(n):
            j = (i + 1) % n
            p.face((lo[i], lo[j], hi[j], hi[i]), material)
    p.face(rings[-1], coat if end is None else end)


def section(centre, u, v, shape):
    return [centre + u * x + v * y for x, y in shape]


def box(p, loc, size, coat=PAINT, cut=0.0, frame=XYZ, bevel=0.0):
    u, v, w = frame
    centre = Vector(loc)
    a, b, h = (s * 0.5 for s in size)
    footprint = outline(-a, a, -b, b, cut)
    rows = [section(centre - w * h, u, v, footprint),
            section(centre + w * (h - bevel), u, v, footprint)]
    if bevel:
        inset = outline(-a + bevel, a - bevel, -b + bevel, b - bevel, cut * 0.79)
        rows.append(section(centre + w * h, u, v, inset))
    loft(p, rows, coat)


def body(p, levels, coat, bands):
    rows = []
    for z, half, fore, aft, nose, tail in levels:
        rows.append([(x, y, z) for x, y in outline(-half, half, fore, aft, nose, tail)])
    loft(p, rows, coat, bands)


def circle(centre, u, v, radius, n, phase=0.0):
    return [centre + (u * cos(phase + 2*pi*i/n) + v * sin(phase + 2*pi*i/n)) * radius
            for i in range(n)]


def turned(p, centre, axis, profile, n, coat, bands=None, start=None, end=None, phase=0.0):
    u, v, w = cross_frame(axis)
    rows = [circle(Vector(centre) + w * t, u, v, radius, n, phase) for t, radius in profile]
    loft(p, rows, coat, bands, start, end)


def drum(p, centre, axis, length, radius, coat, n=12, end=None):
    turned(p, centre, axis, [(-length/2, radius), (length/2, radius)], n, coat, end=end)


def beam(p, a, b, width, depth, coat):
    a, b = Vector(a), Vector(b)
    box(p, (a+b)*0.5, (width, depth, (b-a).length), coat, frame=cross_frame(b-a))


def head(p, where, normal, radius=0.009, coat=METAL):
    # Low polygonal fasteners, sunk slightly into the supporting plate.
    drum(p, Vector(where) + normal * 0.001, normal, 0.005, radius, coat, 6)


def track_run(p, side):
    mid = 0.431 * side
    # The path starts at the front contact patch and proceeds toward the rear.
    # A continuous inner belt remains visible in the gaps between shoes.
    lower_front, lower_back = (-0.621, 0.016), (0.621, 0.016)
    back_arc = [(0.785 + 0.132*cos(radians(a)), 0.194 + 0.132*sin(radians(a)))
                for a in (-75, -47.5, -20, 7.5, 35, 62.5, 90)]
    front_arc = [(-y, z) for y, z in reversed(back_arc)]
    path = [lower_front, lower_back] + back_arc + front_arc
    segments = [18, 3] + [1]*6 + [23] + [1]*6 + [3]
    if len(path) != len(segments):
        raise ValueError("Track path is incomplete")
    inner = [(-0.619, 0.030), (0.619, 0.030)]
    for y, z in back_arc + front_arc:
        cy = math.copysign(0.785, y)
        inner.append((cy + (y-cy)*0.89, 0.194 + (z-0.194)*0.89))
    belts = [p.ring([(mid+dx, y, z) for y, z in route])
             for dx, route in ((-0.092, path), (0.092, path),
                               (0.092, inner), (-0.092, inner))]
    for a, b in zip(belts, belts[1:] + belts[:1]):
        for i in range(len(path)):
            j = (i+1) % len(path)
            p.face((a[i], a[j], b[j], b[i]), DARK)

    number = 0
    for (ya, za), (yb, zb), count in zip(path, path[1:] + path[:1], segments):
        step = Vector((0, yb-ya, zb-za)) / count
        tangent = step.normalized()
        outer = tangent.cross(X)
        frame = (X, tangent, -outer)
        for j in range(count):
            c = Vector((mid, ya, za)) + step * (j+0.5)
            tone = (0.83, 0.91, 0.86, 0.81, 0.88)[number % 5]
            box(p, c, (0.204, step.length*0.925, 0.024), (METAL, tone), frame=frame)
            box(p, c + outer*0.013, (0.184, 0.016, 0.006), (METAL, 1.10), frame=frame)
            number += 1

    # Six dished road wheels, a smaller rim at the nose and a toothed rear hub.
    axis = X * side
    for j in range(6):
        c = (0, (j-2.5)*0.230, 0.135)
        turned(p, c, axis, [(0.351, 0.106), (0.498, 0.106), (0.510, 0.098),
                            (0.511, 0.079), (0.502, 0.071), (0.502, 0.045),
                            (0.518, 0.039), (0.524, 0.028)], 14, PAINT,
               [DARK, DARK, (PAINT, 0.91), METAL, (PAINT, 0.76), PAINT, PAINT],
               start=DARK, end=METAL, phase=pi/14)
    turned(p, (0, -0.785, 0.194), axis,
           [(0.361, 0.113), (0.501, 0.113), (0.512, 0.096),
            (0.501, 0.081), (0.501, 0.046), (0.520, 0.035)],
           14, PAINT, [METAL, PAINT, METAL, DARK, PAINT])
    centre = Vector((0, 0.785, 0.194))
    teeth = []
    for i in range(40):
        r = 0.123 if i % 4 in (1, 2) else 0.104
        teeth.append((r*cos(2*pi*i/40), r*sin(2*pi*i/40)))
    loft(p, [section(centre + axis*t, Y, Z*side, teeth) for t in (0.364, 0.509)], METAL)
    turned(p, centre, axis, [(0.507, 0.091), (0.514, 0.087), (0.514, 0.046),
                             (0.526, 0.036)], 12, PAINT, [METAL, PAINT, METAL])
    for j in range(6):
        a = pi*j/3
        hole = centre + axis*0.5146 + (Y*cos(a) + Z*sin(a))*0.065
        p.face(p.ring(circle(hole, Y, Z*side, 0.013, 6)), DARK)


def glacis(p):
    slope = frame_x(math.atan(0.5))
    _, up, normal = slope
    base = Vector((0, -0.764, 0.355))
    for row in range(2):
        for col in range(6):
            offset = (col - 2.5) * 0.140
            pad = base + up * ((row-0.5)*0.166) + X * offset
            tone = (0.97, 1.02, 0.92, 1.06, 0.95)[(col + 2*row) % 5]
            box(p, pad + normal*0.017, (0.134, 0.155, 0.042),
                (PAINT, tone), 0.010, slope, 0.006)
            bolt = pad + normal*0.038 + up*0.050 + X*(0.038 if col % 2 else -0.038)
            head(p, bolt, normal, 0.008, (METAL, 0.89))
            p.rust(bolt, -up - X*0.065, 0.047 + 0.021*((col+row) % 4), 0.009)
    # Recessed driver's visor and its shallow sun shield.
    box(p, (-0.087, -0.516, 0.446), (0.236, 0.134, 0.032), PAINT, 0.023, bevel=0.006)
    box(p, (-0.087, -0.557, 0.470), (0.154, 0.054, 0.042), DARK, 0.010)
    box(p, (-0.087, -0.584, 0.471), (0.128, 0.005, 0.022), GLASS)
    box(p, (-0.087, -0.558, 0.493), (0.172, 0.069, 0.009), PAINT, 0.008)


def skirts(p, s):
    outside = s * X
    box(p, (0.443*s, 0.012, 0.351), (0.214, 1.670, 0.043), PAINT, 0.037, bevel=0.007)
    # The cut lower corners leave a broken silhouette over the wheel rims.
    panel = [(-0.130, -0.045), (-0.114, -0.065), (0.106, -0.065),
             (0.130, -0.041), (0.130, 0.065), (-0.130, 0.065)]
    for j in range(6):
        y = (j-2.5)*0.267
        centre = Vector((0, y, 0.296))
        loft(p, [section(centre + X*x, Y, Z, panel)
                 for x in sorted((s*0.513, s*0.542))], (PAINT, 0.93 + 0.045*(j % 3)))
        box(p, (s*0.543, y, 0.347), (0.006, 0.135, 0.026), (PAINT, 0.86))
        for d in (-0.046, 0.046):
            point = Vector((s*0.546, y+d, 0.347))
            head(p, point, outside, 0.008)
            p.rust(point - outside*0.004, -Z + Y*0.052, 0.046 + (j % 3)*0.023, 0.009)
    # Mud flap, lamp in a steel surround, and front tow lug.
    box(p, (0.433*s, 0.858, 0.247), (0.177, 0.021, 0.178), DARK,
        frame=frame_x(radians(-12)))
    box(p, (0.476*s, -0.795, 0.381), (0.117, 0.089, 0.069), (PAINT, 0.85), 0.014)
    box(p, (0.476*s, -0.841, 0.381), (0.084, 0.009, 0.039), GLASS)
    box(p, (0.476*s, -0.817, 0.418), (0.123, 0.076, 0.009), PAINT)
    box(p, (0.253*s, -0.905, 0.234), (0.053, 0.081, 0.064), METAL, 0.009)
    drum(p, (0.253*s, -0.935, 0.235), X, 0.072, 0.014, DARK, 8)


def rear_deck(p, s):
    x = 0.234*s
    box(p, (x, 0.648, 0.439), (0.342, 0.322, 0.017), (PAINT, 0.89), 0.027)
    box(p, (x, 0.648, 0.449), (0.296, 0.256, 0.012), DARK, 0.009)
    for i in range(8):
        box(p, (x, 0.539 + i*0.031, 0.457), (0.274, 0.019, 0.013),
            (METAL, 0.93), frame=frame_x(radians(17)))
    box(p, (x, 0.648, 0.465), (0.013, 0.272, 0.012), PAINT)
    # The two banded drums establish the back of the overall envelope.
    drum_centre = Vector((0.227*s, 0.922, 0.382))
    profile = [(-0.198, 0.081), (-0.192, 0.093), (-0.181, 0.093),
               (-0.179, 0.089), (-0.118, 0.089), (-0.116, 0.098),
               (-0.094, 0.098), (-0.092, 0.089), (0.092, 0.089),
               (0.094, 0.098), (0.116, 0.098), (0.118, 0.089),
               (0.179, 0.089), (0.181, 0.093), (0.192, 0.093), (0.198, 0.081)]
    turned(p, drum_centre, X, profile, 12, (PAINT, 0.91),
           [METAL, PAINT, METAL, PAINT, METAL, METAL, METAL, (PAINT, 0.93),
            METAL, METAL, METAL, PAINT, METAL, PAINT, METAL])
    for d in (-0.105, 0.105):
        box(p, (0.227*s + d, 0.880, 0.292), (0.048, 0.162, 0.045), METAL)
    head(p, drum_centre + Z*0.089 + X*0.052, Z, 0.018)


def build_hull(p):
    body(p, [(0.101, 0.304, -0.696, 0.728, 0.058, 0.048),
             (0.195, 0.351, -0.861, 0.850, 0.060, 0.068),
             (0.305, 0.363, -0.886, 0.868, 0.052, 0.066)],
         (PAINT, 0.74), [DARK, (PAINT, 0.78)])
    body(p, [(0.211, 0.341, -0.894, 0.833, 0.072, 0.043),
             (0.275, 0.372, -0.924, 0.863, 0.068, 0.062),
             (0.347, 0.487, -0.780, 0.883, 0.060, 0.061),
             (0.435, 0.474, -0.604, 0.861, 0.056, 0.045)],
         PAINT, [(PAINT, 0.84), PAINT, PAINT])
    glacis(p)
    for s in (-1, 1):
        skirts(p, s)
        rear_deck(p, s)
    turned(p, ZERO, Z, [(0.430, 0.364), (0.443, 0.377), (0.451, 0.377),
                        (0.454, 0.353), (0.469, 0.353)], 24, DARK,
           [PAINT, METAL, METAL, DARK])


GUN_X = 0.256


def mantlets(p):
    for s in (-1, 1):
        pivot = TRUNNION + X*(s*GUN_X)
        for dx in (-0.091, 0.091):
            box(p, (s*GUN_X+dx, -0.356, 0.570), (0.296, 0.189, 0.034),
                PAINT, 0.046, (Y, Z, X), 0.005)
        turned(p, pivot, s*X, [(0.105, 0.065), (0.113, 0.065), (0.119, 0.054),
                                (0.123, 0.038)], 12, METAL, [DARK, PAINT, PAINT])
        head(p, pivot + X*(s*0.123), s*X, 0.018)

    # Smaller clipped rectangular radome between the two projecting cheeks.
    box(p, (0, -0.393, 0.619), (0.244, 0.157, 0.117), PAINT, 0.026, (X, Z, -Y), 0.007)
    box(p, (0, -0.454, 0.619), (0.215, 0.129, 0.019), DARK, 0.021, (X, Z, -Y))
    box(p, (0, -0.466, 0.619), (0.194, 0.110, 0.013), (METAL, 0.93),
        0.016, (X, Z, -Y), 0.004)
    box(p, (0, -0.437, 0.700), (0.234, 0.067, 0.010), PAINT)
    for s in (-1, 1):
        head(p, Vector((s*0.102, -0.452, 0.674)), -Y, 0.006)
        p.rust((s*0.104, -0.452, 0.674), -Z, 0.074, 0.010)


def roof(p):
    # Wide separated insets leave an olive border, centre seam and hinge line.
    box(p, (0, -0.167, 0.725), (0.611, 0.252, 0.014), TEAM, 0.064, bevel=0.004)
    for s in (-1, 1):
        box(p, (0.162*s, 0.126, 0.725), (0.277, 0.281, 0.014), TEAM, 0.028, bevel=0.004)
        for x, y in ((0.220, -0.274), (0.281, -0.124), (0.046, -0.063),
                     (0.274, 0.022), (0.054, 0.232)):
            head(p, Vector((x*s, y, 0.732)), Z, 0.007, (METAL, 0.79))
        # Low paired observation ports at the front edge.
        box(p, (0.150*s, -0.267, 0.746), (0.106, 0.056, 0.036), PAINT, 0.010)
        box(p, (0.150*s, -0.296, 0.746), (0.082, 0.005, 0.020), GLASS)

    hatch = Vector((-0.152, 0.127, 0.732))
    turned(p, hatch, Z, [(-0.003, 0.108), (0.008, 0.108), (0.010, 0.097),
                         (0.027, 0.097), (0.032, 0.088)], 16, PAINT,
           [DARK, METAL, PAINT, (PAINT, 0.90)])
    for s in (-1, 1):
        box(p, hatch + Vector((s*0.029, -0.043, 0.038)), (0.011, 0.014, 0.021), METAL)
        pin = hatch + Vector((s*0.037, 0.089, 0.021))
        drum(p, pin, X, 0.052, 0.013, METAL, 8)
        p.rust(pin + Z*0.010, -Y, 0.064, 0.013)
    box(p, hatch + Vector((0, -0.043, 0.049)), (0.069, 0.014, 0.009), METAL)
    box(p, (0.158, 0.151, 0.735), (0.150, 0.126, 0.012), DARK, 0.014)
    for j in range(5):
        box(p, (0.158, 0.107 + j*0.022, 0.744), (0.131, 0.012, 0.011), (PAINT, 0.84))

    # Whip base and a slightly swept silhouette clear of the dish.
    foot = Vector((0.284, 0.252, 0.724))
    turned(p, foot, Z, [(0.0, 0.033), (0.018, 0.033), (0.026, 0.016),
                        (0.054, 0.012)], 10, METAL, [PAINT, PAINT, DARK])
    turned(p, foot + Z*0.050, (0.07, 0.24, 1),
           [(0, 0.0055), (0.173, 0.0028)], 6, DARK)


def side_boxes(p, s):
    out = X*s
    # Broad overhanging stowage with an armoured lid, canvas webbing and clasps.
    box(p, (0.435*s, 0.035, 0.579), (0.140, 0.445, 0.192), PAINT, 0.018, bevel=0.007)
    box(p, (0.435*s, 0.035, 0.679), (0.156, 0.457, 0.035), PAINT, 0.022, bevel=0.007)
    box(p, (0.506*s, 0.035, 0.574), (0.401, 0.136, 0.009), TEAM,
        0.014, (Y, Z*s, out))
    box(p, (0.438*s, 0.035, 0.697), (0.083, 0.386, 0.008), TEAM, 0.010)
    for y in (-0.107, 0.177):
        box(p, (0.436*s, y, 0.702), (0.154, 0.019, 0.008), (CANVAS, 0.83))
        box(p, (0.514*s, y, 0.610), (0.009, 0.019, 0.187), (CANVAS, 0.79))
        box(p, (0.520*s, y, 0.641), (0.007, 0.036, 0.039), METAL)
        head(p, Vector((0.523*s, y, 0.642)), out, 0.007)
        p.rust((s*0.518, y, 0.636), -Z, 0.088, 0.010)

    # Short capped tubes in a fan on the rear corner.
    box(p, (0.369*s, 0.303, 0.570), (0.108, 0.115, 0.084), (PAINT, 0.88), 0.012)
    for j in range(3):
        c = Vector(((0.355 + 0.040*j)*s, 0.311, 0.598))
        direction = Vector(((0.24 + j*0.20)*s, 0.31, 0.90)).normalized()
        turned(p, c, direction, [(0, 0.018), (0.082, 0.018), (0.085, 0.022),
                                 (0.099, 0.022)], 8, METAL, [PAINT, METAL, METAL], end=DARK)


def search_dish(p):
    tilt = radians(38)
    axis = Vector((0, -cos(tilt), sin(tilt)))
    across, up, _ = cross_frame(axis)
    rim = Vector((0, 0.491, 0.811))
    joint = Vector((0, 0.568, 0.615))
    base = Vector((0, 0.375, 0.563))
    backing = rim - axis*0.065
    for s in (-1, 1):
        d = X*(0.050*s)
        beam(p, base+d, joint+d, 0.031, 0.041, PAINT)
        beam(p, joint+d, backing+d, 0.030, 0.034, (PAINT, 0.89))
        head(p, joint + X*(0.075*s), s*X, 0.014, DARK)
    drum(p, joint, X, 0.150, 0.031, METAL, 12)
    drum(p, backing, X, 0.134, 0.034, (PAINT, 0.85), 12)

    # A shallow, continuous concave bowl with a rolled lip and a matte face.
    profile = [(-0.068, 0.035), (-0.060, 0.062), (-0.037, 0.128),
               (-0.012, 0.174), (0.002, 0.176), (0.006, 0.171),
               (0.003, 0.161), (-0.018, 0.114), (-0.031, 0.059), (-0.036, 0.025)]
    turned(p, rim, axis, profile, 24, DARK,
           [(METAL, 0.74), (METAL, 0.73), (METAL, 0.83), DARK, (METAL, 1.13),
            METAL, (METAL, 0.92), (METAL, 0.88), (METAL, 0.81)])
    for j in range(3):
        a = pi/2 + 2*pi*j/3
        radial = across*cos(a) + up*sin(a)
        beam(p, rim + radial*0.164, rim + axis*0.067, 0.007, 0.008, DARK)
    turned(p, rim, axis, [(0.048, 0.016), (0.068, 0.025), (0.085, 0.025),
                          (0.089, 0.018)], 10, METAL, [DARK, METAL, DARK])


def build_turret(p):
    body(p, [(0.460, 0.332, -0.333, 0.333, 0.084, 0.063),
             (0.514, 0.394, -0.389, 0.408, 0.102, 0.078),
             (0.615, 0.394, -0.382, 0.403, 0.105, 0.080),
             (0.704, 0.354, -0.338, 0.347, 0.094, 0.073),
             (0.722, 0.332, -0.311, 0.328, 0.088, 0.068)],
         PAINT, [(PAINT, 0.74), PAINT, (PAINT, 0.94), PAINT])
    mantlets(p)
    roof(p)
    for s in (-1, 1):
        side_boxes(p, s)
    search_dish(p)


def build_guns(p):
    direction = Vector((0, -cos(RAISE), sin(RAISE)))
    across, top, _ = cross_frame(direction)
    # The forward extremum is on the bottom edge of the circular end lip.
    length = (TRUNNION.y - FRONT - 0.041*sin(RAISE)) / cos(RAISE)
    for s in (-1, 1):
        pivot = TRUNNION + X*(s*GUN_X)
        rows = []
        for t, a, b, corner in [(-0.068, 0.070, 0.065, 0.022),
                                (0.025, 0.072, 0.075, 0.022),
                                (0.165, 0.070, 0.070, 0.020),
                                (0.194, 0.059, 0.059, 0.017),
                                (0.220, 0.059, 0.059, 0.017),
                                (0.234, 0.050, 0.050, 0.015)]:
            rows.append(section(pivot + direction*t, across, top,
                                outline(-a, a, -b, b, corner)))
        loft(p, rows, PAINT, [DARK, PAINT, PAINT, (PAINT, 0.82), METAL], end=DARK)
        for i in range(4):
            loc = pivot + direction*(0.054 + i*0.027) + top*(0.0735 - i*0.001)
            box(p, loc, (0.078, 0.010, 0.006), DARK, frame=(across, -direction, top))
        box(p, pivot + direction*0.100 + across*(0.070*s), (0.008, 0.112, 0.055),
            METAL, frame=(across, -direction, top))

        # Alternating sleeve diameters give the long parallel silhouettes a
        # readable rhythm at game scale, even without the optional atlas.
        turned(p, pivot, direction,
               [(0.229, 0.043), (0.278, 0.043), (0.285, 0.036),
                (0.457, 0.036), (0.462, 0.040), (0.493, 0.040),
                (0.507, 0.029), (0.708, 0.028), (0.712, 0.033),
                (0.734, 0.033), (0.738, 0.027), (length-0.183, 0.026),
                (length-0.173, 0.034), (length-0.147, 0.034)],
               12, METAL, [METAL, DARK, (PAINT, 0.79), METAL, DARK, METAL,
                           (METAL, 0.87), DARK, METAL, DARK, (METAL, 0.82), DARK, METAL])

        # Three recessed bands crossed by four narrow ribs form the slots.
        tip = pivot + direction*length
        profile = [(-0.158, 0.038), (-0.151, 0.044)]
        bands = [METAL]
        for gap in (-0.132, -0.089, -0.046):
            profile.extend([(gap, 0.044), (gap+0.002, 0.034),
                            (gap+0.024, 0.034), (gap+0.026, 0.044)])
            bands.extend([METAL, DARK, (DARK, 0.65), DARK])
        profile.extend([(-0.007, 0.044), (0, 0.041), (0, 0.022), (-0.014, 0.020)])
        bands.extend([METAL, (METAL, 1.14), METAL, DARK])
        turned(p, tip, direction, profile, 12, METAL, bands, end=(DARK, 0.45))
        for j in range(4):
            a = pi/4 + j*pi/2
            radial = across*cos(a) + top*sin(a)
            centre = tip - direction*0.080 + radial*0.038
            box(p, centre, (0.012, 0.016, 0.139), METAL,
                frame=(radial, direction.cross(radial), direction))


# The colour bake uses Blender's UV layout and a small CPU rasterizer. It
# requires neither a Cycles device nor temporary texture files. Shade each
# polygon in model space so the dust line crosses the four pivot frames.

def unwrap(parts):
    bpy.ops.object.select_all(action='DESELECT')
    for part in parts:
        part.obj.data.uv_layers.new(name="Atlas")
        part.obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0].obj
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='SELECT')
        result = bpy.ops.uv.smart_project(angle_limit=radians(64),
                                          margin_method='ADD', island_margin=0.006,
                                          correct_aspect=True)
        if 'FINISHED' not in result:
            raise RuntimeError("Smart UV Project was cancelled")
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')


def stain_bounds(part):
    marks = []
    for a, d, width in part.stains:
        b = a+d
        lo = tuple(min(a[i], b[i]) - width for i in range(3))
        hi = tuple(max(a[i], b[i]) + width for i in range(3))
        mark = (*a, *d, 1.0/d.length_squared, 1.0/(width*width))
        marks.append((lo, hi, mark))
    return marks


def nearby(points, marks):
    if not marks:
        return []
    x, y, z = zip(*points)
    xmin, ymin, zmin = min(x), min(y), min(z)
    xmax, ymax, zmax = max(x), max(y), max(z)
    return [mark for lo, hi, mark in marks
            if lo[0] <= xmax and hi[0] >= xmin and lo[1] <= ymax and hi[1] >= ymin
            and lo[2] <= zmax and hi[2] >= zmin]


def oxide(x, y, z, marks):
    result = 0.0
    for ax, ay, az, dx, dy, dz, inv_len2, inv_width2 in marks:
        u, v, w = x-ax, y-ay, z-az
        t = min(1.0, max(0.0, (u*dx + v*dy + w*dz)*inv_len2))
        d2 = (u-t*dx)**2 + (v-t*dy)**2 + (w-t*dz)**2
        strength = 1.0 - d2*inv_width2*(1.0 + t*2.5)
        if strength > 0:
            result = max(result, strength*(0.86 - 0.64*t))
    return result


def edge_lines(corners):
    # Use the face outline. Triangulation diagonals must leave no wear lines.
    lines = []
    for (u, v), (a, b) in zip(corners, corners[1:] + corners[:1]):
        length = math.hypot(a-u, b-v)
        if length > 1.0e-6:
            nx, ny = (b-v)/length, (u-a)/length
            lines.append((nx, ny, -nx*u-ny*v))
    return lines


def raster_part(part, pixels, filled):
    size = ATLAS_SIZE
    mesh = part.obj.data
    mesh.calc_loop_triangles()
    layer = mesh.uv_layers.active
    if hasattr(layer, "uv"):
        coords = [item.vector[:] for item in layer.uv]
    else:
        coords = [item.uv[:] for item in layer.data]
    uv = [(u*size-0.5, v*size-0.5) for u, v in coords]
    points = [tuple(v.co + part.pivot) for v in mesh.vertices]
    marks = stain_bounds(part)
    surfaces = {}
    for f in mesh.polygons:
        slot = f.material_index
        if slot == TEAM:
            continue
        tone = part.coats[f.index][1]
        rgb = FINISHES[slot][1]
        bleach = max(f.normal.z, 0.0) if slot == PAINT else 0.0
        base = tuple(c*tone + b*bleach for c, b in zip(rgb, (7, 7, 11)))
        lines = edge_lines([uv[i] for i in f.loop_indices])
        stains = nearby([points[i] for i in f.vertices], marks)
        surfaces[f.index] = (base, lines, stains, slot)

    for tri in mesh.loop_triangles:
        surf = surfaces.get(tri.polygon_index)
        if surf is None:
            continue
        (r0, g0, b0), lines, stains, slot = surf
        (a, b), (c, d), (e, f) = [uv[i] for i in tri.loops]
        det = (c-a)*(f-b) - (d-b)*(e-a)
        if abs(det) < 1.0e-8:
            continue
        du1, dv1 = (f-b)/det, (a-e)/det
        du2, dv2 = (b-d)/det, (c-a)/det
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = [points[i] for i in tri.vertices]
        umin = max(0, math.ceil(min(a, c, e)))
        umax = min(size-1, math.floor(max(a, c, e)))
        vmin = max(0, math.ceil(min(b, d, f)))
        vmax = min(size-1, math.floor(max(b, d, f)))
        for v in range(vmin, vmax+1):
            for u in range(umin, umax+1):
                m = (u-a)*du1 + (v-b)*dv1
                n = (u-a)*du2 + (v-b)*dv2
                l = 1-m-n
                if min(l, m, n) < -1.0e-6:
                    continue
                x = l*x0 + m*x1 + n*x2
                y = l*y0 + m*y1 + n*y2
                z = l*z0 + m*z1 + n*z2
                dist = 2.0
                for nx, ny, k in lines:
                    dist = min(dist, abs(nx*u + ny*v + k))
                mottling = sin(19*x + 7*z)*sin(14*y - 11*z) + 0.5*sin(53*x - 37*y)
                grain = (((u*1973 ^ v*9277 ^ (u*v*13)) & 255)/255.0 - 0.5)
                gain = (1.0 + 0.029*mottling + 0.049*grain) * (1 - 0.21*(1-dist/2)**2)
                rust = oxide(x, y, z, stains) if stains else 0.0
                dust = 0.025 + max(0.0, 0.47-z)*(1.05 + 0.10*mottling)
                if slot == GLASS:
                    dust *= 0.3
                # Byte-backed sRGB image. Even the brightest worn edges stay muted.
                pigment = gain*(1-rust)*(1-dust)
                oxide_gain = rust*(1-dust)*(1.0+grain*0.18)
                index = v*size+u
                offset = index*4
                pixels[offset] = (pigment*r0 + oxide_gain*147 + dust*142)/255
                pixels[offset+1] = (pigment*g0 + oxide_gain*71 + dust*122)/255
                pixels[offset+2] = (pigment*b0 + oxide_gain*37 + dust*88)/255
                filled[index] = 1


def bleed(pixels, mask):
    """Extrude the colours into empty texels before mipmapping and JPEG encoding."""
    size = ATLAS_SIZE
    count = size*size
    for _ in range(4):
        previous = mask[:]
        for i in range(count):
            if previous[i]:
                continue
            if i >= size and previous[i-size]:
                j = i-size
            elif i < count-size and previous[i+size]:
                j = i+size
            elif i % size and previous[i-1]:
                j = i-1
            elif (i+1) % size and previous[i+1]:
                j = i+1
            else:
                continue
            pixels[4*i:4*i+3] = pixels[4*j:4*j+3]
            mask[i] = 1


def bake(parts, materials):
    unwrap(parts)
    count = ATLAS_SIZE**2
    pixels = array('f', [0.27, 0.29, 0.23, 1.0])*count
    filled = bytearray(count)
    for part in parts:
        raster_part(part, pixels, filled)
    if sum(filled) < count*0.09:
        raise RuntimeError("Insufficient UV coverage")
    bleed(pixels, filled)
    image = bpy.data.images.new("Olive and dust", width=ATLAS_SIZE, height=ATLAS_SIZE,
                                alpha=False, float_buffer=False)
    image.colorspace_settings.name = 'sRGB'
    image.pixels.foreach_set(pixels)
    image.update()
    image.pack()
    for slot, m in enumerate(materials):
        if slot == TEAM:
            continue
        tree = m.node_tree
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = image
        tex.location = (-480, 280)
        tree.links.new(tex.outputs["Color"], principled(m).inputs["Base Color"])
    print("Baked one shared 1024 x 1024 colour atlas")


def flat_colours(parts, materials):
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for part in parts:
        layers = part.obj.data.uv_layers
        while len(layers):
            layers.remove(layers[0])
    for i, mat in enumerate(materials):
        nodes = mat.node_tree.nodes
        for node in list(nodes):
            if node.type == 'TEX_IMAGE':
                nodes.remove(node)
        principled(mat).inputs["Base Color"].default_value = linear(FINISHES[i][1])


def export_model():
    result = bpy.ops.export_scene.gltf(
        filepath=MODEL, export_format='GLB', export_yup=True,
        export_apply=True, export_materials='EXPORT',
        export_image_format='JPEG', export_keep_originals=False,
        export_cameras=False, export_lights=False, export_animations=False,
    )
    if 'FINISHED' not in result:
        raise RuntimeError("Binary glTF export was cancelled")


def require(ok, message):
    if not ok:
        raise RuntimeError("GLB check failed: " + message)


def read_glb():
    with open(MODEL, 'rb') as stream:
        magic, version, length = struct.unpack('<4sII', stream.read(12))
        require(magic == b'glTF' and version == 2, "expected a glTF 2 binary")
        require(length == os.fstat(stream.fileno()).st_size, "wrong container length")
        require(length < 3_000_000, "file must be under 3 MB")
        size, kind = struct.unpack('<I4s', stream.read(8))
        require(kind == b'JSON' and size <= length-20, "invalid first chunk")
        doc = json.loads(stream.read(size).decode('utf-8'))
        binary_size, kind = struct.unpack('<I4s', stream.read(8))
        require(kind == b'BIN\x00' and stream.tell()+binary_size == length, "invalid BIN chunk")
        buffers = doc.get("buffers", [])
        require(len(buffers) == 1 and "uri" not in buffers[0], "external or missing buffer")
        require(0 <= binary_size-buffers[0]["byteLength"] <= 3, "wrong buffer length")
        return doc


def check_atlas(doc):
    images = doc.get("images", [])
    require(len(images) == 1, "expected one baked image")
    image = images[0]
    require("bufferView" in image and "uri" not in image and image.get("mimeType") == "image/jpeg",
            "atlas must be embedded JPEG")
    for mat in doc["materials"]:
        textured = "baseColorTexture" in mat.get("pbrMetallicRoughness", {})
        require(textured == (mat["name"] != "TeamColor"), "unexpected texture on " + mat["name"])
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            if doc["materials"][prim["material"]]["name"] != "TeamColor":
                attrs = prim["attributes"]
                require("TEXCOORD_0" in attrs and "TEXCOORD_1" not in attrs,
                        "expected one UV set")


def node_matrix(node):
    if "matrix" in node:
        data = node["matrix"]
        return Matrix([tuple(data[4*c+r] for c in range(4)) for r in range(4)])
    t = Matrix.Translation(Vector(node.get("translation", (0, 0, 0))))
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    r = Quaternion((w, x, y, z)).to_matrix().to_4x4()
    scale = Matrix.Diagonal((*node.get("scale", (1, 1, 1)), 1.0))
    return t @ r @ scale


def bounds(points):
    columns = list(zip(*points))
    return tuple(min(axis) for axis in columns), tuple(max(axis) for axis in columns)


def close_to(actual, expected, label):
    require(len(actual) == len(expected) and all(abs(a-b) <= 0.01 for a, b in zip(actual, expected)),
            "%s is %s, expected %s within 0.01 tiles" % (label, tuple(actual), tuple(expected)))


def validate(doc, parts):
    """Read only the exported glTF graph and accessor metadata for these checks."""
    nodes = doc["nodes"]
    names = {n["name"]: i for i, n in enumerate(nodes)}
    children = {ROOT: {"Hull", "Tracks", "Turret"}, "Turret": {"Guns"},
                "Tracks": set(), "Hull": set(), "Guns": set()}
    require(len(nodes) == 5 and set(names) == set(children), "unexpected nodes " + str(names))
    require(doc["scenes"][doc.get("scene", 0)]["nodes"] == [names[ROOT]], "wrong root")
    require("mesh" not in nodes[names[ROOT]] and len(doc["meshes"]) == 4, "wrong mesh count")
    for name, expected in children.items():
        actual = {nodes[i]["name"] for i in nodes[names[name]].get("children", [])}
        require(actual == expected, "wrong children of " + name)
    require(not doc.get("animations") and not doc.get("cameras") and
            "KHR_lights_punctual" not in doc.get("extensions", {}), "unexpected scene data")

    mats = [mat["name"] for mat in doc["materials"]]
    require(len(mats) == 6 and set(mats) == {f[0] for f in FINISHES},
            "unexpected materials " + str(mats))
    tint = doc["materials"][mats.index("TeamColor")].get("pbrMetallicRoughness", {})
    rgb = tint.get("baseColorFactor", [1, 1, 1, 1])[:3]
    require(max(rgb)-min(rgb) < 0.001 and 0.17 < rgb[0] < 0.54 and
            "baseColorTexture" not in tint, "TeamColor must be a plain mid-grey")

    world = {}
    def walk(index, parent):
        node = nodes[index]
        matrix = parent @ node_matrix(node)
        world[node["name"]] = matrix
        for i in node.get("children", []):
            walk(i, matrix)
    walk(names[ROOT], Matrix.Identity(4))
    close_to(world[ROOT].translation, (0, 0, 0), "ground pivot")
    for part in parts:
        x, y, z = part.pivot
        close_to(world[part.name].translation, (x, z, -y), part.name + " pivot")

    used = set()
    corners = []
    triangles = 0
    accessors = doc["accessors"]
    for part in parts:
        name = part.name
        mesh = doc["meshes"][nodes[names[name]]["mesh"]]
        local_count = 0
        extents = []
        for primitive in mesh["primitives"]:
            require(primitive.get("mode", 4) == 4, "non-triangle geometry")
            material = mats[primitive["material"]]
            used.add(material)
            require(material != "TeamColor" or name == "Turret", "unexpected tint panel")
            attributes = primitive["attributes"]
            position = accessors[attributes["POSITION"]]
            count = accessors[primitive.get("indices", attributes["POSITION"])]["count"]
            require(count % 3 == 0 and count > 0, "invalid triangle count")
            local_count += count//3
            # All nodes have translation-only pivots. Transform the eight
            # corners of each primitive's accessor bounds into glTF world space.
            for x in (position["min"][0], position["max"][0]):
                for y in (position["min"][1], position["max"][1]):
                    for z in (position["min"][2], position["max"][2]):
                        extents.append(world[name] @ Vector((x, y, z)))
        require(local_count == part.triangles(), "triangles changed on " + name)
        triangles += local_count
        lo, hi = bounds(extents)
        if name == "Tracks":
            close_to(((hi[0]+lo[0])/2, lo[1], (hi[2]+lo[2])/2), (0, 0, 0), "track contact")
        if name == "Guns":
            close_to((hi[2],), (-FRONT,), "positive Z at the muzzle ends")
        corners.extend(extents)
        print("%-8s %5d triangles" % (name, local_count))
    require(used == set(mats), "unused material")
    require(8000 <= triangles <= 18000, "out of triangle budget")
    lo, hi = bounds(corners)
    dims = tuple(b-a for a, b in zip(lo, hi))
    close_to(lo, (-0.55, 0, -REAR), "lower bounds")
    close_to(hi, (0.55, 0.95, -FRONT), "upper bounds")
    close_to(dims, (1.10, 0.95, 2.50), "width, height and length")
    require(hi[1] <= 1.05, "height exceeds hard limit")
    print("Verified %s, %d bytes, %d triangles, bounds %s to %s" %
          (MODEL, os.path.getsize(MODEL), triangles, lo, hi))


def write_asset(parts, materials):
    try:
        bake(parts, materials)
        export_model()
        doc = read_glb()
        check_atlas(doc)
    except Exception as exc:
        print("Atlas unavailable. Retrying with flat colours:", repr(exc))
        flat_colours(parts, materials)
        export_model()
        doc = read_glb()
        require(not doc.get("images"), "unexpected image on the flat-colour fallback")
    # Geometry, materials and hierarchy failures are always fatal.
    validate(doc, parts)


# Everything below this point is for the two photographs. The rig is created
# only after the binary has been checked, then removed once the PNG is saved.

def sand(scene):
    mesh = bpy.data.meshes.new("Preview floor")
    mesh.from_pydata([(-45, -45, -0.001), (45, -45, -0.001),
                      (45, 45, -0.001), (-45, 45, -0.001)], [], [(0, 1, 2, 3)])
    mesh.update()
    ground = bpy.data.objects.new("Preview floor", mesh)
    scene.collection.objects.link(ground)
    mat = bpy.data.materials.new("Preview sand")
    mesh.materials.append(mat)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    surface = principled(mat)
    surface.inputs["Roughness"].default_value = 0.96
    pos = nodes.new('ShaderNodeTexCoord').outputs["Object"]
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs["Scale"].default_value = 3.8
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.72
    link(pos, noise.inputs["Vector"])
    dunes = nodes.new('ShaderNodeValToRGB')
    dunes.color_ramp.elements[0].position = 0.24
    dunes.color_ramp.elements[0].color = linear((165, 135, 94))
    dunes.color_ramp.elements[1].position = 0.75
    dunes.color_ramp.elements[1].color = linear((218, 191, 146))
    link(noise.outputs["Fac"], dunes.inputs["Fac"])
    fine = nodes.new('ShaderNodeTexNoise')
    fine.inputs["Scale"].default_value = 106
    fine.inputs["Detail"].default_value = 2
    link(pos, fine.inputs["Vector"])
    bump = nodes.new('ShaderNodeBump')
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.002
    link(fine.outputs["Fac"], bump.inputs["Height"])
    link(bump.outputs["Normal"], surface.inputs["Normal"])

    # A soft contact shadow across the small clearance below the hull.
    def vec(operation, a, value=None):
        node = nodes.new('ShaderNodeVectorMath')
        node.operation = operation
        link(a, node.inputs[0])
        if value is not None:
            node.inputs[1].default_value = value
        return node.outputs["Value" if operation == 'LENGTH' else "Vector"]

    q = vec('SUBTRACT', vec('ABSOLUTE', pos), (0.405, 0.699, 0.0))
    distance = vec('LENGTH', vec('MAXIMUM', q, (0.0, 0.0, 0.0)))
    shadow = nodes.new('ShaderNodeValToRGB')
    shadow.color_ramp.interpolation = 'EASE'
    shadow.color_ramp.elements[0].color = (0.18, 0.15, 0.13, 1)
    shadow.color_ramp.elements[1].position = 0.220
    link(distance, shadow.inputs["Fac"])
    multiply = nodes.new('ShaderNodeVectorMath')
    multiply.operation = 'MULTIPLY'
    link(dunes.outputs["Color"], multiply.inputs[0])
    link(shadow.outputs["Color"], multiply.inputs[1])
    link(multiply.outputs["Vector"], surface.inputs["Base Color"])
    return ground, mat


def light(scene, label, kind, loc, color, power, softness):
    data = bpy.data.lights.new(label, kind)
    data.energy = power
    data.color = color
    if kind == 'SUN':
        data.angle = softness
    else:
        data.shape = 'DISK'
        data.size = softness
    obj = bpy.data.objects.new(label, data)
    scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = Vector(loc).to_track_quat('Z', 'Y').to_euler()
    return obj


def photograph(scene, camera, points, width, azimuth, elevation):
    height = 512
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    a, b = radians(azimuth), radians(elevation)
    eye = Vector((sin(a)*cos(b), -cos(a)*cos(b), sin(b)))
    right = Vector((cos(a), sin(a), 0))
    up = eye.cross(right)
    # Fit the projected mesh, including both overhanging ends, with a margin.
    px = [right.dot(pt) for pt in points]
    py = [up.dot(pt) for pt in points]
    target = (right*(min(px)+max(px)) + up*(min(py)+max(py)))*0.5
    # At the low side angle, even the bottom ray must start above ground.
    camera.location = target + eye*20.0
    camera.rotation_euler = Matrix((right, up, eye)).transposed().to_euler()
    camera.data.ortho_scale = 1.115*max(max(px)-min(px), (max(py)-min(py))*width/height)
    bpy.context.view_layer.update()
    result = bpy.ops.render.render(write_still=True)
    if 'FINISHED' not in result:
        raise RuntimeError("Eevee render cancelled")
    # Use only the requested destination for the intermediate stills. A loaded
    # PNG exposes the display-referred pixels even in background mode.
    still = bpy.data.images.load(PREVIEW, check_existing=False)
    try:
        if tuple(still.size) != (width, height):
            raise RuntimeError("Unexpected render size")
        pixels = array('f', [0.0])*(4*width*height)
        still.pixels.foreach_get(pixels)
        return pixels
    finally:
        bpy.data.images.remove(still)


def preview(scene, parts):
    for engine in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            scene.render.engine = engine
            break
        except (TypeError, ValueError):
            continue
    else:
        raise RuntimeError("Eevee is unavailable")
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.filepath = PREVIEW
    scene.render.use_file_extension = True
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except (TypeError, ValueError):
        pass
    old_world = scene.world
    world = bpy.data.worlds.new("Preview sky")
    world.use_nodes = True
    scene.world = world
    sky = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    sky.inputs["Color"].default_value = (0.77, 0.85, 1.0, 1.0)
    sky.inputs["Strength"].default_value = 0.56
    ground, sand_mat = sand(scene)
    sun = light(scene, "Noon sun", 'SUN', (0.24, -0.72, 1.35),
                (1.0, 0.86, 0.67), 3.9, radians(5))
    fill = light(scene, "Sky fill", 'AREA', (2.9, 1.8, 3.4),
                 (0.74, 0.85, 1.0), 108, 4.5)
    camera = bpy.data.objects.new("Preview camera", bpy.data.cameras.new("Preview optics"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = 'ORTHO'
    camera.data.sensor_fit = 'HORIZONTAL'
    camera.data.clip_start = 0.01
    camera.data.clip_end = 100
    points = [Vector(pt) for part in parts for pt in part.points]
    left_width, right_width = 498, 526
    left = photograph(scene, camera, points, left_width, 38, 50)
    # Look across the axle line. A small downward angle keeps sand below the tracks.
    right = photograph(scene, camera, points, right_width, 90, 4)
    joined = array('f')
    for row in range(512):
        i, j = row*left_width*4, row*right_width*4
        joined.extend(left[i:i+left_width*4])
        joined.extend(right[j:j+right_width*4])
    final = bpy.data.images.new("Two views", width=1024, height=512,
                                alpha=False, float_buffer=False)
    final.colorspace_settings.name = 'sRGB'
    final.pixels.foreach_set(joined)
    final.update()
    final.filepath_raw = PREVIEW
    final.file_format = 'PNG'
    final.save()
    with open(PREVIEW, 'rb') as stream:
        header = stream.read(24)
    if header[:8] != b'\x89PNG\r\n\x1a\n' or struct.unpack('>II', header[16:24]) != (1024, 512):
        raise RuntimeError("Invalid preview PNG")
    bpy.data.images.remove(final)
    scene.camera = None
    scene.world = old_world
    bpy.data.worlds.remove(world)
    for obj, group in ((ground, bpy.data.meshes), (camera, bpy.data.cameras),
                       (sun, bpy.data.lights), (fill, bpy.data.lights)):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        group.remove(data)
    bpy.data.materials.remove(sand_mat)
    print("Wrote", PREVIEW)


def main():
    scene = bpy.context.scene
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    scene.unit_settings.system = 'NONE'
    scene.unit_settings.scale_length = 1.0
    materials = make_materials()
    root = bpy.data.objects.new(ROOT, None)
    scene.collection.objects.link(root)
    root.empty_display_size = 0.10
    hull = Part("Hull", ZERO)
    tracks = Part("Tracks", ZERO)
    turret = Part("Turret", RING)
    guns = Part("Guns", TRUNNION)
    parts = (hull, tracks, turret, guns)
    build_hull(hull)
    for s in (-1, 1):
        track_run(tracks, s)
    build_turret(turret)
    build_guns(guns)
    for part in parts:
        if part is guns:
            part.finish(materials, turret.obj, RING)
        else:
            part.finish(materials, root, ZERO)
    bpy.context.view_layer.update()
    write_asset(parts, materials)
    preview(scene, parts)


if __name__ == "__main__":
    main()
