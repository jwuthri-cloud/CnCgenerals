"""Build the unarmed 6x6 generator carrier. Run with Blender 5.3.1 in background mode."""

import json
import math
import os
import struct
import traceback
from array import array
from math import cos, sin, pi, radians, sqrt

import bpy
from mathutils import Vector


HERE = os.path.dirname(os.path.abspath(__file__))
GLB = os.path.join(HERE, "generator-truck.glb")
PREVIEW = os.path.join(HERE, "preview.png")
ROOT = "IraqGeneratorTruck"
AXLES = (-.700, .302, .663)
RADIUS = .154
P, D, M, C, G, T = "Paint", "Dark", "Metal", "Canvas", "Glass", "TeamColor"
# sRGB, roughness, metallic. The tint slot stays independent of the atlas.
FINISH = {
    P: ("BDA67E", .81, .0),
    D: ("2B2C2A", .88, .0),
    M: ("50504A", .68, .36),
    C: ("74714C", .93, .0),
    G: ("233039", .47, .07),
    T: ("808080", .8, .0),
}


def linear(code):
    def channel(i):
        v = int(code[i:i+2], 16) / 255.
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return tuple(channel(i) for i in (0, 2, 4))


RGB = {key: linear(value[0]) for key, value in FINISH.items()}


def make_material(name, rgb, rough, metal):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    nodes = mat.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (360, 0)
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.name = "Finish"
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    mat.node_tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    return mat


# Sections are in (y,z) for X, (x,z) for Y and (x,y) for Z. The Y
# permutation changes handedness. All dimensions below are in game tiles.
def xyz(axis, u, v, t):
    if axis == 'X':
        return t, u, v
    if axis == 'Y':
        return u, t, v
    return u, v, t


def uvt(axis, p):
    x, y, z = p
    if axis == 'X':
        return y, z, x
    if axis == 'Y':
        return x, z, y
    return x, y, z


def rect(u, v, width, height, cut=0):
    a, b = u - width/2, u + width/2
    c, d = v - height/2, v + height/2
    if cut <= 0:
        return [(a,c), (b,c), (b,d), (a,d)]
    k = min(cut, width*.45, height*.45)
    return [(a+k,c), (b-k,c), (b,c+k), (b,d-k),
            (b-k,d), (a+k,d), (a,d-k), (a,c+k)]


class Part:
    """Accumulate indexed geometry directly in the vehicle's reference frame."""
    def __init__(self, name):
        self.name = name
        self.points = []
        self.faces = []
        self.finishes = []
        self.tones = []

    def solid(self, rings, mat, tone=1., reverse=False, loop=False):
        n = len(rings[0])
        base = len(self.points)
        for ring in rings:
            assert len(ring) == n
            self.points.extend(ring)

        def face(indices):
            self.faces.append(tuple(reversed(indices)) if reverse else tuple(indices))
            self.finishes.append(mat)
            self.tones.append(tone)

        if not loop:
            face(list(range(base+n-1, base-1, -1)))
        for j in range(len(rings) if loop else len(rings)-1):
            a = base + j*n
            b = base + ((j+1) % len(rings))*n
            for i in range(n):
                k = (i+1) % n
                face((a+i, a+k, b+k, b+i))
        if not loop:
            end = base + (len(rings)-1)*n
            face(list(range(end, end+n)))

    def loft(self, axis, layers, mat=P, tone=1.):
        rings = [[xyz(axis, u, v, t) for u,v in outline] for t, outline in layers]
        self.solid(rings, mat, tone, reverse=(axis == 'Y'))

    def plate(self, axis, t, depth, outline, mat=P, tone=1.):
        self.loft(axis, [(t-depth/2, outline), (t+depth/2, outline)], mat, tone)

    def box(self, center, dims, mat=P, cut=0, bevel=0, axis='Z', tone=1.):
        u, v, t = uvt(axis, center)
        w, h, l = uvt(axis, dims)
        a, b = t-l/2, t+l/2
        outer = rect(u, v, w, h, cut)
        if bevel:
            s = min(bevel, l*.42, w*.35, h*.35)
            inner = rect(u, v, w-2*s, h-2*s, max(cut-.5*s, cut*.5))
            layers = [(a,inner), (a+s,outer), (b-s,outer), (b,inner)]
        else:
            layers = [(a,outer), (b,outer)]
        self.loft(axis, layers, mat, tone)

    def turn(self, axis, center, profile, mat, n=12, tone=1., sign=1, loop=False):
        # Walk the outer surface from -axis to +axis. For a hollow
        # section, return along its bore and join the two end rings.
        u, v, t = uvt(axis, center)
        angles = [2*pi*i/n for i in range(n)]
        rings = [[xyz(axis, u+r*cos(a), v+r*sin(a), t+sign*offset)
                  for a in angles] for offset,r in profile]
        self.solid(rings, mat, tone, reverse=((axis == 'Y') != (sign < 0)), loop=loop)

    def disc(self, axis, center, radius, length, mat, n=12, tone=1.):
        self.turn(axis, center, [(-length/2,radius), (length/2,radius)], mat, n, tone)

    def rod(self, start, end, radius, mat=M, n=6, tone=1.):
        a, b = Vector(start), Vector(end)
        w = (b-a).normalized()
        u = w.cross(Vector((0,0,1) if abs(w.z) < .9 else (0,1,0))).normalized()
        v = w.cross(u)
        offsets = [radius*(cos(2*pi*i/n)*u + sin(2*pi*i/n)*v) for i in range(n)]
        self.solid([[tuple(p+o) for o in offsets] for p in (a,b)], mat, tone)

    def link(self, root, materials):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.points, [], self.faces)
        slots = [m for m in FINISH if m in self.finishes]
        for m in slots:
            mesh.materials.append(materials[m])
        for face, key in zip(mesh.polygons, self.finishes):
            face.material_index = slots.index(key)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = root
        self.obj = obj


def tyre(w, axis, center, side, spare=False):
    # Recessed pressed wheel with a proud bead and a rounded shoulder.
    w.turn(axis, center, [(-.054,.126), (-.043,.144), (.043,.144),
                          (.056,.134), (.062,.113), (.059,.081)], D, 24, sign=side)
    u, v, t = uvt(axis, center)
    # Alternate the bias on the tread. The bottom block has a flat
    # contact patch at exactly z = 0 on each of the six road tyres.
    for i in range(20):
        a = -pi/2 + i*pi/10
        bias = .007 if i % 2 else -.007
        rings = []
        for s in (-1, 1):
            outline = []
            for r, offset in ((.139,-.016), (RADIUS,-.013),
                              (RADIUS,.013), (.139,.016)):
                f = offset + s*bias
                outline.append(xyz(axis, u+r*cos(a)-f*sin(a),
                                   v+r*sin(a)+f*cos(a), t+s*.051))
            rings.append(outline)
        w.solid(rings, D, 1.13, reverse=(axis == 'Y'))
    w.turn(axis, center, [(.055,.086), (.065,.086), (.066,.075), (.061,.064)],
           P, 16, .88, side)
    if spare:
        w.turn(axis, center, [(.060,.039), (.064,.039)], D, 12, sign=side)
        w.turn(axis, center, [(.063,.016), (.072,.016)], M, 6, sign=side)
        return
    w.turn(axis, center, [(.060,.042), (.073,.039), (.079,.031)], M, 10, sign=side)
    for i in range(6):
        a = i*pi/3
        w.disc(axis, xyz(axis, u+.052*cos(a), v+.052*sin(a), t+side*.065),
               .006, .008, M, 5)


def running_gear(h, w):
    for s in (-1, 1):
        h.box((s*.148,-.007,.214), (.045,1.884,.098), D)
        h.box((s*.148,.260,.288), (.061,1.345,.059), M)
    for y in (-.354,.055,.482,.841):
        h.box((0,y,.300), (.668,.048,.038), D)
    for y in (-.912, -.353, .086, .880):
        h.box((0,y,.214), (.574,.048,.060), D)
    h.disc('Y', (0,.003,.158), .021, 1.36, M, 8)
    for y in AXLES:
        h.disc('X', (0,y,RADIUS), .033, .626, D, 8)
        h.turn('X', (0,y,RADIUS), [(-.078,.041), (-.038,.066),
                                   (.038,.066), (.078,.041)], D, 8)
        for s in (-1, 1):
            h.box((s*.218,y,.207), (.046,.268,.021), M)
            h.box((s*.218,y,.224), (.042,.212,.018), D)
            for dy in (-.108,.108):
                h.box((s*.188,y+dy,.220), (.099,.031,.056), D)
            tyre(w, 'X', (s*.318, y, RADIUS), s)

    # Deep pressed-steel wheel covers with a turned-down outer lip.
    for s in (-1, 1):
        for a,b in ((-.700,-.700), (.302,.663)):
            def arch(top, bottom):
                return [(a-.213,.204), (a-.190,.204), (a-.137,bottom),
                        (b+.137,bottom), (b+.190,.204), (b+.213,.204),
                        (b+.150,top), (a-.150,top)]
            h.plate('X', s*.320, .142, arch(.338,.317))
            h.plate('X', s*.388, .012, arch(.339,.311), P, .89)
            h.box((s*.320,b+.201,.147), (.123,.012,.114), D)
    # Deck and rub rails with tie-down plates.
    h.box((0,.274,.332), (.750,1.364,.032), P, .018)
    for s in (-1, 1):
        h.box((s*.373,.274,.332), (.016,1.336,.038), P, tone=.90)
        for y in (-.350, -.045, .254, .529, .808):
            h.box((s*.382,y,.333), (.008,.043,.027), M)
    h.box((0,.940,.242), (.734,.078,.063), P, .014)
    for s in (-1, 1):
        h.box((s*.228,.982,.244), (.110,.015,.038), D)
        h.box((s*.228,.991,.244), (.087,.009,.023), M)
    h.box((0,.978,.207), (.115,.044,.047), M)


def cab(h):
    # Flat nose below the belt line, raked windscreens above it.
    def section(front, rear, width, cut):
        return rect(0, (front+rear)/2, width, rear-front, cut)
    h.loft('Z', [
        (.232, section(-.951,-.447,.599,.044)),
        (.336, section(-.966,-.437,.676,.045)),
        (.429, section(-.966,-.437,.676,.045)),
        (.644, section(-.907,-.437,.676,.045)),
    ])
    h.box((0,-.677,.650), (.695,.502,.028), P, .046, .006)
    h.box((0,-.929,.633), (.595,.036,.018), P, .008)
    h.box((0,-.968,.425), (.573,.018,.015), P)

    def windshield(x, width, height, k, gap, mat):
        outline = rect(x, .534, width, height, k)
        # Local x,z coordinates run in the same plane as the front armour.
        rings = [[(u, -.966 + (z-.429)*(.059/.215) - distance, z)
                  for u,z in outline] for distance in (gap+.005, gap)]
        h.solid(rings, mat, reverse=True)

    for s in (-1, 1):
        windshield(s*.144, .264, .155, .017, .0005, D)
        windshield(s*.144, .245, .136, .011, .005, G)
        h.disc('Y', (s*.045,-.968,.451), .009, .019, M, 6)
        h.rod((s*.045,-.973,.451), (s*.215,-.962,.499), .0045, M, 4)
        h.rod((s*.130,-.965,.491), (s*.257,-.960,.508), .004, D, 4)

        # Recess the opening line and leave a broad lower door skin.
        h.plate('X', s*.339, .006,
                [(-.899,.348),(-.466,.348),(-.466,.628),(-.836,.628),(-.899,.432)], D)
        h.plate('X', s*.344, .008,
                [(-.893,.354),(-.472,.354),(-.472,.622),(-.832,.622),(-.893,.432)])
        h.plate('X', s*.350, .006,
                [(-.861,.460),(-.501,.460),(-.501,.604),(-.809,.604),(-.861,.488)], D)
        h.plate('X', s*.354, .005,
                [(-.849,.470),(-.513,.470),(-.513,.593),(-.802,.593),(-.849,.487)], G)
        h.box((s*.358,-.584,.531), (.007,.011,.134), M)
        h.box((s*.352,-.541,.428), (.012,.063,.012), M)
        for z in (.381,.433):
            h.box((s*.353,-.880,z), (.015,.048,.016), P, tone=.82)
        h.box((s*.350,-.713,.400), (.008,.218,.046), P, .009, axis='X', tone=.94)

        # Twin stays, mirror shell and rear-facing mirror insert.
        h.box((s*.342,-.866,.518), (.016,.018,.137), P)
        for z in (.461,.579):
            h.rod((s*.343,-.866,z), (s*.399,-.894,.519+(z-.52)*.54), .006, M, 5)
        h.box((s*.400,-.897,.522), (.050,.025,.108), M, .009, axis='Y')
        h.box((s*.400,-.882,.522), (.040,.007,.094), G, axis='Y')
        h.box((s*.312,-.451,.250), (.140,.073,.021), M)
        h.box((s*.370,-.454,.215), (.028,.025,.084), M)
        h.box((s*.325,-.451,.172), (.130,.073,.018), P)
        h.box((s*.344,-.451,.183), (.080,.058,.006), D)
        # Vertical entry handrail at the aft jamb.
        for z in (.383,.548):
            h.box((s*.348,-.478,z), (.042,.018,.014), P)
        h.disc('Z', (s*.368,-.478,.465), .007, .180, M, 6)

    # Split intake, recessed lamps and cages set behind the bumper face.
    h.box((0,-.964,.340), (.327,.022,.141), D, .012, axis='Y')
    for i in range(6):
        h.box((0,-.979,.288+i*.021), (.305,.014,.008), M, tone=1.28)
    h.box((0,-.986,.340), (.012,.009,.125), P)
    h.box((0,-.959,.216), (.747,.074,.083), P, .018, .005)
    for s in (-1, 1):
        x = s*.244
        h.box((x,-.961,.325), (.129,.037,.095), D, .013, axis='Y')
        h.box((x,-.981,.328), (.100,.010,.064), M, .009, axis='Y', tone=1.65)
        for dx in (-.052,0,.052):
            h.box((x+dx,-.991,.327), (.007,.012,.083), M)
        for z in (.295,.359):
            h.box((x,-.991,z), (.119,.012,.008), P)
        h.box((s*.269,-.993,.216), (.115,.014,.063), M)
        h.box((s*.151,-.978,.181), (.040,.041,.051), M)
        h.box((s*.151,-.996,.180), (.021,.008,.026), D)
    # Hatch coaming, lid with grab handle, two low roof stiffeners.
    h.disc('Z', (.093,-.669,.666), .134, .012, M, 16)
    h.turn('Z', (.093,-.669,.670), [(0,.127),(.013,.127),(.021,.115)], P, 16)
    h.box((.093,-.546,.686), (.103,.035,.020), P)
    h.box((.093,-.740,.706), (.076,.014,.010), M)
    for x in (.060,.126):
        h.box((x,-.740,.697), (.010,.014,.018), M)
    for x in (-.245,-.129):
        h.box((x,-.690,.666), (.017,.356,.010), P)
    h.disc('Z', (-.265,-.499,.683), .022, .041, M, 8)
    h.turn('Z', (-.265,-.499,.701), [(0,.009),(.030,.006),(.099,.003)], D, 6)


def service_side(h, s):
    # Forward inlet and aft heat exchanger. Each blade projects over a
    # dark back plate so that the passages remain legible at low LOD.
    for y,w in ((-.137,.182),(.642,.273)):
        h.box((s*.341,y,.521), (.009,w,.247), D)
        for j in range(8):
            z = .413 + j*.029
            blade = [(s*.344,z+.009), (s*.362,z-.005),
                     (s*.362,z+.005), (s*.344,z+.016)]
            h.plate('Y', y, w-.012, blade if s > 0 else blade[::-1], P, .94)
        for z in (.394,.652):
            h.box((s*.348,y,z), (.020,w+.009,.013), P)

    if s > 0:
        # The two access doors share one recessed frame on the service side.
        h.box((.341,.230,.500), (.010,.500,.237), D)
        for j in (-1,1):
            y = .230 + j*.123
            h.box((.348,y,.500), (.015,.239,.224), P, .010, .004, 'X')
            for z in (.425,.574):
                h.box((.358,y+j*.108,z), (.014,.029,.040), M)
                h.disc('Z', (.365,y+j*.108,z), .006, .047, P, 6)
            h.box((.357,y-j*.082,.501), (.007,.033,.066), D)
            h.box((.363,y-j*.082,.501), (.013,.012,.044), M, tone=1.35)
    else:
        # Fixed bolted intake on the opposite flank.
        h.box((-.344,.230,.500), (.016,.495,.231), P, .015, axis='X')
        h.box((-.353,.230,.528), (.008,.430,.125), D)
        for i in range(5):
            h.box((-.360,.230,.479+i*.024), (.015,.421,.010), P, tone=.92)
        for y in (.024,.230,.436):
            h.box((-.365,y,.528), (.012,.016,.139), P)
        for y in (.004,.456):
            for z in (.408,.594):
                h.disc('X', (-.354,y,z), .007, .009, M, 6)
    h.box((s*.347,.230,.657), (.019,.500,.067), T, .009, axis='X')
    for y in (-.244,-.032,.492,.801):
        h.box((s*.348,y,.526), (.022,.024,.338), P)
        for z in (.384,.674):
            h.disc('X', (s*.361,y,z), .006, .007, M, 6)


def roof_fan(h):
    # Recess, swept impeller, raised rolled ring and a steel safety grate.
    y = .621
    h.disc('Z', (0,y,.718), .165, .010, D, 24, .63)
    for i in range(8):
        a = i*pi/4
        blade = [(u*cos(a)-v*sin(a), y+u*sin(a)+v*cos(a))
                 for u,v in ((.022,-.009),(.130,-.056),(.143,.009),(.031,.017))]
        h.plate('Z', .725, .006, blade, M, 1.20)
    h.turn('Z', (0,y,.718), [(0,.174),(.013,.174),(.017,.164),(.017,.152),(0,.152)],
           P, 24, loop=True)
    h.disc('Z', (0,y,.729), .038, .014, M, 12)
    for i in range(-6,7):
        dy = i*.023
        h.box((0,y+dy,.736), (2*sqrt(.159**2-dy**2),.005,.006), M, tone=.78)
    for x in (-.068,.068):
        h.box((x,y,.738), (.007,.293,.005), M)
    for s in (-1,1):
        h.box((s*.252,y,.719), (.093,.278,.012), P, .012)
        for x in (.233,.271):
            h.box((s*x,y,.726), (.011,.237,.010), P)


def exhaust(h):
    # Short stack with a dark heat collar, angled rain flap and hinge.
    x, y = .181, -.151
    h.box((x,y,.720), (.185,.146,.013), M, .017, tone=.80)
    h.turn('Z', (x,y,.726), [(0,.066),(.011,.066),(.021,.047)], M, 12)
    h.disc('Z', (x,y,.763), .034, .052, M, 12, .68)
    h.disc('Z', (x,y,.780), .038, .009, D, 12, .71)
    flap = [[(x+.046*cos(i*pi/7), y+.046*sin(i*pi/7), z+.005*cos(i*pi/7))
             for i in range(14)] for z in (.789,.795)]
    h.solid(flap, M, .69)
    h.box((x-.044,y,.781), (.024,.026,.016), M)
    h.box((-.119,y,.719), (.290,.115,.012), D, .010)
    for i in range(5):
        h.box((-.119, y+(i-2)*.021, .727), (.271,.010,.009), P, tone=.92)


def generator(h):
    h.box((0,.280,.356), (.713,1.103,.017), D, .011)
    h.box((0,.280,.530), (.678,1.072,.340), P, .019, .006)
    h.box((0,.280,.706), (.720,1.099,.023), P, .022, .004)
    for s in (-1,1):
        service_side(h, s)
        h.box((s*.333,.279,.717), (.019,1.012,.013), P)
        # Four low lifting loops on the enclosure roof rails.
        for y in (-.178,.721):
            for dy in (-.023,.023):
                h.box((s*.333,y+dy,.730), (.014,.012,.024), M)
            h.box((s*.333,y,.742), (.014,.058,.010), M)

    # The large removable roof cover is the primary team identifier.
    h.box((0,.192,.718), (.526,.477,.009), M, .020)
    h.box((0,.192,.725), (.514,.465,.013), T, .016, .004)
    for s in (-1,1):
        h.box((s*.203,.192,.732), (.017,.353,.007), T)
        for y in (-.010,.394):
            h.disc('Z', (s*.231,y,.733), .007, .006, M, 6)
        h.box((s*.293,.192,.722), (.026,.445,.012), P)
    roof_fan(h)
    exhaust(h)

    # Rear radiator sits above the cable drum.
    h.box((0,.818,.530), (.580,.014,.269), D, .016, axis='Y')
    for i in range(11):
        h.box((0,.826,.412+i*.023), (.557,.009,.009), M, tone=.96)
    for x in (-.279,-.092,.092,.279):
        h.box((x,.831,.530), (.013,.016,.268), P)
    for x in (-.306,.306):
        h.box((x,.821,.532), (.025,.017,.310), P)


def stowage(h, w):
    # The spare stands across the chassis. Its cradle is fixed to the deck.
    tyre(w, 'Y', (.146,-.352,.502), 1, spare=True)
    for x in (.036,.256):
        h.box((x,-.352,.375), (.036,.121,.063), M)
    h.box((.146,-.415,.425), (.038,.018,.161), M)

    # Bundled tarps, cinch straps and buckles in the other half of the gap.
    for z, width, height, shade in ((.403,.289,.109,1.06), (.508,.274,.114,.89),
                                     (.601,.261,.080,1.24)):
        h.box((-.165,-.354,z), (width,.136,height), C, .028, .009, 'X', shade)
    for x in (-.246,-.084):
        h.box((x,-.354,.643), (.023,.131,.009), P, tone=.68)
        for y in (-.424,-.284):
            h.box((x,y,.501), (.023,.009,.286), C, tone=.57)
        h.box((x,-.376,.650), (.027,.020,.008), M)
    h.box((-.320,-.353,.396), (.018,.145,.101), P)

    # Rounded rectangular saddle tank on the left, with dark bands.
    h.box((-.274,-.166,.206), (.177,.455,.189), P, .033, .008, 'Y', .95)
    for y in (-.302,-.030):
        h.box((-.274,y,.206), (.185,.033,.197), M, .036, axis='Y')
        h.box((-.369,y,.208), (.011,.024,.031), P)
    h.disc('X', (-.364,-.208,.246), .026, .014, M, 10)
    h.disc('X', (-.373,-.208,.246), .019, .009, D, 8)

    # Three pressed cans with folded shoulders and open bridge handles.
    h.box((.304,-.155,.119), (.144,.447,.021), M)
    h.box((.248,-.155,.201), (.015,.440,.160), D)
    for j in (-1,0,1):
        y = -.155 + j*.137
        h.loft('Z', [(.129, rect(.311,y,.093,.121,.012)),
                     (.259, rect(.311,y,.093,.121,.012)),
                     (.274, rect(.311,y,.077,.091,.009))], C, 1+.13*j)
        for s in (-1,1):
            h.rod((.359,y-.044,.195-s*.048), (.359,y+.044,.195+s*.048), .005, C, 4, 1.22)
            h.box((.303,y+s*.032,.282), (.014,.014,.023), C)
        h.box((.303,y,.294), (.014,.078,.012), C)
        h.disc('Z', (.331,y-.025,.279), .014, .013, M, 6)
    for y in (-.370,.060):
        h.box((.304,y,.211), (.143,.015,.190), M)
    h.box((.370,-.155,.207), (.017,.443,.024), P)
    h.box((.381,-.155,.206), (.009,.031,.035), M)


def rear_kit(h):
    # Transverse reel with the outer layer of cable modelled in relief.
    y, z = .918, .437
    profile = [(-.110,.056)]
    for i in range(11):
        a = -.110 + i*.020
        profile.extend(((a+.010,.066),(a+.020,.056)))
    h.turn('X', (0,y,z), profile, D, 12, .80)
    for s in (-1,1):
        h.disc('X', (s*.116,y,z), .078, .012, P, 16)
        h.disc('X', (s*.123,y,z), .058, .006, M, 12)
        h.plate('X', s*.137, .016,
                [(.860,.346),(.955,.346),(.939,.451),(.897,.451)], P)
        h.disc('X', (s*.137,y,z), .021, .040, M, 8)
        h.disc('X', (s*.158,y,z), .011, .012, D, 6)
    cable = [(.084,.978,.445),(.090,.989,.384),(.119,.982,.332),(.182,.961,.321)]
    for a,b in zip(cable, cable[1:]):
        h.rod(a,b,.009,D,6)
    h.box((.184,.951,.322), (.035,.048,.035), M)

    # Two retracted corner jacks. The foot plates stay well off the ground.
    for s in (-1,1):
        x = s*.331
        h.box((s*.264,.930,.298), (.209,.074,.069), M)
        h.box((x,.934,.325), (.085,.086,.199), P, .012)
        for height in (.237,.405):
            h.box((x,.934,height), (.098,.099,.020), M, .011)
        h.disc('Z', (x,.934,.211), .026, .061, M, 8)
        h.turn('Z', (x,.934,.166), [(0,.058),(.014,.058),(.026,.040)], P, 10, .84)
        h.disc('X', (s*.378,.934,.357), .016, .021, M, 8)
        h.box((s*.390,.934,.357), (.009,.040,.009), D)


# Bake vertex positions and actual panel edges directly into the shared
# UV layout. This CPU pass needs neither Cycles nor a render device.
SIZE = 1024


def unwrap(parts):
    bpy.ops.object.select_all(action='DESELECT')
    for part in parts:
        part.obj.data.uv_layers.new(name="UVMap")
        part.obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0].obj
    try:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        result = bpy.ops.uv.smart_project(angle_limit=radians(68),
                                          margin_method='ADD',
                                          island_margin=.0016,
                                          area_weight=.15,
                                          correct_aspect=False,
                                          scale_to_bounds=False)
        if 'FINISHED' not in result:
            raise RuntimeError("Smart UV Project did not finish")
    finally:
        if bpy.context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')


def sharp_edges(mesh):
    normals = {}
    sharp = set()
    for f in mesh.polygons:
        normal = f.normal.copy()
        for key in f.edge_keys:
            if key in normals and normals[key].dot(normal) < .91:
                sharp.add(key)
            normals[key] = normal
    return sharp


def paint_part(part, pixels, coverage):
    mesh = part.obj.data
    mesh.calc_loop_triangles()
    points = [tuple(v.co) for v in mesh.vertices]
    slots = [m.name for m in mesh.materials]
    layer = mesh.uv_layers.active
    if hasattr(layer, "uv"):
        coords = [tuple(item.vector * SIZE) for item in layer.uv]
    else:
        coords = [tuple(item.uv * SIZE) for item in layer.data]
    sharp = sharp_edges(mesh)
    srgb = {k: tuple(int(v[0][i:i+2],16)/255. for i in (0,2,4))
            for k,v in FINISH.items()}
    dirt = (.625, .536, .414)
    for tri in mesh.loop_triangles:
        f = tri.polygon_index
        face = mesh.polygons[f]
        mat = slots[face.material_index]
        nz = face.normal.z
        tone = part.tones[f] * (1. + .065*min(0.,nz))
        is_paint = mat == P
        if is_paint:
            tone *= 1. + .037*max(0.,nz)
        red, green, blue = (tone*c for c in srgb[mat])
        (ax,ay),(bx,by),(cx,cy) = [coords[i] for i in tri.loops]
        ids = tuple(tri.vertices)
        va, vb, vc = [points[i] for i in ids]
        det = (by-cy)*(ax-cx) + (cx-bx)*(ay-cy)
        if abs(det) < 1.e-8:
            continue

        # Convert barycentric weights to distances in atlas pixels. Only
        # hard model edges get wear, never triangulation diagonals.
        ha = abs(det)/math.hypot(bx-cx, by-cy)
        hb = abs(det)/math.hypot(cx-ax, cy-ay)
        hc = abs(det)/math.hypot(ax-bx, ay-by)
        ea, eb, ec = [tuple(sorted((ids[i],ids[(i+1)%3]))) in sharp
                      for i in (1,2,0)]
        x0 = max(0, math.floor(min(ax,bx,cx)-1.6))
        x1 = min(SIZE, math.ceil(max(ax,bx,cx)+1.6))
        y0 = max(0, math.floor(min(ay,by,cy)-1.6))
        y1 = min(SIZE, math.ceil(max(ay,by,cy)+1.6))
        dax, day = (by-cy)/det, (cx-bx)/det
        dbx, dby = (cy-ay)/det, (ax-cx)/det
        for py in range(y0,y1):
            ra = (.5-cx)*dax + (py+.5-cy)*day
            rb = (.5-cx)*dbx + (py+.5-cy)*dby
            for px in range(x0,x1):
                a, b = ra + px*dax, rb + px*dbx
                c = 1.-a-b
                da, db, dc = ha*a, hb*b, hc*c
                score = min(da,db,dc)
                index = py*SIZE + px
                # Conservative coverage pads narrow UV islands. A true
                # interior sample always wins over another island's padding.
                if score < -1.6 or score <= coverage[index]:
                    continue
                coverage[index] = score
                if score < 0:
                    a,b,c = max(0.,a),max(0.,b),max(0.,c)
                    total = a+b+c
                    a,b,c = a/total,b/total,c/total
                z = va[2]*a + vb[2]*b + vc[2]*c
                noise = (((px*73856093) ^ (py*19349663)) & 255)/255. - .5
                dust = max(0., 1.-z/.427)
                dust *= dust*(.255+.032*noise)
                light = 1. + noise*.016
                if is_paint or mat == M:
                    edge = min(da if ea else 3., db if eb else 3., dc if ec else 3.)
                    wear = min(1.,max(0.,1.-edge/1.65))
                    light -= (.105 + .024*noise)*wear*wear
                if z > .698:
                    x = va[0]*a + vb[0]*b + vc[0]*c
                    y = va[1]*a + vb[1]*b + vc[1]*c
                    soot = max(0., 1.-((x-.181)/.142)**2-((y+.142)/.120)**2)
                    light *= 1.-.23*soot*soot
                k = 4*index
                light *= 1.-dust
                pixels[k] = red*light + dirt[0]*dust
                pixels[k+1] = green*light + dirt[1]*dust
                pixels[k+2] = blue*light + dirt[2]*dust


def bake(parts, materials):
    unwrap(parts)
    # Blender byte images store sRGB samples. Pack in memory, so the
    # glTF writer can encode a single JPEG without a loose texture file.
    pixels = array('f', [.53,.48,.39,1.])*(SIZE*SIZE)
    coverage = array('f', [-2.])*(SIZE*SIZE)
    for part in parts:
        paint_part(part, pixels, coverage)
    if sum(value >= 0 for value in coverage) < SIZE*SIZE*.08:
        raise RuntimeError("Unexpectedly empty UV atlas")
    image = bpy.data.images.new("Truck finish", width=SIZE, height=SIZE,
                                alpha=False, float_buffer=False)
    image.colorspace_settings.name = 'sRGB'
    image.pixels.foreach_set(pixels)
    image.update()
    image.file_format = 'PNG'
    image.pack()
    for key, mat in materials.items():
        if key == T:
            continue
        tree = mat.node_tree
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.location = (-360, 0)
        tree.links.new(tex.outputs["Color"], tree.nodes["Finish"].inputs["Base Color"])


def flat_colors(parts, materials):
    for mat in materials.values():
        tree = mat.node_tree
        for node in list(tree.nodes):
            if node.type == 'TEX_IMAGE':
                tree.nodes.remove(node)
    for part in parts:
        layers = part.obj.data.uv_layers
        while len(layers):
            layers.remove(layers[0])


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def export_glb():
    result = bpy.ops.export_scene.gltf(
        filepath=GLB, export_format='GLB', export_yup=True,
        export_apply=True, export_materials='EXPORT',
        export_texcoords=True, export_normals=True,
        export_image_format='JPEG', export_keep_originals=False,
        export_cameras=False, export_lights=False,
        export_animations=False, export_skins=False, export_morph=False,
    )
    require('FINISHED' in result, "glTF export was cancelled")
    size = os.path.getsize(GLB)
    require(size < 3_000_000, f"GLB too large ({size} bytes)")
    with open(GLB, 'rb') as stream:
        magic, version, length, count, kind = struct.unpack('<4sIII4s', stream.read(20))
        require(magic == b'glTF' and version == 2 and length == size and kind == b'JSON',
                "Invalid GLB 2 header or JSON chunk")
        data = json.loads(stream.read(count).decode('utf-8'))
    require(all('uri' not in buf for buf in data['buffers']), "External GLB buffer")
    return data


def export_with_finish(parts, materials):
    try:
        bake(parts, materials)
        data = export_glb()
        images = data.get('images', [])
        require(len(images) == 1 and images[0].get('mimeType') == 'image/jpeg'
                and 'bufferView' in images[0] and 'uri' not in images[0],
                "Atlas was not embedded as a single JPEG")
        for mat in data['materials']:
            pbr = mat['pbrMetallicRoughness']
            require(('baseColorTexture' in pbr) == (mat['name'] != T),
                    "Unexpected atlas binding")
        return data
    except Exception:
        traceback.print_exc()
        print("Texture pass failed. Retrying the export with flat material colours.")
        flat_colors(parts, materials)
        data = export_glb()
        require(not data.get('images'), "Flat export retained a texture")
        return data


def check_glb(data):
    def near(actual, expected, label, tol=.01):
        require(len(actual) == len(expected) and
                all(abs(a-b) <= tol for a,b in zip(actual, expected)),
                f"{label} was {actual}, expected {expected}")

    nodes = data['nodes']
    names = [n.get('name') for n in nodes]
    require(len(names) == 3 and set(names) == {ROOT, "Hull", "Wheels"},
            f"Wrong glTF nodes {names}")
    root_id = names.index(ROOT)
    root = nodes[root_id]
    require(len(data['scenes']) == 1 and data['scenes'][0]['nodes'] == [root_id],
            "Wrong scene root")
    require('mesh' not in root and sorted(root.get('children', [])) ==
            sorted([names.index("Hull"), names.index("Wheels")]), "Wrong parentage")
    require(not data.get('animations') and not data.get('cameras')
            and 'KHR_lights_punctual' not in data.get('extensionsUsed', []),
            "Unexpected camera, light or animation")
    mats = [m.get('name') for m in data['materials']]
    require(len(mats) == 6 and set(mats) == set(FINISH), f"Wrong materials {mats}")
    team = data['materials'][mats.index(T)]['pbrMetallicRoughness']
    near(team.get('baseColorFactor', [])[:3], RGB[T], "TeamColor", .001)
    require('baseColorTexture' not in team, "TeamColor must stay tintable")
    require(len(data['meshes']) == 2, "Expected exactly two glTF meshes")
    # Both children were built in root coordinates. Verify identity before
    # combining the POSITION accessor bounds, already in glTF's Y-up basis.
    identity = [1 if i % 5 == 0 else 0 for i in range(16)]
    lo = [math.inf]*3
    hi = [-math.inf]*3
    used = set()
    triangles = 0
    counts = {}
    for node in nodes:
        name = node['name']
        for key,default in (('matrix',identity),('translation',[0,0,0]),
                            ('scale',[1,1,1]),('rotation',[0,0,0,1])):
            near(node.get(key,default), default, f"{name} {key}", 1.e-5)
        if name == ROOT:
            continue
        require(not node.get('children'), f"Unexpected child of {name}")
        bottom, front = math.inf, -math.inf
        count = 0
        for prim in data['meshes'][node['mesh']]['primitives']:
            require(prim.get('mode',4) == 4, "Non-triangle primitive")
            used.add(mats[prim['material']])
            positions = data['accessors'][prim['attributes']['POSITION']]
            elements = (data['accessors'][prim['indices']] if 'indices' in prim
                        else positions)
            require(elements['count'] % 3 == 0, "Incomplete triangle")
            count += elements['count']//3
            for i in range(3):
                lo[i] = min(lo[i],positions['min'][i])
                hi[i] = max(hi[i],positions['max'][i])
            bottom = min(bottom, positions['min'][1])
            front = max(front, positions['max'][2])
        if name == "Wheels":
            near([bottom], [0.], "Tyre contact plane", .0001)
            # The front axle has a shorter overhang than the rear tandem.
            near([front], [-AXLES[0]+RADIUS], "Cab end must face +Z")
        counts[name] = count
        triangles += count
    require(used == set(FINISH), f"Unexpected material assignments {used}")
    require(8000 <= triangles <= 16000, f"Out of budget at {triangles} triangles")
    near(lo, [-.425,0.,-1.], "Minimum XYZ")
    near(hi, [.425,.800,1.], "Maximum XYZ")
    near([b-a for a,b in zip(lo,hi)], [.850,.800,2.], "Width, height, length")
    require(hi[1] < .9, "Vehicle exceeds height ceiling")
    print(f"Checked {GLB} ({os.path.getsize(GLB)} bytes), {triangles} triangles {counts}")
    print(f"glTF bounds {lo} to {hi}, materials {mats}")


def point_at(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()


def studio(scene):
    # Preview-only ground and lighting are created after GLB verification.
    world = bpy.data.worlds.new("Desert daylight")
    world.use_nodes = True
    scene.world = world
    tree = world.node_tree
    tree.nodes.clear()
    sky = tree.nodes.new('ShaderNodeBackground')
    sky.inputs['Color'].default_value = (.70,.81,1.,1.)
    sky.inputs['Strength'].default_value = .49
    tree.links.new(sky.outputs[0], tree.nodes.new('ShaderNodeOutputWorld').inputs['Surface'])
    sun = bpy.data.lights.new("Noon", 'SUN')
    sun.energy = 3.15
    sun.color = (1.,.913,.765)
    sun.angle = radians(4)
    lamp = bpy.data.objects.new("Noon", sun)
    scene.collection.objects.link(lamp)

    ground = make_material("Preview sand", linear("CBA878"), .97, 0.)
    tree = ground.node_tree
    nodes = tree.nodes
    position = nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    noise = nodes.new("ShaderNodeTexNoise")
    tree.links.new(position, noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = 35.
    noise.inputs["Detail"].default_value = 3.
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*linear("B8956B"),1.)
    ramp.color_ramp.elements[1].color = (*linear("D3B383"),1.)
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], nodes["Finish"].inputs["Base Color"])
    bpy.ops.mesh.primitive_plane_add(size=120, location=(0,0,-.0002))
    bpy.context.object.data.materials.append(ground)

    lens = bpy.data.cameras.new("Orthographic")
    lens.type = 'ORTHO'
    lens.clip_start = .01
    lens.clip_end = 100.
    camera = bpy.data.objects.new("Preview", lens)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera, lamp


def preview(scene):
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.exposure = -.10
    render = scene.render
    render.resolution_percentage = 100
    render.resolution_x = render.resolution_y = 512
    render.pixel_aspect_x = render.pixel_aspect_y = 1.
    render.image_settings.file_format = 'PNG'
    render.image_settings.color_mode = 'RGBA'
    render.image_settings.color_depth = '8'
    render.film_transparent = False
    render.use_stamp = False
    render.filepath = PREVIEW
    camera, lamp = studio(scene)

    # Reuse the destination for each intermediate render. Read back the
    # display-referred pixels to avoid applying the view transform twice.
    row = 512*4
    pair = array('f', [0.])*(512*row*2)
    for column, (yaw, pitch, scale, height) in enumerate((
            (-42., 50., 2.28, .345),
            (90.,  4., 2.24, .372))):
        a, b = radians(yaw), radians(pitch)
        lamp.location = (math.copysign(3.8, yaw), -4.7, 8.6)
        point_at(lamp, (0,0,0))
        target = Vector((0,0,height))
        camera.location = target + 6*Vector((sin(a)*cos(b), -cos(a)*cos(b), sin(b)))
        point_at(camera, target)
        camera.data.ortho_scale = scale
        bpy.context.view_layer.update()
        status = bpy.ops.render.render(write_still=True)
        require('FINISHED' in status, "Eevee render did not finish")
        frame = bpy.data.images.load(PREVIEW, check_existing=False)
        try:
            require(tuple(frame.size) == (512,512), "Unexpected preview resolution")
            values = array('f', [0.])*(512*row)
            frame.pixels.foreach_get(values)
            for y in range(512):
                start = (2*y+column)*row
                pair[start:start+row] = values[y*row:(y+1)*row]
        finally:
            bpy.data.images.remove(frame)
    result = bpy.data.images.new("Generator truck", width=1024, height=512, alpha=False)
    result.pixels.foreach_set(pair)
    result.update()
    result.filepath_raw = PREVIEW
    result.file_format = 'PNG'
    result.save()
    with open(PREVIEW, 'rb') as stream:
        header = stream.read(24)
    require(header[:8] == b'\x89PNG\r\n\x1a\n' and
            struct.unpack('>II', header[16:24]) == (1024,512),
            "Expected a 1024 by 512 PNG preview")
    print(f"Saved {PREVIEW}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    materials = {key: make_material(key, RGB[key], rough, metal)
                 for key, (_,rough,metal) in FINISH.items()}
    root = bpy.data.objects.new(ROOT, None)
    scene.collection.objects.link(root)
    hull, wheels = Part("Hull"), Part("Wheels")
    running_gear(hull, wheels)
    cab(hull)
    generator(hull)
    stowage(hull, wheels)
    rear_kit(hull)
    parts = (hull, wheels)
    for part in parts:
        part.link(root, materials)
    bpy.context.view_layer.update()
    gltf = export_with_finish(parts, materials)
    check_glb(gltf)
    preview(scene)


if __name__ == "__main__":
    main()
