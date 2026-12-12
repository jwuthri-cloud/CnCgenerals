"""China Cannon Tower | blender -b --factory-startup --python build.py"""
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
FILE = HERE / 'cannon-tower.glb'
SIZE = 2048
pi = math.pi
V = Vector

# The variant skins are baked into a single atlas. Only the six parent
# materials in this palette survive into the exported scene.
SKINS = {
    'wall': ('Paint', '777e6e'), 'wall2': ('Paint', '6c7364'),
    'roof': ('Roof', '888b7d'), 'roof2': ('Roof', '7c8074'),
    'teamroof': ('TeamColor', '81817d'), 'team': ('TeamColor', '787c77'),
    'steel': ('Steel', '51553e'), 'edge': ('Steel', '464941'),
    'flange': ('Steel', '696c55'), 'oxide': ('Steel', '695742'),
    'concrete': ('Concrete', 'a49c86'), 'slab': ('Concrete', '9a927d'),
    'raw': ('Concrete', '817e70'), 'dark': ('Dark', '383b34'),
    'rubber': ('Dark', '393a33'), 'glass': ('Dark', '344b4b'),
    'wood': ('Paint', '89785e'),
    'door': ('Paint', '737767'),
    'lamp': ('Paint', 'aba68a'), 'recess': ('Dark', '20241f'),
    'armour': ('Paint', '95947f'), 'plate': ('Paint', '82836d'),
    'canvas': ('Paint', '94815f'), 'sack': ('Paint', 'a09273'),
    'apron': ('Concrete', '928e7c'), 'tread': ('Steel', '606052'),
}

def linear(h):
    s = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in s)+(1,)

class Part:
    def __init__(self, name, pivot=(0,0,0), parent='ChinaCannonTower'):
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

def box(p,c,d,skin,rot=None,omit=()):
    c=V(c)
    pts=[]
    for z in (-.5,.5):
        for x,y in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)):
            v=V((x*d[0],y*d[1],z*d[2]))
            pts.append(c+(rot @ v if rot is not None else v))
    faces=((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))
    for face,indices in enumerate(faces):
        if face in omit:continue
        p.face([pts[i] for i in indices],skin)

def bar(p,a,b,w,h,skin,buried_ends=False):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    up=V((0,0,1)) if abs(axis.z)<.96 else V((0,1,0))
    side=axis.cross(up).normalized()
    other=side.cross(axis).normalized()
    box(p,(a+b)*.5,(w,(b-a).length,h),skin,Matrix((side,axis,other)).transposed(),(2,4) if buried_ends else ())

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

def pathpipe(p,points,r,skin='steel',n=8):
    for a,b in zip(points,points[1:]): tube(p,a,b,r,skin,n,cap=False,smooth=True)

def lamp(p,x,y,z):
    pathpipe(p,[(x,y,z),(x,y-.035,z+.028),(x,y-.080,z+.028)],.009,'edge')
    tube(p,(x,y-.080,z-.002),(x,y-.080,z+.028),.045,'edge',10,.018)
    post(p,x,y-.080,z-.013,z-.002,.029,'lamp',10)

def crate(p,x,y,z,w,d,h):
    box(p,(x,y,z+h/2),(w,d,h),'wood')
    for s in (-1,1):
        for yy in (-1,1):
            box(p,(x+s*w*.37,y+yy*(d/2+.003),z+h*.52),(.018,.013,h*.9),'flange')
        box(p,(x+s*w*.37,y,z+h+.002),(.018,d+.01,.012),'flange')
    for k in (-1,1):
        box(p,(x,y-d*.5-.003,z+h*.5+k*h*.36),(w,.013,.021),'wood')

def add_part(name,pivot=(0,0,0),parent='ChinaCannonTower'):
    p=Part(name,pivot,parent); parts[name]=p
    return p


# All construction coordinates are in the rest pose, before localising pivots.
CX=-.11
AX,AY=-.064,-.012
YAW=1.065
PITCH=1.218
FRONT=-.438
BAY=.400
SHEET_X=.487

def outline(x,y,w,d,z,clip):
    a,b=w*.5,d*.5
    return [V((x+i,y+j,z)) for i,j in (
        (-a+clip,-b),(a-clip,-b),(a,-b+clip),(a,b-clip),
        (a-clip,b),(-a+clip,b),(-a,b-clip),(-a,-b+clip))]

def join_rings(p,a,b,skin,soft=False):
    for j in range(len(a)):
        k=(j+1)%len(a)
        p.face([a[j],a[k],b[k],b[j]],skin[j] if isinstance(skin,list) else skin,soft)

def loft(p,rings,skins,top,bottom='edge'):
    if bottom:p.face(rings[0][::-1],bottom)
    for a,b,skin in zip(rings,rings[1:],skins):
        join_rings(p,a,b,skin)
    if top:p.face(rings[-1],top)

def cutbox(p,x,y,z,w,d,h,c,skin,cap=None):
    loft(p,[outline(x,y,w,d,t,c) for t in (z-h*.5,z+h*.5)],[skin],cap or skin,skin)

def turn(a):return Matrix.Rotation(a,3,'Z')

def perimeter(j,u,depth,z):
    return V((CX,0,z))+turn(j*pi/2)@V((u,-depth,0))

def panel(p,j,u,depth,z,w,d,h,key):
    box(p,perimeter(j,u,depth,z),(w,d,h),key,turn(j*pi/2))

def run(p,points,w,key,h=None):
    for a,b in zip(points,points[1:]):bar(p,a,b,w,h or w,key)

def shell(p):
    # Slab, flared toe, lower cladding and the projecting concrete head.
    box(p,(0,0,.02),(2,2,.04),'slab')
    rings=[outline(CX,0,w,w,z,c) for z,w,c in (
        (.039,1.373,.091),(.096,1.373,.091),(.114,1.338,.083),
        (.222,1.295,.078),(.241,1.267,.071))]
    loft(p,rings,['raw','concrete','concrete','raw'],'concrete')
    loft(p,[outline(CX,0,w,w,z,.071) for z,w in ((.226,1.25),(.644,1.168))],
         [['wall','wall2','wall','wall2']*2],'wall2')
    for z,w,h,c,s in [(.244,1.266,.022,.07,'flange'),(.624,1.222,.05,.072,'edge'),
                       (.659,1.261,.036,.071,'flange'),(.885,1.251,.046,.068,'steel'),
                       (.915,1.307,.028,.084,'edge'),(.939,1.315,.033,.085,'raw')]:
        cutbox(p,CX,0,z,w,w,h,c,s,'apron' if s=='raw' else s)
    loft(p,[outline(CX,0,w,w,z,.071) for z,w in ((.67,1.21),(.865,1.24))],
         ['concrete'],'raw')
    for j in range(4):
        def at(u,d,z):return perimeter(j,u,d,z)
        # Folded vertical seams carry through the lower wall. The intervening
        # finer flutes are painted into the baked finish.
        for k in range(-7,8):
            u=k*.072
            if j==0 and -.445<u<-.15:continue
            bar(p,at(u,.624,.247),at(u,.589,.605),.011,.012,'wall2' if k%5 else 'flange',True)
        for u in (-.538,.538):
            bar(p,at(u,.642,.242),at(u,.605,.63),.049,.045,'steel')
            panel(p,j,u,.648,.158,.083,.061,.156,'concrete')
            panel(p,j,u,.613,.775,.044,.039,.196,'raw')
        # Cast window recesses with three deep shadow lines and a drip lip.
        for u in (-.349,0,.349):
            panel(p,j,u,.616,.768,.247,.023,.099,'edge')
            panel(p,j,u,.631,.766,.223,.01,.078,'recess')
            for z in (.751,.777,.803):
                panel(p,j,u,.643,z,.231,.032,.009,'flange')
        # Raised parapet and inset, replaceable tint panels around the walkway.
        # Leave an opening in the front run for the ladder.
        for u in (-.366,0,.366):
            if j==0 and u>0:continue
            panel(p,j,u,.635,.994,.366,.035,.096,'steel')
            panel(p,j,u,.635,1.044,.366,.048,.014,'flange')
            panel(p,j,u,.655,.993,.338,.009,.056,'team')
        # Shorter runs butt into pentagonal corner covers without overlapping.
        for u in (-.332,0,.332):
            if j==0 and u>0:continue
            panel(p,j,u,.557,.964,.330,.113,.020,'edge')
            panel(p,j,u,.557,.978,.311,.088,.014,'team')
        corner=[(.498,.498),(.498,.611),(.549,.611),(.611,.549),(.611,.498)]
        loft(p,[[at(a,b,z) for a,b in corner] for z in (.954,.978)],['edge'],'flange',None)
        panel(p,j,-.546,.623,1,.033,.066,.101,'edge')
        bar(p,at(.545,.632,.993),at(.632,.545,.993),.042,.088,'steel')
        bar(p,at(.545,.632,1.043),at(.632,.545,1.043),.055,.014,'flange')
    for u in (-.18,.18):
        for j in (1,2,3):
            panel(p,j,u,.616,.779,.009,.011,.166,'raw')

def access(p):
    # Hinged service door, a deep lintel and a lamp under a rain hood.
    x=-.416
    for y,z,w,d,h,s in [(-.656,.326,.282,.086,.491,'edge'),
                        (-.704,.333,.247,.017,.449,'door'),
                        (-.719,.383,.164,.018,.098,'edge'),
                        (-.730,.383,.137,.009,.068,'glass'),
                        (-.714,.170,.208,.009,.111,'wall2'),
                        (-.720,.092,.31,.084,.039,'tread'),
                        (-.736,.065,.344,.170,.049,'concrete')]:
        box(p,(x,y,z),(w,d,h),s)
    for z in (.207,.464):box(p,(x-.123,-.72,z),(.019,.026,.045),'flange')
    box(p,(x+.081,-.732,.296),(.044,.03,.012),'dark')
    box(p,(x,-.701,.597),(.365,.209,.021),'roof2',Matrix.Rotation(.11,3,'X'))
    for u in (-.16,.16):bar(p,(x+u,-.64,.481),(x+u,-.77,.579),.016,.018,'steel')
    lamp(p,-.19,-.619,.497)
    # Feeder box with two conduits and retaining saddles.
    box(p,(-.07,-.651,.379),(.153,.071,.173),'steel')
    box(p,(-.07,-.692,.379),(.137,.017,.154),'door')
    for z in (.389,.412,.435):box(p,(-.07,-.704,z),(.088,.012,.009),'edge')
    for i in range(2):
        x=-.106+i*.065
        pathpipe(p,[(x,-.658,.321),(x,-.658,.26),(x+.023,-.688,.207),
                    (x+.023,-.704,.08),(x+.087,-.704,.08)],.011,'oxide' if i else 'edge',6)
    # A service riser on the blind side of the tower.
    for j in (2,3):
        panel(p,j,.108,.63,.394,.325,.053,.207,'steel')
        panel(p,j,.108,.66,.394,.294,.018,.177,'dark')
        for i in range(5):panel(p,j,.108,.679,.327+i*.033,.29,.037,.014,'flange')
        for u in (-.388,-.312):
            pathpipe(p,[perimeter(j,u,d,z) for d,z in ((.58,.571),(.655,.535),(.69,.173),(.736,.117),(.736,.041))],.017,'flange',6)
    # Flat-stock safety cage. Continuous hoops, with returns to the wall.
    cx,cy=.258,-.722
    for k in (-1,1):
        x=cx+.072*k
        box(p,(x,cy,.553),(.015,.024,1.009),'flange')
        for z in (.18,.55,.908):
            box(p,(x,-.67,z),(.014,.115,.019),'steel')
        bar(p,(x,cy,1.050),(x,-.627,1.050),.016,.019,'flange')
        bar(p,(x,-.627,.955),(x,-.627,1.056),.016,.017,'flange')
    for j in range(13):
        box(p,(cx,cy,.108+.069*j),(.149,.018,.012),'edge',omit=(3,5))
    for z in (.39,.594,.798,1.002):
        for j in range(8):
            def ring(k,r,dz):
                a=(k-1)*pi/6
                return V((cx+r*math.cos(a),cy-(r*math.sin(a) if 1<=k<=7 else -.044),z+dz))
            for r1,r2,a,b in ((.109,.109,-.008,.008),(.109,.101,.008,.008)):
                p.face([ring(j,r1,a),ring(j+1,r1,a),ring(j+1,r2,b),ring(j,r2,b) ][::-1],'flange')
    for t in (0,.25,.50,.75,1):
        box(p,(cx+.105*math.cos(pi*t),cy-.105*math.sin(pi*t),.698),(.008,.009,.626),'steel')

def stores(p):
    # Three identical folded roof units above the ammunition store.
    xc=(SHEET_X+.968)/2
    yc=FRONT+BAY*1.5
    box(p,(.71,yc,.246),(.447,1.156,.373),'wall2')
    box(p,(.714,yc,.104),(.455,1.17,.129),'concrete')
    box(p,(.719,yc,.419),(.462,1.18,.049),'steel')
    for i in range(4):
        y=FRONT+.021+i*.386
        box(p,(.938,y,.287),(.036,.029,.261),'flange')
        box(p,(.948,y,.101),(.047,.053,.12),'raw')
    for i in range(3):
        y=FRONT+BAY*i
        # Gable end panels and an angle iron over the sheet ends.
        for x in (SHEET_X+.014,.936):
            p.face([(x,y,.431),(x,y+BAY,.431),(x,y+.2,.533)],'wall')
        for side in (-1,1):
            k='teamroof' if (i==1 and side<0) else 'roof2' if side>0 else 'roof'
            end=y+.2+side*.20
            slope=math.atan2(.092,.20)
            rot=Matrix.Rotation(-side*slope,3,'X')
            box(p,(xc,y+.2+side*.10,.49),(.481,math.hypot(.2,.092),.018),k,rot)
            for n in range(14):
                x=SHEET_X+(n+.5)*.481/14
                q=V((x,y+.2+side*.10,.49))
                # Fold raised sheet crests into the roof silhouette.
                def point(across,v,h):return q+rot@V((across,v,h))
                for u,v,hh,kk in [(-.0055,0,.008,.016),(0,.0055,.016,.008)]:
                    p.face([point(u,-.109,hh),point(v,-.109,kk),point(v,.109,kk),point(u,.109,hh)],k)
            bar(p,(.963,end,.449),(.963,y+.2,.541),.023,.024,'flange')
        box(p,(xc,y+.2,.546),(.499,.031,.016),'flange')
        box(p,(xc,y,.449),(.498,.028,.028),'edge')
        # The ammunition lockers are quiet steel roll-down panels.
        box(p,(.94,y+.20,.286),(.018,.302,.23),'edge')
        box(p,(.952,y+.20,.282),(.012,.27,.201),'door')
        for j in range(5):
            box(p,(.96,y+.20,.215+.035*j),(.011,.268,.008),'wall2',omit=(5,))
        box(p,(.966,y+.20,.263),(.015,.056,.012),'dark')
    box(p,(xc,FRONT+1.2,.449),(.498,.028,.028),'edge')
    box(p,(.748,-.426,.246),(.255,.027,.327),'steel')
    box(p,(.748,-.445,.244),(.223,.018,.296),'door')
    for x in (.63,.866):box(p,(x,-.451,.242),(.018,.029,.32),'flange')
    lamp(p,.746,-.437,.365)
    # Strapped stores on timber runners, left clear of the main entrance.
    for x in (.616,.84):box(p,(x,-.74,.063),(.037,.216,.041),'wood')
    crate(p,.729,-.742,.083,.31,.196,.127)
    crate(p,.706,-.725,.216,.27,.159,.103)

def sandbags(p):
    rr=random.Random(51)
    def bag(x,y,z,a):
        # A flattened, uneven bag, pinched at its two folded ends.
        w=rr.uniform(.204,.216)
        body=[(-.50,-.24),(-.37,-.48),(.36,-.50),(.5,-.27),
              (.49,.30),(.36,.5),(-.37,.45),(-.5,.30)]
        rings=[]
        s=rr.choice(['canvas','sack','sack'])
        for f,h in ((.77,-.004),(1.04,.027),(.98,.046),(.70,.064)):
            ring=[]
            for u,v in body:
                crease=.009 if abs(u)>.46 and h>.04 else 0
                ring.append(V((x,y,z))+turn(a)@V((w*u*f,.125*v*f,h+rr.uniform(-.005,.005)-crease)))
            if rings:join_rings(p,rings[-1],ring,s,True)
            rings.append(ring)
        cap=V((x+rr.uniform(-.025,.025),y,z+.077))
        for i in range(8):p.face([ring[i],ring[(i+1)%8],cap],s,True)
    for row in range(2):
        for j in range(2-row):
            bag(-.825+(j+row*.5)*.207,-.868,.041+.067*row,rr.uniform(-.13,.13))
        for j in range(4-row):
            bag(-.888,-.695+(j+row*.5)*.201,.041+.067*row,pi/2+rr.uniform(-.1,.1))


def davit(p):
    # Outboard bracket cantilevered from the rear corner. The jib lies above
    # the last magazine bay, clear of the central housing's circular outline.
    x,y=.544,.827
    box(p,(.478,.586,.569),(.234,.078,.074),'steel')
    for u in (.398,.566):
        bar(p,(u,.568,.569),(u,.857,.898),.042,.046,'steel')
        bar(p,(u,.546,.915),(u,.923,.915),.044,.061,'edge')
    box(p,(.479,.775,.948),(.254,.319,.033),'flange')
    box(p,(x,y,.981),(.152,.153,.041),'steel')
    post(p,x,y,.996,1.057,.072,'edge',12)
    post(p,x,y,1.054,1.402,.049,'steel',10)
    for z in (1.086,1.349):post(p,x,y,z,z+.027,.061,'flange',10)
    # Turn the fixed jib slightly inboard so the hook hangs over the roof.
    support=p
    p=Part('Davit head')
    # The web, its two side plates, a rail, stays and ribbed gearbox.
    for z in (1.375,1.473):
        box(p,(.636,y,z),(.649,.115,.016),'flange')
    box(p,(.636,y,1.424),(.635,.066,.092),'steel')
    for s in (-1,1):
        for a in (.408,.606,.804):
            box(p,(a,y+s*.037,1.424),(.178,.012,.069),'team')
        bar(p,(x,y+.034*s,1.150),(.736,y+.034*s,1.373),.021,.027,'flange')
    box(p,(.639,y,1.488),(.624,.061,.016),'team')
    for a in (.316,.509,.706,.9,.944):
        box(p,(a,y,1.425),(.016,.101,.092),'flange')
    box(p,(.379,y,1.32),(.128,.146,.096),'steel')
    for i in range(4):
        box(p,(.337+.028*i,y,1.32),(.012,.155,.106),'edge')
    # Hoist, rope falls, lower pulley block and hook.
    hx=.883
    box(p,(hx,y,1.367),(.13,.145,.023),'edge')
    for s in (-1,1):
        box(p,(hx,y+s*.058,1.318),(.097,.016,.083),'steel')
        bar(p,(hx+.041*s,y,1.317),(hx+.024*s,y,.736),.008,.008,'dark')
    tube(p,(hx,y-.08,1.313),(hx,y+.08,1.313),.038,'edge',10)
    box(p,(hx,y,.741),(.085,.059,.067),'flange')
    tube(p,(hx,y-.036,.741),(hx,y+.036,.741),.031,'edge',9)
    run(p,[(hx,y,.717),(hx,y,.675),(hx+.021,y,.656),(hx+.047,y,.662),
           (hx+.052,y,.69)],.012,'edge')
    # The return cable runs down the back of the mast.
    pathpipe(p,[(.376,.886,1.312),(.429,.896,1.222),(.51,.886,1.18),(.53,.88,1.061)],.009,'rubber',5)

    base=V((x,y,0))
    rotation=turn(math.radians(-16))
    verts=[base+rotation@(V(t)-base) for t in p.verts]
    for face,skin,smooth in zip(p.faces,p.skins,p.smooth):
        support.face([verts[i] for i in face],skin,smooth)

def ring_band(p,x,y,levels,skins,n=32,cap=None):
    rings=[[V((x+r*math.cos(i*2*pi/n),y+r*math.sin(i*2*pi/n),z))
            for i in range(n)] for z,r in levels]
    loft(p,rings,skins,cap,None)

def base_ring(p):
    ring_band(p,AX,AY,[(.953,.439),(.97,.439),(1.014,.403),(1.021,.403),
                        (1.022,.366),(YAW,.366)],['edge','flange','steel','tread','recess'],32,'edge')
    for j in range(16):
        a=j*pi/8
        box(p,(AX+.386*math.cos(a),AY+.386*math.sin(a),1.026),(.024,.044,.016),'steel',turn(a),omit=(0,))

def turret(p):
    X,Y=AX,AY
    # Custom octagonal sections. The front corners have a longer rake
    # than the bustle. The layers share vertices along their weld lines.
    def hull(z,w,f,b,nose,aft,s):
        return [(X+i,Y+j,z) for i,j in [(-nose,-f),(nose,-f),(w,-s),
            (w,b-aft),(w-aft,b),(-w+aft,b),(-w,b-aft),(-w,-s)]]
    ring_band(p,X,Y,[(1.062,.352),(1.086,.355),(1.096,.339)],['steel','flange'],24,'edge')
    frames=[hull(*args) for args in (
        (1.085,.324,.209,.286,.166,.061,.080),
        (1.135,.393,.273,.34,.18,.061,.090),
        (1.166,.391,.273,.34,.18,.060,.09),
        (1.302,.364,.246,.319,.166,.057,.078),
        (1.355,.307,.18,.28,.143,.049,.057),
        (1.361,.299,.175,.274,.14,.047,.054))]
    loft(p,frames,['steel','plate','armour','armour','plate'],'armour')
    # Recessed fastener heads around the polygonal lid.
    for i,q in enumerate(frames[-1]):
        pt=V(q).lerp(V((X,Y+.04,1.361)),.095)
        p.face([pt+V((.009*math.cos(j*pi/3),.009*math.sin(j*pi/3),.0015)) for j in range(6)],'edge')
    # Individually chamfered cheek armour and removable side plates.
    def tile(a,b,c,d,key):
        normal=(b-a).cross(d-a).normalized()
        center=(a+b+c+d)*.25
        outer=[v+(center-v)*.042+normal*.002 for v in (a,b,c,d)]
        lip=[v+(center-v)*.088+normal*.024 for v in (a,b,c,d)]
        loft(p,[outer,lip],['plate'],key,None)
    for j in (1,2,6,7):
        k=(j+1)%8
        a,b,c,d=[V(v) for v in (frames[2][j],frames[2][k],frames[3][k],frames[3][j])]
        if j in (1,7):tile(a,b,c,d,'armour')
        else:
            for s,e in ((0,.46),(.46,1)):
                tile(a.lerp(b,s),a.lerp(b,e),d.lerp(c,e),d.lerp(c,s),'plate' if s else 'armour')
    # Rear stowage bin, latches and inset exhaust grille.
    cutbox(p,X,Y+.348,1.216,.50,.102,.128,.026,'steel','plate')
    for dx in (-.183,.183):
        box(p,(X+dx,Y+.35,1.286),(.028,.109,.015),'edge')
        box(p,(X+dx,Y+.405,1.238),(.03,.015,.084),'flange')
    box(p,(X-.144,Y+.187,1.366),(.213,.102,.012),'edge')
    for j in range(6):
        box(p,(X-.144,Y+.148+j*.015,1.376),(.187,.009,.012),'flange')
    # Cupola, hinge, grab handle and three shaded vision blocks.
    x,y=X+.113,Y+.076
    ring_band(p,x,y,[(1.36,.144),(1.377,.14),(1.383,.126),(1.404,.126),
                     (1.406,.112),(1.424,.105)],['steel','flange','dark','plate','armour'],20,'armour')
    for j in (-1,0,1):
        a=j*.79
        for v,h,w,d,t,s in [(.131,1.392,.083,.027,.036,'steel'),
                             (.146,1.394,.067,.007,.022,'glass'),(.136,1.411,.087,.036,.008,'plate')]:
            box(p,V((x,y,h))+turn(a)@V((0,-v,0)),(w,d,t),s,turn(a))
    box(p,(x,y+.111,1.417),(.116,.034,.024),'flange')
    for dx in (-.033,.033):box(p,(x+dx,y-.021,1.434),(.012,.015,.023),'steel')
    box(p,(x,y-.021,1.446),(.08,.014,.009),'edge')
    # Armoured observation hood, with a cool, recessed lens.
    x,y=X-.155,Y-.058
    cutbox(p,x,y,1.38,.145,.125,.043,.018,'steel')
    box(p,(x,y-.034,1.411),(.118,.084,.067),'plate')
    box(p,(x,y-.079,1.41),(.101,.012,.046),'recess')
    box(p,(x,y-.087,1.412),(.082,.008,.029),'glass')
    box(p,(x,y-.043,1.448),(.143,.119,.015),'armour')
    # Low tubular smoke rack on the near cheek.
    box(p,(X+.393,Y+.087,1.203),(.046,.215,.054),'steel')
    for i in range(4):
        a=V((X+.404,Y+.018+i*.048,1.206))
        b=a+V((.054,-.042,.088))
        tube(p,a,b,.022,'flange',8,cap=False)
        tube(p,b,b+(b-a)*.086,.0225,'dark',8)
    for s in (-1,1):
        tube(p,(X+.127*s,Y-.228,PITCH),(X+.168*s,Y-.228,PITCH),.076,'edge',12)
    # Low grab rail on the opposite side.
    for y in (.003,.187):
        box(p,(X-.39,Y+y,1.281),(.07,.014,.014),'flange')
    box(p,(X-.42,Y+.095,1.281),(.013,.196,.015),'steel')

def gun(p):
    # A simple outer silhouette with a rounded mantlet and stepped sleeve.
    x,z=AX,PITCH
    tube(p,(x-.127,AY-.24,z),(x+.127,AY-.24,z),.111,'edge',16)
    def octagon(y,w,h,c):
        return [V((x+u,AY-y,z+v)) for u,v in [(-w+c,-h),(w-c,-h),(w,-h+c),
                   (w,h-c),(w-c,h),(-w+c,h),(-w,h-c),(-w,-h+c)]]
    def ring(y,r,n=16):
        return [V((x+math.cos(2*pi*j/n)*r,AY-y,z+math.sin(2*pi*j/n)*r)) for j in range(n)]
    loft(p,[octagon(*row) for row in ((.24,.118,.099,.026),(.307,.118,.099,.026),
               (.365,.086,.074,.024))],['plate','armour'],'plate',None)
    sections=[(.356,.067),(.394,.068),(.411,.056),(.46,.054),(.466,.061),(.496,.061),
              (.496,.056),(.692,.050),(.692,.054),(.719,.054),(.729,.039),(.816,.038)]
    order=['edge','flange','steel','flange','edge','flange','plate','flange','edge','steel','tread']
    for (a,r),(b,t),key in zip(sections,sections[1:],order):
        join_rings(p,ring(a,r),ring(b,t),key,a!=b and abs(r-t)<.008)
    for y,r in ((.528,.056),(.672,.052)):
        join_rings(p,ring(y,r),ring(y+.009,r),'steel')
    # Chamfered end block with a recessed dark face and side ports.
    outline8=octagon(.916,.061,.049,.018)
    loft(p,[octagon(.799,.042,.042,.016),octagon(.827,.065,.053,.019),
            octagon(.903,.065,.053,.019),outline8],['edge','flange','steel'],None,None)
    def rim(y,r):
        return [V((x+math.cos(a)*r,AY-y,z+math.sin(a)*r))
                for a in [(j+5.5)*pi/4 for j in range(8)]]
    bore=rim(.916,.032)
    join_rings(p,outline8,bore,'tread')
    join_rings(p,bore,rim(.886,.027),'recess')
    p.face(rim(.886,.027),'recess')
    for s in (-1,1):
        for d in (.847,.882):box(p,(x+.065*s,AY-d,z),(.004,.021,.049),'recess')

def scaffold(p):
    # Two lifts, independent foot pads, inner and outer standards joined
    # by transoms. Miter the planked corners to keep the walkway continuous.
    def point(j,x,y,z):
        return V((CX,0,z))+turn(pi/2*j)@V((x,-y,0))
    for j in range(4):
        def pt(x,y,z):return point(j,x,y,z)
        for k in range(3):
            f=k*2/3-1
            a=.805*f
            box(p,pt(a,.805,.014),(.081,.081,.028),'raw')
            for d in (.805,.65):
                tube(p,pt(f*d,d,.024 if d>.7 else 0),pt(f*d,d,1.075 if d>.7 else .962),.013,'flange',5,cap=False)
            for z in (.407,.822):
                bar(p,pt(a,.827,z),pt(f*.65,.631,z),.023,.026,'edge')
            low,high=(.074,.815) if k%2 else (.815,.074)
            tube(p,pt(a,.817,low),pt(a+.53667,.817,high),.011,'steel',5,cap=False)
        for z in (.107,.408,.818,1.038):
            tube(p,pt(-.81,.805,z),pt(.81,.805,z),.012,'flange',5,cap=False)
        for z in (.405,.82):
            tube(p,pt(-.65,.65,z),pt(.65,.65,z),.012,'steel',5,cap=False)
        for k in range(2):
            for z in (.426,.841):
                if z<.5 and j in (1,3):continue
                a=.653+k*.073
                b=a+.069
                planes=[[pt(-a,a,h),pt(-b,b,h),pt(b,b,h),pt(a,a,h)] for h in (z,z+.023)]
                loft(p,planes,['wood'],'wood','wood')
        if j in (1,2,3):
            bar(p,pt(-.566,.566,.014),pt(-.566,.566,.992),.048,.048,'steel')
            bar(p,pt(-.588,.566,.905),pt(.588,.566,.905),.057,.067,'steel')
    bar(p,point(0,-.566,.566,.014),point(0,-.566,.566,.992),.048,.048,'steel')
    for x in (.24,.38):
        bar(p,(x,-.946,.008),(x,-.83,.949),.016,.017,'flange')
    for k in range(11):
        box(p,(.31,-.938+k*.01,.075+.081*k),(.15,.018,.013),'edge')

def rubble(r):
    rr=random.Random(639)
    # Fractured perimeter panels and exposed dark edges.
    for j in range(4):
        for k in range(2):
            a=-.65+.683*k+rr.uniform(-.036,.054)
            l=rr.uniform(.272,.605)
            top=rr.uniform(.092,.212)
            profile=[(a,.005),(a+l,.005),(a+l,.56*top),(a+.83*l,top),
                     (a+.45*l,top*.58),(a+.21*l,top*1.07),(a,.81*top)]
            f=[[perimeter(j,u,d,z) for u,z in profile] for d in (.645,.56)]
            r.face(f[0],'wall2' if k==1 else 'concrete')
            r.face(f[1][::-1],'raw')
            join_rings(r,f[1],f[0],'raw')
    # A low angular bed of broken aggregate with projecting slabs.
    rings=[]
    for radius,h in ((.86,0),(.58,.108),(.34,.177)):
        ring=[]
        for i in range(16):
            a=i*pi/8;d=radius*rr.uniform(.82,1.09)
            ring.append(V((d*math.cos(a)-.041,d*math.sin(a),h*rr.uniform(.66,1.21))))
        rings.append(ring)
    for a,b in zip(rings,rings[1:]):join_rings(r,a,b,'raw')
    for i in range(16):r.face([rings[-1][i],rings[-1][(i+1)%16],(0,0,.253)],'raw')
    for j in range(54):
        a=rr.random()*pi*2
        d=math.sqrt(rr.random())*.89
        sz=min(rr.uniform(.064,.178)*(1.28-.55*d),(.979-d)*.77)
        root=V((d*math.cos(a),d*math.sin(a),max(.001,.16-d*.247)))
        down=[]; up=[]
        n=rr.choice((4,5,6))
        for i in range(n):
            t=i*2*pi/n+rr.uniform(-.25,.25)
            off=turn(a)@V((sz*math.cos(t)*rr.uniform(.88,1.23),sz*.78*math.sin(t),0))
            down.append(root+off)
            up.append(root+.77*off+V((.009,-.004,sz*rr.uniform(.46,1.1))))
        join_rings(r,down,up,'concrete')
        for i in range(n):r.face([up[i],up[(i+1)%n],root+V((0,0,sz*1.02))],'raw' if i%3 else 'concrete')
    for i,(x,y,z,a) in enumerate([(.5,.14,.116,-.45),(-.31,-.25,.166,.82),
                                  (-.34,.36,.15,-.17),(.25,-.47,.128,.34),
                                  (.37,.56,.135,-.63),(-.65,-.09,.092,1.27),(0,.01,.238,-.72)]):
        strips=[]
        for j in range(9):
            q=V((x,y,z+.017*(j%2)))
            strips.append([q+turn(a)@V((u+rr.uniform(-.023,.023),.038*(j-4),h))
                           for u,h in ((-.298,-.061),(-.023,.075),(.23,.057-j*.017))])
        for j in range(8):
            for k in range(2):
                r.face([strips[j][k],strips[j][k+1],strips[j+1][k+1],strips[j+1][k]],
                      ('roof','wall','team','roof2','wall2','wall','roof2')[i])
    for i,(x,y,a,z) in enumerate([(-.29,-.037,-.54,.222),(.46,-.115,1.22,.186),
                                  (-.03,.41,.37,.206),(-.414,-.558,-.11,.13),
                                  (.015,.015,-.88,.284)]):
        q=V((x,y,z)); v=V((math.cos(a)*.389,math.sin(a)*.389,.044))
        for h in (-.027,.027):
            t=V((0,0,h))
            bar(r,q-v+t,q+v+t,.068,.011,'flange' if i%2 else 'oxide')
        bar(r,q-v,q+v,.013,.051,'edge')

def build():
    h=add_part('Hall')
    for component in (shell,access,stores,sandbags,davit,base_ring):component(h)
    turret(add_part('Turret',(AX,AY,YAW)))
    gun(add_part('Gun',(AX,AY-.24,PITCH),'Turret'))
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
    root=bpy.data.objects.new('ChinaCannonTower',None)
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
        obj.parent=root if p.parent=='ChinaCannonTower' else objects[p.parent]
        parentpivot=V((0,0,0)) if p.parent=='ChinaCannonTower' else parts[p.parent].pivot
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
            elif p.skins[i] in ('wall','wall2','roof','roof2','teamroof','glass','team','plate','armour','apron') and min(w,h)>.06 and name!='Rubble':factor=2.2
            elif name in ('Scaffold','Rubble'):factor=.65
            elif p.skins[i]=='slab' and n.z>.65:factor=1.38
            elif min(w,h)<.029:factor=.80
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
    lo,hi=25,470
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
    image=bpy.data.images.new('Tower • field finish',width=SIZE,height=SIZE,alpha=False)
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
                lateral=m('SUBTRACT',xyz['X'],SHEET_X)
                streak=g.noise(g.scale(pos,(26,2.1,1.7)),3.1,3)
            else:
                lateral=m('ADD',m('MULTIPLY',xyz['X'],m('ABSOLUTE',norm['Y'])),m('MULTIPLY',xyz['Y'],m('ABSOLUTE',norm['X'])))
                streak=g.noise(g.scale(pos,(24,24,1.15)),3.2,3)
            if key!='door':
                wave=m('COSINE',m('MULTIPLY',lateral,2*pi/(.481/14 if roofing else .036)))
                col=g.tint(col,g.ramp(wave,-1,1,1.09,.71) if roofing else g.ramp(wave,-1,1,.69,1.13))
            if roofing:
                rust=g.ramp(streak,.47,.75,0,.73)
                col=g.mix(col,linear('6a5440'),m('MULTIPLY',rust,g.ramp(cloud,.29,.69,.22,.97)))
                # Sheet laps, fastener spacing and gutters follow the three gables.
                lap=m('ABSOLUTE',m('SINE',m('MULTIPLY',lateral,pi/(.481/3))))
                col=g.mix(col,linear('49483c'),g.ramp(lap,0,.11,.61,0))
                d=m('SUBTRACT',xyz['Y'],FRONT)
                valley=m('ABSOLUTE',m('SINE',m('MULTIPLY',d,pi/BAY)))
                fast=m('ABSOLUTE',m('SINE',m('MULTIPLY',lateral,pi/(.481/7))))
                heads=m('MULTIPLY',g.ramp(fast,.02,.21,.95,0),g.ramp(m('ABSOLUTE',m('SUBTRACT',valley,.27)),0,.05,1,0))
                col=g.mix(col,linear('414239'),heads)
                grime=m('MULTIPLY',g.ramp(valley,0,.64,.92,0),g.ramp(streak,.22,.73,.37,.98))
                col=g.mix(col,linear('504534'),grime)
                sand=m('MULTIPLY',g.ramp(streak,.25,.61,.47,.06),g.ramp(wave,-1,1,.16,1))
                col=g.mix(col,linear('aa9371'),sand)
                col=g.tint(col,g.ramp(valley,.0,.36,.69,1.0))
            else:
                dirt=m('MULTIPLY',g.ramp(streak,.44,.72,0,.56),g.ramp(xyz['Z'],.22,.58,.17,1))
                col=g.mix(col,linear('504c3e'),dirt)
        elif key in ('armour','plate'):
            # Muted, large sprayed patches across the exterior plates.
            field=g.noise(g.scale(pos,(1.47,1.1,1.54)),3.22,1.5)
            col=g.mix(col,linear('5b5e45'),g.ramp(field,.493,.543,0,.88))
            col=g.mix(col,linear('6b5845'),g.ramp(field,.379,.424,.81,0))
            grime=g.noise(g.scale(pos,(24,24,2.3)),2.7,2)
            col=g.tint(col,g.ramp(grime,.26,.69,.79,1.07))
        elif key in ('steel','edge','flange','team','tread'):
            col=g.tint(col,g.ramp(g.noise(pos,25,3),.27,.71,.78,1.09))
        elif key=='apron':
            ax=m('SUBTRACT',xyz['X'],AX);ay=m('SUBTRACT',xyz['Y'],AY)
            r=m('SQRT',m('ADD',m('MULTIPLY',ax,ax),m('MULTIPLY',ay,ay)))
            col=g.tint(col,g.ramp(r,.422,.501,.48,1))
            for axis in (ax,ay):
                joint=m('ABSOLUTE',m('SINE',m('MULTIPLY',axis,pi/.29)))
                col=g.mix(col,linear('4e4c43'),g.ramp(joint,0,.048,.68,0))
        elif key in ('canvas','sack'):
            col=g.tint(col,g.ramp(g.noise(pos,87,3),.34,.76,.67,1.08))
        elif key=='wood':
            grainwood=g.noise(g.scale(pos,(1.7,27,41)),5.9,2)
            col=g.tint(col,g.ramp(grainwood,.22,.79,.62,1.2))
        elif key=='glass':
            dustline=g.noise(g.scale(pos,(3.1,25,1.7)),6.1,3)
            dirt=m('ADD',g.ramp(cloud,.29,.75,.025,.18),g.ramp(dustline,.44,.77,0,.26))
            col=g.mix(col,linear('7c8070'),dirt)
        elif key in ('concrete','raw','slab'):
            col=g.tint(col,g.ramp(g.noise(pos,76,3),.24,.78,.82,1.1))
            if key!='slab':
                runoff=g.noise(g.scale(pos,(34,34,1.6)),2.2,3)
                under=g.ramp(m('ABSOLUTE',m('SUBTRACT',xyz['Z'],.756)),.014,.114,1,.27)
                col=g.mix(col,linear('584f3e'),m('MULTIPLY',under,g.ramp(runoff,.41,.73,0,.58)))
        if key=='slab':
            joint=None
            for ax,off in [('X',.219),('Y',.116)]:
                v=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz[ax],off),pi/.526)))
                l=g.ramp(v,0,.035,.69,0)
                joint=l if joint is None else m('MAXIMUM',joint,l)
            col=g.mix(col,linear('57584c'),joint)
            # Localised oil and tread grime on the two approaches.
            for x,y,w,h,amount in [(-.447,-.838,.106,.062,.75),(-.37,-.911,.045,.027,.68),(-.595,-.831,.04,.035,.61),(-.08,-.739,.083,.056,.52),(.749,-.547,.105,.068,.70),(.817,.852,.11,.086,.66)]:
                dx=m('DIVIDE',m('SUBTRACT',xyz['X'],x),w);dy=m('DIVIDE',m('SUBTRACT',xyz['Y'],y),h)
                dist=m('ADD',m('MULTIPLY',dx,dx),m('MULTIPLY',dy,dy))
                fac=g.ramp(m('ADD',dist,m('MULTIPLY',g.noise(pos,28,3),1.8)),.8,2.08,amount,0)
                col=g.mix(col,linear('464239'),fac)
        if key not in ('glass','slab','lamp','recess'):
            edgecomps=[]
            for uvname in ('EdgeA','EdgeB'):
                uv=g.node('ShaderNodeUVMap');uv.uv_map=uvname
                xy=g.xyz(uv.outputs[0]);edgecomps.append(m('MINIMUM',xy[0],xy[1]))
            edge=m('MINIMUM',*edgecomps)
            wear=m('MULTIPLY',g.ramp(edge,0,.013,.54,0),g.ramp(grain,.19,.81,.48,1))
            col=g.mix(col,linear('38372e'),wear)
            dust=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',cloud,.145)),.124,.502,.84,0)
            if key in ('canvas','sack'):dust=m('MULTIPLY',dust,.42)
            col=g.mix(col,linear('ab9b7d'),m('MULTIPLY',exposure.outputs['Fac'],m('MULTIPLY',dust,g.ramp(grain,.18,.85,.72,1))))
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
    jpeg=HERE/'.tower-atlas.jpg'
    image.filepath_raw=str(jpeg)
    image.file_format='JPEG'
    scene.render.image_settings.quality=88
    image.save(quality=88)
    # Reload the encoded JPEG so the exporter embeds these exact source bytes.
    bpy.data.images.remove(image)
    image=bpy.data.images.load(str(jpeg))
    image.name='Tower_FieldFinish'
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
    lane=m('ABSOLUTE',m('SUBTRACT',m('ABSOLUTE',m('ADD',xy['X'],.13)),.37))
    track=m('MULTIPLY',g.ramp(lane,.04,.105,.23,0),g.ramp(xy['Y'],-1.18,-.99,1,0))
    g.set(sh,'Base Color',g.mix(c,linear('827760'),m('MULTIPLY',track,g.ramp(coarse,.24,.76,.34,1))))
    grit=Part('grit')
    rr=random.Random(247)
    for _ in range(120):
        cx,cy=rr.uniform(-3.24,3.24),rr.uniform(-3.24,3.24)
        for j in range(rr.randint(3,12)):
            x=cx+rr.gauss(0,.114);y=cy+rr.gauss(0,.105)
            if abs(x)<1.035 and abs(y)<1.035:continue
            radius=rr.uniform(.003,.015)*(.8 if j else 1.45)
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
    sun.rotation_euler=V((-.57,.10,-1)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=3.05;sun.data.angle=math.radians(1.8);sun.data.color=(1,.934,.81)
    bpy.ops.object.camera_add()
    cam=bpy.context.object;cam.name='RTS view • preview only'
    elev=math.radians(50);bearing=math.radians(34)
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
    aim((0,0,.272),3.34)
    scene.render.resolution_x=1480;scene.render.resolution_y=1344
    scene.render.filepath=str(HERE/'preview.png')
    log('Rendering completed facility')
    bpy.ops.render.render(write_still=True)
    for nm,obj in objects.items():obj.hide_render=nm not in ('Scaffold','Rubble')
    bpy.data.objects['Alluvium • preview only'].hide_render=True
    objects['Scaffold'].location=-right*1.29
    objects['Rubble'].location=right*1.37
    aim((0,0,.564),5.88)
    scene.render.resolution_x=1824;scene.render.resolution_y=894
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
    new_scene()
    bpy.ops.import_scene.gltf(filepath=str(FILE))
    bpy.context.view_layer.update()
    obs=sorted(bpy.context.scene.objects,key=lambda ob:ob.name)
    meshes=[o for o in obs if o.type=='MESH']
    def bounds(objs):
        coords=[o.matrix_world @ v.co for o in objs for v in o.data.vertices]
        return [tuple(round(f(p[i] for p in coords),6) for i in range(3)) for f in (min,max)]
    def vectorfmt(t):return '('+', '.join(f'{v:.4f}'.rstrip('0').rstrip('.') for v in t)+')'
    bbox=bounds(meshes)
    tris={}
    rows=[]
    for o in obs:
        if o.type=='MESH':
            o.data.calc_loop_triangles()
            tris[o.name]=len(o.data.loop_triangles)
            names=', '.join(sorted(m.name for m in o.data.materials))
        else:names='—'
        rows.append(f'| {o.name} | {o.parent.name if o.parent else "—"} | {tris.get(o.name,0):,} | {names} |')
    doc,data,blob=inspect_glb(FILE)
    mnames=sorted(m['name'] for m in doc['materials'])
    pmap={o.name:(o.parent.name if o.parent else None) for o in obs}
    total=sum(tris.values())
    log('Re-imported object / parent / triangles / materials\n'+'\n'.join(rows))
    log(f'Exact mesh bounds XYZ {bbox}, total {total}, file bytes {len(data)}, materials {mnames}')
    assert pmap=={'ChinaCannonTower':None,'Hall':'ChinaCannonTower','Turret':'ChinaCannonTower',
                  'Gun':'Turret','Scaffold':'ChinaCannonTower','Rubble':'ChinaCannonTower'}
    assert len(mnames)<=6 and 'TeamColor' in mnames
    assert set(mnames)<=set('TeamColor Paint Steel Roof Concrete Dark Glass'.split())
    assert len(data)<5_000_000
    assert all(abs(bbox[0][i]+1)<.0001 and abs(bbox[1][i]-1)<.0001 for i in (0,1))
    assert abs(bbox[0][2])<.0001 and 1.2<=bbox[1][2]<=1.8
    assert 6000<=total<=12000 and max(tris['Scaffold'],tris['Rubble'])<=1500
    assert sum(doc['accessors'][p['indices']]['count']//3 for m in doc['meshes'] for p in m['primitives'])==total
    rubble_box=bounds([bpy.data.objects['Rubble']])
    assert rubble_box[1][2]<=.4
    assert not doc.get('animations') and not doc.get('cameras') and not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert bpy.data.objects['ChinaCannonTower'].matrix_world.translation.length<1e-5
    assert not any(o.hide_render or o.hide_viewport for o in obs)
    pivots=[]
    for name,position,axis in [('Turret',(AX,AY,YAW),'Yaw around Blender Z and glTF Y'),
                               ('Gun',(AX,AY-.24,PITCH),'Pitch around local X')]:
        ob=bpy.data.objects[name]
        pos=ob.matrix_world.translation
        assert (pos-V(position)).length<.00001
        gltf=lambda p: (p.x,p.z,-p.y)
        pivots.append(f'| {name} | {vectorfmt(pos)} | {vectorfmt(gltf(pos))} | {vectorfmt(gltf(ob.location))} | {axis} |')
    log('Blender world, glTF world, glTF parent space and rotation\n'+'\n'.join(pivots))
    gunbox=bounds([bpy.data.objects['Gun']])
    assert gunbox[0][1]<-.9
    # A disk containing all possible horizontal projections of the two
    # child meshes must fit inside the foundation for every yaw angle.
    housing=bpy.data.objects['Turret']
    child=bpy.data.objects['Gun']
    pivot=child.location
    radius=max(math.hypot(v.co.x,v.co.y) for v in housing.data.vertices)
    for vertex in child.data.vertices:
        x,y,z=vertex.co
        radius=max(radius,math.hypot(x+pivot.x,abs(pivot.y)+math.hypot(y,z)))
    clearance=1-max(abs(AX),abs(AY))-radius
    assert clearance>0
    log(f'Minimum footprint margin for the moving meshes {clearance:.4f} tiles')
    images=doc.get('images',[])
    for img in images:
        assert 'bufferView' in img and 'uri' not in img and img['mimeType']=='image/jpeg'
        bv=doc['bufferViews'][img['bufferView']]
        offset=blob+bv.get('byteOffset',0)
        assert data[offset:offset+2]==b'\xff\xd8'
        log(f"Image {img['name']} is JPEG in bufferView {img['bufferView']}, uri absent")
    assert len(images)<=1
    if images:
        assert any(tuple(image.size)==(SIZE,SIZE) for image in bpy.data.images)
        assert all('baseColorTexture' in m['pbrMetallicRoughness'] for m in doc['materials'])
        assert all(tex.get('source')==0 for tex in doc['textures'])
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            assert 'TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
    # Count first hits on the assembled, finished state including its apron.
    coords=[];triangles=[];tinted=[]
    for ob in meshes:
        if ob.name in ('Scaffold','Rubble'):continue
        offset=len(coords)
        coords.extend(ob.matrix_world @ v.co for v in ob.data.vertices)
        for tri in ob.data.loop_triangles:
            triangles.append(tuple(offset+i for i in tri.vertices))
            tinted.append(ob.data.materials[tri.material_index].name=='TeamColor')
    bvh=BVHTree.FromPolygons(coords,triangles,all_triangles=True)
    grid=384
    hits=0
    for iy in range(grid):
        for ix in range(grid):
            q=(-1+(ix+.5)*2/grid,-1+(iy+.5)*2/grid,3)
            _,_,face,_=bvh.ray_cast(q,(0,0,-1),4)
            hits+=face is not None and tinted[face]
    coverage=100*hits/(grid**2)
    log(f'TeamColor covers {coverage:.2f}% of the finished footprint from directly overhead')
    assert 8<=coverage<=12
    notes=[
        '# China Cannon Tower','',
        'The tower stands on a square concrete apron. A caged ladder reaches the front of the platform. Three ribbed magazine bays run under a fixed rear davit. The walkway covers, one magazine roof slope and the jib plates carry the team tint.','',
        '## Verified GLB','',
        f'A fresh Blender {bpy.app.version_string} process imported `cannon-tower.glb`. The mesh triangle counts match the GLB indices. The file contains all three states, with no cameras, lights or animation.','',
        f'- {total:,} triangles in {len(meshes)} meshes. The file is {len(data):,} bytes ({len(data)/1048576:.2f} MiB).',
        f'- Blender bounds run from {vectorfmt(bbox[0])} to {vectorfmt(bbox[1])}. The model measures {vectorfmt(V(bbox[1])-V(bbox[0]))} tiles in Blender XYZ order.',
        f'- The rubble reaches {rubble_box[1][2]:.4f} tiles above ground.',
        f'- The moving meshes remain at least {math.floor(clearance*1000)/1000:.3f} tiles inside the horizontal boundary throughout a full rotation.',
        '- The root lies at (0, 0, 0). Front is Blender −Y and glTF +Z. The GLB is Y-up.',
        '- Materials are '+', '.join(mnames)+'. Small dusty vision panes use Dark with blue-green pigment.',
        f'- TeamColor covers {coverage:.2f}% of the full overhead footprint. The measurement uses the first visible surface at each sample on a {grid} × {grid} grid, excluding Scaffold and Rubble.',
        (f'- The six materials share one UV atlas and one packed 2048 × 2048 sRGB JPEG, quality 88. The JPEG is embedded in bufferView {images[0]["bufferView"]} with no URI. Roughness uses material constants.' if images else '- The bake failed. The asset uses flat PBR colours without the weathering atlas.'),'',
        '## Imported hierarchy','',
        '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',*rows,'',
        'All five meshes are visible at export. Hide Scaffold and Rubble for the finished view. For either alternate state, show only its named mesh. The state preview shows Scaffold on the left and Rubble on the right.','',
        '## Pivots','',
        'Coordinates are in tiles, in the exported rest pose.','',
        '| Object | Blender world | glTF world | glTF parent space | Motion |','|---|---|---|---|---|',*pivots,'',
        '## Rebuild','',
        '`/opt/homebrew/bin/blender -b --factory-startup --python build.py`','',
        'The script creates the model from an empty scene, bakes the atlas, exports the GLB, verifies it in a separate Blender process and renders both previews at 50° elevation. Append `-- --verify` to repeat only the inspection.','',
        '## Scope','',
        ('All required model features are present. The davit is fixed. Only the housing and cannon have separate moving pivots. Desert ground, gravel, lighting and camera appear only in the previews.' if images else 'The baked texture could not be produced.'),''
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
    if (HERE/'.tower-atlas.jpg').exists():(HERE/'.tower-atlas.jpg').unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    render_previews(scene,objects)

if __name__=='__main__':
    parts={}
    if '--verify' in sys.argv:verify()
    else:main()
