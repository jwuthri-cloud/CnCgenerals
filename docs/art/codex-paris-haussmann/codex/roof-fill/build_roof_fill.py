"""Build, export, re-import, measure and render the Paris courtyard module.

Run in this directory with Blender 5.3.1
    /opt/homebrew/bin/blender -b --factory-startup --python build_roof_fill.py
All distances are in game tiles. The atlas coordinates below are in pixels
measured from the bottom left. All shading detail is painted in sRGB.
"""
import bpy
from mathutils import Vector
from array import array
from collections import Counter
from math import cos, sin, pi, floor, exp, radians, tan, hypot
from pathlib import Path
import json
import random
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
GLB = HERE / 'roof-fill.glb'
NOTES = HERE / 'NOTES.md'
PREVIEW = HERE / 'preview.png'
N = 1024
ROOT = 'Paris_RoofFill'
BAND, EDGE = 2.40, .80
L, R, F, B = -.40, .06, -.26, .20  # courtyard, counterclockwise from the southwest
G, EAVE, PEAK, DECK = .50, 2.26, 2.485, 2.305
LOW, HIGH = 2.215, 2.35
SX, SY, SW, SD = .405, -.112, .342, .548
# (centre, dimensions, crown level, pot count, texture variant, long axis)
STACKS = [
    (-.585,  .333, .186, .113, 2.696, 3, 0, 'x'),
    ( .382,  .649, .113, .181, 2.642, 3, 1, 'y'),
    ( .674, -.659, .166, .108, 2.614, 2, 0, 'x'),
    (-.126, -.627, .103, .145, 2.568, 2, 1, 'y'),
    (-.625, -.368, .124, .190, 2.565, 1, 1, 'broken'),
]
# Atlas islands. Leave over ten pixels between neighbouring islands.
PLAN = (6, 6, 686, 686)
WALL = [(698, 6, 1018, 390), (698, 402, 1018, 786)]
COURT = [(6, 698, 158, 1018), (170, 698, 322, 1018)]
FLUE = [(334, 698, 504, 886), (516, 698, 686, 886)]
GLASS = [(334, 898, 504, 1018), (516, 898, 686, 1018)]
# Shared material details. The strips use their full height on vertical faces.
CHIPS = {
    'soffit': (86, 89, 88),  'flashing': (102, 112, 119),
    'fold': (147, 155, 158), 'gutter': (57, 65, 68),
    'iron': (45, 51, 48), 'lead': (78, 87, 92),
    'cap': (173, 159, 134), 'crown': (143, 129, 109),
    'clay': (128, 75, 54), 'lip': (143, 85, 62),
    'burnt': (103, 63, 49), 'mouth': (27, 22, 20),
    'pit': (34, 35, 34), 'void': (23, 24, 23),
    'brick': (147, 90, 63), 'spall': (166, 142, 113),
    'ash': (86, 74, 63), 'mortar': (147, 137, 118),
    'skirt': (158, 148, 126), 'bar': (62, 69, 69),
}
DETAIL = {name: (698 + i%5*66, 798 + i//5*58, 754 + i%5*66, 844 + i//5*58)
          for i, name in enumerate(CHIPS)}


def clamp(x):
    return max(0., min(1., x))


def smooth(x):
    x = clamp(x)
    return x*x*(3.-2.*x)


def tint(c, k):
    return (c[0]+k, c[1]+k, c[2]+k)


def mix(c, t, a):
    b = 1. - a
    return (b*c[0]+a*t[0], b*c[1]+a*t[1], b*c[2]+a*t[2])


rand = random.Random(74019)
HASH = tuple(rand.uniform(-1, 1) for _ in range(65536))


def h(i, j):
    return HASH[(i*1327 + j*3181) & 65535]


def n(x, y):
    """Smooth signed value noise at unit spacing."""
    ix, iy = floor(x), floor(y)
    u, v = x-ix, y-iy
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    a = (ix*1327 + iy*3181) & 65535
    return ((HASH[a]*(1-u) + HASH[(a+1327) & 65535]*u)*(1-v) +
            (HASH[(a+3181) & 65535]*(1-u) + HASH[(a+4508) & 65535]*u)*v)


def grain(u, v):
    return h(floor(u*2000), floor(v*2000))


def stone(u, v, variant):
    # Large dressed blocks, with some joints almost lost beneath the lime wash.
    x, y = u*2 + 3*variant, v*2.4
    speck = grain(u, v)
    fine = n(x*93, y*93)
    cloudy = n(x*3+1, y*3) + .55*n(x*9, y*9) + .27*n(x*24, y*24)
    runs = n(x*34, y*1.8) + .58*n(x*76, y*3) + .35*n(x*136, y*8)
    row = (y+.0018*fine+.0018*n(x*13, y*18))/.12
    i = floor(row)
    col = (x+.0025*fine)/(.248+.035*h(i,21))+.5*(i%2)+.18*h(i,5)
    j = floor(col)
    dw = min(row-i, 1-row+i)*.12
    dh = min(col-j, 1-col+j)*.25
    dist = min(dw, dh)
    mortar = 1.-smooth((dist-.0003)/.0058)
    base = 1.-smooth((y+.036*cloudy+.047*runs)/.38)
    wet = 1.-smooth((y+.06*cloudy)/.115)
    top, side = 2.4-y, min(u, 1-u)*2
    runoff = max(0, .28-runs+.22*cloudy)
    drip = exp(-top*(5.+n(22*x, 2)*2))*runoff
    soiled = (.115 + .54*base + .23*wet + .055*cloudy +
              .23*drip + .09*max(-runs-.14, 0) + .085*exp(-side*5))
    c = mix((215, 204, 178), (134, 129, 117), clamp(soiled))
    tone = (4.4*cloudy + 1.8*runs + fine*3.4 + speck*2.25 +
            h(i,j+variant*60)*4.9 - (18+4*cloudy+3*fine)*mortar +
            3*exp(-abs(dw-.008)*260) - 13*exp(-side*46) -
            16*exp(-y*27) - 14*exp(-top*19))
    # A narrow folded zinc drip on the vertical face only.
    if top < .021:
        return tint((94, 101, 103), 12*fine+4*runs+5*speck +
                    (20 if top < .006 else -17 if top > .015 else 0))
    return tint(c, tone-18*exp(-abs(top-.021)*120))


def shaft(u, v, variant):
    # Two small sashes per landing, with stained heads, reveals and projecting sills.
    x, z = u + variant*1.51, v*1.30
    fleck = grain(u, v)
    cloud = 8*n(7*x, z*3)+5*n(24*x, 18*z)+4*n(68*x, 60*z)
    streak = n(x*83, z*2)+.65*n(x*41, z*4)
    dirt = 13*streak + cloud + fleck*4
    a = (u*2)%1
    k = int(u*2)+variant*2
    y = z/.321 - .04
    i, b = floor(y), y%1
    d = abs(a-.5)
    c = tint((197,186,161), dirt-25*exp(-min(u, 1-u)*16)-20*exp((v-1)*21))
    if d < .32:
        c = tint(c, -max(0, 16+11*streak)*exp(-abs(b-.16)*8) -
                 30*exp(-abs(b-.812)*18))
    if d < .249 and .215 < b < .79:
        c = tint((113,106,90), cloud)
        if d < .215 and .23 < b < .745:
            c = tint((52,59,61), cloud+streak*3+h(i,k)*6)
            if h(i*7+k, int(b*4)*3+int(a*2)) < -.36:
                c = tint((22,23,22), cloud*.32)
            if d < .018 or abs(b-.57)<.011 or abs(b-.39)<.009:
                c = tint((111,102,85), cloud)
            if (i+k*2)%7 == 2 and abs(b-.44-(a-.5)*.52)<.052:
                c = tint((119,102,81), 6*streak+cloud)
        if d > .217 and a>.5:
            c = tint((149,140,121), cloud)
    if d < .29 and .161 < b < .215:
        c = tint((187,178,157) if b>.18 else (80,76,68), cloud)
    if variant and abs(u-.51) < .021:
        c = tint((73,77,73), 16*sin((u-.49)*155)+cloud)
    # Skylight fades away rapidly at the bottom of the well.
    return mix((34,33,31), c, .07+.93*smooth((v+.06)*1.01))


def chimney(u, v, variant):
    x, y = u+variant*3, v
    f = grain(u, v)
    clouds = n(4*x,5*y)+.5*n(12*x,10*y)+.28*n(31*x,28*y)+.17*f
    streak = n(x*30, y*4)+.54*n(x*75, y*8)
    lime = tint((203,188,159), 11*clouds+5*f+5*streak)
    band = y*10+.028*clouds+.023*f
    i = floor(band)
    block = x*3.8 + (i%2)*.5 + .05*h(i, 15) + .012*f
    joint = min(.5-abs(band%1-.5), 2*(.5-abs(block%1-.5)))
    brick = tint((158,99,70) if variant else (167,126,92),
                 15*h(i, floor(block))+9*f+10*clouds)
    brick = mix((169,148,122), brick, smooth((joint-.015)/.087))
    lost = smooth((clouds+ .36*streak + .38*y -.83 + .50*variant)*3.6)
    c = mix(lime, brick, lost*.94+.06)
    soot = (.35*exp(-y*7)+.75*exp(-(1-y)*7) +
            .18*max(0,streak+.2)*y+.23*exp(-min(u, 1-u)*16))
    return mix(c, (62,56,49), clamp(soot))


def panes(u, v, variant):
    # Each ridge-to-eave half of the four-bay lantern has eight separate lights.
    bay, rank = floor(4*u), floor(2*v)
    a, b = 4*u%1, 2*v%1
    i = bay+variant*4
    f = grain(u,v)
    clouds = n(14*u,8*v)+.42*n(43*u,27*v)
    x = min(a, 1-a, b, 1-b)
    c = tint((61,77,86), h(i,rank)*12 + 9*v + 4*clouds + 2*f -
             23*exp(-x*17) + 7*n(u*97,v*3))
    if (i, rank) in [(1,1), (4,0), (6,1), (3,0)]:
        px, py = a-.58, b-.56
        # A jagged missing section, leaving part of the pane in the rebate.
        cut = abs(px)*.84+abs(py)*.83+.085*n(a*6,b*7)+.036*n(a*16,b*18)
        radius = .47 if i in (1,4) else .34
        if cut < radius:
            c = tint((19,23,24), 2*clouds)
        elif cut < radius+.025:
            c = (92,103,105)
        elif abs(px+py*.54)<.017 or abs(py-.39*px)<.012:
            c = (30,37,41)
    if x < .022:
        c = (35,42,42)
    return c


def chip(u, v, name):
    cloud = n(u*4, v*4)+.5*n(u*12, v*13)
    k = 6*cloud+3*grain(u,v)
    if name in ('cap','crown','skirt','mortar'):
        k += 8*n(u*28,v*2) - 24*exp(-v*6)-12*exp((v-1)*14)
    if name in ('clay','burnt','lip'):
        k += 6*n(15*u,2*v)-10*exp(-v*12)-24*exp((v-1)*8)
        if name != 'lip':
            k -= 13*exp(-abs(v-.08)*32)
    if name in ('flashing','lead','soffit'):
        k += n(34*u,2*v)*5-16*exp(-5*v)+9*exp((v-1)*8)
    if name in ('pit','void','mouth'):
        k *= .46
    return tint(CHIPS[name], k)


def folded(t):
    # Lap in a zinc sheet, with an oxidised side and a narrow exposed fold.
    return (20*exp(-abs(t-.0037)*560) - 31*exp(-abs(t)*510)
            - 13*exp(-abs(t+.004)*145))


def seam(t):
    return (29*exp(-abs(t-.004)*420) - 57*exp(-abs(t)*400)
            - 25*exp(-abs(t+.004)*165) + 6*exp(-abs(t-.010)*155))


def box_dist(dx, dy):
    return hypot(max(0,dx), max(0,dy)) + min(0,max(dx,dy))


def zinc(u, v):
    x, y = u*2-1, v*2-1
    ax, ay = abs(x), abs(y)
    f = grain(u,v)
    coarse = n(x*5, y*5)+.55*n(12*x,12*y)+.28*n(x*31,y*31)
    mid = n(x*55,y*55)+.6*n(x*105,y*105)
    # s runs across pans, t runs down the fall.
    band = max(ax,ay) >= EDGE
    well = box_dist(abs(x-(L+R)/2)-(R-L)/2, abs(y-(B+F)/2)-(B-F)/2)
    if band:
        s, t = (x, ay-EDGE) if ay>ax else (y, ax-EDGE)
        code = 2 if ay>ax else 7
        # Mitered four-way ring. Equivalent edge coordinates on the opposite tile.
        turn = abs(ax-ay)*.7071
        a = (seam(turn)-14*exp(-turn*64)+folded(t-.032)
             -14*exp(-t*52) + folded(t-.188)*.60 - 13*exp((t-.2)*490))
        a += -8 + 6*smooth(t/.05)
    elif y >= B:
        s, t, code = x, abs(y-G), 13 if y<G else 17
        a = (4 if y<G else -3) + folded(t-.274) + .72*folded(.786-ax)
        a -= 31*exp(-t*48)+29*exp(-(EDGE-ax)*49)+29*exp((t-.30)*54)
    elif x < L:
        s, t, code = y, x+EDGE, 19
        a = (-5 + folded(t-.37) + folded(t-.024) - 32*exp(-t*29)
             -26*exp((t-.4)*30) -25*exp((ay-EDGE)*35)-31*exp((y-B)*36))
    else:
        s, t, code = x, y+EDGE, 27
        a = (-6 + folded(t-.028)+folded(.97-t)+folded(x-L-.026)
             +folded(.772-x)-33*exp(-min(t, 1-t, x-L, EDGE-x)*37))
        if well < -.012:
            return (44, 45, 44)
    # Raised standing seams, staggered cross-joints and chemically mottled zinc.
    panel = (s+1.)/.080 if band else (s+.8)/.080
    i = floor(panel+.00001)
    r = ((panel+.5)%1-.5)*.08
    lap = t + h(i,code)*.168
    j = floor(lap/.367)
    q = (lap+.1835)%.367-.1835
    streak = n(s*81,t*5) + .63*n(s*181,t*13)+.52*n(s*32,t*7)
    panel_value = 6*h(i,code)+5*h(i+j*7,code+2)
    tint_shift = 5*h(i,code+1)+2*coarse
    val = (a + panel_value + 7.3*coarse + 4.4*mid + 4*f + 6.3*streak +
           seam(r)*(.98 if not band else .84) + .91*folded(q))
    # Oxide deposits around standing water and shadow lines along the flashings.
    bloom = smooth((.62*coarse+.4*mid-.29*streak-.4)*1.6)
    val -= 11*bloom
    if not band:
        val += .7*folded(well-.026) - 26*exp(-max(0,well)*41)
    dx, dy = abs(x-SX)-SW/2, abs(y-SY)-SD/2
    if dx < .18 and dy < .18:
        d = box_dist(dx, dy)
        val -= 47*exp(-max(0,d)*26)
        val += folded(d-.028)
    rust = 0
    for cx,cy,w,l,_,_,_,_ in STACKS:
        if abs(x-cx)>.34 or abs(y-cy)>.37:
            continue
        d = max(0,box_dist(abs(x-cx)-w/2,abs(y-cy)-l/2))
        val -= (56 + 11*mid + 9*coarse)*exp(-d*20)
        val += .69*folded(d-.042)
        down = cy-y if cy<G else y-cy
        if down > 0:
            leak = exp(-down*6-abs(abs(x-cx)-w*.45)*31)
            val -= leak*(36+16*streak)
            rust += .48*leak
    c = (125+val+tint_shift, 135+val, 143+val-tint_shift)
    c = mix(c, (112,79,55), clamp(rust+.076*bloom))
    # An irregular fire scar fans out uphill from the shattered vent.
    if x < -.12 and y < .18:
        dx, dy = x+.625, y+.368
        scald = min(hypot(dx/.212,dy/.288),
                    hypot((dx+.21*dy)/.111,(dy-.107)/.302)*1.25,
                    .52+hypot((dx-.075)/.198,(dy+.103)/.223))
        burnt = (scald + .16*coarse + .081*mid + .07*streak +
                 .08*n(x*23,y*27)+.028*f)
        c = mix(c, tint((83,65,49), val*.52), .54*smooth((1.32-burnt)*2.4))
        c = mix(c, tint((35,34,32), val*.36+mid*4+f*3),
                .95*smooth((1.14-burnt)*1.7))
    return c


def paint_atlas():
    pixels = array('f',[.35,.36,.35,1.])*(N*N)

    def paint(bounds, paint_fn, *args):
        x0,y0,x1,y1 = bounds
        for y in range(y0-5,y1+5):
            v = clamp((y+.5-y0)/(y1-y0))
            idx = (y*N+x0-5)*4
            for x in range(x0-5,x1+5):
                u = clamp((x+.5-x0)/(x1-x0))
                r,g,b = paint_fn(u, v, *args)
                pixels[idx] = min(229, max(9,r))/255
                pixels[idx+1] = min(226, max(9,g))/255
                pixels[idx+2] = min(219, max(9,b))/255
                idx += 4

    print('Painting the pans, corners and runoff...', flush=True)
    paint(PLAN, zinc)
    print("Painting masonry, glass and smoke...", flush=True)
    for variant in range(2):
        for islands,fn in ((WALL, stone),(COURT, shaft),(FLUE, chimney),(GLASS, panes)):
            paint(islands[variant], fn, variant)
    for key, bounds in DETAIL.items():
        paint(bounds, chip, key)
    image = bpy.data.images.new('Courtyard',width=N,height=N,alpha=False,float_buffer=False)
    image.colorspace_settings.name = 'sRGB'
    image.pixels.foreach_set(pixels)
    image.update()
    image.file_format = 'PNG'
    image.pack()
    return image


def materials(image):
    result = {}
    for name,rough in [('Stone',.93),('Zinc',.88),('Dark',.86),('Iron',.91)]:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        tree = mat.node_tree
        bs = tree.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value = rough
        bs.inputs['Metallic'].default_value = 0.
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = image
        tex.location = (-540, 260)
        tree.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
        result[name] = mat
    return result


# Geometry helpers. UVs belong to corners, so vertices can be shared across
# material changes and texture cuts. A roof shell is stitched before decoration.
UP, DOWN = (0,0,1), (0,0,-1)
NORTH, SOUTH, EAST, WEST = (0,1,0), (0,-1,0), (1,0,0), (-1,0,0)
SQUARE = [(0,0),(1,0),(1,1),(0,1)]


def mapped(island, u, v):
    a,b,c,d = DETAIL[island] if isinstance(island,str) else island
    return ((a+(c-a)*u)/N, (b+(d-b)*v)/N)


def key(p):
    return tuple(round(x,7) for x in p)


class Part:
    def __init__(self, name):
        self.name = name
        self.faces = []

    def face(self, pts, material, island, facing, uv=None):
        pts = [key(p) for p in pts]
        if island == PLAN:
            uv = [((x+1)*.5,(y+1)*.5) for x,y,z in pts]
        elif uv is None:
            uv = SQUARE[:len(pts)]
        coords = [mapped(island, a, b) for a,b in uv]
        assert len(coords)==len(pts)
        from mathutils.geometry import normal
        orientation = normal([Vector(p) for p in pts]).dot(Vector(facing))
        assert abs(orientation) > 1e-6, (pts, facing)
        if orientation < 0:
            pts.reverse()
            coords.reverse()
        self.faces.append((pts,material,coords))

    def stitch(self):
        # Insert vertices at all T-junctions in the stepped roof envelope,
        # then fan only the affected convex polygons to keep flat walls cheap.
        old, self.faces = self.faces, []
        verts = set(p for ps,_,_ in old for p in ps)
        for pts,mat,tex in old:
            loop, uv = [], []
            for i, a in enumerate(pts):
                j = (i+1)%len(pts)
                b = pts[j]
                loop.append(a)
                uv.append(tex[i])
                delta = Vector(b)-Vector(a)
                inner = []
                for p in verts:
                    if p == a or p == b:
                        continue
                    offset = Vector(p)-Vector(a)
                    t = offset.dot(delta)/delta.length_squared
                    if .00001 < t < .99999 and (offset-delta*t).length < 1e-6:
                        inner.append((t,p))
                for t,p in sorted(inner):
                    loop.append(p)
                    uv.append(tuple((1-t)*x+t*y for x,y in zip(tex[i],tex[j])))
            if len(loop)==len(pts):
                self.faces.append((loop,mat,uv))
            else:
                def mean(values):
                    return tuple(sum(col)/len(values) for col in zip(*values))
                centre = key(mean(pts))
                mid = mean(tex)
                for i,p in enumerate(loop):
                    self.faces.append(([centre,loop[i-1],p],mat,[mid,uv[i-1],uv[i]]))
        edges = Counter((pts[i-1],p) for pts,_,_ in self.faces for i,p in enumerate(pts))
        bad = [(a,b) for (a,b),count in edges.items() if count!=1 or edges[b,a]!=1]
        assert not bad, ('Shell is open',bad)

    def make(self, parent, mats):
        vertices, index, faces = [], {}, []
        names = list(dict.fromkeys(mat for _,mat,_ in self.faces))
        for pts,_,_ in self.faces:
            for p in pts:
                if p not in index:
                    index[p] = len(vertices)
                    vertices.append(p)
            faces.append(tuple(index[p] for p in pts))
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(vertices,[],faces)
        mesh.update()
        for name in names:
            mesh.materials.append(mats[name])
        uv = mesh.uv_layers.new(name='Atlas')
        for poly,(_,mat,coords) in zip(mesh.polygons,self.faces):
            poly.material_index = names.index(mat)
            for li,co in zip(poly.loop_indices,coords):
                uv.data[li].uv = co
        assert not mesh.validate(verbose=True)
        obj = bpy.data.objects.new(self.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        mesh.calc_loop_triangles()
        print(self.name, len(mesh.loop_triangles),'triangles before export',flush=True)
        return obj


def rect(x0, x1, y0, y1, z):
    return [(x,y,z(x,y) if callable(z) else z)
            for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]]


def centred(x,y,w,d,z):
    return rect(x-w/2,x+w/2,y-d/2,y+d/2,z)


def sides(part, low, high, mat, island, omit=()):
    for i, direction in enumerate([SOUTH,EAST,NORTH,WEST]):
        if direction in omit:
            continue
        j = (i+1)%4
        part.face([low[i],low[j],high[j],high[i]],mat,island,direction)


def box(part,x,y,w,d,z0,z1,mat,island,top=None,foot=None,omit=()):
    a, b = centred(x,y,w,d,z0), centred(x,y,w,d,z1)
    sides(part,a,b,mat,island,omit)
    part.face(b,mat,top or island,UP)
    if foot:
        part.face(a,mat,foot,DOWN)


def gable(x,y):
    return PEAK - abs(y-G)*(PEAK-EAVE)/.30


def lean(x,y):
    return HIGH + (x+EDGE)*(LOW-HIGH)/(L+EDGE)


def envelope(part):
    foot = rect(-1,1,-1,1,0.)
    outer = rect(-1,1,-1,1,BAND)
    inner = rect(-EDGE,EDGE,-EDGE,EDGE,BAND)
    part.face(foot,'Stone','soffit',DOWN)
    for i,direction in enumerate((SOUTH,EAST,NORTH,WEST)):
        j = (i+1)%4
        part.face([foot[i],foot[j],outer[j],outer[i]],'Stone',WALL[i%2],direction)
        part.face([outer[i],outer[j],inner[j],inner[i]],'Zinc',PLAN,UP)

    def top(x0,x1,y0,y1,z):
        part.face(rect(x0,x1,y0,y1,z),'Zinc',PLAN,UP)

    top(-EDGE,EDGE,B,G,gable)
    top(-EDGE,EDGE,G,EDGE,gable)
    top(-EDGE,L,-EDGE,B,lean)
    top(L,EDGE,-EDGE,F,DECK)
    top(R,EDGE,F,B,DECK)

    def reveal(p,q,base,high,direction,paint='flashing'):
        # A vertical return, split if the sloping roof passes through band height.
        z0,z1 = base if isinstance(base,tuple) else (base,base)
        z2,z3 = high if isinstance(high,tuple) else (high,high)
        a,b = z2-z0,z3-z1
        if a*b < -1e-10:
            t = a/(a-b)
            m = tuple(x+(y-x)*t for x,y in zip(p,q))
            z = z0+(z1-z0)*t
            reveal(p,m,(z0,z),(z2,z),direction,paint)
            reveal(m,q,(z,z1),(z,z3),direction,paint)
            return
        pts = [(*p,z0),(*q,z1),(*q,z3),(*p,z2)]
        indices = [0,1,2,3]
        if abs(a)<1e-6:
            indices.pop()
        if abs(b)<1e-6:
            indices.remove(2)
        facing = direction if a+b>0 else tuple(-k for k in direction)
        mat = 'Stone' if paint in COURT else 'Zinc'
        part.face([pts[i] for i in indices],mat,paint,facing,[SQUARE[i] for i in indices])

    reveal((-.8,-.8),(L,-.8),(HIGH,LOW),BAND,NORTH)
    reveal((L,-.8),(.8,-.8),DECK,BAND,NORTH)
    reveal((-.8,-.8),(-.8,B),HIGH,BAND,EAST)
    reveal((.8,-.8),(.8,B),DECK,BAND,WEST)
    for x,normal in ((-.8,EAST),(.8,WEST)):
        reveal((x,B),(x,G),(EAVE,PEAK),BAND,normal)
        reveal((x,G),(x,.8),(PEAK,EAVE),BAND,normal)
    reveal((-.8,.8),(.8,.8),EAVE,BAND,SOUTH)
    reveal((-.8,B),(L,B),EAVE,(HIGH,LOW),NORTH)
    reveal((R,B),(.8,B),EAVE,DECK,NORTH)
    reveal((L,-.8),(L,F),LOW,DECK,WEST)
    # The light court is open only at its top. Each wall meets its own eave.
    reveal((L,F),(R,F),1.,DECK,NORTH,COURT[0])
    reveal((L,B),(R,B),1.,EAVE,SOUTH,COURT[0])
    reveal((L,F),(L,B),1.,LOW,EAST,COURT[1])
    reveal((R,F),(R,B),1.,DECK,WEST,COURT[1])
    part.face(rect(L,R,F,B,1.),'Dark','pit',UP)
    part.stitch()


def roof_metal(part):
    # Folded roll with sloped skirts and a maximum height of 2.500.
    profile = [(-.028,-.026),(-.024,-.011),(-.012,-.003),(-.009,.011),
               (.0,.015),(.009,.011),(.012,-.003),(.024,-.011),(.028,-.026)]
    def end(x):
        return [(x,G+dy,PEAK+dz) for dy,dz in profile]
    a,b = end(-.7997),end(.7997)
    for i in range(len(profile)-1):
        island = 'fold' if i in (3,4) else 'flashing' if i in (2,5) else 'lead'
        part.face([a[i],b[i],b[i+1],a[i+1]],'Zinc',island,UP)
    for pts,facing in ((a,WEST),(b,EAST)):
        for tri in ((0,1,2),(2,3,4),(2,4,6),(4,5,6),(6,7,8),(0,2,6),(0,6,8)):
            part.face([pts[i] for i in tri],'Zinc','flashing',facing)
    # Narrow lap bands cover the joins between lengths of ridge roll.
    for x in (-.397, .003, .403):
        for i in (2,3,4,5):
            def wrapped(j,u):
                y,z = profile[j]
                return (x+u,G+y*1.17,PEAK+min(.015,z+.0022))
            part.face([wrapped(i,-.009),wrapped(i,.009),wrapped(i+1,.009),wrapped(i+1,-.009)],
                      'Zinc','lead',UP)
    # Gutter rails along the low edges of the two pitches.
    for y in (.211,.789):
        box(part,0,y,1.599,.019,EAVE-.002,EAVE+.023,'Zinc','gutter','flashing')
    # Copings border the open shaft. All four drains end on the roof side.
    box(part,L-.011,(F+B)/2,.022,B-F+.026,LOW-.001,LOW+.015,'Zinc','lead','fold')
    box(part,R+.012,(F+B)/2,.024,B-F,DECK-.004,DECK+.016,'Zinc','lead','fold',omit=(SOUTH,))
    box(part,(L+R+.024)/2,F-.012,R-L+.024,.024,DECK-.004,DECK+.016,'Zinc','lead','fold')
    box(part,L+.008,(F-.824)/2,.016,F+.776,DECK-.004,DECK+.009,'Zinc','lead','flashing',omit=(NORTH,))
    box(part,(R+.824)/2,B-.009,.776-R,.018,DECK-.004,DECK+.010,'Zinc','lead','flashing',omit=(WEST,))


def lantern(part):
    # Low glazed saddle light above a stairwell. The ten raised glazing bars
    # cross the two rakes, and the fractured panes are painted behind them.
    e, apex = 2.363, 2.469
    w,d = SW-.027, SD-.026
    x0, x1, y0, y1 = SX-w/2,SX+w/2,SY-d/2,SY+d/2
    box(part,SX,SY,SW,SD,DECK-.004,DECK+.026,'Stone','skirt','mortar')
    box(part,SX,SY,SW+.004,SD+.004,DECK+.026,DECK+.038,'Zinc','lead','flashing','soffit')
    sides(part,centred(SX,SY,w,d,DECK+.038),centred(SX,SY,w,d,e),'Iron','iron')
    for y,normal in [(y0,SOUTH),(y1,NORTH)]:
        part.face([(x0,y,e),(x1,y,e),(SX,y,apex)],'Dark','gutter',normal,
                  [(0,0),(1,0),(.5,1)])
        box(part,SX,y,.011,.009,e-.005,apex,'Iron','iron')
    for side,x in enumerate((x0,x1)):
        pts = [(x,y0,e),(x,y1,e),(SX,y1,apex),(SX,y0,apex)]
        part.face(pts,'Dark',GLASS[side],UP)
        for i in range(5):
            y = y0 + i*d/4
            def pitch(xx,yy):
                return apex-abs(xx-SX)*2*(apex-e)/w
            box(part,(x+SX)/2,y,w/2,.010,
                lambda xx,yy:pitch(xx,yy)-.005,lambda xx,yy:pitch(xx,yy)+.006,
                'Iron','iron','bar',omit=(EAST if side==0 else WEST,))
        box(part,(x+SX)/2,SY,.009,d,(e+apex)*.5-.005,(e+apex)*.5+.005,
            'Iron','iron','bar')
        box(part,x,SY,.012,d+.010,e-.010,e+.007,'Iron','iron','bar')
    box(part,SX,SY,.018,d+.014,apex-.007,apex+.012,'Zinc','lead','fold')


def clay_pot(part,x,y,z,r,height,style):
    # A flared ochre chimney pot with an overhanging lip and black throat.
    count = 7
    def ring(radius,level):
        return [(x+r*radius*cos((j+.5)*2*pi/count),y+r*radius*sin((j+.5)*2*pi/count),
                 z+height*level) for j in range(count)]
    foot, neck, rim, top, opening = [ring(rad,lev) for rad,lev in
                                     ((1.,-.035),(.83,.73),(1.06,.79),(1.04,1.),(.69,1.))]
    for i in range(count):
        j = (i+1)%count
        direction = (cos((i+1)*2*pi/count),sin((i+1)*2*pi/count),0)
        for start,end,paint in ((foot,neck,style),(neck,rim,'burnt'),(rim,top,'lip')):
            part.face([start[i],start[j],end[j],end[i]],'Stone',paint,direction)
        part.face([top[i],top[j],opening[j],opening[i]],'Stone','clay',UP)
    for i in range(1,count-1):
        part.face([opening[0],opening[i],opening[i+1]],'Dark','mouth',UP)


def broken(part,x,y,w,d,z,base):
    # The north end retains its cap and one pot. The other two flues have
    # sheared off obliquely, with a stepped masonry edge and dark rubble below.
    y0,y1,y2,y3 = y-d/2, y-.024, y+.025, y+d/2
    a,b = x-w/2,x+w/2
    course = [(y0,z-.124,z-.134),(y1,z-.104,z-.134),
              (y1,z-.079,z-.088),(y2,z-.064,z-.071),
              (y2,z-.022,z-.022),(y3,z-.022,z-.022)]
    for side,xx,facing in [(1,a,WEST),(2,b,EAST)]:
        for i in (0,2,4):
            p,q = course[i],course[i+1]
            pts = [(xx,p[0],base),(xx,q[0],base),(xx,q[0],q[side]),(xx,p[0],p[side])]
            uv = [((yy-y0)/d,(zz-base)/(z-base)) for _,yy,zz in pts]
            part.face(pts,'Stone',FLUE[1],facing,uv)
    for i,(yy,zl,zr) in enumerate(course):
        if i in (0,5):
            part.face([(a,yy,base),(b,yy,base),(b,yy,zr),(a,yy,zl)],
                      'Stone',FLUE[1],SOUTH if i==0 else NORTH)
        if i:
            py,pl,pr = course[i-1]
            facing = SOUTH if yy==py else UP
            part.face([(a,py,pl),(b,py,pr),(b,yy,zr),(a,yy,zl)],
                      'Stone','brick' if yy==py else 'ash',facing)
    box(part,x,(y2+y3)*.5,w+.019,y3-y2+.012,z-.022,z,'Stone','cap','crown','ash')
    clay_pot(part,x-.011,(y2+y3)*.5,z,.022,.072,'burnt')
    for xx,yy,zz,ww,dd in [(-.034,-.065,-.121,.046,.044),(.024,-.015,-.078,.050,.021),
                           (-.040,.006,-.070,.038,.034)]:
        box(part,x+xx,y+yy,ww,dd,z+zz-.021,z+zz+.016,'Stone','brick','spall')


def fragments(part):
    # Fallen brick and capstone chips, lying on the actual pitch of the lean-to.
    for i,(px,py,ww,dd,ang) in enumerate([
        (-.722,-.477,.042,.023,.42),(-.479,-.387,.028,.047,-.36),
        (-.537,-.498,.053,.029,-.58),(-.451,-.464,.022,.027,.36),
        (-.554,-.184,.028,.042,1.1),(-.606,-.530,.033,.017,.62),
        (-.497,-.291,.023,.028,.2)]):
        lo,hi = [],[]
        for j,(u,v) in enumerate(SQUARE):
            u = (u-.5)*ww
            v = (v-.5)*dd
            xx,yy = px+cos(ang)*u-sin(ang)*v,py+sin(ang)*u+cos(ang)*v
            z0 = lean(xx,yy)
            lo.append((xx,yy,z0-.002))
            hi.append((xx,yy,z0+.014+.006*h(i,j)))
        paint = 'brick' if i%3!=1 else 'spall'
        part.face(hi,'Stone',paint,UP)
        for j in range(4):
            part.face([lo[j-1],lo[j],hi[j],hi[j-1]],'Stone','ash' if i%2 else paint,
                      (lo[j][0]+lo[j-1][0]-2*px,lo[j][1]+lo[j-1][1]-2*py,0))
    # A length of clay flue on its side. Its axis is tangent to the lean-to.
    normal = Vector(((HIGH-LOW)/(L+EDGE),0,1)).normalized()
    axis = Vector((.57,-.82,-.57*(HIGH-LOW)/(L+EDGE))).normalized()
    lateral = axis.cross(normal)
    cx,cy = -.519,-.577
    origin = Vector((cx,cy,lean(cx,cy))) + normal*.018
    rays = [normal*cos(j*pi/3)+lateral*sin(j*pi/3) for j in range(6)]
    def ring(t,r):
        return [tuple(origin+axis*t+v*r) for v in rays]
    end,neck,rim,inside = ring(-.036,.018),ring(.025,.018),ring(.038,.023),ring(.038,.015)
    for j in range(6):
        for a,b,paint,direction in ((end,neck,'clay',rays[j]),(neck,rim,'burnt',rays[j]),
                                    (rim,inside,'lip',axis)):
            part.face([a[j-1],a[j],b[j],b[j-1]],'Stone',paint,direction)
    for j in range(1,5):
        for row,direction in ((end,-axis),(inside,axis)):
            part.face([row[0],row[j],row[j+1]],'Dark','mouth',direction)


def stacks(part):
    for k,(x,y,w,d,z,count,variant,axis) in enumerate(STACKS):
        pitch = gable if y>B else lean if x<L else lambda _x,_y:DECK
        # A fitted zinc apron follows each slope and returns up the stack.
        base = max(q[2] for q in centred(x,y,w,d,pitch))+.036
        foot = centred(x,y,w+.058,d+.058,lambda xx,yy:pitch(xx,yy)-.003)
        lip = centred(x,y,w+.008,d+.008,lambda xx,yy:pitch(xx,yy)+.020)
        shoulder = centred(x,y,w+.008,d+.008,base)
        sides(part,foot,lip,'Zinc','flashing')
        sides(part,lip,shoulder,'Zinc','lead')
        part.face(shoulder,'Zinc','soffit',UP)
        if axis=='broken':
            broken(part,x,y,w,d,z,base)
            continue
        low,high = centred(x,y,w,d,base),centred(x,y,w,d,z-.037)
        for j,direction in enumerate((SOUTH,EAST,NORTH,WEST)):
            q = (j+1)%4
            # Stagger the exposed-brick areas from face to face.
            u0,u1 = (.06,.95) if (j+k)%2 else (.97,.03)
            v0 = (.14,.0,.23,.13)[(j+k)%4]
            part.face([low[j],low[q],high[q],high[j]],'Stone',FLUE[variant],direction,
                      [(u0,v0),(u1,v0),(u1,1.),(u0,1.)])
        box(part,x,y,w+.008,d+.008,z-.037,z-.024,'Stone','ash','crown','ash')
        box(part,x,y,min(.20,w+.024),min(.20,d+.024),z-.024,z,'Stone','cap','crown','ash')
        spacing = max(w,d)/count
        for i in range(count):
            a = (i-(count-1)/2)*spacing
            xx,yy = (x+a,y) if axis=='x' else (x,y+a)
            height = (.098,.077,.089,.082)[(k+i)%4]
            clay_pot(part,xx,yy,z,min(spacing*.382,.026),height,
                     'burnt' if (i+2*k)%3==1 else 'clay')


def export():
    scene = bpy.context.scene
    scene.unit_settings.system = 'NONE'
    scene.unit_settings.scale_length = 1.
    root = bpy.data.objects.new(ROOT,None)
    scene.collection.objects.link(root)
    root.empty_display_size = .15
    roof,chim,chips = Part('Roofs'),Part('Chimneys'),Part('Debris')
    envelope(roof)
    roof_metal(roof)
    lantern(roof)
    stacks(chim)
    fragments(chips)
    atlas = paint_atlas()
    mats = materials(atlas)
    for obj in (roof,chim,chips):
        obj.make(root,mats)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(
        filepath=str(GLB),check_existing=False,export_format='GLB',
        export_yup=True,export_apply=True,export_normals=True,export_texcoords=True,
        export_materials='EXPORT',export_keep_originals=False,
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_cameras=False,export_lights=False,export_animations=False,
        export_skins=False,export_morph=False,export_extras=False,
        export_vertex_color='NONE',export_draco_mesh_compression_enable=False,
    )
    print('Exported', GLB.name, GLB.stat().st_size, 'bytes',flush=True)


def inspect_glb():
    raw = GLB.read_bytes()
    magic,ver,size,jslen,kind = struct.unpack_from('<4sIII4s',raw)
    assert (magic,ver,size,kind)==(b'glTF',2,len(raw),b'JSON')
    content = json.loads(raw[20:20+jslen])
    assert len(raw) < 1_500_000
    assert not any(content.get(k) for k in ('cameras','animations','skins'))
    assert not any('KHR_lights_punctual' in obj.get('extensions',{}) for obj in content['nodes'])
    assert len(content['images'])==1
    assert len(content['buffers'])==1 and 'uri' not in content['buffers'][0]
    for im in content['images']:
        assert 'bufferView' in im and 'uri' not in im and im['mimeType']=='image/jpeg', im
        view = content['bufferViews'][im['bufferView']]
        assert view['buffer']==0
        start = jslen+28+view.get('byteOffset',0)
        jpeg = raw[start:start+view['byteLength']]
        assert jpeg.startswith(b'\xff\xd8') and jpeg.endswith(b'\xff\xd9')
        print('Embedded image',im,'size', len(jpeg),'bytes, no URI',flush=True)
    for m in content['materials']:
        p = m['pbrMetallicRoughness']
        assert p['metallicFactor']==0 and .849 <= p['roughnessFactor'] <= .951
        assert 'normalTexture' not in m and 'metallicRoughnessTexture' not in p
        tex = p['baseColorTexture']
        assert tex.get('texCoord',0)==0 and content['textures'][tex['index']]['source']==0
    assert all('TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
               for m in content['meshes'] for p in m['primitives'])
    return size


def clipped_area(points,axis,sign):
    # Exact area in each of the four full-width edge strips, corners included.
    clipped = []
    for i,b in enumerate(points):
        a = points[i-1]
        da,db = a[axis]*sign-EDGE, b[axis]*sign-EDGE
        if (da>0)!=(db>0):
            clipped.append(a+(b-a)*(da/(da-db)))
        if db>0:
            clipped.append(b)
    return abs(sum(v.x*clipped[i-1].y-v.y*clipped[i-1].x for i,v in enumerate(clipped)))*.5


def verify():
    size = inspect_glb()
    bpy.ops.import_scene.gltf(filepath=str(GLB),import_pack_images=True)
    scene = bpy.context.scene
    objs = sorted(scene.objects,key=lambda obj:obj.name)
    assert {o.name for o in objs} == {ROOT,'Roofs','Chimneys','Debris'}
    root = scene.objects[ROOT]
    assert root.type=='EMPTY' and not root.parent
    assert all(abs(root.matrix_world[i][j]-(i==j))<1e-6 for i in range(4) for j in range(4))
    counts,positions,materials_used = {},[],set()
    images = set()
    edges = [(0,-1),(0,1),(1,-1),(1,1)]
    areas = [0.]*4
    for obj in objs:
        print('Object',obj.name,'parent',obj.parent.name if obj.parent else None)
        if obj==root:
            continue
        assert obj.parent==root and obj.type=='MESH'
        mesh = obj.data
        mesh.calc_loop_triangles()
        counts[obj.name] = len(mesh.loop_triangles)
        pos = [obj.matrix_world @ v.co for v in mesh.vertices]
        positions += pos
        assert len(mesh.uv_layers)==1
        for mat in mesh.materials:
            materials_used.add(mat.name)
            images.update(node.image for node in mat.node_tree.nodes if node.type=='TEX_IMAGE')
        for tri in mesh.loop_triangles:
            pts = [pos[i] for i in tri.vertices]
            assert tri.area>1e-10
            if all(abs(v.z-BAND)<.00001 for v in pts):
                assert obj.name=='Roofs' and tri.normal.z>.999
                assert mesh.materials[tri.material_index].name=='Zinc'
                for k,(axis,sign) in enumerate(edges):
                    areas[k] += clipped_area(pts,axis,sign)
            elif not all(abs(v.z)<.00001 for v in pts):
                # Only the outside walls can extend past the ring's inner edge.
                if any(max(abs(v.x),abs(v.y))>EDGE+.00001 for v in pts):
                    assert any(all(abs(v[axis]-sign)<1e-5 for v in pts) for axis,sign in edges)
                    assert max(v.z for v in pts) < BAND+.00001
    total = sum(counts.values())
    bounds = [(round(min(p[i] for p in positions),6),round(max(p[i] for p in positions),6))
              for i in range(3)]
    names = ', '.join(sorted(materials_used))
    print('Triangles after import',counts,'total',total)
    print('Blender bounds X, Y, Z',bounds)
    print('Materials',names)
    print('Size',size,'bytes')
    print('Flat zinc at 2.40, area on -X, +X, -Y, +Y',areas,flush=True)
    assert total<=1500
    assert bounds[:2]==[(-1.,1.),(-1.,1.)] and bounds[2][0]==0 and bounds[2][1]<=2.80
    assert all(abs(a-.4)<.00001 for a in areas)
    assert materials_used=={'Dark','Iron','Stone','Zinc'}
    assert len(images)==1 and tuple(next(iter(images)).size)==(N,N)
    NOTES.write_text(f"""# Paris block interior · roof fill

`roof-fill.glb` was re-imported into a fresh Blender {bpy.app.version_string} process. All figures below come from this file.

| Object | Parent | Triangles |
| --- | --- | ---: |
| `Paris_RoofFill` | None, root empty | 0 |
| `Roofs` | `Paris_RoofFill` | {counts['Roofs']:,} |
| `Chimneys` | `Paris_RoofFill` | {counts['Chimneys']:,} |
| `Debris` | `Paris_RoofFill` | {counts['Debris']:,} |
| **Total** | | **{total:,}** |

- File size is **{size:,} bytes** ({size/1024:.1f} KiB).
- Blender bounds in tiles are X [−1, 1], Y [−1, 1], Z [0, {bounds[2][1]:.3f}]. The root is at street level at (0, 0, 0) with identity rotation and unit scale. Export uses glTF +Y up.
- Each of the four 2.00 × 0.20 edge strips measures 0.400 square tiles of horizontal Zinc at Z = 2.40, including its corners. The walls run down to Z = 0. All higher geometry stays within the inner 1.60 × 1.60 square.
- Materials are {names}. All four use the same UV set and one 1024 × 1024 sRGB JPEG at quality 88. The GLB has one image in a binary bufferView with no URI. Roughness is 0.86–0.93 and metallic is zero. There are no other maps, lights, cameras or animation in the GLB.

The 0.46 × 0.46 court ends at Z = 1.00. A pitched roof, a lean-to and a flat stairwell roof surround it. Five stacks include one broken stack on the scorched roof. Seven fallen brick and capstone fragments and a dislodged clay pot are grouped under `Debris`.

## Scope and limitations

There is no street elevation by design. The standing seams, court windows and missing glass are painted on opaque surfaces to save triangles. The shaft, roof slopes, lantern bars, flared pots and stepped break are modeled. Each pot has a dark disk within its rim. The ground and overcast lighting appear only in the preview.

Rebuild in this directory with `/opt/homebrew/bin/blender -b --factory-startup --python build_roof_fill.py`. The script launches a second background Blender to check the exported file and render the imported meshes.
""",encoding='utf-8')


def preview():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 3
    scene.cycles.seed = 14
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1400
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.filepath = str(PREVIEW)
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = 0.
    world = bpy.data.worlds.new('Cloud')
    world.use_nodes = True
    sky = world.node_tree.nodes.get('Background')
    sky.inputs['Color'].default_value = (.76,.83,.96,1.)
    sky.inputs['Strength'].default_value = .52
    scene.world = world

    # A rough asphalt plane for the contact shadow. Never included in the GLB.
    bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,-.001))
    ground = bpy.context.object
    ground.name = 'Preview ground'
    mat = bpy.data.materials.new('Preview asphalt')
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = .97
    bs.inputs['Specular IOR Level'].default_value = .12
    coord = tree.nodes.new('ShaderNodeTexCoord')
    def noise(scale,detail):
        node = tree.nodes.new('ShaderNodeTexNoise')
        node.inputs['Scale'].default_value = scale
        node.inputs['Detail'].default_value = detail
        tree.links.new(coord.outputs['Object'],node.inputs['Vector'])
        return node.outputs['Fac']
    dust,wear = noise(132,2),noise(2.,5)
    blend = tree.nodes.new('ShaderNodeMixRGB')
    blend.inputs[0].default_value = .39
    tree.links.new(dust,blend.inputs[1])
    tree.links.new(wear,blend.inputs[2])
    shade = tree.nodes.new('ShaderNodeValToRGB')
    dark,light = shade.color_ramp.elements
    dark.position, dark.color = .17,(.048,.055,.063,1.)
    light.position,light.color = .83,(.157,.169,.180,1.)
    tree.links.new(blend.outputs[0],shade.inputs[0])
    tree.links.new(shade.outputs[0],bs.inputs['Base Color'])
    ground.data.materials.append(mat)

    def aim(obj,at):
        obj.rotation_euler = (Vector(at)-obj.location).to_track_quat('-Z','Y').to_euler()

    def overcast(name,coords,power,size,colour):
        light = bpy.data.lights.new(name,'AREA')
        light.shape, light.size, light.energy, light.color = 'DISK',size,power,colour
        obj = bpy.data.objects.new(name,light)
        scene.collection.objects.link(obj)
        obj.location = coords
        aim(obj,(0.,0.,1.35))

    overcast('West cloud',(-3.6,-3.3,7.4),420,4.3,(1.,.943,.86))
    overcast('North sky',(2.7,4.2,6.6),225,4.6,(.82,.89,1.))
    camera = bpy.data.cameras.new('Survey')
    camera.type = 'ORTHO'
    camera.ortho_scale = 4.30
    observer = bpy.data.objects.new('Survey',camera)
    scene.collection.objects.link(observer)
    target = Vector((0,0,1.22))
    azimuth,altitude = radians(28),radians(50)
    observer.location = target+Vector((sin(azimuth),-cos(azimuth),tan(altitude)))*7
    aim(observer,target)
    scene.camera = observer
    print('Rendering the imported model at 50 degrees...',flush=True)
    bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if '--check-import' in sys.argv:
        verify()
        preview()
    else:
        export()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--check-import'],
                       cwd=HERE,check=True)
