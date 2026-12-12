"""China Vehicle Works. Blender 5.3.1
/opt/homebrew/bin/blender -b --factory-startup --python build.py

All modelling is in tiles, with -Y at the vehicle exit. The HQ palette,
construction primitives, UV packing, pigment bake and export pipeline have
been adapted for a two-bay fabrication shed and its alternate states."""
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
FILE = HERE / 'vehicle-works.glb'
SIZE = 2048
pi = math.pi
V = Vector

# The variant skins are baked into a single atlas. Only the six parent
# materials in this palette survive into the exported scene.
SKINS = {
    'wall': ('Paint', '777e6e'), 'wall2': ('Paint', '6c7364'),
    'roof': ('Roof', '85887c'), 'roof2': ('Roof', '7b8073'),
    'teamroof': ('TeamColor', '838580'), 'team': ('TeamColor', '787c77'),
    'steel': ('Steel', '51553e'), 'edge': ('Steel', '464941'),
    'flange': ('Steel', '696c55'), 'oxide': ('Steel', '695742'),
    'concrete': ('Concrete', 'a49c86'), 'slab': ('Concrete', '9a927d'),
    'raw': ('Concrete', '817e70'), 'dark': ('Dark', '383b34'),
    'rubber': ('Dark', '393a33'), 'glass': ('Dark', '3e5553'),
    'soot': ('Dark', '252723'), 'wood': ('Paint', '89785e'),
    'drum': ('Paint', '666c55'), 'door': ('Paint', '737767'),
    'lamp': ('Dark', '9b9c83'), 'plate': ('Steel', '575953'),
}

def linear(h):
    s = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in s)+(1,)

class Part:
    def __init__(self, name, pivot=(0,0,0), parent='ChinaVehicleWorks'):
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
        strip(p,q,q+V((0,0,height)),.012,.012,'flange')
    for h in (.5*height,height):
        q=V((0,0,h))
        bar(p,a+q,b+q,.013,.011,'flange')

def vent(p,x,y,z,w,h):
    box(p,(x,y,z),(w,.029,h),'edge')
    box(p,(x,y-.02,z),(w-.032,.017,h-.03),'dark')
    for j in range(5):
        box(p,(x,y-.034,z-h*.37+j*h*.179),(w-.045,.03,.012),'flange',Matrix.Rotation(-.25,3,'X'))
    for s in (-1,1): box(p,(x+s*w*.27,y-.046,z),(.009,.012,h-.03),'edge')

def lamp(p,x,y,z):
    pathpipe(p,[(x,y,z),(x,y-.035,z+.028),(x,y-.080,z+.028)],.009,'edge')
    tube(p,(x,y-.080,z-.002),(x,y-.080,z+.028),.045,'edge',8,.018)
    post(p,x,y-.080,z-.013,z-.002,.029,'lamp',8)

def drum(p,x,y,z,r=.056,h=.16):
    post(p,x,y,z,z+h,r,'drum',9)
    for k in (.32,.71,.96):
        post(p,x,y,z+h*k-.004,z+h*k+.004,r+.0045,'edge',8)
    post(p,x+r*.46,y,z+h,z+h+.006,.009,'steel',8)

def add_part(name,pivot=(0,0,0),parent='ChinaVehicleWorks'):
    p=Part(name,pivot,parent); parts[name]=p
    return p


# Two wide, symmetric bays. The door retracts into the double skin of the
# western bay. World coordinates are retained until local origins are assigned.
XL,XR = -1.252,.952
YF,YB = -.435,1.365
EAVE,PEAK = 1.174,1.486
ROOF_A,ROOF_B = -.492,1.418
BAYS=(-.712,.412)
RUN=.562
DX,DY=.318,-.396
CY=-.822
TRACK=1.392
BELT_A=V((1.113,-1.318,.167))
BELT_B=V((1.113,.515,.756))
UP=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))

def duct(p, points, r, skin='oxide', n=8):
    """Mitred sweep for pipe bends, hook stocks and wire ropes."""
    q=list(map(V,points))
    paths=[(b-a).normalized() for a,b in zip(q,q[1:])]
    ref=X if abs(paths[0].x)<.85 else Y
    u=ref.cross(paths[0]).normalized()
    prev=None
    for i,c in enumerate(q):
        axis=(paths[max(0,i-1)]+paths[min(i,len(paths)-1)]).normalized()
        v=axis.cross(u).normalized()
        u=v.cross(axis).normalized()
        ring=[c+r*(math.cos(j*2*pi/n)*u+math.sin(j*2*pi/n)*v) for j in range(n)]
        if prev:
            for j in range(n):
                p.face([prev[j-1],prev[j],ring[j],ring[j-1]],skin,True)
        else:p.face(ring[::-1],skin)
        prev=ring
    p.face(prev,skin)

def strip(p,a,b,w,h,skin='flange'):
    # Open ends on built-in steel sections that terminate in other members.
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    side=axis.cross(UP if abs(axis.z)<.98 else Y).normalized()
    v=axis.cross(side)
    ring=[side*s*w*.5+v*t*h*.5 for s,t in ((1,1),(-1,1),(-1,-1),(1,-1))]
    for j in range(4):
        p.face([a+ring[j-1],a+ring[j],b+ring[j],b+ring[j-1]],skin)

def build():
    hall=add_part('Hall')
    roof=add_part('Hall_Roof')
    yard=add_part('Hall_Apron')
    plant=add_part('Hall_Services')
    feeder=add_part('Hall_Feed')
    door=add_part('Door',(DX,DY,.044))
    crane=add_part('Crane',(0,CY,0))
    belt=add_part('Conveyor',BELT_A)
    shell(hall,door)
    roofing(roof)
    rolling_bridge(crane,yard)
    receiving(feeder,belt)
    utilities(plant)
    work_area(yard)
    construction()
    destruction()

def shell(h,d):
    box(h,(0,0,.02),(3,3,.04),'slab')
    # Side walls. The feed enters a hooded opening in the east cladding.
    for x,s in [(XL,-1),(XR,1)]:
        for a,b in ([(YF,.282),(.694,YB)] if s>0 else [(-.349,YB)]):
            box(h,(x-s*.025,(a+b)/2,.705),(.05,b-a,.928),'wall')
        if s>0:
            for z0,z1 in [(.24,.513),(.985,1.17)]:
                box(h,(x-.025,.488,(z0+z1)/2),(.05,.412,z1-z0),'wall2')
        box(h,(x-s*.018,.465 if s>0 else .508,.151),(.084,1.8 if s>0 else 1.714,.222),'concrete')
        box(h,(x,.465 if s>0 else .508,.271),(.064,1.82 if s>0 else 1.734,.023),'flange')
        for y in (-.304 if s<0 else -.416,-.069,.281,.693,1.041,1.345):
            box(h,(x,y,.715),(.078,.029,.902),'wall2')
            box(h,(x,y,.154),(.103,.042,.228),'raw')
        # Glazing only in the high band, with a short drip cap.
        for y in (-.24,.107,.865):
            box(h,(x+s*.009,y,1.015),(.023,.295,.139),'edge')
            box(h,(x+s*.023,y,1.014),(.01,.266,.10),'glass')
            box(h,(x+s*.034,y,1.086),(.075,.313,.015),'flange')
            for yy in (y-.045,y+.045):
                strip(h,(x+s*.03,yy,.958),(x+s*.03,yy,1.07),.012,.010)
    box(h,(-.15,YB-.021,.697),(2.16,.042,.934),'wall2')
    box(h,(-.15,YB-.012,.153),(2.19,.081,.226),'concrete')
    for x in (XL,-.712,-.15,.412,XR):
        box(h,(x,YB,.607),(.043,.053,1.132),'steel')
        box(h,(x,YB,.167),(.078,.092,.253),'raw')
    # Inside faces and beams remain in place when the opening is clear.
    for y in (-.272,.336,.939):
        for x in (XL+.091,XR-.091):
            box(h,(x,y,.601),(.075,.064,1.12),'edge')
        box(h,(-.15,y,1.135),(2.095,.073,.08),'steel')
    # A front pocket for the single sliding leaf with an exposed overhead track.
    left,right=DX-.536,DX+.536
    for a,b in ((XL,left),(right,XR)):
        box(h,((a+b)/2,YF-.037,.696),(b-a,.052,.931),'wall')
        box(h,((a+b)/2,YF-.054,.15),(b-a,.073,.22),'concrete')
        box(h,((a+b)/2,YF-.059,.268),(b-a,.051,.021),'steel')
    box(h,((left+XL)/2,-.305,.512),(left-XL,.04,.942),'wall2')
    box(h,(DX,YF-.016,1.038),(1.085,.076,.251),'wall2')
    for x in (XL+.022,-.733,left-.036,right+.034):
        box(h,(x,-.482,.591),(.046,.077,1.10),'steel')
        box(h,(x,-.489,.165),(.088,.097,.25),'raw')
    for x in (left-.032,right+.032):
        box(h,(x,-.492,.507),(.069,.093,.931),'edge')
        box(h,(x,-.541,.514),(.041,.019,.857),'flange')
        box(h,(x,-.493,.127),(.098,.109,.172),'concrete')
    box(h,(DX,-.418,.041),(1.084,.224,.004),'raw')
    box(h,(-.15,-.474,.98),(2.20,.157,.071),'edge')
    box(h,(-.15,-.547,.975),(2.23,.032,.044),'flange')
    box(h,(-.124,-.484,1.029),(2.211,.214,.025),'roof2',Matrix.Rotation(.09,3,'X'))
    for x in (-1.162,-.72,-.249,.308,.88):
        box(h,(x,-.506,1.001),(.032,.185,.049),'steel')
    for x in (-1.14,-.331,.87):lamp(h,x,-.516,.891)
    # Sliding leaf, stiffener channels, recessed vision ports and a lower kick plate.
    box(d,(DX,DY,.474),(1.099,.043,.86),'door')
    box(d,(DX,DY-.027,.121),(1.097,.016,.149),'wall2')
    for z in (.061,.199,.628,.769,.878):
        box(d,(DX,DY-.029,z),(1.098,.022,.022 if z!=.061 else .034),'edge' if z<.1 else 'flange')
    for j in range(6):
        x=DX+(j-2.5)*.213
        box(d,(x,DY-.030,.492),(.018,.021,.808),'edge')
        if j==5:continue
        box(d,(x+.1065,DY-.024,.698),(.173,.017,.098),'edge')
        box(d,(x+.1065,DY-.034,.698),(.147,.008,.072),'glass')
        if j in (0,4):
            box(d,(x+.1065,DY,.921),(.066,.033,.045),'steel')
    box(d,(DX+.468,DY-.033,.39),(.039,.019,.096),'dark')
    # Switchgear and an inset workshop window on the western bay.
    box(h,(-.739,-.474,.737),(.716,.056,.181),'edge')
    box(h,(-.739,-.509,.739),(.665,.016,.128),'glass')
    for j in range(5):box(h,(-1.072+j*.1665,-.524,.739),(.014,.027,.147),'flange')
    box(h,(-.739,-.533,.839),(.776,.13,.018),'steel',Matrix.Rotation(.09,3,'X'))
    for x in (-1.025,-.822):
        box(h,(x,-.518,.424),(.168,.108,.246),'wall2')
        box(h,(x,-.58,.435),(.149,.019,.199),'flange')
        for i in range(3):box(h,(x,-.593,.468+i*.019),(.114,.012,.009),'edge')
    for y in (YF-.006,YB-.01):
        box(h,(-.15,y,1.149),(2.25,.083,.05),'flange')
        for cx in BAYS:
            span_profile(h,[(cx-RUN,1.157),(cx+RUN,1.157),(cx+RUN,1.178),(cx,1.486),(cx-RUN,1.178)],y-.018,y+.018,'wall')
            if y<0:vent(h,cx,y-.023,1.299,.344,.141)

def roofing(p):
    a,b=ROOF_A,ROOF_B
    step=(b-a)/5
    for bay,cx in enumerate(BAYS):
        # Down-pitch, folded standing seams over smaller baked corrugations.
        for side in (-1,1):
            def slope(t,y,h=0):
                return V((cx+side*t*RUN,y,PEAK+t*(EAVE-PEAK)+h))
            l,r=sorted((cx,cx+side*RUN))
            zl,zr=(PEAK,EAVE) if side>0 else (EAVE,PEAK)
            for j in range(5):
                y=a+j*step
                skin='teamroof' if j==3 else ('roof2' if (j+bay*2+side)%5==0 else 'roof')
                span_profile(p,[(l,zl-.024),(r,zr-.024),(r,zr),(l,zl)],y,y+step,skin)
                for k in range(4):
                    yy=y+(k+.5)*step/4
                    A=slope(.019,yy,-.001)
                    B=slope(.982,yy,-.001)
                    if side<0:A,B=B,A
                    lip=Y*.006
                    fold=UP*.0085
                    p.face([A-lip,B-lip,B+fold,A+fold],skin)
                    p.face([A+fold,B+fold,B+lip,A+lip],skin)
                if j:
                    strip(p,slope(.012,y,.002),slope(.992,y,.002),.010,.007,'plate')
            for y in (a-.003,b+.003):
                bar(p,slope(-.013,y,-.009),slope(1.007,y,-.009),.036,.042,'flange')
                strip(p,slope(.012,y,.013),slope(.996,y,.013),.038,.006,'plate')
        for s in (-1,1):
            box(p,(cx+s*.021,(a+b)/2,PEAK+.001),(.056,b-a+.035,.016),'plate',Matrix.Rotation(s*.465,3,'Y'))
        # A square ventilator saddle straddles each ridge. Recessed rotor,
        # stiff guard and a dark annular well under the rolled edge.
        y=.217
        span_profile(p,[(cx-.176,1.371),(cx,1.465),(cx+.176,1.371),(cx+.176,1.505),(cx-.176,1.505)],y-.211,y+.211,'steel')
        box(p,(cx,y,1.514),(.397,.454,.028),'flange')
        for s in (-1,1):
            box(p,(cx+s*.179,y,1.45),(.013,.37,.075),'dark')
            for z in (1.425,1.45,1.475):
                box(p,(cx+s*.19,y,z),(.033,.38,.011),'plate')
        post(p,cx,y,1.528,1.545,.166,'soot',16)
        tube(p,(cx,y,1.54),(cx,y,1.581),.16,'edge',16,.169,False)
        for j in range(16):
            def pt(k,r,z):
                return (cx+r*math.cos(k*pi/8),y+r*math.sin(k*pi/8),z)
            p.face([pt(j,.169,1.581),pt(j+1,.169,1.581),pt(j+1,.148,1.581),pt(j,.148,1.581)],'flange')
            p.face([pt(j,.148,1.581),pt(j+1,.148,1.581),pt(j+1,.146,1.544),pt(j,.146,1.544)],'dark')
        for j in range(8):
            k=j*2
            p.face([pt(k,.019,1.562),pt(k+.38,.134,1.549),pt(k+1.68,.135,1.559),pt(k+.84,.025,1.569)],'plate')
        post(p,cx,y,1.545,1.592,.032,'steel',10)
        for j in (0,4):strip(p,pt(j,.162,1.584),pt(j+8,.162,1.584),.012,.012)
        # Short, capped ridge outlets behind the bank of tintable panels.
        box(p,(cx,1.204,1.506),(.195,.205,.09),'dark')
        box(p,(cx,1.204,1.56),(.261,.254,.027),'flange')
        for s in (-1,1):
            box(p,(cx+s*.093,1.204,1.576),(.015,.245,.009),'steel')
            for z in (1.485,1.516):
                box(p,(cx+s*.106,1.204,z),(.035,.224,.012),'plate')
    for x in (-1.274,-.15,.974):
        box(p,(x,.463,1.166),(.076,1.952,.046),'edge')
        box(p,(x,.463,1.189),(.045,1.943,.005),'soot')
        for s in (-1,1):box(p,(x+s*.034,.463,1.194),(.012,1.951,.021),'flange')
        # Rear drains run to the skirt, clear of the front door rail.
        duct(p,[(x,1.408,1.164),(x,1.428,1.106),(x,1.428,.275),(x,1.469,.189)],.017,'flange',6)
        for z in (.385,1.04):box(p,(x,1.403,z),(.054,.078,.017),'edge')

def rolling_bridge(c,h):
    cy=CY
    for s in (-1,1):
        x=TRACK*s
        # Ground-mounted rails and end stops are fixed meshes.
        box(h,(x,-.863,.053),(.134,1.247,.026),'raw')
        for j in range(10):
            box(h,(x,-1.445+j*.128,.072),(.115,.047,.013),'edge')
        box(h,(x,-.863,.087),(.026,1.248,.032),'edge')
        box(h,(x,-.863,.104),(.046,1.248,.014),'plate')
        for y in (-1.455,-.275):
            box(h,(x,y,.13),(.098,.044,.10),'steel')
        # Equalising trucks. The visible circular hubs flank the box sills.
        box(c,(x,cy,.236),(.111,.762,.091),'steel')
        box(c,(x,cy,.282),(.137,.732,.022),'flange')
        for t in (-1,1):
            y=cy+t*.272
            box(c,(x,y,.202),(.143,.224,.091),'edge')
            for off in (-.062,.062):
                tube(c,(x-.035,y+off,.164),(x+.035,y+off,.164),.053,'rubber',10)
                tube(c,(x+.071*s,y+off,.178),(x+.085*s,y+off,.178),.035,'flange',8)
            # Inclined, tapered portal leg with projecting edge flanges.
            A=V((x,y,.291)); B=V((x-s*.08,cy+t*.072,1.574))
            bar(c,A,B,.095,.112,'steel')
            for dy in (-1,1):
                q=Y*.057*dy
                bar(c,A+q,B+q,.139,.023,'flange')
            box(c,(x,y,.308),(.156,.161,.049),'steel')
            box(c,(x,y,.335),(.159,.165,.013),'plate')
            # A knee strut transfers bending into each end diaphragm.
            bar(c,(x-s*.05,cy+.127*t,1.158),(x-s*.368,cy+.102*t,1.632),.081,.079,'steel')
            bar(c,(x-s*.05,cy+.127*t-.042,1.155),(x-s*.366,cy+.102*t-.042,1.632),.016,.10,'flange')
        for z in (.556,1.149):
            w=.55-(z-.293)*.312
            box(c,(x-s*.062*(z-.293),cy,z),(.093,w,.055),'flange')
        bar(c,(x-s*.019,cy-.225,.573),(x-s*.055,cy+.129,1.136),.045,.046,'edge')
        box(c,(x-s*.08,cy,1.563),(.207,.389,.108),'steel')
        box(c,(x-s*.08,cy,1.612),(.241,.41,.029),'flange')
    # Access ladder on the outboard face of the right portal.
    for y in (cy-.062,cy+.062):
        bar(c,(1.479,y,.294),(1.397,y,1.636),.014,.014,'flange')
    for j in range(15):
        z=.356+j*.087
        x=1.479-.061*(z-.294)
        strip(c,(x,cy-.061,z),(x,cy+.061,z),.014,.013,'plate')
    # Paired hollow webs form one bridge, with an open rope slot between them.
    for s in (-1,1):
        y=cy+s*.104
        span_profile(c,[(-1.437,1.655),(-1.269,1.62),(1.269,1.62),(1.437,1.655),(1.437,1.838),(-1.437,1.838)],y-.06,y+.06,'steel')
        for z in (1.624,1.837):
            box(c,(0,y,z),(2.884,.151,.024),'flange')
        box(c,(0,y,1.86),(2.846,.033,.023),'plate')
        for x in (-1.394,1.394):
            box(c,(x,y,1.875),(.044,.083,.061),'edge')
        for i in range(9):
            x=-1.319+i*.32975
            strip(c,(x,y+s*.071,1.631),(x,y+s*.071,1.831),.021,.033,'flange')
            if i<8:
                box(c,(x+.1649,y+s*.061,1.728),(.289,.009,.154),'team')
    for x in (-1.336,-.98,.223,.937,1.336):
        strip(c,(x,cy-.049,1.727),(x,cy+.049,1.727),.08,.147,'edge')
    for x in (-.662,.657):
        box(c,(x,cy-.182,1.731),(.093,.015,.187),'steel')
        for dx in (-.027,.027):
            for z in (1.667,1.792):
                tube(c,(x+dx,cy-.19,z),(x+dx,cy-.201,z),.010,'oxide',6)
    box(c,(0,cy+.231,1.643),(2.862,.14,.03),'steel')
    rail(c,(-1.418,cy+.296,1.651),(1.418,cy+.296,1.651),.228,10)
    # Power drops on travelling hangers. The cable stops at the winch.
    hx=-.53
    for j in range(7):
        x=hx+j*.258
        box(c,(x,cy-.168,1.62),(.036,.052,.027),'edge')
        for k in range(6):
            def point(t):return V((x+t*.258,cy-.187,1.62-.103*math.sin(pi*t)))
            a=point(k/6);b=point((k+1)/6);v=.011*UP
            c.face([a,b,b+v,a+v],'rubber')
    # Traverse carriage, geared motor, spooled wire and a forged hook block.
    for x in (hx-.169,hx+.169):
        for y in (cy-.104,cy+.104):
            tube(c,(x,y-.026,1.901),(x,y+.026,1.901),.036,'dark',10)
        box(c,(x,cy,1.925),(.121,.36,.062),'steel')
    for y in (cy-.139,cy+.139):
        box(c,(hx,y,1.946),(.472,.051,.061),'flange')
    for x in (hx-.117,hx+.117):
        box(c,(x,cy,1.981),(.028,.179,.157),'steel')
    tube(c,(hx-.109,cy,1.996),(hx+.109,cy,1.996),.07,'edge',14)
    for j in range(8):
        x=hx-.096+.026*j
        tube(c,(x,cy,1.996),(x+.011,cy,1.996),.074,'plate',10,cap=False)
    box(c,(hx-.207,cy,2.007),(.157,.191,.113),'steel')
    for j in range(5):
        box(c,(hx-.266+j*.027,cy,2.011),(.011,.21,.121),'flange')
    box(c,(hx+.197,cy,2.003),(.121,.22,.113),'team')
    for i in range(4):
        box(c,(hx+.197,cy-.065+.042*i,2.061),(.081,.016,.009),'edge')
    for x in (hx-.056,hx+.056):
        tube(c,(x,cy,1.963),(x,cy,.959),.0075,'soot',6,cap=False)
    for y in (cy-.036,cy+.036):
        span_profile(c,[(hx-.049,.86),(hx+.049,.86),(hx+.089,.973),(hx+.063,1.027),(hx-.063,1.027),(hx-.089,.973)],y-.013,y+.013,'steel')
    tube(c,(hx,cy-.052,.955),(hx,cy+.052,.955),.055,'edge',12)
    tube(c,(hx,cy-.059,.955),(hx,cy+.059,.955),.024,'plate',8)
    post(c,hx,cy,.83,.888,.039,'flange')
    duct(c,[(hx,cy,.836),(hx,cy,.811),(hx-.033,cy,.774),(hx-.032,cy,.739),(hx+.001,cy,.715),(hx+.047,cy,.72),(hx+.075,cy,.747),(hx+.079,cy,.784)],.017,'edge',7)

def receiving(h,b):
    # An inclined belt ends inside the side-feed hood. Its upper roller is
    # parallel to the lower one. The return run, cleats and loads move together.
    a,end=BELT_A,BELT_B
    D=end-a
    L=D.length
    u=D.normalized()
    n=X.cross(u).normalized()
    R=Matrix((X,u,n)).transposed()
    def pt(f,x=0,v=0):return a+D*f+X*x+n*v
    def link(p,f,x,z,w,l,t,skin):
        box(p,pt(f,x,z),(w,l,t),skin,R)
    for f in (0,1):
        tube(h,pt(f,-.15),pt(f,.15),.035,'plate',12)
        tube(h,pt(f,-.172),pt(f,.172),.025,'edge',8)
    for s in (-1,1):
        x=.133*s
        for v in (.026,-.086):
            link(h,.5,x,v,.027,L+.09,.039,'flange' if v>0 else 'steel')
        for j in range(9):
            strip(h,pt(j/9,x,-.08 if j%2 else .027),pt((j+1)/9,x,.027 if j%2 else -.08),.016,.018,'edge')
        for f in (.047,.343,.664,.962):
            q=pt(f,x,-.075)
            strip(h,(q.x,q.y,.064),q,.043,.042,'steel')
            box(h,(q.x,q.y,.067),(.085,.124,.053),'raw')
            if f>.25:strip(h,(q.x,q.y,.14),pt(f-.091,x,-.079),.019,.026)
    for j in range(1,6):
        link(h,j/6,0,.008,.254,.045,.039,'plate')
    link(b,.5,0,.046,.234,L,.021,'rubber')
    link(b,.5,0,-.046,.217,L,.014,'rubber')
    for j in range(11):
        link(b,.032+j*.087,0,.063,.227,.017,.018,'edge')
    # Clipped-corner blanks with welded runners and two strings of track shoes.
    for f in (.161,.592):
        outline=[(-.101,-.107),(.101,-.107),(.101,.055),(.061,.117),(-.061,.117),(-.101,.055)]
        for level in (.091,.121):
            q=[pt(f,x,level-.014)+u*d for x,d in outline]
            r=[v+n*.027 for v in q]
            b.face(q[::-1],'edge');b.face(r,'plate')
            for i in range(6):b.face([q[i-1],q[i],r[i],r[i-1]],'edge')
        for s in (-1,1):link(b,f,.06*s,.144,.021,.167,.021,'edge')
    for f in (.375,.807):
        link(b,f,0,.088,.132,.284,.032,'soot')
        for j in range(5):
            t=f+(j-2)*.029
            link(b,t,0,.118,.193,.049,.042,'edge')
            link(b,t,0,.145,.155,.018,.018,'plate')
    box(h,(1.094,-1.405,.118),(.351,.118,.156),'concrete')
    box(h,(1.094,-1.405,.204),(.371,.129,.021),'plate')
    # Raised roller lips and the side-mounted reduction drive.
    for y in (-1.447,-1.402,-1.357):
        tube(h,(.952,y,.221),(1.238,y,.221),.015,'edge',8,cap=False)
    for x in (.943,1.247):
        box(h,(x,-1.394,.221),(.023,.152,.041),'steel')
    box(h,(1.287,.516,.594),(.087,.172,.128),'steel')
    tube(h,(1.302,.516,.594),(1.409,.516,.594),.068,'edge',10)
    for x in (1.346,1.374,1.402):
        tube(h,(x,.516,.594),(x+.011,.516,.594),.074,'flange',10,cap=False)
    # A lateral transfer hood joins the hall cutout.
    box(h,(1.112,.579,.73),(.358,.086,.432),'soot')
    box(h,(1.106,.473,.962),(.389,.39,.047),'steel')
    box(h,(1.106,.474,.994),(.427,.427,.024),'team')
    # A service hatch and bent lip protect the lateral transfer drive.
    box(h,(1.139,.465,1.011),(.262,.282,.012),'edge')
    box(h,(1.139,.465,1.019),(.236,.252,.013),'team')
    for yy in (.386,.541):
        box(h,(1.265,yy,1.027),(.042,.054,.019),'steel')
    box(h,(1.061,.464,1.034),(.018,.075,.021),'flange')
    box(h,(1.277,.478,.751),(.048,.371,.402),'wall2')
    box(h,(1.102,.313,.917),(.377,.055,.057),'flange')
    box(h,(1.31,.476,.763),(.024,.279,.184),'edge')
    for j in range(5):
        box(h,(1.332,.476,.704+j*.03),(.041,.248,.012),'flange')
    for y in (.328,.635):
        box(h,(1.263,y,.301),(.058,.049,.519),'steel')
    box(h,(1.12,.512,.529),(.359,.303,.064),'flange')

def utilities(p):
    # Narrow service stairs with an upper landing and a walk alongside the gutter.
    x=-1.373
    for s in (-1,1):
        dx=.079*s
        bar(p,(x+dx,-.354,.063),(x+dx,.921,1.151),.024,.053,'steel')
        strip(p,(x+dx,-.354,.27),(x+dx,.921,1.358),.012,.014)
        for j in range(5):
            q=V((x+dx,-.354+j*.31875,.068+j*.272))
            strip(p,q,q+UP*.205,.012,.012)
    for j in range(18):
        box(p,(x,-.32+.0708*j,.114+j*.0604),(.161,.082,.022),'plate')
    box(p,(x,1.14,1.15),(.2,.48,.042),'steel')
    rail(p,(-1.467,.91,1.169),(-1.467,1.374,1.169),.187,2)
    for y in (1.01,1.318):
        bar(p,(-1.249,y,.858),(-1.446,y,1.132),.029,.034,'steel')
    # Feed-side personnel access, with another exit under the landing.
    for s,y in [(1,.851),(-1,1.125)]:
        xx=XR if s>0 else XL
        box(p,(xx+s*.03,y,.335),(.064,.264,.47),'edge')
        box(p,(xx+s*.069,y,.332),(.021,.214,.434),'wall2')
        box(p,(xx+s*.082,y,.447),(.011,.141,.104),'glass')
        box(p,(xx+s*.09,y-.069,.281),(.019,.039,.016),'dark')
        box(p,(xx+s*.082,y,.592),(.18,.306,.027),'flange')
        for j in range(2):
            box(p,(xx+s*(.058+.076*j),y,.082-.017*j),(.122,.276,.084-.034*j),'concrete')
    # Free-standing extraction stack. The shell narrows above the uptake.
    sx,sy=1.225,1.227
    box(p,(sx,sy,.136),(.397,.376,.192),'concrete')
    box(p,(sx,sy,.252),(.302,.30,.051),'edge')
    for z0,z1,r0,r1,sk in [(.276,.54,.14,.122,'steel'),(.54,1.371,.122,.092,'edge'),
                           (1.371,1.859,.092,.082,'oxide'),(1.859,2.048,.082,.08,'soot')]:
        tube(p,(sx,sy,z0),(sx,sy,z1),r0,sk,16,r1,False,True)
    for z,r in ((.31,.15),(.545,.135),(.941,.12),(1.367,.107),(1.817,.094),(1.972,.092)):
        tube(p,(sx,sy,z-.013),(sx,sy,z+.013),r,'flange' if z<1.8 else 'edge',14,cap=True)
    # Rolled, blackened top and recessed flue throat.
    for i in range(16):
        def ring(j,r,z):return (sx+math.cos(j*pi/8)*r,sy+math.sin(j*pi/8)*r,z)
        p.face([ring(i,.08,2.048),ring(i+1,.08,2.048),ring(i+1,.063,2.048),ring(i,.063,2.048)],'edge')
        p.face([ring(i,.063,2.048),ring(i+1,.063,2.048),ring(i+1,.063,1.98),ring(i,.063,1.98)],'soot')

    tube(p,(.931,sy,.634),(sx,sy,.634),.096,'oxide',12)
    for y in (1.049,1.361):
        bar(p,(sx,sy,1.365),(.97,y,.798),.033,.044,'flange')
    for y in (.505,1.398):
        tube(p,(sx,sy,1.815),(.97,y,1.192),.0065,'edge',5,cap=False)
    # Water and air lines on the rear and right elevations.
    for x,z,sk in [(1.012,.285,'oxide'),(1.021,.352,'plate')]:
        duct(p,[(.944,-.118,z+.059),(x,-.118,z+.055),(x,-.101,z+.016),(x,-.073,z),(x,.357,z),(x,.429,z+.055),(x,.429,.544)],.021,sk,7)
        duct(p,[(-.919,1.346,z),(-.865,1.43,z),(.69,1.43,z),(.755,1.349,z)],.021,sk,6)
    for y in (-.055,.175):
        box(p,(.99,y,.319),(.104,.028,.131),'steel')

def work_area(h):
    # Slotted surface drain and sacrificial posts either side of the opening.
    for x in (-.305,.921):
        box(h,(x,-.682,.058),(.092,.097,.034),'raw')
        post(h,x,-.682,.071,.292,.029,'steel',8)
        post(h,x,-.682,.263,.282,.033,'flange',8)
    box(h,(-.314,-1.121,.042),(.063,.625,.006),'dark')
    for j in range(17):
        strip(h,(-.346,-1.409+j*.036,.047),(-.282,-1.409+j*.036,.047),.014,.009,'plate')
    # Section stock in a three-tier rack below the crane.
    for x in (-1.116,-.573):
        for y in (-1.317,-1.084):
            box(h,(x,y,.284),(.027,.026,.488),'flange')
            box(h,(x,y,.056),(.064,.06,.032),'edge')
        for z in (.106,.295,.463):
            box(h,(x,-1.201,z),(.046,.324,.038),'steel')
    for z in (.134,.152,.17,.323,.341):
        box(h,(-.843,-1.196,z),(.514,.217,.018),'plate' if z<.19 else 'edge')
    for y in (-1.263,-1.18,-1.107):
        box(h,(-.857,y,.506),(.713,.056,.053),'edge')
        box(h,(-.857,y,.536),(.713,.067,.011),'plate')
    # A wheeled arc set, two gas bottles, cart handle and a coiled lead.
    x,y=-.59,-.813
    box(h,(x,y,.106),(.256,.163,.037),'steel')
    for s in (-1,1):
        tube(h,(x-.075,y+s*.081,.083),(x-.075,y+s*.106,.083),.043,'rubber',9)
    box(h,(x+.036,y,.179),(.153,.138,.117),'drum')
    box(h,(x+.038,y-.074,.181),(.103,.013,.059),'edge')
    for yy in (y-.038,y+.038):
        post(h,x-.077,yy,.124,.35,.032,'oxide' if yy<y else 'edge',8)
        tube(h,(x-.077,yy,.348),(x-.077,yy,.384),.032,'steel',8,.013)
        post(h,x-.077,yy,.377,.403,.013,'plate',6)
    duct(h,[(x-.114,y-.069,.124),(x-.149,y-.069,.297),(x-.149,y+.069,.297),(x-.114,y+.069,.124)],.008,'flange',5)
    duct(h,[(x+.079,y-.071,.182),(x+.127,y-.099,.143),(x+.152,y-.088,.055),(x+.174,y-.024,.051),(x+.145,y+.018,.05),(x+.108,y-.009,.049),(x+.137,y-.065,.05)],.009,'rubber',5)
    drum(h,-1.115,-.782,.04,.076,.212)
    drum(h,-.936,-.811,.04,.075,.206)

def construction():
    p=add_part('Scaffold')
    box(p,(0,0,.017),(3,3,.034),'raw')
    def member(a,b,w=.022,h=.022,sk='flange'):
        strip(p,a,b,w,h,sk)
    # The two rows of standards share the end posts at the scaffold corners.
    corners=[(-1.436,-.596),(1.136,-.596),(1.136,1.46),(-1.436,1.46)]
    inner=[(-1.264,-.424),(.964,-.424),(.964,1.288),(-1.264,1.288)]
    for side in range(4):
        def endpts(k,ring):
            return V((*ring[k%4],.034))
        a,b=[endpts(k,corners) for k in (side,side+1)]
        c,d=[endpts(k,inner) for k in (side,side+1)]
        inside=UP.cross((b-a).normalized())
        for z in (.412,.866,1.298):
            member(a+UP*z,b+UP*z,.022,.024)
        member(c+UP*.863,d+UP*.863,.024,.021,'steel')
        for j in range(4):
            u=a.lerp(b,j/4);v=a.lerp(b,(j+1)/4);q=c.lerp(d,j/4)
            box(p,u+UP*.027,(.081,.077,.056),'concrete')
            member(u,u+UP*1.331,.028,.028)
            member(q,q+UP*1.14,.025,.025,'steel')
            for z in (.416,.862):
                member(u+UP*z,q+UP*z,.029,.023,'edge')
            za,zb=(.048,1.291) if j%2 else (1.291,.048)
            member(u+UP*za,v+UP*zb,.018,.018,'steel')
            if j==2:member(u+UP*zb,v+UP*za,.018,.018,'steel')
            for k in range(2):
                h=.438 if (side+j)%4==0 else .889
                off=UP*h+inside*(.047+.078*k)
                member(u+off,v+off,.071,.031,'wood')
    # Two trusses are up, with the purlins over the rear section fitted.
    for y in (.09,1.253):
        for x in (XL+.054,-.15,XR-.054):
            member((x,y,.034),(x,y,1.208),.061,.065,'steel')
        member((XL,y,1.182),(XR,y,1.182),.055,.068,'steel')
        for x in BAYS:
            for s in (-1,1):
                bar(p,(x+s*RUN,y,EAVE),(x,y,PEAK),.055,.052,'steel')
                member((x+s*.27,y,1.187),(x,y,1.471),.026,.027)
            member((x,y,1.178),(x,y,1.48))
    for x,z in ((XL,EAVE),(-.15,EAVE),(XR,EAVE),(-.712,PEAK),(.412,PEAK)):
        bar(p,(x,.072,z),(x,1.28,z),.04,.04,'flange')
    for x in (-1.185,-.915):
        box(p,(x,-1.029,.096),(.072,.504,.122),'wood')
    for j in range(4):
        box(p,(-1.051,-1.031,.179+.048*j),(.492,.498,.04),'wall2' if j%2 else 'plate')
    for s in (-1,1):
        box(p,(s*TRACK,-1.036,.062),(.071,.835,.056),'edge')
    # Rungs on the two front standards at the west corner.
    for j in range(12):
        member((-1.436,-.596, .114+.087*j),(-1.264,-.424, .114+.087*j),.014,.014,'plate')

def destruction():
    p=add_part('Rubble')
    rr=random.Random(4102)
    box(p,(0,0,.013),(3,3,.026),'raw')
    def stone(x,y,z,w,h):
        a=rr.random()*pi
        low=[];high=[]
        for j in range(5):
            t=a+j*2*pi/5+rr.uniform(-.14,.14)
            u=math.cos(t)*w*rr.uniform(.7,1.15)
            v=math.sin(t)*w*rr.uniform(.62,1)
            low.append((x+u,y+v,z))
            high.append((x+.78*u,y+.84*v,z+h*rr.uniform(.49,1)))
        for j in range(5):
            p.face([low[j-1],low[j],high[j],high[j-1]],'concrete' if j%3 else 'raw')
        p.face(high,'raw')
    # Low bank of dust and concrete, displaced forward into the apron.
    base=V((-.06,.104,.021))
    rings=[]
    for r,z in ((1,.004),(.71,.116),(.35,.198)):
        ring=[]
        for j in range(18):
            t=j*pi/9
            dr=r*rr.uniform(.89,1.09)
            ring.append(base+V((1.303*dr*math.cos(t),1.201*dr*math.sin(t),z*rr.uniform(.84,1.21))))
        rings.append(ring)
    for a,b in zip(rings,rings[1:]):
        for j in range(18):p.face([a[j-1],a[j],b[j],b[j-1]],'raw')
    p.face(rings[-1],'raw')
    for i in range(72):
        x=rr.uniform(-1.328,1.314);y=rr.uniform(-1.308,1.308)
        size=rr.uniform(.038,.144)
        height=max(.018,.2-.187*math.hypot(x,y))
        stone(x,y,height,size,size*rr.uniform(.68,1.72))
    # Broken grade beams with rusty reinforcing bars along the old wall line.
    for x,y,L in ((-.702,-.531,.804),(.557,1.225,.659),(-.811,1.253,.789),(.846,-.434,.287)):
        span_profile(p,[(x-L/2,.022),(x+L/2,.022),(x+L/2,.186),(x+.2*L,.147),(x,.291),(x-.19*L,.201),(x-L/2,.321)],y,y+.11,'concrete')
        for j in (-1,1):
            o=V((x+j*L*.334,y+.051,.119))
            strip(p,o,o+V((.063*j,-.049,.249)),.012,.015,'oxide')
    for x,y,lean in [(-1.143,1.098,.155),(.938,-.323,-.095),(-1.208,-.448,.058)]:
        box(p,(x,y,.082),(.163,.145,.125),'concrete')
        q=V((x,y,.135))
        bar(p,q,q+V((lean,lean*.385,.231)),.058,.067,'steel')
        bar(p,q+V((lean,lean*.385,.231)),q+V((lean*1.53,lean*.734,.273)),.059,.066,'oxide')
    # Crumpled sheets with ragged ends and physical corrugations.
    for i,(x,y,z,a,l,w) in enumerate([
        (-.812,.57,.107,.33,.987,.57),(.477,.687,.156,-.76,1.019,.527),
        (.364,-.16,.20,.245,1.193,.58),(-.393,-.286,.164,-.65,.956,.486),
        (-.606,-.956,.065,.184,.953,.485),(.687,-.849,.079,-.35,.881,.437),
        (-.21,.77,.165,1.21,.887,.572),(.973,.102,.073,.79,.736,.42),
        (-.41,.149,.211,-.228,1.033,.554)]):
        u=V((math.cos(a),math.sin(a),0));v=UP.cross(u)
        for j in range(11):
            t=j/10
            q=V((x,y,z))+v*w*(t-.5)+UP*(.026*(j%2))
            row=[q+u*(-l*.5+rr.uniform(-.077,.07))+UP*(.157*t*t),q+u*.044+UP*(.217-t*.096),q+u*(l*.5+rr.uniform(-.07,.052))+UP*(.058-.061*t)]
            if j:
                for k in range(2):
                    p.face([prev[k],prev[k+1],row[k+1],row[k]],('wall','roof2','wall2','roof')[i%4])
            prev=row
    # The broken bridge rests in two sections across the tyre lanes.
    for j,(a,b) in enumerate([((-1.27,-1.205,.13),(-.175,-.873,.285)),((-.11,-.865,.222),(1.254,-1.302,.112)),
                              ((-.884,.925,.166),(.675,-.59,.362)),((-.848,-.651,.235),(.017,.886,.383)),
                              ((-1.273,-.617,.109),(-.887,.571,.302)),((.15,.623,.284),(1.159,.064,.142))]):
        a,b=V(a),V(b)
        w,h=(.154,.154) if j<2 else (.075,.082)
        bar(p,a,b,.034 if j>1 else .097,h,'edge')
        for s in (-1,1):
            off=s*UP*h*.5
            bar(p,a+off,b+off,w,.019,'flange' if j!=3 else 'oxide')
    tube(p,(1.125,1.213,.133),(.15,.41,.321),.113,'edge',10,.081)
    tube(p,(.167,.423,.319),(-.162,.129,.334),.084,'oxide',10,.082)

def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=20
    s.cycles.use_denoising=True
    return s

def log(message): print(message,flush=True)

def assemble():
    root=bpy.data.objects.new('ChinaVehicleWorks',None)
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
        obj.parent=root if p.parent=='ChinaVehicleWorks' else objects[p.parent]
        parentpivot=V((0,0,0)) if p.parent=='ChinaVehicleWorks' else parts[p.parent].pivot
        obj.location=p.pivot-parentpivot
        objects[name]=obj
        local=list(dict.fromkeys(p.skins))
        for k in local:me.materials.append(mats[k])
        dust=me.attributes.new('Dust exposure','FLOAT','FACE')
        fallout={'Rubble':.32,'Scaffold':.53,'Conveyor':.19,'Crane':.76,'Hall_Apron':.72,'Hall_Feed':.81}
        dust.data.foreach_set('value',[fallout.get(name,1.0)]*len(me.polygons))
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
            elif p.skins[i]=='slab' and n.z>.9:factor=1.75
            elif p.skins[i] in ('wall','wall2','roof','roof2','teamroof','glass','team','door') and min(w,h)>.06 and name!='Rubble':factor=2.6
            elif name in ('Scaffold','Rubble'):factor=.65
            elif min(w,h)<.029:factor=.74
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
    image=bpy.data.images.new('Vehicle Works • field finish',width=SIZE,height=SIZE,alpha=False)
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
            wave=m('COSINE',m('MULTIPLY',lateral,2*pi/((ROOF_B-ROOF_A)/60 if roofing else .036)))
            col=g.tint(col,g.ramp(wave,-1,1,.68,1.09))
            if roofing:
                rust=g.ramp(streak,.47,.71,0,.79)
                col=g.mix(col,linear('695441'),m('MULTIPLY',rust,g.ramp(cloud,.28,.65,.23,.99)))
                # Raised laps divide the long roof slopes into replaceable pans.
                phase=m('DIVIDE',m('SUBTRACT',xyz['Y'],ROOF_A),(ROOF_B-ROOF_A)/5)
                lap=g.ramp(m('FRACT',phase),.0,.034,.72,0)
                col=g.mix(col,linear('46473e'),lap)
                xx=m('FRACT',m('ADD',1,m('DIVIDE',m('ADD',xyz['X'],1.274),RUN*2)))
                dist=m('MINIMUM',xx,m('SUBTRACT',1,xx))
                fastx=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('SUBTRACT',dist,.052),15.75)))
                fasty=m('ABSOLUTE',m('SINE',m('MULTIPLY',phase,4*pi)))
                heads=m('MULTIPLY',g.ramp(fastx,.033,.135,.80,0),g.ramp(fasty,.070,.30,1,0))
                col=g.mix(col,linear('424338'),heads)
                # Both pitches drain to the common valley. Add a fine layer of
                # windblown ochre, then progressively darker runnels and silt.
                col=g.mix(col,linear('a79472'),g.ramp(streak,.225,.50,.42,.01))
                low=g.ramp(dist,.021,.224,1,0)
                dust=m('MULTIPLY',low,g.ramp(cloud,.26,.68,.08,.52))
                col=g.mix(col,linear('a18a69'),dust)
                valley=m('ABSOLUTE',m('ADD',xyz['X'],.15))
                dirty=m('MULTIPLY',g.ramp(streak,.31,.68,.38,1.16),
                    m('ADD',g.ramp(valley,.035,.327,.61,0),g.ramp(dist,.022,.179,.58,0)))
                col=g.mix(col,linear('493c2c'),m('MINIMUM',dirty,.88))
                runoff=m('MULTIPLY',g.ramp(streak,.39,.71,.25,.97),
                    g.ramp(m('ABSOLUTE',m('SUBTRACT',xyz['Y'],.217)),.145,.274,.32,0))
                col=g.mix(col,linear('514a3d'),runoff)
                # Patchy fallout on steel sheets downwind of the stack.
                drift=m('MULTIPLY',g.ramp(xyz['X'],.461,1.06,0,.78),g.ramp(xyz['Y'],.63,1.19,0,1))
                col=g.mix(col,linear('3b392f'),m('MULTIPLY',drift,g.ramp(cloud,.24,.73,.06,.98)))
                col=g.tint(col,g.ramp(cloud,.26,.7,.82,1.015))
            else:
                dirt=m('MULTIPLY',g.ramp(streak,.42,.766,0,.68),g.ramp(xyz['Z'],.46,1.184,.16,1))
                col=g.mix(col,linear('4f4939'),dirt)
                # Fanned runoff from the clerestories and the gable grilles.
                smudge=g.ramp(m('ABSOLUTE',m('SUBTRACT',xyz['Z'],1.128)),.011,.30,.48,0)
                col=g.mix(col,linear('403d32'),m('MULTIPLY',smudge,g.ramp(streak,.24,.67,.12,.97)))
        elif key=='oxide':
            f=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',.24,cloud)),1.72,1.971,0,.91)
            col=g.mix(col,linear('2c2b24'),f)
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
            for ax,off in [('X',.345),('Y',.22)]:
                v=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',xyz[ax],off),pi/.632)))
                l=g.ramp(v,0,.037,.73,0)
                joint=l if joint is None else m('MAXIMUM',joint,l)
            col=g.mix(col,linear('57584c'),joint)
            # Paired paths, tire shoulders and broken tread contacts.
            x,y=xyz['X'],xyz['Y']
            lane=m('ABSOLUTE',m('SUBTRACT',x,DX))
            offset=m('ABSOLUTE',m('SUBTRACT',lane,.337))
            fleck=g.noise(pos,37,3)
            width=m('ADD',offset,m('MULTIPLY',fleck,.042))
            dirt=g.ramp(width,.038,.141,.48,.0)
            tread=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('ADD',y,m('MULTIPLY',offset,.37)),pi/.074)))
            contact=m('MULTIPLY',g.ramp(width,.072,.109,.43,.0),g.ramp(tread,.25,.71,1,0))
            tire=m('MULTIPLY',m('ADD',dirt,contact),g.ramp(y,-.51,.25,1,.025))
            col=g.mix(col,linear('423e35'),m('MULTIPLY',tire,g.ramp(fleck,.22,.77,.52,1)))
            # Old, dispersed oil, fresher puddles and drips.
            for x,y,w,h,amount in [(.299,-.73,.198,.133,.87),(.239,-.768,.089,.053,.99),(.422,-.657,.091,.084,.73),
                                (.375,-.89,.046,.052,.96),(.33,-1.107,.104,.052,.72),(.293,-1.179,.049,.027,.91),
                                (-.78,-.89,.273,.227,.61),(1.11,-1.177,.16,.28,.51),(-.18,-.499,.147,.145,.57)]:
                dx=m('DIVIDE',m('SUBTRACT',xyz['X'],x),w);dy=m('DIVIDE',m('SUBTRACT',xyz['Y'],y),h)
                dist=m('ADD',m('MULTIPLY',dx,dx),m('MULTIPLY',dy,dy))
                fac=g.ramp(m('ADD',dist,m('MULTIPLY',fleck,1.87)),.8,2.08,amount,0)
                col=g.mix(col,linear('322f29'),fac)
        if key not in ('glass','slab','lamp','soot'):
            edgecomps=[]
            for uvname in ('EdgeA','EdgeB'):
                uv=g.node('ShaderNodeUVMap');uv.uv_map=uvname
                xy=g.xyz(uv.outputs[0]);edgecomps.append(m('MINIMUM',xy[0],xy[1]))
            edge=m('MINIMUM',*edgecomps)
            wear=m('MULTIPLY',g.ramp(edge,0,.017,.42,0),g.ramp(grain,.19,.81,.48,1))
            col=g.mix(col,linear('3f3c32'),wear)
            dust=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',cloud,.18)),.16,.79,.83,0)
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
    jpeg=HERE/'VehicleWorks_FieldFinish.jpg'
    image.filepath_raw=str(jpeg)
    image.file_format='JPEG'
    scene.render.image_settings.quality=88
    image.save(quality=88)
    # Reload the encoded JPEG so the exporter embeds these exact source bytes.
    bpy.data.images.remove(image)
    image=bpy.data.images.load(str(jpeg))
    image.name='VehicleWorks_FieldFinish'
    image.pack()
    return image

def finish_materials(objects,image):
    materials={}
    for name in dict.fromkeys(v[0] for v in SKINS.values()):
        mat=bpy.data.materials.new(name)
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
    lane=m('ABSOLUTE',m('SUBTRACT',m('ABSOLUTE',m('ADD',xy['X'],-DX)),.337))
    track=m('MULTIPLY',g.ramp(lane,.04,.105,.23,0),g.ramp(xy['Y'],-1.57,-1.436,1,0))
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
    scene.render.engine='CYCLES'
    scene.cycles.samples=24
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.world=bpy.data.worlds.new('Desert sky')
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.79,.85,1,1);bg.inputs['Strength'].default_value=.585
    bpy.ops.object.light_add(type='SUN',location=(-4,-5,8))
    sun=bpy.context.object;sun.name='Noon • preview only'
    sun.rotation_euler=V((-.295,.62,-1)).to_track_quat('-Z','Y').to_euler()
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
    aim((0,0,.64),5.07)
    scene.render.resolution_x=1440;scene.render.resolution_y=1344
    scene.render.filepath=str(HERE/'preview.png')
    log('Rendering completed facility')
    bpy.ops.render.render(write_still=True)
    for nm,obj in objects.items():obj.hide_render=nm not in ('Scaffold','Rubble')
    bpy.data.objects['Alluvium • preview only'].hide_render=True
    objects['Scaffold'].location=-right*2.235
    objects['Rubble'].location=right*2.235
    aim((0,0,.522),9.56)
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

def share_atlas(path):
    """Fold Blender's per-material references into a single glTF texture.

    The one JPEG is already embedded. Preserve the whole BIN chunk, including
    its original header, byte offsets and padding, when rewriting the JSON.
    """
    doc,data,blob=inspect_glb(path)
    refs=doc.get('textures',[])
    if len(refs)<2:
        return
    assert all(r==refs[0] for r in refs) and refs[0]['source']==0
    for material in doc['materials']:
        material['pbrMetallicRoughness']['baseColorTexture']['index']=0
    doc['textures']=refs[:1]
    encoded=json.dumps(doc,separators=(',',':'),ensure_ascii=False).encode('utf-8')
    encoded+=b' '*(-len(encoded)%4)
    binary=data[blob-8:]
    head=struct.pack('<4sIIII',b'glTF',2,20+len(encoded)+len(binary),len(encoded),0x4e4f534a)
    path.write_bytes(head+encoded+binary)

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
    expected={'ChinaVehicleWorks','Hall','Hall_Roof','Hall_Services','Hall_Apron','Hall_Feed',
              'Door','Crane','Conveyor','Scaffold','Rubble'}
    assert set(pmap)==expected
    root=bpy.data.objects['ChinaVehicleWorks']
    assert pmap[root.name] is None and root.type=='EMPTY'
    assert all(parent==root.name for name,parent in pmap.items() if name!=root.name)
    assert len(mnames)<=6 and 'TeamColor' in mnames
    assert set(mnames)<={'Roof','TeamColor','Paint','Steel','Concrete','Dark','Glass'}
    assert len(data)<5_000_000
    assert 8000<=total<=16000 and max(tris['Scaffold'],tris['Rubble'])<=2000
    assert not doc.get('animations') and not doc.get('cameras')
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert root.matrix_world.translation.length<1e-5
    finished=[o for o in meshes if o.name not in ('Scaffold','Rubble')]
    rubble=bounds([bpy.data.objects['Rubble']])
    scaffold=bounds([bpy.data.objects['Scaffold']])
    assert rubble[1][2]<=.50 and 1.5<=bbox[1][2]<=2.10
    for bb in (bbox, bounds(finished), rubble, scaffold):
        for i in (0,1):
            assert abs(bb[0][i]+1.5)<.0001 and abs(bb[1][i]-1.5)<.0001
        assert abs(bb[0][2])<.0001
    def vectorfmt(t):return '('+', '.join(f'{v:.4f}' for v in t)+')'
    pivots=[]
    axes={'Door':((DX,DY,.044),'Slides left along −X into the west pocket'),
          'Crane':((0,CY,0),'Travels on fixed ground rails along Y'),
          'Conveyor':(BELT_A,'Runs up the incline toward '+vectorfmt(BELT_B))}
    nodes={n['name']:n for n in doc['nodes']}
    for name,(pivot,motion) in axes.items():
        t=bpy.data.objects[name].matrix_world.translation
        assert (t-V(pivot)).length<.0001
        export_t=V(nodes[name]['translation'])
        assert (export_t-V((t.x,t.z,-t.y))).length<.0001
        pivots.append(f'| {name} | {vectorfmt(t)} | {vectorfmt(export_t)} | {motion} |')
    log('Moving origins in Blender and glTF coordinates\n'+'\n'.join(pivots))
    images=doc.get('images',[])
    for img in images:
        assert 'bufferView' in img and 'uri' not in img and img['mimeType']=='image/jpeg'
        bv=doc['bufferViews'][img['bufferView']];offset=blob+bv.get('byteOffset',0)
        assert data[offset:offset+2]==b'\xff\xd8'
        log(f"Image {img['name']} is JPEG in bufferView {img['bufferView']}; uri absent")
    assert len(images)<=1
    if images:
        assert any(tuple(image.size)==(2048,2048) for image in bpy.data.images)
        assert len(doc['textures'])==1 and doc['textures'][0]['source']==0
        assert all(m['pbrMetallicRoughness']['baseColorTexture']['index']==0 for m in doc['materials'])
    # Measure top-down tint coverage with the alternate states switched off.
    coords=[];triangles=[];tinted=[]
    for ob in meshes:
        if ob.name in ('Scaffold','Rubble'):continue
        offset=len(coords);coords.extend(ob.matrix_world @ v.co for v in ob.data.vertices)
        for tri in ob.data.loop_triangles:
            triangles.append(tuple(offset+i for i in tri.vertices))
            tinted.append(ob.data.materials[tri.material_index].name=='TeamColor')
    # Check the closed, intermediate and open positions against the actual
    # imported triangles. Exclude just the horizontal wheel-to-rail contacts.
    def collision_mesh(group,offset,skip_track=False):
        vv=[];ff=[]
        for o in group:
            first=len(vv)
            vv.extend(o.matrix_world @ v.co+offset for v in o.data.vertices)
            for t in o.data.loop_triangles:
                ids=tuple(first+i for i in t.vertices)
                if skip_track and o.name=='Hall_Apron' and max(vv[i].z for i in ids)<.1111:
                    continue
                ff.append(ids)
        return BVHTree.FromPolygons(vv,ff,all_triangles=True)
    for name,motion in [('Door',(-1.089,0,0)),('Crane',(0,-.21,0)),('Conveyor',(0,0,0))]:
        fixed=collision_mesh([o for o in finished if o.name!=name],V((0,0,0)),name=='Crane')
        count=24 if name!='Conveyor' else 0
        for k in range(count+1):
            delta=V(motion)*k/max(1,count)
            moving=collision_mesh([bpy.data.objects[name]],delta)
            assert not fixed.overlap(moving), (name,delta,'travel interference')
        log(f'{name} passed clearance check at {count+1} position(s)')
    bvh=BVHTree.FromPolygons(coords,triangles,all_triangles=True)
    hits=0
    for iy in range(240):
        for ix in range(240):
            q=(-1.5+(ix+.5)/80,-1.5+(iy+.5)/80,3)
            _,_,face,_=bvh.ray_cast(q,(0,0,-1),4)
            hits+=face is not None and tinted[face]
    coverage=100*hits/(240**2)
    log(f'TeamColor covers {coverage:.1f}% of the finished footprint from directly overhead')
    assert 8<=coverage<=12
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            assert 'TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
    notes=[
        '# China Vehicle Works','',
        'Two equal gables cover the assembly hall. A single door slides behind the workshop front on the left. The gantry spans the concrete apron and the conveyor feeds the covered side intake on the right.','',
        '## Verified export','',
        f'Blender {bpy.app.version_string} re-imported `vehicle-works.glb` in a fresh factory scene. The triangle counts below come from the imported meshes.','',
        f'- {total:,} triangles overall, {total-tris["Scaffold"]-tris["Rubble"]:,} with both alternate states hidden.',
        f'- File size {len(data):,} bytes ({len(data)/1048576:.2f} MiB).',
        f'- Combined bounds in Blender are {vectorfmt(bbox[0])} to {vectorfmt(bbox[1])} tiles. Dimensions are {vectorfmt(V(bbox[1])-V(bbox[0]))}.',
        f'- The finished building and each alternate state occupy 3 × 3 tiles. Scaffold is {scaffold[1][2]:.3f} high and Rubble is {rubble[1][2]:.3f} high.',
        '- The root is at ground centre (0, 0, 0). The exit faces Blender −Y and glTF +Z. glTF uses Y up.',
        '- Materials are '+', '.join(mnames)+'. The Dark material includes the dusty panes and lamps.',
        f'- TeamColor covers {coverage:.2f}% of the finished footprint in a 240 × 240 vertical ray test. It covers a row of roof sheets on both gables, the bridge web panels, a trolley cover and the side-feed hood.',
        (f'- One shared 2048 × 2048 sRGB base-colour JPEG at quality 88. The image is embedded in buffer view {images[0]["bufferView"]} with no URI. Each primitive uses the same UV atlas. Roughness is constant per material.' if images else '- The pigment bake failed. The model uses flat PBR colours.'),
        '- No animation, lights or cameras are included. All objects are exported visible. Hide Scaffold and Rubble for play. Display either alternate object alone for that state.','',
        '## Imported objects','', '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',*rows,'',
        '## Moving parts','', 'Pivots are in tiles relative to the root. Motion directions in the final column use Blender axes. The door origin is at its bottom centre, the gantry origin is on the ground between the rails and the belt origin is on the lower roller.','',
        '| Object | Blender XYZ | glTF XYZ | Motion |','|---|---|---|---|',*pivots,'',
        'From the exported pose, translate the door by −1.089 along X to open it. The gantry can move 0.210 tiles toward the apron edge (Blender −Y, glTF +Z). The verifier samples 25 positions for each movement, ignoring wheel contact with the fixed rails. It checks the conveyor in its resting pose.','',
        '## Rebuild','',
        '`/opt/homebrew/bin/blender -b --factory-startup --python build.py`','',
        'The script builds from an empty scene, bakes and embeds the shared texture, exports the GLB, launches a second Blender for verification and renders the previews at 50° elevation. The construction state is on the left and the destroyed state is on the right.','',
        '## Limitations','',
        ('No required features were omitted. Roughness uses material values, so there is no separate roughness image.' if images else 'The base-colour bake was unavailable. No roughness map is included.'),''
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
    share_atlas(FILE)
    if (HERE/'VehicleWorks_FieldFinish.jpg').exists():(HERE/'VehicleWorks_FieldFinish.jpg').unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    render_previews(scene,objects)

if __name__=='__main__':
    parts={}
    if '--verify' in sys.argv:verify()
    else:main()
