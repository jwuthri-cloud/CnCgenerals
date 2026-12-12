"""Build the six-wheel desert recovery truck. Run with Blender 5.3.1 in background mode."""

import json
import math
import os
import struct
import traceback
from array import array
from math import cos, sin, pi, radians

import bpy
from mathutils import Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "repair-truck.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "UsaRepairTruck"
SLEW = (0.154, 0.717, 0.383)
ZERO = (0.0, 0.0, 0.0)
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
TAU = 2.0 * pi
SIZE = 1024

# A finish identifies a material and the local colour to bake into the shared map.
# The tintable panels always use an independent, untextured grey material.
TAN = ("Paint", "B59E76")
SAND = ("Paint", "C1AB83")
SHADE = ("Paint", "A48C67")
RIM = ("Paint", "9E8967")
AMBER = ("Paint", "D28426")
LAMP = ("Paint", "DDD6B8")
STOP = ("Paint", "783C2F")
IRON = ("Dark", "2E2F2C")
GAP = ("Dark", "1D201E")
RUBBER = ("Dark", "282928")
LUG = ("Dark", "363631")
STEEL = ("Metal", "575951")
EDGE = ("Metal", "78796B")
OD = ("Canvas", "5E6146")
WEB = ("Canvas", "434935")
DUCK = ("Canvas", "787658")
PANE = ("Glass", "27373C")
TEAM = ("TeamColor", "808080")
SURFACES = {
    # Flat colour, roughness, metallic
    "Paint": (TAN, 0.81, 0.02),
    "Dark": (IRON, 0.85, 0.04),
    "Metal": (STEEL, 0.73, 0.48),
    "Canvas": (OD, 0.84, 0.0),
    "Glass": (PANE, 0.49, 0.07),
    "TeamColor": (TEAM, 0.80, 0.0),
}


def rgb(code):
    return tuple(v / 255.0 for v in bytes.fromhex(code))


def linear(code):
    def convert(v):
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return tuple(convert(v) for v in rgb(code)) + (1.0,)


def basis(direction):
    n = Vector(direction).normalized()
    u = n.orthogonal().normalized()
    return u, n.cross(u)


class Part:
    """Append independent hard-surface solids in truck coordinates, with shared ring vertices."""

    def __init__(self, name, pivot=ZERO):
        self.name = name
        self.pivot = Vector(pivot)
        self.points = []
        self.faces = []
        self.finishes = []

    def vertices(self, pts):
        first = len(self.points)
        self.points.extend(Vector(p) for p in pts)
        return tuple(range(first, len(self.points)))

    def face(self, ids, finish, reverse=False):
        self.faces.append(tuple(reversed(ids)) if reverse else tuple(ids))
        self.finishes.append(finish)

    def patch(self, pts, normal, finish):
        # Flush details have just one exposed face.
        ids = self.vertices(pts)
        a, b, c = (self.points[i] for i in ids[:3])
        self.face(ids, finish, (b - a).cross(c - a).dot(Vector(normal)) < 0)

    def disc(self, center, normal, radius, finish, n=6):
        u, v = basis(normal)
        self.face(self.vertices(Vector(center) + radius * (cos(i*TAU/n)*u + sin(i*TAU/n)*v)
                                for i in range(n)), finish)

    def band(self, a, b, finish, flip=False):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            self.face((a[i], a[j], b[j], b[i]), finish, flip)

    def loft(self, bottom, top, finish, lid=None, floor=True):
        a, b = self.vertices(bottom), self.vertices(top)
        p, q, r = (self.points[i] for i in a[:3])
        flip = (q - p).cross(r - p).dot(self.points[b[0]] - p) < 0
        if floor:
            self.face(a, finish, not flip)
        self.band(a, b, finish, flip)
        self.face(b, lid or finish, flip)

    def slab(self, axis, low, high, outline, finish, lid=None):
        # The outline is expressed on the other two axes in XYZ order.
        def section(d):
            for u, v in outline:
                yield ((d, u, v), (u, d, v), (u, v, d))[axis]
        self.loft(section(low), section(high), finish, lid)

    def box(self, center, size, finish, cut=0, lid=None):
        x, y, z = center
        a, b, h = (d * 0.5 for d in size)
        if cut:
            c = cut
            outline = [(-a+c, -b), (a-c, -b), (a, -b+c), (a, b-c),
                       (a-c, b), (-a+c, b), (-a, b-c), (-a, -b+c)]
        else:
            outline = [(-a, -b), (a, -b), (a, b), (-a, b)]
        self.slab(2, z-h, z+h, [(x+dx, y+dy) for dx, dy in outline], finish, lid)

    def beam(self, a, b, width, height, finish, across=X):
        a, b = Vector(a), Vector(b)
        d = (b-a).normalized()
        v = d.cross(across).normalized()
        u = v.cross(d)
        corners = [su * width/2 * u + sv * height/2 * v
                   for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.loft([a+p for p in corners], [b+p for p in corners], finish)

    def lathe(self, origin, axis, profile, bands, n, cap=None):
        axis = Vector(axis).normalized()
        u, v = basis(axis)
        spokes = [u*cos(TAU*i/n) + v*sin(TAU*i/n) for i in range(n)]
        prev = None
        for j, (offset, radius) in enumerate(profile):
            center = Vector(origin) + axis * offset
            ring = self.vertices(center + radius*s for s in spokes)
            if j == 0:
                self.face(ring, bands[0], True)
            else:
                self.band(prev, ring, bands[j-1])
            prev = ring
        self.face(prev, cap or bands[-1])

    def rod(self, a, b, radius, finish, n=8, end_radius=None):
        d = Vector(b) - Vector(a)
        self.lathe(a, d, [(0, radius), (d.length, end_radius or radius)], [finish], n)

    def pipe(self, path, radius, finish, n=6, across=X):
        # Mitred rings for planar bent metal tubes and the open lifting hook.
        path = [Vector(p) for p in path]
        prev = None
        for j, p in enumerate(path):
            d = path[min(j+1, len(path)-1)] - path[max(j-1, 0)]
            v = d.cross(across).normalized()
            ring = self.vertices(p + radius*(across*cos(TAU*i/n) + v*sin(TAU*i/n))
                                 for i in range(n))
            if j == 0:
                self.face(ring, finish, True)
            else:
                self.band(prev, ring, finish)
            prev = ring
        self.face(prev, finish)

    def side(self, x, outline, finish):
        self.patch([(x, y, z) for y, z in outline], X if x > 0 else -X, finish)

    def build(self, root, materials):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([p-self.pivot for p in self.points], [], self.faces)
        mesh.update()
        if mesh.validate(verbose=True):
            raise RuntimeError("Unexpected invalid geometry in " + self.name)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = root
        obj.location = self.pivot
        used = list(dict.fromkeys(f[0] for f in self.finishes))
        for key in used:
            mesh.materials.append(materials[key])
        for face, (key, _) in zip(mesh.polygons, self.finishes):
            face.material_index = used.index(key)
            face.use_smooth = False
        return obj


AXLES = (-0.658, 0.302, 0.701)
SIDES = (-1, 1)


def running_gear(w):
    # The section runs from the inner sidewall through the outer bead, then
    # back into the dished wheel centre and up the projecting drive hub.
    profile = [(-.067, .135), (-.053, .166), (.052, .166), (.066, .144),
               (.072, .116), (.069, .091), (.058, .085), (.071, .081),
               (.071, .068), (.060, .060), (.060, .039), (.077, .033), (.080, .025)]
    bands = [RUBBER, GAP, RUBBER, RUBBER, RUBBER, GAP, RIM, TAN, SHADE, RIM, IRON, STEEL]
    for s in SIDES:
        for y in AXLES:
            w.lathe((s*.329, y, .18), s*X, profile, bands, 20, IRON)
            for i in range(6):
                a = TAU*i/6
                w.disc((s*.3905, y+.050*cos(a), .18+.050*sin(a)), s*X, .007, IRON)
            # Mirrored chevrons. Each centre toe has a vertex on the contact
            # circle. The sector at six o'clock lands exactly at ground level.
            for i in range(18):
                a = TAU*i/18 - pi/2
                for half in SIDES:
                    def tread(outer):
                        pts = []
                        for edge, offset in ((False, 0), (True, 0), (True, .184), (False, .184)):
                            angle = a + offset + (.112 if edge else 0)
                            r = (.175 if edge else .180) if outer else .144
                            x = s*.329 + half*(.067 if edge else .002)
                            pts.append((x, y + r*cos(angle), .18 + r*sin(angle)))
                        return pts
                    w.loft(tread(False), tread(True), LUG, floor=False)

    # Spare tied flat, valve side up. Its carrier is fixed to the hull.
    x, y, z = -.171, .041, .607
    w.lathe((x, y, z), Z, [(-.054,.126), (-.044,.149), (.038,.149), (.056,.128),
                            (.058,.084), (.046,.073), (.055,.064), (.039,.049)],
            [RUBBER, GAP, RUBBER, RUBBER, GAP, RIM, SHADE], 16, IRON)
    for i in range(16):
        a = i * TAU / 16
        def shoe(r):
            return [(x+r*cos(a+t), y+r*sin(a+t), z+h) for t, h in
                    ((0,-.047), (.196,-.047), (.272,.043), (.076,.043))]
        w.loft(shoe(.138), shoe(.158), LUG, floor=False)


def chassis(h):
    for s in SIDES:
        h.box((s*.172, 0, .218), (.055, 1.808, .101), IRON)
        for y in AXLES:
            h.box((s*.211, y, .213), (.044, .257, .032), STEEL)
    for y in AXLES:
        h.rod((-.29,y,.18), (.29,y,.18), .042, IRON)
        h.box((0,y,.175), (.146,.125,.109), IRON, .026)
    h.rod((0,-.70,.18), (0,.735,.18), .023, STEEL)
    h.box((0,-.524,.296), (.536,.765,.077), SHADE, .032)
    h.box((0,.384,.307), (.493,1.075,.099), IRON)

    # Integrated front brush wings, lower skid and paired recovery lugs.
    h.box((0,-.941,.229), (.776,.104,.093), TAN, .032, SAND)
    h.slab(0, -.213, .213, [(-.970,.205),(-.835,.126),(-.803,.142),(-.891,.221)], STEEL)
    h.box((0,-.997,.23), (.353,.006,.041), IRON)
    for s in SIDES:
        h.box((s*.229,-.974,.204), (.041,.051,.077), STEEL)
        h.disc((s*.229,-.9998,.203), -Y, .013, GAP, 8)
        h.box((s*.307,-.996,.235), (.085,.006,.025), SHADE)
        h.disc((s*.327,-.9995,.234), -Y, .007, EDGE)

    # The deck rail doubles as the top of the tandem fenders.
    h.box((0,.377,.373), (.802,1.089,.022), SHADE, .018, SAND)
    for s in SIDES:
        h.box((s*.388,.491,.367), (.035,.835,.011), STEEL)
        for y, sign in ((.099,-1),(.902,1)):
            h.beam((s*.33,y,.369), (s*.33,y+sign*.035,.224), .146,.021, TAN)
        h.box((s*.326,.928,.179), (.145,.014,.136), RUBBER)
        # Polygonal arch over the steering tyre and its rear splash apron.
        h.slab(0, s*.242, s*.404,
               [(-.911,.276),(-.820,.396),(-.502,.396),(-.430,.265),
                (-.449,.257),(-.517,.373),(-.811,.373),(-.891,.265)], TAN)
        h.box((s*.325,-.440,.222), (.142,.017,.091), RUBBER)
        h.box((s*.311,-.308,.176), (.174,.277,.032), STEEL)
        h.box((s*.332,-.325,.249), (.131,.215,.023), SHADE)
        for y in (-.399,-.223):
            h.box((s*.319,y,.225), (.044,.020,.128), IRON)
        for y in (-.390,-.339,-.288,-.237):
            h.patch([(s*x,y+dy,.1926) for x,dy in
                     ((.353,-.009),(.388,-.009),(.388,.009),(.353,.009))], Z, GAP)
        # Belly stowage between the steering and tandem groups.
        h.box((s*.299,-.054,.248), (.161,.213,.165), OD, .017)
        for y in (-.125,.017):
            h.box((s*.300,y,.249), (.167,.017,.171), WEB)
        h.box((s*.381,-.054,.281), (.008,.048,.016), EDGE)


def bonnet(h):
    # Flared shoulders and the two long bevels of the engine cover.
    def section(y, w, top):
        return [(x,y,z) for x,z in ((-w,.273), (w,.273), (w,top-.047),
                                     (w-.046,top), (-w+.046,top), (-w,top-.047))]
    h.loft(section(-.937,.246,.470), section(-.620,.305,.510), TAN)
    h.box((0,-.942,.373), (.365,.014,.161), SHADE)
    h.box((0,-.950,.373), (.336,.008,.143), GAP)
    for i in range(-5, 6):
        h.box((i*.029,-.956,.373), (.011,.012,.139), STEEL)
    for z in (.306,.442):
        h.box((0,-.961,z), (.354,.013,.012), TAN)

    def top(y):
        return .470 + (y+.937)*.040/.317
    h.patch([(x,y,top(y)+.001) for x,y in
             ((-.119,-.807),(.119,-.807),(.119,-.688),(-.119,-.688))], Z, IRON)
    for i in range(5):
        y = -.800 + .023*i
        h.box((0,y,top(y)+.004), (.227,.013,.010), SHADE, lid=SAND)
    for s in SIDES:
        h.beam((s*.181,-.904,top(-.904)), (s*.203,-.650,top(-.650)), .013,.011, SAND)
        h.box((s*.274,-.908,.333), (.163,.082,.114), TAN, .013)
        h.box((s*.275,-.950,.338), (.139,.012,.077), IRON)
        h.box((s*.252,-.958,.339), (.078,.010,.051), LAMP)
        h.box((s*.319,-.957,.344), (.031,.007,.029), AMBER)
        for x in (.233,.271):
            h.box((s*x,-.965,.339), (.006,.006,.063), STEEL)
        h.box((s*.260,-.802,.428), (.038,.035,.054), IRON)
        h.box((s*.276,-.802,.446), (.012,.044,.027), EDGE)
        for y in (-.857,-.680):
            h.disc((s*.147,y,top(y)+.0014), (0,-.126,1), .008, STEEL)


def cabin(h):
    h.slab(0,-.336,.336, [(-.604,.306),(-.180,.306),(-.180,.709),
                          (-.538,.709),(-.654,.500),(-.654,.397)], TAN)
    # Two separate flat windshields on one raked front bulkhead.
    def windshield(points, offset, finish):
        h.patch([(x,-.654+(z-.500)*(.116/.209)-offset,z) for x,z in points],
                (0,-1,.555), finish)

    for s in SIDES:
        def pane(inner, outer, bottom, top, inset, finish):
            windshield([(s*inner,bottom),(s*outer,bottom),(s*outer,top),(s*inner,top)],
                       inset, finish)
        pane(.011,.312,.513,.694,.002, GAP)
        pane(.022,.300,.524,.683,.004, PANE)
        windshield([(s*.048,.545),(s*.049,.553),(s*.262,.574),(s*.261,.566)], .007, IRON)
        windshield([(s*.232,.509),(s*.245,.509),(s*.157,.561),(s*.144,.561)], .009, STEEL)
        for x in (.033,.288):
            h.disc((s*x,-.654+.005*.116/.209-.002,.505), (0,-1,.555), .005, IRON)

        # The door skin follows the clipped front lower corner of the cab.
        h.side(s*.337, [(-.600,.414),(-.533,.320),(-.205,.320),(-.205,.695),
                        (-.524,.695),(-.600,.550)], IRON)
        h.slab(0, s*.338, s*.345, [(-.590,.415),(-.526,.329),(-.214,.329),
                                    (-.214,.506),(-.590,.506)], TEAM)
        h.side(s*.339, [(-.591,.514),(-.214,.514),(-.214,.687),
                        (-.519,.687),(-.591,.548)], SHADE)
        h.side(s*.340, [(-.571,.529),(-.231,.529),(-.231,.673),
                        (-.506,.673),(-.571,.548)], GAP)
        h.side(s*.341, [(-.557,.539),(-.242,.539),(-.242,.662),
                        (-.499,.662),(-.557,.550)], PANE)
        h.box((s*.346,-.395,.515), (.024,.401,.015), SAND)
        h.box((s*.347,-.268,.473), (.012,.081,.030), SHADE)
        h.box((s*.355,-.268,.478), (.010,.060,.012), IRON)
        for y,z in ((-.522,.373),(-.582,.472)):
            h.box((s*.351,y,z), (.017,.042,.020), STEEL)
        for y in (-.493,-.238):
            h.disc((s*.346,y,.350), s*X, .0065, RIM)

        # Mirror spars carry the outermost points at +/- 0.425.
        h.beam((s*.337,-.567,.529), (s*.404,-.565,.583), .014,.014, STEEL, Y)
        h.beam((s*.337,-.534,.638), (s*.404,-.565,.616), .010,.010, STEEL, Y)
        h.box((s*.402,-.566,.601), (.046,.025,.082), OD, .005)
        h.box((s*.402,-.552,.601), (.038,.006,.070), PANE)
        h.box((s*.338,-.357,.700), (.022,.363,.013), SHADE)

    # Rain lip, broad colour panel and a low, dogged access hatch.
    h.box((0,-.361,.714), (.709,.400,.025), SAND, .025)
    h.box((0,-.353,.730), (.674,.358,.011), TEAM, .014)
    h.lathe((.139,-.321,.735), Z, [(0,.102),(.009,.102),(.014,.095),(.023,.095)],
            [IRON, SHADE, TAN], 12, SAND)
    for x in (.093,.185):
        h.box((x,-.230,.753), (.040,.041,.019), STEEL)
    h.box((.139,-.369,.765), (.081,.014,.016), OD)
    h.box((.139,-.369,.768), (.049,.016,.013), STEEL)
    for i in range(8):
        a = i*TAU/8 + pi/8
        h.disc((.139+.079*cos(a),-.321+.079*sin(a),.759), Z, .005, STEEL)
    # Shielded work lamps and two non-emissive amber rotating beacons.
    for s in SIDES:
        h.box((s*.167,-.531,.742), (.033,.038,.031), STEEL)
        x = s*.281
        h.rod((x,-.484,.732),(x,-.484,.750), .037, IRON, 10)
        h.lathe((x,-.484,.750), Z, [(0,.029),(.034,.029),(.047,.022),(.050,.012)],
                [AMBER,AMBER,AMBER], 10)
    h.box((0,-.533,.764), (.428,.044,.048), IRON, .007)
    h.box((0,-.533,.789), (.434,.053,.009), OD)
    for i in range(6):
        h.box(((i-2.5)*.068,-.556,.764), (.055,.007,.030), LAMP)


def lockers(h):
    h.box((0,.199,.460), (.728,.709,.156), SHADE, .012)
    h.box((0,.199,.543), (.765,.731,.020), TAN, .012, SAND)
    for s in SIDES:
        h.box((s*.370,.199,.391), (.027,.716,.020), TAN)
        for y in (-.145,.084,.314,.543):
            h.box((s*.371,y,.465), (.031,.021,.148), TAN)
            for z in (.416,.517):
                h.disc((s*.3875,y,z), s*X, .005, STEEL)
        for center in (-.030,.199,.428):
            h.box((s*.366,center,.466), (.009,.210,.137), GAP)
            h.box((s*.372,center,.467), (.010,.197,.125), TEAM)
            # Horizontal roll-up grooves are flush strips with a raised sill.
            for i in range(1,6):
                z = .4045 + i*.0208
                h.side(s*.378, [(center-.098,z-.0015),(center+.098,z-.0015),
                                 (center+.098,z+.0015),(center-.098,z+.0015)], STEEL)
            h.box((s*.380,center,.411), (.012,.195,.012), RIM)
            h.box((s*.384,center,.428), (.013,.056,.014), IRON)
        # Recessed wells and retracted stabilisers flanking the slew bearing.
        h.box((s*.349,.693,.423), (.091,.198,.078), OD, .013)
        h.box((s*.353,.708,.504), (.077,.085,.126), TAN, .008)
        h.box((s*.354,.708,.565), (.087,.094,.026), SHADE)
        h.rod((s*.353,.708,.404), (s*.353,.708,.477), .026, STEEL)
        h.box((s*.353,.708,.400), (.107,.108,.021), IRON, .015)
        h.box((s*.370,.196,.559), (.013,.684,.014), SHADE)

    h.rod((-.171,.041,.634),(-.171,.041,.670), .023, STEEL)
    h.box((-.171,.041,.667), (.123,.021,.012), OD)
    h.disc((-.171,.041,.674), Z, .009, EDGE)


def generator(h):
    # A vented welder in a tubular carrying frame. The socket plate faces out.
    h.box((-.189,.383,.567), (.301,.283,.028), IRON, .015)
    h.box((-.186,.382,.625), (.263,.245,.125), OD, .018, DUCK)
    h.box((-.185,.374,.687), (.166,.182,.008), WEB)
    for i in range(7):
        h.box((-.185,.299+.025*i,.694), (.157,.012,.009), OD)
    for y in (.257,.509):
        h.pipe([(x,y,z) for x,z in [(-.325,.565),(-.325,.682),(-.305,.707),
                                    (-.075,.707),(-.053,.682),(-.053,.565)]],
               .009, STEEL, across=Y)
    h.box((-.319,.381,.629), (.010,.178,.084), IRON)
    for y in (.326,.372):
        h.rod((-.323,y,.633),(-.336,y,.633), .016, EDGE)
        h.disc((-.337,y,.633), -X, .010, GAP, 8)
    for i in range(4):
        h.box((-.326,.431,.602+.016*i), (.007,.043,.006), STEEL)
    # Two winds of heavy insulated lead on the inner cheek.
    for x in (-.043,-.027):
        h.pipe([(x,.403+.065*cos(i*TAU/12),.631+.059*sin(i*TAU/12))
                for i in range(13)], .008, RUBBER, 5)
    h.box((-.047,.403,.685), (.075,.023,.031), SHADE)


def field_kit(h):
    # Cans, recessed pressed panels, handles, filler necks and one retaining rail.
    h.box((-.149,.679,.395), (.241,.184,.022), WEB)
    for x in (-.207,-.093):
        h.box((x,.675,.484), (.103,.154,.176), OD, .014)
        h.box((x,.675,.491), (.107,.157,.014), WEB)
        h.box((x,.685,.572), (.075,.094,.014), DUCK)
        for y in (.655,.722):
            h.box((x,y,.586), (.019,.015,.029), OD)
        h.box((x,.689,.602), (.019,.081,.013), OD)
        h.rod((x,.622,.569), (x,.622,.587), .021, STEEL)
        h.box((x,.621,.587), (.043,.012,.008), WEB)
    for x in (-.263,-.036):
        h.box((x,.685,.455), (.011,.175,.129), SHADE)
    h.box((-.149,.764,.486), (.241,.015,.023), TAN)

    # Rolled tarpaulin with pinched ends and paired webbing cinches.
    h.lathe((0,.843,.456), X,
            [(-.360,.046),(-.341,.061),(-.211,.066),(-.064,.061),(-.045,.046)],
            [OD,DUCK,DUCK,OD], 10, WEB)
    for x in (-.296,-.119):
        h.rod((x-.010,.843,.456), (x+.010,.843,.456), .067, WEB, 10)
        h.box((x,.844,.524), (.027,.023,.010), STEEL)
        h.box((x,.844,.398), (.026,.147,.028), OD)
    h.disc((-.361,.843,.456), -X, .032, WEB, 10)
    h.disc((-.362,.843,.456), -X, .018, DUCK, 8)


def towing_gear(h):
    h.box((0,.916,.238), (.624,.073,.112), SHADE, .011)
    h.box((0,.936,.346), (.786,.048,.069), TAN, .009)
    for s in SIDES:
        h.box((s*.322,.960,.349), (.115,.016,.047), IRON)
        h.box((s*.304,.970,.350), (.053,.010,.031), STOP)
        h.box((s*.352,.970,.350), (.026,.010,.031), AMBER)
        h.box((s*.249,.948,.264), (.060,.061,.087), STEEL)
        h.disc((s*.249,.980,.262), Y, .015, IRON, 8)
        h.beam((s*.249,.971,.263), (s*.021,.971,.443), .027,.034, OD, Y)
    # Upright folded A-bar, eye and low central draw hitch.
    h.box((0,.971,.438), (.088,.036,.037), STEEL)
    h.pipe([(.032*cos(i*TAU/10),.971,.482+.032*sin(i*TAU/10))
            for i in range(11)], .010, STEEL, across=Y)
    h.box((0,.968,.225), (.119,.064,.045), IRON, .010)
    h.rod((0,.975,.186),(0,.975,.264), .017, STEEL)


def crane(c):
    x, y, z = SLEW
    # Slewing race, bolt circle and pedestal. All of this turns as a single part.
    c.lathe(SLEW, Z, [(0,.143),(.015,.143),(.019,.128),(.036,.128),
                       (.039,.138),(.064,.138),(.074,.116)],
            [SHADE, TAN, IRON, STEEL, OD, TAN], 16, SAND)
    for i in range(12):
        a = i*TAU/12
        c.disc((x+.107*cos(a),y+.107*sin(a),z+.075), Z, .007, STEEL)
    c.box((x,.712,.494), (.181,.149,.086), SHADE, .014)
    c.slab(0, x-.064, x+.064, [(.625,.506),(.753,.491),(.854,.702),
                               (.811,.772),(.749,.765)], TAN)
    # The heel folds back over the short upright. An inverted channel
    # telescopes forward, with a terminal sheave and twin hanging strands.
    c.slab(0, x-.056, x+.056, [(.126,.637),(.766,.660),(.808,.718),
                               (.764,.781),(.126,.733)], TAN)
    c.beam((x,.139,.732), (x,.740,.777), .113,.009, SAND)
    c.box((x,.148,.686), (.131,.051,.111), OD, .008)
    c.beam((x,.127,.685), (x,-.048,.672), .085,.070, STEEL)
    c.beam((x,.123,.717), (x,-.031,.706), .047,.008, SHADE)
    c.rod((x-.052,-.058,.670), (x+.052,-.058,.670), .036, IRON, 10)
    for s in SIDES:
        a = x+s*.057
        c.slab(0, a, a+s*.016, [(.687,.630),(.789,.660),(.831,.722),
                                (.799,.772),(.734,.770),(.688,.724)], SHADE)
        c.slab(0, x+s*.043, x+s*.055, [(-.093,.652),(-.063,.632),(.010,.653),
                                          (.010,.707),(-.071,.707),(-.093,.690)], TAN)
        for yy, zz, offset, radius in ((.759,.721,.080,.034),(.682,.526,.099,.032),
                                       (-.056,.670,.061,.016)):
            c.rod((x+s*(offset-.021),yy,zz), (x+s*offset,yy,zz), radius, STEEL, 10)
            c.disc((x+s*(offset+.001),yy,zz), s*X, radius*.54, IRON)
        c.rod((x+s*.015,-.053,.651),(x+s*.015,-.053,.618), .004, IRON, 6)
    c.box((x,-.053,.610), (.061,.044,.037), SHADE, .007)
    c.rod((x-.035,-.053,.613), (x+.035,-.053,.613), .011, STEEL)
    c.pipe([(x,yy,zz) for yy,zz in [(-.053,.596),(-.053,.584),(-.067,.578),
                                     (-.065,.566),(-.054,.561),(-.041,.565),(-.037,.575)]],
           .0055, STEEL)

    # Lift cylinder, gland, exposed piston and rod-end clevis on the outboard side.
    def ram(t):
        return (x+.085,.682-.379*t,.526+.154*t)
    c.rod(ram(.04),ram(.61), .025, OD, 10)
    c.rod(ram(.56),ram(.63), .028, IRON, 10)
    c.rod(ram(.62),ram(.99), .013, EDGE)
    c.box((x+.071,.303,.686), (.051,.073,.071), TAN)
    c.rod((x+.084,.303,.680), (x+.107,.303,.680), .022, STEEL)
    c.disc((x+.108,.303,.680), X, .010, GAP)
    # Twin lines run up and round the knuckle to the extension stage.
    for dx in (-.032,.016):
        c.pipe([(x+dx,yy,zz) for yy,zz in [(.779,.491),(.878,.653),(.875,.736),
                                            (.833,.786),(.752,.792),(.590,.777),
                                            (.254,.752),(.196,.729)]], .006, RUBBER)
    for yy in (.272,.539,.686):
        c.box((x,yy,.732+(yy-.139)*.075+.010), (.096,.021,.014), OD)


def make_materials():
    materials = {}
    for key, (finish, roughness, metal) in SURFACES.items():
        mat = bpy.data.materials.new(key)
        mat.use_nodes = True
        mat.diffuse_color = linear(finish[1])
        shader = mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = mat.diffuse_color
        shader.inputs["Roughness"].default_value = roughness
        shader.inputs["Metallic"].default_value = metal
        materials[key] = mat
    return materials


def select_only(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def smart_layout(mesh):
    mesh.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='SELECT')
        options = dict(angle_limit=radians(61), island_margin=.0025,
                       correct_aspect=True, area_weight=.15)
        if "margin_method" in bpy.ops.uv.smart_project.get_rna_type().properties.keys():
            options["margin_method"] = 'FRACTION'
        if 'FINISHED' not in bpy.ops.uv.smart_project(**options):
            raise RuntimeError("Smart projection cancelled")
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')

    # Reserve a two-pixel gutter even where a chart touches the page boundary.
    raw = [tuple(item.vector) for item in mesh.uv_layers.active.uv]
    x0, y0 = map(min, zip(*raw))
    x1, y1 = map(max, zip(*raw))
    span = max(x1-x0, y1-y0)
    if not math.isfinite(span) or span < 1e-6:
        raise ValueError("No usable UV layout")
    scale = (SIZE-4)/span
    return [(2+(u-x0)*scale, 2+(v-y0)*scale) for u,v in raw]


def atlas_pixels(mesh, uv, finishes):
    """Rasterise diffuse colour at texel centres, without a Cycles or GPU bake."""
    pixels = array('f', [.44,.406,.334,1.0]) * (SIZE*SIZE)
    mask = bytearray(SIZE*SIZE)
    mesh.calc_loop_triangles()
    loops = mesh.loops
    heights = [mesh.vertices[loop.vertex_index].co.z for loop in loops]

    # Test real polygon edges only. A smooth bend in a tyre or hose and an
    # internal triangulation diagonal must not acquire a chipped paint seam.
    adjacent = [[] for _ in mesh.edges]
    for poly in mesh.polygons:
        for corner in poly.loop_indices:
            adjacent[loops[corner].edge_index].append(poly.normal.copy())

    styles = []
    for poly, (key, code) in zip(mesh.polygons, finishes):
        lines = []
        if key in ("Paint","Canvas","Metal") and (key,code) not in (AMBER,STOP,LAMP):
            first = poly.loop_start
            for i in poly.loop_indices:
                normals = adjacent[loops[i].edge_index]
                if len(normals) == 2 and normals[0].dot(normals[1]) > .82:
                    continue
                j = first + (i-first+1) % poly.loop_total
                x, y = uv[i]
                dx, dy = uv[j][0]-x, uv[j][1]-y
                length = math.hypot(dx,dy)
                if length > 1.5:
                    lines.append((-dy/length, dx/length, (dy*x-dx*y)/length))
        up = poly.normal.z
        tone = 1 + .042*max(0,up) + .058*min(0,up) if key in ("Paint","Canvas") else 1
        styles.append((key, tuple(v*tone for v in rgb(code)), lines))

    hits = 0
    for tri in mesh.loop_triangles:
        key, (red,green,blue), lines = styles[tri.polygon_index]
        if key == "TeamColor":
            continue
        i,j,k = tri.loops
        (ax,ay),(bx,by),(cx,cy) = uv[i],uv[j],uv[k]
        det = (by-cy)*(ax-cx) + (cx-bx)*(ay-cy)
        if abs(det) < 1e-8:
            continue
        za,zb,zc = heights[i],heights[j],heights[k]
        wrote = False
        for row in range(int(min(ay,by,cy)), int(max(ay,by,cy))+1):
            y = row+.5
            for col in range(int(min(ax,bx,cx)), int(max(ax,bx,cx))+1):
                x = col+.5
                a = ((by-cy)*(x-cx) + (cx-bx)*(y-cy)) / det
                b = ((cy-ay)*(x-cx) + (ax-cx)*(y-cy)) / det
                if a < -1e-6 or b < -1e-6 or a+b > 1.000001:
                    continue
                z = zc + a*(za-zc) + b*(zb-zc)
                seed = ((col*73856093) ^ (row*19349663)) & 65535
                grain = seed/65535.0 - .5
                light = 1 + grain*.027
                if lines:
                    d = min(abs(u*x+v*y+w) for u,v,w in lines)
                    light -= .115 * max(0,1-d/2.15)**2
                    if d < .72 and seed < 8100:
                        light *= .74
                dust = .30 * max(0, 1-z/.458) * (1+.24*grain)
                if key == "Glass":
                    dust = 0
                p = row*SIZE + col
                scale = light*(1-dust)
                pixels[4*p]   = red*scale   + .731*dust
                pixels[4*p+1] = green*scale + .635*dust
                pixels[4*p+2] = blue*scale  + .479*dust
                mask[p] = 1
                wrote = True
                hits += 1
        # Retain the colour of subpixel bolts and narrow raised seams.
        if not wrote:
            p = int((ay+by+cy)/3)*SIZE + int((ax+bx+cx)/3)
            if not mask[p]:
                pixels[4*p],pixels[4*p+1],pixels[4*p+2] = red,green,blue
                mask[p] = 1
    if hits < SIZE*SIZE*.04:
        raise ValueError("Insufficient texture coverage")

    # Bleed the islands before JPEG encoding and mip generation.
    for step in (1,2,3):
        for row in range(1,SIZE-1):
            for p in range(row*SIZE+1, (row+1)*SIZE-1):
                if mask[p]:
                    continue
                for delta in (-1,1,-SIZE,SIZE):
                    q = p+delta
                    if mask[q] == step:
                        pixels[p*4:p*4+4] = pixels[q*4:q*4+4]
                        mask[p] = step+1
                        break
    return pixels


def bake(parts, objects, materials):
    # One temporary joined mesh gives Smart UV Project a single packing domain.
    # Face and corner order are preserved when copying UVs to the three parts.
    vertices, faces, finishes = [], [], []
    for part in parts:
        base = len(vertices)
        vertices.extend(part.points)
        faces.extend(tuple(base+i for i in face) for face in part.faces)
        finishes.extend(part.finishes)
    mesh = bpy.data.meshes.new("Unwrap")
    obj = bpy.data.objects.new("Unwrap", mesh)
    bpy.context.scene.collection.objects.link(obj)
    try:
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        select_only([obj])
        uv = smart_layout(mesh)
        if len(uv) != sum(len(o.data.loops) for o in objects):
            raise RuntimeError("Unexpected corner count after unwrapping")
        pixels = atlas_pixels(mesh, uv, finishes)
    finally:
        if obj.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)

    offset = 0
    for obj in objects:
        layer = obj.data.uv_layers.new(name="UVMap")
        for corner in layer.uv:
            x,y = uv[offset]
            corner.vector = (x/SIZE, y/SIZE)
            offset += 1
        obj.data.update()
    image = bpy.data.images.new("FieldFinish", width=SIZE, height=SIZE,
                                alpha=False, float_buffer=False)
    image.colorspace_settings.name = 'sRGB'
    image.file_format = 'JPEG'
    image.pixels.foreach_set(pixels)
    image.update()
    image.pack()
    for key, mat in materials.items():
        if key != "TeamColor":
            tree = mat.node_tree
            tex = tree.nodes.new("ShaderNodeTexImage")
            tex.image = image
            tex.location = (-410,290)
            tree.links.new(tex.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])


def flat_finish(parts, objects, materials):
    # Also remove any partially assigned maps if the image encoder failed.
    for mat in materials.values():
        tree = mat.node_tree
        for node in list(tree.nodes):
            if node.type == 'TEX_IMAGE':
                tree.nodes.remove(node)
    for obj in objects:
        while len(obj.data.uv_layers):
            obj.data.uv_layers.remove(obj.data.uv_layers[0])
    # Preserve the painted amber domes and lamp faces as flat corner colours.
    # If colour attributes are unavailable the six base factors still suffice.
    try:
        for part,obj in zip(parts,objects):
            mesh = obj.data
            attr = mesh.color_attributes.new(name="Finish", type='BYTE_COLOR', domain='CORNER')
            for poly, (key, code) in zip(mesh.polygons, part.finishes):
                rgba = linear(code) if key == "Paint" else (1,1,1,1)
                for idx in poly.loop_indices:
                    attr.data[idx].color = rgba
        tree = materials["Paint"].node_tree
        node = tree.nodes.new("ShaderNodeVertexColor")
        node.layer_name = "Finish"
        tree.links.new(node.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    except Exception:
        traceback.print_exc()


def require(ok, reason):
    if not ok:
        raise RuntimeError("Repair truck export check failed. " + reason)


def export_glb(root, objects):
    select_only([root, *objects])
    options = dict(filepath=GLB, check_existing=False, export_format='GLB',
                   use_selection=True, export_yup=True, export_apply=True,
                   export_materials='EXPORT', export_image_format='JPEG',
                   export_keep_originals=False, export_texcoords=True,
                   export_normals=True, export_cameras=False, export_lights=False,
                   export_animations=False)
    properties = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    if 'export_jpeg_quality' in properties:
        options['export_jpeg_quality'] = 91
    if 'export_keep_originals' not in properties:
        # In exporter versions without this toggle GLB always embeds the images.
        options.pop('export_keep_originals')
    result = bpy.ops.export_scene.gltf(**options)
    require('FINISHED' in result, "GLB exporter cancelled")


def read_glb(textured):
    size = os.path.getsize(GLB)
    require(size < 3_000_000, f"File has {size} bytes")
    with open(GLB, "rb") as stream:
        magic, version, length = struct.unpack("<4sII", stream.read(12))
        require((magic,version,length) == (b"glTF",2,size), "Invalid GLB header")
        length, kind = struct.unpack("<I4s", stream.read(8))
        require(kind == b"JSON" and length % 4 == 0, "Missing JSON chunk")
        doc = json.loads(stream.read(length).decode("utf-8"))
        length, kind = struct.unpack("<I4s", stream.read(8))
        start = stream.tell()
        require(kind == b"BIN\x00" and start+length == size, "Invalid binary chunk")
        require(len(doc["buffers"]) == 1 and "uri" not in doc["buffers"][0],
                "Geometry must be embedded")
        images = doc.get("images", [])
        require(len(images) == int(textured), "Unexpected number of images")
        if textured:
            img = images[0]
            require(img.get("mimeType") == "image/jpeg" and "uri" not in img
                    and "bufferView" in img, "Expected an embedded JPEG")
            view = doc["bufferViews"][img["bufferView"]]
            stream.seek(start + view.get("byteOffset",0))
            require(stream.read(2) == b"\xff\xd8", "Bad JPEG signature")
            for mat in doc["materials"]:
                pbr = mat.get("pbrMetallicRoughness", {})
                if mat["name"] != "TeamColor":
                    require("baseColorTexture" in pbr, "A base colour map was lost")
    return doc


def almost(a, b, eps=1e-5):
    return len(a) == len(b) and all(abs(x-y) <= eps for x,y in zip(a,b))


def translation(node):
    # All geometry was authored in oriented coordinates. Only the crane
    # should have a local transform and that transform is a translation.
    if "matrix" in node:
        m = node["matrix"]
        require(almost(m[:12], (1,0,0,0, 0,1,0,0, 0,0,1,0)) and abs(m[15]-1)<1e-5,
                "Unexpected node matrix")
        return m[12:15]
    q = node.get("rotation", [0,0,0,1])
    require(almost(q[:3], ZERO) and abs(abs(q[3])-1)<1e-5
            and almost(node.get("scale", [1,1,1]), (1,1,1)), "Unexpected node orientation")
    return node.get("translation", ZERO)


def check_model(doc):
    nodes = doc["nodes"]
    lookup = {n["name"]: i for i,n in enumerate(nodes)}
    parts = {"Hull","Wheels","Crane"}
    require(len(nodes) == 4 and set(lookup) == parts | {ROOT}, "Unexpected node names")
    root = nodes[lookup[ROOT]]
    require(len(doc["scenes"]) == 1 and doc["scenes"][0]["nodes"] == [lookup[ROOT]],
            "Expected one scene with one root")
    require("mesh" not in root and almost(translation(root), ZERO)
            and sorted(root.get("children", [])) == sorted(lookup[p] for p in parts),
            "Bad root pivot or parenting")
    require(len(doc["meshes"]) == 3 and not doc.get("cameras") and not doc.get("animations")
            and "KHR_lights_punctual" not in doc.get("extensions", {}), "Unexpected scene content")
    materials = doc["materials"]
    require(len(materials) == 6 and {m["name"] for m in materials} == set(SURFACES),
            "Unexpected material names")
    team = next(i for i,m in enumerate(materials) if m["name"] == "TeamColor")
    pbr = materials[team].get("pbrMetallicRoughness", {})
    require("baseColorTexture" not in pbr and
            almost(pbr.get("baseColorFactor", []), linear("808080"), .002),
            "TeamColor must be plain mid-grey")

    lo, hi = [math.inf]*3, [-math.inf]*3
    used = set()
    total = 0
    for name in sorted(parts):
        node = nodes[lookup[name]]
        pos = translation(node)
        expected = (SLEW[0], SLEW[2], -SLEW[1]) if name == "Crane" else ZERO
        require(almost(pos, expected) and not node.get("children"), "Bad pivot on " + name)
        count = 0
        for primitive in doc["meshes"][node["mesh"]]["primitives"]:
            require(primitive.get("mode",4) == 4, "Expected triangles")
            material = primitive["material"]
            require(0 <= material < len(materials), "Invalid material index")
            require(material != team or name == "Hull", "TeamColor on moving parts")
            used.add(material)
            vertex_id = primitive["attributes"]["POSITION"]
            verts = doc["accessors"][vertex_id]
            elements = doc["accessors"][primitive.get("indices",vertex_id)]["count"]
            require(elements > 0 and elements % 3 == 0, "Partial triangle")
            count += elements // 3
            for i in range(3):
                lo[i] = min(lo[i], verts["min"][i] + pos[i])
                hi[i] = max(hi[i], verts["max"][i] + pos[i])
        require(count > 0, "Empty part " + name)
        print(f"{name} has {count:,} exported triangles")
        total += count
    require(used == set(range(6)), "Unused material")
    require(6000 <= total <= 14000, f"Found {total:,} triangles")
    extent = [b-a for a,b in zip(lo,hi)]
    require(almost(extent, (.85,.80,2.0), .01) and hi[1] <= .9,
            f"Wrong glTF dimensions {extent}")
    require(almost(lo,(-.425,0,-1),.01) and almost(hi,(.425,.80,1),.01)
            and abs(lo[1]) < 1e-5, f"Incorrect ground or footprint centre {lo} to {hi}")
    print(f"Verified {total:,} triangles, {os.path.getsize(GLB):,} bytes. glTF bounds {lo} to {hi}")


def sandy_ground(scene):
    mesh = bpy.data.meshes.new("Preview sand")
    mesh.from_pydata([(-40,-40,-.0002),(40,-40,-.0002),(40,40,-.0002),(-40,40,-.0002)],
                     [], [(0,1,2,3)])
    mesh.update()
    scene.collection.objects.link(bpy.data.objects.new("Preview sand", mesh))
    mat = bpy.data.materials.new("Preview sand")
    mat.use_nodes = True
    mesh.materials.append(mat)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = .96
    tex = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 7.5
    noise.inputs["Detail"].default_value = 4
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = linear("B49466")
    ramp.color_ramp.elements[1].color = linear("E5CA98")
    links.new(tex.outputs["Object"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])


def preview(scene, parts):
    # The entire studio is created after GLB validation.
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.film_transparent = False
    scene.render.filepath = PREVIEW
    scene.view_settings.view_transform = 'AgX'
    scene.world = bpy.data.worlds.new("Preview sky")
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes["Background"]
    sky.inputs["Color"].default_value = (.74,.82,1,1)
    sky.inputs["Strength"].default_value = .68
    sandy_ground(scene)

    def light(kind, position, power, color):
        data = bpy.data.lights.new("Preview " + kind, kind)
        obj = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(obj)
        obj.location = position
        obj.rotation_euler = (-Vector(position)).to_track_quat('-Z','Y').to_euler()
        data.energy = power
        data.color = color
        return data

    light('SUN', (1.2,-1.6,3.7), 3.55, (1,.885,.709)).angle = radians(5)
    light('AREA', (-2,1.8,3), 60, (.86,.923,1)).size = 4
    camera = bpy.data.objects.new("Preview camera", bpy.data.cameras.new("Preview camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = 'ORTHO'
    camera.data.clip_start = .01
    camera.data.clip_end = 80

    # Reuse the requested output path for both passes. Assemble the two
    # colour-managed byte images without applying the view transform twice.
    sheet = array('f', [0.0]) * (1024*512*4)
    for half, (az, el) in enumerate(((36,50), (90,4))):
        az, el = radians(az), radians(el)
        direction = Vector((sin(az)*cos(el), -cos(az)*cos(el), sin(el)))
        rotation = (-direction).to_track_quat('-Z','Y')
        right, up = rotation @ X, rotation @ Y
        horizontal = [p.dot(right) for part in parts for p in part.points]
        vertical = [p.dot(up) for part in parts for p in part.points]
        left, right_edge = min(horizontal), max(horizontal)
        bottom, top = min(vertical), max(vertical)
        camera.location = (direction*6 + right*((left+right_edge)/2) + up*((bottom+top)/2))
        camera.rotation_euler = rotation.to_euler()
        camera.data.ortho_scale = 1.135*max(right_edge-left, top-bottom)
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("Eevee preview cancelled")
        frame = bpy.data.images.load(PREVIEW, check_existing=False)
        try:
            pixels = array('f', [0.0]) * (512*512*4)
            frame.pixels.foreach_get(pixels)
            for row in range(512):
                dst = row*4096 + half*2048
                sheet[dst:dst+2048] = pixels[row*2048:(row+1)*2048]
        finally:
            bpy.data.images.remove(frame)
    result = bpy.data.images.new("Two views", width=1024, height=512, alpha=False)
    result.file_format = 'PNG'
    result.filepath_raw = PREVIEW
    result.pixels.foreach_set(sheet)
    result.update()
    result.save()
    with open(PREVIEW, "rb") as stream:
        header = stream.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II",header[16:24]) != (1024,512):
        raise RuntimeError("Invalid preview dimensions")


def main():
    if bpy.context.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    scene.unit_settings.scale_length = 1.0
    root = bpy.data.objects.new(ROOT, None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = .12
    scene.collection.objects.link(root)
    hull, wheels, arm = Part("Hull"), Part("Wheels"), Part("Crane", SLEW)
    parts = [hull, wheels, arm]
    for build in (chassis, bonnet, cabin, lockers, generator, field_kit, towing_gear):
        build(hull)
    running_gear(wheels)
    crane(arm)
    materials = make_materials()
    objects = [part.build(root, materials) for part in parts]
    try:
        bake(parts, objects, materials)
        export_glb(root, objects)
        doc = read_glb(True)
    except Exception:
        traceback.print_exc()
        print("Retrying with flat finishes and no texture.")
        flat_finish(parts, objects, materials)
        export_glb(root, objects)
        doc = read_glb(False)
    check_model(doc)
    preview(scene, parts)


if __name__ == "__main__":
    main()




