"""Original desert 6x6 for an overhead RTS. Run from Blender's background mode."""

import json
import math
import os
import struct
import tempfile
import traceback
from array import array
from math import cos, sin, pi, radians

import bpy
from mathutils import Matrix, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "air-defence-truck.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "IraqAirDefenceTruck"
PIVOTS = {
    "Hull": (0, 0, 0),
    "Wheels": (0, 0, 0),
    "Turret": (0, .543, .378),
    "Radar": (-.226, -.128, .590),
}
# Display sRGB, perceptual roughness, metallic fraction
FINISH = {
    "Paint": ("BCA67F", .81, .02),
    "Dark": ("2B2C2A", .88, .00),
    "Metal": ("565750", .66, .38),
    "Canvas": ("74714F", .94, .00),
    "Glass": ("263840", .44, .09),
    "TeamColor": ("808080", .78, .00),
}
P, D, M, C, G, T = FINISH
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
TAU = 2 * pi
AXLES = (-.649, .377, .752)


def linear_rgb(code):
    def channel(v):
        u = v / 255
        return u / 12.92 if u <= .04045 else ((u + .055) / 1.055) ** 2.4
    return tuple(channel(i) for i in bytes.fromhex(code)) + (1.0,)


def material(name, code, roughness, metallic):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = linear_rgb(code)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = mat.diffuse_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def rectangle(a, b, width, height, cut=0.0):
    l, r = a - width / 2, a + width / 2
    d, u = b - height / 2, b + height / 2
    if not cut:
        return [(l, d), (r, d), (r, u), (l, u)]
    return [(l + cut, d), (r - cut, d), (r, d + cut), (r, u - cut),
            (r - cut, u), (l + cut, u), (l, u - cut), (l, d + cut)]


def circle(a, b, radius, count):
    return [(a + radius * cos(TAU * i / count),
             b + radius * sin(TAU * i / count)) for i in range(count)]


class Batch:
    """Accumulate disconnected hard-surface pieces in one indexed mesh."""

    def __init__(self):
        self.vertices = []
        self.faces = []
        self.finishes = []
        self.smooth = []

    def object(self, name, root, materials):
        pivot = Vector(PIVOTS[name])
        mesh = bpy.data.meshes.new(name + "Mesh")
        mesh.from_pydata([p - pivot for p in self.vertices], [], self.faces)
        if mesh.validate(verbose=True):
            raise ValueError("Invalid source mesh " + name)
        slots = [key for key in FINISH if key in self.finishes]
        for key in slots:
            mesh.materials.append(materials[key])
        for poly, key, smooth in zip(mesh.polygons, self.finishes, self.smooth):
            poly.material_index = slots.index(key)
            poly.use_smooth = smooth
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = root
        obj.location = pivot
        return obj


class Space:
    """Local drawing coordinates, including mirrored frames for opposite sides."""

    def __init__(self, batch, origin=(0, 0, 0), basis=None):
        self.batch = batch
        self.o = Vector(origin)
        self.b = Matrix.Identity(3) if basis is None else basis
        self.mirror = self.b.determinant() < 0

    def frame(self, origin, i=X, j=Y, k=Z):
        return Space(self.batch, self.o + self.b @ Vector(origin),
                     self.b @ Matrix((i, j, k)).transposed())

    def loft(self, axis, rings, finish=P, caps=(True, True), smooth=False):
        """Closed cross sections in XY for Z, XZ for Y, YZ for X.
        Layers go from low to high. A return along the inside makes a recess.
        """
        batch = self.batch
        n = len(rings[0][1])
        loop = rings[0][1]
        area = sum(loop[i-1][0] * v - loop[i-1][1] * u
                   for i, (u, v) in enumerate(loop))
        reverse = self.mirror ^ (axis == 1) ^ (area < 0)

        def face(indices, key, soft=False):
            batch.faces.append(indices[::-1] if reverse else indices)
            batch.finishes.append(key)
            batch.smooth.append(soft)

        last = None
        for row, (t, section) in enumerate(rings):
            if len(section) != n:
                raise ValueError("Mismatched profile")
            ids = list(range(len(batch.vertices), len(batch.vertices) + n))
            for u, v in section:
                point = ((t, u, v), (u, t, v), (u, v, t))[axis]
                batch.vertices.append(self.o + self.b @ Vector(point))
            if last is None:
                if caps[0]:
                    face(ids[::-1], caps[0] if isinstance(caps[0], str) else
                         (finish if isinstance(finish, str) else finish[0]))
            else:
                key = finish if isinstance(finish, str) else finish[row - 1]
                for i in range(n):
                    j = (i + 1) % n
                    face([last[i], last[j], ids[j], ids[i]], key, smooth)
            last = ids
        if caps[1]:
            face(last, caps[1] if isinstance(caps[1], str) else
                 (finish if isinstance(finish, str) else finish[-1]))

    def prism(self, axis, lo, hi, section, finish=P):
        self.loft(axis, [(lo, section), (hi, section)], finish)

    def box(self, center, size, finish=P, cut=0.0, axis=2):
        a, b = ((1, 2), (0, 2), (0, 1))[axis]
        section = rectangle(center[a], center[b], size[a], size[b], cut)
        t, h = center[axis], size[axis] / 2
        self.prism(axis, t - h, t + h, section, finish)

    def spin(self, axis, a, b, profile, n, finish, caps=(True, True), smooth=False):
        self.loft(axis, [(t, circle(a, b, r, n)) for t, r in profile],
                  finish, caps, smooth)

    def cylinder(self, axis, a, b, lo, hi, radius, n, finish=P):
        self.spin(axis, a, b, [(lo, radius), (hi, radius)], n, finish)

    def beam(self, start, end, width, depth, finish=P, across=X):
        delta = Vector(end) - Vector(start)
        k = delta.normalized()
        j = k.cross(Vector(across)).normalized()
        i = j.cross(k)
        self.frame((Vector(start) + Vector(end)) / 2, i, j, k).box(
            (0, 0, 0), (width, depth, delta.length), finish)


def wheel(w, spare=False):
    # X points out of the wheel well. The tread flats at six o'clock sit at Z=0.
    w.spin(0, 0, 0, [(-.068, .117), (-.056, .150), (-.041, .161),
                     (.041, .161), (.061, .149), (.072, .120), (.071, .096)],
           20, D, smooth=True)
    for j in range(16):
        a = TAU * j / 16
        tread = w.frame((0, 0, 0), X, (0, cos(a), sin(a)), (0, -sin(a), cos(a)))
        for s in (-1, 1):
            # Stagger the shoulders, keeping even the oblique corners above ground.
            y = s * .009
            tread.prism(2, .150, .170, [
                (s * .003, y - .011), (s * .063, y - .023),
                (s * .063, y + .010), (s * .003, y + .024)], D)
    w.spin(0, 0, 0, [(.068, .099), (.078, .099), (.078, .085),
                     (.073, .077), (.075, .058)], 14,
           [M, P, P, M], (D, P))
    w.cylinder(0, 0, 0, .074, .089, .035, 10, M if spare else P)
    if spare:
        w.box((.091, 0, 0), (.014, .121, .024), M)
        w.box((.099, 0, 0), (.008, .021, .039), P)
    else:
        for k in range(6):
            a = TAU * k / 6
            w.box((.079, .049 * cos(a), .049 * sin(a)), (.010, .012, .012), M)


def running_gear(hull, wheels):
    for sign in (-1, 1):
        h = hull.frame((0, 0, 0), (sign, 0, 0))
        h.box((.158, -.008, .218), (.062, 1.867, .093), D)
        for y in AXLES:
            wheel(wheels.frame((sign * .332, y, .170), (sign, 0, 0)))
            h.box((.221, y, .211), (.041, .279, .038), M)
        h.box((.199, .567, .221), (.060, .580, .036), D)
    for y in AXLES:
        hull.cylinder(0, y, .170, -.305, .305, .040, 8, D)
        hull.cylinder(0, y, .170, -.075, .075, .072, 10, D)
    hull.cylinder(1, 0, .174, -.652, .755, .024, 8, M)
    # Upright spare lives in a cradle above the front end of the right sill.
    wheel(wheels.frame((.309, -.103, .532)), True)
    hull.box((.222, -.103, .464), (.041, .119, .212), M)
    hull.box((.300, -.103, .359), (.151, .243, .026), M)


def bed(hull):
    # Low central tray and high outboard tracks over the tandem axles.
    hull.box((0, .335, .272), (.494, 1.300, .056), P, .024)
    hull.box((0, -.067, .317), (.778, .490, .063), P, .024)
    hull.box((0, .429, .307), (.464, .562, .016), M)
    hull.cylinder(2, 0, .543, .314, .335, .216, 20, D)
    hull.box((0, .951, .219), (.774, .080, .081), M, .013)
    hull.box((0, .981, .274), (.685, .037, .042), P)
    for side in (-1, 1):
        h = hull.frame((0, 0, 0), (side, 0, 0))
        h.box((.233, .556, .316), (.036, .806, .090), P)
        h.box((.326, .565, .366), (.170, .805, .035), P)
        h.box((.394, .565, .381), (.024, .790, .034), P)
        h.box((.322, .936, .218), (.149, .015, .205), D)
        for y, sign in ((.175, -1), (.953, 1)):
            h.beam((.326, y, .369), (.326, y + sign * .038, .303), .170, .024)
        for y in (.327, .568, .810):
            h.box((.359, y, .388), (.074, .023, .013), M)
        h.box((.278, .989, .228), (.121, .016, .045), D)
        h.box((.277, .998, .229), (.084, .004, .022), M)
        h.box((.167, .992, .178), (.049, .016, .068), P)
        # Folded corner jacks, dark collars and horizontal stowed foot pads.
        for y in (-.266, .951):
            h.box((.356, y, .317), (.119, .075, .077), M)
            h.box((.393, y, .357), (.054, .057, .167), P)
            h.box((.393, y, .421), (.060, .063, .026), M)
            h.box((.393, y, .263), (.037, .039, .062), M)
            h.box((.383, y, .231), (.083, .086, .017), P)
        # Running board, tank and retention bands between wheel sets.
        h.box((.292, -.082, .223), (.177, .451, .149), P, .025, 0)
        h.box((.305, -.083, .136), (.190, .472, .022), M)
        for y in (-.217, .055):
            h.box((.384, y, .221), (.012, .029, .149), M)
        h.box((.391, -.079, .229), (.014, .134, .086), P)
        h.box((.401, -.079, .247), (.010, .053, .015), M)

    # Vented power module with the radar pedestal on its lid.
    hull.box((-.087, -.086, .448), (.569, .392, .199), P, .029)
    hull.box((-.087, -.086, .551), (.588, .403, .023), P, .019)
    hull.box((-.373, -.084, .448), (.012, .291, .116), D)
    for j in range(5):
        hull.box((-.382, -.084, .402 + j * .023), (.015, .296, .009), M)
    hull.box((.052, -.137, .566), (.191, .215, .014), M)
    for j in range(5):
        hull.box((.052, -.219 + j * .040, .575), (.174, .021, .012), P)
    hull.cylinder(2, -.226, -.128, .562, .590, .083, 12, M)

    # Twin pressed cans in the left rack with handles and a common strap.
    for y in (.223, .331):
        hull.box((-.318, y, .464), (.088, .097, .161), C, .012, 0)
        hull.box((-.318, y, .552), (.029, .065, .019), M)
        for s in (-1, 1):
            hull.beam((-.365, y - .033, .463 - s * .061),
                      (-.365, y + .033, .463 + s * .061), .007, .009, C)
    hull.box((-.372, .277, .465), (.014, .225, .025), M)
    # Rolled net lashed down along the opposite mudguard.
    hull.cylinder(1, .321, .441, .317, .864, .058, 10, C)
    for y in (.405, .759):
        hull.cylinder(1, .321, .441, y - .014, y + .014, .062, 10, M)
    hull.cylinder(1, .321, .441, .864, .869, .037, 9, C)


def cab(hull):
    # Three levels give the cab a flat lower nose and raked windscreen.
    hull.loft(2, [
        (.357, rectangle(0, -.637, .728, .618, .042)),
        (.478, rectangle(0, -.629, .728, .602, .042)),
        (.710, rectangle(0, -.607, .728, .558, .042))])
    hull.box((0, -.655, .297), (.491, .600, .170), P, .031)
    hull.box((0, -.398, .276), (.706, .137, .173), P, .017)
    hull.box((0, -.904, .306), (.711, .111, .143), P, .021)
    hull.box((0, -.950, .204), (.788, .086, .093), P, .025)
    hull.box((0, -.983, .160), (.459, .031, .043), M)
    hull.box((0, -.946, .415), (.640, .056, .052), P, .024)
    hull.box((0, -.963, .331), (.405, .034, .163), M, .019, 1)
    hull.box((0, -.981, .330), (.369, .006, .135), D)
    for j in range(5):
        hull.box((0, -.987, .275 + .027 * j), (.359, .011, .009), M)
    hull.box((0, -.991, .332), (.017, .011, .144), P)

    # The local Z direction runs up the windscreen.
    slope = math.atan2(.044, .232)
    glass = hull.frame((0, -.934, .478), X,
                       (0, cos(slope), -sin(slope)), (0, sin(slope), cos(slope)))
    for s in (-1, 1):
        g = glass.frame((0, 0, 0), (s, 0, 0))
        g.box((.159, -.005, .114), (.304, .019, .211), P, .021, 1)
        g.box((.159, -.017, .114), (.279, .013, .178), D, .014, 1)
        g.box((.159, -.025, .115), (.254, .006, .153), G, .009, 1)
        g.beam((.233, -.032, .021), (.150, -.032, .085), .008, .008, M, Y)
        g.beam((.065, -.036, .068), (.232, -.036, .095), .007, .007, D, Y)

        h = hull.frame((0, 0, 0), (s, 0, 0))
        h.box((.281, -.966, .313), (.127, .021, .084), D, .009, 1)
        h.box((.278, -.979, .315), (.094, .012, .046), M)
        h.box((.278, -.986, .320), (.073, .006, .026), P)
        h.box((.288, -.978, .368), (.155, .037, .017), P)
        h.box((.277, -.994, .203), (.087, .008, .042), D)
        h.box((.277, -.9975, .203), (.042, .005, .021), M)
        # Broad fender with downturned ends and a rubber flap.
        h.box((.334, -.649, .362), (.177, .321, .032), P)
        for sign in (-1, 1):
            h.beam((.334, -.649 + sign * .149, .363),
                   (.334, -.649 + sign * .203, .277), .177, .028)
        h.box((.327, -.460, .219), (.142, .013, .180), D)
        h.box((.326, -.393, .163), (.171, .128, .024), M)
        h.box((.379, -.396, .253), (.067, .104, .023), P)
        # The window and its seal sit proud of a separate tinted door skin.
        h.box((.367, -.563, .535), (.015, .407, .314), P, .019, 0)
        h.box((.377, -.563, .449), (.009, .374, .128), T, .012, 0)
        h.box((.378, -.563, .596), (.011, .359, .150), D, .016, 0)
        h.box((.385, -.563, .596), (.005, .329, .126), G, .011, 0)
        h.box((.389, -.654, .596), (.008, .011, .133), P)
        h.box((.388, -.429, .496), (.017, .061, .015), M)
        for y in (-.718, -.409):
            h.cylinder(0, y, .406, .381, .387, .008, 6, M)
        for z in (.415, .571):
            h.box((.385, -.755, z), (.023, .028, .046), M)
        h.beam((.362, -.792, .491), (.417, -.796, .573), .013, .013, M, Y)
        h.box((.415, -.801, .595), (.027, .047, .095), M, .006, 1)
        # Rear vertical air intakes and the narrow bonnet latches.
        h.box((.364, -.347, .517), (.026, .030, .282), M)
        h.box((.366, -.840, .431), (.018, .028, .047), M)

    hull.box((0, -.610, .717), (.758, .595, .027), P, .047)
    hull.box((0, -.605, .736), (.655, .485, .017), T, .029)
    hull.box((0, -.901, .702), (.665, .052, .019), P)
    for s in (-1, 1):
        hull.box((s * .338, -.609, .741), (.020, .446, .027), P)
        for y in (-.776, -.453):
            hull.box((s * .307, y, .747), (.019, .019, .010), M)
    hull.cylinder(2, -.123, -.668, .744, .758, .125, 14, M)
    hull.cylinder(2, -.123, -.668, .757, .775, .112, 14, P)
    hull.box((-.123, -.642, .781), (.075, .018, .014), M)
    hull.box((-.123, -.776, .765), (.102, .024, .036), P)
    # Rectangular armored ventilator beside the hatch.
    hull.box((.166, -.691, .753), (.150, .142, .020), P, .013)
    for n in range(4):
        hull.box((.166, -.738 + .031 * n, .765), (.112, .014, .008), M)
    for x, width, height in ((-.146, .250, .065), (.124, .233, .079)):
        hull.loft(2, [
            (.743, rectangle(x, -.436, width - .016, .119, .021)),
            (.770, rectangle(x, -.435, width, .139, .026)),
            (.744 + height, rectangle(x + .006, -.441, width - .026, .108, .022))], C)
        for f in (-.29, .29):
            hull.box((x + f * width, -.437, .746 + height),
                     (.018, .120, .010), M)


def tube_end(rack, x, z):
    # A clipped square surround transitions to a round recessed dark face.
    # The return lip is real geometry so the four mouths survive at low resolution.
    square = []
    for i in range(16):
        a, b = cos(i * TAU / 16), sin(i * TAU / 16)
        scale = min(.080 / max(abs(a), abs(b)), .140 / (abs(a) + abs(b)))
        square.append((x + scale * a, z + scale * b))
    rack.loft(1, [
        (.853, [(x + (a - x) * .925, z + (b - z) * .925) for a, b in square]),
        (.866, square), (.893, square),
        (.893, circle(x, z, .069, 16)), (.888, circle(x, z, .061, 16)),
        (.875, circle(x, z, .060, 16))],
        [P, P, P, M, D], (False, D))
    rack.box((x, .017, z), (.160, .034, .160), P, .016, 1)
    rack.box((x, -.001, z), (.124, .009, .124), M, .012, 1)
    rack.box((x, -.007, z), (.104, .006, .104), P)


def launcher(turret):
    turret.spin(2, 0, .543, [(.335, .220), (.363, .220), (.378, .203)], 20, [M, P])
    turret.box((0, .537, .389), (.383, .228, .030), M, .027)
    # In this frame Y runs from the breech end uphill toward the cab.
    angle = radians(24)
    rack = turret.frame((0, .846, .316), X, (0, -cos(angle), sin(angle)),
                        (0, sin(angle), cos(angle)))
    for s in (-1, 1):
        for z in (.081, .243):
            rack.box((s * .108, .444, z), (.151, .830, .151), P, .009, 1)
            tube_end(rack, s * .108, z)
    # Center channel, raised spine and four transverse retaining bands.
    rack.box((0, .440, .161), (.072, .816, .304), M)
    rack.box((0, .441, .319), (.043, .805, .013), P)
    for t in (.068, .311, .564, .812):
        rack.box((0, t, .162), (.430, .035, .329), P, .020, 1)
        for s in (-1, 1):
            rack.box((s * .154, t, .330), (.043, .042, .011), M)
    for s in (-1, 1):
        r = rack.frame((0, 0, 0), (s, 0, 0))
        r.box((.189, .440, .162), (.022, .806, .272), M)
        # Two broad side panels turn over the shoulders onto the top surface.
        for t in (.190, .689):
            r.box((.205, t, .172), (.016, .201, .243), T, .014, 0)
            r.box((.187, t, .309), (.052, .201, .030), T)
            for edge in (-.077, .077):
                r.cylinder(0, t + edge, .266, .212, .219, .010, 6, M)
        r.box((.203, .438, .225), (.013, .207, .147), P, .016, 0)
        r.box((.200, .440, .038), (.022, .800, .022), P)
        r.box((.027, .440, .159), (.014, .886, .016), M)
        for t in (.190, .440, .689):
            r.box((.111, t, .321), (.014, .176, .009), P)

        # Two tapered bearing cheeks straddle the rotating pedestal.
        h = turret.frame((0, 0, 0), (s, 0, 0))
        h.prism(0, .181, .224, [(.417, .378), (.648, .378), (.655, .458),
                                (.616, .582), (.510, .582), (.417, .440)])
        h.cylinder(0, .561, .539, .222, .233, .069, 14, M)
        h.cylinder(0, .561, .539, .232, .241, .048, 12, P)
        h.box((.243, .561, .539), (.008, .051, .016), M)
        h.beam((.170, .435, .395), (.170, .236, .617), .038, .040, M)
        h.beam((.170, .310, .534), (.170, .209, .646), .022, .024, P)


def radar(head):
    yaw, tilt = radians(22), radians(19)
    head = head.frame((0, 0, 0), (cos(yaw), sin(yaw), 0), (-sin(yaw), cos(yaw), 0))
    head.cylinder(2, 0, 0, 0, .041, .068, 12, P)
    head.box((0, 0, .096), (.067, .062, .136), M)
    head.box((0, .006, .134), (.099, .086, .048), P)
    head.cylinder(0, 0, .161, -.092, .092, .033, 10, M)
    for s in (-1, 1):
        head.beam((s * .067, .005, .147), (s * .067, .034, .253), .023, .028)
    # Slight yaw and upward tilt make the array legible from the overhead camera.
    panel = head.frame((0, .003, .240), X,
                         (0, cos(tilt), -sin(tilt)), (0, sin(tilt), cos(tilt)))
    panel.box((0, 0, 0), (.317, .032, .170), M, .012, 1)
    panel.box((0, -.018, 0), (.298, .009, .148), D, .007, 1)
    for x in (-.074, 0, .074):
        panel.box((x, -.024, 0), (.004, .004, .145), M)
    panel.box((0, -.024, 0), (.294, .003, .004), M)
    for s in (-1, 1):
        panel.box((s * .150, -.001, 0), (.015, .039, .120), P)
        panel.box((s * .101, .021, 0), (.017, .016, .149), M)
    panel.box((0, .024, 0), (.252, .019, .024), P)


# One UV set. Independent regions keep JPEG blocks and coarse mip levels from
# blending rubber into sand paint. Bounds are in pixels and end-exclusive.
SIZE = 1024
REGIONS = {
    P: (0, 0, 1024, 592),
    D: (0, 592, 544, 1024),
    M: (544, 592, 864, 1024),
    C: (864, 592, 1024, 816),
    G: (864, 816, 1024, 912),
    T: (864, 912, 1024, 1024),
}
TEXTURED = (P, D, M, C)


def raster_face(pixels, key, points, up):
    """Scan-convert a convex face, interpolating height along its UV edges."""
    low = min(v for u, v, z in points)
    high = max(v for u, v, z in points)
    base = bytes.fromhex(FINISH[key][0])
    color = (193, 168, 124)
    amount = {P: .27, D: .17, M: .22, C: .14}[key]
    # A small sun fade on upper faces, and some occlusion on undersides.
    value = .980 + .062 * max(up, 0) + .135 * min(up, 0)
    for y in range(math.ceil(low - .5), math.ceil(high - .5)):
        cy = y + .5
        hits = []
        for i, (u, v, z) in enumerate(points):
            u0, v0, z0 = points[i - 1]
            if (v0 <= cy < v) or (v <= cy < v0):
                f = (cy - v0) / (v - v0)
                hits.append((u0 + f * (u - u0), z0 + f * (z - z0)))
        if len(hits) < 2:
            continue
        left, zl = min(hits)
        right, zr = max(hits)
        slope = (zr - zl) / max(.00001, right - left)
        for x in range(math.ceil(left - .5), math.ceil(right - .5)):
            dx = x + .5 - left
            height = zl + slope * dx
            edge = min(dx, right - x - .5, cy - low, high - cy)
            grit = (((x * 7919) ^ (y * 104729) ^ (x * y * 13)) & 255) / 255 - .5
            wear = max(0, 1 - edge / 2.8) ** 2
            shade = value - wear * (.115 + .055 * grit) + grit * .027
            dust = amount * max(0, 1 - height / .535) ** 1.45
            idx = (y * SIZE + x) * 4
            for ch in range(3):
                pixels[idx + ch] = (base[ch] * shade * (1 - dust)
                                    + color[ch] * dust) / 255


def smart_region(objects, key, pixels):
    """Unwrap all pieces of one finish together, preserving source loop order."""
    coords, faces, sources = [], [], []
    for obj in objects:
        mesh = obj.data
        index = {}
        for poly in mesh.polygons:
            if mesh.materials[poly.material_index].name != key:
                continue
            face = []
            for vertex in poly.vertices:
                if vertex not in index:
                    index[vertex] = len(coords)
                    coords.append(obj.matrix_world @ mesh.vertices[vertex].co)
                face.append(index[vertex])
            faces.append(face)
            sources.append((mesh, tuple(poly.loop_indices), poly.normal.z))

    proxy = bpy.data.meshes.new("Unwrap")
    obj = bpy.data.objects.new("Unwrap", proxy)
    bpy.context.scene.collection.objects.link(obj)
    try:
        proxy.from_pydata(coords, [], faces)
        proxy.update()
        proxy.uv_layers.new(name="UVMap")
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        settings = dict(angle_limit=radians(59), island_margin=.005)
        if "margin_method" in bpy.ops.uv.smart_project.get_rna_type().properties:
            settings["margin_method"] = 'ADD'
        status = bpy.ops.uv.smart_project(**settings)
        bpy.ops.object.mode_set(mode='OBJECT')
        if 'FINISHED' not in status or len(proxy.polygons) != len(faces):
            raise RuntimeError("Could not unwrap " + key)
        uv = proxy.uv_layers.active.uv
        x0, y0, x1, y1 = REGIONS[key]
        # Fill unused texels with the same pigment as the islands around them.
        rgb = [v / 255 for v in bytes.fromhex(FINISH[key][0])]
        row = array('f', rgb + [1]) * (x1 - x0)
        for y in range(y0, y1):
            start = 4 * (y * SIZE + x0)
            pixels[start:start + len(row)] = row
        max_span = 0.0
        for poly, (mesh, loops, normal), face in zip(proxy.polygons, sources, faces):
            target = mesh.uv_layers.active.uv
            mapped = {proxy.loops[i].vertex_index: uv[i].vector[:] for i in poly.loop_indices}
            points = []
            for vid, li in zip(face, loops):
                u, v = mapped[vid]
                if not (-.001 <= u <= 1.001 and -.001 <= v <= 1.001):
                    raise ValueError("Invalid projected UV")
                a = x0 + 6 + u * (x1 - x0 - 12)
                b = y0 + 6 + v * (y1 - y0 - 12)
                target[li].vector = (a / SIZE, b / SIZE)
                points.append((a, b, coords[vid].z))
            max_span = max(max_span, max(p[0] for p in points) - min(p[0] for p in points))
            if key in TEXTURED:
                raster_face(pixels, key, points, normal)
        if max_span < 1:
            raise ValueError("Empty projection on " + key)
    finally:
        if obj.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(proxy)


def bake(objects, materials, path):
    """A small CPU color bake. No Cycles device, external libraries or add-ons."""
    for obj in objects:
        obj.data.uv_layers.new(name="UVMap", do_init=False)
    pixels = array('f', [0]) * (SIZE * SIZE * 4)
    for key in REGIONS:
        smart_region(objects, key, pixels)
    for obj in objects:
        obj.data.update()
    image = bpy.data.images.new("Dust", width=SIZE, height=SIZE,
                                alpha=False, float_buffer=False)
    try:
        image.colorspace_settings.name = 'sRGB'
        image.pixels.foreach_set(pixels)
        image.update()
        image.filepath_raw = path
        image.file_format = 'JPEG'
        if "quality" in image.bl_rna.functions["save"].parameters:
            image.save(quality=94)
        else:
            image.save()
    finally:
        bpy.data.images.remove(image)
    # Load the encoded bytes once, then reuse the same packed image in four slots.
    atlas = bpy.data.images.load(path, check_existing=False)
    atlas.name = "DesertFinish"
    atlas.pack()
    for key in TEXTURED:
        tree = materials[key].node_tree
        node = tree.nodes.new("ShaderNodeTexImage")
        node.name = "DesertFinish"
        node.location = (-470, 220)
        node.image = atlas
        tree.links.new(node.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])


def restore_flat(objects, materials):
    for mat in materials.values():
        tree = mat.node_tree
        tex = tree.nodes.get("DesertFinish")
        if tex is not None:
            tree.nodes.remove(tex)
        tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = mat.diffuse_color
    for obj in objects:
        mesh = obj.data
        while len(mesh.uv_layers):
            mesh.uv_layers.remove(mesh.uv_layers[0])
        mesh.update()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_glb(path, textured):
    """Read the binary container itself, including all material-split primitives."""
    with open(path, "rb") as stream:
        raw = stream.read()
    magic, version, length = struct.unpack_from("<4sII", raw)
    require((magic, version, length) == (b"glTF", 2, len(raw)), "Bad GLB header")
    require(length < 3_000_000, "GLB reached the 3 MB limit")
    count, tag = struct.unpack_from("<I4s", raw, 12)
    require(tag == b"JSON", "Missing GLB JSON")
    doc = json.loads(raw[20:20 + count].decode("utf-8"))
    byte_count, tag = struct.unpack_from("<I4s", raw, 20 + count)
    require(tag == b"BIN\x00" and 28 + count + byte_count == length,
            "Missing or truncated binary chunk")
    require(len(doc["buffers"]) == 1 and "uri" not in doc["buffers"][0],
            "Geometry must be embedded")
    require(not doc.get("animations") and not doc.get("cameras")
            and "KHR_lights_punctual" not in doc.get("extensionsUsed", []),
            "Unexpected scene content")

    nodes = doc["nodes"]
    ids = {node.get("name"): n for n, node in enumerate(nodes)}
    require(len(nodes) == 5 and set(ids) == {ROOT, *PIVOTS}, "Wrong nodes: " + str(ids))
    root = nodes[ids[ROOT]]
    require("mesh" not in root and set(root.get("children", [])) == {ids[n] for n in PIVOTS},
            "Root must directly own the four mesh nodes")
    scene = doc["scenes"][doc.get("scene", 0)]
    require(scene["nodes"] == [ids[ROOT]], "Expected one root")
    require(len(doc["meshes"]) == len({nodes[ids[n]]["mesh"] for n in PIVOTS}) == 4,
            "Expected four separate meshes")
    materials = doc["materials"]
    keys = [m.get("name") for m in materials]
    require(len(keys) == 6 and set(keys) == set(FINISH), "Wrong materials: " + str(keys))
    team = materials[keys.index(T)]["pbrMetallicRoughness"]
    require("baseColorTexture" not in team and all(
        abs(c - linear_rgb("808080")[0]) < .002
        for c in team.get("baseColorFactor", [1, 1, 1])[:3]), "TeamColor must be neutral")
    images = doc.get("images", [])
    if textured:
        require(len(images) == 1 and images[0].get("mimeType") == "image/jpeg"
                and "bufferView" in images[0] and "uri" not in images[0],
                "Expected one embedded JPEG")
        view = doc["bufferViews"][images[0]["bufferView"]]
        start = 28 + count + view.get("byteOffset", 0)
        require(raw[start:start + 2] == b"\xff\xd8", "Invalid JPEG payload")
        for key in TEXTURED:
            require("baseColorTexture" in materials[keys.index(key)]["pbrMetallicRoughness"],
                    "Missing color texture on " + key)
    else:
        require(not images, "Flat export still contains an image")

    accessors = doc["accessors"]
    total = 0
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    used, tinted = set(), set()
    wheel_min = math.inf
    for name, index in ids.items():
        node = nodes[index]
        x, y, z = PIVOTS.get(name, (0, 0, 0))
        offset = node.get("translation", [0, 0, 0])
        require("matrix" not in node and
                max(abs(a - b) for a, b in zip(offset, (x, z, -y))) < .00001,
                "Wrong Y-up pivot on " + name)
        require(node.get("scale", [1, 1, 1]) == [1, 1, 1] and
                node.get("rotation", [0, 0, 0, 1]) == [0, 0, 0, 1],
                "Unexpected node transformation on " + name)
        if name == ROOT:
            continue
        part_tris = 0
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            require(prim.get("mode", 4) == 4, "Non-triangle primitive")
            pos = accessors[prim["attributes"]["POSITION"]]
            n = accessors[prim["indices"]]["count"] if "indices" in prim else pos["count"]
            require(n > 0 and n % 3 == 0, "Broken triangle stream")
            part_tris += n // 3
            key = keys[prim["material"]]
            used.add(key)
            if key == T:
                tinted.add(name)
            if textured and key in TEXTURED:
                require("TEXCOORD_0" in prim["attributes"], "Missing UVs")
            for axis in range(3):
                lo[axis] = min(lo[axis], pos["min"][axis] + offset[axis])
                hi[axis] = max(hi[axis], pos["max"][axis] + offset[axis])
            if name == "Wheels":
                wheel_min = min(wheel_min, pos["min"][1] + offset[1])
        require(part_tris, "Empty mesh " + name)
        total += part_tris
        print("  %s: %d triangles" % (name, part_tris))
    require(used == set(FINISH) and tinted == {"Hull", "Turret"}, "Wrong panel assignments")
    require(6000 <= total <= 14000, "Triangle budget exceeded: %d" % total)
    require(abs(wheel_min) < .0001 and abs(lo[1]) < .0001, "Check wheel contact")
    require(abs(lo[2] + 1) < .002 and abs(hi[2] - 1) < .002,
            "Check footprint length and centering")
    require(.83 < hi[0] - lo[0] < .87 and abs(hi[0] + lo[0]) < .002,
            "Check width and centering")
    require(.92 < hi[1] < 1.0, "Check overall height")
    print("Verified %s, %d triangles, %d bytes, %d embedded images" %
          (path, total, length, len(images)))


def export(root, objects, textured):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in [root, *objects]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.context.view_layer.update()
    options = dict(filepath=GLB, check_existing=False, export_format='GLB',
                   use_selection=True, export_yup=True, export_apply=True,
                   export_materials='EXPORT', export_texcoords=textured,
                   export_normals=True, export_image_format='AUTO',
                   export_cameras=False, export_lights=False, export_animations=False)
    operator = bpy.ops.export_scene.gltf
    props = operator.get_rna_type().properties
    # Omitted switches on newer exporters are covered by the scene being empty
    # apart from the five selected nodes, and by checking the actual file.
    status = operator(**{k: v for k, v in options.items() if k in props})
    require('FINISHED' in status, "glTF exporter did not finish")
    check_glb(GLB, textured)


def temporary(suffix):
    handle, path = tempfile.mkstemp(prefix=".truck-", suffix=suffix, dir=HERE)
    os.close(handle)
    return path


def save_model(root, objects, materials):
    jpg = None
    try:
        jpg = temporary(".jpg")
        bake(objects, materials, jpg)
        export(root, objects, True)
    except Exception:
        traceback.print_exc()
        print("Textured pass failed. Retrying with the six flat finishes.")
        restore_flat(objects, materials)
        export(root, objects, False)
    finally:
        if jpg and os.path.isfile(jpg):
            os.remove(jpg)


def sand(scene):
    """Preview-only sand. A small vertex color field softens contact shadows."""
    xs = [-32] + [i / 40 for i in range(-38, 39)] + [32]
    ys = [-32] + [i / 40 for i in range(-54, 55)] + [32]
    vertices, faces, colors = [], [], []
    stride = len(xs)
    pigment = linear_rgb("D9C59E")
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            k = len(vertices)
            vertices.append((x, y, -.0004))
            if i and j:
                faces.append((k - stride - 1, k - stride, k, k - 1))
            shade = 1 - .34 * math.exp(-((x / .41) ** 4 + (y / .99) ** 8))
            for axle in AXLES:
                d = ((abs(x) - .332) / .103) ** 2 + ((y - axle) / .123) ** 2
                shade -= .50 * math.exp(-d)
            colors.append(tuple(c * shade for c in pigment[:3]) + (1,))
    mesh = bpy.data.meshes.new("Preview sand")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    contact = mesh.color_attributes.new(name="Contact", type='FLOAT_COLOR', domain='POINT')
    for item, color in zip(contact.data, colors):
        item.color = color
    plane = bpy.data.objects.new("Preview sand", mesh)
    scene.collection.objects.link(plane)
    mat = material("Preview sand", "D9C59E", .97, 0)
    mesh.materials.append(mat)
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    bsdf = nodes["Principled BSDF"]
    attr = nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Contact"
    coord = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 68
    noise.inputs["Detail"].default_value = 3
    link(coord.outputs["Object"], noise.inputs["Vector"])
    mix = nodes.new("ShaderNodeMixRGB")
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = .30
    link(attr.outputs["Color"], mix.inputs[1])
    link(noise.outputs["Fac"], mix.inputs[2])
    link(mix.outputs[0], bsdf.inputs["Base Color"])


def studio(scene):
    render = scene.render
    try:
        render.engine = 'BLENDER_EEVEE'
    except TypeError:
        render.engine = 'BLENDER_EEVEE_NEXT'
    eevee = getattr(scene, "eevee", None)
    if hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = 64
    render.resolution_x = render.resolution_y = 512
    render.resolution_percentage = 100
    render.pixel_aspect_x = render.pixel_aspect_y = 1
    render.film_transparent = False
    render.use_border = False
    render.use_file_extension = True
    render.image_settings.file_format = 'PNG'
    render.image_settings.color_mode = 'RGBA'
    render.image_settings.color_depth = '8'
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    world = bpy.data.worlds.new("Noon sky")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (.81, .89, 1, 1)
    bg.inputs["Strength"].default_value = .68
    sand(scene)

    def lamp(name, kind, location, energy, color):
        data = bpy.data.lights.new(name, kind)
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = location
        obj.rotation_euler = (Vector((0, 0, .3)) - Vector(location)).to_track_quat('-Z', 'Y').to_euler()
        data.energy = energy
        data.color = color
        return data

    sun = lamp("Desert sun", 'SUN', (3.4, -4.3, 8), 3.95, (1, .882, .717))
    sun.angle = radians(6)
    fill = lamp("Sky fill", 'AREA', (-2.1, 1.7, 3), 55, (.80, .88, 1))
    fill.size = 4
    data = bpy.data.cameras.new("Preview camera")
    camera = bpy.data.objects.new("Preview camera", data)
    scene.collection.objects.link(camera)
    data.type = 'ORTHO'
    data.clip_start = .01
    data.clip_end = 100
    scene.camera = camera
    return camera


def render_pair(objects):
    scene = bpy.context.scene
    camera = studio(scene)
    bpy.context.view_layer.update()
    verts = [obj.matrix_world @ v.co for obj in objects for v in obj.data.vertices]
    canvas = array('f', [0]) * (1024 * 512 * 4)
    path = temporary(".png")
    try:
        scene.render.filepath = path
        # The small elevation on the broadside keeps the sand under the tires visible.
        for panel, (azimuth, elevation) in enumerate(((39, 50), (90, 4))):
            a, e = radians(azimuth), radians(elevation)
            outward = Vector((sin(a) * cos(e), -cos(a) * cos(e), sin(e)))
            rotation = (-outward).to_track_quat('-Z', 'Y')
            inv = rotation.inverted()
            projected = [inv @ v for v in verts]
            l, r = min(p.x for p in projected), max(p.x for p in projected)
            b, t = min(p.y for p in projected), max(p.y for p in projected)
            camera.data.ortho_scale = max(r - l, t - b) * 1.155
            camera.rotation_euler = rotation.to_euler()
            camera.location = rotation @ Vector(((l + r) / 2, (b + t) / 2, 5))
            bpy.context.view_layer.update()
            result = bpy.ops.render.render(write_still=True)
            require('FINISHED' in result, "Eevee preview failed")
            frame = bpy.data.images.load(path, check_existing=False)
            try:
                require(tuple(frame.size) == (512, 512), "Unexpected panel size")
                rgba = array('f', [0]) * (512 * 512 * 4)
                frame.pixels.foreach_get(rgba)
                for row in range(512):
                    src = row * 2048
                    dst = row * 4096 + panel * 2048
                    canvas[dst:dst + 2048] = rgba[src:src + 2048]
            finally:
                bpy.data.images.remove(frame)
    finally:
        if os.path.isfile(path):
            os.remove(path)
        scene.render.filepath = PREVIEW
    # The two source frames already have the view transform. Copy their display
    # bytes to an sRGB image without applying AgX a second time.
    output = bpy.data.images.new("Truck preview", width=1024, height=512, alpha=True)
    output.colorspace_settings.name = 'sRGB'
    output.pixels.foreach_set(canvas)
    output.update()
    output.filepath_raw = PREVIEW
    output.file_format = 'PNG'
    output.save()
    with open(PREVIEW, "rb") as f:
        header = f.read(24)
    require(header[:8] == b"\x89PNG\r\n\x1a\n" and
            struct.unpack_from(">II", header, 16) == (1024, 512), "Bad preview PNG")
    print("Saved " + PREVIEW)


def main():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for key in FINISH:
        old = bpy.data.materials.get(key)
        if old is not None:
            bpy.data.materials.remove(old, do_unlink=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    scene.unit_settings.scale_length = 1.0
    root = bpy.data.objects.new(ROOT, None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = .125
    scene.collection.objects.link(root)
    materials = {key: material(key, *values) for key, values in FINISH.items()}
    batches = {name: Batch() for name in PIVOTS}
    hull = Space(batches["Hull"])
    running_gear(hull, Space(batches["Wheels"]))
    bed(hull)
    cab(hull)
    launcher(Space(batches["Turret"]))
    radar(Space(batches["Radar"], PIVOTS["Radar"]))
    estimate = sum(len(face) - 2 for b in batches.values() for face in b.faces)
    require(6000 <= estimate <= 14000, "Source triangle count: %d" % estimate)
    print("Source triangles before glTF conversion:", estimate)
    objects = [b.object(name, root, materials) for name, b in batches.items()]
    bpy.context.view_layer.update()
    save_model(root, objects, materials)
    render_pair(objects)


if __name__ == "__main__":
    main()
