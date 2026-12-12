"""Soviet Tank Works. Run with Blender in background mode.
No assets or libraries outside Blender are needed. Units are game tiles.
"""
import bpy, os, sys, mathutils, struct, json, random, time
from mathutils import Vector as V, Matrix as M
from mathutils.bvhtree import BVHTree
from math import sin, cos, pi, radians, sqrt, hypot, floor, ceil, atan2
from contextlib import contextmanager
from pathlib import Path

HERE=Path(__file__).resolve().parent
os.chdir(HERE)
FILE=HERE/'tank-works.glb'
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
start=time.time()
def log(*a): print('%.1fs'%(time.time()-start),*a,flush=True)
def empty_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
empty_scene()
sc=bpy.context.scene
rng=random.Random(2041)
rand=rng.uniform
# Small palette offsets on the same surface are baked into one atlas.
# material, sRGB, roughness, metallic
C,S,D,E,G,T='Concrete','Steel','Dark','Earth','Glass','TeamColor'
P={
 'cast':(C,(150,145,132),.87,0), 'slab':(C,(154,148,134),.85,0),
 'trim':(C,(163,158,143),.83,0),'base':(C,(134,129,116),.9,0),
 'pad':(C,(149,140,119),.9,0), 'broken':(C,(125,118,105),.94,0),
 'olive':(S,(81,87,62),.81,.08),'pale':(S,(99,102,74),.79,.07),
 'frame':(S,(64,69,50),.81,.1),'pipe':(S,(88,91,67),.8,.12),
 'chim':(S,(79,86,64),.84,.07),'cap':(D,(47,46,39),.91,.05),
 'hook':(D,(145,136,111),.79,.2),'hoist':(S,(134,124,78),.83,.12),
 'rail':(D,(73,69,60),.76,.22),'black':(D,(33,32,28),.92,.05),
 'iron':(D,(54,52,44),.8,.15),'rim':(D,(97,94,82),.78,.22),
 'rust':(D,(99,66,41),.91,.06),'tire':(D,(46,44,38),.9,0),
 'soil':(E,(153,123,85),.99,0),'canvas':(E,(151,135,96),.95,0),
 'sack':(E,(133,121,85),.95,0),'wood':(E,(138,111,75),.92,0),
 'coal':(E,(62,54,44),1.,0),'burn':(D,(69,63,53),.95,0),
 'glass':(G,(61,79,83),.53,.07),'lamp':(G,(249,203,123),.55,0),
 'team':(T,(138,138,135),.8,.08)
}
class Batch:
    def __init__(self,name,pivot=(0,0,0)):
        self.name=name
        self.pivot=V(pivot)
        self.verts=[]; self.faces=[]; self.paint=[]; self.smooth=[]
    def count(self): return sum(len(f)-2 for f in self.faces)
parts={}
def part(name,p=(0,0,0)):
    global B
    B=parts[name]=Batch(name,p)
def mark(label): log(label,B.name,B.count())
X=M.Identity(4)
def R(a,axis='Z'): return M.Rotation(radians(a),4,axis)
@contextmanager
def place(p,az=0,tilt=0,roll=0):
    global X
    x0=X
    X=X@M.Translation(V(p))@R(az)@R(tilt,'Y')@R(roll,'X')
    yield
    X=x0
def vtx(p):
    B.verts.append(X@V(p))
    return len(B.verts)-1
def face(f,k,s=False):
    if k:
        B.faces.append(tuple(f)); B.paint.append(k); B.smooth.append(s)
def rings(levels,k,caps=(True,True),smooth=False):
    # Cross-sections in CCW order looking down the sweep direction.
    rings=[[vtx(p) for p in l] for l in levels]
    n=len(rings[0])
    if caps[0]: face(rings[0][::-1],k if caps[0]==True else caps[0])
    for l,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(n):
            j=(i+1)%n
            face((a[i],a[j],b[j],b[i]), k if type(k)==str else k[l],smooth)
    if caps[1]: face(rings[-1],k if caps[1]==True else caps[1])
def rect(w,d,c=0):
    a=w*.5; b=d*.5
    if not c: return [(-a,-b),(a,-b),(a,b),(-a,b)]
    return [(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)]
def loft(x,y,lev,k,caps=(True,True)):
    rings([[(x+i+(s[0] if s else 0),y+j+(s[1] if s else 0),z) for i,j in rect(w,d,c)] for z,w,d,c,*s in lev],k,caps)
def box(x,y,z,w,d,h,k,c=0,b=0,foot=True):
    bot=z-h*.5; top=z+h*.5
    l=[(bot,w,d,c)]
    if b:
        l.append((top-b,w,d,c))
        l.append((top,w-2*b,d-2*b,c*.75))
    else:l.append((top,w,d,c))
    loft(x,y,l,k,(foot and bot>.081,True))
def ext(poly,low,high,k,axis='Y',caps=(True,True)):
    # Extrude a profile drawn in the XZ or YZ plane.
    def pt(a,b,t): return (a,t,b) if axis=='Y' else (t,a,b)
    sign=sum(a*d-b*c for (a,b),(c,d) in zip(poly,poly[1:]+poly[:1]))
    if (sign>0)==(axis=='Y'): poly=poly[::-1]
    rings([[pt(a,b,t) for a,b in poly] for t in (low,high)],k,caps)
def disk(x,y,z,r,h,k,n=12,cap=True,s=False):
    lathe(x,y,[(z-h*.5,r),(z+h*.5,r)],k,n,(cap,True),s)
def lathe(x,y,zr,k,n=16,caps=(True,True),s=True):
    cs=[(cos(2*pi*i/n),sin(2*pi*i/n)) for i in range(n)]
    rings([[(x+r*a,y+r*b,z) for a,b in cs] for z,r in zr],k,caps,s)
def tube(path,r,k,n=7,caps=(True,True),smooth=False):
    path=list(map(V,path))
    dirs=[(b-a).normalized() for a,b in zip(path,path[1:])]
    a=dirs[0].orthogonal().normalized()
    ls=[]
    for i,p in enumerate(path):
        z=(dirs[max(0,i-1)]+dirs[min(i,len(dirs)-1)]).normalized()
        b=z.cross(a).normalized()
        if b.length<.1: b=z.orthogonal().normalized()
        a=b.cross(z)
        ls.append([p+r*(a*cos(2*pi*j/n)+b*sin(2*pi*j/n)) for j in range(n)])
    rings(ls,k,caps,smooth)
def rod(a,b,r,k,n=6): tube([a,b],r,k,n)
def beam(a,b,w,d,k,caps=(True,True)):
    a,b=V(a),V(b)
    n=(b-a).normalized()
    u=V((0,0,1)).cross(n)
    if u.length<.001: u=V((1,0,0))
    u.normalize(); v=n.cross(u)
    rings([[p+u*i+v*j for i,j in rect(w,d)] for p in (a,b)],k,caps)
def panel(x,y,z,w,d,k='olive',h=.035,handle=True):
    box(x,y,z+.008,w+.024,d+.024,.022,'iron',.035,foot=False)
    box(x,y,z+.014+h*.5,w,d,h,k,.028,.006,False)
    if handle:
        tube([(x-.045,y,z+h+.01),(x-.045,y,z+h+.035),(x+.045,y,z+h+.035),(x+.045,y,z+h+.01)],.007,'iron',5,(False,False))
        for i in (-.29,.29): box(x+i*w,y+d*.5,z+.022,.045,.029,.035,'rail')
def grille(x,y,z,w,d,n=8):
    box(x,y,z+.012,w,d,.035,'frame',.02,foot=False)
    box(x,y,z+.03,w-.038,d-.036,.016,'black',foot=False)
    for i in range(n):
        yy=y+(i-(n-1)*.5)*(d-.05)/n
        box(x,yy,z+.043,w-.034,(d-.05)*.65/n,.021,'pale',foot=False)
    for t in (-1,1): box(x+t*(w*.5-.035),y,z+.056,.014,d-.012,.015,'frame',foot=False)
def ladder(x,y,z0,z1):
    for i in (-1,1):
        a=y+i*.081
        tube([(x,a,z0),(x,a,1.354),(x+.061,a,1.40),(x+.061,a,z1+.115),(x+.036,a,z1+.15),(x-.044,a,z1+.15),(x-.044,a,z1)],.012,'olive',6,(True,False))
        for f in (.06,.51,.91):
            z=z0+(z1-z0)*f
            box(x-.066,a,z,.13,.024,.022,'frame')
    for i in range(12):
        z=z0+i*(z1-z0)/11
        u=x if z<1.322 else x+.061
        rod((u,y-.085,z),(u,y+.085,z),.009,'rail',5)
def guard(a,b,z,h,n):
    x,y=a; u,v=b
    for f in (.53,1):
        beam((x,y,z+f*h),(u,v,z+f*h),.014,.015,'olive')
    for i in range(n+1):
        t=i/n
        box(x+(u-x)*t,y+(v-y)*t,z+h*.5,.018,.018,h+.012,'frame',foot=False)

cx=-.46
deck=1.535
stack=(-.945,.865)
smoke=(*stack,2.465)
door=(cx,-1.005,.058)
crane=(1.005,-.19,.118)
part('Building')
# High-bay shell, open behind the gate. The door runs up into a pocket behind the lintel.
box(cx,.205,.031,1.846,2.30,.062,'base',.04,foot=False)
box(cx,1.18,.705,1.805,.27,1.41,'cast',.07,foot=False)
box(cx,.10,1.264,1.75,1.99,.266,'black')
box(cx,-.86,1.073,1.746,.15,.616,'cast')
for sign in (-1,1):
    x=cx+sign*.831
    loft(x,.131,[(.005,.192,2.34,0),(1.16,.134,2.28,0,-sign*.027,0)],'cast',(False,True))
    box(cx+sign*.80,.18,1.238,.112,2.25,.197,'frame')
    box(cx+sign*.854,.17,1.245,.02,2.176,.128,'glass')
    for j in range(13):
        box(cx+sign*.87,-.91+j*.18,1.242,.035,.016,.155,'frame')
    for z in (1.147,1.337):box(cx+sign*.87,.168,z,.064,2.26,.045,'olive')
    for j,y in enumerate([-.86,-.17,.525,1.215]):
        w=.24 if j in (0,3) else .165
        loft(cx+sign*.868,y,[(.0,.21,w+.1,.03),(.28,.21,w+.1,.03),(.99,.125,w,.02,-sign*.022,0),(1.134,.12,w,.019,-sign*.03,0)],'cast',(False,True))
        if j in (0,3):box(cx+sign*.83,y,1.219,.175,w,.292,'cast',.018)
        else:
            box(cx+sign*.861,y,1.245,.094,w*.46,.205,'trim')
        box(cx+sign*.913,y,1.103,.081,w+.022,.054,'olive')
    # Projecting portal cheeks, feet and rails
    x=cx+sign*.856
    prof=[(-1.251,.0),(-1.251,.195),(-1.159,.829),(-1.149,1.0),(-.849,1.0),(-.849,.0)]
    ext(prof,x-.118,x+.118,'cast','X')
    box(x,-1.17,.099,.257,.195,.198,'base',.02,.009,False)
    box(cx+sign*.75,-1.053,.453,.038,.17,.838,'black')
    box(cx+sign*.758,-1.105,.448,.05,.072,.807,'frame')
    box(cx+sign*.723,-1.147,.452,.028,.027,.795,'rim')
    box(cx+sign*.813,-1.205,.483,.075,.053,.475,'olive')
    for z in (.293,.671):
        box(cx+sign*.813,-1.234,z,.078,.017,.034,'rail')
# Faceted heavy cowl with a clerestory above
ext([(-1.425,.803),(-1.23,.803),(-1.148,.868),(.228,.868),(.31,.803),(.505,.803),(.505,1.008),(.431,1.071),(-1.351,1.071),(-1.425,1.008)],-1.195,-1.131,'slab')
box(cx,-1.153,.842,1.48,.052,.085,'black')
box(cx,-1.194,.906,1.416,.041,.066,'olive')
box(cx,-1.141,1.192,1.811,.037,.252,'cast',.013)
box(cx,-1.155,1.201,1.635,.018,.147,'black')
box(cx,-1.158,1.205,1.572,.019,.104,'glass')
for i in range(10):
    box(cx+(i-4.5)*.176,-1.17,1.202,.03 if i%3 else .069,.053,.146,'frame' if i%3 else 'trim')
box(cx,-1.16,1.122,1.722,.065,.036,'olive')
for sign in (-1,1):
    x=cx+sign*.581
    box(x,-1.222,.994,.212,.078,.113,'frame',.01)
    box(x,-1.269,.992,.158,.037,.064,'lamp')
    box(x,-1.252,1.052,.237,.131,.022,'olive',.008)
    for j in (-1,0,1):box(x+j*.055,-1.292,.993,.009,.017,.086,'iron')
    box(x,-1.296,.994,.177,.008,.009,'iron')
# Footing and brushed exit apron, drainage and inset track wear strips
loft(cx,-1.212,[(0,1.976,.576,.09),(.038,1.976,.576,.09),(.051,1.945,.55,.091)],'pad',(False,True))
for s in (-1,1):
    x=cx+s*.507
    for i in range(7):
        box(x,-1.454+i*.047,.051,.325,.011,.0035,'base',foot=False)
    box(cx+s*.735,-1.351,.052,.027,.256,.005,'rail',foot=False)
box(cx,-1.097,.05,1.51,.045,.012,'rail')
# Exposed roof edge with a recessed shadow course
box(cx,.21,1.344,1.881,2.21,.072,'frame',.09)
box(cx,-1.146,1.338,1.839,.051,.069,'frame',.019)
box(cx,-.998,1.512,1.713,.335,.022,'base')
for t in (-1,1):box(cx+t*.839,-.989,1.318,.18,.289,.352,'cast')
loft(cx,.10,[(1.337,1.882,2.44,.105),(1.392,1.993,2.545,.131),(1.508,1.993,2.545,.131),(deck,1.937,2.493,.122)],'slab',(False,True))
box(cx,.10,deck+.002,1.826,2.375,.022,'olive',.095,foot=False)
box(cx,.10,deck+.009,1.767,2.319,.024,'slab',.08,foot=False)
mark('shell')
# Three parallel daylight monitors. Narrow lights face the exit.
for j in range(3):
    y=-.998+j*.421
    box(cx,y+.201,1.563,1.566,.396,.036,'frame',.027,foot=False)
    ext([(y+.018,1.573),(y+.124,1.716),(y+.177,1.716),(y+.39,1.573)],cx-.73,cx+.73,'olive','X')
    a=V((cx,y+.012,1.582)); b=V((cx,y+.116,1.716))
    beam(a,b,1.413,.019,'glass')
    for t in range(-3,4):
        offset=V((t*.183,0,.013))
        beam(a+offset,b+offset,.018,.021,'frame')
    for t in (-1,1):
        x=cx+t*.744
        ext([(y,1.567),(y+.109,1.725),(y+.19,1.725),(y+.406,1.567)],x-.041,x+.041,'trim','X')
    box(cx,y+.15,1.722,1.463,.131,.034,'team',.012,.005,False)
    for t in (-1,0,1):
        x=cx+t*.472
        beam((x,y+.203,1.712),(x,y+.366,1.602),.452,.018,'pale')
# generator pad, louvres on two sides
gx,gy=stack
box(gx,gy,1.586,.867,.832,.097,'base',.09,.014,False)
box(gx,gy,1.712,.799,.757,.226,'cast',.065,foot=False)
box(gx,gy,1.836,.839,.798,.079,'slab',.078,.016,False)
for x,y,az,w in [(gx,gy-.378,0,.598),(gx+.397,gy,90,.562),(gx-.397,gy,-90,.562)]:
    with place((x,y,1.713),az):
        box(0,0,0,w,.032,.183,'frame')
        box(0,-.017,0,w-.033,.027,.161,'black')
        for j in range(4):box(0,-.046,j*.038-.059,w-.04,.057,.021,'olive')
        for t in (-1,1):box(t*w*.24,-.07,0,.021,.023,.173,'frame')
# Broad collar, stays, rolled bands, charred rim and hollow liner
disk(gx,gy,1.895,.332,.058,'frame',20,False)
lathe(gx,gy,[(1.91,.283),(2.009,.204),(2.139,.191),(2.345,.188),(2.391,.199)],'chim',24,(False,False))
for z,r,h,k in [(1.927,.286,.037,'olive'),(2.039,.221,.043,'team'),(2.207,.208,.035,'team'),(2.335,.207,.027,'frame')]:
    lathe(gx,gy,[(z-h*.5,r-.032),(z-h*.37,r),(z+h*.33,r),(z+h*.5,r-.032)],k,16,(False,False))
lathe(gx,gy,[(2.343,.189),(2.363,.213),(2.427,.213),(2.439,.226),(2.465,.226),(2.465,.17),(2.444,.165),(2.252,.163)],
      ['cap','cap','cap','iron','cap','cap','black'],24,(False,'black'),False)
for i in range(8):
    with place((gx,gy,1.914),45*i):
        ext([(.211,.0),(.312,0),(.211,.095)],-.012,.012,'olive')
# Twin feeder pipes and roof surface equipment
for j in range(2):
    y=gy+.115+j*.115
    tube([(gx+.125,y,1.953),(-.347,y,1.953),(-.281,y,1.921),(-.245,y,1.852),(-.245,y,1.577)],.045,'pipe',10,(False,False),True)
    rod((-.504,y,1.953),(-.473,y,1.953),.054,'rail',10)
    disk(-.245,y,1.59,.065,.071,'frame',10)
grille(.073,.941,1.56,.39,.506,10)
panel(.111,.49,1.56,.363,.279,'team')
panel(-.299,.522,1.56,.324,.286,'team')
guard((-.435,1.243),(.307,1.243),1.553,.144,2)
guard((-1.326,-.75),(-1.326,.279),1.55,.144,3)
ladder(.51,.875,.199,1.549)
# Downpipe with straps
tube([(.409,-.564,1.324),(.477,-.564,1.26),(.477,-.564,.268),(.506,-.564,.194)],.024,'pipe',8)
for z in (.34,.969,1.249):box(.453,-.564,z,.104,.065,.023,'rail')
mark('roof & equipment')
# Earth packed against the abutments, irregular profiles and folded sack ends.
def bank(x,y,length,depth,height,angle,k='soil',n=12):
    with place((x,y,0),angle):
        prev=None
        for j in range(n+1):
            f=j/n; amp=.15+.85*min(1,4*f,4*(1-f))
            a=(f-.5)*length
            h=height*rand(.86,1.13)*amp
            row=[vtx((a+rand(-.016,.016),t,z)) for t,z in
                 [(0,0),(0,h*.94),(depth*rand(.18,.42)*amp,h),(depth*rand(.55,.8)*amp,h*rand(.32,.6)),(depth*amp,0)]]
            if prev:
                for i in range(4):
                    face((prev[i],row[i],prev[i+1]),k,True)
                    face((row[i],row[i+1],prev[i+1]),k,True)
            else: face(row[::-1],k)
            prev=row
        face(prev,k)
def sandbags(x,y,az,n):
    for j in range(2):
        for i in range(n-j):
            a=(i-(n-1-j)*.5)*.173
            with place((x+cos(radians(az))*a,y+sin(radians(az))*a,.068+j*.083),az+rand(-6,6),rand(-4,4)):
                loft(0,0,[(-.048,.155,.1,.019),(.0,.192,.137,.029),(.044,.151,.101,.027)],rng.choice(['canvas','sack']),(False,True))
bank(-1.255,.13,2.534,.245,.52,90)
bank(-.464,1.238,1.957,.262,.464,0)
for i,y in enumerate([-.51,.182,.868]):
    bank(.366,y,.78,.196,.282+(i%2)*.12,-90,n=6)
sandbags(.465,.19,90,3)
sandbags(-1.304,-1.353,0,2)

# Cast foundations, low crane travel rails and stops.
def yardrails(full=True):
    box(1.013,.002,.022,.974,2.769,.044,'pad',.066,foot=False)
    for t in (-1,1):
        x=1.005+t*.385
        box(x,0,.049,.144,2.766,.061,'base',.015,foot=False)
        if full:
            box(x,0,.08,.091,2.735,.014,'iron',foot=False)
            box(x,0,.1,.042,2.742,.036,'rim',foot=False)
            for j in range(8):
                y=-1.235+j*.35
                box(x,y,.086,.117,.044,.022,'rail',foot=False)
            for f in (-1,1):
                box(x,1.319*f,.143,.121,.094,.124,'frame',.008,.01,False)
yardrails()
def crate(x,y,z,a=0):
    with place((x,y,z),a):
        box(0,0,.101,.279,.257,.202,'wood',.011,foot=False)
        for t in (-1,1):
            x=t*.099
            box(x,0,.106,.034,.288,.212,'frame',foot=False)
        for t in (-1,1):box(0,t*.136,.174,.051,.016,.041,'rail',foot=False)
def wheel(x,y,z):
    lathe(x,y,[(z,.127),(z+.013,.14),(z+.074,.14),(z+.084,.13)],'tire',12,(False,True))
    disk(x,y,z+.087,.105,.013,'olive',12,False)
    disk(x,y,z+.094,.062,.011,'iron',10,False)
    disk(x,y,z+.102,.036,.02,'pale',8,False)
for i in range(3):wheel(.843,-1.069,.044+i*.104)
for i in range(2):wheel(1.145,-1.165,.044+i*.104)
# Pallet with stacked track shoes, alternate cleat positions
for y in (-.907,-.665):box(1.132,y,.064,.242,.047,.05,'wood',foot=False)
for j in range(2):
    for i in range(5):
        x=1.125+.012*j
        y=-.935+.074*i-.01*j
        z=.116+j*.069
        box(x,y,z,.228,.066,.061,'rail',.01,foot=False)
        box(x,y,z+.037,.19,.024,.016,'rim',foot=False)
        if j: box(x-.014,y+.015,z+.057,.029,.039,.047,'iron',foot=False)
for i,j in enumerate([(.859,1.093), (1.151,1.118),(.911,.783)]):crate(*j,.045,[6,-4,-6][i])
crate(.862,1.096,.251,-3)
for x in (.819,1.005,1.191):box(x,.307,.07,.067,.559,.065,'wood',foot=False)
for j in range(5):
    with place((1.005,.303,.119+j*.033),rand(-3,3)):
        box(0,0,0,.535,.513,.029,['iron','rim','rail','rim','olive'][j],.017,foot=False)
for x in (.851,1.159):box(x,.303,.268,.023,.527,.017,'iron',foot=False)
mark('yard')
part('Door',door)
with place(door):
    box(0,.009,.39,1.456,.083,.78,'iron')
    for j in range(5):
        z=.083+j*.151
        ext([(-.044,z-.07),(-.065,z-.05),(-.065,z+.033),(-.047,z+.069),(-.028,z+.069),(-.028,z-.07)],-.706,.706,'olive','X')
    box(0,-.063,.038,1.402,.056,.067,'frame')
    for sign in (-1,1):
        x=sign*.603
        box(x,-.069,.391,.129,.027,.725,'team')
        for j in range(3):
            z=.119+j*.262
            box(x,-.087,z,.147,.03,.064,'frame')
            for t in (-1,1):rod((x+t*.046,-.096,z),(x+t*.046,-.111,z),.012,'rim')
        box(sign*.502,-.069,.382,.025,.018,.681,'pale')
mark('gate')
part('Crane',crane)
with place(crane):
    for sign in (-1,1):
        x=sign*.385
        box(x,0,.081,.129,.59,.115,'frame',.02)
        for f in (-1,1):
            y=f*.211
            rod((x-.073,y,.05235),(x+.073,y,.05235),.053,'iron',10)
            rod((x-.081,y,.05235),(x+.081,y,.05235),.03,'rim',8)
            # Splayed plate legs and flange strips
            beam((x,y,.112),(x,.033*f,1.051),.077,.079,'olive')
            beam((x,.25*f,.135),(x,.072*f,1.049),.105,.018,'pale')
            beam((x,.178*f,.135),(x,.0,1.049),.103,.017,'frame')
            beam((x-sign*.269,0,1.043),(x,f*.097,.696),.049,.055,'olive')
        box(x,0,.455,.085,.296,.053,'frame')
        box(x,0,.999,.139,.252,.082,'frame',.012)
        box(x,0,.162,.139,.535,.048,'team')
    box(0,0,1.119,.93,.176,.166,'team',.013)
    box(0,0,1.037,.942,.204,.031,'frame')
    box(0,0,1.204,.95,.198,.026,'team',.009)
    for s in (-1,1):
        box(0,s*.073,1.226,.913,.026,.026,'rail')
        for j in range(-2,3):box(.192*j,s*.094,1.118,.018,.024,.147,'frame')
    # Travelling hoist, brake motor, twin rope falls, lower sheave & forged hook
    x=.034
    box(x,0,1.264,.278,.266,.084,'frame',.019,.012)
    rod((x-.112,0,1.333),(x+.094,0,1.333),.063,'olive',10)
    for t in (-1,1): rod((x+t*.077,0,1.333),(x+t*.103,0,1.333),.068,'rail',10)
    box(x,-.118,1.061,.191,.062,.241,'olive',.014)
    for t in (-1,1):rod((x+t*.066,-.123,.944),(x+t*.033,-.135,.607),.009,'iron',5)
    rod((x,-.179,.619),(x,-.09,.619),.062,'rail',10)
    box(x,-.14,.577,.126,.094,.114,'hoist',.014)
    rod((x,-.195,.617),(x,-.165,.617),.031,'rim',8)
    tube([(x+i*1.23,-.141,z) for i,z in [(0,.544),(0,.493),(-.038,.461),(-.041,.419),(-.014,.399),(.027,.407),(.048,.45)]],.02,'hook',6)
mark('hoist')
log('finished tris',sum(p.count() for p in parts.values()))

# Shell at the second concrete pour. Through ties, form sheeting, work decks,
# shuttering walers and the first two roof beams are in place.
part('Scaffold')
box(cx,.08,.041,1.944,2.507,.082,'base',.074,foot=False)
box(cx,-1.284,.026,1.868,.413,.052,'pad',.053,foot=False)
yardrails(False)
for t in (-1,1):
    x=cx+t*.842
    h=.99 if t==-1 else .68
    loft(x,.151,[(.067,.244,2.399,.026),(h,.167,2.36,.021)],'cast',(False,True))
    box(x,.845,(h+1.211)*.5,.167,.936,1.224-h,'cast',.015,foot=False)
    for y in (-.86,-.17,.525,1.215):
        loft(x+t*.032,y,[(.032,.223,.264,.024),(h+.063,.186,.191,.022,-t*.013,0)],'cast',(False,True))
    box(x,-1.052,.459,.211,.297,.807,'cast',.016,foot=False)
    for j in range(7):
        y=-.91+j*.191
        rod((x,y,h),(x,y,h+rand(.166,.338)),.011,'rust',4)
    for z in (h+.06,h+.145):
        beam((x,-.969,z),(x,.345,z),.013,.016,'rail')
    for j in range(5):
        y=.513+j*.18
        rod((x,y,1.173),(x,y,1.38+rand(.06,.23)),.011,'rail',4)
box(cx,1.203,.656,1.725,.189,1.211,'cast',foot=False)
for y in (.657,1.205):
    box(cx,y,1.273,1.849,.121,.137,'trim',.016)
    for t in (-1,1):
        beam((cx+t*.871,y,1.168),(cx+t*.559,y,1.279),.073,.075,'base')
# Plywood forms clamped around the upper part of the wall
def forms(w,n):
    for sign in (-1,1):
        y=sign*.109
        box(0,y,0,w,.028,.446,'wood')
        for j in range(n+1):box(w*(j/n-.5),y*1.22,0,.033,.034,.491,'pale')
        for z in (-.129,.129):box(0,y*1.447,z,w+.077,.034,.047,'rail')
    for j in range(n):
        box(w*((j+.5)/n-.5),0,.221,.028,.37,.033,'iron')
with place((cx,1.201,1.215)):forms(1.488,7)
with place((cx+.846,-.282,.681),90):forms(1.375,6)
with place((cx,-1.065,.947)):forms(1.605,8)
for x in (-.976,-.42,.069):
    box(x,-1.075,.394,.061,.083,.688,'wood')
    beam((x,-.525,.083),(x,-1.049,.754),.045,.043,'wood')
# Freestanding scaffold around the edge of the pour
def scaffold(length,n,h):
    for t in (-1,1):
        y=t*.12
        for i in range(n+1):
            x=length*(i/n-.5)
            rod((x,y,.045),(x,y,h+.31),.013,'rim',4)
            box(x,y,.065,.074,.078,.056,'frame',foot=False)
            if t==-1:
                beam((x,-.158,h-.039),(x,.148,h-.039),.024,.037,'iron')
        for z in (h+.283,h+.133,h-.071):box(0,y,z,length+.048,.022,.021,'rail')
    for j in range(n):
        for f in (-1,1):
            a=length*(j/n-.5)
            beam((a,-.142,h*.451+f*.346),(a+length/n,-.142,h*.451-f*.346),.018,.022,'olive')
    for t in (-1,0,1):
        box(t*.013,t*.067,h,length+.079,.063,.036,'wood')
with place((cx,-1.327,0)):scaffold(1.877,4,.821)
with place((.758,.10,0),90):scaffold(2.299,5,.903)
for y in (.844,1.007,1.17):box(1.19,y,.085,.456,.081,.075,'wood')
for i in range(4):
    x=1.006+i*.089
    rod((x,-.358,.18),(x,1.22,.18),.052,'rim',7)
for y in (-.234,.751):
    box(1.18,y,.107,.488,.098,.134,'wood',foot=False)
crate(1.215,-.907,.043,7)
crate(1.177,-.579,.043,-6)
crate(1.208,-.886,.247,-3)
mark('construction')

# Collapsed wall plates and roof, with the generator pulled off its plinth.
part('Rubble')
box(cx,.049,.032,1.925,2.583,.064,'burn',.129,foot=False)
box(cx,-1.307,.027,1.816,.368,.054,'base',.073,foot=False)
yardrails(False)
for x in (.62,1.39):box(x,0,.091,.039,2.714,.033,'burn',foot=False)
for y in (-.697,.146,.86):
    bank(-.444,y-.481,1.979,1.077,rand(.311,.493),0,'coal',10)
bank(-1.178,.107,2.526,.289,.278,90,'soil',9)
bank(-.686,-.052,2.562,.984,.386,-90,'broken',9)
def shard(x,y,z,w,d,h,az,tilt,roll,k):
    with place((x,y,z),az,tilt,roll):
        pp=[(-.52,-.25),(-.25,-.5),(.349,-.5),(.52,-.17),(.48,.361),(-.31,.51),(-.48,.234)]
        pts=[(w*(a+rand(-.043,.043)),d*(b+rand(-.053,.053))) for a,b in pp]
        rings([[(a,b,-h*.5) for a,b in pts],[(a*.97,b*.967,h*.5) for a,b in pts]],k)
for i in range(18):
    x=rand(-1.076,.175); y=rand(-.851,.916)
    shard(x,y,rand(.243,.395),rand(.26,.56),rand(.18,.487),rand(.136,.283),rand(0,180),rand(-24,24),rand(-16,16),rng.choice(['cast','base','slab','broken']))
for i in range(17):
    a=rand(-pi,pi)
    x=-.385+0.951*cos(a); y=1.203*sin(a)
    shard(x,y,rand(.117,.159),rand(.115,.215),rand(.115,.262),.108,rand(0,180),rand(-22,22),rand(-12,12),rng.choice(['burn','broken','base']))
for x,y,a,h in [(-1.246,-.777,0,.542),(-1.179,.826,20,.732),(.356,-.724,-8,.454),(.331,.776,11,.558)]:
    with place((x,y,0),a):
        ext([(-.194,.0),(.276,.0),(.276,h-.145),(.165,h),(.046,h-.091),(-.188,h-.184)],-.116,.112,'cast','X')
        for j in range(3):
            yy=-.126+j*.14
            tube([(0,yy,h-.203),(.024,yy,h+.082),(.09,yy+.051,h+rand(.171,.342))],.011,'rust',4)
with place((-.517,-1.046,.259),-8,3,23):
    box(0,0,0,1.258,.569,.079,'burn')
    for j in range(4):box(0,-.215+j*.143,.066,1.177,.129,.079,'frame',.009)
    for f in (-1,1):box(f*.48,0,.113,.123,.594,.036,'rail')
with place((-.713,.627,.608),-32,87):
    disk(0,0,.0,.295,.103,'iron')
    lathe(0,0,[(0,.268),(.166,.204),(.738,.185),(.748,.161),(.455,.16)],['burn','chim','cap','black'],16,(False,'black'),False)
    for z,r in [(.171,.217),(.398,.214),(.665,.209)]:
        lathe(0,0,[(z-.02,r-.023),(z-.02,r),(z+.02,r),(z+.02,r-.026)],'rail' if z<.6 else 'cap',12,(False,False),False)
    # Last open flange
    lathe(0,0,[(.741,.226),(.792,.227),(.792,.155),(.776,.154)],'cap',16,(False,False))

with place((.992,-.27,.19),-13,6,3):
    box(0,0,0,.16,1.311,.155,'olive',.011)
    for t in (-1,1):
        box(t*.088,0,0,.031,1.313,.206,'iron')
        beam((0,t*.519,0),(-.536,t*.646,.234),.079,.071,'frame')
        beam((0,t*.519,0),(-.589,t*.237,.203),.073,.082,'olive')
for i in range(6):
    x=rand(.555,1.247); y=rand(.593,1.18)
    shard(x,y,.122,.241,.26,.118,rand(0,180),rand(-10,10),rand(-15,15),'broken')
mark('ruins')
log('Total',sum(p.count() for p in parts.values()))
for p in parts.values():
    log(p.name,tuple((round(min(v[i] for v in p.verts),5),round(max(v[i] for v in p.verts),5)) for i in range(3)))

def new_node(nt,name,**kwargs):
    n=nt.nodes.new('ShaderNode'+name)
    for prop,val in kwargs.items():setattr(n,prop,val)
    return n
def linear(rgb):
    return tuple(((v/255+.055)/1.055)**2.4 for v in rgb)+(1,)
def material(k,atlas=None):
    m=bpy.data.materials.new(k)
    if m.node_tree is None:m.use_nodes=True
    tree=m.node_tree
    b=tree.nodes.get('Principled BSDF')
    if not atlas:
        _,rgb,rough,met=P[k]
        b.inputs['Base Color'].default_value=linear(rgb)
        b.inputs['Roughness'].default_value=rough
        b.inputs['Metallic'].default_value=met
    else:
        img,packed=atlas
        rgb=new_node(tree,'TexImage',image=img,location=(-570,350))
        orm=new_node(tree,'TexImage',image=packed,location=(-780,-140))
        sep=new_node(tree,'SeparateColor',location=(-410,-120))
        tree.links.new(rgb.outputs[0],b.inputs['Base Color'])
        tree.links.new(orm.outputs[0],sep.inputs[0])
        tree.links.new(sep.outputs['Green'],b.inputs['Roughness'])
        tree.links.new(sep.outputs['Blue'],b.inputs['Metallic'])
    return m
def create_object(name,parent=None,loc=(0,0,0),data=None):
    ob=bpy.data.objects.new(name,data)
    sc.collection.objects.link(ob); ob.parent=parent; ob.location=loc
    return ob
def assemble(atlas=None):
    root=create_object('SovietTankWorks')
    mats={}
    for name,p in parts.items():
        me=bpy.data.meshes.new(name)
        me.from_pydata([v-p.pivot for v in p.verts],[],p.faces)
        me.update()
        par=parts['Building'].obj if name in ('Door','Crane') else root
        p.obj=create_object(name,par,p.pivot,me)
        p.obj.data.name=name
        slots={}
        if atlas: uv=me.uv_layers.new(name='UVMap')
        for j,f in enumerate(me.polygons):
            k=p.paint[j]
            if atlas:k=P[k][0]
            if k not in slots:
                slots[k]=len(slots)
                if k not in mats:mats[k]=material(k,atlas)
                me.materials.append(mats[k])
            f.material_index=slots[k]
            f.use_smooth=p.smooth[j]
            if atlas:
                for l,st in zip(f.loop_indices,p.charts[j].uv):uv.data[l].uv=st
        me.update()
    create_object('Smoke',parts['Building'].obj,smoke)
    bpy.context.view_layer.update()

# The preview ground and studio rig are created only after export.
def sand_material():
    mat=bpy.data.materials.new('Preview desert')
    if mat.node_tree is None:mat.use_nodes=True
    tree=mat.node_tree; link=tree.links.new
    bs=tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.97
    coord=new_node(tree,'TexCoord').outputs['Object']
    def noise(scale,detail,rough):
        n=new_node(tree,'TexNoise')
        link(coord,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale; n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs[0]
    def op(a,b,operation='MULTIPLY'):
        n=new_node(tree,'Math',operation=operation)
        for j,c in enumerate((a,b)):
            if type(c) in (int,float):n.inputs[j].default_value=c
            else:link(c,n.inputs[j])
        return n.outputs[0]
    def add(a,b):return op(a,b,'ADD')
    a=noise(1.46,6,.68); b=noise(18,4,.71); c=noise(139,2,.6)
    d=new_node(tree,'TexVoronoi',feature='DISTANCE_TO_EDGE')
    d.inputs['Scale'].default_value=6.2
    vec=new_node(tree,'VectorMath',operation='ADD')
    link(coord,vec.inputs[0])
    warp=new_node(tree,'TexNoise')
    warp.inputs['Scale'].default_value=13
    warp.inputs['Detail'].default_value=4
    link(coord,warp.inputs[0])
    scale=new_node(tree,'VectorMath',operation='SCALE')
    link(warp.outputs[1],scale.inputs[0]);scale.inputs['Scale'].default_value=.046
    link(scale.outputs[0],vec.inputs[1]);link(vec.outputs[0],d.inputs['Vector'])
    veining=op(op(d.outputs[0],.014,'LESS_THAN'),op(a,.493,'GREATER_THAN'))
    v=add(add(op(a,.45),op(b,.27)),add(op(c,.28),op(veining,-.119)))
    ramp=new_node(tree,'ValToRGB')
    for e,t,rgb in zip(ramp.color_ramp.elements,[.315,.697],[(102,77,52),(210,178,131)]):
        e.position=t;e.color=linear(rgb)
    link(v,ramp.inputs[0]);link(ramp.outputs[0],bs.inputs['Base Color'])
    bump=new_node(tree,'Bump')
    bump.inputs['Strength'].default_value=.27;bump.inputs['Distance'].default_value=.0038
    link(v,bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
    return mat
def preview(draft=False):
    sc.render.engine='CYCLES'
    sc.cycles.device='CPU';sc.cycles.samples=5 if draft else 8
    sc.cycles.max_bounces=3;sc.cycles.use_denoising=True
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    world=bpy.data.worlds.new('Clear sky');sc.world=world
    if world.node_tree is None:world.use_nodes=True
    bg=world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.84,.906,1,1)
    bg.inputs[1].default_value=.69
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.001))
    floorob=bpy.context.object;floorob.data.materials.append(sand_material())
    bpy.ops.object.light_add(type='SUN', location=(-3,-5,8))
    sun=bpy.context.object;sun.data.energy=4.75;sun.data.angle=.048
    sun.data.color=(1,.937,.838)
    sun.rotation_euler=V((-2.15,-5.32,9.05)).to_track_quat('Z','Y').to_euler()
    bpy.ops.object.camera_add()
    cam=bpy.context.object;sc.camera=cam;cam.data.type='ORTHO'
    az=radians(29); el=radians(50)
    eye=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    right=V((cos(az),sin(az),0))
    up=eye.cross(right)
    cam.rotation_euler=eye.to_track_quat('Z','Y').to_euler()
    def render(name,w,h,scale,offset):
        sc.render.resolution_x=w;sc.render.resolution_y=h
        cam.data.ortho_scale=scale
        cam.location=eye*13+up*offset
        sc.render.filepath=str(HERE/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    for k in ('Rubble','Scaffold'):parts[k].obj.hide_render=True
    render('preview',864 if draft else 1360,816 if draft else 1284,5.01,.602)
    for k in ('Rubble','Scaffold'):parts[k].obj.hide_render=False
    for p in parts.values():
        if p.name in ('Building','Rubble'):
            p.obj.location+=right*(-4.58 if p.name=='Building' else 4.58)
    render('preview-states',1500 if draft else 2304,538 if draft else 832,13.74,.585)
if 'draft' in args:
    assemble()
    preview(True)

def bvh(batches):
    vs=[]; fs=[]; ks=[]
    for p in batches:
        n=len(vs);vs.extend(p.verts)
        fs.extend([tuple(i+n for i in f) for f in p.faces]);ks.extend(p.paint)
    return BVHTree.FromPolygons(vs,fs),ks
def top_area(tree,paints,res=400):
    area={}
    for j in range(res):
        y=(j+.5)*3/res-1.5
        for i in range(res):
            hit=tree.ray_cast(((i+.5)*3/res-1.5,y,3.),(0,0,-1))[2]
            if hit!=None:
                k=paints[hit]
                area[k]=area.get(k,0)+1
    log('Exposed top areas',sorted((k,round(v*9/res**2,3)) for k,v in area.items()))
    return 100*area['team']/sum(area.values())

# Orthographic charts on a face-local basis. Every surface, including the
# two replacement states, gets its own non-overlapping patch and a bleed border.
SIZE=2048
PAD=2
class Chart:
    def __init__(self,p,j):
        self.part=p.name
        self.k=p.paint[j]
        self.index=j
        vs=[p.verts[i] for i in p.faces[j]]
        n=self.n=mathutils.geometry.normal(vs)
        # parallel to the longest edge, with the longer dimension vertical
        v=max((b-a for a,b in zip(vs,vs[1:]+vs[:1])),key=lambda x:x.length_squared)
        u=v.cross(n).normalized();v=n.cross(u)
        self.u=u;self.v=v
        xx=[a.dot(u) for a in vs];yy=[a.dot(v) for a in vs]
        x=min(xx);y=min(yy)
        self.a=max(xx)-x;self.b=max(yy)-y
        self.o=u*x+v*y+n*vs[0].dot(n)
        self.coords=[((a-x)/self.a,(b-y)/self.b) for a,b in zip(xx,yy)]
        scale=1.
        if p.name in ('Scaffold','Rubble'):scale=.43 if p.name=='Scaffold' else .50
        if p.name=='Building' and self.k in ('slab','pad','cast','olive','glass','team'):scale=1.12
        if self.k=='black':scale*=.43
        if min(self.a,self.b)<.017:scale*=.70
        if n.z<-.85:scale*=.22
        elif max(v.z for v in vs)<.07 and self.k!='pad':scale*=.58
        elif min(v.y for v in vs)>1.15 and n.y>.66:scale*=.78
        # Spend most pixels on exposed panels. Probe a few points for escape
        # into the open hemisphere to discount enclosed and buried faces.
        tree=trees[self.part]
        center=sum(vs,V())/len(vs)
        test=[n,(n+u*.84).normalized(),(n-u*.84).normalized(),(n+v*.84).normalized(),(n-v*.84).normalized()]
        if max(self.a,self.b)>.2: samples=[center]+[center*.17+pt*.83 for pt in vs]
        else:samples=[center]
        if all(tree.ray_cast(pt+n*.0005,d,.53)[0]!=None for pt in samples for d in test):scale*=.25
        if self.part=='Building' and max(pt.z for pt in vs)>1.38 and n.z>.6:scale*=1.14
        if self.part in ('Crane','Door'):scale*=1.35
        self.scale=scale
def pack():
    charts=[]
    for p in parts.values():
        p.charts=[Chart(p,j) for j in range(len(p.faces))]
        charts.extend(p.charts)
    def try_scale(scale):
        buckets={}
        for f in charts:
            f.w=max(2,round(f.a*f.scale*scale));f.h=max(2,round(f.b*f.scale*scale))
            buckets.setdefault(f.h,[]).append(f)
        x=y=maxh=0
        for h in sorted(buckets,reverse=True):
            for f in sorted(buckets[h],key=lambda f:-f.w):
                w=f.w+2*PAD
                if x+w>SIZE:
                    y+=maxh;x=maxh=0
                maxh=max(maxh,h+2*PAD)
                if y+maxh>SIZE:return False
                f.x=x+PAD;f.y=y+PAD
                x+=w
        return True
    lo,hi=1,600
    while hi-lo>1:
        mid=(lo+hi)//2
        if try_scale(mid):lo=mid
        else:hi=mid
    assert try_scale(lo)
    for f in charts:
        f.uv=[((f.x+.5+u*(f.w-1))/SIZE,(f.y+.5+v*(f.h-1))/SIZE) for u,v in f.coords]
    log('Atlas',lo,'pixels/tile;',len(charts),'islands;',sum(f.w*f.h for f in charts),'inner pixels')
    return charts
if not set(args).intersection({'draft','verify','review'}):
    solid,paint=bvh(list(parts.values())[:3])
    trees={k:(solid if k in ('Building','Door','Crane') else bvh([p])[0]) for k,p in parts.items()}
    charts=pack()
    log('Team share',top_area(solid,paint))

# Texture baker. Compute pigments in object space, with plate-local distances
# and short hemispherical visibility rays, then rasterize into the packed UVs.
# All colours below are display (sRGB) bytes. The masks use linear bytes.
fbm=mathutils.noise.fractal
noise=mathutils.noise.noise
def clamp(x):return 0. if x<0 else 1. if x>1 else x
def byte(x):return 0 if x<=0 else 255 if x>=255 else int(x+.5)
def dist(x,period):return abs((x+period*.5)%period-period*.5)
def bake_chart(f,albedo,mask,tree):
    k=f.k
    mat,col,rough,met=P[k]
    r0,g0,b0=col
    nx,ny,nz=f.n
    wall=abs(nz)<.48
    top=max(0,nz)
    ruin=f.part=='Rubble'
    gate=f.part=='Door'
    hoist=f.part=='Crane'
    width,height=f.w,f.h
    du=f.u*(f.a/(width-1));dv=f.v*(f.b/(height-1))
    o=f.o+f.n*.00069
    # Coherent hemispherical samples, rotated per texel.
    rays=[]
    for j in range(12):
        dirs=[]
        for i in range(6):
            theta=(i*2.39996+j*.53)
            tr=sqrt((i+.52)/6.)
            dirs.append(f.n*sqrt(1-tr*tr)+f.u*(cos(theta)*tr)+f.v*(sin(theta)*tr))
        rays.append(dirs)
    occlude=tree.ray_cast
    wide=min(f.a,f.b)>.048
    texel=max(.003,min(.009,f.a/width*.69))
    steps=[min(i,width-1-i)*f.a/(width-1) for i in range(width)]
    longside=max(f.a,f.b)
    level=max(o.z,o.z+du.z*(width-1),o.z+dv.z*(height-1),o.z+dv.z*(height-1)+du.z*(width-1))
    for j in range(height):
        y0=(f.y+j)*SIZE+f.x
        row=o+dv*j
        vdist=min(j,height-1-j)*f.b/(height-1)
        for i in range(width):
            p=row+du*i
            x,y,z=p
            edge=min(steps[i],vdist)
            h=x if abs(ny)>.64 else y
            # Layered material noise in common world units.
            macro=fbm((x*3.6,y*3.6,z*3.6),.72,2.06,5)
            fine=fbm((x*34,y*34,z*34),.64,2.12,3)
            grain=noise((x*119,y*119,z*119))
            mottle=macro*.71+fine*.46+grain*.29
            dark=0.; tint=0.; dust=0.; soot=0.
            delta=0.
            if mat==C:
                delta=macro*19+fine*16+grain*17
                if wall:
                    # Casting joints, horizontal board grain and recessed form ties.
                    zw=z+.002*fine
                    band=floor(zw/.143)
                    phase=h+.309*(band//3)
                    plank=dist(zw,.143)
                    joint=dist(phase,.646)
                    delta+=11*noise((h*1.5,zw*67,3.7))+8*noise((band*1.52,h,2.3))
                    delta-=clamp(1-plank/(texel+.003))*20
                    delta+=clamp(1-dist(zw-.009,.143)/.006)*6
                    delta-=clamp(1-joint/(texel+.002))*15
                    if k=='cast' and longside>.36:
                        d=hypot(dist(phase-.093,.323),dist(z-.084,.286))
                        delta-=clamp(1.35-d/.011)*40
                    # Vertical leaching from overhangs, vents and damp formwork.
                    runoff=fbm((h*31.3,z*2.32,17.7),.64,2.2,4)
                    drops=clamp((runoff+macro*.38-.057)*1.8)
                    stain=clamp(1.09-(level-z)*1.61+fine*.39)
                    dark+=drops*(.105+.178*stain)+stain*.049
                    if z<1.29:
                        tint+=.41*clamp((runoff-.373)*2.3)*stain
                elif top>.5:
                    if k=='pad' or z<.09:
                        joint=min(dist(x+.13,.604),dist(y+.27,.687))
                        delta-=20*clamp(1-joint/.009)
                        if x<.433 and y<-.92:
                            track=abs(abs(x-cx)-.507)
                            dark+=.148*clamp(1.26-track*6.49+fine*.32)
                        dust+=.25
                    elif k=='slab':
                        seam=min(dist(x+.428,.764),dist(y-.356,.681))
                        delta-=clamp(1-seam/.008)*17
                    dark+=.08*clamp(.43+macro*1.63+fine*.54)
                # Sparse, broken fissures at Voronoi cell boundaries
                if wide and mottle<.08:
                    q=noise((2*x+fine*.032,2*y+fine*.053,2*z+fine*.044),noise_basis='VORONOI_F2F1')+1.
                    delta-=clamp(1-q/.052)*clamp(.45-2.98*mottle)*61
                if wide:
                    chip=clamp(1.13-edge*72+fine*1.46+grain*.61)
                    dark+=.115*chip
                    delta-=22*chip*clamp(-fine*2.-.21)
                dust+=clamp(.86-z*1.88+mottle*.32)*.57
            elif mat==S or mat==T or mat==D:
                delta=macro*13+fine*10+grain*10+top*5
                if k in ('black','tire','cap'):delta*=.46
                if wide or gate:
                    wear=clamp(1.-edge*79+fine*1.14+.35*grain)
                    dark+=wear*.188
                    delta-=wear*clamp(.24-grain*2.4)*9
                if wall:
                    flow=fbm((h*43,2.6*z,2.23),.67,2.,3)
                    dark+=clamp(flow*1.3+.21)*.12
                    tint+=clamp((flow-.31+fine*.28)*2.14)*.58
                if k=='chim':
                    soot+=clamp((z-2.227)*7.8+mottle*.36)*.63
                    dark+=.116*clamp(.93-dist(z-.044,.164)/.045)
                if k=='cap':soot+=clamp((z-2.361)*12.+mottle)*.46
                if k=='team' and z>2.0:soot+=.12
                if gate and ny<-.45:
                    a=abs(x-cx)
                    # Rust below the plated guides, drain holes in the ribs
                    bx=dist(a-.557, .092) if .515<a<.688 else abs(a-.463)
                    zh=(.178-z)%.262
                    tide=clamp(1.05-bx/.022+fine*.31)*clamp(1.15-zh/.19+fine*.46)
                    tint+=tide*.81
                    d=hypot(abs(a-.463),dist(z-.125,.151))
                    dark+=.53*clamp(1.4-d/.011)
                    dark+=.143*clamp(1-dist(z-.09,.151)/.036)
                if z<.32:dust+=clamp(.75-z*2.14+mottle*.37)*.60
                if top>.69 and k=='team' and 1.67<z<1.78:
                    # Lapped skylight caps with paired fasteners
                    a=dist(x-cx+.239,.481); b=dist(y+.848,.421)
                    dark+=clamp(1-a/.008)*.34
                    bolt=hypot(abs(a-.043),abs(b-.035))
                    dark+=clamp(1.55-bolt/.012)*.74
                    tint+=clamp(1.1-bolt/.029)*.39
                elif k=='team' and top>.8 and wide:
                    d=hypot(steps[i]-.029,vdist-.028)
                    dark+=clamp(1.5-d/.012)*.51
                    tint+=clamp(1.3-d/.03)*.34
                if z<.399 and k=='olive' and top>.9 and y<-.88 and x>.65 and not hoist:
                    a,b=(.843,-1.069) if x<1 else (1.145,-1.165)
                    r=hypot(x-a,y-b)
                    if .057<r<.111:
                        dark+=clamp(1.55-hypot(r-.081,dist(atan2(y-b,x-a),pi/4)*r)/.013)*.74
            elif mat==G:
                if k=='glass':
                    delta=macro*15+fine*6+grain*4
                    pane=dist(x-cx+.0915,.183)
                    if z>1.5:
                        delta+=10*noise((round((x-cx)/.183)*2.6,3.26,round(y/.421)))
                        dark+=.26*clamp(1.32-pane/.036)
                    tint=.055
                    dust+=.16*clamp(1.1-edge*26+mottle)
                    dark+=.26*clamp(.85-edge*28)
            else:
                delta=macro*17+fine*15+grain*18
                if k=='wood':
                    delta+=fbm((h*6,z*49+y*17,13.4),.61,2.,4)*18
                    dark+=.23*clamp(1-dist(z+y*.032,.071)/.007)
                elif k in ('canvas','sack'):
                    dark+=clamp(.97-edge*116)*.125
                elif k=='soil':
                    delta+=noise((x*59,y*59,z*59))*19
                    delta-=19*clamp(1.1+grain*1.83)
            if ruin:
                soot+=clamp(.54+macro*.6+fine*.29-z*.53)*.77
                if k=='pad':soot+=.23
            # Avoid printing the shadow of a moving part on static surfaces.
            occ=0.
            if f.scale>.24 and nz>-.75:
                for d in rays[(j*7+i*5)%12]:
                    distance=occlude(p,d,.289)[3]
                    if distance is not None:occ+=.083*(1-distance/.289)**1.42
            dark+=.22*clamp(1-z*12.5)
            # Warm fine sand deposits over the lower portion of every wall.
            a=(1-min(.84,dark))*(1-occ)*(1-.71*min(1.,soot))
            r=(r0+delta+tint*33)*(1-dust)+dust*(153+delta)
            g=(g0+delta-tint*20)*(1-dust)+dust*(124+delta)
            b=(b0+delta-tint*30)*(1-dust)+dust*(87+delta)
            idx=(y0+i)*3
            albedo[idx]=byte(r*a);albedo[idx+1]=byte(g*a);albedo[idx+2]=byte(b*a)
            if not ((i+f.x)%2 or (j+f.y)%2):
                mi=3*((j+f.y)//2*(SIZE//2)+(i+f.x)//2)
                gloss=byte(255*min(.995,rough+.046*mottle+.033*soot+.038*dust))
                mask[mi]=gloss;mask[mi+1]=gloss;mask[mi+2]=byte(met*255)
    # Dilate each rectangular island into its private padding.
    for buf,dim,x,y,w,h,pad in ((albedo,SIZE,f.x,f.y,width,height,PAD),
                      (mask,SIZE//2,(f.x+1)//2,(f.y+1)//2,(width+f.x%2 if not width%2 else width+1-f.x%2)//2,
                       (height+f.y%2 if not height%2 else height+1-f.y%2)//2,PAD//2)):
        for j in range(y,y+h):
            i=(j*dim+x)*3
            buf[i-pad*3:i]=buf[i:i+3]*pad
            i+=w*3
            buf[i:i+pad*3]=buf[i-3:i]*pad
        size=(w+pad*2)*3
        for row in range(pad):
            for j,t in ((y-1-row,y),(y+h+row,y+h-1)):
                i0=(j*dim+x-pad)*3; i1=(t*dim+x-pad)*3
                buf[i0:i0+size]=buf[i1:i1+size]
def baked_image(name,size,buf,noncolor=False):
    # Lossless staging prevents repeated JPEG encodes. No sidecar textures in the GLB.
    import zlib
    def chunk(k,data):
        return struct.pack('>I',len(data))+k+data+struct.pack('>I',zlib.crc32(k+data))
    rows=b''.join(b'\0'+buf[i*size*3:(i+1)*size*3] for i in reversed(range(size)))
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(rows,2))+chunk(b'IEND',b'')
    path=HERE/('.'+name+'.png')
    path.write_bytes(png)
    img=bpy.data.images.load(str(path),check_existing=False)
    img.name=name
    if noncolor:img.colorspace_settings.name='Non-Color'
    img.pack()
    path.unlink()
    return img
def bake():
    albedo=bytearray([77,75,66])*(SIZE*SIZE)
    masks=bytearray([215,215,16])*(SIZE*SIZE//4)
    static=bvh([parts['Building']])[0]
    for p in parts.values():
        tree=static if p.name=='Building' else trees[p.name]
        area=0
        for f in p.charts:
            bake_chart(f,albedo,masks,tree)
            area+=f.w*f.h
            if area>420000:
                log('Baking',p.name,'patch',f.index+1,'of',len(p.charts))
                area=0
        log('Baked',p.name)
    return baked_image('Works_Albedo',SIZE,albedo),baked_image('Works_RoughMetal',SIZE//2,masks,True)

def share_textures():
    # Blender can emit one identical pair of texture descriptors per material
    # even when the sampler and both source images are already shared.
    raw=FILE.read_bytes()
    length=struct.unpack_from('<I',raw,12)[0]
    data=json.loads(raw[20:20+length])
    binary=raw[20+length:]
    unique=[]
    for mat in data['materials']:
        for slot in ('baseColorTexture','metallicRoughnessTexture'):
            info=mat['pbrMetallicRoughness'][slot]
            desc=data['textures'][info['index']]
            if desc not in unique:unique.append(desc)
            info['index']=unique.index(desc)
    assert len(unique)==2
    data['textures']=unique
    chunk=json.dumps(data,separators=(',',':')).encode('utf8')
    chunk+=b' '*(-len(chunk)%4)
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(chunk)+len(binary),len(chunk),b'JSON')
    FILE.write_bytes(header+chunk+binary)

def export():
    bpy.ops.export_scene.gltf(filepath=str(FILE),export_format='GLB',export_yup=True,
        export_apply=True,export_materials='EXPORT',export_image_format='JPEG',
        export_jpeg_quality=85,export_image_quality=85,export_texcoords=True,export_normals=True,
        export_animations=False,export_lights=False,export_cameras=False,export_skins=False)
    share_textures()
    log('Exported',FILE.name,FILE.stat().st_size,'bytes')
if not set(args).intersection({'test','draft','verify','review'}):
    assemble(bake())
    export()
    if 'no-render' not in args:preview('quick' in args)

def verify():
    # Validate the actual file twice, through the GLB tables and Blender's importer.
    raw=FILE.read_bytes()
    magic,version,size,length,tag=struct.unpack_from('<4sIII4s',raw)
    assert magic==b'glTF' and version==2 and size==len(raw) and tag==b'JSON'
    gltf=json.loads(raw[20:20+length])
    log('GLB',size,'bytes')
    log('GLB images',gltf['images'])
    assert len(gltf['textures'])==2
    for mat in gltf['materials']:
        pbr=mat['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index']==0 and pbr['metallicRoughnessTexture']['index']==1
    assert size<5000000
    assert not any(k in gltf for k in ('animations','cameras','lights'))
    counts={}
    for n in gltf['nodes']:
        name=n['name']
        log('glTF node',name,'XYZ',n.get('translation',[0]*3))
        counts[name]=0
        if 'mesh' in n:
            for prim in gltf['meshes'][n['mesh']]['primitives']:
                assert prim.get('mode',4)==4
                assert 'TEXCOORD_0' in prim['attributes'] and 'TEXCOORD_1' not in prim['attributes']
                counts[name]+=gltf['accessors'][prim['indices']]['count']//3
    log('GLB triangle counts',counts)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(FILE))
    scene=bpy.context.scene
    bpy.context.view_layer.update()
    objects={o.name:o for o in scene.objects}
    expect={'SovietTankWorks':None,'Building':'SovietTankWorks','Door':'Building','Crane':'Building',
            'Smoke':'Building','Scaffold':'SovietTankWorks','Rubble':'SovietTankWorks'}
    target={'Door':door,'Crane':crane,'Smoke':smoke}
    assert set(objects)==set(expect)
    meshes={}; ns=0
    for name,parent in expect.items():
        ob=objects[name]
        actual=ob.parent.name if ob.parent else None
        org=ob.matrix_world.translation
        tr=0
        if ob.type=='MESH':
            me=ob.data
            assert len(me.uv_layers)==1
            me.calc_loop_triangles()
            tr=len(me.loop_triangles);ns+=tr
            vs=[ob.matrix_world@v.co for v in me.vertices]
            fs=[tuple(t.vertices) for t in me.loop_triangles]
            ks=[me.materials[t.material_index].name for t in me.loop_triangles]
            meshes[name]=(vs,fs,ks)
        log(name,'parent',actual,'origin',tuple(round(t,6) for t in org),'triangles',tr)
        assert tr==counts[name] and actual==parent and (org-V(target.get(name,(0,0,0)))).length<.00001
        if name in ('SovietTankWorks','Smoke'):assert ob.type=='EMPTY'
    log('Reimport total',ns)
    assert 8000<=ns<=16000
    vs=[];fs=[];ks=[]
    for name in ('Building','Door','Crane'):
        verts,faces,paints=meshes[name]
        off=len(vs)
        fs.extend(tuple(j+off for j in f) for f in faces)
        vs.extend(verts);ks.extend(paints)
    for label,vertices in (('Finished',vs),('All',[v for va,_,_ in meshes.values() for v in va])):
        bounds=tuple((round(min(v[i] for v in vertices),6),round(max(v[i] for v in vertices),6)) for i in range(3))
        log(label,'bounds XYZ',bounds)
        assert bounds==((-1.5,1.5),(-1.5,1.5),(0.,2.465))
    materials=sorted(m.name for m in bpy.data.materials)
    log('Materials',materials)
    dims=sorted(set(tuple(img.size) for img in bpy.data.images if img.type=='IMAGE'))
    log('Image sizes',dims)
    assert materials==sorted([C,S,T,G,D,E])
    assert len(gltf['images'])==2 and all(im.get('mimeType')=='image/jpeg' and 'bufferView' in im for im in gltf['images'])
    assert dims==[(1024,1024),(2048,2048)]
    # Sample actual, foremost triangles in an orthographic plan view.
    tree=BVHTree.FromPolygons(vs,fs,all_triangles=True)
    percent=top_area(tree,['team' if k==T else k for k in ks],640)
    log('Top-view TeamColor %.3f%%'%percent)
    assert 8<=percent<=12
    # Check the outlet and the centre of the flue.
    assert tree.ray_cast((stack[0],stack[1],2.55),(0,0,-1))[0].z<2.3
    fixed=BVHTree.FromPolygons(*meshes['Building'][:2],all_triangles=True)
    for name,travel in [('Door',[(0,0,.01*i) for i in range(67)]),
                        ('Crane',[(0,.01*i,0) for i in range(-75,114)])]:
        va,fa,_=meshes[name]
        blocked=[]
        for delta in travel:
            v=V(delta)
            moved=BVHTree.FromPolygons([pt+v for pt in va],fa,all_triangles=True)
            hits=fixed.overlap(moved)
            if hits:blocked.append((delta,sorted(set(meshes['Building'][2][i] for i,j in hits))))
        log(name,'poses',len(travel),'blocked',len(blocked),blocked[:3],blocked[-3:])
        assert not blocked
    log('Checks passed')
    return objects

if 'verify' in args or 'review' in args:
    imported=verify()
    if 'review' in args:
        sc=bpy.context.scene
        for k in parts:parts[k].obj=imported[k]
        preview('quick' in args)
