"""China Planning Bureau. Run with blender -b --factory-startup --python build.py."""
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
FILE = HERE / 'planning-bureau.glb'
SIZE = 2048
pi = math.pi
V = Vector

# The variant skins are baked into a single atlas. Only the six parent
# materials in this palette survive into the exported scene.
SKINS = {
    'wall': ('Paint', '777e6e'), 'wall2': ('Paint', '6c7364'),
    'roof': ('Roof', '848778'), 'roof2': ('Roof', '777c70'),
    'teamroof': ('TeamColor', '7e807e'), 'team': ('TeamColor', '787c77'),
    'steel': ('Steel', '51553e'), 'edge': ('Steel', '464941'),
    'flange': ('Steel', '696c55'), 'oxide': ('Steel', '695742'),
    'concrete': ('Concrete', 'a49c86'), 'slab': ('Concrete', '9a927d'),
    'raw': ('Concrete', '817e70'), 'dark': ('Dark', '383b34'),
    'rubber': ('Dark', '393a33'), 'glass': ('Dark', '3e5553'),
    'reflector': ('Paint', 'a4a592'), 'wood': ('Paint', '89785e'),
    'drum': ('Paint', '666c55'), 'door': ('Paint', '737767'),
    'lamp': ('Dark', '9b9c83'), 'ceramic': ('Dark', '554d40'),
}

def linear(h):
    s = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in s)+(1,)

class Part:
    def __init__(self, name, pivot=(0,0,0), parent='ChinaPlanningBureau'):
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

def vent(p,x,y,z,w,h):
    box(p,(x,y,z),(w,.029,h),'edge')
    box(p,(x,y-.02,z),(w-.032,.017,h-.03),'dark')
    for j in range(6):
        box(p,(x,y-.034,z-h*.37+j*h*.144),(w-.045,.03,.012),'flange',Matrix.Rotation(-.25,3,'X'))
    for s in (-1,1): box(p,(x+s*w*.27,y-.046,z),(.009,.012,h-.03),'edge')

def add_part(name,pivot=(0,0,0),parent='ChinaPlanningBureau'):
    p=Part(name,pivot,parent); parts[name]=p
    return p

# Uncapped struts for steelwork whose ends are socketed in another piece.
def rod(p,a,b,r,skin='steel',n=4):
    tube(p,a,b,r,skin,n,cap=False)

def ring(p,c,u,v,profile,n=20,smooth=False):
    # Surface of revolution from an ordered (radius, axial distance, finish)
    # section. Winding gives a front-facing surface for inward travel.
    c,u,v=V(c),V(u),V(v)
    z=u.cross(v)
    axes=[u*math.cos(j*2*pi/n)+v*math.sin(j*2*pi/n) for j in range(n)]
    last=None
    for rad,dist,skin in profile:
        row=[c+z*dist+r*rad for r in axes]
        if last:
            for j in range(n):
                k=(j+1)%n
                pts=[last[j],last[k],row[k],row[j]]
                if rad==0:pts.pop()
                p.face(pts,skin,smooth)
        last=row

X=(1,0,0)
Y=(0,1,0)
Z=V((0,0,1))
ROOT='ChinaPlanningBureau'
FANS=[(-1.085+.446*i,-.866,.691) for i in range(5)]
DISH=(-.961,.700,1.589)
NORMAL=V((-.222,-.818,.532)).normalized()
REF_X=Z.cross(NORMAL).normalized()
REF_Y=NORMAL.cross(REF_X)

def light(p,x,y,z):
    bar(p,(x,y,z-.025),(x,y-.057,z),.012,.016,'edge')
    box(p,(x,y-.064,z),(.081,.044,.023),'edge',Matrix.Rotation(-.36,3,'X'))
    box(p,(x,y-.071,z-.010),(.066,.036,.009),'lamp',Matrix.Rotation(-.36,3,'X'))

def office(h):
    # Three suspended rows of windows. Continuous recessed glazing wraps
    # around the core behind the projecting concrete brise-soleil.
    x,y=-.575,.775
    w,d=1.416,1.02
    def mass(z0,z1,skin,off=0):
        box(h,(x,y,(z0+z1)/2),(w+off,d+off,z1-z0),skin)
    mass(.041,.168,'raw',.044)
    mass(.164,.365,'concrete')
    for j in range(3):
        z=.365+j*.356
        mass(z,z+.193,'glass',-.037)
        mass(z+.193,z+.356,'concrete')
        mass(z+.186,z+.218,'concrete',.101)
        mass(z-.015,z+.009,'raw',.033)
        for side in (-1,1):
            # Recessed mullions and the deeper, wider concrete fins
            for k in range(-4,5):
                x0=x+k*.135
                fin=k%2==1
                box(h,(x0,y+side*(d/2+(.018 if fin else -.012)),z+.096),
                    (.031 if fin else .013,.095 if fin else .023,.202),'raw' if fin else 'edge')
            for k in range(-2,3):
                if j==0 and side==1:continue
                fin=k%2==0
                box(h,(x+side*(w/2+(.02 if fin else -.011)),y+k*.151,z+.096),
                    (.097 if fin else .022,.035 if fin else .014,.202),'concrete' if fin else 'edge')
    # Corner piers and a deep roof fascia above the top floor.
    for sx in (-1,1):
        for sy in (-1,1):
            box(h,(x+sx*.661,y+sy*.466,.748),(.111,.109,1.36),'concrete')
    mass(1.412,1.454,'raw',.085)
    mass(1.454,1.466,'roof2',.025)
    for s in (-1,1):
        box(h,(x,y+s*.518,1.483),(1.47,.034,.065),'concrete')
        box(h,(x+s*.716,y,1.483),(.036,1.013,.065),'concrete')
        box(h,(x,y+s*.518,1.519),(1.473,.046,.012),'flange')
        box(h,(x+s*.716,y,1.519),(.046,1,.012),'flange')
    # Service stair column, slits and drain standpipe on the western end
    box(h,(-1.323,.93,.779),(.115,.379,1.457),'raw')
    for z in (.435,.791,1.147):
        box(h,(-1.385,.93,z),(.013,.235,.064),'glass')
    box(h,(-1.318,.93,1.522),(.152,.406,.035),'concrete')
    for x0 in (-1.245,.095):
        rod(h,(x0,.188,.13),(x0,.188,1.45),.016,'flange',7)
        for z in (.262,.976,1.339):
            box(h,(x0,.221,z),(.041,.087,.016),'edge')
    # Secondary double door facing the service court
    box(h,(-.265,.25,.194),(.289,.06,.3),'edge')
    for s in (-1,1):
        box(h,(-.265+s*.066,.213,.194),(.125,.022,.28),'door')
        box(h,(-.265+s*.066,.2,.26),(.086,.01,.068),'glass')
    box(h,(-.265,.156,.351),(.376,.221,.02),'flange')

def aerials(h):
    # Common conduit rack, four identical whip assemblies and their saddles.
    for y in (1.14,1.211):
        box(h,(-.776,y,1.487),(.997,.025,.042),'edge')
    for j in range(4):
        x=-1.181+j*.265
        box(h,(x,1.176,1.523),(.105,.135,.045),'flange')
        post(h,x,1.176,1.538,1.62,.033,'edge',7)
        rod(h,(x,1.176,1.62),(x,1.176,1.935),.016,'flange',6)
        post(h,x,1.176,1.905,1.977,.022,'ceramic',6)
        tube(h,(x,1.176,1.977),(x,1.176,2.139),.008,'edge',5,.004)
        rod(h,(x,1.176,1.697),(x,1.084,1.471),.007,'steel')
    # Tapered four-legged lattice with alternating diagonals
    x,y=-.046,1.11
    box(h,(x,y,1.485),(.241,.237,.038),'raw')
    def node(i,j):
        a,b=((-1,-1),(1,-1),(1,1),(-1,1))[i%4]
        r=.092-j*.014
        return (x+a*r,y+b*r,1.502+j*.115)
    for i in range(4):
        rod(h,node(i,0),node(i,5),.012,'flange',5)
        for j in range(5):
            rod(h,node(i,j),node(i+1,j),.008,'steel')
            rod(h,node(i,j+(j%2)),node(i+1,j+1-(j%2)),.009,'steel')
    box(h,(x,y,2.079),(.096,.096,.029),'flange')
    post(h,x,y,2.088,2.213,.016,'edge',6)
    post(h,x,y,2.21,2.282,.007,'flange',5)
    for s in (-1,1):
        box(h,(x+.056*s,y,2.012),(.079,.018,.017),'steel')
        box(h,(x+.094*s,y,2.034),(.032,.059,.164),'door')

def reflector(h):
    x,y,z=DISH
    box(h,(x,y,1.49),(.341,.341,.05),'raw')
    tube(h,(x,y,1.512),DISH,.137,'steel',16,.09)
    post(h,x,y,1.561,z,.116,'edge',16)
    p=add_part('Dish',DISH)
    post(p,x,y,z,z+.034,.112,'flange',16)
    n,u,v=NORMAL,REF_X,REF_Y
    axle=V((x,y,1.861))
    c=axle+n*.055
    # A pressed shell, rolled metal rim, and segmented parabolic interior.
    R=.333
    def point(r,t,h=0):
        return c+(u*math.cos(t)+v*math.sin(t))*r+n*(.104*(r/R)**2+h)
    profile=[(.045,-.010,None),(.167,.014,'flange'),(.254,.049,'flange'),(R,.094,'flange'),
             (R,.109,'edge'),(.319,.110,'flange'),(.317,.094,'edge')]
    for r in (.267,.212,.158,.105,.051,0):
        profile.append((r,.104*(r/R)**2,'reflector'))
    ring(p,c,u,v,profile,28,True)
    for j in range(12):
        t=2*pi*j/12
        for a,b in ((.056,.204),(.204,.315)):
            rod(p,point(a,t,-.016),point(b,t,-.016),.009,'steel')
    # Azimuth bearing and fork sit behind the shell
    tube(p,axle-u*.165,axle+u*.165,.036,'edge',10)
    tube(p,axle-n*.04,c+n*.004,.078,'edge',12,.055)
    tube(p,c+n*.004,c+n*.013,.046,'flange',12,.031)
    for s in (-1,1):
        foot=V((x,y,z+.023))+u*s*.069
        q=axle+u*s*.127
        bar(p,foot,q,.049,.058,'steel')
        bar(p,foot+n*.047,q,.023,.026,'flange')
        tube(p,q+u*s*.028,q+u*s*.048,.029,'flange',8)
    # Feed and tripod. The braces attach to the rolled rim.
    for j in range(3):
        t=2*pi*j/3+pi*.5
        rod(p,point(.321,t,.004),c+n*.281,.007,'edge',6)
    tube(p,c+n*.227,c+n*.29,.047,'edge',12,.026)
    tube(p,c+n*.289,c+n*.344,.031,'flange',10)
    tube(p,c+n*.343,c+n*.353,.023,'dark',10)

def gantry(h):
    y=.531
    for x in (-.446,.042):
        box(h,(x,.656,1.486),(.053,.686,.039),'steel')
        box(h,(x,.656,1.512),(.022,.684,.014),'edge')
        for y0 in (.335,.978):
            box(h,(x,y0,1.536),(.061,.034,.042),'oxide')
        box(h,(x,y,1.545),(.067,.32,.05),'flange')
        for s in (-1,1):
            q=y+.118*s
            tube(h,(x-.039,q,1.54),(x+.039,q,1.54),.028,'edge',8)
            bar(h,(x,q,1.558),(x,y+s*.031,1.808),.039,.043,'steel')
        box(h,(x,y,1.803),(.103,.134,.032),'flange')
    box(h,(-.204,y,1.863),(.662,.091,.097),'steel')
    for z in (1.815,1.917):
        box(h,(-.204,y,z),(.685,.122,.015),'flange')
    for j in range(4):
        box(h,(-.45+j*.165,y-.048,1.864),(.145,.011,.068),'team')
    box(h,(-.203,y,1.93),(.644,.098,.012),'team')
    # Winch motor, suspended block and train of hanging cables
    q=-.148
    box(h,(q,y,1.947),(.17,.156,.031),'steel')
    tube(h,(q-.066,y,1.993),(q+.067,y,1.993),.04,'edge',10)
    for s in (-1,1):
        box(h,(q+s*.065,y,1.977),(.018,.105,.077),'flange')
        rod(h,(q+s*.025,y,1.817),(q+s*.025,y,1.679),.004,'dark')
    box(h,(q,y,1.682),(.073,.05,.045),'flange')
    pathpipe(h,[(q,y,1.664),(q,y,1.639),(q+.015,y,1.628),(q+.032,y,1.634),(q+.034,y,1.648)],.006,'edge',5)
    box(h,(-.203,y+.105,1.821),(.663,.091,.025),'steel')
    rail(h,(-.52,y+.144,1.827),(.107,y+.144,1.827),.116,4)
    for i in range(4):
        pathpipe(h,[(-.471+.143*(i+t),y-.062,1.817-.044*math.sin(pi*t)) for t in (0,.25,.5,.75,1)],.004,'rubber',4)
    box(h,(-.322,.78,1.545),(.186,.18,.158),'wall')
    box(h,(-.322,.78,1.633),(.21,.196,.021),'flange')

def annex(h):
    # Double gable shop. One entire bay and the small service bridge above
    # the tower receive the team tint. Deep shared gutter between the bays.
    box(h,(.757,.716,.139),(1.209,1.213,.194),'concrete')
    box(h,(.757,.716,.506),(1.194,1.197,.547),'wall')
    box(h,(.757,.716,.246),(1.215,1.219,.031),'raw')
    for x in (.185,.754,1.331):
        for y in (.128,1.299):
            box(h,(x,y,.494),(.062,.06,.536),'flange')
            box(h,(x,y,.147),(.082,.079,.207),'raw')
    for y in (.521,.927):
        box(h,(1.352,y,.505),(.032,.036,.52),'wall2')
    for k in range(2):
        cx=.446+.618*k
        l,r=cx-.309,cx+.309
        skin='teamroof' if k==0 else 'roof'
        span_profile(h,[(l,.759),(r,.759),(cx,.931)],.117,1.315,'wall2')
        for s in (-1,1):
            eave=cx+s*.31
            # Roof skins with low trapezoidal standing laps
            a,b=sorted([(cx,.949),(eave,.786)])
            span_profile(h,[(a[0],a[1]-.021),(b[0],b[1]-.021),b,a],.067,1.358,skin)
            for j in range(12):
                y=.10+j*.11
                start=V((a[0],y,a[1]))
                end=V((b[0],y,b[1]))
                step=V((0,.006,0))
                lip=V((0,0,.007))
                h.face([start-step,end-step,end+lip,start+lip],skin)
                h.face([start+lip,end+lip,end+step,start+step],skin if j%3 else 'edge')
                if j%3==0:
                    # Small saddle washers on the sheet overlaps
                    for f in (.154,.842):
                        m=start.lerp(end,f)+lip
                        e=(end-start)*.026
                        h.face([m-e-step,m+e-step,m+e+step,m-e+step],'flange')
            for y in (.066,1.359):
                bar(h,(cx,y,.944),(eave,y,.78),.027,.037,'flange')
        box(h,(cx,.712,.948),(.052,1.316,.019),'roof2')
        box(h,(cx,.086,.772),(.594,.058,.037),'steel')
        box(h,(cx,.1,.829),(.181,.025,.07),'edge')
        for j in (-1,0,1):
            box(h,(cx,.082,.829+j*.019),(.163,.018,.008),'flange')
    for x in (.151,.755,1.364):
        box(h,(x,.713,.784),(.047,1.32,.035),'edge')
        box(h,(x,.713,.802),(.022,1.314,.004),'dark')
        rod(h,(x,.062,.132),(x,.062,.784),.016,'flange',6)
        box(h,(x,.08,.339),(.044,.068,.021),'edge')
    # Small loading hatch and shaded vent
    box(h,(1.054,.099,.335),(.408,.044,.577),'edge')
    box(h,(1.054,.07,.324),(.352,.02,.545),'door')
    for j in range(10):
        box(h,(1.054,.057,.084+j*.052),(.356,.011,.009),'wall2')
    box(h,(1.054,.045,.615),(.439,.113,.067),'steel')
    light(h,1.049,.086,.706)
    vent(h,.446,.101,.573,.372,.17)
    # Accessible ladder at outside gable drain
    for y in (.982,1.098):
        box(h,(1.409,y,.463),(.019,.015,.817),'flange')
        for z in (.225,.68):
            box(h,(1.38,y,z),(.064,.021,.02),'edge')
    for j in range(10):
        rod(h,(1.41,.978,.123+.078*j),(1.41,1.103,.123+.078*j),.009,'edge')

def data_shed(h):
    x,y=-.194,-.83
    box(h,(0,0,.021),(3,3,.042),'slab')
    box(h,(x,y,.123),(2.313,.747,.162),'concrete')
    box(h,(x,y,.373),(2.299,.735,.354),'wall')
    box(h,(x,y,.21),(2.317,.751,.026),'raw')
    box(h,(x,y,.553),(2.358,.796,.043),'steel')
    box(h,(x,y,.578),(2.344,.783,.021),'roof')
    for s in (-1,1):
        box(h,(x,y+.383*s,.596),(2.354,.023,.027),'flange')
        box(h,(x+s*1.163,y,.596),(.023,.759,.027),'flange')
    for x0 in (-1.324,-.876,-.43,.016,.286,.82,.934):
        for side in (-1,1):
            if side==1 and x0 in (.286,.82):continue
            box(h,(x0,y+.369*side,.364),(.036,.031,.357),'flange')
            box(h,(x0,y+.368*side,.124),(.053,.052,.159),'raw')
    for x0 in (-1.104,-.655,-.207):
        vent(h,x0,-1.207,.377,.337,.149)
    for x0 in (-1.322,.911):
        rod(h,(x0,-1.235,.081),(x0,-1.235,.555),.017,'flange',7)
        box(h,(x0,-1.228,.296),(.052,.035,.019),'edge')
    # End wall service intake
    box(h,(.963,-.868,.372),(.021,.418,.183),'dark')
    for j in range(7):
        box(h,(.979,-.868,.301+.023*j),(.025,.394,.011),'flange',Matrix.Rotation(-.24,3,'Y'))
    # Parallel coolant headers and cable tray north of the fan curb
    for y0,skin in [(-.592,'oxide'),(-.548,'flange')]:
        tube(h,(-.775,y0,.624),(.906,y0,.624),.019,skin,7)
    for j in range(6):
        box(h,(-.737+.321*j,-.57,.607),(.026,.116,.038),'edge')
    for y0 in (-1.144,-1.098):
        box(h,(x,y0,.611),(2.204,.013,.031),'edge')
    box(h,(x,-1.12,.604),(2.207,.046,.017),'oxide')
    for j in range(13):
        box(h,(-1.276+.18*j,-1.12,.624),(.012,.061,.012),'flange')

def cooling(h):
    # The dark wells are fixed. Seven pitched, swept blades and a centre
    # boss rotate as a unit inside each annular shroud.
    for i,(x,y,z) in enumerate(FANS):
        box(h,(x,y,.628),(.399,.393,.08),'wall2')
        box(h,(x,y,.663),(.418,.409,.023),'flange')
        c=V((x,y,z))
        ring(h,c,X,Y,[(.186,-.018,None),(.186,.027,'steel'),(.165,.027,'flange'),
                       (.165,-.015,'edge'),(0,-.015,'dark')],20)
        for sx in (-1,1):
            for sy in (-1,1):
                a=c+V((sx*.164,sy*.163,-.0165))
                # Shroud fixing lug with a raised lip
                t=V((.019*sx,.019*sy,0))
                b=V((-.012*sy,.012*sx,0))
                h.face([a-t-b,a+t-b,a+t+b+Z*.005,a-t+b+Z*.005],'edge')
        f=add_part('Fan_'+str(i+1),c,'Fans')
        for j in range(7):
            a=2*pi*j/7+i*.23
            radial=V((math.cos(a),math.sin(a),0))
            tangent=Z.cross(radial)
            def blade(r,t,d):return c+radial*r+tangent*t+Z*d
            # Fan planform and the small return on the leading edge.
            poly=[blade(.03,-.012,.003),blade(.111,-.041,.011),blade(.147,-.045,.012),
                  blade(.156,.009,-.004),blade(.123,.023,-.007),blade(.036,.015,-.006)]
            f.face(poly,'flange')
            f.face([poly[1],poly[0],poly[0]-Z*.006,poly[1]-Z*.006],'steel')
            f.face([poly[2],poly[1],poly[1]-Z*.006,poly[2]-Z*.006],'steel')
        tube(f,c-Z*.012,c+Z*.024,.046,'edge',10,.04)
        post(f,x,y,z+.024,z+.031,.022,'flange',8)

def gallery(h):
    # Enclosed belt over the yard, accessed from the middle storey. The
    # sheet roof and its clipped shoulders are on a continuous pitched axis.
    x=-.969
    p=V((x,-.524,.536))
    end=V((x,.281,.911))
    axis=end-p
    height=V((0,-axis.z,axis.y)).normalized()
    def pt(t,w,d):
        return p+axis*t+V((w,0,0))+height*d
    profile=[(-.153,0),(.153,0),(.153,.167),(.098,.228),(-.098,.228),(-.153,.167)]
    for i,(a,b) in enumerate(profile):
        u,v=profile[(i+1)%6]
        h.face([pt(0,a,b),pt(1.15,a,b),pt(1.15,u,v),pt(0,u,v)],
               ('edge','wall','roof2','roof','roof2','wall')[i])
    for s in (-1,1):
        for d in (0,.162):
            bar(h,pt(0,s*.152,d),pt(1.12,s*.152,d),.023,.027,'steel')
        bar(h,pt(0,s*.099,.229),pt(1.12,s*.099,.229),.015,.017,'flange')
    for t in (.0,.261,.528,.795,1.061):
        for (a,b),(u,v) in zip(profile[1:],profile[2:]+profile[:1]):
            bar(h,pt(t,a,b),pt(t,u,v),.019,.022,'edge')
    # Receiving hood and transfer housing
    box(h,(x,-.543,.643),(.364,.209,.164),'wall2')
    box(h,(x,-.554,.745),(.389,.203,.062),'flange')
    box(h,(x,.232,1.022),(.411,.121,.33),'steel')
    box(h,(x,.209,1.204),(.462,.209,.04),'roof2')
    for t in (.12,.38,.64,.90):
        bar(h,pt(t,-.098,.232),pt(t,.098,.232),.012,.009,'flange')
    for t in (.244,.732):
        q=pt(t,0,-.039)
        bar(h,q-V((.216,0,0)),q+V((.216,0,0)),.061,.06,'flange')
        for s in (-1,1):
            a=q+V((s*.147,0,0))
            b=V((x+s*.191,q.y,.063))
            box(h,(b.x,b.y,.07),(.099,.104,.057),'concrete')
            bar(h,b,a,.035,.038,'steel')
            bar(h,b.lerp(a,.15),q+V((-s*.14,0,-.088)),.018,.018,'flange')
            bar(h,a-Z*.101,a+V((0,-s*.105,-s*.049)),.021,.019,'steel')

def forecourt(h):
    x=.546
    box(h,(x,-1.21,.264),(.41,.049,.391),'edge')
    for s in (-1,1):
        dx=x+s*.091
        box(h,(dx,-1.24,.262),(.174,.024,.351),'door')
        box(h,(dx,-1.255,.32),(.128,.016,.134),'steel')
        box(h,(dx,-1.267,.32),(.11,.01,.109),'glass')
        box(h,(x+s*.034,-1.269,.21),(.01,.026,.054),'edge')
    for j in range(3):
        box(h,(x,-1.269-j*.064,.077-j*.011),(.459,.141,.071-j*.022),'concrete')
    box(h,(x,-1.334,.476),(.597,.285,.034),'steel',Matrix.Rotation(.082,3,'X'))
    box(h,(x,-1.334,.497),(.575,.275,.012),'teamroof',Matrix.Rotation(.082,3,'X'))
    for s in (-1,1):
        x0=x+s*.248
        bar(h,(x0,-1.221,.373),(x0,-1.414,.455),.018,.019,'flange')
        post(h,x+s*.312,-1.389,.043,.204,.019,'steel',7)
        light(h,x+s*.317,-1.218,.405)
    # Manifold rising to a junction box, next to the entrance.
    box(h,(.144,-1.218,.361),(.143,.072,.162),'wall2')
    for j in range(3):
        x0=.098+j*.048
        pathpipe(h,[(x0,-1.249,.309),(x0,-1.249,.222),(x0-.047,-1.249,.176),(x0-.047,-1.249,.091)],
                 .012,'flange' if j!=1 else 'oxide',6)
    light(h,-.878,-1.217,.508)

def power(h):
    # Oil-filled transformer with cooling fins, porcelain stacks and bus bars
    x,y=.368,-.172
    box(h,(x,y,.068),(.472,.356,.053),'raw')
    box(h,(x,y,.244),(.325,.224,.301),'wall2')
    for s in (-1,1):
        for i in range(7):
            box(h,(x-.131+i*.044,y+s*.122,.243),(.014,.079,.242),'flange')
        box(h,(x+s*.175,y,.202),(.046,.179,.203),'steel')
    box(h,(x,y,.397),(.408,.291,.035),'flange')
    for j in range(3):
        a=x+.12*(j-1)
        post(h,a,y,.413,.579,.016,'oxide',7)
        for i in range(3):
            tube(h,(a,y,.431+.042*i),(a,y,.455+.042*i),.037,'ceramic',7,.02)
        pathpipe(h,[(a,y,.575),(a,y+.044,.611),(a,.015,.565),(a,.119,.556)],.008,'dark',6)
    # The backup set shares the transformer pad's sunken raceway.
    x,y=-.479,-.253
    box(h,(x,y,.068),(.558,.286,.052),'raw')
    box(h,(x,y,.121),(.526,.26,.062),'edge')
    box(h,(x,y,.257),(.502,.241,.227),'drum')
    box(h,(x,y,.383),(.523,.267,.028),'flange')
    box(h,(x+.127,y,.397),(.177,.195,.02),'dark')
    for j in range(6):
        box(h,(x+.056+.028*j,y,.411),(.012,.192,.014),'steel')
    box(h,(x-.093,y-.126,.254),(.226,.016,.168),'dark')
    for j in range(5):
        box(h,(x-.093,y-.138,.193+j*.03),(.21,.017,.017),'flange')
    post(h,x-.159,y+.043,.395,.56,.03,'oxide')
    post(h,x-.159,y+.043,.432,.535,.041,'edge')
    tube(h,(x-.159,y+.043,.554),(x-.203,y+.043,.579),.023,'steel',8)
    for t in (0,.051):
        box(h,(-.003,-.228+t,.134),(.428,.016,.058),'flange')
    for j in range(7):
        box(h,(-.196+.064*j,-.204,.119),(.018,.068,.024),'steel')
    for t in (0,.02):
        box(h,(0,-.215+t,.145),(.431,.017,.017),'dark')
    # Welded perimeter fence with tension braces
    x=1.453
    for j in range(5):
        y=-.45+j*.31
        box(h,(x,y,.211),(.024,.024,.336),'flange')
        box(h,(x,y,.065),(.054,.054,.046),'raw')
        if j<4:
            rod(h,(x,y,.107),(x,y+.31,.344),.008,'steel')
            for k in range(1,6):
                rod(h,(x,y+k*.0517,.102),(x,y+k*.0517,.345),.005,'edge')
    for z in (.103,.349):
        box(h,(x,.17,z),(.022,1.263,.017),'steel')

def utility_cart(h):
    # Low two-seat electric service pickup, rear cargo tray, roll cage,
    # canvas top, split windscreen and inset wheel hubs.
    x,y=1.22,-.956
    box(h,(x,y,.119),(.245,.501,.071),'edge')
    box(h,(x,y,.157),(.274,.481,.047),'drum')
    box(h,(x,y-.186,.203),(.267,.11,.052),'wall2')
    box(h,(x,y-.244,.127),(.303,.042,.034),'steel')
    box(h,(x,y-.241,.183),(.148,.013,.048),'dark')
    box(h,(x,y+.09,.22),(.266,.023,.093),'flange')
    box(h,(x,y+.238,.22),(.268,.022,.093),'drum')
    box(h,(x,y+.166,.187),(.239,.131,.016),'raw')
    for s in (-1,1):
        a=x+s*.124
        for b in (y-.165,y+.16):
            tube(h,(a-.034,b,.105),(a+.034,b,.105),.065,'rubber',12)
            tube(h,(a+.034*s,b,.105),(a+.043*s,b,.105),.032,'flange',8)
        box(h,(x+s*.104,y-.244,.195),(.033,.015,.027),'lamp')
        box(h,(a,y+.162,.22),(.024,.151,.101),'drum')
        bar(h,(a,y-.157,.211),(a,y-.113,.394),.014,.014,'steel')
        box(h,(a,y+.065,.278),(.015,.015,.226),'steel')
        box(h,(x+s*.06,y+.021,.225),(.094,.051,.099),'rubber')
    box(h,(x,y-.135,.294),(.237,.012,.158),'glass',Matrix.Rotation(-.231,3,'X'))
    bar(h,(x,y-.161,.218),(x,y-.122,.38),.009,.012,'steel')
    for s in (-1,1):
        box(h,(x+s*.131,y-.033,.186),(.05,.142,.023),'steel')
        box(h,(x+s*.115,y-.035,.407),(.013,.245,.009),'steel')
        bar(h,(x+s*.122,y-.114,.331),(x+s*.159,y-.10,.346),.008,.009,'edge')
        box(h,(x+s*.16,y-.1,.345),(.027,.014,.035),'edge')
    box(h,(x,y-.035,.393),(.287,.248,.024),'flange')
    box(h,(x-.034,y+.167,.223),(.123,.093,.069),'wood')

def scaffold(h):
    p=add_part('Scaffold')
    # Staged lifts trace the separate buildings. Each bay has putlogs,
    # paired uprights on pads and plank courses of staggered lengths.
    def run(a,b,n,level,full=True):
        a,b=V((*a,0)),V((*b,0))
        along=(b-a).normalized()
        inner=Z.cross(along)
        for i in range(n):
            u=a.lerp(b,i/n)
            v=a.lerp(b,(i+1)/n)
            # Sloped concrete feet for the outside standards
            corners=[u+V((a,b,0)) for a,b in ((-.058,-.058),(.058,-.058),(.058,.058),(-.058,.058))]
            for j in range(4):
                p.face([corners[j],corners[(j+1)%4],u+Z*.061],'raw')
            rod(p,u+Z*.04,u+Z*(level+.185),.015,'flange',5)
            rod(p,u+inner*.129,u+inner*.129+Z*(level+.042),.014,'steel',3)
            rod(p,u-inner*.02+Z*level,u+inner*.153+Z*level,.017,'edge')
            if full:
                rod(p,u-inner*.02+Z*.437,u+inner*.153+Z*.437,.016,'edge')
            for j in range(2 if full else 1):
                step=Z*(level+.018)+inner*(.035+j*.064 if full else .065)
                cut=.132 if i==n-1 else .005
                bar(p,u+step+along*.009,v+step-along*cut,.058 if full else .116,.02,'wood')
            lo,hi=(.065,level) if i%2==0 else (level,.065)
            rod(p,u+Z*lo,v+Z*hi,.013,'steel')
        for z in (level,level+.15,.437) if full else (level,level+.15):
            rod(p,a+Z*z,b+Z*z,.013,'flange')
        rod(p,a+inner*.129+Z*level,b+inner*.129+Z*level,.015,'edge')
    def wrap(pts,ns,level,full):
        for a,b,n in zip(pts,pts[1:]+pts[:1],ns):
            run(a,b,n,level,full)
    wrap([(-1.42,.158),(.206,.158),(.206,1.41),(-1.42,1.41)],[3,2,3,2],1.081,True)
    wrap([(-1.415,-1.29),(1.054,-1.29),(1.054,-.367),(-1.415,-.367)],[4,1,4,1],.479,False)
    run((.206,.036),(1.42,.036),2,.669,False)
    run((1.42,.036),(1.42,1.395),2,.669,False)
    run((1.42,1.395),(.206,1.395),2,.669,False)
    rod(p,(.206,1.395,0),(.206,1.395,.863),.015,'flange')
    for y in (.266,1.288):
        for x in (.274,1.301):
            rod(p,(x,y,0),(x,y,.74),.036,'steel')
        for x in (.504,1.053):
            for s in (-1,1):
                rod(p,(x+s*.274,y,.73),(x,y,.891),.028,'steel')
            if y<1:rod(p,(x,.26,.891),(x,1.29,.891),.021,'flange')
    for x in (-1.08,-.833):
        rod(p,(x,-.498,.5),(x,.312,.88),.028,'steel')
        rod(p,(x,.312,0),(x,.312,.88),.031,'steel')
    for x in (-1.276,-.825,-.29,.068):
        rod(p,(x,.287,.44),(x,1.281,.44),.028,'flange')
    for y in (.287,1.281):
        rod(p,(-1.29,y,.435),(.078,y,.435),.029,'steel')
    for y in (.265,1.28):
        rod(p,(.78,y,0),(.78,y,.735),.033,'steel')

def rubble(h):
    r=add_part('Rubble')
    rr=random.Random(133)
    # Two ridges of broken masonry mark the caved-in floors. Scatter the
    # heavy fragments first, with light folded roofing on top.
    for x,y,rx,ry,ht in [(-.074,.51,1.294,.797,.31),(-.171,-.746,1.211,.552,.182)]:
        rings=[]
        for rad,z in ((1.,0),(.71,.46),(.37,.79)):
            rings.append([V((x+rx*rad*math.cos(i*pi/8)*rr.uniform(.88,1.08),
                             y+ry*rad*math.sin(i*pi/8)*rr.uniform(.89,1.08),
                             ht*z*rr.uniform(.72,1.16))) for i in range(16)])
        for i in range(16):
            k=(i+1)%16
            for a,b in zip(rings,rings[1:]):
                r.face([a[i],a[k],b[k]],'raw')
                r.face([a[i],b[k],b[i]],'raw' if i%3 else 'slab')
            r.face([rings[2][i],rings[2][k],(x,y,ht)],'raw')
    for j in range(66):
        x,y=rr.uniform(-1.26,1.26),rr.uniform(-1.215,1.216)
        radius=rr.uniform(.046,.153)
        z=.0
        if j%4==0:
            x,y=rr.uniform(-.86,.81),rr.uniform(.15,.79)
            z=.148
        n=rr.choice([4,5,5,6])
        a=rr.random()*pi
        foot=[];top=[]
        for i in range(n):
            t=a+2*pi*i/n
            q=V((math.cos(t)*1.23,math.sin(t),0))*rr.uniform(.67,1.15)*radius
            foot.append(V((x,y,z))+q)
            top.append(V((x+.019,y-.012,z+rr.uniform(.44,1.49)*radius))+q*.74)
        for i in range(n):
            k=(i+1)%n
            r.face([foot[i],foot[k],top[k],top[i]],'concrete' if i%3 else 'raw')
            r.face([top[i],top[k],V((x,y,z+radius*1.62))],'raw' if j%2 else 'concrete')
    for i,(x,y,z,a) in enumerate([(-.744,.44,.225,.94),(.47,.788,.229,-.43),(.865,.037,.155,.65),
                 (-.86,-.681,.142,-.606),(.302,-.815,.126,.114),(-.308,-.317,.199,1.25),(-.143,.446,.307,-.51)]):
        along=V((math.cos(a),math.sin(a),.12))
        side=Z.cross(along)
        seams=[]
        for j in range(8):
            q=V((x,y,z))+side*(j-3.5)*.052+Z*(j%2)*.025
            seams.append([q-along*rr.uniform(.276,.473)-Z*.05,q+Z*(.112-.011*j),
                          q+along*rr.uniform(.311,.455)-Z*(.027*j)])
        for a,b in zip(seams,seams[1:]):
            for k in range(2):
                r.face([a[k],a[k+1],b[k+1],b[k]],('wall','roof2','roof','wall2')[i%4])
    for j,(x,y,z,a) in enumerate([(-.553,.419,.326,.248),(.775,.449,.257,.856),(-.34,-.863,.178,-.36),
                            (.304,-.231,.191,-.814),(-1.083,-.158,.128,1.379),(.616,-.852,.147,.637)]):
        c=V((x,y,z))
        vec=V((math.cos(a)*.484,math.sin(a)*.484,.082*(-1)**j))
        bar(r,c-vec,c+vec,.017,.067,'edge')
        for s in (-1,1):
            q=c+Z*.034*s
            bar(r,q-vec,q+vec,.084,.017,'flange' if j%2 else 'oxide')
    # Cracked wall stubs and splayed reinforcing bars
    for x,y,w,z in [(-.772,1.193,.858,.29),(.788,1.213,.776,.179),(-1.007,-1.221,.547,.125),
                    (.451,-1.18,.665,.112),(-.366,.192,.716,.333)]:
        span_profile(r,[(x-w*.5,0),(x+w*.5,0),(x+w*.5,z*.66),(x+w*.38,z),
                        (x+w*.181,z*.47),(x,z*.73),(x-w*.276,z*.62),(x-w*.5,z*1.13)],y,y+.103,'concrete')
        for j in (0,1):
            u=V((x-w*.41+j*.196,y+.048,.042))
            rod(r,u,u+V((.056-j*.074,.043,z+.041)),.008,'oxide')
    # Ribbon window spandrel resting at an angle against the north wall
    orient=Matrix.Rotation(-.212,3,'Z') @ Matrix.Rotation(-.865,3,'X')
    anchor=V((-.659,.973,.209))
    for height in (-.11,.11):
        box(r,anchor+orient @ (Z*height),(.713,.062,.054),'concrete',orient)
    for i in (-1,0,1):
        box(r,anchor+orient @ V((i*.28,0,0)),(.038,.063,.221),'raw',orient)
    box(r,anchor+orient @ V((-.14,0,0)),(.266,.02,.196),'glass',orient)
    # A collapsed cooler shroud
    a=V((.925,-.551,.182))
    ring(r,a,X,(0,.94,.341),[(.19,-.086,None),(.19,0,'steel'),(.151,0,'flange'),(.151,-.065,'edge')],16)
    for j in (-1,0,1):
        bar(r,a+V((-.13,j*.074,j*.027-.02)),a+V((.13,j*.074,j*.027-.02)),.027,.021,'edge')

def build():
    h=add_part('Hall')
    for fn in (office,annex,data_shed,gallery,forecourt,power,utility_cart,gantry,aerials,reflector,cooling,scaffold,rubble):
        fn(h)
    for name,p in parts.items():
        for i in range(3):
            lo,hi=min(v[i] for v in p.verts),max(v[i] for v in p.verts)
            if i<2: assert lo>=-1.5 and hi<=1.5,(name,i,lo,hi)
            else: assert lo>=0 and hi<=2.3,(name,i,lo,hi)

def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=20
    s.cycles.use_denoising=True
    return s

def log(message): print(message,flush=True)

def assemble():
    root=bpy.data.objects.new('ChinaPlanningBureau',None)
    bpy.context.collection.objects.link(root)
    root.empty_display_size=.2
    fans=bpy.data.objects.new('Fans',None)
    bpy.context.collection.objects.link(fans)
    fans.parent=root
    fans.empty_display_size=.08
    skeys=list(SKINS)
    mats={k:bpy.data.materials.new('Bake_'+k) for k in skeys}
    objects={}
    islands=[]
    for name,p in parts.items():
        me=bpy.data.meshes.new(name)
        me.from_pydata([V(t)-p.pivot for t in p.verts],[],p.faces)
        me.update()
        assert not me.validate(verbose=True), f'Invalid geometry in {name}'
        obj=bpy.data.objects.new(name,me)
        bpy.context.collection.objects.link(obj)
        obj.parent=fans if p.parent=='Fans' else root
        parentpivot=V((0,0,0))
        obj.location=p.pivot-parentpivot
        objects[name]=obj
        local=list(dict.fromkeys(p.skins))
        for k in local:me.materials.append(mats[k])
        dust=me.attributes.new('Dust exposure','FLOAT','FACE')
        def exposure(i,key):
            if name=='Rubble': return .18
            if name=='Scaffold': return .48
            if key=='rubber': return .20
            if key=='dark': return .31
            if all(p.verts[j][0]>.99 and p.verts[j][1]<-.66 for j in p.faces[i]):return .61
            return 1.0
        dust.data.foreach_set('value',[exposure(i,key) for i,key in enumerate(p.skins)])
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
            elif p.skins[i]=='reflector':factor=3.68
            elif name in ('Scaffold','Rubble'):factor=.77
            elif p.skins[i] in ('concrete','slab') and min(w,h)>.045:factor=1.54
            elif min(w,h)<.029:factor=.65
            if factor!=1:
                w*=factor;h*=factor;uv=[(a*factor,b*factor) for a,b in uv]
            islands.append((me,i,uv,w,h))
    def pack(density,apply=False):
        # Shelf bins, tallest first. Save a two-texel gutter around every island.
        from bisect import bisect_left,insort
        rows=[]; by_width=[]; ymax=0
        rects=[(math.ceil(h*density)+5,math.ceil(w*density)+5,j) for j,(_,_,_,w,h) in enumerate(islands)]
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
                    layer[li].uv=((x+2.5+a*density)/SIZE,(y+2.5+b*density)/SIZE)
        return True
    lo,hi=25,260
    for _ in range(10):
        mid=(lo+hi)*.5
        if pack(mid):lo=mid
        else:hi=mid
    assert pack(lo,True)
    log(f'Packed {len(islands)} unique face islands at {lo:.1f} texels/tile')
    for obj in objects.values():
        obj.data.uv_layers.active_index=0
        obj.data.uv_layers[0].active_render=True
    return root,objects,mats

class Graph:
    def __init__(self,mat):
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
    image=bpy.data.images.new('Bureau • field finish',width=SIZE,height=SIZE,alpha=False)
    image.colorspace_settings.name='sRGB'
    for key,mat in mats.items():
        g=Graph(mat);m=g.math
        geo=g.node('ShaderNodeNewGeometry')
        pos=geo.outputs['Position']; xyz=g.xyz(pos); norm=g.xyz(geo.outputs['True Normal'])
        grain=g.noise(pos,179,2); cloud=g.noise(pos,3.8,4)
        exposure=g.node('ShaderNodeAttribute');exposure.attribute_name='Dust exposure'
        col=g.tint(linear(SKINS[key][1]),m('ADD',.76,m('ADD',m('MULTIPLY',.29,cloud),m('MULTIPLY',.17,grain))))
        if key in ('wall','wall2','door','roof','roof2','teamroof'):
            roofing=key in ('roof','roof2','teamroof')
            if roofing:
                lateral=xyz['Y']
                streak=g.noise(g.scale(pos,(1.6,25,2.3)),3.1,3)
            else:
                lateral=m('ADD',m('MULTIPLY',xyz['X'],m('ABSOLUTE',norm['Y'])),m('MULTIPLY',xyz['Y'],m('ABSOLUTE',norm['X'])))
                streak=g.noise(g.scale(pos,(24,24,1.15)),3.2,3)
            if key!='door':
                wave=m('COSINE',m('MULTIPLY',lateral,2*pi/(.0275 if roofing else .032)))
                col=g.tint(col,g.ramp(wave,-1,1,.59 if roofing else .69,1.09))
            if roofing:
                rust=g.ramp(streak,.461,.725,0,.81)
                col=g.tint(col,g.ramp(cloud,.27,.73,.768,1.042))
                col=g.mix(col,linear('695441'),m('MULTIPLY',rust,g.ramp(cloud,.28,.65,.23,.99)))
                # Raised laps divide the long roof slopes into replaceable pans.
                yy=m('FRACT',m('DIVIDE',m('ADD',xyz['Y'],.23),.33))
                lap=g.ramp(yy,.0,.041,.78,0)
                col=g.mix(col,linear('4b4b40'),lap)
                xx=m('FRACT',m('DIVIDE',m('ADD',xyz['X'],-.137),.618))
                fastx=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('SUBTRACT',xx,.046),10.37)))
                fasty=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz['Y'],.23),pi/.11)))
                heads=m('MULTIPLY',g.ramp(fastx,.035,.12,.76,0),g.ramp(fasty,.045,.21,1,0))
                col=g.mix(col,linear('4e5045'),heads)
                # Sand caught in the rolled flutes and oxidized sheet laps.
                valley=m('MINIMUM',xx,m('SUBTRACT',1,xx))
                eave=m('MULTIPLY',g.ramp(valley,.015,.25,.89,0),g.ramp(streak,.24,.67,.41,.89))
                col=g.mix(col,linear('594735'),eave)
                dust=m('MULTIPLY',g.ramp(streak,.22,.60,.46,.028),g.ramp(wave,-1,1,.98,.28))
                col=g.mix(col,linear('aa956e'),dust)
                channel=m('ABSOLUTE',m('SUBTRACT',xyz['X'],.755))
                muck=m('MULTIPLY',g.ramp(channel,.019,.128,.922,0),g.ramp(xyz['Y'],.02,.073,0,1))
                col=g.mix(col,linear('483e31'),m('MULTIPLY',muck,g.ramp(cloud,.21,.67,.61,.99)))
            else:
                dirt=m('MULTIPLY',g.ramp(streak,.44,.74,0,.59),g.ramp(xyz['Z'],.12,.50,.3,1))
                col=g.mix(col,linear('4b4439'),dirt)
                joint=m('ABSOLUTE',m('SINE',m('MULTIPLY',lateral,pi/.32)))
                col=g.mix(col,linear('45463f'),g.ramp(joint,0,.09,.63,0))
        elif key=='reflector':
            # Fine radial joints between pressed sectors. Work in dish
            # coordinates so the lines track curvature, even at the lip.
            def plane_coordinate(axis):
                dot=g.node('ShaderNodeVectorMath')
                dot.operation='DOT_PRODUCT'
                g.set(dot,0,pos)
                g.set(dot,1,axis)
                return m('SUBTRACT',dot.outputs['Value'],axis.dot(V((*DISH[:2],1.861))))
            a=plane_coordinate(REF_X)
            b=plane_coordinate(REF_Y)
            rad=m('SQRT',m('ADD',m('MULTIPLY',a,a),m('MULTIPLY',b,b)))
            angle=m('ARCTAN2',b,a)
            seam=m('ABSOLUTE',m('SINE',m('MULTIPLY',angle,6)))
            line=g.ramp(m('MULTIPLY',seam,rad),.002,.022,.57,0)
            col=g.mix(col,linear('59584b'),line)
            col=g.mix(col,linear('756854'),g.ramp(rad,.282,.33,0,.46))
        elif key=='wood':
            grainwood=g.noise(g.scale(pos,(1.7,27,41)),5.9,2)
            col=g.tint(col,g.ramp(grainwood,.22,.79,.62,1.2))
        elif key=='glass':
            dustline=g.noise(g.scale(pos,(3.1,25,1.7)),6.1,3)
            dirt=m('ADD',g.ramp(cloud,.29,.75,.025,.18),g.ramp(dustline,.44,.77,0,.28))
            col=g.mix(g.tint(col,1.14),linear('7c8070'),dirt)
        elif key in ('concrete','raw','slab'):
            col=g.tint(col,g.ramp(g.noise(pos,76,3),.24,.78,.82,1.1))
            if key=='concrete':
                drip=g.noise(g.scale(pos,(19,19,1.1)),3.7,4)
                col=g.mix(col,linear('655d4e'),g.ramp(drip,.468,.754,0,.45))
                lateral=m('ADD',m('MULTIPLY',xyz['X'],m('ABSOLUTE',norm['Y'])),m('MULTIPLY',xyz['Y'],m('ABSOLUTE',norm['X'])))
                seam=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',lateral,.03),pi/.394)))
                col=g.mix(col,linear('645d4d'),g.ramp(seam,0,.071,.65,0))
        if key=='slab':
            joint=None
            for ax,off in [('X',.40),('Y',.33)]:
                v=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz[ax],off),pi/.818)))
                l=g.ramp(v,0,.019,.69,0)
                joint=l if joint is None else m('MAXIMUM',joint,l)
            col=g.mix(col,linear('57584c'),joint)
            # Soiled apron: dispersed wheel tracks and asymmetric parked oil drips.
            for x,y,w,h,amount in [(1.089,-1.23,.046,.44,.45),(1.349,-1.21,.046,.49,.48),
                                  (1.218,-1.25,.115,.156,.84),(.122,-1.322,.137,.068,.78),
                                  (.764,-1.427,.081,.051,.82),(-.664,-1.265,.231,.13,.47),
                                  (1.056,-.216,.157,.207,.74),(-.243,-.075,.119,.112,.74)]:
                dx=m('DIVIDE',m('SUBTRACT',xyz['X'],x),w);dy=m('DIVIDE',m('SUBTRACT',xyz['Y'],y),h)
                dist=m('ADD',m('MULTIPLY',dx,dx),m('MULTIPLY',dy,dy))
                fac=g.ramp(m('ADD',dist,m('MULTIPLY',g.noise(pos,28,3),1.8)),.8,2.08,amount,0)
                col=g.mix(col,linear('464239'),fac)
        if key not in ('reflector','glass','slab','lamp'):
            edgecomps=[]
            for uvname in ('EdgeA','EdgeB'):
                uv=g.node('ShaderNodeUVMap');uv.uv_map=uvname
                xy=g.xyz(uv.outputs[0]);edgecomps.append(m('MINIMUM',xy[0],xy[1]))
            edge=m('MINIMUM',*edgecomps)
            wear=m('MULTIPLY',g.ramp(edge,0,.017,.42,0),g.ramp(grain,.19,.81,.48,1))
            col=g.mix(col,linear('454439'),wear)
            dust=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',cloud,.18)),.112,.64,.83,0)
            col=g.mix(col,linear('a99a7d'),m('MULTIPLY',exposure.outputs['Fac'],m('MULTIPLY',dust,g.ramp(grain,.18,.85,.72,1))))
        # Darken the newly exposed broken surfaces and windblown fines.
        if key in ('raw','concrete','wood','wall2','roof','slab','oxide'):
            rubble=g.ramp(exposure.outputs['Fac'],.18,.3,1,0)
            char=m('MULTIPLY',rubble,g.ramp(cloud,.25,.72,.72,.09))
            col=g.mix(col,linear('50493b'),char)
        out=g.node('ShaderNodeOutputMaterial');em=g.node('ShaderNodeEmission')
        g.set(em,'Color',col);g.set(out,'Surface',em.outputs[0])
        target=g.node('ShaderNodeTexImage');target.image=image;g.nt.nodes.active=target
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects.values():ob.select_set(True)
    bpy.context.view_layer.objects.active=objects['Hall']
    scene=bpy.context.scene
    scene.cycles.samples=1
    scene.render.bake.margin=2
    scene.render.bake.margin_type='EXTEND'
    log('Baking pigment, seams, runoff, edge wear, ground dust and oil into one 2048 atlas')
    result=bpy.ops.object.bake(type='EMIT',use_clear=True)
    if 'FINISHED' not in result: raise RuntimeError('Emission bake failed')
    jpeg=HERE/'.bureau-atlas.jpg'
    image.filepath_raw=str(jpeg)
    image.file_format='JPEG'
    scene.render.image_settings.quality=88
    image.save(quality=88)
    # Reload the encoded JPEG so the exporter embeds these exact source bytes.
    bpy.data.images.remove(image)
    image=bpy.data.images.load(str(jpeg))
    image.name='Bureau_FieldFinish'
    image.pack()
    return image

def finish_materials(objects,image):
    materials={}
    for name in dict.fromkeys(v[0] for v in SKINS.values()):
        mat=bpy.data.materials.new(name)
        sh=mat.node_tree.nodes.get('Principled BSDF')
        sh.inputs['Roughness'].default_value={'Steel':.80,'Dark':.76}.get(name,.91)
        sh.inputs['Metallic'].default_value={'Steel':.31,'Roof':.15,'TeamColor':.13}.get(name,.035)
        if image:
            tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=image
            mat.node_tree.links.new(tex.outputs['Color'],sh.inputs['Base Color'])
        else:
            sh.inputs['Base Color'].default_value=linear(next(c for n,c in SKINS.values() if n==name))
        materials[name]=mat
    for name,ob in objects.items():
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
    lane=m('ABSOLUTE',m('SUBTRACT',m('ABSOLUTE',m('ADD',xy['X'],-1.22)),.13))
    track=m('MULTIPLY',g.ramp(lane,.04,.105,.23,0),g.ramp(xy['Y'],-1.85,-1.5,1,0))
    g.set(sh,'Base Color',g.mix(c,linear('827760'),m('MULTIPLY',track,g.ramp(coarse,.24,.76,.34,1))))
    grit=Part('grit')
    rr=random.Random(247)
    for _ in range(120):
        cx,cy=rr.uniform(-5.4,5.4),rr.uniform(-5.4,5.4)
        for j in range(rr.randint(3,12)):
            x=cx+rr.gauss(0,.114);y=cy+rr.gauss(0,.105)
            if abs(x)<1.52 and abs(y)<1.52:continue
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
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.79,.85,1,1);bg.inputs['Strength'].default_value=.54
    bpy.ops.object.light_add(type='SUN',location=(-4,-5,8))
    sun=bpy.context.object;sun.name='Noon • preview only'
    sun.rotation_euler=V((-.57,.10,-1)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.05;sun.data.angle=math.radians(1.8);sun.data.color=(1,.934,.81)
    bpy.ops.object.camera_add()
    cam=bpy.context.object;cam.name='RTS view • preview only'
    elev=math.radians(50);bearing=math.radians(31)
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
    aim((0,0,.82),4.94)
    scene.render.resolution_x=1472;scene.render.resolution_y=1408
    scene.render.filepath=str(HERE/'preview.png')
    log('Rendering completed facility')
    bpy.ops.render.render(write_still=True)
    for nm,obj in objects.items():obj.hide_render=nm not in ('Scaffold','Rubble')
    bpy.data.objects['Alluvium • preview only'].hide_render=True
    objects['Scaffold'].location=-right*2.07
    objects['Rubble'].location=right*2.13
    aim((0,0,.49),8.69)
    scene.render.resolution_x=1728;scene.render.resolution_y=868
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

def share_texture():
    # Blender can emit identical texture records, one per material, even
    # though the JPEG is embedded just once. Point all six at one record.
    doc,data,blob=inspect_glb(FILE)
    textures=doc.get('textures',[])
    if len(textures)<=1:return
    assert all(t==textures[0] for t in textures)
    doc['textures']=textures[:1]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    chunk=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode('utf8')
    chunk+=b' '*(-len(chunk)%4)
    payload=data[blob-8:]
    head=struct.pack('<4sIIII',b'glTF',2,20+len(chunk)+len(payload),len(chunk),0x4e4f534a)
    FILE.write_bytes(head+chunk+payload)

def sweep_test():
    # For the dish, omit the shared contact plane at the pedestal.
    def mesh(name):return bpy.data.objects[name].data
    static=mesh('Hall')
    coords=[v.co.copy() for v in static.vertices]
    static.calc_loop_triangles()
    triangles=[tuple(tri.vertices) for tri in static.loop_triangles]
    for kind in ('Dish','Fans'):
        t=[tri for tri in triangles if max(coords[i].z for i in tri)>DISH[2]+.00001] if kind=='Dish' else triangles
        fixed=BVHTree.FromPolygons(coords,t,all_triangles=True)
        for name in ([kind] if kind=='Dish' else [f'Fan_{j+1}' for j in range(len(FANS))]):
            actor=mesh(name)
            actor.calc_loop_triangles()
            faces=[tuple(tri.vertices) for tri in actor.loop_triangles]
            origin=bpy.data.objects[name].matrix_world.translation
            for deg in range(0,360,5):
                m=Matrix.Rotation(math.radians(deg),3,'Z')
                points=[origin + m @ v.co for v in actor.vertices]
                moving=BVHTree.FromPolygons(points,faces,all_triangles=True)
                hits=fixed.overlap(moving)
                assert not hits,(name,deg,len(hits),[coords[j] for j in t[hits[0][0]]])
            log(f'{name} cleared Hall in a full turn sampled every 5 degrees')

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
    expected={ROOT:None,**{k:ROOT for k in ('Hall','Scaffold','Rubble','Fans','Dish')}}
    expected.update({f'Fan_{i+1}':'Fans' for i in range(len(FANS))})
    assert expected==pmap
    assert set(mnames)=={'Paint','Roof','Steel','Concrete','Dark','TeamColor'}
    assert len(mnames)<=6 and len(data)<5_000_000
    assert all(abs(bbox[0][i]+1.5)<1e-5 and abs(bbox[1][i]-1.5)<1e-5 for i in (0,1))
    assert abs(bbox[0][2])<.00001 and 1.5<=bbox[1][2]<=2.3
    assert 8000<=total<=16000 and max(tris['Scaffold'],tris['Rubble'])<=2000
    assert total==sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])
    rubble_bounds=bounds([bpy.data.objects['Rubble']])
    assert rubble_bounds[1][2]<=.50
    assert not doc.get('animations') and not doc.get('cameras') and 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert bpy.data.objects[ROOT].matrix_world.translation.length<1e-5
    assert all(bpy.data.objects[n].type=='EMPTY' for n in (ROOT,'Fans'))
    def vectorfmt(t):return '('+', '.join(f'{v:.3f}' for v in t)+')'
    pivots=[]
    for name,coord in [('Dish',DISH)]+[(f'Fan_{i+1}',q) for i,q in enumerate(FANS)]:
        origin=bpy.data.objects[name].matrix_world.translation
        assert (origin-V(coord)).length<1e-5
        game=(origin.x,origin.z,-origin.y)
        node=next(n for n in doc['nodes'] if n['name']==name)
        assert (V(game)-V(node['translation'])).length<1e-5
        pivots.append(f'| {name} | {vectorfmt(origin)} | {vectorfmt(game)} |')
    sweep_test()
    images=doc.get('images',[])
    for img in images:
        assert 'bufferView' in img and 'uri' not in img and img['mimeType']=='image/jpeg'
        bv=doc['bufferViews'][img['bufferView']];offset=blob+bv.get('byteOffset',0)
        assert data[offset:offset+2]==b'\xff\xd8'
        log(f"Image {img['name']} is JPEG in bufferView {img['bufferView']}; uri absent")
    assert len(images)<=1
    if images:
        assert len(doc['textures'])==1 and doc['textures'][0]['source']==0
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
        '# China Planning Bureau','',
        'The front entrance sits under a canopy on the five-fan computing shed. An inclined conveyor connects it to the middle storey of the rear office. The adjoining twin-gable shop has a common valley drain. The maintenance gantry, pedestal, rooftop aerials, power equipment and parked cart are fixed to Hall.','',
        '## Verified export','',
        f'Blender {bpy.app.version_string} re-imported planning-bureau.glb in a separate factory-startup session. Imported triangle counts agree with the binary index counts.','',
        f'- {total:,} triangles across all states, {total-tris["Scaffold"]-tris["Rubble"]:,} in the completed building.',
        f'- File size {len(data):,} bytes ({len(data)/1048576:.2f} MiB).',
        f'- Blender bounds {vectorfmt(bbox[0])} to {vectorfmt(bbox[1])}. Dimensions {vectorfmt(V(bbox[1])-V(bbox[0]))} tiles.',
        f'- Rubble reaches {rubble_bounds[1][2]:.3f} tiles.',
        '- The foundation spans 3 × 3 tiles, with the root at its bottom centre. The front faces Blender −Y, exported as glTF +Z with +Y up.',
        f'- TeamColor covers {coverage:.1f}% of the visible footprint on a 300 × 300 overhead ray grid. It covers one annex roof bay, the canopy and the gantry plates.',
        (f'- One 2048 × 2048 sRGB JPEG, baked at quality 88, supplies the shared base colour through TEXCOORD_0. Buffer view {images[0]["bufferView"]} holds the JPEG with no URI. The windows share Dark with a separate green-blue pigment.' if images else '- The colour bake failed. Materials use flat PBR colours.'),
        '- All six materials have constant roughness. No optional roughness map was used.',
        '- The GLB has no camera, lights or animation. The desert is render staging only.','',
        '## Objects and materials','',
        'All three states are visible in the GLB. Hide Scaffold and Rubble for the finished facility. The alternate preview shows Scaffold alone on the left and Rubble alone on the right. Both views look down 50° from the front right.','',
        '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',*rows,'',
        '## Pivots','',
        'Coordinates are in tiles. Dish turns at the top of the pedestal and each fan spins about its hub. All use the vertical axis, Blender Z or glTF Y. A full rotation sampled every 5° cleared the fixed geometry at all six pivots.','',
        '| Part | Blender XYZ | glTF XYZ |','|---|---|---|',*pivots,'',
        '## Rebuild','', '`/opt/homebrew/bin/blender -b --factory-startup --python build.py`','',
        'The script builds from an empty scene, bakes, exports and launches the fresh import check before rendering. To repeat just the inspection, append `-- --verify` to the command.','',
        ('All required model checks passed. No requested features were omitted.' if images else 'The baked texture is missing.'),''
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
    share_texture()
    if (HERE/'.bureau-atlas.jpg').exists():(HERE/'.bureau-atlas.jpg').unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    render_previews(scene,objects)

if __name__=='__main__':
    parts={}
    if '--verify' in sys.argv:verify()
    else:main()
