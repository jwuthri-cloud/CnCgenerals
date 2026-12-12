"""Soviet Rotor Pad | Blender 5.3.1. Run from this directory, factory startup.
All dimensions, attachment points and wear fields are defined in Blender Z-up space.
"""
import bpy
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree
import random, sys, time, struct, json, subprocess, bisect
from math import sin, cos, pi, sqrt, atan2, floor, hypot, radians
from collections import defaultdict
from array import array
from pathlib import Path

BASE = Path(__file__).resolve().parent
GLB = BASE / "rotor-pad.glb"
start = time.monotonic()
def report(*msg):
    print('[%5.1fs]' % (time.monotonic()-start),*msg,flush=True)
V = Vector
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
C,S,D,E,T,G = 'Concrete','Steel','Dark','Earth','TeamColor','Glass'
swatches={C:(151,145,130),S:(82,88,63),D:(48,46,39),E:(159,127,87),T:(133,133,130),G:(255,209,124)}
B='Building'
L='Door.Left'
R='Door.Right'
W='Windsock'
F='Scaffold'
U='Rubble'
ROOT='SovietRotorPad'
cx,cy,h=-.25,-.30,.39
stack=(1.115,1.097,1.815)
pivot=(-1.00,1.285,1.626)
origins={ROOT:(0,0,0), B:(0,0,0),'Door':(-1.091,.452,.4),L:(-1.091,.452,.4),R:(.591,.452,.4),W:pivot,'Pad1':(cx,cy,h),'Smoke':stack,F:(0,0,0),U:(0,0,0)}
parents={ROOT:None,B:ROOT,'Door':B,L:'Door',R:'Door',W:B,'Pad1':B,'Smoke':B,F:ROOT,U:ROOT}
rng=random.Random(2041)
rnd=rng.uniform
def cl(a,lo=0,hi=1):
    return max(lo,min(hi,a))
def unit(p):
    return V(p).normalized()
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
reset()
faces=defaultdict(list)
part=B
def count(k=None):
    return sum(len(f[0])-2 for key,group in faces.items() if not k or k==key for f in group)
def face(points,mat,tag='',toward=None,norms=None):
    q=[V(p) for p in points]
    if len(q)<3: return
    n=(q[1]-q[0]).cross(q[2]-q[0])
    if n.length<1e-10: return
    if toward is not None and n.dot(V(toward)) < 0:
        q.reverse()
        if norms: norms=norms[::-1]
    faces[part].append((q,mat,tag,norms))
def join(a,b,m,tag='',reverse=False,na=None,nb=None,loop=True):
    for i in range(len(a) if loop else len(a)-1):
        j=(i+1)%len(a)
        p=[a[i],a[j],b[j],b[i]]
        ns=[na[i],na[j],nb[j],nb[i]] if na else None
        face(p[::-1] if reverse else p,m,tag,norms=ns[::-1] if ns and reverse else ns)
def solid(a,b,m,tag='',cap=True,base=True):
    # Rings wind counterclockwise as seen from the end of the extrusion.
    if (a[1]-a[0]).cross(a[2]-a[0]).dot(b[0]-a[0])<0:
        a,b=a[::-1],b[::-1]
    join(a,b,m,tag)
    if cap: face(b,m,tag)
    if base: face(a[::-1],m,tag)
def rect(x,y,r=0):
    x,y=x/2,y/2
    r=min(r,x*.98,y*.98)
    if r<=0:return [(-x,-y),(x,-y),(x,y),(-x,y)]
    return [(-x+r,-y),(x-r,-y),(x,-y+r),(x,y-r),(x-r,y),(-x+r,y),(-x,y-r),(-x,-y+r)]
def box(p,d,m,r=0,tag='',rot=None,bev=0,bottom=True):
    x,y,z=d
    mat=Matrix.Rotation(rot,3,'Z') if isinstance(rot,(float,int)) else rot
    def ring(zz,s=0):
        pts=[V((a,b,zz)) for a,b in rect(x-s*2,y-s*2,max(.0003,r-s*.45) if r else 0)]
        return [V(p)+(mat@v if mat else v) for v in pts]
    a=ring(-z/2); b=ring(z/2-bev)
    solid(a,b,m,tag,not bev,bottom)
    if bev:
        end=ring(z/2,bev)
        join(b,end,m,tag)
        face(end,m,tag)
def block(x,y,z1,z2,dx,dy,batter,m=C,r=0,tag='',base=True):
    def loop(s,z):
        return [V((a+x,b+y,z)) for a,b in rect(dx+2*s,dy+2*s,r+s*.55 if r else 0)]
    solid(loop(batter,z1),loop(0,z2),m,tag,base=base)
def panel(poly,y1,y2,m,tag=''):
    solid(*[[V((x,y,z)) for x,z in poly] for y in (y1,y2)],m,tag)
def beam(a,b,w,m,depth=None,tag=''):
    v=V(b)-V(a)
    rot=v.to_track_quat('Z','Y').to_matrix()
    box((V(a)+V(b))*.5,(w,depth or w,v.length),m,tag=tag,rot=rot)
def basis(v):
    a=unit(v)
    b=unit((Z if abs(a.z)<.98 else X).cross(a))
    return b,a.cross(b)
def lathe(p,axis,profile,m,n=12,tag='',caps=(True,True),smooth=True,offset=0):
    axis=unit(axis); e,f=basis(axis)
    vec=[e*cos(i*2*pi/n+offset)+f*sin(i*2*pi/n+offset) for i in range(n)]
    def loop(t,r):return [V(p)+axis*t+q*r for q in vec]
    rings=[loop(*a[:2]) for a in profile]
    if caps[0]:face(rings[0][::-1],m,tag)
    for i,(a,b) in enumerate(zip(profile,profile[1:])):
        delta,r=b[0]-a[0],b[1]-a[1]
        norms=[unit(v*delta-axis*r) for v in vec] if smooth and delta else None
        join(rings[i],rings[i+1],b[2] if len(b)>2 else m,tag,na=norms,nb=norms)
    if caps[1]:face(rings[-1],profile[-1][2] if len(profile[-1])>2 else m,tag)
def pipe(a,b,r,m,n=8,tag='',caps=(True,True),smooth=True):
    v=V(b)-V(a)
    lathe(a,v,[(0,r),(v.length,r)],m,n,tag,caps,smooth)
def bend(path,r,m,n=6,tag='',caps=True):
    path=list(map(V,path)); old=None
    for i,p in enumerate(path):
        a=unit(p-path[i-1]) if i else None
        b=unit(path[i+1]-p) if i+1<len(path) else None
        axis=unit(a+b) if a and b else (a or b)
        e=old.rotation_difference(axis)@e if old is not None else basis(axis)[0]
        f=axis.cross(e)
        ns=[e*cos(j*2*pi/n)+f*sin(j*2*pi/n) for j in range(n)]
        row=[p+r*v for v in ns]
        if i:join(prev,row,m,tag,na=pn,nb=ns)
        elif caps:face(row[::-1],m,tag)
        prev,pn,old=row,ns,axis
    if caps:face(row,m,tag)
def grille(p,w,h,num,side=False,m=S):
    # Recess and tilted steel blades in a welded frame.
    x,y,z=p
    def add(a,b,c,dx,dy,dz,mat,ang=0):
        if side:
            box((x-b,y+a,z+c),(dy,dx,dz),mat,rot=Matrix.Rotation(ang,3,'Y'))
        else:box((x+a,y+b,z+c),(dx,dy,dz),mat,rot=Matrix.Rotation(ang,3,'X'))
    add(0,0,0,w,.025,h,D)
    for i in (-1,1):
        add(i*(w*.5-.012),-.018,0,.024,.034,h+.012,m)
    step=(h-.01)/num
    for i in range(num):
        add(0,-.023,(i+.5-num/2)*step,w-.046,.036,step*.44,m,-.35)
def bag(x,y,z,l=.245,w=.127,az=0):
    rot=Matrix.Rotation(az,3,'Z')
    def layer(s,d):
        return [V((x,y,z))+rot@V((a+rnd(-.008,.008),b+rnd(-.006,.006),d+rnd(-.006,.006))) for a,b in rect(l*s,w*s,.038)]
    a=layer(.91,-.045); b=layer(1.03,.006); c=layer(.84,.049)
    join(a,b,E,'canvas'); join(b,c,E,'canvas');face(c,E,'canvas')
def bank(path,tag='soil'):
    # Cross sections ordered from the wall to the toe of the bank.
    for a,b in zip(path,path[1:]):
        for j in range(len(a)-1):
            A,B1,C1,D1=a[j],a[j+1],b[j+1],b[j]
            face([A,B1,C1],E,tag,Z);face([C1,D1,A],E,tag,Z)
def chip(x,y,z,r,m=E,tag='stone'):
    a=[V((x+r*rnd(.75,1.1)*cos(i*1.257),y+r*.8*sin(i*1.257),z-r*.16)) for i in range(5)]
    b=[V((x+(q.x-x)*.66,y+(q.y-y)*.66,z+r*rnd(.27,.58))) for q in a]
    if part==U:
        for pt in a:pt.z=.051
    solid(a,b,m,tag,base=False)
def rectfoundation():
    block(-.25,-.258,0,.197,1.996,1.972,.075,C,.275,'foot')
    box((-.25,.997,.189),(2.40,.995,.378),C,.098,'foot')
    block(1.065,.84,0,.193,.765,1.215,.0525,C,.071,'foot')
    block(1.076,-.562,0,.135,.722,1.46,.063,C,.088,'foot')
def pad():
    # Cast slab, recessed shadow line and sacrificial perimeter shoes.
    block(cx,cy,.14,.303,1.91,1.91,.048,C,.261,'plinth',False)
    box((cx,cy,.302),(1.88,1.88,.035),D,.266)
    box((cx,cy,.352),(1.90,1.90,.076),C,.268,'apron',bev=.014,bottom=False)
    pts=[V((a+cx,b+cy,.394)) for a,b in rect(1.81,1.81,.247)]
    for i,p in enumerate(pts):
        q=pts[(i+1)%8]
        if i==4:continue
        t=unit(q-p); angle=atan2(t.y,t.x)
        segments=[(.015,.235),(.765,.985)] if i==0 else ([(.04,.96)] if i%2 else [(.01,.315),(.33,.66),(.675,.99)])
        for a,b in segments:
            mid=p.lerp(q,(a+b)/2)
            le=(b-a)*(q-p).length
            box(mid-Z*.005,(le+.012,.079,.018),D,.011,rot=angle)
            box(mid+Z*.005,(le,.067,.014),T,.012,'shoe',rot=angle)
            for direction in [-1,1]:
                v=mid+t*direction*(le/2-.033)
                pipe(v+Z*.011,v+Z*.015,.009,D,5,caps=(False,True))
    for i in range(14):
        a=2*pi*(i+.5)/14
        p=V((cx+.775*sin(a),cy-.775*cos(a),h-.002))
        lathe(p,Z,[(0,.048),(.007,.044),(.007,.033,S),(.01,.026,D),(.011,.021,G)],D,10,'runway',(False,True))
    for i in (-1,1):
        for j in (-1,1):
            p=(cx+.653*i,cy+.653*j,h+.001)
            angle=-i*j*pi/4
            box(p,(.171,.05,.006),D,rot=angle)
            for k in range(-3,4):
                box(V(p)+V((cos(angle),sin(angle),0))*k*.022+Z*.004,(.009,.047,.006),S,rot=angle)
    # A compact service stair, set into the front of the battered foundation.
    for i in range(5):
        y=-1.47+i*.057
        box((cx,y,.0325*(i+1)),(.624,.060,(i+1)*.065),C,tag='tread')
        box((cx,y-.019,.065*(i+1)),(.59,.019,.006),S)
    for sign in (-1,1):
        x=cx+sign*.333
        solid(*[[V((xx,y,z)) for y,z in [(-1.5,0),(-1.219,0),(-1.219,.405),(-1.5,.077)]] for xx in (x-.023,x+.023)],C)
        for j in range(3):
            box((cx+sign*(.43+.123*j),-1.288,.188),(.062,.048,.235),C,tag='plinth')
    # Banks of earth and offset courses of canvas revetment.
    cols=[]
    for j in range(11):
        t=j/10; y=-1.05+2.46*t
        a=sin(pi*t)**.43
        z=(.21+.29*cl(t*3-1.38))*a+rnd(-.016,.016)
        cols.append([(-1.126,y,max(.025,z+.058)),(-1.32,y,max(.02,z)),(-1.408+rnd(-.018,.018),y,max(.014,z*.81)),(-1.27-.215*a+rnd(0,.012),y,.001)])
    cols[6][-1]=(-1.5,cols[6][-1][1],.001)
    bank(cols)
    for k in range(2):
        for j in range(5-k):bag(-1.382+k*.022,-.843+j*.257+k*.126,.137+k*.086,az=pi*.5+rnd(-.08,.08))
    for k in range(2):
        for j in range(3-k):
            bag(.855+.236*j+k*.115,-1.353+.041*k,.083+k*.083,.232,.138,rnd(-.13,.13))
    for i in range(13):
        chip(rnd(-1.44,-1.34),rnd(.58,1.38),rnd(.055,.17),rnd(.027,.052))
def arc(r,i,z=.355):
    a=i*pi
    return (cx+r*cos(a),z+r*.905*sin(a))
def vault(y1,y2,ri,ro,m=C,n=20,tag='',start=0,end=1,slope=0):
    # One semicircular extruded arch. Optional taper on the outer face.
    def ring(r,y):
        return [V((x,y,z)) for x,z in (arc(r,start+(end-start)*i/n) for i in range(n+1))]
    a,b,c,d=ring(ri,y1),ring(ro,y1),ring(ro+slope,y2),ring(ri,y2)
    for q,p in [(a,b),(b,c),(c,d),(d,a)]:join(q,p,m,tag,reverse=True,loop=False)
    face([a[0],b[0],c[0],d[0]],m,tag,-Z)
    face([a[-1],b[-1],c[-1],d[-1]],m,tag,-Z)
def hangar():
    global part
    # Protected earth overburden between two transverse retaining ribs.
    vault(.694,1.464,.865,1.09,C,20,'arch')
    panel([arc(.891,i/18) for i in range(19)],1.405,1.476,C)
    # Rear access recess, extractor slats and a paired surface conduit.
    box((cx,1.477,.695),(.666,.012,.348),D)
    for j in range(7):
        box((cx,1.489,.551+.048*j),(.604,.019,.023),S)
    for j in (-1,0,1):
        box((cx+.316*j,1.488,.695),(.023,.024,.37),S)
    for j in (0,1):
        box((.317,1.486,.535+j*.041),(.482,.019,.019),S)
    box((.332,1.479,.568),(.125,.037,.17),S)
    for j in range(8):
        y=.727+j*.101
        row=[]
        for i in range(19):
            a=i/18
            radius=1.084+sin(a*pi)**.45*(.095+rnd(-.036,.025))
            x,z=arc(radius,a)
            row.append(V((x,y+(rnd(-.03,.03) if 0<j<7 else 0),z)))
        if j:
            for i in range(18):
                a,b,c,d=last[i],last[i+1],row[i+1],row[i]
                face([a,c,b],E,'soil');face([c,a,d],E,'soil')
        last=row
    for y in (.784,1.354):
        vault(y-.06,y+.06,1.035,1.238,D,16,'rib')
        vault(y-.041,y+.041,1.186,1.25,T,16,'rib')
    vault(.527,.739,.888,1.125,C,22,'arch')
    vault(.495,.532,.895,1.097,C,22,'arch',slope=.028)
    vault(.514,.618,.874,.902,S,20,'frame')
    vault(.612,.672,.841,.883,D,20,'frame')
    for i in range(11):
        x,z=arc(1.023,(i+.5)/11)
        pipe((x,.496,z),(x,.482,z),.017,D,6,caps=(False,True))
    for i in (-1,1):
        x=cx+i*1.022
        block(x,.583,.138,.529,.25,.292,.034,C,.037,'pier')
        box((x,.562,.536),(.255,.304,.05),S,.035,'pier')
        box((x,.477,.626),(.122,.057,.172),S,.015,'pier')
        box((x,.443,.657),(.088,.024,.077),G,.008,'warm')
        for j in [-1,1]:box((x+j*.024,.427,.657),(.009,.013,.09),D)
        box((x,.44,.707),(.142,.082,.019),D)
        for z in (.523,.743):
            for dz in (-.075,.075):box((cx+i*.891,.485,z+dz),(.133,.113,.022),S,tag="anchor")
        # The hinge barrels are welded to each leaf. Keep the hinge pivots independent.
        part=L if i<0 else R
        def leaf(x,y,z,w,d,t,mat,tag='door'):
            box((cx+i*x,y-.042,z),(w,d,t),mat,tag=tag)
        def outline(inner,outer,base,r):
            return [(cx+i*inner,base),(cx+i*outer,base)]+[(cx+i*(outer+(inner-outer)*j/10),.355+.905*sqrt(r*r-(outer+(inner-outer)*j/10)**2)) for j in range(11)]
        panel(outline(.012,.840,.411,.855),.549,.585,D,'door')
        panel(outline(.015,.812,.414,.825),.537,.567,S,'door')
        for j in range(4):
            low=.043+.192*j; high=low+.167
            panel(outline(low,high,.464,.799),.524,.55,S,'armor')
        for x in [.03,.406,.778]:
            high=.355+.905*sqrt(.833**2-x*x)
            leaf(x,.551,(high+.411)/2,.036,.05,high-.411,S)
        leaf(.421,.549,.436,.794,.059,.059,S)
        for z in (.523,.743):
            leaf(.59,.513,z,.464,.039,.061,S)
            leaf(.755,.487,z,.115,.023,.078,T)
            pipe((cx+i*.841,.452,z-.064),(cx+i*.841,.452,z+.064),.031,S,8,'hinge')
            leaf(.816,.511,z,.056,.036,.054,D)
            for k in [.392,.694,.786]:
                pipe((cx+i*k,.456,z),(cx+i*k,.427,z),.012,D,6,caps=(False,True))
        leaf(.084,.544,.66,.089,.069,.203,D)
        leaf(.084,.505,.664,.054,.039,.144,S)
        leaf(.14,.488,.693,.133,.025,.026,S)
        leaf(.216,.548,.96,.301,.046,.105,D)
        for j in range(3):leaf(.216,.523,.923+.036*j,.283,.026,.017,S)
        part=B
    # A shallow air extractor and rain hood at the ridge.
    box((-.268,1.068,1.414),(.525,.307,.104),S,.043,'case',bev=.014)
    box((-.268,1.068,1.471),(.454,.226,.019),D,.028)
    for j in range(9):
        box((-.46+.048*j,1.068,1.489),(.025,.212,.027),S,rot=Matrix.Rotation(-.33,3,'Y'))
    for j in (-1,1):
        box((-.268,1.068+j*.116,1.486),(.473,.018,.041),S)
    for j in range(12):
        x=rnd(-.85,.55)
        if abs(x+.26)<.28:continue
        z=.355+.91*sqrt(1.163**2-(x-cx)**2)
        chip(x,rnd(.929,1.212),z,rnd(.03,.071))
def windsock():
    global part
    x,y,z=pivot
    lathe((x,y,0),Z,[(1.012,.065),(1.232,.065),(1.247,.041),(1.274,.041),(1.278,.016),(z+.039,.016)],S,8,caps=(False,True))
    pipe((x,y,1.35),(x,y,1.391),.023,T)
    part=W
    v=unit((-.98,-.19,0)); o=V(pivot)
    lathe(o,Z,[(-.045,.027),(.04,.027),(.053,.016)],D,8)
    for sign in (-1,1):
        beam(o+Z*.017,o+.115*v+Z*.08*sign,.009,S)
    # Droop and a small lateral kink in the sun-faded single-colour cloth.
    points=[(.108,0,.082),(.124,0,.082),(.203,-.003,.075),(.266,-.022,.066),(.328,-.025,.057),(.394,-.044,.047),(.462,-.071,.038)]
    for j,(t,d,r) in enumerate(points):
        mid=o+v*t+Z*d+Y*(.019*sin(t*14))
        u=unit(v.cross(Z)); w=unit(Z+v*(t*.83))
        ring=[mid+(cos(i*pi/6)*u+sin(i*pi/6)*w)*r*(1+.041*sin(i*2.5+j)) for i in range(12)]
        if j:
            join(prev,ring,S if j==1 else E,'seam' if j==1 else 'sock',reverse=True)
            if j>1:join(inside,[mid.lerp(q,.964) for q in ring],E,'lining')
        if j==1: face(ring,D,'seam',-v)
        inside=[mid.lerp(q,.964) for q in ring]
        prev=ring
    part=B
def generator():
    x=1.115
    block(1.075,.842,.093,.746,.713,1.12,.068,C,.06,'genset',False)
    box((1.075,.842,.752),(.762,1.166,.095),C,.069,'genset',bev=.016)
    box((1.075,.842,.81),(.687,1.093,.039),S,.051,'lid',bev=.007)
    grille((1.113,.256,.47),.516,.372,7)
    grille((1.45,1.08,.484),.447,.355,7,side=True)
    box((1.454,.595,.479),(.042,.395,.414),S)
    box((1.475,.595,.467),(.009,.346,.338),D)
    box((1.483,.595,.47),(.011,.325,.316),S)
    for y in (.483,.707):
        box((1.492,y,.486),(.016,.018,.103),D)
    for y in (.429,.75):
        box((1.475,y,.532),(.018,.021,.719),S)
    for j in range(7):
        box((1.480,.589,.22+.103*j),(.016,.343,.019),S)
    box((x,.56,.839),(.531,.436,.042),S,.043,'case')
    lathe((x,.558,.855),Z,[(0,.201),(.023,.201),(.023,.18),(.013,.18,D)],S,16,caps=(False,True))
    pipe((x,.558,.865),(x,.558,.889),.055,S,10,caps=(False,True))
    for j in range(-4,5):
        box((x,.558+.04*j,.895),(2*sqrt(.198**2-(j*.04)**2),.017,.02),S)
    for j in range(5):
        a=j*.4*pi
        box((x+.103*cos(a),.558+.103*sin(a),.874),(.114,.047,.009),D,rot=a+.21)
    # Rolled exhaust stack. The final rings turn down inside the bore.
    px,py,top=stack
    lathe((px,py,0),Z,[(.811,.265),(.904,.265),(.949,.224),(.997,.222), (1.154,.178),(1.658,.171),(1.692,.202),(1.783,.206,D),(top,.222,D),(top,.154,D),(1.605,.149,D)],S,16,'flue',(False,False))
    face([V((px+.15*cos(i*pi/8),py+.15*sin(i*pi/8),1.606)) for i in range(16)],D,'bore')
    for z,r,d in [(1.015,.227,.036),(1.163,.196,.037),(1.422,.19,.038),(1.653,.193,.038),(1.793,.222,.036)]:
        pipe((px,py,z-d*.5),(px,py,z+d*.5),r,T if z<1.72 else S,16,'band' if z<1.72 else 'smut',caps=(True,True) if z<1.62 else (False,False))
    for i in [-1,1]:
        x=px+i*.115
        bend([(x,.96,1.093),(x,.87,1.093),(x,.822,1.074),(x,.801,1.033),(x,.801,.865)],.038,S,8,caps=False)
        pipe((x,.801,.854),(x,.801,.893),.055,D,8)
    for i in (-1,1):
        for j in (-1,1):
            box((px+.17*i,py+.155*j,.935),(.056,.071,.164),S,rot=Matrix.Rotation(.43*i*-1,3,'Y'))
    for y in [.837,1.108,1.38]:
        box((1.414,y,.894),(.014,.014,.191),S)
    for z in [.918,.993]:
        box((1.414,1.11,z),(.019,.568,.016),S)
def tank():
    x=1.095
    z=.505
    for y in (-.692,-.106):
        block(x,y,.136,.357,.49,.129,.043,C,.027,'cradle')
        box((x,y,.36),(.536,.134,.035),S)
    lathe((x,0,z),Y,[(-.864,.142),(-.846,.183),(-.798,.223),(-.762,.233),(-.038,.233),(.011,.217),(.058,.172),(.068,.136)],S,16,'tank')
    for y in [-.692,-.106]:
        pipe((x,y-.059,z),(x,y+.059,z),.242,D,16,'strap',caps=(False,False))
        pipe((x,y-.045,z),(x,y+.045,z),.248,T,16,'strap',caps=(False,False))
        for i in (-1,1):box((x+i*.243,y,.426),(.033,.086,.168),S)
    lathe((x,-.394,0),Z,[(.706,.088),(.771,.088),(.775,.105,D),(.789,.105,S)],S,10,'case',(False,True))
    bend([(x-.037,-.393,.788),(x-.037,-.393,.819),(x+.037,-.393,.819),(x+.037,-.393,.788)],.008,D,5,caps=False)
    for t in [-.583,-.211]:
        pipe((x,t,.719),(x,t,.764),.027,D,7,caps=(False,True))
    bend([(x+.139,-.85,.503),(x+.139,-.898,.503),(x+.139,-.924,.479),(x+.139,-.924,.335),(x+.104,-.954,.306),(x-.057,-.964,.306)],.021,S,7,caps=False)
    # Pump, raised meter and the rubber hose on a low reel.
    box((.951,-1.024,.342),(.26,.257,.425),S,.03,'pump',bev=.015)
    box((.951,-1.021,.56),(.289,.28,.04),T,.024)
    box((.951,-1.158,.449),(.197,.016,.121),D)
    pipe((.951,-1.16,.452),(.951,-1.171,.452),.047,S,10,caps=(False,True))
    pipe((.951,-1.172,.452),(.951,-1.18,.452),.035,C,10,caps=(False,True))
    beam((.945,-1.183,.435),(.963,-1.183,.476),.006,D)
    for i in range(3):
        box((.951,-1.156,.257+i*.036),(.161,.023,.017),D)
    box((1.262,-1.048,.216),(.224,.194,.146),S)
    pipe((1.136,-1.052,.354),(1.394,-1.052,.354),.112,D,12,caps=(False,False))
    for j in range(6):
        a=1.155+.038*j
        pipe((a,-1.052,.354),(a+.027,-1.052,.354),.125,D,12,'rubber',caps=(False,False))
    for i in (-1,1):
        a=1.266+i*.128
        pipe((a-.012,-1.052,.354),(a+.012,-1.052,.354),.146,S,12)
    pipe((1.399,-1.052,.354),(1.426,-1.052,.354),.048,D,8,caps=(False,True))
    bend([(.876,-1.121,.363),(.778,-1.123,.337),(.766,-1.181,.184),(.798,-1.218,.153),(1.071,-1.236,.15),(1.147,-1.216,.17),(1.169,-1.173,.232),(1.182,-1.165,.354)],.017,D,7)
    for a in [.82,1.358]:
        bend([(a,.119,.138),(a,.119,.479),(a,.144,.513),(a,.256,.513)],.015,S,6,caps=False)
    for z in (.383,.521):box((1.097,.128,z),(.55,.018,.018),S)
# Mesh assembly. Winding, split normals and one atlas shared by all six slots.
def linear(rgb):
    return tuple((c/255)**2.2 for c in rgb)+(1,)
def materials(atlas=None,finish=None):
    result={}
    for name,rgb in swatches.items():
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        mat.use_backface_culling=True
        result[name]=mat
        nodes=mat.node_tree.nodes
        bs=nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=linear(rgb)
        bs.inputs['Roughness'].default_value={C:.875,S:.805,D:.78,E:.9,T:.81,G:.48}[name]
        bs.inputs['Metallic'].default_value={S:.11,T:.14,D:.16}.get(name,0)
        if name==G:
            bs.inputs['Emission Color'].default_value=linear((245,185,86))
            bs.inputs['Emission Strength'].default_value=.32
        if atlas:
            node=nodes.new('ShaderNodeTexImage');node.image=atlas;node.location=(-375,285)
            mat.node_tree.links.new(node.outputs['Color'],bs.inputs['Base Color'])
            orm=nodes.new('ShaderNodeTexImage');orm.image=finish;orm.location=(-655,-12)
            sep=nodes.new('ShaderNodeSeparateColor');sep.location=(-301,-23)
            mat.node_tree.links.new(orm.outputs[0],sep.inputs[0])
            mat.node_tree.links.new(sep.outputs[1],bs.inputs['Roughness'])
            mat.node_tree.links.new(sep.outputs[2],bs.inputs['Metallic'])
    return result
def objectify(mats,uvs=None):
    obs={}
    for k,p in origins.items():
        data=None
        if k in faces:
            verts=[];indices=[];idx={}; slots=[]; normals=[]; materials_used=[]
            for q,m,tag,ns in faces[k]:
                ids=[]
                for pt in q:
                    key=tuple(pt)
                    if key not in idx:
                        idx[key]=len(verts)
                        verts.append(pt-V(p))
                    ids.append(idx[key])
                indices.append(ids)
                if m not in materials_used:materials_used.append(m)
                slots.append(materials_used.index(m))
                normals.extend(ns or [(0,0,0)]*len(q))
            data=bpy.data.meshes.new(k)
            data.from_pydata(verts,[],indices)
            for m in materials_used:data.materials.append(mats[m])
            data.polygons.foreach_set('material_index',slots)
            for poly,f in zip(data.polygons,faces[k]):poly.use_smooth=f[3] is not None
            if uvs:
                layer=data.uv_layers.new(name='Atlas')
                layer.data.foreach_set('uv',array('f',[val for entry in uvs[k] for uv in entry for val in uv]))
            data.update()
            assert not data.validate(verbose=True), "Invalid mesh "+k
            data.normals_split_custom_set(normals)
        ob=bpy.data.objects.new(k,data)
        bpy.context.collection.objects.link(ob)
        if parents[k]:ob.parent=obs[parents[k]]
        ob.location=V(p)-V(origins.get(parents[k],(0,0,0)))
        obs[k]=ob
    bpy.context.view_layer.update()
    return obs

def desert():
    # Staging ground only. The game supplies its own terrain.
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.001))
    plane=bpy.context.object
    mat=bpy.data.materials.new('Render sand')
    plane.data.materials.append(mat); mat.use_nodes=True
    nt=mat.node_tree
    def node(name):return nt.nodes.new('ShaderNode'+name)
    def link(x,n,s):nt.links.new(x,n.inputs[s])
    def mathop(op,a,b):
        n=node('Math');n.operation=op;link(a,n,0)
        if isinstance(b,(float,int)):n.inputs[1].default_value=b
        else:link(b,n,1)
        return n.outputs[0]
    pos=node('TexCoord').outputs['Object']
    def noiseval(scale,detail):
        n=node('TexNoise');link(pos,n,0)
        n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.68
        return n.outputs[0]
    val=mathop('ADD',mathop('MULTIPLY',noiseval(1.9,7),.54),mathop('MULTIPLY',noiseval(30,5),.46))
    val=mathop('ADD',val,mathop('MULTIPLY',noiseval(186,2),.38))
    ramp=node('ValToRGB');link(val,ramp,0)
    ramp.color_ramp.elements[0].position=.39;ramp.color_ramp.elements[0].color=linear((118,89,61))
    ramp.color_ramp.elements[1].position=.99;ramp.color_ramp.elements[1].color=linear((221,194,151))
    bs=nt.nodes.get('Principled BSDF');link(ramp.outputs[0],bs,0)
    bs.inputs['Roughness'].default_value=.94
    bump=node('Bump');link(val,bump,'Height')
    bump.inputs['Strength'].default_value=.36;bump.inputs['Distance'].default_value=.008
    link(bump.outputs['Normal'],bs,'Normal')
def preview(obs,states=False,quick=False):
    if not states:
        desert()
        bpy.ops.object.camera_add()
        sc=bpy.context.scene
        sc.camera=bpy.context.object
        sc.camera.data.type='ORTHO';sc.camera.data.clip_start=.01
        sc.render.engine='CYCLES'; sc.cycles.device='CPU'
        sc.cycles.max_bounces=4;sc.cycles.diffuse_bounces=2
        sc.cycles.samples=5 if quick else (12 if states else 16)
        sc.cycles.use_denoising=True
        sc.world=bpy.data.worlds.new('Clear sky');sc.world.use_nodes=True
        bg=sc.world.node_tree.nodes.get('Background')
        bg.inputs['Color'].default_value=(.74,.825,1.,1)
        bg.inputs['Strength'].default_value=.46
        bpy.ops.object.light_add(type='SUN',location=(-3,-5,8))
        sun=bpy.context.object;sun.data.energy=2.91;sun.data.angle=radians(3.2)
        sun.data.color=(1,.94,.842)
        sun.rotation_euler=V((.72,.59,-1.35)).to_track_quat('-Z','Y').to_euler()
        sc.view_settings.view_transform='Standard'
        sc.render.image_settings.file_format='PNG'
        sc.render.image_settings.color_mode='RGB'
        sc.render.film_transparent=False
    sc=bpy.context.scene
    az=radians(29);el=radians(50)
    d=V((sin(az)*cos(el),-cos(az)*cos(el),sin(el)))
    rt=V((cos(az),sin(az),0))
    sc.camera.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    sc.camera.location=22*d+V((.095,.062,.651))
    sc.camera.data.ortho_scale=12.9 if states else 4.83
    for k in (F,U):obs[k].hide_render=not states
    if states:
        for k,v in [(B,-1),(F,0),(U,1)]:obs[k].location=rt*4.31*v
    sc.render.resolution_x=3240 if states else 1600
    sc.render.resolution_y=1210 if states else 1510
    sc.render.resolution_percentage=60 if quick else 100
    sc.render.filepath=str(BASE/('preview-states.png' if states else 'preview.png'))
    bpy.ops.render.render(write_still=True)
def scaffold():
    global part
    part=F
    rectfoundation()
    # The north half is poured. Steel reinforcement is tied in the unfilled south bay.
    block(cx,.143,.197,.359,1.913,.964,.027,C,.155,'green')
    box((cx,-.75,.198),(1.707,.80,.026),D)
    for j in range(14):
        x=cx+(j-6.5)*.129
        box((x,-.737,.268),(.014,.96,.015),D,tag='rod')
    for j in range(7):
        box((cx,-1.154+j*.13,.285),(1.8,.014,.014),D,tag='rod')
    for i in [-1,1]:
        box((cx+i*.915,-.748,.27),(.036,.947,.221),E,tag='form')
        for j in range(4):
            box((cx+i*.95,-1.165+.266*j,.219),(.048,.042,.437),S)
    for j in range(2):
        box((cx,-1.215,.219+.109*j),(1.868,.04,.103),E,tag='form')
    for j in range(8):
        x=cx+(j-3.5)*.241
        box((x,-1.259,.231),(.045,.055,.424),S)
        beam((x,-1.459,.022),(x,-1.27,.328),.037,E,tag='form')
    # Shuttering and a partial concrete pour at the rear of the shell.
    vault(1.098,1.475,.868,1.115,C,16,'arch')
    panel([arc(.89,i/14) for i in range(15)],1.406,1.451,C)
    for y in (.563,.861):
        vault(y,y+.043,.863,.927,S,14)
    for i in range(13):
        x,z=arc(.946,(i+.5)/13)
        box((x,.838,z),(.049,.626,.039),E,tag='form',rot=Matrix.Rotation((i+.5)*pi/13,3,'Y'))
    for i in (-1,1):
        box((cx+.989*i,.841,.471),(.21,.553,.29),C)
    # Working platform. Paired posts, crossbracing and plank decks.
    for x in [-1.32,-.612,.096,.804]:
        for y in (.132,.476):
            box((x,y,.848),(.033,.033,1.305),S)
            if x in [-1.32,.804]:
                box((x,y,.121),(.117,.094,.241),C)
        for z in [.583,.938,1.318]:box((x,.304,z),(.035,.397,.038),D)
    for z in [.931,1.396,.569]:box((-.261,.114,z),(2.24,.022,.032),S)
    for j in range(3):
        x=-1.32+.708*j
        for z1,z2 in [(.383,.94),(.94,.383)]:
            beam((x,.105,z1),(x+.708,.105,z2),.021,S)
    for i in range(3):
        box((-.264,.181+i*.122,.979),(2.275,.112,.053),E,tag='form')
    for x in (-.853,-.614):
        beam((x,-.184,.335),(x,.109,1.174),.026,S)
    for j in range(7):
        box((-.733,-.15+.041*j,.435+.117*j),(.272,.027,.025),S)
    block(1.094,.861,.19,.596,.62,1.053,.065,C,.049,'green')
    for i in [-1,1]:
        for j in range(4):
            box((1.093+.251*i,.453+.262*j,.734),(.022,.023,rnd(.48,.618)),D,tag='rod')
    for y in [.461,.733,1.005,1.277]:
        box((1.093,y,.633),(.74,.07,.097),E,tag='form')
    for z in [.24,.369]:
        for i in [-1,1]:box((1.091+i*.092,-.55,z),(.146,1.222,.125),E,tag='form')
    for y in [-.97,-.124]:box((1.091,y,.314),(.35,.052,.284),S)
    part=B
def rubble():
    global part
    part=U
    block(0,.009,0,.056,2.847,2.814,.06,E,.264,'scorch')
    # The uneven fracture radiates from an impact near the back of the apron.
    o=V((-.18,-.038,0))
    outside=[V((cx+x,cy+y,0)) for x,y in rect(1.996,2.008,.27)]
    edge=[]
    for a,b in zip(outside,outside[1:]+outside[:1]):
        edge+=[a]
        if (b-a).length>.5:edge.extend([a.lerp(b,.37),a.lerp(b,.747)])
    mids=[o.lerp(a,rnd(.46,.78)) for a in edge]
    core=[o.lerp(a,rnd(.198,.329)) for a in edge]
    def plate(points,z,tilt):
        p=sum(points,V())/len(points)
        b=[q.lerp(p,rnd(.023,.078)) for q in points]
        a=[v+Z*max(.074,z+(v-p).dot(tilt)+rnd(-.021,.021)) for v in b]
        bottom=[v+Z*.041 for v in b]
        solid(bottom,a,C,'break',base=False)
    for i in range(len(edge)):
        j=(i+1)%len(edge)
        plate([mids[i],edge[i],edge[j],mids[j]],rnd(.146,.308),V((rnd(-.26,.26),rnd(-.22,.22),0)))
        plate([core[i],mids[i],mids[j],core[j]],rnd(.106,.22),unit(mids[i]-o)*.355)
    for x,y in [(-1.202,.962),(.648,.976),(1.108,.904)]:
        block(x,y,.024,rnd(.212,.426),.286,.813,.093,C,.071,'break',False)
    for sign in [-1,1]:
        for j in range(3):
            y=.564+.295*j
            t=rnd(.101,.299)
            a,b=(0,t) if sign>0 else (1-t,1)
            vault(y,y+.303,.86,1.085,C,4,'break',a,b)
            for k in range(2):
                x,z=arc(.943+.066*k,b if sign>0 else a)
                bend([(x,y+.133*k+.049,z-.043),(x-sign*.075,y+.141*k+.05,z+.132),(x-sign*rnd(.047,.22),y+.177*k+.067,z+rnd(.144,.255))],.012,D,4,'rod',False)
    def wreck(x,y,z,r,tilt):
        mat=Matrix.Rotation(r,3,'Z')@Matrix.Rotation(tilt,3,'X')
        def piece(p,d,m):box(V((x,y,z))+mat@V(p),d,m,rot=mat,tag='burn')
        piece((0,0,0),(.64,.591,.084),S)
        for i in (-1,0,1):
            piece((.216*i,0,.055),(.048,.593,.044),S)
        for i in [-1,1]:
            piece((0,i*.201,.068),(.626,.043,.046),D)
    wreck(-.343,.623,.329,.47,.49)
    wreck(-.751,.359,.267,-.36,-.31)
    # Exhaust broken off its pedestal with its rim pointing forward.
    foot=V((1.048,.715,.416))
    axis=unit((-.19,-1,-.096))
    lathe(foot,axis,[(0,.221),(.134,.216),(.24,.177),(.801,.168),(.833,.206),(.977,.208,D),(.977,.157,D),(.782,.157,D)],S,12,'burn',(True,False))
    for t,r in [(.212,.197),(.484,.19),(.786,.184)]:
        pipe(foot+t*axis,foot+(t+.049)*axis,r,T,12,'burn')
    for j in range(56):
        if j<22:x,y=rnd(-1.01,.636),rnd(.519,1.272)
        elif j<38:x,y=rnd(.865,1.271),rnd(-1.15,.144)
        else:x,y=rnd(-.509,.143),rnd(-.369,.286)
        r=rnd(.063,.202)
        chip(x,y,(rnd(.083,.18) if j<22 else .065 if j<38 else rnd(.069,.146)),r,C if j%3 else E,'break')
    # Collapsed refuelling cradle and a sheared-off piece of shell.
    box((1.035,-.809,.117),(.427,.286,.194),C,.05,'break',rot=-.126)
    lathe((.867,-.981,.235),(.361,.901,.149),[(0,.189),(.073,.22),(.366,.19),(.362,.168,D),(.082,.161,D)],S,10,'burn',(True,False))
    for j in range(8):
        x,y=rnd(-.843,.439),rnd(-.926,.389)
        bend([(x,y,.123),(x+.109,y,.29),(x+rnd(.155,.32),y+rnd(.006,.109),rnd(.204,.526))],.009,D,4,'rod',False)
    part=B
# Atlas baker. Face charts use orthogonal projections in the model's coordinate
# system. Every face has its own texels. Large hero surfaces get a higher density.
SIZE=2048
PAD=3
def bvh(layers):
    vs=[];ps=[];mats=[]
    for k in layers:
        for q,m,_,_ in faces[k]:
            ps.append(list(range(len(vs),len(vs)+len(q))));vs.extend(q);mats.append(m)
    return BVHTree.FromPolygons(vs,ps),mats
def check_hinges():
    """Test the moving skins against each other and the fixed structure.
    The pins themselves sit between the two fixed mounting lugs.
    """
    stationary,_=bvh([B])
    for angle in range(0,91,2):
        moving=[]
        for leaf,sign in ((L,-1),(R,1)):
            center=V(origins[leaf])
            mat=Matrix.Rotation(radians(sign*angle),3,'Z')
            faces['Test']=[([center+mat@(pt-center) for pt in q],m,t,None)
                           for q,m,t,_ in faces[leaf] if t!='hinge']
            moving.append(bvh(['Test'])[0])
            del faces['Test']
            assert not moving[-1].overlap(stationary), (leaf,angle)
        assert not moving[0].overlap(moving[1]),angle
    report('Door leaf sweep clear from 0 to 90 degrees in 2 degree increments.')
def coverage(tree,ms):
    hit=team=0
    for j in range(420):
        for i in range(420):
            ind=tree.ray_cast(((i+.5)/140-1.5,(j+.5)/140-1.5,3),(0,0,-1))[2]
            if ind is not None:
                hit+=1;team+=ms[ind]==T
    return 100*team/hit
def charts():
    group=[]
    for k,parts in faces.items():
        for i,(q,m,tag,ns) in enumerate(parts):
            n=unit(sum(((p-q[0]).cross(q[(j+1)%len(q)]-q[0]) for j,p in enumerate(q)), V()))
            ref=q[0]
            edges=[p-q[j-1] for j,p in enumerate(q)]
            along=max(edges,key=lambda e:e.length_squared)
            v=unit(n.cross(along));u=v.cross(n)
            def ext(axis):return max(p.dot(axis) for p in q)-min(p.dot(axis) for p in q)
            if ext(v)<ext(u):u,v=v,-u
            x,y=min(p.dot(u) for p in q),min(p.dot(v) for p in q)
            w,h=ext(u),ext(v)
            assert w>1e-7 and h>1e-7,(k,i,tag,w,h,q)
            o=u*x+v*y+n*(sum(n.dot(p) for p in q)/len(q))
            # Weight tops, door skins and the usable pad surface. Keep space
            # for isolated small parts without starving the larger pours.
            f=.87 if k not in (F,U) else .62
            if m==D:f*=.69
            if n.z<-.3:f*=.28
            if tag=='apron' and n.z>.96:f=2.56
            if tag in ('armor','flue','tank','arch','soil','sock') and k not in (F,U):f=1.21
            if tag in ('foot','scorch') or (k==B and abs(n.z)>.99 and o.z<.38):f*=.62
            if k==U and tag=='break' and n.z>.67:f=.84
            if k in [L,R] and n.y<-.75:f=1.42
            group.append((f*w,f*h,k,i,n,o,u*w,v*h))
    # Best-fit decreasing shelf placement with an explicit gutter.
    def pack(scale):
        dims=[(max(2,round(s[0]*scale))+2*PAD+1,max(2,round(s[1]*scale))+2*PAD+1) for s in group]
        order=sorted(range(len(group)),key=lambda i:(-dims[i][1],-dims[i][0]))
        rows=[];height=0;rects=[None]*len(dims)
        for i in order:
            w,h=dims[i];a=bisect.bisect_left(rows,(w,-1))
            if a==len(rows):
                l,y=SIZE,height;height+=h
                if height>SIZE or w>SIZE:return None
            else:l,y=rows.pop(a)
            rects[i]=(SIZE-l+PAD,y+PAD,w-PAD*2,h-PAD*2)
            bisect.insort(rows,(l-w,y))
        return rects
    lo,hi=1,512
    while hi-lo>1:
        mid=(hi+lo)//2
        if pack(mid):lo=mid
        else:hi=mid
    rects=pack(lo)
    report('Atlas',len(group),'charts, base resolution',lo,'px per tile.')
    uvs={k:[None]*len(parts) for k,parts in faces.items()}
    for (x,y,w,h),(_,_,k,i,n,o,a,b) in zip(rects,group):
        uvs[k][i]=[((x+.5+(p-o).dot(a)/a.length_squared*(w-1))/SIZE,(y+.5+(p-o).dot(b)/b.length_squared*(h-1))/SIZE) for p in faces[k][i][0]]
    return group,rects,uvs
# Fracture paths in casting space. The index keeps a pixel query local.
def fissures():
    r=random.Random(8265)
    index=defaultdict(list)
    def segment(a,b,weight):
        x,y=a;dx=b[0]-x;dy=b[1]-y
        h=dx*dx+dy*dy
        if h<1e-10:return
        for j in range(floor((min(x,b[0])-.012)*20),floor((max(x,b[0])+.012)*20)+1):
            for k in range(floor((min(y,b[1])-.012)*20),floor((max(y,b[1])+.012)*20)+1):
                index[j,k].append((x,y,dx,dy,1/h,weight))
    def split(a,b,n,w):
        if n:
            dx,dy=b[0]-a[0],b[1]-a[1]; t=r.uniform(-.22,.22)
            mid=((a[0]+b[0])/2+dy*t,(a[1]+b[1])/2-dx*t)
            split(a,mid,n-1,w);split(mid,b,n-1,w*.95)
            if n==3 and r.random()<.78:
                split(mid,(mid[0]-dy*.54,mid[1]+dx*.54),3,w*.53)
        else:segment(a,b,w)
    for a,b in [((-.89,-.7),(-.39,-.39)),((.662,-.971),(.363,-.266)),((.964,.209),(.521,-.015)),((-.339,.96),(-.419,.382)),((-.933,.503),(-.692,.252)),((-.24,-.29),(-.161,-.377)),((.929,-.54),(.764,-.414))]:
        split(a,b,6,1)
    return index
cracks=fissures()
def crack(x,y):
    val=0
    for a,b,dx,dy,inv,w in cracks.get((floor(x*20),floor(y*20)),()):
        u=x-a;v=y-b;t=cl((u*dx+v*dy)*inv)
        d=hypot(u-t*dx,v-t*dy)
        if d<.009:val=max(val,w*(cl(1-d*296)*.33+cl(1-d*112)*.11))
    return val
def wearpad(x,y,a,b,c):
    # Fine construction joints, tie pits, flaking aggregate and meandering cracks.
    x-=cx;y-=cy
    s=x+.0013*c;t=y+.0013*b
    dx=abs((s+.019+.317)%.634-.317)
    dy=abs((t+.008+.314)%.628-.314)
    d=min(dx,dy)
    val=1-cl(1-d*265)*(.18+.08*a)-cl(1-d*63)*.046
    val+=.012*((int((s+.019)//.634)+2*int((t+.008)//.628))%4-1.5)
    if dx<.06 and dy<.064:
        val-=.23*cl(1-hypot(dx-.038,dy-.042)*132)
    val-=crack(x,y)*(.94+c*.46)
    # Paired interrupted tyre traces. Never form a paint-like perimeter line.
    for side in [-1,1]:
        lateral=abs(x-side*.28+.11*y+.078*y*y+a*.003)
        fade=cl(1-abs(y-.083)*1.53+b*.34)
        val-=fade*cl((.045-lateral)*38)*(.196+.093*c+.057*sin(lateral*477))
        val-=.104*cl((.019-abs(lateral-.064))*63)*fade
    if y<.13:
        r=hypot(x+.572,y-.113)
        fade=cl((-y+.12)*2.45)*cl(1.24-abs(x)*1.55+c*.22)
        for radius in (.558,1.022):
            tr=abs(r-radius)
            val-=fade*cl((.036-tr)*48)*(.137+.047*cos(tr*590)+b*.08)
    val-=cl(.7-hypot(x+.081,y-.035)*2+a*.29+b*.45)*.17
    return val
def basecoat(k,m,tag,n):
    rgb=swatches[m]
    if tag=='canvas':rgb=(164,142,100)
    if tag=='sock':rgb=(184,105,55)
    if tag=='lining':rgb=(116,62,36)
    if tag=='form':rgb=(151,115,78)
    if tag=='green':rgb=(135,130,118)
    if tag=='rubber':rgb=(31,30,26)
    if tag=='rod':rgb=(86,57,38)
    if tag=='bore':rgb=(9,8,7)
    if tag=='smut':rgb=(42,39,33)
    if tag=='armor':rgb=(90,96,70)
    if tag=='runway' and m==G:rgb=(245,198,109)
    return rgb
def grain(x,y,z,f):
    return noise.noise((x*f,y*f,z*f),noise_basis='PERLIN_NEW')
def saw(x,w):return abs((x+w*.5)%w-w*.5)
def surface(k,m,tag,nz,rgb,x,y,z,edge,ao):
    # All tint calculations use display-referred byte values. The final image
    # is tagged sRGB. Roughness and metalness stay in linear data space.
    R0,G0,B0=rgb
    a=grain(x+1.22,y,z,5.1)
    b=grain(x,y-1.4,z,20.3)
    c=grain(x+.752,y,z,63.7)
    d=grain(x,y,z+1.73,177)
    t=1.+.115*a+.109*b+.096*c+.106*d
    rust=dust=0.
    rough=.813
    if m==C:
        rough=.862
        t+=.06*c+.057*d
        t-=.34*cl((-.435-d-.22*b)*5)
        # Exposed cast edges: sand erosion and localised shallow spalls.
        t-=cl(1-edge*78)*cl(.45+.7*c+d)*.264
        if tag=='apron' and nz>.98:
            t*=wearpad(x,y,a,b,c)
            q=hypot(x-cx,y-cy)
            dust=.195*cl(3.2*(q-.57)+b*.5)
        elif tag=='arch':
            theta=atan2((z-.355)/.905,x-cx)
            dist=min(saw(theta+.0015*d,pi/11),saw(y,.296) if nz>.23 else .025)
            t-=cl(1-dist*135)*.252
            t-=cl(.55-z*.43+.2*b)*.1
            if y<.521:
                u=hypot(x-cx,(z-.355)/.905)
                t-=.21*cl(1-abs(u-1.095)*16)
                drip=cl(1-abs(saw(theta,pi/11)-pi/22)*39)*cl((1.02-u)*15)
                rust+=drip*.48
        elif tag=='break':
            t-=.38*cl(1-edge*17)*(.66+.55*b)
            t-=crack(x*.84,y*.84)
        if nz<.77:
            horizontal=x+y*.927
            dist=saw(z+.0013*b,.157)
            t-=.163*cl(1-177*dist)
            t-=.149*cl(1-179*saw(horizontal+.006*a,.347))
            t+=.018*sin(124*z+b)
            dust=.55*cl(1-z*3+b*.28)
            t-=.082*(1-cl(z*2.2))
        elif tag!='apron':
            t-=.113*cl(1-158*min(saw(x,.454),saw(y,.316)))
    elif m==E:
        rough=.897
        if tag in ('sock','lining'):
            t+=.062*sin(x*109+3*a)
        elif tag=='form':
            t+=.176*noise.noise((x*43,y*5,z*51))
        elif tag=='canvas':
            t+=.08*sin(177*z+c*2)
        else:
            t+=.121*b+.121*c+.14*d
            t-=cl((c+.25*a-.48)*6)*.244
    elif m==S or m==T:
        # Oxidised edges, no bare bright metal. Drips trace back to fasteners.
        t+=.063*nz
        t-=cl(1-edge*108)*(.115+.099*c+.078*d)
        t-=.232*cl((b*.47+c*.53+d-.448)*4.1)
        if m==S:
            rust=cl((.73*c+b+.6*d-.613)*2.2)*.49
            dust=.26*cl(.94-z*2.71+b*.34)
            if k in (L,R):
                for pos in [.392,.694,.786,.756,.079]:
                    drip=abs(abs(x-cx)-pos+.007*b+.003*d)
                    if drip<.036:
                        rust+=cl(1-drip*42)*cl(1-((.743-z)%.22)/.187)*.79
            if tag=='tank':
                rust+=cl(1-abs(saw(y+.1,.585)-.066)*41)*cl(.762-z)
        if tag=='flue':
            t*=1-.691*cl((z-1.491)*4.21+b*.23+d*.124)
            t*=1-.21*cl(1-abs(z-1.413)*15)
        if tag=='smut':t*=.69
    elif m==D:
        rough=.784
        if tag=='flue':t*=.37
    else:
        rough=.48;t=1+.06*a
    if m in (C,S,T) and abs(nz)<.81:
        # Wind-driven streaks: long vertically, narrow across the casting.
        streak=noise.noise((43*x,43*y,3.8*z))
        streak2=noise.noise((92*x,92*y,6.72*z))
        t-=.257*cl(.23+1.44*streak+.68*streak2+.38*b+.22*d)
    if k==U:
        q=hypot(x+.11,y-.074)
        factor=cl(1.237-q*.81+.38*b+.24*a+.23*c)
        if tag=='scorch':
            t*=1-.87*factor
        else:
            t*=.868-.567*factor
            t*=1-.28*cl((y-.39)+.41*c)
    if tag=='bore':t=.54
    if m==T:t*=.93
    dust=cl(dust);rust=cl(rust)
    t*=1-.51*ao
    r=(R0*(1-dust)+169*dust+rust*39)*t
    g=(G0*(1-dust)+137*dust-rust*25)*t
    b0=(B0*(1-dust)+94*dust-rust*28)*t
    return r,g,b0,cl(rough-.064*a+.049*c+.029*ao,.42,.956)
def occlusion(tree,n,o,a,b,w,h):
    # Cosine-weighted short-range visibility. Each state uses its own BVH.
    u,v=basis(n)
    rays=[sqrt((i+.5)/12)* (u*cos(i*2.4)+v*sin(i*2.4))+n*sqrt(1-(i+.5)/12) for i in range(12)]
    nx,ny=(w+3)//5,(h+3)//5
    grid=[]
    for j in range(ny+1):
        row=[]
        for i in range(nx+1):
            p=o+n*.0025+a*(i/nx)+b*(j/ny)
            value=0
            for ray in rays:
                dist=tree.ray_cast(p,ray,.197)[3]
                if dist is not None:value+=1-dist*4.7
            row.append(value/12)
        grid.append(row)
    return grid,nx,ny
def pngfile(path,pixels,res):
    import zlib
    def chunk(typ,buf):
        return struct.pack('>I',len(buf))+typ+buf+struct.pack('>I',zlib.crc32(typ+buf))
    lines=b''.join(b'\0'+pixels[i*res*3:(i+1)*res*3] for i in reversed(range(res)))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',res,res,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(lines,2))+chunk(b'IEND',b''))
def byte(x):return 0 if x<0 else (255 if x>255 else int(x+.5))
def bake():
    group,rects,uvs=charts()
    finished,ms=bvh((B,L,R,W))
    report('Visible TeamColor percent',coverage(finished,ms))
    trees={F:bvh((F,))[0],U:bvh((U,))[0]}
    pixels=bytearray([67,64,54])*(SIZE*SIZE)
    rough=bytearray([255,215,12])*(SIZE*SIZE//4)
    for idx,((sx,sy,w,h),(_,_,k,i,n,o,a,b)) in enumerate(zip(rects,group)):
        if idx%800==0:report('Baking chart',idx,'/',len(group))
        q,m,tag,_=faces[k][i]
        grid,nx,ny=occlusion(trees.get(k,finished),n,o,a,b,w,h)
        rgb=basecoat(k,m,tag,n)
        metal={S:23,T:31,D:36}.get(m,0)
        # Edge distance in face space for controlled edge erosion.
        pitch=a.length/(w-1);step=b.length/(h-1)
        uv=uvs[k][i]
        contour=[]
        if len(uv)!=4 and m in (C,S,T):
            for j,(x1,y1) in enumerate(uv):
                x2,y2=uv[j-1]
                xx=(x2-x1)*pitch;yy=(y2-y1)*step
                length=hypot(xx,yy) or 1
                contour.append((yy/length*pitch,-xx/length*step,(xx*(y1*SIZE-sy-.5)*step-yy*(x1*SIZE-sx-.5)*pitch)/length))
        for y in range(h):
            fy=y*ny/(h-1);iy=min(int(fy),ny-1);fy-=iy
            line=[v+(grid[iy+1][j]-v)*fy for j,v in enumerate(grid[iy])]
            p=o+b*(y/(h-1))
            edge_y=min(y,h-1-y)*step
            for x in range(w):
                fx=x*nx/(w-1);ix=min(int(fx),nx-1);fx-=ix
                ao=line[ix]+(line[ix+1]-line[ix])*fx
                edge=min(edge_y,min(x,w-1-x)*pitch)
                if contour:
                    edge=min(edge,min(abs(u*x+v*y+t) for u,v,t in contour))
                world=p+a*(x/(w-1))
                r,g,b1,rgh=surface(k,m,tag,n.z,rgb,*world,edge,ao)
                dest=((y+sy)*SIZE+x+sx)*3
                pixels[dest]=byte(r);pixels[dest+1]=byte(g);pixels[dest+2]=byte(b1)
                if (x+sx)%2==0 and (y+sy)%2==0:
                    ofs=((y+sy)//2*(SIZE//2)+(x+sx)//2)*3
                    rough[ofs+1]=byte(255*rgh);rough[ofs+2]=metal
        # Duplicate boundary texels in the gutter, including corners.
        for buf,sz,lx,ly,rx,ry,d in [(pixels,SIZE,sx,sy,sx+w-1,sy+h-1,PAD),
                (rough,SIZE//2,(sx+1)//2,(sy+1)//2,(sx+w-1)//2,(sy+h-1)//2,1)]:
            for jj in range(ly,ry+1):
                x0=(jj*sz+lx)*3;x1=(jj*sz+rx)*3
                buf[x0-3*d:x0]=buf[x0:x0+3]*d
                buf[x1+3:x1+3+3*d]=buf[x1:x1+3]*d
            for jj in range(1,d+1):
                for iy,sgn in ((ly,-1),(ry,1)):
                    start=(iy*sz+lx-d)*3;end=(iy*sz+rx+d+1)*3
                    off=sgn*jj*sz*3
                    buf[start+off:end+off]=buf[start:end]
    pngfile(BASE/'.albedo.png',pixels,SIZE)
    pngfile(BASE/'.finish.png',rough,SIZE//2)
    report('Finished baking')
    return uvs
def read_images():
    images=[]
    for file,name in [('.albedo.png','RotorPad_Color'),('.finish.png','RotorPad_RoughMetal')]:
        img=bpy.data.images.load(str(BASE/file));img.name=name
        if file=='.finish.png':img.colorspace_settings.name='Non-Color'
        img.pack()
        images.append(img)
    return images
def coalesce_textures():
    # Blender may emit a sampler reference per material. Share both the
    # encoded JPEGs and the identical glTF texture objects across all slots.
    raw=GLB.read_bytes()
    end=20+struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:end])
    new=[]
    remap=[]
    for entry in doc['textures']:
        if entry not in new:new.append(entry)
        remap.append(new.index(entry))
    doc['textures']=new
    for mat in doc['materials']:
        pbr=mat['pbrMetallicRoughness']
        for name in ('baseColorTexture','metallicRoughnessTexture'):
            pbr[name]['index']=remap[pbr[name]['index']]
    for img in doc['images']:
        img['name']='RotorPad_Color' if 'albedo' in img['name'] else 'RotorPad_RoughMetal'
    packed=json.dumps(doc,separators=(',',':')).encode()
    packed+=b' '*(-len(packed)%4)
    body=struct.pack('<I4s',len(packed),b'JSON')+packed+raw[end:]
    GLB.write_bytes(raw[:8]+struct.pack('<I',len(body)+12)+body)
def export():
    bpy.context.view_layer.update()
    status=bpy.ops.export_scene.gltf(
        filepath=str(GLB),export_format='GLB',export_yup=True,export_apply=True,
        export_materials='EXPORT',export_image_format='JPEG',export_jpeg_quality=85,
        export_image_quality=85,export_animations=False,export_cameras=False,
        export_lights=False,export_texcoords=True,export_normals=True,
        export_skins=False,export_morph=False,export_extras=False)
    assert 'FINISHED' in status
    coalesce_textures()
    report('Wrote',GLB.name,GLB.stat().st_size,'bytes')
def scenegeometry(objs):
    for ob in objs:
        if ob.type=='MESH':
            yield from (ob.matrix_world @ pt.co for pt in ob.data.vertices)
def bounds(objs):
    points=list(scenegeometry(objs))
    return tuple(round(v(p[i] for p in points),6) for v in (min,max) for i in range(3))
def coords(p):
    return '('+', '.join('0' if abs(x)<1e-6 else '%g'%x for x in p)+')'
def in_game(v):return (v[0],v[2],-v[1])
def reimport():
    reset()
    payload=GLB.read_bytes()
    length=struct.unpack_from('<I',payload,12)[0]
    doc=json.loads(payload[20:20+length])
    report('GLB images',doc.get('images'))
    assert len(doc['textures'])==2
    assert 'animations' not in doc and 'cameras' not in doc
    assert not any('light' in k.lower() for k in doc.get('extensionsUsed',[]))
    assert len(doc['images'])==2 and all(a['mimeType']=='image/jpeg' for a in doc['images'])
    assert len(payload)<5000000
    bpy.ops.import_scene.gltf(filepath=str(GLB),merge_vertices=False)
    bpy.context.view_layer.update()
    objects={o.name:o for o in bpy.context.scene.objects}
    materials=set()
    rows=[];triangles={}
    for name,ob in objects.items():
        parent=ob.parent.name if ob.parent else None
        world=ob.matrix_world.translation
        tris=0
        if ob.type=='MESH':
            assert len(ob.data.uv_layers)==1
            tris=len(ob.data.loop_triangles)
            materials.update(m.name for m in ob.data.materials)
        triangles[name]=tris
        report(name, 'parent',parent,'tris',tris,'Blender pivot',coords(world),'glTF pivot',coords(in_game(world)))
        assert parent==parents[name] and (world-V(origins[name])).length<1e-5
        assert (ob.matrix_world.to_3x3()@(-Y)+Y).length<.00001
    assert set(objects)==set(parents)
    for name in origins:
        ob=objects[name]
        p=ob.matrix_world.translation
        rows.append('| `%s` | %s | %s | %s | %s |'%(name,('`'+parents[name]+'`') if parents[name] else '—',f'{triangles[name]:,}',coords(p),coords(in_game(p))))
    total=sum(triangles.values())
    finished=[o for name,o in objects.items() if name not in (U,F)]
    report('Total triangles',total,'finished',total-triangles[U]-triangles[F])
    report('File size',len(payload),'bytes')
    report('Materials',sorted(materials))
    report('Texture sizes',[(im.name,tuple(im.size)) for im in bpy.data.images if im.type=='IMAGE'])
    report('All bounds',bounds(objects.values()),'finished bounds',bounds(finished))
    report('Scaffold bounds',bounds([objects[F]]),'Rubble bounds',bounds([objects[U]]))
    assert 8000<=total<=16000
    assert materials==set(swatches)
    assert bounds(objects.values())==bounds(finished)==(-1.5,-1.5,0,1.5,1.5,1.815)
    assert sorted(tuple(im.size) for im in bpy.data.images if im.type=='IMAGE')==[(1024,1024),(2048,2048)]
    # Measure exposed area on the imported, triangulated result.
    for ob in finished:
        if ob.type!='MESH':continue
        for tri in ob.data.loop_triangles:
            pts=[ob.matrix_world@ob.data.vertices[j].co for j in tri.vertices]
            faces['Imported'].append((pts,ob.data.materials[tri.material_index].name,'',None))
    percent=coverage(*bvh(['Imported']))
    report('Exposed TeamColor %.2f%%'%percent)
    assert 8<=percent<=12
    notes=f"""# Soviet Rotor Pad

Verified by importing `rotor-pad.glb` in a fresh Blender {bpy.app.version_string} process. The file contains **{total:,} triangles** across all states and weighs **{len(payload):,} bytes** ({len(payload)/1e6:.3f} MB).

The finished building uses {total-triangles[F]-triangles[U]:,} triangles. Its bounds and the combined bounds are identical. In Blender, the minimum is (−1.5, −1.5, 0) and the maximum is (1.5, 1.5, 1.815). One unit equals one tile. The pad surface is 0.39 high. The stack lip is 1.815 high.

## Scene graph

All positions in this table are **world coordinates**. Blender uses Z up with the front along −Y. The exported GLB uses Y up with the front along +Z. Every node has identity rotation and unit scale at rest.

| Node | Parent | Triangles | Blender origin | glTF origin |
| --- | --- | ---: | --- | --- |
{chr(10).join(rows)}

Show one root child at a time. Use `Building` with its descendants for normal play. Replace that subtree with `Scaffold` during construction or `Rubble` after destruction. The file includes all three states at the same location. A viewer that displays every node will show overlapping geometry.

The closed leaves rotate independently around their vertical hinges. `Door` groups them at the left hinge. To open, rotate `Door.Left` toward −90° and `Door.Right` toward +90° about their local up axes. The build checks clearance of the door skins and fittings in 2° steps, excluding the hinge pins that touch the mounts. `Windsock` pivots on the mast axis at the swivel. `Pad1` is on the landing surface and `Smoke` is at the centre of the open rim.

## Materials and UVs

The six materials are `Concrete`, `Steel`, `Dark`, `Earth`, `Glass` and `TeamColor`. The tintable neutral steel covers **{percent:.2f}%** of the finished top silhouette, measured with a 420 × 420 vertical ray grid. Only the first surface hit counts. It includes the apron shoes, arch hoops, tank straps, hinge plates and stack bands.

All states use one UV set and two embedded JPEGs at quality 85. The 2048 × 2048 sRGB base colour includes cast joints, cracks, dust, stains, tyre wear, corrosion, soot and short-range occlusion. The 1024 × 1024 linear texture packs roughness in green and metalness in blue. The procedural baker allocates independent charts with extra resolution on the landing surface and door skins.

## Rebuild and checks

Run `/opt/homebrew/bin/blender -b --factory-startup --python build.py` from this folder. The script builds and exports the asset, starts a fresh Blender process for import checks and renders both previews from the imported model. To run the import checks alone, append `-- --verify` to the command.

The preview sun, camera and desert floor are render-only. The asset has no animation, visibility logic or smoke effect. State selection, motion, tint and particles belong to the game. Both texture bakes succeeded. No requested deliverable was omitted.
"""
    (BASE/'NOTES.md').write_text(notes)
    return objects

# RUN
if '--verify' in sys.argv or '--review' in sys.argv:
    obs=reimport()
    if '--review' in sys.argv:
        preview(obs,quick='--quick' in sys.argv)
        preview(obs,states=True,quick='--quick' in sys.argv)
else:
    for step in (rectfoundation,pad,hangar,windsock,generator,tank,scaffold,rubble):
        step()
    report('Source triangles',count())
    check_hinges()
    uvs=bake()
    objectify(materials(*read_images()),uvs)
    export()
    for name in ('.albedo.png','.finish.png'):
        (BASE/name).unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(BASE/'build.py'),'--','--review'],check=True,cwd=BASE)
    report('Verified and rendered')
