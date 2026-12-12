"""Build the 2041 command bunker. Run in stock Blender 5.3.1.

blender -b --factory-startup --python build_hq.py
blender -b --factory-startup --python build_hq.py -- --audit
"""
import bpy
import math
import os
import sys
import json
import random
import struct
import subprocess
from array import array
from pathlib import Path
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
R = random.Random(2041)
TAU = 2 * math.pi
NAMES = ['Concrete', 'Steel', 'Dark', 'Earth', 'Glass', 'TeamColor']
C, S, D, E, G, T = range(6)
PARENTS = dict(Building='SovietHQ', Door='Building', Fan='Building',
               Radar='Building', Scaffold='SovietHQ', Rubble='SovietHQ')
PIVOTS = dict(Building=(0,0,0), Door=(-1.398,-1.509,.09), Fan=(1.18,1.15,2.17),
              Radar=(-.87,.27,1.60), Scaffold=(0,0,0), Rubble=(0,0,0))
CAM_DIR = Vector((5.4,-8.0,0)).normalized()
CAM_DIR = Vector((CAM_DIR.x,CAM_DIR.y,math.tan(math.radians(50)))).normalized()


class Parts:
    """One exported mesh assembled from disconnected, hard-surface castings."""
    def __init__(self, thin_sides=6):
        self.thin_sides=thin_sides
        self.verts = []
        self.faces = []
        self.meta = []
        self.transform = Matrix.Identity(4)
        self.solids = []

    def piece(self, verts, faces, mat, tone=0, smooth=(), worn=()):
        start = len(self.verts)
        self.verts.extend(tuple(self.transform @ Vector(p)) for p in verts)
        tone += R.uniform(-.027,.027)
        self.solids.append((start,len(self.verts),len(self.faces),len(self.faces)+len(faces)))
        for i, f in enumerate(faces):
            self.faces.append(tuple(start + j for j in f))
            self.meta.append((mat, tone - (.073 if i in worn else 0), i in smooth))

    def to_object(self, name, mats):
        origin = Vector(PIVOTS[name])
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([Vector(p)-origin for p in self.verts], [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = origin
        for m in mats:
            mesh.materials.append(m)
        grade = mesh.attributes.new('patina', 'FLOAT', 'FACE')
        for p,(mat,tone,smooth) in zip(mesh.polygons,self.meta):
            p.material_index = mat
            grade.data[p.index].value = tone
            p.use_smooth = smooth
        return obj


def link_rings(b, rings, mat, tone=0, smooth=False, rim=False):
    n = len(rings[0])
    faces = [list(reversed(range(n)))]
    for j in range(len(rings)-1):
        for i in range(n):
            k = (i+1)%n
            faces.append([j*n+i,j*n+k,(j+1)*n+k,(j+1)*n+i])
    faces.append(list(range((len(rings)-1)*n,len(rings)*n)))
    b.piece([p for ring in rings for p in ring], faces, mat, tone,
            range(1,len(faces)-1) if smooth else (),
            range(1+(len(rings)-2)*n,len(faces)-1) if rim else ())


def contour(w,d,k):
    x,y = w/2,d/2
    k = min(k,x*.84,y*.84)
    if k <= 0:
        return [(-x,-y),(x,-y),(x,y),(-x,y)]
    return [(-x+k,-y),(x-k,-y),(x,-y+k),(x,y-k),
            (x-k,y),(-x+k,y),(-x,y-k),(-x,-y+k)]


def level(b,x,y,z0,z1,w,d,mat,cut=.02,top=None,shift=(0,0),lip=0,tone=0,angle=0):
    w1,d1 = top or (w,d)
    co,si = math.cos(angle),math.sin(angle)
    def ring(w,d,cut,z,ox,oy):
        return [(x+ox+a*co-c*si,y+oy+a*si+c*co,z) for a,c in contour(w,d,cut)]
    dx,dy = shift
    rings = [ring(w,d,cut,z0,0,0)]
    if lip:
        lip = min(lip,(z1-z0)*.4,min(w1,d1)*.15)
        rings.append(ring(w1,d1,cut,z1-lip,dx,dy))
    rings.append(ring(w1-2*lip,d1-2*lip,cut,z1,dx,dy))
    link_rings(b,rings,mat,tone,rim=bool(lip))


def box(b,x,y,z,w,d,h,mat,tone=0,angle=0):
    level(b,x,y,z-h/2,z+h/2,w,d,mat,0,tone=tone,angle=angle)


def axis(a,b):
    a,e = Vector(a),Vector(b)
    v = (e-a).normalized()
    u = Vector((1,0,0)) if abs(v.z)>.95 else Vector((0,0,1)).cross(v).normalized()
    u = (u - v*u.dot(v)).normalized()
    return a,e,u,v.cross(u)


def rod(b,a,end,r,mat,n=8,r2=None,tone=0,smooth=False):
    if r <= .019:
        n=min(n,b.thin_sides)
    a,e,u,v = axis(a,end)
    dirs = [u*math.cos(i*TAU/n)+v*math.sin(i*TAU/n) for i in range(n)]
    link_rings(b,[[a+s*r for s in dirs],[e+s*(r if r2 is None else r2) for s in dirs]],mat,tone,smooth)


def beam(b,a,end,w,h,mat,tone=0):
    a,e,u,v=axis(a,end)
    corners=[(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]
    link_rings(b,[[p+u*x+v*y for x,y in corners] for p in (a,e)],mat,tone)


def pipe(b,pts,r,mat,n=8,tone=0):
    # Bisected joints keep the exterior continuous through elbows.
    if r<=.014:
        n=min(n,b.thin_sides)
    points=[Vector(p) for p in pts]
    rings=[]
    prev=None
    for i,p in enumerate(points):
        v1=(p-points[i-1]).normalized() if i else (points[1]-p).normalized()
        v2=(points[i+1]-p).normalized() if i<len(points)-1 else v1
        t=(v1+v2).normalized()
        if prev is None:
            prev=t.cross(Vector((.16,.94,.31))).normalized()
        u=(prev-t*prev.dot(t)).normalized()
        v=t.cross(u)
        rings.append([p+r*(u*math.cos(k*TAU/n)+v*math.sin(k*TAU/n)) for k in range(n)])
        prev=u
    link_rings(b,rings,mat,tone,True)


def zcyl(b,x,y,z0,z1,r,mat,n=16,r2=None,tone=0):
    rod(b,(x,y,z0),(x,y,z1),r,mat,n,r2,tone)


def metal_ring(b,x,y,z0,z1,outer,inner,mat,n=24,tone=0):
    pts=[(math.cos(i*TAU/n),math.sin(i*TAU/n)) for i in range(n)]
    verts=[(x+a*r,y+c*r,z) for r,z in ((outer,z0),(outer,z1),(inner,z1),(inner,z0)) for a,c in pts]
    faces=[]
    for j in range(4):
        for i in range(n):
            k=(i+1)%n
            faces.append((j*n+i,j*n+k,((j+1)%4)*n+k,((j+1)%4)*n+i))
    b.piece(verts,faces,mat,tone)


def inst(b,pos,rot=(0,0,0)):
    b.transform=Matrix.Translation(Vector(pos)) @ Euler(rot).to_matrix().to_4x4()


def reset(b):
    b.transform=Matrix.Identity(4)


def fastener(b,pos,normal,r=.015,mat=D):
    a=Vector(pos)
    rod(b,a,a+Vector(normal)*(r*.50),r,mat,6,tone=.10)


def handle(b,x,y,z,length=.14,along_x=True):
    def point(u,h):
        return (x+u if along_x else x,y if along_x else y+u,z+h)
    pipe(b,[point(-length/2,0),point(-length/2,.016),point(-length/2+.012,.028),
            point(length/2-.012,.028),point(length/2,.016),point(length/2,0)],.008,D,6)


def hatch(b,x,y,z,w,d,mat=S):
    level(b,x,y,z,z+.027,w+.033,d+.033,D,.038)
    level(b,x,y,z+.025,z+.06,w,d,mat,.031,lip=.009,tone=.10)
    handle(b,x,y,z+.06,min(w*.4,.15))
    for xx in (-1,1):
        box(b,x+xx*w*.28,y+d*.49,z+.061,.065,.034,.018,D)


def rail(b,pts,z,height=.174):
    for x,y in pts:
        level(b,x,y,z,z+.014,.065,.064,S,.008)
        rod(b,(x,y,z+.014),(x,y,z+height),.014,S,8)
    for h in (height*.50,height):
        pipe(b,[(x,y,z+h) for x,y in pts],.010 if h<height else .014,S,8)


def lamp(b,x,y,z):
    # Recessed prismatic glass behind a pressed hood and a four-bar guard.
    box(b,x,y,z,.142,.045,.069,D)
    box(b,x,y-.028,z,.105,.025,.046,G,.38)
    for xx in (-.047,-.016,.016,.047):
        box(b,x+xx,y-.044,z,.006,.008,.050,S)
    box(b,x,y-.017,z+.043,.154,.092,.015,S)


def sandbag(b,x,y,z,w,d,h,ang=0):
    # Pillow-shaped sewn sacks, flattened at the base with puckered ends.
    co,si=math.cos(ang),math.sin(ang)
    rings=[]
    for f,ww,dd in [(0,.76,.70),(.39,1.02,1),(.77,.97,.94),(1,.65,.62)]:
        ring=[]
        for a,c in contour(w*ww,d*dd,min(w,d)*.23):
            a+=R.uniform(-.006,.006)
            c+=R.uniform(-.005,.005)
            ring.append((x+a*co-c*si,y+a*si+c*co,z+f*h+R.uniform(0,.004)))
        rings.append(ring)
    link_rings(b,rings,E,.028,smooth=True)


def bank(b,spine,width,height):
    rings=[]
    for i,(x,y) in enumerate(spine):
        tangent=Vector(spine[min(len(spine)-1,i+1)])-Vector(spine[max(0,i-1)])
        tangent.normalize()
        side=Vector((-tangent.y,tangent.x))
        taper=.19 if i in (0,len(spine)-1) else R.uniform(.78,1.0)
        row=[]
        for off,high in [(-1,0),(-.62,.48),(-.13,1),(.38,.72),(1,0)]:
            p=Vector((x,y))+side*width*off*taper
            row.append((p.x,p.y,.004+height*high*taper*R.uniform(.77,1.07)))
        rings.append(row)
    verts=[p for row in rings for p in row]
    faces=[]
    for j in range(len(rings)-1):
        for i in range(4):
            k=5*j+i
            faces.extend([(k,k+5,k+6),(k,k+6,k+1)])
    b.piece(verts,faces,E)


def top_grille(b,x,y,z,w,d,bars):
    level(b,x,y,z,z+.027,w,d,S,.022)
    box(b,x,y,z+.030,w-.042,d-.042,.012,D,-.20)
    for i in range(bars):
        xx=x-w*.44+(i+.5)*w*.88/bars
        beam(b,(xx,y-d*.44,z+.049),(xx,y+d*.44,z+.049),w*.48/bars,.025,S,-.04)
    for yy in (-1,1):
        box(b,x,y+yy*d*.33,z+.066,w*.93,.014,.014,D,.18)


def bunker(b,door,fan,radar):
    # Chamfered cast shell. The headwall ends behind a deep, open-front portal.
    # Preserve a vehicle-sized recess when the gate retracts into its floor pocket.
    rings=[]
    for z,w,d in [(.012,2.73,3.16),(.759,2.505,2.945)]:
        rim=[(-.59+i,.19+j,z) for i,j in contour(w,d,.23)]
        y=rim[0][1]
        rings.append(rim[:1]+[(-1.442,y,z),(-1.442,.32,z),(.235,.32,z),(.235,y,z)]+rim[1:])
    start=len(b.faces)
    link_rings(b,rings,C)
    for k in (2,3,4):
        _,v,sm=b.meta[start+k]
        b.meta[start+k]=(D,v-.23,sm)
    level(b,-.59,.19,.759,.91,2.505,2.945,C,.23,top=(2.46,2.90),lip=.025)
    level(b,-.602,-.549,.002,.085,1.703,1.753,D,.014,tone=-.06)
    level(b,-.60,.18,.86,1.035,2.62,3.02,C,.21,lip=.032)
    level(b,-.60,.19,1.028,1.057,2.46,2.86,S,.16,lip=.009,tone=.12)
    # Roof field is bare cast concrete within an olive perimeter flashing.
    level(b,-.60,.19,1.050,1.070,2.39,2.79,C,.15,lip=.007)
    # Finite-length casting joints on the roof; staggered bays.
    for yy in (-.79,.73):
        box(b,-.60,yy,1.0705,2.32,.009,.002,D,.42)
    for xx,yy,dd in [(-1.47,-.998,.39),(.36,-.03,1.49),(-1.23,1.12,.75)]:
        box(b,xx,yy,1.071,.008,dd,.002,D,.40)

    # Portal cheeks splay out at the base. Door and its fittings slide as one unit.
    for xx in (-1.565,.355):
        level(b,xx,-1.390,.02,.887,.439,.645,C,.066,top=(.261,.463),shift=(0,.018),lip=.022)
        level(b,xx,-1.651,.09,.72,.206,.083,S,.025,top=(.180,.079),lip=.012)
        for zz in (.17,.62):
            fastener(b,(xx,-1.695,zz),(0,-1,0),.023)
    level(b,-.605,-1.396,.756,.978,2.18,.616,C,.090,lip=.035)
    level(b,-.605,-1.422,.969,1.004,1.89,.375,T,.07,lip=.010)
    box(b,-.605,-1.688,.817,1.77,.054,.061,D)
    for x in (-1.44,.231):
        box(b,x,-1.352,.422,.095,.12,.694,D)
        box(b,x,-1.426,.428,.060,.052,.655,T)
    inst(door,(0,-.10,0))
    # Door skin, keyed vertical armour strips, and two inset pressed stiffeners per panel.
    for i in range(4):
        x=-1.2025+i*.399
        level(door,x,-1.409,.094,.740,.386,.096,S,.017,lip=.014,tone=.035*(i%2))
        for z in (.234,.543):
            box(door,x,-1.464,z,.336,.022,.224,D,.28)
            level(door,x,-1.478,z-.099,z+.099,.318,.026,S,.010,lip=.009,tone=.08)
        for z in (.117,.704):
            for dx in (-.145,.145):
                fastener(door,(x+dx,-1.460,z),(0,-1,0),.011)
    box(door,-.604,-1.476,.399,1.572,.062,.065,S,-.19)
    box(door,-.604,-1.459,.105,1.578,.049,.049,D)
    # External lock housings register the scale of the raised armour panels.
    for xx in (-1.204,-.006):
        box(door,xx,-1.495,.395,.157,.062,.109,S,-.08)
        box(door,xx,-1.533,.395,.091,.024,.056,D,.16)
    reset(door)
    for x in (-1.15,-.059):
        lamp(b,x,-1.704,.896)
    # A short graded apron, divided into precast strips.
    for i in range(3):
        x=-1.17+i*.565
        ring=contour(.558,.581,.036)
        link_rings(b,[[(x+a,-1.7095+c,.001) for a,c in ring],
                      [(x+a,-1.7095+c,.049+.110*(c+.2905)) for a,c in ring]],C,.035*i)
        for j in range(5):
            y=-1.943+j*.078
            box(b,x,y,.049+(y+2)*.110+.003,.453,.010,.005,D,.48)
    # Reinforced receiving pit, open to the carrier on the east side.
    level(b,1.355,-.29,.000,.104,1.29,1.77,C,.09,lip=.014)
    level(b,1.33,-.29,.102,.122,.987,1.485,D,.056,tone=-.24)
    for sy in (-1,1):
        y=-.29+sy*.826
        level(b,1.34,y,.092,.254,1.32,.148,C,.038,top=(1.29,.119),lip=.012)
        level(b,1.346,y,.251,.272,1.264,.099,S,.017,lip=.006)
        for x in (.84,1.15,1.48,1.82):
            fastener(b,(x,y,.272),(0,0,1),.013)
    # Funnel beneath the grate and four longitudinal I-beam bearing rails.
    for x in (.857,1.148,1.444,1.756):
        box(b,x,-.29,.146,.036,1.43,.057,S,-.12)
    for j in range(17):
        y=-.981+j*.0658
        box(b,1.309,y,.175,.939,.030,.050,S,.03*(j%4))
    box(b,1.309,-.448,.204,.019,1.110,.018,D,.25)
    for x in (.823,1.794):
        box(b,x,-.29,.201,.056,1.52,.043,D,.27)
    for y in (-1.036,.456):
        box(b,1.31,y,.201,1.025,.039,.041,S)
    # Open inspection pocket at the downstream end. Inclined liners lead into
    # a central throat with a few pieces of residual aggregate behind the grating.
    for sign in (-1,1):
        xx=1.309
        verts=[(xx+sign*.111,.105,.125),(xx+sign*.463,.105,.206),
               (xx+sign*.463,.438,.206),(xx+sign*.111,.438,.125)]
        b.piece(verts,[(0,1,2,3) if sign>0 else (3,2,1,0)],S,-.06)
    for j in range(18):
        x=R.uniform(1.118,1.451)
        y=R.uniform(.142,.399)
        r=R.uniform(.026,.072)
        broken_slab(b,(x,y,.124+abs(x-1.309)*.14),(0,0,R.random()*3),
                    [(r*R.uniform(.76,1.12),r*R.uniform(.61,.99)) for _ in range(5)],
                    r*.75,E if j%3 else G,tone=.10)
    # Steel entry sill and inset tread plates.
    for j in range(3):
        yy=-.80+j*.51
        level(b,1.892,yy,.101,.149,.199,.49,S,.019,top=(.188,.48),lip=.010)
        for k in range(4):
            box(b,1.89,yy-.148+k*.098,.151,.144,.014,.008,D,.19)
    for y in (-.862,.278):
        level(b,.771,y,.106,.398,.268,.286,C,.040,top=(.201,.254),lip=.02)
        box(b,.880,y,.316,.036,.205,.118,D,-.14)
    # Splayed bulkheads flank the tip floor and hold back the earth bank.
    for yy in (-1.067,.436):
        level(b,.725,yy,.052,.669,.375,.195,C,.037,top=(.166,.161),shift=(-.075,0),lip=.015)
    # Horizontal ventilation shutters on the receiving-room wall.
    box(b,.684,-.23,.578,.055,1.15,.318,D)
    for i in range(6):
        box(b,.725,-.23,.452+i*.050,.106,1.11,.025,S,.08)
    for y in (-.778,-.24,.316):
        box(b,.769,y,.581,.022,.022,.310,S)

    # Offset armoured observation cupola: chamfered, wraparound glazed slit.
    cx,cy=-.71,-.055
    level(b,cx,cy,1.068,1.164,1.72,1.04,C,.185,top=(1.65,.97),lip=.020)
    level(b,cx,cy,1.15,1.284,1.62,.948,S,.174,top=(1.53,.87),lip=.018)
    level(b,cx,cy,1.28,1.471,1.535,.881,D,.149)
    pts=contour(1.547,.893,.150)
    for i,p in enumerate(pts):
        a=Vector(p)
        end=Vector(pts[(i+1)%len(pts)])
        length=(end-a).length
        panes=max(1,round(length/.225))
        for j in range(panes):
            u=a.lerp(end,(j+.09)/panes)
            v=a.lerp(end,(j+.91)/panes)
            beam(b,(cx+u.x,cy+u.y,1.384),(cx+v.x,cy+v.y,1.384),.014,.102,G,.13)
        # Angled lip immediately below the armoured glass.
        beam(b,(cx+a.x,cy+a.y,1.297),(cx+end.x,cy+end.y,1.297),.043,.026,S)
    level(b,cx,cy,1.457,1.571,1.616,.943,T,.188,top=(1.54,.90),lip=.025)
    # Individual cap plates cover the roof with stepped, edge-worn joints.
    level(b,cx,cy,1.566,1.597,1.485,.846,T,.14,lip=.012,tone=.09)
    hatch(b,-.353,-.17,1.597,.39,.37)
    for x in (-1.277,-.136):
        for y in (-.281,.171):
            fastener(b,(x,y,1.597),(0,0,1),.016)
    # Recessed lifting eyes behind the roof flashing.
    for xx,yy in [(-1.691,-.962),(.364,-1.017),(-1.55,1.303),(.147,1.298)]:
        level(b,xx,yy,1.070,1.077,.139,.080,D,.020)
        pipe(b,[(xx-.043,yy,1.076),(xx-.043,yy,1.088),(xx-.029,yy,1.102),
                (xx+.029,yy,1.102),(xx+.043,yy,1.088),(xx+.043,yy,1.076)],.010,S,6)
    # Roof furniture grouped around clear service paths.
    hatch(b,-1.233,-.899,1.070,.542,.40)
    top_grille(b,-.477,-.944,1.070,.637,.328,13)
    # Twin intake cowls on a shared gasket, with transverse rain straps.
    level(b,-1.238,1.023,1.069,1.109,.649,.623,D,.053)
    for xx in (-1.387,-1.092):
        rod(b,(xx,.781,1.158),(xx,1.262,1.158),.130,S,14,tone=.05)
        for yy in (.829,1.18):
            rod(b,(xx,yy,1.158),(xx,yy+.033,1.158),.141,D,14,tone=.21)
        rod(b,(xx,.767,1.158),(xx,.787,1.158),.104,D,14,tone=-.18)
        for k in range(4):
            z=1.088+.042*k
            box(b,xx,.759,z,.131 if k in (0,3) else .193,.020,.014,S)
    level(b,-.302,1.094,1.065,1.249,.669,.529,S,.040,lip=.020)
    top_grille(b,-.302,1.095,1.248,.592,.455,13)
    for x in (-.184,.013):
        pipe(b,[(x,.941,1.080),(x,.635,1.080),(x+.030,.591,1.080),
                (x+.202,.591,1.080),(x+.236,.550,1.080),(x+.236,.317,1.080)],.014,D,8)
    for y in (.80,.685):
        box(b,-.079,y,1.095,.25,.025,.032,S)
    rail(b,[(-1.797,-.793),(-1.797,-.36),(-1.797,.09)],1.046)
    rail(b,[(-1.617,1.569),(-1.121,1.569),(-.645,1.569),(-.171,1.569)],1.051)
    rail(b,[(.587,-.94),(.587,-.563),(.587,-.187)],1.047)
    # Access ladder with extended, rolled-over grab irons on the east face.
    for yy in (.475,.684):
        pipe(b,[(.833,yy,.173),(.833,yy,1.159),(.819,yy,1.199),
                (.785,yy,1.219),(.755,yy,1.201),(.740,yy,1.153)],.013,S,8)
        for zz in (.29,.79):
            beam(b,(.640,yy,zz),(.837,yy,zz),.032,.022,D)
    for j in range(8):
        rod(b,(.834,.474,.237+j*.121),(.834,.687,.237+j*.121),.012,S,8)

    generator(b,fan)
    scanner(b,radar)
    bank(b,[(-1.68,-1.62),(-1.78,-1.26),(-1.81,-.91),(-1.84,-.51),
            (-1.84,-.14),(-1.84,.20),(-1.82,.64),(-1.80,1.08),(-1.67,1.59)],.153,.414)
    bank(b,[(-1.75,1.53),(-1.43,1.67),(-1.09,1.71),(-.72,1.70),
            (-.27,1.727),(.14,1.72),(.51,1.65),(.84,1.59)],.224,.401)
    bank(b,[(.26,-1.70),(.40,-1.60),(.55,-1.44),(.65,-1.28),(.75,-1.13)],.132,.218)
    for k in range(2):
        for i in range(3-k):
            sandbag(b,-1.77+i*.042+k*.025,-1.453+i*.213+k*.100,.009+k*.089,
                    .161,.276,.098,.09+R.uniform(-.075,.075))
    for k in range(3):
        for i in range(4-k):
            sandbag(b,.505+i*.236+k*.103,-1.461+i*.046,.012+k*.088,.297,.197,.111,.15)
    bank(b,[(.48,-1.485),(.636,-1.399),(.858,-1.312),(1.145,-1.216),(1.40,-1.152)],.130,.203)
    bank(b,[(1.725,.693),(1.727,.949),(1.743,1.217),(1.725,1.55),(1.656,1.778)],.158,.317)
    # Concrete tie-down pad fixes west extent at -2 and rear apron reaches +2.
    level(b,-1.844,.958,0,.073,.312,.668,C,.054,lip=.013)
    level(b,.894,1.804,0,.061,.855,.392,C,.063,lip=.012)


def generator(b,fan):
    x,y=1.18,1.15
    level(b,1.146,1.17,.010,.172,1.239,1.333,C,.116,lip=.026)
    level(b,1.143,1.17,.161,.825,1.178,1.207,S,.105,top=(1.090,1.143),lip=.029)
    level(b,1.143,1.17,.801,.913,1.166,1.22,C,.10,lip=.019)
    level(b,1.145,1.17,.909,.949,1.073,1.135,S,.089,lip=.012)
    # Bolt-on panels with hinges, dog latches and generator air intake.
    for yy in (.868,1.445):
        box(b,1.712,yy,.490,.040,.474,.502,D)
        level(b,1.743,yy,.254,.721,.054,.445,S,.013,lip=.011,tone=.11)
        for zz in (.324,.650):
            box(b,1.778,yy-.146,zz,.033,.077,.032,D)
            fastener(b,(1.774,yy+.171,zz),(1,0,0),.014)
        for j in range(5):
            box(b,1.774,yy,.415+j*.047,.030,.248,.017,S,-.15)
    box(b,1.221,.575,.520,.766,.052,.321,D)
    for j in range(6):
        box(b,1.221,.543,.389+j*.048,.708,.076,.026,S)
    for xx in (.88,1.22,1.56):
        box(b,xx,.501,.513,.025,.024,.305,S,-.14)
    level(b,x,y,.946,1.046,.754,.755,T,.116,lip=.017)
    zcyl(b,x,y,1.038,1.124,.345,D,32,r2=.319)
    zcyl(b,x,y,1.111,1.40,.301,S,32,r2=.245,tone=-.04)
    zcyl(b,x,y,1.389,1.958,.243,S,32,r2=.232,tone=.02)
    zcyl(b,x,y,1.952,2.091,.232,S,32,r2=.259,tone=-.13)
    for zz,rr,mm in [(1.116,.325,S),(1.385,.276,T),(1.453,.254,D),
                      (1.712,.254,T),(1.935,.244,S),(2.042,.264,D)]:
        metal_ring(b,x,y,zz,zz+.038,rr,rr-.026,mm,28)
    # Soot-blackened, hollow bell. Spin axis is shared by the visible impeller.
    metal_ring(b,x,y,2.076,2.243,.274,.232,D,32,-.12)
    metal_ring(b,x,y,2.214,2.252,.292,.228,S,36,-.26)
    metal_ring(b,x,y,2.224,2.262,.284,.234,D,36,.07)
    zcyl(b,x,y,2.089,2.100,.229,D,32,tone=-.46)
    for j in range(11):
        a=j*TAU/11
        points=[(.060,a,2.153),(.222,a+.22,2.153),(.218,a+.53,2.188),(.062,a+.47,2.185)]
        ring=[(x+r*math.cos(t),y+r*math.sin(t),z) for r,t,z in points]
        link_rings(fan,[[(u,v,z-.008) for u,v,z in ring],ring],S,.075)
    zcyl(fan,x,y,2.142,2.201,.074,D,20,r2=.066,tone=.11)
    zcyl(fan,x,y,2.200,2.215,.048,T,12,r2=.038)
    for j in range(12):
        a=j*TAU/12
        fastener(b,(x+.307*math.cos(a),y+.307*math.sin(a),1.154),(0,0,1),.014)
    # Sidecar exhaust risers with flange couplings, return into the main stack.
    for k in range(2):
        xx=.754+k*.145
        yy=1.018-k*.246
        pipe(b,[(xx-.106,yy,.965),(xx-.106,yy,1.188),
                (xx-.079,yy,1.235),(xx-.021,yy,1.26),
                (1.003,yy,1.26),(1.063,yy+.044,1.26),
                (1.09,yy+.094,1.26)],.050,S,12,-.08)
        zcyl(b,xx-.106,yy,1.075,1.103,.067,D,12)
    for yy in (1.36,1.494):
        pipe(b,[(.476,yy,1.092),(.585,yy,1.092),(.637,yy,1.053),
                (.67,yy,.997),(.82,yy,.997)],.026,S,8)


def scanner(b,radar):
    x,y=-.87,.27
    zcyl(b,x,y,1.593,1.642,.138,D,18,r2=.122)
    zcyl(b,x,y,1.641,1.661,.119,S,18)
    inst(radar,(x,y,1.66),(0,0,math.radians(11)))
    zcyl(radar,0,0,0,.178,.059,S,12,r2=.052)
    zcyl(radar,0,0,.033,.065,.081,D,14)
    for xx in (-.114,.114):
        beam(radar,(0,0,.095),(xx,.017,.244),.034,.038,S)
    rod(radar,(-.151,.017,.241),(.151,.017,.241),.034,D,12)
    # Shallow cylindrical reflector. Slats preserve its open silhouette at RTS scale.
    def panel(u,v,offset=0):
        return (u,-.022+.128*v-.074*(u/.332)**2+offset,.245+.239*v)
    for vv in (-.50,.50):
        pipe(radar,[panel(-.332+i*.083,vv) for i in range(9)],.012,S,8)
    for j in range(17):
        u=-.325+j*.040625
        beam(radar,panel(u,-.486),panel(u,.486),.019,.010,T,.04)
    pipe(radar,[panel(-.332+i*.083,0,.019) for i in range(9)],.011,D,8)
    for xx in (-.306,.306):
        beam(radar,panel(xx,-.43,.012),(0,.052,.238),.017,.021,S)
        rod(radar,panel(xx,0), (0,-.218,.332),.008,D,6)
    rod(radar,(0,-.204,.329),(0,-.244,.352),.024,S,10)
    reset(radar)


def construction(b):
    # Foundation strips, interrupted pours and portal before the slab is lifted.
    for x,y,w,d in [(-.60,.20,2.64,3.08),(1.354,-.29,1.29,1.76),(1.14,1.17,1.21,1.32)]:
        level(b,x,y,0,.083,w,d,C,.091,lip=.012,tone=-.03)
    for i in range(3):
        level(b,-1.17+i*.565,-1.711,.001,.054,.556,.578,C,.026,lip=.008)
    level(b,-1.723,.14,.081,.757,.370,2.81,C,.06,top=(.277,2.70),lip=.012)
    level(b,-.574,1.492,.081,.777,2.53,.384,C,.069,top=(2.39,.301),lip=.013)
    level(b,.517,.949,.081,.681,.322,.968,C,.042,top=(.244,.890))
    level(b,-1.559,-1.35,.047,.716,.387,.52,C,.05,top=(.317,.45))
    level(b,.351,-1.35,.049,.440,.387,.52,C,.05,top=(.34,.48))
    # Exposed reinforcement follows the top of each cast wall.
    for i in range(17):
        y=-1.08+i*.15
        rod(b,(-1.715,y,.736),(-1.717+R.uniform(-.011,.011),y,1.03+R.uniform(0,.06)),.008,D,6)
    for i in range(15):
        x=-1.69+i*.157
        rod(b,(x,1.484,.754),(x+.005,1.484,1.055+R.uniform(0,.06)),.008,D,6)
    for zz in (.874,.990):
        rod(b,(-1.714,-1.099,zz),(-1.714,1.46,zz),.008,D,6)
        rod(b,(-1.71,1.49,zz),(.55,1.49,zz),.008,D,6)
    # Gang forms: timber facing, folded edge channels, horizontal walers and ties.
    for i in range(6):
        xx=-1.486+i*.366
        level(b,xx,1.282,.117,.859,.356,.060,E,.007,tone=.095*(i%3))
        for dx in (-.151,.151):
            box(b,xx+dx,1.231,.489,.027,.045,.757,S,-.16)
        for j in range(2):
            fastener(b,(xx,1.175,.296+j*.352),(0,-1,0),.022,S)
    for zz in (.296,.648):
        box(b,-.571,1.198,zz,2.200,.052,.047,D,.23)
    for i in range(5):
        y=-.933+i*.472
        level(b,-1.531,y,.112,.829,.070,.456,E,.009,tone=.04+.09*(i%2))
        for yy in (y-.185,y+.185):
            box(b,-1.477,yy,.486,.042,.033,.747,S)
    for zz in (.295,.642):
        box(b,-1.463,.012,zz,.051,2.348,.048,D,.20)
    # Three scaffold frames and high-level plank catwalk along the future east wall.
    xs=(.427,.897)
    ys=(-1.163,-.477,.211,.897)
    for x in xs:
        for y in ys:
            level(b,x,y,.078,.104,.118,.118,S,.014)
            rod(b,(x,y,.099),(x,y,1.209),.017,S,8)
    for x in xs:
        for zz in (.228,.81,1.176):
            rod(b,(x,ys[0]-.041,zz),(x,ys[-1]+.041,zz),.014,S,8)
    for i,y in enumerate(ys):
        for z in (.261,.774):
            rod(b,(xs[0]-.042,y,z),(xs[1]+.042,y,z),.018,S,8)
        if i:
            for z0,z1 in ((.262,.764),(.764,.262)):
                rod(b,(.917,ys[i-1],z0),(.917,y,z1),.011,D,7)
    for j in range(4):
        box(b,.467+j*.129,-.125,.811,.121,2.165,.043,E,.14+j*.05)
    # Rebar starter cage at the location of the future generator flue.
    zcyl(b,1.18,1.15,.081,.328,.369,C,20,r2=.333)
    for j in range(12):
        a=j*TAU/12
        x,y=1.18+.281*math.cos(a),1.15+.281*math.sin(a)
        rod(b,(x,y,.309),(x,y,1.039+R.uniform(-.019,.040)),.011,D,6)
    for zz in (.440,.637,.837,.98):
        metal_ring(b,1.18,1.15,zz,zz+.013,.295,.281,D,15)
    # Two removable shutter panels on trestles in the open core.
    for j in range(4):
        level(b,-.596,-.336,.096+j*.064,.151+j*.064,.926,.473,E,.014,angle=.09*j,tone=.07*j)
    for yy in (-.467,-.213):
        box(b,-.596,yy,.355,.907,.038,.04,S,angle=.22)
    for i in range(7):
        yy=-.726+i*.085
        rod(b,(1.119,yy,.126),(1.795,yy,.126),.029,D,10,tone=.12)
    for xx in (1.254,1.668):
        box(b,xx,-.475,.102,.074,.687,.039,E)
    for y in (-1.10,-.775):
        rod(b,(-.211,y,.086),(.404,y,.831),.018,S,8)
    for j in range(8):
        t=(j+.5)/8
        x=-.211+.615*t
        z=.086+.745*t
        rod(b,(x,-1.104,z),(x,-.771,z),.012,S,8)


def broken_slab(b,location,rotation,radii,thick,mat=C,tone=0):
    inst(b,location,rotation)
    n=len(radii)
    points=[]
    for j,(rx,ry) in enumerate(radii):
        a=j*TAU/n+R.uniform(-.10,.10)
        points.append((rx*math.cos(a),ry*math.sin(a)))
    rings=[[(x*.95,y*.95,0) for x,y in points],
           [(x,y,thick*(.62+R.random()*.23)) for x,y in points],
           [(x*R.uniform(.81,.96),y*R.uniform(.81,.96),thick*(.91+R.random()*.09)) for x,y in points]]
    if thick < .12:
        # A broken chip has a faceted crown and an off-centre high point.
        lower=rings[0]
        shoulder=[(x,y,z*(.51+.32*((j*7)%9)/9)) for j,(x,y,z) in enumerate(rings[-1])]
        peak=(.17*max(x for x,y in points),-.13*max(y for x,y in points),thick)
        faces=[tuple(reversed(range(n)))]
        for i in range(n):
            k=(i+1)%n
            faces.extend([(i,k,n+k,n+i),(n+i,n+k,2*n)])
        b.piece(lower+shoulder+[peak],faces,mat,tone)
    else:
        link_rings(b,rings,mat,tone,rim=True)
    reset(b)


def destruction(b):
    # Charred foundation and flared heaps follow the different building masses.
    level(b,-.55,.117,0,.069,2.75,3.07,D,.23,lip=.017,tone=-.28)
    level(b,1.245,-.225,0,.061,1.37,1.69,C,.129,lip=.01,tone=-.32)
    level(b,1.12,1.16,0,.068,1.22,1.28,D,.119,tone=.20)
    # Fire-blackened soil around the broken foundation and stack base.
    outline=[(-1.96,.90),(-1.92,.15),(-1.946,-.36),(-1.88,-.97),(-1.74,-1.29),
             (-1.39,-1.50),(-.72,-1.54),(-.31,-1.48),(.18,-1.53),(.60,-1.31),
             (.92,-1.02),(1.52,-.84),(1.74,-.38),(1.82,.14),(1.73,.64),
             (1.81,1.12),(1.66,1.61),(1.37,1.82),(.91,1.86),(.36,1.74),
             (-.21,1.77),(-.83,1.72),(-1.42,1.66),(-1.84,1.47)]
    b.piece([(x,y,.003) for x,y in outline],[tuple(range(len(outline)))],D,-.34)
    for i in range(3):
        level(b,-1.17+i*.558,-1.708,.002,.038+.008*(i%2),.548,.542,C,.047,tone=-.15)
    for y in (-.89,-.55,-.20,.18):
        box(b,1.33,y,.082,.986,.055,.060,S,-.28,angle=R.uniform(-.08,.08))
    # Jagged standing wall remnants, profiles individually fractured.
    def remnant(x,y,L,angle,heights):
        inst(b,(x,y,.058),(0,0,angle))
        verts=[]
        for j,h in enumerate(heights):
            u=L*(j/(len(heights)-1)-.5)
            verts.extend([(u,-.154,0),(u,.154,0),(u,.119,h*.91),(u,-.100,h)])
        faces=[(3,2,1,0)]
        for j in range(len(heights)-1):
            for k in range(4):
                i=4*j
                faces.append((i+k,i+4+k,i+4+(k+1)%4,i+(k+1)%4))
        last=len(verts)-4
        faces.append(tuple(last+i for i in range(4)))
        # Ring cross section is oriented along +X.
        b.piece(verts,[faces[0]]+[tuple(reversed(f)) for f in faces[1:-1]]+[faces[-1]],C,-.155)
        reset(b)
    remnant(-1.69,.096,2.55,math.pi/2,[.24,.33,.29,.54,.602,.821,.79,.535,.49,.625,.59])
    remnant(-.590,1.434,2.17,.008,[.63,.57,.71,.632,.415,.451,.29,.31,.15])
    remnant(-1.522,-1.370,.435,.05,[.47,.61,.43,.53])
    remnant(.348,-1.334,.344,-.09,[.27,.22,.40,.34])
    # Largest slabs and collapsed armour, set into a core of coarse concrete.
    for i in range(21):
        x=R.uniform(-1.44,.474)
        y=R.uniform(-1.025,1.175)
        r=R.uniform(.147,.342)
        broken_slab(b,(x,y,.091+R.uniform(.020,.089)),
                    (R.uniform(-.22,.22),R.uniform(-.25,.25),R.random()*3),
                    [(r*R.uniform(.72,1.25),r*R.uniform(.71,1.28)) for _ in range(7)],
                    R.uniform(.118,.251),C,R.uniform(-.42,-.11))
    for x,y,z,rx,ry,a,tilt in [(-.93,.67,.35,.715,.451,-.34,.29),(-.46,-.201,.30,.74,.39,.39,-.19),
                                 (.132,.57,.28,.468,.55,-.33,-.27),(-1.02,-.698,.27,.499,.413,.55,-.22)]:
        # Straight cast edges meet a stepped diagonal fracture. Rebar emerges
        # from the exposed aggregate in the fracture plane of the roof panel.
        inst(b,(x,y,z),(.11,tilt,a))
        loop=[(-.98,-.89),(-.49,-.91),(-.43,-.75),(-.12,-.82),(.17,-.54),
              (.17,-.38),(.52,-.29),(.68,-.05),(.91,.12),(.86,.20),
              (.99,.37),(.99,.95),(-.92,.95),(-.99,.86)]
        rings=[]
        for h,scale in [(0,.98),(.137,1),(.168,.974)]:
            rings.append([(u*rx*scale,v*ry*scale,h+R.uniform(0,.012)) for u,v in loop])
        link_rings(b,rings,C,-.135,rim=True)
        for u,v in [(-.29,-.77),(.37,-.32),(.78,.05)]:
            pipe(b,[(u*rx,v*ry,.081),(u*rx+.019,v*ry-.084,.072),
                    (u*rx+.042,v*ry-.145,.040)],.009,D,5)
        reset(b)
    # A dislodged cupola slab with its glass ribbon crushed below it.
    inst(b,(-.93,.531,.598),(-.114,.127,-.27))
    level(b,0,0,.00,.075,1.03,.69,D,.104)
    level(b,0,0,.067,.150,1.145,.793,T,.143,top=(1.09,.73),lip=.019,tone=-.22)
    hatch(b,.172,.044,.15,.344,.271)
    reset(b)
    # Stack sleeve torn off its footing, landing across the generator and tip pit.
    level(b,1.092,1.141,.067,.137,.547,.446,C,.086,tone=-.30)
    inst(b,(1.056,.994,.347),(math.radians(92.1),math.radians(-5),math.radians(12)))
    metal_ring(b,0,0,0,1.220,.233,.194,S,28,-.27)
    for zz in (.094,.61,1.169):
        metal_ring(b,0,0,zz,zz+.052,.259,.196,D,26,.07)
    metal_ring(b,0,0,1.213,1.265,.251,.187,D,28,-.24)
    reset(b)
    # Blast door sections and folded reinforcement amongst the demolition debris.
    for i in range(2):
        inst(b,(-.86+i*.48,-1.009+i*.19,.203),(.48-i*.77,.14,.16-i*.45))
        level(b,0,0,0,.045,.429,.645,S,.027,tone=-.20)
        for yy in (-.223,.195):
            box(b,0,yy,.057,.379,.044,.031,D)
        reset(b)
    for i in range(15):
        x=-1.63+i*.139
        y=1.429+R.uniform(-.055,.055)
        z=.61-.39*i/15
        pipe(b,[(x,y,z),(x+.029,y,z+.169),(x+.074,y-.029,z+.217),
                (x+.150,y-.115-R.random()*.09,z+.207)],.010,D,6)
    for i in range(8):
        y=-.75+i*.171
        z=.34+.23*i/8
        pipe(b,[(-1.66,y,z),(-1.635,y,z+.19),(-1.594,y+.038,z+.24),
                (-1.522,y+.059,z+.25)],.010,D,6)
    support=[f for f,meta in zip(b.faces,b.meta)
             if meta[0]!=D or max(b.verts[k][2] for k in f)<.18]
    rubble_surface=BVHTree.FromPolygons(b.verts,support)
    for j in range(38):
        x=R.uniform(-1.79,1.796)
        y=R.uniform(-1.663,1.684)
        r=R.uniform(.039,.137)
        hit,_,_,_=rubble_surface.ray_cast((x,y,1.50),(0,0,-1))
        z=max(0,hit.z-.009) if hit is not None else .002
        broken_slab(b,(x,y,z),
                    (0,0,R.random()*TAU),
                    [(r*R.uniform(.65,1.2),r*R.uniform(.60,1.16)) for _ in range(R.randrange(5,8))],
                    r*R.uniform(.35,.86),C if j%6 else E,R.uniform(-.43,.03))


def trim_buried(parts):
    """Drop a face only when a single adjoining casting encloses its whole polygon.

    The intersection of a solid's inward half-spaces is conservative for bent
    pipes and other concave pieces. Keep coplanar faces with matching normals.
    """
    pts=[Vector(p) for p in parts.verts]
    records=[]
    normals=[]
    for f in parts.faces:
        normal=Vector((0,0,0))
        for j,i in enumerate(f):
            normal+=pts[i].cross(pts[f[(j+1)%len(f)]])
        normals.append(normal.normalized())
    for lo,hi,fa,fb in parts.solids:
        vs=pts[lo:hi]
        low=Vector([min(p[i] for p in vs) for i in range(3)])
        high=Vector([max(p[i] for p in vs) for i in range(3)])
        planes={}
        for j in range(fa,fb):
            n=normals[j]
            if n.length_squared<.5:
                continue
            offset=n.dot(pts[parts.faces[j][0]])
            planes[tuple(round(k,5) for k in (*n,offset))]=(n,offset)
        records.append((low,high,list(planes.values()),fa,fb))
    visible=[True]*len(parts.faces)
    eps=.000012
    for i,(a,b,planes,fa,fb) in enumerate(records):
        candidates=[(c,d,ps) for k,(c,d,ps,_,_) in enumerate(records)
                    if k!=i and len(ps)>=4 and all(b[t]>=c[t]-eps and a[t]<=d[t]+eps for t in range(3))]
        for j in range(fa,fb):
            vs=[pts[k] for k in parts.faces[j]]
            for lo,hi,ps in candidates:
                if any(not all(lo[t]-eps<=v[t]<=hi[t]+eps for t in range(3)) for v in vs):
                    continue
                if all(max(n.dot(p) for p in vs)<=h+eps and
                       not (n.dot(normals[j])>.995 and abs(n.dot(vs[0])-h)<eps) for n,h in ps):
                    visible[j]=False
                    break
    parts.faces=[f for f,v in zip(parts.faces,visible) if v]
    parts.meta=[m for m,v in zip(parts.meta,visible) if v]


def lin(c):
    c=c/255
    return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4


def rgb(hexcode):
    s=hexcode.lstrip('#')
    return tuple(lin(int(s[i:i+2],16)) for i in (0,2,4))+(1.0,)


class Graph:
    """Small helpers for building the material used as the emission bake source."""
    def __init__(self,m):
        self.tree=m.node_tree
        self.nodes=self.tree.nodes
        self.nodes.clear()

    def node(self,name):
        return self.nodes.new(name)

    def put(self,slot,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,slot)
        else:
            slot.default_value=value

    def math(self,op,a,b=0):
        n=self.node('ShaderNodeMath')
        n.operation=op
        self.put(n.inputs[0],a)
        self.put(n.inputs[1],b)
        return n.outputs[0]

    def noise(self,vec,scale,detail=3,rough=.57):
        n=self.node('ShaderNodeTexNoise')
        self.put(n.inputs['Vector'],vec)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Fac']

    def stretch(self,vec,scale):
        n=self.node('ShaderNodeVectorMath')
        n.operation='MULTIPLY'
        self.put(n.inputs[0],vec)
        self.put(n.inputs[1],scale)
        return n.outputs['Vector']

    def ramp(self,fac,stops):
        n=self.node('ShaderNodeValToRGB')
        self.put(n.inputs[0],fac)
        r=n.color_ramp
        r.elements.remove(r.elements[1])
        for i,(p,col) in enumerate(stops):
            e=r.elements[0] if i==0 else r.elements.new(p)
            e.position=p
            e.color=rgb(col) if isinstance(col,str) else (col,col,col,1)
        return n.outputs[0]

    def mix(self,fac,c1,c2,op='MIX'):
        n=self.node('ShaderNodeMixRGB')
        n.blend_type=op
        self.put(n.inputs[0],fac)
        self.put(n.inputs[1],c1)
        self.put(n.inputs[2],c2)
        return n.outputs[0]

    def sep(self,vec,axis):
        n=self.node('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0],vec)
        return n.outputs[axis]

    def cracks(self,vec,scale,noise):
        v=self.node('ShaderNodeTexVoronoi')
        v.feature='DISTANCE_TO_EDGE'
        v.inputs['Scale'].default_value=scale
        self.put(v.inputs['Vector'],vec)
        thin=self.ramp(v.outputs['Distance'],[(0,.86),(.006,.62),(.016,0)])
        return self.math('MULTIPLY',thin,self.ramp(noise,[(.46,0),(.55,.36),(.65,.82)]))


PALETTES=[
    ('57564e','827f72','a59d8a','b9ae96'),
    ('353a30','494e3b','5b6049','75765c'),
    ('262521','393932','4a4a3f','625d4c'),
    ('71614b','988466','b09c79','c1a989'),
    ('243236','374f51','536868','667775'),
    ('51534f','666861','84867f','999a90')
]


def seam_damage(q,pos):
    # Surveyed in the roof casting's coordinate system. The two branching
    # hairline fractures are made part of the atlas, without decal geometry.
    paths=[
        [(.566,-.933),(.491,-.909),(.451,-.851),(.377,-.832),(.351,-.771),(.295,-.756)],
        [(.452,-.851),(.426,-.902),(.396,-.912)],
        [(-1.627,.486),(-1.521,.452),(-1.486,.397),(-1.395,.381),(-1.347,.326)],
        [(-1.486,.397),(-1.475,.347),(-1.431,.312)]]
    nearest=None
    for path in paths:
        for a,b in zip(path,path[1:]):
            start=Vector((*a,1.070))
            delta=Vector((*b,1.07))-start
            local=q.node('ShaderNodeVectorMath')
            local.operation='SUBTRACT'
            q.put(local.inputs[0],pos)
            q.put(local.inputs[1],start)
            dot=q.node('ShaderNodeVectorMath')
            dot.operation='DOT_PRODUCT'
            q.put(dot.inputs[0],local.outputs[0])
            q.put(dot.inputs[1],delta/delta.length_squared)
            t=q.math('MINIMUM',1,q.math('MAXIMUM',0,dot.outputs['Value']))
            scale=q.node('ShaderNodeVectorMath')
            scale.operation='SCALE'
            q.put(scale.inputs[0],delta)
            q.put(scale.inputs['Scale'],t)
            dist=q.node('ShaderNodeVectorMath')
            dist.operation='DISTANCE'
            q.put(dist.inputs[0],local.outputs[0])
            q.put(dist.inputs[1],scale.outputs[0])
            nearest=dist.outputs['Value'] if nearest is None else q.math('MINIMUM',nearest,dist.outputs['Value'])
    return q.ramp(nearest,[(0,.91),(.0038,.74),(.007,0)])


def bake_material(index):
    m=bpy.data.materials.new(NAMES[index])
    m.use_nodes=True
    q=Graph(m)
    geom=q.node('ShaderNodeNewGeometry')
    pos=geom.outputs['Position']
    nrm=geom.outputs['Normal']
    z=q.sep(pos,'Z')
    up=q.math('MAXIMUM',q.sep(nrm,'Z'),0)
    vert=q.math('SUBTRACT',1,up)
    pat=q.node('ShaderNodeAttribute')
    pat.attribute_name='patina'
    coarse=q.noise(pos,3.8,4)
    mid=q.noise(pos,19,3)
    fine=q.noise(pos,145,2)
    combined=q.math('ADD',q.math('MULTIPLY',coarse,.51),q.math('MULTIPLY',mid,.32))
    combined=q.math('ADD',combined,q.math('MULTIPLY',fine,.17))
    combined=q.math('ADD',combined,pat.outputs['Fac'])
    base=q.ramp(combined,list(zip([.16,.40,.61,.84],PALETTES[index])))
    # Raised castings have darker bevel tags. Broken oxidation and dirt stay subdued.
    grain=q.ramp(fine,[(.23,.50),(.62,.98),(.86,1.)])
    base=q.mix(.24,base,grain,'MULTIPLY')
    if index==C:
        pores=q.ramp(fine,[(.22,.76),(.36,.29),(.43,0)])
        base=q.mix(pores,base,rgb('5e5b50'))
        # Board joints fade in/out around casting blemishes. Inter-board wood grain
        # only marks near-vertical concrete surfaces, not the equipment or roof.
        warp=q.math('MULTIPLY',q.noise(pos,10,2),.052)
        course=q.math('FRACT',q.math('ADD',q.math('MULTIPLY',z,9.70),warp))
        joint=q.ramp(course,[(0,.69),(.025,.48),(.061,0),(.97,0),(1,.57)])
        base=q.mix(q.math('MULTIPLY',joint,vert),base,rgb('514f45'))
        grain=q.noise(q.stretch(pos,(2,2,97)),2.1,3)
        form=q.ramp(grain,[(.22,.40),(.45,.06),(.67,0)])
        base=q.mix(q.math('MULTIPLY',vert,form),base,rgb('656355'))
        base=q.mix(q.cracks(pos,3.1,coarse),base,rgb('4a4942'))
        base=q.mix(seam_damage(q,pos),base,rgb('4b4940'))
        # Runoff channels of different widths, strongest on sheltered wall faces.
        streak=q.noise(q.stretch(pos,(18,18,1.45)),2,4)
        mask=q.ramp(streak,[(.38,0),(.53,.03),(.62,.45),(.73,.81)])
        base=q.mix(q.math('MULTIPLY',mask,vert),base,rgb('484940'))
    if index in (S,T,D):
        streak=q.noise(q.stretch(pos,(23,23,1.8)),1.55,3)
        rust=q.ramp(streak,[(.48,0),(.60,.035),(.68,.36),(.78,.72)])
        base=q.mix(q.math('MULTIPLY',rust,q.math('ADD',.28,vert)),base,rgb('664d38'))
        topdust=q.math('MULTIPLY',up,q.ramp(coarse,[(.33,0),(.67,.15),(.82,.24)]))
        base=q.mix(topdust,base,rgb('ad9e7d' if index!=T else 'a1a095'))
    if index!=G:
        near_ground=q.ramp(z,[(0,.45),(.086,.31),(.23,0)])
        base=q.mix(q.math('MULTIPLY',near_ground,mid),base,rgb('a38d69'))
    # Bake short-range contact occlusion into the colour to retain recess depth in-game.
    ao=q.node('ShaderNodeAmbientOcclusion')
    ao.samples=8
    ao.inputs['Distance'].default_value=.116
    base=q.mix(.36,base,ao.outputs['Color'],'MULTIPLY')
    emission=q.node('ShaderNodeEmission')
    q.put(emission.inputs[0],base)
    out=q.node('ShaderNodeOutputMaterial')
    q.put(out.inputs['Surface'],emission.outputs[0])
    return m


def select(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]


def unwrap(obj,region):
    select([obj])
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name='Atlas')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(62),island_margin=.0014,
                             area_weight=0.18,correct_aspect=True,scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv=obj.data.uv_layers.active
    x,y,w,h=region
    for l in uv.uv:
        u,v=l.vector
        l.vector=(x+w*u,y+h*v)


def bake(scene,objs,mats):
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=2
    image=bpy.data.images.new('Headquarters | surfaces',2048,2048,alpha=False)
    image.generated_color=(.28,.26,.22,1)
    for m in mats:
        node=m.node_tree.nodes.new('ShaderNodeTexImage')
        node.image=image
        m.node_tree.nodes.active=node
    scene.render.bake.margin=3
    scene.render.bake.margin_type='EXTEND'
    scene.render.bake.use_clear=False
    # Separate states during the bake to prevent occlusion from their replacements.
    groups=[['Building','Door','Fan','Radar'],['Scaffold'],['Rubble']]
    for names in groups:
        for name,obj in objs.items():
            obj.hide_render=name not in names
        select([objs[n] for n in names])
        bpy.ops.object.bake(type='EMIT',use_clear=False,margin=3)
    for o in objs.values():
        o.hide_render=False
    image.file_format='JPEG'
    scene.render.image_settings.quality=85
    image.pack()
    return image


def finish_materials(mats,atlas):
    for i,m in enumerate(mats):
        q=Graph(m)
        n=q.node('ShaderNodeBsdfPrincipled')
        n.inputs['Roughness'].default_value=(.88,.82,.87,.91,.53,.81)[i]
        n.inputs['Metallic'].default_value=(0,.24,.26,0,.13,.22)[i]
        if atlas:
            pic=q.node('ShaderNodeTexImage')
            pic.image=atlas
            q.put(n.inputs['Base Color'],pic.outputs['Color'])
        else:
            n.inputs['Base Color'].default_value=rgb(PALETTES[i][2])
        out=q.node('ShaderNodeOutputMaterial')
        q.put(out.inputs['Surface'],n.outputs['BSDF'])
        m.diffuse_color=rgb(PALETTES[i][2])
        m.use_backface_culling=True


def preview_ground():
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.004))
    ground=bpy.context.object
    ground.name='Desert | photography only'
    m=bpy.data.materials.new('Desert | photography only')
    m.use_nodes=True
    q=Graph(m)
    pos=q.node('ShaderNodeNewGeometry').outputs['Position']
    coarse=q.noise(pos,1.08,5)
    fine=q.noise(pos,109,2)
    mid=q.noise(pos,12,3)
    blend=q.mix(.28,coarse,mid)
    color=q.ramp(blend,[(.17,'8b775d'),(.40,'a38e70'),(.59,'b4a081'),(.81,'c5b295')])
    color=q.mix(.16,color,q.ramp(fine,[(.18,.39),(.77,1)]),'MULTIPLY')
    crack=q.cracks(pos,2.5,coarse)
    color=q.mix(q.math('MULTIPLY',crack,.46),color,rgb('796c58'))
    bs=q.node('ShaderNodeBsdfPrincipled')
    q.put(bs.inputs['Base Color'],color)
    bs.inputs['Roughness'].default_value=.94
    bump=q.node('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.24
    bump.inputs['Distance'].default_value=.0055
    q.put(bump.inputs['Height'],q.math('SUBTRACT',fine,crack))
    q.put(bs.inputs['Normal'],bump.outputs[0])
    out=q.node('ShaderNodeOutputMaterial')
    q.put(out.inputs['Surface'],bs.outputs[0])
    ground.data.materials.append(m)

    # Fine loose gravel and isolated dry grass give the photographic ground scale.
    # All staging is created after export and is shared by the three photographs.
    scatter=Parts()
    for i in range(146):
        x,y=R.uniform(-3.65,3.65),R.uniform(-3.65,3.65)
        if max(abs(x),abs(y))<2.06:
            continue
        r=R.uniform(.007,.032)
        broken_slab(scatter,(x,y,-.004),(0,0,R.random()*TAU),
                    [(r*R.uniform(.8,1.19),r*R.uniform(.64,1.03)) for j in range(5)],
                    r*R.uniform(.36,.68),0)
    straw=bpy.data.materials.new('Dry stems | photography only')
    straw.diffuse_color=rgb('8c784e')
    straw.use_nodes=True
    straw.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=rgb('82724f')
    straw.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.92
    for x,y in [(-2.48,-1.12),(2.33,.69),(-1.77,2.16),(.668,-2.77),(2.34,-2.15)]:
        for j in range(15):
            a=R.random()*TAU
            radius=R.uniform(.010,.064)
            height=R.uniform(.034,.110)
            dx,dy=math.cos(a),math.sin(a)
            bx,by=x+dx*radius*.25,y+dy*radius*.25
            w=R.uniform(.002,.005)
            pts=[(bx-dy*w,by+dx*w,-.003),(bx+dy*w,by-dx*w,-.003),
                 (bx+radius*dx*.4+dy*w*.5,by+radius*dy*.4-dx*w*.5,height*.62),
                 (bx+radius*dx*.4-dy*w*.5,by+radius*dy*.4+dx*w*.5,height*.62),
                 (bx+radius*dx,by+radius*dy,height)]
            scatter.piece(pts,[(0,1,2,3),(3,2,4)],1)
    mesh=bpy.data.meshes.new('Desert scatter')
    mesh.from_pydata(scatter.verts,[],scatter.faces)
    mesh.materials.append(m)
    mesh.materials.append(straw)
    for face,meta in zip(mesh.polygons,scatter.meta):
        face.material_index=meta[0]
    scenery=bpy.data.objects.new('Gravel and dry grass | photography only',mesh)
    bpy.context.collection.objects.link(scenery)


def photograph(scene,objs):
    preview_ground()
    target=Vector((0,-.035,.672))
    bpy.ops.object.camera_add(location=target+CAM_DIR*11)
    cam=bpy.context.object
    cam.rotation_euler=(-CAM_DIR).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO'
    cam.data.ortho_scale=5.88
    scene.camera=cam
    bpy.ops.object.light_add(type='SUN')
    sun=bpy.context.object
    sun.rotation_euler=Vector((.38,.50,-.91)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.05
    sun.data.angle=math.radians(3.0)
    sun.data.color=(1.0,.933,.825)
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.66,.746,.90,1)
    bg.inputs[1].default_value=.41
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.render.resolution_x=1280
    scene.render.resolution_y=1140
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.film_transparent=False
    scene.render.filter_size=1.1
    scene.cycles.samples=24
    scene.cycles.use_denoising=True
    for names,file in [(('Building','Door','Fan','Radar'),'preview.png'),
                       (('Scaffold',),'preview_scaffold.png'),(('Rubble',),'preview_rubble.png')]:
        for name,o in objs.items():
            o.hide_render=name not in names
        scene.render.filepath=str(HERE/file)
        bpy.ops.render.render(write_still=True)
        print('Rendered',file,flush=True)


def bounds(objects):
    points=[o.matrix_world@v.co for o in objects if o.type=='MESH' for v in o.data.vertices]
    return tuple(tuple(round(fn(p[k] for p in points),6) for k in range(3)) for fn in (min,max))


def team_share(objs):
    points,faces,materials=[],[],[]
    for o in objs:
        start=len(points)
        points.extend(o.matrix_world@v.co for v in o.data.vertices)
        for p in o.data.polygons:
            faces.append(tuple(start+k for k in p.vertices))
            materials.append(o.material_slots[p.material_index].material.name)
    tree=BVHTree.FromPolygons(points,faces)
    hit=team=0
    samples=320
    for j in range(samples):
        for i in range(samples):
            origin=(-2+(i+.5)*4/samples,-2+(j+.5)*4/samples,3)
            _,_,idx,_=tree.ray_cast(origin,(0,0,-1))
            if idx is not None:
                hit+=1
                team+=materials[idx]=='TeamColor'
    return 100*team/hit


def audit():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=HERE/'hq.glb'
    raw=path.read_bytes()
    doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
    bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=True)
    objs={o.name:o for o in bpy.context.scene.objects}
    assert set(objs)==set(PARENTS)|{'SovietHQ'}
    assert objs['SovietHQ'].type=='EMPTY' and objs['SovietHQ'].parent is None
    assert objs['SovietHQ'].matrix_world.translation.length<1e-5
    tri={}
    used={}
    for name,parent in PARENTS.items():
        o=objs[name]
        assert o.parent.name==parent
        assert (o.matrix_world.translation-Vector(PIVOTS[name])).length<1e-5
        o.data.calc_loop_triangles()
        tri[name]=len(o.data.loop_triangles)
        used[name]=sorted(set(o.material_slots[p.material_index].material.name for p in o.data.polygons))
    states=[objs[n] for n in ('Building','Door','Fan','Radar')]
    all_box=bounds(objs.values())
    complete_box=bounds(states)
    total=sum(tri.values())
    size=path.stat().st_size
    mats=sorted(m['name'] for m in doc['materials'])
    assert mats==sorted(NAMES)
    assert 12000<=total<=20000,tri
    assert size<4000000,size
    for b in [all_box,complete_box]:
        assert all(abs(v-e)<.00002 for v,e in zip(b[0],(-2,-2,0))),b
        assert abs(b[1][0]-2)<.00002 and abs(b[1][1]-2)<.00002 and 1.5<=b[1][2]<=2.5,b
    assert all(abs(a-c)<.00002 for ra,rc in zip(all_box,complete_box) for a,c in zip(ra,rc))
    for name in ('Rubble','Scaffold'):
        bb=bounds([objs[name]])
        assert all(bb[0][k]>=all_box[0][k]-.00002 and bb[1][k]<=all_box[1][k]+.00002 for k in range(3))
    assert 'animations' not in doc and 'cameras' not in doc
    assert all(not n.get('extensions',{}).get('KHR_lights_punctual') for n in doc['nodes'])
    ims=doc.get('images',[])
    if ims:
        assert len(ims)==1 and ims[0]['mimeType']=='image/jpeg' and 'bufferView' in ims[0]
        assert {(t['source'],t.get('sampler')) for t in doc['textures']}=={(0,0)}
        assert all('baseColorTexture' in m['pbrMetallicRoughness'] for m in doc['materials'])
        assert any(tuple(im.size)==(2048,2048) for im in bpy.data.images)
        assert all(len(objs[n].data.uv_layers)==1 for n in PARENTS)
    share=team_share(states)
    assert 10<=share<=15,share
    texturing=('One embedded 2048 × 2048 JPEG base-colour atlas, exported at quality 85. '
               'Each mesh occupies a separate region of UV0. Concrete form lines, fine aggregate, cracks, '
               'runoff, paint variation, oxidation, dust and short-range contact shading are baked. '
               'Roughness and metallic values are per-material constants.') if ims else (
               'The texture bake failed. The GLB uses flat PBR colours.')
    def fmt(vals):
        return '('+', '.join(f'{0 if abs(v)<.00005 else v:.3f}' for v in vals)+')'
    notes=['# Soviet headquarters','',
           'One tile equals one Blender unit. All six meshes are included in the binary. '
           'Display the Building subtree for the finished state, Scaffold for construction, or Rubble for destruction.','',
           '## Export verification','',
           f'A separate factory-startup Blender {bpy.app.version_string} process re-imported hq.glb. '
           f'The file contains **{total:,} triangles** and occupies **{size:,} bytes** ({size/1048576:.2f} MiB).','',
           '| State or mesh | Minimum XYZ, Blender | Maximum XYZ, Blender |',
           '| --- | --- | --- |']
    for name,bb in [('All exported geometry',all_box),('Finished Building subtree',complete_box),
                    ('Building mesh alone',bounds([objs['Building']])),('Scaffold',bounds([objs['Scaffold']])),
                    ('Rubble',bounds([objs['Rubble']]))]:
        notes.append(f'| {name} | {fmt(bb[0])} | {fmt(bb[1])} |')
    notes+=['',f'The full footprint measures 4.000 × 4.000 tiles. The stack rim reaches {all_box[1][2]:.3f} tiles. '
            'The root pivot and the two replacement-state origins are at ground centre. '
            'The closed vehicle door faces Blender −Y and glTF +Z.','',
            '## Nodes and materials','',
            '| Node | Parent | Triangles | Assigned materials |',
            '| --- | --- | ---: | --- |','| SovietHQ | Scene | 0 | Empty |']
    for name,parent in PARENTS.items():
        notes.append(f'| {name} | {parent} | {tri[name]:,} | {", ".join(used[name])} |')
    notes+=['','## Moving pivots','',
            '| Node | Blender XYZ | glTF XYZ | Motion |','| --- | --- | --- | --- |']
    motions={'Door':'Retract vertically into the floor pocket (Blender −Z / glTF −Y)','Fan':'Rotate about Blender Z / glTF Y',
             'Radar':'Rotate about Blender Z / glTF Y'}
    for name,motion in motions.items():
        x,y,z=objs[name].matrix_world.translation
        notes.append(f'| {name} | {fmt((x,y,z))} | {fmt((x,z,-y))} | {motion} |')
    notes+=['','## Surface finish','',texturing,'',
            f'TeamColor covers **{share:.2f}%** of the visible top projection of the finished asset. '
            'The measurement casts a 320 × 320 grid of vertical rays and divides first hits on TeamColor '
            'by all first hits on the model. The cupola cap, portal head plates and generator fittings '
            'carry the neutral-grey tint surface.','',
            'All three previews use the same orthographic camera at 50° below horizontal and the same noon sun. '
            'The desert ground, camera and lighting are preview-scene objects.','',
            '## Rebuild','',
            '```sh','/opt/homebrew/bin/blender -b --factory-startup --python build_hq.py','```','',
            'The script renders the three state previews and runs the re-import audit automatically. '
            'Pass `-- --audit` to run the audit by itself.','']
    report='\n'.join(notes)
    print(report,flush=True)
    (HERE/'NOTES.md').write_text(report)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new('Desert sky')
    mats=[bake_material(i) for i in range(6)]
    parts={name:Parts(4 if name in ("Scaffold","Rubble") else 6) for name in PARENTS}
    bunker(*[parts[n] for n in ('Building','Door','Fan','Radar')])
    construction(parts['Scaffold'])
    destruction(parts['Rubble'])
    root=bpy.data.objects.new('SovietHQ',None)
    bpy.context.collection.objects.link(root)
    objs={}
    regions={'Building':(.002,.093,.706,.905),'Door':(.002,.002,.380,.087),
             'Fan':(.386,.002,.100,.087),'Radar':(.490,.002,.218,.087),
             'Scaffold':(.712,.002,.286,.476),'Rubble':(.712,.482,.286,.516)}
    for name,p in parts.items():
        trim_buried(p)
        obj=objs[name]=p.to_object(name,mats)
        parent=PARENTS[name]
        obj.parent=root if parent=='SovietHQ' else objs[parent]
        unwrap(obj,regions[name])
    print('Prepared all six mesh nodes and the atlas layout',flush=True)
    try:
        atlas=bake(scene,objs,mats)
    except RuntimeError as err:
        print('Texture baking failed:',err,flush=True)
        atlas=None
    for o in objs.values():
        o.hide_render=False
    finish_materials(mats,atlas)
    select([root,*objs.values()])
    bpy.ops.export_scene.gltf(filepath=str(HERE/'hq.glb'),export_format='GLB',use_selection=True,
                              export_yup=True,export_apply=True,export_cameras=False,export_lights=False,
                              export_animations=False,export_image_format='JPEG',export_jpeg_quality=85,
                              export_image_quality=85,export_materials='EXPORT',export_attributes=False)
    photograph(scene,objs)
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--audit'],cwd=HERE,check=True)


if __name__=='__main__':
    if '--audit' in sys.argv:
        audit()
    else:
        build()
