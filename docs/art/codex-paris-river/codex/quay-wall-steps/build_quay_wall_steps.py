"""Seine kit / quay-wall-steps. Run in Blender 5.3.1 with --factory-startup.
Geometry uses (x, distance towards water, height). Only the mesh writer flips Y.
The atlas is a deterministic, direct bake of surface coordinates into sRGB texels.
"""
import bpy
import math
import os
import json
import struct
import random
import subprocess
from array import array
from mathutils import Vector
from math import sqrt, sin, cos, floor, pi, hypot

HERE = os.path.abspath(os.path.dirname(__file__))
GLB = os.path.join(HERE, "quay-wall-steps.glb")
NOTES = os.path.join(HERE, "NOTES.md")
NAME = "Paris_QuayWallSteps"
N, GUTTER = 1024, 4
W, BACK, FRONT = .715, .08, .44
SPLIT, OUT = .245, .432
DOOR = (-.61, -.243)
WATER = -5.25
# Each run includes the last drop to its receiving landing.
FLIGHTS = ((-.393, .510, -.28, -1.84, SPLIT, OUT, 12),
           (.510, -.510, -1.84, -3.40, BACK, SPLIT, 12),
           (-.510, .430, -3.40, -5.00, SPLIT, OUT, 12))

charts = []
faces = {"Stone": [], "Iron": []}


class Chart:
    def __init__(self, tag, urange, vrange, paint):
        self.tag, self.u, self.v, self.paint = tag, urange, vrange, paint
        self.w, self.h = urange[1]-urange[0], vrange[1]-vrange[0]
        charts.append(self)

    def map(self, axes=(0, 2), material="Stone"):
        if callable(axes):
            return self, axes, material
        return self, lambda p: (p[axes[0]], p[axes[1]]), material

    def uv(self, a, b):
        u, v = (a-self.u[0])/self.w, (b-self.v[0])/self.h
        assert -.00001 <= u <= 1.00001 and -.00001 <= v <= 1.00001, (self.tag, a, b)
        if self.turn:
            u, v = v, 1-u
        return ((self.x+GUTTER+u*self.nx)/N, (self.y+GUTTER+v*self.ny)/N)


def face(points, normal, skin):
    # Winding has to be reversed because the modelling frame is left handed.
    chart, projection, material = skin
    pts = [tuple(round(c, 7) for c in p) for p in points]
    a = Vector(pts[0])
    area = sum(((Vector(p)-a).cross(Vector(q)-a)
                for p,q in zip(pts[1:], pts[2:])), Vector())
    dot = area.dot(Vector(normal))
    assert abs(dot) > 1.e-11, (points, normal)
    if dot > 0:
        pts.reverse()
    target = "Iron" if material == "Iron" else "Stone"
    faces[target].append((pts, chart, [projection(p) for p in pts], material))


def panel(axis, level, ur, vr, sign, skin):
    pts = []
    for u, v in ((ur[0], vr[0]), (ur[1], vr[0]), (ur[1], vr[1]), (ur[0], vr[1])):
        p = [u, v]
        p.insert(axis, level)
        pts.append(tuple(p))
    n = [0, 0, 0]
    n[axis] = sign
    face(pts, n, skin)


def along_x(xr, section, skins, end_skin):
    # Counterclockwise section in the depth-height plane.
    l, r = xr
    for i, (p, q) in enumerate(zip(section, section[1:]+section[:1])):
        if skins[i]:
            face([(l,*p), (r,*p), (r,*q), (l,*q)],
                 (0, q[1]-p[1], p[0]-q[0]), skins[i])
    for x, s in ((l, -1), (r, 1)):
        face([(x,*p) for p in section], (s,0,0), end_skin)


def masonry():
    # Back, party walls and bed closure reuse one running-bond field. The
    # visible surfaces have dedicated charts except for the two matching ends.
    party = Chart("bond", (0,1), (-5.6,0), lambda u,h: ashlar(u,h,"party"))
    for a in (-1,0):
        panel(1, -.5, (a,a+1), (-5.6,-.075), -1,
              party.map(lambda p: (p[0]-a,p[2])))
        panel(2, -5.60, (a,a+1), (-.5,.44), -1,
              party.map(lambda p: (p[0]-a,p[1]-2)))
    for side in (-1,1):
        panel(0, side, (-.5,.44), (-5.60,-.075), side,
              party.map(lambda p: (.44-p[1],p[2])))
        panel(0, side, (.18,.44), (-.075,0), side,
              party.map(lambda p: (.44-p[1],p[2])))

    # Wrap through the seam, putting x=+1 and -1 on the same line of texels.
    pier = Chart("piers", (W,2-W), (-5.60,0),
                 lambda x,h: ashlar(x if x<=1 else x-2,h,"pier"))
    inner = Chart("court", (-W,W), (-5.0,-.28), lambda x,h: ashlar(x,h,"inner"))
    head = Chart("lintel", (-W,W), (-.35,0), lambda x,h: ashlar(x,h,"head"))
    toe = Chart("sill", (-W,W), (-5.6,-5), lambda x,h: ashlar(x,h,"toe"))
    panel(1, BACK, (-W,W), (-5,-.35), 1, inner.map())
    panel(1, BACK, (-W,-.393), (-.35,-.28), 1, inner.map())
    panel(1, FRONT, (-W,W), (-5.6,-5), 1, toe.map())

    # Two small real arris losses. Their widest cuts stay inside the end buffers.
    for s, hc in ((-1,-1.04), (1,-2.46)):
        jamb = Chart("reveal", (BACK,FRONT), (-5,-.28),
                     lambda d,h,s=s: ashlar(d,h,"return",s))
        stone = pier.map(lambda p: (p[0]+(2 if s<0 else 0),p[2]))
        reveal = jamb.map((1,2))
        top = -.28 if s<0 else -.35
        levels = [(-5.60,0,0), (-5,0,0), (hc-.085,0,0),
                  (hc-.014,.021,.031), (hc+.019,.030,.019),
                  (hc+.069,0,0), (top,0,0), (0,0,0)]
        for (h0,a0,b0),(h1,a1,b1) in zip(levels,levels[1:]):
            p = (s*(W+a0),FRONT,h0)
            q = (s*(W+a1),FRONT,h1)
            face([(s,FRONT,h0),p,q,(s,FRONT,h1)], (0,1,0), stone)
            if h0 >= -5 and h1 <= top:
                r = (s*W,FRONT-b0,h0)
                t = (s*W,FRONT-b1,h1)
                face([(s*W,BACK,h0),r,t,(s*W,BACK,h1)], (-s,0,0), reveal)
                if a0 or a1:
                    chip = [p,r,t,q] if a0 and a1 else ([p,t,q] if a1 else [p,r,t])
                    face(chip, (-s,1,0), stone_chip.map(lambda v:(v[1],v[2]-hc)))

    # Solid pavement slab, the top of the threshold and two short entry drops.
    flags = Chart("flags",(-1,1),(-.5,.18),pavement)
    face([(-1,-.5,0),(1,-.5,0),(1,.18,0),(DOOR[1],.18,0),
          (DOOR[1],.10,0),(DOOR[0],.10,0),(DOOR[0],.18,0),(-1,.18,0)],
         (0,0,1),flags.map((0,1),"Paving"))
    fascia = Chart("flag edges",(-1,1),(-.075,0),flag_edge)
    panel(1,-.5,(-1,1),(-.075,0),-1,fascia.map((0,2),"Paving"))
    for s in (-1,1):
        panel(0,s,(-.5,.18),(-.075,0), s,fascia.map((1,2),"Paving"))

    # Short landing at the threshold extends over the top stringer.
    for a,b in ((-W,DOOR[0]),(DOOR[1],W)):
        panel(1,FRONT,(a,b),(-.35 if b>0 else -.28,0),1,head.map())
    ceiling = Chart("soffit",(-W,W),(BACK,FRONT),lintel_bottom)
    panel(2,-.35,(DOOR[1],W),(BACK,FRONT),-1,ceiling.map((0,1)))
    panel(2,-.28,(-W,-.393),(BACK,.18),-1,ceiling.map((0,1)))
    panel(0,-.393,(BACK,.18),(-.35,-.28),-1,
          head.map(lambda p: (p[1],p[2])))
    panel(1,FRONT,(-W,DOOR[0]),(-.35,-.28),-1,head.map())
    cheek = Chart("cheek",(.08,.44),(-.35,0),lambda d,h: ashlar(d,h,"head"))
    panel(0, DOOR[0],(.10,.44),(-.28,0),1,cheek.map((1,2)))
    panel(0, DOOR[1],(.10,.44),(-.35,0),-1,cheek.map((1,2)))
    # The short nib prevents a gap behind the first step.
    panel(1,SPLIT,(-.393,DOOR[1]),(-.35,-.28),1,head.map())
    panel(2,-.35,(-.393,DOOR[1]),(BACK,SPLIT),-1,ceiling.map((0,1)))
    threshold = Chart("doorstep",DOOR,(0,.36),doorstep)
    panel(1,.10,DOOR,(-.14,0),1,threshold.map(lambda p:(p[0], -p[2])))
    panel(2,-.14,DOOR,(.10,.18),1,threshold.map(lambda p:(p[0], p[1]+.04)))
    panel(1,.18,DOOR,(-.28,-.14),1,threshold.map(lambda p:(p[0], .08-p[2])))
    panel(2,-.28,(-.393,DOOR[1]),(.18,SPLIT),1,threshold.map(lambda p:(p[0],p[1]+.11)))

    # Landing at the river. A proud, shallow lip carries the iron tie plate.
    apron = Chart("apron",(-W,W),(BACK,.458),quay_floor)
    panel(2,-5,(-W,W),(BACK,FRONT),1,apron.map((0,1)))
    lip = [(.44,-5.095),(.458,-5.076),(.458,-5.01),(.449,-5),(.44,-5)]
    along_x((.405,W),lip,[toe.map(),toe.map(),toe.map(),apron.map((0,1)),None],
            toe.map(lambda p:(p[1],p[2])))


def parapet():
    # Square door piers, a thin projecting coping and the rounded cordon.
    wall = Chart("parapet",(-1,1),(0,.24),breast)
    section = Chart("crosscut",(.145,.50),(-.35,.30),crosscut)
    for xr in [(-1,-.74),(-.113,1)]:
        for d,n in ((.18,-1),(.44,1)):
            panel(1,d,xr,(0,.24),n,wall.map())
        for depths,offset in [((.44,.50),.26),((.15,.18),.15)]:
            panel(2,.24,xr,depths,-1,wall.map(lambda p:(p[0],p[1]-offset)))
        x = -1 if xr[0]<-.5 else 1
        panel(0,x,(.18,.44),(0,.24),x,section.map((1,2)))

    def course(tag, profile, pieces):
        lengths = [0]
        for (d,h),(e,j) in zip(profile,profile[1:]):
            lengths.append(lengths[-1]+hypot(d-e,h-j))
        atlas = Chart(tag,(-1,1),(0,lengths[-1]),
                      lambda u,v: moulding(u,v,tag,lengths))
        for a,b in pieces:
            breaks = [(a,0,0),(b,0,0)]
            if tag=="coping" and b==1:
                breaks[1:1] = [(.234,0,0),(.262,.025,.014),(.305,.042,.031),
                               (.332,.014,.012),(.35,0,0)]
            # Small lost wedge on the river edge of the centre cap.
            def at(item,k):
                x,c,z = item
                d,h = profile[k]
                if k in (1,2):
                    d -= c
                    h -= z
                return (x,d,h)
            for k in range(len(profile)-1):
                p,q = profile[k:k+2]
                norm = (0,q[1]-p[1],p[0]-q[0])
                if tag=="coping" and k not in (0,1,2):
                    strips = [breaks[0],breaks[-1]]
                else:
                    strips = breaks
                for i,j in zip(strips,strips[1:]):
                    pts = [at(i,k),at(j,k),at(j,k+1),at(i,k+1)]
                    def unroll(p):
                        corner = pts[0 if p[0]==i[0] else 1]
                        v = lengths[k] if math.dist(p,corner)<1.e-6 else lengths[k+1]
                        return p[0],v
                    face(pts,norm,atlas.map(unroll))
            for x,s in ((a,-1),(b,1)):
                face([(x,*p) for p in profile],(s,0,0),section.map((1,2)))

    course("cordon",[(.44,-.35),(.464,-.35),(.487,-.338),(.50,-.311),
                     (.50,-.279),(.483,-.259),(.468,-.25),(.44,-.25)],
           [(-1,DOOR[0]),(DOOR[1],1)])
    # Runs from underside at the front back around to the rear underside.
    course("coping",[(.50,.24),(.50,.29),(.490,.30),(.16,.30),(.15,.29),(.15,.24)],
           [(-1,-.74),(-.113,1)])
    post = Chart("post",(-.18,.18),(0,.30),post_stone)
    crown = Chart("crown",(-.075,.075),(-.18,.18),post_cap)
    for x in (-.675,-.178):
        rings = []
        for rx,ry,h in [(.065,.157,0),(.065,.157,.054),(.065,.148,.065),
                        (.065,.148,.228),(.072,.167,.241),(.072,.167,.287),
                        (.062,.157,.30)]:
            rings.append([(x+i*rx,.312+j*ry,h) for i,j in
                          [(-1,-1),(1,-1),(1,1),(-1,1)]])
        for lo,hi in zip(rings,rings[1:]):
            for i,n in enumerate(((0,-1,0),(1,0,0),(0,1,0),(-1,0,0))):
                j=(i+1)%4
                face([lo[i],lo[j],hi[j],hi[i]],n,
                     post.map(lambda p:(p[0]-x if i%2==0 else p[1]-.312,p[2])))
        face(rings[-1],(0,0,1),crown.map(lambda p:(p[0]-x,p[1]-.312)))


def stairs():
    # Sawtooth outline with a continuous straight soffit. Front and rear
    # webs are each triangulated once from their single outline polygon.
    for index,(a,b,h0,h1,inside,outside,n) in enumerate(FLIGHTS):
        dx, dz = (b-a)/(n-1), (h0-h1)/n
        step, span = abs(dx), outside-inside
        run = step*(n-1)
        depth = .087
        length = hypot(run,dz*(n-1))
        line = (h1+dz-h0)/run
        cosine = run/length
        web = Chart("web",(-.10,length+.01),(0,(depth+dz)*cosine+.001),
                    lambda u,v,i=index: stringer(u,v,i))
        tread = Chart("steps",(0,span),(0,run+dz*n),
                      lambda u,v,i=index: steps(u,v,i))
        below = Chart("under",(0,span),(0,length),
                      lambda u,v,i=index: underside(u,v,i))
        path = []
        for k in range(n-1):
            x,y = a+k*dx,a+(k+1)*dx
            h = h0-(k+1)*dz
            path += [(x,h),(y,h)]
            t0 = k*(step+dz)
            if k:  # the first riser is the exposed end of the landing
                panel(0,x,(inside,outside),(h,h+dz),1 if dx>0 else -1,
                      tread.map(lambda p:(p[1]-inside,t0+h+dz-p[2])))
            panel(2,h,(x,y),(inside,outside),1,
                  tread.map(lambda p:(p[1]-inside,t0+dz+abs(p[0]-x))))
        panel(0,b,(inside,outside),(h1,h1+dz),1 if dx>0 else -1,
              tread.map(lambda p:(p[1]-inside,run+n*dz+h1-p[2])))
        path.extend([(b,h1-depth),(a,h0-dz-depth)])
        def web_uv(p):
            dist = abs(p[0]-a)
            rel = p[2]-(h0-dz-depth)
            return ((dist+rel*line)*cosine,(rel-line*dist)*cosine)
        for d,normal in ((inside,-1),(outside,1)):
            face([(x,d,h) for x,h in path],(0,normal,0),web.map(web_uv))
        face([(a,inside,h0-dz-depth),(a,outside,h0-dz-depth),
              (b,outside,h1-depth),(b,inside,h1-depth)],(0,0,-1),
             below.map(lambda p:(p[1]-inside,abs(p[0]-a)/cosine)))

    # Projecting stone turn platforms with a sloping corbel beneath.
    for i,(a,b,h) in enumerate([(-W,-.393,-.28),(.510,W,-1.84),(-W,-.510,-3.40)]):
        d0 = BACK if i else .18
        slab = Chart("turn",(a,b),(d0,FRONT),lambda x,d,i=i: landing(x,d,i))
        edge = Chart("edge",(a,b),(-.235,0),lambda x,z,i=i: slab_edge(x,z,i))
        end = Chart("end",(d0,FRONT),(-.235,0),lambda d,z,i=i: slab_edge(d,z,i))
        skin = edge.map(lambda p:(p[0],p[2]-h))
        floor_skin = slab.map((0,1))
        bevel = .086 if i==1 else .003
        sec = [(d0,h-.22),(.435-bevel,h-.22),(.435,h-.22+bevel),(.435,h-.012),
               (.423,h),(d0,h)]
        along_x((a,b),sec,[floor_skin,skin,skin,skin,floor_skin,None],
                end.map(lambda p:(p[1],p[2]-h)))
        if i==0:
            panel(1,d0,(a,b),(h-.22,h),-1,skin)


def ironwork():
    iron = Chart("wrought iron",(-.06,.06),(0,2.01),forging)
    joint = Chart("iron plate",(-.11,.11),(-.12,.12),oxidation)
    def bar(p,q,width,thick=None,caps=(True,True),rust=False):
        a,b = Vector(p),Vector(q)
        t = (b-a).normalized()
        ref = Vector((0,1,0)) if abs(t.y)<.99 else Vector((1,0,0))
        u = (ref - t*t.dot(ref)).normalized()
        v = t.cross(u)
        w,h = width/2,(thick or width)/2
        offsets = [u*w+v*h, -u*w+v*h, -u*w-v*h, u*w-v*h]
        aa,bb = [[tuple(c+o) for o in offsets] for c in (a,b)]
        for i in range(4):
            j=(i+1)%4
            side = (offsets[i]+offsets[j]).normalized()
            across = (offsets[i]-offsets[j]).normalized()
            def proj(p):
                r=Vector(p)-a
                return (r.dot(across), r.dot(t)-(.04 if rust else 0))
            face([aa[i],aa[j],bb[j],bb[i]],side,(joint if rust else iron).map(proj,"Iron"))
        cap = joint.map(lambda p: ((Vector(p)-a).dot(u),(Vector(p)-a).dot(v)),"Iron")
        if caps[0]:
            face(aa,-t,cap)
        if caps[1]:
            face(bb,t,cap)
    def upright(x,d,bottom,top):
        bar((x,d,bottom),(x,d,top),.018,caps=(False,False))
        bar((x,d,bottom-.002),(x,d,bottom+.030),.033,caps=(False,True),rust=True)

    rail = .165
    for i,(x,y,h,k,d,e,n) in enumerate(FLIGHTS):
        z = e-.020
        bar((x,z,h+rail),(y,z,k+rail),.022)
        for step in (0,3.55,7.55,11):
            f = step/(n-1)
            base = h if step==0 else h+(k-h)*(floor(step)+1)/n
            xx=x+f*(y-x)
            if step==0:
                xx -= math.copysign(.009,y-x)
            if step==11:
                xx += math.copysign(.009,y-x)
            upright(xx,z,base,h+(k-h)*f+rail)
        if i!=1:
            bar((-.718,z,h+rail),(x+.006,z,h+rail),.022,caps=(False,True))
        if i==0:
            bar((y-.006,z,k+rail),(.718,z,k+rail),.022,caps=(True,False))

    # The plate and a square staple hold a hanging decagonal ring.
    x,d,h = .566,.479,-5.116
    bar((x,.457,-5.054),(x,.471,-5.054),.119,.076,caps=(False,True),rust=True)
    for s in (-1,1):
        bar((x+.042*s,.470,-5.054),(x+.042*s,.481,-5.054),.015,rust=True,
            caps=(False,True))
    bar((x,.458,-5.044),(x,.498,-5.044),.032,.033,rust=True,caps=(False,True))
    r,wr = .070,.0125
    hoop = Chart("ring", (0, .44), (0,.075),lambda x,y: oxidation(x-.22,y-.038))
    loops = []
    for i in range(10):
        a = 2*pi*i/10
        loops.append([(x+(r+wr*cos(b))*sin(a),d+wr*sin(b),h+(r+wr*cos(b))*cos(a))
                      for b in (2*pi*j/5 for j in range(5))])
    for i in range(10):
        for j in range(5):
            m = (j+1)%5
            p,q = loops[i],loops[(i+1)%10]
            alpha,beta = (i+.5)*pi/5,(j+.5)*2*pi/5
            n = (cos(beta)*sin(alpha),sin(beta),cos(beta)*cos(alpha))
            pts = [p[j],q[j],q[m],p[m]]
            uv = {tuple(round(v,7) for v in pt): (.044*(i+a),.015*(j+b))
                  for pt,(a,b) in zip(pts,((0,0),(1,0),(1,1),(0,1)))}
            face(pts,n,hoop.map(uv.__getitem__,"Iron"))


# Direct colour bake. All colour arithmetic below is in display byte units.
rng = random.Random(432117)
field = [rng.uniform(-1,1) for _ in range(256*256)]


def hash2(i,j):
    return field[(i&255)+((j&255)<<8)]


def noise(x,y):
    i,j = floor(x),floor(y)
    a,b = x-i,y-j
    a,b = a*a*(3-2*a),b*b*(3-2*b)
    u,v = i&255,(i+1)&255
    r,s = (j&255)<<8, ((j+1)&255)<<8
    return ((field[r+u]*(1-a)+field[r+v]*a)*(1-b) +
            (field[s+u]*(1-a)+field[s+v]*a)*b)


def sat(t):
    return max(0.,min(1.,t))


def smooth(a,b,x):
    v = sat((x-a)/(b-a))
    return v*v*(3-2*v)


def mix(a,b,v):
    return (a[0]+(b[0]-a[0])*v, a[1]+(b[1]-a[1])*v, a[2]+(b[2]-a[2])*v)


def tint(c,s):
    return c[0]+s,c[1]+s,c[2]+s


def joint(x,size):
    a = x%size
    return min(a,size-a)


def border(t,w):
    return min(t,w-t)


def grain(x,y):
    # Very fine dark pores, with no bright scatter.
    return 5*noise(22*x,22*y)+4*noise(65*x,61*y)-12*max(0,noise(130*x,138*y)-.15)


def worn_stone(x,y):
    return 6*noise(8*x,7*y)+grain(x,y)


def patina(c,h,irregular=0):
    # A broad evaporative tide mark above the much sharper waterline.
    flood = -h+.036*irregular
    if flood < 4.25:
        return c
    c = mix(c,(113,116,99),.68*smooth(4.27,5.21,flood))
    c = tint(c,-11*smooth(.045,.002,abs(flood-4.43))-
               9*smooth(.026,.0,abs(flood-4.76)))
    return mix(c,(77,83,71),.92*smooth(5.213,5.261,-h))


def impact(x,z,xx,zz,scale):
    # Fracture shadow, recessed conchoidal chips and wind-blown soot.
    dx,dy = (x-xx)/scale,(z-zz)/scale
    turbulent = noise(27*dx,18*dy)
    plume = 0.
    if -.14<dy<.88:
        w = .085+.082*max(dy,0)
        wind = dx-.063*dy+.036*noise(7*dx,4*dy)+turbulent*.012
        plume = 39*smooth(w*1.65,.0,abs(wind))*smooth(.88,.0,dy)*smooth(-.14,0,dy)
    if abs(dx)>.17 or abs(dy)>.21:
        return plume
    rough = noise(83*dx,67*dy)
    r = hypot(dx,dy*.88)+turbulent*.022+rough*.009
    core = smooth(.047,.025,r)
    damage = 52*core+21*smooth(.112,.029,r)
    if .030<r<.073:
        damage += (12+15*rough+10*turbulent) - 21*dy/.068
    for vx,vy in ((-.72,-.7),(.89,.46),(.05,-1.)):
        l = dx*vx+dy*vy
        if .045<l<.17:
            dist = abs(dx*vy-dy*vx+.009*turbulent+.003*rough)
            damage += 45*smooth(.007,0,dist)*smooth(.175,.045,l)
    return plume+damage


def ashlar(x,h,where,side=0):
    across = x
    if where=="return":
        across = side*(W+FRONT-x)
    party = where=="party"
    outer = where in ("pier","head","toe")
    # Local disturbances are gone 0.10 before either cut. The courses
    # themselves use a repeat of one tile, including half-block offsets.
    fade = smooth(.10,.19,1-abs(x)) if outer else 1.
    if party:
        fade = smooth(0,.10,border(x,1))
    age = sat(-h/5.25)
    row = floor(-h/.35)
    u = across+.25*(row&1)
    block = floor(u*2)
    tone = hash2(block%2,row+83)
    if not party:
        tone += (hash2(block+14,row+5)-tone)*fade
    a = noise(x*4.7,h*4.1)
    b = noise(x*18+5,h*16)
    detail = noise(58*x,67*h)
    wetness = (a+.42*b+.26*detail)*fade
    base = mix((206,195,171),(161,156,142),.18+.82*age)
    base = mix(base,(143,139,126),(.09+.09*tone))
    base = patina(base,h,wetness)
    # Lightly eroded joints. Recess and edge darkening are deliberately
    # wider than the actual mortar bed so they survive minification.
    dx = joint(u,.5)
    dy = joint(h,.35)
    dent = (b*.0018+detail*.0025)*fade
    gap = min(dx,dy)+dent
    mortar = smooth(.009,.002,gap)
    lip = smooth(.025,.002,gap)
    dark = 33*mortar+14*lip+6*smooth(.065,0,min(dx,dy))
    if h < -4.15:
        dark *= 1-.56*smooth(4.15,5.3,-h)
    dirt = (a*7+b*5+detail*3+grain(x,h))*fade
    if outer and fade<1:
        repeat=x-round(x)
        dirt += (1-fade)*(grain(repeat,h)+6*noise(7*repeat,8*h)+4*noise(22*repeat,2*h))
    tintval = (9*tone+dirt)*(1-.36*mortar)
    # Fine, overlapping runs of damp and soot under the cordon.
    rain = (.61*noise(x*27+3,h*1.55)+.39*noise(x*77,h*5.2))
    runoff = smooth(-2.65,-.28,h)*(h<=-.35)
    dark += runoff*(7+fade*(8+23*rain+9*noise(x*8,h*1.2)))
    dark += 22*smooth(.123,0,abs(h+.35))
    dark += fade*(6+rain*9)*smooth(0,1,age)
    dark += fade*max(0,8*b-2*detail+7*rain-6)
    if where=="pier":
        corner = abs(x)-W
        dark += 13*smooth(.027,.0,corner)
        if x<0:
            dark += fade*impact(x,h,-.788,-1.019,1.00)
        else:
            dark += fade*impact(x,h,.784,-2.445,.82)
        dark += 13*fade*smooth(.088,.006,corner)*smooth(0,-.84,h)
    elif where=="inner":
        dark += 14+23*smooth(.13,.0,W-abs(x))+18*smooth(-.66,-.35,h)
        # Baked occlusion against the recessed back, strongest below
        # the middle flight where the stone is actually let into the wall.
        for i,(a0,b0,z0,z1,_,_,_) in enumerate(FLIGHTS):
            f = (x-a0)/(b0-a0)
            if -.12<f<1.12:
                under = z0+(z1-z0)*f-h
                strength = smooth(-.12,.08,min(f,1-f))
                dark += (28 if i==1 else 14)*strength*smooth(.46,.03,abs(under-.16))
        dark += 14*smooth(-4.78,-5,h)
        dark += 10*rain+6*noise(x*7,h*1.3)
        dark += 17*smooth(.54,.05,abs(x+.34+.04*rain))*smooth(-2.1,-.5,h)
    elif where=="return":
        dark += 11+17*smooth(.22,.08,x)+10*smooth(.41,.44,x)+9*rain
        dark += 34*smooth(.116,.02,hypot(.44-x,h+(1.04 if side<0 else 2.46)))
    elif where=="head":
        dark += 18*smooth(.105,0,abs(h))+11*rain
    elif where=="toe" and h> -5.25:
        dark += 27*smooth(.118,0,abs(x-.566))
    col = tint(base,tintval-dark)
    if h < -4.32 and gap < .021:
        growth = smooth(.021,.003,gap)*smooth(.06,.43,noise(17*x,13*h)+detail*.38)
        col = mix(col,(78,89,57),growth*.86*fade*smooth(4.32,4.91,-h))
    return col


def pavement(x,d):
    row = floor((d+.50)/.225)
    u = x+.25*(row&1)
    k = hash2(floor(u*2)%2,row+60)
    f = smooth(.10,.19,1-abs(x))
    edge = min(joint(u,.5),joint(d+.50,.225))+f*.002*noise(57*x,64*d)
    dark = 29*smooth(.011,.001,edge)+10*smooth(.027,.006,edge)
    dark += 22*smooth(.06,.18,d)+10*smooth(.136,.18,d)
    return tint((120,116,108),10*k+f*(worn_stone(x,d)+6*noise(9*x,9*d))-dark)


def flag_edge(x,h):
    return tint((109,105,99),-23*smooth(.010,0,joint(x,.50))-17*smooth(-.05,-.075,h))


def lintel_bottom(x,d):
    return tint((149,141,124),worn_stone(x,d)-21*smooth(.01,0,joint(x,.5)))


def doorstep(x,t):
    return tint((194,183,159),worn_stone(x,t)-24*smooth(.16,.0,abs(x+.435))
                -25*smooth(.020,0,min(abs(t-.14),abs(t-.22))))


def quay_floor(x,d):
    edge = min(joint(x+.25,.5),joint(d-.08,.19))
    dark = 31*smooth(.013,0,edge)+17*smooth(.28,.08,d)+11*smooth(.41,.45,d)
    return tint((144,143,120),worn_stone(x,d)-dark)


def breast(x,z):
    f = smooth(.1,.21,1-abs(x))
    dx = joint(x-.25,.5)
    rain = 11*noise(27*x,3*z)+7*noise(88*x,9*z)
    dark = 28*smooth(.011,.001,dx)+10*smooth(.024,.004,dx)
    dark += (32+f*rain)*smooth(.147,.243,z)+17*smooth(.05,0,z)
    dark += f*impact(x,z,.296,.195,.52)
    return tint((201,190,166),f*(worn_stone(x,z)-rain*.66)-dark)


def crosscut(d,z):
    return tint((191,180,160),worn_stone(d,z)-23*smooth(.015,0,abs(z-.24)))


def moulding(x,v,kind,levels):
    f = smooth(.10,.20,1-abs(x))
    dx = joint(x,.5)
    stone = hash2(floor(2*x)%2,81)
    drip = noise(37*x,v*5)
    dark = 37*smooth(.009,.001,dx)+13*smooth(.020,.005,dx)
    if kind=="cordon":
        dark += 22*smooth(.062,0,v)+19*smooth(levels[-1]-.027,levels[-1],v)
        dark += f*(13+14*drip)*smooth(.13,.18,v)
        base = (194,183,161)
    else:
        base = (214,203,178)
        dark += 16*smooth(.031,0,v)+10*smooth(.015,.0,abs(v-levels[1]))
        dark += 6*smooth(.019,.002,abs(v-levels[3]))
        dark += 43*smooth(.095,.041,abs(x-.298))*smooth(.105,.053,v)
    return tint(base,4*stone+f*(worn_stone(x,v)+3*drip)-dark)


def post_stone(x,h):
    return tint((205,194,170),worn_stone(x,h)-22*smooth(.10,0,h)
                -26*smooth(.177,.23,h)-10*smooth(.01,0,abs(h-.054)))


def post_cap(x,d):
    return tint((211,199,173),worn_stone(x,d)-16*smooth(.024,0,min(.071-abs(x),.17-abs(d))))


def flight_colour(i,f):
    a,b,h,k,_,_,_ = FLIGHTS[i]
    z = h+(k-h)*sat(f)
    return patina(mix((211,198,170),(179,173,151),-z*.17),z)


def stringer(u,v,i):
    a,b,h,k,_,_,n = FLIGHTS[i]
    scale = hypot(a-b,(h-k)*(n-1)/n)
    f = (u+.078)/scale
    line = joint(u+.075,scale/(n-1)*2)
    dark = 21*smooth(.011,.001,line)+24*smooth(.021,.0,v)
    dark += 13*smooth(.102,.117,v)+6*noise(62*u,10*v)
    return tint(flight_colour(i,f),worn_stone(u+2*i,v)-dark)


def steps(u,v,i):
    a,b,h,k,d,e,n = FLIGHTS[i]
    rise,run = (h-k)/n,abs(b-a)/(n-1)
    step = run+rise
    t = v%step
    f = v/(n*step-run)
    wear = smooth(1.,.04,abs(2*u/(e-d)-1)+.10*noise(u*31,v*19))
    if t<rise:
        dark = 19+18*smooth(.044,.001,t)+11*smooth(.018,0,rise-t)
        dark += 11*wear
    else:
        dark = 29*wear+17*smooth(.027,0,t-rise)+13*smooth(.010,.001,step-t)
    dark += 14*smooth(.014,0,border(u,e-d))
    return tint(flight_colour(i,f),worn_stone(u,v)-dark)


def underside(u,v,i):
    return tint(flight_colour(i,v/1.8),-44+worn_stone(u,v)-20*smooth(.010,0,joint(v,.36)))


def landing(x,d,i):
    return tint(flight_colour(i,0),worn_stone(x,d)-22*smooth(.15,.01,abs(d-.276))-
                18*smooth(.045,.003,W-abs(x))-21*smooth(.010,0,abs(d-.24)))


def slab_edge(x,h,i):
    return tint(flight_colour(i,0),worn_stone(x,h)-11-19*smooth(-.12,-.22,h)
                -14*smooth(.016,0,abs(h)))


def forging(x,y):
    c = tint((43,48,45),3*noise(121*x,23*y)+4*noise(38*x,8*y))
    return mix(c,(98,63,45),smooth(.044,0,y)*(.52+.34*noise(91*x,98*y)))


def oxidation(x,y):
    marks = noise(52*x,40*y)+noise(142*x,151*y)*.42
    return mix((40,44,42),(109,70,51),smooth(.04,.89,marks)*.77)


def spall(d,z):
    return tint((134,125,110),11*noise(58*d,73*z)+grain(d,z))


# Maximal empty rectangles with quarter turns. One common world-space
# density, four texels of extended edge colour on all four sides.
def pack_at(density, order):
    empty = [(0,0,N,N)]
    for c in sorted(charts,key=order,reverse=True):
        w,h = [round(t*density)+2*GUTTER for t in (c.w,c.h)]
        choices = []
        for x,y,W0,H0 in empty:
            for i,j,turn in ((w,h,False),(h,w,True)):
                if W0>=i and H0>=j:
                    choices.append((min(W0-i,H0-j),max(W0-i,H0-j),y,x,i,j,turn))
        if not choices:
            return False
        _,_,y,x,w,h,c.turn = min(choices)
        c.x,c.y,c.nx,c.ny = x,y,w-2*GUTTER,h-2*GUTTER
        rest = set()
        for a,b,i,j in empty:
            r,t = a+i,b+j
            if x>=r or y>=t or x+w<=a or y+h<=b:
                rest.add((a,b,i,j))
                continue
            if x>a: rest.add((a,b,x-a,j))
            if y>b: rest.add((a,b,i,y-b))
            if x+w<r: rest.add((x+w,b,r-x-w,j))
            if y+h<t: rest.add((a,y+h,i,t-y-h))
        empty = [(a,b,i,j) for (a,b,i,j) in rest if min(i,j)>2*GUTTER and
                 not any(r<=a and s<=b and r+k>=a+i and s+l>=b+j and k*l>i*j
                         for r,s,k,l in rest)]
    return True


def layout():
    for density in range(175,119,-1):
        for key in [lambda c:max(c.w,c.h),lambda c:c.w*c.h,lambda c:c.w+c.h]:
            if pack_at(density,key):
                print("Atlas density",density,"texels per tile",flush=True)
                return density
    raise RuntimeError("Atlas packing failed")


def bake():
    # Blender's byte image buffer stores sRGB bytes. Pad each chart with
    # identical edge pixels so the JPEG and the first mip levels stay clean.
    pixels = array("f",[.39,.38,.35,1.0])*(N*N)
    for c in charts:
        w,h = c.nx,c.ny
        for j in range(h):
            v = (j+.5)/h
            offset = ((c.y+GUTTER+j)*N+c.x+GUTTER)*4
            for i in range(w):
                u = (i+.5)/w
                a,b = (1-v,u) if c.turn else (u,v)
                r,g,bl = c.paint(c.u[0]+c.w*a,c.v[0]+c.h*b)
                ndx = offset+4*i
                pixels[ndx] = sat(r/255.)
                pixels[ndx+1] = sat(g/255.)
                pixels[ndx+2] = sat(bl/255.)
            end = offset+4*w
            pixels[offset-4*GUTTER:offset] = pixels[offset:offset+4]*GUTTER
            pixels[end:end+4*GUTTER] = pixels[end-4:end]*GUTTER
        width = (w+2*GUTTER)*4
        for start,direction in ((c.y+GUTTER,-1),(c.y+h+GUTTER-1,1)):
            src = (start*N+c.x)*4
            for k in range(1,GUTTER+1):
                dst = src+direction*k*4*N
                pixels[dst:dst+width]=pixels[src:src+width]
    path = os.path.join(HERE,".quay-bake.jpg")
    im = bpy.data.images.new("Quay limestone",width=N,height=N,alpha=False)
    im.colorspace_settings.name = "sRGB"
    im.pixels.foreach_set(pixels)
    im.update()
    im.file_format = 'JPEG'
    im.filepath_raw=path
    im.save(quality=88)
    bpy.data.images.remove(im)
    image = bpy.data.images.load(path,check_existing=False)
    image.name = "Quay limestone"
    image.pack()
    os.remove(path)
    return image


def material(label,roughness,metallic=0,image=None,color=None):
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    nt = mat.node_tree
    shader = next(node for node in nt.nodes if node.type=="BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    if image:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.location = (-360,320)
        nt.links.new(tex.outputs["Color"],shader.inputs["Base Color"])
        mat.use_backface_culling=True
    else:
        shader.inputs["Base Color"].default_value = tuple(((b/255+.055)/1.055)**2.4 for b in color)+(1,)
    return mat


def build_meshes():
    root = bpy.data.objects.new(NAME,None)
    bpy.context.scene.collection.objects.link(root)
    for tag,records in faces.items():
        verts,polys = {},[]
        for ps,c,uv,label in records:
            polys.append([verts.setdefault((x,-d,z),len(verts)) for x,d,z in ps])
            assert abs(sum(a*d-b*r for (a,b),(r,d) in zip(uv,uv[1:]+uv[:1])))>1e-10, c.tag
        data = bpy.data.meshes.new(NAME+"_"+tag)
        data.from_pydata(list(verts),[],polys)
        assert not data.validate(verbose=True)
        ob = bpy.data.objects.new(data.name,data)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = root
        layer = data.uv_layers.new(name="QuayUV")
        for poly,(_,chart,uv,_) in zip(data.polygons,records):
            for loop,(u,v) in zip(poly.loop_indices,uv):
                layer.data[loop].uv = chart.uv(u,v)
        data.update()
        data.calc_loop_triangles()
        print(ob.name, len(data.loop_triangles), "triangles",flush=True)
    return root


def surface_materials(image):
    mats = {"Stone":material("Stone",.94,image=image),
            "Paving":material("Paving",.96,image=image),
            "Iron":material("Iron",.82,.46,image=image)}
    for tag,records in faces.items():
        data = bpy.data.meshes[NAME+"_"+tag]
        labels = ["Stone","Paving"] if tag=="Stone" else ["Iron"]
        for label in labels:
            data.materials.append(mats[label])
        for poly,(_,_,_,label) in zip(data.polygons,records):
            poly.material_index = labels.index(label)


def export_model():
    status = bpy.ops.export_scene.gltf(
        filepath=GLB,export_format='GLB',export_yup=True,export_apply=True,
        export_normals=True,export_texcoords=True,export_materials='EXPORT',
        export_image_format='JPEG',export_jpeg_quality=88,export_image_quality=88,
        export_keep_originals=False,export_cameras=False,export_lights=False,
        export_animations=False,export_skins=False,export_morph=False)
    assert 'FINISHED' in status


def unify_texture():
    # Blender may write a texture entry per material, even when image and
    # sampler are identical. Merge those references without touching the BIN.
    with open(GLB,'rb') as f:
        raw = f.read()
    length = struct.unpack_from("<I",raw,12)[0]
    doc = json.loads(raw[20:20+length])
    shared = doc["textures"][0]
    assert all(t==shared for t in doc["textures"])
    doc["textures"] = [shared]
    doc["images"][0]["name"]="Quay limestone"
    for m in doc["materials"]:
        m["pbrMetallicRoughness"]["baseColorTexture"]["index"]=0
    payload = json.dumps(doc,separators=(',',':')).encode()
    payload += b" "*(-len(payload)%4)
    binary = raw[20+length:]
    header = struct.pack("<4sIII4s",b"glTF",2,20+len(payload)+len(binary),len(payload),b"JSON")
    with open(GLB,'wb') as f:
        f.write(header+payload+binary)


def construct():
    global stone_chip
    bpy.ops.wm.read_factory_settings(use_empty=True)
    stone_chip=Chart('chip',(.40,.44),(-.09,.09),spall)
    masonry()
    parapet()
    stairs()
    ironwork()
    density=layout()
    root=build_meshes()
    assert sum(len(o.data.loop_triangles) for o in root.children)<=1200
    surface_materials(bake())
    export_model()
    unify_texture()
    return density


def preview():
    scene = bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.device='CPU'
    scene.cycles.samples=14
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.cycles.seed=82
    scene.render.resolution_x=960
    scene.render.resolution_y=1448
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=os.path.join(HERE,"preview.png")
    scene.view_settings.view_transform='Standard'
    scene.view_settings.look='None'
    scene.world=bpy.data.worlds.new("Grey sky")
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.78,.86,1.,1.)
    bg.inputs["Strength"].default_value=.61
    focus=Vector((0,0,-2.3))

    def area(pos,energy,size,color):
        light=bpy.data.lights.new("Overcast",type="AREA")
        light.energy=energy
        light.shape='DISK'
        light.size=size
        light.color=color
        ob=bpy.data.objects.new("Overcast",light)
        scene.collection.objects.link(ob)
        ob.location=pos
        ob.rotation_euler=(focus-ob.location).to_track_quat('-Z','Y').to_euler()
    area((-3.6,-4.4,4.4),490,5.6,(1.,.956,.868))
    area((4.,-3.5,.2),116,4.,(.90,.94,1.))

    # Orthographic framing uses the visible part of the model only.
    camera=bpy.data.cameras.new("Waterfront view")
    cam=bpy.data.objects.new("Waterfront view",camera)
    scene.collection.objects.link(cam)
    scene.camera=cam
    camera.type='ORTHO'
    el,az=math.radians(49),math.radians(-24)
    direction=Vector((cos(el)*sin(az),-cos(el)*cos(az),sin(el)))
    rotation=(-direction).to_track_quat('-Z','Y')
    cam.rotation_euler=rotation.to_euler()
    projected=[rotation.inverted() @ Vector((v.co.x,v.co.y,max(WATER,v.co.z)))
               for ob in bpy.data.objects[NAME].children for v in ob.data.vertices]
    low,high=[Vector([op(q[i] for q in projected) for i in range(3)]) for op in (min,max)]
    camera.ortho_scale=max(high.y-low.y,(high.x-low.x)*1448/960)*1.14
    cam.location=rotation @ ((low+high)/2) + direction*16

    # Context planes are created after glTF export.
    for title,z,y,col in [("Seine",WATER,0,(86,100,94)),
                          ("Street",0,20.5,(81,83,85))]:
        bpy.ops.mesh.primitive_plane_add(size=40,location=(0,y,z))
        ob=bpy.context.object
        ob.name=title
        ob.data.materials.append(material(title,.99,color=col))
    bpy.ops.render.render(write_still=True)


def read_glb():
    with open(GLB,'rb') as f:
        data = f.read()
    magic,ver,size,n,chunk = struct.unpack_from("<4sIII4s",data)
    assert magic==b"glTF" and ver==2 and size==len(data)<1500000 and chunk==b"JSON"
    doc=json.loads(data[20:20+n])
    assert len(doc["nodes"])==3 and len(doc["meshes"])==2
    assert all(not doc.get(k) for k in ("animations","cameras","skins"))
    assert len(doc["images"])==1 and len(doc["textures"])==1
    for image in doc["images"]:
        assert "bufferView" in image and "uri" not in image and image["mimeType"]=="image/jpeg"
        view=doc["bufferViews"][image["bufferView"]]
        pos=20+n+8+view.get("byteOffset",0)
        assert data[pos:pos+2]==b"\xff\xd8"
        print("Embedded JPEG",view["byteLength"],"bytes, bufferView",image["bufferView"],"no uri")
    assert {m["name"] for m in doc["materials"]}=={"Paving","Stone","Iron"}
    for m in doc["materials"]:
        assert m["pbrMetallicRoughness"]["baseColorTexture"]["index"]==0
    count=0
    for mesh in doc["meshes"]:
        for p in mesh["primitives"]:
            assert p.get("mode",4)==4 and "TEXCOORD_0" in p["attributes"]
            count+=doc["accessors"][p["indices"]]["count"]//3
    print("GLB",size,"bytes,",count,"triangles",flush=True)
    return count,size


def audit(density):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    count,size=read_glb()
    assert 'FINISHED' in bpy.ops.import_scene.gltf(filepath=GLB)
    assert len(bpy.context.scene.objects)==3
    root=bpy.data.objects[NAME]
    assert root.type=="EMPTY" and not root.parent and root.matrix_world.is_identity
    print("Root",root.name,"parent None, identity")
    coords=[]
    total=0
    rows=[]
    for part in ("Stone","Iron"):
        ob=bpy.data.objects[NAME+"_"+part]
        assert ob.parent==root and ob.type=="MESH" and ob.matrix_world.is_identity
        assert len(ob.data.uv_layers)==1
        ob.data.calc_loop_triangles()
        tri=len(ob.data.loop_triangles)
        mats=", ".join(m.name for m in ob.data.materials)
        print(ob.name,"parent",ob.parent.name,tri,"triangles, materials",mats)
        rows.append(f"| `{ob.name}` | `{NAME}` | {tri} | {mats} |")
        total+=tri
        for v in ob.data.vertices:
            x,y,z=ob.matrix_world @ v.co
            coords.append((x,z,-y))
    assert count==total<=1200
    assert {m.name for m in bpy.data.materials}=={"Stone","Paving","Iron"}
    images=[img for img in bpy.data.images if img.type=="IMAGE"]
    assert len(images)==1 and tuple(images[0].size)==(N,N)
    low,high=[tuple(round(fn(c),5) for c in zip(*coords)) for fn in (min,max)]
    print("glTF bounds",low,high,"size",tuple(b-a for a,b in zip(low,high)))
    print("Blender bounds",(low[0],-high[2],low[1]),(high[0],-low[2],high[1]),flush=True)
    assert math.dist(low,(-1,-5.60,-.50))<.0001 and math.dist(high,(1,.30,.50))<.0001

    report=f"""# Paris quay wall with steps

`quay-wall-steps.glb` is **{size:,} bytes**. The GLB index count and the fresh Blender {bpy.app.version_string} import both give **{total:,} triangles**.

| Object | Parent | Triangles | Materials |
| --- | --- | ---: | --- |
| `{NAME}` | None | 0 | Empty |
{chr(10).join(rows)}

## Placement

- glTF bounds in tiles are X {low[0]:.2f} to {high[0]:.2f}, Y {low[1]:.2f} to {high[1]:.2f}, Z {low[2]:.2f} to {high[2]:.2f}. The footprint is 2.00 × 1.00.
- Blender bounds are X −1.00 to 1.00, Y −0.50 to 0.50 and Z −5.60 to 0.30. The empty and both child meshes have identity transforms. The root is at the street-height centre.
- The river faces glTF +Z. The opening is 0.367 tile wide. Two threshold drops reach the first of three 12-rise flights. They alternate between the outer and inner lanes in a 0.36-deep recess. Both turns have stone landings. The bottom landing is at −5.00, above the water at −5.25.
- Each end retains the standard quarter-tile section. The joint pattern repeats at whole tiles. Local staining fades before the cuts.

## Texture and checks

All three materials use one packed 1024 × 1024 sRGB JPEG at quality 88. Its image entry has a bufferView and no uri. Each mesh uses one UV layer. The surface bake uses about {density} texels per tile, with shared coordinates for matching stonework and repeated small parts. Wear, soot, courses, mortar, lower-wall damp and moss are baked into the base colour.

The fresh import was checked before adding the preview camera, overcast lighting, street and water. The GLB contains only the root and two meshes.

## Limitations

The exact visual match to neighbouring kit textures could not be tested without a separate plain quay asset. The end profiles and course spacing follow the supplied dimensions. The bake succeeded without a flat-colour fallback.

## Rebuild

`/opt/homebrew/bin/blender -b --factory-startup --python build_quay_wall_steps.py`
"""
    with open(NOTES,"w",encoding="utf8") as out:
        out.write(report)


if __name__=="__main__":
    import sys
    if "--check-quay" in sys.argv:
        audit(int(sys.argv[sys.argv.index("--check-quay")+1]))
        preview()
    else:
        density=construct()
        subprocess.run([bpy.app.binary_path,"-b","--factory-startup","--python-exit-code","1",
                        "--python",os.path.abspath(__file__),"--","--check-quay",str(density)],
                       check=True,cwd=HERE)
