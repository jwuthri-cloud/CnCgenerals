"""Build the Wheel Gun game asset, check the binary export and render two views."""

import json
import math
import os
import struct
import traceback
from array import array
from math import cos, sin, pi

import bpy
from mathutils import Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "wheel-gun.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "IraqWheelGun"
PIVOTS = {
    "Hull": (0, 0, 0),
    "Wheels": (0, 0, 0),
    "Turret": (0, .108, .424),
    "Gun": (0, -.233, .510),
}
PARENTS = {"Hull": ROOT, "Wheels": ROOT, "Turret": ROOT, "Gun": "Turret"}
SIZE = (.900, .700, 2.300)  # glTF order
LIMIT = .01
ATLAS = 1024
P, D, M, C, G, T = range(6)
# sRGB, roughness, metallic
FINISHES = (
    ("Paint", "BEA77F", .80, .02),
    ("Dark", "2B2C2A", .88, .01),
    ("Metal", "494844", .61, .55),
    ("Canvas", "777457", .93, 0),
    ("Glass", "27383D", .46, .14),
    ("TeamColor", "808080", .81, 0),
)
AXLES = (-.606, -.202, .202, .606)
SIDES = (-1, 1)
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rgb8(code):
    return tuple(bytes.fromhex(code))


def linear(code):
    def decode(n):
        v = n / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return tuple(decode(n) for n in rgb8(code)) + (1.0,)


def principled(mat):
    return next(node for node in mat.node_tree.nodes if node.type == 'BSDF_PRINCIPLED')


def material(name, color, rough, metal):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    mat.diffuse_color = linear(color)
    shader = principled(mat)
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    return mat


def center(points):
    return sum((Vector(p) for p in points), Vector((0, 0, 0))) / len(points)


def outline(x, y, w, d, corner=0):
    """A clipped rectangle in the horizontal plane."""
    a, b, c, e = x - w / 2, x + w / 2, y - d / 2, y + d / 2
    k = corner
    if not k:
        return [(a, c), (b, c), (b, e), (a, e)]
    require(0 < k < min(w, d) / 2, "Corner too large")
    return [(a + k, c), (b - k, c), (b, c + k), (b, e - k),
            (b - k, e), (a + k, e), (a, e - k), (a, c + k)]


def at_z(points, z):
    return [(u, v, z) for u, v in points]


def basis(axis):
    u = Z if abs(axis.z) < .95 else X
    u = (u - axis * axis.dot(u)).normalized()
    return u, axis.cross(u)


class Part:
    """Batch disconnected solids in one mesh. All design coordinates are world space."""

    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.slots = []

    def face(self, indices, finish):
        self.faces.append(tuple(indices))
        self.slots.append(finish)

    def loft(self, rings, finish=P, caps=True):
        """Bridge matching cross sections, allowing mirrored and slanted sections."""
        n = len(rings[0])
        start = len(self.vertices)
        a = center(rings[0])
        normal = Vector((0, 0, 0))
        for j, p in enumerate(rings[0]):
            normal += (Vector(p) - a).cross(Vector(rings[0][(j + 1) % n]) - a)
        # A return rail may end in its starting plane. Use the first span.
        reverse = normal.dot(center(rings[1]) - a) < 0
        for ring in rings:
            require(len(ring) == n, "Mismatched loft sections")
            points = reversed(ring) if reverse else ring
            self.vertices.extend(tuple(p) for p in points)
        if caps:
            self.face(reversed(range(start, start + n)), finish)
        for i in range(len(rings) - 1):
            row = start + i * n
            for j in range(n):
                p, q = row + j, row + (j + 1) % n
                self.face((p, q, q + n, p + n), finish)
        if caps:
            self.face(range(len(self.vertices) - n, len(self.vertices)), finish)

    def patch(self, points, offset, finish=P):
        self.loft([points, [Vector(p) + Vector(offset) for p in points]], finish)

    def box(self, pos, dims, finish=P, cut=0, bevel=0):
        x, y, z = pos
        w, d, h = dims
        plan = outline(x, y, w, d, cut)
        rings = [at_z(plan, z - h / 2), at_z(plan, z + h / 2 - bevel)]
        if bevel:
            require(0 < bevel < min(w / 2, d / 2, h), "Bad bevel")
            cap = outline(x, y, w - 2 * bevel, d - 2 * bevel, cut * .75)
            rings.append(at_z(cap, z + h / 2))
        self.loft(rings, finish)

    def turned(self, base, direction, profile, finish=P, n=12, phase=0, caps=True):
        """Profile pairs are axial offset and radius. Each step makes one facet band."""
        axis = Vector(direction).normalized()
        u, v = basis(axis)
        angles = [phase + 2 * pi * j / n for j in range(n)]
        spokes = [u * cos(t) + v * sin(t) for t in angles]
        rings = [[Vector(base) + axis * h + r * s for s in spokes] for h, r in profile]
        self.loft(rings, finish, caps)

    def rod(self, start, end, radius, finish=M, n=8):
        delta = Vector(end) - Vector(start)
        self.turned(start, delta, [(0, radius), (delta.length, radius)], finish, n)

    def rail(self, path, radius, finish=M, n=6):
        """One continuous bent rail, carrying the cross section through the bends."""
        p = [Vector(a) for a in path]
        tangent = [(b - a).normalized() for a, b in zip(p, p[1:])]
        previous = tangent[0]
        u, _ = basis(previous)
        rings = []
        for i, point in enumerate(p):
            axis = (tangent[max(i - 1, 0)] + tangent[min(i, len(tangent) - 1)]).normalized()
            u = previous.rotation_difference(axis) @ u
            u = (u - axis * u.dot(axis)).normalized()
            v = axis.cross(u)
            previous = axis
            rings.append([point + radius * (u * cos(j * 2 * pi / n) +
                                            v * sin(j * 2 * pi / n)) for j in range(n)])
        self.loft(rings, finish)

    def make_object(self, parent, materials):
        pivot = Vector(PIVOTS[self.name])
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([tuple(Vector(v) - pivot) for v in self.vertices], [], self.faces)
        used = sorted(set(self.slots))
        for index in used:
            mesh.materials.append(materials[index])
        for poly, slot in zip(mesh.polygons, self.slots):
            poly.material_index = used.index(slot)
        mesh.update()
        mesh.calc_loop_triangles()
        expected = sum(len(f) - 2 for f in self.faces)
        require(len(mesh.loop_triangles) == expected, self.name + " tessellation failed")
        print(self.name, expected, "triangles")
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        obj.location = pivot - Vector(PIVOTS.get(parent.name, (0, 0, 0)))
        return obj


def build_wheels():
    wheels = Part("Wheels")
    for sign in SIDES:
        out = X * sign
        for y in AXLES:
            hub = Vector((.357 * sign, y, .166))
            # Rounded rubber shoulders with a shallow recess for the wheel dish.
            wheels.turned(hub, out, [(-.073, .112), (-.067, .143), (-.054, .159),
                                     (.054, .159), (.068, .145), (.073, .116),
                                     (.073, .094)], D, 24)
            # The flat on the lowest tread block is exactly at ground level.
            for j in range(24):
                angle = j * pi / 12
                radial = Vector((0, sin(angle), -cos(angle)))
                along = Vector((0, cos(angle), sin(angle)))
                skew = .004 if j % 2 else -.004
                lug = [hub + radial * .154 + out * (.059 * i) + along * (.015 * k + i * skew)
                       for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                wheels.patch(lug, radial * .012, D)
            wheels.turned(hub, out, [(.068, .093), (.074, .101), (.080, .101),
                                     (.082, .091), (.078, .086)], P, 16)
            wheels.turned(hub, out, [(.077, .063), (.083, .062), (.084, .052)], M, 12)
            wheels.rod(hub + out * .083, hub + out * .090, .036, P, 10)
            for j in range(6):
                t = j * pi / 3
                nut = hub + out * .077 + Vector((0, .072 * cos(t), .072 * sin(t)))
                wheels.rod(nut, nut + out * .006, .007, M, 5)
    return wheels


def hull_shell(h):
    # Cross sections from the folded nose to the transom.
    def section(y, foot, shoulder, top, bottom, sill, ledge, roof):
        return [(x, y, z) for x, z in
                [(-foot, bottom), (foot, bottom), (foot, sill), (shoulder, ledge),
                 (top, roof), (-top, roof), (-shoulder, ledge), (-foot, sill)]]

    h.loft([section(-.880, .216, .287, .259, .245, .257, .281, .301),
            section(-.795, .255, .306, .295, .182, .245, .308, .340),
            section(-.570, .276, .376, .343, .130, .296, .361, .416),
            section(.690, .276, .376, .343, .130, .296, .361, .416),
            section(.782, .258, .349, .312, .173, .294, .351, .395)])
    h.box((0, .020, .137), (.492, 1.328, .064), D, .052, .011)
    for s in SIDES:
        for y in AXLES:
            h.rod((s * .231, y, .166), (s * .330, y, .166), .062, D, 8)
        # The shoulder leaves a narrow light-catching lip above the four arches.
        def shoulder(y, edge, crown):
            return [(s * x, y, z) for x, z in
                    [(.269, .339), (edge, .349), (edge, .373),
                     (edge - .065, crown), (.269, crown)]]

        h.loft([shoulder(-.805, .412, .382), shoulder(-.753, .445, .418),
                shoulder(.747, .445, .418), shoulder(.795, .413, .386)])
        for y in AXLES:
            # One concave armour plate per arch. The upper and lower edges are
            # separated even at the crown, so the opening is real in side view.
            edge = [(-.199, .365), (.199, .365), (.199, .179), (.184, .179),
                    (.171, .235), (.129, .296), (.070, .333), (0, .348),
                    (-.070, .333), (-.129, .296), (-.171, .235),
                    (-.184, .179), (-.199, .179)]
            h.patch([(s * .418, y + a, z) for a, z in edge], (s * .026, 0, 0))
        for y in (-.404, 0, .404):
            h.box((s * .444, y, .291), (.012, .065, .117), P, 0, .003)
            for z in (.261, .324):
                h.rod((s * .440, y, z), (s * .450, y, z), .008, M, 6)
        for front, rear in [(-.738, -.421), (-.387, -.017), (.017, .387), (.421, .732)]:
            # A flush sand border is left visible around the tint panels.
            h.patch([(s * x, y, z) for x, y, z in
                     [(.391, front, .408), (.433, front, .380),
                      (.433, rear, .380), (.391, rear, .408)]],
                    (s * .004, 0, .006), T)
            for y in (front + .026, rear - .026):
                h.rod((s * .421, y, .390), (s * .426, y, .398), .007, P, 6)
        h.box((s * .357, .801, .171), (.150, .020, .170), D)
        h.box((s * .355, .803, .269), (.160, .026, .047), P, 0, .005)


def front_details(h):
    # Looking along -Y with Z up, the driver's left is +X.
    h.box((.193, -.438, .421), (.211, .217, .015), M, .041)
    h.box((.193, -.438, .436), (.199, .202, .026), P, .039, .006)
    for x in (.135, .251):
        h.rod((x - .022, -.343, .448), (x + .022, -.343, .448), .009, M)
    h.box((.193, -.514, .456), (.161, .053, .035), P, .012, .006)
    h.box((.193, -.541, .456), (.136, .008, .017), G)
    h.rail([(.162, -.415, .448), (.162, -.415, .462),
            (.223, -.415, .462), (.223, -.415, .448)], .004)
    # Recessed intake opposite the hatch, with broad, separately lit louvres.
    h.box((-.197, -.439, .422), (.235, .219, .016), P, .024, .004)
    h.box((-.197, -.439, .430), (.205, .192, .006), D, .013)
    for j in range(7):
        h.box((-.197, -.518 + .026 * j, .435), (.196, .013, .011), P, 0, .003)
    h.box((-.197, -.439, .441), (.011, .190, .008), P)

    h.patch([(-.273, -.778, .345), (.273, -.778, .345),
             (.303, -.590, .409), (-.303, -.590, .409)], (0, -.002, .007))
    # A single slack cable draped over the glacis and caught in three clips.
    cable = [(-.275, -.633), (-.245, -.661), (-.185, -.720), (-.095, -.758),
             (0, -.765), (.095, -.758), (.185, -.720), (.245, -.661), (.275, -.633)]
    h.rail([(x, y, .359 + (y + .778) * .34) for x, y in cable], .008, M, 7)
    for x, y in (cable[0], cable[4], cable[-1]):
        h.box((x, y, .358 + (y + .778) * .34), (.029, .033, .022), P, 0, .004)
    for s in SIDES:
        x = s * .352
        h.box((x, -.807, .339), (.117, .057, .070), P, .009, .005)
        h.box((x, -.838, .339), (.088, .011, .044), M)
        h.box((x, -.845, .339), (.073, .006, .032), G)
        for a in (-.049, .049):
            h.rail([(x + a, -.817, .310), (x + a, -.854, .310),
                    (x + a, -.854, .372), (x + a, -.801, .382)], .005, P)
        h.rod((x - .050, -.854, .346), (x + .050, -.854, .346), .004, P, 6)
        h.box((s * .193, -.848, .241), (.066, .051, .040), M, .009)
        h.rail([(s * .173, -.851, .237), (s * .173, -.871, .214),
                (s * .213, -.871, .214), (s * .213, -.851, .237)], .006, P)


def rear_details(h):
    h.box((0, .690, .414), (.482, .103, .018), M, .012)
    for j in range(4):
        h.box((0, .654 + j * .023, .427), (.462, .012, .013), P)
    for s in SIDES:
        h.box((s * .284, .784, .318), (.082, .046, .074), P, .009, .005)
        h.box((s * .284, .808, .319), (.057, .010, .036), G)
    h.box((0, .825, .233), (.463, .110, .021), P, .009)
    for x in (-.159, -.053, .053, .159):
        h.box((x, .826, .324), (.097, .074, .167), C, .011, .011)
        h.box((x, .864, .323), (.068, .005, .119), P, .002)
        h.box((x, .867, .323), (.055, .005, .102), C)
        h.rail([(x - .030, .827, .401), (x - .030, .827, .430),
                (x + .010, .827, .430), (x + .010, .827, .401)], .006, P)
        h.rod((x + .031, .827, .398), (x + .031, .827, .415), .012, M)
    for x in (-.222, 0, .222):
        h.box((x, .873, .301), (.015, .014, .151), M)
    h.box((0, .872, .351), (.459, .016, .024), P)
    h.box((0, .872, .260), (.459, .016, .018), P)


def build_hull():
    h = Part("Hull")
    hull_shell(h)
    front_details(h)
    rear_details(h)
    return h


def turret_shell(t):
    pivot = PIVOTS["Turret"]
    t.turned(pivot, Z, [(-.012, .262), (.005, .274), (.016, .274)], D, 32)
    t.turned(pivot, Z, [(.010, .266), (.022, .281), (.032, .276)], P, 32)

    def section(z, nose, front, width, a, b, tail, rear):
        return at_z([(-nose, front), (nose, front), (width, a), (width, b),
                     (tail, rear), (-tail, rear), (-width, b), (-width, a)], z)

    t.loft([section(.440, .137, -.212, .287, -.071, .224, .212, .358),
            section(.481, .154, -.245, .323, -.091, .224, .240, .390),
            section(.564, .128, -.200, .267, -.061, .214, .221, .359),
            section(.583, .114, -.183, .247, -.048, .203, .209, .347)])
    # Separate cheek plates and sloping side panels follow the folds in the shell.
    for s in SIDES:
        t.patch([(s * x, y, z) for x, y, z in
                 [(.154, -.241, .481), (.320, -.089, .481),
                  (.265, -.061, .564), (.128, -.198, .564)]],
                (s * .009, -.014, .006))
        t.patch([(s * x, y, z) for x, y, z in
                 [(.317, -.064, .488), (.317, .204, .488),
                  (.274, .200, .552), (.274, -.041, .552)]],
                (s * .010, 0, .007), T)
        for y in (-.026, .179):
            for x, z in ((.318, .504), (.289, .547)):
                t.rod((s * (x - .007), y, z - .005), (s * (x + .008), y, z + .005),
                      .007, P, 6)
        t.box((s * .285, .076, .471), (.078, .273, .023), P, .007, .004)
    t.box((0, .383, .505), (.507, .221, .124), P, .034, .013)
    t.box((0, .418, .567), (.413, .105, .012), P, .015, .003)
    for x in (-.144, 0, .144):
        t.box((x, .419, .574), (.108, .006, .004), M)

    # The large roof panel stays clear of the hatch and observation head.
    t.box((0, .244, .585), (.405, .185, .012), T, .016, .004)
    for x in (-.177, .177):
        for y in (.173, .315):
            t.rod((x, y, .590), (x, y, .595), .007, P, 6)


def roof_details(t):
    # Low octagonal hatch and grab handle.
    t.turned((-.118, -.012, .582), Z, [(0, .094), (.008, .094)], M, 10)
    t.turned((-.118, -.012, .589), Z,
             [(0, .089), (.012, .089), (.019, .078)], P, 10)
    t.rail([(-.154, -.017, .607), (-.154, -.017, .621),
            (-.096, -.017, .621), (-.096, -.017, .607)], .004, M)
    t.box((-.112, -.100, .602), (.090, .022, .026), P, 0, .004)
    t.box((-.112, -.112, .604), (.069, .005, .015), G)

    # Boxy sight with recessed, dark glazing and a shallow sunshade.
    t.turned((.129, -.034, .580), Z,
             [(0, .073), (.016, .073), (.028, .060)], P)
    t.box((.129, -.041, .629), (.109, .092, .061), P, .013, .005)
    t.box((.129, -.088, .630), (.092, .012, .043), M, .003)
    t.box((.129, -.095, .631), (.075, .006, .030), G)
    t.box((.129, -.053, .660), (.124, .113, .012), P, .010, .003)
    for s in SIDES:
        t.box((.129 + s * .055, -.052, .631), (.005, .039, .020), G)

    # Small, fixed silhouette on the roof. Only the main gun has its own pivot.
    t.turned((-.144, .107, .580), Z,
             [(0, .040), (.019, .040), (.024, .022), (.062, .022)], P, 10)
    t.box((-.144, .073, .645), (.068, .099, .025), P, .008, .004)
    t.box((-.144, .048, .664), (.044, .192, .041), M, .007, .004)
    t.box((-.144, .157, .661), (.034, .048, .024), D, .005)
    t.box((-.189, .056, .649), (.059, .075, .054), C, .005, .004)
    t.box((-.189, .056, .676), (.062, .077, .009), P, .004)
    t.turned((-.144, -.042, .665), -Y,
             [(0, .017), (.091, .017), (.098, .010), (.275, .008),
              (.278, .012), (.300, .012)], M, 8)
    t.box((-.144, -.136, .673), (.015, .015, .030), M)

    # Twin banks of three capped smoke dischargers.
    for s in SIDES:
        t.box((s * .288, .258, .508), (.067, .118, .062), P, .012, .005)
        for j in range(3):
            start = Vector((s * .294, .220 + .039 * j, .512))
            axis = Vector((s * .75, -.37 + .15 * j, .64)).normalized()
            t.turned(start, axis, [(0, .016), (.057, .016), (.061, .019),
                                   (.073, .019)], P, 8)
            t.rod(start + axis * .072, start + axis * .077, .015, D, 8)
    t.turned((.209, .389, .560), Z,
             [(0, .024), (.014, .024), (.024, .013), (.041, .011)], M, 8)
    t.rod((.209, .389, .596), (.209, .389, .635), .0038, M, 6)
    t.rod((.209, .389, .632), (.209, .389, .700), .0025, M, 6)


def basket(t):
    # Open return rails around three individually shaped canvas bundles.
    t.box((0, .548, .447), (.536, .168, .018), P, .020)
    for z in (.477, .538):
        t.rail([(-.266, .454, z), (-.266, .601, z), (-.241, .630, z),
                (.241, .630, z), (.266, .601, z), (.266, .454, z)], .006, M)
    for x in (-.236, -.082, .082, .236):
        t.box((x, .629, .496), (.014, .014, .104), P)
    for s in SIDES:
        t.box((s * .266, .513, .496), (.014, .017, .104), P)
        t.box((s * .247, .474, .484), (.056, .066, .091), P, .009, .005)
    for x, y, w, d, top in [(-.163, .552, .165, .127, .576),
                             (.009, .552, .170, .133, .601),
                             (.168, .555, .140, .122, .583)]:
        t.loft([at_z(outline(x, y, w * .86, d * .86, .021), .451),
                at_z(outline(x, y, w, d, .024), .497),
                at_z(outline(x - .004, y, w * .98, d * .98, .025), top - .019),
                at_z(outline(x + .002, y, w * .80, d * .71, .020), top)], C)
        # Webbing follows the top roll and the rear face of each pack.
        for dx in (-w * .25, w * .25):
            line = [(y - d * .49, top - .018), (y - d * .355, top + .002),
                    (y + d * .355, top + .002), (y + d * .50, top - .018),
                    (y + d * .51, .494)]
            for (a, b), (c, e) in zip(line, line[1:]):
                t.patch([(x + dx - .006, a, b), (x + dx + .006, a, b),
                         (x + dx + .006, c, e), (x + dx - .006, c, e)],
                        (0, (e - b) * .06, (a - c) * .06), P)


def build_turret():
    turret = Part("Turret")
    turret_shell(turret)
    roof_details(turret)
    basket(turret)
    return turret


def build_gun():
    gun = Part("Gun")
    origin = Vector(PIVOTS["Gun"])
    gun.box((0, -.239, .510), (.211, .168, .136), P, .028, .017)
    gun.rod((-.110, -.233, .510), (.110, -.233, .510), .064, P, 16)
    gun.turned(origin, -Y, [(.076, .063), (.102, .071), (.138, .071),
                            (.151, .060)], M, 16)
    gun.turned(origin, -Y, [(.146, .058), (.170, .061), (.207, .061),
                            (.231, .043), (.275, .038), (.318, .033),
                            (.755, .030), (1.158, .027), (1.187, .027),
                            (1.187, .020), (1.171, .020)], P, 16, caps=False)
    # Slightly proud collars around the extractor, a plain recessed muzzle.
    gun.turned(origin, -Y, [(.413, .032), (.436, .048), (.451, .049),
                            (.569, .049), (.598, .035), (.602, .030)], P, 16)
    for offset in (.440, .558):
        gun.turned(origin, -Y, [(offset, .050), (offset + .010, .050)], M, 16)
    gun.turned(origin, -Y, [(1.165, .021), (1.172, .021)], D, 16)
    return gun


def unwrap(parts, objects):
    """Project a single temporary mesh to guarantee one non-overlapping layout."""
    vertices, faces = [], []
    for part in parts:
        first = len(vertices)
        vertices.extend(part.vertices)
        faces.extend(tuple(first + i for i in f) for f in part.faces)
    mesh = bpy.data.meshes.new("Projection")
    proxy = bpy.data.objects.new("Projection", mesh)
    bpy.context.scene.collection.objects.link(proxy)
    try:
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        mesh.uv_layers.new(name="UVMap")
        bpy.ops.object.select_all(action='DESELECT')
        proxy.select_set(True)
        bpy.context.view_layer.objects.active = proxy
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        result = bpy.ops.uv.smart_project(angle_limit=math.radians(53),
                                          margin_method='ADD', island_margin=.006,
                                          area_weight=.1, correct_aspect=False,
                                          scale_to_bounds=True)
        require('FINISHED' in result, "Smart UV Project did not finish")
        bpy.ops.object.mode_set(mode='OBJECT')
        coords = array('f', [0.0]) * (2 * len(mesh.loops))
        mesh.uv_layers.active.uv.foreach_get("vector", coords)
        require(min(coords) >= -.001 and max(coords) <= 1.001, "UVs outside the atlas")
        # Reserve a border so even the islands on the outside can be dilated.
        for i, value in enumerate(coords):
            coords[i] = (2 + value * (ATLAS - 4)) / ATLAS
        cursor = 0
        for part in parts:
            target = objects[part.name].data
            uv = target.uv_layers.new(name="UVMap")
            end = cursor + 2 * len(target.loops)
            uv.uv.foreach_set("vector", coords[cursor:end])
            target.update()
            cursor = end
        require(cursor == len(coords), "UV loop count changed in projection")
    finally:
        if proxy.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(proxy, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def edge_shading(mesh):
    """Only actual hard edges receive wear, never a triangulation diagonal."""
    first, shade = {}, {}
    for face in mesh.polygons:
        normal = face.normal.copy()
        for key in face.edge_keys:
            if key in first:
                bend = 1 - normal.dot(first[key])
                if bend > .13:
                    shade[key] = min(1.0, (bend - .13) * 1.7)
            else:
                first[key] = normal
    return shade


def surface_color(slot, point, normal):
    """Interpolate the height wash in sRGB for the byte-buffer colour atlas."""
    x, y, z = point
    base = rgb8(FINISHES[slot][1])
    if slot == C:
        if y > .75:
            base = (143, 132, 96)
        elif x < -.08:
            base = (137, 127, 94)
        elif x > .09:
            base = (105, 104, 75)
    light = 1.0 + .043 * max(0, normal.z) ** 2 + .035 * min(0, normal.z)
    if slot == P:
        light += .010 * sin(21 * x + 9 * y) * cos(27 * y - 11 * z)
    dust = max(0, 1 - z / .405) ** 1.4 * (.23 if slot in (D, M) else .17)
    if slot == G:
        dust *= .25
    return tuple((k * light * (1 - dust) + dirt * dust) / 255
                 for k, dirt in zip(base, (199, 172, 123)))


def paint_triangle(pixels, filled, uv, colors, fades):
    # Barycentric scan conversion at texel centres. Small fasteners often occupy
    # less than one texel, so also give those islands a sample at their centroid.
    (ax, ay), (bx, by), (cx, cy) = uv
    area = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(area) < 1e-9:
        return
    xmin = max(0, math.ceil(min(ax, bx, cx)))
    xmax = min(ATLAS - 1, math.floor(max(ax, bx, cx)))
    ymin = max(0, math.ceil(min(ay, by, cy)))
    ymax = min(ATLAS - 1, math.floor(max(ay, by, cy)))
    du, dv = (by - cy) / area, (cy - ay) / area
    eu, ev = (cx - bx) / area, (ax - cx) / area
    c0, c1, c2 = colors
    hit = False
    for y in range(ymin, ymax + 1):
        for x in range(xmin, xmax + 1):
            u = du * (x - cx) + eu * (y - cy)
            v = dv * (x - cx) + ev * (y - cy)
            w = 1 - u - v
            if min(u, v, w) < -1e-6:
                continue
            hit = True
            pixel = y * ATLAS + x
            filled[pixel] = 1
            wear = 0
            for axis, scale, strength in fades:
                proximity = max(0, 1 - (u, v, w)[axis] * scale)
                wear = max(wear, strength * proximity * proximity)
            grain = (((x * 2017 + y * 7919 + x * y * 17) % 103) - 51) * .00013
            for channel in range(3):
                value = u * c0[channel] + v * c1[channel] + w * c2[channel]
                pixels[4 * pixel + channel] = value * (1 - .19 * wear + grain)
    if not hit:
        x, y = round((ax + bx + cx) / 3), round((ay + by + cy) / 3)
        pixel = y * ATLAS + x
        if not filled[pixel]:
            filled[pixel] = 1
            for channel in range(3):
                pixels[4 * pixel + channel] = c0[channel]


def bake_atlas(parts, objects):
    # A CPU colour bake avoids scene illumination, device selection and ray bias.
    # Every material except the neutral tint shares this one image.
    unwrap(parts, objects)
    pixels = array('f', [.49, .44, .35, 1.0]) * (ATLAS * ATLAS)
    filled = bytearray(ATLAS * ATLAS)
    for part in parts:
        mesh = objects[part.name].data
        mesh.calc_loop_triangles()
        uv = mesh.uv_layers.active.uv
        shades = edge_shading(mesh)
        for tri in mesh.loop_triangles:
            slot = part.slots[tri.polygon_index]
            if slot == T:
                continue
            indices = tuple(tri.vertices)
            points = [Vector(part.vertices[i]) for i in indices]
            colors = [surface_color(slot, p, tri.normal) for p in points]
            coords = [(uv[i].vector[0] * ATLAS - .5, uv[i].vector[1] * ATLAS - .5)
                      for i in tri.loops]
            fades = []
            for i in range(3):
                j, k = (i + 1) % 3, (i + 2) % 3
                edge = tuple(sorted((indices[j], indices[k])))
                if edge not in shades:
                    continue
                length = (points[j] - points[k]).length
                altitude = 2 * tri.area / max(length, 1e-9)
                fades.append((i, altitude / .009, shades[edge]))
            paint_triangle(pixels, filled, coords, colors, fades)
    require(sum(filled) > ATLAS * ATLAS // 20, "Atlas coverage too low")
    # Pad into empty texels to limit dark seams seen through mip filtering.
    for step in range(1, 4):
        for target in range(ATLAS * ATLAS):
            if filled[target]:
                continue
            for source in (target - 1, target + 1, target - ATLAS, target + ATLAS):
                if not (0 <= source < len(filled) and 0 < filled[source] <= step):
                    continue
                if abs(source % ATLAS - target % ATLAS) > 1:
                    continue
                pixels[4 * target:4 * target + 3] = pixels[4 * source:4 * source + 3]
                filled[target] = step + 1
                break
    image = bpy.data.images.new("Sand_finish", width=ATLAS, height=ATLAS,
                                alpha=False, float_buffer=False)
    image.colorspace_settings.name = 'sRGB'
    image.pixels.foreach_set(pixels)
    image.update()
    image.pack()
    return image


def link_atlas(materials, image):
    for mat in materials[:T]:
        nodes = mat.node_tree.nodes
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.location = (-480, 240)
        shader = principled(mat)
        mat.node_tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])


def flat_colors(materials):
    for index, mat in enumerate(materials):
        nodes = mat.node_tree.nodes
        for node in list(nodes):
            if node.type == 'TEX_IMAGE':
                nodes.remove(node)
        shader = principled(mat)
        shader.inputs["Base Color"].default_value = linear(FINISHES[index][1])


def export_glb(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects.values():
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects["Hull"]
    bpy.context.view_layer.update()
    settings = dict(filepath=GLB, check_existing=False, export_format='GLB',
                    use_selection=True, export_yup=True, export_apply=True,
                    export_materials='EXPORT', export_image_format='JPEG',
                    export_keep_originals=False, export_texcoords=True,
                    export_normals=True, export_cameras=False, export_lights=False,
                    export_animations=False)
    properties = bpy.ops.export_scene.gltf.get_rna_type().properties
    if "export_jpeg_quality" in properties:
        settings["export_jpeg_quality"] = 92
    # Some exporter versions only expose this switch for separate-file glTF.
    if "export_keep_originals" not in properties:
        settings.pop("export_keep_originals")
    result = bpy.ops.export_scene.gltf(**settings)
    require('FINISHED' in result, "Binary glTF export failed")


def read_glb():
    with open(GLB, "rb") as stream:
        data = stream.read()
    magic, version, length = struct.unpack_from("<4sII", data)
    require((magic, version, length) == (b"glTF", 2, len(data)), "Invalid GLB header")
    size, kind = struct.unpack_from("<I4s", data, 12)
    require(kind == b"JSON" and size % 4 == 0, "Missing GLB JSON chunk")
    doc = json.loads(data[20:20 + size].decode("utf8"))
    count, kind = struct.unpack_from("<I4s", data, 20 + size)
    binary = memoryview(data)[28 + size:]
    require(kind == b"BIN\x00" and len(binary) == count, "Bad GLB binary chunk")
    require(len(doc["buffers"]) == 1 and "uri" not in doc["buffers"][0],
            "Expected a single embedded buffer")
    return doc, binary


def check_image(doc, binary):
    require(len(doc.get("images", [])) == 1, "Expected one embedded atlas")
    image = doc["images"][0]
    require(image.get("mimeType") == "image/jpeg" and "bufferView" in image,
            "The colour atlas must be an embedded JPEG")
    view = doc["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    jpeg = binary[start:start + view["byteLength"]]
    require(bytes(jpeg[:2]) == b"\xff\xd8", "Missing JPEG signature")
    # Read width and height from the first JPEG start-of-frame marker.
    cursor = 2
    while cursor + 9 <= len(jpeg):
        require(jpeg[cursor] == 255, "Bad JPEG marker")
        cursor += 1
        while cursor < len(jpeg) and jpeg[cursor] == 255:
            cursor += 1
        marker = jpeg[cursor]
        cursor += 1
        if marker in (0xc0, 0xc1, 0xc2):
            dims = struct.unpack_from(">HH", jpeg, cursor + 3)
            require(dims == (ATLAS, ATLAS), "Unexpected JPEG size")
            break
        segment_size = struct.unpack_from(">H", jpeg, cursor)[0]
        require(segment_size >= 2, "Invalid JPEG segment")
        cursor += segment_size
    else:
        raise ValueError("Missing JPEG dimensions")
    for mat in doc["materials"]:
        texture = mat["pbrMetallicRoughness"].get("baseColorTexture")
        if mat["name"] == "TeamColor":
            require(texture is None, "TeamColor must remain tintable")
        else:
            require(texture is not None and doc["textures"][texture["index"]]["source"] == 0,
                    "Missing shared texture on " + mat["name"])


def near(values, reference, tolerance, label):
    require(len(values) == len(reference) and
            all(abs(a - b) <= tolerance for a, b in zip(values, reference)),
            f"{label} is {values}, expected {reference} within {tolerance}")


def node_translation(node):
    # All pivots are translations. A stray orientation or scale would invalidate
    # both the animation axes and a translation-only bounds calculation.
    if "matrix" in node:
        m = node["matrix"]
        near(m[:12] + m[15:], [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 1],
             .00001, "Node basis")
        return m[12:15]
    near(node.get("scale", [1] * 3), [1] * 3, .00001, "Node scale")
    rotation = node.get("rotation", [0, 0, 0, 1])
    near(rotation[:3] + [abs(rotation[3])], [0, 0, 0, 1], .00001, "Node rotation")
    return node.get("translation", [0, 0, 0])


def position_bounds(doc, binary, index):
    acc = doc["accessors"][index]
    require(acc["componentType"] == 5126 and acc["type"] == "VEC3" and acc["count"] > 0,
            "Expected float positions")
    view = doc["bufferViews"][acc["bufferView"]]
    stride = view.get("byteStride", 12)
    offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for i in range(acc["count"]):
        point = struct.unpack_from("<3f", binary, offset + i * stride)
        for k, value in enumerate(point):
            require(math.isfinite(value), "Non-finite vertex")
            lo[k] = min(lo[k], value)
            hi[k] = max(hi[k], value)
    near(lo, acc["min"], .00001, "Position minimum")
    near(hi, acc["max"], .00001, "Position maximum")
    return lo, hi


def verify_glb(doc, binary, parts, textured):
    size = os.path.getsize(GLB)
    require(size < 3_000_000, f"GLB exceeds size budget at {size} bytes")
    require(not doc.get("animations") and not doc.get("cameras") and
            "KHR_lights_punctual" not in doc.get("extensionsUsed", []),
            "Unexpected camera, animation or light")
    nodes = doc["nodes"]
    ids = {n["name"]: i for i, n in enumerate(nodes)}
    require(len(nodes) == 5 and set(ids) == {ROOT, *PIVOTS}, "Incorrect node names")
    require(len(doc["meshes"]) == 4 and "mesh" not in nodes[ids[ROOT]], "Wrong mesh count")
    require(doc["scenes"][doc.get("scene", 0)]["nodes"] == [ids[ROOT]],
            "Expected only the Wheel Gun root")
    for name, index in ids.items():
        children = sorted(ids[key] for key, parent in PARENTS.items() if parent == name)
        require(sorted(nodes[index].get("children", [])) == children, "Bad parentage at " + name)
    materials = doc["materials"]
    names = [m["name"] for m in materials]
    require(sorted(names) == sorted(m[0] for m in FINISHES), f"Unexpected materials {names}")
    team = materials[names.index("TeamColor")]["pbrMetallicRoughness"]
    require("baseColorTexture" not in team, "TeamColor has a texture")
    near(team.get("baseColorFactor", [1] * 4), linear("808080"), .002, "TeamColor")
    if not textured:
        require(not doc.get("images"), "Unexpected image in flat export")
    near(node_translation(nodes[ids[ROOT]]), (0, 0, 0), .00001, "Ground pivot")
    translations = {ROOT: (0, 0, 0)}
    low, high = [math.inf] * 3, [-math.inf] * 3
    total = 0
    used, tinted = set(), set()
    for part in parts:
        name = part.name
        node = nodes[ids[name]]
        parent = translations[PARENTS[name]]
        world = [a + b for a, b in zip(parent, node_translation(node))]
        x, y, z = PIVOTS[name]
        near(world, (x, z, -y), .00001, name + " pivot")
        translations[name] = world
        count = 0
        bottom = math.inf
        for primitive in doc["meshes"][node["mesh"]]["primitives"]:
            require(primitive.get("mode", 4) == 4, "Only triangle primitives are allowed")
            mat = names[primitive["material"]]
            used.add(mat)
            if mat == "TeamColor":
                tinted.add(name)
            attr = primitive["attributes"]
            if textured and mat != "TeamColor":
                require("TEXCOORD_0" in attr, "Missing UVs")
            accessor_id = primitive.get("indices", attr["POSITION"])
            elements = doc["accessors"][accessor_id]["count"]
            require(elements % 3 == 0, "Incomplete triangle")
            count += elements // 3
            lo, hi = position_bounds(doc, binary, attr["POSITION"])
            for k in range(3):
                low[k] = min(low[k], world[k] + lo[k])
                high[k] = max(high[k], world[k] + hi[k])
            bottom = min(bottom, world[1] + lo[1])
        expected = sum(len(f) - 2 for f in part.faces)
        require(count == expected, f"{name} exported {count} triangles, expected {expected}")
        if name == "Wheels":
            require(abs(bottom) < .00001, "Wheels are off the ground")
        total += count
    require(used == set(names) and tinted == {"Hull", "Turret"}, "Bad material assignment")
    require(8000 <= total <= 18000, f"Triangle budget exceeded at {total}")
    dims = [b - a for a, b in zip(low, high)]
    near(dims, SIZE, LIMIT, "glTF dimensions")
    near(low, (-.450, 0, -.880), LIMIT, "glTF minimum")
    near(high, (.450, .700, 1.420), LIMIT, "glTF maximum")
    require(dims[1] <= .8, "Height cap exceeded")
    print(f"Verified {total} triangles, bounds {low} to {high}, {size} bytes, atlas={textured}")


def export_and_check(parts, objects, materials):
    try:
        image = bake_atlas(parts, objects)
        link_atlas(materials, image)
        export_glb(objects)
        doc, binary = read_glb()
        check_image(doc, binary)
        require(os.path.getsize(GLB) < 3_000_000, "Textured GLB too large")
    except Exception:
        print("Atlas or textured export failed. Retrying with flat colours.")
        traceback.print_exc()
        flat_colors(materials)
        for part in parts:
            layers = objects[part.name].data.uv_layers
            while len(layers):
                layers.remove(layers[0])
        export_glb(objects)
        doc, binary = read_glb()
        textured = False
    else:
        textured = True
    # Asset errors are fatal even when the optional bake was skipped.
    verify_glb(doc, binary, parts, textured)


def sand_stage(scene):
    # A matte sweep keeps the horizon out of the true side elevation.
    cross = [(6, 0), (-1.1, 0), (-1.34, .032), (-1.56, .128),
             (-1.74, .286), (-1.87, .495), (-1.92, .740), (-1.92, 5)]
    vertices = [(x, y, z) for x, z in cross for y in (-7, 7)]
    faces = [(i, i + 1, i + 3, i + 2) for i in range(0, len(vertices) - 2, 2)]
    mesh = bpy.data.meshes.new("Sand sweep")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
    stage = bpy.data.objects.new("Sand sweep", mesh)
    scene.collection.objects.link(stage)
    sand = material("PreviewSand", "D2B687", .98, 0)
    tree = sand.node_tree
    coord = tree.nodes.new("ShaderNodeTexCoord")
    grain = tree.nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 63
    grain.inputs["Detail"].default_value = 3
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = linear("B99A6A")
    ramp.color_ramp.elements[1].color = linear("E5CAA0")
    tree.links.new(coord.outputs["Object"], grain.inputs["Vector"])
    tree.links.new(grain.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], principled(sand).inputs["Base Color"])
    mesh.materials.append(sand)
    return stage, sand


def studio_light(scene, kind, location, energy, color):
    lamp = bpy.data.lights.new("Preview " + kind, kind)
    lamp.energy = energy
    lamp.color = color
    if kind == 'SUN':
        lamp.angle = math.radians(7)
    else:
        lamp.shape = 'DISK'
        lamp.size = 5
    obj = bpy.data.objects.new(lamp.name, lamp)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (-Vector(location)).to_track_quat('-Z', 'Y').to_euler()
    return obj


def frame_camera(camera, direction, points):
    eye = Vector(direction).normalized()
    rotation = (-eye).to_track_quat('-Z', 'Y')
    # Camera local Y is image up. Local -Z looks at the vehicle.
    right, up = rotation @ X, rotation @ Y
    x = [right.dot(p) for p in points]
    y = [up.dot(p) for p in points]
    target = right * ((min(x) + max(x)) / 2) + up * ((min(y) + max(y)) / 2)
    camera.location = target + 5 * eye
    camera.rotation_mode = 'QUATERNION'
    camera.rotation_quaternion = rotation
    camera.data.ortho_scale = 1.115 * max(max(x) - min(x), max(y) - min(y))


def render_panel(scene, camera, direction, points):
    frame_camera(camera, direction, points)
    bpy.context.view_layer.update()
    # Use the requested output path as the staging image for both halves.
    # Loading each PNG also works in background mode with no Render Result pixels.
    result = bpy.ops.render.render(write_still=True)
    require('FINISHED' in result, "Eevee render failed")
    image = bpy.data.images.load(PREVIEW, check_existing=False)
    try:
        require(tuple(image.size) == (512, 512), "Unexpected panel dimensions")
        rgba = array('f', [0.0]) * (512 * 512 * 4)
        image.pixels.foreach_get(rgba)
        return rgba
    finally:
        bpy.data.images.remove(image)


def preview(scene, parts):
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.filepath = PREVIEW
    scene.render.use_file_extension = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = 0
    scene.world = bpy.data.worlds.new("Warm sky")
    if scene.world.node_tree is None:
        scene.world.use_nodes = True
    sky = next(node for node in scene.world.node_tree.nodes if node.type == 'BACKGROUND')
    sky.inputs["Color"].default_value = (.76, .83, .98, 1)
    sky.inputs["Strength"].default_value = .48
    stage, sand = sand_stage(scene)
    sun = studio_light(scene, 'SUN', (3, -4, 8), 3.25, (1.0, .903, .761))
    fill = studio_light(scene, 'AREA', (2.6, 2.1, 3.2), 100, (.83, .91, 1.0))
    camera = bpy.data.objects.new("Preview", bpy.data.cameras.new("Preview"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = 'ORTHO'
    points = [Vector(p) for part in parts for p in part.vertices]
    azimuth = math.radians(37)
    hero = (sin(azimuth), -cos(azimuth), math.tan(math.radians(50)))
    try:
        left = render_panel(scene, camera, hero, points)
        right = render_panel(scene, camera, (1, 0, 0), points)
        rgba = array('f')
        stride = 4 * 512
        for y in range(512):
            start = y * stride
            rgba.extend(left[start:start + stride])
            rgba.extend(right[start:start + stride])
        # Both inputs already have the view transform. Save the sRGB pixels
        # directly to avoid applying it a second time.
        sheet = bpy.data.images.new("Wheel Gun preview", width=1024, height=512,
                                    alpha=False, float_buffer=False)
        sheet.colorspace_settings.name = 'sRGB'
        sheet.pixels.foreach_set(rgba)
        sheet.update()
        sheet.file_format = 'PNG'
        sheet.filepath_raw = PREVIEW
        sheet.save()
        with open(PREVIEW, "rb") as stream:
            header = stream.read(24)
        require(header[:8] == b"\x89PNG\r\n\x1a\n" and
                struct.unpack_from(">II", header, 16) == (1024, 512), "Bad preview size")
    finally:
        scene.camera = None
        for obj in (camera, sun, fill, stage):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.materials.remove(sand, do_unlink=True)


def main():
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene.unit_settings.system = 'NONE'
    scene.unit_settings.scale_length = 1.0
    materials = [material(*spec) for spec in FINISHES]
    root = bpy.data.objects.new(ROOT, None)
    scene.collection.objects.link(root)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = .1
    objects = {ROOT: root}
    parts = [build_hull(), build_wheels(), build_turret(), build_gun()]
    for part in parts:
        objects[part.name] = part.make_object(objects[PARENTS[part.name]], materials)
    bpy.context.view_layer.update()
    export_and_check(parts, objects, materials)
    preview(scene, parts)
    print("Finished", GLB, PREVIEW)


if __name__ == "__main__":
    main()
