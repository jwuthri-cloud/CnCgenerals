"""China Grid Station. Run with blender -b --factory-startup --python build.py."""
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
FILE = HERE / 'grid-station.glb'
SIZE = 2048
pi = math.pi
V = Vector

# The variant skins are baked into a single atlas. Only the six parent
# materials in this palette survive into the exported scene.
SKINS = {
    'wall': ('Paint', '777e6e'), 'wall2': ('Paint', '6c7364'),
    'roof': ('Roof', '868a7d'), 'roof2': ('Roof', '7c8075'),
    'teamroof': ('TeamColor', '81837f'), 'team': ('TeamColor', '787c77'),
    'steel': ('Steel', '51553e'), 'edge': ('Steel', '464941'),
    'flange': ('Steel', '696c55'), 'oxide': ('Steel', '695742'),
    'concrete': ('Concrete', 'a49c86'), 'slab': ('Concrete', '9a927d'),
    'raw': ('Concrete', '817e70'), 'dark': ('Dark', '383b34'),
    'rubber': ('Dark', '393a33'), 'glass': ('Dark', '3e5553'),
    'wood': ('Paint', '89785e'),
    'door': ('Paint', '737767'),
    'lamp': ('Dark', '9b9c83'), 'ceramic': ('Paint', '999991'),
    'porcelain': ('Paint','858882'), 'alloy': ('Steel','818476'),
    'gravel': ('Concrete','817b69'), 'vane': ('Steel','77795f'),
    'tank': ('Paint','717865'),
    'soot': ('Dark','4c483e'), 'lip': ('Steel','62634e'),
}

def linear(h):
    s = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in s)+(1,)

class Part:
    def __init__(self, name, pivot=(0,0,0), parent='ChinaGridStation'):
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

def ladder(p, x,y,z0,z1,w=.13,front=True):
    axis=V((1,0,0)) if front else V((0,1,0))
    c=V((x,y,z0))
    for s in (-1,1):
        a=c+axis*w*.5*s
        bar(p,a,a+V((0,0,z1-z0)),.012,.018,'flange')
    for j in range(1,math.ceil((z1-z0)/.087)):
        a=c+V((0,0,.087*j))
        bar(p,a-axis*w*.5,a+axis*w*.5,.013,.013,'edge')
def add_part(name,pivot=(0,0,0),parent='ChinaGridStation'):
    p=Part(name,pivot,parent); parts[name]=p
    return p

Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
PHASES=(-.19,.34,.87)
PORTALS=(-1.225,-.205,.815)
UNITS=(-.715,.305)
LINE_ENDS={}
FAN_ORIGINS=[(1.184, -.234+.428*i, .422) for i in range(-2,3)]

def strut(p,a,b,w,skin='steel',section=3):
    # Slim angle sections and the long chords end inside their joints.
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    u=axis.cross(Z if abs(axis.z)<.97 else Y).normalized()*w*.5
    v=axis.cross(u)
    q=[u+v,-u+v,-u-v,u-v] if section==4 else [u+v,-u+v,-v]
    for s,t in zip(q,q[1:]+q[:1]):
        p.face([a+s,a+t,b+t,b+s],skin)

def lead(p,pts,r,skin='rubber',n=4):
    # Continuous round conductor. Transport the frame along the curve,
    # so the split normals and the junctions follow the bend.
    pts=list(map(V,pts))
    old=None
    for j,q in enumerate(pts):
        tangent=(pts[min(len(pts)-1,j+1)]-pts[max(0,j-1)]).normalized()
        if j==0: u=Y if abs(tangent.y)<.88 else X
        v=tangent.cross(u).normalized()
        u=v.cross(tangent).normalized()
        ring=[q+r*(u*math.cos(2*pi*k/n)+v*math.sin(2*pi*k/n)) for k in range(n)]
        if old:
            for k in range(n):p.face([old[k-1],old[k],ring[k],ring[k-1]],skin,True)
        old=ring

def sag(p,a,b,s,n,r):
    a,b=V(a),V(b)
    lead(p,[a.lerp(b,t)-Z*(4*s*t*(1-t)) for t in (i/n for i in range(n+1))],r)

def disc_stack(p,x,y,a,b,rad,count,skin='ceramic',n=6):
    # Overlapping porcelain sheds surround a recessed, darker core.
    start=V((x,y,a)); step=Z*((b-a)/count)
    tube(p,start-Z*.015,(x,y,b+.015),rad*.51,'edge',5,cap=False)
    for j in range(count):
        pt=start+j*step
        radius=rad*(1-.18*j/count if count>4 else 1)
        tube(p,pt+step*.09,pt+step*.88,radius,skin,n,radius*.52,False)

def trestle(p,levels,leg,web,tiers):
    # The corners of each level correspond to the four angle-iron chords.
    rings=[]
    for xy,z,w,d in levels:
        rings.append([V((xy[0]+w*i*.5,xy[1]+d*j*.5,z)) for i,j in ((1,1),(-1,1),(-1,-1),(1,-1))])
    for f,(bottom,top) in enumerate(zip(rings,rings[1:])):
        N=tiers[f]
        for i in range(4):
            strut(p,bottom[i],top[i],leg,'steel',4)
            for j in range(N):
                l,r=(i-1,i) if (j+i)%2 else (i,i-1)
                strut(p,bottom[l].lerp(top[l],j/N),bottom[r].lerp(top[r],(j+1)/N),web,'lip')
    return rings

def portal(p,x):
    low,high=1.211,1.37
    front,back=-.534,1.128
    for y,s in ((front,1),(back,-1)):
        box(p,(x,y,.088),(.215,.227,.092),'raw')
        box(p,(x,y,.153),(.169,.178,.044),'edge')
        trestle(p,[((x,y),.164,.124,.134),((x,y),low,.098,.112)],.023,.015,[6])
        box(p,(x,y,low),(.15,.176,.052),'steel')
        for k in (-1,1):
            strut(p,(x+k*.05,y,.986),(x+k*.05,y+s*.246,low),.023,'steel',4)
    ya,yb=front-.10,back+.10
    yc=(ya+yb)/2
    for k in (-1,1):
        xx=x+k*.049
        for z in (low,high):
            strut(p,(xx,ya,z),(xx,yb,z),.027,'steel',4)
        for i in range(12):
            a,b=(low,high) if i%2==0 else (high,low)
            strut(p,(xx,ya+(yb-ya)*i/12,a),(xx,ya+(yb-ya)*(i+1)/12,b),.019,'flange')
        for y in (ya+.092,yb-.092):
            box(p,(xx,y,(low+high)*.5),(.032,.182,.145),'team')
    # Weather covers on the steel box truss, with bolted splice straps.
    box(p,(x,yc,high+.011),(.137,yb-ya,.025),'edge')
    for i in range(3):
        box(p,(x,ya+(i+.5)*(yb-ya)/3,high+.028),(.105,(yb-ya)/3-.018,.016),'team')
    for y in (ya,yb):
        box(p,(x,y,1.289),(.131,.021,.20),'flange')
    for y in PHASES:
        box(p,(x,y,low),(.151,.064,.034),'flange')
        disc_stack(p,x,y,1.034,1.192,.042,4,'porcelain')
        box(p,(x,y,1.029),(.062,.047,.046),'steel')

def pylons(p,cables):
    # The wide arms are perpendicular to the diagonal line right of way.
    lateral=V((-.707107,.707107,0))
    for s in (-1,1):
        x,y=1.199*s,1.183*s
        q=V((x,y,0))
        for i in (-1,1):
            for j in (-1,1):
                a=q+V((.182*i,.182*j,0))
                box(p,a+Z*.086,(.125,.125,.102),'concrete')
                box(p,a+Z*.145,(.084,.084,.045),'edge')
        rings=trestle(p,[((x,y),.147,.364,.364),((x,y),1.265,.174,.174),
                         ((x,y),1.925,.117,.117)],.029,.019,[5,4])
        for ring in (rings[1],rings[2]):
            for i in range(4):strut(p,ring[i-1],ring[i],.027,'edge',4)
        # Broad hip band and crossed lower bracing.
        for i in range(4):
            a,b=rings[0][i-1],rings[0][i]
            c,d=rings[1][i-1],rings[1][i]
            for j in range(0,5,2):
                l,r=(0,1) if i%2==0 else (1,0)
                strut(p,(a,b)[r].lerp((c,d)[r],j/5),(a,b)[l].lerp((c,d)[l],(j+1)/5),.015,'edge')
        box(p,q+Z*1.266,(.218,.218,.041),'steel')
        box(p,q+Z*1.933,(.155,.155,.052),'flange')
        ends=[]
        for k in (-1,1):
            tip=q+lateral*(k*.343)
            bottom=tip+Z*1.804
            for j in (-1,1):
                base=q+V((.048*j,.048*j,0))
                strut(p,base+Z*1.808,bottom,.026,'steel',4)
                strut(p,base+Z*1.569,bottom,.019,'flange',4)
            strut(p,q+lateral*(k*.178)+Z*1.696,q+lateral*(k*.178)+Z*1.807,.019,'steel')
            box(p,bottom,(.064,.064,.035),'edge',Matrix.Rotation(pi/4,3,'Z'))
            disc_stack(p,tip.x,tip.y,1.590,1.795,.046,5,'ceramic')
            ends.append(tip+Z*1.589)
        disc_stack(p,x,y,1.962,2.129,.048,4)
        box(p,q+Z*2.134,(.055,.055,.039),'edge')
        LINE_ENDS[s]=[ends[0],q+Z*2.139,ends[1]]
    for k in range(3):
        a,b=LINE_ENDS[-1][k],LINE_ENDS[1][k]
        sag(cables,a,b,.19 if k==1 else .148,14,.0105)
        # Flexible jumpers fan out to the phase clamps beyond the first
        # and last truss, keeping each phase separate at the line towers.
        guides=[
            [(-1.447,-1.4,1.428),(-1.427,-.614,1.128)],
            [(-1.51,-1.045,1.899),(-1.49,-.307,1.283)],
            [(-1.352,-.416,1.376),(-1.331,.111,1.064)],
            [(1.424,.528,1.333),(1.127,.115,1.087)],
            [(1.125,.66,1.953),(1.16,.335,1.373)],
            [(.995,1.241,1.334),(1.037,1.011,1.142)]
        ]
        for side,start in enumerate((a,b)):
            end=V(((-1.397,.993)[side],PHASES[k],1.029))
            u,v=map(V,guides[k+side*3])
            def curve(t):
                d=1-t
                return start*(d**3)+3*u*(t*d*d)+3*v*(t*t*d)+end*(t**3)
            lead(cables,[curve(t) for t in (0,.16,.34,.55,.76,.91,1)],.009)

def switchyard():
    p=add_part('Hall_Gantries')
    c=add_part('Hall_Lines')
    for x in PORTALS:portal(p,x)
    for j,y in enumerate(PHASES):
        tube(c,(-1.42,y,1.029),(1.017,y,1.029),.018,'alloy',8,smooth=True)
        for x in (-1.397,.993):
            box(c,(x,y,1.029),(.048,.048,.046),'oxide')
        for xx in UNITS:
            x=xx+(j-1)*.199
            box(c,(x,y,1.029),(.046,.052,.049),'edge')
            a=V((x,y,1.024))
            b=V((x,-.166,.917))
            sag(c,a,b,.023 if not j else .059,4,.011)
    pylons(add_part('Hall_Pylons'),c)

def transformer(p,x):
    y=-.045
    def block(dx,dy,z,w,d,h,skin):
        box(p,(x+dx,y+dy,z),(w,d,h),skin)
    # Cast oil bund, skid, bottom sill and welded cover.
    block(0,0,.08,.918,.698,.085,'raw')
    block(0,0,.117,.869,.646,.02,'soot')
    for k in (-1,1):block(.212*k,0,.145,.066,.606,.063,'steel')
    block(0,0,.174,.643,.493,.035,'edge')
    block(0,0,.409,.609,.466,.453,'tank')
    block(0,0,.63,.656,.498,.038,'flange')
    block(0,0,.655,.634,.476,.018,'tank')
    for k in (-1,1):
        # External pressed steel fin packs, two headers with a gap between.
        for i in range(2):
            yc=-.118+i*.236
            block(k*.336,yc,.40,.074,.208,.34,'dark')
            for j in range(7):
                yy=y+yc-.099+j*.032
                a=V((x+k*.34,yy,.224))
                b=V((x+k*.436,yy+.009,.224))
                c=V((b.x,yy+.024,.224))
                d=V((a.x,yy+.029,.224))
                points=[a,b,c,d][::k]
                for l,r in zip(points,points[1:]):
                    p.face([l,r,r+Z*.351,l+Z*.351],'flange' if abs(r.x-l.x)<.01 else 'steel')
                p.face([pt+Z*.351 for pt in points],'tank')
            for z in (.215,.579):
                block(k*.381,yc,z,.089,.219,.027,'lip')
        for z in (.227,.565):
            strut(p,(x+k*.38,y-.258,z),(x+k*.38,y+.258,z),.027,'edge',4)
        for yy in (-.225,.225):
            block(k*.283,yy,.418,.037,.061,.416,'steel')
    # Frontal cooler grille and tap changer cabinet.
    block(-.077,-.249,.399,.33,.053,.356,'dark')
    for j in range(11):
        xx=x-.23+j*.031
        a=V((xx,y-.266,.228));b=a-Y*.046+X*.007;c=b+X*.013
        for l,r in ((a,b),(b,c)):
            p.face([l,r,r+Z*.344,l+Z*.344],'flange' if l==b else 'steel')
    for z in (.229,.574):block(-.077,-.282,z,.36,.068,.029,'lip')
    block(.184,-.261,.414,.149,.095,.254,'wall2')
    block(.184,-.263,.551,.172,.105,.025,'edge')
    block(.184,-.313,.433,.108,.013,.134,'tank')
    block(.211,-.325,.433,.019,.014,.044,'edge')
    # Conservator, straps and return pipe.
    cy=y+.158
    for k in (-1,1):
        block(k*.203,.158,.706,.038,.127,.108,'steel')
    tube(p,(x-.325,cy,.779),(x+.325,cy,.779),.087,'tank',12,smooth=True)
    for dx in (-.31,-.201,.201,.31):
        tube(p,(x+dx-.01,cy,.779),(x+dx+.01,cy,.779),.093,'steel',10,cap=False)
    tube(p,(x+.325,cy,.779),(x+.335,cy,.779),.047,'edge',8)
    tube(p,(x+.335,cy,.779),(x+.339,cy,.779),.031,'glass',8)
    lead(p,[(x-.278,cy,.775),(x-.358,cy,.774),(x-.375,cy,.741),
            (x-.375,y+.052,.683),(x-.279,y+.052,.68),(x-.279,y+.052,.63)],.018,'oxide',6)
    for dx in (-.199,0,.199):
        xx=x+dx
        post(p,xx,-.166,.659,.702,.071,'steel',8)
        disc_stack(p,xx,-.166,.699,.9,.057,5)
        post(p,xx,-.166,.896,.934,.023,'oxide',6)
        block(dx,-.121,.919,.059,.042,.021,'edge')

def fans(p):
    x,y,z=FAN_ORIGINS[2]
    # Common longitudinal coolant headers, finned heat exchanger, five
    # circular fan wells. Nothing stationary is parented to the rotors.
    box(p,(x,y,.076),(.478,2.21,.071),'raw')
    box(p,(x,y,.234),(.39,2.145,.249),'dark')
    box(p,(x,y,.365),(.446,2.168,.034),'flange')
    for s in (-1,1):
        xx=x+s*.206
        for zz in (.153,.216,.28,.335):
            box(p,(xx,y,zz),(.039,2.135,.024),'steel' if zz<.3 else 'lip')
        for i in range(6):
            box(p,(xx,y+(i-2.5)*.428,.23),(.05,.037,.25),'flange')
        box(p,(x,y+s*1.07,.243),(.408,.035,.215),'wall2')
    for j,(x,y,z) in enumerate(FAN_ORIGINS):
        p0=V((x,y,z))
        fan=add_part('Fan_'+str(j+1),p0,'Fans')
        def polar(rad,a,dz):return p0+V((math.cos(a)*rad,math.sin(a)*rad,dz))
        def ring(rad,dz):return [polar(rad,2*pi*i/18,dz) for i in range(18)]
        shell=[ring(.201,-.043),ring(.201,.022),ring(.18,.022),ring(.18,-.026)]
        for f,(a,b) in enumerate(zip(shell,shell[1:])):
            for i in range(len(a)):
                p.face([a[i-1],a[i],b[i],b[i-1]],('steel','lip','edge')[f],f!=1)
        p.face(shell[-1],'rubber')
        for i in range(8):
            a=i*pi/4+.135*j
            fan.face([polar(.036,a,.004),polar(.148,a+.115,.009),polar(.166,a+.242,.002),
                      polar(.159,a+.561,-.01),polar(.039,a+.61,-.008)],'vane')
        tube(fan,(x,y,z-.015),(x,y,z+.023),.047,'edge',10,.039)
        tube(fan,(x,y,z+.019),(x,y,z+.031),.023,'flange',6)
        for dx in (-.072,.072):
            strut(p,(x+dx,y-.17,z+.025),(x+dx,y+.17,z+.025),.008,'edge',4)
        if j!=4:box(p,(x,y+.214,.386),(.429,.016,.014),'edge')
    for i in (-1,1):
        xx=x+i*.116
        lead(p,[(xx,-1.289,.275),(xx,-1.352,.275),(xx,-1.38,.247),(xx,-1.38,.108)],.024,'oxide',6)

def house(p):
    # Twin shallow asymmetric gables over indoor switchgear. Folded
    # flutes run down both pitches to a stained shared valley gutter.
    xmin=-.86; span=.727
    xmax=xmin+2*span
    front,rear=-1.209,-.698
    mid=(xmin+xmax)/2
    box(p,(mid,(front+rear)*.5,.326),(2*span,rear-front,.519),'wall')
    box(p,(mid,(front+rear)*.5,.132),(2*span+.024,rear-front+.025,.163),'concrete')
    box(p,(mid,(front+rear)*.5,.22),(2*span+.038,rear-front+.035,.027),'flange')
    for xx in (xmin,xmin+span,xmax):
        for yy in (front,rear):
            box(p,(xx,yy,.364),(.045,.048,.463),'flange')
            box(p,(xx,yy,.134),(.066,.065,.17),'raw')
    box(p,(mid,front,.58),(1.49,.049,.041),'steel')
    a,b=front-.052,rear+.043
    for j in range(2):
        left=xmin+j*span; right=left+span
        apex=left+span*.591
        span_profile(p,[(left,.582),(right,.582),(apex,.739)],front,rear,'wall2')
        for i,(start,end,h0,h1) in enumerate([(left-.014,apex,.605,.754),(apex,right+.014,.754,.605)]):
            skin='teamroof' if j==0 else ('roof' if i==0 else 'roof2')
            span_profile(p,[(start,h0-.027),(end,h1-.027),(end,h1),(start,h0)],a,b,skin)
            for u in range(12):
                yy=a+(u+.50)*(b-a)/12
                q=V((start,yy,h0));r=V((end,yy,h1))
                l=Y*.005
                for first,second in [(-l,-l*.24+Z*.007),(-l*.24+Z*.007,l*.24+Z*.007),(l*.24+Z*.007,l)]:
                    p.face([q+first,r+first,r+second,q+second],skin)
            for yy in (a-.003,b+.003):
                bar(p,(start,yy,h0-.011),(end,yy,h1-.011),.029,.043,'flange')
        box(p,(apex,(a+b)*.5,.758),(.047,b-a+.032,.022),'lip')
        for i in (-1,1):
            xx=apex+i*.039
            box(p,(xx,front-.011,.627),(.064,.023,.051),'dark')
            box(p,(xx,front-.026,.63),(.064,.013,.011),'flange')
    for xx in (xmin-.014,xmax+.014,xmin+span):
        box(p,(xx,(a+b)*.5,.596),(.048,b-a+.043,.042),'steel')
        box(p,(xx,(a+b)*.5,.617),(.029,b-a,.006),'soot')
    # Front wall louvres, service door, drip cap and two hooded lamps.
    for xx in (-.615,-.35):
        box(p,(xx,front-.024,.391),(.212,.032,.206),'steel')
        box(p,(xx,front-.046,.391),(.188,.021,.181),'dark')
        for i in range(5):
            box(p,(xx,front-.06,.327+i*.032),(.187,.036,.013),'lip',Matrix.Rotation(-.38,3,'X'))
    dx=.2
    box(p,(dx,front-.029,.298),(.378,.054,.468),'edge')
    box(p,(dx,front-.058,.292),(.333,.03,.424),'door')
    box(p,(dx,front-.076,.393),(.248,.02,.116),'steel')
    box(p,(dx,front-.087,.393),(.215,.009,.094),'glass')
    box(p,(dx,front-.098,.282),(.012,.021,.41),'edge')
    box(p,(dx+.048,front-.099,.268),(.033,.024,.013),'dark')
    box(p,(dx,front-.084,.536),(.453,.157,.025),'flange',Matrix.Rotation(.09,3,'X'))
    box(p,(dx,front-.106,.069),(.425,.209,.044),'concrete')
    for xx in (-.052,.465):
        bar(p,(xx,front,.452),(xx,front-.105,.49),.014,.017,'edge')
        tube(p,(xx,front-.105,.458),(xx,front-.105,.49),.044,'edge',8,.019)
        box(p,(xx,front-.105,.455),(.05,.052,.012),'lamp')
    # West downpipe, east access ladder with roof-level handholds.
    lead(p,[(xmin+span,a,.589),(xmin+span,a-.026,.557),
            (xmin+span,a-.026,.146),(xmin+span,a-.058,.115)],.016,'oxide',6)
    for zz in (.193,.475):box(p,(xmin+span,a-.006,zz),(.044,.069,.019),'edge')
    ladder(p,xmax+.068,-.962,.077,.713,.129,False)
    for zz in (.131,.553):box(p,(xmax+.036,-.962,zz),(.079,.154,.013),'steel')

def yard(p):
    box(p,(0,0,.021),(3,3,.042),'slab')
    # A field of crushed rock is contained in the poured kerb.
    box(p,(0,.412,.047),(2.853,1.995,.015),'gravel')
    for j in range(2):
        y=.446+j*.687
        box(p,(-.214,y,.066),(2.148,.184,.038),'edge')
        for i in range(10):
            x=-1.18+i*.215
            box(p,(x,y,.088),(.208,.157,.021),'slab')
    box(p,(-.208,-.114,.072),(.147,1.45,.031),'raw')
    # Rear feeder cabinets with exposed cut-outs and linking rods.
    for x in UNITS:
        box(p,(x,.798,.101),(.68,.411,.096),'raw')
        box(p,(x,.798,.286),(.587,.306,.315),'wall2')
        box(p,(x,.796,.454),(.633,.354,.039),'flange')
        for dx in (-.188,0,.188):
            xx=x+dx
            box(p,(xx,.639,.296),(.173,.019,.265),'tank')
            box(p,(xx,.818,.51),(.092,.174,.103),'edge')
            tube(p,(xx,.818,.547),(xx,.818,.635),.049,'ceramic',6,.029,False)
            strut(p,(xx,.818,.635),(xx,.693,.681),.029,'oxide',4)
        strut(p,(x-.205,.693,.681),(x+.205,.693,.681),.018,'alloy',4)
    # Welded wire fence on continuous concrete toes, with a south gate gap.
    ends=[(-1.457,-1.457),(-.113,-1.457),(.525,-1.457),(1.457,-1.457),
          (1.457,1.457),(-1.457,1.457),(-1.457,-1.457)]
    for ai,count in enumerate((3,0,2,6,6,6)):
        if not count:continue
        a,b=[V((*xy,0)) for xy in ends[ai:ai+2]]
        run=(b-a).normalized()
        bar(p,a+Z*.076,b+Z*.076,.061,.068,'raw')
        for z in (.121,.264):strut(p,a+Z*z,b+Z*z,.014,'edge',4)
        for z in (.166,.218):
            p.face([a+Z*z,b+Z*z,b+Z*(z+.006),a+Z*(z+.006)],'steel')
        for i in range(count+(ai==0)):
            q=a.lerp(b,i/count)
            box(p,q+Z*.181,(.026,.026,.219),'flange')
            if i==count:break
            for j in range(1,6):
                r=a.lerp(b,(i+j/6)/count)
                p.face([r+Z*.12,r+run*.006+Z*.12,r+run*.006+Z*.264,r+Z*.264],'edge')

def scaffold():
    p=add_part('Scaffold')
    edge=[V((x,y,0)) for x,y in ((-1.389,-1.389),(1.389,-1.389),(1.389,1.389),(-1.389,1.389))]
    # Wrap the perimeter in four lifts of different completion heights.
    heights=[.63,.89,1.18,.895]
    for face,a in enumerate(edge):
        b=edge[(face+1)%4]
        along=(b-a).normalized()
        inner=Z.cross(along)
        h=heights[face]
        for i in range(4):
            q=a.lerp(b,i/4)
            r=a.lerp(b,(i+1)/4)
            high=max(h,heights[face-1]) if i==0 else h
            box(p,q+Z*.033,(.105,.105,.066),'raw')
            strut(p,q+Z*.033,q+Z*(high+.181),.03,'flange',4)
            t=q+inner*.16
            strut(p,t,t+Z*(h+.065),.024,'steel')
            strut(p,q+Z*h-inner*.022,t+Z*h+inner*.025,.023,'edge',4)
            u,v=(.079,h) if i%2 else (h,.079)
            strut(p,q+Z*u,r+Z*v,.024,'lip')
            if i==1:strut(p,q+Z*v,r+Z*u,.022,'steel')
            for j in range(2):
                if i==2 and face==1 and j==1:continue
                off=inner*(.044+j*.08)+Z*(h+.023)
                bar(p,q+off+along*.004,r+off-along*.006,.073,.024,'wood')
        for z in (h*.48,h,h+.151):
            strut(p,a+Z*z,b+Z*z,.023,'flange',4)
        strut(p,a+inner*.16+Z*h,b+inner*.16+Z*h,.024,'edge')
        strut(p,b+Z*h,b+inner*.176+Z*h,.023,'edge',4)
    for x in PORTALS:
        for y in (-.534,1.128):
            box(p,(x,y,.051),(.179,.169,.101),'raw')
            H=1.21 if x<0 else .697
            box(p,(x,y,(H+.064)*.5),(.057,.057,H-.064),'steel')
        if x<0:
            for z in (1.20,1.335):strut(p,(x,-.6,z),(x,1.18,z),.041,'flange',4)
            for i in range(9):
                strut(p,(x,-.6+.196*i,1.20+.135*(i%2)),(x,-.404+.196*i,1.335-.135*(i%2)),.027,'steel')
    ladder(p,.338,-1.403,0,.811,.123,True)

def rubble():
    r=add_part('Rubble')
    rr=random.Random(81)
    # Fractured footings and aggregate. Irregular top rings suggest fresh
    # breaks. The large sheet fragments are folded around separate creases.
    def chunk(x,y,z,rx,ry,h,n):
        angle=rr.uniform(0,pi)
        bottom=[]; top=[]
        for j in range(n):
            a=j*2*pi/n+rr.uniform(-.16,.16); scale=rr.uniform(.69,1.1)
            u=rx*math.cos(a)*scale; v=ry*math.sin(a)*scale
            dx=u*math.cos(angle)-v*math.sin(angle); dy=u*math.sin(angle)+v*math.cos(angle)
            bottom.append((x+dx,y+dy,z))
            top.append((x+dx*.81+.015,y+dy*.83-.01,z+h*rr.uniform(.58,1)))
        r.face(bottom[::-1],'raw')
        for j in range(n):
            k=(j+1)%n
            r.face([bottom[j],bottom[k],top[k],top[j]],'concrete')
            r.face([top[j],top[k],(x+.006,y-.009,z+h)],'raw' if j%4 else 'concrete')
    for i in range(50):
        a=rr.random()*2*pi; rad=math.sqrt(rr.random())
        x=1.273*rad*math.cos(a); y=1.25*rad*math.sin(a)
        s=rr.uniform(.046,.156)*(1.32-.52*rad)
        chunk(x,y,.013,s*rr.uniform(.95,1.9),s,min(.4,s*rr.uniform(.69,1.9)),rr.choice([4,5,6]))
    for i in range(10):
        a=rr.uniform(-1,1); x=rr.uniform(-.92,.92); y=rr.uniform(-.91,.91)
        dz=.092+(i%3)*.061
        along=V((math.cos(a),math.sin(a),rr.uniform(-.05,.07)))
        side=V((-math.sin(a),math.cos(a),0))
        origin=V((x,y,dz))
        quads=[]
        length=rr.uniform(.51,1.02); width=rr.uniform(.29,.52)
        n=7
        ends=[rr.uniform(-.055,.055) for j in range(n+1)]
        for j in range(n+1):
            offset=side*(width*(j/n-.5))
            ripple=V((0,0,.017*(j%2)))
            quads.append([origin+along*(-length*.5+ends[j])+offset+ripple,
                          origin+along*(length*.06)+offset+ripple+V((0,0,.089-.018*(j/n))),
                          origin+along*(length*.5+ends[n-j])+offset+ripple+V((0,0,-.014+.101*(j/n)))])
        for j in range(n):
            for k in range(2):
                r.face([quads[j][k],quads[j][k+1],quads[j+1][k+1],quads[j+1][k]],('roof2','wall','roof','soot')[i%4])
    for i in range(6):
        x=rr.uniform(-.82,.82); y=rr.uniform(-.83,.83); a=rr.uniform(0,2*pi)
        long=V((math.cos(a),math.sin(a),rr.uniform(-.09,.1)))*rr.uniform(.29,.64)
        q=V((x,y,.14+(i%3)*.05))
        for z in (-.025,.025):
            off=V((0,0,z))
            bar(r,q-long+off,q+long+off,.076,.012,'oxide' if i%2 else 'flange')
        bar(r,q-long,q+long,.014,.052,'edge')
    # A low bank of pulverised masonry supports the centre of the sheet pile.
    center=V((.10,.04,.004)); rings=[]
    for radius,level in [(1.0,.002),(.65,.093),(.28,.174)]:
        ring=[]
        for j in range(16):
            angle=2*pi*j/16
            jitter=1+rr.uniform(-.13,.13)
            ring.append(center+V((1.19*radius*jitter*math.cos(angle),1.24*radius*jitter*math.sin(angle),level*(.72+.44*rr.random()))))
        rings.append(ring)
    for a,b in zip(rings,rings[1:]):
        for j in range(16):
            k=(j+1)%16
            r.face([a[j],a[k],b[j]],'raw')
            r.face([a[k],b[k],b[j]],'raw')
    for j in range(16):r.face([rings[-1][j],rings[-1][(j+1)%16],center+V((0,0,.219))],'raw')
    # Shattered plinths, a toppled conservator and two lengths of truss.
    for x,y,l in [(-.535,-1.12,.86),(.718,-1.016,.559),(-.72,1.198,.657)]:
        span_profile(r,[(x-l*.5,.005),(x+l*.5,.005),(x+l*.5,.16),(x+.03,.096),(x-l*.24,.19),(x-l*.5,.225)],y,y+.13,'concrete')
    for a,b in [((-.896,-.781,.137),(.226,.056,.364)),((1.196,-.475,.107),(.357,.705,.23))]:
        a,b=V(a),V(b)
        for z in (-.059,.059):strut(r,a+Z*z,b+Z*z,.043,'steel',4)
        for j in range(8):
            z=(-1)**j*.059
            strut(r,a.lerp(b,j/8)-Z*z,a.lerp(b,(j+1)/8)+Z*z,.029,'oxide')
    tube(r,(-.086,.486,.302),(-.681,.857,.125),.102,'soot',10)
    for dx in (0,.185,.37):
        box(r,(.426+dx,-.595,.153),(.164,.159,.26),'wall2',Matrix.Rotation(.97,3,'X'))

def build():
    yard(add_part('Hall'))
    switchyard()
    p=add_part('Hall_Transformers')
    for x in UNITS:transformer(p,x)
    house(add_part('Hall_SwitchHouse'))
    fans(add_part('Hall_Cooler'))
    scaffold()
    rubble()

def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=20
    s.cycles.use_denoising=True
    return s

def log(message): print(message,flush=True)

def assemble():
    root=bpy.data.objects.new('ChinaGridStation',None)
    bpy.context.collection.objects.link(root)
    root.empty_display_size=.2
    group=bpy.data.objects.new('Fans',None)
    bpy.context.collection.objects.link(group)
    group.parent=root
    group.empty_display_size=.1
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
        obj.parent=group if p.parent=='Fans' else root
        obj.location=p.pivot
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
            elif name in ('Scaffold','Rubble'):factor=.62
            elif p.skins[i] in ('gravel','slab') and n.z>.94:factor=1.4
            elif p.skins[i] in ('tank','vane','alloy'):factor=1.32
            elif min(w,h)<.029:factor=.65
            # Keep a full texel inside the smallest sloping face.
            if factor!=1:
                w*=factor;h*=factor;uv=[(a*factor,b*factor) for a,b in uv]
            if h<.012:
                uv=[(a,b*.012/h) for a,b in uv]; h=.012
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
    image=bpy.data.images.new('Grid Station • field finish',width=SIZE,height=SIZE,alpha=False)
    image.colorspace_settings.name='sRGB'
    for key,mat in mats.items():
        g=Graph(mat);m=g.math
        geo=g.node('ShaderNodeNewGeometry')
        pos=geo.outputs['Position']; xyz=g.xyz(pos); norm=g.xyz(geo.outputs['True Normal'])
        grain=g.noise(pos,179,2); cloud=g.noise(pos,3.8,4)
        exposure=g.node('ShaderNodeAttribute');exposure.attribute_name='Dust exposure'
        col=g.tint(linear(SKINS[key][1]),m('ADD',.76,m('ADD',m('MULTIPLY',.29,cloud),m('MULTIPLY',.17,grain))))
        if key in ('wall','wall2','door','roof','roof2','teamroof','tank'):
            roofing=key in ('roof','roof2','teamroof')
            if roofing:
                lateral=xyz['Y']
                streak=g.noise(g.scale(pos,(1.6,25,2.3)),3.1,3)
            else:
                lateral=m('ADD',m('MULTIPLY',xyz['X'],m('ABSOLUTE',norm['Y'])),m('MULTIPLY',xyz['Y'],m('ABSOLUTE',norm['X'])))
                streak=g.noise(g.scale(pos,(24,24,1.15)),3.2,3)
            if key not in ('door','tank'):
                wave=m('COSINE',m('MULTIPLY',lateral,2*pi/(.02496 if roofing else .032)))
                col=g.tint(col,g.ramp(wave,-1,1,.78,1.08))
            if roofing:
                rust=g.ramp(streak,.478,.71,0,.76)
                col=g.mix(col,linear('695441'),m('MULTIPLY',rust,g.ramp(cloud,.28,.65,.23,.99)))
                # Overlap seams and fasteners. Both sides of the valley
                # collect fine sand on top of a dark rust and dirt band.
                yy=m('FRACT',m('DIVIDE',m('ADD',xyz['Y'],1.261),.606/3))
                lap=g.ramp(yy,0,.047,.70,0)
                col=g.mix(col,linear('46483e'),lap)
                xx=m('FRACT',m('DIVIDE',m('ADD',xyz['X'],.86),.727))
                fastx=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('SUBTRACT',xx,.038),11.9)))
                fasty=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz['Y'],1.261),pi/.0998)))
                heads=m('MULTIPLY',g.ramp(fastx,.05,.17,.85,0),g.ramp(fasty,.067,.23,1,0))
                col=g.mix(col,linear('414335'),heads)
                eave=m('MULTIPLY',g.ramp(xyz['Z'],.598,.676,.89,0),g.ramp(streak,.25,.70,.20,.89))
                col=g.mix(col,linear('594738'),eave)
                valley=g.ramp(m('ABSOLUTE',m('ADD',xyz['X'],.133)),.013,.121,1,0)
                col=g.mix(col,linear('3e3b31'),m('MULTIPLY',valley,g.ramp(streak,.23,.69,.39,.98)))
                sand=m('MULTIPLY',g.ramp(streak,.23,.59,.38,.05),g.ramp(wave,-1,1,1,.44))
                col=g.mix(col,linear('ac9775'),m('ADD',sand,m('MULTIPLY',valley,.070)))
            else:
                dirt=m('MULTIPLY',g.ramp(streak,.44,.74,0,.57),g.ramp(xyz['Z'],.19,.57,.31,1))
                col=g.mix(col,linear('504c3e'),dirt)
                if key=='wall':
                    band=m('MULTIPLY',g.ramp(xyz['Z'],.145,.29,0,1),g.ramp(xyz['Z'],.286,.314,1,0))
                    vents=m('MULTIPLY',g.ramp(xyz['X'],-.765,-.705,0,1),g.ramp(xyz['X'],-.24,-.20,1,0))
                    col=g.mix(col,linear('50402e'),m('MULTIPLY',m('MULTIPLY',band,vents),g.ramp(streak,.27,.62,.13,.64)))
        elif key=='team':
            # Slightly soiled splice covers and two rows of dark rivets.
            ax=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz['X'],1.225),pi/1.02)))
            ay=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz['Y'],.634),pi/(1.862/3))))
            cross=m('ABSOLUTE',m('SUBTRACT',ax,.097))
            end=m('ABSOLUTE',m('SUBTRACT',ay,.212))
            heads=m('MULTIPLY',g.ramp(cross,.010,.026,1,0),g.ramp(end,.019,.051,.95,0))
            col=g.mix(col,linear('634d37'),m('MULTIPLY',g.ramp(ay,.0,.52,.52,0),g.ramp(cloud,.27,.65,.22,.99)))
            col=g.tint(col,g.ramp(grain,.15,.82,.87,1.02))
            col=g.mix(col,linear('363832'),heads)
        elif key=='wood':
            grainwood=g.noise(g.scale(pos,(1.7,27,41)),5.9,2)
            col=g.tint(col,g.ramp(grainwood,.22,.79,.62,1.2))
        elif key=='glass':
            dustline=g.noise(g.scale(pos,(3.1,25,1.7)),6.1,3)
            dirt=m('ADD',g.ramp(cloud,.29,.75,.025,.18),g.ramp(dustline,.44,.77,0,.26))
            col=g.mix(col,linear('7c8070'),dirt)
        elif key in ('concrete','raw','slab'):
            col=g.tint(col,g.ramp(g.noise(pos,76,3),.24,.78,.82,1.1))
        if key=='gravel':
            chips=g.noise(pos,73,2)
            gravel=g.ramp(chips,.32,.67,.51,1.41)
            col=g.tint(col,m('MULTIPLY',gravel,g.ramp(cloud,.22,.82,.81,1.15)))
        if key=='slab':
            joint=None
            for ax,off in [('X',.40),('Y',.33)]:
                v=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz[ax],off),pi/.818)))
                l=g.ramp(v,0,.019,.69,0)
                joint=l if joint is None else m('MAXIMUM',joint,l)
            col=g.mix(col,linear('57584c'),joint)
            # Soiled apron: dispersed wheel tracks and asymmetric parked oil drips.
            for x,y,w,h,amount in [(.175,-1.45,.091,.067,.95),(.327,-1.44,.047,.037,.8),(-.55,-1.37,.128,.105,.43),(.808,-1.009,.105,.30,.37),(-1.13,-.817,.18,.13,.5)]:
                dx=m('DIVIDE',m('SUBTRACT',xyz['X'],x),w);dy=m('DIVIDE',m('SUBTRACT',xyz['Y'],y),h)
                dist=m('ADD',m('MULTIPLY',dx,dx),m('MULTIPLY',dy,dy))
                fac=g.ramp(m('ADD',dist,m('MULTIPLY',g.noise(pos,28,3),1.8)),.8,2.08,amount,0)
                col=g.mix(col,linear('464239'),fac)
        if key not in ('glass','slab','lamp','gravel'):
            edgecomps=[]
            for uvname in ('EdgeA','EdgeB'):
                uv=g.node('ShaderNodeUVMap');uv.uv_map=uvname
                xy=g.xyz(uv.outputs[0]);edgecomps.append(m('MINIMUM',xy[0],xy[1]))
            edge=m('MINIMUM',*edgecomps)
            wear=m('MULTIPLY',g.ramp(edge,0,.017,.42,0),g.ramp(grain,.19,.81,.48,1))
            col=g.mix(col,linear('454439'),wear)
            dust=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',cloud,.133)),.138,.494,.82,0)
            if key in ('rubber','dark','soot','vane'):dust=m('MULTIPLY',dust,.32)
            col=g.mix(col,linear('a99a7d'),m('MULTIPLY',exposure.outputs['Fac'],m('MULTIPLY',dust,g.ramp(grain,.18,.85,.72,1))))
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
    jpeg=HERE/'.grid-atlas.jpg'
    image.filepath_raw=str(jpeg)
    image.file_format='JPEG'
    scene.render.image_settings.quality=88
    image.save(quality=88)
    # Reload the encoded JPEG so the exporter embeds these exact source bytes.
    bpy.data.images.remove(image)
    image=bpy.data.images.load(str(jpeg))
    image.name='ChinaGridStation_FieldFinish'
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
    lane=m('ABSOLUTE',m('SUBTRACT',m('ABSOLUTE',m('ADD',xy['X'],-.209)),.21))
    track=m('MULTIPLY',g.ramp(lane,.04,.105,.23,0),g.ramp(xy['Y'],-1.75,-1.52,1,0))
    g.set(sh,'Base Color',g.mix(c,linear('827760'),m('MULTIPLY',track,g.ramp(coarse,.24,.76,.34,1))))
    grit=Part('grit')
    rr=random.Random(247)
    for _ in range(120):
        cx,cy=rr.uniform(-5.4,5.4),rr.uniform(-5.4,5.4)
        for j in range(rr.randint(3,12)):
            x=cx+rr.gauss(0,.114);y=cy+rr.gauss(0,.105)
            if abs(x)<1.53 and abs(y)<1.53:continue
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
    sun.rotation_euler=V((-.399,.246,-1)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.05;sun.data.angle=math.radians(1.8);sun.data.color=(1,.934,.81)
    bpy.ops.object.camera_add()
    cam=bpy.context.object;cam.name='RTS view • preview only'
    elev=math.radians(50);bearing=math.radians(24)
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
    aim((0,0,.425),5.04)
    scene.render.resolution_x=1560;scene.render.resolution_y=1344
    scene.render.filepath=str(HERE/'preview.png')
    log('Rendering completed facility')
    bpy.ops.render.render(write_still=True)
    for nm,obj in objects.items():obj.hide_render=nm not in ('Scaffold','Rubble')
    bpy.data.objects['Alluvium • preview only'].hide_render=True
    objects['Scaffold'].location=-right*2.13
    objects['Rubble'].location=right*2.22
    aim((0,0,.52),8.84)
    scene.render.resolution_x=1800;scene.render.resolution_y=936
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

def share_sampler():
    # Blender 5.3 writes identical texture bindings for each material even
    # with just one packed image. Share one binding too. Keep the BIN chunk
    # byte for byte, including the original JPEG and its bufferView.
    doc,data,binary=inspect_glb(FILE)
    textures=doc.get('textures',[])
    if len(textures)<2:return
    assert all(t==textures[0] for t in textures)
    doc['textures']=textures[:1]
    for m in doc['materials']:
        m['pbrMetallicRoughness']['baseColorTexture']['index']=0
    js=json.dumps(doc,separators=(',',':')).encode('utf8')
    js+=b' '*(-len(js)%4)
    tail=data[binary-8:]
    FILE.write_bytes(struct.pack('<4sIIII',b'glTF',2,20+len(js)+len(tail),len(js),0x4e4f534a)+js+tail)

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
    root='ChinaGridStation'
    fixed=['Hall','Hall_Transformers','Hall_Cooler','Hall_Pylons','Hall_Gantries','Hall_Lines','Hall_SwitchHouse']
    expected={root:None,**{n:root for n in fixed+['Fans','Scaffold','Rubble']},
              **{'Fan_'+str(i):'Fans' for i in range(1,6)}}
    assert pmap==expected,pmap
    assert sorted(mnames)==sorted(('Paint','Roof','TeamColor','Steel','Concrete','Dark'))
    assert len(data)<5_000_000
    assert all(abs(bbox[0][i]+1.5)<.001 and abs(bbox[1][i]-1.5)<.001 for i in (0,1))
    assert abs(bbox[0][2])<.0001 and 2<=bbox[1][2]<=2.2
    assert 8000<=total<=16000 and max(tris['Scaffold'],tris['Rubble'])<=2000
    rubble=bounds([bpy.data.objects['Rubble']]); assert rubble[1][2]<=.50
    assert not doc.get('animations') and not doc.get('cameras') and 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert bpy.data.objects[root].matrix_world.translation.length<1e-5
    assert bpy.data.objects[root].type==bpy.data.objects['Fans'].type=='EMPTY'
    assert all(not o.hide_render and not o.hide_viewport for o in obs)
    assert bounds([bpy.data.objects['Hall_Pylons']])[1][2]==bbox[1][2]
    def vectorfmt(t):return '('+', '.join(f'{v:.4f}' for v in t)+')'
    # Re-check moving clearances in the actual exported mesh. The outer
    # radius fits within the inscribed circle of the fan well. Test the
    # hub, pitched blades and guard bars together through a full turn.
    def tree(ob,rotation=None):
        matrix=ob.matrix_world
        if rotation is not None:matrix=matrix @ rotation
        return BVHTree.FromPolygons([matrix @ v.co for v in ob.data.vertices],
                [tri.vertices[:] for tri in ob.data.loop_triangles],all_triangles=True)
    shroud=tree(bpy.data.objects['Hall_Cooler'])
    gantries=bpy.data.objects['Hall_Gantries']
    lines=bpy.data.objects['Hall_Lines']
    steel=tree(gantries)
    wiring=tree(lines)
    assert not any(lines.data.materials[lines.data.loop_triangles[i].material_index].name=='Dark'
                   for i,j in wiring.overlap(steel)), 'Conductor clipping a gantry'
    log('All flexible conductors clear the portal steelwork')
    pivots=[]
    for k,origin in enumerate(FAN_ORIGINS):
        name='Fan_'+str(k+1)
        ob=bpy.data.objects[name]
        pos=ob.matrix_world.translation
        assert (V(origin)-pos).length<1e-5
        assert (ob.matrix_world.to_3x3()@Z-Z).length<1e-5
        assert max(math.hypot(v.co.x,v.co.y) for v in ob.data.vertices)<.179
        for step in range(36):
            assert not shroud.overlap(tree(ob,Matrix.Rotation(step*pi/18,4,'Z'))),name
        gltfpos=(pos.x,pos.z,-pos.y)
        pivots.append(f'| {name} | {vectorfmt(pos)} | {vectorfmt(gltfpos)} |')
    log('All five rotors clear their housings at 36 sampled angles each')
    log('Fan pivots in Blender and glTF coordinates\n'+'\n'.join(pivots))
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
    assert sum(doc['accessors'][prim['indices']]['count']//3 for m in doc['meshes'] for prim in m['primitives'])==total
    assert len(doc.get('textures',[]))==len(images)
    notes=[
        '# China Grid Station','',
        'Three steel portals carry the phase buses above two oil-filled transformers. Two diagonal towers tie the yard to the overhead line. The front switch house has two folded roof bays. The west bay and the top and end plates of each portal take the team tint.','',
        '## Verified model','',
        f'Blender {bpy.app.version_string} imported `grid-station.glb` in a fresh factory session. The imported mesh count matches the triangle indices in the binary file.','',
        f'- {total:,} triangles across all states. The completed station uses {total-tris["Scaffold"]-tris["Rubble"]:,}.',
        f'- {len(data):,} bytes ({len(data)/1048576:.2f} MiB).',
        f'- Combined Blender XYZ dimensions are {vectorfmt(V(bbox[1])-V(bbox[0]))} tiles. Bounds run from {vectorfmt(bbox[0])} to {vectorfmt(bbox[1])}. The pylons are the highest points.',
        f'- Rubble is {rubble[1][2]:.3f} tiles high.',
        '- The root is at ground centre (0, 0, 0). One unit is one tile. The front faces Blender −Y and glTF +Z. The exported up axis is +Y.',
        f'- TeamColor covers {coverage:.2f}% of the visible footprint, measured with 300 × 300 vertical rays on the completed station.',
        (f'- All six materials share one 2048 × 2048 sRGB base-colour JPEG baked at quality 88. The image is embedded in buffer view {images[0]["bufferView"]} with no URI. Each primitive uses one UV set.' if images else '- The bake failed. The model uses flat PBR colours.'),
        '- No cameras, lights or animation are exported. Both alternate states are visible in the GLB. Hide Scaffold and Rubble for normal play, or display either one alone.','',
        '## Imported hierarchy','',
        '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',*rows,'',
        '## Moving parts','',
        'Every rotor spins around its local vertical axis, Blender Z or glTF Y. Origins are measured in tiles. The shrouds and guards belong to Hall_Cooler. No intersections were found between the rotors and cooler at 10° intervals through a full turn.','',
        '| Rotor | Blender XYZ | glTF XYZ |','|---|---|---|',*pivots,'',
        '## Rebuild and scope','',
        '`/opt/homebrew/bin/blender -b --factory-startup --python build.py`','',
        'The script constructs the meshes, bakes the atlas, exports the GLB, launches the import check and renders both previews. The 50° desert view shows the front and right side. In the state preview the scaffold is on the left and the debris is on the right.','',
        ('All required parts and the base-colour bake are included. ' if images else 'The missing bake is the only required item omitted. ')+'Roughness uses material constants. The small green-blue windows share Dark to stay within six materials.',''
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
    share_sampler()
    if (HERE/'.grid-atlas.jpg').exists():(HERE/'.grid-atlas.jpg').unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    render_previews(scene,objects)

if __name__=='__main__':
    parts={}
    if '--verify' in sys.argv:verify()
    else:main()
