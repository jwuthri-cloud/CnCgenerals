"""Soviet Engineering Bureau.  Run with Blender 5.3.1 in background mode.
All geometry, charts, weathering, and preview lighting are made here.
"""
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from contextlib import contextmanager
from math import pi, sin, cos, sqrt, atan2, radians, floor, ceil, hypot, tau
import random, os, struct, sys, json, time, subprocess, tempfile
from pathlib import Path

DIR = Path(__file__).resolve().parent
os.chdir(DIR)
GLB = DIR / 'engineering-bureau.glb'
ROOT = 'SovietEngineeringBureau'
PARTS = ['Building','Dish','Scaffold','Rubble']
STACK = (-1.082,-.235,1.963)
AXIS = (.394,-.066,1.506)
names = ['Concrete','Steel','Dark','Earth','Glass','TeamColor']
# Paint recipes are baked into the same UV sheet. Each item has one glTF material.
paint = {
 'c':(0,'938f81'), 'cap':(0,'a39e90'), 'old':(0,'757165'), 'trim':(0,'828077'),
 's':(1,'51563d'), 'light':(1,'66694e'), 'rim':(1,'787a63'), 'army':(1,'3e422e'),
 'tin':(1,'a6a698'), 'dish':(1,'a4a598'), 'pipe':(1,'585949'), 'timber':(1,'826745'),
 'd':(2,'282821'), 'black':(2,'151614'), 'soot':(2,'2c2a26'), 'wire':(2,'383730'),
 'iron':(2,'494842'), 'burnt':(2,'42362a'), 'rust':(2,'704a33'),
 'e':(3,'977e59'), 'bag':(3,'a4916b'), 'bag2':(3,'918260'), 'mud':(3,'7e6546'),
 'g':(4,'526974'), 'lamp':(4,'ffdf94'), 't':(5,'898989'), 'tb':(5,'757575'),
}
rgb={key:tuple(bytes.fromhex(pair[1])) for key,pair in paint.items()}
rng = random.Random(31249)
V = Vector
starttime=time.time()
def log(*what):
    print('BUREAU',round(time.time()-starttime,2),*what,flush=True)

class Batch:
    def __init__(self):
        self.vertices=[]; self.lookup={}; self.faces=[]; self.tags=[]; self.tris=0
    def index(self,v):
        pt=tuple(round(k,6) for k in v)
        if pt not in self.lookup:
            self.lookup[pt]=len(self.vertices)
            self.vertices.append(pt)
        return self.lookup[pt]
    def add(self,pts,tag):
        inds=tuple(dict.fromkeys(self.index(frame @ V(p)) for p in pts))
        if len(inds)<3: return
        self.faces.append(inds); self.tags.append(tag); self.tris+=len(inds)-2
    def tree(self):
        return BVHTree.FromPolygons(self.vertices,self.faces)
parts={n:Batch() for n in PARTS}
frame=Matrix.Identity(4)
@contextmanager
def local(loc, yaw=0, pitch=0, roll=0):
    global frame
    orig=frame
    frame=orig @ Matrix.Translation(V(loc)) @ Matrix.Rotation(yaw,4,'Z') @ Matrix.Rotation(pitch,4,'X') @ Matrix.Rotation(roll,4,'Y')
    try: yield
    finally: frame=orig
def face(pts,tag):
    if tag: target.add(pts,tag)
def count(label): log(label,target.tris)
def rect(w,d,k=0):
    a,b=w/2,d/2
    if k<=0: return [(-a,-b),(a,-b),(a,b),(-a,b)]
    k=min(k,a*.95,b*.95)
    return [(-a+k,-b),(a-k,-b),(a,-b+k),(a,b-k),(a-k,b),(-a+k,b),(-a,b-k),(-a,-b+k)]
def connect(a,b,tag,skip=()):
    for i in range(len(a)):
        if i in skip:continue
        j=(i+1)%len(a)
        face([a[i],a[j],b[j],b[i]],tag[i%len(tag)] if type(tag)==list else tag)
def loft(rings,tags,top=None,bottom=None,skip=()):
    for i in range(len(rings)-1):
        connect(rings[i],rings[i+1],tags[i] if type(tags)==list else tags,skip)
    face(rings[-1],top); face(rings[0][::-1],bottom)
def plate(x,y,w,d,levels,k=0,bottom=None,omit=()):
    # level = (height, inset, material of segment ending here)
    rings=[[(x+a,y+b,z) for a,b in rect(w-2*f,d-2*f,max(.001,k-.50*f) if k else 0)] for z,f,t in levels]
    loft(rings,[r[2] for r in levels[1:]],levels[-1][-1],bottom,omit)
def box(x,y,z,w,d,h,t,k=0,*,slope=0,bevel=0,base=True,top=None,omit=()):
    p=[(z,0,None),(z+h-bevel,slope,t)]
    if bevel:p+=[(z+h,slope+bevel,top or t)]
    plate(x,y,w,d,p,k,t if base else None,omit)
    if top and not bevel:target.tags[-1]=top
def ring(x,y,z,r,n=12,phi=0):
    return [(x+r*cos(tau*j/n+phi),y+r*sin(tau*j/n+phi),z) for j in range(n)]
def lathe(x,y,steps,n=12,bottom=None,cap=True,phi=0):
    rings=[ring(x,y,z,r,n,phi) for z,r,t in steps]
    loft(rings,[t for z,r,t in steps[1:]],steps[-1][-1] if cap else None,bottom)
def cyl(x,y,z,r,h,t,n=12,base=True):
    lathe(x,y,[(z,r,t),(z+h,r,t)],n,t if base else None)
def rod(a,b,r,t,n=6,ends=False,rr=None):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    u=axis.cross(V((0,0,1)) if abs(axis.z)<.9 else V((0,1,0))).normalized()
    v=axis.cross(u)
    ang=pi/4 if n==4 else 0
    vlist=[u*cos(ang+i*tau/n)+v*sin(ang+i*tau/n) for i in range(n)]
    loft([[a+p*r for p in vlist],[b+p*(rr or r) for p in vlist]],t,t if ends else None,t if ends else None)
def beam(a,b,w,t,ends=False):rod(a,b,w*.707107,t,4,ends)
def conduit(path,r,t,n=6):
    # mitered pipe with continuous elbow joins
    path=list(map(V,path)); last=None
    for i,p in enumerate(path):
        v1=(p-path[i-1]).normalized() if i else (path[1]-p).normalized()
        v2=(path[i+1]-p).normalized() if i+1<len(path) else v1
        bis=(v1+v2).normalized()
        if i==0:u=v1.orthogonal().normalized()
        else:u=prev.rotation_difference(bis)@u
        v=bis.cross(u)
        q=[p+r*(u*cos(j*tau/n)+v*sin(j*tau/n)) for j in range(n)]
        if last:connect(last,q,t)
        last=q;prev=bis
def ladder(x,y,z,h,w=.132,step=.085,t='s'):
    for a in (-1,1):
        box(x+a*w/2,y,z,.016,.021,h,t)
        for k in (.04,h-.08):box(x+a*w/2,y+.057,z+k,.014,.124,.014,'iron',base=False)
    for j in range(int(h/step)):
        box(x,y,z+.032+j*step,w,.014,.013,'rim',base=False)
def railing(p,q,z,length=.37,h=.126):
    a=V((*p,z)); b=V((*q,z))
    num=ceil((b-a).length/length)
    for j in range(num+1):
        beam(a.lerp(b,j/num),a.lerp(b,j/num)+V((0,0,h)),.016,'s')
    for m in (h,h*.48):
        beam(a+V((0,0,m)),b+V((0,0,m)),.016 if m==h else .011,'s',True)
def grill(x,y,z,w,d,n=7,t='s'):
    box(x,y,z,w,d,.026,t,base=False)
    box(x,y,z+.026,w-.026,d-.032,.009,'black',base=False)
    pitch=(d-.046)/n
    for j in range(n):
        yy=y-d/2+.023+pitch*(j+.5)
        face([(x-w*.46,yy-pitch*.34,z+.036),(x+w*.46,yy-pitch*.34,z+.036),
              (x+w*.46,yy+pitch*.32,z+.049),(x-w*.46,yy+pitch*.32,z+.049)],'light')
        face([(x-w*.46,yy+pitch*.32,z+.049),(x+w*.46,yy+pitch*.32,z+.049),
              (x+w*.46,yy+pitch*.32,z+.035),(x-w*.46,yy+pitch*.32,z+.035)],'army')
    for xx in (-1,1):
        box(x+xx*(w/2-.013),y,z+.026,.021,d,.026,t,base=False)
def louver(x,y,z,w,h,num):
    with local((x,y,z),pitch=pi/2):
        grill(0,0,0,w,h,num)
def hatch(x,y,z,w,d,t='light'):
    box(x,y,z,w,d,.023,'d',.032,base=False)
    box(x,y,z+.021,w-.008,d-.008,.036,t,.03,bevel=.011,base=False)
    for f in (-1,1):
        box(x+w*f*.279,y+d*.47,z+.037,.045,.024,.026,'iron',base=False)
    conduit([(x-.044,y-.02,z+.056),(x-.044,y-.02,z+.078),(x+.044,y-.02,z+.078),(x+.044,y-.02,z+.056)],.007,'wire',4)
def core(x,y,w,d,z,u,roof,cut,low):
    # Battered outer wall, shadow course, deeply recessed ribbon windows, slab eaves
    wall=u-.19
    f=.113 if low else .054
    plate(x,y,w,d,[(z,0,None),(wall-.034,f,'c'),(wall,f+.015,'cap')],cut,'old')
    box(x,y,wall,w-2*f-.10,d-2*f-.10,u-wall+.003,'army',cut-.035,base=False)
    for j in range(4):
        width,depth=(w,d) if j%2==0 else (d,w)
        b=(depth/2-f-.018)
        span=width-2*f-2*cut+.02
        n=(9 if not j%2 else 8) if low else (7 if not j%2 else 6)
        pitch=span/n
        with local((x,y,0),j*pi/2):
            # Two sloped reveals at the slab and sill, a shared recessed glass plane
            box(0,-b+.02,wall-.004,span,.056,.035,'s',base=False,omit=(2,))
            box(0,-b+.017,u-.024,span,.045,.024,'army',base=False,omit=(2,))
            face([(-span/2,-b+.03,wall+.024),(span/2,-b+.03,wall+.024),
                  (span/2,-b+.03,u-.02),(-span/2,-b+.03,u-.02)],'g')
            for k in range(1,n):
                wide=(k%3==0 if low else k in (2,n-2))
                box(-span/2+pitch*k,-b+.012,wall+.03,.068 if wide else .023,.054,.143,'c' if wide else 's',base=False,omit=(2,4))
            # concrete returns around chamfer
            box(span/2,-b+.01,wall,.092,.06,.19,'c',base=False,omit=(2,))
            box(-span/2,-b+.01,wall,.092,.06,.19,'c',base=False,omit=(2,))
            a=span/2+.025
            k=width/2-f-.01-a
            # Form the corner return as a single mitred pier.
            outline=[(a,-b-.008),(a+k,-b-.008+k),(a+k-.09,-b-.008+k),(a,-b-.008+.09)]
            loft([[(xx,yy,h) for xx,yy in outline] for h in (wall,u)],'c')
    plate(x,y,w-2*f+.08,d-2*f+.08,[(u-.01,.025,None),(u+.017,0,'old'),(roof-.024,0,'c'),(roof,.023,'cap')],cut,'old')
    # slender waterproofing lip
    box(x,y,roof,w-2*f-.025,d-2*f-.025,.017,'trim',cut-.025,base=False,top='c')
    box(x,y,roof+.017,w-2*f-.074,d-2*f-.074,.012,'s',cut-.037,base=False,top='cap')
def edgeplates(x,y,w,d,z,upper):
    for j in range(4):
        a,b=(w,d) if j%2==0 else (d,w)
        with local((x,y,z),j*pi/2):
            span=a-.365
            width=span/3
            for i in (-1,0,1):
                # steel fascia armor wraps onto the slab, with a narrow joint between panels
                box(i*width,-b/2+.038,0,width-.02,.104,.092,'t' if ((i!=0)==upper) else 'trim',base=False,bevel=.009,omit=(2,))
                if not upper and i!=0:
                    for side in (-1,1):
                        box(i*width+(width/2-.054)*side,-b/2+.039,.091,.023,.061,.009,'iron',base=False)
def keep():
    core(0,.028,2.766,2.464,.004,.681,.819,.198,True)
    core(.136,.047,1.756,1.615,.844,1.279,1.408,.16,False)
    edgeplates(0,.028,2.620,2.318,.77,False)
    edgeplates(.136,.047,1.728,1.587,1.359,True)
    # Intermediate armored buttresses
    for j in range(4):
        with local((0,.028,0),j*pi/2):
            dep=1.382 if j%2 else 1.23
            for side in (-1,1):
                x=(.704 if j%2 else .842)*side
                with local((x,-dep-.011,.095),pitch=-.213):
                    box(0,0,0,.164,.092,.449,'trim',base=False)
                    box(0,-.05,.029,.12,.032,.419,'s',base=False,omit=(2,))
def portal():
    # splayed ramp, recess and armored double leaves
    box(0,-1.316,0,1.028,.368,.048,'c',.044,bevel=.008)
    box(0,-1.304,.048,.929,.322,.038,'cap',.035,base=False)
    for x in (-.414,.414):
        box(x,-1.228,.06,.18,.354,.553,'c',.026,slope=.029,base=False)
        box(x,-1.371,.103,.116,.046,.412,'s',base=False,bevel=.007)
        for h in (.152,.432):
            box(x,-1.398,h,.146,.015,.044,'iron',base=False)
    box(0,-1.212,.086,.708,.117,.492,'black',base=False)
    for s in [-1,1]:
        x=s*.158
        box(x,-1.286,.089,.306,.048,.444,'army',base=False)
        box(x,-1.322,.116,.279,.038,.384,'s',.015,bevel=.009,base=False)
        for z in (.15,.365):
            box(x,-1.345,z,.229,.012,.109,'light',base=False,omit=(2,))
            box(x+s*.119,-1.356,z-.004,.076,.025,.036,'iron',base=False)
        box(s*.039,-1.354,.266,.039,.027,.071,'d',base=False)
        box(s*.039,-1.373,.273,.012,.019,.058,'rim',base=False)
    box(0,-1.28,.517,.738,.16,.056,'s',base=False)
    for x in (-.236,.236):
        box(x,-1.368,.521,.137,.05,.052,'wire',base=False)
        box(x,-1.398,.529,.111,.017,.035,'lamp',base=False)
        for i in (-1,0,1):
            box(x+.03*i,-1.41,.527,.007,.012,.039,'iron',base=False,omit=(2,))
    box(0,-1.254,.578,1.122,.457,.116,'c',.06,bevel=.022,top='cap')
    box(0,-1.313,.694,.904,.25,.022,'s',.042,base=False)
    for x in (-.219,.219):
        box(x,-1.316,.716,.42,.21,.018,'t',.024,base=False)
    for s in [-1,1]:
        for j in range(4):
            box(s*(.066+.093*j),-1.397,.086,.013,.118,.006,'old',base=False)
def berms():
    # Four irregular banks continuous around three corners; a gap faces the entrance.
    path=[(.532,-1.44),(1.105,-1.5),(1.5,-1.105),(1.5,1.14),(1.14,1.5),
          (-1.14,1.5),(-1.5,1.14),(-1.5,-1.105),(-1.105,-1.5),(-.532,-1.44)]
    tops=[]; mids=[]; foot=[]
    for i,(p,q) in enumerate(zip(path,path[1:])):
        a=V(p);b=V(q)
        n=ceil((b-a).length/.174)
        for j in range(n+int(i==len(path)-2)):
            v=a.lerp(b,j/n)
            u=v.x/1.5;w=v.y/1.5
            r=rng.random()*.078
            h=.307+.07*sin(5*v.x-6*v.y)+rng.uniform(-.061,.052)
            if j==0 and i==0 or (j==n):h=.07
            foot.append((v.x-u*r,v.y-w*r,0))
            mids.append((v.x-u*(.10+r*.6),v.y-w*(.158+r*.6),h*.59))
            tops.append((v.x-.244*u,v.y-.407*w,h))
    for j in range(2):
        m=max(range(len(foot)),key=lambda i:foot[i][j])
        k=min(range(len(foot)),key=lambda i:foot[i][j])
        for a,f in [(m,1.5),(k,-1.5)]:
            v=list(foot[a]);v[j]=f;foot[a]=tuple(v)
    for lo,hi in ((foot,mids),(mids,tops)):
        for j in range(len(lo)-1):
            a,b,c,d=lo[j],lo[j+1],hi[j+1],hi[j]
            if rng.random()<.5:a,b,c,d=b,c,d,a
            face([a,b,c],'e');face([a,c,d],'e')
    for s in [-1,1]:
        with local((s*.859,-1.312,0),s*.048):
            bagwall(3,3)
    for s in [-1,1]:
        with local((1.388,s*.384,0),pi*.5):
            bagwall(3,3)
def bagwall(num,rows):
    for j in range(rows):
        n=num-j%2
        for k in range(n):
            with local(((k-(n-1)/2)*.215,rng.uniform(-.013,.013)+.014*j,.088*j),rng.uniform(-.13,.13),rng.uniform(-.14,.14) if j else 0):
                t=rng.choice(['bag','bag2'])
                outline=[(-.112,-.034),(-.093,-.08),(.096,-.08),(.113,-.035),(.098,.074),(-.099,.074)]
                rings=[[(x*a,y*a,z) for x,y in outline] for a,z in [(.87,0),(1.04,.051),(.84,.096)]]
                loft(rings,t)
                for i in range(6):face([rings[2][i-1],rings[2][i],(0,0,.12)],t)
def generator():
    with local((STACK[0],STACK[1],0)):
        box(.024,.162,.84,.605,1.391,.336,'c',.058,slope=.028,base=False)
        box(.024,.162,1.143,.633,1.407,.084,'cap',.055,base=False,bevel=.018)
        louver(.02,-.502,1.01,.428,.202,6)
        with local((-.243,.155,.99),-pi/2):
            for x in (-.266,.266):louver(x,0,0,.47,.192,6)
        grill(.034,.564,1.227,.365,.41,9)
        cyl(0,0,1.227,.264,.052,'trim',16,False)
        lathe(0,0,[(1.268,.236,None),(1.314,.236,'army'),(1.317,.204,'s'),
            (1.402,.181,'s'),(1.719,.166,'s'),(1.835,.171,'army'),(1.916,.183,'soot'),
            (1.927,.204,'d'),(STACK[2],.204,'soot'),(STACK[2],.151,'iron'),
            (1.878,.149,'black'),(1.236,.14,'black')],20)
        for z,r,t in [(1.39,.195,'t'),(1.601,.184,'t'),(1.806,.182,'tb')]:
            lathe(0,0,[(z,r-.018,None),(z,r,t),(z+.032,r,t),(z+.032,r-.018,t)],16,cap=False)
        for s in (-1,1):
            x=s*.088
            conduit([(x,-.354,1.22),(x,-.354,1.33),(x,-.294,1.39),(x,-.125,1.39)],.039,'light',8)
            cyl(x,-.354,1.227,.052,.029,'army',8,False)
            rod((x,-.266,1.39),(x,-.239,1.39),.047,'iron',8)
def receiver():
    global target
    x,y,z=AXIS
    cyl(x,y,1.437,.282,.039,'trim',20,False)
    cyl(x,y,1.476,.239,.03,'d',20,False)
    target=parts['Dish']
    # Complete mobile azimuth table with two trunnions
    with local((x,y,0),-.39):
        lathe(0,0,[(z,.227,None),(z+.032,.227,'s'),(z+.072,.19,'light')],20,'army')
        box(0,0,1.564,.492,.207,.079,'army',.033)
        for s in (-1,1):
            xx=s*.207
            with local((xx,0,0)):
                box(0,0,1.593,.082,.228,.22,'t',slope=.024,base=False)
                rod((-.065,0,1.8),(.065,0,1.8),.088,'s',12,True)
                rod((s*.065,0,1.8),(s*.076,0,1.8),.058,'iron',10,True)
        # Local +Z is the reflector's optical axis. Faceted spun skin over pressed ribs.
        with local((0,0,1.802),pitch=radians(44)):
            cyl(0,0,-.077,.178,.168,'s',16)
            cyl(0,0,.057,.241,.051,'army',16)
            n=32
            def depth(r):return .098+.152*(r/.561)**2
            front=[.561,.456,.337,.221,.106]
            lathe(0,0,[(.068,.114,None)]+[(depth(r)-.026,r,'light') for r in reversed(front[:-1])]+
                  [(.253,.572,'army'),(.268,.572,'s'),(.268,.54,'light'),(.259,.537,'army'),(.241,.535,'iron')]+
                  [(depth(r),r,'dish') for r in front[1:]],n,'army')
            for j in range(16):
                with local((0,0,0),j*tau/16):
                    for a,b in ((.176,.345),(.345,.555)):
                        beam((a,0,depth(a)-.041),(b,0,depth(b)-.033),.026,'s')
                    # fine joints in the steel panels
                    for a,b in zip(front[1:],[.534]+front[1:]):
                        face([(a,-.002,depth(a)+.001),(b,-.003,depth(b)+.0009),
                              (b,.003,depth(b)+.0009),(a,.002,depth(a)+.001)],'trim')
            cyl(0,0,.096,.096,.019,'s',16,False)
            cyl(0,0,.112,.065,.018,'d',12,False)
            for j in range(4):
                with local((0,0,0),pi/4+j*pi/2):
                    rod((.468,0,.194),(.047,0,.575),.012,'wire',6)
                    cyl(.465,0,.196,.028,.03,'s',8,False)
            lathe(0,0,[(.448,.087,None),(.473,.087,'iron'),(.525,.045,'army'),(.535,.071,'s'),
                   (.622,.071,'s'),(.629,.051,'rim'),(.682,.051,'iron'),(.692,.043,'rim')],12,'d')
    target=parts['Building']
def tower():
    with local((-.468,.461,1.437)):
        box(0,0,0,.459,.474,.179,'c',.032,slope=.022,base=False)
        box(0,0,.165,.46,.481,.043,'s',.032,base=False)
        louver(0,-.216,.084,.28,.109,4)
        for i in range(4):
            with local((0,0,0),i*pi/2):
                beam((-.174,-.174,.191),(-.131,-.131,.601),.041,'light')
                for s in (-1,1):
                    beam((s*.164,-.166,.222),(-s*.13,-.133,.574),.021,'s')
                beam((-.154,-.154,.4),(.154,-.154,.4),.018,'iron')
        box(0,0,.579,.475,.475,.049,'army',.044,base=False,top='t')
        for i in range(4):
            with local((0,0,0),i*pi/2):
                if i==0:continue
                railing((-.209,-.208),(.209,-.208),.628,length=.45,h=.102)
        # Tracking instruments above platform
        box(-.044,.052,.628,.169,.166,.148,'s',base=False,bevel=.015)
        box(-.049,.052,.758,.191,.188,.035,'light',base=False)
        cyl(-.077,.083,.791,.028,.049,'iron',8,False)
        cyl(-.077,.083,.839,.008,.115,'wire',6,False)
        cyl(.119,.092,.628,.018,.184,'rim',8,False)
        cyl(.119,.092,.812,.008,.091,'wire',6,False)
        box(.121,-.053,.642,.108,.104,.094,'t',base=False)
        rod((.12,-.088,.692),(.12,-.141,.692),.033,'d',8,True)
        box(-.083,-.045,.302,.184,.127,.184,'s',base=False)
        ladder(-.032,-.272,0,.723,.136,.074)
def facilities():
    # Paired cables in stepped trays, steel covers and straps
    def tray(a,b,z):
        v=V(b)-V(a)
        with local((*a,z),atan2(v.y,v.x)):
            l=v.length
            box(l*.5,0,0,l,.115,.018,'iron',base=False)
            for side in (-1,1):
                box(l*.5,side*.054,.017,l,.012,.028,'rim',base=False)
                rod((0,.021*side,.034),(l,.021*side,.034),.017,'d',6)
            for j in range(round(l/.18)):
                box((j+.5)*.18,0,.042,.024,.122,.012,'s',base=False)
    tray((-.342,.337),(-.342,-.311),1.437)
    tray((-.358,-.302),(.097,-.302),1.437)
    tray((.07,-.303),(.302,-.107),1.437)
    tray((-.34,-.308),(-.34,-.513),1.437)
    box(-.34,-.512,1.437,.238,.171,.101,'s',.021,bevel=.011,base=False)
    box(-.34,-.515,1.539,.184,.12,.011,'light',base=False)
    for s in (-1,1):
        conduit([(-.34+.029*s,-.586,1.486),(-.34+.029*s,-.775,1.486),
           (-.34+.029*s,-.83,1.42),(-.34+.029*s,-.83,.957),(-.34+.029*s,-.874,.912),
           (-.34+.029*s,-1,.912)],.024,'wire',6)
    box(-.34,-.987,.848,.214,.132,.102,'s',base=False)
    for z in (1.004,1.313):
        box(-.34,-.787,z,.139,.162,.034,'light',base=False)
    hatch(.126,.565,1.437,.268,.296)
    grill(.639,.521,1.437,.372,.374,8)
    hatch(.674,-.524,1.437,.339,.19)
    # Air handling and access on the lower level
    for i in range(2):
        grill(1.115,.066+i*.489,.848,.244,.426,10)
    hatch(.629,-.907,.848,.44,.229)
    with local((1.084,-.445,.847),pi/2):
        ladder(0,.02,0,.659,.157,.083)
    railing((.16,-1.059),(.942,-1.059),.846)
    railing((1.212,-.751),(1.212,.117),.846)
    railing((-.606,1.096),(.656,1.096),.846)
    for i in range(3):
        y=.926+i*.062
        conduit([(-.99,.593,1.126),(-.99,y-.043,1.126-i*.052),(-.916,y,1.015-i*.052),
                 (-.314,y,1.015-i*.052),(-.249,y-.06,1.015-i*.052),(-.249,.78,1.015-i*.052)],.026,'pipe',6)
    with local((0,1.234,.08),pi):ladder(.605,-.07,.012,.865,.144)
    # side intake and a service conduit
    with local((1.277,.028,.023),pi/2):
        louver(.02,0,.308,.58,.151,5)
        for s in (-1,1):
            box(s*.868,.0,.345,.196,.064,.123,'s',base=False)
            box(s*.868,-.038,.378,.128,.026,.041,'d',base=False)
def finished():
    global target
    target=parts['Building']
    for f in (keep,portal,berms,generator,tower,facilities,receiver):
        f();count(f.__name__)
    log('Dish',parts['Dish'].tris)
def lin(ch):
    f=ch/255
    return f/12.92 if f<=.04045 else ((f+.055)/1.055)**2.4
def srgb(v):return tuple(lin(x) for x in v)+(1,)
def material(name,color,rough):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=srgb(color)
    bs.inputs['Roughness'].default_value=rough
    m.diffuse_color=srgb(color)
    return m
def object_for(name,parent,origin=(0,0,0),mesh=None):
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent=parent
    obj.location=origin
    return obj
def assemble():
    objs={}
    root=object_for(ROOT,None)
    rough=[.86,.81,.88,.93,.47,.8]
    mats=[material(name,(255,255,255),rough[i]) for i,name in enumerate(names)]
    for p,b in parts.items():
        if not b.faces:continue
        mesh=bpy.data.meshes.new(p)
        piv=V(AXIS if p=='Dish' else (0,0,0))
        mesh.from_pydata([V(v)-piv for v in b.vertices],[],b.faces)
        mesh.update()
        for m in mats:mesh.materials.append(m)
        for poly,k in zip(mesh.polygons,b.tags):
            poly.material_index=paint[k][0]
        b.obj=objs[p]=object_for(p,objs['Building'] if p=='Dish' else root,piv,mesh)
    object_for('Smoke',objs['Building'],STACK)
    bpy.context.view_layer.update()
    return objs,mats
def desert():
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.001))
    mat=material('Set dressing',(173,146,110),.96)
    bpy.context.object.data.materials.append(mat)
    nodes=mat.node_tree.nodes; link=mat.node_tree.links.new
    p=nodes.get('Principled BSDF')
    co=nodes.new('ShaderNodeTexCoord').outputs['Object']
    def sandstone(scale,detail,rough):
        n=nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        link(co,n.inputs['Vector'])
        return n.outputs['Fac']
    large=sandstone(1.85,7,.74)
    grit=sandstone(117,3,.72)
    mix=nodes.new('ShaderNodeMixRGB')
    mix.inputs[0].default_value=.34
    link(large,mix.inputs[1]);link(grit,mix.inputs[2])
    c=nodes.new('ShaderNodeValToRGB')
    lo,hi=c.color_ramp.elements
    lo.position=.313;lo.color=srgb((113,86,60))
    hi.position=.709;hi.color=srgb((196,172,135))
    link(mix.outputs[0],c.inputs[0]);link(c.outputs[0],p.inputs['Base Color'])
    bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.53;bump.inputs['Distance'].default_value=.004
    link(grit,bump.inputs['Height']);link(bump.outputs[0],p.inputs['Normal'])
def previews(objs):
    sc=bpy.context.scene
    sc.render.engine='CYCLES';sc.cycles.device='CPU'
    sc.cycles.samples=10;sc.cycles.use_denoising=True
    sc.cycles.max_bounces=4;sc.cycles.diffuse_bounces=2
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
    sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=-.07
    sc.world=bpy.data.worlds.new('Dust sky');sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.73,.825,1,1);bg.inputs[1].default_value=.76
    sun=bpy.data.lights.new('High sun','SUN');sun.energy=4.15;sun.angle=radians(2.14)
    sun.color=(1,.917,.79)
    light=object_for('Sun',None,(0,0,5),sun)
    light.rotation_euler=V((.49,.42,-1.05)).to_track_quat('-Z','Y').to_euler()
    desert()
    cam=bpy.data.cameras.new('RTS');cam.type='ORTHO'
    sc.camera=object_for('Cam',None,mesh=cam)
    a=radians(29);e=radians(50)
    to_cam=V((sin(a)*cos(e),-cos(a)*cos(e),sin(e)))
    right=V((cos(a),sin(a),0))
    sc.camera.rotation_euler=to_cam.to_track_quat('Z','Y').to_euler()
    sc.camera.location=V((0,0,.739))+to_cam*15
    def expose(path,width,height,span):
        cam.ortho_scale=span
        sc.render.resolution_x=width;sc.render.resolution_y=height
        sc.render.filepath=str(DIR/(path+'.png'))
        bpy.ops.render.render(write_still=True)
    for k in ['Scaffold','Rubble']:
        if k in objs:objs[k].hide_render=True
    expose('preview',1600,1472,4.72)
    if 'Rubble' in objs:
        for k in ['Scaffold','Rubble']:objs[k].hide_render=False
        objs['Building'].location=-right*4.12
        objs['Rubble'].location=right*4.12
        sc.camera.location=V((0,0,.711))+to_cam*15
        expose('preview-states',3000,1050,12.84)
def construction():
    global target
    target=parts['Scaffold']
    box(0,.01,0,2.952,2.892,.096,'old',.231,bevel=.022,top='c')
    box(0,-1.287,0,.984,.409,.129,'cap',.044)
    box(0,.028,.096,2.752,2.457,.382,'c',.196,slope=.095,base=False)
    box(0,-1.17,.123,.711,.067,.355,'d',base=False)
    for x in (-.434,.434):
        box(x,-1.233,.126,.152,.316,.484,'c',.026,slope=.018,base=False)
    for j in range(4):
        with local((0,.028,0),j*pi/2):
            a,b=(1.234,1.084) if j%2==0 else (1.084,1.234)
            for x in [-a+.147,0,a-.147]:
                box(x,-b,.478,.122,.093,.22,'trim',base=False)
            # Shutter boards, walers and angled shores
            with local((0,-b-.137,.096),pitch=-.235):
                for s in (-1,1):
                    w=a-.551 if j==0 else a-.19
                    x=s*(a-.165-w/2)
                    box(x,0,0,w-.009,.048,.461,'timber',base=False)
                    for y in (.076,.347):
                        box(x,-.033,y,w,.027,.045,'army',base=False)
                    for k in range(3):
                        xx=x+(k-1)*(w-.111)/2
                        box(xx,-.055,0,.039,.034,.485,'light',base=False)
            for s in (-1,1):
                for i in range(2):
                    xx=(.39+.49*i)*s
                    beam((xx,-b-.244,.091),(xx,-b-.094,.427),.038,'s')
    # Deck cast in pours. Rear wing reaches the next level first.
    box(0,.028,.676,2.58,2.272,.124,'c',.202,top='cap')
    box(-1.003,.153,.80,.484,1.234,.288,'c',.058,slope=.034,base=False)
    cyl(-1.082,-.235,1.088,.18,.076,'iron',12,False)
    cyl(-1.082,-.235,1.164,.135,.006,'black',12,False)
    box(.13,.759,.80,1.726,.144,.454,'c',base=False)
    box(-.64,.062,.8,.159,1.32,.454,'c',base=False)
    box(.91,.403,.8,.156,.666,.414,'c',base=False)
    box(.334,-.616,.8,1.298,.142,.218,'c',base=False)
    for i in range(11):
        x=.137+(i-5)*.149
        beam((x,.75,1.25),(x,.75,rng.uniform(1.347,1.531)),.014,'rust',True)
        beam((x,-.615,.902),(x,-.615,rng.uniform(1.119,1.386)),.014,'iron',True)
    for z in (1.086,1.145):
        beam((-.612,-.6,z),(.91,-.6,z),.012,'iron')
    for i in range(7):
        y=.132+(i-3)*.196
        beam((-.65,y,1.21),(-.65,y,1.454),.016,'iron')
    for z in (1.299,1.393):
        beam((-.653,-.537,z),(-.653,.752,z),.013,'iron')
    # Inner mould for second floor. Props butt against the forms.
    for i in range(5):
        x=-.428+i*.287
        box(x,.663,.8,.275,.056,.498,'timber',base=False)
        box(x,.615,.801,.047,.043,.501,'light',base=False)
        beam((x,.56,1.181),(x,.286,.8),.037,'light')
    for z in (.884,1.167):
        box(.107,.578,z,1.42,.046,.051,'army',base=False)
    for j in range(4):
        with local((0,.028,0),j*pi/2):
            # modular two-level scaffold
            inner=1.185 if j%2==0 else 1.262
            outer=inner+.193
            height=1.327 if j in (1,2) else 1.035
            a=1.09 if j%2==0 else .945
            n=4 if j!=3 else 2
            if j==3:a=.764
            xs=[-a+i*2*a/n for i in range(n+1)]
            for x in xs:
                for d in (inner,outer):
                    beam((x,-d,.078),(x,-d,height if d==outer else .903),.024,'pipe',True)
                beam((x,-inner,.821),(x,-outer,.821),.027,'iron')
            for z in (.37,.802,height-.018):
                beam((-a,-outer,z),(a,-outer,z),.024,'light',True)
            for i in range(n):
                if j==0 and i in (1,2):continue
                beam((xs[i],-outer,.156),(xs[i+1],-outer,.806),.018,'rim')
                beam((xs[i+1],-outer,.156),(xs[i],-outer,.806),.018,'rim')
            for y in (inner+.049,outer-.049):
                box(0,-y,.835,2*a+.106,.088,.032,'timber')
    with local((1.459,-.265,.097),pi/2):
        ladder(0,0,0,.949,.175,.094)
    # stock of cast panels and loose planking
    for i in range(3):
        box(.271,-.155,.8+i*.07,.59,.318,.059,'cap',base=False)
        for s in [-1,1]:
            box(.27+s*.198,-.155,.859+i*.07,.045,.296,.014,'timber',base=False)
    count('construction')
def broken(x,y,z,rx,ry,depth,mat,n=6,angle=0,tilt=0,roll=0):
    with local((x,y,z),angle,tilt,roll):
        pts=[]
        for i in range(n):
            a=tau*(i+.03+rng.uniform(-.188,.188))/n
            q=rng.uniform(.74,1.06)
            pts.append((q*cos(a)*rx,q*sin(a)*ry))
        lower=[(a,b,0) for a,b in pts]
        upper=[(a*rng.uniform(.73,1.1),b*rng.uniform(.78,1.11),depth) for a,b in pts]
        connect(lower,upper,'old' if mat in ('c','cap') else mat)
        face(upper,mat);face(lower[::-1],'burnt')
def destroyed():
    global target
    target=parts['Rubble']
    box(0,0,0,2.932,2.847,.032,'burnt',.292)
    # irregular burnt mound and collapsed floor
    rings=[]
    for z,rx,ry in [(.022,1.435,1.389),(.122,1.24,1.203),(.29,.907,.839),(.391,.526,.439)]:
        row=[]
        for i in range(20):
            a=i*tau/20
            r=rng.uniform(.81,1.02)
            row.append((r*rx*cos(a),r*ry*sin(a),z*rng.uniform(.77,1.18)))
        rings.append(row)
    for a,b in zip(rings,rings[1:]):
        for j in range(20):
            face([a[j-1],a[j],b[j]],rng.choice(['burnt','mud','soot']))
            face([b[j],b[j-1],a[j-1]],rng.choice(['burnt','mud','soot']))
    for i in range(20):face([rings[-1][i-1],rings[-1][i],(0,0,.412)],'burnt')
    for j in range(4):
        with local((0,.028,0),pi*j/2):
            a,b=(1.108,1.108) if j%2==0 else (.986,1.238)
            edges=[]
            for i in range(13):
                x=-a+i*2*a/12
                m=(.66 if j==2 else .45)*(.61+.37*sin(2.86*x+j*1.62))
                if j==0 and abs(x)<.448:m=.066
                z=m*rng.uniform(.72,1.16)
                xx=x+rng.uniform(-.047,.047)
                loop=[(x,-b-.09,.029),(x,-b+.093,.029),(xx,-b+.073+.123*z,z*.871),(xx,-b-.069+.123*z,z)]
                edges.append(loop)
                if i%3==1 and (j or abs(x)>.44):
                    conduit([(xx,-b+.049,z*.694),(xx,-b+.062,z+.113),(xx+.085,-b+.072,z+.184),(xx+.136,-b+.1,z+.19)],.009,'rust',4)
            loft(edges,[['soot','old','c','old'] for _ in range(12)],'old','old')
    for x in [-.401,.421]:
        box(x,-1.226,.029,.153,.239,.326 if x<0 else .172,'c',.024,slope=.018,base=False)
    box(0,-1.306,0,.925,.356,.042,'old',.05)
    with local((-.015,-1.155,.105),.174,.197):
        box(0,0,0,.53,.451,.047,'army')
        for x in (-.131,.131):
            box(x,0,.047,.22,.424,.024,'s',base=False)
    # Large collapsed courses with exposed bent reinforcement
    for x,y,z,a,p,r,s in [( .648,.027,.294,-.34,.32,.395,.56),(-.276,.752,.342,-.125,-.215,.037,.574),
            (-.365,-.239,.308,.07,-.12,-.236,.52),(.403,-.802,.204,.15,.416,.24,.431),
            (.272,.425,.43,.883,-.111,.45,.476),(-.952,.359,.205,-.5,.29,-.28,.33)]:
        broken(x,y,z,s,.63*s,.147,'c',7,a,p,r)
        with local((x,y,z),a,p,r):
            for i in (-.091,.065):
                conduit([(s*.4,i,.082),(s*.873,i,.081),(s*1.112,i+.024,.16),(s*1.216,i+.061,.166)],.01,'iron',4)
    for i in range(72):
        x=rng.uniform(-1.264,1.264)
        y=rng.uniform(-1.27,1.27)
        f=hypot(x,y)
        z=max(.028,.416-.32*f)
        r=min(.175,.086+.24*z)*rng.uniform(.337,1.15)
        t=rng.choice(['old','c','trim','burnt','soot','mud','cap'])
        broken(x,y,z,r,r*rng.uniform(.53,1),rng.uniform(.61,1.2)*r,t,rng.choice([4,5,6]),rng.random()*tau,
               rng.uniform(-.11,.11),rng.uniform(-.137,.137))
    # Identifiable exhaust, snapped below the second band, lying towards the door
    with local((-.645,-.047,.542),-.251,radians(99)):
        lathe(0,0,[(0,.175,None),(.361,.166,'army'),(.547,.173,'soot'),(.667,.179,'soot'),
                   (.678,.205,'d'),(.708,.205,'soot'),(.708,.15,'iron'),(.039,.143,'black')],14,'burnt')
        for z in (.119,.438):
            lathe(0,0,[(z,.161,None),(z,.185,'iron'),(z+.029,.185,'tb'),(z+.029,.157,'iron')],14,cap=False)
    # Twisted remains of the tower
    with local((.034,.026,.457),.52,.37,-.67):
        for i in range(4):
            with local((0,0,0),i*pi/2):
                beam((-.176,-.176,-.135),(-.099,-.101,.58),.032,'army',True)
                beam((-.16,-.16,0),(.10,-.10,.556),.019,'iron')
                beam((.16,-.16,0),(-.10,-.10,.556),.016,'pipe')
        box(0,0,.552,.281,.306,.052,'soot')
    # Set the small fragments down on the actual collapsed surface.
    heap=target.tree()
    for j in range(46):
        for trial in range(20):
            x=rng.uniform(-1.337,1.337);y=rng.uniform(-1.317,1.317)
            p,n,i,_=heap.ray_cast((x,y,2),(0,0,-1))
            if p is not None and n.z>.54 and p.z<.49:break
        else:continue
        r=rng.uniform(.027,.086)
        corners=[(x+cos(a*1.571+j)*r*rng.uniform(.55,1.),y+sin(a*1.571+j)*r*rng.uniform(.48,.9),p.z-.014) for a in range(4)]
        apex=(x+.24*r,y+.11*r,p.z+.77*r)
        t=rng.choice(['old','soot','c','trim','burnt'])
        for k in range(4):face([corners[k-1],corners[k],apex],t)
        face(corners[::-1],t)
    count('destroyed')
# -----------------------------------------------------------------------------
# Direct diffuse bake. The generator works in physical coordinates rather than
# relying on random UV placement to give each surface its own pattern.
SIZE=2048
GUTTER=3
def clamp(n):return max(0.,min(1.,n))
def byte(n):return 0 if n<0 else 255 if n>=255 else int(n)
def grain(x,y,z):
    return noise.noise((x,y,z),noise_basis='PERLIN_NEW')
class Chart:
    def __init__(self,b,i,poly,mult):
        self.b=b; self.i=i;self.tag=b.tags[i]
        self.mat=paint[self.tag][0]
        ps=[V(b.vertices[v]) for v in b.faces[i]]
        self.normal=n=poly.normal.copy()
        if n.length<.95:raise ValueError((i,ps))
        edges=[p-ps[j-1] for j,p in enumerate(ps)]
        # Long, narrow surfaces retain resolution along their principal edge.
        u=max(edges,key=lambda e:e.length_squared)
        v=n.cross(u).normalized()
        u=v.cross(n).normalized()
        self.ux=u;self.uy=v
        coords=[(u.dot(p),v.dot(p)) for p in ps]
        x,y=map(min,zip(*coords)); w,h=map(max,zip(*coords))
        self.w=w-x;self.h=h-y
        self.pt=u*x+v*y+n*(n.dot(ps[0]))
        self.corners=[((a-x)/self.w,(c-y)/self.h) for a,c in coords]
        c=sum(ps,V((0,0,0)))/len(ps)
        self.center=c
        # Lower density underneath and on occluded surfaces. UVs are unique
        # even for hidden caps, narrow chamfers and construction fragments.
        if n.z<-.65:mult*=.23
        if min(self.w,self.h)<.034:mult*=.76
        if b==parts['Building'] and n.z>.99 and round(c.z,3) in [.491,.684,1.089,1.282,.819,.836,1.408,1.425,1.176]:mult*=.235
        if self.w*self.h>.04 and not (b==parts['Building'] and abs(n.z)<.8):
            hit,hn,idx,dist=b.tree_for_bake.ray_cast(c+n*.0005,n,.052)
            if idx is not None:
                if dist<.008:mult*=.33
                elif self.w*self.h>1.2:mult*=.57
        if self.mat==0 and self.w*self.h>.21 and n.z>.95:mult*=.94
        if self.tag=='dish':mult*=1.50
        if self.mat==5 or (self.mat==0 and abs(n.z)<.7):mult*=1.21
        if self.tag in ['d','black','g','wire']:mult*=.71
        self.scale=mult
    def uv(self):
        return [((self.x+GUTTER+a*self.dx)/SIZE,(self.y+GUTTER+b*self.dy)/SIZE) for a,b in self.corners]
    def ao(self):
        # A coarse bent-surface occlusion field per chart. Moving dish and
        # building get separate trees so there is no baked-in dish shadow.
        n=self.normal
        if n.z<-.55 or self.tag in ('lamp','black'):return 1,1,[[.94,.94],[.94,.94]]
        u,v=self.ux,self.uy
        nx=min(ceil(self.dx/4),max(1,ceil(self.w*41)))
        ny=min(ceil(self.dy/4),max(1,ceil(self.h*41)))
        tree=self.b.tree_for_bake
        low=self.pt+n*.001
        dirs=[]
        for j in range(12):
            c=(.18+.8*((j+1)/12))**.76
            a=j*2.39996+.483*self.i
            dirs.append(c*n+sqrt(1-c*c)*(cos(a)*u+sin(a)*v))
        grid=[]
        xvec=self.w*u/nx
        for j in range(ny+1):
            row=[];q=low+v*(self.h*j/ny)
            for k in range(nx+1):
                p=q+xvec*k
                shade=0.
                for direction in dirs:
                    d=tree.ray_cast(p,direction,.205)[3]
                    if d is not None:shade+=1.-d*4.872
                row.append(1.-.44*shade/len(dirs))
            grid.append(row)
        return nx,ny,grid
def pack_atlas():
    charts=[]
    for key,f in zip(PARTS,[1.,1.03,.58,.65]):
        b=parts[key]
        b.tree_for_bake=b.tree()
        mesh=b.obj.data
        for i,p in enumerate(mesh.polygons):
            charts.append(Chart(b,i,p,f))
    def arrange(scale):
        for c in charts:
            c.dx=max(2,round(c.w*scale*c.scale));c.dy=max(2,round(c.h*scale*c.scale))
        # descending shelf heights with first-fit backfill
        shelves=[]; y=0
        for c in sorted(charts,key=lambda a:(a.dy,a.dx),reverse=True):
            w,h=c.dx+2*GUTTER,c.dy+2*GUTTER
            if w>SIZE:return False
            for shelf in shelves:
                if shelf[0]+w<=SIZE:
                    c.x,c.y=shelf;shelf[0]+=w
                    break
            else:
                if y+h>SIZE:return False
                c.x,c.y=0,y
                shelves.append([w,y]);y+=h
        return True
    lo=12;hi=490
    while lo+1<hi:
        m=(lo+hi)//2
        if arrange(m):lo=m
        else:hi=m
    assert arrange(lo)
    log('atlas',len(charts),'charts, density',lo,'pixels / tile, used area',sum(c.dx*c.dy for c in charts))
    for b in parts.values():b.uv=b.obj.data.uv_layers.new(name='UVMap')
    for c in charts:
        p=c.b.obj.data.polygons[c.i]
        for j,uv in zip(p.loop_indices,c.uv()):c.b.uv.data[j].uv=uv
    return charts
def fissures(c,pixels,rd):
    # Branching shrinkage cracks. Generate in chart coordinates after the
    # board-form pattern so cracks also break across neighbouring boards.
    if c.mat or c.w<.24 or c.h<.078 or c.dy<12:return
    dx,dy=c.dx,c.dy
    def draw(x,y,angle,num,weight,branch):
        for step in range(num):
            if x<0 or y<0 or x>=dx or y>=dy:return
            ang=angle+rd.uniform(-.93,.93)
            if rd.random()<.13:angle+=rd.uniform(-.5,.5)
            px=int(x);py=int(y);w=weight*(1.-.79*step/num)
            idx=3*((c.y+GUTTER+py)*SIZE+c.x+GUTTER+px)
            for k in range(3):
                pixels[idx+k]=byte(pixels[idx+k]*(1.-w))
                pixels[idx+k+3]=byte(pixels[idx+k+3]+14*w)
            if branch and rd.random()<.042:
                draw(x,y,angle+rd.choice([-.87,1.14]),rd.randint(6,15),w*.62,False)
            x+=1.07*cos(ang);y+=1.07*sin(ang)
    for i in range(int(c.w*c.h*5+.8)+int(c.w>.6)):
        xx=rd.random()*dx
        top=rd.random()<.58
        draw(xx,dy-.3 if top else .3,(-1 if top else 1)*rd.uniform(.65,2.57),
             rd.randint(12,58),rd.uniform(.33,.61),True)

def texture_chart(c,base,rm,rd):
    t=c.tag;m=c.mat
    rubble=c.b==parts['Rubble']
    R,G,B=rgb[t]
    normal=c.normal;up=normal.z
    rough=(218,203,221,231,123,204)[m]
    dx,dy=c.dx,c.dy
    ax,ay,az=c.ux*c.w/dx; bx,by,bz=c.uy*c.h/dy
    ox,oy,oz=c.pt
    nx,ny,grid=c.ao()
    tall=abs(up)<.56
    top=up>.76
    low=min(c.w,c.h)
    # Surface-specific discoloration. Vertical streaks use horizontal world
    # coordinates and a slow vertical frequency for continuous run-off.
    salt=rd.uniform(-1,1)
    shift=salt*(7 if rubble else (4 if (m in (1,3,5) or t=='dish') else 1.7))
    if t in ('lamp','black','g'):shift*=.4
    if t=='dish':
        shift+=4*cos(16*atan2(c.center.y-AXIS[1],c.center.x-AXIS[0]))
    if rubble:shift-=9.
    if m==1:shift+=max(0,up)*5
    if m==0:shift-=5
    shift-=5 if up<-.1 else 0
    patina=(m in (1,5)) and t not in ('timber','dish')
    big=low>.034
    longwall=(c.w>.17 and c.h>.078 and tall)
    bolts=patina and ((m==5 and c.w>.24 and low>.055) or (t in ('s','light') and low>.092 and c.w>.155 and len(c.corners)<=8))
    left=c.w*.5-.031;bottom=c.h*.5-.024
    vertical_steel=longwall and patina
    pitch=.101
    # Grid of rough planed shutter boards with intermittent butt joints
    zmax=max(c.b.vertices[j][2] for j in c.b.faces[c.i])
    stepx=c.w/dx;stepy=c.h/dy
    # offset UV boundaries by a half texel, dilate edge values into gutters
    for j in range(dy):
        v=j+.5; yf=v*stepy
        x=ox+ax*.5+bx*v;y=oy+ay*.5+by*v;z=oz+az*.5+bz*v
        gy=v*ny/dy;gy0=int(gy);fy=gy-gy0
        a0=grid[gy0];a1=grid[gy0+1]
        yedge=min(yf,c.h-yf)
        start=(c.y+GUTTER+j)*SIZE+c.x+GUTTER
        for i in range(dx):
            u=i+.5
            gx=u*nx/dx;gx0=int(gx);fx=gx-gx0
            ao=(a0[gx0]*(1-fx)+a0[gx0+1]*fx)*(1-fy)+(a1[gx0]*(1-fx)+a1[gx0+1]*fx)*fy
            xf=u*stepx
            edge=min(yedge,xf,c.w-xf)
            # Soft value mottling in three bands, with a little worn aggregate.
            broad=grain(x*6.1+1,y*6.1,z*6.1)
            mid=grain(x*24,y*24+1.63,z*24)
            small=grain(x*87,y*87,z*87+.83)
            grit=rd.random()-.5
            cloud=22*broad+19*mid+18*small+15*grit
            wear=rust=0.
            f=shift
            dust=clamp((.365-z)*3.43+mid*.16) if z<.48 else 0
            if m==0:
                f+=cloud
                if longwall:
                    h=x if abs(normal.y)>.71 else y
                    flow=grain(h*36,1.42,z*3.6)+.77*grain(h*91,2.2,z*5.5)
                    drop=zmax-z
                    f-=max(0,flow+.24)*34*clamp(1.12-drop*2.65+broad*.2)
                    f-=max(0.,1.-drop*24)*18
                    run=z+.0012*small
                    board=floor(run/pitch)
                    # vertical form divisions offset from row to row
                    joint=(h+.367+.216*(board%3))%.588
                    line=run%pitch
                    mark=min(line,pitch-line,joint,.588-joint)
                    f+=sin(board*5.78+floor((h+.367+.216*(board%3))/.588)*12.4)*3.6
                    f+=grain(h*6,z*137,12)*8
                    if mark<.0032:f-=32-12*small
                    elif mark<.008:f+=5
                    tie=h% .313
                    if (tie-.047)**2+(z%.202-.054)**2<.000053:f-=55
                    if .008<drop<.153:
                        rust=max(0,.011-abs((h+.063)%.462-.231+small*.004))*52*(1-drop/.16)
                elif top and low>.22:
                    seam=min(abs((x+.175)%.74-.37),abs((y+.115)%.736-.368))
                    if seam<.004:f-=31
                    elif seam<.012:f-=8.
                    f-=max(0,broad-.14)*21
                if big:
                    ch=clamp(.97-edge*53+.48*small)
                    f-=ch*(19+11*mid)
                    if small+grit*.22>.36 and edge<.017:f-=18
                if small+grit>.969:f-=22
            elif m in (1,5):
                f+=cloud*(.61 if t=='dish' else .76)
                if t=='dish':
                    # Two shallow concentric laps in the spun metal skin
                    xx=x-AXIS[0]; yy=y-AXIS[1]; zz=z-1.802
                    ds=xx*xx+yy*yy+zz*zz
                    if abs(ds-.25)<.0036 or abs(ds-.066)<.0013:f-=16
                    if ds>.285:f-=clamp((ds-.285)*20)*13
                if t=='timber':
                    f+=18*grain((x+y)*49,z*5,2)
                    if tall and (x+y)% .116<.009:f-=33
                if vertical_steel:
                    along=x if abs(normal.y)>.71 else y
                    streak=grain(along*65+1,z*4,6.55)
                    f-=clamp(streak+.05)*20*clamp(1-(zmax-z)*4.8)
                    if t in ('s','army') and z>1.29 and x<-.8:
                        f-=clamp((z-1.62)*4+.48*broad+.164*grit)*19
                if low>.025 and t!='dish':
                    wear=clamp(1-edge*66+small*.51)
                    f-=wear*(25+8*mid)
                    if small+mid>.62 and edge<.017:f-=16
                if bolts:
                    X=abs(xf-c.w/2)-left
                    Y=abs(yf-c.h/2)-bottom
                    dist=X*X+Y*Y
                    if dist<.00005:f-=48
                    elif dist<.000125:f-=11
                    rust=clamp(1.-abs(X+small*.005)/.014)*clamp(1.-abs(Y)*17)*.52
                if patina and tall and low>.076:
                    drip=.066 if t=='light' else .112
                    h=x+.23*y if abs(normal.y)>.71 else y+.23*x
                    rust+=max(0.,1.-abs((h+.018)%.204-.102+.003*small)/.008)*clamp(1.-(zmax-z)/drip)*.78
            elif m==2:
                f+=cloud*(.24 if t=='black' else .68)
            elif m==3:
                if t in ('bag','bag2'):
                    f+=cloud*.84+6*grit
                    if tall and z%.088<.009:f-=22
                else:
                    f+=cloud*.94+grit*7
                    if grit>.41 and small>.24:f+=9
            elif t=='g':
                f+=cloud*.26+9*sin(4*x+3*y)-32*(zmax-z)*4
            if rubble:
                f-=clamp(.8-1.25*z+broad*.42+mid*.48)*(38 if m!=2 else 17)
            a=ao if t!='lamp' else .98
            r=(R+f)*a;g=(G+f)*a;b=(B+f)*a
            if rust>0:
                r+=(121-r)*rust;g+=(68-g)*rust;b+=(35-b)*rust
            if dust>0 and m!=3:
                k=dust*.41
                r+=(163*a-r)*k;g+=(132*a-g)*k;b+=(92*a-b)*k
            pos=start+i
            base[3*pos]=byte(r);base[3*pos+1]=byte(g);base[3*pos+2]=byte(b)
            rm[pos]=byte(rough+cloud*.72+wear*18+rust*15+dust*9)
            x+=ax;y+=ay;z+=az
    fissures(c,base,rd)
    for buf,channels in ((base,3),(rm,1)):
        w=channels*SIZE
        left=GUTTER*channels
        span=dx*channels
        right=span+2*left
        p=w*(c.y+GUTTER)+c.x*channels
        for j in range(dy):
            k=p+j*w+left
            buf[k-left:k]=buf[k:k+channels]*GUTTER
            k+=span
            buf[k:k+left]=buf[k-channels:k]*GUTTER
        k=p+w*(dy-1)
        for j in range(1,GUTTER+1):
            buf[p-j*w:p-j*w+right]=buf[p:p+right]
            buf[k+j*w:k+j*w+right]=buf[k:k+right]
def bake(charts):
    rd=random.Random(873645)
    base=bytearray([100,96,82])*(SIZE*SIZE)
    rough=bytearray([209])*(SIZE*SIZE)
    for i,c in enumerate(charts):
        texture_chart(c,base,rough,rd)
        if i%1000==0:log('painted',i)
    # Half-resolution packed ORM, blue = zero metallic for painted surfaces.
    packed=bytearray([255,0,0])*(SIZE*SIZE//4)
    for j in range(0,SIZE,2):
        k=j*SIZE; pos=k*3//4+1
        for i in range(k,k+SIZE,2):
            packed[pos]=(rough[i]+rough[i+1]+rough[i+SIZE]+rough[i+SIZE+1])//4
            pos+=3
    return base,packed
def install_images(mats,base,orm):
    def image(pixels,n,stem,data=False):
        # TGA is a lossless bottom-up staging format. glTF compresses these
        # two images independently to JPEG and embeds their buffer views.
        path=DIR/(stem+'.tga')
        header=struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,n,n,24,0)
        buf=bytearray(pixels)
        buf[::3],buf[2::3]=pixels[2::3],pixels[::3]
        path.write_bytes(header+buf)
        im=bpy.data.images.load(str(path),check_existing=False)
        im.name=stem
        if data:im.colorspace_settings.name='Non-Color'
        assert im.size[0]==n
        im.pack()
        path.unlink()
        return im
    color=image(base,SIZE,'Bureau_Albedo')
    spec=image(orm,SIZE//2,'Bureau_ORM',True)
    for mat in mats:
        t=mat.node_tree
        bs=t.nodes.get('Principled BSDF')
        tex=t.nodes.new('ShaderNodeTexImage');tex.image=color;tex.location=(-630,300)
        t.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        ormnode=t.nodes.new('ShaderNodeTexImage');ormnode.image=spec;ormnode.location=(-740,-24)
        split=t.nodes.new('ShaderNodeSeparateColor');split.location=(-371,-64)
        t.links.new(ormnode.outputs['Color'],split.inputs[0])
        t.links.new(split.outputs[1],bs.inputs['Roughness'])
        t.links.new(split.outputs[2],bs.inputs['Metallic'])
def export_model(mats,images):
    install_images(mats,*images)
    bpy.context.view_layer.update()
    # Keep the exporter's temporary compressed buffers in this same directory.
    tempfile.tempdir=str(DIR)
    result=bpy.ops.export_scene.gltf(filepath=str(GLB),export_format='GLB',
        export_yup=True,export_apply=True,export_texcoords=True,export_normals=True,
        export_materials='EXPORT',export_image_format='JPEG',export_image_quality=87,
        export_jpeg_quality=87,export_cameras=False,export_lights=False,
        export_animations=False,export_skins=False,export_morph=False,
        export_vertex_color='NONE',use_selection=False,use_visible=False,use_renderable=False)
    assert 'FINISHED' in result
    log('GLB bytes',GLB.stat().st_size)
def metadata():
    with GLB.open('rb') as f:
        magic,v,length,n,tag=struct.unpack('<4sIII4s',f.read(20))
        assert magic==b'glTF' and v==2 and tag==b'JSON'
        assert length==GLB.stat().st_size
        return json.loads(f.read(n))
def import_model():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB),merge_vertices=False)
    bpy.context.view_layer.update()
    return {o.name:o for o in bpy.context.scene.objects}
def consolidate_textures():
    # Blender 5.3 can emit one identical sampler/source pair per material.
    # Consolidate only these exact duplicates, leaving the BIN chunk untouched.
    doc=metadata()
    tex=[]
    for item in doc['textures']:
        if item not in tex:tex.append(item)
    if len(tex)==len(doc['textures']):return
    for mat in doc['materials']:
        surface=mat['pbrMetallicRoughness']
        for slot in ('baseColorTexture','metallicRoughnessTexture'):
            surface[slot]['index']=tex.index(doc['textures'][surface[slot]['index']])
    doc['textures']=tex
    raw=GLB.read_bytes()
    data=raw[20+struct.unpack_from('<I',raw,12)[0]:]
    text=json.dumps(doc,separators=(',',':')).encode('utf-8')
    text+=b' '*((-len(text))%4)
    GLB.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(text)+len(data),len(text),b'JSON')+text+data)

def bounds(vertices):
    return tuple(tuple(round(q,6) for q in fn) for fn in zip(*[(min(vals),max(vals)) for vals in zip(*vertices)]))
def measured_color(objs,res):
    pts=[];ff=[];ids=[]
    for obj in objs:
        offset=len(pts)
        mesh=obj.data
        pts.extend([obj.matrix_world@v.co for v in mesh.vertices])
        ff.extend(tuple(offset+i for i in p.vertices) for p in mesh.polygons)
        ids.extend(mesh.materials[p.material_index].name for p in mesh.polygons)
    tree=BVHTree.FromPolygons(pts,ff,all_triangles=True)
    counts={k:0 for k in names}
    for y in range(res):
        for x in range(res):
            p=((x+.5)*3/res-1.5,(y+.5)*3/res-1.5,2.51)
            idx=tree.ray_cast(p,(0,0,-1),3)[2]
            if idx!=None:counts[ids[idx]]+=1
    return counts['TeamColor'],sum(counts.values())

def verify(objs):
    doc=metadata()
    size=GLB.stat().st_size
    log('Re-imported',GLB.name,'bytes',size)
    assert size<5000000
    assert not {'lights','cameras','animations'}.intersection(doc)
    assert len(doc['images'])==2 and all(a['mimeType']=='image/jpeg' and 'bufferView' in a for a in doc['images'])
    assert len(doc['textures'])==2
    loaded=sorted(tuple(i.size) for i in bpy.data.images if i.type=='IMAGE' and i.source=='FILE' and i.size[0]>0)
    log('textures',loaded)
    assert loaded==[(1024,1024),(2048,2048)]
    parents={ROOT:None,'Building':ROOT,'Dish':'Building','Smoke':'Building','Scaffold':ROOT,'Rubble':ROOT}
    assert set(parents)==set(objs)=={n['name'] for n in doc['nodes']}
    counts={};vertices={}
    for k,parent in parents.items():
        obj=objs[k]
        orig=obj.matrix_world.translation
        p=obj.parent.name if obj.parent else None
        assert p==parent
        expected=AXIS if k=='Dish' else STACK if k=='Smoke' else (0,0,0)
        assert (orig-V(expected)).length<.000001
        counts[k]=0
        if k in PARTS:
            assert obj.type=='MESH'
            assert len(obj.data.uv_layers)==1
            obj.data.calc_loop_triangles()
            counts[k]=len(obj.data.loop_triangles)
            vertices[k]=[obj.matrix_world@v.co for v in obj.data.vertices]
        else:assert obj.type=='EMPTY'
        log(k,'parent',p,'origin',orig.to_tuple(6),'triangles',counts[k])
    total=sum(counts.values())
    log('total triangles',total)
    assert 8000<=total<=16000
    finished_bounds=bounds(vertices['Building']+vertices['Dish'])
    all_bounds=bounds(sum(vertices.values(),[]))
    log('bounds, finished',finished_bounds,'all',all_bounds)
    assert all_bounds==finished_bounds
    assert all_bounds[0]==(-1.5,-1.5,0.) and all_bounds[1][:2]==(1.5,1.5) and all_bounds[1][2]<=2.4
    for k in ('Scaffold','Rubble'):
        log('bounds',k,bounds(vertices[k]))
        assert bounds(vertices[k])[0][2]==0
    # Verify the rim against the marker, independently of its parent transform.
    lip={v.to_tuple(6) for v in vertices['Building'] if abs(v.z-STACK[2])<1.e-6 and (v-V(STACK)).length<.157}
    assert len(lip)==20
    error=(sum((V(q)-V(STACK) for q in lip),V((0,0,0)))/len(lip)).length
    log('smoke marker offset from mean inner lip',error)
    assert error<1.e-6
    mats=sorted(m.name for m in bpy.data.materials)
    log('materials',mats)
    assert mats==sorted(names)
    hits,area=measured_color([objs['Building'],objs['Dish']],640)
    share=100*hits/area
    log('TeamColor top area',hits,area,round(share,3),'%')
    assert 8.<=share<=12.
    return counts,all_bounds,share,hits,area

def notes(checked):
    counts,bb,share,hits,area=checked
    total=sum(counts.values())
    height=bb[1][2]
    bytecount=GLB.stat().st_size
    (DIR/'NOTES.md').write_text(f"""# Soviet Engineering Bureau

Original RTS research building for a 3 × 3 tile site. Verified by importing the exported GLB into a fresh Blender {bpy.app.version_string} process. Both previews are rendered from that import.

## Geometry and hierarchy

**{total:,} triangles** across all three states. The finished state uses {counts['Dish']+counts['Building']:,} triangles. The GLB is {bytecount:,} bytes ({bytecount/1000000:.3f} MB).

| Node | Parent | Triangles | Role |
|---|---|---:|---|
| `{ROOT}` | — | 0 | Ground-centred root |
| `Building` | `{ROOT}` | {counts['Building']:,} | Finished structure and fixed machinery |
| `Dish` | `Building` | {counts['Dish']:,} | Reflector, feed, yoke and azimuth table |
| `Smoke` | `Building` | 0 | Chimney outlet marker |
| `Scaffold` | `{ROOT}` | {counts['Scaffold']:,} | Partially cast shell, formwork and access decks |
| `Rubble` | `{ROOT}` | {counts['Rubble']:,} | Broken slabs, reinforcement, tower and fallen chimney |

The finished building and the complete file have identical bounds. One Blender unit equals one tile.

| Coordinates | Minimum | Maximum |
|---|---|---|
| Blender, front −Y | (−1.5, −1.5, 0) | (1.5, 1.5, {height:.6f}) |
| glTF, front +Z | (−1.5, 0, −1.5) | (1.5, {height:.6f}, 1.5) |

The root, `Building`, `Scaffold` and `Rubble` have their origins at (0, 0, 0). The two child origins below are relative to `Building` and equal their world coordinates in the exported pose.

| Origin | Blender XYZ | glTF XYZ |
|---|---|---|
| `Dish` | {AXIS} | {(AXIS[0],AXIS[2],-AXIS[1])} |
| `Smoke` | {STACK} | {(STACK[0],STACK[2],-STACK[1])} |

Rotate `Dish` around local glTF +Y. The marker `Smoke` coincides with the centre of the inner top rim. For a finished building show the `Building` subtree only. Each alternate state replaces that entire subtree. All three are present together on raw import.

## Surfaces

The six materials are `Concrete`, `Steel`, `Dark`, `Earth`, `Glass` and `TeamColor`. They share one UV layout, a 2048 × 2048 base-colour bake and a 1024 × 1024 packed roughness map. Both images are embedded JPEGs at quality 87. Roughness uses green and metallic uses blue. The neutral grey team panels occupy **{share:.2f}%** of the visible overhead surface. A 640 × 640 grid of vertical rays measured {hits:,} first hits on `TeamColor` among {area:,} hits on the finished model, excluding background.

## Rebuild and scope

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` in this folder. The script creates the meshes from an empty scene, bakes the maps directly in UV space, exports, runs the fresh import check, and renders the finished, construction and destroyed states. The two previews use a 50° downward orthographic view. The desert plane, camera and lighting exist only in the preview scene.

All requested parts are included. The texture bake succeeded. State visibility, team tint, dish motion and smoke particles are left to the game. No animations, lights or cameras are embedded.
""",encoding='utf-8')

def main():
    if '--' in sys.argv and '--verify-bureau' in sys.argv[sys.argv.index('--')+1:]:
        models=import_model()
        checked=verify(models)
        notes(checked)
        previews(models)
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    finished()
    construction()
    destroyed()
    for key,b in parts.items():log('source extents',key,bounds(b.vertices))
    objects,mats=assemble()
    charts=pack_atlas()
    export_model(mats,bake(charts))
    consolidate_textures()
    log('Checking GLB in a fresh Blender')
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(DIR/'build.py'),'--','--verify-bureau'],cwd=DIR,check=True)
    log('Verified and rendered')

if __name__=='__main__':
    main()
