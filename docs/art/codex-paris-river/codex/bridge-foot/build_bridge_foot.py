"""Build, import-check and photograph the Paris river kit footbridge in Blender 5.3."""
import bpy
from mathutils import Vector
from array import array
from pathlib import Path
from math import sin, cos, floor, radians, exp, hypot, atan2
import random
import json
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ASSET = HERE / 'bridge-foot.glb'
NOTES = HERE / 'NOTES.md'
ROOT = 'Paris_BridgeFoot'
SIZE = 1024
STONE, PAVING, IRON = 'Stone', 'Paving', 'Iron'

# Parametric trim sheet. Coordinates within each patch are in tiles. Wrapping
# runs and small repeated parts use the same islands to retain texel density.
# Each island has at least a three-pixel gutter filled by dilation.
PATCH = {
    #        left  bottom  width height  pixels per tile
    'street': (4,   4,     6,     9,    84),
    'quay':   (516, 4,     6,     5.60, 84),
    'web':    (516, 484,   5.12,  1.2,  90),
    'webin':  (516, 602,   5.12,  1.2,  90),
    'fascia': (516, 720,   6,     .32,  84),
    'cordon': (516, 758,   6,     .15,  84),
    'coping': (516, 781,   6,     .18,  84),
    'kerb':   (516, 807,   6,     .10,  84),
    'block':  (516, 825,   6,     .18,  84),
    'scar':   (516, 852,   6,     .32,  84),
    'soffit': (516, 935,   6,     1,    84),
    'metal':  (4,   770,   6,     1,    84),
    'flat':   (4,   865,   6,     .2,   84),
    'lip':    (4,   892,   6,     .26,  84),
    'rib':    (4,   926,   .7,    1,    92),
    'post':   (80,  926,   .7,    1,    92),
    'light':  (155, 926,   .16,   .13, 150),
    'foot':   (193, 926,   .42,   .46, 100),
    'cap':    (246, 926,   .36,   .36, 100),
    'shoe':   (295, 926,   .5,    .25, 100),
    'seat':   (358, 926,   1.6,   1,    92),
}
RIBS = [-2.32, -1.8, -1.2, -.6, 0, .6, 1.2, 1.8, 2.32]
KNOTS = [-2.56] + RIBS + [2.56]
RAIL = 2.815
ENDS = 4.14
SPACING = .69

def depth(t):
    """Depth of the bottom flange. Short flats land on the bearing pads."""
    return 1.20 - .455 * min(1, (t / 2.32) ** 2)

def linear_depth(t):
    q = abs(t)
    for a, b in zip(KNOTS[5:], KNOTS[6:]):
        if q <= b:
            return depth(a) + (depth(b)-depth(a))*(q-a)/(b-a)
    return depth(2.56)

def sat(t):
    return 0.0 if t <= 0 else 1.0 if t >= 1 else t

def smooth(a, b, t):
    f = sat((t-a)/(b-a))
    return f*f*(3-2*f)

def tint(rgb, n):
    return (rgb[0]+n, rgb[1]+n, rgb[2]+n)

def blend(a, b, f):
    return tuple(x+(y-x)*f for x,y in zip(a,b))

def dist_line(x, step):
    r = x % step
    return min(r,step-r)

# Deterministic correlated noise. Never add bright speckle to the surfaces.
rng = random.Random(5031)
LUT = [rng.uniform(-1,1) for i in range(65536)]
def rand(i,j):
    return LUT[(i*3391+j*1879) & 65535]

def noise(x, y, s=1, t=None):
    u, v = x*s, y*(s if t is None else t)
    i, j = floor(u), floor(v)
    u, v = u-i, v-j
    u, v = u*u*(3-2*u), v*v*(3-2*v)
    a = (i*3391+j*1879) & 65535
    return ((1-u)*LUT[a] + u*LUT[(a+3391)&65535])*(1-v) + \
           ((1-u)*LUT[(a+1879)&65535] + u*LUT[(a+5270)&65535])*v

def rough(u, v):
    return noise(u,v,4)*.5 + noise(u,v,13)*.32 + noise(u,v,38)*.18

def gauss(u, v):
    return exp(-u*u-v*v)

def impact(c, x, y, marks, steel=False):
    for a,b,r in marks:
        dx, dy = (x-a)/r, (y-b)/r
        if abs(dx)>4 or abs(dy)>4:
            continue
        angle = atan2(dy, dx)
        d = hypot(dx,dy)*(1 + .10*sin(7*angle+1.3) + .08*cos(5*angle) +
                          .15*noise(dx,dy,4))
        c = tint(c,-(23 if steel else 48)*sat(1-d*.29))
        if d<1.32:
            # The exposed lip is oxidised on steel and soiled on masonry.
            lip = (105,72,49) if steel else (133,118,95)
            c = blend(c,tint(lip, -15*dy+10*noise(x,y,53)),smooth(1.3,.85,d))
            pit = (17,19,17) if steel else (64,59,51)
            c = blend(c,tint(pit,9*dy+7*noise(x,y,42)), smooth(.84,.53,d))
    return c

def scorch(x, y):
    # A soft, broken-edged soot fan from the torn bay onto the flags.
    dx,dy = (x-2.74)/.69, (y+1.03+.25*(x-2.74))/.46
    if abs(dx)>2.8 or abs(dy)>2.8:
        return 0
    a = atan2(dy,dx)
    r = hypot(dx,dy) * (1 + .09*sin(8*a) + .24*noise(x,y,9) +
                         .13*noise(x,y,26) + .09*sin(23*a))
    return sat(.86*smooth(1.74,.1,r) + .09*gauss(dx+.6,dy))

def street(x, y):
    if y>8.8:
        return blend(street_detail(x,y),street_detail(x,9-y),smooth(8.80,8.90,y))
    return street_detail(x,y)

def street_detail(x, y):
    x, y = x-3, y-4.5
    k, t = abs(x), abs(y)
    grit = rough(x,y)
    m = 9*grit + 3*noise(x,y,56) + 5*noise(x,y,1.8)
    # Broad running-bond concrete flags, twin sett gutters, and smaller
    # limestone flags on the two raised strips. No painted traffic markings.
    if k < 1.82:
        row = floor((y+4.5)/.5)
        X = x + 2 + .4*(row%2)
        Y = y + 4.5
        i,j = floor(X/.8),row
        dx, dy = dist_line(X,.8), dist_line(Y,.5)
        edge = min(1.82-k,dx,dy)
        base = (130,126,116)
        m += 6*rand(i,j) - 14*smooth(1.57,1.83,k)
        # Uneven runoff collected alongside the gutter.
        m -= 11*smooth(1.36,1.83,k)*sat(.55+noise(x,y,5,1.8))
        width = .011
    elif k < 2:
        row = floor((k-1.82)/.09)
        Y=y+4.5+.0833*(row%2)
        edge = min(dist_line(k-1.82,.09),dist_line(Y,1/6))
        base = (99,96,88)
        m += 11*rand(row,floor(Y*6)) - 14*smooth(1.90,2,k)
        width = .012
    elif k < 2.14:
        edge = min(k-2,2.14-k,dist_line(y+.5,.5))
        m += 6*rand(6,floor(y*2))
        base = (181,172,151)
        width = .013
    elif k < 2.72:
        row = floor((k-2.14)/.29)
        Y = y+4.5+.25*(row%2)
        edge = min(dist_line(k-2.14,.29),dist_line(Y,.50))
        m += 8*rand(row+12,floor(Y*2)) - 16*smooth(2.53,2.72,k)
        base = (159,152,135)
        width = .011
    else:
        edge = min(k-2.72,3-k,dist_line(y+.5,.50))
        base = (165,156,135)
        width = .013
        m -= 23*gauss((k-RAIL)/.116,dist_line(y,SPACING)/.093)
    edge += .0035*noise(x,y,45)
    m -= 11*smooth(.042,.005,edge) + 35*smooth(width+.004,0,edge)
    m -= 7*smooth(.034,.0,edge)*sat(.4+noise(x,y,22))
    if k < 2.72:
        m -= 26*smooth(.021,.004,abs(t-2.50))
    if k>2.42 and t>3.95:
        m -= 34*smooth(.36,.17,hypot(k-RAIL,t-4.30))
    c = tint(base,m)
    c = blend(c,tint((40,38,32),grit*12),scorch(x,y))
    c = impact(c,x,y,((2.61,-1.12,.079),(2.42,-.87,.041),
                      (2.25,-1.04,.027),(2.51,-1.34,.035)))
    return c

def quay(u, v):
    # A shared, continuous height profile, also used on the two-tile
    # flanks. Fade any run-specific variation before a join.
    row = floor(v/.35)
    q = u + .25*(row%2)
    col = floor(q/.5)
    dx, dy = dist_line(q,.5), dist_line(v,.35)
    # The side walls use the middle two tiles of this six-tile island.
    fade = smooth(.10,.23,dist_line(u,2))
    grain = rough(u+7,v)*fade
    dark = smooth(1.5,5.32,v)
    base = blend((210,199,174),(142,135,120),.21+.64*dark)
    m = (8*rand(col,row) + 4*noise(u,v,53) + 8*noise(u,v,2.8))*fade+11*grain
    # Drips below the cornice and dark wash under the six beam ends.
    thread = .54*noise(u,v,23,1.05) + .46*noise(u,v,8,.55)
    m -= 42*exp(-max(0,v-.35)*2.32)
    m -= fade*(23*sat(.43+thread)*exp(-v*.52) +
               28*sat(.16+thread)*exp(-v*.96))
    m -= 24*smooth(.07,.004,abs(v-.35))
    m -= 15*smooth(.05,.0,abs(v-.245))
    m -= 23*fade*gauss((u-3)/.58,(v-1.06)/.88)
    m -= 21*fade*gauss((abs(u-3)-2.85)/.37,(v-1.02)/.59)
    # Waterline is exactly course 15. A diffuse tide mark extends upwards.
    flood = smooth(4.22,4.65,v+grain*.16)
    tide = smooth(5.21,5.265,v)
    base = blend(base,(116,117,98),.72*flood)
    base = blend(base,(79,85,72),tide)
    m *= 1-.64*tide
    m -= (11*gauss((v-4.38-grain*.08)/.066,0) + 12*smooth(4.46,5.23,v))*(1-tide)
    m -= 10*flood*fade*sat(.38+thread)
    # Worn mortar lines and intermittent chips on both faces of each joint.
    d = min(dx,dy) + .004*noise(u,v,35)*fade
    joint = smooth(.015,.002,d)
    m -= (9*smooth(.047,.003,d) + 36*joint)*(1-tide*.46)
    m -= 13*smooth(.042,.008,d)*fade*sat(.15+noise(u,v,19)*1.6)
    c = tint(base,m)
    moss = smooth(4.42,5.02,v)*fade*sat(.4+noise(u,v,9,6))*smooth(.023,.002,d)
    c = blend(c,(81,94,60),moss)
    return impact(c,u,v,((4.73,1.26,.09),(4.89,1.35,.042),(4.61,1.14,.032),
                         (1.26,2.05,.057),(1.19,2.16,.024)))

def web(u,v,outer):
    t = u-2.56
    h = linear_depth(t)-.072
    b = h-v
    rib = min(abs(t-z) for z in RIBS)
    grain = rough(u,v)
    m = 6*grain + 2*noise(u,v,50) + 3*noise(u,v,16,2)
    m -= 17*smooth(.48,.26,v) + 21*smooth(.105,.014,rib)
    m -= 14*smooth(.115,.0,b) + 9*smooth(.10,0,abs(h-.065-v))
    m -= 10*smooth(2.11,2.56,abs(t))
    c = tint((52,59,55) if outer else (40,45,42),m)
    rust = sat(.35+noise(u,v,17,4)) * (smooth(.13,.03,b)*.64+
                    smooth(.13,.0,rib)*smooth(.58,.19,v)*.64)
    c = blend(c,(104,66,43),rust)
    for y in (.366,h-.053):
        d = hypot(dist_line(t,.10),v-y)
        if d < .027:
            c = tint(c, -16*smooth(.027,.015,d) + 31*smooth(.017,.006,d))
    if outer:
        c = tint(c,-23*gauss((t+1.05)/.56,(v-.39)/.38)*(1+.32*grain))
        c = impact(c,t,v,((-1.015,.567,.103),(-.847,.646,.052),
                           (-.755,.527,.030),(-1.145,.446,.033),(-.93,.78,.025),
                           (.828,.733,.076),(.93,.706,.025),(1.03,.823,.039)),True)
    return c

def trim(p,u,v):
    n = rough(u,v)
    dirt = 11*n + 2*noise(u,v,55)
    if p == 'scar':
        c = trim('fascia',u,v)
        d = (u-1.465)/.35
        plume = gauss(d,v/.37)*(1+.20*noise(u,v,19,2)+.15*n)
        c = blend(c,(48,43,38),sat(.79*plume))
        return impact(c,u,v,((1.36,.12,.046),(1.44,.18,.027),(1.59,.075,.046)))
    if p in ('fascia','cordon','kerb','coping'):
        height = PATCH[p][3]
        f = smooth(.10,.17,dist_line(u,1))
        d = min(v,height-v)
        gap = dist_line(u,.50)
        m = (dirt + 7*rand(floor(u*2),27) - 12*max(0,noise(u,v,21,2)))*f
        m -= 13*smooth(.034,.001,d) + 37*smooth(.016,.002,gap)
        m -= 10*smooth(.045,.0,gap)
        if p == 'fascia':
            m -= 31*smooth(.115,.005,.30-v) + 10*smooth(.035,0,abs(v-.05))
            m -= 24*f*sat(.24+noise(u,v,10,1))*smooth(.29,0,v)
        elif p == 'cordon':
            m -= 39*smooth(.08,.15,v)
        elif p == 'coping':
            m -= 14*smooth(.055,.012,abs(v-.09))
        return tint((193,182,158),m)
    if p == 'block':
        d = min(dist_line(u,.50),dist_line(v,.35))
        return tint((172,161,139), dirt-42*smooth(.018,0,d)-18*smooth(.076,.0,d))
    if p == 'soffit':
        edge = min(dist_line(u,1),dist_line(v,1))
        return tint((92,88,78),dirt-14*smooth(.045,.0,edge)-32*smooth(.36,.0,dist_line(u,3)))
    if p == 'seat':
        d = min(dist_line(u,.50),dist_line(v,.35))
        m = dirt - 22*smooth(.028,.0,d)-28*smooth(.2,0,v)
        m -= 21*smooth(.045,.0,abs(v-.128))
        return tint((171,158,134),m)
    if p == 'foot':
        d = min(u,.42-u)
        m = dirt-31*smooth(.155,.035,v)-22*smooth(.044,.0,abs(v-.34))
        m -= 13*smooth(.032,.0,abs(v-.113)) + 21*smooth(.08,.045,d)
        return tint((196,184,158),m)
    if p == 'cap':
        return tint((202,192,168),dirt - 22*smooth(.055,0,min(u,v,.36-u,.36-v)))
    if p == 'light':
        # Opaque, unlit, smoked glass with a steel frame.
        d = min(u,.16-u,v,.13-v)
        glass = tint((158,153,130),dirt - 21*smooth(.047,.012,d))
        return blend((39,43,39),glass,smooth(.009,.018,d))
    steel = (43,49,46)
    rust = (112,71,48)
    m = .55*dirt + 3*noise(u,v,7,13)
    ox = 0
    if p == 'metal':
        ox = .26*sat(noise(u,v,10,4)+.12)
        m -= 10*smooth(.072,0,min(v,1-v))
    elif p in ('flat','lip'):
        z = .2 if p=='flat' else .075
        edge = min(abs(z-v),v)
        m += 10 - 15*smooth(.016,.0,edge)
        m -= 16*smooth(.012,0,dist_line(u,1.2))
        ox = .60*sat(noise(u,v,13,4)+.08)*smooth(.072,.007,edge)
        if p=='lip':
            r = hypot(dist_line(u,.12), v-.036)
            m += 21*smooth(.020,.006,r)-9*smooth(.025,.012,r)
    elif p in ('rib','post'):
        w = .084 if p=='rib' else .065
        r = abs(u-.5*w)
        m += 15 - 21*smooth(w*.28,w*.51,r)
        ox = .73*sat(.57+noise(u,v,18,5))*max(smooth(.16,.03,v), smooth(.7,.85,v))
        if p=='rib':
            d = hypot(r, dist_line(v-.047,.155))
            m += 26*smooth(.018,.006,d)-14*smooth(.029,.012,d)
    elif p == 'shoe':
        m -= 21*smooth(.018,.001,dist_line(v,.0525))
        ox = .57*sat(.2+noise(u,v,17,4))
    return blend(tint(steel,m),rust,ox)

def bake():
    """Sample base colour directly in atlas space and encode once as sRGB."""
    pixels = array('f',[.23,.235,.215,1]) * (SIZE*SIZE)
    for p,(x0,y0,w,h,density) in PATCH.items():
        fn = {'street':street, 'quay':quay, 'web':lambda u,v:web(u,v,True),
              'webin':lambda u,v:web(u,v,False)}.get(p,lambda u,v:trim(p,u,v))
        for j in range(-4,round(h*density)+4):
            v = min(h-.0001,max(.0001,(j+.5)/density))
            for i in range(-4,round(w*density)+4):
                u = min(w-.0001,max(.0001,(i+.5)/density))
                rgb = fn(u,v)
                idx = 4*((y0+j)*SIZE+x0+i)
                for k in range(3):
                    pixels[idx+k] = sat(rgb[k]/255.0)
        print('Baked',p,flush=True)
    canvas = bpy.data.images.new('Base colour',width=SIZE,height=SIZE,alpha=False,float_buffer=False)
    canvas.pixels.foreach_set(pixels)
    canvas.update()
    scene = bpy.context.scene
    scene.view_settings.view_transform = 'Standard'
    opts = scene.render.image_settings
    opts.file_format,opts.color_mode,opts.quality = 'JPEG','RGB',88
    with tempfile.TemporaryDirectory(dir=str(HERE)) as td:
        jpg = str(Path(td)/'Paris_BridgeFoot.jpg')
        canvas.save_render(jpg,scene=scene)
        atlas = bpy.data.images.load(jpg)
        atlas.pack()
    bpy.data.images.remove(canvas)
    return atlas

def make_materials(img):
    mats = {}
    for name,r,m in [(STONE,.94,0),(PAVING,.91,0),(IRON,.80,.31)]:
        mat = bpy.data.materials.new(name)
        nodes = mat.node_tree.nodes
        shader = nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value = r
        shader.inputs['Metallic'].default_value = m
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = img
        tex.location = (-430,300)
        mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
        mat.use_backface_culling = True
        mats[name] = mat
    return mats

def uv(p,u,v):
    x,y,w,h,d = PATCH[p]
    assert -.0001 <= u <= w+.0001 and -.0001 <= v <= h+.0001, (p,u,v)
    return ((x+u*d)/SIZE,(y+v*d)/SIZE)

class Part:
    """Collect hard-surface faces. Indices are shared, UVs are per corner."""
    def __init__(self, suffix, default):
        self.name = ROOT+'_'+suffix
        self.default = default
        self.verts, self.index, self.faces, self.coords, self.slots = [], {}, [], [], []

    def face(self, points, normal, patch, coords, mat=None):
        a,b,c = [Vector(pt) for pt in points[:3]]
        winding = (b-a).cross(c-a).dot(Vector(normal))
        assert abs(winding)>1.e-8,(points,normal)
        if winding<0:
            points, coords = points[::-1],coords[::-1]
        ids = []
        for pos in points:
            key = tuple(round(x,7) for x in pos)
            if key not in self.index:
                self.index[key] = len(self.verts)
                self.verts.append(key)
            ids.append(self.index[key])
        self.faces.append(ids)
        self.slots.append(mat or self.default)
        self.coords.extend(uv(patch,u,v) for u,v in coords)

    def box(self, a,b, patch='metal', offset=(0,0), skip='', mat=None, mapping=None):
        """Box in world space with optional projections per face.
        Lowercase denotes the low end of each axis, uppercase the high end."""
        assert all(x<y for x,y in zip(a,b)),(a,b)
        for k,f in enumerate('xXyYzZ'):
            if f in skip:
                continue
            axis = k//2
            i,j = [i for i in range(3) if i!=axis]
            pts, tex = [], []
            p = patch
            normal = [0,0,0]
            normal[axis] = 1 if k%2 else -1
            for s,t in ((a,a),(b,a),(b,b),(a,b)):
                pt = list((a,b)[k%2])
                pt[i],pt[j] = s[i],t[j]
                pts.append(pt)
                if mapping and f in mapping:
                    p, fn = mapping[f]
                    tex.append(fn(*pt))
                else:
                    tex.append((offset[0]+s[i]-a[i],offset[1]+t[j]-a[j]))
            self.face(pts,normal,p,tex,mat)

    def build(self, root, materials):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts, [], self.faces)
        names = list(dict.fromkeys(self.slots))
        for name in names:
            mesh.materials.append(materials[name])
        for f,name in zip(mesh.polygons,self.slots):
            f.material_index = names.index(name)
        layer = mesh.uv_layers.new(name='UVMap')
        layer.uv.foreach_set('vector',array('f',(t for pair in self.coords for t in pair)))
        mesh.update()
        assert not mesh.validate(verbose=True)
        obj = bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = root
        mesh.calc_loop_triangles()
        print(self.name,len(mesh.loop_triangles),'triangles')
        return obj

stone = Part('Stone',STONE)
iron = Part('Iron',IRON)

def rect(u,v,w,h):
    return [(u,v),(w,v),(w,h),(u,h)]

def mirrorbox(part, x,y, halfx,halfy,bottom,top, *args, **kwargs):
    part.box((x-halfx,y-halfy,bottom),(x+halfx,y+halfy,top),*args,**kwargs)

def cornice(start,end,out,offset=0):
    """Rounded .10-high cordon with its furthest point on the water edge."""
    a,b,n = Vector(start),Vector(end),Vector(out)
    section = [(0,-.25),(.043,-.25),(.060,-.270),(.060,-.301),
               (.045,-.330),(0,-.350)]
    run = (b-a).length
    path = [a+n*d+Vector((0,0,z)) for d,z in section]
    for i,(p,q) in enumerate(zip(path,path[1:])):
        normal = n*(p.z-q.z)+Vector((0,0,(q-p).dot(n)))
        stone.face([p,p+b-a,q+b-a,q],normal,'cordon',
                   rect(offset,.03*i,offset+run,.03*(i+1)))

def landing(s):
    # The water-facing run continues right up to the tile boundaries. The
    # adjoining side faces are set back six hundredths under the side cordon.
    def wall(x0,y0,x1,y1,n,u):
        length = hypot(x1-x0,y1-y0)
        stone.face([(x0,y0,-.25),(x1,y1,-.25),(x1,y1,-5.6),(x0,y0,-5.6)],
                   n,'quay',rect(u,.25,u+length,5.6))
    wall(-3,s*2.56,3,s*2.56,(0,-s,0),0)
    cornice((-3,s*2.56,0),(3,s*2.56,0),(0,-s,0))
    for f in (-1,1):
        wall(f*2.94,s*2.56,f*2.94,s*4.50,(f,0,0),2.06)
        cornice((f*2.94,s*2.56,0),(f*2.94,s*4.50,0),(f,0,0),.06)
    wall(-2.94,s*4.5,2.94,s*4.5,(0,s,0),.06)
    # Two small wall returns close the joint behind the connecting faces.
    for f in (-1,1):
        wall(f*3,s*2.56,f*3,s*2.62,(f,0,0),.06)
        wall(f*2.94,s*2.62,f*3,s*2.62,(0,s,0),.06)
    # Close the submerged foot with the dark underside material.
    stone.face([(-2.94,s*2.56,-5.6),(2.94,s*2.56,-5.6),
                (2.94,s*4.5,-5.6),(-2.94,s*4.5,-5.6)],(0,0,-1),
               'soffit',rect(.06,0,5.94,1))

def decks():
    # Load-bearing slab and two raised pavement strips. Central clear width 4.
    stone.face([(-2,-4.5,0),(2,-4.5,0),(2,4.5,0),(-2,4.5,0)],(0,0,1),
               'street',rect(1,0,5,9),PAVING)
    for f in (-1,1):
        x,X = 2*f,3*f
        # A shallow fracture in the outside arris. The two broken contours
        # are inset from the top and side planes, entirely inside the strip.
        fracture = [(-1.208,0,0),(-1.15,.052,.059),(-1.075,.079,.108),
                    (-1.019,.042,.073),(-.96,.046,.045),(-.90,0,0)]
        chipped = [(3-inset,y,.05) for y,inset,drop in fracture] if f>0 else []
        top = [(x,-4.5,.05),(X,-4.5,.05)]+chipped+[(X,4.5,.05),(x,4.5,.05)]
        stone.face(top,(0,0,1),'street',[(i+3,j+4.5) for i,j,z in top],PAVING)
        for a,b in [(-4.5,-2.5),(-2.5,2.5),(2.5,4.5)]:
            stone.face([(x,a,.05),(x,b,.05),(x,b,0),(x,a,0)],
                       (-f,0,0),'kerb',rect(0,.018,b-a,.068),PAVING)
            damaged = f>0 and a==-2.5
            broken = [(3,y,.05-drop) for y,inset,drop in fracture] if damaged else []
            edge = [(X,a,.05)]+broken+[(X,b,.05),(X,b,-.25),(X,a,-.25)]
            stone.face(edge,(f,0,0),'scar' if damaged else 'fascia',
                       [(y-a,.05-z) for xx,y,z in edge])
            if damaged:
                for i in range(len(broken)-1):
                    fragment = list(dict.fromkeys([chipped[i],chipped[i+1],broken[i+1],broken[i]]))
                    stone.face(fragment,(1,0,1),'scar',[(y-a,.05-z) for xx,y,z in fragment])
        for x0,x1,z in ((-3,-2,.05),(-2,2,0),(2,3,.05)):
            stone.face([(x0,4.5*f,z),(x1,4.5*f,z),(x1,4.5*f,-.25),(x0,4.5*f,-.25)],
                       (0,f,0),'fascia',rect(x0+3,.05-z,x1+3,.30))
        landing(f)
    for a,b in [(-2.56,-2),(-2,-1),(-1,0),(0,1),(1,2),(2,2.56)]:
        stone.face([(-3,a,-.25),(3,a,-.25),(3,b,-.25),(-3,b,-.25)],
                   (0,0,-1),'soffit',rect(0,0,6,b-a))
    for f in (-1,1):
        for s in (-1,1):
            stone.face([(2.94*f,2.56*s,-.25),(3*f,2.56*s,-.25),
                        (3*f,4.50*s,-.25),(2.94*f,4.50*s,-.25)],
                       (0,0,-1),'soffit',rect(0,0,1.94,.06))

def bearing(x,s):
    # Stone corbel with sloping underside, bed plate and dark bearing pad.
    c = x if x==0 else (2.745 if x>0 else -2.745)
    section = [(2.56,-.85),(2.19,-.85),(2.19,-.98),(2.48,-1.31),(2.56,-1.31)]
    for f in (-1,1):
        stone.face([(c+f*.245,s*y,z) for y,z in section],(f,0,0),'seat',
                   [(.45-(2.56-y),-z-.85) for y,z in section])
    for (y,z),(Y,Z) in zip(section,section[1:]):
        stone.face([(c-.245,s*y,z),(c+.245,s*y,z),(c+.245,s*Y,Z),(c-.245,s*Y,Z)],
                   (0,s*(Z-z),y-Y),'seat',
                   rect(0,0 if z==Z else -z-.85,.49,abs(Y-y) if z==Z else -Z-.85))
    mirrorbox(iron,x,2.384*s,.135,.14,-.85,-.745,'shoe',skip='zZ')

def parapets():
    # Little limestone sill beneath the rail. One stone has broken away.
    for f in (-1,1):
        ranges = [(-4.16,0),(0,4.16)] if f<0 else [(-4.16,-1.295),(-.76,4.16)]
        for a,b in ranges:
            pos = (a+4.5)%.5
            coords = {
                'Z':('coping',lambda x,y,z:(pos+y-a,x-f*RAIL+.09)),
                'x':('kerb',lambda x,y,z:(pos+y-a,.096-z)),
                'X':('kerb',lambda x,y,z:(pos+y-a,.096-z))}
            mirrorbox(stone,f*RAIL,(a+b)/2,.09,(b-a)/2,.05,.096,
                      'block',skip='z'+('yY' if f<0 else ('y' if a< -4 else 'Y')),mapping=coords)
        for s in (-1,1):
            x,y = RAIL*f,4.30*s
            # Plain squared limestone terminal with a shallow weathering bevel.
            mirrorbox(stone,x,y,.16,.16,.05,.34,'foot',(.050,.05),skip='Zz')
            for j in range(4):
                i = (j+1)%4
                ring = [(-1,-1),(1,-1),(1,1),(-1,1)]
                def point(idx,r,h):
                    a,b = ring[idx]
                    return (x+a*r,y+b*r,h)
                sides = [point(j,.16,.34),point(i,.16,.34),
                         point(i,.135,.367),point(j,.135,.367)]
                stone.face(sides,(0,0,1),'foot',[(.05,.37),(.37,.37),(.345,.407),(.075,.407)])
            stone.face([point(j,.135,.367) for j in range(4)],(0,0,1),'cap',
                       rect(.045,.045,.315,.315))

def girders():
    for x in (-2.85,0,2.85):
        # Upper flange is continuous. The web and lower flange share
        # longitudinal stations, so no slits open along the fish-belly curve.
        mirrorbox(iron,x,0,.139,2.56,-.318,-.25,'lip',skip='yYZ',
                  mapping={'z':('metal',lambda X,y,z:(y+2.56,X-x+.139))})
        for y,Y in zip(KNOTS,KNOTS[1:]):
            d,D = depth(y),depth(Y)
            a,b = y+2.56,Y+2.56
            for f in (-1,1):
                fx = x + f*.033
                edge = x + f*.139
                iron.face([(fx,y,-.318),(fx,Y,-.318),(fx,Y,-D+.072),(fx,y,-d+.072)],
                          (f,0,0),'web' if f*x>0 else 'webin',
                          [(a,.318),(b,.318),(b,D-.072),(a,d-.072)])
                iron.face([(edge,y,-d),(edge,Y,-D),(edge,Y,-D+.072),(edge,y,-d+.072)],
                          (f,0,0),'lip',rect(a,0,b,.072))
            for z in (0,.072):
                iron.face([(x-.139,y,-d+z),(x+.139,y,-d+z),
                           (x+.139,Y,-D+z),(x-.139,Y,-D+z)],
                          (0,0,1 if z else -1),'metal',rect(a,.2,b,.478))
        for s in (-1,1):
            bearing(x,s)
        if x:
            f = 1 if x>0 else -1
            for y in RIBS:
                # Three visible faces per welded stiffener, cut to meet flange.
                half = .042 if abs(y)>2 else .032
                inner,outer = x+f*.033,x+f*.121
                for t in (-1,1):
                    Y = y+t*half
                    h = linear_depth(Y)-.072
                    iron.face([(inner,Y,-h),(outer,Y,-h),(outer,Y,-.318),(inner,Y,-.318)],
                              (0,t,0),'metal',rect(.4,.1,.488,h-.218))
                h,H = linear_depth(y-half)-.072,linear_depth(y+half)-.072
                iron.face([(outer,y-half,-h),(outer,y+half,-H),
                           (outer,y+half,-.318),(outer,y-half,-.318)],(f,0,0),'rib',
                          [(.042-half,0),(.042+half,0),(.042+half,H-.318),(.042-half,h-.318)])
    # Four transverse floor beams under the sidewalk and deck.
    for y in (-1.8,-.6,.6,1.8):
        for f in (-1,1):
            mirrorbox(iron,1.425*f,y,1.39,.051,-.54,-.25,'metal',skip='xXZ')
            mirrorbox(iron,1.425*f,y,1.39,.095,-.58,-.54,'lip',skip='xX')

def strut(start,finish,width,thick,guide=(1,0,0),cap=False):
    """Closed rectangular section for the deformed upper rail and pickets."""
    a,b = Vector(start),Vector(finish)
    axis = (b-a).normalized()
    normal = axis.cross(Vector(guide)).normalized()
    cross = normal.cross(axis)
    u,v = .5*width*cross,.5*thick*normal
    rim = [-u-v,u-v,u+v,-u+v]
    for i,n in enumerate((-normal,cross,normal,-cross)):
        p,q = rim[i],rim[(i+1)%4]
        iron.face([a+p,b+p,b+q,a+q],n,'flat',rect(.12,0,.12+(a-b).length,(p-q).length))
    if cap:
        for end,sign in ((a,-1),(b,1)):
            iron.face([end+r for r in rim],axis*sign,'metal',rect(.3,.1,.3+width,.1+thick))

def torn_panel():
    # Railing has sprung toward the water. A section is gone, and the free
    # ends hang at different heights. Nothing crosses the tile edge.
    x = RAIL
    a,b,c = (x,-1.391,.324),(2.879,-1.24,.311),(2.961,-1.092,.237)
    d,e = (2.937,-.893,.27),(x,-.679,.324)
    f,g,h,i = (x,-1.391,.13),(2.876,-1.17,.086),(2.866,-.873,.113),(x,-.679,.13)
    for p,q in [(a,b),(b,c),(d,e)]:
        strut(p,q,.066,.032,cap=True)
    for p,q in [(f,g),(h,i)]:
        strut(p,q,.039,.024,cap=True)
    for p,q in [((2.846,-1.29,.107),(2.857,-1.29,.315)),
                ((2.874,-1.174,.09),(2.921,-1.165,.277)),
                ((2.858,-.85,.11),(2.923,-.871,.279)),
                ((2.837,-.766,.126),(2.868,-.771,.305))]:
        strut(p,q,.017,.017)

def lamp(x,y):
    mirrorbox(iron,x,y,.058,.058,.332,.400,'shoe',skip='z')
    mirrorbox(iron,x,y,.027,.027,.40,.579,'post',(.005,.12),skip='zZ')
    mirrorbox(iron,x,y,.083,.083,.567,.593,'flat',skip='Z')
    mirrorbox(iron,x,y,.08,.08,.593,.723,'light',skip='zZ')
    mirrorbox(iron,x,y,.099,.099,.723,.746,'flat',skip='')

def railings():
    for f in (-1,1):
        x = f*RAIL
        for j in range(-6,7):
            y = j*SPACING
            mirrorbox(iron,x,y,.0325,.0325,.096,.308,'post',skip='zZ')
            if abs(j)==3:
                lamp(x,y)
        runs = [(-ENDS,0),(0,ENDS)] if f==-1 else [(-ENDS,-1.38),(-.69,ENDS)]
        for a,b in runs:
            mirrorbox(iron,x,(a+b)/2,.036,(b-a)/2,.308,.34,'flat',skip='yY',
                      mapping={k:('flat',lambda X,Y,Z:(Y-a,X-x+.036)) for k in 'zZ'})
            mirrorbox(iron,x,(a+b)/2,.019,(b-a)/2,.118,.142,'metal',skip='yY',
                      mapping={k:('metal',lambda X,Y,Z:(Y-a,X-x+.019)) for k in 'zZ'})
        for j in range(-6,6):
            if f==1 and j==-2:
                torn_panel()
                continue
            for i in range(1,6):
                y = (j+i/6)*SPACING
                mirrorbox(iron,x,y,.009,.009,.142,.308,'metal',(.81,.23),skip='zZ')

def share_texture():
    """Keep one glTF texture as well as one image.

    The exporter can allocate a separate identical texture record for each
    shader graph. Collapse these aliases without touching the binary chunk.
    """
    data = ASSET.read_bytes()
    n = struct.unpack_from('<I',data,12)[0]
    doc = json.loads(data[20:20+n])
    textures = doc['textures']
    if len(textures)==1:
        return
    assert all(tex.get('source')==0 and
               tex.get('sampler')==textures[0].get('sampler') for tex in textures)
    doc['textures'] = textures[:1]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index'] = 0
    chunk = json.dumps(doc,separators=(',',':'),allow_nan=False).encode('utf8')
    chunk += b' ' * (-len(chunk)%4)
    binary = data[20+n:]
    header = struct.pack('<4sIII4s',b'glTF',2,20+len(chunk)+len(binary),len(chunk),b'JSON')
    ASSET.write_bytes(header+chunk+binary)

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = bpy.data.objects.new(ROOT,None)
    bpy.context.collection.objects.link(root)
    decks()
    parapets()
    girders()
    railings()
    tri = sum(len(poly)-2 for obj in (stone,iron) for poly in obj.faces)
    assert tri<=3000,tri
    materials = make_materials(bake())
    for part in (stone,iron):
        part.build(root,materials)
    bpy.context.view_layer.update()
    status = bpy.ops.export_scene.gltf(
        filepath=str(ASSET),export_format='GLB',export_yup=True,
        export_apply=True,export_materials='EXPORT',export_texcoords=True,
        export_normals=True,export_tangents=False,export_animations=False,
        export_cameras=False,export_lights=False,export_skins=False,
        export_morph=False,export_image_format='AUTO',export_jpeg_quality=88,
        export_image_quality=88,export_keep_originals=False,export_extras=False)
    assert 'FINISHED' in status
    share_texture()
    print('Export complete',ASSET,flush=True)
    inspect_file(checked=False)

def write_notes(counts,bounds,bytesize,materials,checked):
    detail = ('Verified by importing the exported model in a fresh Blender process. '
              'Imported triangle counts agree with the GLB index buffers.'
              if checked else 'GLB structure checked. Fresh import pending.')
    def span(i):
        return f'{bounds[0][i]:.3f} to {bounds[1][i]:.3f}'
    NOTES.write_text(f"""# Paris steel-and-stone footbridge

An original single span with three curved plate girders, stone bearing shelves and two full-width abutments. The middle four tiles are clear and flush at height 0. Raised flagstone walks carry the railings and four unlit lanterns. A torn bay on the +X side aligns with a scorch on the paving and impacts on the girder.

## Export

{detail}

| Object | Type | Parent | Triangles | Materials |
| --- | --- | --- | ---: | --- |
| `{ROOT}` | Empty | None | 0 | None |
| `{ROOT}_Stone` | Mesh | `{ROOT}` | {counts[ROOT+'_Stone']:,} | Stone, Paving |
| `{ROOT}_Iron` | Mesh | `{ROOT}` | {counts[ROOT+'_Iron']:,} | Iron |
| **Total** | | | **{sum(counts.values()):,}** | |

- `bridge-foot.glb` is {bytesize:,} bytes. Coordinates are glTF Y-up in game tiles.
- Bounds are X {span(0)}, Y {span(1)}, Z {span(2)}. The root pivot is (0, 0, 0), at deck centre.
- {', '.join(materials)} share a single baked 1024 × 1024 base-colour JPEG at quality 88, embedded in a bufferView with no URI. Repeated parts reuse UV regions.
- No camera, lighting, animation or preview scenery is exported.

## Design decisions

- The bridge has no pier. The lowest points are the quay footings at −5.60. The kit's −6.00 depth applies to river piers.
- The abutment faces are 0.06 landward of Z ±2.50. The cordons reach the water edges. The clear crossing uses steel railings in place of a solid parapet across the approaches.
- Thin square steel bars keep the railings open with an opaque JPEG. Weathering, impacts and mortar are baked into the base colour.

Run `/opt/homebrew/bin/blender -b --factory-startup --python build_bridge_foot.py` in this directory to rebuild the model, check the GLB and render the preview.
""",encoding='utf8')

def inspect_file(checked):
    data = ASSET.read_bytes()
    magic,version,size,n,kind = struct.unpack_from('<4s4I',data)
    assert (magic,version,size,kind)==(b'glTF',2,len(data),0x4E4F534A)
    assert size<1500000
    doc = json.loads(data[20:20+n])
    assert not any(doc.get(k) for k in ('animations','skins','cameras'))
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert len(doc['images'])==len(doc['textures'])==1
    for im in doc['images']:
        assert 'bufferView' in im and 'uri' not in im
        assert im['mimeType']=='image/jpeg'
        bv = doc['bufferViews'][im['bufferView']]
        start = 28+n+bv.get('byteOffset',0)
        jpeg = data[start:start+bv['byteLength']]
        assert jpeg.startswith(b'\xff\xd8') and jpeg.endswith(b'\xff\xd9')
        print('Embedded JPEG, bufferView',im['bufferView'],'no URI, bytes',len(jpeg))
    materials = sorted(m['name'] for m in doc['materials'])
    assert materials==['Iron','Paving','Stone']
    for mat in doc['materials']:
        pbr = mat['pbrMetallicRoughness']
        assert doc['textures'][pbr['baseColorTexture']['index']]['source']==0
        assert pbr['roughnessFactor']>=.75
    nodes = doc['nodes']
    root = next(i for i,obj in enumerate(nodes) if obj['name']==ROOT)
    assert len(nodes)==3 and len(doc['meshes'])==2
    assert doc['scenes'][doc.get('scene',0)]['nodes']==[root]
    assert set(nodes[root]['children'])==set(range(3))-{root}
    counts = {}
    positions = []
    for obj in nodes:
        assert obj.get('translation',[0]*3)==[0]*3
        assert obj.get('rotation',[0,0,0,1])==[0,0,0,1]
        assert obj.get('scale',[1]*3)==[1]*3 and 'matrix' not in obj
        if 'mesh' not in obj:
            continue
        tri = 0
        for p in doc['meshes'][obj['mesh']]['primitives']:
            assert p.get('mode',4)==4
            assert 'TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
            count = doc['accessors'][p['indices']]['count']
            assert count%3==0
            tri += count//3
            positions.append(doc['accessors'][p['attributes']['POSITION']])
        counts[obj['name']]=tri
    assert sum(counts.values())<=3000
    bounds = [[op(p[key][i] for p in positions) for i in range(3)]
              for key,op in (('min',min),('max',max))]
    print('glTF XYZ bounds',bounds,'triangles',counts,'total',sum(counts.values()))
    print('Materials',materials,'GLB file size',size,flush=True)
    for a,b in zip(bounds[0]+bounds[1],[-3,-5.6,-4.5,3,.746,4.5]):
        assert abs(a-b)<=.02, (a,b)
    if checked:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        status = bpy.ops.import_scene.gltf(filepath=str(ASSET))
        assert 'FINISHED' in status
        pts = []
        imported = {}
        bpy.context.view_layer.update()
        for obj in bpy.context.scene.objects:
            parent = obj.parent.name if obj.parent else None
            print('Object',obj.name,obj.type,'parent',parent)
            if obj.type=='EMPTY':
                assert obj.name==ROOT and parent is None and obj.location.length<1e-6
                continue
            assert obj.type=='MESH' and parent==ROOT
            mesh = obj.data
            mesh.calc_loop_triangles()
            imported[obj.name]=len(mesh.loop_triangles)
            assert len(mesh.uv_layers)==1
            print(' ',len(mesh.loop_triangles),'triangles, materials',[m.name for m in mesh.materials])
            for vert in mesh.vertices:
                x,y,z = obj.matrix_world @ vert.co
                pts.append((x,z,-y))
        extent = [[op(p[i] for p in pts) for i in range(3)] for op in (min,max)]
        print('Reimported GLB glTF bounds',extent,'total triangles',sum(imported.values()))
        assert all(abs(x-y)<.0001 for a,b in zip(bounds,extent) for x,y in zip(a,b))
        assert imported==counts and len(bpy.context.scene.objects)==3
        images = [i for i in bpy.data.images if i.type=='IMAGE']
        print('Reimported textures',[(i.name, list(i.size)) for i in images])
        assert len(images)==1 and list(images[0].size)==[SIZE,SIZE]
        print('Fresh import checks passed',flush=True)
    write_notes(counts,bounds,size,materials,checked)

def preview():
    """Preview the actual imported GLB. No scenery exists at export time."""
    scene = bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=12
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.cycles.glossy_bounces=1
    scene.cycles.use_denoising=True
    scene.cycles.seed=431
    scene.render.resolution_x=1440
    scene.render.resolution_y=1260
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.film_transparent=False
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=0
    scene.world=bpy.data.worlds.new('Cloud cover')
    sky = scene.world.node_tree.nodes.get('Background')
    sky.inputs['Color'].default_value=(.83,.90,1,1)
    sky.inputs['Strength'].default_value=.83

    def matte_surface(name,color,vertices):
        rgb = tuple(((v/255+.055)/1.055)**2.4 for v in color)
        mat = bpy.data.materials.new(name)
        bsdf = mat.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value=(*rgb,1)
        bsdf.inputs['Roughness'].default_value=1
        bsdf.inputs['Specular IOR Level'].default_value=.12
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices,[],[[0,1,2,3]])
        mesh.materials.append(mat)
        scene.collection.objects.link(bpy.data.objects.new(name,mesh))

    matte_surface('Water',(99,114,105),[(-50,-50,-5.25),(50,-50,-5.25),
                                     (50,50,-5.25),(-50,50,-5.25)])
    for f in (-1,1):
        a,b = sorted([4.501*f,50*f])
        matte_surface('Street',(89,90,89),[(-50,a,0),(50,a,0),(50,b,0),(-50,b,0)])
        edge = 4.501*f
        matte_surface('Street side',(99,97,89),[(-50,edge,-5.4),(50,edge,-5.4),
                                              (50,edge,0),(-50,edge,0)])
    def area(name,loc,power,diameter,color):
        light=bpy.data.lights.new(name,'AREA')
        light.shape='DISK'
        light.size=diameter
        light.energy=power
        light.color=color
        source=bpy.data.objects.new(name,light)
        scene.collection.objects.link(source)
        source.location=loc
        source.rotation_euler=(Vector((0,0,-1))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    area('Silver sky',(5,-4,10),490,8,(1,.94,.84))
    area('Bounce',(-6,3,6),215,7,(.84,.91,1))
    area('River fill',(8.6,0,4.55),650,8.5,(.98,.99,1))
    camera=bpy.data.cameras.new('River view')
    camera.type='ORTHO'
    camera.ortho_scale=12.85
    obj=bpy.data.objects.new('River view',camera)
    scene.collection.objects.link(obj)
    scene.camera=obj
    altitude = radians(48)
    azimuth = radians(18.5)
    eye=Vector((cos(altitude)*cos(azimuth),-cos(altitude)*sin(azimuth),sin(altitude)))
    target=Vector((0,0,-2.19))
    obj.location=target+eye*32
    obj.rotation_euler=(-eye).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath=str(HERE/'preview.png')
    bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    if '--verify-bridge' in sys.argv:
        inspect_file(checked=True)
        preview()
    else:
        build()
        # Independent factory-startup file, to catch accidental dependencies
        # on source meshes, procedural materials or external image files.
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup',
                        '--python-exit-code','1','--python',str(Path(__file__).resolve()),
                        '--','--verify-bridge'],cwd=str(HERE),check=True)
