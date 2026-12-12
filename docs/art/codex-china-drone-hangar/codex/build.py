"""China Drone Hangar. Run with blender -b --factory-startup --python build.py."""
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
FILE = HERE / 'drone-hangar.glb'
SIZE = 2048
pi = math.pi
V = Vector

# The variant skins are baked into a single atlas. Only the six parent
# materials in this palette survive into the exported scene.
SKINS = {
    'track': ('Steel', '33362e'), 'runner': ('Steel','676955'),
    'pad': ('Concrete','a69d87'), 'shield': ('Steel','565745'),
    'hood': ('Paint','777967'), 'seal': ('Steel','282b25'),
    'wall': ('Paint', '777e6e'), 'wall2': ('Paint', '6c7364'),
    'roof': ('Roof', '898d80'), 'roof2': ('Roof', '808579'),
    'teamroof': ('TeamColor', '81817e'), 'team': ('TeamColor', '797a78'),
    'steel': ('Steel', '51553e'), 'edge': ('Steel', '464941'),
    'flange': ('Steel', '696c55'), 'oxide': ('Steel', '695742'),
    'concrete': ('Concrete', 'a49c86'), 'slab': ('Concrete', '9a927d'),
    'raw': ('Concrete', '817e70'), 'dark': ('Steel', '383b34'),
    'rubber': ('Steel', '393a33'), 'glass': ('Glass', '3e5553'),
    'wood': ('Paint', '89785e'),
    'drum': ('Paint', '666c55'), 'door': ('Paint', '737767'),
    'lamp': ('Glass', '9b9c83'),
}

def linear(h):
    s = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in s)+(1,)

class Part:
    def __init__(self, name, pivot=(0,0,0), parent='ChinaDroneHangar'):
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

def add_part(name,pivot=(0,0,0),parent='ChinaDroneHangar'):
    p=Part(name,pivot,parent); parts[name]=p
    return p

# Survey dimensions, in tiles. The arch chord is slightly shorter than the
# module pitch, leaving a continuous north-south strip of glazing in each gap.
PITCH=.710
BAYS=tuple((i-1.5)*PITCH for i in range(4))
EAVE=.837
RADIUS=.333
HALF=.307
ARC=math.asin(HALF/RADIUS)
SPRING=EAVE-math.sqrt(RADIUS**2-HALF**2)
PEAK=SPRING+RADIUS
SOUTH,NORTH=.084,1.434
FRONT,REAR=-1.35,-.330
CX=-1.10
CY=(FRONT+REAR)*.5
SOCKETS={f'Pad{i+1}':((i-2)*.55,-.910,0) for i in range(5)}
Xrot=lambda a:Matrix.Rotation(a,3,'X')
Zrot=lambda a:Matrix.Rotation(a,3,'Z')

def plinth(p,x,y,z,w,d,h,cut,skin):
    # Clipped corners on poured kerbs, machine plinths and cabin eaves.
    a,b=w*.5,d*.5
    loop=[(x+u,y+v,z) for u,v in ((-a+cut,-b),(a-cut,-b),(a,-b+cut),(a,b-cut),
                                    (a-cut,b),(-a+cut,b),(-a,b-cut),(-a,-b+cut))]
    other=[(u,v,z+h) for u,v,z in loop]
    p.face(loop[::-1],skin); p.face(other,skin)
    for j in range(8):p.face([loop[j-1],loop[j],other[j],other[j-1]],skin)

def louvre(p,x,y,z,w,h,n=4,side=False):
    # Local front points out from the housing.
    rot=Zrot(pi/2 if side else 0)
    def detail(c,d,skin,tilt=0):
        box(p,V((x,y,z))+rot@V(c),d,skin,rot@Xrot(tilt))
    detail((0,0,0),(w,.035,h),'edge')
    detail((0,-.020,0),(w-.024,.013,h-.024),'seal')
    for j in range(n):
        detail((0,-.033,h*(j-(n-1)/2)*.78/n),(w-.039,.026,.009),'flange',.38)
    detail((0,-.014,h*.5),(w+.031,.077,.012),'steel',.04)

def cowl(p,x,y):
    # Shallow square roof upstand, a round throat and a fixed radial grille.
    z=PEAK
    box(p,(x,y,z+.007),(.225,.238,.054),'edge')
    box(p,(x,y,z+.036),(.239,.25,.017),'flange')
    post(p,x,y,z+.042,z+.085,.105,'steel',12)
    post(p,x,y,z+.084,z+.096,.111,'edge',12)
    post(p,x,y,z+.096,z+.098,.093,'seal',12)
    for j in range(7):
        a=2*pi*j/7
        def pt(t,r,h):return (x+r*math.cos(a+t),y+r*math.sin(a+t),z+h)
        p.face([pt(0,.019,.103),pt(.11,.088,.103),pt(.51,.086,.109),pt(.60,.024,.109)],'flange')
    post(p,x,y,z+.098,z+.119,.025,'steel',8)
    # Two guard rings sit on crossbars over the louvres.
    for a in (.29,.29+pi/2):
        box(p,(x,y,z+.116),(.204,.008,.008),'edge',Zrot(a))
    for r in (.052,.079):
        for j in range(16):
            def ring(k,r):return (x+r*math.cos(k*pi/8),y+r*math.sin(k*pi/8),z+.121)
            p.face([ring(j,r+.003),ring(j+1,r+.003),ring(j+1,r-.003),ring(j,r-.003)],'steel')


def barrel_roofs(p):
    def arch(x,y,delta=0):
        return [(x+(RADIUS+delta)*math.sin(ARC*(j/7-1)),y,
                 SPRING+(RADIUS+delta)*math.cos(ARC*(j/7-1))) for j in range(15)]
    def join(A,B,skin,smooth=True):
        for j in range(len(A)-1):
            p.face([A[j],A[j+1],B[j+1],B[j]],skin,smooth)
    for k,x in enumerate(BAYS):
        a,b=arch(x,SOUTH),arch(x,NORTH)
        join(a,b,'teamroof' if k==2 else 'roof')
        # Infill at each end is ribbed sheet. Radial fascia channels stiffen
        # the projecting edge, with a folded return on the underside.
        for y,d in [(SOUTH,-1),(NORTH,1)]:
            edge=arch(x,y-.025*d,-.01)
            loop=[(x-.317,edge[0][1],EAVE-.045),(x+.317,edge[0][1],EAVE-.045)]
            cap=loop+edge[::-1]
            p.face(cap if d<0 else cap[::-1],'wall' if d<0 else 'wall2')
            f,g=y-.027,y+.027
            outer=arch(x,y+d*.026,.014)
            inner=arch(x,y+d*.026,-.025)
            join(arch(x,f,.014),arch(x,g,.014),'flange')
            join(*( (inner,outer) if d<0 else (outer,inner) ),'steel')
            join(arch(x,g,-.025),arch(x,f,-.025),'edge')
            # The fascia ends are concealed by the longitudinal gutters.
        # Two thin crimped cover strips following the barrel.
        for s in (1,2):
            y=SOUTH+(NORTH-SOUTH)*s/3
            join(arch(x,y-.008),arch(x,y,.007),'edge')
            join(arch(x,y,.007),arch(x,y+.008),'flange')
        cowl(p,x,1.145)
        louvre(p,x,.100,.908,.225,.105,3)
    for k in range(3):
        x=(k-1)*PITCH
        box(p,(x,.76,.816),(.13,1.366,.062),'edge')
        box(p,(x,.759,.853),(.10,1.291,.020),'glass')
        for s in (-1,1):
            box(p,(x+s*.052,.76,.854),(.019,1.392,.049),'steel')
        for i in range(8):
            box(p,(x,.105+i*.187,.868),(.105,.013,.014),'flange')
        box(p,(x,.063,.826),(.139,.071,.083),'edge')
    for s in (-1,1):
        box(p,(s*1.377,.758,.817),(.069,1.414,.070),'steel')
        box(p,(s*1.391,.758,.854),(.032,1.418,.016),'flange')

def hall(p):
    # Four equal bays, a single deep shutter recess and concrete footings.
    box(p,(0,0,.020),(3,3,.040),'slab')
    box(p,(0,.775,.426),(2.72,1.278,.771),'wall')
    box(p,(0,.785,.133),(2.759,1.292,.186),'concrete')
    for y in (.121,1.414):
        box(p,(0,y,.803),(2.785,.066,.058),'steel')
        box(p,(0,y,.231),(2.754,.029,.020),'edge')
        for x in (-1.347,-.71,.71,1.347):
            box(p,(x,y,.506),(.055,.062,.567),'flange')
            box(p,(x,y,.135),(.079,.090,.190),'raw')
    for side in (-1,1):
        x=side*1.366
        for i in range(6):
            y=.164+.244*i
            box(p,(x,y,.515),(.041,.032,.585),'wall2')
            box(p,(x*1.01,y,.136),(.037,.048,.191),'raw')
        box(p,(x,.782,.232),(.056,1.331,.024),'steel')
        for y in (.165,1.356):
            pathpipe(p,[(side*1.389,y,.82),(side*1.419,y,.737),(side*1.419,y,.144),
                        (side*1.449,y,.109)],.015,'flange',6)
            for z in (.31,.685):box(p,(side*1.408,y,z),(.058,.046,.014),'edge')
    box(p,(0,.094,.379),(1.36,.060,.678),'seal')
    box(p,(0,.056,.373),(1.308,.027,.609),'door')
    for j in range(14):
        z=.097+.042*j
        box(p,(0,.036,z),(1.316,.019,.011),'edge')
    box(p,(0,.035,.071),(1.322,.045,.036),'rubber')
    for s in (-1,1):
        x=s*.684
        box(p,(x,.056,.382),(.071,.131,.681),'edge')
        box(p,(x,-.009,.383),(.042,.018,.653),'flange')
        box(p,(x,.034,.093),(.102,.155,.105),'raw')
        # Recessed floodlights on both jambs, unlit.
        box(p,(x,-.027,.602),(.084,.066,.058),'steel',Xrot(.31))
        box(p,(x,-.060,.591),(.067,.009,.036),'lamp',Xrot(.31))
    box(p,(0,.037,.703),(1.471,.134,.098),'steel')
    box(p,(0,.006,.757),(1.52,.211,.024),'hood',Xrot(.096))
    box(p,(0,-.098,.742),(1.521,.019,.028),'edge')
    for x in (-.575,.575):
        bar(p,(x,.025,.617),(x,-.070,.738),.022,.020,'flange')
    louvre(p,-1.042,.106,.626,.404,.185,5)
    # Service elevation. A drip hood, forced air intakes and overhead cable tray.
    for y in (.845,1.124):louvre(p,1.388,y,.501,.24,.292,6,True)
    box(p,(1.394,.792,.712),(.076,1.140,.047),'edge')
    for z in (.685,.742):box(p,(1.405,.792,z),(.087,1.155,.012),'flange')
    for i in range(12):box(p,(1.433,.254+i*.098,.714),(.025,.014,.058),'steel')
    for y in (.769,.860,.951):
        pathpipe(p,[(1.412,y,.366),(1.412,y,.285),(1.433,y+.05,.246),(1.433,y+.05,.11)],.012,'oxide',6)
    box(p,(1.385,.44,.336),(.031,.301,.549),'edge')
    box(p,(1.404,.44,.331),(.022,.264,.517),'wall2')
    box(p,(1.419,.44,.473),(.013,.182,.107),'glass')
    box(p,(1.423,.522,.31),(.023,.051,.015),'edge')
    for i in range(2):box(p,(1.432-i*.021,.44,.056+i*.03),(.127-i*.042,.367,.031),'raw')
    box(p,(1.414,.44,.628),(.144,.358,.021),'flange')
    for x in (-1.063,-.354,.354,1.063):
        box(p,(x,1.422,.571),(.461,.029,.182),'edge')
        box(p,(x,1.442,.571),(.437,.017,.153),'glass')
        for u in (-.074,.074):box(p,(x+u,1.454,.571),(.013,.016,.161),'steel')
    for x in (-.71,0,.71):post(p,x,1.461,.059,.841,.019,'flange',7)

def control(p):
    # Projecting control pulpit with battered, wrap-around glazing.
    x,y=1.087,-.010
    plinth(p,x,y,.040,.60,.347,.168,.044,'concrete')
    plinth(p,x,y,.205,.564,.324,.190,.043,'wall2')
    plinth(p,x,y,.388,.594,.345,.036,.055,'flange')
    def outline(z,w,d,c):
        return [V((x+a,y+b,z)) for a,b in [(-w,.126),(-w,-d+c),(-w+c,-d),
                (-.083,-d),(.083,-d),(w-c,-d),(w,-d+c),(w,.126)]]
    A=outline(.420,.276,.153,.057)
    B=outline(.603,.302,.184,.066)
    for i in range(len(A)):
        bar(p,A[i],B[i],.021,.020,'steel')
        if i:p.face([A[i-1],A[i],B[i],B[i-1]],'glass')
    plinth(p,x,y,.592,.632,.400,.033,.073,'edge')
    plinth(p,x,y,.623,.650,.417,.023,.076,'flange')
    plinth(p,x,y,.645,.596,.360,.014,.060,'hood')
    box(p,(x+.155,y,.681),(.175,.145,.053),'edge')
    for j in range(5):box(p,(x+.093+j*.031,y,.710),(.014,.118,.008),'flange')
    for j in range(2):
        box(p,(x-.139+j*.27,-.178,.299),(.236,.016,.128),'steel')
        box(p,(x-.139+j*.27,-.189,.299),(.208,.012,.105),'wall')
    pathpipe(p,[(1.370,.047,.294),(1.442,.047,.294),(1.442,.2,.294),(1.383,.2,.294)],.018,'edge',7)

def supplies(p):
    # Wheeled diesel set tucked into the left-hand service bay.
    x,y=-1.061,-.035
    box(p,(x,y,.137),(.423,.213,.040),'edge')
    for xx in (x-.131,x+.131):
        for s in (-1,1):
            Y=y+s*.119
            tube(p,(xx,Y-.023,.099),(xx,Y+.023,.099),.059,'rubber',10)
            tube(p,(xx,Y+.022*s,.099),(xx,Y+.028*s,.099),.029,'flange',8)
    box(p,(x,y,.257),(.389,.217,.214),'drum')
    box(p,(x,y,.364),(.411,.244,.022),'steel')
    louvre(p,x-.071,y-.121,.255,.187,.143,4)
    box(p,(x+.109,y-.115,.258),(.114,.031,.130),'edge')
    box(p,(x+.109,y-.133,.278),(.085,.012,.051),'dark')
    post(p,x+.097,y,.374,.394,.031,'edge')
    pathpipe(p,[(x-.201,y,.281),(x-.238,y,.281),(x-.238,y,.457),(x-.268,y,.473)],.017,'oxide',7)
    bar(p,(x+.198,y,.143),(x+.309,y,.125),.027,.037,'steel')
    for i in range(2):
        x,y=1.402,-.615-.177*i
        post(p,x,y,.04,.233,.072,'drum',10)
        for z in (.094,.174,.230):
            # Rolled reinforcing beads.
            tube(p,(x,y,z-.007),(x,y,z+.005),.076,'edge',10,cap=False)
        post(p,x+.031,y,.232,.241,.012,'steel',6)
    for x,y,w,d,h,z in [(-1.391,-.678,.178,.357,.146,.04),(-1.391,-.678,.168,.337,.128,.187),
                        (-1.391,-1.029,.180,.298,.135,.04),(1.398,-1.067,.173,.295,.147,.04)]:
        box(p,(x,y,z+h/2),(w,d,h),'wood')
        for side in (-1,1):
            box(p,(x+side*w*.46,y,z+h*.5),(.017,d+.007,h+.009),'wood')
            box(p,(x,y+side*d*.317,z+h+.004),(w+.009,.023,.013),'steel')
            box(p,(x+side*(w*.5+.004),y,z+h*.5),(.008,.077,.024),'oxide')

def apron(p):
    for y in (FRONT,REAR):
        box(p,(0,y,.047),(2.935,.129,.016),'raw')
        box(p,(0,y,.061),(2.920,.078,.014),'track')
        box(p,(0,y,.075),(2.920,.029,.021),'runner')
        for i in range(16):
            x=-1.395+i*.186
            box(p,(x,y,.064),(.038,.107,.020),'steel')
        for s in (-1,1):
            box(p,(s*1.430,y,.110),(.062,.107,.109),'steel')
            box(p,(s*1.390,y,.132),(.030,.084,.044),'rubber')
    for x,y,_ in SOCKETS.values():
        plinth(p,x,y+.030,.040,.446,.753,.033,.046,'raw')
        plinth(p,x,y+.030,.073,.429,.734,.016,.042,'pad')
        # Paired channel flanges on a triangular trestle. The low toes
        # of all five assemblies face the front of the site.
        for v,z in [(-.176,.145),(.170,.258)]:
            box(p,(x,y+v,.101),(.300,.071,.026),'edge')
            box(p,(x,y+v,z),(.236,.039,.036),'steel')
            for s in (-1,1):
                xx=x+.088*s
                box(p,(xx,y+v,(.107+z)/2),(.045,.044,z-.101),'steel')
                if v>0:bar(p,(xx,y-.044,.111),(xx,y+v,z),.024,.026,'flange')
        for s in (-1,1):
            xx=x+s*.088
            bar(p,(xx,y-.229,.135),(xx,y+.229,.286),.057,.056,'track')
            bar(p,(xx,y-.235,.164),(xx,y+.222,.315),.073,.014,'runner')
            bar(p,(xx,y-.238,.171),(xx,y+.221,.322),.024,.009,'track')
            box(p,(xx,y+.188,.327),(.077,.042,.054),'edge',Xrot(.32))
        # Reinforced canted plate and a dark inboard apron.
        box(p,(x,y+.334,.099),(.362,.102,.032),'steel')
        box(p,(x,y+.352,.213),(.372,.031,.249),'shield',Xrot(-.46))
        box(p,(x,y+.333,.218),(.316,.014,.182),'track',Xrot(-.46))
        for q in (-1,0,1):
            box(p,(x+q*.095,y+.323,.223),(.012,.012,.191),'edge',Xrot(-.46))

        box(p,(x,y+.407,.325),(.393,.041,.024),'flange',Xrot(-.46))
        for s in (-1,1):
            xx=x+s*.167
            bar(p,(xx,y+.272,.098),(xx,y+.390,.317),.019,.021,'edge')
            bar(p,(xx,y+.397,.105),(xx,y+.397,.300),.023,.026,'steel')

def gantry(p):
    x=CX
    # The narrow-footed end frames lean in along the runway. The front
    # crosshead carries the maintenance ladder and junction box.
    for y,inside in ((FRONT,1),(REAR,-1)):
        box(p,(x,y,.179),(.499,.135,.088),'steel')
        box(p,(x,y,.231),(.519,.155,.026),'flange')
        for s in (-1,1):
            xx=x+s*.183
            tube(p,(xx,y-.072,.142),(xx,y+.072,.142),.057,'track',10)
            tube(p,(xx,y-.081,.143),(xx,y+.081,.143),.031,'flange',8)
            box(p,(xx,y,.260),(.113,.137,.049),'edge')
            bar(p,(xx,y,.265),(x+s*.044,y+inside*.012,1.465),.081,.111,'steel')
            bar(p,(xx+s*.039,y,.27),(x+s*.084,y+inside*.012,1.461),.014,.129,'flange')
            bar(p,(x+s*.070,y,1.165),(x+s*.063,y+inside*.265,1.454),.046,.043,'steel')
        def leg(t,s):
            return (x+s*(.183-.139*t),y+.012*t*inside,.27+1.18*t)
        for j in range(3):
            t=j*.285
            a=1 if j%2==0 else -1
            bar(p,leg(t,a),leg(t+.285,-a),.033,.037,'flange')
            bar(p,leg(t+.285,a),leg(t+.285,-a),.042,.030,'edge')
        box(p,(x,y+inside*.040,1.431),(.255,.217,.091),'steel')
        box(p,(x,y+inside*.040,1.467),(.293,.24,.026),'flange')
        for s in (-1,1):
            box(p,(x+s*.252,y,.178),(.035,.101,.059),'edge')
    box(p,(x+.098,FRONT-.064,.457),(.175,.109,.245),'edge')
    box(p,(x+.098,FRONT-.120,.457),(.146,.010,.209),'wall2')
    for j in range(4):
        box(p,(x+.098,FRONT-.128,.389+j*.019),(.103,.009,.007),'edge')
    box(p,(x+.041,FRONT-.130,.488),(.014,.019,.051),'steel')
    # Deep portal beam with replaceable side webs, top service walk and curb.
    box(p,(x,CY,1.547),(.192,1.273,.166),'steel')
    for z in (1.471,1.628):box(p,(x,CY,z),(.238,1.278,.028),'flange')
    for s in (-1,1):
        xx=x+s*.099
        for i in range(5):box(p,(xx,CY+(i-2)*.249,1.548),(.009,.224,.106),'team')
        for i in range(6):box(p,(xx,CY+(i-2.5)*.249,1.548),(.031,.025,.143),'edge')
        box(p,(x+s*.080,CY,1.653),(.023,1.256,.025),'track')
    box(p,(x,CY,1.643),(.129,1.251,.010),'team')
    for side in (-1,1):
        box(p,(x,CY+side*.640,1.549),(.218,.015,.144),'edge')
        box(p,(x,CY+side*.649,1.549),(.177,.007,.098),'team')
        for t in (-1,1):
            box(p,(x+t*.119,CY+side*.593,1.527),(.026,.057,.091),'steel')
    # A continuous supply cable runs down the outside of the near frame.
    pathpipe(p,[(x+.144,FRONT-.107,.516),(x+.169,FRONT-.076,.548),
                (x+.083,FRONT-.060,1.322),(x+.075,FRONT-.060,1.418)],.010,'track',6)
    for z in (.74,1.10):
        box(p,(x+.169-.111*(z-.548),FRONT-.055,z),(.066,.039,.019),'flange')

    box(p,(x-.163,CY,1.480),(.112,1.278,.038),'edge')
    rail(p,(x-.208,CY-.637,1.491),(x-.208,CY+.637,1.491),.210,6)
    for u in (-.046,.046):
        bar(p,(x-.248+u,REAR-.025,.304),(x-.248+u,REAR-.025,1.625),.014,.017,'flange')
    for i in range(15):
        box(p,(x-.248,REAR-.024,.339+.087*i),(.109,.019,.014),'edge')
    for z in (.311,.911,1.48):box(p,(x-.194,REAR-.024,z),(.181,.038,.023),'steel')
    # Trolley, grooved winch drum, motor, paired falls and lifting block.
    y=-.947
    box(p,(x+.027,y,1.680),(.335,.302,.038),'edge')
    box(p,(x+.027,y,1.702),(.311,.286,.020),'flange')
    for s in (-1,1):
        box(p,(x+.128*s,y,1.577),(.041,.169,.202),'steel')
        box(p,(x+.102*s,y,1.745),(.026,.152,.086),'steel')
    tube(p,(x-.099,y,1.745),(x+.099,y,1.745),.045,'track',12)
    for j in range(9):
        xx=x-.078+j*.019
        tube(p,(xx,y,1.745),(xx+.008,y,1.745),.047,'runner',10,cap=False)
    box(p,(x+.155,y,1.745),(.082,.121,.076),'steel')
    for i in range(4):box(p,(x+.127+.018*i,y,1.745),(.009,.136,.088),'flange')
    box(p,(x,y,1.417),(.308,.183,.065),'edge')
    for s in (-1,1):
        for u in (-1,1):
            bar(p,(x+s*.104,y+u*.055,1.413),(x+s*.046,y+u*.015,.908),.009,.009,'track')
    box(p,(x,y,.89),(.168,.079,.106),'steel')
    tube(p,(x,y-.048,.897),(x,y+.048,.897),.039,'edge',9)
    post(p,x,y,.796,.85,.024,'flange',7)
    pts=[(x,y,.812),(x-.038,y,.784),(x-.036,y,.743),(x+.001,y,.723),
         (x+.037,y,.742),(x+.042,y,.772)]
    pathpipe(p,pts,.014,'edge',6)

def scaffold(p):
    # A ring of ledgers and planks follows the hall, leaving the forecourt
    # free for stock and the first apron pours.
    box(p,(0,0,.020),(3,3,.040),'slab')
    A=[V((x,y,0)) for x,y in ((-1.442,-.032),(1.442,-.032),(1.442,1.436),(-1.442,1.436))]
    Z=V((0,0,1))
    for face,a in enumerate(A):
        b=A[(face+1)%4];along=(b-a).normalized()
        inset=V((-along.y,along.x,0))
        n=(4,2,4,2)[face]
        for i in range(n):
            start=a.lerp(b,i/n);end=a.lerp(b,(i+1)/n)
            box(p,start+Z*.064,(.093,.093,.055),'raw')
            for t in (0,.154):
                q=start+inset*t
                tube(p,q+Z*.041,q+Z*(.950 if not t else .830),.014,'flange',5,cap=False)
            for z in (.358,.712):
                bar(p,start+Z*z-inset*.016,start+Z*z+inset*.176,.022,.024,'edge')
            level=.381 if (face,i) in ((0,2),(1,0),(1,1),(2,0)) else .735
            for v in (.040,.111):
                off=inset*v+Z*level
                # Butt the short-side boards against the continuous long runs.
                left=.149 if face%2 and i==0 else .005
                right=.149 if face%2 and i==n-1 else .005
                bar(p,start+along*left+off,end-along*right+off,.066,.026,'wood')
            lo,hi=(.102,.710) if i%2==0 else (.710,.102)
            tube(p,start+Z*lo,end+Z*hi,.013,'steel',5,cap=False)
            if i==0:
                tube(p,start+Z*hi,end+Z*lo,.011,'steel',5,cap=False)
        for z in (.356,.711,.931):
            tube(p,a+Z*z,b+Z*z,.013,'flange',5,cap=False)
        tube(p,a+inset*.154+Z*.711,b+inset*.154+Z*.711,.015,'steel',5,cap=False)
    for dx in (-.060,.060):
        bar(p,(.791+dx,-.259,.041),(.791+dx,-.022,.893),.016,.019,'flange')
    for j in range(9):
        box(p,(.791,-.236+j*.025,.114+j*.090),(.130,.017,.017),'edge')
    for y,n in [(.327,2),(1.121,4)]:
        bar(p,(-1.288,y,.818),(1.288,y,.818),.042,.052,'edge')
        for x in (-1.243,0,1.243):
            box(p,(x,y,.439),(.048,.067,.80),'steel')
        for k in range(n):
            x=(k-1.5)*.627
            pts=[(x+.317*math.sin(a),y,.745+.317*math.cos(a)) for a in (-1.33,-.66,0,.66,1.33)]
            for u,v in zip(pts,pts[1:]):bar(p,u,v,.041,.036,'steel')
    for x in (-.94,-.31):box(p,(x,.724,1.061),(.033,.84,.026),'flange')
    for i in range(2):
        box(p,(-1.10+i*.55,-.88,.064),(.438,.748,.048),'pad')
    for z in (.063,.115):
        for j in range(3):
            box(p,(.769,-.848+j*.121,z),(1.031,.104,.047),'wood')
    for x in (.359,1.179):
        box(p,(x,-.727,.150),(.044,.396,.025),'edge')

def rubble(p):
    rr=random.Random(87)
    # A torn apron with a jagged perimeter, banked up toward the collapsed roof.
    rings=[]
    for i,(rx,ry,z) in enumerate(((1.475,1.46,.008),(1.304,1.264,.050),(.99,.841,.128),(.514,.479,.219))):
        ring=[]
        for j in range(20):
            a=2*pi*j/20
            u=math.cos(a);v=math.sin(a)
            f=rr.uniform(.872,1.0) if i<2 else rr.uniform(.85,1.10)
            ring.append(V((rx*f*math.copysign(abs(u)**.53,u),ry*f*math.copysign(abs(v)**.53,v)+i*.087,z*rr.uniform(.47,1.24))))
        rings.append(ring)
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        for j in range(20):
            k=(j+1)%20
            p.face([a[j],a[k],b[j]],'raw')
            p.face([a[k],b[k],b[j]],'concrete' if i==0 and j%4==1 else 'raw')
    for j in range(20):p.face([rings[-1][j-1],rings[-1][j],(.08,.309,.282)],'raw')
    for x,y,L in [(-.946,.078,.812),(.937,.185,.740),(-.654,1.292,.917),(.606,1.269,1.044)]:
        span_profile(p,[(x-L*.5,.01),(x+L*.5,.01),(x+L*.5,.196),(x+L*.29,.152),(x+.062,.231),
                     (x-.107,.143),(x-L*.5,.32)],y,y+.108,'concrete')
        for j in (-1,1):
            q=V((x+.167*j,y+.056,.142))
            pathpipe(p,[q,q+V((0,.019,.132)),q+V((.058*j,-.047,.193))],.008,'oxide',4)
    def chunk(x,y,r,h,n):
        a=rr.random()*pi
        bottom=[];top=[]
        for j in range(n):
            u=a+2*pi*j/n+rr.uniform(-.18,.18)
            dx=r*math.cos(u)*rr.uniform(.76,1.15)
            dy=r*math.sin(u)*rr.uniform(.66,.94)
            bottom.append((x+dx,y+dy,.002))
            top.append((x+dx*.75+r*.17,y+dy*.82,.026+h*rr.uniform(.52,1.0)))
        for j in range(n):
            p.face([bottom[j-1],bottom[j],top[j],top[j-1]],'concrete')
            p.face([top[j-1],top[j],(x,y,h+.041)],rr.choice(['raw','concrete','raw']))
    for i in range(73):
        x=rr.uniform(-1.296,1.296);y=rr.uniform(-1.292,1.283)
        near=max(0,1-math.hypot(x,y-.236)*.715)
        r=rr.uniform(.044,.159)
        chunk(x,y,r,.02+.16*near+r*rr.uniform(.48,1.16),rr.choice((4,4,5,6)))
    # Folded, torn sheet stock from the roof and walls. Independent heights
    # at the folds catch the sun even at the strategy camera angle.
    for i,(x,y,z,a,l,w) in enumerate([(-.835,.632,.183,-.49,.786,.460),(-.282,.739,.218,.41,.90,.461),
            (.563,.62,.191,-.75,1.008,.49),(.992,.018,.145,1.575,.628,.39),
            (-.550,-.291,.155,.39,.715,.397),(.081,-.63,.085,-.662,.652,.326),
            (.265,.069,.266,-.121,.875,.563),(-1.095,-.774,.043,-1.48,.605,.308),
            (.939,-.673,.063,-.677,.761,.361)]):
        along=V((math.cos(a),math.sin(a),.051));side=V((-math.sin(a),math.cos(a),.038))
        ribs=[]
        for j in range(8):
            q=V((x,y,z+(j%2)*.019))+side*(w*(j/7-.5))
            ribs.append([q+along*(-.5*l+rr.uniform(-.06,.06)),q+along*.062+V((0,0,.141-.011*j)),
                         q+along*(.5*l+rr.uniform(-.065,.068))+V((0,0,.03+.055*math.sin(j*.42)))])
        for j in range(7):
            for k in (0,1):
                p.face([ribs[j][k],ribs[j][k+1],ribs[j+1][k+1],ribs[j+1][k]],('wall2','roof2','team','wall')[i%4])
    for j,(a,b) in enumerate([((-1.316,.961,.061),(-.443,.091,.306)),((-.421,.161,.114),(.72,.481,.371)),
                  ((.492,1.141,.320),(1.227,.758,.073)),((.693,-.918,.059),(.909,.249,.265)),
                  ((-.982,-1.123,.054),(-.075,-.237,.222)),((-.73,.803,.208),(.216,1.08,.099)),
                  ((-.294,-1.312,.040),(.487,-1.175,.087))]):
        for z in (-.026,.026):
            off=V((0,0,z))
            bar(p,V(a)+off,V(b)+off,.079,.013,'steel' if j%3 else 'oxide')
        bar(p,a,b,.015,.047,'edge')

def build():
    hall(add_part('Hall'))
    barrel_roofs(add_part('Hall_Roof'))
    systems=add_part('Hall_Service')
    control(systems);supplies(systems)
    apron(add_part('Hall_Apron'))
    gantry(add_part('Crane',(CX,CY,0)))
    scaffold(add_part('Scaffold'))
    rubble(add_part('Rubble'))

def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=20
    s.cycles.use_denoising=True
    return s

def log(message): print(message,flush=True)

def assemble():
    root=bpy.data.objects.new('ChinaDroneHangar',None)
    bpy.context.collection.objects.link(root)
    root.empty_display_size=.2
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
        obj.parent=root if p.parent=='ChinaDroneHangar' else objects[p.parent]
        parentpivot=V((0,0,0)) if p.parent=='ChinaDroneHangar' else parts[p.parent].pivot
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
            elif name=='Hall_Roof' and p.skins[i] in ('roof','teamroof'):factor=2.84
            elif name not in ('Scaffold','Rubble') and p.skins[i] in ('wall','wall2','glass','team','door') and min(w,h)>.06:factor=2.25
            elif name=='Hall' and p.skins[i]=='slab' and n.z>.9:factor=1.68
            elif p.skins[i]=='pad' and n.z>.9:factor=1.74
            elif name in ('Scaffold','Rubble'):factor=.65
            elif min(w,h)<.029:factor=.65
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
                    layer[li].uv=((x+2.5+a*max(density,1.6/w))/SIZE,(y+2.5+b*max(density,1.6/h))/SIZE)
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
    for name,co in SOCKETS.items():
        socket=bpy.data.objects.new(name,None)
        bpy.context.collection.objects.link(socket)
        socket.parent=root
        socket.location=co
        socket.empty_display_size=.045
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
    image=bpy.data.images.new('Hangar • field finish',width=SIZE,height=SIZE,alpha=False)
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
                wave=m('COSINE',m('MULTIPLY',lateral,2*pi/(.0325 if roofing else .036)))
                col=g.tint(col,g.ramp(wave,-1,1,.65,1.09))
            if roofing:
                # Distance from crown to valley. Dirt gathers at both edges
                # of every barrel, with a lighter band of trapped sand in it.
                xx=m('FRACT',m('DIVIDE',m('ADD',xyz['X'],2*PITCH),PITCH))
                flank=m('ABSOLUTE',m('SUBTRACT',xx,.5))
                valley=g.ramp(flank,.157,.425,0,1)
                grime=m('MULTIPLY',valley,g.ramp(streak,.29,.67,.18,.97))
                col=g.mix(col,linear('504534'),grime)
                rust=g.ramp(streak,.48,.708,0,.91)
                col=g.mix(col,linear('6a5440'),m('MULTIPLY',rust,g.ramp(cloud,.28,.65,.25,1)))
                dust=m('MULTIPLY',g.ramp(streak,.22,.52,.47,.012),g.ramp(flank,0,.40,.60,1.18))
                col=g.mix(col,linear('aa9573'),dust)
                # Local variation follows the bent sheets down into the gutter.
                sheet=g.noise(g.scale(pos,(2.5,10,2.4)),2.14,3)
                col=g.tint(col,g.ramp(sheet,.26,.74,.60,.94))
                col=g.tint(col,g.ramp(valley,.43,1,1,.62))
                # Drainage from the fan curbs and standing seams.
                yf=m('ABSOLUTE',m('SUBTRACT',xyz['Y'],1.145))
                runoff=m('MULTIPLY',g.ramp(yf,.08,.167,.42,0),g.ramp(flank,.095,.255,1,0))
                col=g.mix(col,linear('4d483a'),runoff)
                yy=m('SUBTRACT',xyz['Y'],SOUTH)
                lap=m('ABSOLUTE',m('SINE',m('MULTIPLY',yy,pi/.225)))
                col=g.mix(col,linear('423f34'),g.ramp(lap,0,.122,.82,0))
                fastx=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('SUBTRACT',xx,.107),4*pi)))
                fasty=m('ABSOLUTE',m('SINE',m('MULTIPLY',yy,pi/.1125)))
                heads=m('MULTIPLY',g.ramp(fastx,.02,.105,.87,0),g.ramp(fasty,.045,.23,1,0))
                col=g.mix(col,linear('383b32'),heads)
                bleed=g.ramp(m('ABSOLUTE',m('SINE',m('MULTIPLY',yy,pi/.1125))),0,.47,.55,0)
                bleed=m('MULTIPLY',bleed,g.ramp(sheet,.391,.714,0,1))
                col=g.mix(col,linear('634127'),bleed)
            else:
                dirt=m('MULTIPLY',g.ramp(streak,.45,.72,0,.59),g.ramp(xyz['Z'],.35,.81,.15,1))
                col=g.mix(col,linear('484537'),dirt)
                col=g.tint(col,g.ramp(xyz['Z'],.678,.81,1,.67))
                if key!='door':
                    joints=m('ABSOLUTE',m('SINE',m('MULTIPLY',lateral,pi/.216)))
                    col=g.mix(col,linear('464538'),g.ramp(joints,.0,.072,.58,0))
                    drip=g.ramp(g.noise(g.scale(pos,(38,38,1.25)),1.23,4),.52,.78,.0,.58)
                    col=g.mix(col,linear('564636'),m('MULTIPLY',drip,g.ramp(xyz['Z'],.14,.46,0,1)))
        elif key=='wood':
            grainwood=g.noise(g.scale(pos,(1.7,27,41)),5.9,2)
            col=g.tint(col,g.ramp(grainwood,.22,.79,.62,1.2))
        elif key=='glass':
            dustline=g.noise(g.scale(pos,(3.1,25,1.7)),6.1,3)
            dirt=m('ADD',g.ramp(cloud,.29,.75,.025,.18),g.ramp(dustline,.44,.77,0,.26))
            col=g.mix(col,linear('7c8070'),dirt)
        elif key in ('concrete','raw','slab','pad'):
            col=g.tint(col,g.ramp(g.noise(pos,76,3),.24,.78,.82,1.1))
        if key in ('team','hood','shield','steel','runner','flange','edge'):
            mottling=g.noise(g.scale(pos,(4,12,3.5)),4.9,3)
            col=g.tint(col,g.ramp(mottling,.21,.77,.68,1.16))
            col=g.mix(col,linear('624730'),g.ramp(mottling,.57,.76,0,.39))
        if key=='pad':
            station=m('SUBTRACT',m('MODULO',m('ADD',xyz['X'],1.375),.55),.275)
            smear=g.ramp(m('ABSOLUTE',station),.045,.177,.52,0)
            col=g.mix(col,linear('504b3d'),m('MULTIPLY',smear,g.ramp(grain,.07,.81,1,.4)))
        if key=='slab':
            joint=None
            for ax,off in [('X',.375),('Y',.14)]:
                v=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz[ax],off),pi/.75)))
                l=g.ramp(v,0,.027,.61,0)
                joint=l if joint is None else m('MAXIMUM',joint,l)
            col=g.mix(col,linear('57584c'),joint)
            # Soiled apron: dispersed wheel tracks and asymmetric parked oil drips.
            for x,y,w,h,amount in [(-.43,-.22,.076,.43,.32),(.43,-.28,.081,.45,.33),
                    (-.17,-.131,.164,.085,.88),(.018,-.18,.09,.051,.78),(.251,-.084,.057,.038,.6),
                    (-1.04,-.155,.19,.10,.63),(.757,-.774,.094,.28,.31),(1.386,-.826,.155,.244,.40)]:
                dx=m('DIVIDE',m('SUBTRACT',xyz['X'],x),w);dy=m('DIVIDE',m('SUBTRACT',xyz['Y'],y),h)
                dist=m('ADD',m('MULTIPLY',dx,dx),m('MULTIPLY',dy,dy))
                fac=g.ramp(m('ADD',dist,m('MULTIPLY',g.noise(pos,28,3),1.8)),.8,2.08,amount,0)
                col=g.mix(col,linear('464239'),m('MULTIPLY',fac,exposure.outputs['Fac']))
        if key not in ('glass','slab','lamp'):
            edgecomps=[]
            for uvname in ('EdgeA','EdgeB'):
                uv=g.node('ShaderNodeUVMap');uv.uv_map=uvname
                xy=g.xyz(uv.outputs[0]);edgecomps.append(m('MINIMUM',xy[0],xy[1]))
            edge=m('MINIMUM',*edgecomps)
            if key in ('roof','teamroof'):
                # Omit artificial edge wear on the tangents of the vault.
                edge=m('MINIMUM',m('SUBTRACT',xyz['Y'],SOUTH),m('SUBTRACT',NORTH,xyz['Y']))
            wear=m('MULTIPLY',g.ramp(edge,0,.017,.42,0),g.ramp(grain,.19,.81,.48,1))
            col=g.mix(col,linear('454439'),wear)
            dust=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',cloud,.18)),.14,.72,.80,0)
            # The raised running surfaces are kept clearer by traffic.
            if key in ('track','rubber','seal','dark'):dust=m('MULTIPLY',dust,.22)
            elif key in ('shield','runner','steel','flange','edge','oxide','pad','drum','wood'):dust=m('MULTIPLY',dust,.53)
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
    jpeg=HERE/'.hangar-atlas.jpg'
    image.filepath_raw=str(jpeg)
    image.file_format='JPEG'
    scene.render.image_settings.quality=88
    image.save(quality=88)
    # Reload the encoded JPEG so the exporter embeds these exact source bytes.
    bpy.data.images.remove(image)
    image=bpy.data.images.load(str(jpeg))
    image.name='Hangar_FieldFinish'
    image.pack()
    return image

def finish_materials(objects,image):
    materials={}
    for name in dict.fromkeys(v[0] for v in SKINS.values()):
        mat=bpy.data.materials.new(name);mat.use_nodes=True
        sh=mat.node_tree.nodes.get('Principled BSDF')
        sh.inputs['Roughness'].default_value={'Glass':.49,'Steel':.80,'Roof':.89}.get(name,.91)
        sh.inputs['Metallic'].default_value={'Steel':.31,'Roof':.15,'TeamColor':.13}.get(name,.035)
        if name=='Glass':sh.inputs['Metallic'].default_value=.2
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
    lane=m('ABSOLUTE',m('SUBTRACT',m('ABSOLUTE',m('ADD',xy['X'],.13)),.37))
    track=m('MULTIPLY',g.ramp(lane,.04,.105,.23,0),g.ramp(xy['Y'],-1.76,-1.47,1,0))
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
    sun.rotation_euler=V((-.507,.335,-1)).to_track_quat('-Z','Y').to_euler()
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
    aim((0,0,.484),4.99)
    scene.render.resolution_x=1440;scene.render.resolution_y=1320
    scene.render.filepath=str(HERE/'preview.png')
    log('Rendering completed facility')
    bpy.ops.render.render(write_still=True)
    for nm,obj in objects.items():obj.hide_render=nm not in ('Scaffold','Rubble')
    bpy.data.objects['Alluvium • preview only'].hide_render=True
    objects['Scaffold'].location=-right*2.054
    objects['Rubble'].location=right*2.114
    aim((0,0,.310),8.90)
    scene.render.resolution_x=1600;scene.render.resolution_y=812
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
    root_name='ChinaDroneHangar'
    expected={'Hall','Hall_Roof','Hall_Service','Hall_Apron','Crane','Scaffold','Rubble'}
    assert set(pmap)==expected|set(SOCKETS)|{root_name}
    assert {ob.name for ob in meshes}==expected
    assert pmap[root_name] is None and all(par==root_name for nm,par in pmap.items() if nm!=root_name)
    assert set(mnames)=={'Paint','Roof','Steel','Glass','Concrete','TeamColor'} and len(mnames)==6
    assert len(data)<5_000_000
    assert all(abs(bbox[0][i]+1.5)<.00001 and abs(bbox[1][i]-1.5)<.00001 for i in (0,1))
    assert abs(bbox[0][2])<1e-5 and 1.6<=bbox[1][2]<=1.8
    assert 8000<=total<=16000 and max(tris['Scaffold'],tris['Rubble'])<=2000
    rubble=bounds([bpy.data.objects['Rubble']]); assert rubble[1][2]<=.50
    assert not doc.get('animations') and not doc.get('cameras') and 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert not doc.get('buffers',[{}])[0].get('uri')
    def vectorfmt(t):return '('+', '.join(f'{v:.3f}' for v in t)+')'
    pivots=[]
    nodes={n['name']:n for n in doc['nodes']}
    for name,point in {root_name:(0,0,0),'Crane':(CX,CY,0),**SOCKETS}.items():
        ob=bpy.data.objects[name]
        assert (ob.matrix_world.translation-V(point)).length<1e-5
        assert ob.matrix_world.to_quaternion().angle<1e-5
        assert name=='Crane' or ob.type=='EMPTY'
        loc=nodes[name].get('translation',(0,0,0))
        assert (V(loc)-V((point[0],point[2],-point[1]))).length<1e-5
        pivots.append(f'| {name} | {vectorfmt(point)} | {vectorfmt(loc)} |')
    log('Origins, Blender and glTF\n'+'\n'.join(pivots))
    # Match the re-imported counts against the actual index accessors.
    indices=sum(doc['accessors'][pr['indices']]['count'] for mesh in doc['meshes'] for pr in mesh['primitives'])
    assert indices==total*3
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
        assert {texture['source'] for texture in doc['textures']}=={0}
    for ob in meshes:
        me=ob.data
        assert len(me.uv_layers)==1
        uv=me.uv_layers.active.data
        assert all(min(q.uv)>=0 and max(q.uv)<=1 for q in uv)
        for tri in me.loop_triangles:
            a,b,c=(uv[j].uv for j in tri.loops)
            assert tri.area>1e-10 and abs((b-a).cross(c-a))>1e-13
    log('All triangles have nonzero mesh and UV area. Atlas coordinates are in range.')
    # Sweep the imported portal at 0.05-tile intervals. The wheel treads
    # should meet the rail heads, with clearance to the rest of the hall.
    def collision_mesh(ob,dx=0):
        pts=[ob.matrix_world @ v.co+V((dx,0,0)) for v in ob.data.vertices]
        return BVHTree.FromPolygons(pts,[p.vertices[:] for p in ob.data.polygons],all_triangles=True)
    crane=bpy.data.objects['Crane']
    stationary=[(ob,collision_mesh(ob)) for ob in meshes if ob.name.startswith('Hall')]
    for i in range(45):
        step=.05*i
        moving=collision_mesh(crane,step)
        for ob,tree in stationary:
            for _,index in moving.overlap(tree):
                face=ob.data.polygons[index]
                assert ob.name=='Hall_Apron' and min(abs(face.center.y-y) for y in (FRONT,REAR))<.016
                assert all(ob.data.vertices[j].co.z<.086 for j in face.vertices)
    log('Crane travel checked at 45 positions between Pad1 and Pad5. Only rail contact found.')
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
        '# China Drone Hangar','',
        'Four barrel vaults span a low corrugated hall. Glazed channels drain between the bays. A projecting control cabin overlooks the apron. The travelling portal is parked above the first of five empty cradles.','',
        '## Verified export','',
        f'Blender {bpy.app.version_string} re-imported `drone-hangar.glb` into an empty scene in a separate process. The mesh triangle counts agree with the GLB index counts.','',
        f'- **{total:,} triangles** across all states, including {total-tris["Scaffold"]-tris["Rubble"]:,} in the finished building.',
        f'- **{len(data):,} bytes** ({len(data)/1048576:.2f} MiB).',
        f'- Bounds in Blender run from {vectorfmt(bbox[0])} to {vectorfmt(bbox[1])}. Dimensions are {vectorfmt(V(bbox[1])-V(bbox[0]))} tiles.',
        f'- The foundation is 3 × 3 × 0.04 tiles. The vault crowns are at {PEAK:.3f} tiles. Rubble reaches {rubble[1][2]:.3f} tiles.',
        '- The ground-centred root faces Blender −Y, exported as glTF +Z with +Y up.',
        '- Six materials share the HQ finish. Dark hardware uses Steel. The curved sheets have deeper edge grime, sand accumulation in the valleys and rust runoff.',
        f'- TeamColor covers {coverage:.1f}% of the complete footprint viewed from above, measured on a 300 × 300 grid. It covers the third roof bay from the left and panels on the crane.',
        (f'- A single 2048 × 2048 sRGB base-colour JPEG at quality 88 uses one UV layout. Image buffer view {images[0]["bufferView"]} contains the JPEG with no URI. Roughness uses material constants.' if images else '- The texture bake failed. The model uses flat PBR colours.'),
        '- The GLB has no cameras, lights, desert staging or animation.','',
        'The travel check sampled 45 crane positions at 0.05-tile intervals from Pad1 to Pad5. Only the rail heads met the crane. All triangles have nonzero area in the mesh and on the UV atlas.','',
        '## Scene hierarchy','',
        'Both alternate states are visible on export. Hide Scaffold and Rubble for the finished building. To display either alternate state, show only that mesh under the root.','',
        '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',*rows,'',
        '## Pivots and sockets','',
        'All positions are in tiles. Crane travels along X. Its origin is centred between the legs at ground height. The fixed rails are in Hall_Apron. Pad1 through Pad5 are unrotated ground-level empties ordered from left to right as seen from the front.','',
        '| Object | Blender XYZ | glTF XYZ |','|---|---|---|',*pivots,'',
        '## Rebuild','',
        '`/opt/homebrew/bin/blender -b --factory-startup --python build.py`','',
        'The script bakes the atlas, exports the GLB, verifies it in a second factory-startup Blender process and renders both PNGs. Both use a 50° elevation and the same bearing. The states preview shows construction on the left and demolition on the right.','',
        ('All required elements were built and verified.' if images else 'The unavailable baked texture is the only known omission.'),''
    ]
    (HERE/'NOTES.md').write_text('\n'.join(notes),encoding='utf-8')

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
    if (HERE/'.hangar-atlas.jpg').exists():(HERE/'.hangar-atlas.jpg').unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    render_previews(scene,objects)

if __name__=='__main__':
    parts={}
    if '--verify' in sys.argv:verify()
    else:main()
