"""Build and verify the five Paris street furniture assets with Blender 5.3.1.

Run from this folder with blender -b --factory-startup --python build_furniture.py
Everything, including the paint and the preview, is generated here. No input files.
"""
import bpy
from mathutils import Vector
from math import sin, cos, pi, radians, tan, exp, hypot, floor
from array import array
from functools import lru_cache
from pathlib import Path
import json
import random
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
N = 1024
TAU = 2 * pi
# Asset stem, root, child suffix, triangles, width, depth, top, bottom
SPECS = [
    ('street-lamp', 'Paris_StreetLamp', 'LanternAndPost', 400, None, None, 1., 0.),
    ('bench', 'Paris_Bench', 'FrameAndSlats', 300, .6, .2, .166, 0.),
    ('kiosk', 'Paris_Kiosk', 'Booth', 800, .5, .5, .80, 0.),
    ('bollards', 'Paris_Bollards', 'Posts', 300, 1., None, .14, 0.),
    ('metro-railing', 'Paris_MetroRailing', 'Stairwell', 800, 1., .5, .125, -.30)
]


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def clamp(t):
    return max(0., min(1., t))


def band(t, c, w):
    return max(0., 1 - abs(t - c) / w)


def repeat(t):
    return t - floor(t)


def edge(u, v):
    return min(u, v, 1-u, 1-v)


def joints(t):
    """Narrow dark groove with a subdued raised lip."""
    a = repeat(t)
    return -36*max(0, 1 - min(a, 1-a)*36) + 11*band(a, .043, .027)


def tint(col, d=0., red=0., green=0., blue=0.):
    return (col[0]+d+red, col[1]+d+green, col[2]+d+blue)


@lru_cache(maxsize=None)
def noise(period_x, period_y, seed):
    """Three scales of continuous noise are reused across all five atlases."""
    rng = random.Random(seed)
    out = array('f')
    nx = N // period_x + 2
    row = [rng.uniform(-1, 1) for _ in range(nx)]
    xweights = []
    for i in range(N):
        x = i % period_x / period_x
        xweights.append((i//period_x, x*x*(3-2*x)))
    for j in range(N):
        if j % period_y == 0:
            above, row = row, [rng.uniform(-1, 1) for _ in range(nx)]
        y = j % period_y / period_y
        y = y*y*(3-2*y)
        knots = [a+(b-a)*y for a, b in zip(above, row)]
        out.extend(knots[k] + f*(knots[k+1]-knots[k]) for k, f in xweights)
    return out


def iron(u, v, a, b, c, d):
    # a broad mottling, b pitting, c fine grain, d fine dry pigment
    rust = clamp((.67*a + .54*b + .34*c - .51 + .27*(1-v)**4)*3)
    f = 5*a+4*b+2.6*c+2*d-12*(1-v)**6
    return tint((45, 52, 48), f, 39*rust, 12*rust, 4*rust)


def trim(u, v, a, b, c, d):
    val = 6*band(v, .78, .2) - 10*band(v, .02, .19) - 4*band(v, 1, .08)
    return tint(iron(u, v, a, b, c, d), val+3)


def painted_post(u, v, a, b, c, d):
    length = .07*sin(u*21)+.065*b
    grooves = 7*sin(2*pi*(u*12 + .05*b))
    val = grooves*(1-v)**2 - 11*clamp((.26-v+length)*5) + 5*v
    return tint(iron(u, v, a, b, c, d), val)


def glass(u, v, a, b, c, d):
    # Unlit, cloudy blue-grey panes, grime collected just inside the muntins.
    s = min(u, 1-u)
    dist = min(s, v*.85, (1-v)*.85)
    if dist < .046:
        return tint(iron(u, v, a, b, c, d), -8+11*band(dist, .015, .012))
    blur = 10*band(u-.29*v+.05*a, .20, .21)
    f = 21*v + 4*a + 2*b + 1.4*c + d + blur - 23*clamp((.13-dist+.01*b)*13)
    f -= 9*clamp((.37-v+.04*b+.12*a)*5)
    return tint((48, 59, 63), f)


def slate(u, v, a, b, c, d):
    f = 6*a + 3*b + 3*c + 2*d - 13*max(0,1-v*7) - 11*max(0,1-min(u,1-u)*20)
    return tint((68, 78, 81), f)


def grain(index):
    def wood(u, v, a, b, c, d):
        # Saw marks, exposed fibres, checks, end grain darkening and two iron pins.
        t = v + index * .143 + .024*sin(u*15+index)+.012*a
        x = u - (.22 + .123*index)
        y = v - (.56+.18*sin(4*index))
        r = hypot(x*10, y*1.65)
        t += .05*sin(5*y)*exp(-r*r*3)
        w = sin(75*t+3*b)+.56*sin(174*t+2*b+c)+.3*sin(390*t+3*c)
        checks = clamp((w-1.15)*3)*clamp(.45+b+a)*23
        f = 14*a+11*b+7*c+4*d + w*6 - checks
        f -= 25*clamp((a-.42+b*.4)*2)*(1-v*.6)
        f -= 30*max(0, 1-min(u,1-u)*50) + 22*max(0,1-min(v,1-v)*13)
        f -= 21*band(r,.17,.12) + 15*band(r,.0,.15)
        pin = hypot((min(u,1-u)-.085)*16, v-.49)
        f -= 15*band(pin, .0,.21) + 12*band(min(u,1-u), .085, .04)
        if pin < .108:
            return tint((58, 53, 47), 23*band(pin,.06,.018)+5*b+6*d)
        warm = 5*a + 1.8*b
        return tint((122,119,110), f + [0,-10,5,-9,-3,7][index], warm, .4*warm, -warm*.4)
    return wood


def torn(u, v, a, b, c, d):
    return tint((128,102,78), 20*a+12*b+7*c+6*d-28*(1-v))


def snapped(u, v, a, b, c, d):
    return tint((93,69,52), 13*a+10*b+7*c+5*d-22*(1-v))


def inside(u, v, a, b, c, d):
    return tint((28,26,24), 5*b+2*c+2*d-11*(1-v))


def bollard(u, v, a, b, c, d):
    bottom = clamp((.24+.04*a+.05*b-v)*9)
    f = 4 - 13*bottom - 11*band(v,.64,.055) - 9*band(v,.12,.03)
    f += 6*band(v,.82,.03)+6*band(v,.16,.022)
    return tint(iron(u,v,a,b,c,d), f, 12*bottom)


def enamel(u, v, a, b, c, d):
    patina = clamp((a + .68*b + c*.27 - .62)*2)
    val = 5*a + 4*b + 2*c + d*2 - 21*(1-v)**5
    return tint((43,62,54), val, patina*25, -patina*2, -patina*6)


def panel(smoke=0):
    def paint(u, v, a, b, c, d):
        dist = edge(u, v)
        f = -14*max(0,1-dist*16) - 10*band(dist,.064,.011)
        f += 11*band(dist,.082,.012) + 6*band(dist,.035,.014)
        f -= 12*max(0,1-(1-v)*7)
        if dist > .102:
            f += 4 + .25*joints((u-.1)*7.5)
        soot = clamp((.45+.27*a+.14*b+.08*c + .47*v - .98*abs(u-.35-.31*v))*1.64)*smoke
        return tint(enamel(u,v,a,b,c,d), f-17*soot, 2*soot, -13*soot, -9*soot)
    return paint


def shutter(u, v, a, b, c, d):
    t = repeat(26*v)
    f = 4*a+3*b+2*c+1.5*d+9*t - 28*band(t,.12,.13)+8*band(t,.30,.19)
    f -= 23*max(0,1-min(u,1-u)*16) + 32*v**8 + 19*(1-v)**6
    stain = clamp(.46*a+.35*b+.15*c+.65*(1-v)**3)
    return tint((88,99,94), f, 8*stain, -7*stain, -12*stain)


def zinc(smoke=False):
    def paint(u, v, a, b, c, d):
        f = 8*a+5*b+3*c+2*d + 4*sin(u*68+2*a)
        f -= 22*max(0,1-min(u,1-u)*21) + 20*max(0,1-v*12)
        f += 7*band(v,.08,.04) - 14*band(v,.27,.012)
        f -= 20*v**6
        soot = clamp(1.28-.8*v-1.25*abs(u-.57)+.25*a+.19*b+.1*c) if smoke else 0
        return tint((121,132,138), f-54*soot, 3*soot, -6*soot, -12*soot)
    return paint


def stone(u, v, a, b, c, d):
    f = 10*a+8*b+5*c+6*d - 21*max(0,1-22*edge(u,v))
    stain = clamp(.6*a+.52*b+.2*c)
    return tint((192,182,160), f-12*stain, 0, 0, 6*stain)


def flags(u, v, a, b, c, d):
    f = joints(u*8) + joints(v*4)
    f += ((int(u*8)+3*int(v*4)) % 5)*2.3-5
    return tint(stone(u,v,a,b,c,d), f-23, -6, -3, 6)


def coping(u,v,a,b,c,d):
    return tint(stone(u,v,a,b,c,d), joints(u*6)+6*band(v,.13,.085) - 9*v**4)


def wall(u, v, a, b, c, d):
    f = .43*joints(6*v)+.58*joints(10*u+.5*(int(v*6)%2))
    f -= 25*(1-v)**3 + 28*v**10
    val = clamp(.26+.74*v)
    return tuple(max(6, (q-34+f)*val) for q in stone(u,v,a,b,c,d))


def steps(u, v, a, b, c, d):
    # Continuous descent in UV space, from the pavement lip to the buried landing.
    phase = repeat(v*12)
    val = .48+.52*v
    shade = 37*band(phase,.90,.12)-45*band(phase,.08,.20)+.73*joints(4*u)
    shade -= 42*max(0,1-min(u,1-u)*14) + 16*(1-v)
    return tuple(max(8, (q+shade-28)*val) for q in stone(u,v,a,b,c,d))


def risers(u,v,a,b,c,d):
    return tuple(max(10, (q-70)*(.27+.73*v)) for q in stone(u,v,a,b,c,d))


class Atlas:
    """Each name denotes a padded paint region. Repeated castings reuse UVs."""
    def __init__(self, *rows):
        self.rects = {}
        y = 0
        for h, fields in rows:
            x = 0
            for name, width, paint in fields:
                self.rects[name] = (x, y, width, h, paint)
                x += width
            assert x == N
            y += h
        assert y == N

    def uv(self, name, u, v):
        x,y,w,h,_ = self.rects[name]
        return ((x+6.5+u*(w-13))/N, (y+6.5+v*(h-13))/N)

    def make_image(self, stem, folder):
        # Paint in sRGB, then use Blender's Standard view for the JPEG conversion.
        palette = [((k/255+.055)/1.055)**2.4 if k>10 else k/3294.6 for k in range(256)]
        pixels = array('f', [1.])* (4*N*N)
        large, med, fine = noise(57,74,39), noise(15,18,69), noise(4,4,86)
        rand = random.Random(1208).uniform
        for x0,y0,w,h,paint in self.rects.values():
            if paint.__name__ == 'wood':
                broad, fleck, grain_tpl = noise(120,10,45), noise(39,4,17), noise(14,1,13)
            elif paint == shutter or paint == painted_post:
                broad, fleck, grain_tpl = noise(41,91,23), noise(6,43,31), fine
            else:
                broad, fleck, grain_tpl = large, med, fine
            us = [clamp((x-6)/(w-13)) for x in range(w)]
            for y in range(h):
                v = clamp((y-6)/(h-13))
                k = (y0+y)*N+x0
                for u in us:
                    rr,gg,bb = paint(u, v, broad[k], fleck[k], grain_tpl[k], rand(-1.,1.))
                    i = k*4
                    pixels[i] = palette[min(255,max(0,int(rr+.5)))]
                    pixels[i+1] = palette[min(255,max(0,int(gg+.5)))]
                    pixels[i+2] = palette[min(255,max(0,int(bb+.5)))]
                    k += 1
        im = bpy.data.images.new('Paint', N, N, alpha=False, float_buffer=True)
        im.pixels.foreach_set(pixels)
        im.update()
        scene = bpy.context.scene
        scene.view_settings.view_transform = 'Standard'
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.image_settings.quality = 88
        path = str(folder / (stem+'.jpg'))
        im.save_render(path, scene=scene)
        bpy.data.images.remove(im)
        tex = bpy.data.images.load(path)
        tex.name = stem + '_BaseColor'
        tex.pack()
        return tex


def loop_uv(n, start=0):
    return [(.5+.49*cos(start+TAU*i/n), .5+.49*sin(start+TAU*i/n)) for i in range(n)]


def ring(n, r, z, x=0., y=0., phase=0.):
    return [(x+r*cos(phase+TAU*i/n), y+r*sin(phase+TAU*i/n), z) for i in range(n)]


def rect(x, y, z, w, d):
    return [(x-w/2,y-d/2,z), (x+w/2,y-d/2,z), (x+w/2,y+d/2,z), (x-w/2,y+d/2,z)]


def square_uv(u0=0.,v0=0.,u1=1.,v1=1.):
    return [(u0,v0),(u1,v0),(u1,v1),(u0,v1)]


def area2(poly):
    return sum(p[0]*q[1]-p[1]*q[0] for p,q in zip(poly,poly[1:]+poly[:1]))


class Model:
    def __init__(self, atlas, materials):
        self.atlas = atlas
        self.materials = materials
        self.faces = []
        self.verts = []
        self.index = {}
        self.uvs = []
        self.mats = []

    def vertex(self, pos):
        p = tuple(round(k, 8) for k in pos)
        if p not in self.index:
            self.index[p] = len(self.verts)
            self.verts.append(p)
        return self.index[p]

    def face(self, poly, surface, uv=None):
        if uv is None:
            uv = square_uv() if len(poly)==4 else loop_uv(len(poly))
        assert len(uv) == len(poly)
        ids = [self.vertex(p) for p in poly]
        assert len(set(ids)) == len(ids), (surface,poly)
        self.faces.append(ids)
        self.uvs.append([self.atlas.uv(surface, u,v) for u,v in uv])
        self.mats.append(self.materials.get(surface, 'Iron'))

    def bridge(self, lo, hi, surf, v0=0., v1=1., wrap=False):
        n = len(lo)
        assert n == len(hi)
        for i in range(n):
            j = (i+1)%n
            u0,u1 = (i/n,(i+1)/n) if wrap else (0.,1.)
            self.face([lo[i],lo[j],hi[j],hi[i]],surf,square_uv(u0,v0,u1,v1))

    def box(self, centre, size, surf='iron', top=None, caps=True, uv=None):
        x,y,z = centre
        w,d,h = size
        lower, upper = (rect(x,y,z+off,w,d) for off in (-h/2,h/2))
        self.bridge(lower, upper, surf)
        if caps:
            self.face(lower[::-1], surf)
            self.face(upper, top or surf, uv)

    def lathe(self, n, profile, surf, phase=0., close=(True,True)):
        loops = [ring(n,r,h,phase=phase) for h,r in profile]
        height = profile[-1][0]-profile[0][0]
        for i in range(1,len(loops)):
            self.bridge(loops[i-1],loops[i],surf,
                        (profile[i-1][0]-profile[0][0])/height,
                        (profile[i][0]-profile[0][0])/height,True)
        if close[0]:
            self.face(loops[0][::-1],surf)
        if close[1]:
            self.face(loops[-1],surf)
        return loops

    def extrude(self, poly, lo, hi, axis, surf, side=None, mapping=None):
        # poly is in (y,z), (z,x) or (x,y) by extrusion axis.
        if area2(poly)<0:
            poly = poly[::-1]
        def xyz(a,b,c):
            return [(c,a,b),(b,c,a),(a,b,c)][axis]
        lower, upper = [[xyz(a,b,c) for a,b in poly] for c in (lo,hi)]
        self.bridge(lower,upper,side or surf)
        if mapping is None:
            xs, ys = zip(*poly)
            mapping = lambda a,b: ((a-min(xs))/(max(xs)-min(xs)), (b-min(ys))/(max(ys)-min(ys)))
        uv = [mapping(a,b) for a,b in poly]
        self.face(upper,surf,uv)
        self.face(lower[::-1],surf,uv[::-1])

    def finish(self, spec, tex):
        stem,rootname,part,budget,*_ = spec
        count = sum(len(face)-2 for face in self.faces)
        print(stem, count, '/', budget, 'triangles before export', flush=True)
        assert count <= budget
        root = bpy.data.objects.new(rootname,None)
        root.empty_display_type = 'PLAIN_AXES'
        root.empty_display_size = .04
        bpy.context.collection.objects.link(root)
        name = rootname + '_' + part
        mesh = bpy.data.meshes.new(name)
        # Centre using every extreme, including the leaned lamp and the broken ends.
        mid = [(min(col)+max(col))*.5 for col in list(zip(*self.verts))[:2]]
        mesh.from_pydata([(x-mid[0],y-mid[1],z) for x,y,z in self.verts],[],self.faces)
        assert not mesh.validate(verbose=True)
        mesh.update()
        uv = mesh.uv_layers.new(name='UVMap')
        for matname in dict.fromkeys(self.mats):
            mat = bpy.data.materials.new(matname)
            mat.use_nodes = True
            mat.use_backface_culling = True
            nodes = mat.node_tree.nodes
            bs = nodes.get('Principled BSDF')
            bs.inputs['Roughness'].default_value = .90 if matname != 'Glass' else .80
            bs.inputs['Metallic'].default_value = 0.
            image = nodes.new('ShaderNodeTexImage')
            image.image = tex
            image.location = (-370,320)
            mat.node_tree.links.new(image.outputs['Color'],bs.inputs['Base Color'])
            mesh.materials.append(mat)
        for p, coords, matname in zip(mesh.polygons, self.uvs, self.mats):
            p.material_index = mesh.materials.find(matname)
            for li, pair in zip(p.loop_indices, coords):
                uv.data[li].uv = pair
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(ob)
        ob.parent = root
        root.select_set(True)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = root
        bpy.context.view_layer.update()


def lamp():
    atlas = Atlas(
        (512, [('post',512,painted_post),('glass',512,glass)]),
        (256, [('trim',512,trim),('slate',512,slate)]),
        (256, [('iron',512,iron),('flute',512,painted_post)]))
    m = Model(atlas, {'glass':'Glass','slate':'Metal'})
    # Stepped plinth, eight deep flutes and a narrowing shaft. Transition
    # triangles bridge eight corners on the moulding to sixteen on the flutes.
    foot = m.lathe(8, [(0,.062),(.017,.062),(.032,.049)],'trim',close=(True,False))[-1]
    def flutes(h,r):
        return [p if not i%2 else (p[0]*.795,p[1]*.795,p[2]) for i,p in enumerate(ring(16,r,h))]
    low, high = flutes(.041,.048), flutes(.18,.034)
    shaft = m.lathe(8, [(.189,.036),(.201,.036),(.226,.018),(.610,.011),
                         (.635,.019)], 'post', close=(False,False))
    for i in range(8):
        j = (i+1)%8
        for a,b,reverse in [(foot,low,False),(shaft[0],high,True)]:
            seq = [[a[i],a[j],b[2*i+1]], [a[i],b[2*i+1],b[2*i]], [a[j],b[2*j],b[2*i+1]]]
            for tri in seq:
                m.face(tri[::-1] if reverse else tri,'trim')
    m.bridge(low, high, 'flute', wrap=True)

    # A pair of bent iron ribbons curls inward below the lantern tray.
    path = [(0,.531),(.058,.548),(.097,.581),(.098,.620),(.067,.641),(.042,.622),(.060,.600)]
    for sign in (-1,1):
        bends = []
        for i,(x,z) in enumerate(path):
            a = Vector(path[max(0,i-1)])
            b = Vector(path[min(len(path)-1,i+1)])
            dx,dz = (b-a).normalized()
            px,pz = -dz*.006,dx*.006
            loop = [(sign*(x+px*t),.007*y+.16*sign*(x+px*t),z+pz*t) for t,y in [(-1,-1),(-1,1),(1,1),(1,-1)]]
            bends.append(loop if sign>0 else loop[::-1])
        for a,b in zip(bends,bends[1:]):
            m.bridge(a,b,'trim')
        m.face(bends[-1],'iron')
    # Square tapering lantern. Structural stiles stand proud of the four panes.
    profile = [(.631,.032),(.666,.098),(.677,.121),(.690,.106),(.853,.151),
               (.866,.17),(.877,.174),(.937,.049),(.954,.042),(.965,.025), (1.,.006)]
    rings = [rect(0,0,z,w,w) for z,w in profile]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        m.bridge(a,b,'glass' if i==3 else 'slate' if i==6 else 'trim')
    m.face(rings[0][::-1],'iron')
    m.face(rings[-1],'trim')
    for p,q in zip(rings[3],rings[4]):
        m.bridge(rect(p[0],p[1],.677,.012,.012),rect(q[0],q[1],.866,.014,.014),'iron')
    # A shallow shear leaves both the planted foot and the very top level.
    m.verts = [(x+tan(radians(3.9))*z,y-.011*z,z) for x,y,z in m.verts]
    return m


def bench():
    rows = [(128, [('board'+str(i),1024,grain(i))]) for i in range(6)]
    atlas = Atlas(*rows,(256,[('iron',416,iron),('trim',352,trim),('torn',256,torn)]))
    m = Model(atlas, {'board'+str(i):'Wood' for i in range(6)} | {'torn':'Wood'})
    # Extruded, arched castings. Feet and back standards are part of the same casting.
    frame = [(-.098,0),(-.074,0),(-.056,.052),(-.034,.064),(.011,.064),
             (.035,.053),(.053,0),(.076,0),(.054,.073),(.100,.165),
             (.078,.165),(.038,.081),(-.079,.081),(-.067,.066)]
    arms = [(-.086,.087),(-.091,.111),(-.080,.125),(-.049,.132),
            (.063,.127),(.06,.115),(-.048,.120),(-.076,.112),(-.073,.087)]
    for x in (-.249,.249):
        m.extrude(frame,x-.012,x+.012,0,'iron','trim')
        m.extrude(arms,x-.010,x+.010,0,'trim','iron')
    # Flat boards. The long grain runs the full length on both edges and faces.
    def slat(i,outline,back=False):
        surface = 'board'+str(i)
        w = .030 if not back else .028
        def pos(x,t,k):
            if back:
                z = .102+(i-4)*.036+t
                return (x,.043+(z-.102)*.54+k,z)
            return (x,-.10+.036*i+t,.081+k)
        bottom,top = [[pos(x,t,k) for x,t in outline] for k in (0,.012)]
        uvs = [(x/.6+.5,t/w) for x,t in outline]
        if back:
            bottom, top = top, bottom
        m.face(bottom[::-1],surface,uvs[::-1])
        m.face(top,surface,uvs)
        for j,p in enumerate(outline):
            k = (j+1)%len(outline)
            a,b = uvs[j][0],uvs[k][0]
            long = abs(a-b)>.2
            m.face([bottom[j],bottom[k],top[k],top[j]],surface if long else 'torn',
                   square_uv(a,.2,b,.45) if long else None)
    for i in range(5):
        w = .03 if i<4 else .028
        slat(i,[(-.3,0),(.3,0),(.3,w),(-.3,w)],i==4)
    slat(5,[(-.3,0),(-.046,0),(-.066,.008),(-.027,.012),(-.077,.019),(-.051,.028),(-.30,.028)],True)
    slat(5,[(.105,0),(.30,0),(.30,.028),(.077,.028),(.12,.019),(.09,.011),(.132,.007)],True)
    return m


def bollards():
    atlas = Atlas((704,[('iron',704,bollard),('trim',320,trim)]),
                  (320,[('snap',640,snapped),('inside',384,inside)]))
    m = Model(atlas, {'snap':'Burnt','inside':'Burnt'})
    for i in range(4):
        x = -.46+i*.92/3
        if i==1:
            # Broken hollow casting with a torn, uneven lip and a black cavity.
            bottom = ring(6,.040,0,x)
            foot = ring(6,.030,.017,x)
            lip = ring(6,.029,0,x)
            inner = ring(6,.019,0,x)
            depths = [.046,.062,.042,.052,.071,.043]
            lip = [(xx,yy,h) for (xx,yy,_),h in zip(lip,depths)]
            inner = [(xx,yy,h-.006) for (xx,yy,_),h in zip(inner,depths)]
            well = ring(6,.016,.021,x)
            m.face(bottom[::-1],'iron')
            m.bridge(bottom,foot,'iron',.0,.14,True)
            m.bridge(foot,lip,'iron',.14,.48,True)
            m.bridge(lip,inner,'snap',wrap=True)
            m.bridge(inner,well,'inside',1,0,True)
            m.face(well,'inside')
        else:
            profile = [(0,.04),(.017,.030),(.092,.027),(.100,.035),(.114,.035),
                       (.133,.026),(.14,.013)]
            loops = []
            for z,r in profile:
                pts = ring(6,r,z,x)
                if i==2:
                    angle = radians(16)
                    pts = [(x+(xx-x)*cos(angle)+h*sin(angle), yy-.04*h,
                            h*cos(angle)-(xx-x)*sin(angle)*min(1,h/.027)) for xx,yy,h in pts]
                loops.append(pts)
            for j,(lo,hi) in enumerate(zip(loops,loops[1:])):
                m.bridge(lo,hi,'iron',profile[j][0]/.14,profile[j+1][0]/.14,True)
            m.face(loops[0][::-1],'iron')
            m.face(loops[-1],'trim')
    return m


def kiosk():
    atlas = Atlas(
        (368, [('blind',352,shutter),('panel',288,panel()),('dent',288,panel(1)),('corner',96,panel(.24))]),
        (384, [('zinc',320,zinc()),('scorch',320,zinc(True)),('green',192,enamel),('iron',192,iron)]),
        (272, [('base',288,panel(.18)),('trim',272,trim),('slate',240,slate),('stone',224,stone)]))
    m = Model(atlas,{'zinc':'Metal','scorch':'Metal','slate':'Metal','blind':'Metal',
                     'green':'Enamel','panel':'Enamel','dent':'Enamel','corner':'Enamel',
                     'base':'Enamel','stone':'Stone'})

    def octagon(z,r):
        a = r*.606
        return [(x,y,z) for x,y in [(-a,-r),(a,-r),(r,-a),(r,a),(a,r),(-a,r),(-r,a),(-r,-a)]]

    # Recess the dent by pulling a cluster of facets inward. UVs stay in the
    # plane of the original sheet, so the grooves and soot bend with the metal.
    def dent(a,b,lo,hi):
        border = square_uv()
        crease = [(.20,.24),(.81,.37),(.67,.69),(.26,.59)]
        def point(uv,offset):
            return (a-offset,b+(uv[0]-.5)*2*a*.606,lo+uv[1]*(hi-lo))
        out = [point(p,0) for p in border]
        fold = [point(p,k) for p,k in zip(crease,[.003,.009,.004,.015])]
        centre = (.42,.46)
        for i in range(4):
            j = (i+1)%4
            m.face([out[i],out[j],fold[j],fold[i]],'dent',[border[i],border[j],crease[j],crease[i]])
            m.face([fold[i],fold[j],point(centre,.055)],'dent',[crease[i],crease[j],centre])

    body = [(0,.208),(.024,.208),(.039,.198),(.052,.198),(.061,.204),(.170,.204),
            (.181,.211),(.198,.211),(.208,.20),(.481,.20),(.495,.211),
            (.518,.211),(.532,.224),(.536,.25),(.555,.25)]
    shell = [octagon(*line) for line in body]
    m.face(shell[0][::-1],'stone')
    for k,s in enumerate(['stone','iron','iron','trim','base','green','trim','green',
                          'panel','iron','green','trim','iron','slate']):
        lower,upper = shell[k:k+2]
        for i in range(8):
            j = (i+1)%8
            key = s
            if k==8:
                if i==2:
                    dent(.20,0,.208,.481)
                    continue
                key = 'blind' if i==0 else ('corner' if i%2 else 'panel')
            m.face([lower[i],lower[j],upper[j],upper[i]],key)

    # Projecting stiles at the eight breaks of the facade.
    for x,y,z in octagon(0,.201):
        p = Vector((x,y,0)).normalized()*.011
        t = Vector((-p.y,p.x,0))*.92
        def stile(h):
            return [Vector((x,y,h))+i*p+j*t for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        m.bridge(stile(.199),stile(.493),'green')
    for x in (-.113,.113):
        m.box((x,-.205,.345),(.015,.021,.278),'trim')
    m.box((0,-.207,.476),(.224,.021,.019),'iron')
    m.box((0,-.204,.219),(.228,.016,.015),'iron')
    m.box((0,-.218,.198),(.282,.057,.013),'slate')
    m.box((0,-.208,.232),(.060,.020,.009),'trim')

    # Sloping courses of folded zinc, with a bell-shaped flare at the eaves.
    roof = [(.555,.25),(.576,.232),(.602,.180),(.669,.128),(.709,.071),(.719,.041)]
    levels = [octagon(*line) for line in roof]
    uvh = [0,.10,.27,.62,.89,1.]
    for k,(a,b) in enumerate(zip(levels,levels[1:])):
        for i in range(8):
            j = (i+1)%8
            key = 'scorch' if i in (1,2) else 'zinc'
            m.face([a[i],a[j],b[j],b[i]],key,square_uv(0,uvh[k],1,uvh[k+1]))
    m.face(levels[-1],'slate')

    # Narrow folded standing seams over every hip and on the broad roof faces.
    for i in range(8):
        for mid in ([False,True] if not i%2 else [False]):
            folds = []
            for k,lev in enumerate(levels):
                a,b = Vector(lev[i]),Vector(lev[(i+1)%8])
                c = (a+b)*.5 if mid else a
                radial = Vector((c.x,c.y,0)).normalized()
                if k==0:
                    c -= radial*.0033
                width = .0032 if mid else .0045
                tangent = Vector((-radial.y,radial.x,0))*width
                high = c+radial*(.001 if mid else .002)+Vector((0,0,.0045))
                folds.append([c-tangent, high, c+tangent])
            for l,h in zip(folds,folds[1:]):
                for j in (0,1):
                    m.face([l[j],l[j+1],h[j+1],h[j]],'slate')
    m.lathe(6,[(.715,.044),(.727,.044),(.734,.029),(.745,.022),
               (.755,.026),(.771,.024),(.786,.013),(.805,.004)],'trim',close=(False,True))
    return m


def metro():
    atlas = Atlas(
        (416,[('flags',768,flags),('stone',256,stone)]),
        (352,[('stairs',608,steps),('wall',416,wall)]),
        (256,[('kerb',352,coping),('iron',256,iron),('trim',192,trim),
              ('risers',144,risers),('inside',80,inside)]))
    m = Model(atlas,{'flags':'Ground','stone':'Stone','stairs':'Stone','wall':'Stone',
                     'kerb':'Stone','risers':'Stone','inside':'Stone'})

    opening = .332
    front, rear = -.237,.192
    # A continuous horizontal mapping across the four pavement strips.
    def paving(x0,y0,x1,y1):
        m.box(((x1+x0)/2,(y1+y0)/2,-.005),(x1-x0,y1-y0,.010),'stone','flags',
              uv=square_uv(.5+x0,.5+2*y0,.5+x1,.5+2*y1))
    paving(-.5,-.25,-opening,.25)
    paving(opening,-.25,.5,.25)
    paving(-opening,-.25,opening,front)
    paving(-opening,rear,opening,.25)

    # Inward-facing masonry. The first nosing is flush with the paving.
    for side in (-1,1):
        x = opening*side
        wall_pts = [(x,front,-.30),(x,rear,-.30),(x,rear,-.01),(x,front,-.01)]
        m.face(wall_pts if side<0 else wall_pts[::-1],'wall')
    m.face([(-opening,rear,-.30),(opening,rear,-.30),(opening,rear,-.01),(-opening,rear,-.01)],'wall')
    n = 12
    run = .404/n
    def cross(y,z):
        return [(-opening,y,z),(opening,y,z)]
    for i in range(n):
        y,h = front+run*i,-.3*i/n
        end = front+run*(i+1)
        below = -.3*(i+1)/n
        v = 1-i/n
        # The leading edge of each tread gets a lighter, worn arris.
        m.face(cross(y,h)+cross(end,h)[::-1], 'stairs',square_uv(0,v,1,v-1/n))
        m.face(cross(end,below)[::-1]+cross(end,h), 'risers',square_uv(1,v-1/n,0,v))
    m.face(cross(front+n*run,-.30)+cross(rear,-.30)[::-1],'inside')

    # Kerbstones have a bevel on top, with the long axis following each run.
    def kerb(x,y,length,side=False):
        def strip(z,d):
            loop = rect(0,0,z,length,.048-2*d)
            return [(x-b,y+a,z) if side else (x+a,y+b,z) for a,b,z in loop]
        a,b,c = strip(0,0),strip(.019,0),strip(.024,.004)
        m.bridge(a,b,'stone')
        m.bridge(b,c,'stone')
        m.face(c,'kerb',square_uv(0,0,.5 if side else 1,1))
    for x in (-.356,.356):
        kerb(x,(front+rear)/2,rear-front,True)
    kerb(0,.216,.76)

    # Plain square posts, collars and square-section rails. The fronts terminate
    # on their own plinths so the full south side of the stair remains open.
    xs = [-.356,-.119,.119,.356]
    for x,y in [(x,.216) for x in xs]+[(x,-.22) for x in (-.356,.356)]:
        m.box((x,y,.033),(.031,.031,.018),'iron')
        m.box((x,y,.082),(.020,.020,.081),'iron',caps=False)
        m.box((x,y,.124),(.026,.026,.010),'trim')
    def fence(x,y,length,nbars,side=False):
        for h,w in ((.046,.009),(.110,.014)):
            m.box((x,y,h), (w,length-.014,w) if side else (length-.014,w,w),'trim')
        for j in range(1,nbars+1):
            t = (j/(nbars+1)-.5)*length
            m.box((x if side else x+t,y+t if side else y,.077),(.008,.008,.061),'iron',caps=False)
    for x in (-.356,.356):
        fence(x,-.002,.436,9,True)
    for a,b in zip(xs,xs[1:]):
        fence((a+b)/2,.216,b-a,4)
    return m


BUILDERS = [lamp,bench,kiosk,bollards,metro]


def export(spec, model):
    stem = spec[0]
    clear()
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        texture = model.atlas.make_image(stem,Path(temp))
        model.finish(spec,texture)
        result = bpy.ops.export_scene.gltf(
            filepath=str(HERE / (stem + '.glb')), export_format='GLB', use_selection=True,
            export_yup=True,export_apply=True,export_materials='EXPORT',
            export_animations=False,export_cameras=False,export_lights=False,
            export_image_format='JPEG', export_keep_originals=False, export_image_quality=88,
            export_jpeg_quality=88,export_texcoords=True,export_normals=True)
        assert 'FINISHED' in result
        share_texture(HERE/(stem+'.glb'))


def share_texture(path):
    # Blender 5.3 may emit one identical sampler/source record per material.
    # Collapse those JSON references. The one binary image and mesh stay intact.
    raw = path.read_bytes()
    n = struct.unpack_from('<I',raw,12)[0]
    doc = json.loads(raw[20:20+n])
    textures = doc['textures']
    if len(textures)==1:
        return
    assert all(t==textures[0] for t in textures)
    doc['textures'] = textures[:1]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index'] = 0
    buf = json.dumps(doc,separators=(',',':')).encode()
    buf += b' '*(-len(buf)%4)
    binary = raw[20+n:]
    header = struct.pack('<4sIII4s',b'glTF',2,20+len(buf)+len(binary),len(buf),b'JSON')
    path.write_bytes(header+buf+binary)


def import_glb(stem):
    assert 'FINISHED' in bpy.ops.import_scene.gltf(
        filepath=str(HERE/(stem+'.glb')),import_pack_images=True,merge_vertices=False,
        import_shading='NORMALS')


def check(spec):
    """Check the binary and then measure the imported mesh in world space."""
    stem,root,part,limit,sx,sz,top,bottom = spec
    data = (HERE/(stem+'.glb')).read_bytes()
    assert len(data)<1_000_000
    magic,version,length,n,tag = struct.unpack_from('<4sIII4s',data)
    assert (magic,version,length,tag)==(b'glTF',2,len(data),b'JSON')
    obj = json.loads(data[20:20+n])
    assert data[24+n:28+n]==b'BIN\0'
    assert len(obj['images'])==len(obj['textures'])==1
    assert obj['textures'][0]['source']==0 and len(obj['buffers'])==1
    assert 'uri' not in obj['buffers'][0]
    for im in obj['images']:
        assert 'bufferView' in im and 'uri' not in im and im['mimeType']=='image/jpeg'
        view = obj['bufferViews'][im['bufferView']]
        offset = 28+n+view.get('byteOffset',0)
        jpeg = data[offset:offset+view['byteLength']]
        assert jpeg[:2]==b'\xff\xd8' and jpeg[-2:]==b'\xff\xd9'
    assert not any(k in obj for k in ('animations','cameras','skins','lights'))
    assert len(obj['materials'])<=5 and len(obj['meshes'])==1
    for mat in obj['materials']:
        pbr = mat['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index']==0 and pbr['roughnessFactor']>.78
        assert pbr['metallicFactor']==0 and not mat.get('emissiveTexture')
    assert len(obj['scenes'])==1
    ids = obj['scenes'][0]['nodes']
    assert len(ids)==1 and obj['nodes'][ids[0]]['name']==root
    assert len(obj['nodes'])==2 and 'mesh' not in obj['nodes'][ids[0]]
    count = 0
    for prim in obj['meshes'][0]['primitives']:
        assert prim.get('mode',4)==4
        assert 'TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
        count += obj['accessors'][prim['indices']]['count']//3
    clear()
    import_glb(stem)
    bpy.context.view_layer.update()
    objects = list(bpy.context.scene.objects)
    names = {ob.name: ob.parent.name if ob.parent else None for ob in objects}
    assert names=={root:None,root+'_'+part:root},names
    ob = bpy.data.objects[root+'_'+part]
    assert ob.type=='MESH' and ob.parent.type=='EMPTY' and ob.parent.matrix_world.is_identity
    assert len(ob.data.uv_layers)==1
    mats = list(ob.data.materials.keys())
    assert set(mats)==set(mat['name'] for mat in obj['materials'])
    for mat in ob.data.materials:
        images = [t.image for t in mat.node_tree.nodes if t.type=='TEX_IMAGE']
        assert len(images)==1 and list(images[0].size)==[N,N]
    ob.data.calc_loop_triangles()
    tris = len(ob.data.loop_triangles)
    assert count==tris<=limit
    assert all(t.area>1e-11 for t in ob.data.loop_triangles)
    pts = [ob.matrix_world@v.co for v in ob.data.vertices]
    gltf = [(p.x,p.z,-p.y) for p in pts]
    lo = [round(min(c),6) for c in zip(*gltf)]
    hi = [round(max(c),6) for c in zip(*gltf)]
    size = [round(b-a,6) for a,b in zip(lo,hi)]
    assert abs(lo[0]+hi[0])<.00001 and abs(lo[2]+hi[2])<.00001
    assert abs(lo[1]-bottom)<.00001 and abs(hi[1]-top)<.02
    if stem=='street-lamp':
        assert size[0]<=.3 and size[2]<=.3 and abs(size[1]-1)<.00001
    if sx is not None:
        assert abs(size[0]-sx)<.02
    if sz is not None:
        assert abs(size[2]-sz)<.02
    if stem=='bollards':
        assert size[2]<=.2
    if stem=='metro-railing':
        # Verify all thirteen stair levels, including both ends of the descent.
        for k in range(13):
            assert any(abs(p[2]-(.237-.404*k/12))<1e-5 and abs(p[1]+k*.025)<1e-5 for p in gltf)
    stats = dict(file=stem+'.glb',triangles=tris,minimum=lo,maximum=hi,size=size,
                 bytes=len(data),parents=names,materials=mats,
                 jpeg='1024x1024, bufferView present, no uri')
    print('VERIFIED '+json.dumps(stats),flush=True)
    return stats


DESIGNS = [
    'The foot stays flat under a 3.9° lean. A pair of iron scrolls curls beneath a four-pane, unlit lantern.',
    'Four seat boards and two back boards face +Z. The top board has a gap with splintered ends.',
    'The octagonal booth has a closed shutter, a creased right panel and soot spreading onto the folded zinc roof.',
    'From left to right the second casting has a hollow fracture and the third leans 16°. Base centres are evenly spaced.',
    'The +Z approach is open. Twelve steps descend towards −Z onto a dark landing. The slab is 0.01 thick. Leave a hole in the game terrain below the opening so it does not cover the stairs.'
]


def write_notes(results,preview_ready=False):
    def xyz(vals):
        return '('+', '.join(f'{val:g}' for val in vals)+')'
    lines = ['# Paris street furniture · Kit 3, group 2','',
             'Rebuild all five assets from this directory with Blender 5.3.1.','',
             '```sh','/opt/homebrew/bin/blender -b --factory-startup --python build_furniture.py','```','',
             'Measurements use glTF **(X, Y, Z)** in tiles. Y is up and +Z faces the viewer. '
             'Every root is an empty at (0, 0, 0), centred on the footprint. Its only child is the named mesh. '
             'On the metro entrance, Y = 0 is the pavement surface.','',
             '| File | Triangles / limit | Bounds minimum | Bounds maximum | Bytes |',
             '| --- | ---: | --- | --- | ---: |']
    for i,spec in enumerate(SPECS):
        if i>=len(results):
            lines.append(f'| `{spec[0]}.glb` | Pending / {spec[3]} | | | |')
        else:
            r=results[i]
            lines.append(f"| [`{r['file']}`]({r['file']}) | {r['triangles']} / {spec[3]} | "
                         f"{xyz(r['minimum'])} | {xyz(r['maximum'])} | {r['bytes']:,} |")
    for i,r in enumerate(results):
        root = SPECS[i][1]
        child = next(k for k,v in r['parents'].items() if v==root)
        lines.extend(['',f'## {r["file"]}','',f'`{root}` → `{child}`  ',
                      'Materials are '+', '.join('`'+x+'`' for x in r['materials'])+'.','',DESIGNS[i]])
    lines.extend(['','## Validation',''])
    if len(results)==len(SPECS):
        lines.append('Each GLB was re-imported in a fresh Blender 5.3.1 process. The triangle counts agree with the binary index counts. '
                     'Every mesh has one UV map. All materials in each file share a single 1024 × 1024 base-colour JPEG '
                     'at quality 88. Each image has a `bufferView` and no `uri`. All surfaces are opaque and matte. '
                     'No flat-colour fallback was needed.')
    if preview_ready:
        lines.extend(['','[Preview](preview.png) uses the exported assets at their original scale, '
                      'a 50° downward view and a one-tile grid. The asphalt, lighting and camera exist only in the render.',
                      '','All requested assets and checks completed. No known omissions.'])
    else:
        lines.extend(['','Build in progress. Final preview pending.'])
    (HERE/'NOTES.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def environment(centre):
    # Preview only. Cut the asphalt away under the entire metro slab.
    x0,x1 = centre.x-.5, centre.x+.5
    y0,y1 = centre.y-.25,centre.y+.25
    mesh = bpy.data.meshes.new('Street')
    verts, faces = [],[]
    for a,b,c,d in [(-8,-8,x0,8),(x1,-8,8,8),(x0,-8,x1,y0),(x0,y1,x1,8)]:
        faces.append(list(range(len(verts),len(verts)+4)))
        verts += rect((a+c)/2,(b+d)/2,-.00015,c-a,d-b)
    mesh.from_pydata(verts,[],faces)
    ob = bpy.data.objects.new('Asphalt',mesh)
    bpy.context.collection.objects.link(ob)
    mat = bpy.data.materials.new('Preview asphalt')
    mat.use_nodes=True
    ob.data.materials.append(mat)
    graph = mat.node_tree
    nodes = graph.nodes
    shader = nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = .96
    def node(name,*inputs):
        n = nodes.new('ShaderNode'+name)
        for k,v in inputs:
            if isinstance(v,(float,int)):
                n.inputs[k].default_value=v
            else:
                graph.links.new(v,n.inputs[k])
        return n
    def math(op,a,b):
        m = node('Math',(0,a),(1,b))
        m.operation = op
        return m.outputs[0]
    world = node('NewGeometry').outputs['Position']
    xy = node('SeparateXYZ',(0,world))
    def stripe(a,offset):
        f = math('FRACT',math('ADD',a,offset),0)
        return math('LESS_THAN',math('ABSOLUTE',math('SUBTRACT',f,.5),0),.0017)
    grid = math('MAXIMUM',stripe(xy.outputs[0],.211),stripe(xy.outputs[1],.368))
    coarse = node('TexNoise',('Vector',world),('Scale',5.),('Detail',6.)).outputs[0]
    detail = node('TexNoise',('Vector',world),('Scale',265.),('Detail',3.)).outputs[0]
    color = math('ADD',math('MULTIPLY',coarse,.059),math('MULTIPLY',detail,.135))
    color = math('ADD',color,math('MULTIPLY',grid,.097))
    tone = node('MixRGB', (0,1), (1,color))
    tone.blend_type = 'MULTIPLY'
    tone.inputs[2].default_value=(.92,.975,1.,1.)
    graph.links.new(tone.outputs[0],shader.inputs['Base Color'])
    bump = node('Bump',('Strength',.38),('Distance',.0006),('Height',detail))
    graph.links.new(bump.outputs[0],shader.inputs['Normal'])


def render(width=2688,samples=16):
    """Orthographic inspection of the GLBs themselves, all at the same scale."""
    clear()
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .025
    scene.render.resolution_x = width
    scene.render.resolution_y = round(width*.3125)
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath = str(HERE/'preview.png')
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.world = bpy.data.worlds.new('Cloud cover')
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (.79,.87,1.,1.)
    bg.inputs['Strength'].default_value = .68

    azimuth, elevation = radians(28),radians(50)
    across = Vector((cos(azimuth),sin(azimuth),0))
    ahead = Vector((-sin(azimuth),cos(azimuth),0))
    places = [(-1.875,-.280),(-1.262,-.046),(-.428,-.148),(.484,-.038),(1.566,-.025)]
    for (stem,root,*_), (ac,vertical) in zip(SPECS,places):
        import_glb(stem)
        empty = bpy.data.objects[root]
        empty.location = ac*across + vertical/sin(elevation)*ahead
    environment(empty.location.copy())
    bpy.context.view_layer.update()

    def skybox(name,loc,power,size,colour):
        light = bpy.data.lights.new(name,'AREA')
        light.shape='DISK'
        light.energy = power
        light.size = size
        light.color = colour
        ob = bpy.data.objects.new(name, light)
        bpy.context.collection.objects.link(ob)
        ob.location=loc
        ob.rotation_euler = (-ob.location).to_track_quat('-Z','Y').to_euler()
    skybox('Sky',(-2.6,-3.8,5.4),530,4.3,(1.,.947,.854))
    skybox('Clouds',(1.75,3.8,4.3),285,3.5,(.815,.89,1.))
    data = bpy.data.cameras.new('Fifty degrees')
    data.type = 'ORTHO'
    data.ortho_scale = 4.54
    cam = bpy.data.objects.new('Inspection', data)
    bpy.context.collection.objects.link(cam)
    scene.camera=cam
    centre = .061*across
    cam.location = centre - ahead*cos(elevation)*8 + Vector((0,0,8*sin(elevation)))
    cam.rotation_euler = (centre-cam.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.render.render(write_still=True)


def verify_fresh(index):
    # A separate factory-started process prevents a previous import from
    # supplying a missing image, a material slot or a similarly named mesh.
    args = [bpy.app.binary_path, '-b', '--factory-startup','--python-exit-code','1',
            '--python', str(Path(__file__).resolve()), '--', 'verify', str(index)]
    proc = subprocess.run(args,cwd=HERE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    lines = [line for line in proc.stdout.splitlines() if line.startswith('VERIFIED ')]
    if proc.returncode or len(lines)!=1:
        print(proc.stdout,flush=True)
        raise RuntimeError('Import verification failed for '+SPECS[index][0])
    print(lines[0],flush=True)
    return json.loads(lines[0].split(' ',1)[1])


def main():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if args and args[0]=='verify':
        check(SPECS[int(args[1])])
        return
    results = []
    write_notes(results)
    for index,(spec,build) in enumerate(zip(SPECS,BUILDERS)):
        export(spec, build())
        results.append(verify_fresh(index))
        write_notes(results)
    render()
    assert (HERE/'preview.png').read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'
    write_notes(results,True)
    print('All five assets, preview and notes saved in',HERE,flush=True)


if __name__ == '__main__':
    main()
