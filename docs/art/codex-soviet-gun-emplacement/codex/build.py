"""Berm-mounted casemate • Blender 5.3 • run with blender -b --factory-startup --python build.py"""
import bpy, os, random, json, time, struct, sys
from math import sin, cos, tan, pi, sqrt, atan2, radians, floor, ceil
from mathutils import Vector as V, Matrix as M, noise
from mathutils.bvhtree import BVHTree
from contextlib import contextmanager
from array import array

OUT = os.path.dirname(os.path.abspath(__file__))
os.chdir(OUT)
FILE = 'gun-emplacement.glb'
TAU = pi * 2
R = random.Random(2041)
U = R.uniform
def clamp(v, a=0., b=1.): return max(a,min(v,b))
def srgb(c): return (c/255/12.92 if c<10.315 else ((c/255+.055)/1.055)**2.4)
def rgb(s): return tuple(bytes.fromhex(s))
def lin(c): return tuple(srgb(x) for x in c)+(1.,)
# Individual surfaces have their own pigment and patina, all carried in one atlas.
paints = {}
def group(mat, **kw):
    for k,v in kw.items(): paints[k]=(mat,rgb(v))
group('Concrete', cast='948e80', cap='a7a190', joint='6c695d', broken='878072', ash='575349')
group('Steel', olive='54593e', pale='64684c', moss='474d37', deep='393f30', rib='636548', cotton='74735a')
group('TeamColor', team='696a67')
group('Dark', iron='34332b', edge='48463b', black='1e1d19', rim='544f42', bolt='443e34', oxide='684832', char='302d27')
group('Earth', dirt='aa906b', bank='947653', stone='a68f6b', sack='95855e', plank='90704c', cinder='493d32')
group('Glass', lens='47707c', light='e1b873')
properties={'Steel':(.81,.21), 'Concrete':(.89,0.), 'TeamColor':(.81,.21),
            'Dark':(.78,.36), 'Earth':(.94,0.),'Glass':(.38,.22)}
BASE=(0,0,0)
TURN=(0,.015,.248)
PITCH=(0,TURN[1],.680)
ELEVATION=radians(6.5)
REACH=.944
TIP=REACH/cos(ELEVATION)
STACK=(.47,.722,.706)
STACK_BASE=.523
SHIELD_TOP=.810
FRONT_STUDS=((.16,.729),(.272,.729),(.169,.485),(.345,.485))
SIDE_STUDS=((.021,.718),(.205,.51))
ROOT='SovietGunEmplacement'
PARTS={'Building':(ROOT,BASE),'Turret':('Building',TURN),'Gun':('Turret',PITCH),
       'Smoke':('Building',STACK),'Scaffold':(ROOT,BASE),'Rubble':(ROOT,BASE)}
STATES=[['Building','Turret','Gun'],['Scaffold'],['Rubble']]
mats={}
meshes={}
objs={}
scene=None

# Low poly lofts in small, local frames. Mesh coordinates are stored in world space
# until final assembly, so each node can have a clean, unrotated local pivot.
class Shell:
    def __init__(self,name):
        self.name=name
        self.v=[]; self.f=[]; self.surfaces=[]; self.smooth=[]
        meshes[name]=self
    def points(self,ps):
        i=len(self.v)
        self.v.extend(frame@V(p) for p in ps)
        return list(range(i,len(self.v)))
    def face(self,ids,p,sm=False):
        self.f.append(list(ids)); self.surfaces.append(p); self.smooth.append(sm)
    def tris(self): return sum(len(f)-2 for f in self.f)
frame=M.Identity(4)
@contextmanager
def local(at=BASE,rz=0,rx=0,ry=0,basis=None):
    global frame
    old=frame
    rot=(M.Rotation(rz,4,'Z') @ M.Rotation(rx,4,'X') @ M.Rotation(ry,4,'Y')) if basis is None else basis
    frame=old @ M.Translation(V(at)) @ rot
    try: yield
    finally: frame=old

def section(p, i): return p if isinstance(p,str) else p[i%len(p)]
def skin(rows,p,ends=True,smooth=False,cycle=False,endpaints=None):
    rings=[g.points(row) for row in rows]
    n=len(rings[0])
    for i in range(len(rings) if cycle else len(rings)-1):
        a,b=rings[i],rings[(i+1)%len(rings)]
        for j in range(n):
            k=(j+1)%n
            g.face([a[j],a[k],b[k],b[j]],section(p,i),smooth)
    if ends and not cycle:
        q=endpaints if endpaints else (section(p,0),section(p,len(rows)-2))
        g.face(rings[0][::-1],q[0]); g.face(rings[-1],q[1])
    return rings

def rect(w,d,c=0):
    x,y=w*.5,d*.5
    if not c: return [(-x,-y),(x,-y),(x,y),(-x,y)]
    c=min(c,.98*x,.98*y)
    return [(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]
def slab(p,layers,**kw):
    return skin([[(x+a,y+b,z) for a,b in rect(w,d,c)] for z,w,d,c,x,y in layers],p,**kw)
def box(p,x,y,z,w,d,h,c=0,b=0):
    layers=[(z-h*.5,w,d,c,x,y),(z+h*.5-b,w,d,c,x,y)]
    if b: layers.append((z+h*.5,w-2*b,d-2*b,max(.0001,c-b*.5) if c else 0,x,y))
    return slab(p,layers)
def ring(z,r,n,phase=0,x=0,y=0):
    return [(x+r*cos(TAU*j/n+phase),y+r*sin(TAU*j/n+phase),z) for j in range(n)]
def lathe(p,x,y,profile,n=12,smooth=False,loop=False,ends=True,phase=0,**kw):
    return skin([ring(z,r,n,phase,x,y) for z,r in profile],p,ends,smooth,loop,**kw)
def disk(p,x,y,z,r,h,n=12,**kw):
    return lathe(p,x,y,[(z-h*.5,r),(z+h*.5,r)],n,**kw)
def basis_for(v):
    v=V(v).normalized()
    x=V((0,0,1)) if abs(v.z)<.9 else V((1,0,0))
    y=v.cross(x).normalized()
    return M((y.cross(v),y,v)).transposed().to_4x4()
def beam(p,a,b,w,d=None):
    a,b=V(a),V(b)
    with local((a+b)*.5,basis=basis_for(b-a)): box(p,0,0,0,w,d or w,(b-a).length)
def pipe(p,pts,r,n=6,closed=True):
    vs=list(map(V,pts)); rows=[]
    for i,v in enumerate(vs):
        d=(vs[min(i+1,len(vs)-1)]-vs[max(i-1,0)]).normalized()
        if i==0: u=basis_for(d).col[0].to_3d()
        t=d.cross(u).normalized(); u=t.cross(d).normalized()
        rows.append([v+r*(u*cos(TAU*j/n)+t*sin(TAU*j/n)) for j in range(n)])
    skin(rows,p,closed,True)
def studs(points,r=.010,h=.009,p='bolt',n=5):
    for x,y,z in points:
        lathe(p,x,y,[(z-.002,r),(z+h,r)],n,ends=False)
        g.face(list(range(len(g.v)-n,len(g.v))),p)
def grip(x,y,z,w,h,p='iron',r=.006,angle=0):
    with local((x,y,z),angle):
        pipe(p,[(-w/2,0,-.004),(-w/2,0,h*.66),(-w*.40,0,h),(w*.4,0,h),(w/2,0,h*.66),(w/2,0,-.004)],r,5,False)
def grille(x,y,z,w,d,count,angle=0):
    with local((x,y,z),angle):
        box('deep',0,0,.009,w,d,.019,.009)
        box('black',0,0,.019,w-.022,d-.021,.009)
        step=(d-.032)/count
        for i in range(count):
            with local((0,(i-(count-1)/2)*step,.027),rx=.35):
                box('rib',0,0,0,w-.029,step*.59,.011)
        for s in [-1,1]: box('moss',s*w*.33,0,.034,.009,d-.009,.009)
def hatch(x,y,z,w,d):
    box('iron',x,y,z+.009,w+.015,d+.015,.025,.024)
    box('pale',x,y,z+.027,w,d,.028,.023,.006)
    grip(x,y-d*.20,z+.039,w*.36,.024)
    for s in [-1,1]: box('edge',x+s*.29*w,y+d*.465,z+.041,w*.17,.025,.018)
def rock(x,y,z,w,d,h,p='stone',n=5):
    with local((x,y,z),U(0,TAU)):
        a=[(w*cos(TAU*i/n)*U(.69,1.18),d*sin(TAU*i/n)*U(.71,1.14),0) for i in range(n)]
        bottom=g.points(a)
        peak=g.points([(-w*.2,d*.14,h)])[0]
        for i in range(n): g.face([bottom[i-1],bottom[i],peak],p)
        g.face(bottom[::-1],p)
# Square skirt, broken into irregular slopes with flattened ledges at the toe.
def soil(state):
    n=32 if state else 48
    rows=[[] for _ in range(6)]
    for i in range(n):
        a=TAU*i/n
        x,y=cos(a),sin(a)
        diag=max(abs(x),abs(y))
        flat=cos((a+pi/8)%(pi/4)-pi/8)
        lim=min(1/diag,1.257+U(-.038,.038))
        if i%(n//4): lim*=U(.97,1.)
        k=(0.0,-.073,-.095)[state]
        for j,(r,h) in enumerate([(.555/flat,.160),(.656/flat,.239+k),(.776/flat,.265+k+U(-.037,.029)),
                                   (.826/flat*.63+lim*.37,.176+k*.69+U(-.037,.036)),
                                   (.862/flat*.24+lim*.76,.067+k*.3+U(-.021,.021)),(lim,0.)]):
            if state==2 and j<2: h=.061+U(-.018,.025)+.046*j
            rows[j].append((clamp(x*r,-1,1),clamp(y*r,-1,1),h))
    idx=[g.points(line) for line in rows]
    g.face(idx[0],'cinder' if state==2 else 'bank')
    for j in range(5):
        a,b=idx[j],idx[j+1]
        for i in range(n):
            p='cinder' if state==2 and j<=1 else 'dirt'
            g.face([a[i-1],b[i-1],b[i],a[i]],p,True)
    g.face(idx[-1][::-1],'bank')
    for _ in range((24,9,13)[state]):
        i=R.randrange(n); j=R.choice([3,4])
        pos=V(rows[j][i]).lerp(V(rows[j][i-1]),U(.1,.9))
        r=U(.024,.061)
        if max(abs(pos.x),abs(pos.y))+r*1.2>.996: continue
        rock(*pos.xy,max(.001,pos.z-r*.33),r,r*.72,r*.91,R.choice(['bank','stone','stone']))
# A sector runs along local X. Local minus Y faces out of the pit.
def wall_piece(profile,paints,half=pi/8,shrink=.0,fracture=0):
    pts=[]
    for s in (-1,1):
        pts.append(g.points([(s*(r*tan(half)-shrink)+U(-fracture,fracture),-r,z) for z,r in profile]))
    a,b=pts
    for i in range(len(a)):
        j=(i+1)%len(a)
        g.face([a[i],b[i],b[j],a[j]],section(paints,i))
    g.face(a,'joint'); g.face(b[::-1],'joint')
def casemate():
    disk('joint',0,0,.188,.642,.074,8,phase=pi/8)
    disk('edge',0,0,.223,.57,.010,16)
    for i in range(8):
        with local(rz=i*pi/4):
            wall_piece([(.132,.794),(.368,.746),(.375,.568),(.185,.568)],['cast','joint','cast','joint'],shrink=.0006)
            wall_piece([(.354,.765),(.406,.765),(.425,.749),(.425,.56),(.413,.548),(.355,.548)],
                      ['cast','cap','cap','cap','cast','joint'],shrink=.003)
            # Inset steel drainage channel and radial joints in pit lining.
            box('iron',0,-.528,.231,.425,.016,.011)
            box('iron',0,-.465,.23,.009,.107,.009)
            if i not in (3,4,5):
                studs([(-.232,-.678,.424),(.232,-.678,.424)],.014,.004,'joint',6)
# Rounded, pinched burlap. The different sized stitched ends break the regular grid.
def bag(x,y,z,w,d,h,rz=0,rx=0):
    with local((x,y,z),rz,rx,U(-.071,.071)):
        rows=[]
        for j,(a,k) in enumerate([(-.5,.49),(-.345,.96),(.331,1.),(.5,.46)]):
            q=U(-.10,.10)
            rows.append([(w*a,d*(cos(i*pi/3)*.56*k+q*.32),h*(sin(i*pi/3)*.59*k+q)) for i in range(6)])
        skin(rows,'sack',smooth=True)
def sacks():
    for i in (0,1,2,5,6,7):
        with local(rz=pi*i/4):
            for j in range(3):
                bag((j-1)*.221,-.792+U(-.023,.009),.286+U(-.011,.01),U(.227,.256),.154,.106,U(-.09,.09),.18)
            if i in (0,1,7):
                for j in (-1,1):
                    bag(.118*j+.023,-.775,.37+U(-.009,.012),.254,.139,.091,U(-.14,.14),.11)
    for i in (7,):
        with local(rz=pi*i/4):
            bag(-.147,-.656,.462,.237,.128,.092,.035)
            bag(.091,-.652,.462,.232,.136,.094,-.07)
            bag(-.033,-.652,.539,.234,.129,.085,.061)
def chimney(fallen=False):
    # Short stack with a blackened, recessed mouth. The rim locates Smoke.
    h=STACK[2]-STACK_BASE
    n=10 if fallen else 14
    lathe(['deep','olive','moss','olive','char','iron','char','char','black'],0,0,
          [(0,.091),(.038,.091),(.056,.064),(.124,.063),(.14,.067),
           (h-.015,.069),(h-.012,.075),(h,.075),(h,.052),(h-.102,.05)],
          n,True,endpaints=('deep','black'))
    for z in (.071,.122):
        lathe('team',0,0,[(z-.006,.062),(z-.006,.069),(z+.006,.069),(z+.006,.062)],n,ends=False)
    if not fallen:
        disk('iron',0,0,.035,.093,.014,n)
        pipe('moss',[(0,-.05,.091),(0,-.104,.091),(0,-.124,.072),(0,-.124,.019)],.014,6)
        disk('edge',0,-.124,.031,.023,.015,8)

def generator():
    slab(['joint','cast','cast'],[(.06,.982,.493,.074,.29,.708),(.183,.982,.493,.074,.29,.708),
                                  (.465,.918,.443,.048,.29,.708),(.5,.918,.443,.048,.29,.708)])
    box('joint',.29,.705,.466,.943,.48,.019,.045)
    box('cap',.29,.705,.505,.981,.491,.07,.061,.014)
    box('team',.296,.699,.544,.902,.422,.014,.041)
    grille(.039,.705,.55,.295,.318,10)
    with local((*STACK[:2],STACK_BASE)): chimney()
    # Side register on the end face of the generator
    with local((.762,.707,.336),pi/2,pi/2-.108):
        grille(0,0,-.014,.294,.172,5)
    pipe('deep',[(.205,.775,.55),(.205,.775,.578),(.226,.77,.599),(.315,.762,.599),(.427,.735,.604)],.021,8)
    for y in (.59,.83): box('moss',.66,y,.559,.048,.072,.02)

def fixed_details():
    # Rungs face into the well. Return the hand rails over the coping.
    with local(rz=pi/2):
        for s in (-1,1):
            pipe('olive',[(s*.091,-.519,.222),(s*.091,-.519,.479),(s*.091,-.544,.504),
                          (s*.091,-.613,.504),(s*.091,-.64,.48),(s*.091,-.64,.418)],.009,5)
            box('edge',s*.091,-.633,.432,.048,.051,.017)
        for z in (.26,.319,.378,.442): box('edge',0,-.519,z,.198,.016,.017)
    for x,y,z,angle in [(-.661,.137,.426,-.06),(-.618,-.153,.425,-.11),(-.646,.075,.55,.12)]:
        with local((x,y,z),angle):
            box('moss',0,0,.057,.161,.247,.113)
            box('pale',0,0,.108,.171,.254,.029,0,.006)
            for s in (-1,1):
                box('deep',0,s*.076,.064,.177,.026,.13)
                box('rim',.092,s*.076,.08,.013,.031,.04)
    # Rear service hatch
    with local((-.405,.62,.0),pi/4):
        box('cast',0,0,.334,.378,.306,.218,.026,.012)
        hatch(0,0,.44,.262,.192)
    with local(rz=pi/4):
        # Two protected amber work lights on a junction housing
        box('deep',.05,-.656,.467,.258,.123,.084,.012)
        for x in (-.01,.108):
            box('light',x,-.674,.505,.085,.079,.033,.008)
            for d in (-.025,.025):
                box('iron',x+d,-.678,.526,.008,.099,.009)
        box('iron',.05,-.674,.529,.232,.008,.007)
        pipe('iron',[(-.071,-.65,.466),(-.144,-.65,.466),(-.18,-.653,.44),(-.219,-.6,.43),(-.22,-.562,.391)],.011,6)

# Shield faces share the same fold line. A bevel and a dark return give the
# exposed edges thickness. The grey paint wraps the fold without extra boxes.
def armor(points,back):
    front=list(map(V,points))
    normal=(front[1]-front[0]).cross(front[-1]-front[0]).normalized()
    center=sum(front,V())/len(front)
    bevel=[v.lerp(center,.054)+normal*.007 for v in front]
    # Keep the inner returns clear of the moving hood.
    heel=g.points([(v+V(back)) if abs(v.x)>.15 else v+V((0,back[1],back[2])) for v in front])
    edge=g.points(front)
    face=g.points(bevel)
    g.face(heel[::-1],'deep')
    # Cut the paint boundary into the face. Shared vertices keep the band flush.
    split=.654
    lower=[]; upper=[]
    for j,v in enumerate(bevel):
        i=j-1
        u=bevel[i]
        g.face([heel[i],heel[j],edge[j],edge[i]],'iron' if max(u.z,v.z)<.46 else 'moss')
        if (v.z<split)!=(u.z<split):
            mid=g.points([u.lerp(v,(split-u.z)/(v.z-u.z))])[0]
            lower.append(mid); upper.append(mid)
            g.face([edge[i],edge[j],face[j],mid],'rib')
            g.face([edge[i],mid,face[i]],'rib')
        else:
            g.face([edge[i],edge[j],face[j],face[i]],'rib')
        (lower if v.z<split else upper).append(face[j])
    g.face(lower,'team')
    g.face(upper,'olive')
    return normal

def turret():
    y=TURN[1]
    lathe(['iron','deep','olive','iron','pale','moss'],0,y,
          [(.224,.408),(.266,.408),(.271,.385),(.335,.385),(.357,.42),(.391,.42),(.424,.382)],16)
    with local((0,y,0)):
        for j in range(10):
            with local(rz=j*TAU/10): box('rim',0,-.39,.304,.102,.021,.058)
        # Exposed turntable deck and low sill across the foot of the shield.
        disk('iron',0,0,.425,.344,.025,16)
        slab(['moss','olive'],[(.417,.313,.213,.022,0,-.164),
                              (.479,.293,.181,.022,0,-.142),(.55,.268,.13,.02,0,-.107)])
        box('iron',0,-.258,.454,.215,.028,.039,0,.004)
        box('rib',0,-.273,.457,.168,.017,.022)
        for a in (-1.23,-.53,.53,1.23,2.45,3.83):
            with local(rz=a):
                studs([(0,-.362,.423)],.016,.009,'rim',6)
        for s in (-1,1):
            # Two large raked faces per wing, open at the rear. The outer edge
            # sweeps back and drops towards the exposed floor of the turntable.
            def cheek(x,z):
                return V((s*x,-.283+.51*(x-.118)+.65*(z-.418),z))
            def flank(y,z):
                return V((s*(.419-.20*(y+.12949)-.232*(z-.418)),y,z))
            def fold(z):
                return cheek(.419-(.232+.2*.65)*(z-.418)/(1+.2*.51),z)
            left=cheek(.126,.418); right=fold(.418); peak=fold(SHIELD_TOP)
            front=[left,right,peak,cheek(.149,SHIELD_TOP),cheek(.126,.784)]
            side=[right,flank(.239,.418),flank(.273,.457),flank(.273,.553),
                  flank(.144,.746),flank(.082,SHIELD_TOP),peak]
            nf=armor(front[::s],(-s*.019,.047,-.026))
            ns=armor(side[::s],(-s*.046,-.002,-.02))
            # Spars, pivot cheeks and braces visible from behind.
            slab(['deep','moss'],[(.423,.113,.385,.021,s*.186,.031),
                  (.503,.105,.31,.019,s*.18,.047),(.712,.075,.145,.012,s*.167,.074)])
            beam('rib',(s*.289,.205,.426),(s*.229,.096,.762),.032,.037)
            with local((s*.155,0,PITCH[2]),ry=s*pi/2):
                disk('deep',0,0,.012,.047,.09,10)
                disk('rim',0,0,.063,.036,.016,10)
            # A few large fasteners at the corners, with baked runoff below.
            for point,n in ([(cheek(x,z),nf) for x,z in FRONT_STUDS]+
                            [(flank(y,z),ns) for y,z in SIDE_STUDS]):
                with local(point+n*.006,basis=basis_for(n)):
                    studs([(0,0,0)],.012,.009,'bolt',6)
            # Single lift handle spanning the rake of the side.
            u=V((-.20*s,1,0)).normalized()
            with local(flank(.09,.62)+ns*.006,
                       basis=M((u,ns.cross(u),ns)).transposed().to_4x4()):
                grip(0,0,0,.105,.026,'edge',.008)
        # A small optical hood peeks over one shoulder.
        with local((-.214,.032,.804),rz=.16):
            box('deep',0,0,0,.135,.103,.069,.011)
            box('black',0,-.048,.043,.146,.058,.055,.009)
            box('lens',0,-.081,.043,.117,.012,.038)
            box('pale',0,-.009,.079,.16,.14,.024,.013,.005)
            box('rim',.019,-.089,.043,.008,.009,.046)

def brake():
    # Local +Z runs towards the muzzle. Recessed ports on both sides of
    # the end casting and a hollow crown stay legible in the RTS view.
    def outline(z,w,d,c):
        return g.points([(x,y,z) for x,y in rect(w,d,c)])
    base=outline(0,.094,.091,.022)
    rings=[outline(z,.126,.113,.024) for z in (.018,.03,.067,.081,.118,.131)]
    lip=outline(.144,.112,.101,.025)
    throat=g.points(ring(.144,.035,8,-5*pi/8))
    inner=g.points(ring(.098,.033,8,-5*pi/8))
    g.face(base[::-1],'iron')
    g.face(inner,'black')
    rows=[base,*rings,lip,throat,inner]
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        for j in range(8):
            k=(j+1)%8
            ids=[a[j],a[k],b[k],b[j]]
            if j in (2,6) and i in (2,4):
                z1,z2=((.03,.067) if i==2 else (.081,.118))
                s=1 if j==2 else -1
                recess=g.points([(s*.038,s*y,z) for z,y in
                          [(z1,-.0325),(z1,.0325),(z2,.0325),(z2,-.0325)]])
                g.face(recess,'black')
                for t in range(4):
                    g.face([ids[t-1],ids[t],recess[t],recess[t-1]],'char')
            else:
                g.face(ids,('iron','edge','iron','edge','iron','edge','iron','rim','black')[i])

def gun():
    # Center the curved hood on the pitch origin. Its narrow forward lip
    # leaves most of the long barrel clear of the two swept-back wings.
    with local(PITCH,rx=pi/2-ELEVATION):
        slab(['iron','moss','deep'],[(-.338,.141,.14,.019,0,0),(-.302,.169,.159,.022,0,0),
              (-.103,.169,.159,.022,0,0),(-.051,.195,.173,.032,0,0)])
        box('rib',0,.078,-.218,.118,.018,.169,.008)
        for s in (-1,1):
            box('edge',s*.098,0,-.199,.023,.085,.222)
        with local(ry=pi/2):
            lathe(['iron','moss','deep','olive','deep','moss','iron'],0,0,
                  [(-.124,.124),(-.096,.142),(-.077,.142),(-.073,.138),
                   (.073,.138),(.077,.142),(.096,.142),(.124,.124)],16)
        for s in (-1,1):
            for a in (.32,.99):
                with local(rx=-a):
                    studs([(s*.086,0,.141)],.009,.007,'bolt',6)
        lathe(['deep','olive','moss','iron','rim','deep'],0,0,
              [(.081,.105),(.124,.102),(.148,.084),(.157,.081),(.161,.073),(.181,.073),(.191,.065)],12)
        lathe(['olive','pale','moss','olive','edge','moss','olive','edge','iron'],0,0,
              [(.186,.061),(.249,.057),(.275,.044),(.447,.044),(.456,.043),(.464,.043),
               (.661,.042),(.682,.036),(.788,.036),(.822,.04)],12,True)
        for z,r,w in [(.288,.05,.022),(.456,.048,.019),(.647,.048,.024),(.78,.042,.017)]:
            disk('rim' if z<.7 else 'iron',0,0,z,r,w,12)
        with local((0,0,TIP-.144)): brake()

def scaffold():
    soil(1)
    disk('cast',0,0,.17,.65,.067,8,phase=pi/8)
    for j in range(8):
        with local(rz=j*pi/4):
            h=[.232,.255,.344,.375,.386,.378,.294,.237][j]
            wall_piece([(.09,.786),(h,.741),(h,.561),(.124,.561)],['cast','cap','joint','joint'],shrink=.003)
            if j in (0,1,6,7):
                for k in range(3):
                    box('plank',0,-.761,.217+.061*k,.622,.03,.058)
                for x in (-.235,0,.235):
                    box('rim',x,-.79,.263,.034,.04,.3)
                    box('oxide',x,-.657,.32,.013,.014,U(.24,.36))
                box('plank',0,-.559,.29,.451,.026,.143)
            if j in (2,3,4,5,6):
                # Rough plank catwalk around the rear half
                for r in (.477,.545): box('plank',0,-r,.473,r*.802,.064,.026)
                for x in (-.154,.154):
                    box('edge',x,-.496,.401,.021,.021,.528)
                box('rim',0,-.493,.665,.433,.017,.019)
                beam('edge',(-.157,-.489,.236),(.157,-.489,.465),.018)
                beam('edge',(-.157,-.512,.465),(.157,-.512,.236),.018)
                box('iron',0,-.531,.447,.421,.047,.023)
    # Exposed generator foundation, steel columns and temporary edge rails
    box('cast',.264,.695,.235,.942,.435,.328,.054)
    for x in (-.138,.664):
        for y in (.552,.847):
            box('oxide',x,y,.535,.022,.025,.391)
    for z in (.503,.692):
        box('edge',.262,.845,z,.874,.023,.024)
        beam('iron',(-.134,.546,z),(-.134,.85,z),.02)
        beam('iron',(.665,.54,z),(.665,.85,z),.02)
    for s in (-1,1):
        beam('rib',(.261+s*.4,.84,.389),(.261-s*.4,.84,.683),.026)
    disk('iron',0,0,.22,.313,.049,12)
    disk('joint',0,0,.246,.251,.017,12)
    with local((-.19,-.188,0),.17):
        for j in range(3): box('plank',0,j*.078,.275,.399,.071,.04)
    for j in range(3): box('moss',.22,.077+j*.062,.286,.349,.045,.062)
    # Stepladder
    with local((.104,.37,.351),rx=-.49):
        for x in (-.084,.084): box('iron',x,0,0,.02,.025,.41)
        for z in (-.127,-.052,.023,.098,.173): box('rib',0,0,z,.17,.021,.017)

def shard(x,y,z,r,h,p,angle):
    with local((x,y,z),angle):
        n=R.choice([4,5,6])
        vs=[(r*cos(TAU*i/n)*U(.61,1.),r*sin(TAU*i/n)*U(.36,.74)) for i in range(n)]
        skin([[(a,b,-z*.53) for a,b in vs],[(a*.81,b*.88,U(.33,1)*h) for a,b in vs]],
             p,endpaints=(p,R.choice(['broken','ash','joint']) if p!='cinder' else p))

def torn_end():
    # A jagged rolled edge and a dark inset on either side of the break.
    tears=(.018,.001,.009,-.012,.024,-.008,.011,-.004)
    def lip(r):
        return [(x,y,d) for (x,y,_),d in zip(ring(0,r,8),tears)]
    skin([ring(-.029,.044,8),lip(.046),lip(.029),ring(-.026,.027,8)],
         ['char','rim','iron'],endpaints=('char','black'))

def wreckage():
    # Both halves rest across fallen plates at different angles. Retain the
    # casting, sleeve bands and muzzle silhouette of the finished model.
    with local((.17,.222,.262),-.58,1.302,.15):
        with local(ry=pi/2):
            lathe(['iron','moss','char'],0,0,[(-.12,.122),(-.102,.136),(.102,.136),(.12,.122)],10)
        lathe(['iron','moss','edge','olive','moss','olive'],0,0,
              [(.091,.093),(.149,.08),(.165,.07),(.187,.07),(.256,.054),(.278,.044),(.46,.044)],8)
        for z in (.293,.423): disk('rim',0,0,z,.051,.021,8)
        with local((0,0,.479)): torn_end()
    with local((-.169,-.193,.328),-.21,1.845):
        with local(rx=pi): torn_end()
        lathe(['olive','moss','edge'],0,0,[(.024,.044),(.175,.042),(.203,.036),(.335,.036)],8)
        disk('rim',0,0,.166,.048,.024,8)
        disk('iron',0,0,.298,.042,.018,8)
        with local((0,0,.323)): brake()

def rubble():
    soil(2)
    for j in (0,1,2,3,4,5,7):
        with local(rz=j*pi/4):
            h=U(.185,.361)
            wall_piece([(.079,.76),(h,.735),(h-.024,.561),(.081,.552)],['ash','broken','ash','joint'],shrink=.084,fracture=.067)
            if j in (1,3,5,7):
                for x in (-.119,-.05,.086):
                    pipe('oxide',[(x,-.66,h-.05),(x,-.66,h+.047),(x+U(-.046,.038),-.69,h+U(.074,.134)),
                                  (x+U(-.081,.04),U(-.78,-.55),h+U(.11,.187))],.008,4,False)
    for _ in range(24):
        a=U(0,TAU); r=U(.26,.759)
        shard(r*cos(a),r*sin(a),.089+.096*r,U(.057,.19),U(.065,.206),R.choice(['ash','cinder','broken','joint']),a)
    for _ in range(13):
        a=U(0,TAU); r=U(.065,.84)
        rock(r*cos(a),r*sin(a),.073+.092*r,.064,.061,.074,'cinder')
    with local((.286,.604,.195),-.23,.086,-.124):
        box('ash',0,0,0,.599,.414,.209,.065)
        box('broken',.065,-.069,.121,.506,.312,.084,.032)
    with local((.461,.504,.449),-.901,1.785):
        chimney(True)
    for j in range(4):
        with local((-.292+.117*j,-.236+.056*j,.21),U(.15,1.16),U(.18,.68),U(-.62,.62)):
            box('char',0,0,0,.188,.344,.066,.027)
            box('deep' if j!=2 else 'ash',0,0,.034,.173,.295,.036)
    with local((-.369,.178,.261),.17,-.81,.052):
        box('iron',0,0,0,.347,.268,.048)
        for i in range(7): box('rim',0,-.118+.035*i,.034,.301,.017,.023)
    for j in range(4):
        pipe('iron',[(.52-.045*j,-.261,.124),(.399-.044*j,-.296,.292),(.36-.041*j,-.327,.316),(.178-.022*j,-.376,.278)],.012,4,False)

    # Pale fracture faces and loose fines over the charred center.
    for x,y,z,r,angle in [(-.49,-.46,.16,.176,.7),(-.27,-.45,.155,.134,-.8),
            (.065,-.36,.165,.114,-1.3),(.32,-.24,.16,.158,.85),
            (.235,.025,.174,.181,2.25),(-.599,-.001,.154,.113,-.2),
            (.507,.124,.155,.162,.26),(-.166,.438,.136,.164,.76)]:
        shard(x,y,z,r,.148,'broken',angle)
        rock(x+.048,y-.088,.136,.061,.057,.079,'joint',4)
    wreckage()

def model():
    global g
    g=Shell('Building')
    soil(0); casemate(); sacks(); generator(); fixed_details()
    g=Shell('Turret'); turret()
    g=Shell('Gun'); gun()
    g=Shell('Scaffold'); scaffold()
    g=Shell('Rubble'); rubble()
    for k,m in meshes.items():
        print(k,m.tris(),[tuple(round(f(v[i] for v in m.v),5) for i in range(3)) for f in (min,max)])
    print('Total triangles',sum(m.tris() for m in meshes.values()),flush=True)
def clear():
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene

def make_mat(name,base,r,m):
    material=bpy.data.materials.new(name)
    material.use_nodes=True
    shader=material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=lin(base)
    shader.inputs['Metallic'].default_value=m
    shader.inputs['Roughness'].default_value=r
    return material

def assemble(draft=False):
    model()
    for p,(ma,col) in paints.items():
        key=p if draft else ma
        if key not in mats: mats[key]=make_mat(key,col,*properties[ma])
    for name in [ROOT,*PARTS]:
        parent,pivot=PARTS.get(name,(None,BASE))
        me=None
        if name in meshes:
            s=meshes[name]
            me=bpy.data.meshes.new(name)
            me.from_pydata([v-V(pivot) for v in s.v],[],s.f)
            used={}
            for face,paint,sm in zip(me.polygons,s.surfaces,s.smooth):
                key=paint if draft else paints[paint][0]
                if key not in used:
                    used[key]=len(used)
                    me.materials.append(mats[key])
                face.material_index=used[key]; face.use_smooth=sm
            me.update()
        ob=bpy.data.objects.new(name,me)
        scene.collection.objects.link(ob)
        objs[name]=ob
        if parent is not None:
            ob.parent=objs[parent]
            ob.location=V(pivot)-V(PARTS.get(parent,(None,BASE))[1])
        if not me: ob.empty_display_size=.06
    bpy.context.view_layer.update()

def bvh(keys):
    vs=[]; fs=[]; ps=[]
    for name in keys:
        s=meshes[name]
        fs.extend([[i+len(vs) for i in f] for f in s.f])
        vs.extend(s.v)
        ps.extend(s.surfaces)
    return BVHTree.FromPolygons(vs,fs),ps
def coverage(n=384):
    tree,ps=bvh(STATES[0]); top=0;colored=0
    for j in range(n):
        for i in range(n):
            hit=tree.ray_cast(((2*i+1)/n-1,(2*j+1)/n-1,2),(0,0,-1))[2]
            if hit is not None:
                top+=1; colored+=int(ps[hit]=='team')
    print('TeamColor coverage',colored,top,round(100*colored/top,3),'%',flush=True)
    return colored/top

# Preview stage is created only after export.
def studio(quick=False):
    scene.render.engine='CYCLES'
    scene.cycles.samples=4 if quick else 14
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.render.image_settings.file_format='PNG'
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    world=bpy.data.worlds.new('Daylight')
    world.use_nodes=True; scene.world=world
    bg=world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.72,.819,1.,1.)
    bg.inputs['Strength'].default_value=.66
    sun=bpy.data.lights.new('Sun','SUN')
    lamp=bpy.data.objects.new('Sun',sun); scene.collection.objects.link(lamp)
    sun.energy=3.72; sun.angle=radians(4)
    sun.color=(1,.901,.765)
    lamp.rotation_euler=V((.56,.32,-1)).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.cameras.new('RTS')
    ob=bpy.data.objects.new('RTS',cam); scene.collection.objects.link(ob)
    scene.camera=ob
    cam.type='ORTHO'
    az=radians(48); el=radians(50)
    side=V((cos(az),sin(az),0))
    toward=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    ob.location=toward*8+V((0,0,.138))
    ob.rotation_euler=(-toward).to_track_quat('-Z','Y').to_euler()
    # Render-only sandy plain. No stage materials or scene helpers enter the GLB.
    bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,-.001))
    sand=make_mat('Preview sand',(181,154,117),.95,0)
    bpy.context.object.data.materials.append(sand)
    nd=sand.node_tree.nodes; link=sand.node_tree.links.new
    out=nd.get('Principled BSDF')
    co=nd.new('ShaderNodeTexCoord')
    def grain(scale,detail,a,b):
        n=nd.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail; n.inputs['Roughness'].default_value=.73
        link(co.outputs['Object'],n.inputs['Vector'])
        q=nd.new('ShaderNodeValToRGB')
        q.color_ramp.elements[0].position=.259; q.color_ramp.elements[1].position=.742
        q.color_ramp.elements[0].color=lin(rgb(a)); q.color_ramp.elements[1].color=lin(rgb(b))
        link(n.outputs['Fac'],q.inputs[0]); return q.outputs[0]
    mix=nd.new('ShaderNodeMixRGB');mix.inputs[0].default_value=.29
    link(grain(3.4,7,'937657','d1b994'),mix.inputs[1])
    link(grain(144,3,'8d7757','d2b98f'),mix.inputs[2])
    link(mix.outputs[0],out.inputs['Base Color'])
    def shot(path,w,h,width):
        cam.ortho_scale=width
        scene.render.resolution_x=w;scene.render.resolution_y=h
        scene.render.filepath=os.path.join(OUT,path)
        bpy.ops.render.render(write_still=True)
    for k in ('Scaffold','Rubble'): objs[k].hide_render=True
    shot('draft.png' if quick else 'preview.png',1080 if quick else 1728,900 if quick else 1440,2.97)
    for k in ('Scaffold','Rubble'): objs[k].hide_render=False
    objs['Building'].location=-side*2.74
    objs['Rubble'].location=side*2.74
    shot('draft-states.png' if quick else 'preview-states.png',1680 if quick else 3072,510 if quick else 944,8.39)

if __name__=='__main__' and '--draft' in sys.argv:
    clear(); assemble(True); coverage(); studio(True)

def activate(names):
    bpy.ops.object.select_all(action='DESELECT')
    for n in names: objs[n].select_set(True)
    bpy.context.view_layer.objects.active=objs[names[0]]
def unwrap():
    # Individual projections, then a single pack for all states. Match the area
    # per texel across parts, reserving more texels for the active building.
    for name in meshes:
        activate([name])
        me=objs[name].data
        me.uv_layers.new(name='Atlas')
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=radians(62),island_margin=.0,
                                 area_weight=.05,correct_aspect=False,scale_to_bounds=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        me.calc_loop_triangles()
        uv=me.uv_layers.active.data
        ta=sa=0.
        for tri in me.loop_triangles:
            a,b,c=[uv[i].uv.copy() for i in tri.loops]
            ta+=abs((b-a).cross(c-a))*.5; sa+=tri.area
        fac=sqrt(sa/ta)*(.55 if name in ('Scaffold','Rubble') else (1.21 if name in ('Gun','Turret') else 1.))
        for v in uv: v.uv*=fac
        # Reserve the large islands for surfaces visible from above.
        for poly in me.polygons:
            if poly.normal.z<-.97 and (poly.center.z<.035 or poly.area>.048):
                for loop in poly.loop_indices: uv[loop].uv*=.17
    activate(list(meshes))
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True,rotate_method='CARDINAL',margin=.00145,
                             margin_method='FRACTION',shape_method='CONVEX',scale=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    for name in meshes:
        me=objs[name].data;uv=me.uv_layers.active.data
        area=0
        for t in me.loop_triangles:
            a,b,c=(uv[i].uv.copy() for i in t.loops)
            area+=abs((b-a).cross(c-a))*.5
        print(name,'atlas coverage',round(area*100,2),'%',flush=True)

if __name__=='__main__' and '--layout' in sys.argv:
    clear(); assemble(); coverage(); unwrap()

# Surface bake. Every covered texel is unprojected back onto the original
# triangle. This preserves world-space weathering across material and UV splits.
N=2048
rand=random.Random(8124)
def n3(x,y,z): return noise.noise((x,y,z),noise_basis='PERLIN_NEW')
def gap(t): return abs(t-round(t))
def vein(x,y,z,rate,lump,grain):
    # Partial, branching hairlines in drying ground and fractured concrete.
    a=rate*x+.112*lump+.053*grain
    b=rate*y+.153*grain+.018*sin(132*x+71*z)
    c=rate*z+.119*lump+.051*grain
    k=1+noise.noise((a,b,c),noise_basis='VORONOI_F2F1')
    return max(0.,1.-k/.068)*clamp(.58+2*n3(x*9+.62,y*9,z*9))
def mark_pixel(p,name,xyz,nz,e,variation,cloth):
    x,y,z=xyz
    ma,(r,h,b)=paints[p]
    rough,metal=properties[ma]
    low=n3(7*x+3.78,7*y,7*z)
    mid=n3(27*x,27*y+8.7,27*z)
    grit=n3(86*x,86*y,86*z+1.38)
    dust=rust=0.
    fine=(rand.random()-.5)*2.
    value=low*10+mid*8+grit*7+fine*4.2
    if name=='Rubble':
        value-=clamp(.93-(x*x+y*y)*1.37+.49*low+.42*mid)*29
        if ma=='Steel' and z>.26: value+=clamp((z-.26)*12)*14
    if ma=='Concrete':
        s=round(atan2(x,-y)/(pi/4))*pi/4
        a=x*cos(s)+y*sin(s); d=-y*cos(s)+x*sin(s)
        if y>.468 and -.23<x<.8:
            a,d=(x,y) if abs(x-.29)<.43 else (y,x)
        u=z if nz<.64 else d
        lines=gap((u+.00093*grit+.0014*mid)/.096+.068)
        joint=gap((a+.001*grit)/.341+.23+floor(u/.096)*.36)
        boards=n3(a*5,u*179,9.47)
        value+=5*boards-19*max(0,1-lines*16)-12*max(0,1-joint*43)
        value+=mid*6+grit*6+fine*6
        value-=vein(x,y,z,6.,mid,grit)*62
        # Cured form-tie holes on top of the coping, and mineral runoff.
        if name=='Building' and .548<d<.787 and z<.433:
            if nz>.73:
                tie=sqrt((abs(a)-.157)**2+(d-.607)**2)
                value-=max(0,1-abs(tie-.009)*245)*28+max(0,1-tie*123)*37
                value-=clamp(1-abs(abs(a)-.231)*55)*clamp(1-abs(d-.679)*9)*19
        streak=n3(61*a+.075*mid,z*3.7,d*9)
        if nz<.55:
            value-=clamp((streak+.084)*2)*(19+max(0.,.39-z)*23)
            value+=n3(189*a,z*9,d*11)*9
        elif nz>.84:
            value-=clamp(1-e*22)*clamp(.48+streak*1.16+mid*.4)*22
        # Coarse aggregate on chipped edges
        wear=clamp(1-e*73+mid*.45+grit*.6)
        value-=wear*(16+clamp(grit+fine*.5)*24)
        value-=clamp((-.375-grit-.18*fine)*9)*16
        dust=clamp((.322-z)*3.2+.11*mid)*.68
    elif ma in ('Steel','TeamColor','Dark'):
        value+=variation+max(0.,nz)*5
        value-=clamp(.23+mid*.8+low+grit*.65)*8
        wear=clamp(1.-e*117+grit*.52+mid*.24+fine*.073)
        value-=(31 if ma=='TeamColor' else 19)*wear
        # Surface oxidation, primarily in runoff and at fasteners
        tide=n3((x+.71*y)*126,7*z,y*6)
        rust=clamp(.37+mid*.86+grit*.92+tide+fine*.09)*wear*.54
        if p in ('bolt','oxide'): rust+=.23
        if ma=='TeamColor': rust*=.55
        if name=='Turret' and p in ('team','olive') and .42<z<SHIELD_TOP:
            # Runoff on the two planes follows the nearest fastener down
            # the slope, continuing across the transition between paints.
            xx=abs(x); yy=y-TURN[1]
            front=abs(yy+.283-.51*(xx-.118)-.65*(z-.418))<.014
            side=abs(xx-.419+.2*(yy+.12949)+.232*(z-.418))<.014
            if front or side:
                for a,hole in FRONT_STUDS if front else SIDE_STUDS:
                    drop=hole+.006-z
                    if not -.015<drop<.166: continue
                    lateral=(xx-a-.003 if front else yy-a-.001)+.003*mid+.001*grit
                    run=clamp(1.-abs(lateral)*(65+drop*310))*clamp(1.-drop*6.5)
                    rust+=run*(.73+mid*.46+grit*.2)
                    value-=run*(32+16*grit)
                value-=clamp((.52-z)*9+mid*.16)*11
                value+=tide*6+grit*3
        if name=='Gun':
            extent=(PITCH[1]-y)*cos(ELEVATION)+(z-PITCH[2])*sin(ELEVATION)
            value-=clamp((extent-.74)*6+.19*mid)*12
            if .29<extent<.65:
                value+=4*n3(x*90,y*4,(z+y*tan(ELEVATION))*90)
        if p in ('black','iron','char'): value*=.6
        if name=='Building' and z>.563 and (x-STACK[0])**2+(y-STACK[1])**2<.011:
            soot=clamp((z-STACK[2]+.065)*17+.23*mid+.14*grit)
            value-=soot*(25+clamp((tide+.21)*2)*11)
        dust=clamp((.46-z)*1.9+.08*low)*.38
    elif p=='sack':
        length,across,height=cloth
        seam=min(abs(height-.48+.04*mid)+max(0,-across),abs(abs(length)-.824+.022*grit)*1.2)
        fold=abs(abs(length)-.73+.035*mid+.034*across)
        value-=clamp(1-fold*9)*16
        value+=variation+8*mid+6*grit+5*fine
        value-=clamp(1-seam*8.8)*(38+6*sin(46*length))
        value-=clamp((abs(length)-.52)*2.7)*(9+9*sin(across*16+mid))
        value-=clamp(-height)*20
        value+=2.8*sin(520*x+427*y)+2.8*sin(560*z+78*x)
    elif p=='plank':
        value+=n3(27*x,62*y,z*211)*29+variation
        value-=clamp(1-e*201)*24
    elif ma=='Earth':
        value+=low*6+mid*4+grit*4+fine*4
        value-=vein(x,y,z,11,mid,grit)*32
        value+=clamp((grit+.32*fine-.445)*8)*9
        value-=clamp(.38+mid)*clamp(z*4)*20
        if p=='cinder': value*=.62
        if p=='dirt':
            value+=9-31*clamp((z-.071)*5.5+.078*mid+.024*grit)
            value+=6*n3(x*16+z*8,y*16-z*14,z*38)
            # The toe fades to a lower contrast windblown sand.
            value=9+(value-9)*(.48+.52*clamp(15*z))
            if name=='Rubble':
                value-=clamp(1.67-1.48*(x*x+y*y)+.29*low+.29*mid)*75
    elif ma=='Glass':
        value+=sin((z*58+x*12))*11+12
    if rust:
        r+=(119-r)*rust; h+=(68-h)*rust; b+=(34-b)*rust
    if dust:
        r+=(167-r)*dust; h+=(140-h)*dust; b+=(97-b)*dust
    rough=clamp(rough+.044*mid+.031*grit+.018*fine,.29,.97)
    return (int(clamp(r+value,11,246)),int(clamp(h+value,10,246)),int(clamp(b+value,8,246)),
            int(rough*255),int(metal*255))

def bake_node(name,tree,colour,packed,mask,occ):
    s=meshes[name];me=objs[name].data
    uv=[v.uv.copy()*N-V((.5,.5)) for v in me.uv_layers.active.data]
    me.calc_loop_triangles()
    adj={}
    for j,f in enumerate(s.f):
        for k,b in enumerate(f):
            a=f[k-1]
            adj.setdefault((min(a,b),max(a,b)),[]).append(j)
    edges=[]; var=[]; cloth={}
    for j,f in enumerate(s.f):
        norm=me.polygons[j].normal.copy()
        sharp=[]
        for k,b in enumerate(f):
            a=f[k-1]
            faces=adj[min(a,b),max(a,b)]
            if len(faces)==1 or any(norm.dot(me.polygons[jj].normal)<.865 for jj in faces):
                vec=(s.v[b]-s.v[a]).cross(norm).normalized()
                sharp.append((vec,vec.dot(s.v[a])))
        edges.append(sharp)
        if s.surfaces[j]=='sack' and len(f)==6 and f[0]>f[1]:
            for i in range(24):
                cloth[min(f)+i]=V(((-1,-.69,.662,1)[i//6],-cos(i*pi/3),sin(i*pi/3)))
        var.append(rand.uniform(-4.,4.))
    # One deterministic hemisphere sample per texel, filtered within the atlas.
    # The finished casemate is sampled separately so the gun casts no baked shadow on it.
    dirs=[]
    for _ in range(4096):
        a=rand.random()*TAU; r=sqrt(rand.random())
        dirs.append(V((r*cos(a),r*sin(a),sqrt(1-r*r))))
    for tri in me.loop_triangles:
        j=tri.polygon_index
        p=s.surfaces[j]
        A,B,C=[s.v[v] for v in tri.vertices]
        norm=tri.normal.copy()
        if norm.length<.01: continue
        tang=basis_for(norm).to_3x3()
        u,v,w=[uv[i] for i in tri.loops]
        lx=max(0,ceil(min(u.x,v.x,w.x))); hx=min(N-1,floor(max(u.x,v.x,w.x)))
        ly=max(0,ceil(min(u.y,v.y,w.y))); hy=min(N-1,floor(max(u.y,v.y,w.y)))
        db,dc=B-A,C-A; f=v-u; h=w-u;det=f.cross(h)
        if abs(det)<1e-9:continue
        bx=h.y/det;by=-h.x/det;cx=-f.y/det;cy=f.x/det
        lines=edges[j] if p not in ('dirt','sack','cinder') else []
        variation=var[j]
        if p=='sack':
            l,m,o=[cloth[i] for i in tri.vertices]; variation=var[min(len(var)-1,j-j%20)]*2.
        for y in range(ly,hy+1):
            b0=(y-u.y)*by-u.x*bx; c0=(y-u.y)*cy-u.x*cx
            for x in range(lx,hx+1):
                b=b0+x*bx; c=c0+x*cx
                if b<0 or c<0 or b+c>1: continue
                idx=y*N+x;pos=A+db*b+dc*c
                cloth_uv=l*(1-b-c)+m*b+o*c if p=='sack' else None
                near=.1
                for axis,d in lines:near=min(near,abs(axis.dot(pos)-d))
                cr,cg,cb,rough,metal=mark_pixel(p,name,pos,norm.z,near,variation,cloth_uv)
                k=3*idx
                colour[k]=cr;colour[k+1]=cg;colour[k+2]=cb
                packed[idx*2]=rough; packed[idx*2+1]=metal
                mask[idx]=1
                # The non-planar slope quads receive continuous height shading below.
                # Avoid self-occlusion where BVH and render triangulation disagree.
                if p in ('dirt','bank','cinder') or (norm.z<-.98 and pos.z<.008): continue
                d=tree.ray_cast(pos+norm*.0013,tang@dirs[rand.getrandbits(12)],.115)[3]
                occ[idx]=0 if d is None else int(clamp(1-d/.115)*255)
    print('Painted',name,flush=True)

def finish_map(colour,packed,mask,occ):
    # A separable, masked box filter keeps the soft contact patina off empty pixels.
    row=array('H',[0])*(N*N)
    cnt=bytearray(N*N)
    for base in range(0,N*N,N):
        v=sum(occ[base:base+2]); k=sum(mask[base:base+2])
        for x in range(N):
            i=base+x
            if x<N-2:v+=occ[i+2];k+=mask[i+2]
            if x>=3:v-=occ[i-3];k-=mask[i-3]
            row[i]=v;cnt[i]=k
    for x in range(N):
        v=row[x]+row[x+N]; k=cnt[x]+cnt[x+N]
        for i in range(x,N*N,N):
            if i<N*(N-2):v+=row[i+2*N];k+=cnt[i+2*N]
            if i>=N*3:v-=row[i-3*N];k-=cnt[i-3*N]
            if mask[i] and k:
                f=1.-.42*v/(255*k)
                a=3*i
                colour[a]=int(colour[a]*f);colour[a+1]=int(colour[a+1]*f);colour[a+2]=int(colour[a+2]*f)
    # Extend islands into the gutter for mips and JPEG chroma subsampling.
    for _ in range(5):
        old=mask[:]
        for i in range(N+1,N*(N-1)-1):
            if old[i]: continue
            j=i-1 if old[i-1] else (i+1 if old[i+1] else (i-N if old[i-N] else (i+N if old[i+N] else 0)))
            if not j: continue
            mask[i]=1
            colour[3*i:3*i+3]=colour[3*j:3*j+3]
            packed[2*i:2*i+2]=packed[2*j:2*j+2]
    small=bytearray(3*(N//2)**2)
    for y in range(0,N,2):
        for x in range(0,N,2):
            i=(y*N+x)*2; a=3*((y//2)*(N//2)+x//2)
            small[a]=255
            for k in (0,1):
                j=i+k
                small[a+k+1]=(packed[j]+packed[j+2]+packed[j+N*2]+packed[j+N*2+2])//4
    return small
def jpeg_image(name,res,data,is_packed):
    # Save linear pixels through the Standard view to get an exact sRGB JPEG.
    # The second image is read back as data, with G roughness and B metalness.
    fn=os.path.join(OUT,'.'+name+'.jpg')
    img=bpy.data.images.new(name+' scratch',width=res,height=res,float_buffer=True,alpha=False)
    lut=[srgb(i) for i in range(256)]
    buf=array('f',[1.0])*(res*res*4)
    for k in range(3):
        buf[k::4]=array('f',(lut[v] for v in data[k::3]))
    img.pixels.foreach_set(buf);img.update()
    scene.view_settings.view_transform='Standard';scene.view_settings.look='None'
    cfg=scene.render.image_settings;cfg.file_format='JPEG';cfg.quality=85;cfg.color_mode='RGB'
    img.save_render(fn,scene=scene)
    bpy.data.images.remove(img)
    image=bpy.data.images.load(fn,check_existing=False)
    image.name=name
    image.colorspace_settings.name='Non-Color' if is_packed else 'sRGB'
    image.pack()
    os.remove(fn)
    return image
def bake():
    start=time.monotonic()
    mask=bytearray(N*N);occ=bytearray(N*N)
    color=bytearray((87,79,62))*(N*N)
    packed=bytearray((215,14))*(N*N)
    for keys in [['Building'],['Turret','Gun'],['Scaffold'],['Rubble']]:
        tree,_=bvh(keys)
        for name in keys: bake_node(name,tree,color,packed,mask,occ)
    print('Raster coverage',sum(mask)/len(mask),flush=True)
    small=finish_map(color,packed,mask,occ)
    base=jpeg_image('Casemate_BaseColor',N,color,False)
    rm=jpeg_image('Casemate_Surface',N//2,small,True)
    for mat in mats.values():
        nd=mat.node_tree.nodes; link=mat.node_tree.links.new
        bs=nd.get('Principled BSDF')
        a=nd.new('ShaderNodeTexImage');a.image=base; a.location=(-690,300)
        b=nd.new('ShaderNodeTexImage');b.image=rm; b.location=(-690,-140)
        split=nd.new('ShaderNodeSeparateColor');split.location=(-365,-120)
        link(a.outputs[0],bs.inputs['Base Color']); link(b.outputs[0],split.inputs[0])
        link(split.outputs[1],bs.inputs['Roughness']); link(split.outputs[2],bs.inputs['Metallic'])
        bs.inputs['Base Color'].default_value=(1,1,1,1)
        bs.inputs['Roughness'].default_value=1.;bs.inputs['Metallic'].default_value=1.
    print('Atlas bake seconds',round(time.monotonic()-start,1),flush=True)

def export():
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT,FILE),export_format='GLB',
        export_image_format='JPEG',export_jpeg_quality=85,export_image_quality=85,export_apply=True,
        export_materials='EXPORT',export_yup=True,export_cameras=False,export_lights=False,
        export_animations=False,export_texcoords=True,export_normals=True)
    share_textures()
    print('GLB bytes',os.path.getsize(FILE),flush=True)

def share_textures():
    # Some releases emit one identical texture reference per material, even
    # with shared images. Coalesce those references for game loaders.
    with open(FILE,'rb') as f:
        magic,version,size,jlen,kind=struct.unpack('<4sIIII',f.read(20))
        doc=json.loads(f.read(jlen)); payload=f.read()
    tex=[]; remap={}
    for index,t in enumerate(doc['textures']):
        if t not in tex: tex.append(t)
        remap[index]=tex.index(t)
    for m in doc['materials']:
        for field in ('baseColorTexture','metallicRoughnessTexture'):
            info=m['pbrMetallicRoughness'][field]
            info['index']=remap[info['index']]
    doc['textures']=tex
    for im in doc['images']: im['name']=im['name'].lstrip('.')
    data=json.dumps(doc,separators=(',',':')).encode('utf8')
    data+=b' '*(-len(data)%4)
    with open(FILE,'wb') as f:
        f.write(struct.pack('<4sIIII',magic,version,20+len(data)+len(payload),len(data),kind))
        f.write(data); f.write(payload)

def build():
    clear();assemble();coverage(512)
    unwrap();bake();export()
    studio()

# Fresh-process audit. Reads actual GLB geometry, not the authoring mesh.
def fmt(v):
    return '('+', '.join(f'{(0. if abs(x)<.000005 else x):.5f}'.rstrip('0').rstrip('.') for x in v)+')'
def y_up(v): return V((v.x,v.z,-v.y))

def check_motion(names,pts):
    # Measure the imported tip plane independently of the designed reach.
    turn=names['Turret'].matrix_world.translation
    pitch=names['Gun'].matrix_world.translation
    axis=V((0,-cos(ELEVATION),sin(ELEVATION)))
    distance=max((p-pitch).dot(axis) for p in pts['Gun'])
    lip=[p for p in pts['Gun'] if distance-(p-pitch).dot(axis)<1e-5]
    assert len(lip)>=8
    tip=sum((V([f(p[i] for p in lip) for i in range(3)]) for f in (min,max)),V())*.5
    reach=turn.y-tip.y
    forward=turn.y-min(v.y for v in pts['Gun'])
    assert abs(tip.x-turn.x)<.00001 and .9<=reach<=forward<=.95
    assert (tip-pitch).normalized().dot(axis)>.99999
    print('Muzzle center',fmt(tip),'horizontal reach',round(reach,5),'including lip',round(forward,5))

    def tris(key):
        return [tuple(t.vertices) for t in names[key].data.loop_triangles]
    gun=BVHTree.FromPolygons(pts['Gun'],tris('Gun'),all_triangles=True)
    widths=[]
    for at in (.375,.55):
        center=pitch+axis*at
        a,b=[gun.ray_cast(center+V((s,0,0)),(-s,0,0))[0] for s in (-1,1)]
        widths.append((a-b).length)
    print('Sleeve diameters',fmt(widths))
    assert all(.07<=w<=.09 for w in widths)

    # Sample the rest-pitch sweep against the fixed mesh. Exclude the pit
    # floor where the turntable is intentionally seated.
    base=pts['Building']
    fixed=BVHTree.FromPolygons(base,[t for t in tris('Building') if
                               max(base[i].z for i in t)>.24],all_triangles=True)
    moving=pts['Turret']+pts['Gun']
    faces=tris('Turret')+[tuple(i+len(pts['Turret']) for i in t) for t in tris('Gun')]
    radius=max((v-turn).xy.length for v in moving)
    assert radius+max(abs(turn.x),abs(turn.y))<=1.00001
    for angle in range(0,360,5):
        rot=M.Rotation(radians(angle),3,'Z')
        tree=BVHTree.FromPolygons([turn+rot@(p-turn) for p in moving],faces,all_triangles=True)
        assert not fixed.overlap(tree),('Fixed mesh intersection at yaw',angle)
    print('Rest-pitch yaw sweep clear in 5-degree steps, radius',round(radius,5))
    return tip,reach,forward,widths

def verify():
    clear()
    path=os.path.join(OUT,FILE)
    with open(path,'rb') as stream:
        header=stream.read(20)
        magic,version,length,jlen,typ=struct.unpack('<4sIIII',header)
        assert magic==b'glTF' and version==2 and length==os.path.getsize(path)
        data=json.loads(stream.read(jlen))
    bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    names={o.name:o for o in scene.objects}
    assert set(names)=={ROOT,*PARTS}, list(names)
    print('Fresh Blender',bpy.app.version_string,'re-import',FILE, length,'bytes')
    rows=[]; pts={}; count={}
    for k in [ROOT,*PARTS]:
        ob=names[k]; parent=ob.parent.name if ob.parent else None
        origin=ob.matrix_world.translation
        expected,point=PARTS.get(k,(None,BASE))
        assert parent==expected and (origin-V(point)).length<.00001, (k,parent,origin)
        count[k]=0;pts[k]=[]
        if ob.type=='MESH':
            me=ob.data
            me.calc_loop_triangles()
            count[k]=len(me.loop_triangles)
            pts[k]=[ob.matrix_world@v.co for v in me.vertices]
            assert len(me.uv_layers)==1
        print(k,'parent',parent,'triangles',count[k],'world',fmt(origin),'relative',fmt(ob.location))
        rows.append(f'| `{k}` | '+(f'`{parent}`' if parent else '—')+f' | {count[k]:,} | {fmt(origin)} | {fmt(y_up(origin))} |')
    total=sum(count.values());active=sum(count[k] for k in STATES[0])
    print('Total triangles',total,'finished',active)
    bounds={}
    for title,keys in [('All nodes',names),('Finished',STATES[0]),('Scaffold',STATES[1]),('Rubble',STATES[2])]:
        points=[p for k in keys for p in pts[k]]
        low,high=[V([f(p[i] for p in points) for i in range(3)]) for f in (min,max)]
        print(title,'Blender bounds',fmt(low),'to',fmt(high),'size',fmt(high-low))
        bounds[title]=(low,high)
    assert all((a-b).length<.00001 for a,b in zip(bounds['All nodes'],bounds['Finished']))
    low,high=bounds['Finished']
    assert (low-V((-1,-1,0))).length<.00001 and (high.xy-V((1,1))).length<.00001
    # The right wing has no observation hood, so it gives the plate height.
    crest=max(v.z for v in pts['Turret'] if v.x>.2)
    assert .8<=crest<=high.z<=1.3 and abs(high.z-max(v.z for v in pts['Turret']))<.00001
    stack_top=max(v.z for v in pts['Building'])
    assert stack_top<crest-.08
    rim=[v for v in pts['Building'] if abs(v.z-stack_top)<.00001]
    center=(V([min(v[i] for v in rim) for i in range(3)])+V([max(v[i] for v in rim) for i in range(3)]))*.5
    assert (center-names['Smoke'].matrix_world.translation).length<.00001
    print('Chimney top center',fmt(center),'shield crest',round(crest,5))
    tip,reach,forward,widths=check_motion(names,pts)
    assert 6000<=total<=12000 and length<5000000
    assert not any(data.get(k) for k in ('animations','cameras','skins'))
    assert 'KHR_lights_punctual' not in data.get('extensionsUsed',[])
    ma=sorted(m['name'] for m in data['materials'])
    print('Materials',ma)
    assert set(ma)==set(properties) and len(ma)<=6
    assert len(data['textures'])==2
    assert len(data['images'])==2 and all('bufferView' in im and im['mimeType']=='image/jpeg' for im in data['images'])
    for m in data['materials']:
        print(m['name'],m['pbrMetallicRoughness'])
    sizes=[tuple(i.size) for i in bpy.data.images if i.type=='IMAGE' and i.size[0]>0]
    print('Packed JPEG dimensions',sizes)
    assert (2048,2048) in sizes and (1024,1024) in sizes
    # Measure the material visible at the first intersection of orthographic
    # rays, accounting for holes, overlap and occlusion by the other parts.
    vertices=[];faces=[];labels=[]
    for key in STATES[0]:
        m=names[key].data
        for t in m.loop_triangles:
            faces.append(tuple(v+len(vertices) for v in t.vertices))
            labels.append(m.materials[t.material_index].name)
        vertices.extend(pts[key])
    tree=BVHTree.FromPolygons(vertices,faces,all_triangles=True)
    n=768;covered=team=0
    for j in range(n):
        for i in range(n):
            hit=tree.ray_cast(((2*i+1)/n-1,(2*j+1)/n-1,2),(0,0,-1))[2]
            if hit is not None:
                covered+=1;team+=labels[hit]=='TeamColor'
    share=100*team/covered
    print('TeamColor visible top',team,'/',covered,round(share,3),'%')
    assert 8<=share<=12
    report=f"""# Soviet Gun Emplacement

The finished model has a long cannon between two sloped steel wings. The rear is open above the turntable. The generator has a short banded stack, and the destroyed state shows the barrel snapped in two across the collapsed shield.

Show `Building` and its children for the finished state. During construction or destruction, hide that branch and show only `Scaffold` or `Rubble` under the root. A generic glTF viewer may display all three at once.

## Export check

Blender {bpy.app.version_string} re-imported `{FILE}` in a fresh scene. The file is {length:,} bytes ({length/1e6:.2f} MB). There are **{total:,} triangles** across all states and **{active:,}** in the finished state. One unit equals one game tile.

| Geometry | Blender minimum | Blender maximum | Dimensions |
| --- | --- | --- | --- |
"""
    for key,(lo,hi) in bounds.items():
        report+=f'| {key} | {fmt(lo)} | {fmt(hi)} | {fmt(hi-lo)} |\n'
    report+="""
The flat base is at height zero. Blender −Y becomes glTF +Z at the front. glTF uses Y up. The preview uses an orthographic camera looking down 50° from the front right. Its desert ground, camera and light are excluded from the export. There are no animation tracks.

## Hierarchy and world origins

| Node | Parent | Triangles | Blender XYZ | glTF XYZ |
| --- | --- | ---: | --- | --- |
"""+'\n'.join(rows)+f"""

`Turret` turns about its vertical axis at the turntable. `Gun` pitches about local X through the trunnions. Its translation relative to `Turret` is {fmt(names['Gun'].location)} in Blender, {fmt(y_up(names['Gun'].location))} in glTF. The two axes share the same horizontal position.

## Silhouette and clearance

- The muzzle center is at {fmt(tip)} in Blender, **{reach:.3f} tiles** ahead of the turning axis. The foremost lip reaches {forward:.5f} tiles. The barrel points toward Blender −Y at 6.5° above level.
- Two cross-sections of the thermal sleeve measure {widths[0]:.4f} and {widths[1]:.4f} tiles across, excluding the bands.
- The shield plates rise to {crest:.3f} tiles and the observation hood reaches {high.z:.3f}. The chimney ends at {center.z:.3f}, {crest-center.z:.3f} below the plates. The imported rim center matches the `Smoke` empty.
- The moving geometry stays within the square through a full turn. At rest pitch the audit sampled yaw every 5° and found no intersections with fixed geometry above the turntable seat.
- Both alternate states fit inside the finished bounds.

## Appearance

The six materials are {', '.join('`'+m+'`' for m in ma)}. `TeamColor` covers **{share:.2f}%** of the finished silhouette from directly above. This counts {team:,} first hits out of {covered:,} hits on a {n} × {n} ray grid. The weathered mid-grey paint wraps the lower shield and covers the generator deck and stack bands.

All meshes share one UV layout and two embedded quality-85 JPEGs. The 2048 × 2048 color bake includes formwork seams, concrete cracks, runoff, worn paint, rust, dust, soot and contact shading. The 1024 × 1024 surface texture carries roughness in green and metallic in blue. Weathering is baked procedurally in world space using the mesh triangles and ray samples.

## Rebuild and verify

```sh
/opt/homebrew/bin/blender -b --factory-startup --python build.py
/opt/homebrew/bin/blender -b --factory-startup --python build.py -- --verify
```

The first command rebuilds the GLB and both PNGs. The second re-imports the GLB, checks the asset limits and regenerates this report. All requested files and states are included. Runtime tinting, visibility switching and smoke are left to the game.
"""
    with open('NOTES.md','w',encoding='utf8') as f: f.write(report)
    print('Verified.',flush=True)

if __name__=='__main__':
    if '--verify' in sys.argv: verify()
    elif not any(arg in sys.argv for arg in ('--layout','--draft')): build()
