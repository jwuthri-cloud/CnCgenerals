"""Build, bake, render and round-trip the Ore Carrier with stock Blender 5.3."""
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
from collections import Counter
from mathutils import Vector
from mathutils.geometry import normal

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
GLB = os.path.join(HERE, "harvester.glb")
PI = math.pi
TAU = math.tau
rng = random.Random(2041)
NAMES = ["Paint", "Metal", "Dark", "Glass", "TeamColor", "Ore"]
ROUGH = [.81, .72, .89, .31, .80, .79]
METALLIC = [.29, .68, .17, .34, .29, .14]

# These are workshop finishes in sRGB. One atlas retains every variation.
OLIVE="505640"; FADED="62664d"; SHADE="414733"; DEEP="353a2e"
IRON="484943"; STEEL="656660"; WEAR="55554d"; TRACK="514c40"
BLACK="262923"; RUBBER="34352e"; GREY="787a74"; GLASS="324e51"
STOCK = dict(Paint=OLIVE, Metal=IRON, Dark=BLACK, Glass=GLASS, TeamColor=GREY, Ore="5b584c")

def linear(v):
    v = v / 255
    return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4

def color(h):
    return tuple(linear(int(h[i:i+2],16)) for i in (0,2,4))

class Part:
    def __init__(self, name, origin=(0,0,0)):
        self.name, self.origin = name, Vector(origin)
        self.verts, self.faces, self.finishes = [], [], []
        self.pieces=[]

    def piece(self, vertices, faces, material, tint=None, shades=None):
        start = len(self.verts)
        self.pieces.append((start,start+len(vertices),len(self.faces),len(self.faces)+len(faces)))
        self.verts.extend(Vector(v) for v in vertices)
        for i, face in enumerate(faces):
            self.faces.append(tuple(start+j for j in face))
            self.finishes.append((material, (shades or {}).get(i, tint or STOCK[material])))

body = Part("Body")
wheels = Part("Wheels")
binpart = Part("Bin", (0,1.065,.565))
load = Part("Load")
scoop = Part("Scoop", (0,-.710,.396))

def chamfer(x0,x1,y0,y1,c):
    c=min(c,(x1-x0)*.45,(y1-y0)*.45)
    if c<=0: return [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
    return [(x0+c,y0),(x1-c,y0),(x1,y0+c),(x1,y1-c),
            (x1-c,y1),(x0+c,y1),(x0,y1-c),(x0,y0+c)]

def loft(part, rings, mat, tint=None, top=None, bands=None):
    n=len(rings[0]); k=len(rings)
    faces=[tuple(range(n-1,-1,-1))]
    shades={}
    for r in range(k-1):
        for i in range(n):
            j=(i+1)%n
            if bands and r in bands: shades[len(faces)]=bands[r]
            faces.append((r*n+i,r*n+j,(r+1)*n+j,(r+1)*n+i))
    faces.append(tuple(range((k-1)*n,k*n)))
    if top: shades[len(faces)-1]=top
    part.piece([v for ring in rings for v in ring],faces,mat,tint,shades)

def ring(x0,x1,y0,y1,z,c=0):
    return [(x,y,z) for x,y in chamfer(x0,x1,y0,y1,c)]

def box(part, center, size, mat="Paint", tint=None, bevel=0, corner=None, top=None):
    x,y,z=center; a,b,c=[n/2 for n in size]
    corner=bevel*1.7 if corner is None else corner
    d=min(bevel,c*.45,a*.28,b*.28)
    if d>0:
        rings=[ring(x-a+d,x+a-d,y-b+d,y+b-d,z-c,max(corner-d,.0003)),
               ring(x-a,x+a,y-b,y+b,z-c+d,corner),
               ring(x-a,x+a,y-b,y+b,z+c-d,corner),
               ring(x-a+d,x+a-d,y-b+d,y+b-d,z+c,max(corner-d,.0003))]
    else:
        rings=[ring(x-a,x+a,y-b,y+b,z-c,corner),ring(x-a,x+a,y-b,y+b,z+c,corner)]
    loft(part,rings,mat,tint,top)

def prism(part, poly, offset, mat="Paint", tint=None):
    # Arbitrarily oriented plate. Input is the outer face and offset points outwards.
    pts=list(map(Vector,poly)); d=Vector(offset)
    if (pts[1]-pts[0]).cross(pts[2]-pts[0]).dot(d)<0: pts.reverse()
    loft(part,[[p-d for p in pts],pts],mat,tint)

def frame(axis):
    n=Vector(axis).normalized()
    a=n.cross(Vector((0,0,1)) if abs(n.z)<.9 else Vector((0,1,0))).normalized()
    return a,n.cross(a),n

def lathe(part, a,b, profile, n=12,mat="Metal",tint=None,phase=0,bands=None):
    a,b=Vector(a),Vector(b); u,v,_=frame(b-a)
    circle=[u*math.cos(phase+TAU*i/n)+v*math.sin(phase+TAU*i/n) for i in range(n)]
    loft(part,[[a+(b-a)*f+j*r for j in circle] for f,r in profile],mat,tint,bands=bands)

def cyl(part,a,b,r,mat="Metal",tint=None,n=10):
    lathe(part,a,b,[(0,r),(1,r)],n,mat,tint)

def pin(part,p,axis,r,h,mat="Metal",tint=None,n=8):
    a=Vector(p); b=a+Vector(axis)*h
    if r<=.016 and h<=.015:
        # These small studs are seated directly on an underlying plate. Only
        # the external polygon and, for proud fasteners, the skirt can be seen.
        u,v,_=frame(b-a)
        radial=[r*(u*math.cos(TAU*j/n)+v*math.sin(TAU*j/n)) for j in range(n)]
        end=[b+k for k in radial]
        if mat=='Dark' and h<=.004:
            part.piece(end,[tuple(range(n))],mat,tint)
        else:
            faces=[(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)]
            part.piece([a+k for k in radial]+end,faces+[tuple(range(n,2*n))],mat,tint)
    else:cyl(part,a,b,r,mat,tint,n)

def beam(part,a,b,w,h,mat="Paint",tint=None):
    a,b=Vector(a),Vector(b); u,v,n=frame(b-a)
    offsets=[u*(i*w/2)+v*(j*h/2) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    loft(part,[[p+d for d in offsets] for p in (a,b)],mat,tint)

def tube(part,points,r,mat="Metal",tint=None,n=7):
    pts=list(map(Vector,points))
    # Mitered elbows share a ring so the pipe remains closed through every bend.
    first=(pts[1]-pts[0]).normalized(); u,v,_=frame(first); rings=[]
    for i,p in enumerate(pts):
        if i==0: direction=first
        elif i==len(pts)-1: direction=(p-pts[i-1]).normalized()
        else: direction=((p-pts[i-1]).normalized()+(pts[i+1]-p).normalized()).normalized()
        u=(u-direction*u.dot(direction)).normalized(); v=direction.cross(u)
        rings.append([p+r*(u*math.cos(TAU*j/n)+v*math.sin(TAU*j/n)) for j in range(n)])
    loft(part,rings,mat,tint)

def weld(part,a,b,r=.005):
    a,b=Vector(a),Vector(b); u,v,_=frame(b-a); count=max(3,int((b-a).length/.016))
    rings=[]
    for i in range(count+1):
        t=i/count; rad=r*(.86+.15*(i%2))
        rings.append([a+(b-a)*t+rad*(u*math.cos(TAU*j/4)+v*math.sin(TAU*j/4)) for j in range(4)])
    loft(part,rings,"Metal","535442")

def ram(part,a,b,r,ratio=.61):
    a,b=Vector(a),Vector(b)
    lathe(part,a,a.lerp(b,ratio),[(0,r*.88),(.08,r),(1,r)],10,"Paint",SHADE)
    cyl(part,a.lerp(b,ratio-.10),a.lerp(b,ratio+.03),r*1.14,"Metal",IRON)
    cyl(part,a.lerp(b,ratio),b,r*.55,"Metal","77786c")

def gear():
    # Continuous carcasses with raised end wheels and separate ground-contact shoes.
    path=[(-.675,.021),(.78,.021),(.977,.099),(1.086,.174),(1.119,.258),
          (1.099,.331),(1.035,.399),(.960,.424),(-.797,.424),
          (-.880,.398),(-.941,.336),(-.969,.250),(-.945,.174),(-.877,.112)]
    pts=[Vector(p) for p in path]
    lengths=[(pts[(i+1)%len(pts)]-p).length for i,p in enumerate(pts)]
    per=sum(lengths)
    def sample(s):
        s=s%per
        for i,L in enumerate(lengths):
            if s<=L:
                return pts[i].lerp(pts[(i+1)%len(pts)],s/L)
            s-=L
        return pts[0]
    for side in (-1,1):
        x=side*.515
        def wheelax(y,z,prof,mat,tint,n=12):
            # Profile first coordinate is distance from the centreline.
            a=(side*.390,y,z); b=(side*.626,y,z)
            lathe(wheels,a,b,[((h-.390)/.236,r) for h,r in prof],n,mat,tint)
        def shell(points,mat,tint):
            prism(wheels,[(x+.104,y,z) for y,z in points],(.208,0,0),mat,tint)
        for i,p in enumerate(pts):
            q=pts[(i+1)%len(pts)]
            t=(q-p).normalized(); inward=Vector((-t.y,t.x))
            shell([p,q,q+.028*inward,p+.028*inward],"Dark",RUBBER)
        shoes=42
        for j in range(shoes):
            s=(j+.5)*per/shoes; p=sample(s)
            t=(sample(s+.019)-sample(s-.019)).normalized()
            inward=Vector((-t.y,t.x))
            def shoe_profile(U,V):
                v=p+U*t+V*inward
                return v.x,max(0,v.y)
            h=per/shoes*.479
            yz=[shoe_profile(u,v) for u,v in [(-h,.008),(h,.008),(h,-.007),(.010,-.021),(-.010,-.021),(-h,-.007)]]
            shell(yz,"Metal",TRACK if j%5 else "5a5548")
        for i in range(6):
            y=-.650+.278*i; z=.184
            beam(wheels,(side*.438,y-.09,.321),(side*.494,y,z),.068,.064,"Paint",DEEP)
            wheelax(y,z,[(.402,.126),(.416,.139),(.59,.139),(.609,.130)],"Dark",RUBBER)
            wheelax(y,z,[(.602,.109),(.613,.118),(.621,.101),(.615,.080),(.627,.058)],"Paint",SHADE,10)
            pin(wheels,(side*.621,y,z),(side,0,0),.042,.012,"Metal","57584a",12)
            for k in range(3):
                angle=TAU*k/3
                pin(wheels,(side*.617,y+.076*math.cos(angle),z+.076*math.sin(angle)),
                    (side,0,0),.008,.009,"Metal",IRON,5)
        for y,z,r,drive in [(-.812,.260,.137,False),(.970,.264,.143,True)]:
            wheelax(y,z,[(.407,r*.96),(.423,r),(.588,r),(.614,r*.91)],"Metal",TRACK)
            if drive:
                outline=[(side*.619,y+math.cos(i*TAU/36)*r*(1 if i%3==0 else .92),
                          z+math.sin(i*TAU/36)*r*(1 if i%3==0 else .92)) for i in range(36)]
                prism(wheels,outline,(side*.027,0,0),"Metal",WEAR)
            wheelax(y,z,[(.610,.106),(.623,.102),(.615,.077),(.632,.047)],"Paint",SHADE,10)
            pin(wheels,(side*.629,y,z),(side,0,0),.031,.012,"Metal",IRON)
            for k in range(6):
                angle=TAU*k/6
                pin(wheels,(side*.618,y+.080*math.cos(angle),z+.080*math.sin(angle)),(side,0,0),
                    .013,.003,"Dark",BLACK,6)

def chassis():
    loft(body,[ring(-.405,.405,-.855,1.087,.216,.072),ring(-.46,.46,-.937,1.131,.364,.065),
               ring(-.475,.475,-.931,1.145,.492,.054)],"Paint",DEEP)
    loft(body,[ring(-.53,.53,-.922,1.129,.407,.08),ring(-.57,.57,-.953,1.165,.485,.063),
               ring(-.558,.558,-.932,1.157,.525,.064)],"Paint",OLIVE,FADED)
    for side in (-1,1):
        # Segmented fenders over the continuous tracks with a folded skirt and ribbed steps.
        spans=[(-.956,-.620),(-.610,-.27),(-.26,.10),(.11,.47),(.48,.84),(.85,1.145)]
        for i,(a,b) in enumerate(spans):
            pts=[(side*x,y,z) for x,y,z in [(.388,a,.512),(.615,a,.508),(.644,a,.475),
                 (.644,b,.475),(.615,b,.508),(.388,b,.512)]]
            prism(body,pts,(0,0,.023),"Paint",FADED if i%2 else OLIVE)
            prism(body,[(side*.644,a,.477),(side*.644,b,.477),(side*.644,b-.018,.404),
                        (side*.644,a+.012,.404)],(side*.014,0,0),"Paint",OLIVE)
        for y in [-.821,-.405,.34,.99]:
            pin(body,(side*.645,y,.451),(side,0,0),.010,.006,"Metal",IRON,6)
        tube(body,[(side*.602,-.568,.498),(side*.664,-.563,.482),(side*.664,-.551,.361),
                   (side*.664,-.349,.361),(side*.664,-.335,.481),(side*.603,-.333,.498)],.011,"Metal",WEAR)
        for y in [-.530,-.494,-.458,-.422,-.386]:
            beam(body,(side*.611,y,.360),(side*.664,y,.360),.017,.013,"Metal",TRACK)
    # Nose and recovery eyes, each with a real opening.
    for x in [-.405,.405]:
        box(body,(x,-.930,.396),(.086,.052,.091),"Paint",SHADE,.006)
        tube(body,[(x-.027,-.953,.409),(x-.033,-.991,.391),(x-.025,-1.002,.374),
                   (x+.025,-1.002,.374),(x+.033,-.990,.391),(x+.027,-.953,.409)],.011,"Metal",IRON)
    # Armoured operator compartment, off-centre for access to the power pack.
    loft(body,[ring(.002,.540,-.902,-.280,.498,.056),
               ring(.008,.535,-.900,-.277,.684,.057),
               ring(.040,.507,-.846,-.263,.872,.048),
               ring(.052,.497,-.838,-.271,.891,.043)],"Paint",OLIVE,FADED)
    # Vision blocks are laminated strips mounted on the sloping glacis and cheek.
    def front_z(z): return -.900+(z-.684)*(.054/.188)
    def frontplate(x0,x1,z0,z1,stand,mat,tint):
        p=[(x,front_z(z)-stand,z) for x,z in [(x0+.012,z0),(x1-.012,z0),(x1,z0+.012),
                   (x1,z1-.008),(x1-.009,z1),(x0+.009,z1),(x0,z1-.008),(x0,z0+.012)]]
        prism(body,p,(0,-.009,.002),mat,tint)
    frontplate(.071,.472,.725,.836,.008,"Dark",BLACK)
    for a,b in [(.087,.267),(.279,.456)]:
        frontplate(a,b,.748,.810,.012,"Glass",GLASS)
        beam(body,(a+.017,front_z(.758)-.021,.758),(b-.025,front_z(.788)-.021,.788),
             .005,.005,"Dark",BLACK)
    beam(body,(.057,front_z(.835)-.022,.836),(.483,front_z(.835)-.022,.836),.045,.024,"Paint",FADED)
    def sidepanel(yz,stand,mat,tint):
        prism(body,[(.535-(z-.684)*.028/.188+stand,y,z) for y,z in yz],
              (.009,0,.001),mat,tint)
    sidepanel([(-.776,.713),(-.388,.713),(-.364,.815),(-.747,.830)],.006,"Dark",BLACK)
    for a,b in [(-.759,-.573),(-.56,-.397)]:
        sidepanel([(a,.735),(b,.735),(b+.011,.799),(a+.011,.805)],.011,"Glass",GLASS)
    sidepanel([(-.778,.543),(-.375,.543),(-.347,.635),(-.373,.683),(-.767,.683)],.011,"TeamColor",GREY)
    beam(body,(.549,-.456,.645),(.549,-.397,.645),.015,.013,"Metal",IRON)
    # Roof appliqué is team-tintable. The oval escape hatch has a separate gasket and latch.
    box(body,(.273,-.559,.896),(.409,.487,.020),"TeamColor",GREY,.004,.043)
    def oval(z,rx,ry): return [(.273+rx*math.cos(TAU*i/16),-.526+ry*math.sin(TAU*i/16),z) for i in range(16)]
    loft(body,[oval(.905,.148,.166),oval(.922,.149,.167)],"Dark",BLACK)
    loft(body,[oval(.920,.147,.164),oval(.937,.143,.159),oval(.945,.132,.148)],"Paint",OLIVE,FADED)
    tube(body,[(.247,-.546,.946),(.247,-.546,.963),(.250,-.538,.970),
               (.299,-.538,.970),(.303,-.545,.963),(.303,-.545,.946)],.006,"Metal",IRON)
    for x in [.193,.346]:
        cyl(body,(x-.021,-.376,.932),(x+.021,-.376,.932),.014,"Metal",WEAR)
    box(body,(.232,-.755,.930),(.117,.058,.048),"Paint",SHADE,.005,.009)
    box(body,(.232,-.785,.930),(.092,.006,.019),"Glass",GLASS)
    box(body,(.232,-.756,.954),(.133,.067,.012),"Paint",FADED,.002)
    for x in [.095,.449]:
        for y in [-.753,-.348]: pin(body,(x,y,.906),(0,0,1),.008,.005,"Metal",IRON,6)
    pin(body,(.466,-.322,.892),(0,0,1),.023,.039,"Dark",RUBBER,10)
    lathe(body,(.466,-.322,.930),(.478,-.282,1.165),[(0,.005),(1,.002)],7,"Metal",IRON)
    # Removable engine cassette and two banks of recessed cooler shutters.
    loft(body,[ring(-.549,-.005,-.895,-.262,.507,.049),
               ring(-.540,-.008,-.864,-.257,.638,.035),ring(-.517,-.016,-.839,-.263,.680,.028)],"Paint",OLIVE,FADED)
    for ya,yb in [(-.765,-.571),(-.532,-.347)]:
        box(body,(-.272,(ya+yb)/2,.681),(.380,yb-ya+.017,.016),"Metal",IRON,0,.014)
        box(body,(-.272,(ya+yb)/2,.690),(.352,yb-ya-.003,.010),"Dark","20251e",0,.008)
        for j in range(8):
            y=ya+.013+j*(yb-ya-.024)/7
            prism(body,[(-.438,y-.007,.697),(-.106,y-.007,.697),(-.106,y+.006,.707),
                        (-.438,y+.006,.707)],(0,0,.006),"Paint","555a48")
        for x in [-.383,-.159]:
            box(body,(x,(ya+yb)/2,.710),(.010,yb-ya,.011),"Metal",IRON)
        for x in [-.464,-.081]:
            for y in [ya+.011,yb-.011]: pin(body,(x,y,.689),(0,0,1),.006,.004,"Metal",IRON,6)
    pin(body,(-.270,-.815,.675),(0,0,1),.028,.014,"Metal",WEAR,12)
    tube(body,[(-.47,-.715,.637),(-.558,-.715,.637),(-.571,-.700,.638),
               (-.571,-.392,.638),(-.557,-.375,.644),(-.500,-.375,.644)],.017,"Metal",IRON)
    for y in [-.662,-.449]:
        cyl(body,(-.571,y-.009,.638),(-.571,y+.009,.638),.021,"Paint",SHADE)
    # Caged driving lights on the forward corners.
    for x in [-.469,.467]:
        box(body,(x,-.903,.561),(.104,.086,.099),"Paint",SHADE,.009,.014)
        cyl(body,(x,-.952,.559),(x,-.965,.559),.035,"Metal",WEAR,12)
        cyl(body,(x,-.965,.559),(x,-.969,.559),.029,"Glass","a6a58c",12)
        for dx in [-.040,.040]:
            tube(body,[(x+dx,-.925,.513),(x+dx,-.980,.525),(x+dx,-.980,.595),
                       (x+dx,-.969,.609),(x+dx,-.918,.609)],.005,"Metal",IRON,6)
        for z in [.543,.578]:
            cyl(body,(x-.043,-.981,z),(x+.043,-.981,z),.004,"Metal",IRON,6)
    # Two compact tool lockers behind the engine.
    for x in [-.408,-.145]:
        box(body,(x,-.225,.577),(.221,.146,.110),"Paint",SHADE,.005,.013)
        box(body,(x,-.228,.638),(.234,.151,.022),"Paint",FADED,0,.012)
        for dx in [-.068,.068]: box(body,(x+dx,-.301,.605),(.018,.014,.036),"Metal",IRON)

# Each stamp belongs to one casting. These are used as projection masks during
# the albedo bake, so the streak starts at the actual fastener on that casting.
stamps = []
def stain(part, plane, u, z, length, width):
    stamps.append((part.name, plane, u, z, length, width))

def hopper():
    # Welded belly and upper box. The dropped central gunwales reveal both the
    # ore and the inner liner, even when viewed at a shallow angle.
    def contour(width, front, back, z, drop=0):
        f, r = .104, .098
        a=max(.002,front+f+.014); b=max(.178,a+.014)
        d=min(1.055,back-r-.014); c=min(.861,d-.014)
        points=[(-width+f,front),(width-f,front),(width,front+f),(width,a),
                (width,b),(width,c),(width,d),(width,back-r),(width-r,back),
                (-width+r,back),(-width,back-r),(-width,d),(-width,c),
                (-width,b),(-width,a),(-width,front+f)]
        # Each shoulder transition starts at the same longitudinal station on
        # both sides of the lip. This keeps folded plates planar at the bends.
        return [Vector((x,y,z-(drop if i in (4,5,12,13) else 0))) for i,(x,y) in enumerate(points)]
    bottom=contour(.358,-.068,1.119,.560)
    lower=contour(.482,-.139,1.183,.685)
    waist=contour(.526,-.172,1.215,.782)
    outer=contour(.629,-.241,1.292,1.136,.072)
    edge=contour(.632,-.246,1.300,1.155,.072)
    crest=contour(.516,-.134,1.210,1.183,.072)
    liner=contour(.505,-.121,1.198,1.156,.072)
    foot=contour(.321,-.010,1.042,.638)
    def belt(a,b,mat,tint):
        n=len(a)
        for i in range(n):
            j=(i+1)%n
            binpart.piece([a[i],a[j],b[j],b[i]],[(0,1,2,3)],mat,tint)
    binpart.piece(bottom,[tuple(reversed(range(len(bottom))))],"Paint",DEEP)
    for a,b,mat,tint in [(bottom,lower,"Paint",SHADE),(lower,waist,"Paint",OLIVE),
                         (waist,outer,"Paint","565c43"),(outer,edge,"Metal","57564a"),
                         (crest,liner,"Metal","67675b"),
                         (liner,foot,"Metal","514d3e")]:
        belt(a,b,mat,tint)
    binpart.piece(foot,[tuple(range(len(foot)))],"Metal","625947")

    # Build the folded grey saddle and the seam around it from complementary
    # patches, so the trim cannot intersect the underlying rail at a bend.
    for i in range(len(edge)):
        j=(i+1)%len(edge)
        def railpoint(t,v):
            return edge[i].lerp(edge[j],t).lerp(crest[i].lerp(crest[j],t),v)
        def strip(t0,t1,v0,v1,mat,tint,rise=0):
            pts=[railpoint(t0,v0),railpoint(t1,v0),railpoint(t1,v1),railpoint(t0,v1)]
            if rise:
                delta=Vector((0,0,rise))
                tops=[p+delta for p in pts]
                binpart.piece(pts+tops,[(4,5,6,7),(0,1,5,4),(1,2,6,5),
                              (2,3,7,6),(3,0,4,7)],mat,tint)
            else:binpart.piece(pts,[(0,1,2,3)],mat,tint)
        # Narrow metal channels between the long replaceable plates.
        end=.006/(edge[i]-edge[j]).length
        intervals=[(end,.493),(.507,1-end)] if i in (0,4,8,12) else [(end,1-end)]
        cursor=0
        for t0,t1 in intervals:
            strip(cursor,t0,0,1,'Paint',SHADE)
            strip(t0,t1,0,.055,'Metal','56584c')
            strip(t0,t1,.055,.915,'TeamColor',GREY,.004)
            strip(t0,t1,.915,1,'Paint',FADED)
            cursor=t1
        strip(cursor,1,0,1,'Paint',SHADE)
    for s in [-1,1]:
        def flank(y,z):
            roof=1.136-.072*min(1,max(0,(y-.002)/.176),max(0,(1.055-y)/.194))
            return .526+.103*(z-.782)/(roof-.782)
        def shellface(yz, stand, mat, tint):
            p=[(s*(flank(y,z)+stand),y,z) for y,z in yz]
            prism(binpart,p,(s*.007,0,-.0015),mat,tint)
        for a,b in [(-.083,.155),(.198,.455),(.502,.760),(.807,1.054)]:
            # Inset service panels have a flange, a visible joint and two studs.
            h=1.027
            shellface([(a,.828),(b-.022,.828),(b,h-.018),(b-.016,h),(a+.011,h)],
                      .004,"Paint",DEEP)
            shellface([(a+.017,.841),(b-.033,.841),(b-.016,h-.021),(b-.025,h-.013),(a+.025,h-.013)],
                      .009,"TeamColor", "73766e")
            for y in (a+.036,b-.043):
                pin(binpart,(s*(flank(y,h-.032)+.012),y,h-.032),(s,0,0),.009,.008,"Metal",IRON,6)
                stain(binpart,'side',y,h-.035,.071+rng.random()*.051,.009)
        for y in (-.103,.171,.477,.782,1.076):
            # Tapered hat-section ribs, broad feet, narrow flanges at the top.
            a=Vector((s*.453,y+.026,.672)); b=Vector((s*(flank(y,1.054)+.007),y,1.054))
            def rib_section(p,w,depth):
                return [(p.x+s*ox,p.y+oy,p.z) for ox,oy in
                        [(-.022,-w*.57),(depth*.5,-w*.57),(depth,-w*.33),
                         (depth,w*.33),(depth*.5,w*.57),(-.022,w*.57)]]
            if s<0:
                rr=[list(reversed(rib_section(a,.051,.020))),list(reversed(rib_section(b,.033,.014)))]
            else:
                rr=[rib_section(a,.051,.020),rib_section(b,.033,.014)]
            loft(binpart,rr,"Paint","61654e")
        # Pivot cheek and telescopic tipping cylinder are carried by the frame.
        prism(body,[(s*.416,.930,.498),(s*.416,1.127,.498),(s*.416,1.114,.583),
                    (s*.416,1.065,.625),(s*.416,1.010,.608)],(s*.037,0,0),"Paint",SHADE)
        cyl(binpart,(s*.355,1.065,.565),(s*.440,1.065,.565),.048,"Metal",IRON,12)
        pin(binpart,(s*.438,1.065,.565),(s,0,0),.034,.008,"Paint",FADED,10)
        ram(body,(s*.540,.517,.500),(s*.505,.045,.744),.032,.55)
        for y,z in ((.514,.512),(.049,.742)):
            pin(body,(s*.516,y,z),(s,0,0),.033,.043,"Metal",IRON,10)
    # Tail door, upper hinge cartridges and an impact rail across the discharge end.
    def gate_y(z): return 1.216+.078*(z-.782)/.36
    def tailplate(x0,x1,z0,z1,st,mat,tint):
        poly=[(x,gate_y(z)+st,z) for x,z in
              [(x0+.022,z0),(x1-.022,z0),(x1,z0+.022),(x1,z1-.014),
               (x1-.012,z1),(x0+.012,z1),(x0,z1-.014),(x0,z0+.022)]]
        prism(binpart,poly,(0,.009,-.002),mat,tint)
    tailplate(-.482,.482,.793,1.104,.003,"Paint",DEEP)
    tailplate(-.473,.473,.807,1.096,.010,"Paint",OLIVE)
    for x in (-.325,.325):
        beam(binpart,(x,gate_y(.817)+.009,.817),(x,gate_y(1.09)+.003,1.09),
             .038,.025,"Paint",FADED)
        cyl(binpart,(x-.082,1.272,1.119),(x+.082,1.272,1.119),.026,"Metal",IRON,12)
        for d in (-.061,.061):
            cyl(binpart,(x+d-.012,1.272,1.119),(x+d+.012,1.272,1.119),.028,"Paint",OLIVE,10)
    # Reinforcing stampings and padeyes at the head of the bin.
    for side in (-1,1):
        outline=[(.062,.824),(.391,.824),(.414,1.025),(.373,1.037),(.085,1.037),(.061,1.015)]
        def front_y(z): return -.172-(z-.782)*.069/.354
        p=[(side*x,front_y(z)-.004,z) for x,z in outline]
        prism(binpart,p,(0,-.009,0),"Paint",SHADE)
        for x in (.094,.369):
            z=.999
            pin(binpart,(side*x,front_y(z)-.008,z),(0,-1,0),.009,.006,"Metal",IRON,6)
            stain(binpart,'front',side*x,z-.002,.094,.009)
        tube(binpart,[(side*.352,-.221,1.072),(side*.354,-.252,1.084),
                      (side*.352,-.258,1.123),(side*.349,-.249,1.134),
                      (side*.348,-.237,1.134)],.008,"Metal",IRON,6)
    # Front wall doubler and two rolled weld beads, visible behind the cab.
    for x in [-.436,.436]:
        beam(binpart,(x,-.162,.786),(x,-.237,1.126),.037,.030,"Paint",FADED)
    for a,b in [(-.425,-.018),(.018,.425)]:
        weld(binpart,(a,-.226,1.053),(b,-.226,1.053),.0045)
    box(binpart,(0,-.229,1.077),(.843,.022,.046),"Paint",SHADE,.004,.010)
    for x in (-.358,-.103,.103,.358):
        pin(binpart,(x,-.239,1.078),(0,-1,0),.012,.007,"Metal",IRON,6)
        stain(binpart,'front',x,1.071,.164,.012)

def collector():
    # A box-section cross tube joins the two lift arms. The pan is modelled
    # from its true folded cross section, including the underside and cutting edge.
    cyl(scoop,(-.439,-.710,.396),(.439,-.710,.396),.039,"Metal",IRON,12)
    for s in (-1,1):
        cheek=[(-.708,.448),(-.780,.442),(-.942,.358),(-1.075,.347),
               (-1.104,.302),(-1.065,.273),(-.930,.289),(-.746,.359),(-.707,.354),(-.675,.387)]
        prism(scoop,[(s*.395,y,z) for y,z in cheek],(s*.068,0,0),"Paint",OLIVE)
        pin(scoop,(s*.395,-.710,.396),(s,0,0),.049,.019,"Metal",WEAR,12)
        pin(scoop,(s*.415,-.710,.396),(s,0,0),.030,.008,"Paint",SHADE,10)
        cyl(scoop,(s*.267,-1.047,.340),(s*.398,-1.047,.340),.029,"Metal",IRON,10)
        tube(scoop,[(s*.303,-.761,.465),(s*.281,-.788,.487),(s*.280,-.846,.481),
                    (s*.278,-.891,.439),(s*.280,-.924,.422)],.008,"Dark",RUBBER,6)
    # Raise the top links above the nose deck so the rod, eye and gland can be
    # read from the game camera. The clevises straddle a common trunnion.
    for side in (-1,1):
        x=side*.365
        for dx in (-.030,.030):
            prism(body,[(x+dx,-.907,.500),(x+dx,-.835,.500),(x+dx,-.848,.566),
                        (x+dx,-.871,.580),(x+dx,-.898,.565)],(side*.013,0,0),"Paint",FADED)
        cyl(body,(x-.048,-.874,.552),(x+.048,-.874,.552),.023,"Metal",IRON,10)
        ram(scoop,(x,-.874,.552),(x,-1.067,.348),.027,.56)
        pin(scoop,(x-.039,-1.063,.352),(1,0,0),.026,.078,"Metal",WEAR,10)
    section=[(-.970,.446),(-.996,.463),(-1.029,.438),(-1.049,.364),
             (-1.090,.287),(-1.139,.246),(-1.230,.211),(-1.231,.185),
             (-1.143,.192),(-1.063,.220),(-1.013,.269),(-.984,.350)]
    prism(scoop,[(.647,y,z) for y,z in section],(1.294,0,0),"Paint","565743")
    # Replace the plain inner skin with four broad manganese liner plates.
    for a,b in [(-.630,-.322),(-.315,-.005),(.005,.315),(.322,.630)]:
        for (y,z),(yy,zz) in zip(section[2:6],section[3:7]):
            prism(scoop,[(a,y-.002,z+.002),(b,y-.002,z+.002),(b,yy-.002,zz+.002),
                         (a,yy-.002,zz+.002)],(0,-.003,.002),"Metal","616153")
    for s in [-1,1]:
        side=[(-.976,.440),(-.990,.479),(-1.032,.494),(-1.070,.471),
              (-1.174,.299),(-1.237,.227),(-1.232,.181),(-1.103,.186),(-1.016,.260)]
        prism(scoop,[(s*.673,y,z) for y,z in side],(s*.034,0,0),"Paint",OLIVE)
        sideplate=[(-1.011,.435),(-1.033,.453),(-1.060,.439),(-1.145,.296),
                   (-1.200,.236),(-1.110,.231),(-1.050,.272)]
        prism(scoop,[(s*.675,y,z) for y,z in sideplate],(s*.006,0,0),"Paint",SHADE)
        for y,z in [(-1.037,.419),(-1.074,.324),(-1.158,.252)]:
            pin(scoop,(s*.675,y,z),(s,0,0),.010,.004,"Metal",WEAR,6)
            stain(scoop,'side',y,z,.059,.008)
    cyl(scoop,(-.644,-.997,.451),(.644,-.997,.451),.017,"Metal",WEAR,12)
    for i in range(8):
        x=(i-3.5)*.169
        y0=-1.300 if i in (0,7) else -1.297+(i%2)*.003
        rings=[]
        for y,z,r,h in [(-1.181,.213,.057,.048),(-1.227,.202,.056,.047),(y0,.173,.035,.017)]:
            rings.append([(x-r,y,z-h/2),(x+r,y,z-h/2),(x+r,y,z+h/2),(x-r,y,z+h/2)])
        loft(scoop,rings,"Metal","58594e",bands={0:"4d5044",1:"6a6a5b"})
        pin(scoop,(x,-1.212,.233),(0,0,1),.010,.004,"Metal",IRON,6)
    for x in [-.47,0,.47]:
        weld(scoop,(x-.089,-1.005,.433),(x+.089,-1.005,.433),.004)

def accessories():
    # Three spare grouser shoes on a rack across the engine nose.
    for x in [-.440,-.303,-.166]:
        prism(body,[(x-.047,-.889,.624),(x+.047,-.889,.624),(x+.054,-.873,.659),
                    (x+.044,-.860,.677),(x-.044,-.860,.677),(x-.055,-.873,.659)],
              (0,-.012,.003),"Metal",TRACK)
        beam(body,(x-.052,-.882,.656),(x+.052,-.882,.656),.013,.010,"Metal",WEAR)
    for y in (-.685,-.450):
        stain(body,'side',y,.716,.141,.010)
    for x in (.079,.463):
        stain(body,'front',x,.729,.140,.012)
    # Exposed hydraulic return pipes are protected under the two running boards.
    for side in (-1,1):
        tube(body,[(side*.600,-.137,.525),(side*.605,-.102,.554),(side*.605,.592,.554),
                   (side*.599,.628,.532)],.010,"Metal","545547",7)
        for y in (-.045,.522):
            cyl(body,(side*.605,y-.012,.554),(side*.605,y+.012,.554),.014,"Paint",SHADE,8)
    tube(body,[(.536,-.334,.708),(.560,-.332,.709),(.569,-.333,.696),
               (.569,-.343,.613),(.565,-.347,.602),(.538,-.348,.603)],.0065,"Metal",WEAR,6)
    # Armoured split exhaust outlet on the cooler side.
    lathe(body,(-.483,-.295,.638),(-.483,-.295,.781),
          [(0,.034),(.25,.039),(.79,.032),(1,.037)],10,"Metal","47483e")
    pin(body,(-.483,-.295,.781),(0,0,1),.027,.0015,"Dark","252820",10)

def ore_heap():
    cy=.542
    def heap_z(x,y):
        xx=abs((x+.032)/.495); yy=abs((y-cy)/.620)
        return 1.001+.163*max(0,1-xx**2.0)*max(0,1-yy**2.4)+.014*math.sin(11*y+4*x)
    # A continuous bank of fines supports larger freshly fractured pieces.
    rows,cols=12,9; pts=[]
    for j in range(rows):
        v=j/(rows-1); y=cy+(v-.5)*1.205
        half=.49-.085*(abs(2*v-1)**5)
        for i in range(cols):
            x=(2*i/(cols-1)-1)*half
            xx=x+(rng.uniform(-.028,.028) if 0<i<cols-1 else 0)
            yy=y+(rng.uniform(-.023,.023) if 0<j<rows-1 else 0)
            pts.append((xx,yy,heap_z(xx,yy)+rng.uniform(-.026,.010)))
    faces=[]; shades={}; gangue=["584f40","67604d","66614e","5a5a4d","6b6352","54534a"]
    for j in range(rows-1):
        for i in range(cols-1):
            a=j*cols+i
            pair=[(a,a+1,a+cols),(a+1,a+cols+1,a+cols)] if rng.random()<.5 else [(a,a+1,a+cols+1),(a,a+cols+1,a+cols)]
            for face in pair:
                shades[len(faces)]=rng.choice(gangue); faces.append(face)
    load.piece(pts,faces,"Ore",shades=shades)
    rocks=["625d50","74664f","605948","77705c","625f50","81745d","55574c","726957"]
    mineral=["537675","587b77","4d7475","648582","758d80","527775","637e79"]
    def rock(x,y,z,rx,ry,height,crystal):
        count=rng.choice([5,6,7])
        fragment=ry<.039 and height<.074
        phase=rng.uniform(0,TAU); angles=[phase+TAU*(i+rng.uniform(-.14,.14))/count for i in range(count)]
        radii=[rng.uniform(.73,1.13) for _ in angles]
        dx,dy=rng.uniform(-.38,.38)*rx,rng.uniform(-.42,.42)*ry
        rings=[]
        for tier,(scale,level) in enumerate([(.92,-.41),(.59,.8)] if fragment else [(.68,-.39),(1,.21),(.64 if crystal else .58,.80)]):
            row=[]
            for ang,r in zip(angles,radii):
                k=r*scale*rng.uniform(.90,1.08)
                row.append((x+rx*k*math.cos(ang)+tier*.5*dx,
                            y+ry*k*math.sin(ang)+tier*.5*dy,
                            z+height*(level+rng.uniform(-.21,.13))))
            rings.append(row)
        tint=rng.choice(mineral if crystal else rocks)
        n=len(angles); vertices=sum(rings,[]); faces=[]; shades={}
        for k in range(len(rings)-1):
            for i in range(n):
                a=k*n+i; b=k*n+(i+1)%n
                faces.append((a,b,b+n,a+n))
                if crystal and rng.random()<.28: shades[len(faces)-1]=rng.choice(["465e59","7d9184","607d72"])
                elif not crystal and rng.random()<.13: shades[len(faces)-1]=rng.choice(rocks)
        # Irregular cleaved caps, shallow ridges instead of gem-like points.
        vertices.append((x+dx*.9+rx*.12,y+dy*.8-ry*.1,z+height*(.93 if crystal else .83)))
        for i in range(n):
            faces.append(((len(rings)-1)*n+i,(len(rings)-1)*n+(i+1)%n,len(vertices)-1))
        load.piece(vertices,faces,"Ore",tint,shades)
    pockets=[(-.26,.18),(.215,.41),(-.17,.77),(.095,.96),(.05,.03)]
    for j in range(9):
        for i in range(6):
            x=(i-2.5)*.144+rng.uniform(-.039,.039)
            y=-.005+j*.134+rng.uniform(-.046,.046)
            close=min(math.hypot(x-a,(y-b)*.85) for a,b in pockets)
            crystal=close<.142 and rng.random()<.83
            scale=rng.uniform(.061,.112)
            rock(x,y,heap_z(x,y)-.008,scale*rng.uniform(.74,1.14),scale*rng.uniform(.83,1.2),
                 rng.uniform(.058,.113),crystal)
    # Angular fragments partly bury the transition from large rocks to fines.
    for _ in range(29):
        xx=rng.uniform(-.455,.455); yy=rng.uniform(-.053,1.121)
        r=rng.uniform(.022,.049)
        rock(xx,yy,heap_z(xx,yy)+.005,r*1.5,r*.76,rng.uniform(.029,.072),rng.random()<.12)
    for x,y in pockets:
        for i in range(3):
            xx=x+rng.uniform(-.057,.057); yy=y+rng.uniform(-.055,.055)
            z=heap_z(xx,yy)+.017
            angle=rng.random()*TAU
            axis=Vector((rng.uniform(.24,.78)*math.cos(angle),rng.uniform(.24,.78)*math.sin(angle),1)).normalized()
            a=Vector((xx,yy,z));u,v,_=frame(axis)
            radius=rng.uniform(.017,.036);height=rng.uniform(.069,.126);phase=rng.random()*TAU
            rays=[u*math.cos(phase+k*TAU/6)+v*math.sin(phase+k*TAU/6) for k in range(6)]
            ratios=[rng.uniform(.77,1.14) for k in rays]
            crown=[rng.uniform(.71,.94)*height for k in rays]
            rings=[[a+ray*radius*ratio-axis*.016 for ray,ratio in zip(rays,ratios)],
                   [a+ray*radius*ratio+axis*h for ray,ratio,h in zip(rays,ratios,crown)],
                   [a+ray*radius*.41*ratio+axis*(h*.24+height*.82)+u*radius*.22 for ray,ratio,h in zip(rays,ratios,crown)]]
            loft(load,rings,"Ore",rng.choice(mineral),rng.choice(["7d9182","84988b","647d74"]))

def prune_hidden(part):
    # Cull only polygons wholly inside a different convex, closed casting on
    # the same articulated mesh. A negative tolerance preserves flush seams.
    volumes=[]
    for v0,v1,f0,f1 in part.pieces:
        vv=part.verts[v0:v1];ff=part.faces[f0:f1]
        bounds=[(min(p[k] for p in vv),max(p[k] for p in vv)) for k in range(3)]
        if min(b-a for a,b in bounds)<.0001 or len(ff)<4: continue
        edge_counts=Counter(tuple(sorted((a,b))) for f in ff for a,b in zip(f,f[1:]+f[:1]))
        if min(edge_counts.values())!=2 or max(edge_counts.values())!=2:continue
        center=sum(vv,Vector((0,0,0)))/len(vv)
        planes=[]
        for f in ff:
            face=[part.verts[j] for j in f];n=normal(face);d=n.dot(face[0])
            if n.dot(center)>d:n=-n;d=-d
            if any(n.dot(p)-d>.00002 for p in vv):break
            planes.append((n,d))
        else:volumes.append((f0,f1,bounds,planes))
    kept=[];finishes=[]
    for idx,f in enumerate(part.faces):
        vv=[part.verts[j] for j in f];probe=vv[0]
        for f0,f1,bb,planes in volumes:
            if f0<=idx<f1 or not all(bb[k][0]<probe[k]<bb[k][1] for k in range(3)):continue
            if all(n.dot(p)<d-.00004 for n,d in planes for p in vv):break
        else:kept.append(f);finishes.append(part.finishes[idx])
    part.faces=kept;part.finishes=finishes

def design():
    gear()
    chassis()
    # Recess the fixed front deck to leave daylight between the deck and bucket.
    for p in body.verts:
        p.y+=.09*max(0,min(1,(-p.y-.28)/.65))
    hopper()
    collector()
    accessories()
    ore_heap()
    for p in (body,wheels,binpart,scoop):prune_hidden(p)
    return [body,wheels,binpart,load,scoop]

def stamp_image():
    w,h=1024,1024
    data=array('f',[0])*(w*h*4)
    families=["Body","Bin","Scoop"]
    def uv(name,plane,u,z):
        return ((0.5*(u+1.36)/2.72 if plane=='side' else .5+.5*(u+.70)/1.4),
                (families.index(name)+z/1.34)/3)
    def weld_mask(name,plane,u0,z0,u1,z1):
        a,b=uv(name,plane,u0,z0);c,d=uv(name,plane,u1,z1)
        dx,dy=(c-a)*w,(d-b)*h;length=math.hypot(dx,dy)
        nx,ny=-dy/length,dx/length
        for step in range(int(length*3)+1):
            t=step/max(1,int(length*3))
            x=a*w+dx*t;y=b*h+dy*t
            ripple=.68+.32*math.cos(t*length*2.25)
            for k in range(-6,7):
                dist=k*.48
                i,j=round(x+nx*dist),round(y+ny*dist)
                if 0<=i<w and 0<=j<h:
                    off=4*(j*w+i)
                    data[off+1]=max(data[off+1],.87*math.exp(-.52*dist**2))
                    data[off+2]=max(data[off+2],ripple*math.exp(-2.3*(dist-.65)**2))
    weld_mask('Bin','side',-.055,.792,1.060,.792)
    weld_mask('Bin','front',-.433,.827,.433,.827)
    weld_mask('Bin','front',-.429,1.055,.429,1.055)
    for u in [-.103,.171,.477,.782,1.076]:
        weld_mask('Bin','side',u+.043,.804,u+.017,1.054)
    for name,plane,u,z,length,width in stamps:
        for factor,shift in [(1,0),(.56,.48)]:
            px,py=uv(name,plane,u+width*shift,z)
            rx=width*w*(.5/2.72 if plane=='side' else .5/1.4)
            ry=length*factor*h/4.02
            x,y=px*w,py*h
            phase=rng.uniform(0,6.28)
            for j in range(max(0,int(y-ry)-1),min(h,int(y)+2)):
                t=max(0,(y-j)/ry)
                if t>1: continue
                center=x+rx*(.30*math.sin(t*6+phase)+.43*t)
                radius=max(.5,rx*(1.11-.77*t))
                for i in range(max(0,int(center-2.5*radius)),min(w,int(center+2.5*radius)+1)):
                    a=math.exp(-1.55*((i-center)/radius)**2)*(1-t)**.57*factor
                    k=4*(j*w+i)
                    data[k]=max(data[k],a)
    image=bpy.data.images.new("Temporary oxide projections",width=w,height=h,alpha=False,float_buffer=True)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(data)
    image.update()
    return image,uv

def source_mesh(parts, project):
    verts=[]; faces=[]; finishes=[]; part_ids=[]
    for part in parts:
        offset=len(verts)
        verts.extend(part.verts)
        faces.extend([tuple(i+offset for i in face) for face in part.faces])
        finishes.extend(part.finishes)
        part_ids.extend([part.name]*len(part.faces))
    mesh=bpy.data.meshes.new("Workshop assembly")
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new("Atlas bake",mesh)
    bpy.context.collection.objects.link(obj)
    for m in materials: mesh.materials.append(m)
    uv=mesh.uv_layers.new(name="Atlas")
    pigment=mesh.color_attributes.new("Workshop paint",'FLOAT_COLOR','CORNER')
    edges=mesh.color_attributes.new("Edge distances",'FLOAT_COLOR','CORNER')
    stains=mesh.attributes.new("Runoff projection",'FLOAT_VECTOR','CORNER')
    pigments={h:(*color(h),1.) for m,h in set(finishes)}
    edge_data=array('f'); color_data=array('f'); stamp_data=array('f'); pilot_data=array('f')
    for face,(mat,h),part in zip(mesh.polygons,finishes,part_ids):
        face.material_index=NAMES.index(mat)
        points=[verts[i] for i in face.vertices]
        # Two orthogonal distances in the tangent plane of each stamped plate.
        segments=[b-a for a,b in zip(points,points[1:]+points[:1])]
        u=max(segments,key=lambda v:v.length_squared).normalized()
        v=face.normal.cross(u).normalized()
        xs=[p.dot(u) for p in points]; ys=[p.dot(v) for p in points]
        x0,x1=min(xs),max(xs); y0,y1=min(ys),max(ys)
        plane=None
        if part in ('Body','Bin','Scoop') and abs(face.normal.z)<.69 and mat in ('Paint','TeamColor','Metal'):
            if abs(face.normal.x)>.70 and face.normal.x*face.center.x>.32: plane='side'
            elif face.normal.y<-.70: plane='front'
        saddle=(part=='Bin' and mat=='TeamColor' and face.normal.z>.70 and len(points)==4)
        if saddle:
            lengths=[(points[1]-points[0]).length,(points[2]-points[3]).length]
            widths=[(points[3]-points[0]).length,(points[2]-points[1]).length]
            local=[(0,-.5*widths[0],lengths[0]),(lengths[0],-.5*widths[1],0),
                   (lengths[1],.5*widths[1],0),(0,.5*widths[0],lengths[1])]
        else:local=[(1,1,1)]*len(points)
        for k,(x,y,p) in enumerate(zip(xs,ys,points)):
            pilot_data.extend(local[k])
            color_data.extend(pigments[h])
            if mat in ('Paint','TeamColor','Metal') and min(x1-x0,y1-y0)>.014:
                edge_data.extend((x-x0,x1-x,y-y0,y1-y))
            else:
                edge_data.extend((1,1,1,1))
            if plane:
                a,b=project(part,plane,p.y if plane=='side' else p.x,p.z)
                stamp_data.extend((a,b,0))
            else: stamp_data.extend((-.1,-.1,0))
    mesh.color_attributes["Workshop paint"].data.foreach_set("color",color_data)
    mesh.color_attributes["Edge distances"].data.foreach_set("color",edge_data)
    mesh.attributes["Runoff projection"].data.foreach_set("vector",stamp_data)
    pilots=mesh.attributes.new("Saddle fasteners",'FLOAT_VECTOR','CORNER')
    pilots.data.foreach_set("vector",pilot_data)
    flags=mesh.attributes.new("Scrape zones",'FLOAT','FACE')
    flags.data.foreach_set("value",array('f',(1 if p=='Scoop' and h in
        ('616153','58594e','4d5044','6a6a5b',WEAR) else .72 if p=='Bin' and h in
        ('514d3e','67675b','57564a','625947') else 0 for p,(m,h) in zip(part_ids,finishes))))
    mesh.update()
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(62),island_margin=.0018,
                             margin_method='FRACTION',area_weight=.25,scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    return obj

class Shader:
    def __init__(self,material):
        material.use_nodes=True
        self.tree=material.node_tree
        self.tree.nodes.clear()
        self.nodes=self.tree.nodes
    def node(self,kind):
        return self.nodes.new(kind)
    def assign(self,socket,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,socket)
        else: socket.default_value=value
    def math(self,op,a,b=0,clamp=False):
        n=self.node("ShaderNodeMath"); n.operation=op; n.use_clamp=clamp
        self.assign(n.inputs[0],a); self.assign(n.inputs[1],b)
        return n.outputs[0]
    def mix(self,a,b,t,operation='MIX'):
        n=self.node("ShaderNodeMixRGB"); n.blend_type=operation
        self.assign(n.inputs[0],t); self.assign(n.inputs[1],a); self.assign(n.inputs[2],b)
        return n.outputs[0]
    def noise(self,coord,scale,detail=2,rough=.60):
        n=self.node("ShaderNodeTexNoise")
        self.assign(n.inputs["Vector"],coord); n.inputs['Scale'].default_value=scale
        n.inputs["Detail"].default_value=detail; n.inputs["Roughness"].default_value=rough
        return n.outputs["Fac"]
    def attr(self,name):
        n=self.node("ShaderNodeAttribute"); n.attribute_name=name
        return n
    def separate(self,s):
        n=self.node('ShaderNodeSeparateXYZ'); self.assign(n.inputs[0],s)
        return n.outputs
    def remap(self,x,a,b,c,d):
        n=self.node("ShaderNodeMapRange"); n.clamp=True; n.interpolation_type='SMOOTHERSTEP'
        for sock,val in zip(n.inputs,[x,a,b,c,d]): self.assign(sock,val)
        return n.outputs[0]
    def tex(self,img):
        n=self.node("ShaderNodeTexImage"); n.image=img
        return n

def rgba(h):
    return (*color(h),1)

def finish_graph(mat,stamp):
    s=Shader(mat); m=s.math
    out=s.node("ShaderNodeOutputMaterial")
    emit=s.node("ShaderNodeEmission"); s.assign(out.inputs["Surface"],emit.outputs[0])
    geo=s.node("ShaderNodeNewGeometry"); pos=geo.outputs["Position"]
    z=s.separate(pos)['Z']; nz=s.separate(geo.outputs["True Normal"])['Z']
    coarse=s.noise(pos,7,3); flakes=s.noise(pos,48,3); grains=s.noise(pos,310,2)
    tint=s.attr("Workshop paint").outputs["Color"]
    # Old paint has a broad uneven pigment, finer grit, and a broken dark line
    # where its film has thinned on an exposed edge.
    value=m('ADD',.65,m('ADD',m('MULTIPLY',coarse,.39),m('MULTIPLY',grains,.32)))
    base=s.mix(tint,value,1,'MULTIPLY')
    glass=mat.name=="Glass"; ore=mat.name=="Ore"
    if ore:
        # Banded minerals share the heap's muted, weathered matrix.
        warp=s.node('ShaderNodeVectorMath'); warp.operation='MULTIPLY'
        s.assign(warp.inputs[0],pos); warp.inputs[1].default_value=(.65,1.2,3.5)
        veins=s.noise(warp.outputs[0],42,3,.67)
        base=s.mix(base,rgba('a79b78'),s.remap(veins,.48,.68,0,.42))
        base=s.mix(base,rgba('343a35'),s.remap(flakes,.52,.32,0,.45))
    elif not glass:
        top=s.remap(nz,.20,.96,0,.09 if mat.name in ('Paint','TeamColor') else .045)
        base=s.mix(base,rgba('827e65' if mat.name!='TeamColor' else '9b9a8e'),m('MULTIPLY',top,coarse))
        ed=s.attr("Edge distances"); rgb=s.separate(ed.outputs['Vector'])
        dist=m('MINIMUM',m('MINIMUM',rgb['X'],rgb['Y']),m('MINIMUM',rgb['Z'],ed.outputs['Alpha']))
        exposed=s.remap(dist,0,.009,.80,0)
        broken=s.remap(flakes,.32,.68,.18,.97)
        wear=m('MULTIPLY',exposed,broken)
        if mat.name in ('Paint','TeamColor'):
            # Patchy sun oxidation and fine settled grit on the broad panels.
            grime=m('MULTIPLY',s.remap(coarse,.40,.65,.12,.76),s.remap(flakes,.42,.64,0,.37))
            base=s.mix(base,rgba('514c3b'),grime)
            blooms=m('MULTIPLY',s.remap(coarse,.56,.33,0,.41),s.remap(grains,.40,.65,.05,.41))
            base=s.mix(base,rgba('8e896e'),blooms)
        base=s.mix(base,rgba('36382f'),wear)
        # Larger desiccated silt patches on the undercarriage, fine settle on ledges.
        low=s.remap(z,.10,.63,.47,.014)
        dirt=m('MULTIPLY',low,s.remap(flakes,.24,.75,.25,.89))
        base=s.mix(base,rgba('817459'),dirt)
        silt=m('MULTIPLY',s.remap(nz,.55,1,0,.12),s.remap(coarse,.23,.74,.06,1))
        base=s.mix(base,rgba('9b8c6c'),silt)
        stain=s.tex(stamp);stain.extension='CLIP'
        s.assign(stain.inputs['Vector'],s.attr("Runoff projection").outputs['Vector'])
        channels=s.separate(stain.outputs['Color'])
        oxide=m('MULTIPLY',channels['X'],s.remap(grains,.20,.72,.55,1))
        base=s.mix(base,rgba('70432a'),m('MULTIPLY',oxide,.86))
        base=s.mix(base,rgba('40392e'),m('MULTIPLY',channels['Y'],.71))
        base=s.mix(base,rgba('76715a'),m('MULTIPLY',channels['Z'],.72))
        scrape=s.attr("Scrape zones").outputs['Fac']
        grain_dir=s.node('ShaderNodeVectorMath');grain_dir.operation='MULTIPLY'
        s.assign(grain_dir.inputs[0],pos);grain_dir.inputs[1].default_value=(5.7,.51,.28)
        scratches=s.noise(grain_dir.outputs[0],72,2,.64)
        cuts=m('MULTIPLY',s.remap(scratches,.52,.68,0,.82),scrape)
        base=s.mix(base,rgba('43453e'),cuts)
        rubbed=m('MULTIPLY',s.remap(scratches,.48,.31,0,.68),scrape)
        base=s.mix(base,rgba('858579'),rubbed)
        if mat.name=='TeamColor':
            # Flush plugs retaining the replaceable rim armour. The groove,
            # plug and recess bake to the common atlas at their actual size.
            uvw=s.separate(s.attr('Saddle fasteners').outputs['Vector'])
            along=m('SUBTRACT',m('MINIMUM',uvw['X'],uvw['Z']),.027)
            dist=m('SQRT',m('ADD',m('MULTIPLY',along,along),m('MULTIPLY',uvw['Y'],uvw['Y'])))
            base=s.mix(base,rgba('34372f'),s.remap(dist,.007,.012,.96,0))
            base=s.mix(base,rgba('64665c'),s.remap(dist,.005,.007,.95,0))
            slot=m('MULTIPLY',s.remap(m('ABSOLUTE',along),.0006,.0025,.9,0),s.remap(dist,.004,.006,1,0))
            base=s.mix(base,rgba('31352f'),slot)
    else:
        base=s.mix(base,rgba('819087'),s.remap(coarse,.35,.73,0,.15))
    # Tight contact shadows stay subtle so moving parts remain usable in-game.
    ao=s.node("ShaderNodeAmbientOcclusion"); ao.samples=8
    ao.inputs['Distance'].default_value=.062
    ao_gain=m('ADD',.70,m('MULTIPLY',ao.outputs['AO'],.30))
    base=s.mix(base,ao_gain,1,'MULTIPLY')
    rough=m('ADD',ROUGH[NAMES.index(mat.name)]-.055,m('MULTIPLY',flakes,.11))
    packed=s.node('ShaderNodeCombineColor'); packed.mode='RGB'
    packed.inputs[0].default_value=1
    s.assign(packed.inputs[1],rough);packed.inputs[2].default_value=METALLIC[NAMES.index(mat.name)]
    target=s.node('ShaderNodeTexImage')
    return s,emit,target,base,packed.outputs[0]

def bake_master(obj,stamp,folder):
    scene=bpy.context.scene;scene.render.engine='CYCLES'
    scene.cycles.device='CPU';scene.cycles.samples=7
    scene.render.bake.use_clear=True;scene.render.bake.margin_type='EXTEND'
    graphs=[finish_graph(mat,stamp) for mat in materials]
    paths=[]
    for name,size,slot in [('Hull albedo',2048,3),('Surface roughness and metal',1024,4)]:
        img=bpy.data.images.new(name,width=size,height=size,alpha=False)
        img.colorspace_settings.name='sRGB' if slot==3 else 'Non-Color'
        for g in graphs:
            s,emit,target=g[:3]; s.assign(emit.inputs["Color"],g[slot])
            target.image=img
            s.nodes.active=target
        print("Baking",name,flush=True)
        bpy.ops.object.bake(type='EMIT',margin=3 if slot==3 else 2)
        path=os.path.join(folder,name+".jpg")
        scene.render.image_settings.file_format='JPEG'
        scene.render.image_settings.quality=85
        # Use raw storage for data channels. Blender's plain image save encodes
        # the colorspace of the datablock and bypasses the scene view transform.
        img.filepath_raw=path; img.file_format='JPEG'; img.save(quality=85)
        paths.append(path)
    results=[]
    for i,p in enumerate(paths):
        im=bpy.data.images.load(p,check_existing=False)
        im.colorspace_settings.name='sRGB' if i==0 else 'Non-Color'
        im.pack();results.append(im)
    return results

def game_materials(images):
    for i,mat in enumerate(materials):
        s=Shader(mat)
        bs=s.node('ShaderNodeBsdfPrincipled')
        out=s.node('ShaderNodeOutputMaterial');s.assign(out.inputs['Surface'],bs.outputs[0])
        mat.diffuse_color=rgba(STOCK[mat.name])
        bs.inputs['Roughness'].default_value=ROUGH[i]
        bs.inputs['Metallic'].default_value=METALLIC[i]
        bs.inputs['Base Color'].default_value=rgba(STOCK[mat.name])
        if images:
            diffuse=s.tex(images[0]); s.assign(bs.inputs['Base Color'],diffuse.outputs['Color'])
            rm=s.tex(images[1]); separate=s.node('ShaderNodeSeparateColor')
            s.assign(separate.inputs[0],rm.outputs['Color'])
            s.assign(bs.inputs['Roughness'],separate.outputs['Green'])
            s.assign(bs.inputs['Metallic'],separate.outputs['Blue'])

def rig(parts,master):
    objects={}
    root=bpy.data.objects.new('Harvester',None);bpy.context.collection.objects.link(root)
    root.empty_display_type='PLAIN_AXES';root.empty_display_size=.12
    cursor=0
    packed_uv=array('f',[0])*(len(master.data.loops)*2)
    master.data.uv_layers["Atlas"].uv.foreach_get('vector',packed_uv)
    for part in parts:
        mesh=bpy.data.meshes.new(part.name+' geometry')
        mesh.from_pydata([v-part.origin for v in part.verts],[],part.faces)
        mesh.update()
        obj=bpy.data.objects.new(part.name,mesh);bpy.context.collection.objects.link(obj)
        obj.parent=objects['Bin'] if part==load else root
        obj.location=part.origin-(binpart.origin if part==load else Vector((0,0,0)))
        objects[part.name]=obj
        mats=[m for m in NAMES if any(f[0]==m for f in part.finishes)]
        for mat in mats:mesh.materials.append(bpy.data.materials[mat])
        for face,(mat,_) in zip(mesh.polygons,part.finishes):
            face.material_index=mats.index(mat)
            if part==wheels: face.use_smooth=True
        if part==wheels: mesh.set_sharp_from_angle(angle=math.radians(33))
        uv=mesh.uv_layers.new(name='Atlas')
        count=len(mesh.loops)*2
        uv.uv.foreach_set('vector',packed_uv[cursor:cursor+count]);cursor+=count
    old_mesh=master.data
    bpy.data.objects.remove(master,do_unlink=True);bpy.data.meshes.remove(old_mesh)
    bpy.context.view_layer.update()
    return root,objects

def backdrop():
    # Preview-only caliche and sparse angular gravel, in the same scale as
    # the running gear. Their materials and meshes are created after export.
    scene=bpy.context.scene
    groundmat=bpy.data.materials.new("Preview ground")
    s=Shader(groundmat); bs=s.node('ShaderNodeBsdfPrincipled')
    out=s.node('ShaderNodeOutputMaterial');s.assign(out.inputs['Surface'],bs.outputs[0])
    geo=s.node('ShaderNodeNewGeometry');pos=geo.outputs['Position']
    broad=s.noise(pos,.92,5,.68);sand=s.noise(pos,24,4,.69);grain=s.noise(pos,410,2,.64)
    base=s.mix(rgba('897657'),rgba('c6b08a'),s.remap(broad,.23,.76,0,1))
    base=s.mix(base,s.math('ADD',.55,s.math('MULTIPLY',sand,.83)),1,'MULTIPLY')
    base=s.mix(base,s.math('ADD',.56,s.math('MULTIPLY',grain,.90)),1,'MULTIPLY')
    tex=s.node('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=8;tex.inputs['Detail'].default_value=4
    s.assign(tex.inputs['Vector'],pos)
    warp=s.node('ShaderNodeVectorMath');warp.operation='SCALE'
    s.assign(warp.inputs[0],tex.outputs['Color']);warp.inputs['Scale'].default_value=.078
    add=s.node('ShaderNodeVectorMath');add.operation='ADD'
    s.assign(add.inputs[0],pos);s.assign(add.inputs[1],warp.outputs[0])
    cracks=s.node('ShaderNodeTexVoronoi');cracks.feature='DISTANCE_TO_EDGE'
    s.assign(cracks.inputs['Vector'],add.outputs[0]);cracks.inputs['Scale'].default_value=5.6
    lines=s.math('MULTIPLY',s.remap(cracks.outputs['Distance'],.001,.017,.66,0),
                 s.remap(broad,.35,.59,0,.72))
    base=s.mix(base,rgba('5e503e'),lines)
    s.assign(bs.inputs['Base Color'],base);bs.inputs['Roughness'].default_value=.97
    height=s.math('SUBTRACT',s.math('ADD',s.math('MULTIPLY',sand,.56),s.math('MULTIPLY',grain,.35)),lines)
    bump=s.node('ShaderNodeBump');bump.inputs['Strength'].default_value=.25;bump.inputs['Distance'].default_value=.012
    s.assign(bump.inputs['Height'],height);s.assign(bs.inputs['Normal'],bump.outputs[0])
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.0015))
    ob=bpy.context.object;ob.name='Preview terrain';ob.data.materials.append(groundmat)

    gravel=Part('Preview gravel');palette=['82745b','9c8869','93826a','af9c7c','a59477']
    for _ in range(970):
        x,y=rng.uniform(-3.5,3.5),rng.uniform(-3.5,3.5)
        if abs(x)<.69 and abs(y)<1.32: continue
        size=.004+rng.random()**4*.031
        n=rng.choice((4,5,6,7)); phase=rng.random()*TAU;sy=rng.uniform(.64,1.2)
        hue=rng.choice(palette)
        rr=[rng.uniform(.66,1.15) for _ in range(n)]
        rings=[]
        for scale,z in [(1,-.003),(.64,size*.50)]:
            rings.append([(x+scale*size*r*math.cos(phase+i*TAU/n),
                           y+scale*size*sy*r*math.sin(phase+i*TAU/n),
                           z+rng.uniform(-.04,.11)*size) for i,r in enumerate(rr)])
        loft(gravel,rings,'Paint',hue)
    mesh=bpy.data.meshes.new('Ground gravel');mesh.from_pydata(gravel.verts,[],gravel.faces);mesh.update()
    ob=bpy.data.objects.new('Preview gravel',mesh);bpy.context.collection.objects.link(ob)
    for h in palette:
        mat=bpy.data.materials.new('Ground stone '+h);mat.diffuse_color=rgba(h);mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=rgba(h)
        bs.inputs['Roughness'].default_value=.96;mesh.materials.append(mat)
    for face,(_,h) in zip(mesh.polygons,gravel.finishes):face.material_index=palette.index(h)

    # Sparse dry grass for scale at the edge of the frame.
    grass=Part('Dry grass')
    for x,y,scale in [(-1.23,-.60,.83),(-1.45,.69,.61),(-.28,1.83,.68),
                      (1.40,.65,.78),(.63,-1.87,.90),(1.55,-1.21,.71)]:
        for _ in range(rng.randrange(18,29)):
            a=rng.uniform(0,TAU);d=rng.uniform(.011,.095)*scale;h=rng.uniform(.039,.117)*scale
            w=rng.uniform(.0017,.0041)*scale
            cx=x+rng.uniform(-.023,.023)*scale;cy=y+rng.uniform(-.023,.023)*scale
            ox,oy=math.cos(a),math.sin(a);wx,wy=-oy*w,ox*w
            mid=(cx+ox*d*.31,cy+oy*d*.31,h*.76)
            grass.piece([(cx-wx,cy-wy,0),(cx+wx,cy+wy,0),
                         (mid[0]+.63*wx,mid[1]+.63*wy,mid[2]),
                         (cx+ox*d,cy+oy*d,h),(mid[0]-.63*wx,mid[1]-.63*wy,mid[2])],
                        [(0,1,2,4),(2,3,4)],"Paint",rng.choice(['74694a','938158','a68e5c']))
    mesh=bpy.data.meshes.new('Preview grass');mesh.from_pydata(grass.verts,[],grass.faces)
    grassob=bpy.data.objects.new('Preview grass',mesh);bpy.context.collection.objects.link(grassob)
    for h in ['74694a','938158','a68e5c']:
        mat=bpy.data.materials.new('Dry grass '+h);mat.diffuse_color=rgba(h);mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=rgba(h)
        bs.inputs['Roughness'].default_value=.88;mesh.materials.append(mat)
    for f,(_,h) in zip(mesh.polygons,grass.finishes):
        f.material_index=['74694a','938158','a68e5c'].index(h)

def preview(objects):
    backdrop();scene=bpy.context.scene;scene.render.engine='CYCLES'
    scene.cycles.device='CPU';scene.cycles.samples=48;scene.cycles.use_denoising=True
    scene.cycles.max_bounces=5
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value=(.79,.85,.94,1);bg.inputs['Strength'].default_value=.58
    light=bpy.data.lights.new('High desert sun','SUN'); light.energy=3.40
    light.angle=math.radians(2.1);light.color=(1,.93,.81)
    sun=bpy.data.objects.new(light.name,light);bpy.context.collection.objects.link(sun)
    sun.rotation_euler=Vector((.31,1.01,-1.75)).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('Inspection camera');cam.type='ORTHO'
    camera=bpy.data.objects.new(cam.name,cam);bpy.context.collection.objects.link(camera)
    elev,az=map(math.radians,(50,49))
    sight=Vector((math.cos(elev)*math.sin(az),-math.cos(elev)*math.cos(az),math.sin(elev)))
    rot=(-sight).to_track_quat('-Z','Y')
    camera.rotation_euler=rot.to_euler()
    right=rot@Vector((1,0,0));up=rot@Vector((0,1,0))
    points=[o.matrix_world@v.co for o in objects.values() for v in o.data.vertices]
    xs=[v.dot(right) for v in points];ys=[v.dot(up) for v in points]
    target=right*((max(xs)+min(xs))*.5)+up*((max(ys)+min(ys))*.5)
    camera.location=target+sight*8;scene.camera=camera
    scene.render.resolution_x=1440;scene.render.resolution_y=1152
    scene.render.resolution_percentage=100
    cam.ortho_scale=max((max(xs)-min(xs))*1.17,(max(ys)-min(ys))*1.25*1.17)
    scene.view_settings.view_transform='AgX'
    scene.view_settings.exposure=.15
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=os.path.join(HERE,'preview.png')
    bpy.ops.render.render(write_still=True)

def inspect_glb():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    objects=list(bpy.context.scene.objects)
    points=[o.matrix_world@v.co for o in objects if o.type=='MESH' for v in o.data.vertices]
    low=[min(p[i] for p in points) for i in range(3)]
    high=[max(p[i] for p in points) for i in range(3)]
    counts={}
    for o in objects:
        if o.type=='MESH':
            o.data.calc_loop_triangles();counts[o.name]=len(o.data.loop_triangles)
    with open(GLB,'rb') as f:
        magic,version,total,length,kind=struct.unpack('<4sIIII',f.read(20))
        assert magic==b'glTF' and version==2 and kind==0x4E4F534A
        doc=json.loads(f.read(length))
    mats=sorted(m['name'] for m in doc['materials'])
    links={o.name:(o.parent.name if o.parent else None) for o in objects}
    origins={o.name:list(o.matrix_world.translation) for o in objects}
    images=[(im.get('name'),im.get('mimeType')) for im in doc.get('images',[])]
    scene=bpy.context.scene;dg=bpy.context.evaluated_depsgraph_get()
    cover=Counter()
    for i in range(136):
        for j in range(260):
            hit,_,_,index,obj,_=scene.ray_cast(dg,Vector((-.675+i*.01,-1.295+j*.01,2)),Vector((0,0,-1)))
            if hit:cover[obj.material_slots[obj.data.polygons[index].material_index].name]+=1
    team_fraction=cover['TeamColor']/sum(cover.values())
    result={'team_top_fraction':team_fraction,'triangles':sum(counts.values()),'per_mesh':counts,'minimum':low,'maximum':high,
            'size':[b-a for a,b in zip(low,high)],'hierarchy':links,'materials':mats,
            'world_origins':origins,'file_bytes':os.path.getsize(GLB),'embedded_images':images}
    print("FRESH BLENDER RE-IMPORT\n"+json.dumps(result,indent=2),flush=True)
    assert 10000<=result['triangles']<=18000 and total==result['file_bytes']<3000000
    assert links=={'Harvester':None,'Bin':'Harvester','Body':'Harvester','Load':'Bin','Wheels':'Harvester','Scoop':'Harvester'}
    assert set(mats)==set(NAMES)
    assert .15<=team_fraction<=.20
    bpy.context.view_layer.update()
    assert max(abs(a-b) for a,b in zip(low,[-.679,-1.30,0]))<.01
    assert abs(high[1]-1.3)<.001 and 1.15<=high[2]<=1.30
    assert (Vector(origins['Bin'])-binpart.origin).length<.00001
    assert (Vector(origins['Scoop'])-scoop.origin).length<.00001
    assert Vector(origins['Harvester']).length<.000001
    for key in ('cameras','animations','skins'): assert not doc.get(key)
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    if images:
        assert len(images)==2 and all(im.get('mimeType')=='image/jpeg' and 'bufferView' in im for im in doc['images'])
        assert all('TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
                   for mesh in doc['meshes'] for prim in mesh['primitives'])
        sizes={tuple(im.size) for im in bpy.data.images if im.type=='IMAGE' and im.packed_file}
        assert {(2048,2048),(1024,1024)}.issubset(sizes)
        for channel in ('baseColorTexture', 'metallicRoughnessTexture'):
            refs=[doc['textures'][m['pbrMetallicRoughness'][channel]['index']] for m in doc['materials']]
            assert len({(r['source'],r['sampler']) for r in refs})==1
    # Exercise the gameplay controls on the imported nodes. An empty-bay ray
    # must reach the liner, and the same load point must rise with the bin.
    ore=bpy.data.objects['Load']; bin_ob=bpy.data.objects['Bin']
    probe=Vector((0,.54,2)); down=Vector((0,0,-1))
    hit,_,_,_,obj,_=scene.ray_cast(dg,probe,down)
    assert hit and obj.name=='Load'
    ore.hide_viewport=True; bpy.context.view_layer.update()
    hit,floor,_,_,obj,_=scene.ray_cast(bpy.context.evaluated_depsgraph_get(),probe,down)
    assert hit and obj.name=='Bin' and abs(floor.z-.638)<.002
    ore.hide_viewport=False; bpy.context.view_layer.update()
    sample=ore.data.vertices[0].co.copy()
    oldpos=ore.matrix_world@sample
    local=bin_ob.matrix_world.inverted()@oldpos
    pivot=bin_ob.matrix_world.translation.copy()
    bin_ob.rotation_mode='XYZ'; bin_ob.rotation_euler.x=math.radians(-25)
    bpy.context.view_layer.update()
    assert (bin_ob.matrix_world.translation-pivot).length<.00001
    assert (bin_ob.matrix_world@local-ore.matrix_world@sample).length<.00001
    assert (ore.matrix_world@sample).z>oldpos.z+.08
    bin_ob.rotation_euler.x=0; bpy.context.view_layer.update()
    print('Articulation verified. Hiding Load exposes the floor; tipping Bin carries Load.',flush=True)
    w,l,h=result['size']; tri=result['triangles']; size=result['file_bytes']
    textures=('One shared UV layout. Embedded 2048 × 2048 base colour and 1024 × 1024 roughness/metallic JPEGs, quality 85. '
              'Both images are shared by all six materials.' if images else 'The texture bake failed. The export uses flat PBR colours.')
    lines=['# Soviet Ore Carrier','',
           'An original, unarmed tracked ore hauler. The front scoop feeds a rear-tipping armoured hopper.','',
           '## Verified GLB','',
           f'- {tri:,} triangles after a fresh Blender {bpy.app.version_string} import.',
           f'- {l:.4f} tiles long × {w:.4f} wide × {h:.4f} high.',
           f'- {size:,} bytes ({size/1048576:.2f} MiB).',
           '- The root is at the ground-centred footprint origin. The collector faces glTF +Z (Blender −Y).',
           f'- Blender world-space bounds run from ({low[0]:.4f}, {low[1]:.4f}, {low[2]:.4f}) to ({high[0]:.4f}, {high[1]:.4f}, {high[2]:.4f}).','',
           '## Assembly','','| Object | Parent | Triangles | Function |','|---|---|---:|---|']
    functions={'Harvester':'Ground pivot','Body':'Chassis, cab, engine, lights and hydraulic hardware',
               'Wheels':'Two tracks, six road wheels per side, idlers and drive sprockets',
               'Bin':'Armoured hopper, hinge at Blender (0, 1.065, 0.565)',
               'Load':'Toggle visibility to empty the hopper',
               'Scoop':'Collector with cutting teeth, hinge at Blender (0, −0.710, 0.396)'}
    for name in ('Harvester','Body','Wheels','Bin','Load','Scoop'):
        lines.append(f'| `{name}` | {links[name] or "—"} | {counts.get(name,0):,} | {functions[name]} |')
    lines+=['','## Finishes','',', '.join('`'+m+'`' for m in NAMES)+'.',
            '','The neutral-grey cab plating, hopper shoulders and side inserts use `TeamColor`. Multiply their base colour by the team tint in the game shader.',
            '',f'A vertical ray grid over the imported model measured {team_fraction*100:.1f}% team-colour coverage of the visible top area.',
            '',textures,'','The re-import check also hid the load to expose the hopper floor and tipped the bin 25° to verify that it carries the load about the rear hinge.',
            '','## Rebuild','',
            '`/opt/homebrew/bin/blender -b --factory-startup --python build_harvester.py`','',
            'The script builds and bakes the vehicle, exports the GLB, renders the 50° front three-quarter preview, and validates the exported file in a second Blender process.',
            '',('All requested deliverables were produced.' if images else 'Limitation: the baked texture set is unavailable.'),'']
    Path(HERE,'NOTES.md').write_text('\n'.join(lines))

def main():
    global materials
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    if not scene.world: scene.world=bpy.data.worlds.new('Desert daylight')
    materials=[bpy.data.materials.new(m) for m in NAMES]
    parts=design()
    print("Design triangles",[(p.name,sum(len(f)-2 for f in p.faces)) for p in parts],flush=True)
    with tempfile.TemporaryDirectory(prefix='.harvester_bake_',dir=HERE) as folder:
        stamp,project=stamp_image()
        master=source_mesh(parts,project)
        try:
            images=bake_master(master,stamp,folder)
        except RuntimeError as exc:
            print("Texture bake failed:",exc,flush=True);images=[]
        game_materials(images)
        root,objects=rig(parts,master)
        for o in [root,*objects.values()]:o.select_set(True)
        bpy.context.view_layer.objects.active=root
        bpy.ops.export_scene.gltf(filepath=GLB,export_format='GLB',use_selection=True,export_yup=True,
            export_apply=True,export_materials='EXPORT',export_texcoords=True,export_normals=True,
            export_vertex_color='NONE',export_image_format='JPEG',export_jpeg_quality=85,
            export_animations=False,export_cameras=False,export_lights=False)
        preview(objects)
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',os.path.abspath(__file__),'--','--verify'],check=True,cwd=HERE)

if __name__=='__main__':
    if '--verify' in sys.argv: inspect_glb()
    else: main()
