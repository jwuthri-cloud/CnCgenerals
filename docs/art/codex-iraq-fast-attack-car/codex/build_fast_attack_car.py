"""Build the Fast Attack Car, check the exported scene, then make a diptych.

Run from Blender 5.3.1 in background mode with factory settings.
All construction coordinates below are in thousandths of a game tile.
"""

import json
import math
import os
import struct
from array import array
from math import cos, sin, pi, radians

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "fast-attack-car.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "IraqFastAttackCar"
RING = (0, 40, 450)
UNIT = 0.001
TAU = 2 * pi
ATLAS = 1024
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

# An entry is a material name and an sRGB swatch. Variations share a material
# and are painted into the atlas. The first six are the flat fallback colours.
P = ("Paint", (189, 166, 126))
D = ("Dark", (43, 44, 42))
M = ("Metal", (70, 69, 62))
C = ("Canvas", (122, 116, 79))
G = ("Glass", (48, 63, 65))
T = ("TeamColor", (128, 128, 128))
PALE = ("Paint", (196, 174, 134))
OCHRE = ("Paint", (166, 143, 106))
RUBBER = ("Dark", (50, 50, 47))
INSET = ("Dark", (28, 29, 27))
STEEL = ("Metal", (91, 89, 79))
OLIVE = ("Canvas", (94, 98, 67))
KHAKI = ("Canvas", (154, 139, 101))
WEB = ("Canvas", (82, 80, 58))
LENS = ("Glass", (96, 107, 103))
FINISHES = (P, D, M, C, G, T, PALE, OCHRE, RUBBER, INSET, STEEL,
            OLIVE, KHAKI, WEB, LENS)
SURFACES = {
    P: (0.81, 0.0), D: (0.9, 0.0), M: (0.65, 0.56),
    C: (0.92, 0.0), G: (0.44, 0.08), T: (0.8, 0.0),
}


def linear(byte):
    c = byte / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def node_tree(block):
    if block.node_tree is None:
        block.use_nodes = True
    tree = block.node_tree
    tree.nodes.clear()
    return tree


def make_materials():
    materials = {}
    for (name, rgb), (roughness, metallic) in SURFACES.items():
        material = bpy.data.materials.new(name)
        rgba = tuple(linear(v) for v in rgb) + (1.0,)
        material.diffuse_color = rgba
        material.roughness = roughness
        material.metallic = metallic
        tree = node_tree(material)
        shader = tree.nodes.new("ShaderNodeBsdfPrincipled")
        shader.name = "Finish"
        shader.inputs["Base Color"].default_value = rgba
        shader.inputs["Roughness"].default_value = roughness
        shader.inputs["Metallic"].default_value = metallic
        output = tree.nodes.new("ShaderNodeOutputMaterial")
        output.location = (340, 0)
        tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
        materials[name] = material
    return materials


def round_section(centre, u, v, radius, count):
    centre = Vector(centre)
    return [centre + radius * (u * cos(TAU * i / count) + v * sin(TAU * i / count))
            for i in range(count)]


def clipped_rect(x0, x1, y0, y1, cut):
    return [(x0 + cut, y0), (x1 - cut, y0), (x1, y0 + cut),
            (x1, y1 - cut), (x1 - cut, y1), (x0 + cut, y1),
            (x0, y1 - cut), (x0, y0 + cut)]


class Part:
    """Accumulate disconnected hard-surface shells in one local mesh."""

    def __init__(self, name, pivot=(0, 0, 0)):
        self.name = name
        self.pivot = Vector(pivot)
        self.verts = []
        self.faces = []
        self.finishes = []

    def vertices(self, points):
        start = len(self.verts)
        self.verts.extend([tuple((Vector(p) - self.pivot) * UNIT) for p in points])
        return list(range(start, len(self.verts)))

    def face(self, finish, indices):
        self.faces.append(tuple(indices))
        self.finishes.append(finish)

    def loft(self, finish, sections, caps=(True, True), loop=False, skip=()):
        # Correct the winding for reflected parts. For a loop the section
        # order itself describes the entire outside, top, inside and bottom.
        rows = [[Vector(p) for p in row] for row in sections]
        first = rows[0]
        n = len(first)
        normal = sum((first[i].cross(first[(i + 1) % n]) for i in range(n)),
                     Vector((0, 0, 0)))
        displacement = sum((end-start for start, end in zip(first, rows[-1])),
                           Vector((0, 0, 0)))
        if not loop and normal.dot(displacement) < 0:
            rows = [row[::-1] for row in rows]
        indices = [self.vertices(row) for row in rows]
        for k in range(len(rows) if loop else len(rows) - 1):
            a, b = indices[k], indices[(k + 1) % len(rows)]
            for i in range(n):
                if i not in skip:
                    j = (i + 1) % n
                    self.face(finish, (a[i], a[j], b[j], b[i]))
        if not loop:
            if caps[0]:
                self.face(finish, reversed(indices[0]))
            if caps[1]:
                self.face(finish, indices[-1])

    def prism(self, finish, axis, low, high, outline):
        # The outline is in YZ, XZ or XY, respectively.
        def section(d):
            if axis == 0:
                return [(d, a, b) for a, b in outline]
            if axis == 1:
                return [(a, d, b) for a, b in outline]
            return [(a, b, d) for a, b in outline]
        self.loft(finish, [section(low), section(high)])

    def box(self, finish, x0, x1, y0, y1, z0, z1):
        self.prism(finish, 2, z0, z1,
                   [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])

    def beam(self, finish, a, b, width, depth, across=X):
        a, b = Vector(a), Vector(b)
        w = (b - a).normalized()
        v = w.cross(across).normalized()
        u = v.cross(w) * (width / 2)
        v *= depth / 2
        self.loft(finish, [[p - u - v, p + u - v, p + u + v, p - u + v]
                           for p in (a, b)])

    def rod(self, finish, a, b, r, n=8, caps=(False, False), end_r=None):
        a, b = Vector(a), Vector(b)
        w = (b - a).normalized()
        u = w.cross(Z if abs(w.z) < 0.9 else X).normalized()
        v = w.cross(u)
        self.loft(finish, [round_section(a, u, v, r, n),
                           round_section(b, u, v, end_r or r, n)], caps)

    def pipe(self, finish, points, r, across, n=8):
        """Mitred, continuous bends in a single plane, ends buried in sockets."""
        points = [Vector(p) for p in points]
        dirs = [(b - a).normalized() for a, b in zip(points, points[1:])]
        sections = []
        for i, p in enumerate(points):
            before, after = dirs[max(i - 1, 0)], dirs[min(i, len(dirs) - 1)]
            w = (before + after).normalized()
            v = w.cross(across) / w.dot(before)
            sections.append(round_section(p, across, v, r, n))
        self.loft(finish, sections, (False, False))

    def annulus(self, finish, z0, z1, inner, outer, count=20):
        sections = [round_section((RING[0], RING[1], h), X, Y, r, count)
                    for h, r in ((z0, outer), (z1, outer),
                                 (z1, inner), (z0, inner))]
        self.loft(finish, sections, loop=True)

    def build(self, root, materials):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        slots = {}
        for finish in self.finishes:
            name = finish[0]
            if name not in slots:
                slots[name] = len(slots)
                mesh.materials.append(materials[name])
        for face, finish in zip(mesh.polygons, self.finishes):
            face.material_index = slots[finish[0]]
            face.use_smooth = False
        tag = mesh.attributes.new("swatch", 'INT', 'FACE')
        tag.data.foreach_set("value", array('i', (FINISHES.index(f)
                                                  for f in self.finishes)))
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = root
        obj.location = self.pivot * UNIT
        print(self.name, sum(len(f) - 2 for f in self.faces), "triangles")
        return obj


def wheel(part, centre, axis):
    # On the spare the same local axle points towards the rear of the car.
    origin = Vector(centre)
    u, v = Z.cross(axis), Z

    def section(depth, radius, steps):
        return round_section(origin + axis * depth, u, v, radius, steps)

    profile = [(-60, 104), (-47, 129), (47, 129),
               (60, 109), (62, 86), (53, 74)]
    part.loft(D, [section(d, r, 20) for d, r in profile])
    # The bottom of each lug is inside the carcass. One edge of every
    # second block ends on an exact angular division, including -Z.
    for i in range(20):
        def end(side, offset):
            a = (i + offset) * TAU / 20
            b = a + 0.68 * TAU / 20
            return [origin + axis * (side * width) +
                    (u * cos(t) + v * sin(t)) * r
                    for t, r, width in ((a, 122, 55), (a, 140, 47),
                                        (b, 140, 47), (b, 122, 55))]
        skew = 0.21
        part.loft(RUBBER, [end(-1, skew if i % 2 else 0),
                           end(1, 0 if i % 2 else skew)], skip=(3,))
    part.loft(OCHRE, [section(d, r, 16) for d, r in
                       ((52, 77), (61, 77), (61, 66), (55, 59))],
              caps=(False, True))
    part.loft(M, [section(54, 27, 12), section(62, 23, 12)], (False, True))
    for i in range(6):
        a = i * TAU / 6
        spoke = u * cos(a) + v * sin(a)
        for radial, radius, finish in ((49, 9, INSET), (32, 4.2, STEEL)):
            p = origin + axis * 55.6 + spoke * radial
            part.face(finish, part.vertices(round_section(p, u, v, radius, 6)))


def running_gear(h, wheels):
    h.prism(D, 0, -178, 178, [(-547, 163), (-477, 113), (418, 113),
                              (507, 158), (507, 192), (-547, 192)])
    for s in (-1, 1):
        h.box(M, s*121, s*147, -579, 530, 116, 156)
    for y, direction in ((-391, 1), (339, -1)):
        h.rod(D, (-225, y, 140), (225, y, 140), 22)
        h.rod(M, (-44, y, 140), (44, y, 140), 39, 8, (True, True))
        for s in (-1, 1):
            wheel(wheels, (s*263, y, 140), s*X)
            h.beam(M, (s*128, y + direction*184, 126), (s*212, y, 136),
                   23, 16)
            h.rod(STEEL, (s*204, y, 135), (s*175, y + direction*79, 249),
                  8, 6)
            h.rod(D, (s*191, y + direction*36, 187),
                  (s*175, y + direction*79, 249), 14, 6, (True, False))
    wheel(wheels, (0, 588, 278), Y)
    h.box(M, -54, 54, 505, 550, 205, 321)


def body(h):
    # Low centre tub. A dark footwell is visible between the two seats.
    h.box(OCHRE, -238, 238, -204, 173, 143, 174)
    h.box(D, -220, 220, -186, 164, 170, 181)
    h.box(P, -201, 201, 161, 517, 170, 303)
    h.box(PALE, -240, 240, 167, 516, 289, 312)
    h.box(OCHRE, -218, 218, 147, 173, 181, 312)
    h.box(P, -249, 249, 507, 535, 139, 178)
    h.box(OCHRE, -243, 243, 501, 521, 178, 256)

    # The bonnet narrows towards the grille. A small reveal separates the
    # tintable panel from the painted shoulder along either side.
    def hood(y, half_width):
        top = 300 + 0.05 * (y + 562)
        return [(x, y, z) for x, z in
                [(-193, 166), (193, 166), (193, top - 25),
                 (half_width, top - 13), (half_width - 12, top),
                 (12 - half_width, top), (-half_width, top - 13),
                 (-193, top - 25)]]
    h.loft(P, [hood(-562, 205), hood(-192, 226)])
    bonnet = [(-144, -536), (144, -536), (160, -521), (181, -251),
              (171, -239), (-171, -239), (-181, -251), (-160, -521)]
    h.loft(T, [[(x, y, z + 0.05 * (y + 562)) for x, y in bonnet]
               for z in (298, 305)])
    h.box(PALE, -224, 224, -227, -185, 294, 322)
    for s in (-1, 1):
        # Long folded wheel arches with a narrow outer return and mudguards.
        for y in (-391, 339):
            arch = [(-181, 202), (-146, 268), (-96, 303), (98, 303),
                    (153, 253), (181, 199), (159, 191), (132, 241),
                    (87, 284), (-87, 284), (-131, 252), (-159, 193)]
            h.prism(P, 0, s*189, s*318, [(y + a, z) for a, z in arch])
            h.beam(D, (s*259, y + 165, 208), (s*259, y + 182, 100),
                   106, 10)
            h.box(PALE, s*296, s*316, y - 88, y + 90, 302, 308)
            for dy in (-71, 71):
                h.rod(STEEL, (s*317, y+dy, 294), (s*321, y+dy, 294),
                      4.5, 6, (False, True))
        h.box(P, s*218, s*246, -216, 166, 145, 202)
        h.box(OCHRE, s*206, s*232, -210, 165, 184, 249)
        h.box(D, s*223, s*302, -196, 143, 123, 139)
        h.box(P, s*287, s*303, -197, 144, 126, 147)
        for x in (255, 273):
            h.box(STEEL, s*x, s*(x+5), -173, 118, 138, 143)
        # Slight inward rake on the upper edge of the half doors.
        door = [(-167, 184), (120, 184), (139, 202), (139, 255),
                (-145, 255), (-167, 235)]
        h.loft(T, [[(s * (x - (z-184)*0.20), y, z) for y, z in door]
                   for x in (229, 250)])
        h.box(PALE, s*216, s*241, -153, 148, 254, 264)
        h.box(M, s*238, s*246, 62, 113, 237, 247)
        for y in (-141, 114):
            h.rod(STEEL, (s*242, y, 200), (s*251, y, 200), 5, 6, (False, True))
        h.box(P, s*206, s*232, -215, -166, 178, 313)
        h.box(P, s*209, s*238, 141, 178, 175, 312)
        h.box(P, s*214, s*237, 177, 512, 310, 335)
        h.box(M, s*152, s*218, 520, 529, 199, 229)
        h.box(G, s*161, s*210, 527, 533, 206, 222)
        for y in (-494, -282):
            z = 300 + 0.05 * (y + 562)
            h.box(M, s*171, s*193, y-6, y+6, z-2, z+5)
        # Recessed vents at the back of the bonnet.
        for y in (-310, -295, -280):
            z = 305 + 0.05 * (y + 562)
            h.box(D, s*77, s*139, y-3, y+3, z-2, z+1.3)


def nose(h):
    h.prism(P, 1, -579, -541, clipped_rect(-272, 272, 176, 293, 20))
    h.box(INSET, -136, 136, -585, -576, 192, 284)
    for z in (201, 218, 235, 252, 269):
        h.box(M, -133, 133, -591, -582, z, z+6)
    h.box(P, -8, 8, -596, -585, 185, 287)
    h.prism(OCHRE, 2, 135, 181, [(-289, -590), (-258, -619),
                                (258, -619), (289, -590),
                                (289, -562), (-289, -562)])
    h.beam(M, (0, -607, 142), (0, -500, 101), 289, 13)
    for s in (-1, 1):
        x = s*203
        h.rod(M, (x, -576, 243), (x, -588, 243), 43, 10, (False, True))
        h.rod(LENS, (x, -587, 243), (x, -593, 243), 33, 10, (False, True))
        for dx in (-18, 18):
            h.box(OCHRE, x+dx-3, x+dx+3, -602, -576, 201, 284)
        h.box(P, x-46, x+46, -606, -599, 239, 247)
        h.box(M, s*175, s*211, -633, -594, 140, 160)
        h.beam(OCHRE, (s*117, -601, 151), (s*117, -639, 280), 16, 16)
    h.pipe(M, [(-265, -590, 161), (-265, -639, 161),
               (265, -639, 161), (265, -590, 161)], 10, Z)
    h.pipe(P, [(-117, -639, 157), (-117, -639, 276), (-93, -639, 300),
               (93, -639, 300), (117, -639, 276), (117, -639, 157)],
           11, Y)


def crew_area(h):
    h.box(OCHRE, -201, 201, -188, -131, 233, 300)
    h.box(D, -195, 195, -188, -129, 285, 305)
    h.box(M, -166, -38, -133, -122, 247, 283)
    h.box(M, -31, 31, -121, 127, 178, 221)
    h.rod(M, (0, -49, 216), (0, -30, 270), 5, 6)
    h.box(D, -10, 10, -40, -20, 264, 279)
    for s in (-1, 1):
        x = s*114
        h.prism(OLIVE, 2, 180, 220, clipped_rect(x-68, x+68, -95, 46, 15))
        h.prism(C, 0, x-64, x+64,
                [(12, 207), (49, 207), (77, 320), (69, 334),
                 (40, 334), (32, 319)])
        h.box(WEB, x-28, x+28, 51, 68, 326, 355)
        h.prism(OLIVE, 1, 44, 80, clipped_rect(x-45, x+45, 343, 384, 8))
        for dx in (-55, 55):
            h.beam(OLIVE, (x+dx, 11, 216), (x+dx, 33, 319), 17, 17)
        h.beam(WEB, (x+s*29, 38, 328), (x+s*15, 7, 219), 12, 6)

    # A light, open steering hoop against the dashboard.
    centre = Vector((-112, -94, 295))
    axis = Vector((0, 0.74, 0.67)).normalized()
    up = axis.cross(X)
    h.rod(M, centre - 76*axis, centre, 11)
    h.loft(D, [round_section(centre + d*axis, X, up, r, 12)
               for d, r in ((-4, 46), (4, 46), (4, 37), (-4, 37))], loop=True)
    h.beam(M, centre - 43*X, centre + 43*X, 10, 8, axis)
    h.beam(M, centre, centre + 42*up, 9, 7)

    # Two panes, one flat folding frame. The narrow side mirrors remain
    # inboard of the tyre sidewalls.
    h.box(OCHRE, -222, 222, -218, -193, 316, 332)
    h.box(PALE, -221, 221, -183, -165, 419, 433)
    h.beam(P, (0, -205, 326), (0, -174, 427), 9, 11)
    for s in (-1, 1):
        h.beam(G, (s*106, -205, 326), (s*106, -174, 427), 204, 5)
        h.beam(P, (s*213, -205, 321), (s*213, -174, 427), 16, 17)
        h.rod(M, (s*150, -216, 324), (s*205, -216, 324), 9, 6, (True, True))
        h.beam(D, (s*170, -210, 331), (s*47, -199, 362), 5, 5, Y)
        h.rod(M, (s*213, -193, 354), (s*272, -185, 383), 5, 6)
        h.box(P, s*263, s*297, -196, -180, 367, 420)
        h.box(G, s*267, s*293, -181, -177, 372, 415)


def cage(h):
    for foot_y, top_y, base_z in ((-182, -123, 288), (174, 191, 300)):
        h.pipe(P, [(-216, foot_y, base_z), (-216, top_y, 413),
                   (-190, top_y, 441), (190, top_y, 441),
                   (216, top_y, 413), (216, foot_y, base_z)], 11, Y)
        for s in (-1, 1):
            h.box(OCHRE, s*199, s*232, foot_y-14, foot_y+14, base_z-6, base_z+20)
    for s in (-1, 1):
        h.rod(PALE, (s*190, -123, 441), (s*190, 191, 441), 11)
        h.rod(P, (s*215, 189, 414), (s*224, 395, 325), 10)
        h.rod(P, (s*92, -123, 439), (s*92, 191, 439), 8)
        h.rod(OCHRE, (s*216, -156, 342), (s*196, -60, 440), 7, 6)
    h.rod(OCHRE, (-216, 181, 357), (216, 181, 357), 8)
    h.annulus(M, 441, RING[2], 107, 135)


def stowage(h):
    # Two pressed cans in a shallow carrier. Leave daylight under the handles.
    h.box(OCHRE, -210, -101, 315, 506, 310, 329)
    for y in (364, 456):
        h.prism(OLIVE, 1, y-40, y+40,
                [(-204, 326), (-108, 326), (-108, 414),
                 (-124, 431), (-190, 431), (-204, 420)])
        h.rod(M, (-185, y, 429), (-185, y, 440), 11, 8, (False, True))
        for x in (-163, -127):
            h.box(C, x-5, x+5, y-9, y+9, 428, 448)
        h.box(C, -168, -122, y-9, y+9, 447, 456)
        h.box(WEB, -208, -104, y-43, y+43, 373, 385)
        for x in (-187, -130):
            h.box(C, x-4, x+4, y+39, y+43, 338, 412)

    # Lipped cases with recessed lids, bands and paired catches.
    for x, half, z, finish in ((-25, 64, 394, OCHRE), (124, 74, 382, P)):
        h.box(finish, x-half, x+half, 323, 497, 312, z-10)
        h.prism(finish, 2, z-12, z,
                clipped_rect(x-half-3, x+half+3, 320, 500, 7))
        h.box(OCHRE, x-half+14, x+half-14, 336, 484, z-2, z+2)
        for y in (357, 462):
            h.box(M, x-half-4, x+half+4, y-5, y+5, 315, z+5)
            h.box(STEEL, x+half+2, x+half+9, y-9, y+9, z-27, z-7)

    # Slightly sagging transverse canvas roll. The seams, compressed
    # sections and straps are actual geometry even in the flat export.
    stations = [(-190, 35, 358), (-174, 45, 358), (-116, 43, 357),
                (-102, 40, 357), (-82, 44, 356), (1, 48, 357),
                (91, 44, 355), (110, 40, 355), (126, 44, 355),
                (174, 46, 358), (187, 36, 358)]
    h.loft(KHAKI, [round_section((x, 256, z), Y, Z, r, 9)
                   for x, r, z in stations])
    for x, z in ((-105, 357), (111, 355)):
        h.rod(WEB, (x-10, 256, z), (x+10, 256, z), 44, 9, (True, True))
        h.box(M, x-12, x+12, 241, 261, z+41, z+46)
    for s in (-1, 1):
        # Soft panniers occupy the outer ledges above the rear wheel arches.
        y = 333 + s*17
        bag = []
        for height, left, right, half, shift in (
                (305, 242, 303, 59, 0), (325, 236, 311, 67, 0),
                (373, 239, 307, 62, 3), (388, 242, 290, 54, 7)):
            bag.append([(s*x, p, height) for x, p in
                        clipped_rect(left, right, y+shift-half, y+shift+half, 11)])
        h.loft(C if s == 1 else OLIVE, bag)
        h.prism(KHAKI, 1, y-51, y+65,
                [(s*241, 386), (s*288, 386), (s*306, 369),
                 (s*310, 349), (s*317, 351), (s*313, 376),
                 (s*292, 394), (s*241, 394)])
        for offset in (-28, 37):
            a = y + offset
            h.box(WEB, s*238, s*301, a-6, a+6, 391, 397)
            h.beam(WEB, (s*298, a, 395), (s*316, a, 374), 12, 5, Y)
            h.beam(WEB, (s*316, a, 375), (s*313, a, 325), 12, 5, Y)
            h.box(M, s*310, s*319, a-9, a+9, 333, 344)
    h.rod(M, (223, 464, 331), (223, 464, 360), 12, 8, (False, True))
    h.rod(D, (223, 464, 357), (223, 489, 547), 3.8, 6, (False, True), 1.8)
    h.box(D, 220, 226, 486, 492, 543, 550)


def turret(t):
    # Everything above the fixed bearing turns about the centre of the ring.
    t.annulus(PALE, RING[2], 463, 107, 132)
    t.box(OCHRE, -120, 120, 19, 61, 455, 466)
    t.rod(M, (0, 40, 464), (0, 40, 495), 29, 10, (False, True))
    for s in (-1, 1):
        t.prism(OCHRE, 0, s*28, s*39, [(10, 473), (62, 473), (64, 506),
                                       (53, 518), (20, 518), (10, 508)])
        t.rod(STEEL, (s*36, 38, 500), (s*45, 38, 500), 10, 8, (False, True))
    # A single solid silhouette, with chunky steps that survive the game view.
    t.prism(M, 1, -56, 126, clipped_rect(-30, 30, 483, 532, 6))
    t.box(D, -25, 25, 125, 158, 490, 522)
    t.box(STEEL, -23, 23, -45, 100, 528, 537)
    t.box(D, -11, 11, 60, 89, 536, 550)
    t.box(M, -10, 10, -43, -30, 534, 547)
    t.rod(M, (-49, 148, 506), (49, 148, 506), 6, 6)
    for s in (-1, 1):
        t.rod(D, (s*47, 148, 488), (s*47, 148, 525), 8, 6, (True, True))
    profile = [(-48, 22), (-153, 22), (-166, 17), (-254, 17), (-269, 12),
               (-490, 10), (-494, 15), (-537, 15), (-543, 12)]
    t.loft(D, [round_section((0, y, 507), X, Z, r, 10) for y, r in profile],
           caps=(False, True))
    for y, r in ((-116, 24), (-237, 19), (-479, 13)):
        t.rod(STEEL, (0, y, 507), (0, y-10, 507), r, 10, (True, True))
    t.rod(INSET, (0, -542, 507), (0, -544, 507), 8, 8, (False, True))
    # Swept shield cheeks leave the sight line and centre of the ring open.
    for s in (-1, 1):
        t.loft(P, [[(s*x, y + 0.28*(x-25), z) for x, z in
                    [(24, 465), (99, 465), (114, 481), (114, 519),
                     (95, 541), (32, 541), (24, 534)]]
                   for y in (-83, -74)])
        t.beam(OCHRE, (s*65, -68, 467), (s*64, 34, 465), 13, 12)
        for x in (39, 89):
            y = -83 + 0.28*(x-25)
            t.rod(M, (s*x, y+3, 481), (s*x, y-4, 481), 5, 6, (False, True))
    t.box(OLIVE, -104, -44, -26, 73, 471, 517)
    t.box(OCHRE, -109, -41, -30, 77, 515, 524)
    t.box(M, -90, -63, 17, 29, 523, 529)
    t.box(M, -52, -28, -17, 7, 496, 512)


def select_parts(parts):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]


def smart_uv(parts):
    # Multi-object edit mode gives all three meshes a single island packing.
    select_parts(parts)
    for ob in parts:
        ob.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='SELECT')
        result = bpy.ops.uv.smart_project(angle_limit=radians(52),
                                          margin_method='FRACTION',
                                          island_margin=0.0026,
                                          correct_aspect=False)
        if 'FINISHED' not in result:
            raise RuntimeError("Smart UV Project cancelled")
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()


def rasterize(ob, pixels, filled):
    """CPU base-colour bake. Measure wear from real creases in tile space."""
    mesh = ob.data
    mesh.calc_loop_triangles()
    uv = mesh.uv_layers.active.uv
    swatches = mesh.attributes["swatch"].data
    positions = [v.co + ob.location for v in mesh.vertices]
    normals = [p.normal.copy() for p in mesh.polygons]
    edges = {}
    for poly in mesh.polygons:
        for key in poly.edge_keys:
            edges.setdefault(key, []).append(poly.index)
    sharp = {key for key, fs in edges.items()
             if len(fs) != 2 or normals[fs[0]].dot(normals[fs[1]]) < 0.82}
    coverage = duplicates = 0
    for tri in mesh.loop_triangles:
        face = tri.polygon_index
        name, (red, green, blue) = FINISHES[swatches[face].value]
        indices = tuple(tri.vertices)
        a, b, c = [positions[i] for i in indices]
        double_area = (b-a).cross(c-a).length
        if double_area < 1e-12:
            continue
        wear_width = 0.006 if name in ("Paint", "Canvas") else 0.0035
        # The distance to an opposite edge is a barycentric coordinate
        # times the triangle's altitude. Ignore internal tessellation edges.
        heights = []
        for j in range(3):
            p, q = indices[(j+1) % 3], indices[(j+2) % 3]
            if (min(p, q), max(p, q)) in sharp:
                heights.append(double_area / ((positions[p]-positions[q]).length
                                               * wear_width))
            else:
                heights.append(0.0)
        ha, hb, hc = heights
        (ax, ay), (bx, by), (cx, cy) = [
            tuple(float(f) * ATLAS - 0.5 for f in uv[i].vector) for i in tri.loops]
        determinant = (by-cy)*(ax-cx) + (cx-bx)*(ay-cy)
        if abs(determinant) < 1e-9:
            continue
        left = max(0, math.ceil(min(ax, bx, cx)))
        right = min(ATLAS-1, math.floor(max(ax, bx, cx)))
        bottom = max(0, math.ceil(min(ay, by, cy)))
        top = min(ATLAS-1, math.floor(max(ay, by, cy)))
        dax, day = (by-cy)/determinant, (cx-bx)/determinant
        dbx, dby = (cy-ay)/determinant, (ax-cx)/determinant
        nz = normals[face].z
        light = 0.98 + 0.055*max(0, nz) + 0.14*min(0, nz)
        wear = 0.16 if name == "Paint" else 0.10
        for y in range(bottom, top+1):
            base_a = day*(y-cy)
            base_b = dby*(y-cy)
            for x in range(left, right+1):
                wa = dax*(x-cx) + base_a
                wb = dbx*(x-cx) + base_b
                wc = 1.0-wa-wb
                if min(wa, wb, wc) < -1e-6:
                    continue
                k = y*ATLAS+x
                coverage += 1
                duplicates += filled[k]
                filled[k] = 1
                z = wa*a.z + wb*b.z + wc*c.z
                edge = 1.0 - min(1.0, wa*ha if ha else 1.0,
                                 wb*hb if hb else 1.0, wc*hc if hc else 1.0)
                grain = (((k*1664525 + 1013904223) >> 15) & 255)/255.0 - 0.5
                dust = 0.24 * max(0.0, 1.0 - z/0.31) ** 1.45
                shade = light * (1.0 - wear*edge*edge + 0.031*grain)
                f = shade*(1.0-dust)/255.0
                k *= 4
                pixels[k] = red*f + dust*0.715
                pixels[k+1] = green*f + dust*0.616
                pixels[k+2] = blue*f + dust*0.462
    if coverage == 0 or duplicates > 0.025*coverage:
        raise RuntimeError("Missing or overlapping UVs on " + ob.name)


def bleed(pixels, filled):
    # Extrude the border of each island for filtering and JPEG compression.
    count = ATLAS*ATLAS
    for layer in range(1, 6):
        for k in range(count):
            if filled[k]:
                continue
            if k >= ATLAS and filled[k-ATLAS] == layer:
                src = k-ATLAS
            elif k+ATLAS < count and filled[k+ATLAS] == layer:
                src = k+ATLAS
            elif k % ATLAS and filled[k-1] == layer:
                src = k-1
            elif k % ATLAS != ATLAS-1 and filled[k+1] == layer:
                src = k+1
            else:
                continue
            pixels[4*k:4*k+3] = pixels[4*src:4*src+3]
            filled[k] = layer+1


def bake(parts, materials):
    smart_uv(parts)
    # The byte image is sRGB. Pack in memory and let the glTF exporter
    # encode the single shared image as JPEG. No source image file is needed.
    pixels = array('f', (0.48, 0.44, 0.35, 1.0)) * (ATLAS*ATLAS)
    filled = bytearray(ATLAS*ATLAS)
    for ob in parts:
        rasterize(ob, pixels, filled)
    bleed(pixels, filled)
    image = bpy.data.images.new("Patrol finish", width=ATLAS, height=ATLAS,
                                alpha=False, float_buffer=False)
    image.colorspace_settings.name = 'sRGB'
    image.pixels.foreach_set(pixels)
    image.update()
    image.pack()
    for name, mat in materials.items():
        if name == "TeamColor":
            continue
        tree = mat.node_tree
        node = tree.nodes.new("ShaderNodeTexImage")
        node.location = (-360, 40)
        node.image = image
        tree.links.new(node.outputs["Color"], tree.nodes["Finish"].inputs["Base Color"])


def use_flat(parts, materials):
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for mat in materials.values():
        tree = mat.node_tree
        for node in list(tree.nodes):
            if node.type == 'TEX_IMAGE':
                tree.nodes.remove(node)
    for ob in parts:
        layers = ob.data.uv_layers
        while len(layers):
            layers.remove(layers[0])


def export_glb(root, parts):
    select_parts(parts)
    root.select_set(True)
    bpy.context.view_layer.update()
    options = dict(
        filepath=GLB, check_existing=False, export_format='GLB',
        use_selection=True, export_yup=True, export_apply=True,
        export_materials='EXPORT', export_texcoords=True, export_normals=True,
        export_image_format='JPEG', export_keep_originals=False,
        export_cameras=False, export_lights=False, export_animations=False,
    )
    properties = bpy.ops.export_scene.gltf.get_rna_type().properties
    if "export_jpeg_quality" in properties:
        options["export_jpeg_quality"] = 94
    if "export_image_quality" in properties:
        options["export_image_quality"] = 94
    if 'FINISHED' not in bpy.ops.export_scene.gltf(**options):
        raise RuntimeError("glTF export cancelled")


def require(condition, message):
    if not condition:
        raise ValueError("GLB validation failed: " + message)


def read_glb():
    size = os.path.getsize(GLB)
    with open(GLB, 'rb') as stream:
        magic, version, declared = struct.unpack("<4sII", stream.read(12))
        require(magic == b"glTF" and version == 2 and declared == size,
                "invalid binary glTF header")
        length, kind = struct.unpack("<I4s", stream.read(8))
        require(kind == b"JSON" and length % 4 == 0 and length <= size-20,
                "invalid JSON chunk")
        doc = json.loads(stream.read(length).decode("utf-8"))
        length, kind = struct.unpack("<I4s", stream.read(8))
        require(kind == b"BIN\x00" and length + stream.tell() == size,
                "missing or truncated binary chunk")
    return doc, size


def local_matrix(node):
    if "matrix" in node:
        m = node["matrix"]
        return Matrix([m[i:i+4] for i in range(0, 16, 4)]).transposed()
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    return Matrix.LocRotScale(Vector(node.get("translation", (0, 0, 0))),
                              Quaternion((w, x, y, z)),
                              Vector(node.get("scale", (1, 1, 1))))


def check_glb(doc, size, textured):
    expected = {ROOT, "Hull", "Wheels", "Turret"}
    nodes = doc["nodes"]
    by_name = {n.get("name"): i for i, n in enumerate(nodes)}
    require(len(nodes) == 4 and set(by_name) == expected,
            "unexpected nodes " + repr(list(by_name)))
    root_id = by_name[ROOT]
    root = nodes[root_id]
    require(len(doc["scenes"]) == 1 and doc["scenes"][0]["nodes"] == [root_id],
            "expected one scene with the car as its only root")
    children = root.get("children", [])
    require("mesh" not in root and len(children) == 3 and
            set(children) == set(range(4)) - {root_id}, "wrong root hierarchy")
    require(len(doc["meshes"]) == 3 and
            {nodes[i].get("mesh") for i in children} == {0, 1, 2},
            "expected three distinct meshes")
    require(not doc.get("animations") and not doc.get("cameras") and
            "KHR_lights_punctual" not in doc.get("extensions", {}),
            "unexpected animation, camera or light")
    material_names = [mat.get("name") for mat in doc["materials"]]
    require(len(material_names) == 6 and set(material_names) == {f[0] for f in SURFACES},
            "unexpected materials " + repr(material_names))
    team = doc["materials"][material_names.index("TeamColor")]["pbrMetallicRoughness"]
    require("baseColorTexture" not in team and
            all(abs(c-linear(128)) < 0.005 for c in team["baseColorFactor"][:3]),
            "TeamColor must be neutral mid-grey and directly tintable")
    require(size < 3_000_000, "file size is %d bytes" % size)
    images = doc.get("images", [])
    if textured:
        require(len(images) == 1 and images[0].get("mimeType") == "image/jpeg"
                and "bufferView" in images[0] and "uri" not in images[0],
                "expected one embedded JPEG")
        for material in doc["materials"]:
            if material["name"] != "TeamColor":
                tex = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
                require(doc["textures"][tex].get("source") == 0,
                        "base colours must share the atlas")
    else:
        require(not images, "unexpected image in the flat export")

    root_matrix = local_matrix(root)
    require(root_matrix.translation.length < 1e-5, "root must be at the origin")
    triangles = 0
    used = set()
    bounds = {}
    for i in children:
        node = nodes[i]
        name = node["name"]
        require(not node.get("children"), name + " has unexpected children")
        world = root_matrix @ local_matrix(node)
        pivot = Vector((RING[0], RING[2], -RING[1])) * UNIT if name == "Turret" else Vector((0, 0, 0))
        require((world.translation-pivot).length < 1e-5, name + " pivot moved")
        corners = []
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            require(prim.get("mode", 4) == 4, "non-triangle primitive")
            mat = material_names[prim["material"]]
            require(mat != "TeamColor" or name == "Hull", "misplaced TeamColor")
            used.add(mat)
            attrs = prim["attributes"]
            if textured and mat != "TeamColor":
                require("TEXCOORD_0" in attrs, name + " is missing UVs")
            pos = doc["accessors"][attrs["POSITION"]]
            count = doc["accessors"][prim["indices"]]["count"] if "indices" in prim else pos["count"]
            require(count > 0 and count % 3 == 0, "incomplete primitive")
            triangles += count // 3
            # glTF accessor bounds are local to this primitive. Transform
            # every corner through both nodes, including the turret offset.
            limits = list(zip(pos["min"], pos["max"]))
            corners.extend(world @ Vector((x, y, z)) for x in limits[0]
                           for y in limits[1] for z in limits[2])
        bounds[name] = [(min(p[j] for p in corners), max(p[j] for p in corners))
                        for j in range(3)]
    require(used == set(material_names), "unused material")
    require(3000 <= triangles <= 9000, "triangle count %d" % triangles)
    lo = [min(b[j][0] for b in bounds.values()) for j in range(3)]
    hi = [max(b[j][1] for b in bounds.values()) for j in range(3)]
    width, height, length = [b-a for a, b in zip(lo, hi)]
    for label, value, target in (("length", length, 1.30), ("width", width, 0.65),
                                 ("height", height, 0.55)):
        require(abs(value-target) <= 0.01, "%s is %.6f" % (label, value))
    require(height <= 0.65 and abs(lo[1]) < 1e-5 and abs(bounds["Wheels"][1][0]) < 1e-5,
            "height cap or ground contact")
    require(all(abs(hi[j]+lo[j]) < 2e-5 for j in (0, 2)),
            "footprint is off centre")
    require(bounds["Turret"][2][1] > 0.50 and bounds["Hull"][2][1] > 0.64
            and bounds["Wheels"][2][0] < -0.64, "forward must be glTF +Z")
    print("GLB verified: %d triangles, %d bytes, L/W/H %.4f / %.4f / %.4f, %s" %
          (triangles, size, length, width, height, "JPEG" if textured else "flat"))


def save_car(root, parts, materials):
    try:
        bake(parts, materials)
        export_glb(root, parts)
        check_glb(*read_glb(), textured=True)
    except Exception as exc:
        # Retry even when the exporter itself cannot encode the packed image.
        # Geometry, node, size and material failures still raise on this pass.
        print("Textured pass failed (%r). Retrying with flat colours." % exc)
        use_flat(parts, materials)
        export_glb(root, parts)
        check_glb(*read_glb(), textured=False)


def add_stage(scene):
    # All staging happens after the GLB is closed and checked.
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.filepath = PREVIEW
    scene.render.use_file_extension = True
    world = bpy.data.worlds.new("Desert daylight")
    scene.world = world
    tree = node_tree(world)
    background = tree.nodes.new("ShaderNodeBackground")
    background.inputs["Color"].default_value = (0.78, 0.86, 1.0, 1)
    background.inputs["Strength"].default_value = 0.46
    output = tree.nodes.new("ShaderNodeOutputWorld")
    tree.links.new(background.outputs[0], output.inputs["Surface"])

    def place(name, data):
        ob = bpy.data.objects.new(name, data)
        scene.collection.objects.link(ob)
        return ob

    sun = place("Sun", bpy.data.lights.new("Noon sun", 'SUN'))
    sun.data.color = (1, 0.876, 0.715)
    sun.data.energy = 2.65
    sun.data.angle = radians(9)
    if hasattr(sun.data, "use_shadow_jitter"):
        sun.data.use_shadow_jitter = True
    sun.rotation_euler = Vector((-0.48, 0.55, -1.31)).to_track_quat('-Z', 'Y').to_euler()
    fill = place("Sky fill", bpy.data.lights.new("Sky fill", 'AREA'))
    fill.location = (-1.1, 1.6, 2.0)
    fill.rotation_euler = (-fill.location).to_track_quat('-Z', 'Y').to_euler()
    fill.data.size = 2.5
    fill.data.energy = 17
    fill.data.color = (0.86, 0.92, 1.0)

    ground_mesh = bpy.data.meshes.new("Sand")
    ground_mesh.from_pydata([(-40, -40, 0), (40, -40, 0),
                             (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
    ground_mesh.update()
    ground = place("Ground", ground_mesh)
    ground.location.z = -0.0003
    sand = bpy.data.materials.new("Preview sand")
    ground_mesh.materials.append(sand)
    tree = node_tree(sand)
    new, link = tree.nodes.new, tree.links.new
    coords = new("ShaderNodeTexCoord").outputs["Object"]
    noise = new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 36
    noise.inputs["Detail"].default_value = 3.0
    link(coords, noise.inputs["Vector"])
    shade = new("ShaderNodeValToRGB")
    shade.color_ramp.elements[0].color = (0.47, 0.347, 0.205, 1)
    shade.color_ramp.elements[1].color = (0.72, 0.57, 0.35, 1)
    link(noise.outputs["Fac"], shade.inputs[0])
    # Soft occlusion below the low chassis complements the direct shadows.
    ellipse = new("ShaderNodeVectorMath")
    ellipse.operation = 'MULTIPLY'
    ellipse.inputs[1].default_value = (2.35, 1.4, 1.0)
    link(coords, ellipse.inputs[0])
    distance = new("ShaderNodeVectorMath")
    distance.operation = 'LENGTH'
    link(ellipse.outputs[0], distance.inputs[0])
    falloff = new("ShaderNodeValToRGB")
    falloff.color_ramp.elements[0].position = 0.42
    falloff.color_ramp.elements[0].color = (0.4, 0.4, 0.4, 1)
    falloff.color_ramp.interpolation = 'EASE'
    link(distance.outputs["Value"], falloff.inputs[0])
    tone = new("ShaderNodeVectorMath")
    tone.operation = 'MULTIPLY'
    link(shade.outputs["Color"], tone.inputs[0])
    link(falloff.outputs["Color"], tone.inputs[1])
    shader = new("ShaderNodeBsdfPrincipled")
    shader.inputs["Roughness"].default_value = 0.97
    link(tone.outputs[0], shader.inputs["Base Color"])
    output = new("ShaderNodeOutputMaterial")
    link(shader.outputs[0], output.inputs["Surface"])
    camera = place("Preview camera", bpy.data.cameras.new("Ortho"))
    camera.data.type = 'ORTHO'
    camera.data.clip_start = 0.01
    camera.data.clip_end = 90.0
    scene.camera = camera
    return camera, sun, fill, ground


def preview(parts):
    scene = bpy.context.scene
    camera, sun, fill, ground = add_stage(scene)
    bpy.context.view_layer.update()
    points = [ob.matrix_world @ v.co for ob in parts for v in ob.data.vertices]
    result = array('f', [0.0]) * (1024*512*4)
    for panel, (azimuth, elevation) in enumerate(((38, 50), (90, 3))):
        az, el = radians(azimuth), radians(elevation)
        toward_camera = Vector((sin(az)*cos(el), -cos(az)*cos(el), sin(el)))
        rotation = (-toward_camera).to_track_quat('-Z', 'Y')
        camera.rotation_mode = 'QUATERNION'
        camera.rotation_quaternion = rotation
        centre = Vector((0, 0, 0))
        extent = 0
        for axis in (rotation @ X, rotation @ Y):
            projected = [p.dot(axis) for p in points]
            lo, hi = min(projected), max(projected)
            centre += axis * ((lo+hi)/2)
            extent = max(extent, hi-lo)
        camera.location = centre + toward_camera * 4.5
        camera.data.ortho_scale = extent * 1.17
        bpy.context.view_layer.update()
        # Reuse the requested output path as the staging buffer. Loading the
        # display-referred PNG also avoids depending on Render Result pixels
        # being available to Python in a background Eevee session.
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("Eevee preview cancelled")
        frame = bpy.data.images.load(PREVIEW, check_existing=False)
        if tuple(frame.size) != (512, 512):
            raise RuntimeError("Unexpected preview panel size")
        rgba = array('f', [0.0]) * (512*512*4)
        frame.pixels.foreach_get(rgba)
        bpy.data.images.remove(frame)
        row = 512*4
        for y in range(512):
            offset = (2*y + panel)*row
            result[offset:offset+row] = rgba[y*row:(y+1)*row]
    combined = bpy.data.images.new("Patrol preview", width=1024, height=512,
                                   alpha=False, float_buffer=False)
    combined.file_format = 'PNG'
    combined.filepath_raw = PREVIEW
    combined.pixels.foreach_set(result)
    combined.update()
    combined.save()
    with open(PREVIEW, 'rb') as stream:
        header = stream.read(24)
        if header[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", header[16:24]) != (1024, 512):
            raise RuntimeError("Could not save the two-panel PNG")
    sand = ground.data.materials[0]
    scene.camera = None
    for ob in (camera, sun, fill, ground):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.materials.remove(sand, do_unlink=True)
    print("Preview saved:", PREVIEW)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    root = bpy.data.objects.new(ROOT, None)
    scene.collection.objects.link(root)
    root.empty_display_size = 0.1
    materials = make_materials()
    h, w, t = Part("Hull"), Part("Wheels"), Part("Turret", RING)
    running_gear(h, w)
    body(h)
    nose(h)
    crew_area(h)
    cage(h)
    stowage(h)
    turret(t)
    parts = [part.build(root, materials) for part in (h, w, t)]
    bpy.context.view_layer.update()
    save_car(root, parts, materials)
    preview(parts)


if __name__ == "__main__":
    main()
