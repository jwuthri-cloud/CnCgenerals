"""China Infantry Hall. Run with blender -b --factory-startup --python build.py.
Geometry is in tile units. Blender -Y is the entrance. Use -- --verify to inspect the GLB alone."""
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
FILE = HERE / 'infantry-hall.glb'
SIZE = 2048
rng = random.Random(2041)
pi = math.pi
V = Vector

# The variant skins are baked into a single atlas. Only the six parent
# materials in this palette survive into the exported scene.
SKINS = {
    'wall': ('Paint', '777e6e'), 'wall2': ('Paint', '6c7364'),
    'roof': ('Roof', '878b7e'), 'roof2': ('Roof', '7d8174'),
    'teamroof': ('TeamColor', '797b7b'), 'team': ('TeamColor', '787c77'),
    'steel': ('Steel', '51553e'), 'edge': ('Steel', '464941'),
    'flange': ('Steel', '696c55'), 'oxide': ('Steel', '695742'),
    'concrete': ('Concrete', 'a49c86'), 'slab': ('Concrete', '9a927d'),
    'raw': ('Concrete', '817e70'), 'dark': ('Steel', '383b34'),
    'rubber': ('Steel', '393a33'), 'glass': ('Glass', '3e5553'),
    'awning': ('Roof','8c8f7e'), 'teameave': ('TeamColor','7a7d7b'), 'wood': ('Paint', '89785e'),
    'drum': ('Paint', '666c55'), 'door': ('Paint', '737767'),
    'lamp': ('Glass', '9b9c83'), 'khaki': ('Paint','9b8b6e'), 'sack': ('Paint','857861'),
    'trim': ('Roof','797d70'), 'track': ('Concrete','817965'),
}

def linear(h):
    s = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in s)+(1,)

class Part:
    def __init__(self, name, pivot=(0,0,0), parent='ChinaInfantryHall'):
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

def box(p,c,d,skin,rot=None,skip=()):
    c=V(c)
    pts=[]
    for z in (-.5,.5):
        for x,y in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)):
            v=V((x*d[0],y*d[1],z*d[2]))
            pts.append(c+(rot @ v if rot is not None else v))
    for indices in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
        if indices[0:2] not in skip: p.face([pts[i] for i in indices],skin)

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

def crate(p,x,y,z,w,d,h):
    box(p,(x,y,z+h/2),(w,d,h),'wood')
    for s in (-1,1):
        for yy in (-1,1):
            box(p,(x+s*w*.37,y+yy*(d/2+.003),z+h*.52),(.018,.013,h*.9),'flange')
        box(p,(x+s*w*.37,y,z+h+.002),(.018,d+.01,.012),'flange')
    for k in (-1,1):
        box(p,(x,y-d*.5-.003,z+h*.5+k*h*.36),(w,.013,.021),'wood')

def add_part(name,pivot=(0,0,0),parent='ChinaInfantryHall'):
    p=Part(name,pivot,parent); parts[name]=p
    return p

# Optional omissions on embedded hardware. Box faces are keyed by first edge.
BOTTOM,TOP,FRONT,RIGHT,BACK,LEFT=(3,2),(4,5),(0,1),(1,2),(2,3),(3,0)
Z=V((0,0,1))
X0, BAY, FRONT_Y, REAR_Y = -1.40, .70, .185, 1.41
LOW, HIGH, PITCH = .91, 1.155, .525
DECK=.607
GATE_Y, SILL = -1.441, .056

def lamp(p,x,y,z):
    # Rubber gasket and pressed reflector on an angled wall bracket.
    bar(p,(x,y,z),(x,y-.057,z+.026),.014,.016,'edge')
    tube(p,(x,y-.057,z-.008),(x,y-.057,z+.026),.034,'edge',8,.014)
    tube(p,(x,y-.057,z-.015),(x,y-.057,z-.008),.023,'lamp',8)

def access(p,x,z,wide=False):
    y=FRONT_Y
    w,h=(.376,.368) if wide else (.176,.258)
    box(p,(x,y-.01,z+h*.5),(w+.038,.026,h+.017),'edge',skip=(BACK,BOTTOM))
    for s in ([-1,1] if wide else [0]):
        cx=x+s*w*.25; width=(w*.5 if wide else w)-.006
        box(p,(cx,y-.027,z+h*.5),(width,.013,h),'door',skip=(BACK,BOTTOM))
        box(p,(cx,y-.036,z+h*.69),(width*.70,.012,h*.32),'steel',skip=(BACK,))
        box(p,(cx,y-.045,z+h*.69),(width*.59,.008,h*.26),'glass',skip=(BACK,))
        box(p,(cx-(s or -1)*width*.34,y-.045,z+h*.41),(.029,.022,.012),'edge',skip=(BACK,))
    if wide:
        box(p,(x,y-.08,z+.008),(w+.06,.18,.016),'raw',skip=(BOTTOM,BACK))
        for ss in (-1,1):
            lamp(p,x+ss*.256,y-.014,z+h+.045)

def hall_shell(p):
    box(p,(0,0,.02),(3,3,.04),'slab')
    mid=(FRONT_Y+REAR_Y)*.5
    box(p,(0,mid,.526),(2.80,REAR_Y-FRONT_Y,.756),'wall',skip=(BOTTOM,TOP))
    box(p,(0,mid,.144),(2.826,1.255,.208),'concrete',skip=(BOTTOM,))
    box(p,(0,mid,.251),(2.84,1.26,.024),'raw',skip=(BOTTOM,))
    for side in (-1,1):
        x=side*1.40
        for j in range(5):
            y=FRONT_Y+.015+j*.299
            box(p,(x,y,.551),(.047,.033,.633),'wall2',skip=(BOTTOM,TOP))
            box(p,(x,y,.144),(.066,.058,.209),'raw',skip=(BOTTOM,))
        box(p,(x,mid,.886),(.092,1.31,.059),'flange')
        # Dark continuous head flashing and inset divided side windows.
        for j in range(4):
            y=FRONT_Y+.164+j*.299
            box(p,(x,y,.632),(.036,.234,.164),'edge')
            box(p,(x+side*.019,y,.635),(.012,.203,.130),'glass')
            box(p,(x+side*.027,y,.635),(.012,.012,.142),'flange')
            box(p,(x+side*.02,y,.718),(.065,.245,.012),'flange')
        for y in (.207,1.379):
            box(p,(x,y,.497),(.087,.075,.86),'steel')
            box(p,(x,y,.164),(.105,.093,.25),'concrete',skip=(BOTTOM,))
    for y in (FRONT_Y,REAR_Y):
        box(p,(0,y,.89),(2.853,.086,.052),'flange')
        for j in range(1,4):
            x=X0+j*BAY
            box(p,(x,y,.553),(.045,.055,.66),'flange',skip=(BOTTOM,TOP))
            box(p,(x,y,.149),(.062,.079,.216),'raw',skip=(BOTTOM,))
    access(p,0,.043,True)
    for x in (-.72,0,.72): access(p,x,DECK)
    for x in (-.725,.725): vent(p,x,.153,.401,.318,.154)
    # Rear service bank, trunk and vent risers.
    for x in (-1.03,-.332,.36,1.04):
        box(p,(x,1.423,.582),(.44,.035,.187),'edge',skip=(FRONT,))
        box(p,(x,1.442,.583),(.393,.014,.141),'glass',skip=(FRONT,))
        for dx in (-.065,.065):
            box(p,(x+dx,1.452,.583),(.013,.014,.147),'flange',skip=(FRONT,))
    box(p,(0,1.446,.405),(2.79,.029,.044),'edge')
    for x in (-1.365,-.68,.021,.72,1.37):
        post(p,x,1.465,.081,.91,.017,'flange',7)
    # Drain from the east gutter to the apron, protected by two saddle clips.
    pathpipe(p,[(1.385,.264,.903),(1.456,.264,.828),(1.456,.264,.129),(1.456,.215,.085)],.018,'edge',7)
    for z in [.290,.755]:box(p,(1.442,.264,z),(.06,.045,.015),'flange')

def extractor(p,x,y):
    # A static mushroom cowl on a level curb, with a dark ventilation slot.
    z=LOW+.25*(HIGH-LOW)/PITCH
    span_profile(p,[(x-.117,z-.062),(x+.117,z+.047),(x+.117,z+.079),(x-.117,z+.079)],y-.113,y+.113,'steel')
    tube(p,(x,y,z+.076),(x,y,z+.15),.084,'dark',12,cap=False,smooth=True)
    for k in range(4):
        a=k*pi*.5
        box(p,(x+.087*math.sin(a),y+.087*math.cos(a),z+.111),(.016,.016,.064),'flange',skip=(TOP,BOTTOM))
    tube(p,(x,y,z+.133),(x,y,z+.152),.114,'edge',12,.112)
    tube(p,(x,y,z+.152),(x,y,z+.191),.113,'trim',12,.038)
    post(p,x,y,z+.19,z+.202,.033,'flange',8)

def saw_roof(p):
    ya,yb=.141,1.464
    for i in range(4):
        l=X0+i*BAY; r=l+BAY; k=l+PITCH
        # Front and rear folded barge boards follow the same profile.
        for y in (.17,1.393):
            span_profile(p,[(l,.89),(r,.89),(r,LOW),(k,HIGH),(l,LOW)],y,y+.025,'wall')
        for j in range(5):
            a=ya+j*(yb-ya)/5; b=a+(yb-ya)/5
            skin='teamroof' if i==2 else ('roof2' if (2*i+j)%6==3 else 'roof')
            span_profile(p,[(l-.003,LOW-.011),(k,HIGH-.012),(k,HIGH+.006),(l-.003,LOW+.007)],a,b,skin)
            # Narrow, folded standing ribs catch direct light in silhouette.
            # Smaller rolled corrugations are baked between them.
            for t in range(4):
                y=a+(b-a)*(.10+t)/4
                start=V((l+.004,y,LOW+.008));end=V((k-.004,y,HIGH+.005))
                e=V((0,.005,0)); height=V((-.002,0,.0065))
                lip=[-e,-.26*e+height,.26*e+height,e]
                for s,u in zip(lip,lip[1:]):
                    p.face([start+s,end+s,end+u,start+u],skin)
        span_profile(p,[(k-.009,HIGH-.014),(r,LOW-.016),(r,LOW+.006),(k,HIGH+.004)],ya,yb,'edge')
        def slope(t,y):
            return V((k+(r-k)*t+.008,y,HIGH+(LOW-HIGH)*t+.006))
        for j in range(7):
            a=ya+(yb-ya)*j/7;b=a+(yb-ya)/7
            p.face([slope(.085,a+.006),slope(.906,a+.006),slope(.906,b-.006),slope(.085,b-.006)],'glass')
            if j:bar(p,slope(.04,a),slope(.967,a),.015,.015,'flange')
        for t in (.069,.905):
            bar(p,slope(t,ya),slope(t,yb),.018,.018,'flange')
        # Shadowed valley troughs, narrow drip lips and ridge covers.
        box(p,(k,(ya+yb)*.5,HIGH+.009),(.051,yb-ya+.018,.024),'trim')
        box(p,(r,(ya+yb)*.5,LOW+.005),(.056,yb-ya+.024,.039),'edge')
        box(p,(r,(ya+yb)*.5,LOW+.025),(.029,yb-ya+.016,.007),'oxide')
        for y in (ya-.003,yb+.003):
            bar(p,(l-.012,y,LOW+.001),(k,y,HIGH+.009),.033,.039,'flange')
            bar(p,(k,y,HIGH+.009),(r+.014,y,LOW+.003),.033,.039,'flange')
        # Horizontal slats below the high end of each tooth.
        cx=k-.108
        box(p,(cx,.156,.985),(.194,.021,.084),'edge',skip=(BACK,))
        for j in range(3):
            box(p,(cx,.135,.963+j*.022),(.161,.028,.010),'flange',Matrix.Rotation(-.26,3,'X'),(BACK,))
        if i in (0,1,3):extractor(p,l+.25,1.122 if i!=1 else .650)
    box(p,(-1.4,.8,.916),(.052,1.34,.05),'edge')

def gallery(p):
    # The gallery and top landing share a single chequer plate and deep fascia.
    box(p,(.212,.02,DECK-.021),(2.387,.326,.042),'edge')
    box(p,(.212,.017,DECK-.005),(2.382,.318,.011),'flange',skip=(BOTTOM,))
    box(p,(.212,-.143,DECK-.031),(2.395,.022,.023),'steel')
    for x in (-.943,-.344,.344,1.031,1.368):
        box(p,(x,-.106,.319),(.043,.051,.554),'steel',skip=(TOP,BOTTOM))
        box(p,(x,-.106,.086),(.078,.08,.092),'raw',skip=(BOTTOM,))
        bar(p,(x,-.101,.455),(x,.039,.561),.029,.033,'flange')
        if x<1.2:
            box(p,(x,-.117,.751),(.026,.028,.304),'steel',skip=(TOP,BOTTOM))
            bar(p,(x,-.117,.795),(x,-.016,.900),.018,.017,'flange')
    rail(p,(-.96,-.129,DECK),(1.071,-.129,DECK),.136,9)
    rail(p,(1.375,-.129,DECK),(1.375,.15,DECK),.136,2)
    rail(p,(-.958,-.107,DECK),(-.958,.15,DECK),.136,1)
    # Pitch away from the wall. Shorter roof ends at the open stair landing.
    for i in range(3):
        a=-.985+i*.69;b=a+.69
        skin='teameave' if i==1 else 'awning'
        box(p,((a+b)/2,-.020,.924),(b-a,.342,.021),skin,Matrix.Rotation(.123,3,'X'))
        for j in range(9):
            x=a+(j+.5)*(b-a)/9
            u=V((x,-.190,.912));v=V((x,.148,.954)); d=V((.006,0,0))
            p.face([u-d,u+Z*.007,v+Z*.007,v-d],skin)
            p.face([u+Z*.007,u+d,v+d,v+Z*.007],skin)
    box(p,(.05,-.191,.898),(2.09,.028,.033),'flange')
    for x in (-.985,-.295,.395,1.085):
        bar(p,(x,-.205,.904),(x,.16,.947),.018,.035,'trim')
    # Exposed cable ladder and two conduits on the underside of the deck.
    for y in (-.088,-.025): box(p,(.058,y,.52),(2.708,.013,.033),'edge')
    for x in (-1.26,-.93,-.64,-.32,0,.32,.64,.96,1.27):
        box(p,(x,-.056,.513),(.016,.080,.018),'flange',skip=(LEFT,RIGHT))
    for y in (-.073,-.044):
        tube(p,(-1.26,y,.533),(1.38,y,.533),.010,'oxide' if y<-.06 else 'rubber',6,cap=False)
    # Open risers, steel treads, nosings and sloping guard rails.
    y0,y1=-.97,-.132
    n=16
    for side in [-1,1]:
        x=1.223+side*.15
        bar(p,(x,y0,.058),(x,y1,DECK-.017),.023,.054,'steel')
        box(p,(x,y0,.06),(.055,.094,.041),'raw',skip=(BOTTOM,))
        rail(p,(x,y0,.072),(x,y1,DECK),.136,4)
    for i in range(n):
        y=y0+(y1-y0)*i/n
        z=.04+(DECK-.04)*(i+1)/n
        box(p,(1.223,y+.026,z-.009),(.291,.055,.018),'flange',skip=(LEFT,RIGHT))
        box(p,(1.223,y+.002,z-.006),(.294,.009,.016),'edge',skip=(LEFT,RIGHT,BACK))

def water_tower(p):
    x,y=-1.214,-.110
    base=.715
    for dx in (-.148,.148):
        for dy in (-.148,.148):
            box(p,(x+dx,y+dy,.374),(.033,.033,.658),'steel',skip=(TOP,BOTTOM))
            box(p,(x+dx,y+dy,.075),(.074,.074,.07),'raw',skip=(BOTTOM,))
        bar(p,(x+dx,y-.148,.125),(x+dx,y+.148,.655),.017,.023,'flange')
        bar(p,(x+dx,y+.148,.125),(x+dx,y-.148,.655),.017,.023,'flange')
    for sign in (-1,1):
        bar(p,(x+sign*.147,y-.15,.125),(x-sign*.147,y-.15,.655),.017,.023,'flange')
    box(p,(x,y,base-.025),(.429,.421,.05),'steel')
    # Welded cistern, two belly hoops, shallow conical lid and access hatch.
    tube(p,(x,y,base),(x,y,1.114),.194,'wall2',16,cap=False,smooth=True)
    for level in (.735,.815,1.003,1.104):
        tube(p,(x,y,level-.010),(x,y,level+.010),.202,'flange' if level!=1.104 else 'edge',16,cap=False)
    tube(p,(x,y,1.113),(x,y,1.158),.202,'trim',16,.071,cap=False)
    post(p,x,y,1.153,1.177,.073,'edge',12)
    post(p,x,y,1.175,1.186,.058,'steel',12)
    pathpipe(p,[(x-.01,y-.175,.771),(x-.01,y-.242,.771),(x-.01,y-.27,.732),(x-.01,y-.27,.216),(x-.01,y-.225,.153),(x-.01,.16,.153)],.016,'oxide',7)
    for z in (.64,.313):
        box(p,(x-.01,y-.27,z),(.05,.047,.016),'edge')
    # Short fill pipe over the rear rim.
    pathpipe(p,[(x+.12,.16,.32),(x+.12,.105,.387),(x+.12,.105,1.128),(x+.12,.077,1.16),(x+.12,y,1.16),(x+.12,y,1.113)],.011,'flange',6)

def gantry(p):
    cy=-.982; xa,xb=-1.343,-.530
    for x,sign in ((xa,1),(xb,-1)):
        # Trestles stand on separate bolted shoes and flare in the short axis.
        for s in (-1,1):
            y=cy+s*.249
            box(p,(x,y,.080),(.147,.163,.080),'raw',skip=(BOTTOM,))
            box(p,(x,y,.133),(.132,.141,.026),'edge',skip=(BOTTOM,))
            bar(p,(x,y,.144),(x,cy+s*.047,1.486),.068,.076,'steel')
            bar(p,(x+.033,y,.144),(x+.033,cy+s*.047,1.486),.012,.086,'flange')
            bar(p,(x,cy+s*.104,1.111),(x+sign*.183,cy+s*.032,1.511),.034,.037,'steel')
        box(p,(x,cy,.406),(.048,.458,.047),'flange')
        box(p,(x,cy,1.062),(.048,.256,.042),'flange')
        for s in (-1,1):
            bar(p,(x+s*.009,cy+s*.21,.409),(x+s*.009,cy-s*.116,1.062),.020,.027,'edge')
        box(p,(x,cy,1.484),(.148,.221,.063),'steel')
    # Trolley rail, olive flanges and grey replaceable web plates.
    mid=(xa+xb)*.5
    box(p,(mid,cy,1.594),(1.040,.115,.157),'steel')
    for z in (1.516,1.671):box(p,(mid,cy,z),(1.055,.166,.023),'flange')
    for j in range(4):
        box(p,(mid+(j-1.5)*.25,cy,1.685),(.244,.119,.012),'team',skip=(BOTTOM,))
    for x in (xa,xb):
        box(p,(x,cy,1.692),(.095,.152,.012),'steel',skip=(BOTTOM,))
        for dx in (-.031,.031):
            for dy in (-.052,.052):
                post(p,x+dx,cy+dy,1.698,1.708,.011,'edge',6)
        # Welded handling lugs on the two end diaphragms.
        pathpipe(p,[(x-.031,cy,1.696),(x-.019,cy,1.729),(x+.019,cy,1.729),(x+.031,cy,1.696)],.008,'edge',6)
    box(p,(mid,cy,1.499),(1.014,.056,.022),'edge')
    for side in (-1,1):
        for j in range(5):
            x=mid-.40+.2*j
            box(p,(x,cy+side*.060,1.594),(.169,.012,.110),'team',skip=((FRONT if side==1 else BACK),))
        for j in range(6):
            box(p,(mid-.50+j*.2,cy+side*.071,1.594),(.019,.03,.144),'flange',skip=(TOP,BOTTOM))
    # Fixed electric chain block, paired steel falls and a curved lifting hook.
    hx=-.879
    box(p,(hx,cy,1.463),(.233,.21,.072),'edge')
    for dx in (-.079,.079):
        box(p,(hx+dx,cy,1.407),(.025,.145,.113),'steel')
    tube(p,(hx-.071,cy,1.411),(hx+.071,cy,1.411),.065,'oxide',10,cap=False)
    for j in range(5):
        t=hx-.053+j*.025
        tube(p,(t,cy,1.411),(t+.013,cy,1.411),.069,'edge',9,cap=False)
    box(p,(hx+.144,cy,1.42),(.113,.13,.102),'flange')
    for j in range(4):
        box(p,(hx+.103+j*.026,cy,1.42),(.010,.143,.109),'steel')
    for s in (-1,1):tube(p,(hx+s*.034,cy,1.40),(hx+s*.034,cy,.854),.007,'rubber',5,cap=False)
    box(p,(hx,cy,.86),(.108,.059,.087),'steel')
    tube(p,(hx,cy-.041,.858),(hx,cy+.041,.858),.040,'edge',10)
    pathpipe(p,[(hx,cy,.824),(hx,cy,.785),(hx-.031,cy,.752),(hx-.02,cy,.719),(hx+.017,cy,.709),(hx+.042,cy,.739)],.012,'dark',6)
    # Drooping cable from the operator box up the rear trestle to the hoist.
    box(p,(xb+.055,cy+.198,.423),(.055,.12,.161),'edge')
    pathpipe(p,[(xb+.061,cy+.194,.469),(xb+.039,cy+.081,1.469),(xb,cy+.074,1.5),(-.618,cy+.074,1.33),(-.687,cy+.074,1.294),(hx-.01,cy+.074,1.437)],.007,'rubber',5)

def sack(p,x,y,z,length,width,height,angle,skin):
    # Bulging, clipped corners and pinched ends. Stagger the joints between courses.
    mid=V((x,y,z))
    R=Matrix.Rotation(angle,3,'Z')
    outline=[(-.5,-.23),(-.34,-.5),(.34,-.5),(.5,-.23),(.5,.23),(.34,.5),(-.34,.5),(-.5,.23)]
    rings=[]
    for scale,h in ((.81,.0),(1,.46),(.81,.875)):
        rings.append([mid+R@V((u*scale*length,v*width*scale,(h+rng.uniform(-.035,.035))*height)) for u,v in outline])
    for j in range(8):
        k=(j+1)%8
        for a,b in zip(rings,rings[1:]):p.face([a[j],a[k],b[k],b[j]],skin,True)
        p.face([rings[2][j],rings[2][k],mid+Z*height],skin,True)
    p.face(rings[0][::-1],skin)

def pallet(p,x,y,w,d):
    for factor in (-.422,0,.422):
        box(p,(x+w*factor,y,.061),(.037,d,.042),'wood',skip=(BOTTOM,TOP))
    for i in range(6):
        box(p,(x,y+d*(i-2.5)/6,.091),(w,d*.14,.018),'wood')

def barrel(p,x,y,z=.041):
    tube(p,(x,y,z),(x,y,z+.194),.069,'drum',12,smooth=True)
    for h in (.066,.135,.19):
        tube(p,(x,y,z+h-.005),(x,y,z+h+.005),.074,'edge',12,cap=False)
    post(p,x+.028,y-.019,z+.193,z+.203,.012,'steel',6)

def supplies(p):
    pallet(p,-.927,-.970,.553,.446)
    crate(p,-.927,-1.057,.10,.51,.234,.226)
    crate(p,-.927,-.850,.10,.486,.173,.222)
    crate(p,-1.001,-1.032,.332,.324,.261,.198)
    pallet(p,-.676,-.511,.421,.230)
    crate(p,-.672,-.508,.10,.362,.205,.195)
    for j in range(2):
        sack(p,-.745+j*.154,-.510,.300,.21,.15,.102,pi/2+.066*j,'khaki')
    sack(p,-.682,-.505,.386,.271,.165,.089,.036,'sack')
    for j in range(2):
        sack(p,-.777,-.852,.335+j*.083,.197,.132,.098,.09+j*.137,'khaki')
    barrel(p,-1.397,-.517)
    barrel(p,-1.233,-.534)
    barrel(p,-.431,-.815)

def perimeter(p,d):
    # Low concrete infill panels with stepped posts. The track is outboard.
    for side in (-1,1):
        for j in range(3):
            x=side*(.500+.38*j)
            box(p,(x,-1.362,.108),(.382,.086,.136),'concrete',skip=(BOTTOM,LEFT,RIGHT))
            box(p,(x,-1.362,.181),(.383,.096,.021),'raw',skip=(BOTTOM,))
        for j in range(4):
            x=side*(.31+.38*j)
            box(p,(x,-1.363,.125),(.054,.101,.17),'raw',skip=(BOTTOM,))
        for j in range(2):
            y=-1.06+j*.57
            box(p,(side*1.459,y,.091),(.067,.57,.102),'concrete',skip=(BOTTOM,))
            box(p,(side*1.459,y,.147),(.075,.562,.018),'raw')
        for j in range(2):
            box(p,(side*1.455,-.779+j*.579,.116),(.085,.048,.152),'raw',skip=(BOTTOM,))
        # Receiving jambs and foot guards stay behind the moving panel.
        x=side*.286
        box(p,(x,-1.370,.268),(.059,.079,.457),'steel',skip=(BOTTOM,))
        box(p,(x,-1.356,.120),(.116,.122,.16),'concrete',skip=(BOTTOM,))
        box(p,(x,-1.368,.461),(.074,.095,.082),'flange')
        bar(p,(x,-1.383,.38),(x+side*.108,-1.383,.46),.022,.023,'edge')
        box(p,(x,-1.376,.53),(.023,.023,.09),'edge')
        lamp(p,x,-1.376,.567)
    # Gate roller rail extends past the opening to house the retracted leaf.
    box(p,(.277,-1.435,.485),(1.207,.075,.044),'edge')
    box(p,(.277,-1.435,.511),(1.225,.102,.018),'flange')
    box(p,(.277,-1.440,.047),(1.228,.054,.014),'track',skip=(BOTTOM,))
    box(p,(.844,-1.372,.264),(.045,.079,.448),'steel')
    box(p,(.844,-1.404,.48),(.083,.093,.043),'flange')
    for x in (-.301,.301,.846):
        box(p,(x,-1.419,.473),(.036,.069,.032),'steel')
    # Welded steel diamond mesh clipped to a rectangular frame.
    h=.400; mid=SILL+h/2; y=GATE_Y
    for x in (-.258,.258,0):
        box(d,(x,y,mid),(.022,.030,h),'steel' if x else 'edge')
    for z in (SILL+.013,SILL+h-.013):
        box(d,(0,y,z),(.529,.035,.026),'flange')
    box(d,(0,y,SILL+.052),(.501,.020,.069),'wall2')
    for x in (-.194,.194):
        box(d,(x,y,SILL+.39),(.052,.041,.020),'edge')
    for slope in (-1,1):
        for i in range(-10,11):
            offset=.039*i
            a=max(-.251,-.153-offset); b=min(.251,.153-offset)
            if b-a<.014:continue
            pa=(a,y+slope*.002,SILL+.234+slope*(a+offset))
            pb=(b,y+slope*.002,SILL+.234+slope*(b+offset))
            tube(d,pa,pb,.0027,'edge',4,cap=False)
    # Staggered low retaining rows and a return at the drill lane.
    for x,count in ((-.95,4),(.567,2),(1.156,2)):
        for row in range(2):
            for j in range(count-row):
                sack(p,x+(j-(count-row-1)*.5)*.229,-1.359,.192+.071*row,.237,.112,.083,
                     rng.uniform(-.044,.044),'khaki' if j%3 else 'sack')
    for row in range(2):
        for j in range(3-row):
            sack(p,.457,-.965+(j+row*.5)*.190,.043+.069*row,.201,.103,.079,
                 pi*.5+rng.uniform(-.06,.06),'khaki' if row else 'sack')

def yard(p):
    # Two heights of pull-up bars with planted steel stanchions.
    x=.768
    for j,y in enumerate((-.890,-.571,-.249)):
        z=.460 if j else .398
        box(p,(x,y,.061),(.113,.106,.044),'raw',skip=(BOTTOM,))
        post(p,x,y,.083,z,.017,'steel',8)
        post(p,x,y,z-.042,z-.022,.022,'flange',7)
        for s in (-1,1):
            bar(p,(x,y,.177),(x+s*.051,y,.079),.009,.015,'edge')
    for y,z in ((-.89,.378),(-.57,.44)):
        tube(p,(x,y,z),(x,y+.32,z),.009,'edge',7,cap=False)
    # Benches on welded brackets with slightly spaced timber slats.
    for s in (-1,1):
        x=s*.522;y=-.225
        for dx in (-.112,.112):
            box(p,(x+dx,y,.101),(.025,.089,.119),'edge',skip=(BOTTOM,TOP))
        for j in (-1,0,1):
            box(p,(x,y+j*.034,.168),(.318,.031,.019),'wood')
    for j in range(3):
        box(p,(-.355,-.483-.241*j,.062),(.046,.219,.044),'concrete',skip=(BOTTOM,))
    for x in (-.165,.165):
        box(p,(x,.001,.042),(.099,.182,.004),'raw',skip=(BOTTOM,))

def scaffold(p):
    # Planked working lifts surround the actual shed. One bay is left low
    # for loading. The inner standards carry two unfinished sawtooth frames.
    box(p,(0,0,.015),(2.986,2.986,.030),'track',skip=(BOTTOM,))
    corners=[V((x,y,0)) for x,y in [(-1.456,-.067),(1.456,-.067),(1.456,1.459),(-1.456,1.459)]]
    inners=[V((x,y,0)) for x,y in [(-1.297,.105),(1.297,.105),(1.297,1.289),(-1.297,1.289)]]
    def pipe(a,b,r=.012,skin='steel'):
        tube(p,a,b,r,skin,4,cap=False)
    for j in range(4):
        k=(j+1)%4
        a,b=corners[j],corners[k]; c,d=inners[j],inners[k]
        along=(b-a).normalized()
        inward=V((-along.y,along.x,0))
        count=5 if j%2==0 else 3
        for t in range(count):
            u,v=a.lerp(b,t/count),a.lerp(b,(t+1)/count)
            inner=c.lerp(d,t/count)
            pipe(u+Z*.041,u+Z*1.105,.014,'flange')
            pipe(inner+Z*.03,inner+Z*.925,.014)
            box(p,u+.051*Z,(.079,.079,.043),'raw',skip=(BOTTOM,))
            for z in (.445,.870):
                pipe(u+Z*z,inner+Z*z,.014,'edge')
            z=.883 if (j,t) not in [(0,0),(0,1),(3,2)] else .459
            for index in range(2):
                off=inward*(.047+.078*index)+Z*z
                prev=.174 if t==0 and j%2 else .008
                end=.174 if t==count-1 and j%2 else .008
                bar(p,u+along*prev+off,v-along*end+off,.071,.023,'wood')
            low,high=(.08,.867) if t%2==0 else (.867,.08)
            pipe(u+Z*low,v+Z*high,.010,'steel')
            if t==1:pipe(u+Z*high,v+Z*low,.01,'flange')
        for z in (.446,.865,1.061):pipe(a+Z*z,b+Z*z,.012,'flange')
        for z in (.445,.869):pipe(c+Z*z,d+Z*z,.013,'steel')
    for y in (.105,1.289):
        box(p,(0,y,.900),(2.756,.033,.033),'edge')
        for i in range(4):
            x=-1.36+.68*i
            a,b,c=(x,y,.91),(x+.504,y,1.151),(x+.68,y,.91)
            bar(p,a,b,.037,.032,'flange')
            bar(p,b,c,.037,.032,'steel')
            if i in (0,3):bar(p,b,(x+.504,y,.902),.016,.017,'edge')
    for x in (-.856,-.176,.504,1.184):
        box(p,(x,.697,1.145),(.032,1.222,.043),'steel')
    for dx in (-.078,.078):pipe(V((.876+dx,-.259,.033)),V((.876+dx,-.083,1.106)),.014)
    for i in range(10):
        a=V((.798,-.259+.015*i,.095+.093*i))
        pipe(a,a+V((.156,0,0)),.010,'flange')
    # Cast pads for both ends of the portal and unlaid planks on the apron.
    for x in (-1.343,-.53):
        box(p,(x,-.982,.079),(.172,.66,.099),'raw',skip=(BOTTOM,))
        for s in (-1,1): box(p,(x,-.982+s*.238,.224),(.072,.066,.19),'steel',skip=(BOTTOM,))
    for z in (.051,.087,.123):
        box(p,(.21,-.682,z),(.86,.23,.036),'wood',Matrix.Rotation(rng.uniform(-.08,.08),3,'Z'))

def debris(r):
    rr=random.Random(81)
    box(r,(0,.0,.013),(2.957,2.945,.026),'track',skip=(BOTTOM,))
    # A cracked sloping heap is densest over the original building.
    rings=[]
    centre=V((-.125,.426,.024))
    for fraction,height in [(1,.001),(.72,.106),(.35,.222)]:
        ring=[]
        for i in range(16):
            a=pi*i/8
            jitter=rr.uniform(.91,1.06)
            ring.append(centre+V((1.246*math.cos(a)*jitter*fraction,.991*math.sin(a)*jitter*fraction,height*rr.uniform(.82,1.1))))
        rings.append(ring)
    for outer,inner in zip(rings,rings[1:]):
        for i in range(16):
            k=(i+1)%16
            r.face([outer[i],outer[k],inner[k]],'raw')
            r.face([outer[i],inner[k],inner[i]],'raw')
    for i in range(16):r.face([rings[-1][i-1],rings[-1][i],centre+Z*.266],'raw')
    # Sink fragments a few millimetres into the irregular bed. Preserve a
    # crease in the middle of each sheet while settling its torn edges.
    bed=BVHTree.FromPolygons(r.verts,r.faces)
    def grade(x,y):
        hit=bed.ray_cast((x,y,1),(0,0,-1),2)[0]
        return hit.z if hit else .026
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
    for i in range(56):
        x=rr.uniform(-1.22,1.22); y=rr.uniform(-1.248,1.223) if i%3==0 else rr.uniform(-.484,1.217)
        s=rr.uniform(.049,.152)
        z=max(.016,grade(x,y)-.027)
        chunk(x,y,z,s*rr.uniform(.87,1.44),s,s*rr.uniform(.62,1.37),rr.choice((4,5,6)))
    # Folded roof panels, sheared at both ends.
    for i,(x,y,z,a,length,w) in enumerate([
        (-.764,.703,.176,-.41,.847,.456),(.701,.72,.188,.65,.872,.424),
        (.07,.272,.272,-.51,.728,.493),(-.741,-.132,.115,-.64,.694,.447),
        (.711,-.02,.13,-1.13,.696,.527),(-.233,.914,.222,.31,.707,.411),
        (-.66,-.824,.061,-.41,.787,.383),(.79,-.92,.041,.29,.544,.37)]):
        rot=Matrix.Rotation(a,3,'Z')
        prev=None
        for j in range(9):
            rips=[-length*.5+rr.uniform(-.044,.051),-.077+.033*math.sin(i+j*.39),
                  length*.5+rr.uniform(-.034,.044)]
            line=[]
            for k,u in enumerate(rips):
                q=V((x,y,0))+rot@V((u,w*(j/8-.5),0))
                level=grade(q.x,q.y)
                if k==1:
                    q.z=max(level+.044,z+.078+.023*math.sin(i*1.57+j*.37))
                else:
                    q.z=level-.006+.023*math.sin(.33*j+i+k)**4
                q.z+=.022*(j%2)
                line.append(q)
            if prev:
                for k in range(2):r.face([prev[k],prev[k+1],line[k+1],line[k]],('roof2','wall','teamroof','wall2')[i%4])
            prev=line
    for a,b in [((-1.211,-.81,.163),(-.658,.65,.292)),((-.626,-.27,.148),(.523,1.13,.311)),
                ((-.176,.55,.39),(.917,.401,.226)),((1.24,-.02,.062),(.96,.92,.282)),
                ((-1.38,-1.12,.093),(-.282,-.677,.144)),((.303,-1.184,.048),(.82,-.478,.139))]:
        # Fit a straight supporting line beneath the flanges. Find the
        # shallowest lift that has a support either side of the midpoint.
        a,b=V(a),V(b)
        field=BVHTree.FromPolygons(r.verts,r.faces)
        samples=[]
        for t in range(41):
            q=a.lerp(b,t/40)
            hit=field.ray_cast((q.x,q.y,1),(0,0,-1),2)[0]
            samples.append(hit.z if hit else .026)
        lo,hi=-.42,.42
        for _ in range(15):
            fall=(lo+hi)/2
            heights=[h-fall*(i/40-.5) for i,h in enumerate(samples)]
            if max(heights[:20])<max(heights[21:]):lo=fall
            else:hi=fall
        mid=max(heights)+.026
        a.z=max(.063,min(.449,mid-.5*fall))
        b.z=max(.063,min(.449,mid+.5*fall))
        for off in (-.031,.031):bar(r,a+Z*off,b+Z*off,.081,.013,'flange' if b[1]>0 else 'oxide')
        bar(r,a,b,.019,.057,'edge')
    # Crushed concrete around the former yard and gate.
    for i in range(26):
        x=rr.uniform(-1.35,1.34);y=rr.uniform(-1.33,-.32)
        p=V((x,y,grade(x,y)-.004))
        s=rr.uniform(.015,.059)
        foot=[p+V((s*math.cos(j*pi/2+i),s*.81*math.sin(j*pi/2+i),0)) for j in range(4)]
        for j in range(4):r.face([foot[j-1],foot[j],p+V((.009,-.012,s*.85))],'raw' if j%3 else 'concrete')
    for x,y,length in [(-.96,1.259,.712),(.617,1.255,.922),(.927,.181,.709),(-.923,-1.383,.84),(.761,-1.378,.454)]:
        span_profile(r,[(x-length*.5,.026),(x+length*.5,.026),(x+length*.5,.107),(x+length*.229,.084),(x,.191),(x-length*.19,.141),(x-length*.5,.243)],y,y+.116,'concrete')
        for dx in (-.15,.035):
            a=V((x+dx,y+.054,.12))
            pathpipe(r,[a,a+Z*.119,a+V((.061,-.022,.176))],.007,'oxide',4)

def build():
    hall_shell(add_part('Hall'))
    saw_roof(add_part('Hall_Roof'))
    gallery(add_part('Hall_Gallery'))
    water_tower(add_part('Hall_Cistern'))
    gantry(add_part('Hall_Gantry'))
    p=add_part('Hall_Yard')
    supplies(p)
    yard(p)
    perimeter(p,add_part('Door',(0,GATE_Y,SILL)))
    scaffold(add_part('Scaffold'))
    debris(add_part('Rubble'))

def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=20
    s.cycles.use_denoising=True
    return s

def log(message): print(message,flush=True)

def assemble():
    root=bpy.data.objects.new('ChinaInfantryHall',None)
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
        obj.parent=root if p.parent=='ChinaInfantryHall' else objects[p.parent]
        parentpivot=V((0,0,0)) if p.parent=='ChinaInfantryHall' else parts[p.parent].pivot
        obj.location=p.pivot-parentpivot
        objects[name]=obj
        local=list(dict.fromkeys(p.skins))
        for k in local:me.materials.append(mats[k])
        dust=me.attributes.new('Dust exposure','FLOAT','FACE')
        exposure={'Rubble':.30,'Scaffold':.55,'Door':.62}.get(name,1.0)
        dust.data.foreach_set('value',[exposure]*len(me.polygons))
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
            elif p.skins[i]=='slab' and n.z>.9:factor=2.1
            elif p.skins[i] in ('awning','teameave'):factor=2.2
            elif p.skins[i] in ('wall','wall2','roof','roof2','teamroof','glass','team') and min(w,h)>.06 and name!='Rubble':factor=2.6
            elif name in ('Scaffold','Rubble'):factor=.66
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
    image=bpy.data.images.new('Infantry • field finish',width=SIZE,height=SIZE,alpha=False)
    image.colorspace_settings.name='sRGB'
    for key,mat in mats.items():
        g=Graph(mat);m=g.math
        geo=g.node('ShaderNodeNewGeometry')
        pos=geo.outputs['Position']; xyz=g.xyz(pos); norm=g.xyz(geo.outputs['True Normal'])
        grain=g.noise(pos,179,2); cloud=g.noise(pos,3.8,4)
        exposure=g.node('ShaderNodeAttribute');exposure.attribute_name='Dust exposure'
        col=g.tint(linear(SKINS[key][1]),m('ADD',.76,m('ADD',m('MULTIPLY',.29,cloud),m('MULTIPLY',.17,grain))))
        # The HQ pigment stack uses physical coordinates. Re-phase seams,
        # fixings and rust streaks for this shed's much shorter sheet runs.
        x,y,z=xyz['X'],xyz['Y'],xyz['Z']
        if key in ('wall','wall2','door','roof','roof2','teamroof','awning','teameave'):
            roofing=key in ('roof','roof2','teamroof','awning','teameave')
            porch=key in ('awning','teameave')
            if roofing:
                lateral=x if porch else y
                streak=g.noise(g.scale(pos,(22,1.6,2) if porch else (1.6,25,2.3)),3.1,3)
            else:
                lateral=m('ADD',m('MULTIPLY',x,m('ABSOLUTE',norm['Y'])),m('MULTIPLY',y,m('ABSOLUTE',norm['X'])))
                streak=g.noise(g.scale(pos,(24,24,1.15)),3.2,3)
            if key!='door':
                wave=m('COSINE',m('MULTIPLY',lateral,2*pi/(.0325 if roofing else .036)))
                col=g.tint(col,g.ramp(wave,-1,1,.735,1.075))
            if roofing:
                rust=g.ramp(streak,.475,.725,0,.78)
                col=g.mix(col,linear('695441'),m('MULTIPLY',rust,g.ramp(cloud,.28,.65,.23,.99)))
                yy=m('FRACT',m('DIVIDE',m('SUBTRACT',lateral,-.985 if porch else .141),.23 if porch else 1.323/5))
                lap=g.ramp(yy,0,.045,.68,0)
                col=g.mix(col,linear('424335'),lap)
                xx=m('DIVIDE',m('ADD',y,.193),.34) if porch else m('FRACT',m('DIVIDE',m('SUBTRACT',x,X0),BAY))
                fastx=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('SUBTRACT',xx,.063),9.95)))
                fasty=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('SUBTRACT',lateral,.146),pi/.1323)))
                heads=m('MULTIPLY',g.ramp(fastx,.039,.148,.81,0),g.ramp(fasty,.05,.19,1,0))
                col=g.mix(col,linear('45473c'),heads)
                # Blown fine sand lodges between corrugations, stained silt
                # collects at the lower lap, darker right at the box gutter.
                pan=m('MULTIPLY',g.ramp(wave,-.6,.45,.30,.04),g.ramp(cloud,.26,.65,.24,.94))
                col=g.mix(col,linear('a39473'),pan)
                toe=m('ADD',xx,m('MULTIPLY',m('SUBTRACT',streak,.5),.45))
                eave=m('MULTIPLY',g.ramp(toe,.03,.34,.82,0),g.ramp(streak,.23,.68,.18,.99))
                col=g.mix(col,linear('665039'),eave)
                sediment=m('MULTIPLY',g.ramp(xx,.0,.215,.88,0),g.ramp(cloud,.18,.74,.19,.85))
                col=g.mix(col,linear('988163'),sediment)
                # Spalled rust along the runoff line and long streaks from
                # the uphill fasteners. Keep the grey centre of the pan.
                wash=g.noise(g.scale(pos,(1.3,12,1.7)),2.46,4)
                runoff=m('MULTIPLY',g.ramp(wash,.44,.74,.08,.73),g.ramp(streak,.26,.67,.23,1))
                col=g.mix(col,linear('65533d'),runoff)
                col=g.tint(col,g.ramp(xx,0,.21,.47,1))
                col=g.tint(col,g.ramp(cloud,.27,.72,.85,1.06))
            else:
                dirt=m('MULTIPLY',g.ramp(streak,.437,.72,0,.65),g.ramp(z,.32,.91,.20,1))
                col=g.mix(col,linear('494537'),dirt)
                below=m('MULTIPLY',g.ramp(z,.215,.358,0,.72),g.ramp(z,.38,.39,1,0))
                col=g.tint(col,m('SUBTRACT',1,m('MULTIPLY',below,g.ramp(streak,.45,.77,.02,.43))))
                col=g.tint(col,g.ramp(z,.781,.907,1,.78))
        elif key=='wood':
            grainwood=g.noise(g.scale(pos,(1.7,27,41)),5.9,2)
            col=g.tint(col,g.ramp(grainwood,.22,.79,.62,1.2))
        elif key=='glass':
            dustline=g.noise(g.scale(pos,(3.1,25,1.7)),6.1,3)
            dirt=m('ADD',g.ramp(cloud,.29,.75,.025,.18),g.ramp(dustline,.44,.77,0,.26))
            col=g.mix(col,linear('7c8070'),dirt)
        elif key in ('concrete','raw','slab','track'):
            col=g.tint(col,g.ramp(g.noise(pos,76,3),.24,.78,.79,1.12))
            col=g.tint(col,g.ramp(g.noise(pos,8,4),.24,.74,.80,1.10))
        if key=='slab':
            joint=None
            for ax,off in [('X',.415),('Y',.296)]:
                v=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz[ax],off),pi/.772)))
                line=g.ramp(v,.0,.036,.64,0)
                joint=line if joint is None else m('MAXIMUM',joint,line)
            col=g.mix(col,linear('57584c'),joint)
            # Compacted sand scuffed into the drill pad and thin, broken-in
            # limewash lane edges. No decals or additional image files.
            run=m('MULTIPLY',g.ramp(y,-1.225,-1.214,0,1),g.ramp(y,-.329,-.318,1,0))
            pad=m('MULTIPLY',g.ramp(m('ABSOLUTE',x),.310,.426,1,0),run)
            wind=g.noise(g.scale(pos,(2.7,.76,1)),5.8,4)
            col=g.mix(col,linear('b39971'),m('MULTIPLY',pad,g.ramp(wind,.20,.81,.23,.86)))
            line=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',x,.096),pi/.192)))
            lane=m('MULTIPLY',pad,g.ramp(line,.086,.184,1,0))
            paint=m('MULTIPLY',g.ramp(grain,.23,.69,.25,.92),g.ramp(cloud,.22,.60,.52,1))
            col=g.mix(col,linear('d5c49d'),m('MULTIPLY',lane,paint))
            scuff=g.noise(g.scale(pos,(1.8,.59,1)),14,4)
            col=g.tint(col,g.ramp(scuff,.19,.81,.75,1.08))
            for x0,y0,w,h,amount in [(-.072,-.139,.144,.133,.66),(.058,-.21,.06,.05,.59),
                (-.162,-1.273,.10,.082,.64),(.005,-1.308,.06,.057,.41),(-1.306,-.525,.235,.165,.74),
                (-.594,-1.15,.137,.114,.67),(.911,-.482,.092,.18,.31)]:
                dx=m('DIVIDE',m('SUBTRACT',x,x0),w);dy=m('DIVIDE',m('SUBTRACT',y,y0),h)
                dist=m('ADD',m('MULTIPLY',dx,dx),m('MULTIPLY',dy,dy))
                fac=g.ramp(m('ADD',dist,m('MULTIPLY',g.noise(pos,28,3),1.94)),.86,2.08,amount,0)
                col=g.mix(col,linear('403c32'),fac)
        if key not in ('glass','slab','lamp'):
            edgecomps=[]
            for uvname in ('EdgeA','EdgeB'):
                uv=g.node('ShaderNodeUVMap');uv.uv_map=uvname
                xy=g.xyz(uv.outputs[0]);edgecomps.append(m('MINIMUM',xy[0],xy[1]))
            edge=m('MINIMUM',*edgecomps)
            wear=m('MULTIPLY',g.ramp(edge,0,.017,.42,0),g.ramp(grain,.19,.81,.48,1))
            col=g.mix(col,linear('454439'),wear)
            dust=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',cloud,.18)),.14,.675,.86,0)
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
    jpeg=HERE/'.infantry-atlas.jpg'
    image.filepath_raw=str(jpeg)
    image.file_format='JPEG'
    scene.render.image_settings.quality=88
    image.save(quality=88)
    # Reload the encoded JPEG so the exporter embeds these exact source bytes.
    bpy.data.images.remove(image)
    image=bpy.data.images.load(str(jpeg))
    image.name='Infantry_FieldFinish'
    image.pack()
    return image

def finish_materials(objects,image):
    materials={}
    for name in dict.fromkeys(v[0] for v in SKINS.values()):
        mat=bpy.data.materials.new(name);mat.use_nodes=True
        sh=mat.node_tree.nodes.get('Principled BSDF')
        sh.inputs['Roughness'].default_value={'Glass':.49,'Steel':.80}.get(name,.91)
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
    track=m('MULTIPLY',g.ramp(lane,.04,.105,.23,0),g.ramp(xy['Y'],-1.89,-1.48,1,0))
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
    sun.rotation_euler=V((-.53,.33,-1)).to_track_quat('-Z','Y').to_euler()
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
    aim((0,0,.490),4.99)
    scene.render.resolution_x=1440;scene.render.resolution_y=1232
    scene.render.filepath=str(HERE/'preview.png')
    log('Rendering completed facility')
    bpy.ops.render.render(write_still=True)
    for nm,obj in objects.items():obj.hide_render=nm not in ('Scaffold','Rubble')
    bpy.data.objects['Alluvium • preview only'].hide_render=True
    objects['Scaffold'].location=-right*2.105
    objects['Rubble'].location=right*2.105
    aim((0,0,.345),8.99)
    scene.render.resolution_x=1600;scene.render.resolution_y=790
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
    ROOT='ChinaInfantryHall'
    assert set(pmap)=={ROOT,'Hall','Hall_Gallery','Hall_Cistern','Hall_Gantry','Hall_Yard','Hall_Roof','Door','Scaffold','Rubble'}
    assert pmap[ROOT] is None and all(v==ROOT for k,v in pmap.items() if k!=ROOT)
    assert mnames==sorted(['Paint','Steel','Glass','TeamColor','Roof','Concrete'])
    assert len(data)<5_000_000
    assert all(abs(bbox[0][i]+1.5)<.0001 and abs(bbox[1][i]-1.5)<.0001 for i in (0,1))
    assert abs(bbox[0][2])<.0001 and 1<=bbox[1][2]<=1.8
    assert 8000<=total<=16000 and max(tris['Scaffold'],tris['Rubble'])<=2000
    rubble=bounds([bpy.data.objects['Rubble']]); assert rubble[1][2]<=.50
    assert not doc.get('animations') and not doc.get('cameras')
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert bpy.data.objects[ROOT].matrix_world.translation.length<1e-5
    def vectorfmt(t):return '('+', '.join(f'{v:.4f}'.rstrip('0').rstrip('.') for v in t)+')'
    gate=bpy.data.objects['Door']; ga,gb=map(V,bounds([gate]))
    pivot=gate.matrix_world.translation
    assert (pivot-V(((ga.x+gb.x)/2,(ga.y+gb.y)/2,ga.z))).length<.00001
    exported=next(n for n in doc['nodes'] if n['name']=='Door')
    gltf_pivot=V(exported['translation'])
    assert (gltf_pivot-V((pivot.x,pivot.z,-pivot.y))).length<.00001 and gltf_pivot.z>1.4
    # Test the full swept volume of the sliding leaf, including both stops.
    slide=.566
    gb.x+=slide
    for obj in meshes:
        if not obj.name.startswith('Hall'):continue
        verts=[obj.matrix_world @ v.co for v in obj.data.vertices]
        for tri in obj.data.loop_triangles:
            pts=[verts[i] for i in tri.vertices]
            separated=any(max(q[i] for q in pts)<=ga[i] or min(q[i] for q in pts)>=gb[i] for i in range(3))
            assert separated, f'Gate travel intersects {obj.name} {pts}'
    log(f'Door bottom pivot XYZ {vectorfmt(pivot)} in Blender and {vectorfmt(gltf_pivot)} in glTF. Travel clear over +{slide} X')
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
        '# China Infantry Hall','',
        'A four-bay barracks with an open drill yard and a central sliding gate. The stairs reach the gallery at the right end. A fixed hoist serves the supply pallets at the left.','',
        '## Verified export','',
        f'Blender {bpy.app.version_string} re-imported infantry-hall.glb in a separate factory-startup process. The table uses triangles counted on the imported meshes.','',
        f'- {total:,} triangles in all states combined. The completed building uses {total-tris["Scaffold"]-tris["Rubble"]:,}.',
        f'- {len(data):,} bytes ({len(data)/1048576:.2f} MiB).',
        f'- Blender XYZ bounds from {vectorfmt(bbox[0])} to {vectorfmt(bbox[1])} in tiles. Dimensions are {vectorfmt(V(bbox[1])-V(bbox[0]))}.',
        f'- The scaffold stands {bounds([bpy.data.objects["Scaffold"]])[1][2]:.3f} tiles high. The rubble reaches {rubble[1][2]:.3f} tiles.',
        '- All meshes are visible in the GLB. Hide Scaffold and Rubble for normal play. Each of those meshes can also be shown alone.',
        '- Materials are '+', '.join(mnames)+'.',
        f'- TeamColor covers {coverage:.2f}% of the visible top area by 300 × 300 overhead ray samples. It includes the third roof slope from the left, the centre canopy and the gantry plates.',
        (f'- The six materials share one 2048 × 2048 sRGB base-colour JPEG at quality 88 and one UV layout. The JPEG is embedded in bufferView {images[0]["bufferView"]} without a URI.' if images else '- The colour bake failed. The model uses flat PBR colours.'),
        '- Roughness uses material constants. The darker valley staining, sand, weathering and lane paint are baked into the colour map.' if images else '- No texture maps are included.',
        '- The GLB contains no cameras, lights or animation.','',
        '## Mesh inventory','', '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',*rows,'',
        '## Coordinates and motion','',
        'ChinaInfantryHall is an empty at the centre of the foundation underside (0, 0, 0). The front is Blender −Y and glTF +Z. Each Blender unit is one tile.','',
        f'Door is the moving mesh. Its bottom-centre pivot is {vectorfmt(pivot)} in Blender XYZ or {vectorfmt(gltf_pivot)} in glTF XYZ. Translate it +{slide} tiles along X to open. The full travel was checked against every fixed triangle. The hoist, cowl vents and building entrances are static.','',
        '## Rebuild','', '`/opt/homebrew/bin/blender -b --factory-startup --python build.py`','',
        'Append ` -- --verify` to inspect the existing file only. Both preview renders use a 50° downward view from the front right. The construction view is on the left in preview-states.png.','',
        '## Limitations','',
        ('No required features were omitted. The optional roughness map was omitted.' if images else 'The texture bake was unsuccessful.'),''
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
    if (HERE/'.infantry-atlas.jpg').exists():(HERE/'.infantry-atlas.jpg').unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    render_previews(scene,objects)

if __name__=='__main__':
    parts={}
    if '--verify' in sys.argv:verify()
    else:main()
