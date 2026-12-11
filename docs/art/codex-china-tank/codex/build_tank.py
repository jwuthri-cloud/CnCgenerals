"""Build the original 2041 Line Tank. Run with Blender 5.3.1 in background mode.

The model is authored in tile units. All geometry, the camouflage stencil,
the atlas bake, and the preview set are generated here without external assets.
"""
import bpy
import json
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
from array import array
from pathlib import Path
from mathutils import Vector

BASE = Path(__file__).resolve().parent
RING = Vector((0.0, -0.205, 0.465))
MAT_NAMES = ("Paint", "Dark", "Metal", "Glass", "TeamColor")
PAINT, DARK, METAL, GLASS, TEAM = range(5)
TAU = 2 * math.pi
rng = random.Random(2041)


def lin(x):
    x = x / 255
    return x / 12.92 if x < 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def rgb(code):
    code = code.lstrip("#")
    return tuple(lin(int(code[i:i + 2], 16)) for i in (0, 2, 4)) + (1.0,)


class Assembly:
    def __init__(self, name, pivot=(0, 0, 0)):
        self.name = name
        self.pivot = Vector(pivot)
        self.verts = []
        self.faces = []
        self.styles = []

    def points(self, points):
        first = len(self.verts)
        self.verts.extend(Vector(p) for p in points)
        return list(range(first, len(self.verts)))

    def face(self, indices, mat, wear=False, tone=0.5, smooth=False):
        self.faces.append(tuple(indices))
        self.styles.append((mat, wear, tone, smooth))

    def mesh_object(self, parent, materials):
        mesh = bpy.data.meshes.new(self.name + ' geometry')
        mesh.from_pydata([v - self.pivot for v in self.verts], [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
        obj.location = self.pivot
        for m in materials:
            mesh.materials.append(m)
        # A polygon's per-corner distances to its straight edges interpolate
        # linearly across the face. They provide edge wear in tile units.
        first = array('f')
        second = array('f')
        tones = array('f')
        for poly, (mat, wear, tone, smooth) in zip(mesh.polygons, self.styles):
            poly.material_index = mat
            poly.use_smooth = smooth
            tones.append(tone)
            vs = [self.verts[i] for i in poly.vertices]
            edges = []
            if wear and len(vs) <= 8:
                for a, b in zip(vs, vs[1:] + vs[:1]):
                    edges.append((a, (b - a).cross(poly.normal).normalized()))
            for v in vs:
                distances = [abs((v - a).dot(n)) for a, n in edges]
                distances += [1.] * (8 - len(distances))
                first.extend(distances[:4])
                second.extend(distances[4:])
        mesh.color_attributes.new(name='Edge first', type='FLOAT_COLOR', domain='CORNER')
        mesh.color_attributes.new(name='Edge second', type='FLOAT_COLOR', domain='CORNER')
        mesh.color_attributes['Edge first'].data.foreach_set('color', first)
        mesh.color_attributes['Edge second'].data.foreach_set('color', second)
        mesh.attributes.new(name='Surface tone', type='FLOAT', domain='FACE')
        mesh.attributes['Surface tone'].data.foreach_set('value', tones)
        return obj


def loft(group, rings, mat=PAINT, wear=True, tone=.5, side_mats=None):
    """Solid through matched horizontal outlines, with optional raked faces."""
    if sum(p[0]*q[1] - q[0]*p[1] for p, q in zip(rings[0], rings[0][1:] + rings[0][:1])) < 0:
        rings = [list(reversed(r)) for r in rings]
        if side_mats:
            side_mats = list(reversed(side_mats[:-1])) + side_mats[-1:]
    rows = [group.points(r) for r in rings]
    group.face(rows[0][::-1], mat, False, tone)
    for lower, upper in zip(rows, rows[1:]):
        for j in range(len(lower)):
            k = (j + 1) % len(lower)
            group.face([lower[j], lower[k], upper[k], upper[j]],
                       side_mats[j] if side_mats else mat, wear, tone)
    group.face(rows[-1], mat, wear, tone)


def outline(x, y, w, d, cut):
    a, b = w / 2, d / 2
    c = min(cut, a * .8, b * .8)
    return [(x+i, y+j) for i, j in [(-a+c,-b),(a-c,-b),(a,-b+c),
            (a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]]


def plate(g, xy, bottom, top, mat=PAINT, wear=True, tone=.5):
    def level(z):
        return [(x,y,z(x,y) if callable(z) else z) for x,y in xy]
    loft(g, [level(bottom),level(top)], mat, wear, tone)


def box(g, x,y,z, w,d,h, mat=PAINT, cut=0, tone=.5, wear=True):
    if cut:
        xy = outline(x,y,w,d,cut)
    else:
        xy = [(x-w/2,y-d/2),(x+w/2,y-d/2),
              (x+w/2,y+d/2),(x-w/2,y+d/2)]
    plate(g,xy,z-h/2,z+h/2,mat,wear,tone)


def profile(g, p, q, section, n=16, mat=METAL, smooth=True, tone=.5, phase=0):
    """Surface of revolution. Section entries are axial fraction, radius, material."""
    p, q = Vector(p), Vector(q)
    axis = (q-p).normalized()
    u = axis.cross(Vector((0,0,1)) if abs(axis.z) < .9 else Vector((0,1,0))).normalized()
    v = axis.cross(u)
    circle = [u*math.cos(phase+TAU*i/n) + v*math.sin(phase+TAU*i/n) for i in range(n)]
    rows = []
    for t,r,_ in section:
        c = p + (q-p)*t
        rows.append(g.points([c+r*vec for vec in circle]))
    g.face(rows[0][::-1], mat, False, tone)
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        sm = section[j][2] if section[j][2] is not None else mat
        radial = abs(section[j+1][0] - section[j][0]) > 1e-6
        for i in range(n):
            k=(i+1)%n
            g.face((a[i],a[k],b[k],b[i]),sm,False,tone,smooth and radial)
    g.face(rows[-1],section[-1][2] if section[-1][2] is not None else mat,False,tone)


def rod(g,p,q,r,mat=METAL,n=8,r2=None,tone=.5):
    profile(g,p,q,[(0,r,mat),(1,r if r2 is None else r2,mat)],n,mat,True,tone)


def tube(g, pts, r, mat=METAL, n=6, tone=.5):
    """Joined mitered tubing with a frame transported along its centreline."""
    pts = list(map(Vector,pts))
    dirs = [(b-a).normalized() for a,b in zip(pts,pts[1:])]
    tangents = [dirs[0]] + [(a+b).normalized() for a,b in zip(dirs,dirs[1:])] + [dirs[-1]]
    up = Vector((0,0,1)) if abs(tangents[0].z)<.8 else Vector((0,1,0))
    u = tangents[0].cross(up).normalized()
    rows = []
    for c,t in zip(pts,tangents):
        u = (u-t*u.dot(t)).normalized()
        v = t.cross(u)
        rows.append(g.points([c+r*(u*math.cos(TAU*i/n)+v*math.sin(TAU*i/n)) for i in range(n)]))
    g.face(rows[0][::-1],mat,False,tone)
    for a,b in zip(rows,rows[1:]):
        for i in range(n):
            k=(i+1)%n
            g.face((a[i],a[k],b[k],b[i]),mat,False,tone,True)
    g.face(rows[-1],mat,False,tone)


def surface_solid(g, quad, offset, mat, tone=.5, wear=True):
    points = list(map(Vector,quad))
    off = Vector(offset)
    if (points[1]-points[0]).cross(points[2]-points[0]).dot(off) < 0:
        points.reverse()
    a = g.points(points)
    b = g.points([p+off for p in points])
    g.face(a[::-1],mat,wear,tone)
    g.face(b,mat,wear,tone)
    for j in range(len(a)):
        k=(j+1)%len(a)
        g.face((a[j],a[k],b[k],b[j]),mat,wear,tone)


def bolt(g,x,y,z,r=.009,mat=METAL):
    rod(g,(x,y,z),(x,y,z+.004),r,mat,6)


def grab(g,x,y,z,w=.061,mat=METAL):
    tube(g,[(x-w/2,y,z),(x-w/2,y,z+.011),(x-w/2+.005,y,z+.018),
            (x+w/2-.005,y,z+.018),(x+w/2,y,z+.011),(x+w/2,y,z)],.0038,mat)


def track_path():
    # Parallel curve of a convex wheel envelope in the longitudinal plane.
    corners = [(-.985,.192),(-.792,.096),(.779,.096),(.974,.194),
               (.955,.283),(-.938,.283)]
    pts = []
    for i,p in enumerate(corners):
        a=Vector(p)-Vector(corners[i-1])
        b=Vector(corners[(i+1)%len(corners)])-Vector(p)
        lo,hi = math.atan2(-a.x,a.y),math.atan2(-b.x,b.y)
        while hi < lo: hi += TAU
        steps=max(2,math.ceil((hi-lo)/.15))
        for j in range(steps+1):
            angle=lo+(hi-lo)*j/steps
            pts.append(Vector(p)+.082*Vector((math.cos(angle),math.sin(angle))))
    return pts


def running_gear(g):
    path=track_path()
    lengths=[(path[(i+1)%len(path)]-p).length for i,p in enumerate(path)]
    total=sum(lengths)
    count=50
    def sample(dist):
        dist %= total
        idx=0
        while dist>lengths[idx] and idx<len(lengths)-1:
            dist-=lengths[idx]
            idx+=1
        delta=path[(idx+1)%len(path)]-path[idx]
        return path[idx]+delta*(dist/lengths[idx]),delta.normalized()
    for s in (-1,1):
        cx=s*.514
        # Linked cast shoes with a recessed centre pad and split steel grouser.
        for i in range(count):
            pt,t=sample(total*(i+.5)/count)
            normal=Vector((t.y,-t.x))
            def shoe_point(x,d,h):
                a=pt+t*d+normal*h
                return (cx+x,a.x,a.y)
            span=total/count
            quad=[shoe_point(x,d,-.0095) for x,d in
                  [(-.086,-.45*span),(.086,-.45*span),(.086,.45*span),(-.086,.45*span)]]
            surface_solid(g,quad,(0,normal.x*.0175,normal.y*.0175),DARK,.39,False)
            for side in (() if normal.y > .93 and abs(pt.x) < .91 else (-1,1)):
                footprint=[(side*.006,-.13*span),(side*.078,.01*span),
                           (side*.078,.17*span),(side*.006,.04*span)]
                surface_solid(g,[shoe_point(x,d,.008) for x,d in footprint],
                              (0,normal.x*.006,normal.y*.006),METAL,.36,False)
        # A dark inner band joins the shoes across the articulated gaps.
        rows=[]
        for i in range(count):
            p,t=sample(total*i/count)
            n=Vector((t.y,-t.x))
            rows.append(g.points([(cx+x,p.x+n.x*h,p.y+n.y*h)
                                  for x,h in [(-.075,-.019),(.075,-.019),(.075,-.009),(-.075,-.009)]]))
        for a,b in zip(rows,rows[1:]+rows[:1]):
            for i in range(4):
                k=(i+1)%4
                g.face((a[i],a[k],b[k],b[i]),DARK,False,.32)
        for y in (-.749,-.450,-.15,.15,.450,.749):
            def wheel(a,b,prof,n=20):
                profile(g,(s*a,y,.174),(s*b,y,.174),prof,n,DARK)
            wheel(.441,.581,[(0,.146,DARK),(.89,.148,DARK),(1,.133,DARK),(1,.118,PAINT),
                  (.93,.108,PAINT),(.93,.074,PAINT),(1.02,.049,PAINT)],18)
            rod(g,(s*.587,y,.174),(s*.596,y,.174),.034,PAINT,12,r2=.031,tone=.34)
            for j in range(6):
                a=TAU*j/6
                by,bz=y+.057*math.cos(a),.174+.057*math.sin(a)
                rim=g.points([(s*.578,by+.007*math.cos(s*TAU*k/6),bz+.007*math.sin(s*TAU*k/6)) for k in range(6)])
                tip=g.points([(s*.583,by,bz)])[0]
                for k in range(6):
                    g.face((rim[k],rim[(k+1)%6],tip),METAL,False,.38)
        for y,z,rad,drive in [(-.961,.211,.125,False),(.952,.218,.137,True)]:
            rod(g,(s*.441,y,z),(s*.574,y,z),rad,DARK,18,tone=.37)
            if drive:
                # Alternating root and crest radii form the visible sprocket rim.
                rows=[]
                for x in (.555,.583):
                    rows.append(g.points([(s*x,y+(rad if i%4 in (0,3) else rad+.014)*math.cos(TAU*i/48),
                                           z+(rad if i%4 in (0,3) else rad+.014)*math.sin(TAU*i/48))
                                          for i in range(48)]))
                a,b=rows
                if s<0: a,b=b,a
                g.face(a[::-1],METAL,False,.39)
                g.face(b,METAL,False,.39)
                for i in range(48):
                    k=(i+1)%48
                    g.face((a[i],a[k],b[k],b[i]),METAL,False,.39)
            profile(g,(s*.576,y,z),(s*.592,y,z),
                    [(0,rad*.91,PAINT),(.3,rad*.88,PAINT),(.35,rad*.73,DARK),
                     (.28,rad*.39,PAINT),(1,rad*.28,PAINT)],16)
            for j in range(7):
                a=TAU*j/7
                rod(g,(s*.581,y+rad*.62*math.cos(a),z+rad*.62*math.sin(a)),
                    (s*.583,y+rad*.40*math.cos(a),z+rad*.40*math.sin(a)),.008,PAINT,5)
        for y in (-.59,0,.59):
            rod(g,(s*.455,y,.319),(s*.57,y,.319),.042,DARK,12)


def hull(g):
    # The prow has a shallow centre ridge, a toe plate and two clipped shoulders.
    contours=[
        [(-.34,-1.036,.101),(.34,-1.036,.101),(.409,-.933,.101),(.409,.892,.101),
         (.35,1.043,.125),(-.35,1.043,.125),(-.409,.892,.101),(-.409,-.933,.101)],
        [(-.392,-1.15,.268),(.392,-1.15,.268),(.460,-1.067,.28),(.46,1.064,.298),
         (.405,1.15,.292),(-.405,1.15,.292),(-.46,1.064,.298),(-.460,-1.067,.28)],
        [(-.366,-.605,.449),(.366,-.605,.449),(.451,-.529,.451),(.452,1.02,.448),
         (.389,1.115,.432),(-.389,1.115,.432),(-.452,1.02,.448),(-.451,-.529,.451)]]
    loft(g,contours)
    # Stepped side fenders and six detachable skirt cassettes per side.
    for s in (-1,1):
        f=[(s*.415,-1.102),(s*.546,-1.102),(s*.617,-1.019),(s*.624,-.88),
           (s*.624,.985),(s*.59,1.084),(s*.423,1.084)]
        def fz(x,y): return .408 - max(0,-.872-y)*.34 - max(0,y-.981)*.21
        plate(g,f,lambda x,y:fz(x,y)-.020,fz)
        ends=[-1.028,-.731,-.374,-.006,.366,.737,1.041]
        for j,(a,b) in enumerate(zip(ends,ends[1:])):
            a+=.0045; b-=.0045
            top_a=fz(0,a)-.016; top_b=fz(0,b)-.016
            bot=.228+(.009 if j in (1,4) else 0)
            corners=[(s*.609,a,top_a),(s*.609,b,top_b),(s*.620,b-.019,bot+.012),
                     (s*.620,b-.035,bot),(s*.620,a+.038,bot),(s*.620,a+.012,bot+.022)]
            if j==0: corners[-1]=(s*.620,a+.015,bot+.075)
            mat=TEAM if j in (1,4) else PAINT
            surface_solid(g,corners,(s*.005,0,0),mat,.45+(.08 if j%2 else -.03))
            if j in (1,4):
                plate(g,outline(s*.538,(a+b)/2,.144,b-a-.013,.014),.409,.416,TEAM)
            for yy in (a+.045,b-.046):
                box(g,s*.609,yy,fz(0,yy)-.018,.019,.041,.039,METAL,.003,.36)
                rod(g,(s*.618,yy,fz(0,yy)-.018),(s*.622,yy,fz(0,yy)-.018),.009,PAINT,6)
        # Front lamp wells and folded tubular brush guards follow the fender slope.
        x=s*.531
        box(g,x,-.941,.393,.091,.091,.034,PAINT,.011)
        rod(g,(x,-.907,.414),(x,-.979,.414),.030,DARK,12)
        rod(g,(x,-.976,.414),(x,-.983,.414),.024,GLASS,12,tone=.8)
        for xx in (x-.044,x+.044):
            tube(g,[(xx,-1.011,.373),(xx,-1.004,.435),(xx,-.987,.451),
                    (xx,-.909,.455),(xx,-.881,.405)],.0054,PAINT)
        rod(g,(x-.044,-.985,.451),(x+.044,-.985,.451),.0045,PAINT,6)
        # Solid clevis bosses with a bent towing shackle through the front lugs.
        x=s*.31
        for xx in (x-.023,x+.023):
            surface_solid(g,[(xx,-1.093,.278),(xx,-1.129,.287),(xx,-1.145,.271),
                             (xx,-1.135,.246),(xx,-1.094,.245)],(.009*s,0,0),METAL,.41)
        tube(g,[(x-.019,-1.127,.265),(x-.018,-1.145,.242),(x-.010,-1.147,.225),
                (x+.010,-1.147,.225),(x+.018,-1.145,.242),(x+.019,-1.127,.265)],.0075,METAL)
    def glacis(x,y): return .268+(y+1.15)*(.181/.545)
    # Access to the final drives is via individual bolted glacis panels.
    for s in (-1,1):
        polygon=[(s*.022,-1.088),(s*.336,-1.088),(s*.385,-1.035),
                 (s*.373,-.763),(s*.313,-.699),(s*.043,-.699)]
        plate(g,polygon,lambda x,y:glacis(x,y)+.001,lambda x,y:glacis(x,y)+.009)
        for x,y in [(s*.052,-1.06),(s*.319,-1.06),(s*.073,-.736)]:
            bolt(g,x,y,glacis(x,y)+.009,.007,PAINT)
    # Offset driver's lid and its bank of low forward-facing observation blocks.
    driver=outline(-.237,-.743,.274,.217,.042)
    plate(g,driver,lambda x,y:glacis(x,y)+.01,lambda x,y:glacis(x,y)+.031,DARK)
    plate(g,[(x*.965-.008,y*.95-.037) for x,y in driver],
          lambda x,y:glacis(x,y)+.029,lambda x,y:glacis(x,y)+.039)
    for xx in (-.31,-.246,-.182):
        y=-.698
        z=glacis(xx,y)+.042
        box(g,xx,y,z,.059,.046,.027,DARK,.006)
        box(g,xx,y-.024,z+.003,.047,.004,.012,GLASS)
        box(g,xx,y,z+.018,.063,.050,.009,PAINT,.005)
    # Transverse service seam and the engine compartment aft of the turret.
    box(g,0,.777,.450,.855,.593,.015,DARK,.030,.26)
    box(g,0,.777,.460,.847,.584,.012,PAINT,.028)
    for x,w in [(-.20,.363),(.201,.362)]:
        box(g,x,.786,.469,w,.427,.015,METAL,.015,.32)
        box(g,x,.786,.476,w-.022,.407,.007,DARK,.007,.12)
        for j in range(12):
            y=.602+j*.033
            surface_solid(g,[(x-w/2+.021,y,.474),(x+w/2-.021,y,.474),
                             (x+w/2-.021,y+.016,.487),(x-w/2+.021,y+.016,.487)],
                          (0,0,.004),PAINT,.42)
        for xx in (x-w/2+.016,x+w/2-.016):
            box(g,xx,.787,.484,.010,.393,.008,PAINT)
        for xx in (x-.14,x+.14):
            bolt(g,xx,.555,.467,.008)
        grab(g,x,1.036,.468,.055)
    # Rear mud flaps, taillight shields, two flanking equipment bins and their straps.
    for s in (-1,1):
        x=s*.523
        box(g,x,.794,.444,.143,.477,.072,PAINT,.016)
        box(g,x,.794,.483,.148,.478,.012,PAINT,.013,.63)
        for y in (.645,.94):
            box(g,x,y,.493,.148,.015,.008,METAL,.002,.44)
        box(g,s*.535,1.064,.244,.151,.016,.160,DARK)
        box(g,s*.381,1.114,.354,.075,.025,.030,METAL,.007)
        box(g,s*.381,1.128,.353,.046,.006,.014,DARK,.003)
    box(g,0,1.115,.355,.372,.042,.083,METAL,.014,.39)
    for z in (.33,.352,.374):
        box(g,0,1.141,z,.339,.013,.009,DARK)
    # Stowed cable laid along the left fender, with mounting shoes at the bends.
    pts=[(-.552,-.632,.427),(-.560,-.39,.435),(-.555,.10,.431),(-.531,.453,.433),
         (-.498,.505,.433),(-.466,.473,.434),(-.466,.358,.432)]
    tube(g,pts,.008,METAL,7,.47)
    for y in (-.49,.078,.426):
        box(g,-.55,y,.436,.040,.018,.015,PAINT,.003)


def turret(g, gun):
    rod(g,(0,RING.y,.449),(0,RING.y,.490),.317,DARK,28)
    profile(g,(0,RING.y,.454),(0,RING.y,.489),
            [(0,.334,METAL),(.21,.334,DARK),(.34,.327,DARK),(.82,.327,PAINT),(1,.342,PAINT)],28)
    def mirrored(half,z):
        return [(x,y,z) for x,y in half]+[(-x,y,z) for x,y in reversed(half)]
    low=[(.149,-.754),(.411,-.451),(.445,.055),(.29,.265)]
    belt=[(.150,-.790),(.472,-.463),(.465,.079),(.323,.287)]
    roof=[(.143,-.645),(.356,-.426),(.359,.037),(.263,.207)]
    loft(g,[mirrored(low,.481),mirrored(belt,.557),mirrored(roof,.748)])
    for s in (-1,1):
        # Separate welded cheek modules sweep outwards from the gun shield.
        cheek=[[(.091,-.784,.510),(.163,-.817,.498),(.447,-.526,.509),(.438,-.303,.525),(.335,-.391,.54)],
               [(.091,-.785,.613),(.167,-.801,.601),(.469,-.500,.575),(.461,-.298,.58),(.338,-.389,.61)],
               [(.091,-.694,.693),(.150,-.697,.698),(.365,-.459,.718),(.372,-.308,.718),(.335,-.393,.720)]]
        loft(g,[[(s*x,y,z) for x,y,z in row] for row in cheek])
        # Rubbing strip follows the break between upper and lower cheek plates.
        tube(g,[(s*.165,-.806,.601),(s*.300,-.665,.591),(s*.465,-.498,.575)],.0037,PAINT,5,.36)
        for x,y,z in [(.196,-.726,.665),(.348,-.553,.656)]:
            rod(g,(s*x,y,z),(s*(x+.005),y-.004,z+.006),.009,PAINT,6)
    # Box bustle bridges the turret shoulders, with removable top access covers.
    bustle=[
        outline(0,.235,.638,.375,.051),
        outline(0,.247,.763,.418,.047),
        outline(0,.248,.730,.401,.052)]
    loft(g,[[(x,y,z) for x,y in row] for row,z in zip(bustle,(.530,.590,.709))])
    for s in (-1,1):
        x=s*.183
        box(g,x,.255,.713,.340,.315,.010,DARK,.020,.27)
        box(g,x,.255,.720,.334,.309,.009,TEAM,.019,.54)
        for xx in (x-.123,x+.123):
            bolt(g,xx,.381,.725,.0065,METAL)
        for xx in (x-.097,x+.097):
            rod(g,(xx-.022,.111,.728),(xx+.022,.111,.728),.007,METAL,8)
            box(g,xx,.128,.726,.025,.027,.006,TEAM)
        grab(g,x,.356,.725,.048)
    # Open three-sided basket with stand-offs and lower expanded-metal runners.
    rail=[(-.374,.130),(-.408,.192),(-.408,.457),(-.345,.522),
          (.345,.522),(.408,.457),(.408,.192),(.374,.130)]
    for z in (.567,.656):
        tube(g,[(x,y,z) for x,y in rail],.008,PAINT,7,.42)
    for x,y in rail[1:-1]+[(-.18,.522),(0,.522),(.18,.522)]:
        rod(g,(x,y,.564),(x,y,.657),.0055,METAL,6)
    for x in (-.32,-.16,0,.16,.32):
        tube(g,[(x,.441,.592),(x,.452,.564),(x,.522,.564)],.006,METAL,6)
    for yy in (.469,.491):
        rod(g,(-.36,yy,.566),(.36,yy,.566),.004,METAL,5)
    # Rolled canvas on the back rack with two buckled webbing straps.
    profile(g,(-.303,.479,.611),(.081,.479,.611),
            [(0,.035,DARK),(.035,.041,PAINT),(.13,.044,PAINT),(.22,.042,PAINT),
             (.47,.047,PAINT),(.73,.044,PAINT),(.94,.046,PAINT),(1,.039,DARK)],12,PAINT,True,.18,.12)
    for x in (-.237,.014):
        rod(g,(x-.01,.479,.611),(x+.01,.479,.611),.0455,DARK,12,tone=.60)
        box(g,x,.488,.656,.024,.018,.007,METAL)
    # Split crew positions leave a clear roof sightline across the central spine.
    for x,y,r in [(-.174,-.169,.126),(.171,-.096,.121)]:
        profile(g,(x,y,.745),(x,y,.778),[(0,r,DARK),(.14,r,DARK),(.25,r-.004,PAINT),
                (.89,r-.004,PAINT),(1,r-.012,PAINT)],24,PAINT,tone=.46)
        lid=outline(x,y,r*1.55,r*1.66,.040)
        plate(g,lid,.777,.780,DARK)
        plate(g,[(x+(a-x)*.966,y+(b-y)*.966) for a,b in lid],.780,.787,PAINT,tone=.56)
        grab(g,x+.006,y+.035,.787,.047)
        for xx in (x-.041,x+.041):
            rod(g,(xx-.012,y+.098,.783),(xx+.012,y+.098,.783),.008,METAL,8)
        for ang in (-.86,0,.86):
            f=Vector((math.sin(ang),-math.cos(ang),0))
            right=Vector((math.cos(ang),math.sin(ang),0))
            c=Vector((x,y,.780))+f*(r-.010)
            def visor(center,w,d,h,mat):
                p=[center+right*a+f*b for a,b in [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]]
                surface_solid(g,p,(0,0,h),mat)
            visor(c,.051,.029,.017,DARK)
            visor(c+f*.013+Vector((0,0,.004)),.040,.005,.010,GLASS)
            visor(c+Vector((0,0,.017)),.055,.034,.004,PAINT)
    # The right sight head has an inset glass face and an armored eyebrow.
    x,y=.164,-.415
    box(g,x,y,.753,.150,.131,.014,DARK,.020)
    box(g,x,y,.780,.138,.120,.049,PAINT,.014)
    box(g,x,y+.005,.803,.127,.108,.026,PAINT,.009)
    box(g,x,y-.059,.788,.106,.013,.044,DARK,.003)
    box(g,x,y-.066,.789,.090,.005,.026,GLASS)
    box(g,x,y-.060,.814,.141,.045,.009,PAINT,.004)
    # Small AUX periscope to the other side of the barrel spine.
    box(g,-.193,-.436,.757,.093,.081,.016,PAINT,.011)
    box(g,-.193,-.454,.775,.075,.043,.032,DARK,.005)
    box(g,-.193,-.476,.776,.059,.004,.015,GLASS)
    box(g,-.193,-.455,.794,.083,.051,.007,PAINT,.005)
    for s in (-1,1):
        # Capped, stowed smoke tubes on one oblique mounting plate per side.
        surface_solid(g,[(s*.401,-.286,.628),(s*.421,-.109,.626),
                         (s*.396,-.105,.676),(s*.381,-.283,.673)],(s*.012,0,0),METAL,.34)
        for j in range(3):
            p=Vector((s*.408,-.252+j*.055,.644))
            direction=Vector((s*(.046+j*.004),-.031+j*.007,.054))
            profile(g,p,p+direction,[(0,.015,METAL),(.22,.015,DARK),(.27,.020,PAINT),
                    (.83,.020,DARK),(.97,.022,DARK),(1,.019,DARK)],8,PAINT)
        tube(g,[(s*.373,-.048,.699),(s*.398,-.044,.715),(s*.402,.035,.714),(s*.381,.046,.697)],
             .005,PAINT)
    # A low-profile pedestal and ammunition box accompany the roof gun.
    x,y=-.171,-.078
    rod(g,(x,y,.783),(x,y,.795),.058,METAL,16)
    profile(g,(x,y,.789),(x,y,.850),[(0,.034,PAINT),(.24,.034,PAINT),
            (.37,.022,METAL),(.84,.022,METAL),(1,.026,METAL)],12)
    for xx in (x-.024,x+.024):
        surface_solid(g,[(xx,y+.026,.834),(xx,y-.032,.842),(xx,y-.026,.875),
                         (xx,y+.014,.867)],(.006,0,0),METAL)
    box(g,x,y-.023,.868,.047,.141,.038,METAL,.005,.37)
    box(g,x,y-.034,.891,.050,.106,.009,METAL,.003,.52)
    rod(g,(x,y-.087,.868),(x,y-.193,.868),.0105,METAL,10)
    rod(g,(x,y-.186,.868),(x,y-.303,.868),.0065,METAL,10,r2=.006)
    rod(g,(x,y-.299,.868),(x,y-.328,.868),.009,METAL,10)
    for yy in (-.099,-.12,-.142,-.164):
        rod(g,(x,y+yy,.868),(x,y+yy-.010,.868),.012,METAL,10,tone=.35)
    for xx in (x-.019,x+.019):
        tube(g,[(xx,y+.046,.872),(xx,y+.068,.871),(xx,y+.073,.847)],.0045,METAL)
    box(g,x-.052,y-.012,.852,.049,.072,.054,PAINT,.004,.32)
    box(g,x-.052,y-.012,.881,.054,.076,.007,METAL,.003)
    box(g,x-.031,y-.023,.869,.026,.028,.008,METAL)
    # Low capped antenna spring and one slender flexible whip.
    x,y=.301,.025
    rod(g,(x,y,.748),(x,y,.77),.020,PAINT,10,r2=.014)
    rod(g,(x,y,.769),(x,y,.795),.008,METAL,8,r2=.005)
    rod(g,(x,y,.795),(x+.006,y+.018,.993),.0026,METAL,6,r2=.0012)
    # Fitted rubber mantlet boot, thermal sleeve clamps and a recessed muzzle.
    z=.618
    box(g,0,-.716,z,.220,.146,.174,PAINT,.028)
    profile(gun,(0,-.748,z),(0,-.935,z),[(0,.090,DARK),(.12,.091,DARK),
            (.19,.079,DARK),(.26,.083,DARK),(.34,.075,DARK),(.45,.078,DARK),
            (.54,.066,DARK),(.65,.070,DARK),(.75,.057,DARK),(.88,.056,DARK),
            (1,.047,METAL)],16,DARK)
    def barrel(a,b,p,n=20):
        profile(gun,(0,a,z),(0,b,z),p,n,PAINT)
    barrel(-.925,-2.050,[(0,.046,METAL),(.035,.045,PAINT),(.049,.042,PAINT),
            (.299,.036,PAINT),(.315,.037,PAINT),(.325,.051,PAINT),(.344,.055,PAINT),
            (.433,.052,PAINT),(.451,.036,PAINT),(.463,.034,PAINT),(.71,.029,PAINT),
            (.72,.027,PAINT),(.913,.024,PAINT),(.93,.023,METAL),(.935,.027,PAINT),
            (.997,.026,PAINT),(1,.024,METAL),(1,.018,DARK),(.976,.017,DARK)],18)
    for yy,rr in [(-1.005,.042),(-1.175,.039),(-1.277,.038),(-1.427,.043),
                  (-1.563,.033),(-1.721,.030),(-1.897,.026)]:
        barrel(yy,yy-.009,[(0,rr+.002,PAINT),(1,rr+.002,PAINT)],16)


def camouflage_stencil():
    """Hand-cut broad shapes in vehicle space, with softened stencil boundaries."""
    w,h=400,920
    xmin,xrange=-.90,1.80
    ymin,yrange=-2.36,4.14
    masks=[bytearray(w*h),bytearray(w*h)]
    olive=[
        [(-.86,-1.31),(-.49,-1.28),(-.31,-1.13),(-.28,-1.03),(-.10,-.936),(-.074,-.862),
         (.075,-.738),(.042,-.659),(-.124,-.722),(-.250,-.838),(-.472,-.882),(-.614,-1.014),(-.86,-1.052)],
        [(.076,-.847),(.226,-.765),(.270,-.665),(.460,-.53),(.482,-.396),(.68,-.305),
         (.83,-.226),(.80,-.022),(.570,-.163),(.436,-.174),(.337,-.298),(.213,-.332),
         (.162,-.474),(.006,-.565),(-.014,-.696)],
        [(-.83,-.40),(-.58,-.308),(-.457,-.152),(-.264,-.089),(-.217,.014),(-.025,.083),
         (.057,.218),(.174,.262),(.143,.332),(-.011,.305),(-.115,.228),(-.277,.197),
         (-.374,.096),(-.553,.059),(-.614,-.026),(-.839,-.110)],
        [(-.834,.426),(-.613,.506),(-.453,.473),(-.356,.559),(-.162,.593),(-.11,.71),
         (.091,.796),(.169,.899),(.331,.974),(.36,1.084),(.183,1.047),(.056,.973),
         (-.140,.934),(-.201,.854),(-.389,.772),(-.501,.679),(-.670,.664),(-.847,.623)],
        [(.423,.274),(.544,.309),(.574,.398),(.789,.472),(.807,.708),(.634,.616),
         (.557,.520),(.392,.455),(.342,.355)],
        [(-.171,-1.606),(-.047,-1.555),(-.037,-1.485),(.096,-1.411),(.135,-1.266),
         (.034,-1.307),(-.013,-1.364),(-.161,-1.429)],
        [(-.12,-2.16),(.046,-2.09),(.072,-2.015),(-.038,-1.981),(-.141,-2.015)]]
    brown=[
        [(-.82,-1.055),(-.615,-1.059),(-.499,-.943),(-.336,-.902),(-.36,-.814),
         (-.486,-.84),(-.584,-.888),(-.725,-.862),(-.824,-.927)],
        [(.339,-1.247),(.509,-1.122),(.534,-1.037),(.710,-.969),(.802,-.85),
         (.648,-.812),(.496,-.929),(.36,-.969),(.311,-1.053),(.184,-1.147),(.198,-1.229)],
        [(.018,-.593),(.162,-.487),(.232,-.389),(.366,-.336),(.374,-.261),(.426,-.183),
         (.345,-.147),(.218,-.246),(.108,-.256),(.072,-.352),(-.055,-.427),(-.085,-.535)],
        [(-.647,-.193),(-.528,-.160),(-.467,-.095),(-.301,-.053),(-.225,.031),
         (-.154,.069),(-.210,.146),(-.341,.095),(-.397,.036),(-.536,.018),(-.650,-.118)],
        [(.228,.042),(.358,.084),(.402,.161),(.537,.199),(.572,.323),(.446,.355),
         (.358,.278),(.251,.241),(.207,.156),(.129,.095)],
        [(-.584,.738),(-.469,.706),(-.372,.777),(-.241,.810),(-.166,.888),(-.181,.96),
         (-.281,.929),(-.369,.891),(-.488,.875)],
        [(.331,.686),(.479,.721),(.558,.812),(.725,.861),(.802,.937),(.745,1.033),
         (.583,.973),(.507,.901),(.385,.872),(.302,.793)],
        [(-.08,-1.827),(.05,-1.781),(.10,-1.696),(.011,-1.672),(-.096,-1.723)]]
    for buf,polys in zip(masks,[olive,brown]):
        for poly in polys:
            uv=[((x-xmin)/xrange*w,(y-ymin)/yrange*h) for x,y in poly]
            for row in range(max(0,int(min(y for x,y in uv))),min(h,math.ceil(max(y for x,y in uv)))):
                yy=row+.5
                cuts=sorted(x+(yy-y)*(a-x)/(b-y) for (x,y),(a,b) in zip(uv,uv[1:]+uv[:1])
                            if (y<=yy<b) or (b<=yy<y))
                for left,right in zip(cuts[::2],cuts[1::2]):
                    i=max(0,min(w,math.ceil(left-.5)))
                    j=max(i,min(w,math.ceil(right-.5)))
                    buf[row*w+i:row*w+j]=b'\xff'*(j-i)
        # Two small separable box filters retain the shape of each cut corner.
        for _ in range(2):
            horiz=bytearray(buf)
            for y in range(h):
                o=y*w
                for x in range(1,w-1):
                    k=o+x
                    horiz[k]=(buf[k-1]+buf[k]+buf[k+1])//3
            for k in range(w,w*(h-1)):
                buf[k]=(horiz[k-w]+horiz[k]+horiz[k+w])//3
    img=bpy.data.images.new('Temporary stencil',width=w,height=h,alpha=False,is_data=True)
    pixels=array('f',[0,0,0,1])*(w*h)
    for i in range(w*h):
        pixels[4*i]=masks[0][i]/255
        pixels[4*i+1]=masks[1][i]/255
    img.pixels.foreach_set(pixels)
    img.update()
    return img


class Graph:
    """Small socket wiring helpers shared by the bake shader and preview sand."""
    def __init__(self,tree):
        self.tree=tree
    def node(self,kind):
        return self.tree.nodes.new(kind)
    def put(self,socket,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,socket)
        else:
            socket.default_value=value
    def math(self,op,a,b=0,clamp=False):
        n=self.node('ShaderNodeMath')
        n.operation=op
        n.use_clamp=clamp
        self.put(n.inputs[0],a); self.put(n.inputs[1],b)
        return n.outputs[0]
    def add(self,a,b): return self.math('ADD',a,b)
    def mul(self,a,b): return self.math('MULTIPLY',a,b)
    def sub(self,a,b): return self.math('SUBTRACT',a,b)
    def scale_bias(self,x,scale,bias):
        return self.add(self.mul(x,scale),bias)
    def ramp(self,x,a,b):
        return self.math('DIVIDE',self.sub(x,a),b-a,True)
    def mix(self,a,b,f,mode='MIX'):
        n=self.node('ShaderNodeMixRGB'); n.blend_type=mode
        self.put(n.inputs[0],f); self.put(n.inputs[1],a); self.put(n.inputs[2],b)
        return n.outputs[0]
    def xyz(self,p):
        n=self.node('ShaderNodeSeparateXYZ'); self.put(n.inputs[0],p)
        return list(n.outputs)
    def combine(self,x,y,z):
        n=self.node('ShaderNodeCombineXYZ')
        for sock,val in zip(n.inputs,(x,y,z)): self.put(sock,val)
        return n.outputs[0]
    def noise(self,p,scale,detail,rough=.58):
        n=self.node('ShaderNodeTexNoise')
        self.put(n.inputs['Vector'],p); n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail; n.inputs['Roughness'].default_value=rough
        return n
    def attr(self,name):
        n=self.node('ShaderNodeAttribute'); n.attribute_name=name
        return n


def bake_shader(stencil):
    tree=bpy.data.node_groups.new('Field finish bake', 'ShaderNodeTree')
    for name in MAT_NAMES:
        tree.interface.new_socket(name=name,in_out='OUTPUT',socket_type='NodeSocketColor')
    g=Graph(tree)
    output=g.node('NodeGroupOutput')
    geo=g.node('ShaderNodeNewGeometry')
    p=geo.outputs['Position']
    x,y,z=g.xyz(p)
    nx,ny,nz=g.xyz(geo.outputs['Normal'])
    n0=g.noise(p,5.8,3).outputs[0]
    n1=g.noise(p,42,2.5).outputs[0]
    grain=g.noise(p,438,1.8).outputs[0]
    warp=g.noise(p,10,2.4).outputs['Color']
    wx,wy,_=g.xyz(warp)
    # Oblique projection wraps the same camouflage shapes down the armor flanks.
    cx=g.add(g.add(x,g.scale_bias(z,.60,-.270)),g.scale_bias(wx,.047,-.0235))
    cy=g.add(g.add(y,g.scale_bias(z,.33,-.1485)),g.scale_bias(wy,.047,-.0235))
    uv=g.combine(g.scale_bias(cx,1/1.8,.9/1.8),g.scale_bias(cy,1/4.14,2.36/4.14),0)
    st=g.node('ShaderNodeTexImage'); st.image=stencil; st.extension='EXTEND'
    g.put(st.inputs[0],uv)
    ol,br,_=g.xyz(st.outputs['Color'])
    paint=g.mix(g.mix(rgb('A8A08C'),rgb('4E5138'),ol),rgb('5A4632'),br)
    attrs=[g.attr('Edge first'),g.attr('Edge second')]
    edges=[]
    for attr in attrs:
        edges.extend(g.xyz(attr.outputs['Color'])+[attr.outputs['Alpha']])
    dist=edges[0]
    for v in edges[1:]: dist=g.math('MINIMUM',dist,v)
    width=g.add(.0025,g.mul(n1,.0070))
    edge=g.sub(1,g.math('DIVIDE',dist,width,True))
    chipped=g.ramp(g.add(g.mul(n1,.79),g.mul(grain,.21)),.35,.68)
    wear=g.mul(g.mul(edge,chipped),.83)
    tone=g.attr('Surface tone').outputs['Fac']
    broad=g.scale_bias(n0,.21,.895)
    patina=g.mul(broad,g.mul(g.scale_bias(grain,.105,.948),g.scale_bias(tone,.46,.77)))
    ao=g.node('ShaderNodeAmbientOcclusion'); ao.samples=12
    ao.inputs['Distance'].default_value=.09
    occ=ao.outputs['AO']
    # Vertical streaks and accumulated sand develop independently of the stencil.
    vertical=g.sub(1,g.math('ABSOLUTE',nz))
    runfield=g.noise(g.combine(g.mul(x,1.3),g.mul(y,1.3),g.mul(z,.12)),56,2).outputs[0]
    runs=g.mul(g.mul(g.ramp(runfield,.53,.72),vertical),g.ramp(n0,.31,.66))
    dustlow=g.sub(1,g.ramp(g.add(z,g.scale_bias(n0,.16,-.08)),.05,.51))
    dust=g.add(g.mul(dustlow,.39),g.mul(g.ramp(n1,.26,.74),.076))
    dust=g.add(dust,g.mul(g.sub(1,occ),.095))
    pigment=[paint,rgb('2A2B2A'),rgb('484840'),rgb('213D40'),rgb('858580')]
    for i,base in enumerate(pigment):
        if i==GLASS:
            c=g.mix(base,rgb('476367'),g.mul(n0,.29))
            c=g.mix(c,rgb('888774'),g.mul(edge,.24))
        else:
            c=g.mix(base,rgb('393832'),wear if i in (PAINT,TEAM) else g.mul(wear,.46))
            c=g.mix(c,patina,1,'MULTIPLY')
            c=g.mix(c,rgb('4c493c'),g.mul(runs,.22 if i in (PAINT,TEAM) else .13))
            c=g.mix(c,rgb('AD9B7D'),g.mul(dust,1.04 if i in (DARK,METAL) else .78))
            c=g.mix(c,g.scale_bias(occ,.37,.63),1,'MULTIPLY')
        g.put(output.inputs[MAT_NAMES[i]],c)
    return tree


def create_materials():
    mats=[]
    for name in MAT_NAMES:
        m=bpy.data.materials.new(name)
        m.use_nodes=True
        mats.append(m)
    return mats


def unwrap(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects: obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(64),island_margin=.0016,
                             margin_method='FRACTION',area_weight=.35,rotate_method='AXIS_ALIGNED')
    bpy.ops.object.mode_set(mode='OBJECT')
    for obj in objects:
        obj.data.uv_layers.active.name='Atlas'


ROUGH=(.86,.91,.66,.30,.86)
METALLIC=(.015,.03,.66,.29,.015)
SWATCH=('A8A08C','2A2B2A','484840','213D40','858580')


def finish_materials(mats,atlas):
    for i,m in enumerate(mats):
        t=m.node_tree; t.nodes.clear(); g=Graph(t)
        shader=g.node('ShaderNodeBsdfPrincipled')
        shader.inputs['Roughness'].default_value=ROUGH[i]
        shader.inputs['Metallic'].default_value=METALLIC[i]
        m.diffuse_color=rgb(SWATCH[i])
        if atlas:
            node=g.node('ShaderNodeTexImage'); node.image=atlas; node.location=(-320,40)
            g.put(shader.inputs['Base Color'],node.outputs['Color'])
        else:
            shader.inputs['Base Color'].default_value=rgb(SWATCH[i])
        out=g.node('ShaderNodeOutputMaterial'); out.location=(310,0)
        g.put(out.inputs['Surface'],shader.outputs[0])


def bake(mats,objects,temp):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=1
    stencil=camouflage_stencil()
    field=bake_shader(stencil)
    atlas=bpy.data.images.new('Line Tank • field finish',width=2048,height=2048,alpha=False)
    for m in mats:
        t=m.node_tree; t.nodes.clear(); g=Graph(t)
        proc=g.node('ShaderNodeGroup'); proc.node_tree=field
        em=g.node('ShaderNodeEmission'); g.put(em.inputs[0],proc.outputs[m.name])
        out=g.node('ShaderNodeOutputMaterial'); g.put(out.inputs[0],em.outputs[0])
        target=g.node('ShaderNodeTexImage'); target.image=atlas
        t.nodes.active=target; target.select=True
    bpy.context.view_layer.objects.active=objects[0]
    result=bpy.ops.object.bake(type='EMIT',use_clear=True,margin=4,margin_type='EXTEND')
    if 'FINISHED' not in result: raise RuntimeError('Cycles emission bake returned '+repr(result))
    jpg=temp/'field-finish.jpg'
    # A display-neutral transform writes the baked linear texels as sRGB JPEG.
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.quality=88
    scene.view_settings.view_transform='Standard'
    atlas.save_render(str(jpg),scene=scene)
    packed=bpy.data.images.load(str(jpg),check_existing=False)
    packed.name='LineTank_BaseColor_2048'
    packed.pack()
    finish_materials(mats,packed)
    bpy.data.images.remove(atlas)
    bpy.data.node_groups.remove(field)
    bpy.data.images.remove(stencil)
    # The two temporary sets of edge distances have served their purpose.
    return packed


def preview_ground():
    bpy.ops.mesh.primitive_plane_add(size=200)
    ground=bpy.context.object; ground.name='Preview desert'
    ground.location.z=-.0006
    mat=bpy.data.materials.new('Preview compacted sand')
    mat.use_nodes=True
    tree=mat.node_tree; g=Graph(tree)
    shader=tree.nodes.get('Principled BSDF')
    pos=g.node('ShaderNodeNewGeometry').outputs['Position']
    x,y,z=g.xyz(pos)
    bed=g.noise(pos,1.2,5,.61).outputs[0]
    sand=g.noise(pos,24,4,.62).outputs[0]
    grit=g.noise(pos,410,1.7).outputs[0]
    c=g.mix(rgb('9A856B'),rgb('BDA98E'),g.ramp(g.add(g.mul(bed,.7),g.mul(sand,.3)),.22,.78))
    c=g.mix(c,g.scale_bias(grit,.31,.845),1,'MULTIPLY')
    # Faint intermittent tread impressions recede behind the stationary vehicle.
    cross=g.math('ABSOLUTE',g.sub(g.math('ABSOLUTE',g.add(x,g.scale_bias(bed,.028,-.014))),.514))
    lanes=g.sub(1,g.ramp(cross,.062,.094))
    lane=g.mul(lanes,g.ramp(y,.65,1.14))
    bars=g.math('COSINE',g.mul(g.add(y,g.mul(cross,.31)),75))
    impression=g.mul(lane,g.mul(g.ramp(bars,-.25,.86),g.ramp(sand,.26,.65)))
    c=g.mix(c,rgb('8D7A63'),g.mul(impression,.28))
    g.put(shader.inputs['Base Color'],c); shader.inputs['Roughness'].default_value=.97
    bump=g.node('ShaderNodeBump')
    g.put(bump.inputs['Height'],g.sub(g.add(g.mul(sand,.7),g.mul(grit,.3)),g.mul(impression,.60)))
    bump.inputs['Strength'].default_value=.25; bump.inputs['Distance'].default_value=.007
    g.put(shader.inputs['Normal'],bump.outputs[0])
    ground.data.materials.append(mat)
    # Small, low desert stones are confined to the preview scene.
    r=random.Random(74)
    verts=[]; faces=[]
    for i in range(1250):
        xx=r.uniform(-3.9,3.9); yy=r.uniform(-4.1,4.1)
        if abs(xx)<.66 and abs(yy)<1.18: continue
        rad=.0019+.021*r.random()**4
        if abs(abs(xx)-.514)<.105 and yy>0: rad*=.48
        n=r.choice((4,5,6))
        rot=r.random()*TAU
        theta=[rot+TAU*j/n+r.uniform(-.19,.19) for j in range(n)]
        outline_r=[rad*r.uniform(.67,1.27) for j in range(n)]
        start=len(verts)
        for j,a in enumerate(theta):
            verts.append((xx+outline_r[j]*math.cos(a),yy+outline_r[j]*.72*math.sin(a),-.0015))
        for j,a in enumerate(theta):
            verts.append((xx+.68*outline_r[j]*math.cos(a)+rad*.13,
                          yy+.52*outline_r[j]*math.sin(a),rad*r.uniform(.20,.43)-.0011))
        faces.append(tuple(start+n+j for j in range(n)))
        for j in range(n):
            k=(j+1)%n; faces.append((start+j,start+k,start+k+n,start+j+n))
    mesh=bpy.data.meshes.new('Preview gravel'); mesh.from_pydata(verts,[],faces)
    obj=bpy.data.objects.new('Preview gravel',mesh); bpy.context.collection.objects.link(obj)
    stone=bpy.data.materials.new('Preview stones'); stone.use_nodes=True
    g=Graph(stone.node_tree); bs=stone.node_tree.nodes.get('Principled BSDF')
    pos=g.node('ShaderNodeNewGeometry').outputs['Position']
    n=g.noise(pos,33,2).outputs[0]
    g.put(bs.inputs['Base Color'],g.mix(rgb('796C5A'),rgb('C3B097'),g.ramp(n,.24,.78)))
    bs.inputs['Roughness'].default_value=.94; mesh.materials.append(stone)


def render_preview(objects):
    scene=bpy.context.scene
    preview_ground()
    scene.world=bpy.data.worlds.new('Dry sky')
    scene.world.use_nodes=True
    sky=scene.world.node_tree.nodes.get('Background')
    sky.inputs['Color'].default_value=(.82,.87,1,1)
    sky.inputs['Strength'].default_value=.47
    sun=bpy.data.lights.new('High desert sun','SUN')
    sun.energy=3.65; sun.angle=math.radians(1.05); sun.color=(1,.924,.815)
    ob=bpy.data.objects.new('Sun',sun); bpy.context.collection.objects.link(ob)
    ob.rotation_euler=Vector((2.8,3.0,-6.1)).to_track_quat('-Z','Y').to_euler()
    cam_data=bpy.data.cameras.new('Inspection camera')
    cam=bpy.data.objects.new('Inspection camera',cam_data); bpy.context.collection.objects.link(cam)
    scene.camera=cam; cam_data.type='ORTHO'
    elevation=math.radians(50)
    direction=Vector((.842,-.540,0)).normalized()*math.cos(elevation)+Vector((0,0,math.sin(elevation)))
    rotation=(-direction).to_track_quat('-Z','Y')
    cam.rotation_euler=rotation.to_euler()
    right=rotation@Vector((1,0,0)); up=rotation@Vector((0,1,0))
    points=[obj.matrix_world@v.co for obj in objects for v in obj.data.vertices]
    px=[p.dot(right) for p in points]; py=[p.dot(up) for p in points]
    cx=(min(px)+max(px))/2; cy=(min(py)+max(py))/2
    focus=cx*right+cy*up
    cam.location=focus+direction*7
    scene.render.resolution_x=1500; scene.render.resolution_y=1110
    ratio=scene.render.resolution_x/scene.render.resolution_y
    cam_data.ortho_scale=max(max(px)-min(px),(max(py)-min(py))*ratio)*1.15
    scene.render.resolution_percentage=100
    scene.cycles.samples=32; scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.cycles.transparent_max_bounces=2
    scene.render.film_transparent=False
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=0
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8'
    scene.render.filepath=str(BASE/'preview.png')
    bpy.ops.render.render(write_still=True)


def bounds(objects):
    points=[obj.matrix_world@v.co for obj in objects for v in obj.data.vertices]
    return tuple(tuple(fn(p[i] for p in points) for i in range(3)) for fn in (min,max))


def vector_text(v):
    return '('+', '.join(f'{x:.4f}' for x in v)+')'


def verify():
    path=BASE/'tank.glb'
    raw=path.read_bytes()
    magic,version,sz,jlen,kind=struct.unpack_from('<4sIIII',raw)
    assert magic==b'glTF' and version==2 and sz==len(raw) and kind==0x4e4f534a
    asset=json.loads(raw[20:20+jlen])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    scene=bpy.context.scene
    meshes=[ob for ob in scene.objects if ob.type=='MESH']
    def triangle_count(ob):
        ob.data.calc_loop_triangles()
        return len(ob.data.loop_triangles)
    counts={ob.name:triangle_count(ob) for ob in meshes}
    tris=sum(counts.values())
    lo,hi=bounds(meshes)
    size=tuple(b-a for a,b in zip(lo,hi))
    hmin,hmax=bounds([scene.objects['Hull']])
    root=scene.objects['LineTank']; turret_ob=scene.objects['Turret']; gun=scene.objects['Gun']
    names=sorted(ob.name for ob in scene.objects)
    mats=sorted(m['name'] for m in asset['materials'])
    pivot=turret_ob.matrix_world.translation
    gl_nodes={n['name']:n for n in asset['nodes']}
    print('POST-IMPORT INSPECTION',flush=True)
    for label,val in [('Triangles',counts),('Total triangles',tris),('Bounds, Blender XYZ',(vector_text(lo),vector_text(hi))),
                      ('Dimensions',vector_text(size)),('Objects',names),('Materials',mats),('Turret pivot',vector_text(pivot)),
                      ('GLB bytes',len(raw))]: print(label,val,flush=True)
    assert names==sorted(['LineTank','Tracks','Turret','Gun','Hull'])
    assert mats==sorted(MAT_NAMES)
    assert set(m.name for obj in meshes for m in obj.data.materials)==set(MAT_NAMES)
    assert 10000<=tris<=20000 and len(raw)<4_000_000
    assert max(abs(hmin[1]+1.15),abs(hmax[1]-1.15),abs(size[0]-1.25),abs(lo[2]),
               abs(lo[1]+2.05))<.002
    assert root.type=='EMPTY' and root.parent is None and root.matrix_world.translation.length<1e-6
    assert turret_ob.type=='MESH' and turret_ob.parent==root and (pivot-RING).length<1e-5
    assert gun.parent==turret_ob and scene.objects['Hull'].parent==root and scene.objects['Tracks'].parent==root
    assert (Vector(gl_nodes['Turret']['translation'])-Vector((0,RING.z,-RING.y))).length<1e-5
    assert all(n.get('rotation',[0,0,0,1])==[0,0,0,1] for n in asset['nodes'])
    assert not any(k in asset for k in ('cameras','animations','lights'))
    # Inspect position accessors directly in glTF rather than relying only on axis conversion.
    gmesh=asset['meshes'][gl_nodes['Gun']['mesh']]
    gun_z=max(asset['accessors'][p['attributes']['POSITION']]['max'][2] for p in gmesh['primitives'])
    gun_z+=gl_nodes['Gun'].get('translation',(0,0,0))[2]+gl_nodes['Turret']['translation'][2]
    assert abs(gun_z-2.05)<.001
    images=asset.get('images',[])
    if images:
        assert len(images)==1 and images[0]['mimeType']=='image/jpeg' and 'bufferView' in images[0]
        im=next(im for im in bpy.data.images if im.type=='IMAGE' and im.size[0]==2048)
        assert tuple(im.size)==(2048,2048)
        assert len(asset['textures'])==1
        assert all(m['pbrMetallicRoughness']['baseColorTexture']['index']==0 for m in asset['materials'])
        assert all(len(ob.data.uv_layers)==1 for ob in meshes)
    # Exercise the turret node in the imported hierarchy and observe a muzzle vertex.
    muzzle=min(gun.data.vertices,key=lambda v:(gun.matrix_world@v.co).y)
    before=gun.matrix_world@muzzle.co
    hull_matrix=scene.objects['Hull'].matrix_world.copy()
    turret_ob.rotation_mode='XYZ'; turret_ob.rotation_euler.z=math.pi/2
    bpy.context.view_layer.update()
    after=gun.matrix_world@muzzle.co
    expected=pivot+Vector((-(before-pivot).y,(before-pivot).x,(before-pivot).z))
    assert (after-expected).length<.0001 and scene.objects['Hull'].matrix_world==hull_matrix
    print('Quarter-turn test passed. Muzzle reaches glTF +Z =',gun_z,flush=True)
    tex_note=('One embedded 2048 × 2048 sRGB JPEG at quality 88. All five materials share atlas UV set 0. '
              'The finish includes the camouflage, dark edge scuffs, grit, dust, and occlusion.' if images else
              'The texture bake failed. The export uses flat PBR material colors.')
    texture_bytes=asset['bufferViews'][images[0]['bufferView']]['byteLength'] if images else 0
    note=f"""# Line Tank

Original 2041 China faction main battle tank for an overhead desert RTS. Dimensions are in game tiles.

| Fresh-import measurement | Result |
| --- | --- |
| Exported triangles | {tris:,} |
| Hull length × skirt width | {hmax[1]-hmin[1]:.3f} × {hmax[0]-hmin[0]:.3f} |
| Main turret roof height | 0.748 |
| Overall length × width × height, including gun and antenna | {size[1]:.3f} × {size[0]:.3f} × {size[2]:.3f} |
| Barrel overhang beyond hull nose | {hmin[1]-lo[1]:.3f} |
| Blender XYZ minimum / maximum | {vector_text(lo)} / {vector_text(hi)} |
| GLB file size | {len(raw):,} bytes ({len(raw)/1000000:.3f} MB) |
| Embedded JPEG | {texture_bytes:,} bytes |

## Object hierarchy

| Object | Parent | Triangles | Contents |
| --- | --- | ---: | --- |
| LineTank | Scene | 0 | Ground-centred root empty |
| Hull | LineTank | {counts['Hull']:,} | Welded hull, skirt plates, fenders, driver's station, engine deck, rear equipment |
| Tracks | LineTank | {counts['Tracks']:,} | Two linked tracks, twelve road wheels, two idlers, two sprockets, six return rollers |
| Turret | LineTank | {counts['Turret']:,} | Faceted armor, bustle and open basket, hatches, optics, roof gun, smoke banks |
| Gun | Turret | {counts['Gun']:,} | Mantlet boot and sleeved barrel with fume extractor |

The root is at (0, 0, 0). The ring pivot is {vector_text(pivot)} in Blender XYZ and (0.0000, 0.4650, 0.2050) in glTF XYZ. The vehicle faces Blender −Y and glTF +Z. A 90° yaw test after re-import confirmed the gun rotates around the ring and the hull stays fixed.

## Surface finish

{tex_note} Paint covers the armor. TeamColor covers two removable bustle covers and four skirt sections with their top plates. Dark covers rubber and recessed fittings, Metal covers worn steel, and Glass covers the sight and periscope windows. Roughness and metallic values are material constants.

The preview uses an orthographic camera 50° above the horizon and a high, hard sun. Ground, gravel, lighting, and camera exist only in the render scene.

## Rebuild

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build_tank.py
```

The script regenerates the model, bakes the atlas, exports the GLB, renders the preview, and runs a separate Blender process for the import checks above. {'All required features were produced. The optional roughness image was omitted.' if images else 'The base-color atlas is the outstanding limitation.'}
"""
    (BASE/'NOTES.md').write_text(note)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats=create_materials()
    root=bpy.data.objects.new('LineTank',None); bpy.context.collection.objects.link(root)
    h=Assembly('Hull'); tracks=Assembly('Tracks'); t=Assembly('Turret',RING)
    gun=Assembly('Gun',(0,-.748,.618))
    hull(h); running_gear(tracks); turret(t,gun)
    hull_ob=h.mesh_object(root,mats)
    track_ob=tracks.mesh_object(root,mats)
    turret_ob=t.mesh_object(root,mats)
    bpy.context.view_layer.update()
    gun_ob=gun.mesh_object(turret_ob,mats)
    bpy.context.view_layer.update()
    objs=[hull_ob,track_ob,turret_ob,gun_ob]
    print('Built mesh triangles:',sum(len(f)-2 for group in [h,tracks,t,gun] for f in group.faces),flush=True)
    unwrap(objs)
    print('Packed shared UV layout',flush=True)
    with tempfile.TemporaryDirectory(prefix='.tank-bake-',dir=BASE) as temp:
        try:
            bake(mats,objs,Path(temp))
        except RuntimeError as ex:
            print('Bake unavailable. Using material colors.',ex,flush=True)
            finish_materials(mats,None)
        for obj in objs:
            for name in ('Edge first','Edge second','Surface tone'):
                obj.data.attributes.remove(obj.data.attributes[name])
        root.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(BASE/'tank.glb'),export_format='GLB',use_selection=True,
                                  export_yup=True,export_apply=True,export_animations=False,
                                  export_lights=False,export_cameras=False,export_materials='EXPORT',
                                  export_image_format='AUTO',export_keep_originals=False,export_jpeg_quality=88,
                                  export_vertex_color='NONE',export_extras=False)
        render_preview(objs)
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','verify'],cwd=BASE,check=True)


if __name__=='__main__':
    if '--' in sys.argv and 'verify' in sys.argv[sys.argv.index('--')+1:]:
        verify()
    else:
        build()
