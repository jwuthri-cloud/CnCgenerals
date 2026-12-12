"""Original Paris plane trees. Run in Blender 5.3 with -b --factory-startup --python build_trees.py.

The atlas is painted in pixels with its origin at top left. All modelling uses Blender
coordinates. The normal Blender glTF exporter does the conversion to Y up.
"""
import bpy
from mathutils import Vector
import math
from math import sin, cos, pi, tau, sqrt, atan2, hypot, floor, radians
from pathlib import Path
import random
import struct
import sys
import os
import zlib
import json
import subprocess

HERE = Path(__file__).resolve().parent
SPECS = [
    ('plane-tree', 'Paris_PlaneTree', 1500, 290),
    ('plane-tree-bare', 'Paris_PlaneTreeBare', 1000, 0),
    ('plane-tree-fallen', 'Paris_PlaneTreeFallen', 1200, 176),
]
SIZE, TILE = 1024, 336
V = Vector
UP = V((0, 0, 1))


def clamp(t, lo=0., hi=1.):
    return max(lo, min(t, hi))


def mix(a, b, k):
    return tuple(round(i + (j-i)*k) for i, j in zip(a, b))


def tint(rgb, offset):
    return tuple(max(0, min(255, round(x+offset))) for x in rgb)


def png_chunk(tag, data):
    return (struct.pack('>I', len(data)) + tag + data +
            struct.pack('>I', zlib.crc32(tag+data)))


class Paint:
    """Small scanline painter and a lossless 8-bit RGBA PNG writer."""
    def __init__(self):
        self.rows = [bytearray((76, 70, 55, 255)*SIZE) for i in range(SIZE)]

    def pixel(self, x, y, rgb):
        self.rows[y][4*x:4*x+4] = bytes((*rgb, 255))

    def line(self, a, b, radius, rgb, end=None):
        ax, ay = a
        dx, dy = b[0]-ax, b[1]-ay
        n = max(1, int(max(abs(dx), abs(dy))*1.6))
        for i in range(n+1):
            t = i/n
            r = radius if end is None else (1-t)*radius + t*end
            x, y = round(ax+t*dx), round(ay+t*dy)
            for j in range(-int(r), int(r)+1):
                w = int(sqrt(r*r-j*j))
                self.rows[y+j][(x-w)*4:(x+w+1)*4] = bytes((*rgb,255))*(2*w+1)

    def polygon(self, points, shader):
        # Intersect non-convex leaf contours at pixel centres.
        scans = {}
        for (x,y), (u,v) in zip(points, points[1:]+points[:1]):
            if y == v:
                continue
            for j in range(math.ceil(min(y,v)), math.ceil(max(y,v))):
                scans.setdefault(j, []).append(x + (j-y)*(u-x)/(v-y))
        for j, xs in scans.items():
            xs.sort()
            for l, r in zip(xs[::2], xs[1::2]):
                for i in range(math.ceil(l), math.ceil(r)):
                    self.pixel(i, j, shader(i,j))

    def encode(self):
        header = struct.pack('>IIBBBBB', SIZE, SIZE, 8, 6, 0, 0, 0)
        data = b''.join(b'\0'+r for r in self.rows)
        return (b'\x89PNG\r\n\x1a\n' + png_chunk(b'IHDR',header) +
                png_chunk(b'IDAT', zlib.compress(data, 9)) + png_chunk(b'IEND',b''))


# From apex down to the petiole. Two lateral lobes on each side of the
# terminal lobe, with unequal teeth and wide sinuses like a plane leaf.
HALF = [(0,1),(.096,.784),(.157,.827),(.15,.662),(.234,.713),(.181,.518),
        (.285,.568),(.293,.651),(.351,.61),(.55,.714),(.494,.552),
        (.556,.57),(.446,.42),(.507,.424),(.302,.286),(.426,.303),
        (.458,.354),(.59,.292),(.522,.229),(.555,.194),(.353,.129),
        (.413,.09),(.22,.056),(.17,-.014),(.083,-.039),(0,0)]


def paint_spray(p, tile, fallen):
    rng = random.Random(176 + tile*73)
    x0, y0 = TILE*(tile%2), TILE*(tile//2)
    palettes = ([(68,78,54),(92,104,65),(113,125,86),(100,107,66)],
                [(71,73,50),(89,95,61),(111,108,68),(109,92,66)])
    base = palettes[fallen][tile]
    blank = bytes((*base,0))*TILE
    for j in range(y0, y0+TILE):
        p.rows[j][x0*4:(x0+TILE)*4] = blank
    # Target leaf centres, axes clockwise from vertical, and approximate lengths.
    # Staggered left and right shoots retain individual leaves on the perimeter.
    layout = [(.20,.29,-57,.25), (.43,.17,-13,.273), (.66,.205,31,.26),
              (.833,.375,68,.254), (.83,.634,107,.246), (.665,.797,144,.257),
              (.337,.814,-140,.25), (.169,.572,-81,.253), (.57,.414,41,.303),
              (.363,.608,-114,.31), (.373,.389,-37,.283), (.608,.644,127,.307),
              (.501,.536,7,.276)]
    omit = [(), (2,6), (4,10), (0,5,12)][tile]
    def xy(x,y):
        return (x0+TILE*x, y0+TILE*y)
    def twig(a,b,r):
        p.line(a,b,r,(63,54,38),r*.63)
        p.line(a,b,r*.52,(112,96,61),r*.33)
    root, junction, end = xy(.48,.959),xy(.511,.57),xy(.448,.297)
    twig(root,junction,3.1)
    twig(junction,end,2.15)
    leaves = []
    for i,(s,t,angle,h) in enumerate(layout):
        if i in omit:
            continue
        a = radians(angle+rng.uniform(-25,25))
        length = h*rng.uniform(.92,1.11)
        width = length*rng.uniform(.84,1.02)
        s += rng.uniform(-.04,.04)
        t += rng.uniform(-.041,.041)
        def local(x,y):
            return (width*cos(a)*x + length*sin(a)*(y-.436),
                    width*sin(a)*x - length*cos(a)*(y-.436))
        path = HALF + [(-x,y) for x,y in HALF[-2:0:-1]]
        offsets = [local(x*rng.uniform(.937,1.062), y+rng.uniform(-.021,.021))
                   for x,y in path]
        s = clamp(s, .02-min(o[0] for o in offsets), .98-max(o[0] for o in offsets))
        t = clamp(t, .02-min(o[1] for o in offsets), .98-max(o[1] for o in offsets))
        pts = [xy(s+x,t+y) for x,y in offsets]
        orig = xy(s-.436*length*sin(a),t+.436*length*cos(a))
        twig(xy(.49,.38+(.43*t)),orig,1.75)
        leaves.append((pts,orig,a,length*TILE,width*TILE,i))
    for pts, (ox,oy), a,h,w,i in leaves:
        ca,sa = cos(a),sin(a)
        def pos(x,y):
            return (ox+w*x*ca+h*y*sa,oy+w*x*sa-h*y*ca)
        color = base
        if (tile==3 and i in (1,6,9)) or (tile==1 and i==4):
            color = (119,106,66) if not fallen else (129,99,69)
        color = tint(color, rng.randrange(-12,12)+(4 if i>=8 else -4))
        color = (color[0]+rng.randrange(-4,6),color[1],color[2]+rng.randrange(-3,5))
        shades = {j:tint(color,j) for j in range(-20,24)}
        def blade(x,y):
            u = ((x-ox)*ca+(y-oy)*sa)/w
            v = ((x-ox)*sa-(y-oy)*ca)/h
            # Small value changes at the folds give each broad blade a midrib.
            k = (3 if u<0 else -3) + int(12*v) - 6
            if abs(u) > .21 and v < 1.19*abs(u):
                k += 4
            return shades[k]
        p.polygon(pts,blade)
        vein = tint(mix(color,(169,152,99),.25),3)
        for side in (-1,1):
            for x,y in [(.46,.62),(.456,.245)]:
                p.line(pos(0,.045),pos(side*x,y),.87,vein)
            for v in (.35,.56):
                p.line(pos(0,v),pos(.109*side,v+.13),.6,tint(color,9))
        p.line(pos(0,0),pos(0,.865),1.12,tint(vein,4),.51)
    total = sum(row[x0*4+3:(x0+TILE)*4:4].count(255) for row in p.rows[y0:y0+TILE])
    print('  spray',tile,len(leaves),'blades, %.1f%% coverage' % (100*total/TILE**2))


def noise_field(seed):
    """Smooth repeatable value noise for flaking bark and weathering."""
    rng = random.Random(seed)
    lut = [rng.uniform(-1.,1.) for n in range(65536)]
    def noise(x,y):
        i,j = floor(x),floor(y)
        x,y = x-i,y-j
        x,y = x*x*(3.-2.*x),y*y*(3.-2.*y)
        index = (j*391+i)&65535
        a,b,c,d = lut[index],lut[(index+1)&65535],lut[(index+391)&65535],lut[(index+392)&65535]
        return (a+(b-a)*x)*(1.-y) + (c+(d-c)*x)*y
    return noise


def paint_bark(p, kind):
    n = noise_field(422)
    # Main bole on the right. The strip below the foliage holds thinner branches.
    for offset, width, start, height in [(672,352,0,1024),(500,172,672,352)]:
        limb = start != 0
        for j in range(height):
            v = j/height
            for i in range(width):
                u = i/width
                x,y = (i+12, j+80)
                warp = 6*n(x*.065,y*.052)+3*n(x*.147,y*.096)+1.9*n(x*.33,y*.27)
                a,b = x+warp,y+warp*.8
                patch = n(a/39,b/57)+.45*n(a/18,b/21)+.23*n(a/9,b/10)
                patch += .19*n(a*.016,b*.012) - (.53*v**3 if not limb else 0.)
                if patch < -.49:
                    col = (87,85,69)
                elif patch < -.08:
                    col = (111,109,87)
                elif patch < .23:
                    col = (132,128,103)
                elif patch < .28:
                    col = (104,98,76)
                elif patch < .61:
                    col = (165,157,129)
                elif patch < .68:
                    col = (139,130,104)
                else:
                    col = (193,182,152)
                streak = n((x+warp*.38)/3.4,y/46)
                shade = (6*n(x*.192,y*.159)+7*streak+6*n(a*.06,b*.016))
                if streak < -.68:
                    shade -= 12
                if limb:
                    shade -= 11 + (12 if kind==1 else 0)
                else:
                    shade -= (11*v+30*v**8) if kind!=2 else 6
                if kind and not limb:
                    # Peeling impact scars, blackened margins and pale exposed ribbons.
                    for cx,cy,sx,sy in ([(.833,.603,.077,.153),(.31,.368,.098,.107),
                                          (.929,.26,.048,.071)] if kind==1 else
                                         [(.837,.71,.059,.166),(.55,.31,.064,.095)]):
                        dy = (v-cy)/sy
                        if abs(dy) > 1.85:
                            continue
                        dx = (u-cx)/sx+.36*dy+.13*warp+.27*streak
                        dist = abs(dx)*.93+abs(dy)**1.25+.155*n(x/5,y/33)
                        if dist < 1.75:
                            dark = clamp((1.76-dist)*1.2)
                            col = mix(col,(50,43,37),dark)
                            if dist < .84:
                                col = (92,67,47)
                            if dist < .666:
                                col = mix((111,81,53),(178,139,90),clamp(.52+streak))
                            if dist < .34:
                                col = (61,46,35)
                p.pixel(offset+i,start+j,tint(col,round(shade/3)*3))
    # Hairline fissures with broken edges. The card and iron tiles stay clear.
    rng = random.Random(330)
    for j in range(200):
        x,y = rng.randrange(684,1008),rng.randrange(11,961)
        for q in range(rng.randrange(2,8)):
            end=(int(clamp(x+rng.randrange(-2,3),679,1016)),y+rng.randrange(2,8))
            under=p.rows[y][x*4:x*4+3]
            p.line((x,y),end,.8,tint(under,-17))
            x,y=end


def paint_grate_and_timber(p):
    n = noise_field(2041)
    # One cast panel with a split down the middle, radiating slots and rolled rims.
    for j in range(336):
        for i in range(336):
            x,y = i-167.5,j-167.5
            a,b = abs(x),abs(y)
            m,r = max(a,b),hypot(x,y)
            angle = atan2(y,x)
            spoke = abs(sin(20*angle))*r/20
            ring = min(abs(r-d) for d in (66,91,121,148))
            value = 0
            col = (49,54,50)
            if r<63:
                col=(44,38,31)
                value=8*n(x*.3,y*.3)-20*clamp((65-r)/15)
            elif m>159:
                value=-16
            elif m>151 or ring<2.6:
                value=10 if (m>157 or ring<1.3) else 0
            elif spoke < 2.1:
                value=4
            elif r<148:
                value=-28 if spoke>3.4 and ring>4 else -14
            else:
                value=-18 if abs(a-b)>5 and m<147 else 0
            if a < 1.2:
                value-=14
            bolt = hypot(a-138,b-138)
            if bolt<6:
                value=16 if bolt<3.9 else -19
            value+=4*n(x/6,y/7)+3*n(x/22,y/26)-10*clamp((96-r)/38)
            p.pixel(i,j+672,tint(col,round(value/2)*2))
    # Split longitudinal fibres, then weathered end grain.
    for j in range(352):
        for i in range(164):
            x,y = i,j
            if j<180:
                v = n((x+2*n(x/9,y/40))*.31,y/69)
                d = 21*v+11*n(x/14,y/57)+6*n(x/3,y/3)
                if v<-.68:
                    d-=30
                col = (169,136,92)
            else:
                r = hypot(x-81,y-266)+4*n(x/15,y/18)
                d = 10*sin(r*.82)+7*n(x/6,y/7)-clamp((r-55)/22)*28
                col = (152,120,81)
            p.pixel(i+336,j+672,tint(col,round(d/3)*3))


def atlas(kind):
    p = Paint()
    if kind != 1:
        for tile in range(4):
            paint_spray(p,tile,kind==2)
    paint_bark(p,kind)
    paint_grate_and_timber(p)
    return p.encode()


# Mesh assembly. UV seams are per loop, so the bark still shades continuously.
class Part:
    def __init__(self, name):
        self.name = name
        self.verts, self.faces, self.uvs, self.slots, self.smooth = [], [], [], [], []

    def point(self, v):
        self.verts.append(V(v))
        return len(self.verts)-1

    def face(self, indices, uv, mat, smooth=False):
        self.faces.append(indices)
        self.uvs.extend([(x/SIZE, 1-y/SIZE) for x,y in uv])
        self.smooth.append(smooth)
        self.slots.append(mat)

    def place(self, parent, materials):
        name = parent.name+'_'+self.name
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        assert not mesh.validate(verbose=True)
        uv = mesh.uv_layers.new(name='UVMap')
        uv.uv.foreach_set('vector', [v for pair in self.uvs for v in pair])
        mats = list(dict.fromkeys(self.slots))
        for slot in mats:
            mesh.materials.append(materials[slot])
        for f,m,s in zip(mesh.polygons,self.slots,self.smooth):
            f.material_index = mats.index(m)
            f.use_smooth = s
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        return obj


def polar(a, r=1., z=0.):
    return V((r*cos(a), r*sin(a), z))


def grate(part):
    # Low bevel and a flat upper casting. The texture continues over the bevel.
    corners = [(-1,-1),(1,-1),(1,1),(-1,1)]
    rings, coords = [], []
    for r,z,pixels in [(.153,0,166),(.153,.0075,161),(.149,.010,158)]:
        rings.append([part.point((x*r,y*r,z)) for x,y in corners])
        coords.append([(168+x*pixels,840-y*pixels) for x,y in corners])
    part.face(rings[0][::-1], coords[0][::-1], 'Iron')
    for k in range(2):
        for i in range(4):
            j = (i+1)%4
            idx = [(k,i),(k,j),(k+1,j),(k+1,i)]
            part.face([rings[t][l] for t,l in idx],[coords[t][l] for t,l in idx],'Iron')
    part.face(rings[2],coords[2],'Iron')


def torn_end(part, ring, centre, axis, u, v, radius, rng, start, length):
    """Bark wraps around a jagged lip, with sapwood sloping back into the break."""
    count = len(ring)
    outward = -axis if start else axis
    lip, torn, heights, grain = [], [], [], []
    for i,idx in enumerate(ring):
        a = tau*i/count
        h = (rng.uniform(.06,.36) if i%2 else rng.uniform(.65,1.5))*length
        heights.append(h)
        radial = part.verts[idx]-centre
        lip.append(part.point(centre + radial*rng.uniform(.9,1.07) + outward*h))
        torn.append(part.point(centre + radial*rng.uniform(.52,.77) + outward*h*.67))
        grain.append((418+55*cos(a),938-55*sin(a)))
    heart = part.point(centre+outward*length*.08)
    def end_face(ids,uv,mat):
        if start:
            ids,uv = ids[::-1],uv[::-1]
        part.face(ids,uv,mat,False)
    for i in range(count):
        j = (i+1)%count
        x,y = 510+151*i/count,510+151*(i+1)/count
        s,t = 341+154*i/count,341+154*(i+1)/count
        hi,hj = (heights[k]/length for k in (i,j))
        end_face([ring[i],ring[j],lip[j],lip[i]],
                 [(x,937),(y,937),(y,937-hj*115),(x,937-hi*115)],'Bark')
        end_face([lip[i],lip[j],torn[j],torn[i]],
                 [(s,749-hi*44),(t,749-hj*44),(t,839-hj*19),(s,839-hi*19)],'Wood')
        end_face([torn[i],torn[j],heart], [grain[i],grain[j],(418,938)],'Wood')
    # Separate pointed fibres seated inside the split.
    for k in range(3 if count>=10 else 2):
        angle = tau*(k+.27)/3+1.14
        root = centre+(u*cos(angle)+v*sin(angle))*radius*.36
        peak = part.point(root + outward*rng.uniform(.91,1.67)*length +
                          (u*cos(angle)+v*sin(angle))*radius*.48)
        base=[part.point(root+(u*cos(a)+v*sin(a))*radius*.26-outward*.1*radius)
              for a in (0,tau/3,2*tau/3)]
        for i in range(3):
            end_face([base[i],base[(i+1)%3],peak],
                     [(348+37*i,838),(381+37*i,838),(363+37*i,687)],'Wood')


def branch(part, path, sides, seed, bole=False, snap=0., butt=0., flare=0.):
    """Tapered, irregular section swept with a parallel-transport frame."""
    rng = random.Random(seed)
    pts = [V(p[:3]) for p in path]
    radii = [p[3] for p in path]
    distance = [0.]
    for a,b in zip(pts,pts[1:]):
        distance.append(distance[-1]+(b-a).length)
    first = (pts[1]-pts[0]).normalized()
    u = V((1,0,0)) if abs(first.z)>.68 else V((0,-1,0))
    if abs(u.dot(first))>.94:
        u = UP.copy()
    rings, frames = [],[]
    shape = [rng.uniform(.934,1.066) for i in range(sides)]
    for k,(centre,rad) in enumerate(zip(pts,radii)):
        axis = (pts[min(k+1,len(pts)-1)]-pts[max(k-1,0)]).normalized()
        if k==0 and centre.z==0:
            axis = UP.copy()
        v = axis.cross(u).normalized()
        u = v.cross(axis).normalized()
        frames.append((axis,u,v))
        loop = []
        for i in range(sides):
            a = tau*i/sides+.035*sin(k*1.8+i*5)
            r = shape[i]*rad*rng.uniform(.976,1.024)
            if k<2 and i%2==0:
                r += flare*(1 if k==0 else .32)
            loop.append(part.point(centre+r*(u*cos(a)+v*sin(a))))
        rings.append(loop)
    if bole:
        x0,x1,y0,y1 = (677,1018,1017,8)
    else:
        x0 = 506 + rng.randrange(29)
        x1 = min(666, x0+round(clamp(2*pi*radii[0]*950,68,155)))
        y0 = 1017 - rng.randrange(0,60)
        y1 = max(679, y0-round(distance[-1]*740))
    for k in range(len(pts)-1):
        ya,yb = [y0+(y1-y0)*distance[i]/distance[-1] for i in (k,k+1)]
        for i in range(sides):
            j = (i+1)%sides
            x = x0+(x1-x0)*i/sides
            X = x0+(x1-x0)*(i+1)/sides
            part.face([rings[k][i],rings[k][j],rings[k+1][j],rings[k+1][i]],
                      [(x,ya),(X,ya),(X,yb),(x,yb)],'Bark',True)
    for index,broken in [(0,butt),(-1,snap)]:
        if broken:
            torn_end(part,rings[index],pts[index],*frames[index],radii[index],
                     rng,index==0,broken)
        elif index<0 or pts[index].z == 0:
            order = list(range(sides))
            if index==0:
                order.reverse()
            part.face([rings[index][i] for i in order],
                      [(601+39*cos(tau*i/sides),892-39*sin(tau*i/sides)) for i in order],
                      'Bark')


ARM_ANGLES = [radians(a) for a in (-3,65,140,204,281)]
# The unbroken street tree and the shell-damaged specimen share pollard shoulders.
def standing(bare):
    wood = Part('Timber')
    plate = Part('Grate')
    grate(plate)
    path = [(0,0,0,.054),(.001,.002,.057,.051),(.003,.004,.14,.046),
            (-.005,.003,.404,.043),(.001,-.006,.632,.046),
            (.008,0,.709,.056),(.013,.006,.799,.045)]
    if bare:
        path += [(-.006,.014,.936,.039),(.014,.029,1.038,.036)]
    else:
        path += [(-.006,.014,.936,.039),(.024,.035,1.203,.026),(-.046,.07,1.566,.006)]
    branch(wood,path,10,214,bole=True,snap=.108 if bare else 0,flare=.009)
    for i,a in enumerate(ARM_ANGLES):
        sign = (1,-1,1,-1,1)[i]
        def arm(r,side,z,radius):
            pt = polar(a,r,z)+polar(a+pi/2,side*sign)
            return (*pt,radius)
        lift = [.0,.034,.067,-.047,-.03][i]
        height = [1.414,1.36,1.491,1.29,1.323][i]
        path = [arm(.009,0,.734+lift,.033),
                arm(.106,.012,.812+lift,.031),
                arm(.21,-.015,.933+lift,.026),
                arm([.337,.308,.305,.346,.331][i],.027,1.058+lift,.020),
                arm([.411,.347,.356,.389,.336][i],[.015,.013,.078,.017,-.006][i],height-.157,.014),
                arm([.445,.442,.407,.50,.447][i],[.127,.026,.031,.078,-.038][i],height,.004)]
        if bare and i in [1,4]:
            if i==4:
                path[2] = arm(.228,-.095,.836,.028)
            branch(wood, path[:(4 if i==1 else 3)],8,310+i,snap=.088 if i==1 else .081)
            continue
        # Each intact fork bends into its own light gap.
        def shoot(r,side,z,radius):
            stretch = [1.,.88,1.08,.91,.84][i]
            return arm(r*stretch,side*[1.15,.92,.86,1.04,1.03][i],
                       z+[.043,0,-.04,.025,-.026][i],radius)
        branch(wood,path,7 if bare else 6,310+i)
        for k in range(2):
            if k==0:
                side = [(*path[2][:3],.016),shoot(.278,-.091,1.013+lift,.014),
                        shoot(.434,-.133,1.091+lift,.009),shoot(.488,[-.191,-.211,-.199,-.147,-.207][i],1.211+lift,.003)]
            else:
                side = [(*path[3][:3],.0135),shoot(.3,.111,1.176+lift,.011),
                        shoot(.371,[.174,.157,.207,.157,.157][i],height-.044,.007),
                        shoot([.324,.36,.4,.338,.36][i],[.243,.192,.28,.174,.218][i],height+.044,.0028)]
            if i==0 and k==0:
                side[3] = shoot(.559,-.167,1.164,.003)
            branch(wood,side,5 if bare else 4,710+i*3+k)
            if bare:
                tips = {
                    (0,0): [(.501,-.095,1.181),(.535,-.059,1.25)],
                    (0,1): [(.437,.185,height-.013),(.474,.219,height+.037)],
                    (2,0): [(.459,-.206,1.231),(.451,-.287,1.287)],
                    (2,1): [(.437,.185,height-.013),(.474,.219,height+.037)],
                    (3,0): [(.501,-.091,1.128),(.555,-.042,1.208)],
                    (3,1): [(.437,.185,height-.013),(.474,.219,height+.037)]
                }
                elbow,tip = tips[i,k]
                branch(wood,[(*side[2][:3],.0065),shoot(*elbow,.004),
                             shoot(*tip,.00125)],3,880+i*5+k)
        if bare and i==2:
            branch(wood,[(*path[4][:3],.008),shoot(.374,-.023,height-.077,.0055),
                          shoot(.386,-.039,height+.038,.0015)],3,893+i)
        if bare and i==3:
            branch(wood,[(*path[4][:3],.006),arm(.469,-.061,height-.15,.004),
                         arm(.526,-.092,height-.098,.002),arm(.569,-.1,height-.1,.0012)],3,455+i)
        if bare and i==0:
            branch(wood,[(*path[4][:3],.006),arm(.481,.008,height-.119,.004),
                         arm(.512,-.023,height-.063,.002),arm(.55,.006,height+.034,.0012)],3,455+i)
    return [wood,plate]


def fallen():
    wood, stump = Part('Timber'),Part('Stump')
    # The lower trunk has sheared forward. Both sides retain torn fibres.
    branch(stump,[(-.907,0,0,.071),(-.91,0,.055,.058),(-.922,.003,.13,.054),
                  (-.914,.004,.193,.048)],12,837,bole=True,snap=.096,flare=.022)
    branch(wood,[(-.768,-.008,.11,.061),(-.637,.004,.073,.055),(-.44,.013,.051,.046),
                 (-.175,-.007,.053,.048),(-.057,-.002,.083,.056),(.067,.023,.105,.046),
                 (.23,.063,.134,.035),(.403,.054,.176,.025),(.724,.127,.235,.007)],
           10,394,bole=True,butt=.091)
    # Each branch has a load-bearing bend close to the pavement.
    boughs = [
        [(-.064,0,.08,.034),(.081,-.104,.066,.029),(.181,-.171,.047,.022),
         (.357,-.199,.086,.017),(.532,-.288,.116,.011),(.701,-.333,.22,.005)],
        [(.015,.014,.084,.034),(.096,.123,.061,.028),(.259,.238,.038,.023),
         (.431,.242,.071,.016),(.625,.326,.097,.009),(.813,.311,.177,.005)],
        [(-.011,.005,.097,.032),(.12,-.051,.211,.026),(.301,-.019,.258,.019),
         (.405,-.069,.341,.014),(.61,-.119,.393,.011),(.726,-.1,.474,.005)],
        [(.229,.062,.137,.027),(.363,.107,.241,.021),(.487,.173,.264,.017),
         (.614,.201,.286,.012),(.804,.18,.355,.008),(.916,.087,.362,.004)]]
    for i,path in enumerate(boughs):
        branch(wood,path,5,234+i)
        sign = (-1 if i%2==0 else 1)
        for k in (2,3):
            x,y,z,r = path[k]
            s = sign if k==2 else -sign
            branch(wood,[(x,y,z,r*.68),
                         (x+.093,y+s*.061,z+.092,.011),
                         (x+.292,y+s*.14,z+.163,.0028)],3 if k==3 else 4,348+i*10+k)
    branch(wood,[(.053,.02,.107,.022),(.102,.08,.202,.016),
                 (.19,.125,.294,.013)],6,550,snap=.045)
    # Clip only the underside of the contact points, leaving flat rests at z=0.
    for pt in wood.verts:
        pt.z = max(0.,pt.z-.010)
    return [wood,stump]


def crowns(down):
    rng = random.Random(831 if down else 291)
    part = Part('Leaves')
    if down:
        groups = [
            ((.328,-.194,.143),(.201,.157,.115),38),
            ((.421,.211,.125),(.213,.138,.106),39),
            ((.734,.052,.176),(.205,.248,.143),57),
            ((.562,-.123,.319),(.216,.156,.102),42)]
    else:
        groups = [(polar(a,d,z),r,count) for a,d,z,r,count in zip(
            [radians(x) for x in (-6,73,138,204,288)], [.417,.405,.381,.423,.404], [1.234,1.276,1.31,1.22,1.138],
            [(.219,.233,.238),(.239,.184,.265),(.231,.252,.243),(.229,.203,.228),
             (.218,.206,.185)], [40,41,42,43,39])]
        groups += [((-.032,-.004,1.46),(.326,.303,.224),76)]
        # Small sprays trailing from the lower edge and the eastern fork.
        groups += [((-.18,-.123,1.12),(.053,.036,.052),4),
                   ((.39,.154,1.39),(.067,.037,.059),5)]
    for centre,radii,count in groups:
        for i in range(count):
            # A stratified distribution of directions and a jittered depth.
            f = 2*(i+rng.random())/count-1
            outward = polar(tau*(i*.61803398875+rng.uniform(-.076,.076)),
                            sqrt(1.-f*f),f)
            depth = rng.uniform(.12,1.)**.42
            pos = V(centre)+V([depth*a*r for a,r in zip(outward,radii)])
            # Vary tilt and roll independently. Some cards cut through the others
            # at steep angles to keep the silhouettes open from street level.
            jitter = V([rng.uniform(-.77,.77) for _ in range(3)])
            normal = (outward*.96+jitter+UP*(1.19 if down else .84)).normalized()
            if i%7==0:
                normal = polar(rng.random()*tau,1.,rng.uniform(-.3,.43)).normalized()
            if normal.z<0:
                normal.negate()
            across = normal.cross(UP).normalized()
            along = normal.cross(across)
            roll = rng.uniform(-pi,pi)
            right = cos(roll)*across+sin(roll)*along
            top = normal.cross(right)
            width = rng.triangular(.178,.265,.216) if down else rng.triangular(.179,.293,.215)
            h = width*rng.uniform(.85,1.11)
            if down:
                # The tips of the lower sprays splay out onto the pavement.
                extension = (abs(right.z)*width+abs(top.z)*h)*.5
                pos.z = max(pos.z,extension+.003)
            corners = [pos+right*(sx*.5*width)+top*(sy*.5*h)
                       for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            exposure = .57*outward.z*depth+.72*depth+rng.uniform(-.26,.26)
            roll_tile = rng.random()
            if down:
                if pos.z<.115 or exposure<.26:
                    tile = 0 if roll_tile<.69 else 3
                else:
                    tile = (3 if roll_tile<.39 else 2 if roll_tile<.63 else 1)
            else:
                exposure += .68*(pos.z-1.24)
                if pos.z<1.015 or exposure < .32:
                    tile = 0
                elif exposure>.925 and roll_tile<.61:
                    tile = 2
                elif roll_tile>.81:
                    tile = 3
                else:
                    tile = 1
            l,b = tile%2*TILE,(tile//2+1)*TILE
            r,t = l+TILE,b-TILE
            part.face([part.point(q) for q in corners],
                      [(l+1,b-1),(r-1,b-1),(r-1,t+1),(l+1,t+1)],'Leaves')
    assert len(part.faces) == SPECS[2 if down else 0][3]
    # Fit the complete quads including their transparent corners, before export.
    lower = (.089,-.44,.003) if down else (-.7,-.7,.773)
    upper = (1.,.44,.529) if down else (.7,.7,1.80)
    for d in range(3):
        lo = min(v[d] for v in part.verts)
        hi = max(v[d] for v in part.verts)
        for p in part.verts:
            p[d] = lower[d]+(upper[d]-lower[d])*(p[d]-lo)/(hi-lo)
    return part


def make_material(name, image):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = name!='Leaves'
    tree = mat.node_tree
    shader = tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = .96
    shader.inputs['Metallic'].default_value = 0.
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.location = (-640,265)
    tree.links.new(tex.outputs['Color'], shader.inputs['Base Color'])
    if name=='Leaves':
        gate = tree.nodes.new('ShaderNodeMath')
        gate.operation = 'ROUND'   # exported by Blender as a MASK with cutoff 0.5
        gate.location = (-338,-123)
        tree.links.new(tex.outputs['Alpha'],gate.inputs[0])
        tree.links.new(gate.outputs[0],shader.inputs['Alpha'])
    return mat


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build(kind):
    slug, name, limit, cards = SPECS[kind]
    print('Building',name,flush=True)
    reset()
    root = bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(root)
    parts = fallen() if kind==2 else standing(kind==1)
    if cards:
        parts.append(crowns(kind==2))
    if kind==2:
        # The broken stump is the negative X extremum. Fit just that end.
        stump = parts[1].verts
        shift = -1.-min(v.x for v in stump)
        for v in stump:
            v.x += shift
    count = sum(len(face)-2 for part in parts for face in part.faces)
    print('  triangles before export',count,flush=True)
    assert count<=limit,(name,count,limit)
    png = HERE/('.'+slug+'-atlas.png')
    data = atlas(kind)
    png.write_bytes(data)
    try:
        image = bpy.data.images.load(str(png))
        image.name = name+'_Atlas'
        image.pack()
        mats = {m:make_material(m,image) for m in sorted({s for part in parts for s in part.slots})}
        for part in parts:
            part.place(root,mats)
        bpy.ops.object.select_all(action='SELECT')
        bpy.context.view_layer.objects.active = root
        result = bpy.ops.export_scene.gltf(
            filepath=str(HERE/(slug+'.glb')), export_format='GLB',use_selection=True,
            export_yup=True, export_apply=True,export_materials='EXPORT',
            export_texcoords=True, export_normals=True, export_keep_originals=False,
            export_image_format='AUTO',export_animations=False,export_cameras=False,
            export_lights=False,export_skins=False,export_morph=False)
        assert result == {'FINISHED'}
        share_atlas(HERE/(slug+'.glb'),name)
    finally:
        png.unlink(missing_ok=True)


def load_glb(path):
    raw = path.read_bytes()
    magic,ver,size,jlen,tag = struct.unpack_from('<4sIII4s',raw)
    assert (magic,ver,size,tag)==(b'glTF',2,len(raw),b'JSON')
    chunks = raw[20+jlen:]
    assert struct.unpack_from('<I4s',chunks) == (len(chunks)-8,b'BIN\0')
    return json.loads(raw[20:20+jlen]), chunks


def share_atlas(path, name):
    """Coalesce duplicate references from Blender. Leave the binary chunk intact."""
    glb, chunks = load_glb(path)
    assert len(glb['images'])==1 and all(t==glb['textures'][0] for t in glb['textures'])
    glb['textures'] = glb['textures'][:1]
    glb['images'][0]['name'] = name+'_Atlas'
    for mat in glb['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index'] = 0
        if mat['name']=='Leaves':
            assert mat['alphaMode']=='MASK' and mat['doubleSided']
            mat['alphaCutoff'] = .5
    data = json.dumps(glb,separators=(',',':')).encode()
    data += b' '*(-len(data)%4)
    header = struct.pack('<4sIII4s',b'glTF',2,20+len(data)+len(chunks),len(data),b'JSON')
    path.write_bytes(header + data + chunks)


def import_tree(slug, name):
    assert bpy.ops.import_scene.gltf(filepath=str(HERE/(slug+'.glb')))=={'FINISHED'}
    return bpy.data.objects[name]


def asphalt():
    """A preview-only material with fine aggregate and one-tile survey lines."""
    mat = bpy.data.materials.new('Asphalt')
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = 1.
    tex = nodes.new('ShaderNodeTexCoord').outputs['Object']
    def noise(scale):
        node = nodes.new('ShaderNodeTexNoise')
        links.new(tex,node.inputs['Vector'])
        node.inputs['Scale'].default_value = scale
        node.inputs['Detail'].default_value = 2
        return node.outputs['Fac']
    def op(action,a,b):
        node = nodes.new('ShaderNodeMath')
        node.operation = action
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)):
                node.inputs[i].default_value = v
            else:
                links.new(v,node.inputs[i])
        return node.outputs[0]
    split = nodes.new('ShaderNodeSeparateXYZ')
    links.new(tex,split.inputs[0])
    x,y = [op('ABSOLUTE',op('PINGPONG',op('ADD',s,.5),.5),0) for s in split.outputs[:2]]
    grid = op('LESS_THAN',op('MINIMUM',x,y),.00265)
    fac = op('ADD',op('ADD',op('MULTIPLY',noise(178),.55),
                      op('MULTIPLY',noise(5.5),.32)),op('MULTIPLY',grid,.35))
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (.047,.052,.058,1)
    ramp.color_ramp.elements[1].color = (.192,.198,.211,1)
    links.new(fac,ramp.inputs[0])
    links.new(ramp.outputs[0],shader.inputs['Base Color'])
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.0004))
    bpy.context.object.data.materials.append(mat)


def preview(draft=False):
    reset()
    scene = bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples = 5 if draft else 32
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.transparent_max_bounces = 80
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 1
    scene.render.resolution_x,scene.render.resolution_y = (1500,630) if draft else (2600,1040)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.filepath = str(HERE/('draft.png' if draft else 'preview.png'))
    scene.view_settings.view_transform='Standard'
    scene.world = bpy.data.worlds.new('Diffuse sky')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=(.89,.94,1,1)
    sky.inputs[1].default_value=.69
    angle,elev = radians(34),radians(50)
    right,forward = polar(angle),polar(angle+pi/2)
    for (slug, name, _, _),(u,v) in zip(SPECS,[(-1.69,-.6),(-.122,-.612),(1.474,-.147)]):
        root = import_tree(slug,name)
        root.location=right*u+forward*(v/sin(elev))
    asphalt()
    def place(obj,pos):
        obj.location = pos
        obj.rotation_euler = (-pos).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add()
    cam = scene.camera = bpy.context.object
    place(cam,9*(-forward*cos(elev)+UP*sin(elev)))
    cam.data.type='ORTHO'
    cam.data.ortho_scale = 5.28
    bpy.ops.object.light_add(type='AREA')
    key=bpy.context.object
    place(key,V((-2.6,-3.4,6.7)))
    key.data.shape='DISK'
    key.data.size=5.8
    key.data.energy=515
    key.data.color=(1,.953,.863)
    bpy.ops.render.render(write_still=True)


def audit_binary(path, root_name, cards):
    """Check GLB containers, primitives and the embedded PNG directly on disk."""
    doc,chunks = load_glb(path)
    assert path.stat().st_size < 1_000_000
    assert not any(doc.get(k) for k in ('animations','cameras','skins','extensions'))
    assert len(doc['scenes'])==1 and len(doc['scenes'][0]['nodes'])==1
    root = doc['nodes'][doc['scenes'][0]['nodes'][0]]
    assert root['name']==root_name and 'mesh' not in root
    assert len(root['children'])==len(doc['meshes'])==len(doc['nodes'])-1
    assert len(doc['buffers'])==1 and 'uri' not in doc['buffers'][0]
    assert len(doc['images'])==len(doc['textures'])==1
    assert doc['textures'][0]['source']==0
    image = doc['images'][0]
    assert image['mimeType']=='image/png' and 'bufferView' in image and 'uri' not in image
    view = doc['bufferViews'][image['bufferView']]
    offset = view.get('byteOffset',0)+8
    data = chunks[offset:offset+view['byteLength']]
    assert data[:8]==b'\x89PNG\r\n\x1a\n' and data[-8:-4]==b'IEND'
    assert struct.unpack_from('>IIBB',data,16)==(1024,1024,8,6)
    print('Embedded image',image['name'],'1024 × 1024 RGBA PNG, bufferView',
          image['bufferView'],', no URI,',len(data),'bytes')
    assert 1<=len(doc['materials'])<=5
    leaf = None
    for i,mat in enumerate(doc['materials']):
        pbr = mat['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index']==0 and pbr['metallicFactor']==0
        assert pbr['roughnessFactor']>=.9
        if mat['name']=='Leaves':
            assert mat['alphaMode']=='MASK' and mat['alphaCutoff']==.5 and mat['doubleSided']
            leaf = i
        else:
            assert mat.get('alphaMode','OPAQUE')=='OPAQUE'
    assert (leaf is not None)==bool(cards)
    tri, foliage = 0,0
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            assert prim.get('mode',4)==4
            assert set(prim['attributes'])=={'POSITION','NORMAL','TEXCOORD_0'}
            n = doc['accessors'][prim['indices']]['count']
            assert n%3==0
            tri += n//3
            if prim['material']==leaf:
                foliage += n//3
    assert foliage==cards*2
    return tri


def vector_string(v):
    return '('+', '.join(f'{x:.4f}' if abs(x)>.00005 else '0.0000' for x in v)+')'


def verify(kind):
    slug,name,budget,cards = SPECS[kind]
    path = HERE/(slug+'.glb')
    print('\nChecking',path.name,flush=True)
    expected = audit_binary(path, name, cards)
    reset()
    root = import_tree(slug,name)
    assert root.parent is None and root.type=='EMPTY' and root.location.length<1.e-6
    assert 1 <= len(root.children) <= 3 and len(bpy.context.scene.objects)==1+len(root.children)
    vertices, rows, tri = [],[],0
    print('  object',name,'parent None')
    rows.append(f'| `{name}` | — | — | — |')
    for obj in sorted(root.children,key=lambda x:x.name):
        assert obj.name.startswith(name+'_') and obj.type=='MESH' and obj.parent==root
        mesh = obj.data
        mesh.calc_loop_triangles()
        assert len(mesh.uv_layers)==1
        n = len(mesh.loop_triangles)
        assert all(t.area>1.e-12 for t in mesh.loop_triangles)
        tri += n
        for v in mesh.vertices:
            w = obj.matrix_world @ v.co
            vertices.append((w.x,w.z,-w.y))
        materials = ', '.join(m.name for m in mesh.materials)
        print('  object',obj.name,'parent',obj.parent.name,'materials',materials,'triangles',n)
        rows.append(f'| `{obj.name}` | `{obj.parent.name}` | {n:,} | {materials} |')
    assert tri==expected and tri<=budget
    lo = tuple(min(axis) for axis in zip(*vertices))
    hi = tuple(max(axis) for axis in zip(*vertices))
    x,h,z = (u-l for l,u in zip(lo,hi))
    assert abs(lo[1]) < 1.e-6
    if kind==0:
        assert abs(x-1.4)<.001 and abs(z-1.4)<.001 and abs(h-1.8)<=.05
    elif kind==1:
        assert x<=1.2 and z<=1.2 and 1.4<=h<=1.6
    else:
        assert abs(x-2.)<.001 and z<=.9 and h<=.6
        assert abs(hi[0]+lo[0])<.0001 and abs(hi[2]+lo[2])<.0001
    size = path.stat().st_size
    print(f'  {tri} triangles, {size} bytes, {cards} leaf cards, glTF X Y Z bounds',
          vector_string(lo),vector_string(hi),flush=True)
    details = [
        'Six groups of crossed leaf cards surround five boughs and a central leader. The grate measures 0.306 × 0.306 × 0.010 tiles.',
        'Five primary limbs remain. Two limbs and the central leader have splintered ends. All foliage is stripped. The trunk foot and grate match the healthy tree.',
        'The short stump and sheared butt are at −X. The four flattened groups of green and browned leaves point toward +X. The pivot sits under the centre of the full footprint.'
    ]
    return '\n'.join([
        f'## {path.name}', '',
        f'{tri:,} triangles of {budget:,} allowed · {cards} leaf cards · {size:,} bytes', '',
        f'The footprint and height (X × Z × Y) measure **{x:.4f} × {z:.4f} × {h:.4f}** tiles. '
        f'The glTF bounds (X, Y, Z) run from `{vector_string(lo)}` to `{vector_string(hi)}`.',
        '', details[kind], '', '| Object | Parent | Triangles | Materials |',
        '|---|---|---:|---|', *rows, ''
    ])


def write_notes(reports, rendered=False):
    lines = ['# Paris street trees · Kit 3', '',
             'One unit equals one game tile. The glTF files use Y up and +Z forward. '
             'Both standing trees pivot at the centre of the trunk foot. All three roots sit at the origin, with the lowest vertex at ground level.',
             '', 'Run `/opt/homebrew/bin/blender -b --factory-startup --python build_trees.py` in this directory '
             'to rebuild the three GLBs, check the files, render the preview and refresh these measurements.', '']
    for (slug,name,limit,cards),report in zip(SPECS,reports):
        lines += [report or f'## {slug}.glb\n\n`{name}` · {limit:,} triangle limit · Pending re-import\n']
    if all(reports):
        lines += ['## Verification', '',
                  'Blender 5.3.1 re-imported each GLB into an empty scene in a fresh background process. '
                  'The triangle counts match the glTF index buffers. Bounds include transparent card corners. '
                  'Each model contains one UV set and one embedded 1024 × 1024 RGBA PNG. '
                  'All materials share one base-colour texture. Each image has a `bufferView` and no `uri`.',
                  '', 'The leaf material uses double-sided `MASK` with a cutoff of 0.5. '
                  'The four sprays contain 10–13 lobed leaves each. Darker sprays shade the lower and inner branches. '
                  'The crowns use cards throughout, with no solid filler.', '']
    if rendered:
        lines += ['The preview shows the imported models from 50° above, lit by a broad area light and a diffuse sky. '
                  'Grid lines on the asphalt are one tile apart. The camera, lights and pavement appear only in the preview.',
                  '', '## Limitations', '',
                  'No requested files or model features were omitted. The grate slots and cast ribs are painted into the atlas. '
                  'Verification covers Blender and the GLB structure. Unity and the game runtime were not tested.', '']
    else:
        lines += ['Preview pending.', '']
    (HERE/'NOTES.md').write_text('\n'.join(lines),encoding='utf-8')


def main():
    os.chdir(HERE)
    reports = [None]*len(SPECS)
    if '--' in sys.argv and '--check-trees' in sys.argv[sys.argv.index('--')+1:]:
        for i in range(len(SPECS)):
            reports[i] = verify(i)
            write_notes(reports)
        preview()
        write_notes(reports,rendered=True)
    else:
        write_notes(reports)
        for i in range(len(SPECS)):
            build(i)
        # A fresh process rules out accidentally checking the in-memory sources.
        subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                        '--python',str(Path(__file__).resolve()),'--','--check-trees'],
                       check=True,cwd=str(HERE))


if __name__ == '__main__':
    main()
