"""China Swarm Launcher | /opt/homebrew/bin/blender -b --factory-startup --python build.py"""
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
FILE = HERE / 'swarm-launcher.glb'
SIZE = 2048
parts = {}
pi = math.pi
V = Vector

# The variant skins are baked into a single atlas. Only the six parent
# materials in this palette survive into the exported scene.
SKINS = {
    'wall': ('Paint', '777e6e'), 'wall2': ('Paint', '6c7364'),
    'roof': ('Roof', '858878'), 'roof2': ('Roof', '7b7e71'),
    'teamroof': ('TeamColor', '81837e'), 'team': ('TeamColor', '787c77'),
    'steel': ('Steel', '51553e'), 'edge': ('Steel', '464941'),
    'flange': ('Steel', '696c55'), 'oxide': ('Steel', '695742'),
    'concrete': ('Concrete', 'a49c86'), 'slab': ('Concrete', '9a927d'),
    'raw': ('Concrete', '817e70'), 'dark': ('Dark', '383b34'),
    'rubber': ('Dark', '393a33'), 'glass': ('Dark', '3e5553'),
    'wood': ('Paint', '89785e'),
    'drum': ('Paint', '666c55'), 'door': ('Paint', '737767'),
    'bridge': ('TeamColor','797c75'),
    'plate': ('Paint', '767b68'), 'lid': ('Paint','858972'),
    'rim': ('Steel', '63654e'), 'recess': ('Dark','252821'),
    'bore': ('Dark', '191c18'), 'lip': ('Steel','908b72'),
    'lamp': ('Dark', '9b9c83'), 'ceramic': ('Dark', '554d40'),
}

def linear(h):
    s = [int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(t/12.92 if t <= .04045 else ((t+.055)/1.055)**2.4 for t in s)+(1,)

class Part:
    def __init__(self, name, pivot=(0,0,0), parent='ChinaSwarmLauncher'):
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
    for i,indices in enumerate(((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))):
        if i in omit: continue
        p.face([pts[i] for i in indices],skin)

def bar(p,a,b,w,h,skin,ends=True):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    up=V((0,0,1)) if abs(axis.z)<.96 else V((0,1,0))
    side=axis.cross(up).normalized()
    other=side.cross(axis).normalized()
    box(p,(a+b)*.5,(w,(b-a).length,h),skin,Matrix((side,axis,other)).transposed(),() if ends else (2,4))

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
        bar(p,q,q+V((0,0,height)),.012,.012,'flange',False)
    for h in (.5*height,height):
        q=V((0,0,h))
        bar(p,a+q,b+q,.013,.011,'flange')

def ladder(p, x,y,z0,z1,w=.13,front=True):
    axis=V((1,0,0)) if front else V((0,1,0))
    c=V((x,y,z0))
    for s in (-1,1):
        a=c+axis*w*.5*s
        bar(p,a,a+V((0,0,z1-z0)),.012,.018,'flange')
    for j in range(1,math.ceil((z1-z0)/.087)):
        a=c+V((0,0,.087*j))
        bar(p,a-axis*w*.5,a+axis*w*.5,.013,.013,'edge',False)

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

def add_part(name,pivot=(0,0,0),parent='ChinaSwarmLauncher'):
    p=Part(name,pivot,parent); parts[name]=p
    return p


# Dimensions are in tiles, modelled in world coordinates until assembly.
DECK=.09
CX,CY=.065,-.17
RY=.455
TOP=.716
PITCH=.314
TRACKS=(CX-1.175,CX+1.175)
SHED_X=-1.588
FRONT=-1.548
BAY=.861
Z=V((0,0,1))

def block(p,c,d,skin,rot=None):
    """A box resting on a larger opaque surface."""
    box(p,c,d,skin,rot,(0,))

def strip(p,a,b,w,h,skin='steel'):
    bar(p,a,b,w,h,skin,False)

def panel(p,x,y,z,dx,dy,skin):
    p.face([(x+u*dx/2,y+v*dy/2,z) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))],skin)

def outline(x,y,z,w,d,cut=0):
    a,b=w/2,d/2
    points=[(-a,-b),(a,-b),(a,b),(-a,b)] if not cut else [
        (-a+cut,-b),(a-cut,-b),(a,-b+cut),(a,b-cut),
        (a-cut,b),(-a+cut,b),(-a,b-cut),(-a,-b+cut)]
    return [(x+dx,y+dy,z) for dx,dy in points]

def join(p,lo,hi,skin):
    for j in range(len(lo)):
        p.face([lo[j-1],lo[j],hi[j],hi[j-1]],skin)

def plinth(p,x,y,z,w,d,h,cut,skin,bevel=.014,cap=None):
    low=outline(x,y,z,w,d,cut)
    shoulder=outline(x,y,z+h-bevel,w,d,cut)
    top=outline(x,y,z+h,w-2*bevel,d-2*bevel,cut*.8)
    join(p,low,shoulder,skin)
    join(p,shoulder,top,skin)
    p.face(top,cap or skin)

def trench(p,a,b,width,steps):
    a,b=V((*a,DECK+.002)),V((*b,DECK+.002))
    side=(b-a).normalized().cross(Z)
    strip(p,a,b,width,.005,'recess')
    for sign in (-1,1):
        off=side*width*.5*sign
        strip(p,a+off,b+off,.011,.011,'edge')
    for j in range(steps):
        q=a.lerp(b,(j+.5)/steps)+Z*.0035
        e=side*width*.48
        f=(b-a)*(.26/steps)
        p.face([q-e-f,q+e-f,q+e+f,q-e+f],'raw')

def yard(p):
    box(p,(0,0,.02),(4,4,.04),'slab')
    plinth(p,0,0,.04,3.986,3.986,.05,.048,'raw',.009,'slab')
    # Rock-faced retaining walls in precast sections with battered toes.
    def barrier(x,y,length,h,angle=0):
        R=Matrix.Rotation(angle,3,'Z')
        base=V((x,y,DECK))
        profile=[(-.087,0),(.087,0),(.087,.062),(.056,.142),(.056,h-.022),
                 (.038,h),(-.038,h),(-.056,h-.022),(-.056,.142),(-.087,.062)]
        sides=[[base+R@V((s*length/2,u,v)) for u,v in profile] for s in (-1,1)]
        p.face(sides[0][::-1],'raw');p.face(sides[1],'raw')
        for j in range(len(profile)):
            p.face([sides[0][j-1],sides[0][j],sides[1][j],sides[1][j-1]],'concrete' if j>2 else 'slab')
    for i in range(5):
        barrier(-1.476+i*.738,1.893,.729,.365 if i!=2 else .42)
    for i in range(5):
        barrier(1.904,-1.325+i*.694,.685,.252 if i<4 else .365,pi/2)
    barrier(-1.59,-1.895,.71,.221)
    barrier(1.614,-1.89,.586,.218)
    trench(p,(-1.052,-1.865),(1.143,-1.865),.07,57)
    trench(p,(-1.06,1.132),(1.13,1.132),.061,56)
    trench(p,(-.991,-1.62),(-.991,-1.225),.052,14)
    trench(p,(1.118,-1.72),(1.118,.9),.056,71)
    # Runway rails belong to Hall. Alternating anchor shoes and stop blocks.
    for x in TRACKS:
        block(p,(x,0,.105),(.129,3.62,.032),'raw')
        ibeamy(p,x,-1.787,1.787,.143,.074,.054)
        for j in range(11):
            block(p,(x,-1.665+j*.333,.124),(.113,.053,.014),'oxide')
        for s in (-1,1):
            block(p,(x,s*1.745,.177),(.128,.123,.119),'steel')
            box(p,(x,s*1.677,.21),(.106,.027,.065),'rubber')
            block(p,(x,s*1.745,.247),(.138,.13,.022),'flange')

def launcher(p,lids):
    x,y=CX,CY
    plinth(p,x,y,DECK,2.064,2.062,.187,.109,'concrete',.028)
    plinth(p,x,y,.261,1.953,1.948,.386,.103,'edge',.026)
    # Chamfered armour cheeks, framed with buttresses and lapped steel skirts.
    for side in range(4):
        R=Matrix.Rotation(side*pi/2,3,'Z')
        def local(u,v,z,w,d,h,skin):
            block(p,V((x,y,0))+R@V((u,v,z)),(w,d,h),skin,R)
        for i in range(6):
            u=(i-2.5)*.29
            local(u,-.979,.451,.276,.044,.34,'plate' if i%3!=2 else 'wall2')
            local(u,-1.001,.575,.237,.02,.089,'steel')
            local(u,-1.013,.575,.202,.01,.047,'team')
            if i%2==0:
                local(u,-1.003,.416,.171,.012,.095,'dark')
                for j in range(3):
                    local(u,-1.011,.383+j*.032,.158,.015,.01,'flange')
        for u in (-.864,-.29,.29,.864):
            local(u,-.992,.451,.046,.058,.368,'steel')
    plinth(p,x,y,.618,2.028,2.024,.069,.071,'steel',.014,'rim')
    plinth(p,x,y,.680,1.947,1.947,TOP-.68,.034,'edge',.006,'recess')
    # Six ranks of inset square covers. Only their fixed collars stay behind.
    for i in range(6):
        for j in range(6):
            u,v=x+PITCH*(i-2.5),y+PITCH*(j-2.5)
            def square(d,z): return outline(u,v,TOP+z,d,d)
            join(p,square(.304,0),square(.29,.032),'steel')
            join(p,square(.29,.032),square(.243,.032),'rim')
            join(p,square(.243,.032),square(.243,.001),'edge')
            join(lids,square(.228,.006),square(.228,.031),'edge')
            join(lids,square(.228,.031),square(.198,.051),'plate')
            lids.face(square(.198,.051),'lid')
            lids.face(square(.228,.006)[::-1],'edge')
            tube(lids,(u-.071,v+.12,TOP+.043),(u+.071,v+.12,TOP+.043),.0185,'flange',6)
            box(lids,(u,v-.116,TOP+.042),(.071,.052,.025),'steel',omit=(0,))
    # The access catwalk crosses the south face. Treads descend to the left.
    box(p,(x+.353,y-1.115,.539),(1.267,.194,.049),'edge')
    for j in range(30):
        panel(p,x-.255+j*.042,y-1.117,.564,.022,.176,'flange')
    for u in (-.202,.187,.586,.93):
        strip(p,(x+u,y-1.001,.314),(x+u,y-1.192,.521),.026,.037)
    rail(p,(x-.25,y-1.207,.563),(x+.975,y-1.207,.563),.137,5)
    rail(p,(x+.975,y-1.207,.563),(x+.975,y-1.021,.563),.137,1)
    for i in range(9):
        box(p,(x-.313-i*.073,y-1.116,.524-i*.052),(.081,.19,.024),'flange')
    for s in (-1,1):
        v=y-1.116+s*.092
        strip(p,(x-.918,v,.102),(x-.276,v,.521),.023,.051,'edge')
        rail(p,(x-.898,v,.118),(x-.275,v,.547),.14,3)

def gantry(c):
    y=RY
    # Paired portal bents. Each leg is a tapered welded box with a projecting
    # flange on both sides. The diagonal ties leave the loading floor open.
    for x in TRACKS:
        box(c,(x,y,.283),(.153,1.152,.097),'steel')
        box(c,(x,y,.336),(.171,1.093,.023),'flange')
        box(c,(x,y,1.87),(.215,.524,.123),'steel')
        for s in (-1,1):
            v=y+.445*s
            tube(c,(x-.088,v,.232),(x+.088,v,.232),.068,'edge',10)
            tube(c,(x+.086,v,.232),(x+.1,v,.232),.034,'flange',8)
            box(c,(x,v,.359),(.164,.192,.057),'steel')
            a,b=V((x,v,.371)),V((x,y+.126*s,1.83))
            join(c,outline(*a,.116,.128),outline(*b,.15,.175),'steel')
            for d in (-1,1):
                strip(c,a+V((0,.058*d,0)),b+V((0,.084*d,0)),.15,.018,'flange')
            strip(c,(x,y+s*.36,.775),(x,y-s*.15,1.713),.039,.053,'flange')
            if s==1:strip(c,(x,y+.368,.773),(x,y-.368,.773),.058,.051,'edge')
            strip(c,(x,y+s*.19,1.56),(x+(.271 if x<CX else -.271),y+s*.134,1.92),.079,.082)
        box(c,(x,y,1.832),(.231,.561,.037),'flange')
    # Girders, broad removable cover plates and the maintenance walk.
    for s in (-1,1):
        v=y+s*.151
        box(c,(CX,v,2.014),(2.738,.146,.216),'steel')
        box(c,(CX,v,1.904),(2.753,.19,.028),'flange')
        box(c,(CX,v,2.112),(2.761,.201,.024),'flange')
        for j in range(8):
            block(c,(CX+(j-3.5)*.344,v,2.128),(.337,.19,.012),'bridge')
        box(c,(CX,v-s*.052,2.144),(2.717,.031,.024),'edge')
        for i in range(8):
            u=CX+(i-3.5)*.338
            box(c,(u,v+s*.078,2.013),(.308,.017,.146),'team',omit=(4 if s<0 else 2,))
            strip(c,(u-.165,v+s*.081,1.912),(u-.165,v+s*.081,2.118),.022,.033,'flange')
    for i in range(9):
        s=(-1)**i
        x=CX+(i-4)*.291
        strip(c,(x-.082,y-.091*s,2.07),(x+.082,y+.091*s,2.07),.046,.061)
    for x in (CX-1.32,CX+1.32):
        box(c,(x,y,2.002),(.067,.49,.217),'steel')
    box(c,(CX,y+.295,1.954),(2.738,.135,.029),'team')
    for s in (-1,1):
        u=CX+s*.676
        box(c,(u,y-.246,2.016),(.101,.025,.207),'steel')
        for dx in (-.029,.029):
            for h in (1.948,2.079):
                tube(c,(u+dx,y-.258,h),(u+dx,y-.267,h),.012,'oxide',6)
        # Folded splash plates at the girder ends.
        box(c,(CX+s*1.287,y,2.136),(.099,.5,.029),'steel')
        box(c,(CX+s*1.287,y,2.164),(.047,.471,.039),'edge')
        for d in (-1,1):
            box(c,(CX+s*1.287,y+d*.173,2.186),(.077,.057,.021),'flange')
    for i in range(9):
        u=CX-1.318+.329*i
        box(c,(u,y-.245,1.909),(.036,.052,.051),'edge')
    rail(c,(CX-1.355,y+.352,1.965),(CX+1.355,y+.352,1.965),.223,10)
    # Flexible cable loops riveted under the front web.
    for j in range(8):
        a=CX-1.318+.329*j
        line=[V((a+.329*t,y-.265,1.904-.11*math.sin(pi*t))) for t in (0,.2,.4,.6,.8,1)]
        for v,w in zip(line,line[1:]):
            d=V((0,0,.008))
            c.face([v-d,w-d,w+d,v+d],'rubber')
    # Bogie-mounted access ladder and an underslung operator's cab.
    x=TRACKS[1]+.109
    ladder(c,x,y,.345,1.975,.124,False)
    for z in (.379,.779,1.843):
        box(c,(x-.043,y,z),(.109,.175,.029),'steel')
    x=CX-.786
    box(c,(x,y-.152,1.686),(.332,.358,.405),'steel')
    box(c,(x,y-.151,1.546),(.35,.38,.134),'wall2')
    box(c,(x,y-.153,1.848),(.39,.404,.036),'flange')
    for dx in (-.073,.073):
        box(c,(x+dx,y-.337,1.715),(.128,.02,.181),'glass')
    box(c,(x+.168,y-.16,1.715),(.014,.266,.18),'glass')
    box(c,(x,y-.345,1.612),(.35,.03,.025),'flange')
    # Trolley, hoist drum and rectangular spreader suspended on four lines.
    x=CX+.424
    box(c,(x,y,2.184),(.549,.504,.052),'edge')
    block(c,(x,y,2.215),(.538,.491,.021),'team')
    for d in (-1,1):
        box(c,(x+d*.094,y,2.281),(.022,.226,.148),'steel')
        box(c,(x+d*.239,y,2.165),(.081,.455,.064),'steel')
    tube(c,(x-.084,y,2.302),(x+.084,y,2.302),.074,'edge',14,cap=False)
    for j in range(6):
        u=x-.079+.028*j
        tube(c,(u,y,2.302),(u+.014,y,2.302),.078,'flange',10,cap=False)
    box(c,(x-.187,y,2.277),(.138,.184,.108),'steel')
    for i in range(5):
        block(c,(x-.242+i*.027,y,2.338),(.011,.177,.023),'flange')
    box(c,(x+.178,y,2.281),(.13,.328,.128),'wall2')
    block(c,(x+.178,y,2.352),(.148,.351,.022),'team')
    for d in (-1,1):
        for s in (-1,1):
            q=(x+d*.231,y+s*.127,1.243)
            tube(c,(x+d*.174,y+s*.057,2.182),q,.008,'dark',5,cap=False)
            box(c,q,(.072,.066,.092),'lip')
        box(c,(x,y+d*.127,1.226),(.536,.056,.06),'flange')
        box(c,(x+d*.231,y,1.208),(.067,.347,.057),'edge')
        strip(c,(x-d*.19,y-.125,1.22),(x+d*.19,y+.125,1.22),.024,.035,'flange')
        for sign in (-1,1):
            block(c,(x+.21*d,y+.126*sign,1.302),(.109,.082,.036),'plate')
        box(c,(x+.146*d,y-.157,1.215),(.055,.019,.086),'lip')

def stores(p):
    # Open canister racks, in repeated banks along the right-hand track.
    x=1.592
    for bank in range(3):
        y=-1.155+.845*bank
        z=.451+.043*bank
        block(p,(x,y,(z+DECK)/2),(.398,.775,z-DECK),'wall2')
        for d in (-1,1):
            block(p,(x,y+.377*d,z-.124),(.422,.035,.347),'steel')
            block(p,(x+.2*d,y,z-.097),(.029,.796,.044),'flange')
            block(p,(x+.2*d,y,z-.265),(.029,.796,.042),'steel')
        block(p,(x,y,z+.005),(.386,.724,.015),'edge')
        for i in range(4):
            for j in range(8):
                u=x+(i-1.5)*.094
                v=y+(j-3.5)*.09
                def circle(r,h):
                    return [(u+math.cos(k*pi/4)*r,v+math.sin(k*pi/4)*r,z+h) for k in range(8)]
                inner=circle(.032,.026)
                join(p,circle(.044,.012),inner,'lip')
                p.face(inner,'bore')
    # Tow cart with three stowed folded-wing props in cradles.
    x,y=.308,-1.612
    box(p,(x,y,.248),(.795,.379,.064),'steel')
    box(p,(x,y,.281),(.759,.361,.018),'flange')
    for d in (-1,1):
        u=x+.252*d
        box(p,(u,y,.309),(.046,.381,.046),'wood')
        for s in (-1,1):
            v=y+.179*s
            tube(p,(u,v-.033,.16),(u,v+.033,.16),.07,'rubber',9)
            if s<0:tube(p,(u,v-.041,.16),(u,v-.033,.16),.036,'steel',7)
    for j in range(3):
        v=y+(j-1)*.123
        z=.376
        tube(p,(x-.297,v,z),(x+.246,v,z),.044,'plate',8)
        tube(p,(x+.246,v,z),(x+.319,v,z),.044,'drum',8,.015)
        tube(p,(x-.301,v,z),(x-.247,v,z),.046,'edge',8)
        for s in (-1,1):
            strip(p,(x-.214,v+.044*s,z+.031),(x+.123,v+.017*s,z+.041),.021,.017,'flange')
            box(p,(x-.255,v+s*.023,z+.056),(.067,.009,.071),'steel',Matrix.Rotation(.2,3,'Y'))
    for s in (-1,1):
        strip(p,(x+.39,y+.14*s,.237),(x+.614,y,.19),.022,.026,'edge')
    # Handling cases on battens, recessed into the front apron.
    for px,py,base in [(-.663,-1.663,DECK),(-.299,-1.664,DECK),(-.651,-1.663,.281)]:
        crate(p,px,py,base,.332,.294,.185)

def shed(p):
    x=SHED_X
    start=FRONT
    end=start+BAY*3
    mid=(start+end)/2
    width=.719
    low,high=.831,1.098
    block(p,(x,mid,.466),(width,end-start,.726),'wall')
    block(p,(x,mid,.205),(width+.033,end-start+.035,.231),'concrete')
    block(p,(x,mid,.319),(width+.035,end-start+.046,.028),'edge')
    for s in (-1,1):
        u=x+s*.354
        for i in range(4):
            y=start+.024+i*(end-start-.048)/3
            block(p,(u,y,.51),(.048,.062,.642),'steel')
            block(p,(u,y,.199),(.065,.098,.218),'raw')
        box(p,(u,mid,.812),(.04,end-start+.074,.056),'flange')
    # Shallow slopes drain forward to recessed box gutters. Each northlight
    # has a short glazed return, individual rib caps and folded edge flashing.
    for k in range(3):
        a=start+k*BAY
        b=a+BAY
        ridge=a+.651
        def pt(u,v,z):return V((x+u,v,z))
        for side in (-.356,.356):
            tri=[pt(side,a,low-.02),pt(side,b,low-.02),pt(side,ridge,high)]
            p.face(tri if side>0 else tri[::-1],'wall2')
        skin='teamroof' if k==0 else 'roof' if k==2 else 'roof2'
        A=pt(-.39,a,low); B=pt(-.39,ridge,high)
        C=pt(.39,ridge,high); D=pt(.39,a,low)
        p.face([A,D,C,B],skin)
        n=(D-A).cross(B-A).normalized()
        for j in range(12):
            t=(j+.5)/12
            e=V((.0049,0,0))
            q=A.lerp(D,t);r=B.lerp(C,t)
            p.face([q-e,q+n*.009,r+n*.009,r-e],skin)
            p.face([q+n*.009,q+e,r+e,r+n*.009],skin)
        for s in (-1,1):
            u=s*.374
            bar(p,pt(u,a,low-.006),pt(u,ridge,high),.036,.044,'flange')
            bar(p,pt(u,ridge,high),pt(u,b,low),.036,.042,'steel')
        v=pt(.39,b,low);w=pt(-.39,b,low)
        p.face([B,C,v,w],'glass')
        for j in range(6):
            u=(j-2.5)*.148
            strip(p,pt(u,ridge,high),pt(u,b,low),.016,.024,'steel')
        box(p,(x,ridge,high+.006),(.794,.062,.032),'flange')
        box(p,(x,a,low-.003),(.8,.064,.044),'steel')
        block(p,(x,a+.003,low+.02),(.766,.037,.009),'recess')
        # Side ribbon windows below the eaves, visible between the columns.
        box(p,(x+.36,a+.426,.679),(.024,.582,.159),'edge')
        for j in (-1,0,1):
            box(p,(x+.376,a+.426+j*.183,.68),(.012,.165,.117),'glass')
        pathpipe(p,[(x-.382,a,.84),(x-.382,a-.017,.764),(x-.382,a-.017,.149)],.014,'flange',6)
    box(p,(x,end,low),(.787,.046,.042),'steel')
    # Roof drainage and external feeds secured to the intake wall.
    for k in range(3):
        v=start+k*BAY
        u=x+.385
        pathpipe(p,[(u,v,.839),(u,v+.046,.728),(u,v+.046,.299),(u,v+.078,.241),(u,v+.078,.095)],.014,'flange',6)
        for z in (.394,.709):
            block(p,(u-.004,v+.046,z),(.05,.05,.019),'edge')
    # Shaded entrance and a louvred air intake.
    u=x-.126
    box(p,(u,start-.025,.42),(.316,.069,.565),'edge')
    box(p,(u,start-.064,.42),(.268,.021,.535),'door')
    box(p,(u,start-.08,.548),(.176,.015,.118),'glass')
    box(p,(u+.083,start-.086,.356),(.059,.031,.019),'edge')
    box(p,(u,start-.103,.739),(.402,.206,.031),'flange',Matrix.Rotation(.14,3,'X'))
    block(p,(u,start-.104,.115),(.368,.194,.049),'concrete')
    block(p,(u,start-.069,.146),(.359,.13,.042),'concrete')
    vent(p,x+.178,start-.025,.514,.239,.177)
    for j in range(2):
        u=x+.127+.092*j
        pathpipe(p,[(u,start-.054,.441),(u,start-.054,.213),(u,start-.103,.16),(u,start-.103,.093)],.012,'oxide',6)
    lamp(p,x+.188,start,.734)

def utilities(p):
    # Broad tilted array mounted on a four-post trestle behind the shed.
    x,y=-1.526,1.536
    plinth(p,x,y,DECK,.521,.496,.136,.046,'raw')
    for j in range(4):
        r=Matrix.Rotation(j*pi/2,3,'Z')
        def leg(u,z):
            w=.185-(z-.21)*.075
            return V((x,y,z))+r@V((u*w,-w,0))
        strip(p,leg(-1,.215),leg(-1,1.485),.037,.039)
        for i in range(3):
            lo=.221+.411*i
            strip(p,leg(1,lo),leg(-1,lo),.024,.029,'flange')
            s=(-1)**i
            strip(p,leg(s,lo),leg(-s,lo+.411),.021,.023,'edge')
    box(p,(x,y,1.478),(.271,.261,.066),'steel')
    post(p,x,y,1.505,1.591,.106,'edge',10)
    R=Matrix.Rotation(.22,3,'Z')@Matrix.Rotation(-.37,3,'X')
    def array(u,v,w,a,b,c,skin,omit=()):
        box(p,V((x,y,1.759))+R@V((u,v,w)),(a,b,c),skin,R,omit)
    array(0,0,0,.793,.108,.392,'steel')
    array(0,-.063,0,.744,.026,.345,'edge')
    for j in range(6):
        for k in range(3):
            array((j-2.5)*.121,-.081,(k-1)*.11,.113,.016,.102,'wall2',(4,))
    for s in (-1,1):
        array(0,0,.197*s,.844,.149,.026,'flange')
        array(.247*s,.075,0,.024,.06,.363,'edge')
        array(.398*s,0,0,.025,.138,.386,'flange')
    # Finned substation, ceramic bushings and slack power lines.
    x,y=1.583,1.396
    block(p,(x,y,.131),(.462,.747,.082),'concrete')
    block(p,(x,y,.354),(.286,.617,.368),'wall2')
    for sign in (-1,1):
        for j in range(9):
            block(p,(x+sign*.163,y+(j-4)*.065,.366),(.087,.02,.276),'flange')
    block(p,(x,y,.553),(.367,.66,.043),'steel')
    for j in range(3):
        v=y+(j-1)*.197
        post(p,x,v,.574,.785,.021,'edge',6)
        for i in range(4):
            z=.599+i*.039
            tube(p,(x,v,z),(x,v,z+.027),.052,'ceramic',7,.031,cap=False)
        pathpipe(p,[(x,v,.776),(x-.061,v,.805),(1.431,v,.75),(1.383,v,.609),(1.383,v,.18)],.008,'rubber',5)
    # Bunkered storage at the back, at the end of the transverse cable trench.
    for i in range(3):
        u=-.54+.551*i
        block(p,(u,1.496,.228),(.502,.416,.276),'drum')
        block(p,(u,1.496,.384),(.522,.427,.066),'plate')
        for s in (-1,1):
            box(p,(u+.164*s,1.496,.421),(.024,.446,.018),'flange')
            box(p,(u+.164*s,1.279,.273),(.024,.023,.296),'edge')
    for x,y,h in [(-.936,1.53,1.187),(1.532,-1.723,1.061)]:
        block(p,(x,y,.195),(.114,.103,.209),'steel')
        tube(p,(x,y,.294),(x,y,h),.027,'edge',7,.017)
        box(p,(x,y,h),(.296,.043,.036),'flange')
        for dx in (-.085,.085):
            R=Matrix.Rotation(.57,3,'X')
            q=V((x+dx,y-.049,h+.015))
            box(p,q,(.124,.075,.091),'steel',R)
            box(p,q+R@V((0,-.042,0)),(.106,.012,.067),'lamp',R,omit=(4,))

def states():
    p=add_part('Scaffold')
    # Four stepped runs of scaffold. Leave a lower lift across the loading apron.
    A=[(-1.9,-1.756),(1.847,-1.756),(1.847,1.769),(-1.9,1.769)]
    for side in range(4):
        a=V((*A[side],0));b=V((*A[(side+1)%4],0))
        along=(b-a).normalized()
        inward=Z.cross(along)
        height=[.716,1.063,1.063,1.063][side]
        for j in range(5):
            q=a.lerp(b,j/5);r=a.lerp(b,(j+1)/5)
            for depth in (0,.174):
                base=q+inward*depth
                tube(p,base,base+Z*(height+.214 if j or side else 1.277),.016,'flange',5,cap=False)
            block(p,q+Z*.018,(.091,.091,.036),'raw')
            for z in (.362,height):
                strip(p,q+Z*z-inward*.018,q+Z*z+inward*.192,.028,.029,'edge')
            for k in range(2):
                d=inward*(.045+.085*k)+Z*(height+.022)
                lead=.178 if side==2 and j==0 else .009
                trail=.178 if side==2 and j==4 else .009
                bar(p,q+d+along*lead,r+d-along*trail,.079,.028,'wood')
            u,v=(.114,height) if j%2==0 else (height,.114)
            tube(p,q+Z*u,r+Z*v,.012,'steel',5,cap=False)
            if j%3==0:
                tube(p,q+Z*v,r+Z*u,.012,'steel',5,cap=False)
        for z in (.362,height,height+.183):
            tube(p,a+Z*z,b+Z*z,.014,'flange',5,cap=False)
        for z in (.362,height):
            offset=Z*z+inward*.174
            tube(p,a+offset,b+offset,.014,'steel',5,cap=False)
    ladder(p,.598,-1.799,.002,.907)
    # Unfinished concrete core and portal frame held by temporary cross-ties.
    plinth(p,CX,CY,.0,2.021,2.021,.256,.092,'raw',.019,'concrete')
    for j in range(7):
        u=CX+(j-3)*.292
        v=CY+(j-3)*.292
        strip(p,(u,CY-.91,.451),(u,CY+.91,.451),.029,.109,'steel')
        strip(p,(CX-.905,v,.517),(CX+.905,v,.517),.041,.029,'flange')
    for j in range(6):
        for k in (-1,1):
            strip(p,(CX+(j-2.5)*.352,CY+.91*k,.246),(CX+(j-2.5)*.352,CY+.91*k,.548),.043,.041)
    for k in (-1,1):
        box(p,(CX,CY+.91*k,.54),(1.918,.058,.063),'flange')
    for x in TRACKS:
        for s in (-1,1):
            block(p,(x,RY+s*.396,.067),(.196,.205,.134),'concrete')
            strip(p,(x,RY+s*.396,.131),(x,RY+s*.11,1.708),.078,.097)
            strip(p,(x,RY+s*.33,.526),(x,RY-s*.122,1.629),.034,.036,'edge')
        box(p,(x,RY,1.704),(.133,.397,.068),'flange')
    for s in (-1,1):
        box(p,(CX,RY+.122*s,1.773),(2.525,.06,.082),'steel')
    for j in range(7):
        s=(-1)**j
        strip(p,(CX-1.18+j*.337,RY+.12*s,1.77),(CX-1.18+(j+1)*.337,RY-.12*s,1.77),.032,.038,'flange')

    r=add_part('Rubble')
    rr=random.Random(295)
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
    for i in range(77):
        a=rr.random()*2*pi; rad=math.sqrt(rr.random())
        x=1.78*rad*math.cos(a); y=1.76*rad*math.sin(a)
        s=rr.uniform(.036,.162)*(1.3-.43*rad)
        chunk(x,y,.0,s*rr.uniform(.95,1.9),s,s*rr.uniform(.65,1.9),rr.choice([4,5,6]))
    for i in range(10):
        a=rr.uniform(-1,1); x=rr.uniform(-1.28,1.18); y=rr.uniform(-1.16,1.16)
        dz=.065+(i%3)*.061
        along=V((math.cos(a),math.sin(a),rr.uniform(-.061,.09)))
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
    for i in range(6):
        x=rr.uniform(-1.21,1.09); y=rr.uniform(-1.06,1.07); a=rr.uniform(0,2*pi)
        long=V((math.cos(a),math.sin(a),rr.uniform(-.09,.1)))*rr.uniform(.29,.64)
        q=V((x,y,.14+(i%3)*.05))
        for z in (-.025,.025):
            off=V((0,0,z))
            bar(r,q-long+off,q+long+off,.076,.012,'oxide' if i%2 else 'flange')
        bar(r,q-long,q+long,.014,.052,'edge')
    # A low bank of pulverised masonry supports the centre of the sheet pile.
    center=V((.10,.04,.0)); rings=[]
    for radius,level in [(1.0,.002),(.65,.093),(.28,.174)]:
        ring=[]
        for j in range(16):
            angle=2*pi*j/16
            jitter=1+rr.uniform(-.13,.13)
            ring.append(center+V((1.37*radius*jitter*math.cos(angle),1.46*radius*jitter*math.sin(angle),level*(.72+.44*rr.random()))))
        rings.append(ring)
    for a,b in zip(rings,rings[1:]):
        for j in range(16):
            k=(j+1)%16
            r.face([a[j],a[k],b[j]],'raw' if j%4 else 'oxide')
            r.face([a[k],b[k],b[j]],'raw' if j%4 else 'oxide')
    for j in range(16):r.face([rings[-1][j],rings[-1][(j+1)%16],center+V((0,0,.219))],'raw')
    # Low wall stubs make the outline of the destroyed hall legible.
    for x,y,l in [(-1.12,-1.54,.72),(.81,-1.54,.59),(-1.19,1.29,.52),(.51,1.44,.98)]:
        span_profile(r,[(x-l*.5,.0),(x+l*.5,.0),(x+l*.5,.136),(x+l*.28,.094),(x+.03,.21),(x-l*.24,.15),(x-l*.5,.241)],y,y+.12,'concrete')
        for j in range(3):
            a=V((x-l*.37+j*l*.26,y+.055,.092))
            pathpipe(r,[a,a+V((.008,0,.137)),a+V((.058,.026,.192))],.0065,'oxide',5)

    # Two snapped runs of the box girder and two surviving hatch collars.
    for a,b in [((-1.56,.57,.092),(.028,-.11,.312)),((.064,-.096,.29),(1.45,.64,.109))]:
        bar(r,a,b,.171,.145,'steel')
        for s in (-1,1):
            off=Z*(s*.075)
            bar(r,V(a)+off,V(b)+off,.202,.025,'flange')
        for k in range(3):
            q=V(a).lerp(V(b),(k+.06)/3);t=V(a).lerp(V(b),(k+.93)/3)
            strip(r,q+Z*.091,t+Z*.091,.139,.014,'team')
    for x,y,z,angle in [(-.42,-.72,.284,.39),(-.105,-.61,.26,.24)]:
        R=Matrix.Rotation(angle,3,'Z')@Matrix.Rotation(-.27,3,'X')
        for h,w,skin in [(0,.302,'edge'),(.036,.239,'flange'),(.056,.184,'plate')]:
            block(r,V((x,y,z))+R@V((0,0,h)),(w,w,.052),skin,R)

def build():
    fixed=add_part('Hall')
    lids=add_part('Hatches',(CX,CY,TOP))
    crane=add_part('Crane',(CX,RY,DECK))
    yard(fixed)
    launcher(fixed,lids)
    stores(fixed)
    shed(fixed)
    utilities(fixed)
    gantry(crane)
    states()

def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=20
    s.cycles.use_denoising=True
    return s

def log(message): print(message,flush=True)

def assemble():
    root=bpy.data.objects.new('ChinaSwarmLauncher',None)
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
        obj.parent=root if p.parent=='ChinaSwarmLauncher' else objects[p.parent]
        parentpivot=V((0,0,0)) if p.parent=='ChinaSwarmLauncher' else parts[p.parent].pivot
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
            elif p.skins[i] in ('wall','wall2','roof','roof2','teamroof','glass','team','bridge') and min(w,h)>.06 and name!='Rubble':factor=2.6
            elif p.skins[i] in ('lid','plate','rim') and n.z>.7:factor=2.05
            elif p.skins[i]=='slab' and n.z>.9:factor=1.54 if p.verts[poly.vertices[0]][2]>.05 else .42
            elif p.skins[i]=='bore':factor=1.32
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
    image=bpy.data.images.new('Swarm • field finish',width=SIZE,height=SIZE,alpha=False)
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
                lateral=xyz['X']
                streak=g.noise(g.scale(pos,(25,1.6,2.3)),3.1,3)
            else:
                lateral=m('ADD',m('MULTIPLY',xyz['X'],m('ABSOLUTE',norm['Y'])),m('MULTIPLY',xyz['Y'],m('ABSOLUTE',norm['X'])))
                streak=g.noise(g.scale(pos,(24,24,1.15)),3.2,3)
            if key!='door':
                wave=m('COSINE',m('MULTIPLY',lateral,2*pi/(.0325 if roofing else .036)))
                col=g.tint(col,g.ramp(wave,-1,1,.78,1.08))
            if roofing:
                col=g.tint(col,.947)
                rust=g.ramp(streak,.46,.74,0,.74)
                col=g.mix(col,linear('6a5440'),m('MULTIPLY',rust,g.ramp(cloud,.28,.65,.26,.91)))
                # Transverse northlights. Oxidation follows the fall of the
                # sheet. Wind leaves sand in corrugations and dirt at gutters.
                cross=m('SUBTRACT',xyz['X'],SHED_X-.39)
                down=m('FRACT',m('DIVIDE',m('SUBTRACT',xyz['Y'],FRONT),BAY))
                seam=m('ABSOLUTE',m('SINE',m('MULTIPLY',cross,pi/.26)))
                col=g.mix(col,linear('494b3f'),g.ramp(seam,0,.115,.67,0))
                fast=m('ABSOLUTE',m('SINE',m('MULTIPLY',m('SUBTRACT',down,.057),10.19)))
                heads=m('MULTIPLY',g.ramp(fast,0,.078,.84,0),g.ramp(seam,0,.23,1,0))
                col=g.mix(col,linear('3b3d33'),heads)
                valley=g.ramp(down,.02,.355,1,0)
                sediment=m('MULTIPLY',g.ramp(streak,.18,.51,.45,.025),g.ramp(wave,-1,.6,1,.21))
                col=g.mix(col,linear('ab9979'),m('ADD',sediment,m('MULTIPLY',valley,.18)))
                dirt=m('MULTIPLY',valley,g.ramp(streak,.24,.71,.41,.99))
                col=g.mix(col,linear('4b4131'),dirt)
            else:
                dirt=m('MULTIPLY',g.ramp(streak,.42,.74,0,.54),g.ramp(xyz['Z'],.26,.83,.22,1))
                outlet=g.ramp(m('ABSOLUTE',m('SUBTRACT',xyz['X'],SHED_X+.178)),.098,.162,1,0)
                runoff=m('MULTIPLY',outlet,g.ramp(xyz['Z'],.42,.51,.47,0))
                col=g.mix(col,linear('494637'),m('ADD',dirt,m('MULTIPLY',runoff,g.ramp(streak,.25,.72,.05,1))))
        elif key=='bridge':
            # Steel splice seams, dark bolt heads and grease thrown from the
            # two tracks are baked, so the colour mask stays continuous.
            t=m('ABSOLUTE',m('SUBTRACT',xyz['Y'],RY))
            x=m('FRACT',m('DIVIDE',m('SUBTRACT',xyz['X'],CX),.344))
            edge=m('MINIMUM',x,m('SUBTRACT',1,x))
            grease=g.ramp(m('ABSOLUTE',m('SUBTRACT',t,.099)),.01,.074,.65,0)
            stains=g.noise(g.scale(pos,(1.9,16,2)),4,4)
            grime=m('MULTIPLY',m('ADD',grease,g.ramp(edge,.02,.21,.44,0)),g.ramp(stains,.18,.68,.18,.96))
            col=g.mix(col,linear('403c31'),grime)
            boltX=g.ramp(m('ABSOLUTE',m('SUBTRACT',edge,.084)),.014,.037,1,0)
            boltY=g.ramp(m('ABSOLUTE',m('SUBTRACT',t,.209)),.004,.013,1,0)
            col=g.mix(col,linear('39382c'),m('MULTIPLY',boltX,boltY))
        elif key=='lid':
            # The tooling relief and captive fasteners are sampled into the
            # atlas. Every lid gets identical local coordinates.
            def lidcoord(axis,c):
                d=m('FRACT',m('DIVIDE',m('SUBTRACT',xyz[axis],c),PITCH))
                return m('ABSOLUTE',m('SUBTRACT',d,.5))
            a,b=lidcoord('X',CX),lidcoord('Y',CY)
            # Uneven sun bleaching by panel, with brown deposits at the hinge.
            cell=g.node('ShaderNodeVectorMath')
            cell.operation='FLOOR'
            relative=g.node('ShaderNodeVectorMath')
            relative.operation='SUBTRACT'
            g.set(relative,0,pos)
            g.set(relative,1,(CX,CY,0))
            g.set(cell,0,g.scale(relative.outputs[0],(1/PITCH,1/PITCH,0)))
            col=g.tint(col,g.ramp(g.noise(cell.outputs[0],1.65,1),.16,.84,.87,1.09))
            radius=m('MAXIMUM',a,b)
            inset=g.ramp(radius,.176,.21,.28,0)
            col=g.mix(col,linear('61634e'),inset)
            crease=g.ramp(m('ABSOLUTE',m('SUBTRACT',radius,.192)),.0,.027,.72,0)
            col=g.mix(col,linear('4d503e'),crease)
            bolts=m('MAXIMUM',m('ABSOLUTE',m('SUBTRACT',a,.256)),m('ABSOLUTE',m('SUBTRACT',b,.256)))
            col=g.mix(col,linear('34372e'),g.ramp(bolts,.011,.034,.91,0))
            deposits=g.ramp(g.noise(g.scale(pos,(5,1,1)),13,2),.48,.78,0,.63)
            col=g.mix(col,linear('6a5440'),m('MULTIPLY',deposits,g.ramp(b,.04,.28,.12,.99)))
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
            for x,y,w,h,amount in [(-1.637,-1.794,.17,.098,.87),(-1.42,-1.704,.082,.078,.53),(-.079,-1.755,.132,.091,.69),(.426,-1.741,.23,.173,.8),(.688,-1.548,.11,.089,.78),(-.849,-1.324,.185,.138,.55),(1.563,1.012,.168,.18,.66),(.923,-1.574,.13,.09,.59)]:
                dx=m('DIVIDE',m('SUBTRACT',xyz['X'],x),w);dy=m('DIVIDE',m('SUBTRACT',xyz['Y'],y),h)
                dist=m('ADD',m('MULTIPLY',dx,dx),m('MULTIPLY',dy,dy))
                fac=g.ramp(m('ADD',dist,m('MULTIPLY',g.noise(pos,28,3),1.8)),.8,2.08,amount,0)
                col=g.mix(col,linear('464239'),fac)
        # Broad contact grime at the base of the block and along each rail.
            dx=m('ABSOLUTE',m('SUBTRACT',xyz['X'],CX))
            dy=m('ABSOLUTE',m('SUBTRACT',xyz['Y'],CY))
            near=g.ramp(m('MAXIMUM',dx,dy),1.01,1.146,.55,0)
            track=g.ramp(m('ABSOLUTE',m('SUBTRACT',dx,1.175)),.041,.188,.5,0)
            col=g.mix(col,linear('574e3c'),m('MULTIPLY',m('MAXIMUM',near,track),g.ramp(cloud,.25,.67,.42,1)))
        if key not in ('glass','slab','lamp','bore','recess'):
            edgecomps=[]
            for uvname in ('EdgeA','EdgeB'):
                uv=g.node('ShaderNodeUVMap');uv.uv_map=uvname
                xy=g.xyz(uv.outputs[0]);edgecomps.append(m('MINIMUM',xy[0],xy[1]))
            edge=m('MINIMUM',*edgecomps)
            wear=m('MULTIPLY',g.ramp(edge,0,.017,.25 if key=='lip' else .46,0),g.ramp(grain,.19,.81,.48,1))
            col=g.mix(col,linear('454439'),wear)
            dust=g.ramp(m('ADD',xyz['Z'],m('MULTIPLY',cloud,.18)),.19,.74,.84,0)
            col=g.mix(col,linear('a99a7d'),m('MULTIPLY',exposure.outputs['Fac'],m('MULTIPLY',dust,g.ramp(grain,.18,.85,.72,1))))
        if key in ('flange','steel','edge','team','plate','rim'):
            corrosion=g.noise(g.scale(pos,(12,12,1.5)),4.7,3)
            specks=g.ramp(corrosion,.51,.76,0,.55)
            col=g.mix(col,linear('564634'),m('MULTIPLY',specks,g.ramp(cloud,.3,.68,.12,1)))
        # Soot coats the fragments more heavily towards the centre of the ruin.
        burnt=g.ramp(exposure.outputs['Fac'],.31,.51,1,0)
        radius=m('ADD',m('MULTIPLY',xyz[0],xyz[0]),m('MULTIPLY',xyz[1],xyz[1]))
        scorch=m('MULTIPLY',g.ramp(radius,.34,2.9,.93,.03),g.ramp(cloud,.19,.72,.18,.84))
        col=g.mix(col,linear('37342b'),m('MULTIPLY',burnt,scorch))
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
    jpeg=HERE/'.swarm-atlas.jpg'
    image.filepath_raw=str(jpeg)
    image.file_format='JPEG'
    scene.render.image_settings.quality=88
    image.save(quality=88)
    # Reload the encoded JPEG so the exporter embeds these exact source bytes.
    bpy.data.images.remove(image)
    image=bpy.data.images.load(str(jpeg))
    image.name='Swarm_FieldFinish'
    image.pack()
    return image

def finish_materials(objects,image):
    materials={}
    for name in dict.fromkeys(v[0] for v in SKINS.values()):
        mat=bpy.data.materials.new(name);mat.use_nodes=True
        sh=mat.node_tree.nodes.get('Principled BSDF')
        sh.inputs['Roughness'].default_value={'Steel':.80,'Dark':.81}.get(name,.91)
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
    sun.rotation_euler=V((-.545,.225,-1)).to_track_quat('-Z','Y').to_euler()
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
    aim((0,0,.712),6.54)
    scene.render.resolution_x=1600;scene.render.resolution_y=1488
    scene.render.filepath=str(HERE/'preview.png')
    log('Rendering completed facility')
    bpy.ops.render.render(write_still=True)
    for nm,obj in objects.items():obj.hide_render=nm not in ('Scaffold','Rubble')
    bpy.data.objects['Alluvium • preview only'].hide_render=True
    objects['Scaffold'].location=-right*2.7
    objects['Rubble'].location=right*2.75
    aim((0,0,.56),11.67)
    scene.render.resolution_x=1920;scene.render.resolution_y=930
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
    """Blender can export one identical texture record per material.
    Collapse repeated indices, leaving the embedded binary chunk intact.
    """
    doc,data,blob=inspect_glb(path)
    textures=doc.get('textures',[])
    if len(textures)<2:return
    assert all(t==textures[0] for t in textures)
    doc['textures']=textures[:1]
    for mat in doc['materials']:
        mat['pbrMetallicRoughness']['baseColorTexture']['index']=0
    header=json.dumps(doc,separators=(',',':')).encode('utf8')
    header+=b' '*(-len(header)%4)
    binary=data[blob-8:]
    prefix=struct.pack('<4sIIII',b'glTF',2,20+len(header)+len(binary),len(header),0x4e4f534a)
    path.write_bytes(prefix+header+binary)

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
    root_name='ChinaSwarmLauncher'
    assert set(pmap)=={root_name,'Hall','Crane','Hatches','Scaffold','Rubble'}
    assert pmap[root_name] is None
    assert all(par==root_name for name,par in pmap.items() if name!=root_name)
    assert set(mnames)=={'Concrete','Dark','Paint','Steel','Roof','TeamColor'} and len(mnames)==6
    assert len(data)<5_000_000
    assert all(abs(bbox[0][i]+2)<.02 and abs(bbox[1][i]-2)<.02 for i in (0,1))
    assert abs(bbox[0][2])<.02 and 2.2<=bbox[1][2]<=2.4
    assert 12000<=total<=20000 and max(tris['Scaffold'],tris['Rubble'])<=2500
    rubble=bounds([bpy.data.objects['Rubble']]); assert rubble[1][2]<=.50
    assert not doc.get('animations') and not doc.get('cameras')
    root=bpy.data.objects[root_name]
    assert root.matrix_world.translation.length<1e-5
    def vectorfmt(t):return '('+', '.join(f'{v:.3f}' for v in t)+')'
    pivots=[]
    axes={'Hatches':((CX,CY,TOP),'Lift together along Blender +Z'),
          'Crane':((CX,RY,DECK),'Travel along Blender Y on the fixed rails')}
    for name,(expected,axis) in axes.items():
        loc=bpy.data.objects[name].matrix_world.translation
        assert (loc-V(expected)).length<1e-5
        pivots.append(f'| {name} | {vectorfmt(loc)} | {vectorfmt((loc.x,loc.z,-loc.y))} | {axis} |')
        log(f'{name} origin {vectorfmt(loc)}')
    assert not doc.get('extensions',{}).get('KHR_lights_punctual')
    assert all('uri' not in b for b in doc['buffers'])
    assert len(doc['nodes'])==6 and len(doc['meshes'])==5
    assert bounds([bpy.data.objects['Crane']])[1][2]==bbox[1][2]
    assert all(len(ob.data.uv_layers)==1 for ob in meshes)
    images=doc.get('images',[])
    for img in images:
        assert 'bufferView' in img and 'uri' not in img and img['mimeType']=='image/jpeg'
        bv=doc['bufferViews'][img['bufferView']];offset=blob+bv.get('byteOffset',0)
        assert data[offset:offset+2]==b'\xff\xd8'
        log(f"Image {img['name']} is JPEG in bufferView {img['bufferView']}; uri absent")
    assert len(images)<=1 and len(doc.get("textures",[]))<=1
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
    for iy in range(800):
        for ix in range(800):
            q=(-2+(ix+.5)/200,-2+(iy+.5)/200,3)
            _,_,face,_=bvh.ray_cast(q,(0,0,-1),4)
            hits+=face is not None and tinted[face]
    coverage=100*hits/(800**2)
    log(f'TeamColor covers {coverage:.1f}% of the finished footprint from directly overhead')
    assert 8<=coverage<=12
    for mesh in doc['meshes']:
        for prim in mesh['primitives']:
            assert 'TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
    notes=[
        '# China Swarm Launcher','',
        'The completed facility has a 6 × 6 field of steel covers, a travelling portal crane, three exposed reload banks and a three-bay control shed. The front roof bay and the bridge plates carry most of the team tint.','',
        '## Verified export','',
        f'Blender {bpy.app.version_string} imported `swarm-launcher.glb` into a fresh factory session. The table counts imported triangles, including both alternate states.','',
        f'- {total:,} triangles in total, {total-tris["Scaffold"]-tris["Rubble"]:,} for the completed facility.',
        f'- File size {len(data):,} bytes ({len(data)/1048576:.2f} MiB).',
        f'- Blender bounds {vectorfmt(bbox[0])} to {vectorfmt(bbox[1])}, giving {vectorfmt(V(bbox[1])-V(bbox[0]))} tiles.',
        f'- Rubble reaches {rubble[1][2]:.3f} tiles. Scaffold reaches {bounds([bpy.data.objects["Scaffold"]])[1][2]:.3f} tiles.',
        '- The root is at ground centre (0, 0, 0). The front faces Blender −Y and glTF +Z. The GLB is Y-up.',
        '- Materials are '+', '.join(mnames)+'. The small windows share the Dark material and get their blue-green colour from the atlas.',
        f'- TeamColor covers {coverage:.1f}% of the finished footprint, sampled with an 800 × 800 grid of top-down rays.',
        (f'- One shared UV layout and a packed 2048 × 2048 sRGB base-colour JPEG at quality 88. The image uses bufferView {images[0]["bufferView"]} and has no URI.' if images else '- The base-colour bake failed. Flat PBR colours are used.'),
        '- Roughness uses per-material constants. There are no lights, cameras or animations in the export.','',
        '## Scene graph','', '| Object | Parent | Triangles | Materials |','|---|---|---:|---|',*rows,'',
        'All five meshes are exported visible. For the finished building hide `Scaffold` and `Rubble`. To show construction or destruction alone, display only the corresponding mesh.','',
        '## Moving origins','',
        '| Object | Blender XYZ in tiles | glTF XYZ in tiles | Motion |','|---|---|---|---|',*pivots,'',
        'The lid origin is at the centre of the block’s upper plate. The fixed collars and runway rails stay with Hall. The crane origin is on the deck beneath the bridge, halfway between the rails.','',
        '## Rebuild','', '`/opt/homebrew/bin/blender -b --factory-startup --python build.py`','',
        'The script builds from an empty scene, bakes the atlas, exports the GLB and launches a second Blender process for verification. Both previews use the same 50° camera elevation. Construction is on the left of the states preview and destruction is on the right.','',
        '## Limitations','',
        ('All required parts are included. The optional roughness map was omitted.' if images else 'The atlas could not be baked. The optional roughness map was omitted.'),''
    ]
    (HERE/'NOTES.md').write_text('\n'.join(notes))

def main():
    parts.clear()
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
    if (HERE/'.swarm-atlas.jpg').exists():(HERE/'.swarm-atlas.jpg').unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
        '--python',str(Path(__file__).resolve()),'--','--verify'],cwd=HERE,check=True)
    render_previews(scene,objects)

if __name__=='__main__':
    if '--verify' in sys.argv:verify()
    else:main()
