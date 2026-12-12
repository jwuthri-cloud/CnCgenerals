"""Original static RTS vehicle. Run with Blender 5.3.1 in background mode."""

import json
import math
import os
import random
import struct
import tempfile
import traceback
from array import array
from contextlib import contextmanager
from math import cos, sin, pi, radians

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "drone-launcher.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "ChinaDroneLauncher"
PIVOTS = {"Hull": (0, 0, 0), "Wheels": (0, 0, 0), "Turret": (0, .371, .439)}
PAINT, DARK, METAL, CANVAS, GLASS, TEAM = range(6)
FINISHES = (
    ("Paint", "A8A08C", .81, .00),
    ("Dark", "2A2B2A", .88, .00),
    ("Metal", "50514B", .65, .49),
    ("Canvas", "67674E", .94, .00),
    ("Glass", "243338", .46, .13),
    ("TeamColor", "888888", .78, .00),
)
SIDES = (-1, 1)
AXLES = (-.696, -.304, .450, .843)
TYRE = .167
SIZE = 1024


def rgb(code):
    def channel(v):
        v /= 255.
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return tuple(channel(v) for v in bytes.fromhex(code))


def surface(name, code, rough, metal):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    color = (*rgb(code), 1.)
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    material.diffuse_color = color
    material.roughness = rough
    material.metallic = metal
    return material


def rectangle(u, v, w, h, cut=0., eight=False):
    a, b, c, d = u - w / 2, u + w / 2, v - h / 2, v + h / 2
    if not cut and not eight:
        return [(a, c), (b, c), (b, d), (a, d)]
    k = min(cut, .49 * w, .49 * h)
    return [(a+k, c), (b-k, c), (b, c+k), (b, d-k),
            (b-k, d), (a+k, d), (a, d-k), (a, c+k)]


def section(axis, position, profile):
    # Profile coordinates are YZ, XZ and XY respectively.
    if axis == "X":
        return [(position, u, v) for u, v in profile]
    if axis == "Y":
        return [(u, position, v) for u, v in profile]
    return [(u, v, position) for u, v in profile]


class Part:
    """Build disconnected shells in one mesh. Author in absolute Blender space."""
    def __init__(self, name):
        self.name = name
        self.origin = Vector(PIVOTS[name])
        self.points, self.faces, self.slots = [], [], []
        self.matrix = Matrix.Identity(4)

    @contextmanager
    def frame(self, location, angle=0., axis="X"):
        saved = self.matrix
        self.matrix = saved @ Matrix.Translation(location) @ Matrix.Rotation(angle, 4, axis)
        try:
            yield
        finally:
            self.matrix = saved

    def loft(self, rings, finish, start=True, end=True):
        # Check the initial sweep direction, including mirrored and raked parts.
        # Later rings may fold back to form a recessed lip.
        a = Vector(rings[0][0])
        n = Vector((0, 0, 0))
        for p, q in zip(rings[0], rings[0][1:] + rings[0][:1]):
            n += (Vector(p) - a).cross(Vector(q) - a)
        reverse = n.dot(Vector(rings[1][0]) - a) < 0.
        lookup = {}

        def vertex(point):
            key = tuple(round(t, 8) for t in point)
            if key not in lookup:
                lookup[key] = len(self.points)
                self.points.append(tuple(self.matrix @ Vector(point) - self.origin))
            return lookup[key]

        def face(indices, slot):
            indices = tuple(dict.fromkeys(indices))
            if len(indices) >= 3:
                self.faces.append(indices)
                self.slots.append(slot)

        loops = [[vertex(p) for p in (reversed(ring) if reverse else ring)] for ring in rings]
        bands = [finish] * (len(loops) - 1) if isinstance(finish, int) else finish
        assert len(bands) == len(loops) - 1
        if start is not False:
            face(reversed(loops[0]), bands[0] if start is True else start)
        for lower, upper, mat in zip(loops, loops[1:], bands):
            assert len(lower) == len(upper)
            for j in range(len(lower)):
                face((lower[j-1], lower[j], upper[j], upper[j-1]), mat)
        if end is not False:
            face(loops[-1], bands[-1] if end is True else end)

    def slab(self, axis, lo, hi, polygon, mat=PAINT):
        self.loft([section(axis, pos, polygon) for pos in (lo, hi)], mat)

    def panel(self, axis, lo, hi, u, v, w, h, cut, mat=PAINT):
        self.slab(axis, lo, hi, rectangle(u, v, w, h, cut), mat)

    def box(self, center, dims, mat=PAINT, bevel=0.):
        x, y, z = center
        w, d, h = dims
        z0, z1 = z - h / 2, z + h / 2
        b = min(bevel, .45 * min(dims))
        if not b:
            self.panel("Z", z0, z1, x, y, w, d, 0., mat)
            return
        inner = rectangle(x, y, w-2*b, d-2*b, 0., True)
        outer = rectangle(x, y, w, d, b)
        self.loft([section("Z", level, shape) for level, shape in
                   ((z0, inner), (z0+b, outer), (z1-b, outer), (z1, inner))], mat)

    def round(self, axis, u, v, stations, mat, sides=12, start=True, end=True):
        circle = [(cos(2*pi*i/sides), sin(2*pi*i/sides)) for i in range(sides)]
        loops = [section(axis, pos, [(u+r*a, v+r*b) for a, b in circle])
                 for pos, r in stations]
        self.loft(loops, mat, start, end)

    def rod(self, a, b, radius, mat=METAL, sides=6, caps=False):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        u = axis.orthogonal().normalized() * radius
        v = axis.cross(u)
        offsets = [u*cos(2*pi*i/sides) + v*sin(2*pi*i/sides) for i in range(sides)]
        self.loft([[p + delta for delta in offsets] for p in (a, b)], mat, caps, caps)

    def build(self, materials, parent):
        mesh = bpy.data.meshes.new(self.name + "Mesh")
        mesh.from_pydata(self.points, [], self.faces)
        mesh.update()
        if mesh.validate(verbose=True):
            raise RuntimeError("Invalid geometry in " + self.name)
        used = sorted(set(self.slots))
        for slot in used:
            mesh.materials.append(materials[slot])
        for polygon, slot in zip(mesh.polygons, self.slots):
            polygon.material_index = used.index(slot)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        obj.location = self.origin
        return obj


def running_gear(w):
    for side in SIDES:
        for y in AXLES:
            def roll(stations, finish, count, start=False, end=False):
                w.round("X", y, TYRE, [(side*x, r) for x, r in stations],
                        finish, count, start, end)

            roll([(.294, .120), (.303, .158), (.417, .158), (.432, .139),
                  (.435, .099)], DARK, 20, True)
            # A flat cleat at six o'clock gives all eight wheels an exact contact patch.
            for k in range(20):
                with w.frame((0, y, TYRE), k * pi / 10):
                    shift = .009 if k % 2 else -.009
                    footprint = [(side*x, a + skew) for x, a, skew in
                                 ((.299, -.017, -shift), (.421, -.017, shift),
                                  (.421, .017, shift), (.299, .017, -shift))]
                    w.loft([section("Z", z, footprint) for z in (-.153, -TYRE)],
                           DARK, False, True)
            roll([(.433, .102), (.440, .098), (.440, .083),
                  (.435, .075), (.435, .044)], [METAL, PAINT, METAL, DARK], 16)
            roll([(.433, .051), (.444, .048), (.446, .038)], [METAL, PAINT], 12, end=PAINT)
            for j in range(6):
                angle = j*pi/3
                w.round("X", y+.061*cos(angle), TYRE+.061*sin(angle),
                        [(side*.434, .008), (side*.442, .008)], METAL, 5, False)


def chassis(h):
    h.box((0, 0, .244), (.487, 1.956, .119), DARK, .023)
    for s in SIDES:
        h.box((s*.252, .009, .271), (.046, 2.015, .111), METAL)
    for y in AXLES:
        h.round("X", y, TYRE, [(-.318, .047), (.318, .047)], METAL, 10, False, False)
        h.box((0, y, .174), (.210, .141, .097), DARK)
    h.panel("Z", .332, .384, 0, .294, .775, 1.542, .036)
    h.panel("Z", .383, .388, 0, .357, .710, 1.336, .028, METAL)
    for s in SIDES:
        h.box((s*.378, .293, .353), (.033, 1.478, .033), METAL)
        for first, last in (AXLES[:2], AXLES[2:]):
            a, b = first-.184, last+.184
            profile = [(a-.014, .252), (a+.046, .333), (b-.046, .333), (b+.014, .252),
                       (b+.026, .267), (b-.036, .359), (a+.036, .359), (a-.026, .267)]
            h.slab("X", s*.279, s*.445, profile)
            h.slab("X", s*.444, s*.450, [(y, z-.005) for y, z in profile], METAL)
            h.box((s*.363, b+.008, .181), (.147, .018, .164), DARK)
        # Recessed lockers and low, dark sills between axle groups.
        for y, depth in ((-.009, .160), (.160, .159)):
            h.box((s*.348, y, .231), (.165, depth, .195), PAINT, .012)
            h.panel("X", s*.429, s*.434, y, .234, depth-.025, .153, .012, METAL)
            h.panel("X", s*.433, s*.437, y, .234, depth-.036, .141, .009)
            h.box((s*.440, y, .264), (.009, .046, .014), DARK)
        h.box((s*.368, .076, .129), (.141, .328, .018), METAL)
        h.box((s*.362, -.985, .136), (.143, .167, .024), METAL)
        h.box((s*.393, -.973, .222), (.089, .155, .021), DARK)
        for y in (-1.038, -.923):
            h.box((s*.388, y, .193), (.021, .019, .118), METAL)
    h.box((0, 1.057, .287), (.780, .082, .087), PAINT, .013)
    h.box((0, 1.087, .245), (.569, .024, .036), DARK)
    for s in SIDES:
        h.box((s*.297, 1.098, .289), (.108, .002, .040), DARK)
        h.box((s*.297, 1.0995, .290), (.078, .001, .017), METAL)


def cab(h):
    # Broad lower nose, cut-back corners, sloping windscreen and shallow roof visor.
    h.panel("Z", .186, .359, 0, -.957, .708, .211, .033)
    h.box((0, -1.053, .225), (.792, .090, .096), PAINT, .014)
    h.box((0, -1.099, .218), (.412, .002, .034), DARK)
    for s in SIDES:
        h.panel("Y", -1.099, -1.086, s*.296, .220, .067, .046, .008, METAL)
    rings = []
    for z, front, back, width, cut in (
            (.317, -1.025, -.499, .735, .047),
            (.349, -1.058, -.490, .774, .052),
            (.449, -1.058, -.490, .774, .052),
            (.595, -.985, -.490, .774, .052),
            (.612, -.977, -.504, .746, .044)):
        rings.append(section("Z", z, rectangle(0, (front+back)/2, width, back-front, cut)))
    h.loft(rings, PAINT)
    h.panel("Y", -1.071, -1.043, 0, .355, .393, .163, .019, METAL)
    h.panel("Y", -1.075, -1.070, 0, .355, .366, .140, .013, DARK)
    for j in range(5):
        h.box((0, -1.078, .302+.026*j), (.345, .009, .010), METAL)
    h.box((0, -1.080, .355), (.013, .010, .142))
    for s in SIDES:
        h.panel("Y", -1.077, -1.043, s*.272, .356, .124, .070, .011, DARK)
        h.panel("Y", -1.080, -1.075, s*.271, .358, .100, .046, .008, METAL)
        h.box((s*.271, -1.081, .359), (.076, .004, .024))
        h.box((s*.273, -1.073, .400), (.145, .044, .013))
    with h.frame((0, -1.058, .449), -math.atan(.5)):
        for s in SIDES:
            h.panel("Y", -.008, .002, s*.162, .081, .313, .144, .017, METAL)
            h.panel("Y", -.011, -.007, s*.162, .081, .292, .124, .013, GLASS)
            h.rod((s*.110, -.015, .019), (s*.218, -.015, .056), .004, DARK, 5, True)
            h.box((s*.205, -.015, .057), (.111, .006, .007), DARK)
    for s in SIDES:
        def side_panel(x0, x1, points, mat):
            h.slab("X", s*x0, s*x1, points, mat)
        door = [(-.883, .368), (-.556, .368), (-.539, .388), (-.539, .579),
                (-.560, .594), (-.860, .594), (-.905, .460), (-.905, .391)]
        side_panel(.386, .391, door, DARK)
        side_panel(.390, .395, [(-.72 + (y+.72)*.958, .481+(z-.481)*.944)
                                for y, z in door], TEAM)
        window = [(-.867, .465), (-.595, .465), (-.583, .477), (-.583, .563),
                  (-.595, .575), (-.835, .575)]
        side_panel(.394, .398, window, METAL)
        side_panel(.397, .400, [(-.72+(y+.72)*.931, .52+(z-.52)*.88)
                                for y, z in window], GLASS)
        h.box((s*.401, -.799, .520), (.007, .010, .107), DARK)
        h.box((s*.400, -.602, .435), (.012, .060, .012), METAL)
        for z in (.394, .445):
            h.box((s*.399, -.876, z), (.012, .033, .015), PAINT)
        h.rod((s*.383, -.897, .538), (s*.433, -.950, .563), .006)
        h.rod((s*.385, -.918, .452), (s*.433, -.950, .519), .006)
        h.panel("Y", -.961, -.942, s*.431, .540, .037, .082, .006, DARK)
        h.box((s*.431, -.940, .540), (.028, .006, .067), GLASS)
    h.panel("Z", .598, .622, 0, -.747, .799, .536, .055)
    h.panel("Z", .621, .627, 0, -.748, .689, .417, .040, METAL)
    h.panel("Z", .626, .634, 0, -.748, .669, .399, .033, TEAM)
    h.panel("Z", .633, .639, -.180, -.705, .197, .196, .032, DARK)
    h.panel("Z", .638, .653, -.180, -.705, .180, .182, .027)
    h.box((-.180, -.653, .657), (.074, .015, .011), METAL)
    for s in SIDES:
        h.box((s*.361, -.748, .628), (.019, .376, .019))
        h.box((s*.256, -.991, .627), (.104, .023, .013), METAL)


def deck_gear(h):
    # Armoured equipment housing with a louvred top and a second intake on the flank.
    h.box((-.098, -.253, .488), (.490, .344, .212), PAINT, .023)
    h.panel("Z", .593, .600, -.165, -.254, .288, .248, .022, DARK)
    for j in range(7):
        h.box((-.165, -.352+.033*j, .604), (.258, .016, .012), METAL)
    h.panel("Z", .593, .603, .062, -.248, .106, .261, .016)
    h.box((.061, -.313, .608), (.052, .012, .012), METAL)
    h.panel("X", -.348, -.342, -.242, .531, .214, .081, .008, DARK)
    for j in range(3):
        h.box((-.350, -.242, .506+.024*j), (.008, .189, .010), METAL)
    h.box((0, -.037, .414), (.598, .056, .064), METAL, .008)

    # A shallow, offset dish breaks the silhouette behind the cab.
    x, y = .242, -.252
    h.box((x, y, .467), (.162, .204, .167), PAINT, .017)
    h.round("Z", x, y, [(.548, .064), (.572, .064), (.587, .043),
                        (.677, .043), (.688, .032), (.740, .032)],
            [METAL, PAINT, PAINT, METAL, DARK], 12, False)
    with h.frame((x, y, .741), radians(38), "Z"):
        with h.frame((0, 0, 0), radians(49)):
            h.round("Z", 0, 0, [(-.029, .036), (-.010, .070), (.018, .092),
                                 (.024, .092), (.025, .082), (.003, .053), (-.003, .021)],
                    [METAL, PAINT, METAL, PAINT, PAINT, PAINT], 16, True, METAL)
            h.round("Z", 0, 0, [(-.004, .015), (.041, .013), (.047, .009)], METAL, 8, False)

    for s in SIDES:
        # Corner legs are stowed along the outside edge of the bed.
        for y, direction in ((-.424, 1), (.996, -1)):
            a, b = y + direction*.216, y + direction*.042
            h.box((s*.385, a, .402), (.066, .078, .079), METAL)
            outline = [(a, .377), (b, .438), (b, .481), (a, .421)]
            h.slab("X", s*.386, s*.427, outline)
            h.round("X", a, .402, [(s*.415, .034), (s*.436, .034),
                                    (s*.440, .024)], [PAINT, METAL], 8, False)
            h.panel("X", s*.381, s*.442, y+direction*.021, .456, .064, .110, .011, METAL)
            h.box((s*.413, y-direction*.013, .456), (.066, .017, .114), DARK)

    # Soft cargo roll with uneven end folds, two straps and tucked ends.
    h.box((0, .963, .402), (.575, .106, .036), DARK)
    h.round("X", .960, .467, [(-.276, .052), (-.258, .068), (-.140, .064),
                              (.022, .071), (.167, .066), (.254, .068), (.277, .051)],
            CANVAS, 12)
    for s in SIDES:
        h.round("X", .960, .467, [(s*.276, .040), (s*.281, .032)], CANVAS, 10, False)
        h.round("X", .960, .467, [(s*.146, .070), (s*.176, .070)], DARK, 12, False, False)
        h.box((s*.161, .960, .538), (.036, .030, .009), METAL)


def launcher(t):
    # The axis passes through the middle of the top disc. Nothing on the deck
    # or the cab belongs to this mesh.
    t.round("Z", 0, .371, [(.386, .252), (.400, .252), (.404, .237),
                           (.425, .237), (.433, .224), (.439, .224)],
            [DARK, METAL, PAINT, METAL, METAL], 24, False, PAINT)
    t.box((0, .370, .466), (.515, .258, .056), METAL, .010)
    for s in SIDES:
        t.slab("X", s*.194, s*.295,
               [(.207, .450), (.525, .450), (.540, .501), (.275, .645), (.213, .610)])
        t.slab("X", s*.294, s*.300,
               [(.243, .471), (.470, .471), (.489, .500), (.272, .604), (.243, .579)], METAL)
        t.round("X", .315, .535, [(s*.299, .057), (s*.315, .057),
                                   (s*.323, .046)], [DARK, PAINT], 12, False)
        t.round("X", .315, .535, [(s*.322, .030), (s*.328, .030)], METAL, 8, False)

    # The front is local -Y. Each aperture has its own shallow closed, stepped
    # face so the six silhouettes remain distinct even without a normal map.
    with t.frame((0, .166, .950 + .005*sin(radians(28))), radians(-28)):
        t.box((0, .397, -.110), (.726, .731, .195), DARK)
        for row in range(2):
            z = -.055 - row*.110
            for x in (-.250, 0., .250):
                t.panel("Y", .022, .765, x, z, .245, .104, .009)
                lip = [(.035, .248, .110, .012), (.005, .248, .110, .012),
                       (0., .239, .104, .010), (0., .218, .084, .008),
                       (.008, .206, .074, .007)]
                t.loft([section("Y", y, rectangle(x, z, w, h, cut))
                        for y, w, h, cut in lip],
                       [PAINT, METAL, PAINT, METAL], False, DARK)
                t.panel("Y", .764, .776, x, z, .234, .092, .010, METAL)
                t.panel("Y", .775, .778, x, z, .207, .071, .008)
                for s in SIDES:
                    t.box((x+s*.109, .003, z), (.010, .016, .028), METAL)
        for x in (-.340, -.125, .125, .340):
            t.box((x, .399, -.002), (.014, .704, .012))
        for s in SIDES:
            t.panel("X", s*.371, s*.379, .395, -.110, .732, .197, .017)
            t.panel("X", s*.378, s*.383, .393, -.110, .464, .157, .023, METAL)
            t.panel("X", s*.382, s*.387, .393, -.110, .444, .138, .018, TEAM)
            for z in (-.018, -.202):
                t.box((s*.381, .398, z), (.014, .740, .020), PAINT)
            for y in (.146, .643):
                t.box((s*.384, y, -.108), (.014, .020, .089), METAL)
        for y in (.085, .707):
            t.box((0, y, -.110), (.786, .046, .232), PAINT, .006)
            t.box((0, y, .007), (.763, .017, .005), METAL)
            for s in SIDES:
                t.box((s*.395, y, -.111), (.008, .029, .064), METAL)
        t.box((0, .400, .003), (.775, .024, .010), PAINT)


# Bake the base colour directly into one CPU buffer. The last 48 columns are
# two dust ramps, so the numerous tiny tyre and steel faces cost no paint space.
PAINT_WIDTH = SIZE - 48


@contextmanager
def scratch_file(suffix):
    fd, path = tempfile.mkstemp(dir=HERE, suffix=suffix, prefix=".launcher-")
    os.close(fd)
    try:
        yield path
    finally:
        if os.path.exists(path):
            os.remove(path)


def unwrap(objects):
    points, faces, destinations = [], [], []
    for obj in objects:
        mesh = obj.data
        layer = mesh.uv_layers.new(name="UVMap", do_init=False)
        indices = {}
        for polygon in mesh.polygons:
            name = mesh.materials[polygon.material_index].name
            if name == "Paint":
                face = []
                for vi in polygon.vertices:
                    if vi not in indices:
                        indices[vi] = len(points)
                        points.append(tuple(obj.matrix_world @ mesh.vertices[vi].co))
                    face.append(indices[vi])
                faces.append(face)
                destinations.append((obj, polygon.index))
            elif name in ("Dark", "Metal"):
                center = PAINT_WIDTH + (12 if name == "Dark" else 36)
                for li in polygon.loop_indices:
                    p = obj.matrix_world @ mesh.vertices[mesh.loops[li].vertex_index].co
                    layer.uv[li].vector = ((center + 5*p.y)/SIZE, .01 + .98*p.z)

    # Project just once, on a temporary combined copy. Original object spaces,
    # pivot locations and material assignments never change.
    proxy = bpy.data.meshes.new("UVProxyMesh")
    proxy.from_pydata(points, [], faces)
    proxy.update()
    proxy.uv_layers.new(name="UVMap")
    temp = bpy.data.objects.new("UVProxy", proxy)
    bpy.context.scene.collection.objects.link(temp)
    try:
        bpy.ops.object.select_all(action="DESELECT")
        temp.select_set(True)
        bpy.context.view_layer.objects.active = temp
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        result = bpy.ops.uv.smart_project(angle_limit=radians(58), island_margin=.0026,
                                          margin_method="FRACTION", correct_aspect=False,
                                          scale_to_bounds=False)
        if "FINISHED" not in result:
            raise RuntimeError("Smart UV Project did not finish")
        bpy.ops.object.mode_set(mode="OBJECT")
        source = proxy.uv_layers.active.uv
        for poly, (obj, index) in zip(proxy.polygons, destinations):
            mesh = obj.data
            dest = mesh.uv_layers.active.uv
            for old, new in zip(poly.loop_indices, mesh.polygons[index].loop_indices):
                u, v = source[old].vector
                dest[new].vector = ((4 + (PAINT_WIDTH-8)*u)/SIZE, (4 + (SIZE-8)*v)/SIZE)
        for obj in objects:
            obj.data.update()
    finally:
        if temp.mode == "EDIT":
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.data.objects.remove(temp, do_unlink=True)
        bpy.data.meshes.remove(proxy)


def lattice(seed):
    # Piecewise-linear interpolation inside tetrahedra produces coherent,
    # angular shapes. All components sample the same field in vehicle space.
    rng = random.Random(seed)
    table = [rng.random() for _ in range(65536)]

    def field(x, y, z):
        i, j, k = math.floor(x), math.floor(y), math.floor(z)
        base = i + j*71 + k*4013
        (a, da), (b, db), (c, _) = sorted(((x-i, 1), (y-j, 71), (z-k, 4013)), reverse=True)
        return ((1-a)*table[base & 65535] + (a-b)*table[(base+da) & 65535] +
                (b-c)*table[(base+da+db) & 65535] + c*table[(base+4085) & 65535])
    return field


def paint_pixels(objects):
    total = SIZE*SIZE
    score = array("f", [-1.]) * total
    tint = array("f", [0.]) * total
    light = array("f", [0.]) * total
    dust = array("f", [0.]) * total
    olive, brown = lattice(571), lattice(783)
    for obj in objects:
        mesh = obj.data
        mesh.calc_loop_triangles()
        coords = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
        uv = mesh.uv_layers.active.uv
        for tri in mesh.loop_triangles:
            poly = mesh.polygons[tri.polygon_index]
            if mesh.materials[poly.material_index].name != "Paint":
                continue
            a, b, c = (coords[i] for i in tri.vertices)
            uv0, uv1, uv2 = (uv[i].vector * SIZE for i in tri.loops)
            du, dv = uv1 - uv0, uv2 - uv0
            det = du.x*dv.y - du.y*dv.x
            if abs(det) < 1.e-8:
                continue
            minx = max(0, math.floor(min(uv0.x, uv1.x, uv2.x)))
            maxx = min(PAINT_WIDTH, math.ceil(max(uv0.x, uv1.x, uv2.x)))
            miny = max(0, math.floor(min(uv0.y, uv1.y, uv2.y)))
            maxy = min(SIZE, math.ceil(max(uv0.y, uv1.y, uv2.y)))
            area2 = (b-a).cross(c-a).length
            perimeter = set(poly.edge_keys)

            def altitude(i, j):
                key = tuple(sorted((tri.vertices[i], tri.vertices[j])))
                if key not in perimeter:
                    return None  # No wear on triangulation diagonals.
                return area2 / max((coords[key[0]]-coords[key[1]]).length, 1.e-9)

            ha, hb, hc = altitude(1, 2), altitude(2, 0), altitude(0, 1)
            ax, ay, az = a
            bx, by, bz = b-a
            cx, cy, cz = c-a
            for iy in range(miny, maxy):
                dy = iy+.5-uv0.y
                for ix in range(minx, maxx):
                    dx = ix+.5-uv0.x
                    u = (dx*dv.y - dy*dv.x) / det
                    v = (dy*du.x - dx*du.y) / det
                    w = 1.-u-v
                    if min(u, v, w) < -1.e-6:
                        continue
                    x, y, z = ax+u*bx+v*cx, ay+u*by+v*cy, az+u*bz+v*cz
                    o = olive(5.7*x+1.6*y-2*z, 4.4*y-.9*x+1.1*z, 6.3*z+1.3*x-y) + .046
                    r = brown(5.3*x-1.9*y+z, 4.8*y+1.1*x-1.7*z, 6.9*z-.8*x+1.2*y)
                    edge = min(w*ha if ha is not None else 1.,
                               u*hb if hb is not None else 1.,
                               v*hc if hc is not None else 1.)
                    index = ix + SIZE*iy
                    score[index] = max(o, r)
                    tint[index] = max(0., min(1., .5 + (o-r)*15))
                    light[index] = 1. - .30 * max(0., 1.-edge/.010)**2
                    dust[index] = .42*max(0., 1.-z/.5)**1.6

    # Set the disruptor threshold by painted surface area in the atlas.
    samples = sorted(value for value in score if value >= 0.)
    if len(samples) < 60000:
        raise RuntimeError("Paint UV coverage too low")
    threshold = samples[int(.60 * len(samples))]
    print("Paint texels:", len(samples), "camouflage threshold:", round(threshold, 4))
    del samples
    base, green, earth, sand = (rgb(code) for code in ("A8A08C", "4E5138", "5A4632", "B39A74"))
    buffer = array("f", (*base, 1.)) * total
    mask = bytearray(total)
    for index, value in enumerate(score):
        if value < 0:
            continue
        mask[index] = 1
        t = max(0., min(1., .5 + (value-threshold)*13.))
        t = t*t*(3.-2.*t)
        m, d, l = tint[index], dust[index], light[index]
        for k in range(3):
            camo = green[k]*m + earth[k]*(1.-m)
            buffer[4*index+k] = (base[k]*(1.-t) + camo*t)*l*(1.-d) + sand[k]*d
    # Extend islands outwards one pixel at a time, before JPEG compression.
    for step in range(4):
        grown = mask[:]
        for iy in range(1, SIZE-1):
            begin = iy*SIZE + 1
            for i in range(begin, begin+PAINT_WIDTH-2):
                if mask[i]:
                    continue
                for j in (i-1, i+1, i-SIZE, i+SIZE):
                    if mask[j]:
                        buffer[4*i:4*i+3] = buffer[4*j:4*j+3]
                        grown[i] = 1
                        break
        mask = grown
    for strip, slot in enumerate((DARK, METAL)):
        base = rgb(FINISHES[slot][1])
        for iy in range(SIZE):
            z = (iy/SIZE - .01) / .98
            d = (.155 if slot == DARK else .25)*max(0., 1.-z/.435)**1.7
            row = array("f", [a*(1.-d)+b*d for a, b in zip(base, sand)] + [1.]) * 24
            first = 4*(iy*SIZE + PAINT_WIDTH + 24*strip)
            buffer[first:first+96] = row
    return buffer


def bake(scene, objects, materials):
    unwrap(objects)
    pixels = paint_pixels(objects)
    image = bpy.data.images.new("LinearVehicleBake", width=SIZE, height=SIZE,
                                alpha=False, float_buffer=True)
    previous = scene.view_settings.view_transform
    try:
        image.pixels.foreach_set(pixels)
        image.update()
        scene.view_settings.view_transform = "Standard"
        settings = scene.render.image_settings
        settings.file_format = "JPEG"
        settings.color_mode = "RGB"
        settings.quality = 95
        with scratch_file(".jpg") as path:
            image.save_render(path, scene=scene)
            packed = bpy.data.images.load(path, check_existing=False)
            packed.name = "VehicleBaseColor"
            packed.pack()
    finally:
        scene.view_settings.view_transform = previous
        bpy.data.images.remove(image)
    for slot in (PAINT, DARK, METAL):
        tree = materials[slot].node_tree
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.name = "VehicleAtlas"
        tex.location = (-420, 280)
        tex.image = packed
        tree.links.new(tex.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])


def flat_fallback(objects, materials):
    for material in materials:
        tree = material.node_tree
        node = tree.nodes.get("VehicleAtlas")
        if node:
            tree.nodes.remove(node)
    for obj in objects:
        mesh = obj.data
        while len(mesh.uv_layers):
            mesh.uv_layers.remove(mesh.uv_layers[0])
        mesh.update()


def require(condition, problem):
    if not condition:
        raise RuntimeError(problem)


def export_model(root, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [root, *objects]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.context.view_layer.update()
    result = bpy.ops.export_scene.gltf(
        filepath=GLB, export_format="GLB", use_selection=True, check_existing=False,
        export_yup=True, export_apply=True, export_materials="EXPORT",
        export_texcoords=True, export_normals=True, export_image_format="JPEG",
        export_keep_originals=False, export_cameras=False, export_lights=False,
        export_animations=False)
    require("FINISHED" in result, "glTF export was cancelled")


def read_glb():
    size = os.path.getsize(GLB)
    require(size < 3_000_000, f"GLB is too large ({size} bytes)")
    with open(GLB, "rb") as stream:
        magic, version, length = struct.unpack("<4sII", stream.read(12))
        require((magic, version, length) == (b"glTF", 2, size), "Bad GLB header")
        count, tag = struct.unpack("<I4s", stream.read(8))
        require(tag == b"JSON" and 0 < count <= size-20, "Bad GLB JSON chunk")
        document = json.loads(stream.read(count).decode("utf8"))
        binary, tag = struct.unpack("<I4s", stream.read(8))
        require(tag == b"BIN\0" and stream.tell()+binary == size, "Bad GLB binary chunk")
        buffers = document["buffers"]
        require(len(buffers) == 1 and "uri" not in buffers[0] and
                0 <= binary-buffers[0]["byteLength"] <= 3, "Expected one embedded buffer")
    return document


def verify_atlas(doc):
    images = doc.get("images", [])
    require(len(images) == 1, "Expected one shared atlas")
    image = images[0]
    require(image.get("mimeType") == "image/jpeg" and "bufferView" in image and
            "uri" not in image, "The JPEG was not embedded")
    for material in doc["materials"]:
        if material["name"] in ("Paint", "Dark", "Metal"):
            ref = material["pbrMetallicRoughness"]["baseColorTexture"]
            require(doc["textures"][ref["index"]]["source"] == 0,
                    "Material does not reference the shared image")


def node_matrix(node):
    if "matrix" in node:
        m = node["matrix"]
        return Matrix([m[i::4] for i in range(4)])
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    scale = node.get("scale", (1, 1, 1))
    return (Matrix.Translation(node.get("translation", (0, 0, 0))) @
            Quaternion((w, x, y, z)).to_matrix().to_4x4() @
            Matrix.Diagonal(Vector((*scale, 1.))))


def check_export(doc, expected):
    nodes, mats = doc["nodes"], doc["materials"]
    names = {node["name"]: i for i, node in enumerate(nodes)}
    require(len(nodes) == 4 and set(names) == {ROOT, *PIVOTS}, f"Unexpected nodes: {names}")
    root_id = names[ROOT]
    root = nodes[root_id]
    scene = doc["scenes"][doc.get("scene", 0)]
    require(scene["nodes"] == [root_id] and "mesh" not in root, "Expected one empty root")
    require(sorted(root.get("children", [])) == sorted(names[n] for n in PIVOTS),
            "Hull, Wheels and Turret must be direct children of the root")
    require(len(doc["meshes"]) == 3 and len({nodes[names[n]]["mesh"] for n in PIVOTS}) == 3,
            "Expected three independent meshes")
    require(not doc.get("animations") and not doc.get("cameras") and
            "KHR_lights_punctual" not in doc.get("extensions", {}), "Preview data in GLB")
    require(len(mats) == 6 and {m["name"] for m in mats} == {f[0] for f in FINISHES},
            "Incorrect exported material names")
    team = next(m for m in mats if m["name"] == "TeamColor")["pbrMetallicRoughness"]
    color = team.get("baseColorFactor", [1, 1, 1, 1])[:3]
    require(max(color)-min(color) < .001 and .15 < color[0] < .4 and
            "baseColorTexture" not in team, "TeamColor must be neutral mid-grey")
    root_transform = node_matrix(root)
    require(root_transform.translation.length < .0001, "Displaced root")
    lower, upper = [math.inf]*3, [-math.inf]*3
    counts, used = {}, set()
    for name, (x, y, z) in PIVOTS.items():
        node = nodes[names[name]]
        transform = root_transform @ node_matrix(node)
        require(not node.get("children"), "Unexpected children on " + name)
        require((transform.translation - Vector((x, z, -y))).length < .0001,
                "Incorrect glTF pivot on " + name)
        total = 0
        for primitive in doc["meshes"][node["mesh"]]["primitives"]:
            require(primitive.get("mode", 4) == 4, "Expected triangle primitives")
            used.add(primitive["material"])
            position = doc["accessors"][primitive["attributes"]["POSITION"]]
            count = (doc["accessors"][primitive["indices"]]["count"]
                     if "indices" in primitive else position["count"])
            require(count % 3 == 0, "Incomplete triangle on " + name)
            total += count // 3
            # Accessors are local to each primitive. Include the turret translation
            # before taking the union of the eight transformed bounding corners.
            for mask in range(8):
                corner = [position["max" if mask & (1 << i) else "min"][i] for i in range(3)]
                point = transform @ Vector(corner)
                for i, value in enumerate(point):
                    lower[i] = min(lower[i], value)
                    upper[i] = max(upper[i], value)
        counts[name] = total
    require(used == set(range(6)), "Unused or invalid materials")
    triangles = sum(counts.values())
    require(6000 <= triangles <= 14000 and counts == expected,
            f"Triangle counts differ from the built asset or exceed budget: {counts}")
    dimensions = [hi-lo for lo, hi in zip(lower, upper)]
    require(all(abs(actual-goal) <= .01 for actual, goal in zip(dimensions, (.9, .95, 2.2)))
            and upper[1] <= 1.05, f"Incorrect glTF width, height or length: {dimensions}")
    require(abs(lower[1]) < .0001 and abs(lower[0]+upper[0]) < .0001 and
            abs(lower[2]+upper[2]) < .0001, f"Footprint not centred at ground: {lower}, {upper}")
    print(f"GLB verified: {triangles} triangles {counts}, {os.path.getsize(GLB)} bytes")
    print("glTF bounds:", lower, upper, "dimensions:", dimensions)


def export_with_bake(scene, root, objects, materials):
    expected = {}
    for obj in objects:
        obj.data.calc_loop_triangles()
        expected[obj.name] = len(obj.data.loop_triangles)
    print("Source triangles:", expected)
    try:
        bake(scene, objects, materials)
        export_model(root, objects)
        doc = read_glb()
        verify_atlas(doc)
    except Exception:
        print("Atlas or textured export failed. Retrying with flat materials.")
        traceback.print_exc()
        flat_fallback(objects, materials)
        export_model(root, objects)
        doc = read_glb()
        require(not doc.get("images"), "Unexpected image in flat export")
    check_export(doc, expected)


def sandy_floor(scene):
    # The far edge curves up into a seamless background for the level side view.
    sweep = [(-2.25, 5.)]
    for j in range(17):
        a = (16-j)*pi/32
        sweep.append((-.85-1.40*sin(a), -.001+1.40*(1.-cos(a))))
    sweep.append((20., -.001))
    verts = [(x, y, z) for x, z in sweep for y in (-20., 20.)]
    faces = [(i, i+2, i+3, i+1) for i in range(0, len(verts)-2, 2)]
    mesh = bpy.data.meshes.new("PreviewGround")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for face in mesh.polygons:
        face.use_smooth = True
    floor = bpy.data.objects.new("PreviewGround", mesh)
    scene.collection.objects.link(floor)
    sand = surface("PreviewSand", "C8AF88", .94, 0.)
    mesh.materials.append(sand)
    tree = sand.node_tree
    shader = tree.nodes["Principled BSDF"]
    coord = tree.nodes.new("ShaderNodeTexCoord")
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.0
    noise.inputs["Detail"].default_value = 5.
    noise.inputs["Roughness"].default_value = .72
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*rgb("B49770"), 1.)
    ramp.color_ramp.elements[1].color = (*rgb("DDC69D"), 1.)
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = .002
    bump.inputs["Strength"].default_value = .36
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return floor, sand


def preview_lighting(scene):
    sky = bpy.data.worlds.new("PreviewSky")
    sky.use_nodes = True
    background = sky.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (.71, .81, 1., 1.)
    background.inputs["Strength"].default_value = .64
    scene.world = sky

    def light(kind, name, location, energy, color):
        data = bpy.data.lights.new(name, type=kind)
        data.energy = energy
        data.color = color
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = location
        obj.rotation_euler = (Vector((0, 0, .37))-Vector(location)).to_track_quat("-Z", "Y").to_euler()
        return obj

    sun = light("SUN", "PreviewSun", (2.3, -4.8, 8.3), 3.8, (1., .873, .720))
    sun.data.angle = radians(5)
    fill = light("AREA", "PreviewBounce", (3.5, 1.6, 3.), 105., (1., .937, .825))
    fill.data.shape = "DISK"
    fill.data.size = 4.
    return sky, sun, fill


def frame_camera(camera, vertices, azimuth, elevation):
    az, el = radians(azimuth), radians(elevation)
    ray = Vector((sin(az)*cos(el), -cos(az)*cos(el), sin(el)))
    orientation = (-ray).to_track_quat("-Z", "Y")
    inverse = orientation.inverted()
    xyz = list(zip(*(inverse @ v for v in vertices)))
    center = Vector([(max(axis)+min(axis))*.5 for axis in xyz])
    extent = max(max(axis)-min(axis) for axis in xyz[:2])
    camera.data.ortho_scale = extent*1.145
    center.y -= extent*.014
    camera.location = orientation @ center + ray*7.
    camera.rotation_mode = "QUATERNION"
    camera.rotation_quaternion = orientation


def render_preview(scene, objects):
    # Create this set only after the asset has passed validation.
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.film_transparent = False
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "16"
    scene.render.use_file_extension = True
    old_world = scene.world
    floor, sand = sandy_floor(scene)
    sky, sun, fill = preview_lighting(scene)
    camera_data = bpy.data.cameras.new("PreviewCamera")
    camera_data.type = "ORTHO"
    camera_data.clip_start = .01
    camera_data.clip_end = 60.
    camera = bpy.data.objects.new("PreviewCamera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    bpy.context.view_layer.update()
    vertices = [obj.matrix_world @ v.co for obj in objects for v in obj.data.vertices]
    combined = array("f", [0.]) * (1024*512*4)
    # Composite in scene-linear light, applying the display transform only once.
    for panel, angles in enumerate(((36., 50.), (90., 0.))):
        frame_camera(camera, vertices, *angles)
        bpy.context.view_layer.update()
        with scratch_file(".exr") as path:
            scene.render.filepath = path
            require("FINISHED" in bpy.ops.render.render(write_still=True), "Eevee render failed")
            tile = bpy.data.images.load(path, check_existing=False)
            try:
                require(tuple(tile.size) == (512, 512) and tile.channels == 4, "Bad preview tile")
                pixels = array("f", [0.]) * (512*512*4)
                tile.pixels.foreach_get(pixels)
                for row in range(512):
                    first = (row*1024 + panel*512)*4
                    combined[first:first+2048] = pixels[row*2048:(row+1)*2048]
            finally:
                bpy.data.images.remove(tile)
    scene.render.resolution_x = 1024
    scene.render.filepath = PREVIEW
    settings = scene.render.image_settings
    settings.file_format = "PNG"
    settings.color_depth = "8"
    settings.color_mode = "RGB"
    image = bpy.data.images.new("VehiclePreview", width=1024, height=512, alpha=True,
                                float_buffer=True)
    image.pixels.foreach_set(combined)
    image.update()
    image.save_render(PREVIEW, scene=scene)
    bpy.data.images.remove(image)
    scene.camera = None
    scene.world = old_world
    ground_mesh = floor.data
    for obj in (floor, camera, sun, fill):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(ground_mesh)
    bpy.data.materials.remove(sand)
    bpy.data.worlds.remove(sky)
    print("Preview saved:", PREVIEW)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "NONE"
    root = bpy.data.objects.new(ROOT, None)
    root.empty_display_size = .13
    scene.collection.objects.link(root)
    materials = [surface(*spec) for spec in FINISHES]
    hull, wheels, turret = (Part(name) for name in PIVOTS)
    chassis(hull)
    cab(hull)
    deck_gear(hull)
    running_gear(wheels)
    launcher(turret)
    objects = [part.build(materials, root) for part in (hull, wheels, turret)]
    bpy.context.view_layer.update()
    export_with_bake(scene, root, objects, materials)
    render_preview(scene, objects)


if __name__ == "__main__":
    main()
