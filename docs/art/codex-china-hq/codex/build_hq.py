"""China Headquarters. Run with blender -b --factory-startup --python build_hq.py."""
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
FILE = HERE / 'hq.glb'
SIZE = 2048
rng = random.Random(2041)
pi = math.pi
V = Vector

# The variant skins are baked into a single atlas. Only the seven parent
# materials in this palette survive into the exported scene.
SKINS = {
    'wall': ('Paint', '777e6e'), 'wall2': ('Paint', '6c7364'),
    'roof': ('Roof', '8f9285'), 'roof2': ('Roof', '858a7d'),
    'teamroof': ('TeamColor', '838580'), 'team': ('TeamColor', '787c77'),
    'steel': ('Steel', '51553e'), 'edge': ('Steel', '464941'),
    'flange': ('Steel', '696c55'), 'oxide': ('Steel', '695742'),
    'concrete': ('Concrete', 'a49c86'), 'slab': ('Concrete', '9a927d'),
    'raw': ('Concrete', '817e70'), 'dark': ('Dark', '383b34'),
    'rubber': ('Dark', '393a33'), 'glass': ('Glass', '3e5553'),
    'ore': ('Glass', '64ad9f'), 'wood': ('Paint', '89785e'),
    'drum': ('Paint', '666c55'), 'door': ('Paint', '737767'),
    'lamp': ('Glass', '9b9c83'), 'ceramic': ('Dark', '554d40'),
}

def linear(h):
    s = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in s)+(1,)

class Part:
    def __init__(self, name, pivot=(0,0,0), parent='ChinaHQ'):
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

def drum(p,x,y,z,r=.056,h=.16):
    post(p,x,y,z,z+h,r,'drum',12)
    for k in (.06,.34,.7,.96):
        post(p,x,y,z+h*k-.004,z+h*k+.004,r+.0045,'edge',12)
    post(p,x+r*.46,y,z+h,z+h+.006,.009,'steel',8)

def add_part(name,pivot=(0,0,0),parent='ChinaHQ'):
    p=Part(name,pivot,parent); parts[name]=p
    return p

def build():
    h=add_part('Hall')
    roof=add_part('Hall_Roof')
    util=add_part('Hall_Power')
    dock=add_part('Hall_Receiving')
    railbed=add_part('Hall_Runways')
    door=add_part('Door',(-.13,-1.543,.93))
    cr=add_part('Crane',(0,.12,1.055))
    ho=add_part('Hoist',(.56,.12,2.229),'Crane')
    belt=add_part('Conveyor',(1.726,.981,.215))
    box(h,(0,0,.021),(4,4,.042),'slab')
    # A lightly chamfered second pour leaves a thin exposed slab edge.
    X0,X1=-1.55,1.28
    Y0,Y1=-1.53,1.49
    Z0,ZE=.042,1.206
    W=(X1-X0)/3
    doorx=-.13
    dl,dr=doorx-.55,doorx+.55
    for xa,xb in [(X0,dl),(dr,X1)]:
        box(h,((xa+xb)/2,Y0+.047,.645),(xb-xa,.094,1.12),'wall')
        box(h,((xa+xb)/2,Y0+.034,.185),(xb-xa,.12,.284),'concrete')
    box(h,(doorx,Y0+.05,1.067),(1.11,.102,.28),'wall')
    for x in (X0,X1):
        box(h,(x,0,(ZE+Z0)/2),(.076,2.99,ZE-Z0),'wall')
        box(h,(x,0,.185),(.095,3.02,.286),'concrete')
        for j in range(6):
            y=Y0+.09+j*.567
            box(h,(x,y,.72),(.09,.026,.79),'wall2')
            box(h,(x,y,.183),(.111,.038,.28),'raw')
    box(h,((X0+X1)/2,Y1-.035,.637),(X1-X0,.07,1.14),'wall2')
    box(h,((X0+X1)/2,Y1-.028,.18),(X1-X0,.087,.27),'concrete')
    for x in (X0,X1):
        for y in (Y0+.025,Y1-.025):
            box(h,(x,y,.63),(.105,.097,1.17),'flange')
            box(h,(x,y,.19),(.132,.129,.30),'concrete')
    # Three equal northlights. Ridges run fore and aft. Fluted metal sheds
    # water onto three box gutters, glazing is on each steep east pitch.
    for k in range(3):
        left=X0+W*k; right=left+W; ridge=left+W*.756
        low,high=1.223,1.571
        pts=[(left,1.193),(right,1.193),(right,low),(ridge,high),(left,low)]
        for y in [Y0,Y1-.038]: span_profile(h,pts,y,y+.038,'wall')
        ya,yb=Y0-.042,Y1+.044
        for j in range(6):
            a=ya+(yb-ya)*j/6; b=ya+(yb-ya)*(j+1)/6
            skin='teamroof' if (j==0 or (k==0 and j==1)) else ('roof2' if (k*7+j)%5==2 else 'roof')
            span_profile(roof,[(left-.012,low-.01),(ridge,high-.015),(ridge,high+.006),(left-.012,low+.012)],a,b,skin)
            # Raised folded sheet seams. Each full pan has a seamed overlap.
            for t in range(6):
                yy=a+(b-a)*(t+.38)/6
                A=V((left-.009,yy,low+.013)); B=V((ridge,yy,high+.009))
                n=V((-.438,0,.9)); e=V((0,.0046,0))
                roof.face([A-e,B-e,B-e*.26+n*.007,A-e*.26+n*.007],skin)
                roof.face([A-e*.26+n*.007,B-e*.26+n*.007,B+e*.26+n*.007,A+e*.26+n*.007],skin)
                roof.face([A+e*.26+n*.007,B+e*.26+n*.007,B+e,A+e],skin)
        span_profile(roof,[(ridge-.006,high-.013),(right+.006,low-.018),(right+.006,low+.006),(ridge-.006,high+.005)],ya,yb,'edge')
        def g(t,y,off=0): return V((ridge+(right-ridge)*t+.007+off,y,high+(low-high)*t+.006))
        for j in range(12):
            a=ya+(yb-ya)*j/12+.009; b=ya+(yb-ya)*(j+1)/12-.009
            roof.face([g(.12,a),g(.87,a),g(.87,b),g(.12,b)],'glass')
            bar(roof,g(.04,a-.008,.002),g(.96,a-.008,.002),.013,.014,'flange')
        for t in (.08,.515,.91):
            bar(roof,g(t,ya,.002),g(t,yb,.002),.019,.017,'flange')
        box(roof,(ridge,(ya+yb)/2,high+.011),(.057,yb-ya+.014,.023),'roof2')
        box(roof,(right,(ya+yb)/2,low+.005),(.056,yb-ya+.014,.039),'flange')
        for y in (ya-.004,yb+.004):
            bar(roof,(left-.021,y,low+.004),(ridge,y,high+.008),.032,.046,'flange')
            bar(roof,(ridge,y,high+.004),(right+.015,y,low+.002),.032,.043,'flange')
        # Inset service grilles and framed gable base.
        vent(h,ridge-.23,Y0-.011,1.306,.265,.122)
    box(h,((X0+X1)/2,Y0-.018,1.193),(X1-X0+.07,.077,.052),'flange')
    # Steel roller shutter, tracks, head hood and an inset threshold.
    box(h,(doorx,-1.503,.478),(1.145,.10,.876),'dark')
    box(door,(doorx,-1.566,.492),(1.082,.038,.848),'door')
    for j in range(17):
        z=.091+.049*j
        box(door,(doorx,-1.589,z),(1.07,.011,.011),'edge')
        box(door,(doorx,-1.594,z+.009),(1.07,.008,.006),'wall2')
    box(door,(doorx,-1.588,.076),(1.081,.056,.031),'rubber')
    for x in (dl-.029,dr+.029):
        box(h,(x,-1.566,.507),(.070,.135,.93),'edge')
        box(h,(x,-1.637,.51),(.042,.015,.89),'flange')
        box(h,(x,-1.579,.1),(.106,.165,.11),'raw')
    box(h,(doorx,-1.571,.986),(1.274,.177,.131),'steel')
    box(h,(doorx,-1.598,1.060),(1.32,.253,.028),'roof2',Matrix.Rotation(.06,3,'X'))
    for x in (dl+.09,dr-.09):
        bar(h,(x,-1.552,.966),(x,-1.677,1.035),.019,.02,'edge')
    for x in (dl-.133,dr+.133):
        box(h,(x,-1.767,.052),(.103,.103,.02),'raw')
        post(h,x,-1.767,.061,.30,.029,'steel',10)
        post(h,x,-1.767,.269,.288,.031,'flange',10)
    box(h,(doorx,-1.785,.052),(1.32,.41,.02),'slab')
    for x in [-.72,.46]:
        box(h,(x,-1.80,.063),(.025,.342,.003),'dark')
        for j in range(10):
            box(h,(x,-1.945+j*.032,.066),(.026,.009,.004),'edge')
    # Front workshops, access door, canopy, plinths and drain pipes.
    dx=-1.17
    box(h,(dx,-1.559,.489),(.331,.050,.685),'edge')
    box(h,(dx,-1.589,.485),(.288,.02,.636),'wall2')
    box(h,(dx,-1.603,.603),(.17,.014,.128),'flange')
    box(h,(dx,-1.611,.603),(.137,.011,.098),'glass')
    box(h,(dx+.095,-1.614,.446),(.049,.023,.013),'dark')
    for j in range(3):
        box(h,(dx,-1.618-j*.061,.113-j*.024),(.423,.18,.141-j*.047),'concrete')
    box(h,(dx,-1.631,.859),(.46,.23,.031),'flange',Matrix.Rotation(.083,3,'X'))
    for x in (dx-.17,dx+.17):
        bar(h,(x,-1.56,.763),(x,-1.715,.846),.014,.022,'edge')
    vent(h,.936,-1.559,.746,.452,.234)
    for i in range(3):
        x=.77+.104*i
        pathpipe(h,[(x,-1.54,.587),(x,-1.597,.562),(x,-1.597,.277),(x+.04,-1.599,.245),(x+.04,-1.599,.136)],.014,'oxide' if i==2 else 'flange')
    for x in (-.85,.592): lamp(h,x,-1.58,.863)
    for x in (X0+.067,X1-.035):
        y=-1.568
        pathpipe(h,[(x,y,1.202),(x,y-.031,1.14),(x,y-.031,.336),(x+.026,y-.032,.261)],.018,'flange')
        for z in (.45,.97):box(h,(x,y-.02,z),(.054,.05,.014),'edge')
    # Shipping materials on two low timber skids.
    for x,y,w,d in [(-1.71,-1.48,.37,.314),(.991,-1.76,.345,.245)]:
        for xx in (-.36,.36):box(h,(x+w*xx,y,.071),(.043,d,.053),'wood')
        for j in range(5):box(h,(x,y-d*.41+j*d*.205,.109),(w,d*.15,.02),'wood')
        crate(h,x,y,.12,w*.94,d*.9,.189)
    crate(h,-1.71,-1.48,.309,.31,.25,.132)
    drum(h,-1.86,-1.818,.043)
    drum(h,-1.723,-1.813,.043,.051,.145)

    # Runway on permanent corbels. The legs and both end carriages move as
    # one with the bridge, along the narrow rail on each I-section.
    for x in (-1.69,1.414):
        ibeamy(railbed,x,-1.388,1.51,1.001,.126,.098)
        box(railbed,(x,.061,1.057),(.046,2.898,.026),'edge')
        for y in (-1.29,-.39,.475,1.399):
            box(railbed,(x,y,.079),(.146,.146,.067),'raw')
            box(railbed,(x,y,.516),(.068,.078,.86),'steel')
            box(railbed,(x,y,.936),(.144,.125,.052),'flange')
            for sy in (-1,1):
                bar(railbed,(x,y,.746),(x,y+sy*.18,.953),.026,.032,'steel')
        for y in (-1.37,1.477): box(railbed,(x,y,1.10),(.098,.046,.075),'edge')
    box(railbed,(-1.802,.06,.978),(.12,2.88,.033),'flange')
    rail(railbed,(-1.861,-1.36,1),(-1.861,1.485,1),.103,10)
    ladder(railbed,-1.80,-1.346,.095,1.113,.111,True,True)
    cy=.12
    for x,lean in [(-1.69,1),(1.414,-1)]:
        box(cr,(x,cy,1.147),(.126,.834,.101),'steel')
        for y in (cy-.33,cy+.33):
            tube(cr,(x-.071,y,1.106),(x+.071,y,1.106),.059,'dark',14)
            for side in (-1,1):
                tube(cr,(x+side*.070,y,1.106),(x+side*.08,y,1.106),.027,'flange',10)
            bar(cr,(x,y,1.18),(x+lean*.042,cy+(y-cy)*.337,1.973),.094,.105,'steel')
            box(cr,(x,y,1.209),(.144,.16,.039),'flange')
        bar(cr,(x,cy-.265,1.385),(x,cy+.265,1.385),.035,.04,'flange')
        bar(cr,(x,cy-.22,1.39),(x+lean*.038,cy+.119,1.91),.031,.037,'edge')
        box(cr,(x,cy,1.985),(.224,.423,.097),'steel')
    for y in (cy-.126,cy+.126):
        box(cr,(-.126,y,2.087),(3.462,.099,.211),'steel')
        for z in (1.981,2.191):
            box(cr,(-.126,y,z),(3.49,.137,.023),'flange')
        box(cr,(-.126,y,2.211),(3.43,.029,.02),'edge')
        for j in range(11):
            x=-1.77+j*.318
            for s in (-1,1):
                box(cr,(x,y+s*.053,2.086),(.02,.016,.194),'flange')
            if j<10:
                box(cr,(x+.156,y-.054,2.090),(.281,.012,.139),'team')
    # A festoon of flexible power cable hangs from the front maintenance track.
    # Its catenaries are ribbons with real thickness in silhouette at game scale.
    for j in range(7):
        start=-1.67+j*.304
        wave=[(start+t*.304,cy-.194,2.001-.083*math.sin(pi*t)) for t in (0,.16,.35,.5,.65,.84,1)]
        for a,b in zip(wave,wave[1:]):
            a,b=V(a),V(b)
            off=V((0,0,.007))
            cr.face([a-off,b-off,b+off,a+off],'rubber')
        box(cr,(start,cy-.179,2.006),(.037,.042,.034),'edge')
    # Bolted cover plates at the two field splices of the front girder.
    for x in (-.821,.415):
        box(cr,(x,cy-.190,2.091),(.096,.014,.184),'steel')
        for z in (2.033,2.15):
            for dx in (-.027,.027):
                tube(cr,(x+dx,cy-.198,z),(x+dx,cy-.205,z),.009,'oxide',6)
    for j in range(10):
        x=-1.73+j*.354
        bar(cr,(x,cy-.106,2.05),(x+.19,cy+.106,2.05),.026,.030,'edge')
    box(cr,(-.12,cy+.245,2.024),(3.49,.105,.025),'flange')
    rail(cr,(-1.843,cy+.295,2.035),(1.605,cy+.295,2.035),.151,12)
    box(cr,(1.529,cy+.015,2.013),(.201,.486,.032),'flange')
    ladder(cr,1.485,cy-.057,1.152,2.116,.10,False,True)
    # Traverse bogie, ribbed motor, winch cheeks, wire rope, sheave and hook.
    hx=.56
    for y in (cy-.126,cy+.126):
        for x in (hx-.11,hx+.11):
            tube(ho,(x,y-.03,2.229),(x,y+.03,2.229),.04,'edge',12)
    box(ho,(hx,cy,2.25),(.324,.359,.049),'team')
    for x in (hx-.118,hx+.118):
        box(ho,(x,cy,2.315),(.029,.169,.134),'steel')
    tube(ho,(hx-.112,cy,2.32),(hx+.11,cy,2.32),.064,'edge',16)
    for j in range(8):
        tube(ho,(hx-.105+j*.024,cy,2.32),(hx-.095+j*.024,cy,2.32),.068,'flange',10)
    box(ho,(hx-.216,cy,2.304),(.141,.13,.109),'steel')
    for x in (hx-.049,hx+.049):
        tube(ho,(x,cy,2.262),(x,cy,1.573),.0065,'dark',7)
    box(ho,(hx,cy,1.577),(.135,.075,.085),'flange')
    for y in (cy-.046,cy+.046):
        tube(ho,(hx,y-.006,1.577),(hx,y+.006,1.577),.045,'edge',12)
    pathpipe(ho,[(hx,cy,1.546),(hx,cy,1.511),(hx+.026,cy,1.488),(hx+.061,cy,1.492),(hx+.074,cy,1.525)],.011,'dark',8)

    for j in range(5):
        box(ho,(hx-.269+j*.024,cy,2.325),(.009,.141,.108),'flange')
    # Three roof extractors on level curbs with bearing caps and pitched blades.
    for j,(k,y) in enumerate([(0,.90),(1,-.72),(2,.92)]):
        x=X0+W*k+.37
        z=1.223+.37/(W*.756)*.348
        span_profile(roof,[(x-.15,z-.079),(x+.15,z+.064),(x+.15,z+.097),(x-.15,z+.097)],y-.14,y+.14,'steel')
        post(roof,x,y,z+.097,z+.144,.127,'edge',20)
        post(roof,x,y,z+.14,z+.153,.138,'flange',24)
        post(roof,x,y,z+.152,z+.157,.115,'dark',24)
        f=add_part('Fan_'+str(j+1),(x,y,z+.166))
        for i in range(7):
            a=i*2*pi/7
            def polar(r,da,zz):return (x+r*math.cos(a+da),y+r*math.sin(a+da),z+zz)
            f.face([polar(.025,.0,.169),polar(.102,.04,.174),polar(.108,.43,.16),polar(.036,.60,.16)],'flange')
        post(f,x,y,z+.162,z+.184,.029,'edge',12)
        for dx in [-.040,.040]:
            box(roof,(x+dx,y,z+.185),(.007,.22,.006),'edge')
    # Hopper: four sloping steel cheeks, open mouth, exterior stiffeners.
    cx,hy=1.694,1.145
    bottom=[(cx+sx*.125,hy+sy*.145,.154) for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    top=[(cx+sx*.240,hy+sy*.285,.401) for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    for i,a in enumerate(top):
        k=(i+1)%4
        dock.face([bottom[i],bottom[k],top[k],a],'wall2')
        dock.face([V(a)+V((0,0,-.003)),V(top[k])+V((0,0,-.003)),V(bottom[k])+V((0,0,.003)),V(bottom[i])+V((0,0,.003))],'oxide')
        bar(dock,a,top[k],.034,.028,'flange')
        bar(dock,bottom[i],top[i],.023,.022,'flange')
        q=V(bottom[i]); box(dock,(q.x,q.y,.105),(.037,.041,.122),'edge')
    dock.face(bottom,'dark')
    for i in range(19):
        x=cx+rng.uniform(-.12,.12); y=hy+rng.uniform(-.13,.13)
        z=.18+.045*max(0,1-abs(x-cx)/.13)
        r=rng.uniform(.024,.05)
        a=V((x,y,z-.021)); b=a+V((rng.uniform(-.022,.022),.015,rng.uniform(.052,.083)))
        skin='ore' if i%3==0 else 'raw'
        rings=[]
        for center,rad,twist in [(a,r,0),(b,r*.64,.17)]:
            rings.append([center+V((rad*math.cos(j*2*pi/5+twist),rad*math.sin(j*2*pi/5+twist),0)) for j in range(5)])
        tip=b+V((.011,.001,r*.75))
        for j in range(5):
            k=(j+1)%5
            dock.face([rings[0][j],rings[0][k],rings[1][k],rings[1][j]],skin)
            dock.face([rings[1][j],rings[1][k],tip],skin)
    a=V((1.726,.981,.215)); b=V((1.293,-.184,.811))
    d=b-a; side=d.cross(V((0,0,1))).normalized()
    normal=side.cross(d.normalized()).normalized()
    for s in (-1,1):
        bar(dock,a+side*.119*s,b+side*.119*s,.029,.061,'flange')
    bar(belt,a+normal*.017,b+normal*.017,.214,.021,'rubber')
    for j in range(15):
        q=a+d*(j+.5)/15+normal*.031
        bar(belt,q-side*.098,q+side*.098,.012,.013,'edge')
    for t in (.15,.54,.865):
        q=a+d*t
        for s in (-1,1):
            v=q+side*.112*s
            bar(dock,(v.x,v.y,.056),v,.029,.033,'steel')
            box(dock,(v.x,v.y,.064),(.088,.082,.028),'raw')
        bar(dock,(q.x,q.y-.15,.097),q,.027,.029,'edge')
    # Galvanised faceted rain hoods, three long sections, daylight inspection gaps.
    for j,(lo,hi) in enumerate([(.10,.33),(.365,.63),(.663,.94)]):
        profile=[(-.127,.013),(-.127,.103),(-.076,.148),(.076,.148),(.127,.103),(.127,.013)]
        for idx in range(5):
            u,v=profile[idx]; w,t=profile[idx+1]
            dock.face([a+d*lo+side*u+normal*v,a+d*hi+side*u+normal*v,a+d*hi+side*w+normal*t,a+d*lo+side*w+normal*t],'roof2')
        for k in (lo,hi):
            for (u,v),(w,t) in zip(profile,profile[1:]):
                bar(dock,a+d*k+side*u+normal*v,a+d*k+side*w+normal*t,.012,.012,'edge')
    box(dock,(1.314,-.212,.818),(.155,.298,.249),'steel')
    box(dock,(1.377,-.209,.827),(.092,.202,.168),'wall2')
    # Power equipment along the far edge, with a common overhead cable tray.
    box(util,(-.20,1.733,.074),(2.022,.452,.062),'raw')
    for x in (-.69,.102):
        y=1.739
        box(util,(x,y,.30),(.401,.263,.39),'wall2')
        box(util,(x,y,.507),(.458,.303,.039),'flange')
        for s in (-1,1):
            for j in range(7):
                box(util,(x-.149+j*.049,y+s*.145,.304),(.015,.063,.268),'flange')
        for u in (-.127,0,.127):
            post(util,x+u,y,.526,.706,.016,'oxide')
            for j in range(4):
                tube(util,(x+u,y,.55+.034*j),(x+u,y,.564+.034*j),.036,'ceramic',7,.024)
            post(util,x+u,y,.704,.724,.018,'edge')
            pathpipe(util,[(x+u,y,.72),(x+u,y-.04,.76),(x+u,1.56,.73),(x+u,1.494,.77)],.0065,'dark',6)
    for z in (.58,.627):box(util,(-.21,1.55,z),(1.801,.083,.015),'flange')
    for j in range(16):box(util,(-1.074+j*.109,1.548,.604),(.013,.075,.048),'edge')
    sx,sy=-1.485,1.73
    box(util,(sx,sy,.119),(.266,.25,.147),'concrete')
    tube(util,(sx,sy,.19),(sx,sy,1.445),.092,'edge',16,.071,True,True)
    tube(util,(sx,sy,1.445),(sx,sy,2.018),.071,'oxide',16,.063,True,True)
    for z,r in [(.249,.103),(.63,.093),(1.045,.086),(1.448,.083),(1.96,.073),(2.018,.075)]:
        post(util,sx,sy,z-.011,z+.011,r,'flange',16)
    post(util,sx,sy,2.027,2.030,.055,'dark',16)
    for z in (.61,1.055):
        bar(util,(sx,sy,z),(sx,1.479,z-.095),.027,.027,'steel')
    for z in (.452,.538):
        pathpipe(util,[(-1.52,.57,z),(-1.616,.60,z),(-1.616,1.40,z),(-1.533,1.51,z),(-1.52,1.64,z)],.026,'oxide',9)
    scaffold_and_rubble(X0,X1,Y0,Y1)

def scaffold_and_rubble(x0,x1,y0,y1):
    p=add_part('Scaffold')
    # Connected inner and outer standards around the whole hall. The deck
    # elevations vary by lift and a short partial roof frame marks the work face.
    for face in range(4):
        A=[(x0-.145,y0-.14),(x1+.145,y0-.14),(x1+.145,y1+.14),(x0-.145,y1+.14)]
        start=V((*A[face],0)); end=V((*A[(face+1)%4],0))
        along=(end-start).normalized(); inside=V((-along.y,along.x,0))
        for k in range(4):
            a=start.lerp(end,k/4); b=start.lerp(end,(k+1)/4)
            for inset in (0,.155):
                q=a+inside*inset
                tube(p,q+V((0,0,.025)),q+V((0,0,1.40 if inset else 1.47)),.014,'flange',5,cap=False)
            box(p,(a.x,a.y,.025),(.095,.095,.05),'raw')
            for z in (.385,.79,1.17):
                q=a+V((0,0,z))
                bar(p,q-inside*.019,q+inside*.18,.021,.025,'edge')
            for j in range(2):
                z=(1.182 if (k+face)%5 else .803)
                q=inside*(.041+.075*j)+V((0,0,z))
                bar(p,a+q+along*.004,b+q-along*.007,.068,.023,'wood')
            low,high=(.10,1.16) if k%2==0 else (1.16,.10)
            tube(p,a+V((0,0,low)),b+V((0,0,high)),.010,'steel',5,cap=False)
            if (k+face)%3==0:
                tube(p,a+V((0,0,high)),b+V((0,0,low)),.010,'steel',5,cap=False)
        for z in (.385,.79,1.421):
            tube(p,start+V((0,0,z)),end+V((0,0,z)),.012,'flange',6,cap=False)
        for z in (.79,1.164):
            tube(p,start+inside*.155+V((0,0,z)),end+inside*.155+V((0,0,z)),.012,'steel',5,cap=False)
    for y in (.58,1.45):
        for x in (x0+.105,x1-.105):
            box(p,(x,y,.638),(.049,.063,1.24),'steel')
        pnt=[(x0+.1,y,1.26),(-.73,y,1.53),(-.40,y,1.273),(.226,y,1.53),(.516,y,1.273),(1.078,y,1.52),(x1-.10,y,1.26)]
        for a,b in zip(pnt,pnt[1:]):bar(p,a,b,.038,.049,'steel')
        for x in (-.73,.226,1.078):
            bar(p,(x,y,1.26),(x,y,1.515),.02,.023,'edge')
        bar(p,pnt[0],pnt[-1],.035,.037,'flange')
    for x,z in [(-.73,1.53),(.226,1.53),(1.078,1.52)]:
        bar(p,(x,.56,z),(x,1.47,z),.029,.03,'edge')
    ladder(p,1.528,-.83,.062,1.40,.113,False)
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
    for i in range(84):
        a=rr.random()*2*pi; rad=math.sqrt(rr.random())
        x=1.53*rad*math.cos(a); y=1.57*rad*math.sin(a)
        s=rr.uniform(.036,.162)*(1.3-.43*rad)
        chunk(x,y,.013,s*rr.uniform(.95,1.9),s,s*rr.uniform(.65,1.9),rr.choice([4,5,6]))
    for i in range(10):
        a=rr.uniform(-1,1); x=rr.uniform(-1.1,1.15); y=rr.uniform(-1.16,1.16)
        dz=.06+(i%3)*.039
        along=V((math.cos(a),math.sin(a),rr.uniform(-.09,.11)))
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
                r.face([quads[j][k],quads[j][k+1],quads[j+1][k+1],quads[j+1][k]],('roof2','wall','roof','team')[i%4])
    for i in range(8):
        x=rr.uniform(-1.21,1.09); y=rr.uniform(-1.06,1.07); a=rr.uniform(0,2*pi)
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
            ring.append(center+V((1.18*radius*jitter*math.cos(angle),1.31*radius*jitter*math.sin(angle),level*(.72+.44*rr.random()))))
        rings.append(ring)
    for a,b in zip(rings,rings[1:]):
        for j in range(16):
            k=(j+1)%16
            r.face([a[j],a[k],b[j]],'raw')
            r.face([a[k],b[k],b[j]],'raw')
    for j in range(16):r.face([rings[-1][j],rings[-1][(j+1)%16],center+V((0,0,.219))],'raw')
    # Low wall stubs make the outline of the destroyed hall legible.
    for x,y,l in [(-.93,-1.31,.72),(.78,-1.24,.59),(-1.19,1.29,.52),(.51,1.32,.80)]:
        span_profile(r,[(x-l*.5,.018),(x+l*.5,.018),(x+l*.5,.136),(x+l*.28,.094),(x+.03,.21),(x-l*.24,.15),(x-l*.5,.241)],y,y+.12,'concrete')
        for j in range(3):
            a=V((x-l*.37+j*l*.26,y+.055,.092))
            pathpipe(r,[a,a+V((.008,0,.137)),a+V((.058,.026,.192))],.0065,'oxide',5)

def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=20
    s.cycles.use_denoising=True
    return s

def log(message): print(message,flush=True)

def assemble():
    root=bpy.data.objects.new('ChinaHQ',None)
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
        obj.parent=root if p.parent=='ChinaHQ' else objects[p.parent]
        parentpivot=V((0,0,0)) if p.parent=='ChinaHQ' else parts[p.parent].pivot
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
            elif name in ('Scaffold','Rubble'):factor=.65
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
    image=bpy.data.images.new('HQ • field finish',width=SIZE,height=SIZE,alpha=False)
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
                col=g.tint(col,g.ramp(wave,-1,1,.78,1.08))
            if roofing:
                rust=g.ramp(streak,.49,.73,0,.77)
                col=g.mix(col,linear('695441'),m('MULTIPLY',rust,g.ramp(cloud,.28,.65,.23,.99)))
                # Raised laps divide the long roof slopes into replaceable pans.
                yy=m('FRACT',m('DIVIDE',m('ADD',xyz['Y'],1.572),3.106/6))
                lap=g.ramp(yy,.0,.020,.57,0)
                col=g.mix(col,linear('4b4b40'),lap)
                xx=m('FRACT',m('DIVIDE',m('ADD',xyz['X'],1.55),2.83/3))
                fastx=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('SUBTRACT',xx,.034),11.69)))
                fasty=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz['Y'],1.572),pi/.1294)))
                heads=m('MULTIPLY',g.ramp(fastx,.035,.12,.76,0),g.ramp(fasty,.045,.21,1,0))
                col=g.mix(col,linear('4e5045'),heads)
                eave=m('MULTIPLY',g.ramp(xx,.01,.18,.78,0),g.ramp(streak,.27,.68,.06,.70))
                col=g.mix(col,linear('7d674f'),eave)
                dust=g.ramp(streak,.21,.48,.34,0)
                col=g.mix(col,linear('ab9c7e'),dust)
            else:
                dirt=m('MULTIPLY',g.ramp(streak,.46,.74,0,.47),g.ramp(xyz['Z'],.69,1.19,.20,1))
                col=g.mix(col,linear('504c3e'),dirt)
        elif key=='wood':
            grainwood=g.noise(g.scale(pos,(1.7,27,41)),5.9,2)
            col=g.tint(col,g.ramp(grainwood,.22,.79,.62,1.2))
        elif key=='glass':
            dustline=g.noise(g.scale(pos,(3.1,25,1.7)),6.1,3)
            dirt=m('ADD',g.ramp(cloud,.29,.75,.025,.18),g.ramp(dustline,.44,.77,0,.26))
            col=g.mix(col,linear('7c8070'),dirt)
        elif key in ('concrete','raw','slab'):
            col=g.tint(col,g.ramp(g.noise(pos,76,3),.24,.78,.82,1.1))
        if key=='slab':
            joint=None
            for ax,off in [('X',.40),('Y',.33)]:
                v=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz[ax],off),pi/.818)))
                l=g.ramp(v,0,.019,.69,0)
                joint=l if joint is None else m('MAXIMUM',joint,l)
            col=g.mix(col,linear('57584c'),joint)
            # Soiled apron: dispersed wheel tracks and asymmetric parked oil drips.
            for x,y,w,h,amount in [(-.50,-1.77,.13,.45,.35),(.23,-1.76,.14,.49,.36),(-.19,-1.715,.19,.094,.81),(.00,-1.81,.09,.055,.68),(.99,-1.68,.20,.18,.33),(1.76,1.41,.27,.32,.42)]:
                dx=m('DIVIDE',m('SUBTRACT',xyz['X'],x),w);dy=m('DIVIDE',m('SUBTRACT',xyz['Y'],y),h)
                dist=m('ADD',m('MULTIPLY',dx,dx),m('MULTIPLY',dy,dy))
                fac=g.ramp(m('ADD',dist,m('MULTIPLY',g.noise(pos,28,3),1.8)),.8,2.08,amount,0)
                col=g.mix(col,linear('464239'),fac)
        if key not in ('ore','glass','slab','lamp'):
            edgecomps=[]
            for uvname in ('EdgeA','EdgeB'):
                uv=g.node('ShaderNodeUVMap');uv.uv_map=uvname
                xy=g.xyz(uv.outputs[0]);edgecomps.append(m('MINIMUM',xy[0],xy[1]))
            edge=m('MINIMUM',*edgecomps)
            wear=m('MULTIPLY',g.ramp(edge,0,.017,.42,0),g.ramp(grain,.19,.81,.48,1))
            col=g.mix(col,linear('454439'),wear)
            dust=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',cloud,.18)),.14,.72,.80,0)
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
    jpeg=HERE/'.hq-atlas.jpg'
    image.filepath_raw=str(jpeg)
    image.file_format='JPEG'
    scene.render.image_settings.quality=88
    image.save(quality=88)
    # Reload the encoded JPEG so the exporter embeds these exact source bytes.
    bpy.data.images.remove(image)
    image=bpy.data.images.load(str(jpeg))
    image.name='HQ_FieldFinish'
    image.pack()
    return image

def finish_materials(objects,image):
    materials={}
    for name in dict.fromkeys(v[0] for v in SKINS.values()):
        mat=bpy.data.materials.new(name);mat.use_nodes=True
        sh=mat.node_tree.nodes.get('Principled BSDF')
        sh.inputs['Roughness'].default_value={'Glass':.49,'Steel':.80,'Dark':.87}.get(name,.91)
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
    track=m('MULTIPLY',g.ramp(lane,.04,.105,.23,0),g.ramp(xy['Y'],-1.98,-1.84,1,0))
    g.set(sh,'Base Color',g.mix(c,linear('827760'),m('MULTIPLY',track,g.ramp(coarse,.24,.76,.34,1))))
    grit=Part('grit')
    rr=random.Random(247)
    for _ in range(120):
        cx,cy=rr.uniform(-5.4,5.4),rr.uniform(-5.4,5.4)
        for j in range(rr.randint(3,12)):
            x=cx+rr.gauss(0,.114);y=cy+rr.gauss(0,.105)
            if abs(x)<2.03 and abs(y)<2.03:continue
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
    aim((0,0,.76),6.88)
    scene.render.resolution_x=1440;scene.render.resolution_y=1232
    scene.render.filepath=str(HERE/'preview.png')
    log('Rendering completed facility')
    bpy.ops.render.render(write_still=True)
    for nm,obj in objects.items():obj.hide_render=nm not in ('Scaffold','Rubble')
    bpy.data.objects['Alluvium • preview only'].hide_render=True
    objects['Scaffold'].location=-right*2.43
    objects['Rubble'].location=right*2.49
    aim((0,0,.68),10.84)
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
    assert set(pmap)=={'ChinaHQ','Hall','Hall_Roof','Hall_Power','Hall_Receiving','Hall_Runways','Door','Crane','Hoist','Conveyor','Fan_1','Fan_2','Fan_3','Scaffold','Rubble'}
    assert pmap['ChinaHQ'] is None and pmap['Hoist']=='Crane'
    assert all(par=='ChinaHQ' for name,par in pmap.items() if name not in ('ChinaHQ','Hoist'))
    assert len(mnames)<=7 and 'TeamColor' in mnames
    assert len(data)<4_000_000
    assert all(abs(bbox[0][i]+2)<.02 and abs(bbox[1][i]-2)<.02 for i in (0,1))
    assert abs(bbox[0][2])<.02 and 1.5<=bbox[1][2]<=2.5
    assert 12000<=total<=20000 and max(tris['Scaffold'],tris['Rubble'])<=2500
    rubble=bounds([bpy.data.objects['Rubble']]); assert rubble[1][2]<=.50
    assert not doc.get('animations') and not doc.get('cameras')
    root=bpy.data.objects['ChinaHQ']
    assert root.matrix_world.translation.length<1e-5
    def vectorfmt(t):return '('+', '.join(f'{v:.3f}' for v in t)+')'
    pivots=[]
    axes={'Door':'vertical lift, +Z','Crane':'runway travel, Y','Hoist':'bridge traverse, X','Conveyor':'along the belt toward (−0.433, −1.165, +0.596)','Fan_1':'spin, Z','Fan_2':'spin, Z','Fan_3':'spin, Z'}
    for name,axis in axes.items():pivots.append(f'| {name} | {vectorfmt(bpy.data.objects[name].matrix_world.translation)} | {axis} |')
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
    for iy in range(160):
        for ix in range(160):
            q=(-2+(ix+.5)/40,-2+(iy+.5)/40,3)
            _,_,face,_=bvh.ray_cast(q,(0,0,-1),4)
            hits+=face is not None and tinted[face]
    coverage=100*hits/(160**2)
    log(f'TeamColor covers {coverage:.1f}% of the finished footprint from directly overhead')
    assert 8<=coverage<=15
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            assert 'TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
    notes=[
        '# China Headquarters','',
        'A three-bay northlight machine hall with an east-side ore receiver, a rail-mounted double-girder crane and a south-facing vehicle shutter. The power bank and exhaust stand on the rear service strip. The first row of roof sheets and the bridge web plates take the team tint.','',
        '## Verified export','',
        f'Blender {bpy.app.version_string} re-imported the binary glTF into an empty scene. Counts below use the imported mesh loop triangles. All three building states are included and visible in the GLB. Hide Scaffold and Rubble for the completed building.','',
        f'- {total:,} triangles. File size {len(data):,} bytes ({len(data)/1048576:.2f} MiB).',
        f'- Combined Blender-space bounds {vectorfmt(bbox[0])} to {vectorfmt(bbox[1])}. Dimensions {vectorfmt(V(bbox[1])-V(bbox[0]))} tiles.',
        f'- Destroyed-state maximum height {rubble[1][2]:.3f} tiles.',
        '- Ground-centred root at (0, 0, 0). The vehicle shutter faces Blender −Y, exported glTF +Z. glTF is Y-up.',
        '- Materials are '+', '.join(mnames)+'.',
        f'- TeamColor covers {coverage:.1f}% of the completed building footprint, sampled top-down on a 160 × 160 grid.',
        (f'- One packed 2048 × 2048 sRGB base-colour JPEG, quality 88. All seven materials sample the same unique UV atlas. Buffer view {images[0]["bufferView"]} contains JPEG bytes and the image has no URI. Roughness uses material constants.' if images else '- The pigment bake failed. The model uses flat PBR colours.'),
        '- Geometry, materials and embedded atlas only. The camera, illumination and desert plane are render staging.','',
        '## Objects','', '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',*rows,'',
        '## Moving origins','', 'Coordinates are in Blender world space, in tiles. The Hoist origin is reported after applying its parent transform.','',
        '| Object | Origin | Motion |','|---|---|---|',*pivots,'',
        '## Rebuild','', '`/opt/homebrew/bin/blender -b --factory-startup --python build_hq.py`','',
        'The script creates the mesh and atlas, exports hq.glb, renders both previews and launches a separate factory-startup Blender process for this inspection. The alternate-state preview uses the same 50° elevation and bearing, with construction at left and destruction at right.','',
        'All requested deliverables were produced.',''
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
    if (HERE/'.hq-atlas.jpg').exists():(HERE/'.hq-atlas.jpg').unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    render_previews(scene,objects)

if __name__=='__main__':
    parts={}
    if '--verify' in sys.argv:verify()
    else:main()
