"""Build the Paris island crossing. Run with blender -b --factory-startup --python build_bridge_arches_short.py.
Append -- --verify to inspect an existing export in an otherwise empty Blender.
All coordinates below are in tiles, in Blender axes.
"""
import bpy
import math
from math import pi, sin, cos, sqrt, exp, atan2, hypot, floor, ceil
from mathutils import Vector, noise
from array import array
from pathlib import Path
import json
import struct
import sys
import subprocess
import random

HERE = Path(__file__).resolve().parent
STEM = 'bridge-arches-short'
GLB = HERE / (STEM + '.glb')
NOTES = HERE / 'NOTES.md'
ROOT = 'Paris_BridgeArchesShort'
SIZE = 1024
GUTTER = 4
SIGNS = (-1, 1)
rng = random.Random(617)
noise.seed_set(75)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'NONE'


# Each chart is an unwrapped surface, measured in tiles. Repeated architectural
# elements share corresponding UVs. Grime and damage get their own charts.
charts = {}


class Chart:
    def __init__(self, name, w, h, paint, scale=1):
        charts[name] = self
        self.name, self.w, self.h = name, w, h
        self.paint, self.scale = paint, scale

    def uv(self, u, v):
        a = GUTTER + .5 + (self.nx-1)*u/self.w
        b = GUTTER + .5 + (self.ny-1)*v/self.h
        if self.flip:
            a, b = b, a
        return (self.x+a)/SIZE, (self.y+b)/SIZE


def pack_atlas():
    # Best short side fit, splitting every free rectangle that was touched.
    for density in range(104, 38, -1):
        free = [(0, 0, SIZE, SIZE)]
        for c in charts.values():
            c.nx, c.ny = [max(5, ceil(t*density*c.scale)+1) for t in (c.w, c.h)]
        for c in sorted(charts.values(), key=lambda k: -max(k.nx, k.ny)):
            w, h = c.nx+2*GUTTER, c.ny+2*GUTTER
            fits = []
            for x, y, a, b in free:
                for flag, p, q in [(False, w, h), (True, h, w)]:
                    if p <= a and q <= b:
                        fits.append((min(a-p, b-q), max(a-p, b-q), y, x, p, q, flag))
            if not fits:
                break
            _, _, Y, X, W, H, c.flip = min(fits)
            c.x, c.y = X, Y
            split = []
            for x, y, a, b in free:
                if x >= X+W or y >= Y+H or x+a <= X or y+b <= Y:
                    split.append((x, y, a, b))
                    continue
                if x < X:
                    split.append((x, y, X-x, b))
                if y < Y:
                    split.append((x, y, a, Y-y))
                if x+a > X+W:
                    split.append((X+W, y, x+a-X-W, b))
                if y+b > Y+H:
                    split.append((x, Y+H, a, y+b-Y-H))
            free = [(x, y, a, b) for x, y, a, b in set(split)
                    if not any(l <= x and t <= y and l+w >= x+a and t+h >= y+b
                               and w*h > a*b for l, t, w, h in split)]
        else:
            print('Packed', len(charts), 'charts at', density, 'texels/tile', flush=True)
            return
    raise RuntimeError('UV atlas overflow')


def bake():
    # CPU bake in sRGB. Pixel centres land at the edges of the charts and
    # padding extends the colour of the last sample on all four sides.
    pixels = array('f', [.32, .32, .30, 1]) * (SIZE*SIZE)
    for c in charts.values():
        for j in range(-GUTTER, c.ny+GUTTER):
            v = min(1, max(0, j/(c.ny-1))) * c.h
            for i in range(-GUTTER, c.nx+GUTTER):
                u = min(1, max(0, i/(c.nx-1))) * c.w
                a, b = (j, i) if c.flip else (i, j)
                k = 4*((c.y+GUTTER+b)*SIZE+c.x+GUTTER+a)
                r, g, blue = c.paint(u, v)
                pixels[k] = min(1., max(0., r/255))
                pixels[k+1] = min(1., max(0., g/255))
                pixels[k+2] = min(1., max(0., blue/255))
    temp = HERE / ('.' + STEM + '.jpg')
    im = bpy.data.images.new('River masonry', width=SIZE, height=SIZE, alpha=False)
    im.pixels.foreach_set(pixels)
    im.update()
    im.filepath_raw = str(temp)
    im.file_format = 'JPEG'
    im.save(quality=88)
    bpy.data.images.remove(im)
    im = bpy.data.images.load(str(temp), check_existing=False)
    im.name = 'Paris limestone and iron'
    im.pack()
    temp.unlink()
    return im


# Pigments are specified in display RGB. All texture calculations and the
# damage masks run only at build time. No shader effects are needed in game.
def grain(x, y, seed=1.23):
    return noise.noise((x, y, seed), noise_basis='PERLIN_NEW')


def randcell(i, j=0):
    return (sin(i*97.37+j*151.61+73.1)*7298.273) % 1 - .5


def mix(a, b, t):
    t = min(1., max(0., t))
    return (a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, a[2]+(b[2]-a[2])*t)


def tint(a, t):
    return a[0]*t, a[1]*t, a[2]*t


def sat(t):
    return min(1., max(0., t))


def edge(t, w):
    return max(0, 1-abs(t)/w)


def seam(t, spacing):
    return abs((t+spacing*.5) % spacing - spacing*.5)


def cut(d, rough, scale=1.):
    # A narrow saw line in a broader, worn arris.
    d = abs(d + .006*rough)*scale
    return 1.0 - .32*edge(d, .014) - .16*edge(d, .034) + .029*edge(d-.023, .013)


def stone_detail(x, y):
    return grain(x*8, y*8, 3.79)*.071 + grain(x*32, y*35)*.065 + grain(x*67, y*73)*.042


def mortar(x, y, pitch=.5, course=.35):
    row = floor(y/course)
    u = x+pitch*.5*(row % 2)
    return min(seam(y, course), seam(u, pitch)), randcell(floor(u/pitch), row)


def spall(rgb, u, v, size):
    # Fractured dark centre, exposed facets and short hairline cracks.
    if abs(u) > size*2 or abs(v) > size*2:
        return rgb
    a, r = atan2(v, u), hypot(u, v)/size
    n = grain(u*46, v*46)
    d = r + .18*sin(5*a+.2) + .09*sin(9*a) + .36*n
    smoke = .4*sat(1-r*.58+.2*n)
    rgb = mix(rgb, (53, 50, 43), smoke)
    if d < .94:
        rim = .85 + .16*sin(a) + .17*n
        p = mix((53, 50, 46), (186, 166, 136), sat((d-.14)*1.65))
        return mix(rgb, tint(p, rim), sat((.94-d)*7))
    crack = edge(sin(a*4+.4+n*.35), .19) * sat(1.9-r)
    return tint(rgb, 1-.48*crack)


def water_stain(col, x, depth, joint):
    ripple = .038*grain(x*14, depth*10)+.015*grain(x*54, depth*35)
    flood = sat((depth+ripple-4.23)/.26)*.4+sat((depth-4.38)/.85)*.34
    col = mix(col, (92, 95, 79), flood)
    col = mix(col, (79, 85, 72), sat((depth-5.18+ripple)*15))
    moss = sat((depth-4.36)*2)*edge(joint, .037)*sat(.52+grain(x*9, depth*30)*2.2)
    return mix(col, (94, 107, 69), moss)


def wall(u, depth, mode='quay'):
    # A tile of quay is periodic, including stain noise on the vertical seam.
    d, bv = mortar(u, depth)
    if mode == 'quay':
        u = min(u % 1, 1-u % 1)
    n = grain(u*3.3, depth*2.7)
    fine = grain(u*40, depth*42)
    runoff = sat(.46+grain(u*16, depth*1.6, 6.21))
    drip = sat(.44+grain(u*45, depth*.94, 7.34))
    f = .97 - .046*depth + .125*bv + stone_detail(u, depth) + .095*n
    f -= (.21*runoff**2 + .11*drip**3) * (.5+.5*exp(-abs(depth-.3)))
    f -= .24*edge(depth-.35, .28) + .14*edge(depth, .7)
    if mode.startswith('pier'):
        f -= .20*edge(depth-.635,.23) + .2*edge(depth-4.86,.16)
        f -= .25*edge(u-.674, .13)
    if mode.startswith('arch'):
        f -= .17*edge(depth, .63)
        # Dust in the reveal around the band of arch stones.
        q = abs((u-1.505)/1.055)
        h = max(0., (2.6-depth)*.5)
        r = sqrt(q*q+h**(2/.78))
        f -= .22*edge(r-1.16,.15)
    col = water_stain((214, 203, 177), u, depth, d)
    col = tint(col, f*cut(d, fine))
    if mode == 'arch_burnt':
        t = (1.32-depth)
        width = .39+.20*t
        x = u-1.68+.20*t+.095*n
        ash = sat(.99-(x/width)**2*.5+.32*n+.14*fine-.12*drip)
        col = mix(col, tint((52, 49, 44), 1+n*.45), ash*.93*sat(1.66-depth))
        for cx, cy, rad in [(2.218,.655,.156), (2.353,.82,.068), (2.06,.553,.052), (2.29,.515,.046)]:
            col = spall(col, u-cx, cy-depth, rad)
    if mode == 'pier_hit':
        for cx, cy, rad in [(.32,1.04,.16), (.45,.87,.055), (.13,1.18,.058)]:
            col = spall(col, u-cx, cy-depth, rad)
    return col


def pavement(x, y):
    d, bv = mortar(y, x, .5, .29)
    if x < .13:
        d = min(.13-x, seam(y, .5))
        bv = .44 + randcell(floor(y*2))*.75
    g = grain(x*37, y*40)
    t = 1.02+.22*bv+stone_detail(x, y)+grain(x*4, y*4)*.08
    t -= .26*edge(x-.36, .14) + .2*edge(x, .055)
    if x > .36:
        t += .09
    return tint((120, 115, 105), t*cut(d, g, .92))


# Short, discontinuous fractures, baked into the wearing course. Storing
# nearby segments in a grid keeps the rasterizer independent of path count.
cracks = {}
def fracture(x, y, angle, steps, thickness):
    for i in range(steps):
        a = angle + rng.uniform(-.88, .88)
        length = rng.uniform(.04,.16)
        dx, dy = length*cos(a), length*sin(a)
        for ix in range(floor((min(x, x+dx)-.04)*4), floor((max(x,x+dx)+.04)*4)+1):
            for iy in range(floor((min(y, y+dy)-.04)*4), floor((max(y,y+dy)+.04)*4)+1):
                cracks.setdefault((ix,iy), []).append((x,y,dx,dy,1/(length*length),thickness))
        x, y = x+dx, y+dy
        angle += rng.uniform(-.32,.32)
        if thickness > .6 and i in (4,10):
            fracture(x,y,angle+rng.choice(SIGNS)*1.03,7,.5)


for location in [(-1.83,-2.22,.38,14,.77),(-.4,1.28,2.2,9,.43),(1.82,.37,-2.55,20,.85),
                 (1.81,2.73,3.14,8,.36),(-1.8,-.4,-.3,6,.61)]:
    fracture(*location)


def road(u, v):
    x, y = u-2, v-3.5
    d = 2-abs(x)
    # At the street boundary, the asphalt and gutters end on the same sample.
    coord = min(v,7-v)
    a = sat(coord*10)
    if d < .184:
        row = int(d>.092)
        s = y+.083333*row
        line = min(seam(s, 1/6), seam(d, .092))
        f = .93+.25*randcell(floor(s*6), row) + stone_detail(x, coord)
        f -= .19*edge(d,.08)
        return tint((109,104,95), f*cut(line, grain(x*28,coord*32), 1.24))
    macro = grain(2*x,y*1.32,5.08)
    grit = grain(x*56, y*53)
    t = .975 + (.14*macro+.09*grain(x*11,y*11)+.19*grit+.1*grain(x*92,y*96))*a
    t -= .32*edge(d-.184,.046)+.22*edge(d-.184,.32)
    t -= .072*edge(seam(x-.51,1.02),.22)*a
    patina = sat((grain(x*3.6,y*2.3)+.18*grit-.235)*5)
    t -= .099*patina*a
    t -= .045*sat((grain(x*9,y*1.67)+grit*.11)*2+.2)*a
    line = 0.
    for x0,y0,dx,dy,k,w in cracks.get((floor(x*4),floor(y*4)), ()):
        b = sat(((x-x0)*dx+(y-y0)*dy)*k)
        dist = hypot(x-x0-b*dx, y-y0-b*dy)
        line = max(line, w*(.48*edge(dist,.015)+.16*edge(dist,.038)))
    return tint((78,80,82), t-line)


def archstone(u, v, burnt=False):
    # u is arc length, v runs from intrados to extrados.
    i = min(10, int(u/.45))
    d = min(seam(u, .45), abs(v), abs(.245-v))
    k = .96 + .143*randcell(i,3) + stone_detail(u, v)
    k -= .23*edge(v, .082)+.25*edge(v-.245, .052)
    k -= .28*edge(min(u, 4.95-u), 1.3)
    k -= .14*sat(grain(u*20,v*3)+.2)
    if i == 5:
        k += .065
    col = tint((218, 205, 178), k*cut(d, grain(u*34, v*36), .73))
    if burnt:
        soot = .94*sat(1.14-abs((u-2.61)/1.20)+.32*grain(u*6,v*8)+.24*grain(u*18, v*15))
        col = mix(col, (45,42,37), soot)
    return col


def vault(x, v):
    d, bv = mortar(x, v, .5, .45)
    n = grain(x*3, v*1.4)
    t = .78 + .14*bv+stone_detail(x,v)+.12*n
    t -= .21*edge(v-2.475,1.51)+.18*sat(grain(x*9, v*2)+.43)
    t -= .18*edge(x, .17)
    return tint((169,157,135), t*cut(d, n))


def trim(u, v, kind='block'):
    n = grain(u*6, v*5)
    t = .962+stone_detail(u,v)+.058*n + .072*randcell(floor(u*2),6)
    t -= .09*sat(.43+grain(u*32, v*8))
    target = (211,199,175)
    if kind == 'block':
        t -= .21*edge(v, .094) + .1*edge(u, .055)
        return tint(target, t)
    if kind == 'coping':
        t += .064 - .12*edge(v,.08) - .12*edge(v-.35,.08)
        t -= .14*edge(v-.08,.025)+.14*edge(v-.43,.037)
    if kind in ('wall', 'hit'):
        t -= .21*edge(v,.092) + .25*edge(v-.21,.069)
        t -= .115*sat(grain(u*19,v*5)+.34)
    if kind in ('ledge','smoke'):
        t -= .19*edge(v,.076)+.28*edge(v-.125,.038)+.19*edge(v-.26,.034)
    if kind == 'base':
        t -= .18*edge(v, .044)+.14*edge(v-.1,.038)
    col = tint(target, t*cut(seam(u,.5),n))
    if kind == 'smoke':
        stain = sat(1.2-abs(u-.65)*1.91+.26*n+.32*grain(21*u,3*v)+.12*grain(47*u,v*4))
        col = mix(col,(48,44,39),.83*stain)
    if kind == 'hit':
        for x, y, r in [(.85,.14,.128),(.72,.089,.057),(1.02,.16,.045),(.54,.17,.027)]:
            col = spall(col,u-x,v-y,r)
    return col


def metal(u,v):
    rust = sat(grain(u*33,v*40)+.12)*sat(1-3*v)
    return tint(mix((43,48,45), (111,72,50), rust), .99+.22*grain(u*15,v*4)+.26*v)


def glass(u,v):
    t = .91+.18*grain(u*20,v*17)-.29*edge(v,.063)-.22*edge(v-.18,.044)
    t -= .25*edge(u, .018)+.25*edge(u-.12,.018)
    return tint((167,169,150), t)


Chart('asphalt', 4, 7, road)
Chart('flags', 1, 3.5, pavement)
Chart('quay', 1, 5.60, wall)
for key, width, height in [('pier',.68,6), ('pier_hit',.68,6),
                            ('arch',2.56,2.6), ('arch_burnt',2.56,2.6)]:
    Chart(key, width, height, lambda x, v, key=key: wall(x, v, key))
Chart('vault', 2.5, 4.95, vault)
Chart('ring', 4.95, .25, archstone)
Chart('ring_black', 4.95, .25, lambda x, y: archstone(x, y, True))
Chart('iron', .72, .64, metal)
Chart('glass', .12, .18, glass)
for key, w, h in [('block', 1, .8), ('wall', 1.5, .26), ('coping', 1.5, .56),
                  ('hit',1.5,.26), ('base',1.5,.19), ('ledge',1.5,.48),('smoke',1.5,.48)]:
    Chart(key, w, h, lambda x, v, key=key: trim(x, v, key))


UP = (0,0,1)
DOWN = (0,0,-1)

def rect(u0, u1, v0, v1):
    return [(u0,v0), (u1,v0), (u1,v1), (u0,v1)]


class Builder:
    def __init__(self, suffix, materials):
        self.name, self.mats = ROOT+suffix, materials
        self.verts, self.faces, self.uvs, self.matids = [], [], [], []
        self.lookup = {}

    def vertex(self, v):
        k = tuple(round(f,7) for f in v)
        if k not in self.lookup:
            self.lookup[k] = len(self.verts)
            self.verts.append(k)
        return self.lookup[k]

    def face(self, pts, direction, name='block', uv=None, mat=0):
        ids = [self.vertex(p) for p in pts]
        c = charts[name]
        a, b, d = (Vector(p) for p in pts[:3])
        n = (b-a).cross(d-a)
        if n.length < 1.e-9 or len(set(ids)) != len(ids):
            raise ValueError(('Degenerate face', pts))
        if uv is None:
            # Planar projection for the small returns, fascias and hardware.
            tangent = (b-a).normalized()
            side = n.cross(tangent).normalized()
            loc = [Vector(p)-a for p in pts]
            uv = []
            for axis, limit in [(tangent,c.w), (side,c.h)]:
                coords = [axis.dot(p) for p in loc]
                low, high = min(coords), max(coords)
                scale = min(1., (limit-.006)/max(.0001, high-low))
                uv.append([.003+(s-low)*scale for s in coords])
            uv = list(zip(*uv))
        assert len(uv)==len(pts) and all(-.0001 <= u <= c.w+.0001 and -.0001 <= v <= c.h+.0001
                                         for u,v in uv), (name,uv)
        if n.dot(Vector(direction)) < 0:
            ids.reverse()
            uv = list(reversed(uv))
        self.faces.append(ids)
        self.uvs.append([c.uv(*p) for p in uv])
        self.matids.append(mat)

    def finish(self, parent, materials):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        for key in self.mats:
            mesh.materials.append(materials[key])
        mesh.polygons.foreach_set('material_index', self.matids)
        layer = mesh.uv_layers.new(name='River')
        layer.data.foreach_set('uv', [s for face in self.uvs for p in face for s in p])
        assert not mesh.validate(verbose=True)
        mesh.calc_loop_triangles()
        print(self.name, 'triangles', len(mesh.loop_triangles), flush=True)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent
        return obj


S = Builder('_Stone', ['Stone','Paving'])
I = Builder('_Iron', ['Iron'])


def wall_run(a, b, normal, top, foot, start=0):
    # The same one-tile span is used at both abutments and at the springers.
    length = math.dist(a,b)
    for i in range(ceil(length-1.e-7)):
        u = min(1., length-i)
        p, q = [(a[0]+(b[0]-a[0])*t/length,a[1]+(b[1]-a[1])*t/length) for t in (i,i+u)]
        S.face([(*p,top),(*q,top),(*q,foot),(*p,foot)],normal,'quay',rect(start,start+u,-top,-foot))


def floor_panel(x1, x2, y1, y2, z, side, name, coords, mat=0):
    S.face([(x,y,z) for x,y in rect(x1,x2,y1,y2)],side,name,coords,mat)


def banks():
    for m in SIGNS:
        # The quay opening is behind the large projecting blocks of the arch.
        a, b = m*2.56, m*3.5
        wall_run((-3,a),(3,a),(0,-m,0),-2.6,-5.60)
        wall_run((-3,b),(3,b),(0,m,0),0,-5.60)
        for s in SIGNS:
            wall_run((s*2.48,a),(s*3,a),(0,-m,0),0,-2.6,.48)
            wall_run((s*3,a),(s*3,b),(s,0,0),0,-5.60,.06)
            floor_panel(s*2,s*3,a,b,0,UP,'flags',rect(0,1,2.56,3.5),1)
        for i in range(-3,3):
            floor_panel(i,i+1,a,b,-5.6,DOWN,'vault',rect(0,1,3,3.94))
        # Rounded cordon with top tangent at -0.25 and outermost point on 2.50.
        for s in SIGNS:
            profile = [(2.56,-.35),(2.526,-.35),(2.504,-.328),(2.50,-.29),
                       (2.514,-.262),(2.54,-.25),(2.56,-.25)]
            for (d,z),(e,h) in zip(profile, profile[1:]):
                S.face([(s*x,m*y,v) for x,y,v in [(2.47,d,z),(3,d,z),(3,e,h),(2.47,e,h)]],
                       (0,-m*(h-z),e-d),'base',rect(.47,1,(z+.35)*1.3+(.01 if d>2.54 else .0),
                                                        (h+.35)*1.3+(.01 if e>2.54 else .0)))
            S.face([(s*3,m*y,z) for y,z in profile],(s,0,0))
            # The horizontal runs meet the neighboring quay unturned.
            for d,sign in [(2.56,-1),(2.82,1)]:
                S.face([(s*x,m*d,z) for x,z in rect(2.35,3,0,.24)],
                       (0,m*sign,0),'wall',rect(.35,1,0,.24))
            S.face([(s*2.35,m*y,z) for y,z in rect(2.56,2.82,0,.24)],(-s,0,0),'wall',rect(0,.26,0,.24))
            profile = [(2.56,.24),(2.5,.24),(2.5,.30),(2.85,.30),(2.85,.24),(2.82,.24)]
            offset = 0.
            for (d,z),(e,h) in zip(profile, profile[1:]):
                r = offset+hypot(d-e,z-h)
                S.face([(s*x,m*y,v) for x,y,v in [(2.32,d,z),(3,d,z),(3,e,h),(2.32,e,h)]],
                       (0,-m*(h-z),e-d),'coping',rect(.32,1,offset,r))
                offset = r
            S.face([(s*2.32,m*y,z) for y,z in rect(2.5,2.85,.24,.30)],(-s,0,0))
            S.face([(s*3,m*y,z) for y,z in rect(2.5,2.85,.24,.30)],(s,0,0))
            S.face([(s*3,m*y,z) for y,z in rect(2.56,2.82,0,.24)],(s,0,0),'wall',rect(.06,.32,0,.24))


def roadway():
    floor_panel(-2,2,-3.5,3.5,0,UP,'asphalt',rect(0,4,0,7),1)
    for s in SIGNS:
        # Continuous curb with flagstones behind it.
        for m in SIGNS:
            ys = (0,2.56,3.5)
            for i, (y, v) in enumerate(zip(ys,ys[1:])):
                x = (2.64,2.35)[i]
                floor_panel(s*2,s*x,m*y,m*v,.05,UP,'flags',rect(0,x-2,y,v),1)
                S.face([(s*2,m*u,z) for u,z in rect(y,v,0,.05)],(-s,0,0),
                       'flags',[(w,t) for t,w in rect(y,v,0,.05)],1)
            S.face([(s*2.35,m*y,z) for y,z in rect(2.82,3.5,0,.05)],(s,0,0),'base',rect(0,.68,0,.05))
            S.face([(s*x,m*3.5,z) for x,z in rect(2,2.35,0,.05)],(0,m,0),'base',rect(0,.35,0,.05))


# A continuous vaulted barrel runs under the roadway. The springers are
# elongated to carry the round upper arc across each narrow opening.
angles = [0,.145,.365,.64,.974,1.36]
angles += [pi-t for t in reversed(angles)]
arc = [(1.505-1.055*cos(t), -2.60+2*sin(t)**.78) for t in angles]
arc[0], arc[-1] = (.45,-2.6), (2.56,-2.6)
normals = []
for j, t in enumerate(angles):
    if j in (0,11):
        normals.append((-1 if j == 0 else 1,0))
    else:
        a, b = -1.56*cos(t)*sin(t)**(-.22), 1.055*sin(t)
        normals.append((a/hypot(a,b),b/hypot(a,b)))


def voussoir(s, m, i, burnt):
    k = i == 5
    width = .298 if k else .232
    outer = 2.568+(.058 if k else .009*randcell(i))
    chart = 'ring_black' if burnt else 'ring'
    # Each block has its own slightly worn face and a chamfer on all four edges.
    def points(x, inset):
        out = []
        for j,r in [(i,inset),(i+1,inset),(i+1,width-inset),(i,width-inset)]:
            p, n = arc[j], normals[j]
            amount = (.0035 + inset)/math.dist(arc[i],arc[i+1])
            q = arc[i+1 if j==i else i]
            y = p[0]+n[0]*r+(q[0]-p[0])*amount
            z = p[1]+n[1]*r+(q[1]-p[1])*amount
            out.append((s*x,m*y,z))
        return out
    back, reveal, face = points(2.477,0), points(outer-.014,0), points(outer,.014)
    u = i*.45
    uv = rect(u+.014,u+.436,.014,.231)
    S.face(face,(s,0,0),chart,uv)
    for a,b,dist in [(back,reveal,.08),(reveal,face,.014)]:
        for j in range(4):
            n = (j+1)%4
            pts = [a[j],a[n],b[n],b[j]]
            dy,dz = a[n][1]-a[j][1], a[n][2]-a[j][2]
            axis = (0,m*dz,-m*dy)
            if a is reveal:
                corners = rect(u,u+.45,0,.245)
                S.face(pts,axis,chart,[corners[j],corners[n],uv[n],uv[j]])
            elif j==0:
                S.face(pts,axis,'vault',rect(.02,.47,i*.45,i*.45+dist))
            else:
                S.face(pts,axis)


def arches():
    for m in SIGNS:
        for i, ((y,z),(v,h)) in enumerate(zip(arc,arc[1:])):
            for s in SIGNS:
                black = s==1 and m==-1
                S.face([(0,m*y,z),(s*2.48,m*y,z),(s*2.48,m*v,h),(0,m*v,h)],
                       (0,m*(h-z),y-v),'vault',rect(2.48,0,i*.45,(i+1)*.45))
                p = [(y,z),(v,h),(v,0),(y,0)]
                S.face([(s*2.48,m*a,b) for a,b in p],(s,0,0),
                       'arch_burnt' if black else 'arch',[(a,-b) for a,b in p])
                voussoir(s,m,i,black)
        wall_run((-2.48,m*.45),(2.48,m*.45),(0,m,0),-2.6,-5.6)
        for s in SIGNS:
            S.face([(s*x,m*.45,z) for x,z in rect(0,2.48,-6,-5.6)],(0,m,0),
                   'pier',rect(0,.68,6,5.6))
            floor_panel(0,s*2.48,0,m*.45,-6,DOWN,'vault',rect(0,2.48,3.5,3.95))
    for s in SIGNS:
        S.face([(s*2.48,y,z) for y,z in rect(-.45,.45,-2.6,0)],(s,0,0),
               'arch',rect(0,.9,2.6,0))


def cutwaters():
    # Two planar noses on the main pier, a splayed plinth and a stepped
    # transition to the refuge. Stone courses continue through the shoulders.
    for s in SIGNS:
        for m in SIGNS:
            damaged = (s==1 and m==-1)
            rows = [(-6,2.985,.51),(-4.89,2.985,.51),(-4.76,2.916,.45),
                    (-2.56,2.916,.45),(-2.51,2.935,.465),(-2.42,2.935,.465),
                    (-2.38,2.916,.45),(-.48,2.916,.45),(-.23,2.96,.45)]
            for j, ((z,x,r),(h,w,t)) in enumerate(zip(rows,rows[1:])):
                pts = [(s*x,0,z),(s*2.47,m*r,z),(s*2.47,m*t,h),(s*w,0,h)]
                S.face(pts,(s,m,0),'pier_hit' if damaged else 'pier',rect(0,.674,-z,-h))
                if z < -4.76:
                    S.face([(s*2.47,m*y,v) for y,v in [(.44,z),(r,z),(t,h),(.44,h)]],
                           (-s,0,0),'pier',rect(.54,.61,-z,-h))
            S.face([(s*2.47,0,-6),(s*2.985,0,-6),(s*2.47,m*.51,-6)], DOWN,'pier',
                   [(0,6),(.52,6),(0,5.51)])
            # Thin pier wall continuation visible between vault and ring.
            S.face([(s*2.48,y,z) for y,z in rect(m*.38,m*.45,-6,-2.6)],
                   (s,0,0),'pier',rect(.6,.67,6,2.6))


def corbel(s, y):
    # Plain brackets have a sloping haunch and a square head.
    profile = [(2.476,-.467),(2.509,-.467),(2.518,-.404),(2.571,-.35),
               (2.59,-.35),(2.59,-.244),(2.476,-.244)]
    for m in SIGNS:
        S.face([(s*x,y+.076*m,z) for x,z in profile],(0,m,0))
    for (x,z),(w,h) in zip(profile,profile[1:-1]):
        S.face([(s*a,y+v,b) for a,v,b in [(x,-.076,z),(x,.076,z),(w,.076,h),(w,-.076,h)]],
               (s*(h-z),0,x-w))


def cornice():
    profile = [(2.476,-.251),(2.575,-.251),(2.575,-.207),(2.615,-.182),
               (2.615,-.124),(2.591,-.124),(2.591,-.097),(2.661,-.074),
               (2.661,.05),(2.64,.05)]
    for s in SIGNS:
        for m in SIGNS:
            for i in range(6):
                corbel(s,m*(.56+i*.36))
            dark = (s,m)==(1,-1)
            for a,b in [(0,1.),(1.,2.5),(2.5,2.56)]:
                key = 'smoke' if dark and a==1 else 'ledge'
                for (x,z),(w,h) in zip(profile,profile[1:]):
                    S.face([(s*p,m*y,t) for p,y,t in [(x,a,z),(x,b,z),(w,b,h),(w,a,h)]],
                           (s*(h-z),0,x-w),key,
                           rect(0,b-a,z+.26,h+.26) if abs(h-z) > .001 else
                           rect(0,b-a,z+.26,z+.26+abs(w-x)))
            S.face([(s*x,m*2.56,z) for x,z in profile],(0,m,0))


# Section of the curved parapet. Each row gives x along the straight span,
# radius in the refuge, elevation and distance along the moulding texture.
CX = 2.53
RAIL = [(2.649,.465,.05,.0), (2.649,.465,.095,.045), (2.61,.43,.112,.088),
        (2.61,.43,.24,.218), (2.35,.235,.24,.218), (2.35,.235,.05,.028)]
CAP = [(2.61,.43,.24,.0),(2.667,.47,.24,.056),(2.667,.47,.303,.119),
       (2.650,.453,.32,.143),(2.336,.222,.32,.457),(2.32,.206,.304,.48),
       (2.32,.206,.24,.544),(2.35,.235,.24,.56)]
BAY_N = 12


def angle_for(x, r):
    return math.acos(max(0,(x-CX)/r))


def rim(s, t, row):
    x,r,z,_ = row
    a = t*angle_for(x,r)
    return (s*(CX+r*cos(a)),r*sin(a),z)


def gallery(s):
    # The half-round stone balcony projects beyond a pointed cutwater.
    skirt = [(.295,-.683),(.333,-.651),(.333,-.581),(.399,-.43),(.419,-.41),
             (.419,-.354),(.445,-.314),(.445,-.254),(.422,-.254),(.422,-.217),
             (.452,-.181),(.452,-.104),(.47,-.078),(.47,.051)]
    def sweep(r,z,t):
        return s*(CX+r*cos(t)),r*sin(t),z
    for i in range(BAY_N):
        a, b = ((j/BAY_N-.5)*pi for j in (i,i+1))
        for j, ((r,z),(q,h)) in enumerate(zip(skirt,skirt[1:])):
            pts = [sweep(r,z,a),sweep(r,z,b),sweep(q,h,b),sweep(q,h,a)]
            direction = (s*cos((a+b)/2)*(h-z),sin((a+b)/2)*(h-z),r-q)
            u,v = i*1.5/BAY_N,(i+1)*1.5/BAY_N
            if z < -.254:
                S.face(pts,direction,'arch',rect(u,v,-z,-h))
            elif z==h:
                S.face(pts,direction)
            else:
                S.face(pts,direction,'ledge',rect(u,v,z+.26,h+.26))
        disk = [(s*CX,0,.051),sweep(.47,.051,a),sweep(.47,.051,b)]
        S.face(disk,UP,'flags',[(abs(x)-2,y+1.5) for x,y,z in disk],1)
        S.face([(s*CX,0,-.683),sweep(.295,-.683,b),sweep(.295,-.683,a)],DOWN)

    for rail, key in [(RAIL,'wall'),(CAP,'coping')]:
        for j, (p,q) in enumerate(zip(rail,rail[1:])):
            if rail is RAIL and j==3:
                continue  # Covered by the coping.
            for i in range(BAY_N):
                a,b = (2*k/BAY_N-1 for k in (i,i+1))
                pts = [rim(s,a,p),rim(s,b,p),rim(s,b,q),rim(s,a,q)]
                mid = (a+b)*.5*angle_for(*p[:2])
                dr,dz = q[1]-p[1], q[2]-p[2]
                normal = (s*cos(mid)*dz,sin(mid)*dz,-dr)
                name = 'hit' if key == 'wall' and j==2 and s==1 else key
                extent = .75 if p[0] < CX and q[0] < CX else 1.5
                S.face(pts,normal,name,rect(extent*i/BAY_N,extent*(i+1)/BAY_N,p[3],q[3]))
            # Short inward returns between the circular inner edge and the walk.
            if p[0]>CX>q[0]:
                for m in SIGNS:
                    pts = [rim(s,m,p),rim(s,m,q),(s*q[0],m*q[1],q[2])]
                    S.face(pts,UP,key,[(.5+abs(y),v) for (_,y,_),v in zip(pts,[p[3],q[3],q[3]-.06])])
            if p[0]<CX and q[0]<CX:
                for m in SIGNS:
                    pts = [rim(s,m,p),(s*p[0],m*p[1],p[2]),(s*q[0],m*q[1],q[2]),rim(s,m,q)]
                    S.face(pts,(0,m*(q[2]-p[2]),p[1]-q[1]),key,rect(0,.2,p[3],q[3]))


def straight_rail(s, m):
    broken = s==1 and m==-1
    def start(row):
        return row[1]*sin(angle_for(*row[:2]))
    def pt(row, d, edit=None):
        x,r,z,v = row
        y = start(row) if d==0 else d
        if edit is not None:
            x,y,z = edit(x,y,z)
        return s*x,m*y,z
    def run(profile, name, chunks):
        for (a,edit1),(b,edit2) in zip(chunks,chunks[1:]):
            for j, (p,q) in enumerate(zip(profile,profile[1:])):
                if profile is RAIL and j==3:
                    continue
                pts = [pt(p,a,edit1),pt(p,b,edit2),pt(q,b,edit2),pt(q,a,edit1)]
                x0 = (max(a,b)-.001)//1.5*1.5
                uv = [(abs(v[1])-x0,t[3]) for v,t in zip(pts,[p,p,q,q])]
                S.face(pts,(s*(q[2]-p[2]),0,p[0]-q[0]),name,uv)
    def bruise(amount):
        def fracture_edge(x,y,z):
            if z>.2:
                x -= amount*.39 if x>2.5 else -amount*.12
                z -= amount*(1 if x>2.5 else .38)
            return x,y,z
        return fracture_edge
    if broken:
        bed = [(1.09,None),(1.23,bruise(.002)),(1.31,bruise(.053)),
               (1.43,bruise(.035)),(1.5,bruise(.084)),(1.64,bruise(.06)),
               (1.72,bruise(.015)),(1.84,bruise(.041)),(1.92,None),(2.07,None)]
        run(RAIL,'wall',[(0,None)]+bed+[(2.56,None)])
    else:
        run(RAIL,'wall',[(0,None),(1.5,None),(2.56,None)])
    S.face([pt(p,2.50) for p in CAP[1:7]],(0,m,0))
    if not broken:
        run(CAP,'coping',[(0,None),(1.5,None),(2.50,None)])
        return
    # Two surviving snapped ends. Their silhouettes differ on the inner and
    # outer arrises and reveal the rough, lower stone bed across the gap.
    def left(x,y,z):
        return x-.034*(x>2.6), y+.046*sin(34*x+z*18)-.06*(x>2.61), z-.038*(z>.25)
    def right(x,y,z):
        return x+.041*(x<2.4), y+.036*cos(28*x-z*11)+.07*(x<2.38), z-.024*(z>.25)
    run(CAP,'coping',[(0,None),(1.02,None),(1.23,left)])
    run(CAP,'coping',[(1.94,right),(2.11,None),(2.50,None)])
    for d,sign,edit in [(1.23,1,left),(1.94,-1,right)]:
        pts = [pt(p,d,edit) for p in CAP[1:7]]
        S.face(pts,(0,m*sign,0))
    for (a,f),(b,g) in zip(bed,bed[1:]):
        pts = [pt(RAIL[3],a,f),pt(RAIL[3],b,g),pt(RAIL[4],b,g),pt(RAIL[4],a,f)]
        S.face(pts,UP,'arch_burnt',[(abs(y),.44+x-2.35) for x,y,z in pts])


def parapets():
    for s in SIGNS:
        gallery(s)
        for m in SIGNS:
            straight_rail(s,m)


# Single, unlit, six-pane carriage lantern. Cast ribs, stepped collar, rain
# hood and pointed finial use flat facets so they also read at game scale.
def lamp():
    cx,cy = -2.485,0.
    def turned(seq,n=8, xo=0,yo=0,phase=0,name='iron',caps=True):
        rings = [[(cx+xo+r*cos(2*pi*j/n+phase),cy+yo+r*sin(2*pi*j/n+phase),z)
                  for j in range(n)] for r,z in seq]
        for k, (a,b) in enumerate(zip(rings,rings[1:])):
            dr, dz = (seq[k+1][i]-seq[k][i] for i in (0,1))
            for j in range(n):
                t = (j+1)%n
                mid = (j+.5)*2*pi/n+phase
                uv = rect(0,.12,0,.18) if name=='glass' else None
                I.face([a[j],a[t],b[t],b[j]],(cos(mid)*dz,sin(mid)*dz,-dr),name,uv)
        if caps:
            I.face(rings[0],DOWN,name)
            I.face(rings[-1],UP,name)
    turned([(.099,.05),(.099,.089),(.076,.095),(.068,.224),(.075,.235),
            (.075,.255),(.045,.28),(.031,.308),(.023,.626),(.048,.64),
            (.048,.665),(.034,.678),(.044,.714)])
    turned([(.052,.699),(.112,.731),(.112,.75),(.082,.758)],6)
    turned([(.081,.75),(.116,.902)],6,name='glass',caps=False)
    for i in range(6):
        a = i*pi/3
        def rib(r):
            return [(cx+r*cos(a)+.010*cos(a+j*pi/2),r*sin(a)+.010*sin(a+j*pi/2))
                    for j in range(4)]
        lo,hi = rib(.084),rib(.119)
        for j in range(4):
            t = (j+1)%4
            pt = [(*lo[j],.75),(*lo[t],.75),(*hi[t],.905),(*hi[j],.905)]
            I.face(pt,(cos(a+(j+.5)*pi/2),sin(a+(j+.5)*pi/2),0),'iron')
    turned([(.122,.898),(.147,.906),(.147,.921),(.109,.936),(.03,1.01)],6)
    turned([(.033,1.003),(.033,1.026),(.015,1.043),(.006,1.072)],6)


def material(name, image, roughness, metallic):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    surface = nodes.get('Principled BSDF')
    surface.inputs['Roughness'].default_value = roughness
    surface.inputs['Metallic'].default_value = metallic
    texture = nodes.new('ShaderNodeTexImage')
    texture.image = image
    texture.location = (-380,270)
    mat.node_tree.links.new(texture.outputs['Color'],surface.inputs['Base Color'])
    mat.use_backface_culling = True
    return mat


def build():
    reset()
    pack_atlas()
    banks()
    roadway()
    arches()
    cutwaters()
    cornice()
    parapets()
    lamp()
    im = bake()
    mats = {name:material(name,im,r,m) for name,r,m in
            [('Stone',.95,0.),('Paving',.97,0.),('Iron',.82,.38)]}
    parent = bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(parent)
    S.finish(parent,mats)
    I.finish(parent,mats)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(filepath=str(GLB),check_existing=False,export_format='GLB',
       export_yup=True,export_apply=True,export_keep_originals=False,export_animations=False,
       export_cameras=False,export_lights=False,export_materials='EXPORT',export_texcoords=True,
       export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,export_normals=True)
    share_sampler()


def share_sampler():
    # Some exporter versions emit a separate copy of the same texture record
    # for every material. Coalesce identical references, leaving BIN untouched.
    buf = GLB.read_bytes()
    end = 20 + struct.unpack_from('<I',buf,12)[0]
    doc = json.loads(buf[20:end])
    entries = doc['textures']
    assert all(t==entries[0] for t in entries)
    doc['textures'] = entries[:1]
    doc['images'][0]['name'] = 'Paris_BridgeArchesShort_Atlas'
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index'] = 0
    payload = json.dumps(doc,separators=(',',':')).encode()
    payload += b' ' * (-len(payload)%4)
    header = struct.pack('<4s4I',b'glTF',2,20+len(payload)+len(buf)-end,len(payload),0x4e4f534a)
    GLB.write_bytes(header+payload+buf[end:])


def read_glb():
    buf = GLB.read_bytes()
    magic,version,n,jslen,jstype = struct.unpack_from('<4s4I',buf)
    assert magic==b'glTF' and version==2 and n==len(buf) and jstype==0x4e4f534a
    doc = json.loads(buf[20:20+jslen])
    assert 'animations' not in doc and 'cameras' not in doc and len(doc['nodes'])==3
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    imgs = doc['images']
    assert len(imgs)==1
    for im in imgs:
        print('Image',im)
        assert 'uri' not in im and 'bufferView' in im and im['mimeType']=='image/jpeg'
        view = doc['bufferViews'][im['bufferView']]
        start = 28+jslen+view.get('byteOffset',0)
        assert buf[start:start+2]==b'\xff\xd8'
    assert len(doc['textures'])==1 and doc['textures'][0]['source']==0
    for mat in doc['materials']:
        assert mat['pbrMetallicRoughness']['baseColorTexture']['index']==0
    tris = {}
    for mesh in doc['meshes']:
        total = 0
        for p in mesh['primitives']:
            assert p.get('mode',4)==4 and 'TEXCOORD_0' in p['attributes']
            count = doc['accessors'][p['indices']]['count']
            assert count%3==0
            total += count//3
        tris[mesh['name']] = total
    print('Exported triangles',tris)
    return tris, len(buf)


def verify():
    reset()
    raw, size = read_glb()
    bpy.ops.import_scene.gltf(filepath=str(GLB),import_pack_images=True)
    bpy.context.view_layer.update()
    objects = list(bpy.context.scene.objects)
    assert {ob.name for ob in objects}=={ROOT,S.name,I.name}
    parent = bpy.data.objects[ROOT]
    assert parent.type=='EMPTY' and parent.parent is None and parent.matrix_world.translation.length < 1.e-6
    points, rows, count = [], [], 0
    print('Fresh Blender import')
    print('Root',parent.name,'parent None, pivot',tuple(parent.location))
    for obj in sorted(objects,key=lambda ob: ob.name):
        if obj==parent:
            continue
        assert obj.type=='MESH' and obj.parent==parent
        assert len(obj.data.uv_layers)==1
        assert obj.location.length < 1.e-6 and (obj.scale-Vector((1,1,1))).length<1.e-6
        assert obj.rotation_euler.to_matrix().to_quaternion().angle<1.e-6
        points += [obj.matrix_world @ v.co for v in obj.data.vertices]
        obj.data.calc_loop_triangles()
        n = len(obj.data.loop_triangles)
        assert n==raw[obj.name]
        count += n
        materials = [m.name for m in obj.data.materials]
        print('Mesh',obj.name,'parent',obj.parent.name,'materials',materials,'triangles',n)
        rows.append(f'| `{obj.name}` | `{obj.parent.name}` | {", ".join(materials)} | {n:,} |')
    bounds = [(min(p[k] for p in points),max(p[k] for p in points)) for k in range(3)]
    xb,yb,zb = bounds
    print('Blender bounds (x, y, z)',bounds)
    print('glTF bounds (x, y, z)',xb,zb,(-yb[1],-yb[0]))
    print('Total triangles',count,'File bytes',size)
    imgs = [im for im in bpy.data.images if im.type=='IMAGE']
    print('Texture',[(im.name,tuple(im.size)) for im in imgs], 'bufferView present, no uri')
    assert len(imgs)==1 and tuple(imgs[0].size)==(1024,1024)
    assert {m.name for m in bpy.data.materials}=={'Stone','Paving','Iron'}
    assert count<=5000 and size<1500000
    assert all(abs(a-b)<.02 for a,b in zip(xb+yb+zb,(-3,3,-3.5,3.5,-6,1.072)))
    assert abs(xb[1]-xb[0]-6)<.02 and abs(yb[1]-yb[0]-7)<.02
    def interval(pair):
        return f'{pair[0]:.3f} to {pair[1]:.3f}'
    measured = f"""# Paris · Short stone bridge

`bridge-arches-short.glb` is {size:,} bytes and contains **{count:,} triangles**. The primitive index counts agree with a fresh Blender {bpy.app.version_string} import.

| Object | Parent | Materials | Triangles |
| --- | --- | --- | ---: |
| `{ROOT}` | None | Empty | 0 |
{chr(10).join(rows)}

## Placement

The root pivot is the road centre at (0, 0, 0). One unit equals one tile. Mesh transforms are identity. The footprint measures {xb[1]-xb[0]:.3f} × {yb[1]-yb[0]:.3f} tiles.

| Coordinates | X | Y | Z |
| --- | --- | --- | --- |
| glTF | {interval(xb)} | {interval(zb)} | {interval((-yb[1],-yb[0]))} |
| Blender | {interval(xb)} | {interval(yb)} | {interval(zb)} |

The waterline is −5.25. The abutments reach −5.60 and the central pier reaches −6.00. The 4-tile carriageway is level at 0.00. The flagstone walks are at +0.05. The quay copings meet the water edges at ±2.50.

## Surface and verification

All three materials sample one 1024 × 1024 JPEG baked by the script at quality 88. The GLB has one embedded image with a bufferView and no uri. Each mesh uses one UV set. Repeated stonework shares atlas regions. The street, water, camera and overcast lighting are preview scenery only.

## Design choices and limits

The narrow arch openings have rounded crowns and elongated haunches to achieve a rise of two tiles. The two faces of the pier carry the projecting stone refuges. Joint relief, water staining, soot and small impact pits are painted into the colour map. The gap in the coping is modeled. No separate bump, displacement or light maps are used.

## Rebuild

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_arches_short.py
```

The script also starts an empty Blender process to check the new GLB and refresh these measurements. Append `-- --verify` to run the check alone.
"""
    NOTES.write_text(measured)
    print('All export checks passed.', flush=True)


def linear(hexcode):
    def lin(c):
        c = int(c,16)/255
        return c/12.92 if c<.04045 else ((c+.055)/1.055)**2.4
    return tuple(lin(hexcode[i:i+2]) for i in (0,2,4))+(1,)


def preview():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 7
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.filepath = str(HERE/'preview.png')
    scene.view_settings.view_transform = 'Standard'
    scene.world = bpy.data.worlds.new('Cloud cover')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes['Background']
    sky.inputs['Color'].default_value = (.79,.87,.99,1.)
    sky.inputs['Strength'].default_value = .69

    def plane(label,pts,tone):
        mesh = bpy.data.meshes.new(label)
        mesh.from_pydata(pts,[],[tuple(range(len(pts)))])
        ob = bpy.data.objects.new(label,mesh)
        bpy.context.collection.objects.link(ob)
        mat = bpy.data.materials.new(label)
        mat.use_nodes = True
        surf = mat.node_tree.nodes.get('Principled BSDF')
        surf.inputs['Base Color'].default_value = linear(tone)
        surf.inputs['Roughness'].default_value = 1.
        surf.inputs['Specular IOR Level'].default_value = .10
        mesh.materials.append(mat)
    plane('Seine',[(x,y,-5.25) for x,y in rect(-60,60,-60,60)],'56645E')
    for m in SIGNS:
        plane('Street',[(x,y,0) for x,y in rect(-45,45,m*3.5,m*45)][::m],'55575a')
        for s in SIGNS:
            plane('Bank',[(x,m*3.5,z) for x,z in rect(s*3,s*45,-6,0)][::(m*s)],'77766d')
    def area(loc, target, size, power, color):
        light = bpy.data.lights.new('Diffuse sky','AREA')
        light.energy = power
        light.shape = 'DISK'
        light.size = size
        light.color = color
        ob = bpy.data.objects.new('Diffuse sky',light)
        bpy.context.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    area((7,-4.5,10),(0,0,-1),9,925,(1.,.93,.82))
    area((-5,6,7),(0,0,0),8,420,(.83,.9,1.))
    area((7,2,2),(2,0,-4),7,480,(.89,.96,1.))
    cam = bpy.data.cameras.new('River view')
    eye = bpy.data.objects.new('River view',cam)
    bpy.context.collection.objects.link(eye)
    scene.camera = eye
    cam.type = 'ORTHO'
    cam.ortho_scale = 10.5
    tilt, az = math.radians(48), math.radians(12)
    aim = Vector((0,0,-2.42))
    ray = Vector((cos(az)*cos(tilt),-sin(az)*cos(tilt),sin(tilt)))
    eye.location = aim + 27*ray
    eye.rotation_euler = (-ray).to_track_quat('-Z','Y').to_euler()
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    if '--verify' in sys.argv:
        verify()
    else:
        build()
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--verify'],check=True,cwd=HERE)
        preview()
