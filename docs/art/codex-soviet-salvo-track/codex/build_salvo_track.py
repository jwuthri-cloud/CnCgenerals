"""Build the Salvo Track, check the binary export and make a two-view proof.

Run in Blender 5.3.1 with factory settings. All dimensions are in tiles.
"""

import json
import math
import os
import random
import struct
import tempfile
import traceback
from array import array
from contextlib import contextmanager
from math import cos, sin, pi

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "salvo-track.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "SovietSalvoTrack"
ZERO = (0.0, 0.0, 0.0)
PIVOT = (0.0, 0.310, 0.286)
PIVOTS = {"Hull": ZERO, "Tracks": ZERO, "Turret": PIVOT}
SIDES = (-1, 1)
TILT = math.radians(18.0)
C, S = cos(TILT), sin(TILT)

# Material, fallback sRGB, roughness, metalness. The atlas refines the first
# five colours. The tint material keeps a constant neutral glTF factor.
FINISH = {
    "Paint":     ("4e543e", 0.81, 0.04),
    "Dark":      ("20211e", 0.84, 0.05),
    "Metal":     ("494941", 0.73, 0.40),
    "Canvas":    ("756449", 0.85, 0.00),
    "Glass":     ("1e2c30", 0.52, 0.18),
    "TeamColor": ("858585", 0.79, 0.03),
}

# These are paint samples within the texture, not extra material slots.
SWATCH = {
    "olive":  ("Paint", "4a5038"),
    "panel":  ("Paint", "535942"),
    "shade":  ("Paint", "3f452f"),
    "rib":    ("Paint", "565c44"),
    "wheel":  ("Paint", "56573d"),
    "skirt":  ("Paint", "50553e"),
    "well":   ("Dark", "171a17"),
    "bore":   ("Dark", "0b0d0c"),
    "tyre":   ("Dark", "292a26"),
    "belt":   ("Dark", "333430"),
    "iron":   ("Metal", "42443f"),
    "rim":    ("Metal", "626359"),
    "pin":    ("Metal", "757468"),
    "link":   ("Metal", "4a4942"),
    "strap":  ("Metal", "383930"),
    "wood":   ("Canvas", "695137"),
    "end":    ("Canvas", "937553"),
    "cloth":  ("Canvas", "76684d"),
    "pane":   ("Glass", "1b2b30"),
    "tint":   ("TeamColor", "858585"),
}


def rgb(code):
    return tuple(bytes.fromhex(code))


def linear(v):
    v = v / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def rgba(code):
    return (*map(linear, rgb(code)), 1.0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def clean_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "NONE"
    scene.world = bpy.data.worlds.new("Desert sky")
    return scene


def finishes():
    result = {}
    for name, (code, rough, metal) in FINISH.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.use_backface_culling = True
        shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value = rgba(code)
        shader.inputs["Roughness"].default_value = rough
        shader.inputs["Metallic"].default_value = metal
        mat.diffuse_color = rgba(code)
        result[name] = mat
    return result


class Part:
    """Indexed geometry in build space. All rings wind CCW along their axis."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.tags = []
        self.stains = []

    def add(self, points):
        start = len(self.verts)
        self.verts.extend(Vector(p) for p in points)
        return list(range(start, len(self.verts)))

    def face(self, indices, tag):
        self.faces.append(tuple(indices))
        self.tags.append(tag)

    def join(self, a, b, tag):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            self.face((a[i], a[j], b[j], b[i]), tag)

    def solid(self, lo, hi, tag):
        a, b = self.add(lo), self.add(hi)
        self.face(reversed(a), tag)
        self.join(a, b, tag)
        self.face(b, tag)

    def box(self, x0, x1, y0, y1, z0, z1, tag, cut=0.0):
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        z0, z1 = sorted((z0, z1))
        if cut:
            d = min(cut, 0.45 * (x1 - x0), 0.45 * (y1 - y0))
            xy = [(x0+d, y0), (x1-d, y0), (x1, y0+d), (x1, y1-d),
                  (x1-d, y1), (x0+d, y1), (x0, y1-d), (x0, y0+d)]
        else:
            xy = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        self.solid([(x, y, z0) for x, y in xy],
                   [(x, y, z1) for x, y in xy], tag)

    def plate(self, x0, x1, yz, tag):
        """Extrude a convex side elevation along X, e.g. the glacis."""
        x0, x1 = sorted((x0, x1))
        area = sum(a[0]*b[1] - a[1]*b[0] for a, b in zip(yz, yz[1:] + yz[:1]))
        if area < 0:
            yz = yz[::-1]
        self.solid([(x0, y, z) for y, z in yz],
                   [(x1, y, z) for y, z in yz], tag)

    def beam(self, a, b, width, depth, tag):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        ref = Vector((1, 0, 0)) if abs(axis.x) < 0.96 else Vector((0, 1, 0))
        u = (ref - ref.dot(axis)*axis).normalized() * (width/2)
        v = axis.cross(u).normalized() * (depth/2)
        square = [-u-v, u-v, u+v, -u+v]
        self.solid([a+k for k in square], [b+k for k in square], tag)

    def lathe(self, origin, axis, profile, bands, n, start=None, end=None):
        """Profile pairs are (distance, radius). Zero axial steps form annuli."""
        origin, axis = Vector(origin), Vector(axis).normalized()
        ref = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
        u = axis.cross(ref).normalized()
        v = axis.cross(u)
        circle = [u*cos(2*pi*i/n) + v*sin(2*pi*i/n) for i in range(n)]
        last = None
        for j, (d, r) in enumerate(profile):
            ring = self.add(origin + axis*d + k*r for k in circle)
            if last is None:
                if start:
                    self.face(reversed(ring), start)
            else:
                self.join(last, ring, bands[j-1])
            last = ring
        if end:
            self.face(last, end)

    def rod(self, a, b, radius, tag, n=8):
        axis = Vector(b) - Vector(a)
        self.lathe(a, axis, [(0, radius), (axis.length, radius)],
                   [tag], n, tag, tag)

    def bolt(self, at, axis, radius=0.009, tag="iron", run=0.0):
        # Flat hex head. A very short offset keeps it clear of the paint.
        self.lathe(at, axis, [(0.0007, radius)], [], 6, end=tag)
        if run:
            self.stains.append((Vector(at), run))

    def include(self, sub, transform):
        offset = len(self.verts)
        self.add(transform(p) for p in sub.verts)
        for f, tag in zip(sub.faces, sub.tags):
            self.face((i+offset for i in f), tag)
        self.stains.extend((Vector(transform(p)), r) for p, r in sub.stains)

    def triangles(self):
        return sum(len(f)-2 for f in self.faces)

    def object(self, name, root, materials):
        pivot = Vector(PIVOTS[name])
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(p - pivot) for p in self.verts], [], self.faces)
        used = {SWATCH[t][0] for t in self.tags}
        slots = [m for m in FINISH if m in used]
        for m in slots:
            mesh.materials.append(materials[m])
        for f, tag in zip(mesh.polygons, self.tags):
            f.material_index = slots.index(SWATCH[tag][0])
            f.use_smooth = False
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = root
        obj.location = pivot
        return obj


def running_gear():
    p = Part()
    # This closed polyline follows the centre of a continuous backing belt.
    # The lower straight has a 0.014 centre height and 0.014 pad thickness
    # below it, so every bottom shoe sits exactly on the ground.
    path = [(-0.930, .014), (.930, .014), (1.170, .057), (1.224, .099),
            (1.246, .164), (1.223, .232), (1.154, .272), (-1.146, .272),
            (-1.222, .235), (-1.266, .170), (-1.242, .108), (-1.180, .054)]
    path = [Vector((0, y, z)) for y, z in path]
    tangents = [(b-a).normalized() for a, b in zip(path, path[1:] + path[:1])]
    normals = [Vector((0, d.z, -d.y)) for d in tangents]
    miters = [(normals[i-1]+n) / (1.0+normals[i-1].dot(n))
              for i, n in enumerate(normals)]
    for side in SIDES:
        axis = (side, 0, 0)
        x0, x1 = sorted((side*.358, side*.531))
        rings = []
        for x, r in ((x0, .008), (x1, .008), (x1, -.009), (x0, -.009)):
            rings.append(p.add(q + m*r + Vector((x, 0, 0))
                               for q, m in zip(path, miters)))
        for a, b in zip(rings, rings[1:] + rings[:1]):
            p.join(a, b, "belt")
        for i, (a, b) in enumerate(zip(path, path[1:] + path[:1])):
            count = max(1, round((b-a).length/.088))
            delta = (b-a)/count
            for j in range(count):
                mid = a + delta*(j+.5) + Vector((side*.446, 0, 0))
                mid += normals[i]*.002
                p.beam(mid-delta*.454, mid+delta*.454, .192, .024, "link")
                if i not in (0, 6):
                    lug = mid + normals[i]*.015
                    p.beam(lug-delta*.115, lug+delta*.115, .167, .009, "rim")

        for k in range(7):
            y = -.842 + k*.276
            p.lathe((0, y, .139), axis,
                    [(.364, .114), (.504, .114), (.504, .090), (.511, .085),
                     (.511, .057), (.519, .043), (.527, .043)],
                    ["tyre", "tyre", "rim", "wheel", "shade", "iron"],
                    14, "belt", "wheel")
            for j in range(6):
                a = 2*pi*j/6
                p.bolt((side*.511, y+.071*cos(a), .139+.071*sin(a)),
                       axis, .006, "strap")

        # Toothed front wheel, plain return wheel.
        p.lathe((0, -1.135, .159), axis,
                [(.371, .099), (.510, .099), (.510, .078), (.503, .073),
                 (.503, .048), (.522, .040), (.531, .040)],
                ["iron", "rim", "strap", "wheel", "iron", "rim"],
                16, "iron", "shade")
        for k in range(12):
            a = 2*pi*k/12
            d = Vector((0, cos(a), sin(a)))
            q = Vector((side*.446, -1.135, .159))
            p.beam(q+d*.094, q+d*.113, .136, .033, "iron")
            if k % 2 == 0:
                p.bolt((side*.503, -1.135+.060*cos(a), .159+.060*sin(a)),
                       axis, .012, "well")
        p.lathe((0, 1.127, .161), axis,
                [(.368, .099), (.504, .099), (.504, .075), (.513, .063),
                 (.513, .034), (.526, .030)],
                ["iron", "belt", "wheel", "shade", "rim"],
                14, "iron", "wheel")
    return p


def cab(p):
    p.plate(-.421, .421,
            [(-1.305, .234), (-.528, .234), (-.528, .561), (-1.035, .561),
             (-1.185, .432), (-1.305, .310)], "olive")
    p.box(-.401, .401, -1.350, -1.285, .191, .263, "shade", .018)
    p.box(-.319, .319, -1.338, -1.299, .142, .194, "iron", .016)
    p.box(-.412, .412, -1.321, -1.290, .261, .307, "strap")

    # Two staggered courses of sloping armour tiles. Work in the side
    # elevation so that the exposed gaps follow the rake of the bow.
    for row, count in enumerate((6, 5)):
        a = -.378
        pitch = .756/count
        y, z = -1.311 + row*.063, .307 + row*.064
        for k in range(count):
            x0, x1 = a+k*pitch+.004, a+(k+1)*pitch-.004
            p.plate(x0, x1, [(y, z-.009), (y+.061, z+.052),
                             (y+.036, z+.076), (y-.024, z+.015)],
                    "panel" if (k+row) % 3 else "olive")
            for x in (x0+.015, x1-.015):
                p.bolt((x, y+.025, z+.065), (0, -1, 1), .006, "iron", .044)

    # Three armoured view ports. The glass remains visible below each brow.
    for i in range(3):
        x = (i-1)*.256
        p.beam((x, -1.188, .440), (x, -1.047, .563), .246, .023, "well")
        p.beam((x, -1.194, .455), (x, -1.091, .545), .217, .015, "pane")
        p.beam((x, -1.151, .503), (x, -1.066, .578), .230, .026, "panel")
        p.rod((x-.096, -1.092, .564), (x+.096, -1.092, .564), .012, "iron")
        for dx in (-.082, .082):
            p.bolt((x+dx, -1.136, .534), (0, -1, 1), .007, "strap", .047)

    p.box(-.435, .435, -1.068, -.504, .551, .574, "shade", .046)
    p.box(-.421, .421, -1.059, -.509, .571, .586, "panel", .048)
    p.box(-.290, .290, -1.008, -.597, .584, .595, "strap", .035)
    p.box(-.278, .278, -.996, -.609, .594, .602, "tint", .028)
    for side in SIDES:
        u = (side, 0, 0)
        # Recessed side doors, window surrounds and armoured rain lips.
        p.box(side*.418, side*.432, -.980, -.589, .319, .551, "shade", .005)
        p.box(side*.430, side*.440, -.959, -.603, .335, .540, "panel")
        p.box(side*.439, side*.447, -.936, -.688, .425, .528, "well")
        p.box(side*.446, side*.450, -.921, -.701, .439, .514, "pane")
        p.box(side*.438, side*.469, -.954, -.670, .513, .533, "olive")
        p.box(side*.439, side*.457, -.729, -.649, .388, .402, "iron")
        for y in (-.927, -.644):
            p.bolt((side*.440, y, .409), u, .008, "iron", .072)
            p.box(side*.435, side*.455, y-.026, y+.026, .321, .355, "iron")
        # The triangular cheeks carry short stand-off blocks.
        p.plate(side*.419, side*.461,
                [(-1.229, .324), (-1.005, .324), (-1.005, .527),
                 (-1.096, .491), (-1.229, .383)], "panel")
        for k in range(2):
            y = -1.213+k*.102
            p.box(side*.460, side*.482, y, y+.090, .332, .393+k*.039, "olive")
        # Fender lights are dark, protected and unlit.
        x = side*.464
        p.box(x-.059, x+.059, -1.244, -1.107, .293, .354, "shade", .013)
        p.rod((x, -1.242, .326), (x, -1.260, .326), .036, "iron", 10)
        p.rod((x, -1.257, .326), (x, -1.265, .326), .026, "pane", 10)
        p.box(x-.057, x+.057, -1.275, -1.188, .358, .369, "panel")
        p.box(x-.005, x+.005, -1.272, -1.266, .293, .359, "rim")
        # Tie-downs and roof rails straddle the clear tint panel.
        x = side*.354
        p.rod((x, -.955, .606), (x, -.683, .606), .007, "iron", 6)
        for y in (-.946, -.692):
            p.box(x-.016, x+.016, y-.020, y+.020, .582, .608, "olive")
        for y in (-.982, -.628):
            p.bolt((side*.260, y, .602), (0, 0, 1), .008, "strap")
        p.box(side*.223, side*.302, -1.348, -1.323, .170, .228, "iron")

    # Off-centre whip with a shouldered insulator and a slight rearward rake.
    p.lathe((-.350, -.587, .584), (0, 0, 1),
            [(0, .034), (.021, .034), (.028, .017), (.054, .017)],
            ["shade", "iron", "tyre"], 8, end="tyre")
    p.rod((-.350, -.587, .630), (-.358, -.518, .919), .0038, "iron", 6)
    p.rod((-.358, -.518, .914), (-.358, -.516, .925), .005, "tyre", 6)


def rear_fittings(p):
    # The tail is bridged across the dropped centre deck.
    p.box(-.401, .401, 1.108, 1.250, .121, .255, "shade", .022)
    p.box(-.371, .371, 1.245, 1.269, .159, .247, "panel")
    for side in SIDES:
        x = side*.462
        # Two cylindrical tanks seated on dark saddles. The hoops stand
        # proud of the painted shell, with a recessed circular end.
        p.box(x-.069, x+.069, .750, 1.074, .299, .334, "strap")
        p.lathe((x, .727, .389), (0, 1, 0),
                [(0, .072), (.009, .078), (.363, .078), (.372, .072),
                 (.372, .061), (.368, .059)],
                ["rim", "panel", "iron", "iron", "shade"], 12, "olive", "olive")
        for y in (.789, 1.035):
            p.rod((x, y-.011, .389), (x, y+.011, .389), .081, "strap", 12)
        p.rod((x, .855, .461), (x, .855, .478), .021, "iron")

        # Folded blades with a thick upper lip and a pair of reinforcing ribs.
        x = side*.401
        p.beam((x, 1.155, .192), (x, 1.296, .267), .079, .062, "iron")
        p.rod((x-.090, 1.276, .261), (x+.090, 1.276, .261), .034, "rim")
        p.plate(x-.128, x+.128, [(1.264, .158), (1.291, .150),
                                 (1.347, .382), (1.313, .391)], "olive")
        p.box(x-.133, x+.133, 1.310, 1.350, .370, .399, "iron")
        for dx in (-.084, .084):
            p.beam((x+dx, 1.293, .172), (x+dx, 1.338, .372), .019, .022, "rib")
            p.bolt((x+dx, 1.3385, .324), (0, 1, -.225), .009, "iron", .092)

        p.box(side*.195, side*.255, 1.163, 1.245, .235, .433, "shade")
        p.box(side*.177, side*.271, 1.172, 1.298, .386, .415, "iron")
        p.box(side*.040, side*.147, 1.265, 1.279, .169, .228, "strap")

    # Bark, cut ends and two steel retaining bands.
    p.lathe((0, 1.232, .457), (1, 0, 0),
            [(-.477, .045), (-.450, .052), (.395, .050), (.474, .047)],
            ["wood", "wood", "wood"], 10, "end", "end")
    for x in (-.226, .226):
        p.rod((x-.015, 1.232, .457), (x+.015, 1.232, .457), .055, "strap", 10)
    for side in SIDES:
        p.bolt((side*(.477 if side < 0 else .474), 1.232, .457),
               (side, 0, 0), .024, "wood")


def fixed_body():
    p = Part()
    # Low stepped belly and recessed rear well, between the inner belt edges.
    p.plate(-.362, .362,
            [(-1.304, .180), (-1.085, .081), (1.144, .081), (1.217, .136),
             (-1.304, .256)], "shade")
    p.plate(-.353, .353,
            [(-.563, .155), (1.094, .120), (1.094, .142), (.633, .246),
             (-.563, .246)], "olive")
    p.box(-.383, .383, -.562, .133, .219, .277, "olive", .032)
    p.box(-.374, .374, -.518, -.066, .263, .332, "shade", .030)
    # Split cooling grille, visible through the gap behind the cab.
    for side in SIDES:
        p.box(side*.035, side*.342, -.489, -.174, .329, .338, "well")
        for i in range(8):
            y = -.475 + i*.037
            p.box(side*.047, side*.331, y, y+.016, .337, .350, "olive")
        p.box(side*.350, side*.541, -1.243, .521, .284, .307, "shade", .026)
        p.box(side*.379, side*.539, .481, 1.201, .284, .307, "shade", .015)
        p.box(side*.373, side*.526, -.484, .034, .306, .341, "panel", .013)
        p.box(side*.406, side*.512, -.457, -.025, .339, .349, "rib")
        for y in (-.425, -.076):
            p.box(side*.382, side*.523, y-.011, y+.011, .345, .357, "strap")
        # Each hanging skirt is clipped at the bottom corners. Leave a
        # narrow reveal between consecutive plates and the wheel faces.
        for i in range(8):
            y = -1.161 + i*.291
            h = .202 if i in (0, 7) else .170 + (i % 3)*.004
            p.plate(side*.534, side*.550,
                    [(y, h+.024), (y+.024, h), (y+.255, h), (y+.280, h+.024),
                     (y+.280, .302), (y, .302)], "skirt")
            for k, off in enumerate((.047, .230)):
                p.bolt((side*.550, y+off, .276), (side, 0, 0),
                       .009, "strap", .055 + .017*((i+2*k) % 4))
            p.box(side*.513, side*.549, y+.105, y+.175, .297, .318, "iron")
    cab(p)
    rear_fittings(p)
    return p


def pack_point(q):
    # In the elevated assembly +Y runs from the tail towards the mouths.
    # Reverse X as well so that the basis remains right handed.
    x, s, h = q
    return (-x, 1.075 - C*s + S*h, .341 + S*s + C*h)


def tube_pack():
    p = Part()
    p.box(-.341, .341, .005, 1.336, -.177, .177, "shade", .014)
    p.box(-.335, .335, 1.330, 1.350, -.176, .176, "bore")
    p.box(-.339, .339, -.008, .015, -.176, .176, "iron")

    # Twenty-four separate open sleeves. The profile comes back down the
    # inside of each lip and meets the continuous dark recessed backplate.
    for row in range(4):
        for col in range(6):
            p.lathe(((col-2.5)*.106, 0, (row-1.5)*.088), (0, 1, 0),
                    [(1.346, .0400), (1.396, .0400), (1.407, .0426),
                     (1.429, .0426), (1.435, .0395), (1.435, .0330),
                     (1.426, .0318), (1.346, .0318)],
                    ["iron", "olive", "strap", "rim", "rim", "well", "bore"], 12)
    for i in range(5):
        x = (i-2)*.106
        p.box(x-.005, x+.005, 1.348, 1.383, -.176, .176, "iron")

    # Four heavy transverse frames, with straps folded over the corners.
    frames = [(-.016, .052), (.428, .485), (.902, .959), (1.313, 1.390)]
    for i, (a, b) in enumerate(frames):
        for side in SIDES:
            p.box(-.367, .367, a, b, side*.175, side*.194, "panel")
            p.box(side*.340, side*.367, a, b, -.176, .176, "olive")
            p.box(side*.365, side*.374, a+.006, b-.006, -.137, .138, "rib")
            for h in (-.105, .105):
                p.bolt((side*.374, (a+b)*.5, h), (side, 0, 0),
                       .010, "strap", .072 if i % 2 else .105)
            for x in (.232, .330):
                p.bolt((side*x, (a+b)*.5, .194), (0, 0, 1), .010, "iron")

    # Three broad covers separated by thin recessed lines. The colour wraps
    # over the upper shoulders, leaving the centre of the roof olive.
    for i in range(3):
        a, b = frames[i][1]+.006, frames[i+1][0]-.006
        p.box(-.278, .278, a, b, .176, .182, "panel" if i != 1 else "olive", .013)
        for side in SIDES:
            p.box(side*.284, side*.355, a, b, .172, .184, "tint")
            p.box(side*.339, side*.355, a, b, -.068, .172, "tint")
            p.box(side*.340, side*.358, a, b, -.171, -.079, "olive")
            p.box(side*.190, side*.211, a+.023, b-.023, .181, .189, "rib")
            p.box(side*.353, side*.363, a+.018, b-.018, -.148, -.125, "shade")
            for s in (a+.025, b-.025):
                p.bolt((side*.355, s, .140), (side, 0, 0), .008, "iron")
    for side in SIDES:
        p.box(side*.293, side*.342, .044, 1.332, -.201, -.174, "iron")
        p.box(side*.365, side*.378, .055, 1.340, -.174, -.151, "shade")
        p.box(side*.333, side*.364, 1.378, 1.415, -.172, .172, "rib")
    # Pressed rear access covers, each with three horizontal stiffeners.
    for x in (-.218, 0, .218):
        p.box(x-.103, x+.103, -.021, -.006, -.153, .153, "olive", .006)
        for h in (-.096, 0, .096):
            p.box(x-.080, x+.080, -.028, -.018, h-.011, h+.011, "shade")
        for dx in (-.078, .078):
            p.bolt((x+dx, -.021, .129), (0, -1, 0), .008, "iron", .085)
    return p


def mount():
    p = Part()
    p.lathe((0, PIVOT[1], 0), (0, 0, 1),
            [(.239, .291), (.253, .304), (.263, .304), (.263, .287),
             (.278, .287), (.278, .306), (.286, .306)],
            ["shade", "olive", "iron", "well", "iron", "panel"],
            24, "shade", "olive")
    p.box(-.352, .352, .127, .493, .285, .311, "shade", .043)
    p.box(-.420, .420, .165, .255, .300, .333, "olive", .022)
    p.box(-.378, .378, .498, .607, .279, .316, "shade", .015)
    for side in SIDES:
        p.plate(side*.283, side*.354,
                [(.030, .301), (.589, .298), (.650, .359),
                 (.599, .421), (.223, .438)], "panel")
        p.plate(side*.348, side*.391,
                [(.190, .303), (.590, .301), (.633, .366), (.556, .391)],
                "olive")
        p.lathe((0, .570, .372), (side, 0, 0),
                [(.331, .079), (.396, .079), (.399, .062), (.407, .062),
                 (.411, .039), (.422, .039)],
                ["shade", "rim", "olive", "strap", "iron"], 12, end="wheel")
        for k in range(6):
            a = 2*pi*k/6
            p.bolt((side*.410, .570+.051*cos(a), .372+.051*sin(a)),
                   (side, 0, 0), .006, "iron", .038)

        x = side*.400
        top = Vector(pack_point((-x, 1.177, -.135)))
        foot = Vector((x, .205, .336))
        rod = top - foot
        p.lathe(foot, rod,
                [(0, .032), (rod.length*.53, .032), (rod.length*.53, .037),
                 (rod.length*.61, .037), (rod.length*.61, .020),
                 (rod.length, .020)],
                ["olive", "iron", "iron", "strap", "pin"], 10, end="iron")
        for pin in (foot, top):
            p.rod((side*.331, pin.y, pin.z), (side*.443, pin.y, pin.z),
                  .038, "iron", 10)
            p.bolt((side*.443, pin.y, pin.z), (side, 0, 0), .018, "rim")
        p.beam((side*.311, .041, .299), (side*.311, -.055, .476),
               .037, .040, "shade")
    p.include(tube_pack(), pack_point)
    return p


# One CPU colour bake. It uses the mesh itself for edge distances and bolt
# locations, so it needs neither a Cycles device nor a render bake context.
RES = 1024
STRIP = 96
TAGS = list(SWATCH)
RGB = {key: rgb(code) for key, (_, code) in SWATCH.items()}
TO_LINEAR = [linear(i) for i in range(256)]


@contextmanager
def temporary_image(suffix):
    handle, path = tempfile.mkstemp(dir=HERE, prefix=".salvo-", suffix=suffix)
    os.close(handle)
    try:
        yield path
    finally:
        if os.path.exists(path):
            os.remove(path)


def colour(tag, z, up, grain=0.0, edge=1.0, rust=0.0):
    r, g, b = RGB[tag]
    if tag in ("bore", "well", "pane"):
        return (r << 16) | (g << 8) | b
    dust = max(0.0, min(1.0, 1.0-z/.43))
    dust = .055 + .53*dust**1.65
    if tag in ("tyre", "belt", "link"):
        dust += .055
    sunlight = max(0.0, up)**2
    light = 1.0 + .045*min(0.0, up)
    r = r*light + 11*sunlight + grain
    g = g*light + 10*sunlight + grain
    b = b*light + 16*sunlight + grain
    r += (163-r)*dust
    g += (140-g)*dust
    b += (101-b)*dust
    r += (130-r)*rust
    g += (62-g)*rust
    b += (30-b)*rust
    return (int(r*edge) << 16) | (int(g*edge) << 8) | int(b*edge)


def sample_strip():
    # Reserve the bottom 96 rows for small fittings. Each swatch is a
    # complete 16 by 8 JPEG block pair to limit colour bleed at a distance.
    out = array("I", [0]) * (RES*RES)
    for row in range(STRIP//8):
        for i, tag in enumerate(TAGS):
            for k, up in enumerate((-1.0, 0.0, 1.0)):
                x = 16*(3*i + k)
                v = colour(tag, row*.04, up)
                for y in range(row*8, row*8+8):
                    q = RES*y+x
                    out[q:q+16] = array("I", [v])*16
    return out


def write_uv(layer, index, uv):
    if hasattr(layer, "uv"):
        layer.uv[index].vector = uv
    else:
        layer.data[index].uv = uv


def read_uv(layer, index):
    if hasattr(layer, "uv"):
        return tuple(layer.uv[index].vector)
    return tuple(layer.data[index].uv)


def layout(objects, parts):
    # Project the larger polygons together on one temporary mesh. This
    # makes the three final objects share the same non-overlapping layout.
    vertices, faces, patches = [], [], []
    for name, obj in objects.items():
        mesh, part = obj.data, parts[name]
        layer = mesh.uv_layers.new(name="SalvoUV")
        remap = {}
        for poly in mesh.polygons:
            tag = part.tags[poly.index]
            xyz = [tuple(part.verts[j]) for j in poly.vertices]
            up = poly.normal.z
            height = sum(q[2] for q in xyz)/len(xyz)
            col = 3*TAGS.index(tag) + (2 if up > .57 else 0 if up < -.57 else 1)
            row = max(0, min(STRIP//8-1, round(height/.04)))
            swatch = ((col*16+8)/RES, (row*8+4)/RES)
            loops = list(poly.loop_indices)
            for loop in loops:
                write_uv(layer, loop, swatch)
            if tag in ("tint", "bore", "well", "pane") or poly.area < .0035:
                continue
            ids = []
            for j in poly.vertices:
                if j not in remap:
                    remap[j] = len(vertices)
                    vertices.append(tuple(part.verts[j]))
                ids.append(remap[j])
            faces.append(ids)
            stains = []
            if abs(up) < .95 and part.stains:
                xs, ys, zs = zip(*xyz)
                for (x, y, z), length in part.stains:
                    if (min(xs)-.018 <= x <= max(xs)+.018 and
                            min(ys)-.025 <= y <= max(ys)+.025 and
                            min(zs) < z and max(zs) > z-length):
                        stains.append((x, y, z, length))
            patches.append((layer, loops, xyz, tag, up, stains))

    bpy.ops.object.select_all(action="DESELECT")
    mesh = bpy.data.meshes.new("Atlas layout")
    helper = bpy.data.objects.new("Atlas layout", mesh)
    bpy.context.scene.collection.objects.link(helper)
    try:
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        mesh.uv_layers.new(name="SalvoUV")
        helper.select_set(True)
        bpy.context.view_layer.objects.active = helper
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        result = bpy.ops.uv.smart_project(angle_limit=math.radians(56),
                                          island_margin=.004,
                                          correct_aspect=False)
        require("FINISHED" in result, "Smart UV Project was cancelled")
        bpy.ops.object.mode_set(mode="OBJECT")
        layer = mesh.uv_layers.active
        require(len(mesh.polygons) == len(patches), "Unexpected UV topology")
        projected = []
        for poly, ids in zip(mesh.polygons, faces):
            require(list(poly.vertices) == ids, "Unexpected UV loop order")
            projected.append([read_uv(layer, i) for i in poly.loop_indices])
        us, vs = zip(*(q for island in projected for q in island))
        u0, v0 = min(us), min(vs)
        su = (RES-10)/(max(us)-u0)
        sv = (RES-STRIP-10)/(max(vs)-v0)
        return [(patch, [(5+(u-u0)*su, STRIP+5+(v-v0)*sv) for u, v in uv])
                for patch, uv in zip(patches, projected)]
    finally:
        if helper.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.data.objects.remove(helper, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def paint_face(out, patch, uv, rng):
    layer, loops, xyz, tag, up, stains = patch
    bias = rng.uniform(-2.4, 2.4)
    filled = 0
    # The construction uses convex polygons. Only measure edge wear along
    # their real perimeter, omitting diagonals introduced by this fan.
    for j in range(1, len(uv)-1):
        a, b, c = uv[0], uv[j], uv[j+1]
        p, q, r = xyz[0], xyz[j], xyz[j+1]
        bx, by = b[0]-a[0], b[1]-a[1]
        cx, cy = c[0]-a[0], c[1]-a[1]
        det = bx*cy-by*cx
        if abs(det) < 1e-6:
            continue
        ha = abs(det)/math.dist(b, c)
        hb = abs(det)/math.dist(a, c) if j+1 == len(uv)-1 else None
        hc = abs(det)/math.dist(a, b) if j == 1 else None
        x0, x1 = int(min(a[0], b[0], c[0])), int(max(a[0], b[0], c[0]))
        y0, y1 = int(min(a[1], b[1], c[1])), int(max(a[1], b[1], c[1]))
        for iy in range(y0, y1+1):
            dy = iy+.5-a[1]
            for ix in range(x0, x1+1):
                dx = ix+.5-a[0]
                v, w = (dx*cy-dy*cx)/det, (dy*bx-dx*by)/det
                u = 1.0-v-w
                if min(u, v, w) < -1e-6:
                    continue
                dist = u*ha
                if hb is not None:
                    dist = min(dist, v*hb)
                if hc is not None:
                    dist = min(dist, w*hc)
                x = p[0]*u + q[0]*v + r[0]*w
                y = p[1]*u + q[1]*v + r[1]*w
                z = p[2]*u + q[2]*v + r[2]*w
                ripple = sin(59*x + 12*y + 16*z) + sin(41*y - 24*x + 9*z)
                grain = rng.uniform(-2.5, 2.5) + bias + 1.35*ripple
                edge = 1.0 - .29*max(0.0, 1-dist/(3.2+.51*ripple))**2
                rust = 0.0
                for sx, sy, sz, length in stains:
                    t = (sz-z)/length
                    if 0 <= t < 1.0:
                        gap = math.hypot(x-sx, y-sy-.002*sin(6*t+sx))
                        strength = max(0.0, 1-gap/(.017-.009*t))
                        rust = max(rust, .89*strength*(1-t)**.62)
                out[iy*RES+ix] = colour(tag, z, up, grain, edge, rust)
                filled += 1
    if filled >= 3:
        for loop, (u, v) in zip(loops, uv):
            write_uv(layer, loop, (u/RES, v/RES))
    return filled


def encode_atlas(scene, out):
    # Bleed colour into the margins for bilinear filtering and mipmaps.
    for unused in range(5):
        copy = out[:]
        for i in range((STRIP+1)*RES, len(out)-RES):
            if not out[i]:
                copy[i] = out[i-1] or out[i+1] or out[i-RES] or out[i+RES]
        out = copy
    pixels = array("f", [1.0]) * (RES*RES*4)
    for i, code in enumerate(out):
        code = code or 0x484B39
        pixels[4*i] = TO_LINEAR[(code >> 16) & 255]
        pixels[4*i+1] = TO_LINEAR[(code >> 8) & 255]
        pixels[4*i+2] = TO_LINEAR[code & 255]
    source = bpy.data.images.new("Salvo bake", width=RES, height=RES,
                                 alpha=False, float_buffer=True)
    try:
        source.pixels.foreach_set(pixels)
        source.update()
        scene.view_settings.view_transform = "Standard"
        scene.render.image_settings.file_format = "JPEG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.quality = 94
        with temporary_image(".jpg") as path:
            source.save_render(filepath=path, scene=scene)
            image = bpy.data.images.load(path, check_existing=False)
            image.name = "Salvo olive and dust"
            image.pack()
            require(image.packed_file is not None, "Could not pack the JPEG")
        return image
    finally:
        bpy.data.images.remove(source)


def bake(scene, objects, parts, materials):
    patches = layout(objects, parts)
    rng = random.Random(4221)
    out = sample_strip()
    count = sum(paint_face(out, patch, uv, rng) for patch, uv in patches)
    require(count > 0, "Empty UV projection")
    for obj in objects.values():
        obj.data.update()
    image = encode_atlas(scene, out)
    for name, mat in materials.items():
        if name == "TeamColor":
            continue
        graph = mat.node_tree
        sample = graph.nodes.new("ShaderNodeTexImage")
        sample.image = image
        sample.location = (-560, 310)
        shader = next(n for n in graph.nodes if n.type == "BSDF_PRINCIPLED")
        graph.links.new(sample.outputs["Color"], shader.inputs["Base Color"])
    print("Baked", count, "samples on", len(patches), "faces")


def flat_colours(objects, materials):
    for mat in materials.values():
        graph = mat.node_tree
        for node in list(graph.nodes):
            if node.type == "TEX_IMAGE":
                graph.nodes.remove(node)
    for obj in objects.values():
        layers = obj.data.uv_layers
        while len(layers):
            layers.remove(layers[0])
        obj.data.update()


def export_glb(root, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [root, *objects.values()]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.context.view_layer.update()
    result = bpy.ops.export_scene.gltf(
        filepath=GLB, export_format="GLB", use_selection=True,
        export_yup=True, export_apply=True, export_materials="EXPORT",
        export_texcoords=True, export_normals=True,
        export_image_format="JPEG", export_keep_originals=False,
        export_cameras=False, export_lights=False, export_animations=False,
    )
    require("FINISHED" in result, "GLB exporter cancelled")


def node_matrix(node):
    if "matrix" in node:
        values = node["matrix"]
        return Matrix([values[i:i+4] for i in range(0, 16, 4)]).transposed()
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    return Matrix.LocRotScale(Vector(node.get("translation", ZERO)),
                              Quaternion((w, x, y, z)),
                              Vector(node.get("scale", (1, 1, 1))))


def check_glb(parts, textured):
    size = os.path.getsize(GLB)
    require(size < 3_000_000, "GLB is too large: %d bytes" % size)
    with open(GLB, "rb") as stream:
        magic, version, length = struct.unpack("<4sII", stream.read(12))
        require((magic, version, length) == (b"glTF", 2, size), "Bad GLB header")
        n, kind = struct.unpack("<I4s", stream.read(8))
        require(kind == b"JSON" and 20+n <= size, "Missing GLB JSON")
        doc = json.loads(stream.read(n).decode("utf-8"))
        nb, kind = struct.unpack("<I4s", stream.read(8))
        require(kind == b"BIN\x00" and 28+n+nb == size, "Missing GLB binary data")

    nodes = doc["nodes"]
    by_name = {node["name"]: i for i, node in enumerate(nodes)}
    require(len(nodes) == 4 and set(by_name) == {ROOT, *PIVOTS},
            "Unexpected nodes: %s" % list(by_name))
    root_index = by_name[ROOT]
    root = nodes[root_index]
    scene = doc["scenes"][doc.get("scene", 0)]
    require(scene.get("nodes") == [root_index] and "mesh" not in root,
            "Expected one empty scene root")
    require(sorted(root.get("children", [])) == sorted(by_name[n] for n in PIVOTS),
            "All meshes must be direct children of the root")
    require(not doc.get("animations") and not doc.get("cameras") and
            "KHR_lights_punctual" not in doc.get("extensionsUsed", []),
            "Preview data leaked into the GLB")
    require(len(doc["meshes"]) == 3, "Unexpected mesh count")
    materials = [mat["name"] for mat in doc["materials"]]
    require(len(materials) == 6 and set(materials) == set(FINISH),
            "Unexpected materials: %s" % materials)
    team = doc["materials"][materials.index("TeamColor")]["pbrMetallicRoughness"]
    grey = team.get("baseColorFactor", (1, 1, 1, 1))[:3]
    require(max(grey)-min(grey) < .001 and .16 < grey[0] < .56 and
            "baseColorTexture" not in team, "TeamColor must stay neutral")
    require(all("uri" not in b for b in doc["buffers"]), "External GLB buffer")
    images = doc.get("images", [])
    if textured:
        require(len(images) == 1 and images[0].get("mimeType") == "image/jpeg"
                and "bufferView" in images[0] and "uri" not in images[0],
                "Expected one embedded JPEG")
    else:
        require(not images, "Unexpected image in flat export")

    base = node_matrix(root)
    require(base.translation.length < 1e-5, "Root pivot moved")
    bounds = []
    total = 0
    assigned = set()
    for name, (x, y, z) in PIVOTS.items():
        node = nodes[by_name[name]]
        require(not node.get("children"), "Unexpected nested nodes")
        matrix = base @ node_matrix(node)
        require((matrix.translation-Vector((x, z, -y))).length < 1e-5,
                "Wrong pivot on " + name)
        mesh = doc["meshes"][node["mesh"]]
        count = 0
        used = set()
        for primitive in mesh["primitives"]:
            require(primitive.get("mode", 4) == 4, "Expected triangles")
            attr = primitive["attributes"]
            position = doc["accessors"][attr["POSITION"]]
            elements = (doc["accessors"][primitive["indices"]]["count"]
                        if "indices" in primitive else position["count"])
            require(elements % 3 == 0, "Incomplete triangle")
            count += elements // 3
            material = materials[primitive["material"]]
            used.add(material)
            if textured and material != "TeamColor":
                require("TEXCOORD_0" in attr, "Missing UV coordinates on " + name)
            # Accessor bounds are local to each primitive. Compose both
            # nodes before measuring in glTF coordinates (X, up, forward).
            lo, hi = position["min"], position["max"]
            for vx in (lo[0], hi[0]):
                for vy in (lo[1], hi[1]):
                    for vz in (lo[2], hi[2]):
                        bounds.append(matrix @ Vector((vx, vy, vz)))
        require(("TeamColor" in used) == (name in ("Hull", "Turret")),
                "Tint panels assigned to the wrong mesh")
        assigned.update(used)
        require(count == parts[name].triangles(),
                "%s triangle mismatch: %d vs %d" % (name, count, parts[name].triangles()))
        print(name, count, "triangles")
        total += count
    require(assigned == set(FINISH), "Unused material")
    require(8000 <= total <= 18000, "Triangle budget exceeded: %d" % total)
    lo = [min(p[i] for p in bounds) for i in range(3)]
    hi = [max(p[i] for p in bounds) for i in range(3)]
    dims = [b-a for a, b in zip(lo, hi)]
    require(all(abs(d-want) <= .01 for d, want in zip(dims, (1.10, .95, 2.70))),
            "Wrong glTF dimensions: %s" % dims)
    require(abs(lo[1]) < 0.003 and hi[1] <= 1.05 and
            abs(lo[0]+hi[0]) < .01 and abs(lo[2]+hi[2]) < .01,
            "Ground or centre offset: %s to %s" % (lo, hi))
    print("Verified %s: %d bytes, %d triangles, XYZ %s" % (GLB, size, total, dims))


def build_and_export(scene):
    parts = {"Hull": fixed_body(), "Tracks": running_gear(), "Turret": mount()}
    root = bpy.data.objects.new(ROOT, None)
    bpy.context.scene.collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = .15
    materials = finishes()
    objects = {name: part.object(name, root, materials) for name, part in parts.items()}
    bpy.context.view_layer.update()
    try:
        bake(scene, objects, parts, materials)
        export_glb(root, objects)
        check_glb(parts, True)
    except Exception:
        # Also handle an exporter that cannot encode the packed atlas.
        # The second export must pass the full geometry checks or raise.
        traceback.print_exc()
        print("Retrying Salvo Track with flat material colours")
        flat_colours(objects, materials)
        export_glb(root, objects)
        check_glb(parts, False)
    return [v for part in parts.values() for v in part.verts]


def preview_stage(scene):
    # All changes below happen after GLB verification.
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = .35

    scene.world.use_nodes = True
    sky = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    sky.inputs["Color"].default_value = (.77, .84, 1.0, 1.0)
    sky.inputs["Strength"].default_value = .78
    light = bpy.data.lights.new("Desert noon", type="SUN")
    light.energy = 3.8
    light.color = (1.0, .865, .690)
    light.angle = math.radians(8)
    sun = bpy.data.objects.new("Desert noon", light)
    scene.collection.objects.link(sun)
    sun.rotation_euler = Vector((-3.6, 4.7, -8.6)).to_track_quat("-Z", "Y").to_euler()

    # A continuous sand floor curving up in the distance keeps the exact
    # orthographic side elevation free of a horizon cutting through the cab.
    # The apron falls away just beyond the near track. Rays below Z=0 in
    # the level side camera therefore see sand all the way to the crop.
    sweep = [(8, -1.85), (1.1, -.065), (.60, 0), (-2.8, 0)]
    for k in range(1, 17):
        t = k*pi/32
        sweep.append((-2.8-2*sin(t), 2-2*cos(t)))
    sweep.append((-4.8, 6))
    mesh = bpy.data.meshes.new("Sand")
    mesh.from_pydata([(x, y, z) for x, z in sweep for y in (-10, 10)], [],
                     [(i, i+1, i+3, i+2) for i in range(0, 2*len(sweep)-2, 2)])
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.update()
    ground = bpy.data.objects.new("Sand", mesh)
    scene.collection.objects.link(ground)
    mat = bpy.data.materials.new("Preview sand")
    mat.use_nodes = True
    mesh.materials.append(mat)
    graph = mat.node_tree
    shader = next(n for n in graph.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = .94
    coords = graph.nodes.new("ShaderNodeTexCoord")
    noise = graph.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 32.0
    noise.inputs["Detail"].default_value = 4.0
    ramp = graph.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = rgba("b9986a")
    ramp.color_ramp.elements[1].color = rgba("dec38b")
    graph.links.new(coords.outputs["Object"], noise.inputs["Vector"])
    graph.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    graph.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])

    # Short-radius contact shading for the preview only.
    for material in [mat, *(bpy.data.materials[name] for name in FINISH)]:
        graph = material.node_tree
        shader = next(n for n in graph.nodes if n.type == "BSDF_PRINCIPLED")
        socket = shader.inputs["Base Color"]
        ao = graph.nodes.new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = .155
        if socket.is_linked:
            graph.links.new(socket.links[0].from_socket, ao.inputs["Color"])
        else:
            ao.inputs["Color"].default_value = tuple(socket.default_value)
        graph.links.new(ao.outputs["Color"], socket)

    data = bpy.data.cameras.new("Review")
    data.type = "ORTHO"
    data.clip_start = .02
    data.clip_end = 40.0
    camera = bpy.data.objects.new("Review", data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


def frame_view(camera, points, azimuth, elevation):
    a, e = math.radians(azimuth), math.radians(elevation)
    eye = Vector((sin(a)*cos(e), -cos(a)*cos(e), sin(e)))
    rotation = (-eye).to_track_quat("-Z", "Y")
    view = rotation.inverted()
    xs, ys, zs = zip(*(tuple(view @ v) for v in points))
    camera.rotation_mode = "QUATERNION"
    camera.rotation_quaternion = rotation
    camera.location = rotation @ Vector(((min(xs)+max(xs))*.5,
                                         (min(ys)+max(ys))*.5, max(zs)+6))
    camera.data.ortho_scale = 1.115*max(max(xs)-min(xs), max(ys)-min(ys))
    bpy.context.view_layer.update()


def preview(scene, points):
    camera = preview_stage(scene)
    pair = array("f", [0.0]) * (1024*512*4)
    stride = 512*4
    for index, (a, e) in enumerate(((37, 50), (90, 0))):
        frame_view(camera, points, a, e)
        with temporary_image(".png") as path:
            scene.render.filepath = path
            status = bpy.ops.render.render(write_still=True)
            require("FINISHED" in status, "Eevee preview failed")
            tile = bpy.data.images.load(path, check_existing=False)
            try:
                require(tuple(tile.size) == (512, 512), "Wrong preview tile size")
                pixels = array("f", [0.0]) * (stride*512)
                tile.pixels.foreach_get(pixels)
                for y in range(512):
                    dst = (2*y+index)*stride
                    pair[dst:dst+stride] = pixels[y*stride:(y+1)*stride]
            finally:
                bpy.data.images.remove(tile)
    # Copy display-referred PNG values byte for byte through a byte image.
    # Image.save avoids applying the filmic view transform a second time.
    proof = bpy.data.images.new("Salvo Track", width=1024, height=512,
                                alpha=False, float_buffer=False)
    proof.pixels.foreach_set(pair)
    proof.update()
    proof.filepath_raw = PREVIEW
    proof.file_format = "PNG"
    proof.save()
    with open(PREVIEW, "rb") as f:
        header = f.read(24)
    require(header[:8] == b"\x89PNG\r\n\x1a\n" and
            struct.unpack(">II", header[16:24]) == (1024, 512),
            "Incorrect preview dimensions")
    print("Wrote", PREVIEW)


def main():
    scene = clean_scene()
    points = build_and_export(scene)
    preview(scene, points)


if __name__ == "__main__":
    main()
