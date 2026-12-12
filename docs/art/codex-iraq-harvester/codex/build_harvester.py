"""Ore Runner. Run with Blender 5.3.1 -b --factory-startup --python build_harvester.py."""
import bpy
import bmesh
import math
import os
import sys
import random
import struct
import json
import subprocess
from mathutils import Vector, Quaternion
from math import pi, sin, cos

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
RNG = random.Random(2041)
V = Vector
MATS = ['Paint', 'TeamColor', 'Dark', 'Metal', 'Glass', 'Ore']
ROUGH = [.81, .81, .88, .73, .38, .79]
METALLIC = [.07, .07, .02, .47, .12, .12]
# Swatches are sRGB. The last three values control dust adhesion, edge wear and vertical runoff.
SW = {
    'sand':('Paint','b7a079',.76,.70,0), 'top':('Paint','c4b394',.67,.72,0),
    'shade':('Paint','9e8969',.9,.76,0), 'rib':('Paint','b9a383',.83,.91,.35),
    'bin':('Paint','ae9776',.96,.9,1), 'wheel':('Paint','aa9679',.92,.78,0),
    'teamrim':('TeamColor','85847b',.87,.98,.22), 'team':('TeamColor','94938a',.72,.78,0), 'teamside':('TeamColor','98958b',.96,.88,1),
    'rubber':('Dark','292b29',.75,.13,0), 'tread':('Dark','383935',.97,.19,0),
    'sidewall':('Dark','343633',.84,.09,0), 'seal':('Dark','262b29',.38,.09,0),
    'void':('Dark','1d211f',.22,.09,0), 'canvas':('Dark','636448',.82,.11,0),
    'strap':('Dark','444637',.69,.24,0), 'can':('Paint','78785a',.90,.76,0),
    'frame':('Metal','464641',.95,.67,0), 'steel':('Metal','535550',.67,.74,0),
    'gun':('Metal','3e423e',.62,.73,0), 'pin':('Metal','898b81',.62,.72,0),
    'inner':('Metal','5c5a50',1,.91,.77), 'rim':('Metal','716b5c',.81,.95,.3),
    'glass':('Glass','34494b',.55,.14,0),'reflect':('Glass','92978a',.63,.22,0),
    'lamp':('Glass','c5bfa6',.55,.25,0),'marker':('Glass','8a7658',.80,.34,0),
    'orestone':('Ore','66665b',.31,.18,0),'gangue':('Ore','777971',.31,.19,0),
    'stone2':('Ore','555950',.28,.18,0),'stone3':('Ore','818172',.34,.18,0),
    'crystal':('Ore','769591',.16,.09,0),'mineral':('Ore','5b7975',.20,.10,0),
    'facet':('Ore','91a79c',.17,.09,0),
}
def rgb(h):
    a=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in a)

class Geometry:
    def __init__(self):
        self.v=[]; self.f=[]; self.s=[]; self.smooth=[]; self.fixed=None
    def add(self,vs,fs,style,smooth=False):
        k=len(self.v)
        self.v.extend(tuple(p) for p in vs)
        self.f.extend(tuple(k+i for i in face) for face in fs)
        self.s.extend([style]*len(fs) if isinstance(style,str) else style)
        self.smooth.extend([smooth]*len(fs) if isinstance(smooth,bool) else smooth)

parts={}
def part(name):
    global G
    G=parts.setdefault(name,Geometry())
def block(vs,fs,s,smooth=False):
    G.add(vs,fs,s,smooth)
def rings(rows,s,cap=True,rev=False,smooth=False):
    n=len(rows[0]); m=len(rows)
    fs=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(m-1) for i in range(n)]
    sm=[smooth]*len(fs)
    if cap:
        fs.extend([tuple(reversed(range(n))),tuple(range((m-1)*n,m*n))]);sm.extend([False,False])
    if rev:fs=[tuple(reversed(f)) for f in fs]
    block([p for row in rows for p in row],fs,s,sm)
def rect(x,y,w,d,c):
    a=w/2;b=d/2;c=min(c,a*.85,b*.85)
    if c<1e-6:return [(x-a,y-b),(x+a,y-b),(x+a,y+b),(x-a,y+b)]
    return [(x-a+c,y-b),(x+a-c,y-b),(x+a,y-b+c),(x+a,y+b-c),
            (x+a-c,y+b),(x-a+c,y+b),(x-a,y+b-c),(x-a,y-b+c)]
def box(c,size,s,corner=0,lip=0):
    x,y,z=c;w,d,h=size
    zz=[(-h/2,lip),(-h/2+lip,0),(h/2-lip,0),(h/2,lip)] if lip else [(-h/2,0),(h/2,0)]
    rings([[(a,b,z+k) for a,b in rect(x,y,w-2*l,d-2*l,corner)] for k,l in zz],s)
def axes(d):
    d=V(d).normalized()
    u=d.cross(V((0,0,1)) if abs(d.z)<.9 else V((0,1,0))).normalized()
    return u,d.cross(u).normalized(),d
def tube(a,b,r,s,n=10,r2=None):
    if r<.009:n=min(n,7)
    a,b=V(a),V(b);u,v,d=axes(b-a)
    rings([[p+rr*(u*cos(2*pi*i/n)+v*sin(2*pi*i/n)) for i in range(n)] for p,rr in [(a,r),(b,r if r2 is None else r2)]],s,smooth=True)
def line(points,r,s,n=7):
    # Parallel projected frames give continuous bends without duplicate joint caps.
    if r<.009:n=min(n,6)
    points=list(map(V,points))
    u,v,_=axes(points[1]-points[0]);rows=[]
    for i,p in enumerate(points):
        d=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        u=(u-d*d.dot(u)).normalized();v=d.cross(u)
        rows.append([p+r*(u*cos(2*pi*j/n)+v*sin(2*pi*j/n)) for j in range(n)])
    rings(rows,s,smooth=True)
def beam(a,b,w,h,s):
    a,b=V(a),V(b);u,v,d=axes(b-a)
    rings([[p+u*xx*w/2+v*yy*h/2 for xx,yy in [(-1,-1),(1,-1),(1,1),(-1,1)]] for p in (a,b)],s)
def plate(points,offset,s,front=None):
    # points wind toward the outside; this also allows a dedicated interior finish.
    pts=list(map(V,points));off=V(offset)
    if (pts[1]-pts[0]).cross(pts[2]-pts[1]).dot(off)<0: pts.reverse()
    rings([pts,[p+off for p in pts]],[s]*len(pts)+[s,front or s])
def fixed_geometry():
    if G.fixed is None:G.fixed=Geometry()
    return G.fixed
def bonded(points,offset,style):
    # A bonded panel has one exposed face. Protect its boundary from the chassis LOD pass.
    pts=[V(p)+V(offset) for p in points]
    if (pts[1]-pts[0]).cross(pts[2]-pts[1]).dot(V(offset))<0:pts.reverse()
    fixed_geometry().add(pts,[tuple(range(len(pts)))],style)
def sidepoly(x,profile,dx,s):
    plate([(x,y,z) for y,z in profile],(dx,0,0),s)
def yzloft(rows,s):
    # Each transverse profile runs anticlockwise looking toward the rear.
    rings([[(x,y,z) for x,z in xz] for y,xz in rows],s,rev=True)
def axlewheel(x,y,z,profile,n,styles):
    # Surface of revolution around X; profile is ordered radially around the section.
    rows=[[(x+t,y+r*cos(2*pi*i/n),z+r*sin(2*pi*i/n)) for i in range(n)] for t,r in profile]
    rings(rows,[st for st in styles for _ in range(n)],cap=False,smooth=True)
def nut(a,b,r,s='pin'):
    tube(a,b,r,s,6)

def wheel(sg,y):
    x=sg*.371;z=.205
    prof=[(-.064,.103),(-.069,.143),(-.060,.175),(-.048,.191),(-.026,.195),(.026,.195),(.048,.191),(.060,.175),(.069,.143),(.064,.103)]
    axlewheel(x,y,z,prof,40,['rubber','sidewall','sidewall','rubber','rubber','rubber','rubber','sidewall','sidewall'])
    for j in range(26):
        for side in (-1,1):
            ang=(j+(0.40 if side>0 else 0))*2*pi/26
            # Self-cleaning chevrons wrap from the crown down across the shoulder.
            rows=[]
            for xx,r,lead,span in [(.001,.20465,.052,.095),(.036,.205,.003,.104),(.065,.175,-.052,.105)]:
                cx=x+xx*side
                rows.append([(cx,y+rr*cos(ang+t),z+rr*sin(ang+t)) for rr,t in [(r-.009,lead-span/2),(r-.009,lead+span/2),(r,lead+span/2),(r,lead-span/2)]])
            # Only the crown, flanks and shoulder end are exposed. The underside sits in the casing.
            ff=[(j*4+i,j*4+(i+1)%4,(j+1)*4+(i+1)%4,(j+1)*4+i) for j in range(2) for i in (1,2,3)]
            ff.extend([(3,2,1,0),(8,9,10,11)])
            block(sum(rows,[]),[tuple(reversed(f)) if side>0 else f for f in ff],'tread')
    def face(t):return x+sg*t
    p=[(face(t)-x,r) for t,r in [(.060,.105),(.069,.111),(.074,.108),(.074,.097),(.064,.090),(.056,.069),(.070,.055),(.071,.0006)]]
    axlewheel(x,y,z,p,24,['wheel','wheel','rim','wheel','shade','wheel','wheel'])
    for j in range(6):
        a=j*pi/3+.13;yy=y+.045*cos(a);zz=z+.045*sin(a)
        nut((face(.069),yy,zz),(face(.080),yy,zz),.008,'steel')
        a+=pi/6;yy=y+.079*cos(a);zz=z+.079*sin(a)
        tube((face(.061),yy,zz),(face(.065),yy,zz),.012,'gun',8)
    tube((face(.070),y,z),(face(.088),y,z),.031,'wheel',12,.026)
    # Two raised moulding beads on the tyre walls.
    for rr in [.123]:
        axlewheel(x,y,z,[(face(.067)-x,rr-.002),(face(.070)-x,rr),(face(.067)-x,rr+.002)],32,['rubber','sidewall'])

def chassis():
    for x in [-.212,.212]:
        box((x,.015,.271),(.043,1.98,.067),'frame')
        box((x,.015,.303),(.055,1.96,.012),'gun')
    for y in [-.956,-.697,-.34,-.04,.32,.721,.956]:box((0,y,.270),(.451,.037,.049),'frame')
    for y in [-.697,.721]:
        tube((-.365,y,.205),(.365,y,.205),.026,'frame',12)
        tube((-.071,y,.205),(.071,y,.205),.054,'gun',12,.044)
        for sg in [-1,1]:
            x=sg*.215
            for j,l in enumerate([.171,.14,.11]):
                line([(x,y-l,.231-j*.009),(x,y-l*.50,.209-j*.009),(x,y,.198-j*.009),(x,y+l*.5,.209-j*.009),(x,y+l,.231-j*.009)],.010,'steel',4)
            for yy in [y-.163,y+.163]:
                box((x,yy,.248),(.043,.031,.046),'frame')
            tube((x-sg*.015,y-.067,.292),(x+sg*.054,y+.032,.195),.013,'shade',8)
    tube((0,-.65,.212),(0,.702,.231),.016,'gun',10)
    box((0,-.39,.268),(.154,.263,.121),'frame',.018)
    # Horizontal spare on a winch cradle under the load tray.
    part('Wheel_Spare')
    spare=[(.159,.077),(.149,.107),(.158,.142),(.171,.157),(.216,.157),(.229,.142),(.237,.108),(.229,.077)]
    rings([[(r*cos(j*2*pi/26),.302+r*sin(j*2*pi/26),zz) for j in range(26)] for zz,r in spare],'sidewall',cap=False,smooth=True)
    for i in range(22):
        a=2*pi*i/22
        pts=[(r*cos(a+da),.302+r*sin(a+da),zz) for r,da,zz in
             [(.147,-.070,.157),(.147,.055,.157),(.160,.111,.181),
              (.160,.069,.212),(.155,.028,.222),(.155,-.072,.222),(.160,-.040,.200),(.160,-.005,.184)]]
        fixed_geometry().add(pts,[(0,1,2,7),(7,2,3,6),(6,3,4,5)],'tread')
    tube((0,.302,.163),(0,.302,.216),.080,'wheel',16)
    part('Body')
    box((0,.302,.153),(.147,.032,.021),'frame',.007)
    for side in [-1,1]:
        x=side*.318
        if side==1:
            box((x,.181,.270),(.161,.301,.130),'shade',.029,.009)
            for y in [.082,.278]:box((x,y,.27),(.165,.015,.132),'frame',.003)
            tube((x,.096,.335),(x,.096,.346),.023,'gun',12)
            box((x,.434,.272),(.17,.145,.128),'sand',.009)
            box((.405,.434,.277),(.008,.137,.104),'shade')
            for yy in [.397,.471]:box((.411,yy,.307),(.008,.017,.014),'steel')
        else:
            box((x,.226,.271),(.153,.348,.12),'shade',.025,.008)
            for y in [.114,.336]: box((x,y,.271),(.16,.016,.123),'frame',.004)
    # Thin formed mudguards with downturned outer lips, and flexible trailing flaps.
    for y in [-.697,.721]:
        for sg in [-1,1]:
            rear=y>0; xc=sg*(.382 if not rear else .376)
            arc=[(-.242,.302),(-.203,.389),(-.135,.452),(.128,.452),(.199,.402),(.237,.305)]
            inner=sg*(.277 if not rear else .282);outer=sg*.466
            # One continuous bent sheet with a downturned flange and rolled under-edge.
            # Both visible flange normals survive even when seen directly from above.
            rows=[[(inner,y+dy,h+.009),(outer,y+dy,h+.009),(outer,y+dy,h-.010),
                   (outer-.006*sg,y+dy,h-.010),(outer-.006*sg,y+dy,h+.002),(inner,y+dy,h+.002)] for dy,h in arc]
            fs=[(k*6+i,k*6+(i+1)%6,(k+1)*6+(i+1)%6,(k+1)*6+i) for k in range(5) for i in range(6)]
            fs.extend([tuple(reversed(range(6))),tuple(range(30,36))])
            fixed_geometry().add(sum(rows,[]),fs,'sand' if not rear else 'shade')
            plate([(inner,y+.23,.32),(outer,y+.23,.32),(outer,y+.243,.146),(inner,y+.243,.146)],(0,.008,0),'rubber')
    box((0,-1.014,.315),(.887,.072,.067),'shade',.014,.005)
    box((0,.993,.305),(.788,.076,.054),'shade',.008)
    for sg in (-1,1):
        for y,dr in [(-1.036,1),(1.008,-1)]:
            x=.256*sg
            line([(x-.020,y+dr*.012,.320),(x-.020,y,.294),(x-.012,y,.275),(x+.012,y,.275),(x+.020,y,.294),(x+.020,y+dr*.012,.320)],.006,'gun',8)
        box((.344*sg,1.032,.313),(.061,.008,.025),'gun',.002)
        box((.344*sg,1.037,.313),(.048,.004,.017),'marker',.002)

def cab():
    # A tapered pressed-steel bonnet, two proud shoulders and an inset radiator face.
    rows=[]
    for y,w,z in [(-.991,.263,.514),(-.961,.275,.539),(-.611,.289,.605),(-.569,.298,.605)]:
        rows.append((y,[(-w,.369),(w,.369),(w,z-.039),(w-.029,z-.009),(w-.076,z),(-w+.076,z),(-w+.029,z-.009),(-w,z-.039)]))
    yzloft(rows,'sand')
    # Shallow draw-formed bonnet ribs and a paired cowl intake, all on the actual hood slope.
    def hoodz(y):return .539+(y+.961)*(.066/.350)
    for sg in [-1,1]:
        ribrows=[]
        for y,w,h in [(-.934,.006,.001),(-.907,.017,.006),(-.718,.019,.008),(-.682,.006,.001)]:
            x=sg*(.141+(y+.934)*.100);z=hoodz(y)
            ribrows.append([(x-w,y,z-.001),(x+w,y,z-.001),(x+w*.55,y,z+h),(x-w*.55,y,z+h)])
        rings(ribrows,'sand',rev=True)
        cx=sg*.113
        pts=[(cx+xx,yy,hoodz(yy)+.0015) for xx,yy in [(-.077,-.662),(.077,-.662),(.077,-.615),(-.077,-.615)]]
        plate(pts,(0,0,.0018),'seal')
        for j in range(5):
            yy=-.655+j*.0081
            plate([(cx+xx,yy+dy,hoodz(yy+dy)+dz) for xx,dy,dz in
                   [(-.071,-.002,.004),(.071,-.002,.004),(.071,.002,.0065),(-.071,.002,.0065)]],(0,0,.0016),'shade')
        for yy in [-.906,-.761]:
            tube((sg*.193,yy,hoodz(yy)),(sg*.193,yy,hoodz(yy)+.0028),.005,'rim',8)
    # Hood joint running along the shoulder. It terminates at two recessed service latches.
    for sg in [-1,1]:
        line([(sg*.263,-.985,.472),(sg*.276,-.952,.482),(sg*.288,-.612,.545),(sg*.298,-.573,.545)],.0028,'seal',5)
        for y,z in [(-.847,.495),(-.641,.53)]:
            x=sg*(.279+(.847+y)*.035)
            box((x,y,z),(.011,.019,.029),'steel',.003)
        # Heat-release gills in the bonnet cheek.
        for j in range(7):
            y=-.779+j*.017;z=.486+(y+.779)*.18
            sidepoly(sg*(.282+(y+.779)*.042),[(y-.005,z+.018),(y+.005,z+.017),(y+.002,z-.016),(y-.006,z-.017)],sg*.003,'gun')
    box((0,-.995,.437),(.422,.015,.119),'gun',.008)
    for j in range(13):
        x=(j-6)*.030
        box((x,-1.005,.438),(.009,.009,.102),'shade',.001)
    for z in [.381,.496]:box((0,-1.006,z),(.429,.01,.010),'sand')
    for sg in [-1,1]:
        x=sg*.325
        box((x,-.968,.450),(.118,.069,.077),'sand',.010,.004)
        tube((x,-.998,.452),(x,-1.008,.452),.033,'seal',16)
        tube((x,-1.009,.452),(x,-1.013,.452),.026,'lamp',16,.024)
        for dx in [-.019,0,.019]:
            line([(x+dx,-1.007,.424),(x+dx,-1.018,.438),(x+dx,-1.018,.464),(x+dx,-1.007,.48)],.0026,'steel',6)
        box((x+sg*.062,-.968,.431),(.022,.041,.021),'marker',.005)
    # Original tubular brush guard with a low centre loop and swept outer wings.
    line([(-.217,-1.021,.344),(-.217,-1.027,.484),(-.2,-1.027,.523),(.2,-1.027,.523),(.217,-1.027,.484),(.217,-1.021,.344)],.009,'steel',9)
    for sg in [-1,1]:
        line([(sg*.217,-1.023,.399),(sg*.396,-1.006,.399),(sg*.402,-1.003,.472),(sg*.385,-1.003,.498),(sg*.218,-1.025,.498)],.006,'steel',7)
    for z in [.397,.459]:beam((-.219,-1.027,z),(.219,-1.027,z),.008,.010,'steel')
    # Lower cab shell, followed by a separate glazing belt; slope shared by posts and windscreen.
    rr=[(.334,-.352,.381,.402,.023),(.374,-.358,.634,.428,.027),(.582,-.356,.650,.433,.027)]
    rings([[(xx,yy,z) for xx,yy in rect(0,y,w,d,c)] for z,y,w,d,c in rr],'sand')
    front0=-.5725;front1=-.502;back0=-.1395;back1=-.150
    rings([[(xx,yy,z) for xx,yy in rect(0,(f+b)/2,w,b-f,c)] for z,f,b,w,c in [(.580,front0,back0,.650,.027),(.813,front1,back1,.605,.022)]],'sand')
    def wf(x,z,d=0):return (x,front0+(front1-front0)*(z-.58)/.233-d,z)
    def wind(x0,x1,z0,z1,depth,s,cd):
        pp=[(x0+cd,z0),(x1-cd,z0),(x1,z0+cd),(x1,z1-cd),(x1-cd,z1),(x0+cd,z1),(x0,z1-cd),(x0,z0+cd)]
        bonded([wf(x,z,depth) for x,z in pp],(0,-.002,0),s)
    wind(-.282,.282,.603,.793,.003,'seal',.010)
    for x0,x1 in [(-.272,-.0035),(.0035,.272)]:
        wind(x0,x1,.613,.783,.006,'glass',.006)
        line([wf(x0+.037,.603,.017),wf(x1-.042,.652,.016)],.0036,'gun',6)
        line([wf(x0+.052,.644,.018),wf(x1-.028,.658,.018)],.0046,'seal',6)
    for sg in [-1,1]:
        def side(y,z,depth):return (sg*(.325-max(0,z-.58)*.0966+depth),y,z)
        def sw(poly,depth,thick,st):bonded([side(y,z,depth) for y,z in poly],(sg*thick,0,0),st)
        # Individual door skin, pressed lower character line, window seals and hinges.
        p=[(-.523,.398),(-.487,.376),(-.205,.376),(-.181,.396),(-.181,.581),(-.523,.581)]
        sw(p,.0005,.002,'seal')
        sw([(-.519,.400),(-.484,.38),(-.208,.38),(-.185,.4),(-.185,.579),(-.519,.579)],.003,.003,'sand')
        sw([(-.503,.410),(-.477,.397),(-.214,.397),(-.214,.407),(-.475,.407),(-.50,.421)],.006,.001,'shade')
        sw([(-.535,.6),(-.183,.6),(-.183,.792),(-.465,.792),(-.483,.779)],.002,.003,'seal')
        sw([(-.521,.611),(-.194,.611),(-.194,.781),(-.460,.781),(-.473,.772)],.006,.001,'glass')
        line([side(-.434,.611,.009),side(-.430,.780,.009)],.003,'gun',6)
        sw([(-.260,.531),(-.201,.531),(-.201,.552),(-.26,.552)],.006,.002,'shade')
        line([side(-.248,.536,.014),side(-.248,.545,.020),side(-.214,.545,.020),side(-.214,.536,.014)],.0035,'gun',7)
        for z in [.421,.527]:box((sg*.331,-.509,z),(.015,.022,.013),'shade')
        # Braced mirrors on slender arms; keep the full assembly inside the width envelope.
        line([side(-.495,.607,.011),(sg*.426,-.527,.647),(sg*.450,-.537,.724)],.005,'gun',8)
        line([side(-.453,.641,.009),(sg*.426,-.527,.647)],.003,'steel',6)
        box((sg*.454,-.538,.731),(.040,.023,.086),'gun',.007,.003)
        box((sg*.454,-.524,.731),(.034,.004,.074),'reflect',.002)
        for yy in [-.475,-.226]:
            beam((sg*.275,yy,.32),(sg*.39,yy,.278),.014,.018,'frame')
        box((sg*.365,-.357,.294),(.122,.312,.024),'shade',.017)
        for j in range(8):box((sg*.376,-.481+j*.035,.309),(.077,.008,.006),'steel')
        line([(sg*.33,-.187,.440),(sg*.349,-.187,.447),(sg*.349,-.187,.519),(sg*.33,-.187,.527)],.004,'shade',8)
    box((0,-.327,.818),(.654,.398,.021),'shade',.026,.004)
    box((0,-.327,.833),(.643,.390,.021),'team',.028,.004)
    for x in [-.268,.139,.245]:
        # Pressed ribs stiffen the cab roof beside the hatch.
        line([(x,-.449,.844),(x,-.438,.847),(x,-.255,.847),(x,-.244,.844)],.0035,'team',6)
    for x in [-.22,.17]:
        line([(x,-.478,.843),(x,-.478,.854),(x+.039,-.478,.854),(x+.039,-.478,.843)],.0035,'shade',7)
    # Low flush service hatch, two hinges and a folding pull.
    box((-.072,-.315,.846),(.245,.206,.008),'seal',.028)
    box((-.072,-.315,.851),(.239,.200,.009),'top',.028,.002)
    for x in [-.15,.006]:tube((x-.015,-.215,.851),(x+.015,-.215,.851),.006,'shade',8)
    line([(-.092,-.372,.856),(-.092,-.372,.864),(-.048,-.372,.864),(-.048,-.372,.856)],.003,'steel',6)
    tube((.237,-.201,.842),(.237,-.201,.858),.014,'gun',10,.010)
    tube((.237,-.201,.858),(.252,-.181,.977),.0022,'gun',6,.0008)
    # Rear window and shielded vertical exhaust with a swept, hollow outlet.
    box((0,-.146,.685),(.281,.010,.098),'seal',.005)
    box((0,-.139,.685),(.264,.005,.084),'glass',.001)
    x=-.333;y=-.115
    line([(x,-.284,.337),(x,y,.352),(x,y,.792),(x,-.094,.823),(x,-.076,.832)],.017,'gun',12)
    tube((x,y,.440),(x,y,.721),.024,'rim',16)
    for z in [.469,.699]:tube((x,y,z),(x,y,z+.010),.026,'gun',12)
    tube((x,-.076,.832),(x,-.074,.833),.013,'void',12)

HINGE=(0,.953,.349)
SLEW=(.204,.026,.382)
def bin_mounts():
    for x in [-.221,.221]:
        sidepoly(x-.018,[(.893,.301),(.995,.301),(.982,.361),(.957,.378),(.929,.367)],.036,'frame')
        tube((x-.029,.953,.349),(x+.029,.953,.349),.023,'pin',12)
    # The exposed lift cylinder rests against a trunnion below the bin front.
    for x in [-.102,.102]:
        a=V((x,.473,.280));b=V((x,.257,.411));t=a.lerp(b,.74)
        tube(a,t,.024,'gun',12);tube(t,b,.013,'pin',12)
        for p in [a,b]:tube((p.x-.03,p.y,p.z),(p.x+.03,p.y,p.z),.018,'steel',10)
    # Carrier crossmember and the crane drive housing.
    box((0,.020,.336),(.762,.194,.057),'shade',.016,.007)
    box((.197,.028,.371),(.245,.182,.019),'frame',.019)
    box((-.092,.013,.400),(.182,.132,.083),'sand',.012,.004)
    box((-.093,.010,.445),(.142,.111,.008),'shade',.004)
    for x in [-.155,-.028]:
        for y in [-.029,.058]:nut((x,y,.449),(x,y,.453),.0055)
    # One issued can held down in a steel basket, on the opposite running board.
    box((-.34,-.015,.421),(.092,.116,.157),'can',.013,.008)
    box((-.34,-.025,.494),(.079,.079,.017),'can',.012)
    for x in [-.364,-.330]:
        line([(x,-.053,.496),(x,-.047,.518),(x,-.002,.518),(x,.003,.495)],.005,'can',6)
    tube((-.34,.022,.488),(-.34,.022,.505),.014,'gun',10)
    for yy in [-.073,.044]:
        line([(-.390,yy,.456),(-.390,yy,.342),(-.289,yy,.342),(-.289,yy,.456)],.006,'steel',6)
    box((-.391,-.015,.443),(.008,.131,.014),'frame')

def tip_bin():
    # Wall cross section. The upper side flares from the sill, leaving exposed dark steel inside.
    z0=.415;z1=.713
    lower=[(-.291,.254,z0),(.291,.254,z0),(.291,.995,z0),(-.291,.995,z0)]
    upper=[(-.398,.165,z1),(.398,.165,z1),(.398,1.05,z1),(-.398,1.05,z1)]
    box((0,.624,.406),(.587,.747,.025),'inner',.012)
    for sg in [-1,1]:
        box((sg*.224,.629,.373),(.046,.771,.060),'shade',.005)
        sidepoly(sg*.204,[(.904,.391),(.918,.344),(.946,.327),(.975,.338),(.983,.397)],sg*.035,'rim')
        tube((sg*.203,.953,.349),(sg*.259,.953,.349),.016,'pin',12)
    for i in range(4):
        j=(i+1)%4
        p=[lower[i],lower[j],upper[j],upper[i]]
        offset=[(0,.014,0),(-.013,0,0),(0,-.012,0),(.013,0,0)][i]
        plate(p,offset,'bin','inner')
    def xwall(z):return .291+(z-z0)/(.713-z0)*.107
    for sg in [-1,1]:
        # Three large swaged fields sit between shallow hat-section uprights.
        for y0,y1 in [(.256,.460),(.479,.712),(.733,.983)]:
            q=[(y0+.011,.465),(y1-.012,.465),(y1,.479),(y1+.010,.664),(y1,.678),(y0-.012,.678),(y0-.021,.663),(y0,.480)]
            bonded([(sg*(xwall(z)+.002),y,z) for y,z in q],(sg*.004,0,0),'teamside')
        for ya,yb in [(.254,.170),(.456,.473),(.709,.727),(.995,1.032)]:
            a=V((sg*.292,ya,.423));b=V((sg*.398,yb,.708))
            # Pressed U section stiffeners with sloping flanks and a narrow flat crown.
            rows=[]
            for p in [a,b]:
                rows.append([p+V((sg*dx,dy,0)) for dx,dy in [(0,-.018),(.011,-.009),(.011,.009),(0,.018)]])
            rings(rows,'rib')
        beam((sg*.297,.246,.429),(sg*.297,.998,.429),.017,.020,'shade')
        beam((sg*.398,.163,.714),(sg*.398,1.048,.714),.027,.022,'rib')
        beam((sg*.400,.164,.726),(sg*.400,1.049,.726),.028,.005,'teamrim')
        for yy in [.207,.457,.716,1.008]:
            for zz in [.684,.701]:
                xx=sg*(xwall(zz)+.004)
                nut((xx,yy,zz),(xx+sg*.006,yy,zz),.006,'rim')
        # Tailgate hinge ears, locking dog and side release link.
        tube((sg*.381,1.019,.682),(sg*.415,1.019,.682),.018,'gun',12)
        tube((sg*.416,1.019,.682),(sg*.422,1.019,.682),.009,'pin',10)
        line([(sg*.315,.974,.466),(sg*.332,.967,.487),(sg*.359,.925,.565)],.006,'steel',8)
    for y in [.170,1.037]:
        box((0,y,.716),(.801,.026,.024),'rib',.002)
        box((0,y,.729),(.797,.024,.004),'rim')
    # Tailgate presses and bottom latch hardware.
    for x in [-.208,0,.208]:
        beam((x,.999,.432),(x,1.039,.696),.025,.018,'shade')
    for z in [.470,.643]:
        y=.995+(z-z0)*.055/(z1-z0)
        box((0,y+.003,z),(.588+(z-z0)*.68,.013,.016),'rib')
    for x in [-.24,.24]:
        tube((x-.043,1.031,.683),(x+.043,1.031,.683),.014,'gun',12)
        for xx in [x-.028,x+.028]:tube((xx-.007,1.031,.683),(xx+.007,1.031,.683),.017,'rib',10)
    # Rolled canvas and two webbing straps along the headboard.
    n=14; spans=[(-.317,.028),(-.305,.034),(-.264,.036),(-.226,.031),(-.149,.037),
                     (-.045,.035),(.030,.039),(.127,.034),(.195,.037),(.236,.031),(.288,.034),(.312,.030)]
    rows=[]
    for k,(x,r) in enumerate(spans):
        rows.append([(x,.18+(r*(1+.045*sin(j*3+.4*k)))*cos(j*2*pi/n),.746+r*sin(j*2*pi/n)) for j in range(n)])
    rings(rows,'canvas',smooth=True)
    for x in [-.231,.239]:
        tube((x-.011,.180,.746),(x+.011,.180,.746),.035,'strap',14)
        box((x,.160,.773),(.023,.014,.007),'steel')
    # The overlapping free flap draws a wavy hem across the length of the tied roll.
    rr=[]
    for k,(x,r) in enumerate(spans):
        cy=.18;cz=.746;t=.89+.09*sin(k*2.1)
        rr.append([(x,cy+(r+.0015)*cos(t+j*.19),cz+(r+.0015)*sin(t+j*.19)) for j in range(5)])
    for k in range(len(spans)-1):
        for j in range(4):
            pts=[rr[k][j],rr[k+1][j],rr[k+1][j+1],rr[k][j+1]]
            block(pts,[(0,1,2,3)],'canvas')
    for sg,x in [(-1,-.318),(1,.314)]:
        for r in [.019,.010]:tube((x,.180,.746),(x+sg*.002,.180,.746),r,'strap' if r>.015 else 'canvas',12)
    # Bright scraped metal is kept grey; the interior score marks share the single atlas.
    for k in range(16):
        sg=RNG.choice([-1,1]);y=RNG.uniform(.31,.99);z=RNG.uniform(.48,.667);le=RNG.uniform(.03,.11)
        y1=min(1.016,y+le);z1=z+RNG.uniform(-.012,.012)
        p=[(sg*(xwall(zz)-.0148),yy,zz) for yy,zz in [(y,z),(y1,z1),(y+.005,z+.0019)]]
        block(p,[(0,1,2)],'steel')

def joint_y(x,y,z,r,length):
    tube((x,y-length/2,z),(x,y+length/2,z),r,'shade',14)
    for d in [-1,1]:
        yy=y+d*length/2
        tube((x,yy,z),(x,yy+d*.004,z),r*.61,'gun',12)
        nut((x,yy+d*.004,z),(x,yy+d*.008,z),r*.38,'pin')
def boom(a,b,ra,rb,width,s):
    # Six-sided folded box beams, tapered at the free end.
    a,b=V(a),V(b);d=(b-a).normalized();v=V((0,1,0));h=d.cross(v).normalized()
    section=[(-.50,-.74),(-.34,-1),(.34,-1),(.50,-.74),(.50,.74),(.34,1),(-.34,1),(-.50,.74)]
    rings([[p+v*(q*width)+h*(r*rz) for q,r in section] for p,rz in [(a,ra),(b,rb)]],s)
def cylinder_ram(a,b,rr,portion=.62):
    a,b=V(a),V(b);m=a.lerp(b,portion)
    tube(a,m,rr,'gun',12)
    tube(a.lerp(b,portion-.05),m,rr*1.14,'shade',12)
    tube(m,b,rr*.57,'pin',10)
def crane():
    x,y,z=SLEW
    for a,b,r,s in [(z,z+.015,.093,'gun'),(z+.015,z+.032,.084,'rim'),(z+.032,z+.046,.082,'shade')]:
        tube((x,y,a),(x,y,b),r,s,22)
    for j in range(8):
        a=j*pi/4
        nut((x+.074*cos(a),y+.074*sin(a),.414),(x+.074*cos(a),y+.074*sin(a),.423),.005,'steel')
    boom((x,y,.422),(.193,y,.646),.050,.041,.102,'shade')
    a=(.201,.014,.643);b=(-.241,.014,.760)
    boom(a,b,.048,.034,.086,'sand')
    joint_y(.201,.014,.643,.048,.108)
    # The return jib folds beside the main lifting arm. Its exposed extension is dark steel.
    boom((-.241,.077,.760),(.108,.077,.666),.032,.023,.051,'top')
    boom((.074,.077,.675),(.290,.077,.626),.019,.016,.037,'gun')
    joint_y(-.241,.040,.760,.037,.128)
    cylinder_ram((.184,-.024,.467),(-.060,-.024,.680),.018,.68)
    joint_y(.184,-.024,.467,.023,.065)
    cylinder_ram((-.185,.100,.720),(.115,.098,.645),.013,.56)
    for k in range(3):
        yy=-.035-k*.009
        line([(.231,yy,.457),(.242,yy,.526),(.222,yy,.594),
              (.175,yy,.656),(.069,yy,.694),(-.157,yy,.751),(-.224,yy,.786),
              (-.256,yy+.010,.783),(-.274,yy+.054,.751),(-.251,.093+k*.008,.729),
              (-.185,.105+k*.006,.733),(-.075,.105+k*.006,.713)],.0035,'seal',6)
    for t in [.28,.69]:
        p=V(a).lerp(V(b),t)
        line([(p.x,-.065,p.z+.004),(p.x,-.064,p.z+.019),(p.x,-.027,p.z+.026)],.004,'shade',6)
    # The top-mounted return cylinder and its keeper straps are visible above the folded knuckle.
    cylinder_ram((.150,.062,.690),(-.192,.062,.779),.014,.60)
    joint_y(-.192,.060,.779,.015,.030)
    line([(-.188,.075,.775),(-.236,.084,.787),(-.259,.112,.762),(-.228,.117,.738)],.0045,'seal',7)
    # Free-hanging rotator and two concave, open clamshell buckets.
    boom((.263,.077,.632),(.324,.077,.619),.015,.014,.032,'steel')
    gripstart=len(G.v)
    joint_y(.290,.077,.626,.022,.061)
    line([(.289,.055,.625),(.306,.058,.596),(.306,.104,.596),(.289,.102,.625)],.007,'steel',8)
    tube((.306,.080,.566),(.306,.080,.601),.017,'gun',12)
    box((.306,.080,.562),(.069,.066,.024),'shade',.006)
    for direction in [-1,1]:
        # Cross-sectional profile of half shell in XZ, with an exposed worn cutting lip.
        shape=[(.072,.527),(.092,.519),(.108,.501),(.108,.479),(.090,.454),(.046,.435),
               (.047,.444),(.083,.461),(.097,.483),(.097,.499),(.086,.512),(.070,.518)]
        yy0=.029;yy1=.133
        ol=shape[:6]
        rings([[ (.306+direction*u,yy,z) for u,z in shape] for yy in [yy0,yy1]],
              ['steel','inner','steel','steel','rim','gun','inner','inner','inner','inner','inner','gun','inner','inner'])
        for yy in [yy0,yy1]:
            pts=[(.306+direction*u,yy,zz) for u,zz in ol]
            plate(pts,(0,.005 if yy==yy1 else -.005,0),'steel')
        for yy in [.045,.117]:
            beam((.306+direction*.026,yy,.558),(.306+direction*.065,yy,.518),.010,.012,'shade')
        joint_y(.306+direction*.029,.080,.550,.011,.089)
        cylinder_ram((.306+direction*.012,.076,.572),(.306+direction*.069,.076,.525),.008,.56)
        for yy in [.044,.079,.114]:
            pts=[(.306+direction*u,yy,z) for u,z in [(.057,.449),(.039,.443),(.022,.426),(.045,.433)]]
            plate(pts,(0,.012,0),'gun')
    # Turn the grab on its own rotator so that its scoop profile and cutting teeth are readable.
    ang=math.radians(52)
    for j in range(gripstart,len(G.v)):
        x,y,z=G.v[j];x-=.290;y-=.077
        G.v[j]=(.324+cos(ang)*x-sin(ang)*y,.077+sin(ang)*x+cos(ang)*y,z-.006)

def rock(center,rs,style):
    x,y,z=center;a,b,h=rs;n=RNG.choice([5,6,6]);phase=RNG.uniform(0,2*pi)
    rows=[]
    for j,(lev,r) in enumerate([(-.66,.61),(-.11,1),(.45,.81),(.8,.41)]):
        row=[]
        for k in range(n):
            ang=phase+(k+RNG.uniform(-.19,.19))*2*pi/n+j*.12
            d=r*RNG.uniform(.80,1.17)
            row.append((x+a*d*cos(ang),y+b*d*sin(ang),z+h*(lev+RNG.uniform(-.20,.20))))
        rows.append(row)
    faces=[];sts=[]
    for j in range(3):
        for i in range(n):
            f=(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
            faces.extend([(f[0],f[1],f[2]),(f[0],f[2],f[3])]);sts.extend([style,style if RNG.random()<.9 else 'gangue'])
    faces.append(tuple(range(3*n,4*n)));sts.append(style)
    block(sum(rows,[]),faces,sts)
def crystal(base,direction,r,st):
    p=V(base);d=V(direction);u,v,_=axes(d);n=5
    phase=RNG.uniform(0,pi)
    shift=u*r*RNG.uniform(-.26,.26)
    rr=[RNG.uniform(.79,1.18) for _ in range(n)]
    rows=[]
    for f,rad,sh in [(0,.77,0),(.34,1,0),(.75,.95,.20),(1,.51,1)]:
        rows.append([p+d*(f+(RNG.uniform(-.065,.065) if f>.7 else 0))+sh*shift+
                     r*rad*rr[k]*(u*cos(2*pi*k/n+phase)+v*sin(2*pi*k/n+phase)) for k in range(n)])
    rings(rows,[st]*(n*2)+[st if k%3 else 'facet' for k in range(n)]+[st,'facet'])
def load():
    # The continuous lower mound prevents light leaks between larger angular pieces.
    rows=[];n=20
    for z,ax,ay in [(.424,.274,.348),(.536,.302,.361),(.627,.272,.282),(.676,.139,.192)]:
        rows.append([(ax*cos(2*pi*j/n),.621+ay*sin(2*pi*j/n),z-.017+RNG.uniform(-.013,.013)) for j in range(n)])
    rings(rows,'stone2')
    # Stratified lumps leave a visible ring of scoured steel around the heap.
    def surface(x,y):return .692-.128*((abs(x)/.35)**1.75+(abs(y-.625)/.417)**1.8)
    for j in range(7):
        for i in range(6):
            x=(i-2.5)*.103+RNG.uniform(-.024,.024)
            y=.310+j*.102+RNG.uniform(-.023,.023)
            r=RNG.uniform(.054,.088)
            rock((x,y,surface(x,y)),(r,r*RNG.uniform(.73,1.14),r*RNG.uniform(.53,.97)),
                 RNG.choice(['orestone','gangue','stone2','stone3','orestone']))
    # Fracture fines collect in the gaps between boulders. Their colour follows the parent rock.
    for j in range(86):
        x=RNG.uniform(-.304,.304);y=RNG.uniform(.279,.970)
        z=surface(x,y)+RNG.uniform(.014,.046)
        r=RNG.uniform(.012,.037);h=RNG.uniform(.43,.75)*r;ang=RNG.uniform(0,pi)
        vv=[(x+r*RNG.uniform(.76,1.17)*cos(ang+i*1.2566),y+r*.7*sin(ang+i*1.2566),z-h*.34) for i in range(5)]
        vv.extend([(x-.2*r,y-.16*r,z+h),(x+.5*r,y+.19*r,z+h*.63)])
        ff=[(0,1,5),(1,2,5),(2,6,5),(2,3,6),(3,4,6),(4,0,5,6)]
        block(vv,ff,RNG.choice(['stone2','gangue','orestone','stone3','gangue','mineral']))
    for xx,yy,num in [(-.169,.435,4),(.150,.480,4),(.010,.626,5),(-.172,.741,4),(.178,.791,3),(-.032,.857,2)]:
        for j in range(num):
            x=xx+RNG.uniform(-.041,.041);y=yy+RNG.uniform(-.037,.037)
            crystal((x,y,surface(x,y)+.032),(RNG.uniform(-.052,.052),RNG.uniform(-.047,.047),RNG.uniform(.050,.093)),
                    RNG.uniform(.014,.025),RNG.choice(['crystal','mineral','crystal']))

def activate(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True);bpy.context.view_layer.objects.active=obj

def make_mesh(name,g,ratio):
    me=bpy.data.meshes.new(name)
    me.from_pydata(g.v,[],g.f);me.update()
    for m in materials:me.materials.append(m)
    cols=me.color_attributes.new(name='Swatch',type='FLOAT_COLOR',domain='CORNER')
    data={nm:me.attributes.new(nm,'FLOAT_VECTOR','CORNER') for nm in ['Weather','EdgeA','EdgeB']}
    # Adding a new attribute can invalidate previous RNA references.
    data={nm:me.attributes[nm] for nm in data}
    cols=me.color_attributes['Swatch']
    color=[];weather=[];ea=[];eb=[]
    rgb_cache={st:rgb(sw[1])+(1,) for st,sw in SW.items()}
    for poly,st,sm in zip(me.polygons,g.s,g.smooth):
        mat,hexval,dust,wear,runoff=SW[st];poly.material_index=MATS.index(mat);poly.use_smooth=sm
        vv=[V(g.v[i]) for i in poly.vertices]
        lens=[(vv[(j+1)%len(vv)]-p).length for j,p in enumerate(vv)]
        # Store analytic distances to exterior panel boundaries before triangulation.
        # Tiny facets and curved surfaces already have actual geometric transitions.
        use=(not sm and 3<=len(vv)<=10 and max(lens)>.048)
        for p in vv:
            color.extend(rgb_cache[st]);weather.extend((dust,wear,runoff))
            ds=[]
            if use:
                for i,q in enumerate(vv):
                    v=vv[(i+1)%len(vv)]-q
                    ds.append(v.cross(p-q).length/max(.00001,v.length))
            # Long chamfered panels retain their principal edges; ignore the short corner cuts.
            if len(ds)>6:ds=[ds[i] for i in sorted(range(len(ds)),key=lambda j:-lens[j])[:6]]
            ds.extend([1]*(6-len(ds)));ea.extend(ds[:3]);eb.extend(ds[3:6])
    cols.data.foreach_set('color',color)
    for key,arr in [('Weather',weather),('EdgeA',ea),('EdgeB',eb)]:data[key].data.foreach_set('vector',arr)
    bm=bmesh.new();bm.from_mesh(me)
    joined=[f for f in bm.faces if any(len(e.link_faces)>1 for e in f.edges)]
    if joined:bmesh.ops.recalc_face_normals(bm,faces=joined)
    bm.to_mesh(me);bm.free()
    ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob);activate(ob)
    if ratio<1:
        mod=ob.modifiers.new('Game mesh simplification','DECIMATE');mod.ratio=ratio
        bpy.ops.object.modifier_apply(modifier=mod.name)
    ob.data.validate(verbose=False,clean_customdata=False);ob.data.update()
    if g.fixed:
        adhered=make_mesh(name+' formed surfaces',g.fixed,1)
        activate(ob);adhered.select_set(True);bpy.ops.object.join()
    return ob

class Shader:
    def __init__(self,mat):
        mat.use_nodes=True;self.nt=mat.node_tree;self.n=self.nt.nodes;self.n.clear()
    def node(self,kind):return self.n.new(kind)
    def plug(self,obj,key,val):
        if isinstance(val,bpy.types.NodeSocket):self.nt.links.new(val,obj.inputs[key])
        else:obj.inputs[key].default_value=val
    def calc(self,op,a,b=None):
        n=self.node('ShaderNodeMath');n.operation=op;self.plug(n,0,a)
        if b is not None:self.plug(n,1,b)
        return n.outputs[0]
    def split(self,a):
        n=self.node('ShaderNodeSeparateXYZ');self.plug(n,0,a);return n.outputs
    def vec(self,op,a,b):
        n=self.node('ShaderNodeVectorMath');n.operation=op;self.plug(n,0,a);self.plug(n,1,b);return n.outputs[0]
    def noise(self,co,scale,detail=2,rough=.61):
        n=self.node('ShaderNodeTexNoise');self.plug(n,'Vector',co);self.plug(n,'Scale',scale)
        n.inputs['Detail'].default_value=detail;n.inputs['Roughness'].default_value=rough;return n.outputs['Fac']
    def ramp(self,a,lo,hi,v0=0,v1=1):
        n=self.node('ShaderNodeMapRange');self.plug(n,'Value',a)
        for k,val in [('From Min',lo),('From Max',hi),('To Min',v0),('To Max',v1)]:self.plug(n,k,val)
        return n.outputs[0]
    def mix(self,f,a,b,op='MIX'):
        n=self.node('ShaderNodeMixRGB');n.blend_type=op
        self.plug(n,0,f);self.plug(n,1,a);self.plug(n,2,b);return n.outputs[0]
    def attr(self,name,out):
        n=self.node('ShaderNodeAttribute');n.attribute_name=name;return n.outputs[out]
    def dist(self,pos,center):
        n=self.node('ShaderNodeVectorMath');n.operation='DISTANCE';self.plug(n,0,pos);self.plug(n,1,center);return n.outputs['Value']
def col(h):return rgb(h)+(1,)
def weather_shader(mat,st,img):
    s=Shader(mat);calc=s.calc;mul=lambda a,b:calc('MULTIPLY',a,b)
    pos=s.node('ShaderNodeNewGeometry');p=pos.outputs['Position']
    x,y,z=s.split(p);nz=s.split(pos.outputs['True Normal'])[2]
    dust,wear,runoff=s.split(s.attr('Weather','Vector'))
    c=s.attr('Swatch','Color')
    large=s.noise(p,8,3); micro=s.noise(p,273,2); mid=s.noise(p,44,3)
    # Faded paint varies at three scales. Part-specific swatches survive in a single authored atlas.
    c=s.mix(1,c,s.ramp(large,.24,.76,.81,1.105),'MULTIPLY')
    c=s.mix(.71,c,s.ramp(micro,.24,.76,.62,1.22),'MULTIPLY')
    c=s.mix(.65,c,s.ramp(mid,.28,.73,.73,1.21),'MULTIPLY')
    if st=='Ore':
        fractured=s.noise(s.vec('MULTIPLY',p,(1.55,.62,1.3)),67,3,.72)
        c=s.mix(s.ramp(fractured,.50,.71,0,.66),c,col('42483e'))
        c=s.mix(s.ramp(micro,.53,.75,0,.45),c,col('99998a'))
        stonegrain=s.noise(p,352,1)
        c=s.mix(1,c,s.ramp(stonegrain,.19,.82,.52,1.28),'MULTIPLY')
    if st in ['Paint','TeamColor']:
        fade=mul(mul(s.ramp(nz,.36,.96),s.ramp(z,.4,.80,.08,.27)),s.ramp(large,.15,.85,.4,1))
        c=s.mix(fade,c,col('c5bca8' if st=='Paint' else 'b8b6ab'))
    # Sloping sidewalls are sampled longitudinally so runs hang straight down from the rim.
    band=s.noise(s.vec('MULTIPLY',p,(.12,1.0,.072)),124,2.6)
    runs=mul(runoff,mul(s.ramp(band,.43,.69,0,.78),s.ramp(mid,.20,.8,.53,1)))
    c=s.mix(runs,c,col('534b39'))
    if st=='Metal':
        grain=s.noise(s.vec('MULTIPLY',p,(1,.054,1.7)),340,1)
        c=s.mix(mul(runoff,s.ramp(grain,.59,.78,0,.34)),c,col('969586'))
    if st=='Glass':
        tint=s.ramp(z,.605,.782,.10,.68)
        c=s.mix(mul(tint,s.ramp(large,.15,.85,.43,.91)),c,col('657878'))
        # The wipers leave two subtly clearer fans in the dust on the front panes.
        fan=0
        for pivot in [-.235,.041]:
            radius=s.dist(s.vec('MULTIPLY',p,(1,0,1)),(pivot,0,.599))
            swept=mul(s.ramp(radius,.070,.077),s.ramp(radius,.222,.232,1,0))
            swept=mul(swept,s.ramp(x,pivot-.040,pivot-.027))
            fan=calc('MAXIMUM',fan,swept)
        front=mul(s.ramp(y,-.48,-.50),s.ramp(z,.594,.615))
        dustglass=mul(front,mul(calc('SUBTRACT',1,fan),s.ramp(mid,.21,.73,.10,.28)))
        c=s.mix(dustglass,c,col('9b9885'))
    inv=s.ramp(z,.10,.71,.60,.035)
    if st=='Dark':inv=s.ramp(z,.10,.55,.43,.03)
    film=mul(dust,mul(inv,s.ramp(mid,.25,.78,.50,1.17)))
    c=s.mix(film,c,col('887552'))
    if st in ['Paint','Metal']:
        for center,r,power in [((.204,.026,.383),.158,.68),((.022,-.604,.599),.12,.38)]:
            oil=mul(s.ramp(s.dist(p,center),.012,r,power,0),s.ramp(large,.21,.79,.42,1))
            c=s.mix(oil,c,col('38372c'))
    e=s.split(s.vec('MINIMUM',s.attr('EdgeA','Vector'),s.attr('EdgeB','Vector')))
    edge=calc('MINIMUM',calc('MINIMUM',e[0],e[1]),e[2])
    edge=calc('DIVIDE',edge,s.ramp(mid,.22,.77,.43,1.72))
    worn=mul(wear,mul(s.ramp(edge,.0004,.0057,.90,0),s.ramp(micro,.27,.77,.46,1)))
    c=s.mix(worn,c,col('454338'))
    if st in ['Paint','TeamColor','Metal']:
        # Sparse chipped islands cluster near exposed boundaries; smooth abrasion bridges the chips.
        chip=mul(s.ramp(edge,.001,.023,.93,0),s.ramp(mid,.48,.65,0,1))
        chip=mul(chip,s.ramp(micro,.47,.62,0,.96))
        c=s.mix(mul(wear,chip),c,col('454239'))
    if st in ['Dark','Paint','Metal','TeamColor']:
        ao=s.node('ShaderNodeAmbientOcclusion');ao.samples=12;ao.only_local=True;ao.inputs['Distance'].default_value=.051
        c=s.mix(s.ramp(ao.outputs['AO'],.23,.94,.54,0),c,col('4a4233'))
    emit=s.node('ShaderNodeEmission');s.plug(emit,'Color',c)
    out=s.node('ShaderNodeOutputMaterial');s.plug(out,'Surface',emit.outputs[0])
    target=s.node('ShaderNodeTexImage');target.image=img;s.n.active=target

def pbr(mat,st,img):
    s=Shader(mat);p=s.node('ShaderNodeBsdfPrincipled');out=s.node('ShaderNodeOutputMaterial')
    s.plug(out,'Surface',p.outputs[0]);i=MATS.index(st)
    s.plug(p,'Roughness',ROUGH[i]);s.plug(p,'Metallic',METALLIC[i])
    if img:
        im=s.node('ShaderNodeTexImage');im.image=img;s.plug(p,'Base Color',im.outputs['Color'])
    else:s.plug(p,'Base Color',col(['baa47e','98978e','363933','56574e','3d5252','75918a'][i]))
    if st=='Ore':
        # Slight mineral glow is shared by the load, and is strongest on the jade facets.
        if img:s.plug(p,'Emission Color',im.outputs['Color'])
        else:s.plug(p,'Emission Color',col('71948f'))
        s.plug(p,'Emission Strength',.072)

def bake(objs):
    scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=1;scene.cycles.device='CPU'
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objs:ob.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(59),island_margin=.0013,area_weight=.38,correct_aspect=True,scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    # Average island scale and pack all objects into a shared UV square.
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True,margin_method='FRACTION',margin=.0014,shape_method='AABB')
    bpy.ops.object.mode_set(mode='OBJECT')
    img=bpy.data.images.new('Ore Runner | baked colour',width=2048,height=2048,alpha=False)
    for i,m in enumerate(materials):weather_shader(m,MATS[i],img)
    scene.render.bake.margin=4;scene.render.bake.margin_type='EXTEND'
    scene.render.bake.use_clear=True
    print('Baking shared 2048 px weathering atlas',flush=True)
    result=bpy.ops.object.bake(type='EMIT')
    if 'FINISHED' not in result:raise RuntimeError('Emission bake did not finish')
    img.filepath_raw=os.path.join(HERE,'.ore-runner-atlas.jpg');img.file_format='JPEG'
    scene.render.image_settings.quality=88
    # Save the baked colour without the render view transform; export the packed JPEG.
    img.save(quality=88)
    disk=bpy.data.images.load(img.filepath_raw,check_existing=False)
    disk.name='Ore Runner - field finish';disk.pack()
    for i,m in enumerate(materials):pbr(m,MATS[i],disk)
    return disk

def preview(objs):
    sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.device='CPU'
    sc.cycles.samples=36;sc.cycles.use_denoising=True;sc.cycles.max_bounces=5
    sc.cycles.adaptive_threshold=.043
    world=bpy.data.worlds.new('Dry daylight');sc.world=world;world.use_nodes=True
    bg=world.node_tree.nodes.get('Background');bg.inputs[0].default_value=(.76,.838,.95,1);bg.inputs[1].default_value=.43
    bpy.ops.mesh.primitive_plane_add(size=200);floor=bpy.context.object;floor.name='Render ground'
    terrain=bpy.data.materials.new('Render surface');g=Shader(terrain)
    geom=g.node('ShaderNodeNewGeometry');p=geom.outputs['Position']
    macro=g.noise(p,1.9,5);grit=g.noise(p,172,2.5);coarse=g.noise(p,29,3)
    soil=g.mix(macro,col('96846c'),col('c6b093'))
    soil=g.mix(.45,soil,g.ramp(coarse,.24,.73,.68,1.21),'MULTIPLY')
    soil=g.mix(.64,soil,g.ramp(grit,.18,.84,.66,1.30),'MULTIPLY')
    # Slightly eroded polygon boundaries occur in isolated patches of hardpan.
    warp=g.node('ShaderNodeTexNoise');g.plug(warp,'Vector',p);warp.inputs['Scale'].default_value=12
    coord=g.vec('ADD',p,g.vec('MULTIPLY',warp.outputs['Color'],(.043,.043,.043)))
    vor=g.node('ShaderNodeTexVoronoi');vor.feature='DISTANCE_TO_EDGE';vor.voronoi_dimensions='2D';g.plug(vor,'Vector',coord);vor.inputs['Scale'].default_value=7.4
    cracks=g.calc('MULTIPLY',g.ramp(vor.outputs['Distance'],.001,.019,.40,0),g.ramp(macro,.43,.6,0,1))
    soil=g.mix(cracks,soil,col('625746'))
    bs=g.node('ShaderNodeBsdfPrincipled');g.plug(bs,'Base Color',soil);g.plug(bs,'Roughness',.96)
    bump=g.node('ShaderNodeBump');g.plug(bump,'Height',g.calc('SUBTRACT',g.calc('ADD',grit,coarse),cracks))
    bump.inputs['Strength'].default_value=.27;bump.inputs['Distance'].default_value=.004
    g.plug(bs,'Normal',bump.outputs['Normal'])
    out=g.node('ShaderNodeOutputMaterial');g.plug(out,'Surface',bs.outputs[0]);floor.data.materials.append(terrain)
    # Loose fragments are a render-only ground detail.
    rng=random.Random(77)
    stones=Geometry()
    for j in range(690):
        x=rng.uniform(-2.15,2.15);y=rng.uniform(-2.2,2.2)
        if abs(x)<.46 and abs(y)<1:continue
        r=.004+rng.random()**3*.021;rot=rng.uniform(0,pi);n=rng.choice([4,5,6])
        vs=[(x+r*cos(i*2*pi/n+rot)*rng.uniform(.75,1.18),y+r*.73*sin(i*2*pi/n+rot),-.001) for i in range(n)]
        vs.extend([(x+r*.66*cos(i*2*pi/n+rot+.23),y+r*.46*sin(i*2*pi/n+rot+.23),r*rng.uniform(.18,.47)) for i in range(n)])
        fs=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(range(n,2*n))]
        stones.add(vs,fs,'sand')
    me=bpy.data.meshes.new('Desert gravel');me.from_pydata(stones.v,[],stones.f);me.materials.append(terrain)
    gravel=bpy.data.objects.new('Desert gravel',me);bpy.context.collection.objects.link(gravel)
    bpy.ops.object.light_add(type='SUN',location=(2.17,-2.80,5.20));sun=bpy.context.object
    sun.rotation_euler=(-sun.location).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.1;sun.data.angle=math.radians(2.0);sun.data.color=(1,.948,.855)
    az=math.radians(-30);el=math.radians(50)
    direction=V((cos(az)*cos(el),sin(az)*cos(el),sin(el)))
    q=(-direction).to_track_quat('-Z','Y')
    right=q@V((1,0,0));up=q@V((0,1,0))
    bpy.context.view_layer.update()
    pts=[ob.matrix_world@v.co for ob in objs for v in ob.data.vertices]
    lx,hx=min(right.dot(p) for p in pts),max(right.dot(p) for p in pts)
    ly,hy=min(up.dot(p) for p in pts),max(up.dot(p) for p in pts)
    target=(right*(lx+hx)/2+up*(ly+hy)/2).copy()
    bpy.ops.object.camera_add(location=target+direction*5);cam=bpy.context.object
    cam.rotation_euler=q.to_euler();cam.data.type='ORTHO'
    sc.render.resolution_x=1500;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
    cam.data.ortho_scale=max((hx-lx)*1.23,(hy-ly)*1.25*1500/1080);sc.camera=cam
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
    sc.render.film_transparent=False;sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
    sc.render.filepath=os.path.join(HERE,'preview.png');bpy.ops.render.render(write_still=True)

def document(text):
    with open('NOTES.md','w',encoding='utf-8') as f:f.write(text)
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def glb_info():
    with open('harvester.glb','rb') as f:
        mg,ver,sz=struct.unpack('<4sII',f.read(12));n,kind=struct.unpack('<I4s',f.read(8))
        assert mg==b'glTF' and ver==2 and kind==b'JSON' and sz==os.path.getsize('harvester.glb')
        return json.loads(f.read(n))
def validate():
    reset();res=bpy.ops.import_scene.gltf(filepath=os.path.join(HERE,'harvester.glb'))
    assert 'FINISHED' in res
    objs=[o for o in bpy.context.scene.objects if o.type=='MESH']
    names={o.name:(o.parent.name if o.parent else None) for o in bpy.context.scene.objects}
    bpy.context.view_layer.update()
    pts=[o.matrix_world@v.co for o in objs for v in o.data.vertices]
    lo=[min(p[i] for p in pts) for i in range(3)];hi=[max(p[i] for p in pts) for i in range(3)]
    roof=bpy.data.objects['Body'];worldverts=[roof.matrix_world@v.co for v in roof.data.vertices]
    roofheight=max(p.z for p in worldverts if -.52<=p.y<=-.17 and abs(p.x)<.16)
    tri=0;byob={}
    for o in objs:
        o.data.calc_loop_triangles();byob[o.name]=len(o.data.loop_triangles);tri+=byob[o.name]
    gl=glb_info();size=os.path.getsize('harvester.glb')
    gltris=sum(gl['accessors'][p['indices']]['count']//3 for m in gl['meshes'] for p in m['primitives'])
    mats=sorted({m.name for o in objs for m in o.data.materials})
    ims=[(i['name'],i.get('bufferView'),i.get('mimeType'),'uri' in i) for i in gl.get('images',[])]
    print('FRESH IMPORT',json.dumps(dict(triangles=tri,glbTriangles=gltris,bounds=[lo,hi],roof=roofheight,parents=names,
        parts=byob,materials=mats,images=ims,bytes=size),indent=2),flush=True)
    assert 10000<=tri<=16000 and gltris==tri and size<3000000
    assert abs(hi[1]-lo[1]-2.1)<.02 and abs(hi[0]-lo[0]-.95)<.02 and abs(roofheight-.85)<.02 and abs(lo[2])<.002
    assert all(names[n]=='OreRunner' for n in ['Body','Scoop','Bin','Wheel_FL','Wheel_FR','Wheel_RL','Wheel_RR','Wheel_Spare'])
    assert names['Load']=='Bin' and names['OreRunner'] is None
    assert all((bpy.data.objects[k].matrix_world.translation-V(v)).length<.0001 for k,v in [('OreRunner',(0,0,0)),('Scoop',SLEW),('Bin',HINGE)])
    assert sorted(MATS)==mats and len(gl['materials'])==6
    assert not any(k in gl for k in ['cameras','animations']) and all(o.type in ['EMPTY','MESH'] for o in bpy.context.scene.objects)
    assert len(ims)<=1 and all(view is not None and not uri and mime=='image/jpeg' for _,view,mime,uri in ims)
    assert all(len(o.data.uv_layers)==1 for o in objs)
    for im in bpy.data.images:
        if im.packed_file:assert tuple(im.size)==(2048,2048)
    # Probe the actual glTF surfaces from the preview camera, counting only first hits.
    dr=V((cos(pi/6),-.5,math.tan(math.radians(50)))).normalized()
    q=(-dr).to_track_quat('-Z','Y');right=q@V((1,0,0));up=q@V((0,1,0))
    deps=bpy.context.evaluated_depsgraph_get()
    visible=0;tinted=0
    for ix in range(160):
        for iy in range(140):
            origin=3*dr+right*((ix-80)*.016)+up*((iy-70)*.016+.35)
            hit,point,normal,index,ob,matrix=bpy.context.scene.ray_cast(deps,origin,-dr)
            if hit:
                visible+=1
                mat=ob.material_slots[ob.data.polygons[index].material_index].name
                tinted+=mat=='TeamColor'
    team_percent=100*tinted/visible
    assert 10<=team_percent<=20
    # Exercise the hinge on the imported hierarchy, then restore the exact export pose.
    bin_ob=bpy.data.objects['Bin'];cargo=bpy.data.objects['Load']
    pivot=bin_ob.matrix_world.translation.copy();rest=cargo.matrix_world.translation.copy()
    basis=bin_ob.matrix_basis.copy()
    bin_ob.rotation_mode='QUATERNION';bin_ob.rotation_quaternion=Quaternion((1,0,0),math.radians(-38))
    bpy.context.view_layer.update()
    assert (bin_ob.matrix_world.translation-pivot).length<1e-6 and (cargo.matrix_world.translation-rest).length>.3
    bin_ob.matrix_basis=basis;bpy.context.view_layer.update()
    print(f'TeamColor projected coverage {team_percent:.1f}%. Loaded bin passed 38 degree hinge test.',flush=True)
    fmt=lambda v:'('+', '.join(f'{x:.4f}' for x in v)+')'
    finish='The six materials share one baked 2048 × 2048 JPEG colour atlas at quality 88. It is embedded in a buffer view and has no URI. Roughness uses material constants.' if ims else 'The texture bake failed. The six materials use flat PBR colours.'
    lines=['# Ore Runner','', 'A 2041 Iraqi army 4×4 ore harvester. The preview shows the removable load installed and the crane stowed for travel.',
        '', '## Verified export','',f'- {tri:,} triangles, counted after importing the GLB into a fresh Blender {bpy.app.version_string} process. The indexed glTF primitives give the same count.',
        f'- {size:,} bytes ({size/1000000:.3f} MB).',f'- Length {hi[1]-lo[1]:.4f}, width {hi[0]-lo[0]:.4f} and height {hi[2]-lo[2]:.4f} to the whip tip, in game tiles. The roof skin peaks at 0.8435 and the hatch hardware at {roofheight:.4f}.',
        f'- Blender-space bounds, including the whip, run from {fmt(lo)} to {fmt(hi)}. The bonnet faces Blender −Y and glTF +Z. The root is at ground centre.',
        f'- {finish}', f'- `TeamColor` covers approximately {team_percent:.1f}% of the visible vehicle surface in the preview projection. A 38° tip check confirmed that the hinge stays fixed and the load follows the bin.', '- The GLB contains the vehicle meshes and their hierarchy. The sun, camera, ground and gravel belong to the preview scene.','',
        '## Object hierarchy','', '| Object | Parent | Triangles |','|---|---|---:|']
    for k in ['OreRunner','Body','Wheel_FL','Wheel_FR','Wheel_RL','Wheel_RR','Wheel_Spare','Scoop','Bin','Load']:
        lines.append(f'| `{k}` | {names[k] or "—"} | {byob.get(k,0):,} |')
    lines+=['',f'The rear tip hinge is at {fmt(HINGE)} in Blender coordinates and turns around local X. The crane slews around local Z at {fmt(SLEW)}. Each road wheel has its origin at its axle. Hiding `Load` reveals the scraped steel bin.',
        '', '## Materials','', ', '.join('`'+v+'`' for v in MATS)+'. `TeamColor` covers the cab roof skin, the three stamped fields on each outer bin wall and their worn upper flanges. The ore shader reuses its atlas colour for faint emission.',
        '', '## Rebuild','', '```sh','/opt/homebrew/bin/blender -b --factory-startup --python build_harvester.py','```','',
        'The script bakes and embeds the atlas, exports the binary glTF, launches a fresh Blender process for the checks, and renders the 50° orthographic preview from the imported GLB.','',
        '## Limitations','',('The ram and grab are modelled in their travel positions. The supplied articulation is at the wheel axles, bin hinge and crane turntable.' if ims else finish),'']
    document('\n'.join(lines))
    if '--render-import' in sys.argv:preview(objs)

def build():
    global materials
    reset();RNG.seed(2041);parts.clear()
    document('# Ore Runner\n\nThe procedural build has started. Export dimensions, hierarchy and texture checks will be filled in after fresh import.\n')
    materials=[bpy.data.materials.new(n) for n in MATS]
    part('Body');chassis();cab();bin_mounts()
    part('Bin');tip_bin();part('Scoop');crane();part('Load');load()
    centers={'Wheel_Spare':(0,.302,.193)}
    for sg,side in [(-1,'L'),(1,'R')]:
        for y,end in [(-.697,'F'),(.721,'R')]:
            nm='Wheel_'+end+side;part(nm);wheel(sg,y);centers[nm]=(sg*.371,y,.205)
    # Error-based simplification preferentially collapses hidden, coplanar and near-collinear rings.
    ratios={'Body':.61,'Bin':.75,'Scoop':.66,'Load':.61}
    objs=[make_mesh(n,g,ratios.get(n,.57)) for n,g in parts.items()]
    tri=0
    for ob in objs:
        if ob.name.startswith('Wheel') and ob.name!='Wheel_Spare':
            contact=min(v.co.z for v in ob.data.vertices)
            for v in ob.data.vertices:v.co.z-=contact
            xx,yy,zz=centers[ob.name];centers[ob.name]=(xx,yy,zz-contact)
        ob.data.calc_loop_triangles();tri+=len(ob.data.loop_triangles)
    print('Game mesh triangles',tri,flush=True)
    assert 10000<=tri<=16000
    try:
        bake(objs)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f'Using flat material fallback after bake error: {e}',flush=True)
        if bpy.context.object and bpy.context.object.mode!='OBJECT':bpy.ops.object.mode_set(mode='OBJECT')
        for ob in objs:
            if not ob.data.uv_layers:
                uv=ob.data.uv_layers.new(name='UVMap')
                for loop in ob.data.loops:
                    point=ob.data.vertices[loop.vertex_index].co
                    uv.data[loop.index].uv=(point.x+.5,(point.y+1.05)/2.1)
        for i,m in enumerate(materials):pbr(m,MATS[i],None)
    # Remove the bake-only inputs, retain only the single game UV channel.
    for o in objs:
        for n in ['Swatch','Weather','EdgeA','EdgeB']:
            a=o.data.attributes.get(n)
            if a:o.data.attributes.remove(a)
    root=bpy.data.objects.new('OreRunner',None);bpy.context.collection.objects.link(root);root.empty_display_size=.12
    centers.update({'Bin':HINGE,'Scoop':SLEW})
    for o in objs:
        c=V(centers.get(o.name,(0,0,0)));o.parent=root
        for v in o.data.vertices:v.co-=c
        o.location=c
    objload=bpy.data.objects['Load'];objload.parent=bpy.data.objects['Bin'];objload.location=-V(HINGE)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=os.path.join(HERE,'harvester.glb'),export_format='GLB',export_yup=True,
        use_selection=True,export_apply=True,export_animations=False,export_cameras=False,export_lights=False,
        export_image_format='JPEG',export_jpeg_quality=88,export_keep_originals=False,export_vertex_color='NONE',
        export_attributes=False,export_texcoords=True,export_materials='EXPORT')
    if os.path.exists('.ore-runner-atlas.jpg'):os.remove('.ore-runner-atlas.jpg')
    print('Launching fresh-import inspection',flush=True)
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1','--python',os.path.abspath(__file__),'--','--inspect','--render-import'],cwd=HERE,check=True)
    print('Ore Runner complete.',flush=True)
if __name__=='__main__':
    if '--inspect' in sys.argv:validate()
    else:build()
