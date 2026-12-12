"""Paris plane trees. Run with Blender 5.3.1 -b --factory-startup --python build_trees.py.

The normal run builds all three assets, checks them in a fresh Blender process,
then photographs the imported files. Use -- --check or -- --preview to repeat
either step on the existing GLBs.
"""
import bpy
import math
import json
import random
import struct
import subprocess
import sys
from array import array
from pathlib import Path
from math import sin, cos, tau, pi, sqrt, hypot, atan2
from mathutils import Vector as V, noise

HERE = Path(__file__).resolve().parent
ASSETS = (
    ('plane-tree', 'Paris_PlaneTree', 1500),
    ('plane-tree-bare', 'Paris_PlaneTreeBare', 1000),
    ('plane-tree-fallen', 'Paris_PlaneTreeFallen', 1200),
)
RES = 1024
PAD = 6
UP = V((0, 0, 1))
X = V((1, 0, 0))
Y = V((0, 1, 0))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system = 'NONE'
    s.view_settings.view_transform = 'Standard'
    s.render.use_file_extension = True
    return s


def clamp(x, a=0., b=1.):
    return min(b, max(a, x))


def smooth(x):
    x = clamp(x)
    return x*x*(3-2*x)


def srgb(x):
    x = clamp(x / 255.)
    return x/12.92 if x < .04045 else ((x+.055)/1.055)**2.4


def color(c):
    return (*(srgb(t) for t in c), 1.)


# Each surface has a rectangular chart. Tube charts run along the grain.
class Chart:
    def __init__(self, atlas, mode, w, h, **kwargs):
        self.mode, self.want, self.info = mode, (w, h), kwargs
        self.seed = 6089 + len(atlas)*149
        atlas.append(self)

    def place(self, x, y, w, h):
        self.x, self.y = x+PAD, y+PAD
        self.w, self.h = w-2*PAD-1, h-2*PAD-1

    def uv(self, u, v):
        return ((self.x+.5+u*self.w)/RES, (self.y+.5+v*self.h)/RES)


def pack(charts):
    # Reserve large individual islands for the canopy and the grate. Fit
    # the sticks and broken wood to the remainder at uniform texel density.
    large = [c for c in charts if c.mode in ('leaves', 'iron')]
    small = [c for c in charts if c not in large]
    y = 0
    if len(large) == 1:
        # Keep the upper right corner free for the grate.
        large[0].place(768, 768, 256, 256)
    else:
        row_h = 228 if len(large) == 8 else 320
        for i, c in enumerate(large):
            c.place(256*(i % 4), row_h*(i//4), 256, row_h)
        y = (len(large)//4)*row_h
    small.sort(key=lambda c: -c.want[1])

    def attempt(scale):
        shelves = []
        top = y
        for c in small:
            w, h = [max(24, min(RES, 4*math.ceil((a*scale+2*PAD)/4))) for a in c.want]
            for i, (x0, y0, hh, lim) in enumerate(shelves):
                if hh >= h and x0+w <= lim:
                    c.place(x0, y0, w, h)
                    shelves[i][0] += w
                    break
            else:
                lim = 768 if len(large) == 1 and top+h > 768 else RES
                if top+h > RES or w > lim:
                    return False
                shelves.append([w, top, h, lim])
                c.place(0, top, w, h)
                top += h
        return True
    lo, hi = 0, 3000
    for _ in range(16):
        m = (lo+hi)/2
        if attempt(m):
            lo = m
        else:
            hi = m
    assert attempt(lo)


class Part:
    """Triangulate at construction to control the folds and exact budget."""
    def __init__(self, name):
        self.name = name
        self.points, self.tris, self.surfaces = [], [], []

    def vert(self, v):
        self.points.append(V(v))
        return len(self.points)-1

    def face(self, ids, mat, chart, uv, soften=0):
        self.tris.append(ids)
        self.surfaces.append((mat, chart, uv, soften))

    def quad(self, ids, mat, chart, uv, soften=0, flip=False):
        for indices in ([(0, 1, 3), (1, 2, 3)] if flip else [(0, 1, 2), (0, 2, 3)]):
            self.face(tuple(ids[k] for k in indices), mat, chart,
                      [uv[k] for k in indices], soften)

    def make(self, parent, mats):
        name = parent.name + '_' + self.name
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.points, [], self.tris)
        me.update()
        assert not me.validate(verbose=True)
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent
        slots = list(dict.fromkeys(s[0] for s in self.surfaces))
        for key in slots:
            me.materials.append(mats[key])
        layer = me.uv_layers.new(name='UVMap')
        normals = []
        for f, (mat, chart, uv, soften) in zip(me.polygons, self.surfaces):
            f.material_index = slots.index(mat)
            f.use_smooth = True
            for k, j in enumerate(f.loop_indices):
                layer.data[j].uv = chart.uv(*uv[k])
                n = me.vertices[me.loops[j].vertex_index].normal
                normals.append(f.normal.lerp(n, soften).normalized())
        me.normals_split_custom_set(normals)
        return obj


def discuv(i, n, r=.485):
    return (.5+r*cos(tau*i/n), .5+r*sin(tau*i/n))


def tube(part, charts, path, sides, *, seed, split=0, base=False, scar=False,
         char=0, flare=0, kind='Bark', tip=True, shade=0):
    """Parallel-transport a fluted, tapering section along a branch.

    The last ring of a snapped limb is a jagged rim. The bevel slopes
    inward into an exposed end-grain fan with alternating long fibres.
    """
    rng = random.Random(seed)
    pts = [V(p[:3]) for p in path]
    radii = [p[3] for p in path]
    lengths = [0.]
    for p, q in zip(pts, pts[1:]):
        lengths.append(lengths[-1]+(q-p).length)
    length = lengths[-1]
    r0 = sum(radii)/len(radii)
    n = sides
    skin = Chart(charts, 'fibre' if kind == 'Wood' else 'bark', length, tau*r0,
                 length=length, girth=tau*r0, seed0=seed, char=char, scar=scar,
                 broken=bool(split), shade=shade, points=pts, lengths=lengths)
    rings = []
    angles = [tau*(i+rng.uniform(-.085, .085))/n for i in range(n)]
    flutes = [rng.uniform(.91, 1.09) for _ in range(n)]
    tangent = (pts[1]-pts[0]).normalized()
    a = (X if abs(tangent.x) < .8 else Y)
    a = (a-tangent*a.dot(tangent)).normalized()
    for j, (p, r) in enumerate(zip(pts, radii)):
        t = (pts[min(j+1, len(pts)-1)]-pts[max(0, j-1)]).normalized()
        if base and j == 0:
            t = UP.copy()
        a = tangent.rotation_difference(t) @ a
        tangent = t
        b = t.cross(a)
        twist = .087*j + .051*sin(j*2.2)
        ring = []
        for i in range(n):
            theta = angles[i]+twist
            d = (a*cos(theta)+b*sin(theta))
            factor = flutes[i]*rng.uniform(.97, 1.03)
            if flare and j < 2:
                factor *= 1+flare*(1 if j == 0 else .27)*(1 if i % 2 == 0 else -.12)
            ring.append(part.vert(p+d*r*factor))
        rings.append(ring)
        if j:
            for i in range(n):
                k = (i+1) % n
                l, h = lengths[j-1]/length, lengths[j]/length
                v, w = i/n, (i+1)/n
                part.quad((rings[-2][i], rings[-2][k], ring[k], ring[i]), kind, skin,
                          [(l, v), (l, w), (h, w), (h, v)], .51 if n > 5 else .22,
                          (j+i)%2 == 0)

    def cap(ring, radius, reverse):
        chart = Chart(charts, 'end', radius*2, radius*2, dark=reverse or char>.7)
        for i in range(1, n-1):
            inds = [0, i+1, i] if reverse else [0, i, i+1]
            part.face(tuple(ring[k] for k in inds), kind, chart, [discuv(k, n) for k in inds])
    if base:
        cap(rings[0], radii[0], True)
    ring = rings[-1]
    if split:
        p, r = pts[-1], radii[-1]
        fibre = Chart(charts, 'fibre', split, tau*r*.88, seed0=seed, char=char)
        grain = Chart(charts, 'end', r*2, r*2, dark=False)
        centre = part.vert(p+split*.028*tangent)
        tips, uvs = [], []
        peak = (seed % (n//2))*2
        for i, idx in enumerate(ring):
            f = 1. if i == peak else (rng.uniform(.30, .82) if i % 2 == 0 else rng.uniform(.028, .15))
            ray = part.points[idx]-p
            tips.append(part.vert(p+ray*rng.uniform(.64, 1.01)+split*f*tangent))
            uvs.append(f)
        for i in range(n):
            k = (i+1) % n
            part.quad((ring[i], ring[k], tips[k], tips[i]), 'Wood', fibre,
                      [(0, i/n), (0, (i+1)/n), (uvs[k], (i+1)/n), (uvs[i], i/n)], 0, uvs[i] > uvs[k])
            part.face((tips[i], tips[k], centre), 'Wood', grain,
                      [discuv(i, n), discuv(k, n), (.5, .5)])
    elif tip:
        cap(ring, radii[-1], False)


def grate(charts):
    # The slotted top is painted. Two recessed bevels define the cast rim.
    iron = Part('Grate')
    c = Chart(charts, 'iron', 1, 1)
    rings = []
    corners = [(-1,-1), (1,-1), (1,1), (-1,1)]
    for r, z in ((.153, 0), (.153, .007), (.150, .010), (.140, .010), (.137, .008)):
        ring = [iron.vert((x*r, y*r, z)) for x,y in corners]
        rings.append(ring)
    def uv(j, i):
        f = (.495, .48, .465, .438, .423)[j]
        return tuple(.5+t*f for t in corners[i])
    for j in range(4):
        for i in range(4):
            k = (i+1)%4
            iron.quad((rings[j][i], rings[j][k], rings[j+1][k], rings[j+1][i]), 'Iron', c,
                      [uv(j,i), uv(j,k), uv(j+1,k), uv(j+1,i)])
    iron.quad(rings[-1], 'Iron', c, [uv(4,i) for i in range(4)])
    return iron


# The standing trees use the same growth lines until the fractures.
STEM = [(0,0,0,.058), (0,0,.050,.054), (-.003,.005,.154,.047),
        (.004,.012,.414,.044), (-.009,.003,.676,.048), (.004,.002,.793,.045),
        (-.012,.013,.918,.042), (.021,.022,1.064,.035)]
ARMS = [
    [(-.008,.006,.713,.036), (-.114,-.056,.804,.032), (-.200,-.066,.960,.026),
     (-.345,-.126,1.046,.022), (-.413,-.107,1.168,.016), (-.532,-.159,1.255,.009)],
    [(.001,0,.773,.035), (.093,-.102,.862,.031), (.227,-.161,.945,.027),
     (.284,-.270,1.063,.022), (.419,-.317,1.166,.013)],
    [(.003,.010,.820,.038), (.137,.056,.940,.032), (.229,.048,1.087,.028),
     (.398,.125,1.176,.024), (.443,.184,1.333,.016), (.543,.161,1.415,.009)],
    [(-.010,.010,.913,.034), (-.125,.108,1.011,.030), (-.213,.150,1.164,.025),
     (-.315,.270,1.231,.021), (-.372,.335,1.400,.013)],
    [(-.007,.007,.898,.029), (-.031,-.128,1.011,.024), (-.126,-.216,1.067,.019),
     (-.100,-.414,1.198,.010)],
    [(.017,.021,1.043,.029), (.086,.140,1.115,.021), (.050,.269,1.168,.017),
     (.041,.444,1.276,.009)]
]


def standing(charts, bare):
    p = Part('Trunk')
    top = [(.012,.008,1.224,.032), (-.048,.044,1.382,.026)] if bare else [
        (-.032,.030,1.318,.023), (.008,.021,1.581,.011)]
    tube(p, charts, STEM+top, 10, seed=32, base=True, flare=.43, scar=bare,
         char=.50 if bare else 0, split=.13 if bare else 0, tip=False)
    if bare:
        for j in range(4):
            path = ARMS[j]
            if j == 1:
                path = path[:4]+[(.336,-.295,1.088,.021)]
            if j == 3:
                path = path[:3]+[(-.272,.214,1.198,.023)]
            tube(p, charts, path, 8 if j%2 else 7, seed=52+j, char=[.37,.72,.33,.61][j],
                 split=[0,.114,0,.096][j])
        # A few bent short shoots remain around the two major breaks.
        branches = [
            [(-.189,-.066,.940,.020), (-.216,-.206,1.029,.016), (-.313,-.320,1.085,.011),
             (-.309,-.402,1.201,.007), (-.380,-.502,1.250,.003)],
            [(-.314,-.315,1.083,.010), (-.468,-.370,1.118,.006), (-.509,-.421,1.174,.002)],
            [(-.337,-.124,1.043,.017), (-.426,-.054,1.080,.012), (-.533,.048,1.090,.008),
             (-.568,.112,1.197,.003)],
            [(-.410,-.108,1.156,.013), (-.402,-.077,1.298,.008), (-.456,-.095,1.402,.004)],
            [(-.525,-.157,1.248,.009), (-.571,-.119,1.312,.004), (-.574,-.128,1.362,.002)],
            [(.218,-.157,.944,.017), (.233,-.299,.964,.010), (.174,-.418,1.040,.006)],
            [(.226,.051,1.080,.019), (.212,.213,1.177,.016), (.276,.365,1.205,.012),
             (.243,.493,1.294,.008), (.294,.566,1.354,.003)],
            [(.272,.356,1.204,.010), (.382,.415,1.263,.006), (.439,.403,1.373,.003)],
            [(.395,.122,1.170,.017), (.491,.065,1.220,.011), (.523,-.056,1.309,.008),
             (.567,-.111,1.424,.003)],
            [(.439,.181,1.315,.012), (.435,.251,1.405,.008), (.487,.296,1.493,.003)],
            [(-.129,.109,1.017,.017), (-.147,.258,1.059,.011), (-.222,.389,1.136,.008),
             (-.312,.401,1.185,.004)],
            [(.009,.028,1.156,.016), (-.064,-.115,1.255,.012), (-.083,-.209,1.390,.005)],
            [(-.305,-.336,1.112,.009), (-.263,-.436,1.132,.006), (-.247,-.526,1.224,.003)],
            [(-.430,-.052,1.081,.009), (-.503,.002,1.193,.007), (-.521,.070,1.291,.002)],
            [(.238,-.295,.969,.009), (.303,-.370,1.002,.006), (.332,-.401,1.084,.003)],
            [(.242,.481,1.291,.008), (.165,.524,1.374,.005), (.087,.539,1.410,.002)],
            [(.510,-.031,1.290,.009), (.580,-.044,1.343,.006), (.599,.005,1.405,.003)],
            [(-.144,.250,1.064,.012), (-.092,.325,1.154,.008), (-.026,.365,1.175,.003)]
        ]
        for i, br in enumerate(branches):
            tube(p, charts, br, 5 if i in (0, 2, 6, 8, 10) else 4, seed=143+i,
                 char=.45+i%3*.14)
    else:
        for j, br in enumerate(ARMS):
            tube(p, charts, br, 6 if j<4 else 5, seed=52+j, tip=False, shade=.13)
        for i, br in enumerate([
            [(-.195,-.067,.955,.017), (-.221,-.206,1.024,.013), (-.276,-.303,1.218,.007)],
            [(.220,-.160,.942,.017), (.306,-.096,1.008,.012), (.410,-.110,1.271,.006)],
            [(.226,.056,1.08,.017), (.202,.221,1.138,.014), (.172,.314,1.290,.006)],
            [(-.127,.106,1.010,.016), (-.228,.048,1.134,.013), (-.328,.035,1.282,.006)],
            [(-.030,-.125,1.010,.016), (.064,-.231,1.099,.011), (.062,-.389,1.266,.006)],
        ]):
            tube(p, charts, br, 5, seed=184+i, tip=False, shade=.18)
    return [p, grate(charts)]


def fallen(charts):
    p = Part('Timber')
    # Fibres pulled out of both halves of the hinge.
    tube(p, charts, [(-.912,0,0,.063), (-.912,0,.049,.057),
                     (-.918,.003,.124,.055), (-.889,.014,.208,.052)],
         12, seed=16, split=.159, base=True, flare=.48, char=.26, scar=True)
    for i, path in enumerate([
        [(-.876,-.009,.131,.018), (-.835,-.018,.201,.012), (-.782,-.022,.274,.002)],
        [(-.942,.009,.176,.014), (-.960,-.003,.281,.010), (-.947,-.018,.355,.002)],
        [(-.870,.017,.028,.022), (-.801,.042,.016,.014), (-.702,.089,.006,.004)],
        [(-.910,-.042,.036,.020), (-.898,-.085,.014,.012), (-.856,-.143,.004,.003)]
    ]):
        tube(p, charts, path, 4, seed=510+i, kind='Wood' if i<2 else 'Bark')
    # Hold the back of the stump exactly on the end plane.
    dx = -1-min(v.x for v in p.points)
    for v in p.points:
        v.x += dx
    first_log_vertex = len(p.points)
    tube(p, charts, [(.534,.026,.231,.023), (.261,.046,.164,.036),
                     (.053,.013,.129,.040), (-.077,-.018,.079,.048),
                     (-.294,-.021,.054,.045), (-.544,-.034,.065,.047),
                     (-.714,-.043,.103,.051), (-.787,-.058,.119,.054)],
         10, seed=61, split=.095, scar=True, char=.22)
    arms = [
        [(-.127,-.014,.077,.036), (.008,-.112,.065,.031), (.092,-.243,.096,.028),
         (.233,-.281,.101,.019), (.514,-.300,.173,.011)],
        [(-.041,-.009,.095,.033), (.091,.120,.094,.028), (.140,.259,.098,.022),
         (.321,.341,.182,.013)],
        [(.058,.010,.128,.033), (.165,-.044,.218,.030), (.297,-.140,.299,.021),
         (.453,-.110,.389,.013)],
        [(.246,.041,.159,.030), (.413,.144,.141,.026), (.546,.115,.122,.020),
         (.700,.105,.181,.013), (.853,.084,.258,.006)],
        [(.006,-.114,.067,.018), (.048,-.215,.161,.014), (.123,-.295,.218,.009),
         (.145,-.387,.266,.003)],
        [(.091,-.239,.097,.017), (.158,-.336,.060,.013), (.290,-.390,.056,.008),
         (.385,-.369,.125,.006)],
        [(.134,.249,.100,.017), (.081,.301,.181,.012), (.065,.398,.198,.007)],
        [(.169,-.045,.219,.017), (.194,.006,.324,.012), (.258,.078,.386,.007)],
        [(.413,.142,.145,.018), (.505,.232,.210,.013), (.672,.272,.235,.010),
         (.730,.360,.277,.004)],
        [(.220,-.275,.107,.018), (.418,-.222,.105,.012), (.637,-.151,.109,.009),
         (.773,-.204,.082,.006), (.902,-.239,.132,.003)],
        [(.029,-.004,.120,.019), (.024,.062,.200,.017), (-.036,.092,.253,.013)],
    ]
    for i, path in enumerate(arms):
        tube(p, charts, path, 6 if i<4 else 4, seed=441+i, split=.046 if i == 10 else 0,
             char=.27 if i%3 else .51, tip=i>=4, shade=.12)
    # Seat the log independently of the standing stump.
    log = p.points[first_log_vertex:]
    drop = min(v.z for v in log)
    for v in log:
        v.z -= drop
    return [p]


# Centre, three radii, and the local sRGB mid-tone for each mass of leaves.
LIVE = [
    ((-.458,-.109,1.196), (.312,.273,.262), (81,101,67)),
    ((-.098,-.457,1.279), (.237,.283,.271), (95,110,69)),
    ((.358,-.358,1.156), (.284,.276,.242), (81,98,60)),
    ((.436,.137,1.375), (.276,.291,.328), (91,106,69)),
    ((.041,.447,1.245), (.330,.293,.320), (78,96,62)),
    ((-.335,.286,1.366), (.317,.322,.313), (92,110,71)),
    ((.016,-.022,1.538), (.363,.350,.301), (95,110,67))
]
DOWN = [
    ((.766,.052,.218), (.265,.235,.204), (104,106,65)),
    ((.504,-.217,.201), (.293,.237,.199), (86,97,63)),
    ((.362,.207,.186), (.285,.252,.179), (121,93,63)),
    ((.428,.021,.313), (.314,.230,.226), (109,111,73))
]


def canopy(charts, down):
    p = Part('Crown')
    for idx, (centre, radius, col) in enumerate(DOWN if down else LIVE):
        c = Chart(charts, 'leaves', 1, 1, col=col, idx=idx, down=down)
        rng = random.Random((791 if down else 73)+idx*877)
        n = (12 if down else [12,12,11,13,12,12,14][idx])
        m = 5
        turn = rng.random()*tau
        lean, tilt = rng.uniform(-.24,.24), rng.uniform(-.20,.20)
        crease = [rng.uniform(.88, 1.12) for _ in range(n)]
        for i in range(idx%3,n,4):
            crease[i] *= .78

        def point(x,y,z):
            # Skew each crown separately. Avoid a continuous belt at the equator.
            local = V((x+z*lean,y+z*tilt,z+.13*sin(turn)*x+.13*cos(turn)*y))
            return p.vert(V(centre)+V(tuple(a*b for a,b in zip(local, radius))))

        south = point(0,0,-1)
        rings = []
        for j in range(1, m+1):
            row = []
            for i in range(n):
                theta = tau*(i+.30*(j%2)+rng.uniform(-.12,.12))/n+turn
                lat = pi*((j+rng.uniform(-.23,.23))/(m+1)-.5)
                f = rng.uniform(.90,1.13)
                reach = cos(lat)*f*crease[i]
                z = sin(lat)*f
                row.append(point(reach*cos(theta), reach*sin(theta), z))
            rings.append(row)
        north = point(0,0,1.02)
        for i in range(n):
            k = (i+1)%n
            a,b = i/n,(i+1)/n
            p.face((south,rings[0][k],rings[0][i]), 'Leaves', c,
                   [((a+b)/2,0), (b,1/6), (a,1/6)], .65)
            for j in range(m-1):
                low, high = (j+1)/6, (j+2)/6
                ids = (rings[j][i],rings[j][k],rings[j+1][k],rings[j+1][i])
                # Choose the shorter diagonal so the alternating rows interlock.
                flip = (p.points[ids[1]]-p.points[ids[3]]).length < (p.points[ids[0]]-p.points[ids[2]]).length
                p.quad(ids, 'Leaves', c, [(a,low),(b,low),(b,high),(a,high)], .65, flip)
            p.face((rings[-1][i],rings[-1][k],north), 'Leaves', c,
                   [(a,5/6),(b,5/6),((a+b)/2,1)], .65)
    # Fit just the tips of the leaves to the envelope, preserving all gaps.
    bounds = ((.081,1.),(-.444,.444),(0.,.551)) if down else (
        (-.7,.7),(-.7,.7),(.892,1.80))
    for i, (a,b) in enumerate(bounds):
        lo,hi = min(v[i] for v in p.points),max(v[i] for v in p.points)
        for v in p.points:
            v[i] = a+(v[i]-lo)*(b-a)/(hi-lo)
    for tri, (_, c, uv, _) in zip(p.tris, p.surfaces):
        c.info.setdefault('faces',[]).append((uv,[p.points[i] for i in tri]))
    return p


def geometry(index):
    charts = []
    parts = fallen(charts) if index==2 else standing(charts, index==1)
    if index!=1:
        parts.append(canopy(charts, index==2))
    pack(charts)
    return parts, charts


# Texture painting. Work in display RGB for palette control. Convert to
# scene-linear values exactly once when passing the atlas to Blender.
N = noise.noise


def ink(buf, i, r, g, b):
    buf[i] = max(0, min(255, int(r+.5)))
    buf[i+1] = max(0, min(255, int(g+.5)))
    buf[i+2] = max(0, min(255, int(b+.5)))


def paint_bark(buf, c):
    spec = c.info
    size, girth = spec['length'], spec['girth']
    soot, seed = spec['char'], spec['seed0']*.137
    # Cylinder coordinates make the camouflage and fissures wrap the seam.
    sweep = []
    for i in range(c.w+1):
        u = i/c.w
        dist = size*u
        for k in range(1,len(spec['points'])):
            a,b = spec['lengths'][k-1:k+1]
            if dist<=b:
                break
        z = spec['points'][k-1].lerp(spec['points'][k], (dist-a)/(b-a)).z
        grime = .39*(1-smooth(z/.187))
        under = spec['shade']*smooth(u)
        burn = soot*(.15+.22*u)
        if spec['broken']:
            burn += soot*.39*smooth((u-.61)/.38)
        sweep.append((seed+dist, grime+under, burn))
    for j in range(c.h+1):
        v = j/c.h
        t = tau*v
        y,z = cos(t)*girth/tau, sin(t)*girth/tau
        edge = abs(sin(pi*(v*9+.17)))
        ptr = 3*((j+c.y)*RES+c.x)
        for i,(x, dim, burn) in enumerate(sweep):
            slow = N((x*8, y*19, z*19))
            fine = N((x*85, y*119, z*119))
            flake = (N((x*16+.4*slow, y*24+.33*fine, z*24))
                     + .54*N((x*39,y*62,z*62)) + .24*fine + .30*slow)
            grain = N((x*13, y*168+.63*slow, z*168))
            fibre = N((x*60,y*397,z*397))
            # Three ages of exposed bark with a narrow dark lifted margin.
            pale = smooth((flake-.047)*17)
            fresh = smooth((flake-.297)*13)
            old = smooth((-.174-flake)*20)
            line = 16*max(0,1-abs(flake-.043)*35)+11*max(0,1-abs(flake+.164)*36)
            shade = (14*grain+11*fine+10*fibre+12*slow - line - 6*(1-edge)
                     - 31*smooth((-grain-.27)*10) - 14*smooth((-fibre-.38)*8))
            r = 125+44*pale+27*fresh-32*old+shade
            g = 123+36*pale+26*fresh-33*old+shade
            b = 98+16*pale+34*fresh-21*old+shade*.9
            burn *= 1.+.68*slow+.35*fine
            if spec['scar']:
                u = i/c.w
                axis = .685+.084*sin(u*13+seed)+.057*slow
                scar = (abs(v-axis)*9.1+abs(u-.43)*5.4+.46*fine+.55*grain)
                burn += .86*smooth((1.51-scar)*2)
                if scar < .70:
                    # Torn cambium in the middle of the scorched channel.
                    q = smooth((.70-scar)*10)
                    r += (48+12*grain)*q
                    g += 3*q
                    b -= 14*q
                    burn *= 1-.63*q
            burn = clamp(burn)
            f = (1-dim)*(1-burn*.85)
            ink(buf, ptr, r*f+burn*20, g*f+burn*15, b*f+burn*15)
            ptr += 3


def paint_cut(buf,c):
    end = c.mode=='end'
    dark = c.info.get('dark', False)
    s = c.seed*.147
    for j in range(c.h+1):
        v = j/c.h
        ptr = 3*((c.y+j)*RES+c.x)
        for i in range(c.w+1):
            u = i/c.w
            if end:
                x,y = u-.465,v-.509
                fuzz = N((u*7,v*7,s))
                d = hypot(x,y)+.024*fuzz
                rings = 9*sin(111*d)-22*max(0,cos(57*d))**8
                split = smooth((d-.13)*5)*max(0,cos(atan2(y,x)*6+.9*fuzz))**14
                k = rings - 90*split + 13*fuzz - 33*smooth((d-.41)*12)
                f = .55 if dark else 1.
            else:
                a = N((u*2,v*c.h*.19,s))
                b = N((u*4,v*c.h*.63,1+s))
                k = 26*a+21*b-41*smooth((-.20-a)*8)
                f = .65+.34*smooth(u*2)-.10*c.info['char']
            ink(buf,ptr, f*(193+k),f*(156+k),f*(109+.84*k))
            ptr += 3


def paint_grate(buf, c):
    # Concentric rims, tapered slots, two cast halves, and a recessed tree pit.
    for j in range(c.h+1):
        y = 2*j/c.h-1
        ptr = 3*((j+c.y)*RES+c.x)
        for i in range(c.w+1):
            x = 2*i/c.w-1
            a,b = abs(x),abs(y)
            r = hypot(a,b)
            m = max(a,b)
            angle = atan2(b,a)
            patina = N((x*5,y*5,7.1))
            grain = N((x*57,y*57,4.3))
            k = patina*16+grain*10
            col = (47,53,49)
            if r < .536:
                col = (44,38,31)
                k += 28*grain-16
            elif m>.945:
                k -= 21
            elif m>.862:
                k += 12 if .878 < m < .909 else -6
            else:
                slot = abs(sin(16*angle))
                if r<.611 or .788<r<.841 or m>.829:
                    k += 15 if min(abs(r-.584),abs(r-.815),abs(m-.842))<.012 else -6
                elif slot > .64 and abs(a-b)>.036:
                    col = (19,21,20)
                    k *= .25
                elif slot>.48:
                    k += 14
                bolt = hypot(a-.755,b-.755)
                if bolt < .055:
                    k += 24 if bolt<.032 else -17
            if b<.010:
                k -= 17
            ink(buf,ptr,col[0]+k+5*patina,col[1]+k,col[2]+k)
            ptr += 3


def leaf_dabs(buf,c):
    # Small lobed silhouettes painted in sprays. A slightly brighter half on
    # the top side gives a plane-leaf fold without using alpha or extra faces.
    rng = random.Random(c.seed)
    template = [(-.48,0),(-.53,-.38),(-.32,-.32),(-.17,-.71),(.07,-.33),
                (.76,0),(.09,.32),(-.11,.69),(-.30,.34),(-.53,.43)]
    for _ in range(203):
        cx,cy = rng.uniform(0,c.w),rng.uniform(.08,.93)*c.h
        delta = rng.choice([-24,-17,16,19,24])
        phi = rng.random()*tau
        for t in range(rng.randint(3,8)):
            th = phi+rng.uniform(-1.24,1.24)
            d = rng.uniform(2,13)
            x,y = cx+cos(th)*d,cy+sin(th)*d
            mag = rng.uniform(3.8,7.4) * (.6+.4*sin(y*pi/c.h))
            a,b = cos(th),sin(th)
            contour = [(x+mag*(u*a-v*.68*b), y+mag*(u*b+v*.68*a)) for u,v in template]
            step = delta+rng.uniform(-5,5)
            for row in range(max(0,math.ceil(min(q[1] for q in contour))),
                             min(c.h+1,math.ceil(max(q[1] for q in contour)))):
                crossings = []
                x0,y0 = contour[-1]
                for x1,y1 in contour:
                    if (y0<=row<y1) or (y1<=row<y0):
                        crossings.append(x0+(x1-x0)*(row-y0)/(y1-y0))
                    x0,y0 = x1,y1
                crossings.sort()
                for i in range(0,len(crossings),2):
                    for px in range(math.ceil(crossings[i]),math.ceil(crossings[i+1])):
                        idx = 3*((row+c.y)*RES+c.x+px%c.w)
                        k = step + (4 if a*(row-y)>b*(px-x) else -4)
                        ink(buf,idx,buf[idx]+1.10*k,buf[idx+1]+k,buf[idx+2]+.68*k)
    for j in range(c.h+1):
        a = 3*((j+c.y)*RES+c.x)
        b = a+c.w*3
        buf[b:b+3] = buf[a:a+3]


def paint_crown(buf,c):
    r,g,b = c.info['col']
    s = c.info['idx']*4.7+2
    # Evaluate the 3D foliage field at the surface point corresponding
    # to each texel. This avoids smearing across long or oblique facets.
    filled = bytearray((c.h+1)*(c.w+1))
    for uv, points in c.info['faces']:
        (a,b0),(d,e),(f,g0) = [(u*c.w,v*c.h) for u,v in uv]
        x0,y0,z0 = points[0]
        dx,dy,dz = points[1]-points[0]
        ex,ey,ez = points[2]-points[0]
        area = (d-a)*(g0-b0)-(f-a)*(e-b0)
        for j in range(math.ceil(min(b0,e,g0)), math.floor(max(b0,e,g0))+1):
            v = j/c.h
            for i in range(math.ceil(min(a,d,f)), math.floor(max(a,d,f))+1):
                k = ((i-a)*(g0-b0)-(f-a)*(j-b0))/area
                m = ((d-a)*(j-b0)-(i-a)*(e-b0))/area
                if min(k,m,1-k-m) < -.00001:
                    continue
                x,y,z = x0+k*dx+m*ex, y0+k*dy+m*ey, z0+k*dz+m*ez
                cloud = N((x*7+s,y*7,z*7))
                spray = N((x*21,y*21+s,z*23))
                scale = N((x*50,y*50,z*53+s))
                fine = N((x*93+s,y*93,z*106))
                # Leaf sprays on several layers, with darker pinched margins.
                patch = .70*cloud+.73*spray+.51*scale+.29*fine
                dark = smooth((-.06-patch)*12)
                lit = smooth((patch-.23)*13)
                under = smooth((.49-v)*3.5)
                light = (17*patch+16*lit-22*dark+12*scale+16*fine
                         +10*(v-.55)-26*under-3)
                warm = 10*cloud+6*scale
                ptr = 3*((j+c.y)*RES+c.x+i)
                ink(buf,ptr, r+1.10*light+warm, g+light, b+.69*light-.40*warm)
                filled[j*(c.w+1)+i] = 1
    # Fill unused texels between the pole triangles with the nearest edges.
    for i in range(c.w+1):
        for direction in (-1,1):
            for j in range(c.h//2, -1 if direction<0 else c.h+1, direction):
                if not filled[j*(c.w+1)+i]:
                    dst = 3*((j+c.y)*RES+c.x+i)
                    src = dst-direction*RES*3
                    buf[dst:dst+3] = buf[src:src+3]
    leaf_dabs(buf,c)


def texture(name, charts):
    buf = bytearray((68,67,49))*(RES*RES)
    for c in charts:
        {'iron':paint_grate, 'leaves':paint_crown, 'end':paint_cut, 'fibre':paint_cut,
         'bark':paint_bark}[c.mode](buf,c)
        # Extrude each island into its padding to keep mipmaps clean.
        for row in range(c.y-PAD,c.y+c.h+PAD+1):
            src = (max(c.y,min(c.y+c.h,row))*RES+c.x)*3
            dst = (row*RES+c.x-PAD)*3
            end = src+3*c.w
            buf[dst:dst+3*(c.w+1+2*PAD)] = (buf[src:src+3]*PAD+
                 buf[src:end+3]+buf[end:end+3]*PAD)
    lut = [srgb(i) for i in range(256)]
    pixels = array('f',(lut[value] for value in buf))
    rgba = array('f',[1.])*(4*RES*RES)
    for i in range(3):
        rgba[i::4] = pixels[i::3]
    image = bpy.data.images.new('Paint',width=RES,height=RES,alpha=False, float_buffer=True)
    image.pixels.foreach_set(rgba)
    image.update()
    scene = bpy.context.scene
    settings = scene.render.image_settings
    settings.file_format = 'JPEG'
    settings.color_mode = 'RGB'
    settings.quality = 88
    tmp = HERE / ('.'+name+'-paint.jpg')
    image.save_render(str(tmp),scene=scene,quality=88)
    bpy.data.images.remove(image)
    image = bpy.data.images.load(str(tmp),check_existing=False)
    image.name = name+'_Albedo'
    image.pack()
    tmp.unlink()
    return image


def material(key, image):
    m = bpy.data.materials.new(key)
    if not m.node_tree:
        m.use_nodes = True
    nodes = m.node_tree.nodes
    bs = nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = .97 if key!='Iron' else .89
    bs.inputs['Metallic'].default_value = 0.
    m.use_backface_culling = True
    tex = nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-430,255)
    m.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    return m


def build(index):
    reset()
    stem,root_name,budget = ASSETS[index]
    parts,charts = geometry(index)
    count = sum(len(p.tris) for p in parts)
    print('Building',stem,'with',count,'triangles',flush=True)
    assert count <= budget
    tex = texture(stem,charts)
    keys = sorted(set(s[0] for p in parts for s in p.surfaces))
    mats = {key: material(key,tex) for key in keys}
    root = bpy.data.objects.new(root_name,None)
    bpy.context.collection.objects.link(root)
    root.select_set(True)
    for p in parts:
        ob = p.make(root,mats)
        ob.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.context.view_layer.update()
    status = bpy.ops.export_scene.gltf(
        filepath=str(HERE/(stem+'.glb')),export_format='GLB',use_selection=True,
        export_yup=True, export_apply=True, export_texcoords=True,
        export_normals=True, export_materials='EXPORT', export_cameras=False,
        export_lights=False,export_animations=False,export_keep_originals=False,
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88)
    assert 'FINISHED' in status


def import_asset(spec):
    name, root, _ = spec
    result = bpy.ops.import_scene.gltf(filepath=str(HERE/(name+'.glb')))
    assert 'FINISHED' in result
    return bpy.data.objects[root]


def all_points(root):
    return [o.matrix_world @ v.co for o in root.children if o.type=='MESH'
            for v in o.data.vertices]


def ground():
    # The preview stage and 1-unit grid exist only after importing the GLBs.
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0,0,-.0002))
    road = bpy.context.object
    mat = bpy.data.materials.new('Asphalt')
    if not mat.node_tree:
        mat.use_nodes = True
    road.data.materials.append(mat)
    tree = mat.node_tree
    bs = tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = 1.
    bs.inputs['Specular IOR Level'].default_value = .13
    pos = tree.nodes.new('ShaderNodeNewGeometry').outputs['Position']

    def op(kind, a, b):
        ob = tree.nodes.new('ShaderNodeMath')
        ob.operation = kind
        for j,val in enumerate((a,b)):
            if isinstance(val,(int,float)):
                ob.inputs[j].default_value = val
            else:
                tree.links.new(val,ob.inputs[j])
        return ob.outputs[0]

    def asphalt_noise(scale):
        node = tree.nodes.new('ShaderNodeTexNoise')
        node.inputs['Scale'].default_value = scale
        node.inputs['Detail'].default_value = 3.
        node.inputs['Roughness'].default_value = .68
        tree.links.new(pos,node.inputs['Vector'])
        return node.outputs['Fac']

    def grid_axis(val, off):
        q = op('FRACT',op('ADD',val,off),0)
        return op('ABSOLUTE',op('SUBTRACT',q,.5),0)
    axes = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(pos,axes.inputs[0])
    nearest = op('MINIMUM',grid_axis(axes.outputs[0],.03),grid_axis(axes.outputs[1],.04))
    line = op('LESS_THAN',nearest,.0028)
    mottles = op('MULTIPLY',asphalt_noise(2.7),.24)
    grain = op('MULTIPLY',asphalt_noise(139),.57)
    fac = op('ADD',op('ADD',mottles,grain),op('MULTIPLY',line,.395))
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value = color((54,56,59))
    mix.inputs[2].default_value = color((118,120,123))
    tree.links.new(fac,mix.inputs[0])
    tree.links.new(mix.outputs[0],bs.inputs['Base Color'])


def preview(quick=False, elev=50, az=-31):
    scene = reset()
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 5 if quick else 8
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 1
    scene.render.resolution_x = 1450 if quick else 1920
    scene.render.resolution_y = 645 if quick else 854
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.view_settings.view_transform = 'Standard'
    scene.world = bpy.data.worlds.new('Overcast sky')
    if not scene.world.node_tree:
        scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (.77,.84,.94,1)
    bg.inputs['Strength'].default_value = .52

    a, el = math.radians(az), math.radians(elev)
    right = V((cos(a),sin(a),0))
    away = V((-sin(a),cos(a),0))
    eye = -cos(el)*away+sin(el)*UP
    vertical = sin(el)*away+cos(el)*UP
    # Fit the scene in camera space. Leave both grates on the same baseline.
    trees = [import_asset(spec) for spec in ASSETS]
    bpy.context.view_layer.update()
    offsets = []
    heights = []
    xpos = 0.
    for i,root in enumerate(trees):
        pts = all_points(root)
        xx = [v.dot(right) for v in pts]
        yy = [v.dot(vertical) for v in pts]
        offsets.append(xpos-min(xx))
        xpos += max(xx)-min(xx)+.325
        heights.append((min(yy),max(yy)))
    width = xpos-.325
    cy = sum(heights[0])*.5
    for i,root in enumerate(trees):
        dy = [0,0,(cy-.045-.5*sum(heights[2]))/sin(el)][i]
        root.location = right*(offsets[i]-offsets[1])+away*dy
    center = right*(width/2-offsets[1])+vertical*cy
    ground()
    bpy.ops.object.camera_add(location=center+eye*10)
    cam = bpy.context.object
    cam.rotation_euler = (-eye).to_track_quat('-Z','Y').to_euler()
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = width+.72
    scene.camera = cam

    def softbox(loc, energy, size, rgb):
        bpy.ops.object.light_add(type='AREA', location=loc)
        light = bpy.context.object
        light.data.energy = energy
        light.data.color = rgb
        light.data.shape = 'DISK'
        light.data.size = size
        light.rotation_euler = (center-loc).to_track_quat('-Z','Y').to_euler()
    softbox(-right*3.2-away*2.4+UP*5.6,365,3.5,(1.,.947,.855))
    softbox(right*1.4+away*3.5+UP*4.0,150,4.0,(.84,.90,1.))
    scene.render.filepath = str(HERE/('.test.png' if quick else 'preview.png'))
    bpy.ops.render.render(write_still=True)


def glb_parts(file):
    raw = file.read_bytes()
    magic, version, size, n, tag = struct.unpack_from('<4sIII4s',raw)
    assert (magic,version,size,tag)==(b'glTF',2,len(raw),b'JSON')
    length, kind = struct.unpack_from('<I4s',raw,20+n)
    assert kind==b'BIN\0' and length+n+28==size
    return json.loads(raw[20:20+n]), raw[20+n:]


def share_image(spec):
    """Merge identical GLTF texture bindings from the per-material nodes."""
    path = HERE/(spec[0]+'.glb')
    doc, binary = glb_parts(path)
    tex = doc['textures'][0]
    assert all(t == tex for t in doc['textures'])
    doc['textures'] = [tex]
    doc['images'][0]['name'] = spec[0]+'-albedo'
    for m in doc['materials']:
        m['pbrMetallicRoughness']['baseColorTexture']['index'] = 0
    payload = json.dumps(doc,separators=(',',':')).encode('utf-8')
    payload += b' '*((-len(payload))%4)
    head = struct.pack('<4sIII4s',b'glTF',2,len(payload)+len(binary)+20,len(payload),b'JSON')
    path.write_bytes(head+payload+binary)


def fmt(triple):
    return '(' + ', '.join(f'{0 if abs(x)<.00005 else x:.4f}' for x in triple) + ')'


def check(index):
    reset()
    spec = ASSETS[index]
    stem, root_name, budget = spec
    file = HERE/(stem+'.glb')
    size = file.stat().st_size
    doc, data = glb_parts(file)
    assert size < 1_000_000 and len(doc['scenes']) == 1
    assert not any(k in doc for k in ('cameras','animations','skins'))
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
    assert len(doc['images'])==len(doc['textures'])==1 and doc['textures'][0]['source']==0
    im = doc['images'][0]
    assert im['mimeType']=='image/jpeg' and 'bufferView' in im and 'uri' not in im
    view = doc['bufferViews'][im['bufferView']]
    offset = 8+view.get('byteOffset',0)
    jpeg = data[offset:offset+view['byteLength']]
    assert view['buffer']==0 and jpeg.startswith(b'\xff\xd8') and jpeg.endswith(b'\xff\xd9')
    assert 1<=len(doc['materials'])<=5
    for m in doc['materials']:
        mr = m['pbrMetallicRoughness']
        assert mr['baseColorTexture']['index']==0 and mr.get('roughnessFactor',1)>=.85
        assert mr['baseColorTexture'].get('texCoord',0)==0
        assert m.get('alphaMode','OPAQUE')=='OPAQUE'
        assert not any(k in m for k in ('normalTexture','occlusionTexture','emissiveTexture'))
        assert 'metallicRoughnessTexture' not in mr
    nodes = doc['nodes']
    single, = doc['scenes'][0]['nodes']
    assert nodes[single]['name']==root_name and 'mesh' not in nodes[single]
    assert sorted(nodes[single]['children']+[single])==list(range(len(nodes)))
    indices = 0
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            assert p.get('mode',4)==4 and 'material' in p
            assert 'TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
            indices += doc['accessors'][p['indices']]['count']

    root = import_asset(spec)
    bpy.context.view_layer.update()
    assert root.type=='EMPTY' and not root.parent and root.location.length<.00001
    assert len(bpy.context.scene.objects)==len(nodes)
    assert 1<=len(root.children)<=3
    triangles = 0
    names = [(root.name,None)]
    materials = set()
    images = set()
    for ob in sorted(root.children,key=lambda o:o.name):
        assert ob.type=='MESH' and ob.name.startswith(root_name+'_')
        names.append((ob.name,ob.parent.name))
        assert len(ob.data.uv_layers)==1
        assert all(0.<=v<=1. for loop in ob.data.uv_layers[0].data for v in loop.uv)
        ob.data.calc_loop_triangles()
        triangles += len(ob.data.loop_triangles)
        for m in ob.data.materials:
            materials.add(m.name)
            tex, = [n for n in m.node_tree.nodes if n.type=='TEX_IMAGE']
            assert tex.outputs['Color'].is_linked
            images.add(tex.image)
    assert len(images)==1 and tuple(next(iter(images)).size)==(RES,RES)
    assert materials=={m['name'] for m in doc['materials']}
    assert 3*triangles==indices and triangles<=budget
    xyz = [(v.x,v.z,-v.y) for v in all_points(root)]
    lo = tuple(map(min,zip(*xyz)))
    hi = tuple(map(max,zip(*xyz)))
    dims = tuple(b-a for a,b in zip(lo,hi))
    x,h,z = dims
    assert abs(lo[1])<.00001
    if index==0:
        assert abs(x-1.4)<.02 and abs(z-1.4)<.02 and abs(h-1.8)<.05
        assert abs(lo[0]+hi[0])<.001 and abs(lo[2]+hi[2])<.001
    if index==1:
        assert x<=1.2 and z<=1.2 and 1.4<=h<=1.6
    if index==2:
        assert abs(x-2)<.02 and z<=.9 and h<=.6
        assert abs(lo[0]+hi[0])<.001 and abs(lo[2]+hi[2])<.001
        log = bpy.data.objects[root_name+'_Timber']
        crown = bpy.data.objects[root_name+'_Crown']
        assert min(v.co.z for v in log.data.vertices if v.co.x>-.60)<.00001
        assert min(v.co.z for v in crown.data.vertices)<.00001
    if index in (0,1):
        grate_obj = bpy.data.objects[root_name+'_Grate']
        assert all(abs(v-w)<.01 for v,w in zip(grate_obj.dimensions,(.3,.3,.01)))
    print('\nPASS',file.name, f'{triangles:,} / {budget:,} triangles, {size:,} bytes')
    print('glTF X Y Z bounds',fmt(lo),'to',fmt(hi),'size',fmt(dims))
    for name,parent in names:
        print(' ',name,'parent =',parent)
    print('Materials',', '.join(sorted(materials)))
    print('One shared 1024 x 1024 JPEG, bufferView',im['bufferView'],'no uri\n',flush=True)
    return dict(count=triangles, size=size, lo=lo, hi=hi, dims=dims,
                objects=names, materials=sorted(materials), view=im['bufferView'])


def notes(reports, exported=0):
    lines = ['# Paris boulevard trees', '',
             'Kit 3, group 1. One Blender unit equals one game tile. All coordinates below '
             'use glTF X, Y, Z, with Y up. Each root sits at (0, 0, 0).', '',
             '| Asset | Triangles / limit | Dimensions (X × Y × Z) | Bytes | Status |',
             '| --- | ---: | --- | ---: | --- |']
    for i,(stem,root,limit) in enumerate(ASSETS):
        if i >= len(reports):
            status = 'Exported, awaiting re-import' if i<exported else 'Pending build'
            lines.append(f'| `{stem}.glb` | — / {limit:,} | — | — | {status} |')
        else:
            row = reports[i]
            dims = ' × '.join(f'{x:.4f}' for x in row['dims'])
            lines.append(f"| `{stem}.glb` | {row['count']:,} / {limit:,} | {dims} | {row['size']:,} | Passed |")
    features = [
        'Seven solid leaf clumps form the rounded crown. The pivot is at the trunk foot inside the iron grate.',
        'Two of the four main limbs have snapped. The broken top exposes splintered wood above a scorched trunk. The lower trunk and grate share the healthy tree’s profile. The pivot is at the trunk foot.',
        'The standing stump and the split trunk end meet at −X. Four flattened clumps, including dry brown leaves, lie at +X. The pivot sits on the ground under the bounding-box centre.']
    for i, row in enumerate(reports):
        lines += ['', '## '+ASSETS[i][0]+'.glb','',features[i],'',
                  f"- Bounds from `{fmt(row['lo'])}` to `{fmt(row['hi'])}`.",
                  '- Materials include '+', '.join('`'+m+'`' for m in row['materials'])+'.',
                  f"- One shared 1024 × 1024 JPEG in `bufferView` {row['view']}, with no `uri`.",'',
                  '| Object | Parent |','| --- | --- |']
        for obj,parent in row['objects']:
            par = '`'+parent+'`' if parent else 'None (root empty)'
            lines.append(f'| `{obj}` | {par} |')
    lines += ['', '## Build and checks','',
              'Run the following from this directory with Blender 5.3.1.', '',
              '```sh', '/opt/homebrew/bin/blender -b --factory-startup --python build_trees.py','```','',
              'The script paints each UV atlas procedurally and saves it at JPEG quality 88. '
              'Grate slots, leaf detail, peeling bark and scorching are painted. '
              'The broken edges and splinters are geometry.', '',
              'A fresh Blender process re-imports each GLB into an empty scene and compares its triangles with the binary index counts. '
              'It checks the bounds, hierarchy, UV layers, materials and embedded image. '
              'Append `-- --check` to repeat verification alone or `-- --preview` to render the existing files.', '',
              'The preview uses an orthographic camera 50° above horizontal and a one-tile grid. '
              'The asphalt, grid, lights and camera exist only in the preview.']
    if len(reports)==len(ASSETS):
        lines += ['', 'All three imports passed. No texture fallback or omitted deliverables.']
    (HERE/'NOTES.md').write_text('\n'.join(lines)+'\n',encoding='utf8')


def verify_all():
    reports = []
    for i in range(len(ASSETS)):
        reports.append(check(i))
        notes(reports,len(ASSETS))


def main():
    opts = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--check' in opts:
        verify_all()
    elif '--preview' in opts:
        preview()
    else:
        notes([])
        for i,spec in enumerate(ASSETS):
            build(i)
            share_image(spec)
            notes([],i+1)
        # Keep validation independent of any datablocks used for export.
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--check'],cwd=HERE,check=True)
        preview()


if __name__=='__main__':
    main()
