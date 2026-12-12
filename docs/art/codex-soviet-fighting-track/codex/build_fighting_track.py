"""Build the Fighting Track, check the exported asset, then photograph it.

Run from factory startup with Blender 5.3.1. All coordinates used to draw
the meshes are in tile units, in the rest pose, with the bow towards -Y.
"""

import json
import math
import os
import struct
import traceback
from array import array
from collections import Counter
from math import cos, sin, pi, sqrt

import bpy
import bmesh
from mathutils import Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "fighting-track.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "SovietFightingTrack"
RING = (0.0, -0.255, 0.510)
PIN = (0.0, -0.517, 0.637)
ORIGIN = (0.0, 0.0, 0.0)
PIVOTS = {"Hull": ORIGIN, "Tracks": ORIGIN, "Turret": RING, "Gun": PIN}
PARENTS = {"Hull": ROOT, "Tracks": ROOT, "Turret": ROOT, "Gun": "Turret"}
SIZE = (1.050, 0.830, 2.400)  # glTF order
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
SIDES = (-1, 1)
P, D, M, C, G, T = range(6)
FINISHES = (
    # name             sRGB      roughness  metallic
    ("Paint",         "50563f",    0.80,      0.10),
    ("Dark",          "262821",    0.84,      0.06),
    ("Metal",         "424540",    0.70,      0.56),
    ("Canvas",        "827355",    0.85,      0.00),
    ("Glass",         "263c40",    0.49,      0.24),
    ("TeamColor",     "808080",    0.79,      0.08),
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def outline(w, h, clip=0.0):
    a, b = w / 2, h / 2
    if not clip:
        return [(-a, -b), (a, -b), (a, b), (-a, b)]
    k = min(clip, a * 0.85, b * 0.85)
    return [(-a+k, -b), (a-k, -b), (a, -b+k), (a, b-k),
            (a-k, b), (-a+k, b), (-a, b-k), (-a, -b+k)]


def circle(n, phase=0.0):
    for i in range(n):
        t = 2 * pi * i / n + phase
        yield cos(t), sin(t)


class Part:
    """Indexed rings keep adjacent faces welded for the UVs and edge wear.

    The main construction rule is to draw each section counterclockwise
    as seen from the end of the sweep. Open ends only occur inside a join.
    """
    def __init__(self, name):
        self.name = name
        self.xyz, self.faces, self.styles = [], [], []
        self.obj = None

    @property
    def triangles(self):
        return sum(len(f)-2 for f in self.faces)

    def ring(self, points):
        start = len(self.xyz)
        self.xyz.extend(Vector(p) for p in points)
        return list(range(start, len(self.xyz)))

    def face(self, ids, mat, tone=1.0):
        if mat is not None:
            self.faces.append(tuple(ids))
            self.styles.append((mat, tone))

    def bridge(self, a, b, mat, tone=1.0, skip=()):
        for i in range(len(a)):
            if i not in skip:
                j = (i+1) % len(a)
                self.face((a[i], a[j], b[j], b[i]), mat, tone)

    def sweep(self, rings, bands, start, end, tone=1.0):
        a = self.ring(rings[0])
        self.face(a[::-1], start, tone)
        for i, points in enumerate(rings[1:]):
            b = self.ring(points)
            self.bridge(a, b, bands[i], tone)
            a = b
        self.face(a, end, tone)

    def plate(self, mat, base, u, v, w, h, depth, clip=0.0, bevel=0.0,
              tone=1.0, lid=None, back=True):
        """Panel centred at its mounting face. u and v are unit tangents."""
        base, u, v = Vector(base), Vector(u), Vector(v)
        normal = u.cross(v).normalized()

        def layer(d, inset):
            c = base + normal*d
            return [c + u*x + v*y for x, y in
                    outline(w-2*inset, h-2*inset, clip)]

        rings = [layer(0, 0)]
        if bevel:
            rings.append(layer(depth-bevel, 0))
        rings.append(layer(depth, bevel))
        self.sweep(rings, [mat, mat], mat if back else None,
                   mat if lid is None else lid, tone)

    def box(self, mat, center, dims, tone=1.0):
        w, h, d = dims
        self.plate(mat, Vector(center)-Z*(d/2), X, Y, w, h, d, tone=tone)

    def section(self, mat, axis, lo, hi, poly, tone=1.0):
        # The two coordinates are YZ for X, XZ for Y, and XY for Z.
        def at(t):
            if axis == 0:
                return [(t, a, b) for a, b in poly]
            if axis == 1:
                return [(a, t, b) for a, b in reversed(poly)]
            return [(a, b, t) for a, b in poly]
        self.sweep([at(lo), at(hi)], [mat], mat, mat, tone)

    def turn(self, base, axis, profile, bands, n, start, end, tone=1.0):
        # Piecewise axial profile, including annular faces at equal stations.
        axis = Vector(axis).normalized()
        u = axis.cross(Z if abs(axis.z) < 0.9 else X).normalized()
        v = axis.cross(u)
        radial = [u*a + v*b for a, b in circle(n)]
        rings = [[Vector(base) + axis*t + r*e for e in radial]
                 for t, r in profile]
        self.sweep(rings, bands, start, end, tone)

    def rod(self, mat, a, b, radius, n=8, tip=None, tone=1.0,
            start=True, end=True):
        d = Vector(b)-Vector(a)
        self.turn(a, d, [(0, radius), (d.length, radius if tip is None else tip)],
                  [mat], n, mat if start else None, mat if end else None, tone)

    def stud(self, at, normal, r=0.007, mat=M):
        self.rod(mat, at, Vector(at)+normal*0.004, r, 6, start=False)

    def fit(self, parent, mats, collection):
        pivot = Vector(PIVOTS[self.name])
        mesh = bpy.data.meshes.new(self.name + "Mesh")
        mesh.from_pydata([tuple(v-pivot) for v in self.xyz], [], self.faces)
        mesh.update()
        require(not mesh.validate(verbose=True), self.name + " needed mesh repairs")
        require(len(mesh.polygons) == len(self.styles), "Face order changed")
        for mat in mats:
            mesh.materials.append(mat)
        for f, (material, _) in zip(mesh.polygons, self.styles):
            f.material_index = material
        mesh.calc_loop_triangles()
        require(len(mesh.loop_triangles) == self.triangles, "Unexpected tessellation")
        obj = bpy.data.objects.new(self.name, mesh)
        collection.objects.link(obj)
        obj.parent = parent
        obj.location = pivot - Vector(PIVOTS.get(parent.name, ORIGIN))
        self.obj = obj
        print("  %-9s %5d triangles" % (self.name, self.triangles))
        return obj


def belt(p, side):
    """Closed belt, with the shoes following the two end arcs individually."""
    path = []

    def line(a, b, steps):
        for i in range(steps):
            path.append(Vector(a).lerp(Vector(b), i / steps))

    angle = 0.165
    front = Vector((-0.940, 0.200))
    rear = Vector((0.940, 0.200))

    def on_arc(c, t):
        return c + Vector((cos(t), sin(t))) * 0.138

    low = angle - pi/2
    line((-0.650, 0.012), (0.650, 0.012), 18)
    line((0.650, 0.012), on_arc(rear, low), 4)
    for i in range(6):
        path.append(on_arc(rear, low + (pi-angle)*i/6))
    line((0.940, 0.338), (-0.940, 0.338), 26)
    for i in range(6):
        path.append(on_arc(front, pi/2 + (pi-angle)*i/6))
    line(on_arc(front, pi-low), (-0.650, 0.012), 4)
    count = len(path)
    xc = side * 0.425

    def section(point, out, width, inner, outer):
        return [(xc+x, *(point + out*r)) for x, r in
                [(-width, inner), (width, inner), (width, outer), (-width, outer)]]

    def pad(a, b, out, halfwidth, bottom, top, mat, tone):
        aa = p.ring(section(a, out, halfwidth, bottom, top))
        bb = p.ring(section(b, out, halfwidth, bottom, top))
        p.bridge(aa, bb, mat, tone, skip=(0,))
        p.face(aa[::-1], mat, tone)
        p.face(bb, mat, tone)

    core = []
    for i, a in enumerate(path):
        b = path[(i+1) % count]
        t = ((b-a).normalized() + (a-path[i-1]).normalized()).normalized()
        normal = Vector((t.y, -t.x))
        core.append(p.ring(section(a, normal, 0.083, -0.012, 0.002)))
        t = (b-a).normalized()
        normal = Vector((t.y, -t.x))
        pad(a+t*0.003, b-t*0.003, normal, 0.090, -0.004, 0.012,
            M, 0.74 + 0.035*((i*7) % 5))
        if 18 <= i < 28 or i >= 54:
            mid = (a+b)*0.5
            pad(mid-t*0.007, mid+t*0.007, normal, 0.071, 0.011, 0.017, M, 0.99)
    for i, ids in enumerate(core):
        p.bridge(ids, core[(i+1) % count], D)


def running_gear(p):
    for s in SIDES:
        belt(p, s)
        axis = X*s

        def recesses(y, z, offset, dist, radius, count):
            for u, v in circle(count, pi/2):
                c = Vector((s*offset, y+dist*u, z+dist*v))
                p.face(p.ring(c + radius*(Y*a + s*Z*b) for a, b in circle(6)), D)

        for j in range(6):
            y = (j-2.5)*0.26
            p.turn((0, y, 0.139), axis,
                   [(0.344, 0.114), (0.477, 0.114), (0.490, 0.106),
                    (0.490, 0.090), (0.495, 0.085), (0.495, 0.068),
                    (0.484, 0.057), (0.484, 0.033), (0.499, 0.029)],
                   [D, D, D, M, P, P, P, P], 16, D, M, 0.93+0.03*(j % 3))
            recesses(y, 0.139, 0.4848, 0.046, 0.008, 5)
        for drive in (False, True):
            y = -0.94 if drive else 0.94
            r = 0.112 if drive else 0.123
            p.turn((0, y, 0.2), axis,
                   [(0.344, r), (0.475, r), (0.492, r-0.011),
                    (0.492, r-0.030), (0.480, r-0.041),
                    (0.480, 0.041), (0.501, 0.037)],
                   [M if drive else D, M, P, M, P, P], 16, D, M)
            recesses(y, 0.2, 0.4808, 0.057, 0.011, 8 if drive else 6)
            if drive:
                for u, v in circle(12):
                    out = Y*u + Z*v
                    p.plate(M, Vector((s*0.425, y, 0.2))+out*0.106,
                            X, Y*v-Z*u, 0.140, 0.026, 0.021)


def carcass(p):
    # Lower tub fits between the two belts. The return run has its own
    # clearance above the wheels, beneath the projecting shoulders.
    p.section(P, 0, -0.336, 0.336,
              [(-0.803, 0.115), (0.923, 0.115), (1.114, 0.180),
               (1.114, 0.377), (-0.950, 0.377), (-1.113, 0.342),
               (-1.113, 0.304)], 0.80)
    for s in SIDES:
        p.box(D, (s*0.341, 0, 0.193), (0.014, 1.988, 0.108))
    stations = [
        # y,    lower half-width/z, shoulder half-width/z, roof half-width/z
        (-1.113, 0.315, 0.304, 0.333, 0.331, 0.319, 0.353),
        (-0.968, 0.418, 0.359, 0.444, 0.380, 0.392, 0.405),
        (-0.696, 0.444, 0.359, 0.459, 0.399, 0.388, 0.508),
        ( 0.070, 0.444, 0.359, 0.459, 0.399, 0.388, 0.508),
        ( 0.197, 0.444, 0.359, 0.459, 0.399, 0.388, 0.551),
        ( 1.052, 0.444, 0.359, 0.459, 0.399, 0.388, 0.551),
        ( 1.114, 0.406, 0.359, 0.416, 0.399, 0.366, 0.531),
    ]
    rings = []
    for y, a, z0, b, z1, c, z2 in stations:
        rings.append([(x, y, z) for x, z in
                      [(-a, z0), (-b, z1), (-c, z2), (c, z2), (b, z1), (a, z0)]])
    p.sweep(rings, [P]*6, P, P)

    for s in SIDES:
        p.plate(P, (s*0.428, 0, 0.353), X, Y, 0.188, 2.084, 0.019, 0.029)
        p.section(P, 0, *sorted((s*0.327, s*0.517)),
                  [(-1.116, 0.289), (-1.102, 0.280), (-1.015, 0.356),
                   (-1.027, 0.372)], 0.92)
        p.section(D, 0, *sorted((s*0.341, s*0.510)),
                  [(1.020, 0.350), (1.103, 0.192), (1.121, 0.192),
                   (1.117, 0.281), (1.040, 0.370)])
        p.box(P, (s*0.429, 1.095, 0.305), (0.188, 0.051, 0.041))
        # The underlying skirt reads as a deep shadow in the joints.
        p.section(D, 0, *sorted((s*0.475, s*0.500)),
                  [(-0.980, 0.281), (-0.910, 0.227), (0.916, 0.227),
                   (0.982, 0.286), (0.982, 0.369), (-0.980, 0.369)])
        for j in range(8):
            y = (j-3.5)*0.240
            h = 0.113 if j in (0, 7) else 0.133
            z = 0.379 - h/2
            p.plate(P, (s*0.497, y, z), s*Y, Z, 0.229, h, 0.028,
                    0.012, 0.007, tone=(0.98, 0.88, 1.03, 0.93)[j % 4])
            p.box(M, (s*0.504, y-0.059, 0.383), (0.035, 0.037, 0.011))
            p.stud((s*0.504, y-0.059, 0.388), Z, 0.008)
        # Two independent tool chests forward of the raised troop roof.
        for y, length in [(-0.530, 0.333), (-0.120, 0.441)]:
            p.plate(P, (s*0.446, y, 0.372), X, Y, 0.117, length, 0.100,
                    0.014, tone=0.92)
            p.plate(P, (s*0.446, y, 0.471), X, Y, 0.129, length+0.008, 0.020,
                    0.010, 0.004, tone=1.06)
            for dy in (-length*0.31, length*0.31):
                p.box(M, (s*0.511, y+dy, 0.464), (0.011, 0.023, 0.044))


def grab(p, center, across, out, length, rise, r=0.005, mat=M):
    # Slim U-shaped pull. The hidden ends terminate inside the sheet.
    a = Vector(center)-across*(length/2)
    b = Vector(center)+across*(length/2)
    for q in (a, b):
        p.rod(mat, q-out*0.002, q+out*rise, r, 5, start=False, end=False)
    p.rod(mat, a+out*rise-across*r, b+out*rise+across*r, r, 6)


def bow(p):
    slope = Vector((0, 0.272, 0.103)).normalized()
    up = X.cross(slope)
    at = Vector((0, -0.832, 0.4565))
    # Offset engine louvres and the driver's low armoured hood.
    grill = at + X*0.191 + slope*0.021
    p.plate(P, grill-up*0.002, X, slope, 0.305, 0.201, 0.012, 0.016)
    p.plate(D, grill+up*0.009, X, slope, 0.279, 0.168, 0.005)
    for i in range(7):
        p.plate(P, grill+slope*((i-3)*0.023)+up*0.013,
                X, slope, 0.267, 0.012, 0.009, tone=0.85)
    p.plate(P, at-X*0.179-up*0.002, X, slope, 0.286, 0.207, 0.011, 0.024, 0.004)
    for dx in (-0.113, 0.113):
        for dy in (-0.074, 0.074):
            p.stud(at+X*(dx-0.179)+slope*dy+up*0.008, up)
    p.plate(P, (0, -0.994, 0.392), X, slope, 0.709, 0.046, 0.022,
            0.009, 0.004, tone=0.88)
    p.plate(D, (-0.213, -0.618, 0.506), X, Y, 0.289, 0.154, 0.009, 0.035)
    p.plate(P, (-0.213, -0.618, 0.514), X, Y, 0.273, 0.140, 0.019, 0.030, 0.006)
    for x in (-0.294, -0.213, -0.132):
        p.box(M, (x, -0.663, 0.542), (0.072, 0.043, 0.029))
        p.box(G, (x, -0.685, 0.543), (0.058, 0.006, 0.016))
        p.box(P, (x, -0.665, 0.558), (0.076, 0.052, 0.008))
    p.plate(P, (0.233, -0.613, 0.506), X, Y, 0.245, 0.133, 0.012, 0.014)
    grab(p, (0.246, -0.618, 0.518), X, Z, 0.086, 0.015)
    for s in SIDES:
        # Armoured lamp eyebrows and recessed towing eyes.
        x = s*0.400
        p.box(P, (x, -0.932, 0.396), (0.092, 0.105, 0.055))
        p.rod(M, (x, -0.978, 0.403), (x, -1.005, 0.403), 0.034, 10)
        p.rod(G, (x, -1.004, 0.403), (x, -1.009, 0.403), 0.026, 10, start=False)
        p.box(P, (x, -0.966, 0.441), (0.095, 0.098, 0.011))
        p.box(M, (s*0.256, -1.111, 0.316), (0.085, 0.015, 0.047))
        grab(p, (s*0.256, -1.117, 0.318), X, -Y, 0.048, 0.031, 0.010)


def troop_deck(p):
    # Coaming, two hinged lids, and a transverse raised lip at the step.
    p.plate(P, (0, 0.608, 0.549), X, Y, 0.687, 0.579, 0.013, 0.044)
    p.plate(P, (0, 0.248, 0.550), X, Y, 0.677, 0.046, 0.024, 0.011, 0.006)
    for s in SIDES:
        x = s*0.161
        p.plate(D, (x, 0.606, 0.561), X, Y, 0.310, 0.534, 0.007, 0.033)
        p.plate(P, (x, 0.606, 0.567), X, Y, 0.296, 0.518, 0.020, 0.029, 0.007)
        p.plate(T, (x, 0.627, 0.586), X, Y, 0.257, 0.420, 0.005, 0.020)
        for y in (0.440, 0.780):
            p.box(P, (s*0.317, y, 0.571), (0.063, 0.058, 0.024))
            p.rod(M, (s*0.312, y-0.042, 0.585), (s*0.312, y+0.042, 0.585),
                  0.013, 8)
        grab(p, (s*0.068, 0.710, 0.591), Y, Z, 0.087, 0.017)
        p.plate(P, (x, 0.392, 0.586), X, Y, 0.147, 0.073, 0.035, 0.011)
        p.box(G, (x, 0.354, 0.607), (0.112, 0.009, 0.019))
        p.box(M, (x, 0.385, 0.624), (0.156, 0.085, 0.009))
        # Three individual sloping port covers per side.
        tangent = (Z*0.152-X*s*0.071).normalized()
        normal = (s*Y).cross(tangent)
        for y in (0.350, 0.617, 0.884):
            c = Vector((s*0.459, y, 0.399))+tangent*0.085
            p.plate(P, c-normal*0.003, s*Y, tangent, 0.251, 0.146, 0.014,
                    0.015, 0.005, tone=0.89)
            p.plate(T, c+normal*0.010, s*Y, tangent, 0.225, 0.125, 0.006, 0.011)
            p.plate(M, c+normal*0.015, s*Y, tangent, 0.115, 0.056, 0.014, 0.011)
            p.plate(D, c+normal*0.028, s*Y, tangent, 0.086, 0.030, 0.004)
            p.plate(P, c+normal*0.025+tangent*0.030, s*Y, tangent,
                    0.136, 0.016, 0.023)
    # A folded canvas bundle and its two straps in a shallow retaining tray.
    p.plate(P, (0, 0.976, 0.549), X, Y, 0.558, 0.136, 0.017, 0.018)
    p.turn((-0.264, 0.974, 0.605), X,
           [(0, 0.038), (0.024, 0.053), (0.244, 0.048),
            (0.499, 0.054), (0.528, 0.040)], [C]*4, 10, C, C)
    for x in (-0.174, 0.163):
        p.rod(D, (x-0.012, 0.974, 0.605), (x+0.012, 0.974, 0.605),
              0.056, 10, start=False, end=False)
        p.box(M, (x, 0.936, 0.645), (0.029, 0.019, 0.015))
    p.rod(P, (0.337, 0.969, 0.548), (0.337, 0.969, 0.580), 0.031, 10, 0.024)
    p.rod(D, (0.337, 0.969, 0.579), (0.337, 0.969, 0.622), 0.016, 8, 0.009)
    p.rod(M, (0.337, 0.969, 0.620), (0.337, 1.012, 0.829), 0.005, 6, 0.0025)


def stern(p):
    p.plate(D, (0, 1.112, 0.364), -X, Z, 0.656, 0.321, 0.009, 0.018)
    for s in SIDES:
        x = s*0.161
        p.plate(P, (x, 1.120, 0.364), -X, Z, 0.311, 0.305, 0.021, 0.014, 0.007)
        p.plate(P, (x, 1.140, 0.341), -X, Z, 0.243, 0.192, 0.011,
                0.031, 0.006, tone=0.92)
        p.box(M, (x, 1.146, 0.470), (0.150, 0.016, 0.049))
        p.box(G, (x, 1.155, 0.471), (0.124, 0.006, 0.026))
        p.box(P, (x, 1.154, 0.498), (0.167, 0.040, 0.012))
        grab(p, (s*0.063, 1.151, 0.362), Z, Y, 0.090, 0.021, 0.006)
        for z in (0.262, 0.421):
            p.box(P, (s*0.309, 1.139, z), (0.106, 0.018, 0.044), 0.85)
            p.rod(M, (s*0.320, 1.151, z-0.035), (s*0.320, 1.151, z+0.035),
                  0.015, 8)
            p.stud((s*0.276, 1.148, z), Y, 0.008)
        p.box(M, (s*0.409, 1.112, 0.370), (0.073, 0.031, 0.055))
        p.box(G, (s*0.409, 1.130, 0.370), (0.054, 0.010, 0.035))
        p.box(P, (s*0.269, 1.109, 0.163), (0.052, 0.073, 0.084))
    # Timber carried below the doors. Band crests set the aft extent.
    p.turn((-0.400, 1.151, 0.151), X,
           [(0, 0.039), (0.034, 0.046), (0.591, 0.043), (0.797, 0.045)],
           [C, C, C], 12, C, C, 0.82)
    for x in (-0.269, 0.269):
        p.rod(M, (x-0.020, 1.151, 0.151), (x+0.020, 1.151, 0.151),
              0.049, 12, start=False, end=False)


def turret(p):
    y0 = RING[1]
    p.turn(RING, Z, [(-0.003, 0.265), (0.006, 0.275),
                     (0.021, 0.275), (0.032, 0.245)], [D, M, P], 24, D, P)
    plan = [(-0.123, -0.261), (0.123, -0.261), (0.242, -0.159),
            (0.301, 0.005), (0.266, 0.174), (0.158, 0.258),
            (-0.158, 0.258), (-0.266, 0.174), (-0.301, 0.005),
            (-0.242, -0.159)]

    def at(i, scale, z):
        x, y = plan[i % len(plan)]
        return Vector((x*scale, y0+y*scale, z))

    p.sweep([[at(i, k, z) for i in range(10)] for k, z in
             [(0.86, 0.536), (1, 0.566), (1, 0.585),
              (0.775, 0.702), (0.714, 0.718)]], [P, M, P, P], P, P)
    # Faceted cast shell with six separately edged cheek plates. Preserve
    # a continuous painted border around each tintable face.
    for i in (1, 2, 3, 7, 8, 9):
        a, b = at(i, 1, 0.585), at(i+1, 1, 0.585)
        d, c = at(i, 0.775, 0.702), at(i+1, 0.775, 0.702)
        normal = (b-a).cross(d-a).normalized()

        def tile(border, height):
            r, l = 1-border, border
            return [a.lerp(b, u).lerp(d.lerp(c, u), v)+normal*height
                    for u, v in [(l, l), (r, l), (r, r), (l, r)]]

        p.sweep([tile(0.026, -0.002), tile(0.026, 0.014), tile(0.062, 0.019)],
                [P, P], P, T)
    for s in SIDES:
        p.plate(P, (s*0.108, -0.485, 0.579), X, Y, 0.050, 0.142, 0.119,
                0.013, 0.009, tone=0.90)
        p.rod(M, (s*0.130, PIN[1], PIN[2]), (s*0.142, PIN[1], PIN[2]),
              0.036, 12, start=False)
        p.rod(P, (s*0.140, PIN[1], PIN[2]), (s*0.148, PIN[1], PIN[2]),
              0.025, 8, start=False)
        p.box(P, (s*0.265, y0+0.070, 0.604), (0.057, 0.185, 0.039))
        for i in range(3):
            base = (s*(0.276-0.007*i), y0+0.016+0.058*i, 0.607)
            axis = Vector((s*0.57, -0.52+0.17*i, 0.82)).normalized()
            p.turn(base, axis,
                   [(0, 0.020), (0.074, 0.024), (0.087, 0.026),
                    (0.096, 0.026), (0.096, 0.020)],
                   [P, M, M, P], 8, M, D)
    # Shallow bustle box, straps and two sprung latches.
    p.plate(P, (0, y0+0.248, 0.574), X, Y, 0.305, 0.101, 0.094,
            0.014, 0.008, tone=0.88)
    p.box(P, (0, y0+0.251, 0.669), (0.311, 0.106, 0.013))
    for s in SIDES:
        p.box(M, (s*0.097, y0+0.252, 0.678), (0.018, 0.105, 0.010))
        p.box(M, (s*0.097, y0+0.302, 0.653), (0.024, 0.013, 0.050))

    # Off-centre cupola, tintable lid, hinges, grab and vision blocks.
    c = Vector((-0.066, y0+0.055, 0.717))
    p.turn(c, Z, [(0, 0.116), (0.013, 0.116), (0.022, 0.107),
                  (0.022, 0.099), (0.032, 0.096)], [D, P, M, P], 16, P, T)
    for s in SIDES:
        a = c + X*(0.052*s) + Y*0.093 + Z*0.026
        p.rod(M, a-X*0.019, a+X*0.019, 0.011)
    grab(p, c-Y*0.053+Z*0.032, X, Z, 0.068, 0.015)
    for i in range(3):
        t = (i-1)*0.57
        fwd = Vector((sin(t), -cos(t), 0))
        right = Vector((cos(t), sin(t), 0))
        a = c+fwd*0.133
        p.plate(P, a, right, -fwd, 0.061, 0.041, 0.033)
        p.plate(G, a+fwd*0.020+Z*0.019, right, Z, 0.048, 0.017, 0.004)
        p.plate(M, a+Z*0.032, right, -fwd, 0.064, 0.050, 0.007)
    p.plate(P, (0.124, y0+0.070, 0.717), X, Y, 0.124, 0.152, 0.014, 0.016)
    p.plate(T, (0.124, y0+0.070, 0.730), X, Y, 0.105, 0.133, 0.005, 0.014)
    for y in (0.019, 0.121):
        p.stud((0.126, y0+y, 0.735), Z)
    p.plate(P, (-0.079, y0-0.132, 0.717), X, Y, 0.124, 0.063, 0.010, 0.012)
    # Hooded sight with two dark windows in a recessed surround.
    p.plate(P, (0.097, y0-0.086, 0.715), X, Y, 0.146, 0.119, 0.070,
            0.014, 0.008)
    p.box(D, (0.097, y0-0.147, 0.751), (0.121, 0.012, 0.052))
    p.box(G, (0.075, y0-0.154, 0.751), (0.062, 0.006, 0.036))
    p.box(G, (0.135, y0-0.154, 0.751), (0.032, 0.006, 0.036))
    p.plate(P, (0.097, y0-0.098, 0.784), X, Y, 0.155, 0.145, 0.012, 0.013)


def gun(p):
    # All forward-projecting pieces pitch as a group.
    p.rod(M, (-0.091, PIN[1], PIN[2]), (0.091, PIN[1], PIN[2]), 0.066, 14)
    p.plate(P, (0, -0.539, 0.637), X, Z, 0.162, 0.108, 0.055, 0.021, 0.009)
    p.turn(PIN, -Y,
           [(0.068, 0.043), (0.089, 0.043), (0.102, 0.034),
            (0.190, 0.031), (0.202, 0.024), (0.295, 0.022),
            (0.303, 0.017), (0.588, 0.015), (0.594, 0.021),
            (0.608, 0.021), (0.612, 0.018), (0.674, 0.018),
            (0.683, 0.016), (0.683, 0.011), (0.663, 0.011)],
           [M, P, P, M, M, M, M, M, M, M, M, M, M, D], 12, M, D)
    for t in (0.127, 0.166):
        p.rod(M, Vector(PIN)-Y*t, Vector(PIN)-Y*(t+0.011), 0.034, 12,
              start=False)
    p.rod(M, (-0.059, -0.592, 0.641), (-0.059, -0.648, 0.641), 0.015, 8)
    p.rod(D, (-0.059, -0.647, 0.641), (-0.059, -0.782, 0.641), 0.009, 8)
    p.rod(M, (-0.059, -0.778, 0.641), (-0.059, -0.803, 0.641), 0.011, 8)


# ---------------------------------------------------------------------------
# One base-colour atlas. Rasterise the finish directly in the exported UVs.
# This also works on hosts without a Cycles device or an interactive editor.

RES = 1024
FIELD = 952
PALETTE_Y = 960
MAPPED = (P, D, M, C)
RGB = [tuple(bytes.fromhex(row[1])) for row in FINISHES]


def linear(rgb):
    def convert(byte):
        c = byte/255.0
        return c/12.92 if c <= 0.04045 else ((c+0.055)/1.055)**2.4
    return tuple(convert(v) for v in rgb) + (1.0,)


def materials():
    result = []
    for i, (name, _, roughness, metallic) in enumerate(FINISHES):
        mat = bpy.data.materials.new(name)
        if mat.node_tree is None:
            mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        mat.diffuse_color = linear(RGB[i])
        bsdf.inputs["Base Color"].default_value = linear(RGB[i])
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        result.append(mat)
    return result


def flat_materials(mats, parts):
    for i in MAPPED:
        tree = mats[i].node_tree
        for node in list(tree.nodes):
            if node.type == 'TEX_IMAGE':
                tree.nodes.remove(node)
        tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = linear(RGB[i])
    for p in parts:
        layers = p.obj.data.uv_layers
        while len(layers):
            layers.remove(layers[0])


def select_only(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def smart_layout(parts):
    # A temporary unified surface guarantees a single packing across all
    # four pivots. Retain corner identities, including the two sides of seams.
    points, faces, sources = [], [], {}
    for part in parts:
        remap = {}
        mesh = part.obj.data
        mesh.uv_layers.new(name="BaseUV")
        for face in mesh.polygons:
            if face.material_index not in MAPPED or face.area < 0.0016:
                continue
            src = {}
            for li in face.loop_indices:
                vi = mesh.loops[li].vertex_index
                if vi not in remap:
                    remap[vi] = len(points)
                    points.append(tuple(part.xyz[vi]))
                src[remap[vi]] = li
            faces.append(list(src))
            sources[frozenset(src)] = (part, face.index, src)
    proxy = bpy.data.meshes.new("AtlasLayout")
    helper = bpy.data.objects.new("AtlasLayout", proxy)
    bpy.context.scene.collection.objects.link(helper)
    mapped = {p: set() for p in parts}
    try:
        proxy.from_pydata(points, [], faces)
        proxy.update()
        proxy.uv_layers.new(name="BaseUV")
        select_only([helper])
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        project = bpy.ops.uv.smart_project
        options = dict(angle_limit=math.radians(58), island_margin=0.0028)
        optional = dict(area_weight=0.2, correct_aspect=True, scale_to_bounds=True)
        props = project.get_rna_type().properties
        options.update({key: val for key, val in optional.items() if key in props})
        result = project(**options)
        require('FINISHED' in result, "Smart projection was cancelled")
        bpy.ops.object.mode_set(mode='OBJECT')
        src_uv = proxy.uv_layers.active.uv
        for poly in proxy.polygons:
            part, fi, corner = sources[frozenset(poly.vertices)]
            dst = part.obj.data.uv_layers.active.uv
            for li in poly.loop_indices:
                u, v = src_uv[li].vector
                require(-0.001 <= u <= 1.001 and -0.001 <= v <= 1.001,
                        "UV out of bounds")
                dst[corner[proxy.loops[li].vertex_index]].vector = (
                    (4 + u*FIELD)/RES, (4 + v*FIELD)/RES)
            mapped[part].add(fi)
        return mapped
    finally:
        if helper.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(helper, do_unlink=True)
        if proxy.users == 0:
            bpy.data.meshes.remove(proxy)


def sharp_edges(mesh):
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.verts.index_update()
        bm.normal_update()
        return {tuple(sorted(v.index for v in e.verts)) for e in bm.edges
                if not e.is_manifold or e.calc_face_angle(0.0) > 0.42}
    finally:
        bm.free()


def drip(across, down, length, width):
    if down < -0.009 or down > length:
        return 0.0
    t = max(0.0, down/length)
    w = width*(1.0-0.62*t)
    return (1.0-t)**0.72 * max(0.0, 1-abs(across+0.002*sin(93*down))/w)


def oxide(x, y, z):
    # Localised runs under skirt fasteners, door hardware and roof hinges.
    a = abs(x)
    if a > 0.487 and 0.236 < z < 0.392:
        bolt_y = ((y+0.059) % 0.240)-0.120
        return drip(bolt_y, 0.380-z, 0.115+0.021*sin(y*39), 0.019)
    if y > 1.124 and 0.205 < z < 0.47:
        return max(drip(a-0.276, h-z, 0.120, 0.015) for h in (0.262, 0.421))
    if 0.234 < y < 0.948 and a > 0.282:
        if z > 0.549:
            return max(drip(y-h, a-0.312, 0.078, 0.020) for h in (0.44, 0.78))
        if 0.390 < z < 0.526:
            return drip(((y-0.350+0.1335) % 0.267)-0.1335-0.050,
                        0.510-z, 0.103, 0.013)
    if x < 0 and -1.029 < y < -0.740 and z > 0.378:
        return max(drip(x-h, -0.901-y, 0.108, 0.018) for h in (-0.292, -0.066))
    if 0.092 < a < 0.138 and -0.560 < y < -0.450 and z > 0.54:
        return drip(a-0.11, 0.638-z, 0.092, 0.013)
    return 0.0


def weather(mat, tone, x, y, z, nz, wear, grain):
    # Work in sRGB byte space. Bleaching shifts the hue towards grey.
    # No additive highlights are used on hard edges.
    r, g, b = RGB[mat]
    lay = max(0.0, nz)
    chalk = lay * (1.0 if mat == P else 0.36)
    patch = 2.5*sin(18*x + 13*y + 9*z)*cos(27*y - 19*z) + grain
    shade = tone*(0.96 + 0.04*lay)
    r = r*shade + 11*chalk + patch
    g = g*shade + 10*chalk + patch
    b = b*shade + 15*chalk + patch
    if mat in (P, M) and z > 0.20:
        rust = 0.84*oxide(x, y, z)
        r += (131-r)*rust
        g += (66-g)*rust
        b += (37-b)*rust
    dust = (0.035 + 0.41*max(0.0, 1-z/0.46)**1.55)
    dust *= (0.87 + 0.13*sin(39*y+11*x+37*z)) * (0.78 if mat == D else 1.0)
    fade = 1 - 0.32*wear
    return (int((r+(168-r)*dust)*fade),
            int((g+(146-g)*dust)*fade),
            int((b+(106-b)*dust)*fade), 255)


def swatches(buf):
    # Small isolated fittings sample centres of 16x16 blocks. Rows are
    # finishes, columns cover eight height bands and eight brightnesses.
    for m in MAPPED:
        for k in range(64):
            z = (k//8+0.5)*0.070
            tone = 0.70 + (k % 8)*0.060
            rgba = bytes(weather(m, tone, 0, 0, z, 0.15, 0, 0))
            for j in range(16):
                off = 4*((PALETTE_Y + m*16 + j)*RES + k*16)
                buf[off:off+64] = rgba*16


def detail_uv(f, mat, gain, z, layer):
    u, v = 0.5, 0.5
    if mat in MAPPED:
        row = min(7, max(0, int(z/0.070)))
        light = gain + 0.085*max(0, f.normal.z)
        col = min(7, max(0, round((light-0.70)/0.060)))
        u, v = (16*(row*8+col)+8)/RES, (PALETTE_Y+16*mat+8)/RES
    for li in f.loop_indices:
        layer[li].vector = (u, v)


def raster(buf, tri, layer, part, sharp, mat, gain, nz):
    # Test the pixel centre against the UV triangle. Barycentrics give
    # both rest-pose position and distance to the three opposite edges.
    ids = tuple(tri.vertices)
    a, b, c = (part.xyz[i] for i in ids)
    ab, ac = b-a, c-a
    (x0, y0), (x1, y1), (x2, y2) = [
        tuple(layer[i].vector*RES) for i in tri.loops]
    ux, uy, vx, vy = x1-x0, y1-y0, x2-x0, y2-y0
    det = ux*vy-uy*vx
    if abs(det) < 1e-8:
        return 0
    inv = 1/det

    def altitude(i, j, dx, dy):
        if tuple(sorted((ids[i], ids[j]))) not in sharp:
            return None
        return abs(det)/max(1e-8, sqrt(dx*dx+dy*dy))

    ha = altitude(1, 2, x2-x1, y2-y1)
    hb = altitude(2, 0, vx, vy)
    hc = altitude(0, 1, ux, uy)
    xmin, xmax = int(min(x0, x1, x2)), int(max(x0, x1, x2))
    ymin, ymax = int(min(y0, y1, y2)), int(max(y0, y1, y2))
    count = 0
    for j in range(ymin, ymax+1):
        dy = j+0.5-y0
        for i in range(xmin, xmax+1):
            dx = i+0.5-x0
            wb = (dx*vy-dy*vx)*inv
            wc = (dy*ux-dx*uy)*inv
            wa = 1-wb-wc
            if min(wa, wb, wc) < -1e-6:
                continue
            dist = min(wa*ha if ha else 10, wb*hb if hb else 10, wc*hc if hc else 10)
            wear = max(0.0, 1-dist/2.3)**1.6
            x = a.x + wb*ab.x + wc*ac.x
            y = a.y + wb*ab.y + wc*ac.y
            z = a.z + wb*ab.z + wc*ac.z
            grain = (((i*73 + j*101 + i*j*29) % 251)/250 - 0.5)*4.0
            k = (j*RES+i)*4
            buf[k:k+4] = bytes(weather(mat, gain, x, y, z, nz, wear, grain))
            count += 1
    return count


def bleed(buf):
    # Extend island colours into the JPEG filtering margin.
    pitch = RES*4
    for _ in range(4):
        old = bytes(buf)
        for k in range(pitch+4, (PALETTE_Y-1)*pitch-4, 4):
            if old[k+3]:
                continue
            for other in (k-4, k+4, k-pitch, k+pitch):
                if old[other+3]:
                    buf[k:k+4] = old[other:other+4]
                    break
    buf[3::4] = b'\xff'*(RES*RES)


def bake(parts, mats):
    layout = smart_layout(parts)
    buf = bytearray((72, 76, 60, 0))*(RES*RES)
    swatches(buf)
    painted = 0
    for part in parts:
        mesh = part.obj.data
        sharp = sharp_edges(mesh)
        layer = mesh.uv_layers.active.uv
        mesh.calc_loop_triangles()
        covered = Counter()
        for tri in mesh.loop_triangles:
            fi = tri.polygon_index
            if fi in layout[part]:
                mat, gain = part.styles[fi]
                covered[fi] += raster(buf, tri, layer, part, sharp, mat, gain,
                                      mesh.polygons[fi].normal.z)
        painted += sum(covered.values())
        for f in mesh.polygons:
            if not covered[f.index]:
                mat, gain = part.styles[f.index]
                detail_uv(f, mat, gain, f.center.z+PIVOTS[part.name][2], layer)
        mesh.update()
    require(painted > 50000, "UV projection did not use enough texels")
    bleed(buf)
    img = bpy.data.images.new("FightingTrack_BaseColor", width=RES, height=RES,
                              alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'sRGB'
    lut = [i/255 for i in range(256)]
    img.pixels.foreach_set(array('f', (lut[i] for i in buf)))
    img.update()
    img.pack()
    for m in MAPPED:
        tree = mats[m].node_tree
        bsdf = tree.nodes["Principled BSDF"]
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = img
        tex.location = (-480, 310)
        tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    print("Baked %d samples into one 1024 x 1024 atlas" % painted)


# ---------------------------------------------------------------------------
# GLB round-trip audit. All coordinates below this line, through audit(),
# use the glTF convention. No Blender import or scene bounds are involved.

def export_model(root, parts):
    select_only([root] + [p.obj for p in parts])
    bpy.context.view_layer.update()
    op = bpy.ops.export_scene.gltf
    options = dict(filepath=GLB, check_existing=False, export_format='GLB',
                   use_selection=True, export_yup=True, export_apply=True,
                   export_texcoords=True, export_normals=True,
                   export_materials='EXPORT', export_image_format='JPEG',
                   export_keep_originals=False, export_cameras=False,
                   export_lights=False, export_animations=False)
    props = op.get_rna_type().properties
    for key in ('export_jpeg_quality', 'export_image_quality'):
        if key in props:
            options[key] = 92
    # Some versions expose this setting only for separate .gltf output.
    if 'export_keep_originals' not in props:
        del options['export_keep_originals']
    require('FINISHED' in op(**options), "GLB exporter did not finish")


def read_glb():
    with open(GLB, 'rb') as f:
        blob = f.read()
    magic, version, length = struct.unpack_from('<4sII', blob)
    require((magic, version, length) == (b'glTF', 2, len(blob)), "Bad GLB header")
    require(length < 3_000_000, "GLB exceeds 3 MB")
    size, kind = struct.unpack_from('<I4s', blob, 12)
    require(kind == b'JSON', "Missing GLB JSON")
    doc = json.loads(blob[20:20+size].decode('utf-8'))
    n, kind = struct.unpack_from('<I4s', blob, 20+size)
    binary = blob[28+size:]
    require(kind == b'BIN\x00' and len(binary) == n, "Missing GLB binary chunk")
    require(len(doc['buffers']) == 1 and 'uri' not in doc['buffers'][0],
            "External buffer in GLB")
    return doc, binary, length


def check_jpeg(doc, binary):
    images = doc.get('images', [])
    require(len(images) == 1, "Expected one shared base colour image")
    image = images[0]
    require('uri' not in image and image.get('mimeType') == 'image/jpeg',
            "Missing embedded JPEG")
    view = doc['bufferViews'][image['bufferView']]
    start = view.get('byteOffset', 0)
    data = binary[start:start+view['byteLength']]
    require(data[:2] == b'\xff\xd8', "Invalid JPEG signature")
    i = 2
    while i+4 < len(data):
        require(data[i] == 255, "Invalid JPEG marker")
        i += 1
        while data[i] == 255:
            i += 1
        marker = data[i]
        i += 1
        if marker in (0xC0, 0xC1, 0xC2):
            require(struct.unpack_from('>HH', data, i+3) == (RES, RES),
                    "Unexpected atlas dimensions")
            break
        require(marker not in (0xDA, 0xD9), "No JPEG frame header")
        segment = struct.unpack_from('>H', data, i)[0]
        require(segment >= 2, "Invalid JPEG segment")
        i += segment
    else:
        raise RuntimeError("Incomplete JPEG")
    for material in doc['materials']:
        if material['name'] in {FINISHES[m][0] for m in MAPPED}:
            texture = material['pbrMetallicRoughness']['baseColorTexture']['index']
            require(doc['textures'][texture].get('source') == 0, "Missing atlas link")


def accessor_data(doc, binary, index):
    acc = doc['accessors'][index]
    view = doc['bufferViews'][acc['bufferView']]
    fmt = {5121: 'B', 5123: 'H', 5125: 'I', 5126: 'f'}[acc['componentType']]
    item = struct.Struct('<' + fmt*{'SCALAR': 1, 'VEC3': 3}[acc['type']])
    offset = view.get('byteOffset', 0) + acc.get('byteOffset', 0)
    stride = view.get('byteStride', item.size)
    for i in range(acc['count']):
        yield item.unpack_from(binary, offset + i*stride)


def near_vec(actual, desired, tol=1e-5):
    return len(actual) == len(desired) and all(
        abs(a-b) <= tol for a, b in zip(actual, desired))


def node_shift(node):
    # These five rest-pose nodes have translations only. Reject unintended
    # rotations or scale before accumulating their offsets down the hierarchy.
    if 'matrix' in node:
        m = node['matrix']
        require(near_vec(m[:12], [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0])
                and abs(m[15]-1) < 1e-6, "Unexpected node matrix")
        return m[12:15]
    r = node.get('rotation', [0, 0, 0, 1])
    require(near_vec(r[:3], (0, 0, 0)) and abs(abs(r[3])-1) < 1e-6
            and near_vec(node.get('scale', [1, 1, 1]), (1, 1, 1)),
            "Unexpected orientation or scale on " + node['name'])
    return node.get('translation', ORIGIN)


def top_triangle(depth, tint, a, b, c, is_team):
    # Overhead visibility test in glTF XZ. Cast a parallel ray per sample,
    # counting only the uppermost surface, even where plates overlap.
    ax, ay, az = a
    ux, uy, uz = b[0]-ax, b[1]-ay, b[2]-az
    vx, vy, vz = c[0]-ax, c[1]-ay, c[2]-az
    det = ux*vz-uz*vx
    if det >= -1e-9:
        return
    for j in range(int(min(az, b[2], c[2])), int(max(az, b[2], c[2]))+1):
        dz = j+0.5-az
        for i in range(int(min(ax, b[0], c[0])), int(max(ax, b[0], c[0]))+1):
            dx = i+0.5-ax
            u, v = (dx*vz-dz*vx)/det, (dz*ux-dx*uz)/det
            if min(u, v, 1-u-v) < -1e-7:
                continue
            y = ay+u*uy+v*vy
            key = (i, j)
            if y > depth.get(key, -1.0):
                depth[key] = y
                tint[key] = is_team


def audit(doc, binary, length, expected):
    nodes = doc['nodes']
    index = {n['name']: i for i, n in enumerate(nodes)}
    require(len(nodes) == 5 and set(index) == {ROOT, *PIVOTS}, "Wrong node names")
    require(len(doc['scenes']) == 1 and doc['scenes'][0]['nodes'] == [index[ROOT]],
            "Unexpected root")
    require('mesh' not in nodes[index[ROOT]] and len(doc['meshes']) == 4,
            "Expected an empty root and four meshes")
    require(not any(doc.get(k) for k in ('animations', 'cameras', 'skins'))
            and 'KHR_lights_punctual' not in doc.get('extensionsUsed', []),
            "Non-model content in export")
    names = [m['name'] for m in doc['materials']]
    require(len(names) == 6 and set(names) == {row[0] for row in FINISHES},
            "Unexpected GLB materials: " + repr(names))
    team = doc['materials'][names.index("TeamColor")]['pbrMetallicRoughness']
    require('baseColorTexture' not in team and
            near_vec(team.get('baseColorFactor', (1, 1, 1, 1)), linear(RGB[T]), 0.003),
            "TeamColor must be flat neutral grey")
    world, uses, counts = {}, set(), Counter()
    lower, upper = [math.inf]*3, [-math.inf]*3
    depth, tint = {}, {}
    for name in [ROOT, *PIVOTS]:
        node = nodes[index[name]]
        children = sorted(index[n] for n, parent in PARENTS.items() if parent == name)
        require(sorted(node.get('children', [])) == children, "Bad parenting on " + name)
        local = node_shift(node)
        parent = world[PARENTS[name]] if name != ROOT else ORIGIN
        off = tuple(a+b for a, b in zip(local, parent))
        world[name] = off
        x, y, z = PIVOTS.get(name, ORIGIN)
        require(near_vec(off, (x, z, -y)), "Incorrect pivot for " + name)
        if name == ROOT:
            continue
        lo, hi = [math.inf]*3, [-math.inf]*3
        for prim in doc['meshes'][node['mesh']]['primitives']:
            require(prim.get('mode', 4) == 4, "Expected triangle primitives")
            material = names[prim['material']]
            uses.add((name, material))
            pos = prim['attributes']['POSITION']
            acc = doc['accessors'][pos]
            for k in range(3):
                lo[k] = min(lo[k], acc['min'][k]+off[k])
                hi[k] = max(hi[k], acc['max'][k]+off[k])
            if 'indices' in prim:
                n = doc['accessors'][prim['indices']]['count']
                indices = [i for i, in accessor_data(doc, binary, prim['indices'])]
            else:
                n = acc['count']
                indices = range(n)
            require(n % 3 == 0, "Incomplete triangle on " + name)
            counts[name] += n//3
            verts = [((px+off[0])*200, py+off[1], (pz+off[2])*200)
                     for px, py, pz in accessor_data(doc, binary, pos)]
            for i in range(0, n, 3):
                a, b, c = indices[i:i+3]
                top_triangle(depth, tint, verts[a], verts[b], verts[c],
                             material == "TeamColor")
        if name == "Tracks":
            require(abs(lo[1]) < 0.0001, "Tracks do not touch the ground")
        if name == "Gun":
            require(abs(hi[2]-1.200) <= 0.01, "Gun must face glTF +Z")
        for k in range(3):
            lower[k] = min(lower[k], lo[k])
            upper[k] = max(upper[k], hi[k])
    size = tuple(b-a for a, b in zip(lower, upper))
    count = sum(counts.values())
    ratio = sum(tint.values())/len(depth)
    print("Checked GLB:", length, "bytes,", count, "triangles", dict(counts))
    print("Bounds (glTF):", lower, upper, "size", size, "TeamColor %.2f%%" % (100*ratio))
    require({m for _, m in uses} == set(names) and
            {n for n, m in uses if m == "TeamColor"} == {"Hull", "Turret"},
            "Incorrect material assignment")
    require(0.12 <= ratio <= 0.18, "TeamColor outside overhead coverage target")
    require(8000 <= count <= 18000 and counts == expected, "Triangle count mismatch")
    require(near_vec(size, SIZE, 0.01) and upper[1] <= 0.900 and abs(lower[1]) < 0.0001,
            "Asset dimensions outside tolerance")
    require(abs(lower[0]+upper[0]) < 0.01 and abs(lower[2]+upper[2]) < 0.01,
            "Footprint not centred")


# ---------------------------------------------------------------------------
# Preview set. Only created once the finished game asset has passed the audit.

def sand(scene):
    # Sweep the distant ground upwards out of frame to keep a true,
    # zero-elevation side view against sand without a horizon through it.
    cross = [(8.0, -0.001)]
    for j in range(17):
        t = pi*j/32
        cross.append((-2.0-1.7*sin(t), -0.001+1.7*(1-cos(t))))
    cross.append((-3.7, 8))
    mesh = bpy.data.meshes.new("Sand")
    mesh.from_pydata([(x, y, z) for x, z in cross for y in (-10, 10)], [],
                     [(i, i+1, i+3, i+2) for i in range(0, 2*len(cross)-2, 2)])
    mesh.update()
    for f in mesh.polygons:
        f.use_smooth = True
    ground = bpy.data.objects.new("Preview ground", mesh)
    scene.collection.objects.link(ground)
    mat = bpy.data.materials.new("Preview sand")
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = 0.95
    coords = tree.nodes.new('ShaderNodeTexCoord')
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs["Scale"].default_value = 47
    noise.inputs["Detail"].default_value = 3.5
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = linear((165, 129, 85))
    ramp.color_ramp.elements[1].color = linear((234, 206, 160))
    tree.links.new(coords.outputs['Object'], noise.inputs['Vector'])
    tree.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    tree.links.new(ramp.outputs['Color'], shader.inputs['Base Color'])
    mesh.materials.append(mat)


def lighting(scene):
    world = bpy.data.worlds.new("Desert sky")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    sky = world.node_tree.nodes.get("Background")
    sky.inputs["Color"].default_value = (0.69, 0.79, 1.00, 1)
    sky.inputs["Strength"].default_value = 0.54

    def lamp(name, kind, position, power, color):
        data = bpy.data.lights.new(name, type=kind)
        data.energy, data.color = power, color
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = position
        obj.rotation_euler = (-Vector(position)).to_track_quat('-Z', 'Y').to_euler()
        return data

    sun = lamp("Noon", 'SUN', (0.66, -0.84, 2.35), 3.6, (1.0, 0.869, 0.680))
    sun.angle = math.radians(5.5)
    fill = lamp("Sky fill", 'AREA', (3.6, -0.6, 1.9), 72, (0.81, 0.90, 1.0))
    fill.shape, fill.size = 'DISK', 4.5
    bounce = lamp("Sand bounce", 'AREA', (-0.9, 2.8, 2.3), 50, (1, 0.85, 0.65))
    bounce.shape, bounce.size = 'DISK', 3.2


def preview(scene, parts):
    render = scene.render
    try:
        render.engine = 'BLENDER_EEVEE'
    except (TypeError, ValueError):
        render.engine = 'BLENDER_EEVEE_NEXT'
    if hasattr(scene, 'eevee') and hasattr(scene.eevee, 'taa_render_samples'):
        scene.eevee.taa_render_samples = 64
    side = 512
    render.resolution_x = render.resolution_y = side
    render.resolution_percentage = 100
    render.pixel_aspect_x = render.pixel_aspect_y = 1
    render.image_settings.file_format = 'PNG'
    render.image_settings.color_mode = 'RGBA'
    render.image_settings.color_depth = '8'
    render.film_transparent = False
    render.use_border = False
    render.filepath = PREVIEW
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = 0.0
    sand(scene)
    lighting(scene)
    lens = bpy.data.cameras.new("Inspection lens")
    lens.type = 'ORTHO'
    camera = bpy.data.objects.new("Preview camera", lens)
    scene.collection.objects.link(camera)
    scene.camera = camera
    points = [v for p in parts for v in p.xyz]

    def photograph(azimuth, elevation):
        a, e = math.radians(azimuth), math.radians(elevation)
        eye = Vector((sin(a)*cos(e), -cos(a)*cos(e), sin(e)))
        q = (-eye).to_track_quat('-Z', 'Y')
        camera.rotation_euler = q.to_euler()
        center, span = Vector(ORIGIN), 0.0
        for axis in (q @ X, q @ Y):
            projected = [v.dot(axis) for v in points]
            low, high = min(projected), max(projected)
            center += axis*((low+high)*0.5)
            span = max(span, high-low)
        lens.ortho_scale = span/0.90
        camera.location = center + eye*7
        bpy.context.view_layer.update()
        # Reuse the requested output path for the two colour-managed halves.
        # This works even when Render Result has no readable pixels in -b.
        require('FINISHED' in bpy.ops.render.render(write_still=True), "Render failed")
        image = bpy.data.images.load(PREVIEW, check_existing=False)
        try:
            require(tuple(image.size) == (side, side), "Wrong render size")
            pixels = array('f', [0])*(side*side*4)
            image.pixels.foreach_get(pixels)
            return pixels
        finally:
            bpy.data.images.remove(image)

    front = photograph(38, 50)
    profile = photograph(90, 0)
    pixels = array('f')
    stride = 4*side
    for j in range(side):
        a, b = j*stride, (j+1)*stride
        pixels.extend(front[a:b])
        pixels.extend(profile[a:b])
    result = bpy.data.images.new("Fighting Track preview", width=2*side, height=side,
                                 alpha=True, float_buffer=False)
    result.colorspace_settings.name = 'sRGB'
    result.pixels.foreach_set(pixels)
    result.update()
    result.file_format = 'PNG'
    result.filepath_raw = PREVIEW
    result.save()
    with open(PREVIEW, 'rb') as f:
        header = f.read(24)
    require(header[:8] == b'\x89PNG\r\n\x1a\n' and
            struct.unpack_from('>II', header, 16) == (1024, 512),
            "Preview PNG was not saved at 1024 by 512")


def main():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        if mat.name in {row[0] for row in FINISHES}:
            bpy.data.materials.remove(mat, do_unlink=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    scene.unit_settings.scale_length = 1.0
    root = bpy.data.objects.new(ROOT, None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.1
    scene.collection.objects.link(root)
    mats = materials()
    hull, tracks, tower, barrel = parts = [Part(n) for n in PIVOTS]
    carcass(hull)
    bow(hull)
    troop_deck(hull)
    stern(hull)
    running_gear(tracks)
    turret(tower)
    gun(barrel)
    objects = {ROOT: root}
    expected = Counter()
    for part in parts:
        objects[part.name] = part.fit(objects[PARENTS[part.name]], mats, scene.collection)
        expected[part.name] = part.triangles
    bpy.context.view_layer.update()
    require(8000 <= sum(expected.values()) <= 18000, "Geometry budget exceeded")

    # Handle both projection/baking failures and image encoding failures.
    # A failed audit of the model itself always raises outside this block.
    try:
        bake(parts, mats)
        export_model(root, parts)
        doc, binary, length = read_glb()
        check_jpeg(doc, binary)
    except Exception:
        traceback.print_exc()
        print("Atlas unavailable. Exporting the same meshes with flat materials.")
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        flat_materials(mats, parts)
        export_model(root, parts)
        doc, binary, length = read_glb()
        require(not doc.get('images'), "Unexpected image in flat export")
    audit(doc, binary, length, expected)
    preview(scene, parts)
    print("Completed", GLB, "and", PREVIEW)


if __name__ == "__main__":
    main()
