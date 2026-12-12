"""Original RTS vehicle. Run from a factory startup in Blender 5.3.1."""

import json
import math
import os
import struct
import tempfile
import traceback
from array import array
from math import cos, sin, pi, radians

import bpy
from mathutils import Matrix, Quaternion, Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "guided-howitzer.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "UsaGuidedHowitzer"
RING = Vector((0.0, 0.236, 0.402))
PIVOT = Vector((0.0, -0.217, 0.536))
ELEVATION = radians(10)
REAR = 0.900
LENGTH, WIDTH, HEIGHT = 2.600, 1.100, 0.850
ATLAS = 1024

# Swatches share material slots. Only the atlas distinguishes shades within a slot.
P, LIGHT, SHADE, RUBBER, BLACK, STEEL, EDGE, OLIVE, WEB, LENS, TEAM = range(11)
SWATCHES = (
    ("Paint", "B29B75"), ("Paint", "BCA783"), ("Paint", "93805F"),
    ("Dark", "2E2F2C"), ("Dark", "191B19"),
    ("Metal", "494943"), ("Metal", "69675B"),
    ("Canvas", "5E6146"), ("Canvas", "474C38"),
    ("Glass", "232D2E"), ("TeamColor", "808080"),
)
# Base sRGB, roughness, metallic fraction
FINISH = {
    "Paint": ("B39D76", 0.81, 0.02),
    "Dark": ("2E2F2C", 0.83, 0.09),
    "Metal": ("4B4C46", 0.69, 0.52),
    "Canvas": ("5E6146", 0.85, 0.00),
    "Glass": ("252F30", 0.49, 0.14),
    "TeamColor": ("808080", 0.80, 0.00),
}


def rectangle(w, h):
    a, b = w * 0.5, h * 0.5
    return [(-a, -b), (a, -b), (a, b), (-a, b)]


def clipped(u0, u1, v0, v1, c):
    return [(u0+c, v0), (u1-c, v0), (u1, v0+c), (u1, v1-c),
            (u1-c, v1), (u0+c, v1), (u0, v1-c), (u0, v0+c)]


def frame(direction):
    w = Vector(direction).normalized()
    ref = Vector((0, 0, 1)) if abs(w.z) < 0.95 else Vector((0, 1, 0))
    u = ref.cross(w).normalized()
    return u, w.cross(u), w


class Part:
    """Accumulate indexed, outward-wound sections directly in one mesh per node."""

    def __init__(self, name, origin=(0, 0, 0)):
        self.name = name
        self.origin = Vector(origin)
        self.verts, self.faces, self.tones = [], [], []
        self.smooth_faces = []

    def section(self, rows, colours, closed=False):
        # Rings run counterclockwise as seen from the positive sweep axis.
        n = len(rows[0])
        count = len(rows) if closed else len(rows)-1
        shades = [colours]*count if isinstance(colours, int) else colours
        if len(shades) != count or n < 3 or any(len(row) != n for row in rows):
            raise ValueError("Invalid cross section in " + self.name)
        first = len(self.verts)
        for row in rows:
            self.verts.extend(tuple(Vector(p) - self.origin) for p in row)
        for i, shade in enumerate(shades):
            a = first + i*n
            b = first + ((i+1) % len(rows))*n
            for j in range(n):
                k = (j+1) % n
                self.faces.append((a+j, a+k, b+k, b+j))
                self.tones.append(shade)
        if not closed:
            end = first + n*(len(rows)-1)
            self.faces.extend((tuple(reversed(range(first, first+n))),
                               tuple(range(end, end+n))))
            self.tones.extend((shades[0], shades[-1]))

    def box(self, pos, size, tone=P, rot=None):
        x, y, z = size
        c = Vector(pos)
        def place(p):
            return c + (rot @ Vector(p) if rot is not None else Vector(p))
        self.section([[place((a, b, h)) for a, b in rectangle(x, y)]
                      for h in (-z/2, z/2)], tone)

    def beam(self, a, b, width, depth, tone=P):
        a, b = Vector(a), Vector(b)
        u, v, _ = frame(b-a)
        self.section([[p + u*x + v*y for x, y in rectangle(width, depth)]
                      for p in (a, b)], tone)

    def turn(self, pos, direction, profile, sides, colours):
        u, v, w = frame(direction)
        circle = [u*cos(2*pi*i/sides) + v*sin(2*pi*i/sides) for i in range(sides)]
        c = Vector(pos)
        # Smooth only the longitudinal faces. Caps, shoulders and armoured plates
        # keep their own normals, including the steps between wheel rims and tyres.
        if sides >= 12:
            for i, ((d0, r0), (d1, r1)) in enumerate(zip(profile, profile[1:])):
                if abs(d1-d0) > 2*abs(r1-r0):
                    first = len(self.faces)+i*sides
                    self.smooth_faces.extend(range(first, first+sides))
        self.section([[c + w*d + vec*r for vec in circle] for d, r in profile],
                     colours)

    def rod(self, a, b, radius, tone=STEEL, sides=8):
        direction = Vector(b)-Vector(a)
        self.turn(a, direction, [(0, radius), (direction.length, radius)], sides, tone)

    def deck(self, levels, colours):
        # z, left, right, forward, aft, corner cut
        self.section([[(x, y, z) for x, y in clipped(a, b, f, r, cut)]
                      for z, a, b, f, r, cut in levels], colours)

    def lid(self, pos, size, cut, tone=P):
        x, y, z = pos
        a, b, h = (v/2 for v in size)
        self.deck([(q, x-a, x+a, y-b, y+b, cut) for q in (z-h, z+h)], tone)

    def side(self, x, width, yz, tone):
        self.section([[(q, y, z) for y, z in yz] for q in (x-width/2, x+width/2)],
                     tone)

    def front(self, y, depth, xz, tone):
        self.section([[(x, q, z) for x, z in xz] for q in (y+depth/2, y-depth/2)],
                     tone)

    def materialize(self, parent, mats):
        mesh = bpy.data.meshes.new(self.name + "Geometry")
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        if mesh.validate(verbose=False):
            raise ValueError("Mesh required correction in " + self.name)
        used = {SWATCHES[t][0] for t in self.tones}
        slots = {}
        for name in mats:
            if name in used:
                slots[name] = len(slots)
                mesh.materials.append(mats[name])
        for poly, tone in zip(mesh.polygons, self.tones):
            poly.material_index = slots[SWATCHES[tone][0]]
        for i in self.smooth_faces:
            mesh.polygons[i].use_smooth = True
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        obj.location = self.origin
        self.obj = obj
        return obj


def running_gear(t):
    # The outside of each shoe lies on this outline. The first run is at ground level.
    outline = [(-.550, 0), (.550, 0), (.785, .062), (.823, .098),
               (.842, .143), (.842, .193), (.821, .240), (.778, .282),
               (.719, .299), (-.719, .299), (-.778, .282), (-.821, .240),
               (-.842, .193), (-.842, .143), (-.823, .098), (-.785, .062)]
    divisions = (18, 4, 1, 1, 1, 1, 1, 1, 24, 1, 1, 1, 1, 1, 1, 4)
    path = [Vector(p) for p in outline]
    inward = []
    for i, p in enumerate(path):
        d = (path[(i+1) % len(path)]-p).normalized()
        inward.append(Vector((-d.y, d.x)))
    offsets = [(inward[i-1]+n)/(1+inward[i-1].dot(n)) for i, n in enumerate(inward)]
    for s in (-1, 1):
        x = s*.438
        band = []
        for dx, inset in ((-.086, .009), (.086, .009), (.086, .026), (-.086, .026)):
            band.append([(x+dx, *tuple(p+inset*m)) for p, m in zip(path, offsets)])
        t.section(band, (BLACK, STEEL, RUBBER, STEEL), closed=True)
        for i, count in enumerate(divisions):
            step = (path[(i+1) % len(path)]-path[i])/count
            tilt = Matrix.Rotation(math.atan2(step.y, step.x), 3, 'X')
            for j in range(count):
                p = path[i]+step*(j+.5)
                q = p + inward[i]*.007
                t.box((x, *q), (.190, step.length-.0035, .014), STEEL, tilt)
                if i not in (0, 8):
                    q = p + inward[i]*.001
                    t.box((x, *q), (.132, step.length*.62, .007), RUBBER, tilt)

        axis = (s, 0, 0)
        # Rubber shoulders, a dished wheel face and a raised boss on each wheel.
        for i in range(6):
            y, z = (i-2.5)*.205, .121
            t.turn((0, y, z), axis,
                   [(.355, .088), (.370, .095), (.497, .095), (.509, .086),
                    (.509, .070), (.515, .065), (.502, .050), (.502, .024),
                    (.523, .021)], 16,
                   [RUBBER, RUBBER, RUBBER, BLACK, EDGE, SHADE, P, SHADE])
            for j in range(4):
                a = (j+.5)*pi/2
                t.turn((0, y+.036*cos(a), z+.036*sin(a)), axis,
                       [(.501, .005), (.508, .005)], 5, STEEL)

        for drive in (False, True):
            y = -.710 if drive else .710
            r = .090 if drive else .101
            t.turn((0, y, .169), axis,
                   [(.355, r-.009), (.364, r), (.502, r), (.516, r-.012),
                    (.516, .062), (.504, .050), (.525, .027)],
                   16, [STEEL, STEEL, EDGE, SHADE, STEEL, P])
            if drive:
                for i in range(10):
                    a = i*pi/5
                    t.box((x, y+.095*cos(a), .169+.095*sin(a)), (.160, .022, .030),
                          EDGE, Matrix.Rotation(a, 3, 'X'))
            for i in range(6):
                a = i*pi/3
                t.turn((0, y+.071*cos(a), .169+.071*sin(a)), axis,
                       [(.514, .008), (.519, .008)], 6, BLACK)


def hull(h):
    h.deck([(.099, -.322, .322, -.715, .730, .065),
            (.281, -.362, .362, -.852, .815, .059)], SHADE)
    h.deck([(.270, -.350, .350, -.841, .808, .052),
            (.304, -.487, .487, -.858, .815, .061),
            (.379, -.467, .467, -.649, .785, .047),
            (.387, -.452, .452, -.635, .775, .045)], [SHADE, P, LIGHT])
    h.turn((0, RING.y, 0), (0, 0, 1), [(.385, .346), (.399, .351), (.417, .346)],
           24, [STEEL, SHADE])

    for s in (-1, 1):
        # The continuous dark return behind the individual skirt plates shows at the seams.
        h.box((s*.450, -.003, .314), (.194, 1.636, .026), SHADE)
        h.box((s*.528, 0, .277), (.012, 1.484, .102), RUBBER)
        h.box((s*.537, 0, .332), (.026, 1.590, .016), LIGHT)
        for i in range(5):
            y = (i-2)*.314
            bottom = .226 if i in (0, 4) else .205
            h.side(s*.539, .014, clipped(y-.154, y+.154, bottom, .325, .015), P)
            h.box((s*.508, y, .341), (.057, .040, .013), SHADE)
            for offset in (-.110, .110):
                h.turn((0, y+offset, .302), (s, 0, 0),
                       [(.545, .007), (.550, .007)], 6, STEEL)
        # Set-back headlamp, rim, and a guard following the glacis.
        h.box((s*.387, -.762, .345), (.102, .075, .048), SHADE)
        h.box((s*.387, -.801, .348), (.071, .010, .028), LENS)
        h.box((s*.387, -.773, .374), (.108, .089, .012), LIGHT)
        h.beam((s*.267, -.848, .247), (s*.267, -.869, .277), .034, .034, STEEL)
        h.rod((s*.237, -.867, .275), (s*.297, -.867, .275), .011, EDGE)
        h.box((s*.479, .800, .267), (.123, .024, .088), RUBBER)

    # Driver's hatch, raised rim, hinges and three dull periscope panes.
    h.lid((-.247, -.473, .393), (.285, .288, .019), .052, STEEL)
    h.lid((-.247, -.473, .405), (.266, .264, .022), .048, LIGHT)
    for x in (-.345, -.149):
        h.box((x, -.349, .418), (.046, .047, .021), SHADE)
    for i in (-1, 0, 1):
        x, y = -.247+.076*i, -.585+.015*abs(i)
        h.box((x, y, .428), (.067, .045, .033), SHADE)
        h.box((x, y-.023, .430), (.056, .006, .019), LENS)
        h.box((x, y-.003, .446), (.070, .054, .007), P)
    h.rod((-.303, -.435, .424), (-.221, -.435, .424), .007, STEEL, 6)
    for x in (-.297, -.227):
        h.box((x, -.435, .419), (.009, .013, .016), STEEL)

    # Recessed-looking engine grille with two banks of angled louvres.
    h.lid((.250, -.445, .390), (.319, .348, .016), .021, SHADE)
    h.box((.250, -.445, .398), (.285, .315, .006), BLACK)
    for i in range(11):
        h.box((.250, -.590+i*.029, .406), (.277, .017, .013), OLIVE,
              Matrix.Rotation(.36, 3, 'X'))
    for x in (.107, .251, .393):
        h.box((x, -.445, .411), (.011, .329, .013), P)

    # The A silhouette is folded down along the nose, below the raised barrel.
    h.box((0, -.634, .395), (.290, .040, .019), SHADE)
    for s in (-1, 1):
        h.beam((s*.129, -.640, .405), (s*.020, -.813, .350), .025, .022, OLIVE)
        h.rod((s*.099, -.637, .407), (s*.160, -.637, .407), .017, STEEL)
        h.box((s*.037, -.813, .358), (.016, .047, .041), P)
    h.rod((-.055, -.815, .350), (.055, -.815, .350), .013, EDGE)
    h.box((0, -.727, .376), (.155, .017, .016), SHADE)

    # Folded rear blade, four ribs, raised edge and paired support arms.
    h.side(0, .744, [(.827, .148), (.854, .142), (.894, .346),
                     (.883, .364), (.868, .353)], SHADE)
    h.box((0, REAR-.012, .353), (.759, .024, .026), EDGE)
    h.box((0, .846, .158), (.758, .029, .027), STEEL)
    for x in (-.322, -.116, .116, .322):
        h.beam((x, .854, .158), (x, .890, .345), .025, .014, P)
    for s in (-1, 1):
        h.beam((s*.276, .741, .188), (s*.251, .868, .325), .052, .043, STEEL)
        h.rod((s*.215, .862, .322), (s*.294, .862, .322), .021, SHADE)


def crate(t, x, y, z, w, d, h):
    """Strapped olive stowage with an overhanging cover and two small clasps."""
    t.lid((x, y, z+h*.45), (w, d, h*.90), .009, WEB)
    t.lid((x, y, z+h*.93), (w+.008, d+.008, h*.16), .010, OLIVE)
    for s in (-1, 1):
        u = x+s*w*.30
        t.box((u, y, z+h*.51), (.013, d+.010, h*1.035), SHADE)
        t.box((u, y+d*.5+.006, z+h*.75), (.023, .007, .022), STEEL)


def roof(t):
    # Two broad flush panels share a neutral material even when the atlas is baked.
    for s in (-1, 1):
        x = s*.166
        t.lid((x, .306, .715), (.322, .419, .011), .023, SHADE)
        t.lid((x, .306, .722), (.308, .405, .009), .019, TEAM)
        for y in (.171, .446):
            t.box((s*.321, y, .728), (.035, .061, .016), P)
            t.rod((s*.321, y-.030, .733), (s*.321, y+.030, .733), .008, STEEL, 6)
        for y in (.134, .478):
            t.rod((s*.039, y, .726), (s*.039, y, .730), .006, STEEL, 6)

    # Low cupola and asymmetric remote mount, with clear daylight below its slender tube.
    t.turn((-.166, -.014, 0), (0, 0, 1),
           [(.710, .112), (.719, .112), (.728, .102), (.737, .102)],
           16, [STEEL, SHADE, LIGHT])
    t.turn((-.166, -.014, 0), (0, 0, 1),
           [(.735, .062), (.756, .062), (.775, .041)], 12, [STEEL, OLIVE])
    for s in (-1, 1):
        t.box((-.166+s*.032, -.027, .785), (.014, .095, .064), SHADE)
    t.box((-.166, -.054, .810), (.046, .157, .049), STEEL)
    t.box((-.166, -.037, .839), (.054, .091, .012), RUBBER)
    t.box((-.166, -.132, .808), (.057, .035, .037), OLIVE)
    t.turn((-.166, -.137, .810), (0, -1, 0),
           [(0, .014), (.073, .014), (.079, .009), (.218, .009),
            (.221, .012), (.251, .012)], 8, [STEEL, EDGE, RUBBER, EDGE, BLACK])
    t.rod((-.209, -.036, .794), (-.123, -.036, .794), .010, EDGE, 8)
    t.box((-.238, -.034, .796), (.077, .099, .071), OLIVE)
    t.box((-.238, -.034, .834), (.081, .103, .010), WEB)
    t.box((-.110, -.056, .819), (.038, .068, .043), P)
    t.box((-.110, -.091, .821), (.027, .006, .024), LENS)

    # Hooded rectangular sight, with the glass set back under the overhang.
    t.lid((.183, -.021, .725), (.196, .164, .026), .021, STEEL)
    t.lid((.183, -.022, .763), (.180, .145, .077), .017, P)
    t.box((.183, -.096, .772), (.145, .013, .056), RUBBER)
    t.box((.183, -.104, .773), (.118, .006, .038), LENS)
    t.box((.183, -.044, .804), (.189, .170, .013), LIGHT)
    t.box((.204, -.108, .773), (.009, .009, .046), SHADE)

    for x in (-.176, .176):
        crate(t, x, .579, .712, .238, .094, .069)
    # Offset whip behind the side panel. The very top defines model height.
    t.box((.386, .520, .623), (.057, .070, .063), P)
    t.turn((.397, .520, 0), (0, 0, 1),
           [(.650, .022), (.680, .022), (.706, .012)], 8, [STEEL, RUBBER])
    t.rod((.397, .520, .701), (.406, .575, .844), .0038, STEEL, 6)
    t.rod((.406, .575, .839), (.406, .575, HEIGHT), .005, RUBBER, 6)


def turret(t):
    # Large uninterrupted side faces, short bevels at the back, deeper cheeks in front.
    rows = []
    for z, w, front, back, cheek in (
            (.412, .344, -.165, .631, .108),
            (.457, .390, -.209, .673, .113),
            (.671, .390, -.209, .673, .113),
            (.703, .367, -.186, .650, .101),
            (.713, .354, -.174, .638, .096)):
        outline = [(-w+cheek, front), (w-cheek, front), (w, front+cheek),
                   (w, back-.044), (w-.044, back), (-w+.044, back),
                   (-w, back-.044), (-w, front+cheek)]
        rows.append([(x, y, z) for x, y in outline])
    t.section(rows, [SHADE, P, P, LIGHT])
    t.front(-.211, .040, clipped(-.172, .172, .435, .655, .035), SHADE)
    for s in (-1, 1):
        t.box((s*.171, -.226, .544), (.039, .072, .170), P)
        t.turn((0, PIVOT.y, PIVOT.z), (s, 0, 0),
               [(.148, .067), (.187, .067), (.196, .056)], 12, [SHADE, STEEL])
        t.side(s*.394, .015, clipped(-.065, .408, .486, .645, .021), SHADE)
        t.side(s*.403, .009, clipped(-.054, .397, .498, .633, .015), TEAM)
        for y in (-.034, .377):
            for z in (.520, .611):
                t.turn((0, y, z), (s, 0, 0), [(.406, .007), (.413, .007)], 6, EDGE)
        # Rails stand proud of the upper side ledge.
        t.rod((s*.412, -.045, .662), (s*.412, .396, .662), .006, STEEL, 6)
        for y in (-.038, .174, .385):
            t.box((s*.400, y, .659), (.032, .014, .013), SHADE)

        # Short angled clusters on the two front corners.
        angle = s*radians(44)
        t.box((s*.344, -.163, .541), (.143, .051, .068), OLIVE,
              Matrix.Rotation(angle, 3, 'Z'))
        for i in (-1, 0, 1):
            t.turn((s*(.345+i*.033), -.164+i*.033, .549),
                   (s*(.64+i*.09), -.68+i*.07, .69),
                   [(0, .020), (.069, .020), (.072, .023), (.083, .023), (.085, .018)],
                   8, [SHADE, STEEL, RUBBER, BLACK])

        # Bustle shelves flank a recessed central door. Leave a gap around the hinges.
        t.lid((s*.270, .729, .495), (.216, .219, .029), .020, SHADE)
        crate(t, s*.270, .752, .509, .182, .134, .121)
        t.box((s*.270, .833, .556), (.216, .013, .023), STEEL)
        for x in (.169, .371):
            t.box((s*x, .752, .552), (.012, .173, .021), STEEL)
            t.box((s*x, .830, .527), (.013, .013, .066), SHADE)
        t.side(s*.394, .019, clipped(.431, .598, .487, .581, .014), OLIVE)
        t.box((s*.408, .515, .577), (.020, .174, .015), WEB)
        for y in (.461, .568):
            t.box((s*.409, y, .534), (.015, .015, .092), SHADE)

    t.front(.677, .023, clipped(-.154, .154, .442, .669, .025), STEEL)
    t.front(.690, .017, clipped(-.141, .141, .451, .661, .022), P)
    t.front(.701, .009, clipped(-.104, .104, .480, .635, .013), SHADE)
    for z in (.497, .614):
        t.rod((-.132, .704, z-.025), (-.132, .704, z+.025), .011, EDGE)
        t.box((-.111, .703, z), (.063, .014, .021), P)
    t.box((.096, .715, .546), (.013, .023, .073), STEEL)
    t.box((.076, .723, .574), (.052, .013, .012), EDGE)
    roof(t)


def gun(g):
    # In this node's space the tube points straight down -Y. The node supplies elevation.
    rows = []
    for d, w, h, cut in [(-.067, .139, .088, .031), (.029, .146, .095, .033),
                         (.101, .116, .078, .025), (.116, .104, .070, .020)]:
        rows.append([(x, -d, z) for x, z in clipped(-w, w, -h, h, cut)])
    g.section(rows, [SHADE, P, LIGHT])
    for s in (-1, 1):
        for z in (-.045, .045):
            g.rod((s*.078, -.114, z), (s*.078, -.123, z), .008, STEEL, 6)

    def tube(profile, colours, n=16):
        g.turn((0, 0, 0), (0, -1, 0), profile, n, colours)

    tube([(.111, .062), (.128, .062), (.134, .058), (.198, .055),
          (.203, .051), (.218, .051), (.222, .043)],
         [STEEL, EDGE, SHADE, P, STEEL, RUBBER])
    half = .047
    tip = (LENGTH-REAR+PIVOT.y-half*sin(ELEVATION))/cos(ELEVATION)
    tube([(.210, .038), (.315, .036), (.443, .035), (.650, .032),
          (tip-.251, .026), (tip-.219, .026)], [SHADE, P, P, P, SHADE])
    # Interrupted shoulders give the evacuator a distinct silhouette at game scale.
    tube([(.437, .036), (.452, .046), (.466, .046), (.475, .050),
          (.608, .050), (.616, .046), (.628, .046), (.650, .033)],
         [SHADE, STEEL, LIGHT, P, LIGHT, SHADE, P])
    tube([(tip-.256, .028), (tip-.250, .034), (tip-.227, .034),
          (tip-.216, .046), (tip-.194, .046)], [STEEL, SHADE, STEEL, RUBBER])

    # Open transverse windows and two annular, clipped rectangular baffles.
    # A dark inset behind the windows terminates the purely visual recess.
    def rim(d, w, h, square):
        row = []
        for i in range(16):
            u, v = cos(i*pi/8), sin(i*pi/8)
            k = max(abs(u), abs(v), (abs(u)+abs(v))/1.74) if square else 1.0
            row.append((w*u/k, -d, h*v/k))
        return row

    for d in (tip-.092, tip):
        g.section([rim(d-.027, .071, half, True), rim(d, .071, half, True),
                   rim(d, .029, .029, False), rim(d-.027, .029, .029, False)],
                  [STEEL, EDGE, BLACK, RUBBER], closed=True)
    for s in (-1, 1):
        g.box((0, -(tip-.111), s*.038), (.095, .207, .014), STEEL)
    tube([(tip-.210, .044), (tip-.191, .044), (tip-.187, .030)],
         [STEEL, BLACK])


def linear_rgb(code):
    def channel(byte):
        v = byte/255.0
        return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4
    return tuple(channel(c) for c in bytes.fromhex(code)) + (1.0,)


def finish(name, code, rough, metal):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    mat.diffuse_color = linear_rgb(code)
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs["Base Color"].default_value = mat.diffuse_color
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    return mat


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    mats = {name: finish(name, *args) for name, args in FINISH.items()}
    root = bpy.data.objects.new(ROOT, None)
    scene.collection.objects.link(root)
    h, t = Part("Hull"), Part("Tracks")
    tower, tube = Part("Turret", RING), Part("Gun")
    hull(h)
    running_gear(t)
    turret(tower)
    gun(tube)
    for part in (h, t, tower):
        part.materialize(root, mats)
    obj = tube.materialize(tower.obj, mats)
    obj.location = PIVOT-RING
    obj.rotation_euler.x = -ELEVATION
    bpy.context.view_layer.update()
    return scene, mats, [h, t, tower, tube]


# One shared UV layout. A temporary mesh permits a single Smart UV Project pass
# across all four pivot spaces without putting the deliverable meshes in edit mode.
def project(parts):
    verts, faces, targets = [], [], []
    for part in parts:
        ob = part.obj
        mesh = ob.data
        layer = mesh.uv_layers.new(name="UVMap")
        world = [ob.matrix_world @ v.co for v in mesh.vertices]
        offset = len(verts)
        verts.extend(world)
        for face in mesh.polygons:
            tone = part.tones[face.index]
            ids = list(face.vertices)
            if face.area >= .0016 and tone not in (BLACK, TEAM, LENS):
                faces.append([i+offset for i in ids])
                targets.append((part, face.index, offset))
            else:
                # Small features sample a continuous height ramp for their swatch.
                for j, loop in enumerate(face.loop_indices):
                    z = world[ids[j]].z
                    u = (tone+.5+.08*cos(2*pi*j/len(ids)))/len(SWATCHES)
                    v = (9+min(1, max(0, z/.42))*77+sin(2*pi*j/len(ids)))/ATLAS
                    layer.uv[loop].vector = (u, v)
    proxy = bpy.data.meshes.new("AtlasProjection")
    proxy.from_pydata(verts, [], faces)
    proxy.update()
    proxy.uv_layers.new(name="UVMap")
    tmp = bpy.data.objects.new("Projection", proxy)
    bpy.context.scene.collection.objects.link(tmp)
    try:
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action='DESELECT')
        tmp.select_set(True)
        bpy.context.view_layer.objects.active = tmp
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        result = bpy.ops.uv.smart_project(angle_limit=radians(64), margin_method='ADD',
                                          island_margin=.009, correct_aspect=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        if 'FINISHED' not in result or len(proxy.polygons) != len(faces):
            raise RuntimeError("Smart projection failed")
        coords = [tuple(item.vector) for item in proxy.uv_layers.active.uv]
        xs, ys = zip(*coords)
        left, bottom = min(xs), min(ys)
        sx = (ATLAS-16)/(max(xs)-left)
        sy = (ATLAS-112)/(max(ys)-bottom)
        for p, (part, original, offset) in zip(proxy.polygons, targets):
            dest = part.obj.data
            layer = dest.uv_layers.active
            corners = {proxy.loops[i].vertex_index-offset: coords[i] for i in p.loop_indices}
            for i in dest.polygons[original].loop_indices:
                u, v = corners[dest.loops[i].vertex_index]
                layer.uv[i].vector = ((8+(u-left)*sx)/ATLAS, (104+(v-bottom)*sy)/ATLAS)
    finally:
        if tmp.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(tmp, do_unlink=True)
        bpy.data.meshes.remove(proxy)


RGB = [tuple(bytes.fromhex(code)) for _, code in SWATCHES]


def pigment(tone, z, lift=0, wear=0.0, grain=0):
    dust = max(0.0, min(1.0, 1-z/.405))
    dust = .43*dust*dust
    if tone in (LENS, BLACK, TEAM):
        dust = 0
    rgb = RGB[tone]
    return bytes(max(0, min(255, int(((c+lift)*(1-dust)+sand*dust)*(1-wear)+grain+.5)))
                 for c, sand in zip(rgb, (188, 160, 118)))


def raster_triangle(pixels, points, boundary, tone, lift):
    # Unnormalised barycentric coordinates also give distances to the real polygon
    # edges. Internal tessellation diagonals receive no wear.
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = points
    det = (bx-ax)*(cy-ay)-(cx-ax)*(by-ay)
    if abs(det) < 1.e-7:
        return
    def altitude(dx, dy):
        return abs(det)/max(.00001, math.hypot(dx, dy))
    ha, hb, hc = altitude(bx-cx, by-cy), altitude(cx-ax, cy-ay), altitude(ax-bx, ay-by)
    for y in range(math.floor(min(ay, by, cy)), math.ceil(max(ay, by, cy))):
        dy = y+.5-cy
        for x in range(math.floor(min(ax, bx, cx)), math.ceil(max(ax, bx, cx))):
            dx = x+.5-cx
            a = ((by-cy)*dx+(cx-bx)*dy)/det
            b = ((cy-ay)*dx+(ax-cx)*dy)/det
            c = 1-a-b
            if min(a, b, c) < -1.e-6:
                continue
            edge = min(a*ha if boundary[0] else 100,
                       b*hb if boundary[1] else 100, c*hc if boundary[2] else 100)
            noise = ((x*73856093) ^ (y*19349663) ^ ((x+y)*83492791)) % 97
            wear = .19*max(0, 1-edge/2.2)**2
            if edge < .85 and noise < 12 and tone in (P, LIGHT, SHADE, OLIVE):
                wear += .21
            pixels[y*ATLAS+x] = pigment(tone, a*az+b*bz+c*cz, lift, wear, noise % 5-2)


def bake_pixels(parts):
    n = ATLAS
    pixels = [None]*(n*n)
    for y in range(96):
        ramp = [pigment(i, .42*(y-9)/77) for i in range(len(SWATCHES))]
        pixels[y*n:(y+1)*n] = [ramp[x*len(ramp)//n] for x in range(n)]
    for part in parts:
        mesh = part.obj.data
        world = part.obj.matrix_world
        normals = world.to_3x3()
        heights = [(world @ v.co).z for v in mesh.vertices]
        uv = mesh.uv_layers.active.uv
        mesh.calc_loop_triangles()
        for tri in mesh.loop_triangles:
            face = mesh.polygons[tri.polygon_index]
            loops = tuple(tri.loops)
            if uv[loops[0]].vector.y*n < 100:
                continue
            tone = part.tones[face.index]
            lift = 5 if tone == P and (normals @ face.normal).z > .65 else 0
            points = [(uv[i].vector.x*n, uv[i].vector.y*n, heights[mesh.loops[i].vertex_index])
                      for i in loops]
            edges = [abs(loops[(k+1) % 3]-loops[(k+2) % 3]) in (1, face.loop_total-1)
                     for k in range(3)]
            raster_triangle(pixels, points, edges, tone, lift)
    # Extend colour beyond each island to protect the edges during downsampling.
    for _ in range(5):
        old = pixels.copy()
        for i in range(96*n, len(old)-n):
            if old[i] is None:
                pixels[i] = old[i-1] or old[i+1] or old[i-n] or old[i+n]
    return pixels


def bake(scene, parts, mats, work):
    # A CPU colour bake avoids any dependence on a Cycles device or ray settings.
    project(parts)
    pixels = bake_pixels(parts)
    lut = [linear_rgb("%02x0000" % i)[0] for i in range(256)]
    rgba = array('f')
    for pixel in pixels:
        r, g, b = pixel or RGB[P]
        rgba.extend((lut[r], lut[g], lut[b], 1.0))
    del pixels
    canvas = bpy.data.images.new("ColourBake", width=ATLAS, height=ATLAS,
                                 alpha=False, float_buffer=True)
    filename = os.path.join(work, "desert-finish.jpg")
    try:
        canvas.pixels.foreach_set(rgba)
        canvas.update()
        scene.view_settings.view_transform = 'Standard'
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.image_settings.quality = 96
        canvas.save_render(filepath=filename, scene=scene)
    finally:
        bpy.data.images.remove(canvas)
    atlas = bpy.data.images.load(filename, check_existing=False)
    atlas.colorspace_settings.name = 'sRGB'
    atlas.pack()
    for name, mat in mats.items():
        if name == "TeamColor":
            continue
        tree = mat.node_tree
        bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = atlas
        tex.location = (-530, 300)
        tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    print("Baked and packed one 1024 x 1024 JPEG.")


def flat_colours(parts, mats):
    for mat in mats.values():
        tree = mat.node_tree
        for node in list(tree.nodes):
            if node.type == 'TEX_IMAGE':
                tree.nodes.remove(node)
    for part in parts:
        layers = part.obj.data.uv_layers
        while len(layers):
            layers.remove(layers[0])


def export_model(parts, root, textured):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in [root] + [p.obj for p in parts]:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.context.view_layer.update()
    result = bpy.ops.export_scene.gltf(
        filepath=GLB, export_format='GLB', use_selection=True, export_yup=True,
        export_apply=True, export_materials='EXPORT', export_texcoords=textured,
        export_normals=True, export_image_format='JPEG', export_keep_originals=False,
        export_cameras=False, export_lights=False, export_animations=False,
        export_skins=False, export_morph=False, export_extras=False)
    if 'FINISHED' not in result:
        raise RuntimeError("Binary glTF export did not finish")


def require(test, problem):
    if not test:
        raise ValueError("GLB validation failed: " + problem)


def read_glb():
    with open(GLB, "rb") as stream:
        raw = stream.read()
    magic, version, size = struct.unpack_from("<4sII", raw)
    require((magic, version, size) == (b"glTF", 2, len(raw)), "bad header")
    require(size < 3_000_000, "file size is %d bytes" % size)
    json_size, kind = struct.unpack_from("<I4s", raw, 12)
    require(kind == b"JSON", "missing JSON chunk")
    doc = json.loads(raw[20:20+json_size].decode("utf-8"))
    offset = 20+json_size
    bin_size, kind = struct.unpack_from("<I4s", raw, offset)
    require(kind == b"BIN\0" and offset+8+bin_size == size, "missing binary payload")
    require(len(doc["buffers"]) == 1 and "uri" not in doc["buffers"][0],
            "external mesh data")
    return doc, memoryview(raw)[offset+8:], size


def node_matrix(node):
    if "matrix" in node:
        a = node["matrix"]
        return Matrix([a[i:i+4] for i in range(0, 16, 4)]).transposed()
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    return Matrix.LocRotScale(Vector(node.get("translation", (0, 0, 0))),
                              Quaternion((w, x, y, z)), Vector(node.get("scale", (1, 1, 1))))


def accessor(doc, binary, index, positions):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    if positions:
        require(acc["type"] == "VEC3" and acc["componentType"] == 5126,
                "expected float positions")
        fmt = struct.Struct("<3f")
    else:
        require(acc["type"] == "SCALAR" and acc["componentType"] in (5121, 5123, 5125),
                "expected unsigned indices")
        fmt = struct.Struct({5121: "<B", 5123: "<H", 5125: "<I"}[acc["componentType"]])
    start = view.get("byteOffset", 0)+acc.get("byteOffset", 0)
    stride = view.get("byteStride", fmt.size)
    for i in range(acc["count"]):
        values = fmt.unpack_from(binary, start+i*stride)
        yield values if positions else values[0]


def validate(textured):
    doc, binary, size = read_glb()
    nodes = doc["nodes"]
    children = {ROOT: {"Hull", "Tracks", "Turret"}, "Turret": {"Gun"},
                "Hull": set(), "Tracks": set(), "Gun": set()}
    ids = {node["name"]: i for i, node in enumerate(nodes)}
    require(len(nodes) == len(children) and set(ids) == set(children), "wrong nodes")
    require(doc["scenes"][doc.get("scene", 0)]["nodes"] == [ids[ROOT]], "wrong root")
    require(not doc.get("cameras") and not doc.get("animations") and not doc.get("skins")
            and "KHR_lights_punctual" not in doc.get("extensions", {}), "non-model data")
    for name, allowed in children.items():
        node = nodes[ids[name]]
        links = node.get("children", [])
        require(len(links) == len(allowed) and {nodes[i]["name"] for i in links} == allowed,
                "wrong children of " + name)
        require(("mesh" in node) == (name != ROOT), "wrong mesh assignment on " + name)

    names = [m["name"] for m in doc["materials"]]
    require(len(names) == 6 and set(names) == set(FINISH), "materials " + repr(names))
    neutral = doc["materials"][names.index("TeamColor")]["pbrMetallicRoughness"]
    tint = neutral.get("baseColorFactor", [1, 1, 1, 1])
    require("baseColorTexture" not in neutral and
            all(abs(tint[i]-linear_rgb("808080")[i]) < .01 for i in range(3)),
            "TeamColor must remain plain mid-grey")
    images = doc.get("images", [])
    require(len(images) == int(textured), "unexpected image count")
    if textured:
        image = images[0]
        require(image.get("mimeType") == "image/jpeg" and "bufferView" in image
                and "uri" not in image, "expected an embedded JPEG")
        for mat in doc["materials"]:
            if mat["name"] != "TeamColor":
                require("baseColorTexture" in mat["pbrMetallicRoughness"],
                        "missing atlas on " + mat["name"])

    # glTF uses Y for height and +Z for the vehicle's nose. Read the actual indexed
    # vertices through the complete hierarchy, including the Gun's local rotation.
    world = {}
    expected = {ROOT: (0, 0, 0), "Hull": (0, 0, 0), "Tracks": (0, 0, 0),
                "Turret": (RING.x, RING.z, -RING.y), "Gun": (PIVOT.x, PIVOT.z, -PIVOT.y)}
    used, counts, points = set(), {}, []
    for name in (ROOT, "Hull", "Tracks", "Turret", "Gun"):
        node = nodes[ids[name]]
        local = node_matrix(node)
        world[name] = local if name == ROOT else world["Turret" if name == "Gun" else ROOT] @ local
        require((world[name].translation-Vector(expected[name])).length < .0001,
                "wrong pivot on " + name)
        if name == ROOT:
            continue
        counts[name] = 0
        part_points = []
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            require(prim.get("mode", 4) == 4, "expected triangular primitives")
            material = names[prim["material"]]
            used.add(material)
            require(material != "TeamColor" or name == "Turret", "misplaced tint panel")
            if textured and material != "TeamColor":
                require("TEXCOORD_0" in prim["attributes"] and "TEXCOORD_1" not in prim["attributes"],
                        "expected a single UV layer")
            positions = list(accessor(doc, binary, prim["attributes"]["POSITION"], True))
            indices = (list(accessor(doc, binary, prim["indices"], False))
                       if "indices" in prim else range(len(positions)))
            require(len(indices) % 3 == 0, "incomplete triangle")
            counts[name] += len(indices)//3
            part_points.extend(world[name] @ Vector(positions[i]) for i in set(indices))
        require(counts[name] > 0, "empty part " + name)
        if name == "Tracks":
            require(abs(min(p.y for p in part_points)) < .0001, "tracks above or below ground")
        if name == "Gun":
            require(abs(max(p.z for p in part_points)-(LENGTH-REAR)) < .01, "gun direction")
        points.extend(part_points)
    require(used == set(FINISH), "missing material assignments")
    total = sum(counts.values())
    require(8000 <= total <= 18000, "%d triangles" % total)
    lo = [min(p[i] for p in points) for i in range(3)]
    hi = [max(p[i] for p in points) for i in range(3)]
    require(all(math.isfinite(v) for p in points for v in p), "non-finite coordinates")
    for i, length in enumerate((WIDTH, HEIGHT, LENGTH)):
        require(abs(hi[i]-lo[i]-length) <= .01, "incorrect size along " + "XYZ"[i])
    require(hi[1] <= .95 and abs(lo[1]) < .0001 and abs(lo[2]+REAR) <= .01
            and abs(hi[0]+lo[0]) <= .01, "incorrect ground placement or overhang")
    print("Verified", size, "bytes,", total, "triangles", counts)
    print("glTF world bounds", lo, hi)


def studio(scene):
    # Created only after the exported file has passed validation.
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except (TypeError, ValueError):
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.exposure = -.14
    world = bpy.data.worlds.new("Desert daylight")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    sky = next(node for node in world.node_tree.nodes if node.type == 'BACKGROUND')
    sky.inputs["Color"].default_value = (.64, .73, .87, 1)
    sky.inputs["Strength"].default_value = .48

    def light(name, kind, xyz, colour, power):
        data = bpy.data.lights.new(name, type=kind)
        data.color, data.energy = colour, power
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = xyz
        obj.rotation_euler = (-Vector(xyz)).to_track_quat('-Z', 'Y').to_euler()
        return data

    sun = light("Noon", 'SUN', (.42, -.47, 1.34), (1, .89, .73), 2.65)
    sun.angle = radians(7)
    fill = light("Sky fill", 'AREA', (2.0, 1.4, 3.5), (.79, .86, 1), 95)
    fill.shape, fill.size = 'DISK', 5.0
    floor = bpy.data.meshes.new("Sand surface")
    floor.from_pydata([(x, y, -.001) for x, y in rectangle(126, 126)], [], [(0, 1, 2, 3)])
    floor.update()
    ground = bpy.data.objects.new("Preview ground", floor)
    scene.collection.objects.link(ground)
    sand = finish("Preview sand", "D6BD93", .97, 0)
    floor.materials.append(sand)
    tree = sand.node_tree
    bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    coord = tree.nodes.new('ShaderNodeTexCoord')
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs["Scale"].default_value = 5
    noise.inputs["Detail"].default_value = 6
    noise.inputs["Roughness"].default_value = .68
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = linear_rgb("BEA47A")
    ramp.color_ramp.elements[1].color = linear_rgb("EAD6B0")
    tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    camera = bpy.data.cameras.new("Orthographic preview")
    camera.type = 'ORTHO'
    camera.clip_start, camera.clip_end = .1, 140
    cam = bpy.data.objects.new("Preview camera", camera)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def preview(scene, parts, work):
    cam = studio(scene)
    vertices = [p.obj.matrix_world @ v.co for p in parts for v in p.obj.data.vertices]
    def view(filename, azimuth, elevation):
        a, e = radians(azimuth), radians(elevation)
        ray = Vector((sin(a)*cos(e), -cos(a)*cos(e), sin(e)))
        rot = (-ray).to_track_quat('-Z', 'Y')
        inv = rot.inverted()
        projected = [inv @ v for v in vertices]
        xs = [q.x for q in projected]
        ys = [q.y for q in projected]
        scale = max(max(xs)-min(xs), max(ys)-min(ys))/.874
        cx, cy = (max(xs)+min(xs))/2, (max(ys)+min(ys))/2
        cam.data.ortho_scale = scale
        cam.rotation_euler = rot.to_euler()
        cam.location = rot @ Vector((cx, cy-.014*scale, 48))
        scene.render.filepath = os.path.join(work, filename)
        bpy.context.view_layer.update()
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("Eevee render failed")
        tile = bpy.data.images.load(scene.render.filepath, check_existing=False)
        try:
            pixels = array('f', [0.0])*(512*512*4)
            tile.pixels.foreach_get(pixels)
            return pixels
        finally:
            bpy.data.images.remove(tile)

    left = view("quarter.png", 38, 50)
    right = view("profile.png", 90, 4)
    # Copy the display-referred tiles without applying a second view transform.
    joined = array('f')
    stride = 512*4
    for i in range(0, len(left), stride):
        joined.extend(left[i:i+stride])
        joined.extend(right[i:i+stride])
    image = bpy.data.images.new("Two views", width=1024, height=512,
                                alpha=False, float_buffer=False)
    image.pixels.foreach_set(joined)
    image.update()
    image.filepath_raw = PREVIEW
    image.file_format = 'PNG'
    image.save()
    with open(PREVIEW, "rb") as stream:
        header = stream.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", header[16:24]) != (1024, 512):
        raise RuntimeError("Invalid preview output")
    print("Saved", PREVIEW)


def main():
    scene, mats, parts = build()
    root = parts[0].obj.parent
    with tempfile.TemporaryDirectory(prefix=".howitzer-", dir=HERE) as work:
        try:
            bake(scene, parts, mats, work)
            export_model(parts, root, True)
            validate(True)
        except Exception:
            # This also handles image packing or JPEG conversion failures in the exporter.
            traceback.print_exc()
            print("Retrying with flat material colours.")
            flat_colours(parts, mats)
            export_model(parts, root, False)
            validate(False)
        preview(scene, parts, work)


if __name__ == "__main__":
    main()
