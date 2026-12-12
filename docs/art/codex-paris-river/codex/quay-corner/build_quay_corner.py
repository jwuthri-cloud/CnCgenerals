"""Build the Paris river-kit outside corner with stock Blender 5.3.

Run in this directory with
/opt/homebrew/bin/blender -b --factory-startup --python build_quay_corner.py

The surface functions are evaluated directly in the unwrapped charts. This
keeps the mortar and the flood marks registered in tile coordinates without
requiring high-poly geometry, an add-on or any input images.
"""
from array import array
import json
import math
from math import atan2, cos, exp, floor, hypot, pi, sin, sqrt, tau
from pathlib import Path
import random
import struct
import subprocess
import sys

import bpy
import bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent
GLB = HERE / "quay-corner.glb"
NOTES = HERE / "NOTES.md"
PREVIEW = HERE / "preview.png"
ROOT = "Paris_QuayCorner"
MASONRY = ROOT + "_Stone"
FITTINGS = ROOT + "_Iron"
N, DENSITY = 1024, 168
BED, WATER, SLAB = -5.60, -5.25, -0.09
RING_X, EYE_Z = -0.216, -1.218
RADIUS, GAUGE = 0.139, 0.020
RING_Z = EYE_Z - RADIUS
# Each pair is the pixel position of a chart's local origin, measured from
# the lower left in Blender. All dimensions within charts are in tiles.
FACE = [(8, 16), (184, 16)]
END = [(360, 16), (544, 16)]
SOLE, CROWN, FLAGS = (728, 8), (728, 184), (728, 368)
BACK = [(902, 8), (902, 88)]
CORD = [(728, 512), (728, 576)]
LIP = [(728, 648), (728, 712)]
LOOP, CLASP, PLATE, RIM = (728, 792), (728, 856), (922, 192), (728, 896)
STUD = [(944, 272 + i * 40) for i in range(4)]

# Waterward coordinate, height. The projecting roll carries the little
# flat fillet above the ovolo, with its upper bed exactly at -0.25.
MOULD = [(.44, -.35), (.462, -.35), (.482, -.341), (.495, -.325),
         (.50, -.305), (.497, -.286), (.488, -.271), (.50, -.266),
         (.50, -.25), (.44, -.25)]
CAP = [(.44, .24), (.49, .24), (.5, .25)]
INNER = [(.18, 0.), (.18, .24), (.18, .29), (.19, .30)]
# Fascia station, surviving height, longitudinal and transverse position
# of the corresponding broken arris on the top. Both legs share one tip.
BREAKS = [
    [(-.50,.288,-.50,.488), (-.108,.288,-.108,.488),
     (-.069,.274,-.075,.477), (-.049,.282,-.048,.485),
     (-.011,.288,-.011,.488), (.304,.288,.304,.488),
     (.343,.279,.341,.482), (.384,.261,.361,.454),
     (.423,.269,.383,.458), (.461,.256,.402,.438), (.50,.253,.426,.426)],
    [(-.50,.288,-.50,.488), (.144,.288,.144,.488), (.165,.282,.162,.483),
     (.187,.288,.187,.488), (.326,.288,.326,.488),
     (.368,.272,.360,.471), (.385,.277,.374,.474), (.415,.259,.392,.451),
     (.466,.264,.409,.445), (.50,.253,.426,.426)]
]


def lengths(points):
    result = [0.]
    for a, b in zip(points, points[1:]):
        result.append(result[-1] + math.dist(a, b))
    return result


MC, LC, BC = [lengths(line) for line in (MOULD, CAP, INNER)]


def uv(origin, u, v):
    return ((origin[0] + DENSITY*u) / N, (origin[1] + DENSITY*v) / N)


def xyz(side, s, q, h):
    # Local s increases from the cut toward the mitre. Local q increases
    # toward the water, so side 0 faces Blender -Y and side 1 faces +X.
    return (s, -q, h) if side == 0 else (q, -s, h)


class Shell:
    """Build indexed, manifold shells, preserving loop UVs at seams."""
    def __init__(self, name, slots):
        self.name = name
        self.slots = slots
        self.lookup = {}
        self.positions, self.polys, self.info = [], [], []

    def vertex(self, co):
        key = tuple(round(a, 9) for a in co)
        if key not in self.lookup:
            self.lookup[key] = len(self.positions)
            self.positions.append(key)
        return self.lookup[key]

    def face(self, coords, tex, slot=0, smooth=False):
        idx = [self.vertex(p) for p in coords]
        assert len(idx) == len(set(idx)) == len(tex) and len(idx) >= 3
        self.polys.append(idx)
        self.info.append((tex, slot, smooth))

    def create(self, parent):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.positions, [], self.polys)
        for name in self.slots:
            mesh.materials.append(bpy.data.materials[name])
        layer = mesh.uv_layers.new(name='UVMap')
        for poly, (tex, slot, smooth) in zip(mesh.polygons, self.info):
            poly.material_index = slot
            poly.use_smooth = smooth
            for i, st in zip(poly.loop_indices, tex):
                assert all(0. < a < 1. for a in st)
                layer.uv[i].vector = st
        bm = bmesh.new()
        bm.from_mesh(mesh)
        holes = [(e.verts[0].co[:], e.verts[1].co[:]) for e in bm.edges if not e.is_manifold]
        assert not holes, holes[:12]
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method='BEAUTY', ngon_method='BEAUTY')
        assert all(f.calc_area() > 1.e-9 for f in bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent
        print(self.name, len(mesh.polygons), 'triangles', flush=True)
        return obj


def make_stone(parent):
    m = Shell(MASONRY, ['Stone', 'Paving'])

    def level(plan, h, chart, slot=0):
        m.face([(x, -z, h) for x, z in plan],
               [uv(chart, x+.5, z+.5) for x, z in plan], slot)

    level([(-.5,-.5), (.44,-.5), (.44,.44), (-.5,.44)], BED, SOLE)
    # The 0.09 thick paving runs under 0.08 of the east parapet.
    # Its concealed top and the matching bed are internal to this solid.
    level([(-.5,-.5), (.18,-.5), (.18,.18), (-.5,.18)], 0, FLAGS, 1)
    for k in (0, 1):
        def pt(s, q, h):
            return xyz(k, s, q, h)

        def cut(profile, slot=0):
            m.face([pt(-.5,q,h) for q,h in profile],
                   [uv(END[k], q+.5, h-BED) for q,h in profile], slot)

        def run(line, chart, vs):
            for j in range(len(line)-1):
                (q0,h0), (q1,h1) = line[j:j+2]
                points = [(-.5,q0,h0,vs[j]), (q0,q0,h0,vs[j]),
                          (q1,q1,h1,vs[j+1]), (-.5,q1,h1,vs[j+1])]
                m.face([pt(s,q,h) for s,q,h,v in points],
                       [uv(chart, s+.5, v) for s,q,h,v in points])

        for hs in ([BED, -.35], [-.25, SLAB, 0., .24]):
            run([(.44,h) for h in hs], FACE[k], [h-BED for h in hs])
        run(MOULD, CORD[k], MC)
        run(INNER, BACK[k], BC)
        run(CAP, LIP[k], LC)
        # Flat cuts use the actual section. There are no end returns.
        edge = .18 if k == 0 else .26
        cut([(-.5,BED), (.44,BED), (.44,-.35), (.44,-.25),
             (.44,SLAB), (edge,SLAB), (-.5,SLAB)])
        cut(MOULD)
        cut([(-.5,SLAB), (edge,SLAB), (edge,0.)] +
            ([(.18,0.)] if k else []) + [(-.5,0.)], 1)
        cut([(edge,SLAB), (.44,SLAB), (.44,0.), (edge,0.)])
        cut([(.18,0.)] + ([(edge,0.)] if k else []) +
            [(.44,0.), (.44,.24), (.18,.24)])
        cut([(.18,.24)] + CAP + [(.5,.288), (.488,.30), (.19,.30), (.18,.29)])
        # Broken outer edge of the crown. Each shard has its own plane.
        edge_line = BREAKS[k]
        fascia = [(-.50,.25), (.5,.25)] + [(s,b) for s,b,t,q in reversed(edge_line)]
        m.face([pt(s,.5,h) for s,h in fascia],
               [uv(LIP[k],s+.5,LC[-1]+h-.25) for s,h in fascia])
        top = [(-.5,.19), (.19,.19)] + [(t,q) for s,b,t,q in reversed(edge_line)]
        level(top if k == 0 else [(q,s) for s,q in top], .30, CROWN)
        for a,b in zip(edge_line, edge_line[1:]):
            def pair(p):
                s,h,t,q = p
                v = LC[-1] + h - .25
                return [(pt(s,.5,h),uv(LIP[k],s+.5,v)),
                        (pt(t,q,.30),uv(LIP[k],(t+s)*.5+.5,v+math.dist((s,.5,h),(t,q,.30))))]
            la, ha = pair(a)
            lb, hb = pair(b)
            for tri in [(la,lb,ha), (ha,lb,hb)]:
                m.face([p for p,st in tri], [st for p,st in tri])
    return m.create(parent)


def make_iron(parent):
    m = Shell(FITTINGS, ['Iron'])

    def strip(a, b, origin, start, end, distances, smooth=False):
        for i in range(len(distances)-1):
            j = (i+1) % len(a)
            s0, s1 = distances[i:i+2]
            m.face([a[i], a[j], b[j], b[i]],
                   [uv(origin,x,y) for x,y in ((start,s0),(start,s1),(end,s1),(end,s0))],
                   smooth=smooth)

    # Forged loop hanging from the centre of the keeper.
    def loop(i):
        a = tau*i/12
        pts = []
        for j in range(8):
            b = tau*j/8
            r = RADIUS + GAUGE*cos(b)
            pts.append((RING_X+r*sin(a), -(.470 + GAUGE*sin(b) + .002*cos(a)),
                        RING_Z+r*cos(a)))
        return pts

    for i in range(12):
        strip(loop(i), loop(i+1), LOOP, tau*RADIUS*i/12, tau*RADIUS*(i+1)/12,
              [tau*GAUGE*j/8 for j in range(9)], smooth=True)

    # The back plate has clipped corners and a rolled perimeter.
    plate = [(-.073,-.091),(.073,-.091),(.10,-.065),(.10,.065),
             (.073,.091),(-.073,.091),(-.10,.065),(-.10,-.065)]
    def octagon(d, a):
        return [(RING_X+x*a,-d,EYE_Z+h*a) for x,h in plate]

    p0, p1, p2 = octagon(.438,1.), octagon(.448,1.), octagon(.453,.90)
    perimeter = lengths(plate+[plate[0]])
    strip(p0,p1,RIM,0.,.010,perimeter)
    strip(p1,p2,RIM,.010,.021,perimeter)
    for ring, offset in ((p0,.34),(p2,0.)):
        m.face(ring,[uv(PLATE,x-RING_X+.10+offset,h-EYE_Z+.10) for x,y,h in ring])

    # Staple follows a shallow elliptical arch that traps the top bar of the loop.
    path = [(.446,-.052), (.470,-.052), (.487,-.041), (.494,-.022),
            (.494,.022), (.487,.041), (.470,.052), (.446,.052)]
    cross = [(-.021,-.006),(.021,-.006),(.025,0.),(.021,.006),(-.021,.006),(-.025,0.)]
    staple = []
    for i, (d,h) in enumerate(path):
        d0,h0 = path[max(i-1,0)]
        d1,h1 = path[min(i+1,len(path)-1)]
        span = hypot(d1-d0,h1-h0)
        staple.append([(RING_X+x, -(d+w*(h1-h0)/span), EYE_Z+h-w*(d1-d0)/span)
                       for x,w in cross])
    arc = lengths(path)
    for i in range(len(path)-1):
        strip(staple[i],staple[i+1],CLASP,arc[i],arc[i+1],lengths(cross+[cross[0]]))
    for idx,offset in ((0,.35),(-1,.50)):
        m.face(staple[idx],[uv(CLASP,offset+x,.04+w) for x,w in cross])

    for b,(dx,dz) in enumerate([(-.065,-.056),(.065,-.056),(.065,.056),(-.065,.056)]):
        # Six-sided domed rivets, only the outer cap is exposed.
        def head(d,r):
            return [(RING_X+dx+r*cos(j*tau/6), -d, EYE_Z+dz+r*sin(j*tau/6)) for j in range(6)]
        a, c = head(.452,.016), head(.465,.010)
        strip(a,c,STUD[b],.006,.021,[j*.016 for j in range(7)])
        for ring,t in ((a,.09),(c,.16)):
            m.face(ring,[uv(STUD[b], x-RING_X-dx+t,z-EYE_Z-dz+.049) for x,y,z in ring])
    return m.create(parent)


# ---- Base-colour bake -----------------------------------------------------
# Work in 8-bit sRGB palette units until writing to Blender's linear pixels.
rng = random.Random(30917)
FIELD = tuple(rng.uniform(-1., 1.) for _ in range(65536))


def noise(x, y):
    i, j = floor(x), floor(y)
    a, b = x-i, y-j
    a *= a*(3.-2.*a)
    b *= b*(3.-2.*b)
    u, v = i & 255, (i+1) & 255
    p, q = (j & 255) << 8, ((j+1) & 255) << 8
    return ((1.-b)*((1.-a)*FIELD[p+u]+a*FIELD[p+v])
            + b*((1.-a)*FIELD[q+u]+a*FIELD[q+v]))


def clamp(x):
    return max(0., min(1., x))


def ease(a,b,x):
    t = clamp((x-a)/(b-a))
    return t*t*(3.-2.*t)


def tint(a,b,t):
    return tuple(u+(v-u)*t for u,v in zip(a,b))


def value(c,v):
    return c[0]+v, c[1]+v, c[2]+v


def bell(t):
    return exp(-t*t) if -3. < t < 3. else 0.


def grain(x,y):
    # Uneven, fine limestone matrix with occasional dark pores.
    t = noise(142*x,132*y)
    return (4.1*noise(39*x,41*y) + 3.5*noise(87*x,94*y)
            + 3.*t - 14.*ease(.67,1.,t))


def erosion(dist, fine, pits):
    # Dark inside the bed, with a much softer shadow in the chipped margin.
    d = abs(dist + .003*fine) - .009*max(pits-.34,0.)
    return (-36.*ease(.008,.003,d) - 12.*ease(.020,.005,d)
            - 5.*ease(.039,.011,d))


# An impact is cut into the ashlar in colour. The fractured margin is
# angular, with short radial cracks and a wind-drawn deposit above it.
HITS = (
    [(.563,-2.63,.104), (.415,-2.719,.033), (.708,-2.55,.026),
     (.512,-2.819,.019), (.307,-.689,.030), (.655,-3.879,.036)],
    [(.378,-1.58,.087), (.512,-1.66,.025), (.27,-1.52,.019),
     (.593,-.445,.035), (.61,-3.255,.057), (.355,-2.28,.023)]
)


def damage(k,u,h,rough,fine):
    amount = 0.
    for x,z,r in HITS[k]:
        dx, dy = u-x, h-z
        if abs(dx) > 3.6*r or dy < -2*r or dy > 10*r:
            continue
        if dy > -.2*r:
            wind = dx + (.13 if k else -.12)*dy
            plume = bell((wind+.25*r*rough)/(1.15*r+.13*max(dy,0.)))
            amount += (41.+11.*rough+9.*fine)*plume*ease(9.*r,.05*r,dy)
        if abs(dx) > 2.1*r or abs(dy) > 2.1*r:
            continue
        a = atan2(dy,dx)
        d = hypot(dx,dy)/r + .12*cos(5.*a+z) + .08*sin(8.*a) + .18*fine
        amount += 29.*ease(1.68,.52,d) + 35.*ease(1.02,.77,d)
        if d < 1.05:
            amount += 17.*sin(a)*ease(.28,.74,d)+6.*rough
        elif d < 2.0 and r > .052:
            amount += 37.*ease(.13,.0,abs(sin(3*a+z+.14*fine)))*ease(2.,1.1,d)
    return amount


def anchor_shadow(u,h,base,fine):
    dx = u-.5-RING_X
    dy = h-EYE_Z
    if abs(dx) > .243 or dy > .20 or dy < -1.15:
        return base
    # Oxide bleeds mainly from the two lower pins and the keeper.
    tail = ease(-.036,-.112,dy)*ease(-1.,-.1,dy)
    rust = tail*(.52*bell((abs(dx+.009*fine)-.065)/.019)
                 +.23*bell((dx+.012*fine)/.048))
    base = tint(base,(116.,72.,42.),rust)
    d_plate = max(abs(dx)-.10,abs(dy)-.091, .707*(abs(dx)+abs(dy)-.165))
    d_ring = abs(hypot(dx+.006,h-RING_Z+.018)-RADIUS)
    return value(base,-38.*ease(.034,-.006,d_plate)-25.*bell(d_ring/.029))


def ashlar(u,h,k):
    # Both faces have a common field at the tangent cut and the mitre.
    # Only the middle of a run receives local damage or fittings.
    inside = ease(.10,.19,min(u,.94-u))
    row = floor(-h/.35+1.e-8)
    joint = .25 if row & 1 else .50
    quoin = u >= joint
    if row == -1:
        joint = .5
        quoin = u >= joint
    # Alternate long and short quoins. The long one replaces a would-be
    # 0.19-wide sliver next to the return on alternate courses.
    du = u-joint
    if joint == .5 and u < .25:
        du = u
    dh = h - .35*floor(h/.35+.5) if h < .20 else .4
    cloud = noise(4.*u+2,3.6*h)
    n = noise(19.*u,17.*h+5.)
    fine = noise(81.*u+22.,73.*h)
    gouge = noise(44.*u,38.*h)
    stone = FIELD[(row*19+int(quoin)+820) & 65535]
    bed = 3.8*noise(5*u,63*h+cloud) + 2.8*noise(12*u,29*h)
    texture = 6.*cloud + 4.5*n + bed + grain(u,h)
    base = tint((214.,204.,181.),(177.,172.,157.),.23+.16*cloud)
    base = value(base,stone*12. + (5. if quoin else -3.))
    # Long dark rain trails start directly below the drip edge.
    vertical = noise(38*u+6.*k,1.32*h)
    runnel = max(0., .55*vertical+.45*noise(81*u,2.8*h+4.)+.16)
    trickle = bell((u-.514+.024*n)/.057) + .62*bell((u-.789+.009*n)/.026)
    flow = ease(-1.76+.24*vertical,-.35,h)
    stain = (7.*runnel + 3.*trickle + 8.*noise(7*u+7*k,1.7*h))*inside
    stain += 27.*flow*inside*(runnel+.70*trickle)
    stain += 11.*ease(.77,.94,u)*(.62+noise(42*u,3.2*h))
    stain += 5.+26.*ease(-.42,-4.51,h)
    if h <= -.35:
        stain += 43.*ease(-.485,-.35,h) + 9.*ease(-.85,-.35,h)
    elif h >= 0.:
        stain += 33.*ease(.135,.24,h) + 8.*ease(.075,0.,h)
    else:
        stain += 13.*ease(-.16,-.25,h)
    stain += inside*damage(k,u,h,n,fine)
    # A broad patch of smoke dragged over the parapet from the broken tip.
    stain += ease(.535,.94,u)*ease(-1.05,.22,h)*(24.+9.*n+6.*fine)
    joint_tone = min(erosion(du,fine,gouge),erosion(dh,n,gouge))
    joint_tone -= 11.*ease(.016,.0,.94-u+.003*fine)
    if quoin:
        joint_tone -= 5.*ease(.044,.019,min(abs(dh),abs(du)))
    base = value(base, texture - stain)
    if k == 0:
        base = tint(base,anchor_shadow(u,h,base,n),inside)
    if h < -4.10:
        # Several drying lines above the permanent wet toe.
        tide = h + .045*cloud + .028*n + .013*fine
        flood = ease(-4.27,-5.28,tide)
        base = tint(base,(100.+texture*.6,107.+texture*.65,89.+texture*.55),.74*flood)
        bands = (15.*bell((tide+4.47)/.045)+10.*bell((tide+4.79)/.024)
                 +14.*bell((tide+5.082)/.047))
        base = value(base,-bands-7.*flood)
        wet = ease(-5.21,-5.25,h)
        base = tint(base,value((79.,85.,72.),texture*.67-3.*runnel*inside),wet)
        joint_tone *= 1.-.43*flood
        moss = (ease(-4.28,-4.97,h)*ease(.018,.004,min(abs(du),abs(dh))+.004*fine)
                *ease(-.44,.29,n+.4*cloud))
        return tint(value(base,joint_tone),value((94.,107.,69.),fine*8.),.84*moss)
    return value(base,joint_tone)


def end_stone(u,h,k):
    # Flat sectional faces normally abut the matching straight kit piece.
    if SLAB <= h <= 0. and u < .68:
        return value((100.,96.,88.),grain(u,h)-8.*noise(13*u,11*h))
    if h > .24:
        return value((186.,175.,153.),grain(u,h))
    if -.35 < h < -.25 and u > .94:
        return value((150.,143.,127.),grain(u,h))
    dh = h - .35*floor(h/.35+.5) if h < .20 else .4
    shift = .25 if floor(-h/.35) & 1 else 0.
    du = u - shift - .5*floor((u-shift)*2.+.5)
    cloud = noise(7.*u,4*h)
    fine = noise(39.*u,48.*h)
    tone = grain(u,h)+7.*cloud-37.*ease(0.,-4.9,h)
    tone += min(erosion(du,cloud,fine),erosion(dh,cloud,fine))*.77
    return value(tint((185.,175.,153.),(78.,84.,71.),ease(-4.34,-5.25,h)),
                 tone+36.*ease(-4.7,-5.25,h))


def crown(x,z):
    # A full-width diagonal bed on the mitre and transverse half-tile beds.
    u, q = min(x,z), max(x,z)
    bank = ease(.01,.095,u)
    n = bank*noise(18*x, 18*z)
    f = bank*noise(64*x, 72*z)
    t = noise(6*x,5*z)
    seam = min(abs(u-.50),u,(q-u)*.707)
    shade = erosion(seam,f,n) - 20.*ease(.043,.004,min(.988-q,q-.69)+.005*n)
    shade -= 4. if u < .5 else 0.
    # Fire-blackening on top, spilling down both sides of the broken corner.
    soot = ease(.54,.97,u+.035*t+.023*n)
    shade -= soot*(45.+13.*t+8.*n) + 16.*bank*bell((x-.59+.026*t)/.11)*ease(.73,.99,z)
    shade -= bank*(30.*bell(hypot(x-.368,z-.927)/.041)+24.*bell(hypot(x-.343,z-.884)/.018))
    tex = 6.*t+4.*n+grain(x,z)
    common = 1.5*noise(7*q,31*q)
    return value((214.,203.,178.),shade + common*(1.-bank)+bank*tex)


def coping(u,v,k):
    n, f = noise(24*u,36*v), noise(78*u,88*v)
    joint = min(u,abs(u-.50))
    tone = erosion(joint,n,f) + grain(u,v) + 5.*n
    tone -= 32.*ease(.077,.04,v) + 22.*ease(.027,.0,v)
    tone -= ease(.55,.94,u+.04*n)*(37.+10.*n)
    tone -= 15.*ease(.036,.0,abs(v-.103))
    # Split, porous section visible on the tilted spall planes.
    scar = ease(.83,1.,u+.028*n)*ease(.066,.114,v)
    tone -= scar*(29.+18.*f+12.*noise(48*u,31*v))
    return value((203.,192.,168.),tone)


def moulding(u,v,k):
    n = noise(23*u,19*v)
    r = v/MC[-1]
    tone = grain(u, v)+6.*n + erosion(min(u,abs(u-.5)),n,noise(57*u,46*v))
    tone -= 24.*ease(.62,.98,u+.06*n)
    tone -= 40.*ease(.37,0.,r)+20.*bell((r-.57)/.052)+14.*ease(.82,1.,r)
    return value((194.,183.,160.),tone)


def inner(u,v,k):
    n = noise(29*u,21*v)
    tone = grain(u,v) + 6.*n + erosion(min(u,abs(u-.5)),n,noise(67*u,55*v))
    tone -= 28.*ease(.073,0.,v)+21.*bell((v-.24)/.012)+22.*ease(.47,.68,u)
    return value((190.,181.,160.),tone)


def paving(x,z):
    # Small, honed grey flags with dirt trapped at the parapet bases.
    r = floor(z*4.)
    shift = (r & 1)*.16666667
    c = floor((x-shift)*3.)
    du, dv = (x-shift)-round((x-shift)*3.)/3., z-round(z*4.)/4.
    n,f = noise(21*x,18*z), noise(55*x,69*z)
    d = min(abs(du),abs(dv))
    fade = ease(.01,.097,min(x,z))
    tone = fade*(7.*FIELD[190+11*r+c]+grain(x,z)+5.*n)
    tone += erosion(d,n*fade,f*fade)*.81
    tone -= 28.*ease(.077,.004,min(.68-x,.68-z))
    return value((122.,117.,109.),tone)


def metal(s,t,part):
    grainy = noise(72*s,94*t)
    scale = noise(34*s,31*t)
    red = ease(.10,.82,scale+.28*grainy)
    if part == 'Loop':
        red = .14*red + (.28+.72*red)*ease(.114,.035,min(s,tau*RADIUS-s))
        relief = 5.*cos(t*tau/(tau*GAUGE)) - 6.*bell((s-.006)/.042)
    elif part == 'Plate':
        red *= ease(.064,.098,max(abs(s-.10),abs(t-.10)))+.11
        relief = -7.-12.*bell((s-.1)/.037)
    elif part == 'Stud':
        red *= .64
        relief = 11.
    else:
        red *= .55
        relief = 1.
    return value(tint((43.,48.,45.),(118.,72.,43.),clamp(red)),relief+6.*scale+5.*grainy)


def bake():
    # Chart-space supersampling of the fine top surfaces. Border samples are
    # extended into gutters to avoid mortar or metal bleeding into other UVs.
    linear = array('f', [((x/255.+.055)/1.055)**2.4 if x>10 else x/(255.*12.92)
                         for x in range(256)])
    data = array('f', (linear[141],linear[135],linear[120],1.))*N**2

    def paint(origin, w, h, fn, *extra, pad=7, aa=False):
        ox, oy = origin
        for j in range(max(-pad,-oy),min(math.ceil(h*DENSITY)+pad,N-oy)):
            v = min(h,max(0.,(j+.5)/DENSITY))
            pos = ((j+oy)*N+max(0,ox-pad))*4
            for i in range(max(-pad,-ox),min(math.ceil(w*DENSITY)+pad,N-ox)):
                u = min(w,max(0.,(i+.5)/DENSITY))
                if aa:
                    dx = .25/DENSITY
                    rgb = tuple(sum(ch)*.25 for ch in zip(
                        fn(u-dx,v-dx,*extra),fn(u+dx,v-dx,*extra),
                        fn(u-dx,v+dx,*extra),fn(u+dx,v+dx,*extra)))
                else:
                    rgb = fn(u,v,*extra)
                for c in rgb:
                    data[pos] = linear[min(255,max(0,round(c)))]
                    pos += 1
                pos += 1

    for k in range(2):
        print('Baking water face and course returns',k,flush=True)
        paint(FACE[k],.94,5.84,lambda u,v: ashlar(u,v+BED,k))
        paint(END[k],1.,5.90,lambda u,v: end_stone(u,v+BED,k))
        paint(BACK[k],.69,BC[-1],inner,k)
        paint(CORD[k],1.,MC[-1],moulding,k,aa=True)
        paint(LIP[k],1.,.193,coping,k,aa=True)
    paint(SOLE,.94,.94,lambda u,v: value((79.,85.,72.),grain(u,v)))
    paint(CROWN,1.,1.,crown,aa=True)
    paint(FLAGS,.76,.68,paving,aa=True)
    paint(LOOP,.88,.13,metal,'Loop')
    paint(CLASP,.58,.13,metal,'Clasp')
    paint(PLATE,.54,.20,metal,'Plate')
    paint(RIM,.024,.704,metal,'Rim')
    for origin in STUD:
        paint(origin,.19,.10,metal,'Stud')

    im = bpy.data.images.new('Paris limestone',width=N,height=N,alpha=False)
    im.colorspace_settings.name = 'sRGB'
    im.pixels.foreach_set(data)
    im.update()
    # Use Blender's encoder. Only the JPEG embedded in the GLB is retained.
    import tempfile
    with tempfile.TemporaryDirectory(dir=HERE) as work:
        path = str(Path(work)/'QuayCorner.jpg')
        scene = bpy.context.scene
        scene.view_settings.view_transform = 'Standard'
        scene.render.dither_intensity = 0.
        settings = scene.render.image_settings
        settings.file_format = 'JPEG'
        settings.color_mode = 'RGB'
        settings.quality = 88
        im.save_render(path,scene=scene)
        bpy.data.images.remove(im)
        im = bpy.data.images.load(path)
        im.pack()
        im.filepath_raw = '//QuayCorner.jpg'
    return im


def material(name, roughness, metallic=0., image=None, colour=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    graph = mat.node_tree
    shader = next(n for n in graph.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['Metallic'].default_value = metallic
    if image is not None:
        mat.use_backface_culling = True
        tex = graph.nodes.new('ShaderNodeTexImage')
        tex.image = image
        tex.location = (-570,310)
        graph.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    else:
        shader.inputs['Base Color'].default_value = [((v/255.+.055)/1.055)**2.4 for v in colour]+[1.]
    return mat


def export():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tile = bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(tile)
    image = bake()
    material('Stone',.94,image=image)
    material('Paving',.97,image=image)
    material('Iron',.83,.48,image=image)
    stone = make_stone(tile)
    iron = make_iron(tile)
    assert len(stone.data.polygons)+len(iron.data.polygons) <= 700
    bpy.context.view_layer.update()
    print('Writing',GLB,flush=True)
    result = bpy.ops.export_scene.gltf(
        filepath=str(GLB),check_existing=False,export_format='GLB',
        export_keep_originals=False,export_image_format='JPEG',
        export_image_quality=88,export_jpeg_quality=88,
        export_yup=True,export_apply=True,export_materials='EXPORT',
        export_texcoords=True,export_normals=True,export_animations=False,
        export_skins=False,export_morph=False,export_lights=False,export_cameras=False,
        export_extras=False)
    assert 'FINISHED' in result


# ---- Presentation, built only after re-import -----------------------------

def preview():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .025
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 1
    scene.cycles.seed = 18
    scene.view_settings.view_transform = 'Standard'
    scene.render.resolution_x = 816
    scene.render.resolution_y = 1592
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.filepath = str(PREVIEW)
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new('Overcast')
    scene.world.use_nodes = True
    sky = next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND')
    sky.inputs['Color'].default_value = (.83,.91,1.,1.)
    sky.inputs['Strength'].default_value = .88

    def flat(name, points, height, rgb):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x,-z,height) for x,z in points],[],
                         [list(reversed(range(len(points))))])
        mesh.update()
        mesh.materials.append(material(name,.98,colour=rgb))
        scene.collection.objects.link(bpy.data.objects.new(name,mesh))

    flat('Seine',[(-32,-32),(32,-32),(32,32),(-32,32)],WATER,(86,100,94))
    flat('Street',[(-32,-32),(.18,-32),(.18,-.5),(-.5,-.5),(-.5,.18),(-32,.18)],
         0.,(74,76,79))

    def softbox(name, loc, focus, width, power, rgb):
        light = bpy.data.lights.new(name,'AREA')
        light.shape = 'DISK'
        light.size = width
        light.energy = power
        light.color = rgb
        obj = bpy.data.objects.new(name,light)
        scene.collection.objects.link(obj)
        obj.location = loc
        obj.rotation_euler = (Vector(focus)-obj.location).to_track_quat('-Z','Y').to_euler()

    softbox('Cloud light',(-2.4,-4.6,3.5),(0.,0.,-2.1),5.5,390.,(1.,.976,.954))
    softbox('River bounce',(4.,1.,1.8),(0.,0.,-2.7),4.0,80.,(.86,.935,1.))
    cam = bpy.data.cameras.new('Quay view')
    cam.type = 'ORTHO'
    cam.ortho_scale = 5.15
    view = bpy.data.objects.new('Quay view',cam)
    scene.collection.objects.link(view)
    scene.camera = view
    elevation, azimuth = math.radians(50.), math.radians(34.)
    direction = Vector((sin(azimuth)*cos(elevation),-cos(azimuth)*cos(elevation),sin(elevation)))
    view.location = Vector((0.,0.,-2.58))+direction*13.
    view.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
    bpy.ops.render.render(write_still=True)


def glb_parts():
    data = GLB.read_bytes()
    magic, version, size, n, tag = struct.unpack_from('<4sIII4s',data)
    assert (magic, version, size, tag) == (b'glTF',2,len(data),b'JSON')
    js = json.loads(data[20:20+n])
    m,tag = struct.unpack_from('<I4s',data,20+n)
    assert tag == b'BIN\0' and 28+n+m == size
    return js,data[28+n:]


def share_sampler():
    # Some exporter builds allocate a separate texture index per slot even
    # when both sampler and image are identical. Collapse identical records
    # in the JSON chunk without modifying any of the binary views.
    doc, chunk = glb_parts()
    textures = doc['textures']
    if len(textures) == 1:
        return
    assert all(t == textures[0] for t in textures)
    doc['textures'] = textures[:1]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index'] = 0
    encoded = json.dumps(doc,separators=(',',':'),ensure_ascii=True).encode()
    encoded += b' '*(-len(encoded)%4)
    header = struct.pack('<4sIII4s',b'glTF',2,28+len(encoded)+len(chunk),len(encoded),b'JSON')
    GLB.write_bytes(header + encoded + struct.pack('<I4s',len(chunk),b'BIN\0') + chunk)


def inspect_file():
    doc, chunk = glb_parts()
    assert GLB.stat().st_size < 1_500_000
    assert not any(doc.get(k) for k in ('cameras','animations','skins','lights'))
    assert 'KHR_lights_punctual' not in doc.get('extensions',{})
    assert len(doc['buffers']) == 1 and 'uri' not in doc['buffers'][0]
    assert len(doc['images']) == len(doc['textures']) == 1
    assert doc['textures'][0]['source'] == 0
    for im in doc['images']:
        assert 'bufferView' in im and 'uri' not in im and im['mimeType']=='image/jpeg'
        view = doc['bufferViews'][im['bufferView']]
        off = view.get('byteOffset',0)
        blob = chunk[off:off+view['byteLength']]
        assert blob[:2] == b'\xff\xd8' and blob[-2:] == b'\xff\xd9'
        print('Embedded JPEG, bufferView',im['bufferView'],'no uri, bytes',len(blob))
    assert {m['name'] for m in doc['materials']} == {'Stone','Paving','Iron'}
    for mat in doc['materials']:
        pbr = mat['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index'] == 0
        assert pbr.get('baseColorFactor',[1.]*4) == [1.]*4
        assert pbr['roughnessFactor'] > .8
        assert 'metallicRoughnessTexture' not in pbr
        assert not any(key.endswith('Texture') for key in mat)
    assert len(doc['nodes'])==3 and len(doc['meshes'])==2
    assert all(not any(t in n for t in ('matrix','translation','rotation','scale')) for n in doc['nodes'])
    counts = {}
    for mesh in doc['meshes']:
        num = 0
        for prim in mesh['primitives']:
            assert prim.get('mode',4) == 4 and 'TEXCOORD_0' in prim['attributes']
            assert 'TEXCOORD_1' not in prim['attributes']
            n = doc['accessors'][prim['indices']]['count']
            assert n % 3 == 0
            num += n//3
        counts[mesh['name']] = num
    assert sum(counts.values()) <= 700
    return counts,doc['images'][0]['bufferView']


def write_notes(counts,view,low,high,rendered):
    status = ('The preview was rendered from the re-imported GLB with a 50° orthographic camera. '
              'The green-grey water at −5.25, asphalt at 0, camera and overcast lighting exist only in the preview.'
              if rendered else 'The preview render is pending.')
    NOTES.write_text(f"""# Paris quay corner

One-tile outside bend in the Seine river kit. Water faces glTF +Z and +X. The −X and −Z ends are flat joining sections. The root sits at the centre of the tile at street height.

## Verified export

A fresh Blender {bpy.app.version_string} process imported `quay-corner.glb`. The re-imported triangle counts match the indexed primitives in the binary.

| Object | Parent | Materials | Triangles |
| --- | --- | --- | ---: |
| `{ROOT}` | None | None | 0 |
| `{MASONRY}` | `{ROOT}` | Stone, Paving | {counts[MASONRY]} |
| `{FITTINGS}` | `{ROOT}` | Iron | {counts[FITTINGS]} |
| **Total** | | | **{sum(counts.values())}** |

- File size is **{GLB.stat().st_size:,} bytes**.
- glTF X spans {low[0]:+.2f} to {high[0]:+.2f}, Y spans {low[1]:+.2f} to {high[1]:+.2f} and Z spans {low[2]:+.2f} to {high[2]:+.2f}. The footprint is {high[0]-low[0]:.2f} × {high[2]-low[2]:.2f} tiles and the height is {high[1]-low[1]:.2f} tiles.
- All three materials share one UV atlas and one 1024 × 1024 base-colour JPEG, baked at a nominal 168 pixels per tile and encoded at quality 88. The image is embedded in `bufferView` {view} with no `uri`. The bake succeeded.
- {status}

## Construction and limits

The wall, parapet and paving share a solid exterior. The paving slab is 0.09 thick and runs to X +0.26 under the east parapet. Its exposed surface ends at X +0.18, where the parapet starts. The chipped coping, rounded cordon and mooring ring are modelled. The courses, long alternating quoins, scars, soot, moss and tide marks are baked in colour.

The section and course offsets follow the supplied dimensions. No neighbouring straight-wall asset was supplied for a direct side-by-side seam check.

## Rebuild

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_quay_corner.py` in this folder. The script launches a second factory-startup process to verify the GLB and make the preview. To repeat just the import, checks and render, append `-- --verify`.
""",encoding='utf-8')


def verify():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    counts, view = inspect_file()
    print('Fresh Blender import',bpy.app.version_string,flush=True)
    result = bpy.ops.import_scene.gltf(filepath=str(GLB))
    assert 'FINISHED' in result
    bpy.context.view_layer.update()
    objects = bpy.context.scene.objects
    assert {o.name for o in objects} == {ROOT,MASONRY,FITTINGS}
    root = objects[ROOT]
    assert root.type == 'EMPTY' and root.parent is None
    assert root.matrix_world.is_identity
    expected = {MASONRY:{'Stone','Paving'},FITTINGS:{'Iron'}}
    vertices, images = [], set()
    print('Object',root.name,'parent',root.parent,'pivot',tuple(root.location))
    for name in (MASONRY,FITTINGS):
        obj = objects[name]
        assert obj.type == 'MESH' and obj.parent == root
        mesh = obj.data
        assert len(mesh.uv_layers) == 1 and obj.matrix_world.is_identity
        mesh.calc_loop_triangles()
        nt = len(mesh.loop_triangles)
        assert counts[name] == nt
        names = [m.name for m in mesh.materials]
        assert set(names)==expected[name]
        print('Object',name,'parent',obj.parent.name,'triangles',nt,'materials',names)
        for mat in mesh.materials:
            images.update(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE')
        for p in mesh.vertices:
            x,y,z = obj.matrix_world @ p.co
            vertices.append((x,z,-y))
    assert len(images) == 1 and tuple(next(iter(images)).size) == (N,N)
    lo = tuple(map(min,zip(*vertices)))
    hi = tuple(map(max,zip(*vertices)))
    print('glTF bounds X/Y/Z',lo,hi)
    print('Total',sum(counts.values()),'triangles,',GLB.stat().st_size,'bytes')
    print('One shared 1024 x 1024 base colour JPEG',flush=True)
    assert math.dist(lo,(-.50,BED,-.50)) < .0001 and math.dist(hi,(.50,.30,.50)) < .0001
    write_notes(counts,view,lo,hi,False)
    preview()
    assert PREVIEW.exists() and PREVIEW.stat().st_size > 0
    write_notes(counts,view,lo,hi,True)


if __name__ == '__main__':
    if '--' in sys.argv and '--verify' in sys.argv[sys.argv.index('--')+1:]:
        verify()
    else:
        export()
        share_sampler()
        inspect_file()
        print('Starting independent import and render',flush=True)
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--verify'],
                       cwd=str(HERE),check=True)
