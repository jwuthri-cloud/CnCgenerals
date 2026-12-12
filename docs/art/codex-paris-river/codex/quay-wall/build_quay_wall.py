"""One tile of Paris river wall. Run with Blender 5.3.1 in background mode.

    blender -b --factory-startup --python build_quay_wall.py
    blender -b --factory-startup --python build_quay_wall.py -- --check

The second command is an independent inspection of the existing GLB. Distances
are in tiles. In the construction frame the river lies in the -Y direction.
"""
import bpy
from mathutils import Vector
from math import sin, cos, pi, floor, exp, hypot, radians, dist
import json
from pathlib import Path
import random
import struct
import sys
import zlib

HERE = Path(__file__).resolve().parent
FILE = HERE / 'quay-wall.glb'
NOTES = HERE / 'NOTES.md'
PNG = HERE / 'preview.png'
ROOT = 'Paris_QuayWall'
STONE, IRON = (ROOT + '_' + kind for kind in ('Stone', 'Iron'))
N, PX = 1024, 240                  # atlas side and texels per tile
RING_Z = -4.600
RADIUS = .071
TUBE = .0105
EYE_Z = RING_Z + RADIUS
BOSS_Y = -.473
CIRCLE = 2*pi

# Atlas coordinates are measured from the upper left, at texel boundaries.
# Four 256-wide lanes carry eight courses each with 8px horizontal bleed.
# 240px = 15 JPEG macroblocks, so repeating the bond also repeats the codec
# alignment. Cut faces and the buried back share the two quiet stone panels.
def uv(s, t):
    return (s/N, 1-t/N)


def sat(x):
    return min(1., max(0., x))


def ramp(a, b, x):
    t = sat((x-a)/(b-a))
    return t*t*(3-2*t)


def bell(x):
    return exp(-x*x) if -3.5 < x < 3.5 else 0.


def mod_dist(x, period):
    return abs(x - period*floor(x/period + .5))


def mix(c, d, a):
    return (c[0]+(d[0]-c[0])*a, c[1]+(d[1]-c[1])*a, c[2]+(d[2]-c[2])*a)


def tone(c, v):
    return (c[0]+v, c[1]+v, c[2]+v*.94)


# Seeded periodic value fields. Individual frequencies have integer horizontal
# periods in tile space. The noise is evaluated in surface coordinates, even
# in atlas gutters and across the break at course 8.
class Field:
    def __init__(self, nx, ny, seed):
        r = random.Random(seed)
        self.nx, self.ny = nx, ny
        self.rows = []
        for _ in range(256):
            a = [r.uniform(-1, 1) for _ in range(nx)]
            self.rows.append(a+[a[0]])

    def __call__(self, u, v):
        x, y = u*self.nx, v*self.ny
        i, j = floor(x), floor(y)
        x -= i
        y -= j
        i %= self.nx
        x, y = x*x*(3-2*x), y*y*(3-2*y)
        a, b = self.rows[j & 255], self.rows[(j+1) & 255]
        return ((1-y)*(a[i]+x*(a[i+1]-a[i])) + y*(b[i]+x*(b[i+1]-b[i])))


cloud = Field(4, 4.3, 1)
bloom = Field(11, 13, 17)
mineral = Field(20, 55, 25)
fleck = Field(72, 80, 42)
sand = Field(227, 229, 137)
rain = Field(24, 1.9, 106)
trickle = Field(97, 4.2, 90)
block = Field(2, 1, 2)

# x, start of upper front chamfer in Z, end in Y, irregularity of
# the intermediate ridge. Only the two impacts change the cross section.
CHIPS = [
    (-.50, .289, -.489, 0), (-.289, .289, -.489, 0),
    (-.267, .279, -.462, -.003), (-.246, .278, -.465, .002),
    (-.223, .257, -.420, -.006), (-.186, .263, -.436, .005),
    (-.163, .274, -.452, -.005), (-.130, .283, -.483, .001),
    (-.116, .289, -.489, 0), (.193, .289, -.489, 0),
    (.212, .278, -.478, -.002), (.234, .269, -.457, .002),
    (.253, .285, -.481, -.003), (.264, .289, -.489, 0),
    (.50, .289, -.489, 0)
]


def stamped_edge(x):
    for a, b in zip(CHIPS, CHIPS[1:]):
        if a[0] <= x <= b[0]:
            k = (x-a[0])/(b[0]-a[0])
            return a[1]+k*(b[1]-a[1]), a[2]+k*(b[2]-a[2])
    return .289, -.489


def limestone(u, d, offset, f, g):
    c = cloud(u, d+offset)
    a = bloom(u, d+offset)
    b = mineral(u, d+offset)
    # A few darker inclusions. No additive pale noise or baked highlights.
    p = max(0., -f-.37)**2*58 + max(0., g-.48)**2*47
    return (c*8 + a*7 + b*5.5 + f*6.5 + g*6 - p, c, a, b)


def joint(rgb, gap, f, g, strength=1., size=.0053):
    # A thin recessed centre with a broader bruised arris. Occasionally
    # the edge flakes into the stone, leaving a much less regular outline.
    h = gap - (f*.0011 + g*.0008 + max(0., f+.38*g-.46)*.016)
    mortar = 1-ramp(size-.003, size+.0028, h)
    edge = 1-ramp(size, .030, h)
    return tone(rgb, -strength*(mortar*48 + edge*(15+f*6)))


def chimney(u, d, n, flutes):
    # Localised carbon wash under the large spall. The irregular curtain
    # narrows and breaks into runnels below the string course.
    x = u-.5
    w = .084 + .021*n + .014*sin(d*9)
    q = (x+.208+.011*n+.013*sin(d*4.5))
    cutoff = 1-ramp(.308, .345, abs(x))
    density = (bell(q/w)*(.76+.23*n+.22*flutes) +
               .33*bell((q+.031)/.015) + .19*bell((q-.062)/.011))
    return cutoff*density


def ashlar(u, d, cut):
    k = 12.73 if cut else 0.
    f = fleck(u, d+k)
    g = sand(u, d+k)
    grain, c, a, b = limestone(u, d, k, f, g)
    r = rain(u, d+k)
    q = trickle(u, d+k)
    streak = max(0., .26+.68*r+.37*q+.16*a)
    h = d + .0021*b + .0017*f + .0008*g
    row = floor(h/.35)
    w = u + (row % 2)*.25 + .002*a + .002*f + .0011*g
    j = floor(w*2) % 2
    stone = block(.5*j, row+(31 if cut else 0))
    dh, dw = mod_dist(h, .35), mod_dist(w, .50)
    seam = min(dh, dw)
    # Individual blocks vary in warmth and in the amount of deposited soot.
    age = .19 + .55*ramp(.30, 4.74, d) - stone*.128
    age += .091*c + .044*a + .072*streak + .046*b
    rgb = mix((214, 203, 176), (142, 135, 120), sat(age))
    grit = grain*.81 + stone*4.8 + (h % .35 - .175)*18
    grit -= 7*streak + 10*bell(dw/.039)*max(0., a+.24)
    # Soot collects in the weathered corners and the ragged bed joints.
    grit -= bell(dh/.036)*bell(dw/.054)*max(0., 22+19*a+20*f)
    grit -= max(0., .91*c+.53*a+.37*f+.4*b-.63)*20
    # Vertical streaks originating at the head joints one course above.
    grit -= (13+6*r)*bell((.25-dw)/.018)*bell((h % .35)/.11)
    if not cut:
        drop = max(0., d-.35)
        if d > .299:
            grit -= (42*bell(drop/.058) + (9+29*streak)*bell(drop/.44) +
                     21*max(0., q)*bell(drop/.22))
        else:
            grit -= 8 + 21*bell((d-.25)/.031)
        grit -= 67*chimney(u, d, a, q)*bell(drop/.92)
    else:
        grit -= 15*bell(d/.10)
    rgb = tone(rgb, grit)

    # Flood deposits and capillary darkening, followed by a narrower and
    # cooler saturated course. Heights here are depths below pavement.
    level = d + .037*cloud(u, k+2) + .021*a + .011*b + .008*f
    high = ramp(4.255, 4.395, level)
    tide = ramp(5.224, 5.27, d+.009*a+.004*f)
    if d > 3.45:
        rgb = mix(rgb, (122, 121, 104), .56*ramp(3.45, 4.28, level))
        damp = .38*high + .53*ramp(4.32, 5.29, level)
        rgb = mix(rgb, (90, 97, 83), damp)
        rgb = tone(rgb, (grain*.89+8*r+4*b)*damp -
                   (12+10*streak)*bell((level-4.339)/.037) -
                   9*bell((level-5.17)/.05) - 11*streak*high)
        rgb = mix(rgb, tone((79,85,72), grain*.68 + 4*stone - 6*streak), tide)
    strength = 1-.35*high-.13*tide
    rgb = joint(rgb, seam, f, g, strength)
    if d > 4.2 and seam < .011:
        moss = ramp(4.26, 4.70, d)*ramp(-.39, .49, a+.5*f+.47*r)
        moss *= (1-ramp(.003, .010, seam))
        rgb = mix(rgb, tone((94,107,69), f*11+g*7), moss*.92)
    if not cut and 4.29 < d < 5.18 and abs(u-.5) < .24:
        # Smudged plate contact, oxide leaching out at the two bottom bolts.
        x = u-.5
        contact = bell(max(0., abs(x)-.055)/.018)*bell(max(0.,abs(d+EYE_Z)-.072)/.020)
        rgb = tone(rgb, -contact*31-9*bell((hypot(x,d+RING_Z-.009)-RADIUS)/.019))
        rust = bell((abs(x+.005*a)-.037)/(.018+.004*b))*bell((d-4.62)/.20)
        rust *= ramp(4.52,4.60,d)*(.50+.25*r+.14*g+.13*c)
        rgb = mix(rgb, (108,60,34), rust)
    return rgb


def flags(u, v, edge=False):
    f = fleck(u, 34+v)
    g = sand(u, 34+v)
    grain, c, a, b = limestone(u, v, 34, f, g)
    y = v + .0017*f + .0009*b
    j = 0 if y < .327 else 1
    x = u + j*.25 + .0017*f + .001*g
    s = block(.5*floor(x*2), 49+j)
    dh = min(abs(y), abs(y-.327), abs(y-.68))
    if edge:
        dh = min(abs(y), abs(y-.07))
    value = grain + 12*s - 4*a - 4*abs(b)
    value -= 28*bell(v/.036) + 6*bell(v/.14)
    if edge:
        value -= 9
    rgb = tone((116,112,104), value)
    return joint(rgb, min(mod_dist(x,.5), dh), f, g, .97, .0058)


# Sections in (distance back from the front, height) with Blender's actual Y.
CORD = [(-.44,-.350),(-.469,-.350),(-.487,-.343),(-.497,-.329),
        (-.50,-.314),(-.50,-.293),(-.495,-.274),(-.482,-.258),
        (-.467,-.250),(-.44,-.250)]
CAP = [(-.44,.240),(-.490,.240),(-.50,.250),(-.50,.289),
       (-.489,.300),(-.188,.300),(-.18,.292),(-.18,.240)]


def arc(profile):
    lengths = [0]
    for a, b in zip(profile, profile[1:]):
        lengths.append(lengths[-1]+dist(a,b))
    return lengths


CO = arc(CORD)
CA = arc(CAP)


def dressed(u, v, style):
    off = {'cap':20, 'rail':23, 'land':26, 'cord':29, 'end':31, 'cord_end':32}[style]
    f, g = fleck(u, v+off), sand(u, v+off)
    grain, c, a, b = limestone(u, v, off, f, g)
    q = trickle(u, v+off)
    x = u-.5
    seam = mod_dist(u+.0018*f, 1.)
    smoke = chimney(u, v, a, q)
    shade = 0.
    if style == 'cap':
        # Metric developed distance around the cap. Material fractured at
        # the lip is darker and more granular, with a short branching fissure.
        front, top = stamped_edge(x)
        t0, t1 = CA[2]+front-.25, CA[4]+top+.489
        fall = CA[4]-v
        shade -= 9*bell((v-CA[4])/.014) + 10*bell((v-CA[5])/.010)
        shade -= 36*(1-ramp(CA[1],CA[2]+.014,v))
        shade -= 9*bell((v-.050)/.015)
        shade -= 38*smoke*bell((fall-.013)/.108)
        if top > -.4889:
            rag = ramp(t0-.010, t0+.004, v)*(1-ramp(t1-.004,t1+.014,v))
            shade -= (31+f*16+g*18+10*a)*rag
            shade -= 19*bell((v-t1)/.005)
        if .045 < -fall < .174 and -.335 < x < -.144:
            track = -.223 + .32*(fall+.074) + .009*b + .004*f
            shade -= 56*(1-ramp(.0009, .004, abs(x-track)))*bell((fall+.082)/.052)
        rgb = tone((202,191,165), grain+shade)
    elif style == 'cord':
        shade -= 29*(1-ramp(.03,.094,v))+14*bell((v-.034)/.014)
        shade -= 45*smoke + 15*bell((v-CO[-1])/.026)
        rgb = tone((194,182,157), shade+grain)
    elif style in ('end','cord_end'):
        seam = abs(v-.06) if style == 'end' else 1
        shade -= 9*bell(v/.015) + 11*bell((v-.30)/.017)
        if style == 'end' and v > .06:
            shade -= 12 + 21*bell((v-.060)/.040)
        rgb = tone((201,190,166), shade+grain)
    else:
        seam = min(mod_dist(u+.25+.002*f,.5), abs(v-.24), abs(v))
        shade -= (28 if style=='rail' else 12)*bell(v/.040)
        shade -= 15*bell((v-.24)/.036) + 9*max(0., rain(u,v+off)+q*.5)
        shade += block(.5*floor((u+.25)*2),off)*9
        if style == 'rail':
            shade -= 53*smoke
        rgb = tone((193,182,158), grain+shade)
    return joint(rgb, seam, f, g, .86)


def metal(u, v, region):
    # Small charcoal-green wrought iron islands. Brown oxide is concentrated
    # at the foot of the strap, the rivets and the top of the hanging ring.
    s = sand(u,v)
    n = fleck(u,v)
    r = bloom(u,v)
    a = .05
    edge = 0.
    if region == 'plate':
        d = min(.062-abs(u), .078-abs(v), (.118-abs(u)-abs(v))*.707)
        edge = 18*bell((d-.003)/.005)
        pin = hypot(abs(u)-.036,abs(v)-.052)
        a = .56*bell((pin-.011)/.007)
        # The four flush iron heads are only five texels across.
        edge -= 22*bell((pin-.010)/.0035)
        edge += 25*bell(pin/.007)
        a += .53*bell(u/.022)*bell((abs(v)-.020)/.012)
    elif region == 'ring':
        a = .63*bell(mod_dist(u,CIRCLE*RADIUS)/.037)
        edge = 10*bell((v-.018)/.011)
    elif region == 'lug':
        a = .52*bell((abs(v)-.021)/.010)
    col = tone((43, 48, 45), n*7+s*6+r*4+edge)
    return mix(col, (119,67,39), sat((a+.08)*(1+n*.75+s*.46)))


def pigment(i, j):
    lane = int(i)//256
    u = (i-8-256*lane)/PX
    if j < 704:
        d = (j-16)/PX + (2.8 if lane%2 else 0)
        return ashlar(u, d, lane>=2)
    if lane == 0:
        if j < 888:
            return flags(u, (j-714)/PX)
        if j < 928:
            return flags(u, (j-900)/PX, True)
        if i < 96:
            return dressed((i-9)/PX,(j-940)/PX,'end')
        if i < 144:
            return dressed((i-112)/PX,(j-951)/PX,'cord_end')
        return metal((i-185)/PX, (j-975)/PX, 'lug')
    if lane == 1:
        if j < 952:
            return tone((74,79,68), fleck(u,j/PX)*6+cloud(u,j/PX)*6)
        return dressed(u, (j-965)/PX, 'cord')
    if lane == 2:
        if j < 848:
            return dressed(u,(j-716)/PX,'cap')
        if j < 936:
            return dressed(u,(j-863)/PX,'rail')
        return dressed(u,(j-951)/PX,'land')
    if j < 784:
        return metal((i-792)/PX, (j-736)/PX, 'ring')
    return metal((i-816)/PX,(j-838)/PX, 'plate')


def bake():
    """Rasterise the UV charts in sRGB and pack a single high-quality JPEG."""
    raw = bytearray()
    for j in range(N):
        if j % 256 == 0:
            print('Baking atlas scanline', j, flush=True)
        raw.append(0)
        for i in range(N):
            rgb = pigment(i+.5, j+.5)
            for c in rgb:
                raw.append(max(0,min(255,int(c+.5))))
    def chunk(key, body):
        return struct.pack('>I',len(body))+key+body+struct.pack('>I',zlib.crc32(key+body))
    scratch = HERE/'.quay-atlas.png'
    jpeg = HERE/'.quay-atlas.jpg'
    try:
        scratch.write_bytes(b'\x89PNG\r\n\x1a\n' +
            chunk(b'IHDR',struct.pack('>2I5B',N,N,8,2,0,0,0))+
            chunk(b'IDAT',zlib.compress(raw, 3))+chunk(b'IEND',b''))
        source = bpy.data.images.load(str(scratch))
        scene = bpy.context.scene
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.image_settings.quality = 88
        scene.view_settings.view_transform = 'Standard'
        scene.render.dither_intensity = 0.
        source.save_render(str(jpeg),scene=scene)
        bpy.data.images.remove(source)
        image = bpy.data.images.load(str(jpeg))
        image.name = 'Quay_Limestone'
        image.pack()
        print('Packed JPEG', len(image.packed_file.data), 'bytes')
        return image
    finally:
        scratch.unlink(missing_ok=True)
        jpeg.unlink(missing_ok=True)


def make_material(name, image, roughness, metallic):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    nodes = mat.node_tree.nodes
    pbr = nodes.get('Principled BSDF')
    pbr.inputs['Metallic'].default_value = metallic
    pbr.inputs['Roughness'].default_value = roughness
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-430, 270)
    mat.node_tree.links.new(tex.outputs['Color'], pbr.inputs['Base Color'])
    return mat


class Builder:
    """Shared-position mesh, with a separate atlas coordinate per loop."""
    def __init__(self, name, materials):
        self.name = name
        self.materials = materials
        self.points, self.faces, self.tex, self.slots = [], [], [], []
        self.ids = {}

    def vertex(self, xyz):
        key = tuple(round(value, 9) for value in xyz)
        if key not in self.ids:
            self.ids[key] = len(self.points)
            self.points.append(key)
        return self.ids[key]

    def face(self, points, coords, slot=0):
        face = tuple(self.vertex(p) for p in points)
        assert len(set(face)) == len(coords) == len(points)
        self.faces.append(face)
        self.tex.extend(coords)
        self.slots.append(slot)

    def finish(self, parent):
        import bmesh
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.points, [], self.faces)
        for material in self.materials:
            mesh.materials.append(material)
        for p, slot in zip(mesh.polygons, self.slots):
            p.material_index = slot
        layer = mesh.uv_layers.new(name='UVMap')
        for loop, st in zip(layer.data, self.tex):
            loop.uv = st
        mesh.update()
        assert not mesh.validate(verbose=True)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bad = [e for e in bm.edges if not e.is_manifold]
        assert not bad, [(e.verts[0].co[:],e.verts[1].co[:]) for e in bad]
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        assert bm.calc_volume(signed=True) > 0
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        mesh.calc_loop_triangles()
        assert min(t.area for t in mesh.loop_triangles) > 1e-9
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(ob)
        ob.parent = parent
        print(self.name, len(mesh.loop_triangles), 'triangles')
        return ob


def stone_mesh(root, mats):
    m = Builder(STONE, mats)

    def run(a, b, left, t0, t1, slot=0):
        # Sweep a single segment of the section from cut to cut.
        m.face([(-.5,*a),(.5,*a),(.5,*b),(-.5,*b)],
               [uv(left,t0),uv(left+PX,t0),uv(left+PX,t1),uv(left,t1)],slot)

    def panel(back, low, high):
        y = .5 if back else -.44
        lower = high <= -2.8
        start = 16 - (2.8*PX if lower else 0)
        left = 8 + 256*lower + 512*back
        run((y,low),(y,high),left,start-PX*low,start-PX*high)

    panel(False,-5.60,-2.80)
    panel(False,-2.80,-.35)
    panel(False,-.25,0)
    panel(True,-5.60,-2.80)
    panel(True,-2.80,-.07)
    run((.50,-5.60),(-.44,-5.60),264,714,714+PX*.94)
    run((-.44,0),(-.44,.24),520,863+.24*PX,863)
    run((-.18,.24),(-.18,0),520,951,951+.24*PX)
    run((-.18,0),(.50,0),8,714,714+.68*PX,1)
    run((.50,0),(.50,-.07),8,900,900+.07*PX,1)

    for i, (a,b) in enumerate(zip(CORD, CORD[1:])):
        run(a,b,264,965+PX*CO[i],965+PX*CO[i+1])

    # Front hem and rear of the cap. The large upper and front planes are
    # broken only where the contour changes. No bevel modifier is needed.
    run(CAP[0],CAP[1],520,716,716+PX*CA[1])
    run(CAP[6],CAP[7],520,716+PX*CA[6],716+PX*CA[7])

    def section(x, z, y, gouge):
        start = CA[2]+z-.250
        end = CA[4]+y+.489
        return [(x,*CAP[2],CA[2]),(x,-.50,z,start),
                (x, (y-.50)*.5+gouge, (.3+z)*.5-gouge, (start+end)*.5),
                (x,y,.30,end),(x,*CAP[5],CA[5])]

    profiles = [section(*e) for e in CHIPS]
    def lip(points):
        m.face([p[:3] for p in points],
               [uv(520+(p[0]+.5)*PX,716+p[3]*PX) for p in points])

    run(CAP[1],CAP[2],520,716+PX*CA[1],716+PX*CA[2])
    run(CAP[5],CAP[6],520,716+PX*CA[5],716+PX*CA[6])
    lip([profiles[0][0],profiles[-1][0]]+[s[1] for s in reversed(profiles)])
    lip([s[3] for s in profiles]+[profiles[-1][4],profiles[0][4]])
    for a, b in zip(profiles, profiles[1:]):
        for i in (1,2):
            q = [a[i], b[i], b[i+1], a[i+1]]
            # Triangular fracture facets give the two knocks crisp edges.
            lip([q[0],q[1],q[2]])
            lip([q[2],q[3],q[0]])

    # Flat end cuts. The side and back strips are the exposed edges of the
    # 0.07-thick pavement, part of the same closed volume as the retaining wall.
    for sign, section_end in [(-.5,profiles[0]),(.5,profiles[-1])]:
        def endface(shape, chart, slot=0):
            m.face([(sign,y,z) for y,z in shape],[chart(y,z) for y,z in shape],slot)
        endface([(-.44,-5.60),(-.44,-2.80),(.50,-2.80),(.50,-5.60)],
                lambda y,z: uv(776+(y+.44)*PX,16-(z+2.8)*PX))
        endface([(-.44,-2.80),(-.44,-.35),(-.44,-.25),(-.44,0),
                 (-.18,0),(-.18,-.07),(.50,-.07),(.50,-2.80)],
                lambda y,z: uv(520+(y+.44)*PX,16-z*PX))
        endface([(-.18,-.07),(-.18,0),(.50,0),(.50,-.07)],
                lambda y,z: uv(8+(y+.18)*PX,900-z*PX),1)
        endface(CORD, lambda y,z: uv(112+(y+.5)*PX,951+(-z-.25)*PX))
        def rail_end(y,z):
            return uv(9+(y+.5)*PX,940+(.30-z)*PX)
        endface([(-.44,0),(-.44,.24),(-.18,.24),(-.18,0)],rail_end)
        endface(CAP[:3]+[p[1:3] for p in section_end[1:4]]+CAP[5:],rail_end)
    return m.finish(root)


def iron_mesh(root, mat):
    m = Builder(IRON, [mat])

    # A bent six-sided bar. The hoop is ten straight lengths, leaning just
    # slightly back towards the stone. Unwrap by length along and around it.
    def hoop(i, j):
        a, b = CIRCLE*i/10, CIRCLE*j/6
        rad = RADIUS+TUBE*cos(b)
        return (sin(a)*rad, BOSS_Y+TUBE*sin(b)+.003*(1-cos(a)), RING_Z+cos(a)*rad)

    for i in range(10):
        for j in range(6):
            ij = [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            m.face([hoop(k,l) for k,l in ij],
                   [uv(792+CIRCLE*RADIUS*PX*k/10,736+CIRCLE*TUBE*PX*l/6) for k,l in ij])

    # The folded keeper passes around the upper link. Flat tails sit on
    # the face of the octagonal plate. Its furthest point is Y = -0.498.
    def bow(rad):
        return [(-.451,EYE_Z-rad)]+[
            (BOSS_Y-rad*sin(pi*i/6), EYE_Z-rad*cos(pi*i/6))
            for i in range(7)]+[(-.451,EYE_Z+rad)]
    inside, outside = bow(.0145), bow(.025)
    profile = outside+inside[::-1]
    for x in (-.014,.014):
        m.face([(x,*p) for p in profile],
               [uv(185+PX*(y-BOSS_Y),975+PX*(z-EYE_Z)) for y,z in profile])
    lens = arc(profile+[profile[0]])
    for a, b, left, right in zip(profile, profile[1:]+profile[:1],lens,lens[1:]):
        m.face([(-.014,*a),(.014,*a),(.014,*b),(-.014,*b)],
               [uv(160+PX*s,952+PX*t) for s,t in [(left,0),(left,.028),(right,.028),(right,0)]])

    def plate_uv(p):
        return uv(816+PX*p[0],838+PX*(p[2]-EYE_Z))

    def rings(outlines, mapping, origin):
        # The narrow circumferential rims have their own developed strips.
        m.face(outlines[0], [mapping(p) for p in outlines[0]])
        m.face(outlines[-1], [mapping(p) for p in outlines[-1]])
        along = origin[1]
        for a, b in zip(outlines,outlines[1:]):
            transverse = origin[0]
            width = dist(a[0],b[0])*PX
            for i in range(len(a)):
                j = (i+1)%len(a)
                span = dist(a[i],a[j])*PX
                m.face([a[i],a[j],b[j],b[i]],
                       [uv(transverse,along),uv(transverse+span,along),
                        uv(transverse+span,along+width),uv(transverse,along+width)])
                transverse += span
            along += width

    shapes = []
    for y, a, b in [(-.440,.062,.078),(-.448,.062,.078),(-.452,.058,.074)]:
        side = .021
        shapes.append([(x,y,EYE_Z+z) for x,z in [
            (-a+side,-b),(a-side,-b),(a,-b+side),(a,b-side),
            (a-side,b),(-a+side,b),(-a,b-side),(-a,-b+side)]])
    rings(shapes,plate_uv,(871,850))
    return m.finish(root)


def build(image):
    root = bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(root)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = .12
    materials = [make_material(n,image,r,m) for n,r,m in [
        ('Stone',.92,0), ('Paving',.96,0), ('Iron',.81,.68)]]
    stone_mesh(root, materials[:2])
    iron_mesh(root, materials[2])
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(
        filepath=str(FILE), export_format='GLB', export_yup=True, export_apply=True,
        export_materials='EXPORT', export_texcoords=True, export_normals=True,
        export_keep_originals=False, export_image_format='JPEG', export_jpeg_quality=88,
        export_image_quality=88, export_cameras=False, export_lights=False,
        export_animations=False, export_skins=False, export_morph=False)


def preview():
    """Light the imported game mesh only after export and inspection."""
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 12
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .018
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1536
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.filepath = str(PNG)
    scene.view_settings.view_transform = 'Standard'
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new('Cloud')
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (.66,.73,.84,1)
    bg.inputs['Strength'].default_value = .73

    def floor_plane(label, rgb, position):
        bpy.ops.mesh.primitive_plane_add(size=80,location=position)
        ob = bpy.context.object
        ob.name = label
        mat = bpy.data.materials.new(label)
        mat.use_nodes = True
        pbr = mat.node_tree.nodes.get('Principled BSDF')
        pbr.inputs['Base Color'].default_value = tuple(((v/255+.055)/1.055)**2.4 for v in rgb)+(1.,)
        pbr.inputs['Roughness'].default_value = .97
        pbr.inputs['Specular IOR Level'].default_value = .12
        ob.data.materials.append(mat)

    floor_plane('River',(86,100,94),(0,0,-5.25))
    floor_plane('Street',(74,76,79),(0,40.5,0))

    def area(position, target, watts, size, color):
        data = bpy.data.lights.new('Softbox',type='AREA')
        data.shape = 'DISK'
        data.size = size
        data.energy = watts
        data.color = color
        lamp = bpy.data.objects.new('Softbox',data)
        scene.collection.objects.link(lamp)
        lamp.location = Vector(position)
        lamp.rotation_euler = (Vector(target)-lamp.location).to_track_quat('-Z','Y').to_euler()

    area((-3.7,-6.2,4.0),(0,0,-1.9),935,7.0,(1,.945,.855))
    data = bpy.data.cameras.new('Water side')
    data.type = 'ORTHO'
    data.ortho_scale = 5.16
    cam = bpy.data.objects.new('Water side',data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    az, pitch = radians(25), radians(50)
    ray = Vector((sin(az)*cos(pitch),-cos(az)*cos(pitch),sin(pitch)))
    focus = Vector((0,0,-2.60))
    cam.location = focus+ray*16
    cam.rotation_euler = (-ray).to_track_quat('-Z','Y').to_euler()
    bpy.ops.render.render(write_still=True)


def read_glb():
    raw = FILE.read_bytes()
    signature, version, size, json_size, kind = struct.unpack_from('<4sIII4s', raw)
    assert (signature,version,size,kind) == (b'glTF',2,len(raw),b'JSON')
    data = json.loads(raw[20:20+json_size])
    binary = raw[20+json_size:]
    length, kind = struct.unpack_from('<I4s',binary)
    assert kind == b'BIN\0' and length == len(binary)-8
    return data, binary


def share_texture():
    """Unify the repeated glTF texture descriptors emitted for the same JPEG.

    The binary chunk and its relative buffer offsets stay unchanged.
    """
    doc, binary = read_glb()
    tex = doc['textures']
    assert all(t == tex[0] for t in tex)
    doc['textures'] = tex[:1]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index'] = 0
    doc['images'][0]['name'] = 'Quay_Limestone'
    js = json.dumps(doc,separators=(',',':')).encode()
    js += b' '*(-len(js)%4)
    header = struct.pack('<4sIII4s', b'glTF',2,20+len(js)+len(binary),len(js),b'JSON')
    FILE.write_bytes(header+js+binary)


def verify():
    """Inspect the finished file, then measure a clean Blender import."""
    doc, binary = read_glb()
    size = FILE.stat().st_size
    print('\nGLB audit', FILE.name, size, 'bytes')
    assert size < 1500000
    assert not any(doc.get(k) for k in ('cameras','lights','animations','skins'))
    assert len(doc['images']) == len(doc['textures']) == 1
    assert doc['textures'][0]['source'] == 0
    for im in doc['images']:
        print('Image', im['name'], 'bufferView', im['bufferView'], 'uri present', 'uri' in im)
        assert im['mimeType']=='image/jpeg' and 'uri' not in im
        view = doc['bufferViews'][im['bufferView']]
        assert view['buffer'] == 0 and 'uri' not in doc['buffers'][0]
        start = 8+view.get('byteOffset',0)
        jpg = binary[start:start+view['byteLength']]
        assert jpg[:2] == b'\xff\xd8' and jpg[-2:] == b'\xff\xd9'
    wanted = {IRON:['Iron'],STONE:['Paving','Stone']}
    assert {m['name'] for m in doc['materials']} == {'Stone','Paving','Iron'}
    for m in doc['materials']:
        pbr = m['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index'] == 0
        assert pbr['baseColorTexture'].get('texCoord',0)==0
    assert len(doc['nodes']) == 3 and len(doc['meshes']) == 2
    counts = {}
    for mesh in doc['meshes']:
        count = 0
        for prim in mesh['primitives']:
            assert prim.get('mode',4)==4
            attrs = prim['attributes']
            assert 'TEXCOORD_0' in attrs and 'TEXCOORD_1' not in attrs
            n = doc['accessors'][prim['indices']]['count']
            assert n%3 == 0
            count += n//3
        counts[mesh['name']] = count
    assert sum(counts.values())<=600
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(FILE))
    bpy.context.view_layer.update()
    obs = bpy.context.scene.objects
    assert set(obs.keys())=={ROOT,STONE,IRON}
    assert obs[ROOT].type=='EMPTY' and obs[ROOT].parent is None
    print('Object', ROOT, 'empty, parent None, pivot', tuple(obs[ROOT].location))
    assert len(bpy.data.images)==1
    im = bpy.data.images[0]
    print('JPEG', tuple(im.size), len(jpg), 'bytes')
    assert tuple(im.size)==(N,N)
    coords = []
    for ob in obs:
        assert all(abs(ob.matrix_local[i][j] - (i==j))<1e-5
                   for i in range(4) for j in range(4))
        if ob.type=='EMPTY':
            continue
        mesh = ob.data
        mesh.calc_loop_triangles()
        names = sorted(mat.name for mat in mesh.materials)
        nt = len(mesh.loop_triangles)
        print('Object', ob.name, 'parent', ob.parent.name, 'triangles', nt, 'materials', names)
        assert ob.parent==obs[ROOT] and nt==counts[ob.name]
        assert names==wanted[ob.name] and len(mesh.uv_layers)==1
        assert min(t.area for t in mesh.loop_triangles)>1e-9
        for v in mesh.vertices:
            x,y,z = ob.matrix_world @ v.co
            coords.append((x,z,-y))         # Blender to glTF
            if ob.name==IRON:
                assert -.5-1e-6 <= y <= -.44+1e-6
    mins, maxes = (tuple(f(c) for c in zip(*coords)) for f in (min,max))
    spans = tuple(round(b-a,5) for a,b in zip(mins,maxes))
    print('Total',sum(counts.values()),'triangles')
    print('glTF bounds', tuple(round(v,5) for v in mins), tuple(round(v,5) for v in maxes))
    print('glTF dimensions',spans)
    for got, ref in zip(mins+maxes,(-.5,-5.6,-.5,.5,.30,.5)):
        assert abs(got-ref)<1e-5
    def cut(x):
        return {(round(-v.co.y,5),round(v.co.z,5)) for v in obs[STONE].data.vertices
                if abs(v.co.x-x)<1e-6}
    left, right = cut(-.5),cut(.5)
    assert left == right
    assert {(.44,-5.6),(.44,-.35),(.44,-.25),(.44,.24),(.18,.24),(.18,0),
            (-.5,0),(-.5,-.07),(.50,-.314),(.5,.25),(.489,.30)} <= left
    print('Identical end profiles,', len(left), 'distinct positions per cut. All checks passed.')
    return counts, size, len(jpg), mins, maxes


def write_notes(measured, rendered):
    counts, size, jpg_size, lo, hi = measured
    status = ('The preview uses the imported GLB, with an orthographic camera 50° down and 25° off the river normal. '
              'The water at −5.25, street at 0, camera and lighting are preview-only.'
              if rendered else 'Preview render pending.')
    NOTES.write_text(f"""# Paris quay wall

One tile, with the water on glTF +Z (Blender −Y). The pivot is at (0, 0, 0), the tile centre at pavement height. One unit equals one game tile.

## Verified GLB

| Object | Parent | Materials | Triangles |
| --- | --- | --- | ---: |
| `{ROOT}` (empty) | None | — | 0 |
| `{STONE}` | `{ROOT}` | Stone, Paving | {counts[STONE]} |
| `{IRON}` | `{ROOT}` | Iron | {counts[IRON]} |
| **Total** | | | **{sum(counts.values())}** |

The file is **{size:,} bytes**. Counts from the glTF triangle indices agree with a clean Blender import. All transforms are identity and the two flat cuts have identical profiles.

| glTF axis | Minimum | Maximum | Span |
| --- | ---: | ---: | ---: |
| X | {lo[0]:.2f} | {hi[0]:.2f} | {hi[0]-lo[0]:.2f} |
| Y (height) | {lo[1]:.2f} | {hi[1]:.2f} | {hi[1]-lo[1]:.2f} |
| Z (river) | {lo[2]:.2f} | {hi[2]:.2f} | {hi[2]-lo[2]:.2f} |

All three materials share one 1024 × 1024 sRGB JPEG ({jpg_size:,} bytes, quality 88), embedded via `bufferView` with no `uri`. One UV set uses 240 texels per tile on the planar runs. The buried back and the two end cuts reuse the same masonry charts. The script bakes colour directly in UV space, including the bonds, worn edges, soot, flood stains, moss and rivet heads. Both coping chips are modelled.

{status}

No known omissions or flat-colour fallback.

## Rebuild and check

Run these in the asset folder with Blender 5.3.1. The second command inspects the saved GLB in a new process without rebuilding it.

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_quay_wall.py
/opt/homebrew/bin/blender -b --factory-startup --python build_quay_wall.py -- --check
```
""", encoding='utf-8')


def main():
    if '--check' in sys.argv:
        verify()
        return
    NOTES.write_text('# Paris quay wall\n\nBuilding the asset. Export and import measurements pending.\n',
                     encoding='utf-8')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build(bake())
    share_texture()
    measurements = verify()
    write_notes(measurements,False)
    preview()
    write_notes(measurements,True)


if __name__=='__main__':
    main()
