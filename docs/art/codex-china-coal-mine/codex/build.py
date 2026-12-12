"""China Coal Mine. Run with blender -b --factory-startup --python build.py."""
import bpy
from mathutils import Vector, Matrix
import math
import os
import sys
import json
import struct
import random
import subprocess
from pathlib import Path
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
FILE = HERE / 'coal-mine.glb'
SIZE = 2048
rng = random.Random(2041)
pi = math.pi
V = Vector

# The variant skins are baked into a single atlas. Only the six parent
# materials in this palette survive into the exported scene.
SKINS = {
    'wall': ('Paint', '777e6e'), 'wall2': ('Paint', '6c7364'),
    'roof': ('Roof', '878a7d'), 'roof2': ('Roof', '7c8174'),
    'teamroof': ('TeamColor', '838481'), 'team': ('TeamColor', '787c77'),
    'rim': ('Steel', '83836b'), 'steel': ('Steel', '51553e'), 'edge': ('Steel', '464941'),
    'flange': ('Steel', '696c55'), 'oxide': ('Steel', '695742'),
    'concrete': ('Concrete', 'a49c86'), 'slab': ('Concrete', '9a927d'), 'fresh': ('Concrete', '99907d'),
    'raw': ('Concrete', '817e70'), 'dark': ('Dark', '383b34'),
    'rubber': ('Dark', '272925'), 'glass': ('Dark', '344d4d'),
    'coal': ('Dark', '232626'), 'coal2': ('Dark', '323533'), 'pit': ('Dark', '171816'), 'wood': ('Paint', '89785e'),
    'drum': ('Paint', '666c55'), 'door': ('Paint', '737767'),
    'lamp': ('Dark', '9b9c83'), 'ceramic': ('Dark', '554d40'),
}

def linear(h):
    s = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in s)+(1,)

class Part:
    def __init__(self, name, pivot=(0,0,0), parent='ChinaCoalMine'):
        self.name, self.pivot, self.parent = name, V(pivot), parent
        self.verts, self.faces, self.skins, self.smooth = [], [], [], []
        self.ids = {}
        self.face_keys = set()
    def face(self, coords, skin, smooth=False):
        ids=[]
        for p in coords:
            point=tuple(round(t,6) for t in p)
            if point not in self.ids:
                self.ids[point]=len(self.verts)
                self.verts.append(point)
            ids.append(self.ids[point])
        key=tuple(sorted(ids))
        if len(set(ids)) >= 3 and key not in self.face_keys:
            self.face_keys.add(key)
            self.faces.append(ids)
            self.skins.append(skin)
            self.smooth.append(smooth)

def box(p,c,d,skin,rot=None):
    c=V(c)
    pts=[]
    for z in (-.5,.5):
        for x,y in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)):
            v=V((x*d[0],y*d[1],z*d[2]))
            pts.append(c+(rot @ v if rot is not None else v))
    for indices in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
        p.face([pts[i] for i in indices],skin)

def bar(p,a,b,w,h,skin):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    up=V((0,0,1)) if abs(axis.z)<.96 else V((0,1,0))
    side=axis.cross(up).normalized()
    other=side.cross(axis).normalized()
    box(p,(a+b)*.5,(w,(b-a).length,h),skin,Matrix((side,axis,other)).transposed())

def tube(p,a,b,r,skin,n=10,r2=None,cap=True,smooth=False):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    u=axis.cross(V((1,0,0)) if abs(axis.x)<.8 else V((0,1,0))).normalized()
    v=axis.cross(u)
    ra=[]; rb=[]
    for j in range(n):
        q=u*math.cos(2*pi*j/n)+v*math.sin(2*pi*j/n)
        ra.append(a+r*q)
        rb.append(b+(r if r2 is None else r2)*q)
    for j in range(n):
        k=(j+1)%n
        p.face([ra[j],ra[k],rb[k],rb[j]],skin,smooth)
    if cap:
        p.face(ra[::-1],skin)
        p.face(rb,skin)

def post(p,x,y,z0,z1,r,skin='steel',n=8):
    tube(p,(x,y,z0),(x,y,z1),r,skin,n)

def span_profile(p, points, y0,y1,skin):
    # Cross section is counterclockwise in XZ when viewed from the front.
    near=[(x,y0,z) for x,z in points]
    far=[(x,y1,z) for x,z in points]
    p.face(near,skin); p.face(far[::-1],skin)
    for i in range(len(near)):
        j=(i+1)%len(near)
        p.face([near[j],near[i],far[i],far[j]],skin)

def ibeamy(p,x,y0,y1,z,w,h,skin='steel'):
    for k in [-1,1]: box(p,(x,(y0+y1)/2,z+k*(h/2-.008)),(w,y1-y0,.016),skin)
    box(p,(x,(y0+y1)/2,z),(.018,y1-y0,h-.025),'edge')

def pathpipe(p,points,r,skin='steel',n=8):
    for a,b in zip(points,points[1:]): tube(p,a,b,r,skin,n,cap=False,smooth=True)

def rail(p,a,b,height=.115, count=4):
    a,b=V(a),V(b)
    for i in range(count+1):
        q=a.lerp(b,i/count)
        bar(p,q,q+V((0,0,height)),.012,.012,'flange')
    for h in (.5*height,height):
        q=V((0,0,h))
        bar(p,a+q,b+q,.013,.011,'flange')

def ladder(p, x,y,z0,z1,w=.13,front=True,cage=False):
    axis=V((1,0,0)) if front else V((0,1,0))
    out=V((0,-1,0)) if front else V((1,0,0))
    c=V((x,y,z0))
    for s in (-1,1):
        a=c+axis*w*.5*s
        bar(p,a,a+V((0,0,z1-z0)),.012,.018,'flange')
    for j in range(1,math.ceil((z1-z0)/.087)):
        a=c+V((0,0,.087*j))
        bar(p,a-axis*w*.5,a+axis*w*.5,.013,.013,'edge')
    if cage:
        for z in [z0+(z1-z0)*i/4 for i in (1,2,3,4)]:
            pts=[V((x,y,z))+axis*(w*.75*math.cos(j*pi/6))+out*(w*.92*math.sin(j*pi/6)) for j in range(7)]
            pathpipe(p,pts,.006,'flange',5)
        for j in (1,3,5):
            q=axis*(w*.75*math.cos(j*pi/6))+out*(w*.92*math.sin(j*pi/6))
            bar(p,V((x,y,z0+(z1-z0)/4))+q,V((x,y,z1))+q,.009,.009,'flange')

def vent(p,x,y,z,w,h):
    box(p,(x,y,z),(w,.029,h),'edge')
    box(p,(x,y-.02,z),(w-.032,.017,h-.03),'dark')
    for j in range(6):
        box(p,(x,y-.034,z-h*.37+j*h*.144),(w-.045,.03,.012),'flange',Matrix.Rotation(-.25,3,'X'))
    for s in (-1,1): box(p,(x+s*w*.27,y-.046,z),(.009,.012,h-.03),'edge')

def add_part(name,pivot=(0,0,0),parent='ChinaCoalMine'):
    p=Part(name,pivot,parent); parts[name]=p
    return p


Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
TY=.91
TX=.806
AXLE=2.112
WY=(.644,1.176)
BELT_A=V((.83,.599,.844))
BELT_B=V((.90,-.937,1.514))

def beam(p,a,b,w,d,skin='steel',end=False):
    # Uncapped section for braces which terminate inside other members.
    a,b=V(a),V(b)
    t=(b-a).normalized()
    v=t.cross(Z if abs(t.z)<.96 else Y).normalized()*w*.5
    u=t.cross(v).normalized()*d*.5
    ab=[-v-u,v-u,v+u,-v+u]
    for j,q in enumerate(ab):
        r=ab[(j+1)%4]
        p.face([a+q,a+r,b+r,b+q],skin)
    if end:
        p.face([a+v for v in ab[::-1]],skin)
        p.face([b+v for v in ab],skin)

def top(p,x,y,z,w,d,skin):
    p.face([(x+i*w/2,y+j*d/2,z) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))],skin)

def ring(p,c,axis,r0,r1,skin,n=16):
    c=V(c);axis=V(axis).normalized()
    u=axis.cross(X if abs(axis.x)<.8 else Z).normalized()
    v=axis.cross(u)
    circle=[math.cos(2*pi*j/n)*u+math.sin(2*pi*j/n)*v for j in range(n)]
    for j,a in enumerate(circle):
        b=circle[(j+1)%n]
        p.face([c+r0*a,c+r1*a,c+r1*b,c+r0*b],skin)

def funnel(p,x,y,sizes,skin,reverse=False,notch=False):
    rows=[[(x+i*w*.5,y+j*d*.5,z) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))] for w,d,z in sizes]
    for a,b in zip(rows,rows[1:]):
        for j in range(4):
            k=(j+1)%4
            if j==2 and notch:
                # Lower rear wall for the two belt strands and discharge roller.
                back=[(i,l,min(m,1.193)) for i,l,m in [a[j],a[k],b[k],b[j]]]
                p.face(back[::-1] if reverse else back,skin)
                continue
            pts=[a[j],a[k],b[k],b[j]]
            p.face(pts[::-1] if reverse else pts,skin)

def build():
    h=add_part('Hall')
    box(h,(0,0,.021),(3,3,.042),'slab')
    house(add_part('Hall_Winding'))
    tower(add_part('Hall_Headframe'))
    loading(add_part('Hall_Loading'))
    conveyor(add_part('Hall_Trestle'))
    yard(h)
    states()

def house(p):
    # Two pitched bays on a concrete knee wall, with a common box gutter.
    x0,x1=-1.374,-.046
    y0,y1=-.27,1.31
    cx,cy=-.71,.52
    eave,peak=.827,1.019
    box(p,(cx,cy,.135),(1.364,1.615,.185),'concrete')
    box(p,(cx,cy,.518),(1.328,1.58,.61),'wall')
    box(p,(cx,cy,.238),(1.359,1.606,.025),'raw')
    for x in (x0,cx,x1):
        for y in (y0,y1):
            box(p,(x,y,.515),(.052,.058,.616),'steel')
            box(p,(x,y,.158),(.081,.084,.223),'concrete')
    for x in (x0,x1):
        for y in (.087,.522,.957):
            box(p,(x,y,.509),(.044,.028,.599),'flange')
            box(p,(x,y,.14),(.069,.059,.19),'raw')
    for y in (y0,y1):
        box(p,(cx,y,.802),(1.37,.079,.053),'steel')
    for i,mid in enumerate((-1.06,-.36)):
        left=mid-.35;right=mid+.35
        span_profile(p,[(left+.006,.794),(right-.006,.794),(right-.006,eave),(mid,peak-.003),(left+.006,eave)],y0,y1,'wall2')
        vent(p,mid,y0-.012,.884,.201,.080)
        for s in (-1,1):
            x=mid+.35*s
            # Sheet metal pans and standing seams. The first two panels take tint.
            for j in range(5):
                ya=-.31+j*.332;yb=ya+.332
                mat='teamroof' if j<2 else ('roof2' if (j+i+(s==1))%4==0 else 'roof')
                a,b=sorted([(mid,peak),(x,eave)])
                span_profile(p,[(a[0],a[1]-.018),(b[0],b[1]-.018),b,a],ya,yb,mat)
                for l in range(4):
                    y=ya+(l+.36)*.083
                    A=V((a[0],y,a[1]));B=V((b[0],y,b[1]))
                    v=Y*.005
                    for f,g in [(-v,Z*.006),(Z*.006,v)]:
                        p.face([A+f,B+f,B+g,A+g],mat)
            for j in range(1,5):
                # Crimp strip across the join between adjacent sheets.
                y=-.31+j*.332
                v=Y*.0055
                a=V((mid,y,peak+.006))
                b=V((x,y,eave+.006))
                p.face([a-s*v,b-s*v,b+s*v,a+s*v],'edge')
            for y in (-.314,1.354):
                bar(p,(mid,y,peak+.003),(x,y,eave),.026,.037,'flange')
        box(p,(mid,cy,peak+.004),(.047,1.698,.026),'wall2')
    for x in (-1.41,cx,-.01):
        box(p,(x,cy,eave-.017),(.05,1.697,.045),'edge')
        top(p,x,cy,eave+.007,.034,1.68,'oxide')
        top(p,x,cy,eave+.008,.022,1.678,'dark')
        if x==cx:
            for j in range(6):beam(p,(x-.028,-.281+j*.319,eave+.009),(x+.028,-.281+j*.319,eave+.009),.021,.011,'flange')
        pathpipe(p,[(x,-.315,.824),(x,-.327,.773),(x,-.327,.228),(x,-.36,.169)],.015,'flange',7)
        for z in (.286,.727):box(p,(x,-.31,z),(.044,.064,.016),'steel')
    # Roller door, drip hood and light.
    x=-.374
    box(p,(x,-.291,.344),(.568,.057,.602),'edge')
    box(p,(x,-.322,.346),(.496,.02,.556),'door')
    for j in range(13):
        beam(p,(x-.249,-.336,.089+.043*j),(x+.249,-.336,.089+.043*j),.011,.009,'edge')
    for s in (-1,1):
        box(p,(x+s*.263,-.332,.345),(.036,.053,.611),'steel')
        box(p,(x+s*.263,-.327,.097),(.054,.08,.109),'raw')
    box(p,(x,-.319,.668),(.60,.121,.084),'steel')
    box(p,(x,-.358,.72),(.636,.18,.024),'roof2',Matrix.Rotation(.11,3,'X'))
    box(p,(x,-.385,.666),(.156,.032,.041),'edge')
    box(p,(x,-.403,.662),(.129,.012,.021),'lamp')
    # High strip glazing on the return wall.
    for ya,yb in ((.101,.504),(.536,.939),(.974,1.278)):
        y=.5*(ya+yb)
        box(p,(-.039,y,.62),(.032,yb-ya-.02,.181),'edge')
        box(p,(-.021,y,.62),(.008,yb-ya-.044,.146),'glass')
        beam(p,(-.012,y,.539),(-.012,y,.697),.01,.012,'steel')
        box(p,(-.022,y,.713),(.078,yb-ya,.016),'flange')
    # Roof lantern with louvred sides and a pair of rope fairleads.
    box(p,(-1.06,.63,1.039),(.222,.82,.135),'steel')
    for x in (-1.174,-.946):
        box(p,(x,.63,1.054),(.015,.774,.087),'dark')
        for j in range(3):beam(p,(x+.01,.231,1.022+.03*j),(x+.01,1.029,1.022+.03*j),.021,.009,'flange')
    box(p,(-1.06,.63,1.119),(.271,.875,.036),'roof2')
    for y in WY:
        box(p,(-.379,y,1.026),(.302,.203,.143),'steel')
        box(p,(-.379,y,1.102),(.326,.235,.024),'flange')
        for v in (-1,1):
            box(p,(-.38,y+v*.088,1.118),(.291,.02,.012),'steel')
        box(p,(-.223,y,1.034),(.018,.145,.081),'pit')
        for v in (-1,1):
            box(p,(-.197,y+v*.083,1.035),(.073,.023,.116),'edge')
        tube(p,(-.19,y-.081,1.014),(-.19,y+.081,1.014),.029,'oxide',8)
    # Tapering stack with a rolled lip and a soot-black throat.
    x,y=-1.26,1.119
    box(p,(x,y,.95),(.205,.229,.218),'edge')
    tube(p,(x,y,1.038),(x,y,1.491),.094,'oxide',14,.067,smooth=True)
    for z,r,h in [(1.049,.11,.045),(1.189,.094,.018),(1.373,.082,.021),(1.488,.078,.028)]:
        tube(p,(x,y,z),(x,y,z+h),r,'steel',14,cap=False)
        ring(p,(x,y,z+h),Z,r-.015,r,'flange',14)
    post(p,x,y,1.493,1.496,.064,'pit',14)
    tube(p,(x,y,1.516),(x,y,1.491),.063,'pit',14,cap=False)
    office(p)

def office(p):
    x,y=-1.079,-.607
    box(p,(x,y,.113),(.57,.651,.142),'concrete')
    box(p,(x,y,.358),(.547,.628,.365),'wall2')
    for s in [-1,1]:
        box(p,(x+s*.263,-.919,.361),(.042,.044,.37),'flange')
    box(p,(x,y,.534),(.62,.718,.052),'edge')
    box(p,(x,y,.567),(.644,.735,.032),'roof2',Matrix.Rotation(.047,3,'X'))
    box(p,(x,-.928,.383),(.426,.023,.175),'steel')
    box(p,(x,-.943,.383),(.398,.016,.144),'glass')
    for off in (-.068,.068):box(p,(x+off,-.954,.383),(.015,.019,.155),'flange')
    box(p,(x,-.946,.29),(.444,.053,.015),'raw')
    box(p,(-.8,-.757,.378),(.033,.229,.165),'steel')
    box(p,(-.779,-.757,.378),(.012,.201,.135),'glass')
    box(p,(-.791,-.473,.309),(.041,.218,.389),'edge')
    box(p,(-.768,-.473,.308),(.011,.187,.355),'door')
    box(p,(-.758,-.473,.401),(.013,.133,.104),'glass')
    box(p,(-.748,-.544,.281),(.027,.043,.011),'dark')
    for i in range(2):
        box(p,(-.709+i*.075,-.473,.078-i*.017),(.146,.244-i*.004,.072-i*.034),'concrete')
    # Air conditioner, with an intake grate.
    box(p,(-1.221,-.479,.627),(.177,.231,.091),'wall')
    top(p,-1.221,-.479,.674,.148,.19,'dark')
    for i in range(6):beam(p,(-1.305,-.56+i*.032,.683),(-1.137,-.56+i*.032,.683),.016,.01,'flange')

def sheave(index,y):
    c=V((TX,y,AXLE))
    p=add_part('Wheel_'+str(index),c,'Wheels')
    r=.241
    n=24
    tube(p,c-.037*Y,c+.037*Y,r,'edge',n,cap=False,smooth=True)
    tube(p,c+.036*Y,c-.036*Y,r-.036,'steel',n,cap=False,smooth=True)
    for s in (-1,1):
        ring(p,c+s*.037*Y,s*Y,r-.036,r,'rim',n)
        tube(p,c+s*.035*Y,c+s*.056*Y,.051,'steel',10)
        tube(p,c+s*.055*Y,c+s*.062*Y,.028,'oxide',8)
    tube(p,c-.027*Y,c+.027*Y,r+.001,'rubber',n,cap=False,smooth=True)
    tube(p,c-.036*Y,c+.036*Y,.061,'flange',12)
    for j in range(8):
        d=Z*math.cos(2*pi*j/8)+X*math.sin(2*pi*j/8)
        t=Y.cross(d)
        a,b=c+d*.043,c+d*.21
        # Tapered spokes with wide roots.
        qa=[a+i*t*.019+k*Y*.024 for i,k in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        qb=[b+i*t*.011+k*Y*.017 for i,k in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        for k in range(4):p.face([qa[k-1],qa[k],qb[k],qb[k-1]],'rim' if k in (1,3) else 'flange')
    # The hauling side picks up at the upper tangent; the other falls vertically.
    t=parts['Hall_Headframe']
    a=V((-.201,y,1.055))
    q=(a-c).normalized()
    k=(r+.005)/(a-c).length
    v=k*q+math.sqrt(1-k*k)*Y.cross(q)
    tube(t,a,c+v*(r+.004),.009,'rubber',6,cap=False)
    pts=[c+(r+.004)*(X*math.cos(theta)+Z*math.sin(theta)) for theta in
         [math.atan2(v.z,v.x)*(1-i/12) for i in range(13)]]
    pathpipe(t,pts,.008,'rubber',4)
    tube(t,pts[-1],(TX+r+.004,y,.21),.008,'rubber',6,cap=False)

def tower(p):
    add_part('Wheels',(TX,TY,AXLE))
    # Pit collar. Clear twin hoisting compartments remain visible down the tower.
    box(p,(.863,TY,.116),(.8,.937,.148),'raw')
    top(p,.863,TY,.191,.704,.843,'pit')
    for y in (.492,.91,1.328):box(p,(.86,y,.215),(.681,.041,.066),'edge')
    for x in (.533,1.194):
        box(p,(x,TY,.222),(.035,.827,.066),'flange')
    # Skip at the discharge station, guard box over the inclined run.
    box(p,(.828,.68,.378),(.42,.369,.349),'wall2')
    box(p,(.828,.68,.58),(.459,.393,.071),'steel')
    box(p,(.828,.793,.776),(.425,.203,.36),'edge')
    for k in (-1,1):box(p,(.828+k*.198,.607,.774),(.031,.264,.341),'flange')
    box(p,(.828,.723,.959),(.452,.361,.034),'roof2')
    for x in (.604,1.052):
        for y in (.576,.815):
            box(p,(x,y,.422),(.024,.035,.391),'flange')
    # Four tapering chords with deep, paired diagonal ties at each lift.
    def leg(s,t,z):
        f=(z-.151)/1.623
        return V((.863+s*(.398-f*.15)-.045*f,TY+t*(.455-.067*f),z))
    levels=[.151,.698,1.23,1.774]
    for s in (-1,1):
        for t in (-1,1):
            a=leg(s,t,.151)
            box(p,a-Z*.047,(.161,.169,.121),'concrete')
            box(p,a+Z*.027,(.133,.149,.041),'edge')
            beam(p,a,leg(s,t,1.8),.071,.077,'steel')
            for z in levels[1:-1]:
                box(p,leg(s,t,z),(.087,.094,.103),'flange')
    for side in (-1,1):
        for s in (0,1):
            def q(k,z):return leg(k,side,z) if s else leg(side,k,z)
            for z in levels[1:]:
                if s and side==-1 and z==levels[1]:z=.652
                beam(p,q(-1,z),q(1,z),.052,.057,'steel')
            for j,(z,u) in enumerate(zip(levels,levels[1:])):
                if s and side==-1 and j==1:
                    for k in (-1,1):
                        beam(p,q(k,.924),q(k,u).lerp(q(-k,u),.374),.028,.032,'flange')
                    continue
                for k in (-1,1):
                    off=(Y if s else X)*k*.012
                    beam(p,q(k,z)+off,q(-k,u)+off,.024,.027,'steel' if k==1 else 'flange')
    # Raking stays to the winding side and their lattice spandrels.
    for t in (-1,1):
        a=V((.107,TY+t*.464,.147))
        b=leg(-1,t,1.755)
        box(p,a-.05*Z,(.157,.17,.11),'concrete')
        box(p,a,(.132,.138,.037),'edge')
        bar(p,a,b,.069,.079,'flange')
        for j in (1,2):
            z=levels[j]
            v=a.lerp(b,(z-a.z)/(b.z-a.z))
            beam(p,v,leg(-1,t,z),.032,.036)
            beam(p,v,leg(-1,t,levels[j-1]),.022,.026)
    for y in WY:
        # Fixed rails for each cage.
        beam(p,(1.101,y-.129,.163),(1.101,y-.129,1.768),.021,.03,'edge')
    # Open rope slots down the east side of the bearing floor.
    for x,w in ((.696,.566),(1.184,.214)):
        box(p,(x,TY,1.795),(w,1.015,.043),'edge')
    for y in (.436,TY,1.384):
        box(p,(.842,y,1.788),(.868,.07,.077),'edge')
        box(p,(.842,y,1.75),(.874,.078,.018),'flange')
        box(p,(.842,y,1.827),(.874,.078,.021),'flange')
    for s in (-1,1):
        x=.84+s*.401
        box(p,(x,TY,1.753),(.058,1.036,.112),'steel')
        for v in range(3):
            box(p,(x+.032*s,.575+v*.335,1.753),(.012,.289,.078),'team')
        for z in (1.689,1.821):box(p,(x,TY,z),(.087,1.042,.022),'flange')
    for y in (.394,1.426):
        box(p,(.84,y,1.789),(.739,.018,.095),'team')
        for x in (.488,.729,.955,1.192):
            box(p,(x,y,1.789),(.024,.028,.11),'steel')
    for i,y in enumerate(WY,1):
        sheave(i,y)
        tube(p,(TX,y-.169,AXLE),(TX,y+.169,AXLE),.031,'dark',10)
        for s in (-1,1):
            cy=y+s*.111
            box(p,(TX,cy,1.839),(.272,.089,.046),'flange')
            span_profile(p,[(TX-.127,1.852),(TX+.127,1.852),(TX+.046,2.119),(TX-.046,2.119)],cy-.027,cy+.027,'steel')
            box(p,(TX,cy,2.093),(.111,.073,.072),'edge')
            box(p,(TX,cy,2.145),(.118,.079,.021),'flange')
            tube(p,(TX,cy+.044,AXLE),(TX,cy-.044,AXLE),.047,'flange',10)
            for k in (-1,1):
                beam(p,(TX+.116*k,cy,1.856),(TX+.041*k,cy,2.082),.063,.02,'flange')
    # Side access grating around the rope slots.
    for j in range(13):
        box(p,(1.162,.49+.07*j,1.82),(.151,.011,.009),'flange')
    # Landing, inspection rails and a long east ladder.
    rail(p,(1.267,.441,1.813),(1.267,1.184,1.813),.134,4)
    for y in (.441,1.378):rail(p,(.462,y,1.811),(1.256,y,1.811),.139,4)
    ladder(p,1.301,1.302,.096,1.939,.127,False)
    for z in (.22,.718,1.222,1.76):
        bar(p,(1.304,1.305,z),leg(1,1,z),.022,.023,'edge')

def loading(p):
    x=BELT_B.x;y=-1.014
    # Through lane and four concrete footings. No diagonals across truck entry.
    for s in (-1,1):
        xx=x+s*.327
        for k in (-1,1):
            yy=y+k*.285
            box(p,(xx,yy,.098),(.136,.133,.11),'concrete')
            box(p,(xx,yy,.171),(.103,.104,.042),'edge')
            box(p,(xx,yy,.571),(.064,.068,.796),'steel')
            for a in (-1,1):
                beam(p,(xx+a*.031,yy,.172),(xx+a*.031,yy,.959),.014,.085,'flange')
            beam(p,(xx,yy,.501),(xx-s*.171,yy,.851),.038,.04,'flange')
            beam(p,(xx,yy,.249),(xx,y-k*.285,.838),.023,.023,'edge')
        box(p,(xx,y,.852),(.077,.695,.104),'edge')
        box(p,(xx,y,.911),(.106,.703,.021),'flange')
        box(p,(xx,y,.235),(.067,.612,.043),'steel')
    for k in (-1,1):
        box(p,(x,y+k*.285,.871),(.729,.084,.084),'steel')
    funnel(p,x,y,[(.232,.197,.604),(.677,.603,.969)],'wall2')
    for k in (-1,1):
        for s in (-1,1):
            beam(p,(x+.115*s,y+.095*k,.61),(x+.338*s,y+.301*k,.969),.033,.03,'edge')
    box(p,(x,y,.599),(.258,.227,.055),'edge')
    box(p,(x,y-.04,.543),(.218,.208,.102),'steel',Matrix.Rotation(.38,3,'X'))
    box(p,(x,y-.127,.492),(.237,.063,.028),'oxide')
    # Riveted steel bunker. Recessed coal surface, open mouth, heavy angle edging.
    funnel(p,x,y,[(.70,.645,.925),(.70,.645,1.349)],'wall',notch=True)
    funnel(p,x,y,[(.677,.621,1.0),(.677,.621,1.355)],'dark',True,True)
    box(p,(x,y+.317,1.18),(.714,.047,.033),'steel')
    for s in (-1,1):
        box(p,(x+s*.282,y+.316,1.275),(.135,.019,.177),'wall2')
    for k in (-1,1):
        for z,w,h in [(.963,.751,.042),(1.326,.76,.081),(1.368,.781,.021)]:
            sk='flange' if h<.04 else 'steel'
            if k<0 or z<1:
                box(p,(x,y+k*.324,z),(w,.046,h),sk)
            else:
                for side in (-1,1):
                    box(p,(x+side*(.21+w*.5)*.5,y+.324,z),(w*.5-.21,.046,h),sk)
            box(p,(x+k*.351,y,z),(.051,.601,h),sk)
        for j in (-1,0,1):
            if k<0:box(p,(x+j*.212,y+k*.35,1.325),(.193,.009,.052),'team')
            box(p,(x+k*.38,y+j*.199,1.325),(.011,.176,.052),'team')
        for j in range(4):
            if k<0 or j in (0,3):box(p,(x-.339+j*.226,y+k*.326,1.14),(.034,.054,.384),'flange')
            if 0<j<3:box(p,(x+k*.354,y-.318+j*.212,1.14),(.038,.032,.379),'flange')
    top(p,x,y,1.197,.68,.626,'pit')
    heap(p,x,y,1.19,.326,.30,.138,12,3)
    ladder(p,x+.417,-1.193,.119,1.392,.117,False)
    for z in (.236,.89,1.317):
        beam(p,(x+.328,-1.193,z),(x+.425,-1.193,z),.036,.023)

def conveyor(p):
    a,b=BELT_A,BELT_B
    belt=add_part('Conveyor',a)
    d=(b-a).normalized()
    u=Z.cross(d).normalized()
    n=d.cross(u).normalized()
    L=(b-a).length
    def pt(t,x=0,h=0):return a.lerp(b,t)+u*x+n*h
    def strip(obj,x,z,w,h,skin,lo=0,hi=1):
        box(obj,pt((lo+hi)/2,x,z),(w,(hi-lo)*L,h),skin,Matrix((u,-d,n)).transposed())
    # Upper, return belt and cleats.
    strip(belt,0,-.014,.281,.028,'rubber')
    strip(belt,0,-.099,.266,.017,'rubber')
    for i in range(13):
        t=(i+.58)/13
        beam(belt,pt(t,-.14,.009),pt(t,.14,.009),.015,.018,'dark')
    for t in (0,1):
        tube(p,pt(t,-.184,-.054),pt(t,.184,-.054),.056,'edge',12)
        for s in (-1,1):
            tube(p,pt(t,s*.18,-.054),pt(t,s*.214,-.054),.029,'flange',8)
    # Rough split coal on the upper strand.
    rr=random.Random(98)
    last=None
    for i in range(34):
        t=.059+i*.0279
        r=[pt(t,q*.105+rr.uniform(-.021,.021),(.043 if q==0 else .014)*rr.uniform(.42,1.58)) for q in (-1,0,1)]
        if last:
            for j in range(2):
                for face in ([last[j],r[j],r[j+1]],[last[j],r[j+1],last[j+1]]):
                    belt.face(face,rr.choice(['coal','coal','coal2']))
        last=r
    for s in (-1,1):
        strip(p,.161*s,-.008,.035,.081,'steel',-.006,1.019)
        strip(p,.16*s,.039,.044,.016,'flange',0,1.017)
        strip(p,.161*s,-.167,.031,.033,'steel',0,.965)
        for j in range(12):
            beam(p,pt(j*.08,s*.161,-.032 if j%2 else -.167),
                 pt((j+1)*.08,s*.161,-.167 if j%2 else -.032),.019,.021,'flange')
    for t in (.166,.309,.458,.62,.767):
        beam(p,pt(t,-.179,-.13),pt(t,.333,-.13),.035,.031,'edge')
    # Checker-plate service walk and tubular hand rails along the outer side.
    strip(p,.258,-.106,.165,.033,'flange',.154,.781)
    for j in range(19):
        t=.167+.033*j
        beam(p,pt(t,.187,-.088),pt(t,.324,-.088),.012,.011,'edge')
    for j in range(7):
        t=.16+.102*j
        beam(p,pt(t,.328,-.127),pt(t,.328,.133),.013,.012,'steel')
    for h in (.032,.138):strip(p,.328,h,.014,.014,'steel',.154,.781)
    for t in (.347,.655):
        v=pt(t,0,-.184)
        box(p,v,(.492,.068,.055),'steel')
        for s in (-1,1):
            x,y=v.x+s*.208,v.y
            box(p,(x,y,.078),(.116,.104,.07),'concrete')
            beam(p,(x,y,.108),(x,y,v.z),.046,.051,'steel')
            beam(p,(x,y,.156),(v.x-s*.208,y,v.z-.045),.023,.021,'flange')
    # Discharge-end gearmotor on the outboard trunnion.
    box(p,pt(.994,.245,-.045),(.11,.164,.127),'steel')
    tube(p,pt(.994,.298,-.045),pt(.994,.421,-.045),.059,'flange',10)
    for x in (.321,.368,.404):
        tube(p,pt(.994,x,-.045),pt(.994,x+.012,-.045),.065,'edge',10,cap=False)

def heap(p,x,y,z,rx,ry,h,n,rings):
    rr=random.Random(9+n)
    old=[]
    for i in range(rings):
        t=i/rings
        points=[]
        for j in range(n):
            angle=2*pi*(j+rr.uniform(-.28,.28))/n
            rad=(1-t)*rr.uniform(.82,1.087)
            u=rad*math.cos(angle)-.104*t;v=rad*math.sin(angle)+.093*t
            zz=z+(h*(t+rr.uniform(-.095,.104)) if i else .0005)
            points.append((x+rx*u,y+ry*v,zz))
        if old:
            for j in range(n):
                for face in ([old[j-1],old[j],points[j]],[old[j-1],points[j],points[j-1]]):
                    p.face(face,rr.choice(['coal','coal','coal','coal2','pit']))
        old=points
    for j in range(n):p.face([old[j-1],old[j],(x-.107*rx,y+.1*ry,z+h)],'coal')

def wagon(p,x,y,load):
    box(p,(x,y,.162),(.436,.227,.048),'edge')
    for k in (-1,1):
        a=x+k*.136
        tube(p,(a,y-.127,.117),(a,y+.127,.117),.019,'steel',6)
        for s in (-1,1):
            b=y+s*.085
            tube(p,(a,b-.021,.117),(a,b+.021,.117),.05,'rubber',9)
            tube(p,(a,b+.019*s,.117),(a,b+.03*s,.117),.026,'oxide',7)
        box(p,(x+k*.227,y,.159),(.055,.064,.031),'dark')
    funnel(p,x,y,[(.306,.175,.18),(.406,.269,.374)],'wall2' if load else 'oxide')
    funnel(p,x,y,[(.28,.15,.19),(.388,.256,.374)],'dark',True)
    top(p,x,y,.19,.316,.188,'pit')
    for s in (-1,1):
        box(p,(x,y+s*.131,.37),(.426,.023,.027),'flange')
        box(p,(x+s*.201,y,.37),(.024,.238,.027),'steel')
        for k in (-1,1):
            beam(p,(x+k*.113,y+s*.09,.18),(x+k*.139,y+s*.138,.375),.021,.016,'edge')
    if load:
        top(p,x,y,.342,.387,.244,'coal')
        heap(p,x,y,.34,.205,.115,.097,11,3)

def barrel(p,x,y,skin):
    r=.058
    post(p,x,y,.044,.222,r,skin,10)
    for z in (.082,.166,.212):
        tube(p,(x,y,z),(x,y,z+.008),r+.004,'edge',10,cap=False)
    post(p,x+.031,y,.221,.227,.011,'dark',6)

def yard(p):
    # Mine tramway. Ties are clipped to the slab, both ends have buffer stops.
    y=-1.263
    for j in range(15):
        x=-1.417+j*.122
        box(p,(x,y,.052),(.052,.314,.021),'wood')
    for s in (-1,1):
        box(p,(-.562,y+s*.085,.069),(1.792,.023,.026),'edge')
        for x in (-1.412,.28):
            box(p,(x,y+s*.085,.11),(.053,.052,.102),'steel')
    for x in (-1.412,.28):box(p,(x,y,.162),(.057,.29,.056),'wood')
    wagon(p,-1.077,y,False)
    wagon(p,-.569,y,True)
    # Broken coal fragments over an asymmetric stockpile skirt.
    x,y=-.065,-.683
    heap(p,x,y,.042,.461,.426,.371,26,6)
    rr=random.Random(8141)
    for j in range(115):
        a=rr.random()*2*pi
        d=rr.uniform(.11,1.1) if j<89 else rr.uniform(.92,1.15)
        u=x+.427*d*math.cos(a)-.049*(1-d)
        v=y+.394*d*math.sin(a)+.045*(1-d)
        if u>.402 or v< -1.091 or (u<-.023 and v>-.467):continue
        r=rr.uniform(.018,.063)*(1 if j<89 else .49)
        h=.042+max(0,.35*(1-d))
        q=V((u,v,h))
        A=q+Z*r*1.04+X*r*.32
        B=q-Z*min(r*1.4,h-.039)
        pts=[q+r*V((math.cos(2*pi*i/4+a),math.sin(2*pi*i/4+a),rr.uniform(-.21,.34))) for i in range(4)]
        for i in range(4):
            p.face([pts[i-1],pts[i],A],rr.choice(['coal','coal','coal2','pit']))
            p.face([pts[i],pts[i-1],B],'coal')
    # Timber dunnage, oil cans and the floodlight by the delivery lane.
    for j in range(4):
        for k in range(3 if j<3 else 2):
            x=1.208+.094*k
            box(p,(x,.086+rr.uniform(-.029,.029),.079+.074*j),(.088,rr.uniform(.552,.62),.071),'wood')
    for y in (-.1,.254):box(p,(1.263,y,.341),(.209,.03,.013),'edge')
    barrel(p,1.395,-.882,'drum')
    barrel(p,1.410,-.747,'oxide')
    barrel(p,1.393,-.611,'drum')
    x,y=1.326,-.383
    box(p,(x,y,.095),(.137,.14,.105),'concrete')
    post(p,x,y,.144,.32,.049,'edge',8)
    tube(p,(x,y,.306),(x,y,1.189),.028,'flange',8,.018)
    box(p,(x,y,1.189),(.241,.046,.033),'edge')
    for k in (-1,1):
        rot=Matrix.Rotation(-k*.26,3,'Z')@Matrix.Rotation(.62,3,'X')
        c=V((x+k*.076,y-.032,1.235))
        box(p,c,(.127,.062,.092),'steel',rot)
        box(p,c-rot@Y*.033,(.099,.009,.07),'lamp',rot)

def states():
    p=add_part('Scaffold')
    box(p,(0,0,.021),(3,3,.042),'fresh')
    # Separate lifts around the two main work areas.
    def wrap(x0,x1,y0,y1,n,z):
        c=[V((x,y,.042)) for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]]
        for i,a in enumerate(c):
            b=c[(i+1)%4]
            v=(b-a).normalized()
            side=Z.cross(v)
            for j in range(n):
                u=a.lerp(b,j/n);w=a.lerp(b,(j+1)/n)
                beam(p,u,u+Z*(z+.213),.027,.027,'flange',True)
                beam(p,u+.146*side,u+.146*side+Z*(z+.031),.024,.024,'steel')
                box(p,u+Z*.024,(.074,.074,.048),'raw')
                beam(p,u-.017*side+Z*z,u+.18*side+Z*z,.027,.023,'edge')
                beam(p,u+Z*(z if j%2 else .102),w+Z*(.102 if j%2 else z),.017,.016,'steel')
                if (i,j)!=(2,1):
                    for k in range(2):
                        q=side*(.049+k*.071)+Z*(z+.023)
                        start=.159 if j==0 and i%2 else .005
                        end=.159 if j==n-1 and i%2 else .006
                        beam(p,u+q+start*v,w+q-end*v,.066,.024,'wood',True)
            for h in (z*.52,z,z+.194):
                beam(p,a+Z*h,b+Z*h,.021,.022,'flange')
    wrap(-1.431,.017,-.354,1.416,2,.694)
    wrap(.243,1.393,.348,1.421,1,1.226)
    for x in (.243,1.393):
        for i in range(2):
            beam(p,(x,.362,.689+i*.391),(x,1.41,.689+i*.391),.023,.025,'steel')
    for y in (.358,1.415):
        for k in (-1,1):
            a=(.818+.408*k,y,.045);b=(.818+.29*k,y,1.239)
            bar(p,a,b,.052,.058,'steel')
            beam(p,(.818+.346*k,y,.658),(.818+.571*k,y,.658),.034,.039,'flange')
        bar(p,(.26,y,.65),(1.36,y,.65),.03,.041,'flange')
    for x in (.442,1.078):
        for y in (-1.3,-.741):
            box(p,(x,y,.083),(.142,.151,.08),'raw')
    for j in range(3):
        t=(j+1)*.25
        a=V((.76,-.779,.952)).lerp(V((.822,.566,.469)),t)
        beam(p,a-.213*X,a+.213*X,.034,.036,'edge')
    for y in (.016,1.055):
        a=V((-1.274,y,.862))
        for x in (-1.274,-.707,-.14):
            beam(p,(x,y,.042),(x,y,.869),.046,.046,'steel')
        for i in range(4):
            beam(p,a+X*i*.2835+Z*(i%2)*.177,a+X*(i+1)*.2835+Z*(1-i%2)*.177,.035,.042,'steel')
        beam(p,a,a+X*1.134,.042,.036,'flange')
    for x in (-.99,-.424):beam(p,(x,-.049,1.045),(x,1.17,1.045),.037,.036,'flange',True)
    # Mine collar and part of the loading trestle under erection.
    box(p,(.82,.91,.093),(.81,.682,.102),'concrete')
    top(p,.82,.91,.145,.681,.531,'dark')
    for s in (-1,1):
        x=.76+s*.318
        for y in (-1.3,-.741):
            box(p,(x,y,.519),(.061,.061,.956),'steel')
        beam(p,(x,-1.3,.925),(x,-.741,.925),.049,.061,'flange')
        beam(p,(x,-1.3,.201),(x,-.741,.895),.028,.024,'steel')
        beam(p,(.76+s*.214,-.779,.952),(.822+s*.214,.566,.469),.041,.046,'steel')
    for y in (-1.299,-.744):beam(p,(.442,y,.933),(1.079,y,.933),.051,.04,'steel')
    ladder(p,-1.08,-.407,.046,.949,.124)
    for i in range(3):
        for j in range(3):
            box(p,(-.834,-1.141+j*.116,.071+i*.059),(.846-(i%2)*.047,.101,.057),'wood')
    rubble()

def rubble():
    r=add_part('Rubble')
    rr=random.Random(91)
    box(r,(0,0,.02),(3,3,.04),'slab')
    # Collapsed ground and spilled slack.
    for x,y,s,t,h,k in [(-.548,.326,.799,.962,.173,17),(.627,.755,.758,.584,.20,14),
                        (.69,-.83,.73,.553,.167,13),(-.066,-.699,.593,.558,.202,16)]:
        heap(r,x,y,.04,s,t,h,k,3)
        if k in (17,14):
            for j in range(5*k):
                r.skins[-j-1]=rr.choice(['raw','dark','raw','edge'])
    # Ripped sheets with a kink and ragged ends.
    for i,(x,y,ang,z) in enumerate([(-.92,.034,1.0,.085),(-.946,1.031,-.18,.091),(-.358,.871,.714,.172),
                 (-.384,-.337,-.419,.143),(.27,.164,2.331,.196),(.827,-.993,-.33,.106),(.901,.134,-1.163,.127)]):
        a=V((math.cos(ang),math.sin(ang),0));b=Z.cross(a)
        old=None
        for j in range(9):
            v=V((x,y,z))+b*(j-4)*.059+Z*((j%2)*.019+rr.uniform(-.006,.006))
            row=[v-a*rr.uniform(.26,.398)-Z*(z-.056),v+a*.038+Z*(.143-.009*j),v+a*rr.uniform(.259,.445)-Z*(.038-.011*j)]
            if old:
                for k in range(2):
                    r.face([old[k],old[k+1],row[k+1],row[k]],['wall','roof2','teamroof','wall2'][i%4])
            old=row
    for i in range(52):
        x=rr.uniform(-1.315,1.295); y=rr.uniform(-1.318,1.3)
        scale=rr.uniform(.039,.159)
        A=V((x,y,.039))
        u=V((math.cos(i*1.2),math.sin(i*1.2),0))*scale
        v=Z.cross(u)*.654
        base=[A-u-v,A+u-v,A+u+v,A-u+v]
        high=[A+(b-A)*rr.uniform(.59,.98)+Z*scale*rr.uniform(.63,1.72) for b in base]
        for j in range(4):r.face([base[j-1],base[j],high[j],high[j-1]],'raw')
        r.face(high,'concrete')
    # Fragments of the reinforced collar and overturned steelwork.
    for x,y in [(-.981,-.359),(-.58,1.265),(.807,1.263),(.73,-1.324)]:
        span_profile(r,[(x-.33,.04),(x+.331,.04),(x+.331,.151),(x+.115,.12),(x-.037,.213),(x-.21,.129),(x-.33,.235)],y,y+.124,'concrete')
        for j in (-1,1):
            a=V((x+j*.199,y+.067,.129))
            pathpipe(r,[a,a+.119*Z,a+.147*Z+X*.069],.008,'oxide',4)
    for a,b in [((-1.3,.72,.077),(.189,.18,.292)),((-.109,1.312,.122),(-.89,.251,.272)),
                ((-1.211,-1.212,.101),(-.138,-.688,.198)),((-.828,-.138,.194),(.47,-.62,.069)),
                ((.25,-1.26,.077),(1.22,-.34,.19)),((-.421,1.024,.103),(.83,1.129,.249))]:
        for k in (-1,1):bar(r,V(a)+k*Z*.031,V(b)+k*Z*.031,.08,.014,'oxide' if k==-1 else 'flange')
        beam(r,a,b,.019,.062,'edge')
    for x in (.673,1.102):bar(r,(x,-.699,.174),(x,1.25,.084),.059,.065,'steel')
    for j in range(7):
        beam(r,(.673+.429*(j%2),-.691+.276*j,.166-.012*j),(1.102-.429*(j%2),-.415+.276*j,.154-.012*j),.025,.027,'flange')
    # Supports under the tipped girders and a scatter of clinker.
    for x,y,z in [(-.843,.313,.201),(-.372,.322,.217),(-.349,-.389,.119),(.728,-.821,.136),
                  (-.812,-.961,.105),(.438,1.191,.152),(-.18,.279,.185)]:
        box(r,(x,y,.04+z*.5),(.177,.134,z),'raw',Matrix.Rotation(rr.uniform(-1.4,1.4),3,'Z'))
    for i in range(20):
        x=rr.uniform(-.454,.957);y=rr.uniform(-1.362,-1.031)
        a=V((x,y,.041));w=rr.uniform(.024,.071)
        q=[a+X*w,a+.6*w*Y,a-X*w,a-.7*w*Y]
        for j in range(4):r.face([q[j-1],q[j],a+Z*w],'coal')
    # Broken sheave on the caved-in frame.
    c=V((.703,.627,.235));u=V((1,0,-.4)).normalized();v=u.cross(Y)
    ring(r,c,v,.196,.244,'flange',16)
    tube(r,c-v*.061,c,.244,'steel',16,cap=False)
    tube(r,c,c-v*.061,.196,'edge',16,cap=False)
    for j in range(8):beam(r,c-.024*v,c-.024*v+.21*(u*math.cos(j*pi/4)+Y*math.sin(j*pi/4)),.026,.035,'steel')
    tube(r,c-v*.048,c+v*.035,.051,'edge',8)

def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=20
    s.cycles.use_denoising=True
    return s

def log(message): print(message,flush=True)

def assemble():
    root=bpy.data.objects.new('ChinaCoalMine',None)
    bpy.context.collection.objects.link(root)
    root.empty_display_size=.2
    skeys=list(SKINS)
    mats={k:bpy.data.materials.new('Bake_'+k) for k in skeys}
    objects={}
    islands=[]
    for name,p in parts.items():
        if not p.faces:
            obj=bpy.data.objects.new(name,None)
            bpy.context.collection.objects.link(obj)
            obj.location=p.pivot
            obj.parent=root
            obj.empty_display_size=.12
            objects[name]=obj
            continue
        me=bpy.data.meshes.new(name)
        me.from_pydata([V(t)-p.pivot for t in p.verts],[],p.faces)
        me.update()
        assert not me.validate(verbose=True), f'Invalid geometry in {name}'
        obj=bpy.data.objects.new(name,me)
        bpy.context.collection.objects.link(obj)
        obj.parent=root if p.parent=='ChinaCoalMine' else objects[p.parent]
        parentpivot=V((0,0,0)) if p.parent=='ChinaCoalMine' else parts[p.parent].pivot
        obj.location=p.pivot-parentpivot
        objects[name]=obj
        local=list(dict.fromkeys(p.skins))
        for k in local:me.materials.append(mats[k])
        dust=me.attributes.new('Dust exposure','FLOAT','FACE')
        dust.data.foreach_set('value',[.30 if name=='Rubble' else .55 if name=='Scaffold' else 1.0]*len(me.polygons))
        me.uv_layers.new(name='Atlas')
        for k in ('EdgeA','EdgeB'):
            me.uv_layers.new(name=k,do_init=False)
        # Choose a stable basis in the face plane. Packing each polygon
        # separately permits sharp panel edges and zero UV overlap.
        ea=me.uv_layers['EdgeA'].data; eb=me.uv_layers['EdgeB'].data
        for i,poly in enumerate(me.polygons):
            poly.material_index=local.index(p.skins[i])
            poly.use_smooth=p.smooth[i]
            n=poly.normal.copy()
            pp=[V(p.verts[v]) for v in poly.vertices]
            # The longest physical edge keeps narrow diagonal braces narrow.
            edges=[pp[(j+1)%len(pp)]-q for j,q in enumerate(pp)]
            u=max(edges,key=lambda a:a.length_squared).normalized()
            v=n.cross(u).normalized()
            xx=[q.dot(u) for q in pp]; yy=[q.dot(v) for q in pp]
            xmin,xmax=min(xx),max(xx); ymin,ymax=min(yy),max(yy)
            w=max(.0001,xmax-xmin); h=max(.0001,ymax-ymin)
            uv=[(a-xmin,b-ymin) for a,b in zip(xx,yy)]
            if h>w:
                uv=[(v,w-u) for u,v in uv];w,h=h,w
            for li,(a,b) in zip(poly.loop_indices,uv):
                ea[li].uv=(a,b); eb[li].uv=(max(0,w-a),max(0,h-b))
            # Reserve the finest resolution for the visible building envelope.
            # Hidden horizontal faces and sub-centimetre hardware get less space.
            factor=1.0
            if n.z<-.65:factor=.28
            elif p.skins[i] in ('wall','wall2','roof','roof2','teamroof','glass','team') and min(w,h)>.06 and name!='Rubble':factor=2.6
            elif name in ('Scaffold','Rubble'):factor=.5
            elif p.skins[i]=='slab':factor=1.25
            elif min(w,h)<.029:factor=.88
            if factor!=1:
                w*=factor;h*=factor;uv=[(a*factor,b*factor) for a,b in uv]
            islands.append((me,i,uv,w,h))
    def pack(density,apply=False):
        # Shelf bins, tallest first. Save a two-texel gutter around every island.
        from bisect import bisect_left,insort
        rows=[]; by_width=[]; ymax=0
        rects=[(max(2,math.ceil(h*density))+5,max(2,math.ceil(w*density))+5,j) for j,(_,_,_,w,h) in enumerate(islands)]
        for sh,sw,j in sorted(rects,reverse=True):
            pos=bisect_left(by_width,(sw,-1))
            if pos==len(by_width):
                if ymax+sh>SIZE or sw>SIZE:return False
                row=len(rows); rows.append([0,ymax]);ymax+=sh
            else:
                _,row=by_width.pop(pos)
            x,y=rows[row];rows[row][0]+=sw
            insort(by_width,(SIZE-rows[row][0],row))
            if apply:
                me,i,uv,w,h=islands[j]; layer=me.uv_layers['Atlas'].data
                for li,(a,b) in zip(me.polygons[i].loop_indices,uv):
                    layer[li].uv=((x+2.5+a*max(1.9/w,density))/SIZE,(y+2.5+b*max(1.9/h,density))/SIZE)
        return True
    lo,hi=25,260
    for _ in range(10):
        mid=(lo+hi)*.5
        if pack(mid):lo=mid
        else:hi=mid
    assert pack(lo,True)
    log(f'Packed {len(islands)} unique face islands at {lo:.1f} texels/tile')
    for obj in objects.values():
        if obj.type!="MESH":continue
        obj.data.uv_layers.active_index=0
        obj.data.uv_layers[0].active_render=True
    return root,objects,mats

class Graph:
    def __init__(self,mat):
        mat.use_nodes=True
        self.nt=mat.node_tree;self.nt.nodes.clear()
    def node(self,kind):
        return self.nt.nodes.new(kind)
    def set(self,n,key,v):
        if isinstance(v,bpy.types.NodeSocket): self.nt.links.new(v,n.inputs[key])
        else:n.inputs[key].default_value=v
    def math(self,op,a,b=0):
        n=self.node('ShaderNodeMath');n.operation=op
        self.set(n,0,a);self.set(n,1,b);return n.outputs[0]
    def xyz(self,value):
        n=self.node('ShaderNodeSeparateXYZ');self.set(n,0,value);return n.outputs
    def scale(self,pos,vec):
        n=self.node('ShaderNodeVectorMath');n.operation='MULTIPLY'
        self.set(n,0,pos);self.set(n,1,vec);return n.outputs[0]
    def noise(self,pos,scale,detail=2):
        n=self.node('ShaderNodeTexNoise');self.set(n,'Vector',pos)
        self.set(n,'Scale',scale);self.set(n,'Detail',detail);return n.outputs['Fac']
    def mix(self,a,b,f):
        n=self.node('ShaderNodeMixRGB');self.set(n,0,f);self.set(n,1,a);self.set(n,2,b);return n.outputs[0]
    def ramp(self,f,low,high,a,b):
        n=self.node('ShaderNodeMapRange');n.clamp=True
        for i,v in enumerate((f,low,high,a,b)):self.set(n,i,v)
        return n.outputs[0]
    def tint(self,col,f):
        n=self.node('ShaderNodeVectorMath');n.operation='SCALE'
        self.set(n,0,col[:3] if isinstance(col,tuple) else col);self.set(n,'Scale',f);return n.outputs[0]

def bake(objects,mats):
    image=bpy.data.images.new('Coal Mine • field finish',width=SIZE,height=SIZE,alpha=False)
    image.colorspace_settings.name='sRGB'
    for key,mat in mats.items():
        g=Graph(mat);m=g.math
        geo=g.node('ShaderNodeNewGeometry')
        pos=geo.outputs['Position']; xyz=g.xyz(pos); norm=g.xyz(geo.outputs['True Normal'])
        grain=g.noise(pos,179,2); cloud=g.noise(pos,3.8,4)
        exposure=g.node('ShaderNodeAttribute');exposure.attribute_name='Dust exposure'
        col=g.tint(linear(SKINS[key][1]),m('ADD',.76,m('ADD',m('MULTIPLY',.32,cloud),m('MULTIPLY',.16,grain))))
        if key in ('wall','wall2','door','roof','roof2','teamroof'):
            roofing=key in ('roof','roof2','teamroof')
            if roofing:
                lateral=xyz['Y']
                streak=g.noise(g.scale(pos,(1.6,25,2.3)),3.1,3)
            else:
                lateral=m('ADD',m('MULTIPLY',xyz['X'],m('ABSOLUTE',norm['Y'])),m('MULTIPLY',xyz['Y'],m('ABSOLUTE',norm['X'])))
                streak=g.noise(g.scale(pos,(24,24,1.15)),3.2,3)
            if key!='door':
                wave=m('COSINE',m('MULTIPLY',lateral,2*pi/(.0332 if roofing else .036)))
                col=g.tint(col,g.ramp(wave,-1,1,.718,1.095))
            if roofing:
                rust=g.ramp(streak,.49,.73,0,.77)
                col=g.mix(col,linear('695441'),m('MULTIPLY',rust,g.ramp(cloud,.28,.65,.23,.99)))
                # Raised laps divide the long roof slopes into replaceable pans.
                yy=m('FRACT',m('DIVIDE',m('ADD',xyz['Y'],.31),.332))
                lap=g.ramp(yy,.0,.020,.57,0)
                col=g.mix(col,linear('4b4b40'),lap)
                xx=m('FRACT',m('DIVIDE',m('ADD',xyz['X'],1.41),.7))
                fastx=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('SUBTRACT',xx,.05),13.96)))
                fasty=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz['Y'],.31),pi/.083)))
                heads=m('MULTIPLY',g.ramp(fastx,.035,.12,.76,0),g.ramp(fasty,.045,.21,1,0))
                col=g.mix(col,linear('4e5045'),heads)
                # Dark streaks fan out from wind-blown dust caught in each valley.
                to_lip=m('MINIMUM',xx,m('SUBTRACT',1,xx))
                dirt=g.ramp(to_lip,.029,.255,.97,0)
                channel=g.ramp(wave,-1,.12,.62,.015)
                sand=m('MULTIPLY',channel,g.ramp(streak,.24,.62,.63,.11))
                col=g.mix(col,linear('aa9672'),sand)
                col=g.mix(col,linear('705941'),m('MULTIPLY',dirt,g.ramp(streak,.18,.69,.18,.84)))
                col=g.tint(col,m('SUBTRACT',1,m('MULTIPLY',dirt,g.ramp(cloud,.13,.81,.24,.71))))
                ridge=g.ramp(m('ABSOLUTE',m('SUBTRACT',xx,.5)),.04,.137,.4,0)
                col=g.mix(col,linear('544c3b'),m('MULTIPLY',ridge,g.ramp(streak,.4,.68,0,.89)))
                # Dust retained behind the rolled laps and stack flashing.
                bx=m('SUBTRACT',xyz['X'],-1.26);by=m('SUBTRACT',xyz['Y'],1.119)
                near_stack=g.ramp(m('ADD',m('MULTIPLY',bx,bx),m('MULTIPLY',by,by)),.003,.077,.74,0)
                col=g.mix(col,linear('484333'),m('MULTIPLY',near_stack,g.ramp(streak,.17,.73,.41,1)))
                col=g.tint(col,g.ramp(cloud,.24,.76,.711,.951))
            else:
                dirt=m('MULTIPLY',g.ramp(streak,.42,.73,0,.63),g.ramp(xyz['Z'],.31,.775,.21,1))
                col=g.mix(col,linear('504c3e'),dirt)
                laps=m('ABSOLUTE',m('SINE',m('MULTIPLY',lateral,pi/.324)))
                col=g.tint(col,g.ramp(laps,.0,.074,.55,1))
                runoff=g.ramp(streak,.49,.76,.02,.57)
                col=g.mix(col,linear('524634'),m('MULTIPLY',runoff,g.ramp(xyz['Z'],.68,.808,.07,1)))
        elif key in ('coal','coal2','pit'):
            col=g.tint(col,g.ramp(g.noise(pos,104,4),.25,.74,.37,1.7))
        elif key=='wood':
            grainwood=g.noise(g.scale(pos,(1.7,27,41)),5.9,2)
            col=g.tint(col,g.ramp(grainwood,.22,.79,.62,1.2))
        elif key=='glass':
            dustline=g.noise(g.scale(pos,(3.1,25,1.7)),6.1,3)
            dirt=m('ADD',g.ramp(cloud,.29,.75,.025,.18),g.ramp(dustline,.44,.77,0,.26))
            col=g.mix(col,linear('7c8070'),dirt)
        elif key in ('concrete','raw','slab','fresh'):
            col=g.tint(col,g.ramp(g.noise(pos,76,3),.24,.78,.82,1.1))
        if key in ('slab','fresh'):
            joint=None
            for ax,off in [('X',.02),('Y',.018)]:
                v=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz[ax],off),pi/.737)))
                l=g.ramp(v,0,.019,.69,0)
                joint=l if joint is None else m('MAXIMUM',joint,l)
            col=g.mix(col,linear('57584c'),joint)
        if key=='slab':
            # Oil and tyre dust at the shutter, fire-blackened fines at the loading points.
            grit=g.noise(pos,36,4)
            spread=g.noise(pos,7.3,4)
            def spot(c,x,y,w,h,amount,color):
                dx=m('DIVIDE',m('SUBTRACT',xyz['X'],x),w);dy=m('DIVIDE',m('SUBTRACT',xyz['Y'],y),h)
                dist=m('ADD',m('MULTIPLY',dx,dx),m('MULTIPLY',dy,dy))
                jitter=m('ADD',m('MULTIPLY',grit,.94),m('MULTIPLY',spread,.94))
                fac=g.ramp(m('ADD',dist,jitter),.846,2.016,amount,0)
                return g.mix(c,linear(color),fac)
            for patch in [(-.234,-.583,.053,.384,.48),(-.553,-.541,.062,.458,.4),
                          (-.375,-.492,.151,.098,.93),(-.426,-.693,.053,.047,.79),
                          (.68,-1.128,.068,.532,.46),(1.115,-1.107,.074,.557,.42),
                          (-.607,-1.276,.994,.194,.41),(.828,.626,.64,.664,.48)]:
                col=spot(col,*patch,'423d34')
            for patch in [(-.057,-.695,.723,.693,.93),(.247,-.509,.604,.499,.79),
                          (.905,-.943,.577,.638,.81),(.911,-1.156,.274,.352,.87),
                          (.846,.059,.494,.562,.54),(-.583,-1.259,.299,.249,.58)]:
                col=spot(col,*patch,'272725')
            col=g.tint(col,g.ramp(grit,.21,.79,.74,1.17))
        if key not in ('coal','coal2','pit','glass','slab','fresh','lamp','rubber'):
            edgecomps=[]
            for uvname in ('EdgeA','EdgeB'):
                uv=g.node('ShaderNodeUVMap');uv.uv_map=uvname
                xy=g.xyz(uv.outputs[0]);edgecomps.append(m('MINIMUM',xy[0],xy[1]))
            edge=m('MINIMUM',*edgecomps)
            wear=m('MULTIPLY',g.ramp(edge,0,.017,.42,0),g.ramp(grain,.19,.81,.48,1))
            col=g.mix(col,linear('3b392f'),wear)
            dust=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',cloud,.18)),.132,.672,.78,0)
            col=g.mix(col,linear('a99a7d'),m('MULTIPLY',exposure.outputs['Fac'],m('MULTIPLY',dust,g.ramp(grain,.18,.85,.72,1))))
        out=g.node('ShaderNodeOutputMaterial');em=g.node('ShaderNodeEmission')
        g.set(em,'Color',col);g.set(out,'Surface',em.outputs[0])
        target=g.node('ShaderNodeTexImage');target.image=image;g.nt.nodes.active=target
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects.values():ob.select_set(ob.type=="MESH")
    bpy.context.view_layer.objects.active=objects['Hall']
    scene=bpy.context.scene
    scene.cycles.samples=1
    scene.render.bake.margin=2
    scene.render.bake.margin_type='EXTEND'
    log('Baking pigment, seams, runoff, edge wear, ground dust and oil into one 2048 atlas')
    result=bpy.ops.object.bake(type='EMIT',use_clear=True)
    if 'FINISHED' not in result: raise RuntimeError('Emission bake failed')
    jpeg=HERE/'.mine-atlas.jpg'
    image.filepath_raw=str(jpeg)
    image.file_format='JPEG'
    scene.render.image_settings.quality=88
    image.save(quality=88)
    # Reload the encoded JPEG so the exporter embeds these exact source bytes.
    bpy.data.images.remove(image)
    image=bpy.data.images.load(str(jpeg))
    image.name='Mine_FieldFinish'
    image.pack()
    return image

def finish_materials(objects,image):
    materials={}
    for name in dict.fromkeys(v[0] for v in SKINS.values()):
        mat=bpy.data.materials.new(name);mat.use_nodes=True
        sh=mat.node_tree.nodes.get('Principled BSDF')
        sh.inputs['Roughness'].default_value={'Steel':.80,'Dark':.87}.get(name,.91)
        sh.inputs['Metallic'].default_value={'Steel':.31,'Roof':.15,'TeamColor':.13}.get(name,.035)
        if image:
            tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=image
            mat.node_tree.links.new(tex.outputs['Color'],sh.inputs['Base Color'])
        else:
            sh.inputs['Base Color'].default_value=linear(next(c for n,c in SKINS.values() if n==name))
        materials[name]=mat
    for name,ob in objects.items():
        if ob.type!="MESH":continue
        me=ob.data
        me.uv_layers.remove(me.uv_layers['EdgeB'])
        me.uv_layers.remove(me.uv_layers['EdgeA'])
        me.attributes.remove(me.attributes['Dust exposure'])
        me.materials.clear()
        names=list(dict.fromkeys(SKINS[s][0] for s in parts[name].skins))
        for n in names:me.materials.append(materials[n])
        for i,p in enumerate(me.polygons):p.material_index=names.index(SKINS[parts[name].skins[i]][0])
    return materials

def make_ground():
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.006))
    ground=bpy.context.object;ground.name='Desert • preview only'
    mat=bpy.data.materials.new('Desert • preview only'); ground.data.materials.append(mat)
    g=Graph(mat)
    pos=g.node('ShaderNodeNewGeometry').outputs['Position']
    coarse=g.noise(pos,1.38,5); sand=g.noise(pos,137,2)
    sediment=g.noise(g.scale(pos,(2.9,.66,1)),3.2,3)
    c=g.mix(linear('a99a7f'),linear('bdab8d'),coarse)
    c=g.tint(c,g.ramp(sediment,.2,.8,.95,1.06))
    c=g.tint(c,g.ramp(sand,.23,.8,.88,1.07))
    sh=g.node('ShaderNodeBsdfPrincipled');g.set(sh,'Base Color',c);g.set(sh,'Roughness',.96)
    bump=g.node('ShaderNodeBump');g.set(bump,'Height',sand);g.set(bump,'Strength',.18);g.set(bump,'Distance',.007)
    g.set(sh,'Normal',bump.outputs[0])
    out=g.node('ShaderNodeOutputMaterial');g.set(out,'Surface',sh.outputs[0])
    # Shallow tyre ruts pass through the forecourt; their soft edges are
    # wind-eroded. Fine gravel clusters keep the ground close to game scale.
    g.set(bump,'Strength',.23)
    xy=g.xyz(pos);m=g.math
    lane=m('ABSOLUTE',m('SUBTRACT',m('ABSOLUTE',m('ADD',xy['X'],-.9)),.216))
    track=m('MULTIPLY',g.ramp(lane,.04,.105,.23,0),g.ramp(xy['Y'],-1.49,-1.39,1,0))
    g.set(sh,'Base Color',g.mix(c,linear('827760'),m('MULTIPLY',track,g.ramp(coarse,.24,.76,.34,1))))
    grit=Part('grit')
    rr=random.Random(247)
    for _ in range(120):
        cx,cy=rr.uniform(-5.4,5.4),rr.uniform(-5.4,5.4)
        for j in range(rr.randint(3,12)):
            x=cx+rr.gauss(0,.114);y=cy+rr.gauss(0,.105)
            if abs(x)<1.51 and abs(y)<1.51:continue
            radius=rr.uniform(.004,.021)*(.8 if j else 1.45)
            angle=rr.random()*pi
            base=[V((x+radius*math.cos(angle+2*pi*k/5)*1.35,y+radius*math.sin(angle+2*pi*k/5),-.006)) for k in range(5)]
            top=V((x+radius*.29,y-radius*.18,-.005+radius*.55))
            for k in range(5):grit.face([base[k],base[(k+1)%5],top],'raw')
    mesh=bpy.data.meshes.new('Alluvium');mesh.from_pydata(grit.verts,[],grit.faces)
    gravel=bpy.data.objects.new('Alluvium • preview only',mesh);bpy.context.collection.objects.link(gravel)
    gravel.data.materials.append(mat)
    return ground

def setup_render(scene):
    scene.render.engine='CYCLES';scene.cycles.samples=28
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.world=bpy.data.worlds.new('Desert sky')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.79,.85,1,1);bg.inputs['Strength'].default_value=.54
    bpy.ops.object.light_add(type='SUN',location=(-4,-5,8))
    sun=bpy.context.object;sun.name='Noon • preview only'
    sun.rotation_euler=V((-.303,.471,-1)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.05;sun.data.angle=math.radians(1.8);sun.data.color=(1,.934,.81)
    bpy.ops.object.camera_add()
    cam=bpy.context.object;cam.name='RTS view • preview only'
    elev=math.radians(50);bearing=math.radians(30)
    direction=V((math.cos(elev)*math.sin(bearing),-math.cos(elev)*math.cos(bearing),math.sin(elev)))
    def aim(target,scale):
        cam.location=V(target)+direction*10
        cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
        cam.data.type='ORTHO';cam.data.ortho_scale=scale
    scene.camera=cam
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    return aim, V((math.cos(bearing),math.sin(bearing),0))

def render_previews(scene,objects):
    make_ground();aim,right=setup_render(scene)
    for nm in ('Scaffold','Rubble'):objects[nm].hide_render=True
    aim((0,0,.483),4.87)
    scene.render.resolution_x=1472;scene.render.resolution_y=1336
    scene.render.filepath=str(HERE/'preview.png')
    log('Rendering completed facility')
    bpy.ops.render.render(write_still=True)
    for nm,obj in objects.items():obj.hide_render=nm not in ('Scaffold','Rubble')
    bpy.data.objects['Alluvium • preview only'].hide_render=True
    objects['Scaffold'].location=-right*2.195
    objects['Rubble'].location=right*2.195
    aim((0,0,.354),9.28)
    scene.render.resolution_x=1776;scene.render.resolution_y=800
    scene.render.filepath=str(HERE/'preview-states.png')
    log('Rendering construction and demolition states')
    bpy.ops.render.render(write_still=True)

def inspect_glb(path):
    data=path.read_bytes()
    magic,version,total=struct.unpack_from('<4sII',data,0)
    assert magic==b'glTF' and version==2 and total==len(data)
    chunk_len,chunk_type=struct.unpack_from('<II',data,12)
    assert chunk_type==0x4e4f534a
    doc=json.loads(data[20:20+chunk_len])
    return doc,data,20+chunk_len+8

def verify():
    scene=new_scene()
    bpy.ops.import_scene.gltf(filepath=str(FILE))
    bpy.context.view_layer.update()
    obs=sorted(bpy.context.scene.objects,key=lambda ob:ob.name)
    meshes=[o for o in obs if o.type=='MESH']
    def bounds(objs):
        coords=[o.matrix_world @ v.co for o in objs for v in o.data.vertices]
        return [tuple(round(f(p[i] for p in coords),5) for i in range(3)) for f in (min,max)]
    bbox=bounds(meshes)
    tris={}
    rows=[]
    for o in obs:
        if o.type=='MESH':
            o.data.calc_loop_triangles();tris[o.name]=len(o.data.loop_triangles)
            names=', '.join(sorted(m.name for m in o.data.materials))
        else:names='—'
        rows.append(f'| {o.name} | {o.parent.name if o.parent else "—"} | {tris.get(o.name,0):,} | {names} |')
    doc,data,blob=inspect_glb(FILE)
    mnames=sorted(m['name'] for m in doc['materials'])
    pmap={o.name:(o.parent.name if o.parent else None) for o in obs}
    total=sum(tris.values())
    log('Re-imported object / parent / triangles / materials\n'+'\n'.join(rows))
    log(f'Exact mesh bounds XYZ {bbox}; total {total}; file bytes {len(data)}; materials {mnames}')
    asset='ChinaCoalMine'
    assert set(pmap)=={asset,'Hall','Hall_Winding','Hall_Headframe','Hall_Loading','Hall_Trestle',
                       'Wheels','Wheel_1','Wheel_2','Conveyor','Scaffold','Rubble'}
    for name,parent in pmap.items():
        assert parent==(None if name==asset else 'Wheels' if name.startswith('Wheel_') else asset)
    assert sorted(mnames)==sorted(['Paint','Roof','Concrete','Steel','Dark','TeamColor'])
    assert len(data)<5_000_000
    assert 8000<=total<=16000 and max(tris['Scaffold'],tris['Rubble'])<=2000
    assert not any(doc.get(k) for k in ('animations','cameras','lights'))
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert not any('uri' in buf for buf in doc['buffers'])
    root=bpy.data.objects[asset]
    assert root.matrix_world.translation.length<1e-5
    def vectorfmt(t):return '('+', '.join(f'{v:.3f}' for v in t)+')'
    stages={}
    for name,items in [('Complete',[o for o in meshes if o.name not in ('Scaffold','Rubble')]),
                       ('Scaffold',[bpy.data.objects['Scaffold']]),('Rubble',[bpy.data.objects['Rubble']])]:
        low,high=bounds(items)
        stages[name]=vectorfmt(V(high)-V(low))
        log(f'{name} bounds: {low} .. {high}')
        assert all(abs(low[i]+1.5)<.0001 and abs(high[i]-1.5)<.0001 for i in (0,1))
        assert abs(low[2])<.0001 and high[2]<=2.4
        if name=='Rubble':assert high[2]<=.5
        if name=='Complete':assert high[2]>=2.2
    pivots=[]
    def as_gltf(t):return (t.x,t.z,-t.y)
    for name,expected,axis in [
            ('Wheels',V((TX,TY,AXLE)),'Axle centre, stationary parent'),
            ('Wheel_1',V((TX,WY[0],AXLE)),'Rotate about Blender Y / glTF −Z'),
            ('Wheel_2',V((TX,WY[1],AXLE)),'Rotate about Blender Y / glTF −Z'),
            ('Conveyor',BELT_A,'Upper belt travels toward glTF '+vectorfmt(as_gltf(BELT_B)))]:
        v=bpy.data.objects[name].matrix_world.translation
        assert (v-expected).length<.0001
        pivots.append(f'| {name} | {vectorfmt(v)} | {vectorfmt(as_gltf(v))} | {axis} |')
    log('Moving origins (Blender and glTF)\n'+'\n'.join(pivots))
    images=doc.get('images',[])
    for img in images:
        assert 'bufferView' in img and 'uri' not in img and img['mimeType']=='image/jpeg'
        bv=doc['bufferViews'][img['bufferView']];offset=blob+bv.get('byteOffset',0)
        assert data[offset:offset+2]==b'\xff\xd8'
        log(f"Image {img['name']} is JPEG in bufferView {img['bufferView']}; uri absent")
    assert len(images)<=1
    if images:
        assert any(tuple(image.size)==(2048,2048) for image in bpy.data.images)
        assert all('baseColorTexture' in m['pbrMetallicRoughness'] for m in doc['materials'])
    # Measure top-down tint coverage with the alternate states switched off.
    coords=[];triangles=[];tinted=[]
    for ob in meshes:
        if ob.name in ('Scaffold','Rubble'):continue
        offset=len(coords);coords.extend(ob.matrix_world @ v.co for v in ob.data.vertices)
        for tri in ob.data.loop_triangles:
            triangles.append(tuple(offset+i for i in tri.vertices))
            tinted.append(ob.data.materials[tri.material_index].name=='TeamColor')
    bvh=BVHTree.FromPolygons(coords,triangles,all_triangles=True)
    hits=0
    for iy in range(300):
        for ix in range(300):
            q=(-1.5+(ix+.5)/100,-1.5+(iy+.5)/100,3)
            _,_,face,_=bvh.ray_cast(q,(0,0,-1),4)
            hits+=face is not None and tinted[face]
    coverage=100*hits/(300**2)
    log(f'TeamColor covers {coverage:.1f}% of the finished footprint from directly overhead')
    assert 8<=coverage<=12
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            assert 'TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
    notes=[
        '# China Coal Mine','',
        'The twin gabled bays on the west side house the winding gear. Two sheaves lift the skips in the rear headframe. A rising conveyor feeds the drive-through bunker at the front. The forward roof sheets and the fascia panels on the headframe and bunker take the team tint.','',
        '## Verified export','',
        f'Blender {bpy.app.version_string} imported `coal-mine.glb` into a fresh factory scene. Triangle counts use the imported mesh triangles.','',
        f'- {total:,} triangles across all three states. The completed mine uses {total-tris["Rubble"]-tris["Scaffold"]:,}.',
        f'- {len(data):,} bytes ({len(data)/1048576:.2f} MiB).',
        f'- Combined Blender bounds in tiles run from {vectorfmt(bbox[0])} to {vectorfmt(bbox[1])}.',
        f'- Dimensions in Blender XYZ are {stages["Complete"]} complete, {stages["Scaffold"]} under construction and {stages["Rubble"]} destroyed.',
        '- All states share a ground-centred origin at (0, 0, 0). The front faces Blender −Y and glTF +Z. glTF is Y-up. One unit equals one tile.',
        '- Materials are '+', '.join(mnames)+'. The windows use a dusty blue-green patch of Dark.',
        f'- TeamColor covers {coverage:.2f}% of the completed footprint in a top-down 300 × 300 ray test.',
        (f'- The six materials share one UV layout and a baked 2048 × 2048 sRGB JPEG at quality 88. Image bufferView {images[0]["bufferView"]} has no URI. Each material sets roughness directly.' if images else '- Texture baking failed. The export uses flat PBR colours.'),
        '- The GLB contains no cameras, lights or animations. The desert ground appears only in the previews.','',
        '## Objects and states','',
        'The file exports all three states visible. Hide Scaffold and Rubble for the completed mine. Each alternate state includes its own slab, so display just Scaffold or just Rubble for those states.','',
        '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',*rows,'',
        '## Moving parts','', 'All positions below are relative to the root, including the parent offset for each wheel. The belt origin is the lower end of the upper strand.','',
        '| Object | Blender XYZ | glTF XYZ | Motion |','|---|---|---|---|',*pivots,'',
        '## Rebuild','', '`/opt/homebrew/bin/blender -b --factory-startup --python build.py`','',
        'The script builds the geometry, bakes the atlas, exports, runs the checks in a new Blender process and renders both previews. Both cameras use 50° elevation and the same bearing. Construction appears on the left and destruction on the right in the state preview.','',
        ('No known omissions. Roughness uses material values in place of the optional map.' if images else 'The texture bake was unavailable.'),''
    ]
    (HERE/'NOTES.md').write_text('\n'.join(notes))

def main():
    scene=new_scene()
    build()
    log('Source triangle count: '+str({k:sum(len(f)-2 for f in p.faces) for k,p in parts.items()}))
    root,objects,mats=assemble()
    try:image=bake(objects,mats)
    except RuntimeError as exc:
        log(f'Pigment baking failed: {exc}');image=None
    finish_materials(objects,image)
    # Only asset objects exist at export time. Staging is added afterwards.
    bpy.ops.export_scene.gltf(filepath=str(FILE),export_format='GLB',export_apply=True,
        export_yup=True,export_animations=False,export_cameras=False,export_lights=False,
        export_materials='EXPORT',export_keep_originals=False,export_image_format='AUTO',
        export_image_quality=88,export_texcoords=True,export_normals=True,export_tangents=False)
    if (HERE/'.mine-atlas.jpg').exists():(HERE/'.mine-atlas.jpg').unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    render_previews(scene,objects)

if __name__=='__main__':
    parts={}
    if '--verify' in sys.argv:verify()
    else:main()
