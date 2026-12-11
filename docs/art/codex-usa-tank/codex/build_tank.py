"""Build an original desert MBT game asset. Run in Blender 5.3.1, in background mode."""
import bpy
import bisect
import json
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
import zlib
from collections import Counter
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TAU = math.tau
rng = random.Random(3071)
MATERIALS = ['Paint', 'Olive', 'Dark', 'Metal', 'Glass', 'TeamColor']
RGB = {'Paint': (177, 155, 119), 'Olive': (94, 97, 70), 'Dark': (46, 47, 44),
       'Metal': (75, 74, 67), 'Glass': (39, 58, 58), 'TeamColor': (154, 154, 154)}
PIVOT = (0, .105, .438)
TRUNNION = (0, -.451, .573)
PINTLE = (.193, .11, .733)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


class Part:
    """Geometry is authored in hull space, then stored relative to its articulation point."""
    def __init__(self, name, origin=(0, 0, 0)):
        self.name, self.origin = name, Vector(origin)
        self.verts, self.faces, self.styles = [], [], []
        self.solids = []

    def solid(self, vertices, faces, styles):
        start = len(self.verts)
        self.solids.append((start, len(vertices), len(self.faces), len(faces)))
        self.verts.extend([tuple(v) for v in vertices])
        self.faces.extend([tuple(start+i for i in f) for f in faces])
        self.styles.extend(styles)

    def finish(self, parent):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([Vector(v)-self.origin for v in self.verts], [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.parent = parent
        obj.location = self.origin-parent.matrix_world.translation
        for m in MATERIALS:
            mesh.materials.append(bpy.data.materials[m])
        for p, (m, treatment, smooth) in zip(mesh.polygons, self.styles):
            p.material_index = MATERIALS.index(m)
            p.use_smooth = smooth
        mesh.set_sharp_from_angle(angle=math.radians(33))
        bpy.context.view_layer.update()
        self.obj = obj


hull, tracks, turret, gun, mg = (Part('Hull'), Part('Tracks'), Part('Turret', PIVOT),
                                 Part('Gun', TRUNNION), Part('MachineGun', PINTLE))
parts = [hull, tracks, turret, gun, mg]


def loft(part, rings, mat='Paint', tag='plate', side_mats=None, side_tags=None, smooth=False):
    """Closed solid with planar sections. Preserve authored corners and outward winding."""
    rings = [[Vector(v) for v in ring] for ring in rings]
    n = len(rings[0])
    verts = sum(rings, [])
    faces = [tuple(reversed(range(n)))]
    styles = [(mat, tag, False)]
    for j in range(len(rings)-1):
        for i in range(n):
            k = (i+1) % n
            faces.append((j*n+i, j*n+k, (j+1)*n+k, (j+1)*n+i))
            styles.append(((side_mats or [mat]*(len(rings)-1))[j],
                           (side_tags or [tag]*(len(rings)-1))[j], smooth))
    faces.append(tuple(range(len(verts)-n, len(verts))))
    styles.append((mat, tag, False))
    poly_normal = sum((rings[0][i].cross(rings[0][(i+1)%n]) for i in range(n)), Vector())
    if poly_normal.dot(sum(rings[-1], Vector())-sum(rings[0], Vector())) < 0:
        faces = [tuple(reversed(f)) for f in faces]
    part.solid(verts, faces, styles)


def plate(part, points, bottom, top, mat='Paint', tag='plate', offset=(0, 0), inset=1):
    cx = sum(x for x,y in points)/len(points)
    cy = sum(y for x,y in points)/len(points)
    def level(z,x,y):
        return z(x,y) if callable(z) else z
    loft(part, [[(x, y, level(bottom,x,y)) for x,y in points],
                [(cx+(x-cx)*inset+offset[0],cy+(y-cy)*inset+offset[1],level(top,x,y)) for x,y in points]],mat,tag)


def rect(cx,cy,w,l,c=0):
    a,b=w/2,l/2
    if not c:
        return [(cx-a,cy-b),(cx+a,cy-b),(cx+a,cy+b),(cx-a,cy+b)]
    c=min(a*.85,b*.85,c)
    return [(cx+x,cy+y) for x,y in [(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),
                                    (a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]]


def box(part, center, size, mat='Paint', tag='plate', cut=0):
    x,y,z=center
    w,l,h=size
    plate(part,rect(x,y,w,l,cut),z-h/2,z+h/2,mat,tag)


def section(cx,cy,w,l,c,z):
    return [(x,y,z) for x,y in rect(cx,cy,w,l,c)]


def lathe(part, start, end, profile, mat='Paint', tag='turned', n=12, mats=None, tags=None, phase=0, smooth=True):
    a,b = Vector(start),Vector(end)
    axis=(b-a).normalized()
    ref=Vector((1,0,0)) if abs(axis.x)<.9 else Vector((0,1,0))
    u=(ref-axis*ref.dot(axis)).normalized()
    v=axis.cross(u)
    radial=[u*math.cos(TAU*i/n+phase)+v*math.sin(TAU*i/n+phase) for i in range(n)]
    loft(part,[[a.lerp(b,t)+r*d for d in radial] for t,r in profile],mat,tag,mats,tags,smooth)


def rod(part,a,b,r,mat='Metal',n=8,tag='turned'):
    lathe(part,a,b,[(0,r),(1,r)],mat,tag,n)


def tube(part, path, r, mat='Metal', n=6, tag='turned'):
    p=[Vector(q) for q in path]
    rings=[]
    for i,q in enumerate(p):
        t=(p[min(i+1,len(p)-1)]-p[max(i-1,0)]).normalized()
        if i==0:
            ref=min([Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))],key=lambda a:abs(t.dot(a)))
        ref=(ref-t*t.dot(ref)).normalized()
        v=t.cross(ref)
        rings.append([q+r*(math.cos(TAU*k/n)*ref+math.sin(TAU*k/n)*v) for k in range(n)])
    loft(part,rings,mat,tag,smooth=True)


def handle(part,x,y,z,w=.052,r=.006,mat='Metal',height=.027,along='x'):
    def pos(a,b):
        return (x+a,y,z+b) if along=='x' else (x,y+a,z+b)
    tube(part,[pos(-w/2,0),pos(-w/2,height*.62),pos(-w*.36,height),pos(w*.36,height),
               pos(w/2,height*.62),pos(w/2,0)],r,mat)


def bolt(part, point, radius=.009, mat='Metal', axis=(0,0,1)):
    v=Vector(point)
    d=Vector(axis)
    rod(part,v-d*.001,v+d*.0035,radius,mat,6,'bolt')


def chassis():
    # Continuous belly, a tapered lower bow and the glacis in front of the turret ring.
    loft(hull,[section(0,.02,.71,1.88,.12,.109),section(0,.005,.884,2.19,.105,.251),
               section(0,.02,.91,2.19,.073,.306)],'Paint','lower')
    def roof(x,y): return .419-max(0.,-.609-y)*.253-max(0.,y-.88)*.065
    # Longitudinal stations keep the central deck planar and seat the turret bearing.
    deck=[]
    for y,w in [(-1.108,.408),(-1.035,.468),(-.609,.468),(.88,.468),(.976,.468),(1.117,.419)]:
        top=roof(0,y)
        deck.append([(x,y,z) for x,z in [(-w,.271),(w,.271),(w,top-.009),
                                          (w-.011,top),(-w+.011,top),(-w,top-.009)]])
    loft(hull,deck,'Paint','deck')
    glacis=[(-.397,-1.107),(.397,-1.107),(.443,-1.045),(.435,-.741),(.345,-.65),(-.345,-.65),(-.435,-.741),(-.443,-1.045)]
    plate(hull,glacis,lambda x,y:roof(x,y)+.002,lambda x,y:roof(x,y)+.012,tag='glacis')
    # Small driver's station inset into the upper glacis, with a protected three-pane viewer.
    plate(hull,rect(-.112,-.687,.238,.169,.035),lambda x,y:roof(x,y)+.009,lambda x,y:roof(x,y)+.021,'Dark')
    plate(hull,rect(-.112,-.688,.225,.157,.032),lambda x,y:roof(x,y)+.018,lambda x,y:roof(x,y)+.029)
    for x in [-.177,-.111,-.045]:
        box(hull,(x,-.741,.426),(.058,.039,.024),'Olive',cut=.004)
        box(hull,(x,-.7605,.427),(.046,.003,.012),'Glass','lens')
    handle(hull,-.11,-.65,.441,.041,.0035,height=.012)
    # Overlapping articulated skirts. Their individual lower contours step with the suspension.
    for s in (-1,1):
        xs=lambda x:s*x
        side=[(xs(.395),-1.148),(xs(.526),-1.148),(xs(.574),-1.061),
              (xs(.574),1.057),(xs(.55),1.149),(xs(.397),1.149)]
        def fz(x,y): return .383-max(0.,abs(y)-.925)*.32
        plate(hull,side,lambda x,y:fz(x,y)-.022,fz,tag='fender')
        ys=[-1.037,-.714,-.389,-.055,.28,.609,.931,1.064]
        for j,(a,b) in enumerate(zip(ys,ys[1:])):
            a+=.005
            b-=.005
            low=.185+([.049,.012,0,.004,.001,.014,.071][j])
            # Outward face has angled leading and trailing lower corners.
            yz=[(a,.381),(b,.381),(b,low+.028),(b-.024,low),
                (a+.032,low-.005),(a,low+.026)]
            if j in (0,6):
                yz[0]=(a,fz(0,a))
                yz[1]=(b,fz(0,b))
            loft(hull,[[(xs(.538),y,z) for y,z in yz],[(xs(.572),y,z-.004) for y,z in yz]],'Paint','skirt')
            if j<6:
                m=(a+b)*.5
                box(hull,(xs(.513),m,.387),(.114,b-a-.006,.014),'Paint','fender',.014)
                box(hull,(xs(.514),m,.3945),(.034,b-a-.037,.003),'TeamColor','stripe',.005)
                for y in [a+.046,b-.046]:
                    bolt(hull,(xs(.5725),y,.347),.009,'Olive',(s,0,0))
                rod(hull,(xs(.565),m-.042,.373),(xs(.565),m+.042,.373),.008,'Olive',8)
        # Flexible end flaps, mounting bar and fasteners.
        for e in (-1,1):
            y=e*1.128
            loft(hull,[[(xs(.405),y,.313),(xs(.566),y,.313),(xs(.557),y+e*.019,.149),(xs(.417),y+e*.019,.154)],
                       [(xs(.405),y+e*.004,.313),(xs(.566),y+e*.004,.313),(xs(.557),y+e*.023,.149),(xs(.417),y+e*.023,.154)]],
                       'Dark','rubber')
            box(hull,(xs(.485),y,.309),(.157,.017,.017),'Olive')
        # Recessed paired lamps and bent protective cage on front corners.
        box(hull,(xs(.47),-1.009,.356),(.119,.08,.069),'Paint',cut=.009)
        for x in (.442,.5):
            rod(hull,(xs(x),-1.046,.357),(xs(x),-1.056,.357),.022,'Dark',12)
            rod(hull,(xs(x),-1.054,.357),(xs(x),-1.059,.357),.017,'Glass',12,'lamp')
        for y in (-1.071,-1.009):
            tube(hull,[(xs(.408),y,.337),(xs(.408),y,.379),(xs(.419),y,.397),(xs(.524),y,.397),
                       (xs(.538),y,.381),(xs(.538),y,.336)],.005,'Olive')
        for x in (.423,.519):
            rod(hull,(xs(x),-1.071,.398),(xs(x),-1.009,.398),.004,'Olive',6)
        # Bow towing lugs, shackles, and small lifting pads.
        box(hull,(xs(.31),-1.089,.28),(.044,.066,.043),'Metal',cut=.006)
        tube(hull,[(xs(.297),-1.107,.287),(xs(.293),-1.132,.268),(xs(.302),-1.142,.25),
                   (xs(.322),-1.142,.25),(xs(.33),-1.131,.267),(xs(.322),-1.107,.287)],.008,'Metal',8)
        handle(hull,xs(.362),-.815,roof(0,-.815)+.012,.059,.006,'Paint',.025,'y')
        for y in [-1.032,-.838,-.752]:
            bolt(hull,(xs(.393),y,roof(0,y)+.012),.008)
    # Towing hawser alongside the starboard skirt. Separate eyes and band clamps.
    path=[(.579,-.786,.287),(.581,-.71,.273),(.581,-.48,.249),(.581,-.18,.232),
          (.581,.15,.234),(.581,.45,.252),(.58,.69,.288)]
    tube(hull,path,.008,'Metal',8,'wire')
    for y,d in [(-.786,-1),(.69,1)]:
        tube(hull,[(.58,y,.287),(.58,y+d*.044,.31),(.58,y+d*.072,.309),(.58,y+d*.081,.295),
                   (.58,y+d*.071,.279),(.58,y+d*.042,.28),(.58,y,.287)],.0065,'Metal',7,'wire')
        box(hull,(.58,y,.287),(.019,.04,.023),'Olive')
    for y,z in [(-.48,.249),(.15,.234),(.45,.252)]:
        box(hull,(.58,y,z),(.019,.016,.032),'Paint')
    # Engine panels are visible behind the bustle. Raised bevel frames enclose real louvers.
    for s in (-1,1):
        x=s*.219
        plate(hull,rect(x,.918,.392,.301,.02),.412,.43,'Paint','deck')
        box(hull,(x,.917,.432),(.341,.243,.01),'Dark','soot',.009)
        for i in range(10):
            y=.811+i*.0236
            yz=[(y-.008,.434),(y+.007,.432),(y+.007,.438),(y-.005,.447)]
            loft(hull,[[(x-.158,a,b) for a,b in yz],[(x+.158,a,b) for a,b in yz]],'Metal','louver')
        for xx in [-.102,.102]:
            box(hull,(x+xx,.919,.444),(.009,.24,.009),'Olive')
        for xx in [-.177,.177]:
            for yy in [.791,1.045]:
                bolt(hull,(x+xx,yy,.431),.006)
    # A single broad aft exhaust with a recessed dark throat and heat-stained guards.
    box(hull,(0,1.109,.307),(.623,.029,.119),'Metal','soot',.014)
    box(hull,(0,1.128,.309),(.573,.015,.086),'Dark','soot')
    for j in range(4):
        box(hull,(0,1.139,.276+j*.022),(.575,.015,.01),'Metal','soot')
    for x in [-.23,-.077,.077,.23]:
        box(hull,(x,1.142,.309),(.014,.01,.089),'Metal','soot')
    for s in (-1,1):
        handle(hull,s*.365,1.059,.414,.054,.006,'Metal',.024)
        box(hull,(s*.399,1.111,.337),(.061,.017,.026),'Dark')
    # Turret bearing and shadow gap belong to the hull.
    lathe(hull,(0,PIVOT[1],.41),(0,PIVOT[1],.451),[(0,.318),(.28,.347),(.75,.347),(1,.327)],'Metal','turned',36)


def running_gear():
    # The shoe centres follow the convex envelope of all the load-bearing wheels.
    circles=[(-.929,.187,.138),(-.732,.141,.126),(.732,.141,.126),(.921,.204,.141)]
    cloud=sorted((y+r*math.cos(i*TAU/32),z+r*math.sin(i*TAU/32))
                 for y,z,r in circles for i in range(32))
    def half(points):
        h=[]
        for p in points:
            while len(h)>1:
                a,b=h[-2:]
                if (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])>1e-10:
                    break
                h.pop()
            h.append(p)
        return h
    outline=half(cloud)[:-1]+half(reversed(cloud))[:-1]
    outline=[Vector(q) for q in outline]
    cum=[0]
    for i,p in enumerate(outline):
        cum.append(cum[-1]+(outline[(i+1)%len(outline)]-p).length)
    def point(t):
        t%=cum[-1]
        i=bisect.bisect_right(cum,t)-1
        return outline[i].lerp(outline[(i+1)%len(outline)],(t-cum[i])/(cum[i+1]-cum[i]))
    for s in (-1,1):
        # Concentric tyre, steel rim, dished wheel centre and proud axle cover.
        for j in range(7):
            y=-.732+j*.244
            z=.135+(j%2)*.002
            a,b=(s*.402,y,z),(s*.548,y,z)
            lathe(tracks,a,b,[(0,.106),(.07,.119),(.76,.119),(.79,.099),
                              (.84,.096),(.91,.079),(.88,.047),(1,.035)],'Paint','wheel',16,
                  ['Dark','Dark','Dark','Paint','Paint','Paint','Olive'],
                  ['rubber','rubber','rubber','turned','wheel','wheel','turned'])
            rod(tracks,(s*.548,y,z),(s*.552,y,z),.029,'Paint',10,'wheelhub')
        for y,z,r in [(-.929,.187,.127),(.921,.204,.129)]:
            lathe(tracks,(s*.416,y,z),(s*.544,y,z),[(0,r*.84),(.09,r),(.72,r),
                        (.8,r*.96),(.82,r*.77),(.9,r*.7),(1,r*.31)],'Olive','idler',18,
                  ['Metal','Metal','Metal','Dark','Olive','Olive'])
            rod(tracks,(s*.544,y,z),(s*.551,y,z),r*.26,'Metal',10)
            if y>0:
                for x in [.424,.524]:
                    rim=[(y+(r+(.012 if i%4 in (1,2) else -.004))*math.cos(TAU*i/48),
                          z+(r+(.012 if i%4 in (1,2) else -.004))*math.sin(TAU*i/48)) for i in range(48)]
                    loft(tracks,[[(s*x,yy,zz) for yy,zz in rim],[(s*(x+.012),yy,zz) for yy,zz in rim]],'Metal','tooth')
        # Recessed continuous track belt beneath discrete hinge plates and tread pads.
        verts=[]
        for i,p in enumerate(outline):
            t=(outline[(i+1)%len(outline)]-outline[i-1]).normalized()
            normal=Vector((t.y,-t.x))
            for x,d in [(.411,-.012),(.549,-.012),(.549,-.004),(.411,-.004)]:
                yz=p+normal*d
                verts.append((s*x,yz.x,yz.y))
        faces=[]
        for i in range(len(outline)):
            for j in range(4):
                f=(4*i+j,4*i+(j+1)%4,4*((i+1)%len(outline))+(j+1)%4,4*((i+1)%len(outline))+j)
                faces.append(f if s>0 else f[::-1])
        tracks.solid(verts,faces,[('Dark','rubber',False)]*len(faces))
        count=round(cum[-1]/.064)
        pitch=cum[-1]/count
        for i in range(count):
            t=(i+.5)*pitch
            p=point(t)
            tangent=(point(t+pitch*.32)-point(t-pitch*.32)).normalized()
            normal=Vector((tangent.y,-tangent.x))
            def at(x,d,h):
                yz=p+tangent*d+normal*h
                return (s*x,yz.x,yz.y)
            for poly,lo,hi,mat,tag in [
                ([(.401,-.025),(.558,-.025),(.558,.026),(.401,.028)],-.006,.006,'Metal','shoe'),
                ([(.415,-.016),(.478,-.022),(.544,-.010),(.544,.009),(.478,.0),(.415,.012)],.005,.015,'Dark','tread')]:
                if tag=='tread' and p.y>.326 and abs(p.x)<.89:
                    continue  # Raised pads within the upper track tunnel face the fender underside.
                loft(tracks,[[at(x,d,lo) for x,d in poly],[at(x,d,hi) for x,d in poly]],mat,tag)


def turret_body():
    # The roof narrows in two stages. The broad lower shoulders break at the bustle.
    lower=[(-.218,-.423),(-.109,-.483),(.107,-.483),(.239,-.407),
           (.385,-.182),(.403,.215),(.328,.346),(.319,.65),
           (.25,.723),(-.256,.723),(-.324,.641),(-.326,.354),(-.408,.228),(-.388,-.17)]
    belt=[(-.235,-.459),(-.112,-.506),(.109,-.506),(.249,-.437),
          (.439,-.187),(.449,.232),(.36,.377),(.354,.663),
          (.266,.757),(-.27,.757),(-.36,.655),(-.361,.381),(-.451,.235),(-.44,-.165)]
    roof=[(-.177,-.34),(-.097,-.389),(.093,-.389),(.184,-.336),
          (.346,-.132),(.355,.199),(.294,.343),(.293,.597),
          (.221,.669),(-.22,.669),(-.295,.592),(-.294,.337),(-.351,.199),(-.342,-.118)]
    def rz(y): return .717-max(0.,y-.17)*.091
    loft(turret,[[(x,y,.449) for x,y in lower],[(x,y,.531) for x,y in belt],
                 [(x,y,rz(y)) for x,y in roof]],'Paint','turret')
    # Separate cheek modules flank a recessed gun embrasure. Both have a lower return facet.
    for s in (-1,1):
        stations=[
            [(s*x,y,z) for x,y,z in row]
            for row in [
              [(.097,-.493,.486),(.206,-.47,.487),(.405,-.208,.488),(.411,-.093,.49),(.115,-.19,.49)],
              [(.098,-.563,.552),(.201,-.539,.551),(.437,-.216,.552),(.436,-.107,.554),(.115,-.19,.55)],
              [(.1,-.433,.674),(.17,-.422,.678),(.353,-.169,.701),(.352,-.112,.704),(.115,-.19,.691)]]]
        loft(turret,stations,'Paint','cheek')
        for x,y,z in [(.128,-.442,.666),(.206,-.388,.685),(.31,-.233,.7)]:
            bolt(turret,(s*x,y,z),.0065,'Paint')
    # Extra roof skin with keyed corners and a fine, dark perimeter joint.
    top=[(-.204,-.292),(-.08,-.331),(.088,-.331),(.228,-.261),(.321,-.118),
         (.333,.174),(.281,.299),(.2,.335),(-.211,.335),(-.325,.212),(-.326,-.118)]
    plate(turret,top,lambda x,y:rz(y)-.002,lambda x,y:rz(y)+.004,'Metal','seam')
    plate(turret,top,lambda x,y:rz(y)+.003,lambda x,y:rz(y)+.01,inset=.984,tag='roof')
    # Commander cupola: glazed facets under a brow and a split hinged top.
    x,y=.163,.031
    lathe(turret,(x,y,.722),(x,y,.754),[(0,.112),(.18,.126),(.77,.126),(1,.117)],'Olive','turned',12)
    for i in range(9):
        a=TAU*i/9
        radial=Vector((math.cos(a),math.sin(a),0))
        tangent=Vector((-radial.y,radial.x,0))
        cen=Vector((x,y,.742))+.123*radial
        loft(turret,[[cen+u*tangent+v*radial+Vector((0,0,h)) for u,v in
                      [(-.023,-.004),(.023,-.004),(.021,.003),(-.021,.003)]] for h in [-.006,.006]],
             'Glass','lens')
    lathe(turret,(x,y,.754),(x,y,.768),[(0,.119),(.4,.122),(1,.111)],'Paint','hatch',16)
    box(turret,(x,y+.071,.773),(.105,.021,.014),'Olive',cut=.004)
    handle(turret,x-.043,y-.019,.768,.047,.004,'Metal',.014,'y')
    # Port hatch with a raised hinge bar and its own forward-facing viewer.
    x,y=-.152,.103
    plate(turret,rect(x,y,.219,.246,.052),.727,.743,'Olive','hatch')
    plate(turret,rect(x,y,.202,.227,.048),.743,.754,tag='hatch')
    for xx in [-.069,.069]:
        box(turret,(x+xx,y+.101,.756),(.036,.037,.017),'Olive',cut=.004)
    rod(turret,(x-.094,y+.108,.76),(x+.094,y+.108,.76),.009,'Metal',10)
    handle(turret,x+.044,y-.03,.754,.044,.004,'Metal',.014,'y')
    # Gunner's doghouse. Armoured eyebrows shade the recessed optical glass.
    x,y=-.222,-.136
    loft(turret,[section(x,y,.153,.125,.015,.72),section(x,y,.143,.114,.012,.78),
                 section(x,y+.004,.134,.103,.009,.794)],'Paint','optic')
    box(turret,(x,y-.059,.757),(.113,.01,.043),'Dark','seam',.003)
    for xx in [-.024,.03]:
        box(turret,(x+xx,y-.065,.759),(.049,.005,.027),'Glass','lens')
    box(turret,(x,y-.064,.784),(.147,.032,.011),'Olive','plate',.004)
    for x in [-.1,-.03]:
        box(turret,(x,-.252,.739),(.058,.047,.028),'Paint',cut=.006)
        box(turret,(x,-.276,.739),(.046,.005,.013),'Glass','lens')
    # Twin bustle bins, grey removable covers, draw catches, and hinges.
    for s in (-1,1):
        x=s*.17
        box(turret,(x,.514,.688),(.30,.301,.065),'Olive','stow',.021)
        box(turret,(x,.513,.724),(.309,.303,.016),'Dark','seam',.024)
        box(turret,(x,.513,.735),(.302,.298,.018),'TeamColor','lid',.024)
        for yy in [.423,.598]:
            box(turret,(x+s*.149,yy,.714),(.014,.034,.04),'Metal','catch',.003)
        for xx in [-.09,.09]:
            box(turret,(x+xx,.651,.746),(.047,.018,.01),'Olive')
        handle(turret,x,.426,.744,.045,.0035,'Metal',.011)
    # Open steel stowage basket, with separate rolled, olive-drab canvas.
    for x in [-.297,-.148,0,.148,.297]:
        tube(turret,[(x,.688,.569),(x,.794,.565),(x,.816,.587),(x,.816,.66)],.006,'Olive',6)
    for z in [.594,.646]:
        tube(turret,[(-.322,.692,z),(-.322,.783,z),(-.294,.816,z),(.294,.816,z),
                     (.322,.783,z),(.322,.692,z)],.0065,'Olive',7)
    # Pliable bundles have irregular cross-sections, strap compression, and end folds.
    def bedroll(x0,x1,y,z,rad):
        ts=[(0,.72),(.035,.92),(.12,1),(.235,1.03),(.25,.89),(.285,.89),
            (.31,1.025),(.52,1.045),(.715,1),(.735,.89),(.77,.89),(.79,1.01),(.945,.98),(1,.78)]
        rings=[]
        for j,(t,r) in enumerate(ts):
            ring=[]
            for i in range(12):
                a=TAU*i/12
                d=rad*r*(1+.035*math.sin(a*3+t*4)+.022*math.sin(a*5-t*6))
                ring.append((x0+(x1-x0)*t,y+1.03*d*math.cos(a),z+d*.87*math.sin(a)))
            rings.append(ring)
        loft(turret,rings,'Olive','cloth',
             [('Dark' if j in (4,9) else 'Olive') for j in range(len(ts)-1)],smooth=True)
    bedroll(-.285,.053,.763,.642,.046)
    box(turret,(.18,.756,.624),(.204,.094,.083),'Paint','stow',.011)
    for x in [.119,.241]:
        box(turret,(x,.756,.667),(.016,.093,.005),'Olive')
    # Smoke dischargers in two short, splayed banks above the turret shoulders.
    for s in (-1,1):
        box(turret,(s*.402,.086,.598),(.06,.18,.087),'Olive','cast',.016)
        for j in range(3):
            y=.018+j*.054
            a=Vector((s*.4,y,.606))
            b=a+Vector((s*(.061+.006*j),-.039+.009*j,.062))
            lathe(turret,a,b,[(0,.021),(.18,.026),(.3,.024),(.87,.024),(.9,.026),(1,.026)],'Olive','turned',10,
                  ['Metal','Olive','Olive','Metal','Olive'])
            d=(b-a).normalized()
            rod(turret,b,b+d*.0015,.019,'Dark',10,'rubber')
        handle(turret,s*.281,-.13,.715,.065,.006,'Paint',.025,'y')
        # Whip sockets and insulated tips; slightly different heights break the roof silhouette.
        x,y=s*.264,.308
        lathe(turret,(x,y,.702),(x,y,.751),[(0,.019),(.32,.021),(.39,.014),(1,.011)],'Olive','turned',10)
        tube(turret,[(x,y,.745),(x+s*.003,y+.004,.788),(x+s*.012,y+.025,.905),
                     (x+s*.024,y+.054,.992 if s>0 else 1.054)],.0025,'Metal',6)
    for x,y in [(-.28,.244),(.286,.227),(.253,-.18),(-.061,-.307),(.072,-.306),(-.275,-.191)]:
        bolt(turret,(x,y,rz(y)+.009),.007,'Metal')


def weapons():
    # Rounded-corner shield sits between the independent cheek pieces.
    rings=[]
    for y,w,h,z in [(-.412,.228,.202,.577),(-.481,.236,.199,.577),(-.55,.204,.162,.577),(-.577,.15,.133,.576)]:
        rings.append([(x,y,zz) for x,zz in rect(0,z,w,h,.035)])
    loft(gun,rings,'Paint','mantlet',side_mats=['Olive','Paint','Paint'])
    def barrel(y0,y1,profile,material,tag='barrel',n=16,mats=None):
        lathe(gun,(0,y0,.573),(0,y1,.573),profile,material,tag,n,mats)
    barrel(-.561,-.657,[(0,.068),(.23,.072),(.78,.061),(1,.054)],'Metal')
    barrel(-.626,-1.776,[(0,.044),(.15,.043),(.44,.036),(.77,.029),(1,.027)],'Paint')
    # Removable thermal jacket with two narrow sections, collar clamps and a bore evacuator.
    for a,b,r0,r1 in [(-.65,-.847,.052,.049),(-.862,-1.018,.049,.047),
                       (-1.204,-1.415,.041,.038),(-1.429,-1.571,.037,.035)]:
        barrel(a,b,[(0,r0-.004),(.035,r0),(.97,r1),(1,r1-.003)],'Paint',n=16)
    barrel(-1.013,-1.213,[(0,.045),(.12,.060),(.83,.058),(1,.041)],'Paint',n=20)
    for y,r in [(-.679,.053),(-.848,.05),(-1.035,.060),(-1.183,.059),(-1.415,.039),(-1.571,.036)]:
        barrel(y,y-.013,[(0,r),(1,r)],'Olive',n=12)
    # Open muzzle is built as a continuous profile with a recessed bore and black interior.
    barrel(-1.771,-1.849,[(0,.029),(.10,.033),(.86,.033),(1,.031),(1,.022),(.85,.021),(.23,.020)],
           'Dark','bore',20,['Metal','Dark','Dark','Metal','Dark','Dark'])
    box(gun,(.021,-1.77,.604),(.034,.093,.026),'Olive','optic',.005)
    box(gun,(.022,-1.728,.604),(.022,.006,.017),'Glass','lens')
    # Small roof weapon on an offset pintle, pointing a few degrees off the main bore.
    x,y,z=PINTLE
    x+=.092
    lathe(mg,(x,y,.722),(x,y,.791),[(0,.028),(.16,.029),(.25,.014),(.72,.014),(1,.023)],'Olive','cast',12)
    for dx in [-.019,.019]:
        box(mg,(x+dx,y,.796),(.01,.034,.042),'Olive','cast')
    box(mg,(x,y-.021,.821),(.042,.114,.038),'Dark','receiver',.005)
    box(mg,(x,y-.018,.843),(.048,.092,.009),'Metal','receiver',.005)
    box(mg,(x,y+.051,.817),(.031,.048,.019),'Olive')
    for dx in [-.021,.021]:
        rod(mg,(x+dx,y+.061,.811),(x+dx,y+.063,.837),.005,'Dark',7)
    lathe(mg,(x,y-.076,.823),(x,y-.27,.823),[(0,.014),(.38,.013),(.42,.008),(.86,.006),(.89,.009),(1,.009)],
          'Dark','turned',10)
    for i in range(4):
        rod(mg,(x,y-.082-i*.015,.823),(x,y-.088-i*.015,.823),.014,'Metal',10)
    box(mg,(x+.046,y-.016,.814),(.049,.072,.044),'Olive','stow',.004)
    box(mg,(x+.046,y-.017,.839),(.052,.075,.008),'Olive')
    # Rotate the entire roof station as a rigid assembly around its pedestal.
    a=math.radians(12)
    for i,(xx,yy,zz) in enumerate(mg.verts):
        dx,dy=xx-x,yy-y
        mg.verts[i]=(x+dx*math.cos(a)-dy*math.sin(a),y+dx*math.sin(a)+dy*math.cos(a),zz)
    mg.origin=Vector((x,y,.722))


def remove_enclosed_faces(group):
    """Discard a polygon only if one convex solid on the same rigid assembly encloses it."""
    bodies=[]
    for part in group:
        verts=np.array(part.verts)
        for v,n,f,k in part.solids:
            vv=verts[v:v+n]
            lo,hi=vv.min(0),vv.max(0)
            if (hi-lo).min()<.003:
                continue
            planes=[]
            for face in part.faces[f:f+k]:
                q=verts[list(face)]
                normal=np.cross(q[1]-q[0],q[-1]-q[0])
                norm=np.linalg.norm(normal)
                if norm<1e-10:
                    continue
                normal/=norm
                planes.append([*normal,-normal.dot(q[0])])
            planes=np.array(planes)
            if len(planes) and (vv@planes[:,:3].T+planes[:,3]).max()<.000015:
                bodies.append((part,f,k,lo,hi,planes))
    for part in group:
        verts=np.array(part.verts)
        faces=[verts[list(f)] for f in part.faces]
        lo=np.array([q.min(0) for q in faces])
        hi=np.array([q.max(0) for q in faces])
        keep=np.ones(len(faces),bool)
        for owner,f,k,bmin,bmax,planes in bodies:
            test=keep & (lo>=bmin-.000001).all(1) & (hi<=bmax+.000001).all(1)
            if owner is part:
                test[f:f+k]=False
            for i in np.flatnonzero(test):
                d=faces[i]@planes[:,:3].T+planes[:,3]
                if d.max()<=.000001 and np.max(np.mean(d,axis=0))<-.000001:
                    keep[i]=False
        part.faces=[f for f,k in zip(part.faces,keep) if k]
        part.styles=[s for s,k in zip(part.styles,keep) if k]


def fittings():
    # Cast-in ribs on the mantlet cover sit ahead of the turret roof.
    for y in [-.455,-.481]:
        loft(gun,[[(x,y+d,z) for x,z in rect(0,.577,.236,.201,.032)] for d in [-.004,.004]],
             'Olive','mantlet')
    # Access lids on both hull shoulders, with captive, slotted quarter-turn catches.
    for s in (-1,1):
        for a,b in [(-.64,-.34),(.345,.724)]:
            x=s*.391
            box(hull,(x,(a+b)/2,.422),(.128,b-a,.01),'Metal','seam',.013)
            box(hull,(x,(a+b)/2,.428),(.12,b-a-.009,.006),'Paint','roof',.012)
            for y in [a+.027,b-.027]:
                bolt(hull,(s*.431,y,.431),.0065,'Olive')
        # Bolted steel breakwater across the upper glacis.
        a,b=s*.243,s*.395
        rod(hull,(a,-.757,.405),(b,-.757,.405),.007,'Olive',6)
        for x in [a,b]:
            box(hull,(x,-.757,.396),(.017,.029,.019),'Paint')
    # Compact side locker and a grab rail on the bustle flank.
    box(turret,(.353,.50,.621),(.069,.223,.083),'Olive','stow',.012)
    box(turret,(.389,.501,.627),(.008,.204,.064),'Paint','stow',.003)
    for y in [.429,.571]:
        box(turret,(.396,y,.65),(.008,.024,.031),'Metal','catch',.002)
    tube(turret,[(.343,.371,.629),(.369,.371,.68),(.377,.395,.69),(.377,.588,.69),
                 (.37,.608,.681),(.343,.608,.653)],.005,'Olive',7)
    # Cupola latch, hinge knuckles and a raised visor above the gunner's optical window.
    for x in [.129,.197]:
        rod(turret,(x-.019,.117,.771),(x+.019,.117,.771),.009,'Metal',8)
    box(turret,(.208,-.031,.771),(.029,.016,.01),'Olive',cut=.003)
    box(turret,(-.222,-.204,.755),(.118,.011,.045),'Dark','seam',.004)
    for x,w in [(-.247,.05),(-.194,.038)]:
        box(turret,(x,-.211,.756),(w,.003,.027),'Glass','lens')
    # Feed tray and a hooded sight give the roof weapon a distinct silhouette.
    x,y=.285,.11
    box(mg,(x+.026,y-.032,.831),(.034,.031,.012),'Metal')
    tube(mg,[(x+.03,y-.152,.829),(x+.03,y-.152,.847),(x+.041,y-.151,.851),
             (x+.049,y-.15,.846),(x+.049,y-.15,.829)],.0028,'Metal',5)
    box(mg,(x-.008,y+.001,.848),(.014,.018,.007),'Dark')


def geometry():
    chassis()
    running_gear()
    turret_body()
    weapons()
    fittings()
    dz=-min(v[2] for v in tracks.verts)
    tracks.verts=[(x,y,z+dz) for x,y,z in tracks.verts]
    for group in [[hull,tracks],[turret],[gun],[mg]]:
        remove_enclosed_faces(group)
    print('Rigid assembly triangle counts',[(p.name,sum(len(f)-2 for f in p.faces)) for p in parts],flush=True)


def linear(c):
    c=c/255.
    return c/12.92 if c<.04045 else ((c+.055)/1.055)**2.4


def material(name, rgb, rough=.78, metal=0):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*[linear(c) for c in rgb],1)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=m.diffuse_color
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    return m


def objects():
    for name in MATERIALS:
        material(name,RGB[name],.3 if name=='Glass' else .8,.35 if name=='Metal' else .06)
    root=bpy.data.objects.new('Tank',None)
    bpy.context.collection.objects.link(root)
    for p in parts:
        p.finish(turret.obj if p in (mg,gun) else root)
    return root


def preview_scene(target, quick=False):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=8 if quick else 42
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.cycles.diffuse_bounces=3
    world=bpy.data.worlds.new('Desert skylight')
    world.use_nodes=True
    world.node_tree.nodes['Background'].inputs[0].default_value=(.68,.77,.92,1)
    world.node_tree.nodes['Background'].inputs[1].default_value=.43
    scene.world=world
    ground=material('Ground | compacted sand',(143,119,88),.96)
    nt=ground.node_tree
    bs=nt.nodes.get('Principled BSDF')
    def node(t): return nt.nodes.new(t)
    def wire(a,b): nt.links.new(a,b)
    def noise(coords,scale,detail,rough):
        n=node('ShaderNodeTexNoise')
        wire(coords,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Fac']
    def calc(op,a,b=None):
        n=node('ShaderNodeMath')
        n.operation=op
        for i,sock in enumerate([a,b]):
            if sock is None: continue
            if isinstance(sock,(float,int)): n.inputs[i].default_value=sock
            else: wire(sock,n.inputs[i])
        return n.outputs[0]
    pos=node('ShaderNodeNewGeometry').outputs['Position']
    large=noise(pos,1.05,5,.7)
    grit=noise(pos,92,3,.77)
    fine=noise(pos,390,2,.65)
    mid=noise(pos,13,5,.73)
    sep=node('ShaderNodeSeparateXYZ')
    wire(pos,sep.inputs[0])
    x,y=sep.outputs['X'],sep.outputs['Y']
    # Fractured hardpan breaks through windblown sand in irregular patches.
    distort=node('ShaderNodeTexNoise')
    wire(pos,distort.inputs['Vector'])
    distort.inputs['Scale'].default_value=29
    scale_vec=node('ShaderNodeVectorMath')
    scale_vec.operation='SCALE'
    wire(distort.outputs['Color'],scale_vec.inputs[0])
    scale_vec.inputs['Scale'].default_value=.028
    warped=node('ShaderNodeVectorMath')
    warped.operation='ADD'
    wire(pos,warped.inputs[0])
    wire(scale_vec.outputs[0],warped.inputs[1])
    cells=node('ShaderNodeTexVoronoi')
    cells.feature='DISTANCE_TO_EDGE'
    cells.voronoi_dimensions='2D'
    wire(warped.outputs[0],cells.inputs['Vector'])
    cells.inputs['Scale'].default_value=15
    cracks=calc('MAXIMUM',0,calc('SUBTRACT',1,calc('MULTIPLY',cells.outputs['Distance'],26)))
    crust=calc('MINIMUM',1,calc('MAXIMUM',0,calc('MULTIPLY',calc('SUBTRACT',large,.42),6)))
    cracks=calc('MULTIPLY',cracks,crust)
    # A restrained pair of track impressions recedes from the rear. Break up the print edges.
    offset=calc('SUBTRACT',calc('ABSOLUTE',x),.479)
    width=calc('ABSOLUTE',calc('ADD',offset,calc('MULTIPLY',calc('SUBTRACT',mid,.5),.024)))
    inside=calc('MINIMUM',1,calc('MAXIMUM',0,calc('MULTIPLY',calc('SUBTRACT',.071,width),140)))
    phase=calc('ADD',y,calc('MULTIPLY',width,.39))
    wave=calc('COSINE',calc('MULTIPLY',phase,TAU/.064))
    marks=calc('MULTIPLY',inside,calc('MULTIPLY',calc('GREATER_THAN',y,.9),
               calc('ADD',.25,calc('MULTIPLY',.75,calc('MAXIMUM',0,wave)))))
    pattern=calc('ADD',calc('MULTIPLY',large,.38),calc('ADD',calc('MULTIPLY',mid,.32),calc('MULTIPLY',grit,.30)))
    pattern=calc('SUBTRACT',pattern,calc('MULTIPLY',marks,.06))
    pattern=calc('SUBTRACT',pattern,calc('MULTIPLY',cracks,.066))
    pattern=calc('ADD',pattern,calc('MULTIPLY',calc('SUBTRACT',fine,.5),.20))
    ramp=node('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position=.24
    ramp.color_ramp.elements[0].color=(*[linear(c) for c in (88,71,55)],1)
    ramp.color_ramp.elements[1].position=.72
    ramp.color_ramp.elements[1].color=(*[linear(c) for c in (168,143,109)],1)
    wire(pattern,ramp.inputs[0])
    wire(ramp.outputs[0],bs.inputs['Base Color'])
    bump=node('ShaderNodeBump')
    height=calc('ADD',calc('MULTIPLY',fine,.32),calc('ADD',calc('MULTIPLY',grit,.46),calc('MULTIPLY',mid,.36)))
    height=calc('SUBTRACT',height,calc('MULTIPLY',cracks,.29))
    wire(calc('SUBTRACT',height,calc('MULTIPLY',marks,.5)),bump.inputs['Height'])
    bump.inputs['Distance'].default_value=.006
    bump.inputs['Strength'].default_value=.36
    wire(bump.outputs[0],bs.inputs['Normal'])
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.0003))
    bpy.context.object.data.materials.append(ground)
    # Small chipped stones are flattened, asymmetric meshes with buried lower edges.
    gravel=[material('Ground aggregate '+str(i),c,.91) for i,c in enumerate([(122,100,76),(153,132,102),(142,119,94),(160,140,111)])]
    verts,faces,indices=[],[],[]
    rr=random.Random(595)
    for i in range(4650):
        x,y=rr.uniform(-3.5,3.5),rr.uniform(-3.5,3.5)
        if abs(x)<.59 and abs(y)<1.16: continue
        r=.002+.015*rr.random()**3
        if rr.random()<.048: r*=1.65
        stretch=rr.uniform(.55,1.05)
        h=r*rr.uniform(.25,.55)
        a=rr.random()*TAU
        start=len(verts)
        for j in range(6):
            b=a+TAU*j/6
            v=r*rr.uniform(.7,1.22)
            verts.append((x+v*math.cos(b),y+stretch*v*math.sin(b),-.0004))
        verts.append((x+.2*r,y-.18*r,h))
        k=rr.randrange(len(gravel))
        for j in range(6):
            faces.append((start+j,start+(j+1)%6,start+6))
            indices.append(k)
    mesh=bpy.data.meshes.new('Gravel scatter')
    mesh.from_pydata(verts,[],faces)
    ob=bpy.data.objects.new('Gravel scatter',mesh)
    bpy.context.collection.objects.link(ob)
    for m in gravel: mesh.materials.append(m)
    for p,i in zip(mesh.polygons,indices): p.material_index=i
    sun=bpy.data.lights.new('Hard midday sun','SUN')
    sun.energy=3.75
    sun.color=(1,.925,.815)
    sun.angle=math.radians(1.8)
    light=bpy.data.objects.new(sun.name,sun)
    bpy.context.collection.objects.link(light)
    light.rotation_euler=Vector((-.70,-.49,-1.10)).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('Asset portrait')
    ob=bpy.data.objects.new(cam.name,cam)
    bpy.context.collection.objects.link(ob)
    scene.camera=ob
    az,el=math.radians(57),math.radians(50)
    eye=Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))
    focus=Vector((0,-.18,.335))
    ob.location=focus+eye*8
    ob.rotation_euler=(-eye).to_track_quat('-Z','Y').to_euler()
    cam.type='ORTHO'
    cam.ortho_scale=3.62
    scene.render.resolution_x=1440
    scene.render.resolution_y=1080
    scene.render.resolution_percentage=50 if quick else 100
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=str(target)
    bpy.ops.render.render(write_still=True)


class Chart:
    """A face in its own orthonormal frame; the atlas is shared across articulated meshes."""
    def __init__(self,part,poly,world):
        self.part,self.poly=part,poly
        q=world[np.array(part.faces[poly.index])]
        ed=np.roll(q,-1,axis=0)-q
        normal=np.cross(q-q.mean(0),np.roll(q,-1,axis=0)-q.mean(0)).sum(0)
        norm=np.linalg.norm(normal)
        if norm<1e-12:
            normal=np.array((0,0,1.))
        else:
            normal/=norm
        u=ed[np.argmax(np.einsum('ij,ij->i',ed,ed))]
        u=u-u.dot(normal)*normal
        u/=max(np.linalg.norm(u),1e-10)
        v=np.cross(normal,u)
        pp=np.column_stack(((q-q[0])@u,(q-q[0])@v))
        low=pp.min(0)
        self.origin=q[0]+low[0]*u+low[1]*v
        self.u,self.v,self.normal=u,v,normal
        self.xy=pp-low
        self.extent=self.xy.max(0)
        self.mat,self.tag,_=part.styles[poly.index]
        self.density=1.
        if normal[2]<-.65:
            self.density=.49
        elif self.tag in ('roof','hatch','lid','glacis','cheek','skirt','optic','stow','barrel','lens'):
            self.density=1.48
        elif part is tracks and self.tag not in ('wheel','tread'):
            self.density=.78


def pack_charts(charts):
    charts.sort(key=lambda c:-c.extent[1]*c.density)
    def layout(scale):
        x,y,row=0,0,0
        for c in charts:
            w,h=(max(1,math.ceil(v*scale*c.density))+5 for v in c.extent)
            if x+w>2048:
                x,y,row=0,y+row,0
            if y+h>2048 or w>2048:
                return False
            c.place=(x,y,w,h)
            x+=w
            row=max(row,h)
        return True
    lo,hi=50,800
    for _ in range(13):
        mid=(lo+hi)/2
        if layout(mid): lo=mid
        else: hi=mid
    assert layout(lo)
    return lo


def assemble_bvh(group):
    vertices,faces,styles=[],[],[]
    for p in group:
        base=len(vertices)
        vertices.extend(p.verts)
        faces.extend([tuple(base+i for i in f) for f in p.faces])
        styles.extend(p.styles)
    return BVHTree.FromPolygons(vertices,faces),styles


def atlas_fields(charts,scale):
    res=2048
    xyz=np.zeros((res,res,3),np.float32)
    edge=np.full((res,res),.5,np.float32)
    style=np.zeros((res,res),np.int16)
    occlusion=np.ones((res,res),np.float32)
    exposure=np.ones((res,res),np.float32)
    keys=list(dict.fromkeys((c.mat,c.tag) for c in charts))
    fields={}
    for group in [[hull,tracks],[turret],[gun],[mg]]:
        bvh,_=assemble_bvh(group)
        fields.update({p:bvh for p in group})
    for part in parts:
        part.obj.data.uv_layers.new(name='Tank atlas')
    rays=[(math.cos(i*2.399963)*math.sqrt((i+.5)/14),math.sin(i*2.399963)*math.sqrt((i+.5)/14),
           math.sqrt(1-(i+.5)/14)) for i in range(14)]
    density=np.ones((res,res),np.float32)*scale
    for c in charts:
        x,y,w,h=c.place
        resolution=scale*c.density
        xy=c.xy*resolution+np.array([x+2.5,y+2.5])
        uv=c.part.obj.data.uv_layers.active.uv
        for li,value in zip(c.poly.loop_indices,xy/res):
            uv[li].vector=value
        a,b=np.meshgrid((np.arange(w,dtype=np.float32)-2)/resolution,(np.arange(h,dtype=np.float32)-2)/resolution)
        region=np.s_[y:y+h,x:x+w]
        density[region]=resolution
        xyz[region]=c.origin+a[:,:,None]*c.u+b[:,:,None]*c.v
        style[region]=keys.index((c.mat,c.tag))
        exposure[region]=c.normal[2]
        # Distance to actual polygon edges, including clipping at segment ends.
        d2=np.full((h,w),10.,np.float32)
        for start,end in zip(c.xy,np.roll(c.xy,-1,axis=0)):
            dx,dy=end-start
            px,py=a-start[0],b-start[1]
            t=np.clip((px*dx+py*dy)/max(dx*dx+dy*dy,1e-14),0,1)
            np.minimum(d2,(px-t*dx)**2+(py-t*dy)**2,out=d2)
        edge[region]=np.sqrt(d2)
        # Bake local ambient occlusion between parts which always move together.
        rawdirs=[Vector(c.u*u+c.v*v+c.normal*n) for u,v,n in rays]
        tree=fields[c.part]
        su,sv=[max(1,math.ceil(t/.055)) for t in c.extent]
        ao=np.zeros((sv,su),np.float32)
        for j in range(sv):
            for i in range(su):
                origin=Vector(c.origin+c.normal*.0013+c.u*(i+.5)*c.extent[0]/su+
                              c.v*(j+.5)*c.extent[1]/sv)
                total=0
                for direction in rawdirs:
                    distance=tree.ray_cast(origin,direction,.167)[3]
                    if distance is not None:
                        total+=(1-distance/.167)**1.45
                ao[j,i]=total/len(rays)
        fu=np.clip(a/max(c.extent[0],1e-9)*su-.5,0,su-1)
        fv=np.clip(b/max(c.extent[1],1e-9)*sv-.5,0,sv-1)
        ix,iy=fu.astype(int),fv.astype(int)
        jx,jy=np.minimum(ix+1,su-1),np.minimum(iy+1,sv-1)
        fx,fy=fu-ix,fv-iy
        occlusion[region]=((ao[iy,ix]*(1-fx)+ao[iy,jx]*fx)*(1-fy)+
                           (ao[jy,ix]*(1-fx)+ao[jy,jx]*fx)*fy)
    return xyz,edge,style,occlusion,exposure,keys,density


# Coherent 3D noise is evaluated in hull coordinates, so features cross UV seams continuously.
NOISE=np.random.default_rng(4892).random((67,67,67),dtype=np.float32)
def noise(x,y,z,s):
    a,b,c=x*s+18.732,y*s+32.289,z*s+7.061
    i,j,k=np.floor(a).astype(np.int32),np.floor(b).astype(np.int32),np.floor(c).astype(np.int32)
    u,v,w=a-i,b-j,c-k
    u,v,w=(t*t*(3-2*t) for t in (u,v,w))
    def xy(d):
        n=NOISE
        return ((1-v)*((1-u)*n[i%67,j%67,(k+d)%67]+u*n[(i+1)%67,j%67,(k+d)%67])+
                 v*((1-u)*n[i%67,(j+1)%67,(k+d)%67]+u*n[(i+1)%67,(j+1)%67,(k+d)%67]))
    return xy(0)*(1-w)+xy(1)*w


def mask(a,b,x):
    return np.clip((x-a)/(b-a),0,1)


def shade_atlas(fields,scale):
    xyz,edge,ids,ao,nz,keys,density=fields
    rgb=np.zeros((2048,2048,3),np.uint8)
    rough=np.zeros((2048,2048),np.float32)
    metallic=np.zeros_like(rough)
    height=np.zeros_like(rough)
    colors=np.array([RGB[m] for m,t in keys])
    # Tonal variation stays in the paint family. Bright metal is confined to touched edges.
    for row in range(0,2048,128):
        region=np.s_[row:row+128,:]
        x,y,z=xyz[region].transpose(2,0,1)
        idx=ids[region]
        E=edge[region]
        A=ao[region]
        up=nz[region]
        def tags(*names): return np.isin(idx,[i for i,(m,t) in enumerate(keys) if t in names])
        def mats(*names): return np.isin(idx,[i for i,(m,t) in enumerate(keys) if m in names])
        paint=mats('Paint','TeamColor','Olive')
        steel=mats('Dark','Metal')
        glass=mats('Glass')
        tyre=tags('tread','rubber','cloth')
        platewear=tags('skirt','fender','glacis','deck','plate','turret','roof','cheek','hatch','lid','stow','mantlet')
        n1=noise(x,y,z,5.3)
        n2=noise(x,y,z,25)
        n3=noise(x,y,z,111)
        n4=noise(x,y,z,369)
        mix=n2*.37+n3*.38+n4*.25
        # Distinct runoff streaks on downward surfaces and faded, dappled anti-slip treatments.
        streak=noise(x*1.6,y*2.5,z*.17,47)
        lower=np.clip((.395-z)/.34,0,1)
        tone=(n1-.5)*10+(n2-.5)*9+(n3-.5)*8+(n4-.5)*9
        tone+=np.maximum(up,0)*4.0+(streak-.53)*(7+14*lower)*(1-np.abs(up))
        col=colors[idx].astype(np.float32)+tone[:,:,None]
        fabric=tags('cloth')
        col+=fabric[:,:,None]*((n2-.5)*25+(np.sin(y*850)*np.sin(x*930))*4)[:,:,None]
        dust=np.clip(.024+.38*lower+(.30*lower+.13)*(n2-.5)+.065*up+(.14+.17*lower)*(n1-.5),0,.57)
        dust*=np.where(glass,.15,1)
        dust*=np.where(mats('TeamColor'),.48,1)
        bowl=tags('wheel','wheelhub','idler')
        dust+=bowl*.10
        sand=np.array([157,137,108])+((n3-.5)*24+(n4-.5)*17)[:,:,None]
        col=col*(1-dust[:,:,None])+sand*dust[:,:,None]
        # Exposed primer, discrete chips and gently polished edge catches. No oxidation.
        width=.0014+.0045*mix+.0025*lower
        catch=np.exp(-E/(width*.68+.0001))*mask(.27,.63,mix)*platewear
        chips=mask(.75,.17,E/(width+.00001))*mask(.40,.61,mix)*paint*(~fabric)
        broad=mask(.0075,.0015,E)*mask(.55,.72,n2*.28+n3*.72)*platewear
        chips=np.maximum(chips*.86,broad*.73)
        col+=catch[:,:,None]*18
        chips*=np.where(tags('barrel','turned','wheel','wheelhub','idler','bore'),.09,1.)
        chipcolor=np.array([87,84,70])+((n4-.5)*22)[:,:,None]
        col=col*(1-chips[:,:,None])+chipcolor*chips[:,:,None]
        rubbed=steel*(~tyre)*np.where(tags('turned','bore'),.24,1.)*np.exp(-E/.0024)*mask(.25,.7,n3)
        col+=rubbed[:,:,None]*20
        col-=((8+23*A)*A)[:,:,None]
        grime=mask(.025,.0005,E)*mask(.35,.73,mix)*.27*(~glass)*(~tags('turned','barrel','bolt','lens'))
        col*=1-grime[:,:,None]
        relief=(n4-.5)*.00030+(n3-.5)*.00022-.00065*chips
        # Broken patches of dry clay collect on the lower armour and running gear.
        mud=mask(.45,.64,.53*n2+.31*n3+.16*n4)*mask(.35,.12,z)*(
            tags('skirt','lower','shoe','tread','wheel','wheelhub','idler','rubber','tooth'))
        clay=np.array([133,113,85])+((n4-.5)*18)[:,:,None]
        col=col*(1-.55*mud[:,:,None])+clay*.55*mud[:,:,None]
        relief+=mud*.0012
        # Blind-stamped bores and axle nuts on the wheels are baked into colour and normal.
        wy=(y+.732)-np.clip(np.round((y+.732)/.244),0,6)*.244
        wz=z-(.135+.000952+.002*(np.clip(np.round((y+.732)/.244),0,6)%2))
        wr=np.hypot(wy,wz)
        wa=np.arctan2(wz,wy)
        wheel=tags('wheel') & (np.abs(up)<.86)
        da=(wa+math.pi/7)%(TAU/7)-math.pi/7
        hole=np.hypot((wr-.079)/.009,da/.102)
        opening=mask(1.14,.74,hole)*wheel
        lip=np.exp(-((hole-1.24)/.24)**2)*wheel
        col=col*(1-opening[:,:,None]*.66)+lip[:,:,None]*14
        relief-=opening*.003
        nuts=mask(.0078,.0055,np.hypot(wr-.051,(da-.01)*.051))*wheel
        col+=nuts[:,:,None]*21
        relief+=nuts*.0021
        # Laser-cut service covers, screwholes and hatch stampings, in game-scale coordinates.
        def panel_dist(cx,cy,wx,ly,r):
            a,b=np.abs(x-cx)-wx/2+r,np.abs(y-cy)-ly/2+r
            return np.hypot(np.maximum(a,0),np.maximum(b,0))+np.minimum(np.maximum(a,b),0)-r
        glac=tags('glacis') & (up>.5)
        frontpanel=panel_dist(.183,-.901,.268,.199,.024)
        loader=tags('hatch') & (x<0) & (up>.7)
        lpanel=panel_dist(-.152,.103,.17,.189,.033)
        lid=tags('lid') & (up>.8)
        emboss=panel_dist(np.where(x>0,.17,-.17),.513,.259,.25,.026)
        roundh=tags('hatch') & (x>0) & (up>.8)
        circle=np.hypot(x-.163,y-.031)-.096
        seams=(np.exp(-(frontpanel/.0023)**2)*glac+np.exp(-(lpanel/.0018)**2)*loader+
               np.exp(-(emboss/.0023)**2)*lid+np.exp(-(circle/.0017)**2)*roundh)
        col*=1-.33*seams[:,:,None]
        relief-=seams*.00155
        # Paired die-pressed stiffeners in removable bin lids.
        lines=lid*mask(.098,.087,np.abs(y-.522))*np.exp(-((np.abs(np.abs(x)-.17)-.065)/.005)**2)
        col+=lines[:,:,None]*6
        relief+=lines*.0016
        # Anti-slip patches have irregular flecking and clean masked borders.
        nonslip=((glac & (x<-.035) & (panel_dist(-.203,-.915,.27,.178,.024)<0)) |
                 (tags('roof') & (up>.8) & (panel_dist(.056,-.17,.168,.164,.023)<0)))
        col+=nonslip[:,:,None]*((n4-.5)*33-10)[:,:,None]
        relief+=nonslip*(n4-.4)*.0013
        screw=np.zeros_like(x)
        for xx in [.078,.288]:
            for yy in [-.97,-.832]:
                d=np.hypot(x-xx,y-yy)
                screw=np.maximum(screw,glac*np.exp(-((d-.005)/.0016)**2))
        col*=1-.48*screw[:,:,None]
        relief-=.0014*screw
        # Carbon deposits around aft louvers over an otherwise dry, dusty finish.
        soot=tags('soot')*.32+tags('louver')*(.10+.23*mask(.8,1.05,y))
        col*=1-soot[:,:,None]
        # Desaturated optical glass, with subtle coated reflections across each pane.
        glaze=glass*(5+11*n1+6*n2)
        col[:,:,1]+=glaze*.42
        col[:,:,2]+=glaze*.7
        rr=.81+.07*(n2-.5)+.09*(n4-.5)+.04*lower+.055*A-.14*chips
        rr-=steel*.15+glass*.53+rubbed*.14
        rr+=tyre*.10+mud*.055
        mm=np.where(mats('Metal'),.65,np.where(mats('Dark') & ~tyre,.35,.025))+.26*chips
        mm*=1-.8*dust
        rough[region]=np.clip(rr,.18,.97)
        metallic[region]=np.clip(mm,0,1)
        height[region]=relief
        # Keep the tint editable as a glTF material factor. The grey regions of the
        # atlas store a neutral wear multiplier in linear-light space.
        team=mats('TeamColor')
        srgb=np.clip(col[team]/255.,0,1)
        value=np.where(srgb<=.04045,srgb/12.92,((srgb+.055)/1.055)**2.4)/linear(154)
        col[team]=255*np.where(value<=.0031308,12.92*value,1.055*np.maximum(0,value)**(1/2.4)-.055)
        rgb[region]=np.clip(col,0,255).astype(np.uint8)
    def half(a): return a.reshape(1024,2,1024,2).mean((1,3))
    rm=np.stack([np.ones((1024,1024)),half(rough),half(metallic)],axis=-1)
    # The atlas frame is right handed. Its axes match glTF tangent X and tangent Y.
    h=half(height)
    dy,dx=np.gradient(h)
    dy*=half(density)*.5
    dx*=half(density)*.5
    normal=np.stack([-dx,-dy,np.ones_like(dx)],axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    return rgb,(rm*255).astype(np.uint8),((normal*.5+.5)*255+.5).astype(np.uint8)


def write_png(path,pixels):
    """Write RGB8 in PNG scanline order from Blender bottom-up UV coordinates."""
    h,w=pixels.shape[:2]
    def chunk(name,data):
        return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
    raw=b''.join(b'\0'+row.tobytes() for row in pixels[::-1])
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+
                     chunk(b'IDAT',zlib.compress(raw,6))+chunk(b'IEND',b''))


def bake_atlas(folder):
    charts=[]
    for p in parts:
        v=np.array(p.verts)
        charts.extend(Chart(p,poly,v) for poly in p.obj.data.polygons)
    scale=pack_charts(charts)
    print('Baking shared UV atlas at',round(scale),'texels per tile',flush=True)
    fields=atlas_fields(charts,scale)
    maps=shade_atlas(fields,scale)
    images=[]
    for name,pixels in zip(['Desert paint','Surface roughness and metal','Stamped surface normals'],maps):
        path=folder/(name+'.png')
        write_png(path,pixels)
        image=bpy.data.images.load(str(path))
        image.name=name
        if len(images):
            image.colorspace_settings.name='Non-Color'
        image.pack()
        images.append(image)
    for name in MATERIALS:
        nt=bpy.data.materials[name].node_tree
        bs=nt.nodes.get('Principled BSDF')
        c,rm,n=[nt.nodes.new('ShaderNodeTexImage') for i in images]
        c.image,rm.image,n.image=images
        sep=nt.nodes.new('ShaderNodeSeparateColor')
        nm=nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(c.outputs['Color'],bs.inputs['Base Color'])
        nt.links.new(rm.outputs['Color'],sep.inputs[0])
        nt.links.new(sep.outputs['Green'],bs.inputs['Roughness'])
        nt.links.new(sep.outputs['Blue'],bs.inputs['Metallic'])
        nt.links.new(n.outputs['Color'],nm.inputs['Color'])
        nt.links.new(nm.outputs[0],bs.inputs['Normal'])


def read_glb(path):
    data=path.read_bytes()
    assert data[:4]==b'glTF'
    length=struct.unpack_from('<I',data,12)[0]
    return json.loads(data[20:20+length]),data[28+length:]


def finish_surface_set(path, png):
    """Preserve tangent gradients and expose a directly editable team pigment factor."""
    doc,binary=read_glb(path)
    # Blender creates one texture descriptor per material node. Identical sampler/image
    # pairs can be shared by every material without changing any pixel or sampling mode.
    textures=[]
    remap={}
    for index,texture in enumerate(doc['textures']):
        if texture not in textures:
            textures.append(texture)
        remap[index]=textures.index(texture)
    for mat in doc['materials']:
        pbr=mat['pbrMetallicRoughness']
        for slot in (mat['normalTexture'],pbr['baseColorTexture'],pbr['metallicRoughnessTexture']):
            slot['index']=remap[slot['index']]
    doc['textures']=textures
    team=next(m for m in doc['materials'] if m['name']=='TeamColor')
    team['pbrMetallicRoughness']['baseColorFactor']=[linear(154)]*3+[1.]
    normal=next(im for im in doc['images'] if im['name']=='Stamped surface normals')
    image_view=normal['bufferView']
    normal['mimeType']='image/png'
    data=bytearray()
    for index,view in enumerate(doc['bufferViews']):
        begin=view.get('byteOffset',0)
        payload=png.read_bytes() if index==image_view else binary[begin:begin+view['byteLength']]
        data.extend(bytes(-len(data)%4))
        view['byteOffset'],view['byteLength']=len(data),len(payload)
        data.extend(payload)
    doc['buffers'][0]['byteLength']=len(data)
    data.extend(bytes(-len(data)%4))
    header=json.dumps(doc,separators=(',',':')).encode('utf8')
    header+=b' '*(-len(header)%4)
    path.write_bytes(struct.pack('<4sIIII',b'glTF',2,28+len(header)+len(data),len(header),0x4e4f534a)+
                     header+struct.pack('<II',len(data),0x004e4942)+data)


def verify():
    fresh()
    path=HERE/'tank.glb'
    bpy.ops.import_scene.gltf(filepath=str(path))
    objects=sorted(bpy.context.scene.objects,key=lambda o:o.name)
    expected={'Tank':None,'Hull':'Tank','Tracks':'Tank','Turret':'Tank','Gun':'Turret','MachineGun':'Turret'}
    actual={o.name:(o.parent.name if o.parent else None) for o in objects}
    assert actual==expected,actual
    vertices=[]
    all_faces,material_ids=[],[]
    triangles=0
    bounds={}
    for o in objects:
        if o.type!='MESH': continue
        o.data.calc_loop_triangles()
        triangles+=len(o.data.loop_triangles)
        coords=[tuple(o.matrix_world@v.co) for v in o.data.vertices]
        base=len(vertices)
        vertices.extend(coords)
        all_faces.extend(tuple(base+i for i in p.vertices) for p in o.data.polygons)
        material_ids.extend(o.material_slots[p.material_index].material.name for p in o.data.polygons)
        bounds[o.name]=(np.min(coords,0),np.max(coords,0))
    minimum,maximum=np.min(vertices,0),np.max(vertices,0)
    dims=maximum-minimum
    tree=BVHTree.FromPolygons(vertices,all_faces)
    # Projected area uses first-hit surfaces, excluding holes and open ground.
    top=Counter()
    for x in np.arange(minimum[0]+.002,maximum[0],.005):
        for y in np.arange(minimum[1]+.002,maximum[1],.005):
            idx=tree.ray_cast((x,y,2.),(0,0,-1),3.)[2]
            if idx is not None: top[material_ids[idx]]+=1
    team=100*top['TeamColor']/sum(top.values())
    gltf,blob=read_glb(path)
    gltf_tris=sum(p['count']//3 for m in gltf['meshes'] for pr in m['primitives'] for p in [gltf['accessors'][pr['indices']]])
    mats=sorted(m.name for m in bpy.data.materials if m.users)
    pivot=bpy.data.objects['Turret'].matrix_world.translation
    pos=lambda v:'('+', '.join(f'{a:.4f}' for a in v)+')'
    print('FRESH GLB IMPORT',flush=True)
    print('Triangles:',triangles,'| glTF index triangles:',gltf_tris)
    print('World bounds (Blender axes):',pos(minimum),pos(maximum),'dimensions:',pos(dims))
    print('Objects and parents:',actual)
    print('Turret origin (Blender world):',pos(pivot))
    print('Materials:',mats)
    print('Overhead TeamColor coverage:',round(team,2),'%')
    images=[]
    for d in gltf['images']:
        b=gltf['bufferViews'][d['bufferView']]
        off=b.get('byteOffset',0)
        content=blob[off:off+b['byteLength']]
        if content[:2]==b'\xff\xd8':
            i=2
            while i<len(content) and content[i]==255:
                code=content[i+1]
                length=int.from_bytes(content[i+2:i+4],'big')
                if code in (192,193,194): break
                i+=2+length
            h,w=struct.unpack_from('>HH',content,i+5)
        else:
            w,h=struct.unpack_from('>II',content,16)
        images.append((d['name'],d['mimeType'],w,h))
    print('Packed atlas images:',images)
    print('GLB size:',path.stat().st_size)
    assert gltf_tris==triangles and 10000<=triangles<=20000
    assert abs(dims[1]-3)<.001 and abs(minimum[2])<.00001 and dims[2]<1.1
    assert abs((bounds['Hull'][1]-bounds['Hull'][0])[1]-2.3)<.01
    assert abs(dims[0]-1.15)<.03
    assert (pivot-Vector(PIVOT)).length<.00001
    assert (bpy.data.objects['Gun'].matrix_world.translation-Vector(TRUNNION)).length<.00001
    assert set(mats)==set(MATERIALS)
    for name in ('Tank','Turret','Gun'):
        node=next(n for n in gltf['nodes'] if n['name']==name)
        assert np.allclose(node.get('rotation',[0,0,0,1]),[0,0,0,1])
        assert np.allclose(node.get('scale',[1,1,1]),[1,1,1])
    assert len(gltf['textures'])==3
    factor=next(m for m in gltf['materials'] if m['name']=='TeamColor')['pbrMetallicRoughness']['baseColorFactor']
    assert np.allclose(factor,[linear(154)]*3+[1])
    assert all(im['mimeType']=='image/jpeg' for im in gltf['images'] if im['name']!='Stamped surface normals')
    assert 'cameras' not in gltf and 'animations' not in gltf
    assert all('TEXCOORD_0' in pr['attributes'] and 'TEXCOORD_1' not in pr['attributes']
               for m in gltf['meshes'] for pr in m['primitives'])
    assert len(images)==3 and sorted([(w,h) for name,m,w,h in images])==[(1024,1024),(1024,1024),(2048,2048)]
    assert path.stat().st_size<5_000_000
    assert 7.95<=team<=12.05,team
    mm=bpy.data.objects['MachineGun'].matrix_world.translation
    hlen=bounds['Hull'][1][1]-bounds['Hull'][0][1]
    gpos=lambda v:pos((v[0],v[2],-v[1]))
    notes=f"""# Desert main battle tank

Original fictional USA vehicle for a desert RTS. All dimensions are game tiles. The reference image informed the palette and lighting. Geometry, markings-free paint treatment, terrain and wear patterns were authored for this asset.

## Export measurements

Measured by importing the finished binary glTF into a fresh Blender {bpy.app.version_string} process.

| Property | Measured value |
| --- | --- |
| Triangles | {triangles:,} |
| GLB file size | {path.stat().st_size:,} bytes ({path.stat().st_size/1048576:.2f} MiB) |
| Overall length, gun forward | {dims[1]:.4f} |
| Hull length, including end flaps | {hlen:.4f} |
| Maximum width, including tow cable fittings | {dims[0]:.4f} |
| Width over skirts | 1.144 |
| Main turret roof at crown | 0.727 |
| Highest roof weapon detail | {bounds['MachineGun'][1][2]:.4f} |
| Height including antenna tips | {dims[2]:.4f} |
| Track contact height | {bounds['Tracks'][0][2]:.4f} |
| Blender world bounds, min / max | {pos(minimum)} / {pos(maximum)} |
| glTF world bounds, min / max | {pos((minimum[0],minimum[2],-maximum[1]))} / {pos((maximum[0],maximum[2],-minimum[1]))} |
| TeamColor overhead coverage | {team:.2f}% of the tank silhouette, sampled on a 0.005-tile grid |

## Rig

| Node | Parent | Contents |
| --- | --- | --- |
| Tank | Scene | Ground-centred root at (0, 0, 0) |
| Hull | Tank | Fixed armour, deck, powerpack grilles, lighting and cable |
| Tracks | Tank | Both track runs, seven road wheels per side, idlers and sprockets |
| Turret | Tank | Rotating armour, hatches, optics, launchers, bustle and antennae |
| Gun | Turret | Mantlet, barrel, jacket, muzzle and reference sensor |
| MachineGun | Turret | Roof pintle, receiver, barrel and ammunition box |

The turret pivot is {pos(pivot)} in Blender world coordinates and {gpos(pivot)} in glTF world coordinates. The trunnion is {pos(TRUNNION)} in Blender and {gpos(TRUNNION)} in glTF. The roof pintle is {pos(mm)} in Blender. The root, turret and gun have identity rotations and unit scales in the authored pose. The gun points along Blender −Y and glTF +Z.

## Surface set and preview

The six materials are Paint, Olive, Dark, Metal, Glass and TeamColor. Every mesh uses the same UV atlas. TeamColor exposes an sRGB #9A9A9A base-colour factor. Setting that factor to the faction colour preserves the baked wear in its texture. The bustle lids and segmented fender strips carry this material.

The script raster-bakes surface colour, edge chips, dust buildup, local ambient occlusion, stamped details and roughness in mesh space. It includes a tangent-space normal bake. The 1024² surface map stores roughness in green and metallic in blue. All three images are embedded.

| Embedded image | Encoding | Pixels |
| --- | --- | --- |
"""+''.join(f'| {n} | {mime.split("/")[1].upper()} | {w} × {h} |\n' for n,mime,w,h in images)+"""
The 50° orthographic preview uses the exported asset on a procedural sandy surface. Its sun, sky, ground, gravel and camera exist only in the render scene.

## Rebuild

Run from this folder with Blender 5.3.1.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_tank.py
```

The script writes the GLB and preview, then starts a fresh background Blender to verify the exported mesh and regenerate these notes. All requested asset components are included.
"""
    (HERE/'NOTES.md').write_text(notes)


def main():
    fresh()
    geometry()
    objects()
    with tempfile.TemporaryDirectory(prefix='.tank-bake-',dir=HERE) as temp:
        bake_atlas(Path(temp))
        bpy.ops.export_scene.gltf(filepath=str(HERE/'tank.glb'),export_format='GLB',export_yup=True,
                                  export_apply=True,export_image_format='JPEG',export_jpeg_quality=90,
                                  export_texcoords=True,export_normals=True,export_materials='EXPORT',
                                  export_animations=False,export_cameras=False,export_lights=False)
        finish_surface_set(HERE/'tank.glb',Path(temp)/'Stamped surface normals.png')
    # Render from the shipped geometry and compressed images.
    fresh()
    bpy.ops.import_scene.gltf(filepath=str(HERE/'tank.glb'))
    preview_scene(HERE/'preview.png')
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--check'],check=True)


if __name__=='__main__':
    if '--check' in sys.argv:
        verify()
    else:
        main()
