"""Paris, Place de l'Etoile. Build with Blender 5.3.1 in background mode.

All positions are in tiles. Façade coordinates are distance along a face,
distance outward from the origin, and elevation. The atlas is baked directly
in texture space, using the same measurements as the masonry.
"""
import sys
import math
import struct
import json
import random
import subprocess
from pathlib import Path
from array import array
from math import pi, sin, cos, atan2, floor, hypot
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
GLB = HERE / 'arc_de_triomphe.glb'
NOTES = HERE / 'NOTES.md'
TEX = HERE / '.arc-bake.jpg'
N = 2048
X, Y, R, S = 1.56, .747, .51, .278
H, HS = 1.638, 1.065
AXES = ((1,0),(0,1),(-1,0),(0,-1))
UP = (0,0,1)
DOWN = (0,0,-1)
SEED = 180636

def xyz(k, u, d, z):
    a,b = AXES[k%4]
    return (a*u+b*d, b*u-a*d, z)

def local(p,k):
    a,b = AXES[k%4]
    x,y,z = p
    return x*a+y*b, x*b-y*a, z

def out(k):
    return xyz(k,0,1,0)

def mod_depth(k):
    return X if k%2 else Y

def half(k):
    return Y if k%2 else X

def clamp(x, lo=0., hi=1.):
    return lo if x<lo else hi if x>hi else x

def mix(a,b,w):
    return a+(b-a)*w

# Each chart has a gutter, measured here in pixels. Repeated stone trim,
# cast iron and the plain shields instance small parts of the same UV sheet.
WALL_C = (336,1520,1008,1872)
def wall(k):
    def project(p):
        u,d,z = local(p,k)
        return WALL_C[k]+u*189, 10+z*190
    return project

def deck(p):
    return 1536+293*p[0],960+287*p[1]

def road(p):
    return 512+p[0]*201,1216+p[1]*201

def trim(p):
    return 336+p[0]*189,1888+p[1]*171

def inner(s):
    return lambda p: (1580+312*(s==1)-p[1]*s*181,1225+228*p[2])

def cross(s,t):
    return lambda p: (1544+256*(t==1)+(abs(p[0])-.51)*214,1637+p[2]*141)

def vault(p):
    return (1224+p[1]*237,1228+(atan2(p[2]-H,p[0])% (2*pi) if p[2]>H+1e-6 else (pi if p[0]<0 else 0))*120)

def side_vault(p):
    angle = atan2(max(0.,p[2]-HS),p[1])
    return (1032+(p[0]>0)*256+(abs(p[0])-R)*226,1640+angle*61)

def chip(p):
    x,y,z=p
    return (768+((abs(x)-1.29)*.8-(abs(y)-.52)*.6)*135,1880+(z-3.12)*200)

class Part:
    def __init__(self,name,mat):
        self.name,self.mat = name,mat
        self.verts,self.faces,self.uv,self.lookup = [],[],[],{}
        self.tris = 0

    def vertex(self,p):
        p = tuple(round(a,7) for a in p)
        if p not in self.lookup:
            self.lookup[p] = len(self.verts)
            self.verts.append(p)
        return self.lookup[p]

    def face(self,pts,uv,normal=None):
        ind = [self.vertex(v) for v in pts]
        coords = [uv(p) for p in pts] if callable(uv) else list(uv)
        # Elide coincident corners at the tips of chips and mouldings.
        ids = [i for i in range(len(ind)) if ind[i]!=ind[i-1]]
        if len(ids)<3: return
        ind,coords = [ind[i] for i in ids],[coords[i] for i in ids]
        if normal is not None:
            vec = Vector((0,0,0))
            for j,i in enumerate(ind):
                vec += Vector(self.verts[ind[j-1]]).cross(Vector(self.verts[i]))
            if vec.dot(Vector(normal))<0:
                ind.reverse()
                coords.reverse()
        self.faces.append(ind)
        self.uv.extend((u/N,v/N) for u,v in coords)
        self.tris += len(ind)-2

    def build(self,parent,materials):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts,[],self.faces)
        mesh.update()
        uv = mesh.uv_layers.new(name='Atlas')
        uv.data.foreach_set('uv',array('f',(n for p in self.uv for n in p)))
        mesh.materials.append(materials[self.mat])
        ob = bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(ob)
        ob.parent = parent
        print(self.name,self.tris,'triangles',flush=True)

def rect(x0,x1,y0,y1,z):
    return [(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)]

def pier_uv(p,k):
    x,y,z=p
    if k%2 and abs(x)<1: return inner(1 if x>0 else -1)(p)
    if not k%2 and abs(y)<.46: return cross(1 if x>0 else -1,1 if y>0 else -1)(p)
    return wall(k)(p)

def pier_foot(s,t):
    # Separate footings, leaving the two passages open down to the paving.
    prof = [(.03,.070),(.105,.070),(.124,.052),(.237,.052),(.262,.018),(.282,.018),(.29,0)]
    last = None
    for z,r in prof:
        xs=sorted((s*(R-r*.64),s*(X+r)))
        ys=sorted((t*(S-r*.48),t*(Y+r)))
        ring = rect(*xs,*ys,z)
        if last:
            for k in range(4):
                j=(k+1)%4
                arch.face([last[k],last[j],ring[j],ring[k]],lambda p:pier_uv(p,k))
        last=ring
    for z0,z1,r0,r1 in ((1.545,1.566,.001,.023),(1.566,1.63,.023,.023),(1.63,1.65,.035,.035)):
        def step(z,r):
            return rect(*sorted((s*(R-r),s*(X+r))),*sorted((t*.27,t*(Y+r))),z)
        a,b=step(z0,r0),step(z1,r1)
        for k in range(4):
            j=(k+1)%4
            if k%2 or abs(a[k][1])>.4:
                arch.face([a[k],a[j],b[j],b[k]],lambda p:pier_uv(p,k))
        if z1==1.65:
            arch.face(a,trim,DOWN)
            arch.face(b,trim,UP)

def quad(k,lo,hi,d,z0,z1,uv,part=None):
    (part or arch).face([xyz(k,u,d,z) for u,z in [(lo,z0),(hi,z0),(hi,z1),(lo,z1)]],uv,out(k))

def core():
    for s in (-1,1):
        for t in (-1,1):
            pier_foot(s,t)
            k=0 if t<0 else 2
            a,b=sorted((s*R*(-t),s*X*(-t)))
            quad(k,a,b,Y,.29,2.433,wall(k))
            k=2 if t<0 else 0
            a,b=sorted((s*R*t,s*X*t))
            quad(k,a,b,S,.29,HS,cross(s,t))
            for d,k,z,uv in ((X,1 if s>0 else 3,2.433,None),
                             (-R,3 if s>0 else 1,H,inner(s))):
                a,b=sorted((t*S*(1 if k==1 else -1),t*Y*(1 if k==1 else -1)))
                quad(k,a,b,d,.29,z,uv or wall(k))
        # Small arch, extruded along X until it reaches the main opening.
        for i in range(16):
            a,b=[pi*j/16 for j in (i,i+1)]
            def point(x,th):
                return (x*s,S*cos(th),HS+S*sin(th))
            for x,k,h,uv in ((X,1 if s>0 else 3,2.433,None),
                             (R,3 if s>0 else 1,H,inner(s))):
                p,q=point(x,a),point(x,b)
                arch.face([p,q,(*q[:2],h),(*p[:2],h)],uv or wall(k),out(k))
            arch.face([point(R,a),point(X,a),point(X,b),point(R,b)],side_vault,(0,-cos(a),-sin(a)))
        # String course above the small passage, on both sides of each pier.
        for k,d in ((1 if s>0 else 3,X),(3 if s>0 else 1,-R)):
            uv=inner(s) if d<0 else wall(k)
            mould(k,-.274,.274,d,[(1.545,0),(1.566,.023),(1.63,.023),(1.63,.035),(1.65,.035),(1.65,0)],uv)
    # Grand barrel. The spandrels continue to the base of the frieze.
    for i in range(28):
        a,b=[pi*j/28 for j in (i,i+1)]
        def point(y,th):
            return (R*cos(th),y,H+R*sin(th))
        for y,k in ((-Y,0),(Y,2)):
            p,q=point(y,a),point(y,b)
            arch.face([p,q,(*q[:2],2.433),(*p[:2],2.433)],wall(k),out(k))
        arch.face([point(-Y,a),point(Y,a),point(Y,b),point(-Y,b)],vault,(-cos(a),0,-sin(a)))

def mould(k,u0,u1,d,profile,tex=None,part=None):
    part = part or arch
    for (h,r),(z,q) in zip(profile,profile[1:]):
        p=[xyz(k,u0,d+r,h),xyz(k,u1,d+r,h),xyz(k,u1,d+q,z),xyz(k,u0,d+q,z)]
        part.face(p, (tex or wall(k)) if z!=h else trim)

def archivolt(k,d,r,h,steps,profile,tex):
    # Sweep a stepped section around a true semicircle.
    for i in range(steps):
        a,b = pi*i/steps,pi*(i+1)/steps
        for (ra,da),(rb,db) in zip(profile,profile[1:]):
            pts=[xyz(k,(r+dr)*cos(th),d+dd,h+(r+dr)*sin(th))
                 for dr,dd,th in ((ra,da,a),(rb,db,a),(rb,db,b),(ra,da,b))]
            if ra==rb:
                uv=[(336+127*(th-pi/2),1815+dd*260) for th,dd in [(a,da),(a,db),(b,db),(b,da)]]
            else: uv=tex
            arch.face(pts,uv)

def arches():
    for k in range(4):
        r,h,n=(S,HS,16) if k%2 else (R,H,28)
        f=.62 if k%2 else 1.
        profile=[(0,-.003),(0,.034),(.018,.044),(.033,.028),(.103,.028),(.114,.052),(.14,.052),(.146,-.002)]
        archivolt(k,mod_depth(k),r,h,n,[(a*f,b*f) for a,b in profile],wall(k))
        if k%2:
            for t in [-1,1]:
                a,b=sorted((t*S,t*(Y+.006)))
                mould(k,a,b,X,[(HS-.065,0),(HS-.035,.03),(HS,.03),(HS,0)])
            s=1 if k==1 else -1
            for t in [-1,1]:
                a,b=sorted((R,X))
                # Impost of the transverse vault
                kk=0 if t>0 else 2
                a,b=sorted([s*t*a,s*t*b])
                mould(kk,a,b,-S,[(HS-.054,0),(HS-.033,.019),(HS,.019),(HS,0)],cross(s,t))
        # A flush, uninscribed wedge at the crown.
        w=.069*f
        block(k,mod_depth(k),0,h+r+.073*f,w*2,.164*f,.067*f,.012*f,wall(k),arch,taper=.64)
    for k,d,r,h,n in [(0,d,R,H,28) for d in (-.676,-.225,.225,.676)]+[(1,d,S,HS,16) for d in (-1.035,1.035)]:
        # The web of each rib is on the intrados.
        t=.02 if k==0 else .014
        prof=[(.001,-t),(-t*.82,-t),(-t*.82,t),(.001,t)]
        archivolt(k,d,r,h,n,prof,lambda p: (336+335*local(p,k)[0],1790+390*(p[2]-h)))

def block(k,d,u,z,w,h,depth,bev,uv,part=None,taper=1.):
    """Projecting rectilinear relief or ashlar with a stone bevel."""
    part=part or deco
    def ring(v,e):
        return [xyz(k,u+sx*(w*.5-e)*(taper if sz<0 else 1),d+v,z+sz*(h*.5-e))
                for sx,sz in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    back,front=ring(-.002,0),ring(depth,bev)
    edge=ring(depth-bev,0) if bev else front
    for i in range(4):
        j=(i+1)%4
        def sides(p):
            a,l,b = local(p,k)
            return (336+a*170,1820+(l-d)*400) if i%2==0 else (290+(l-d)*400,1742+79*b)
        part.face([back[i],back[j],edge[j],edge[i]],sides)
        if bev:
            part.face([edge[i],edge[j],front[j],front[i]],uv)
    part.face(front,uv)

# Jagged clipped footprints. At a fracture, points on the two adjacent
# fascias break inwards at different rates on every vertical course.
def corners(x,y,z,damage):
    pts = []
    for k,(a,b) in enumerate(((-1,-1),(1,-1),(1,1),(-1,1))):
        l=damage[k]
        if l==0:
            pts.append([(a*x,b*y,z)])
            continue
        q=sin(z*113+2*k)
        f=.69+.09*k
        line=[(1,0),(.71+.08*q,.42-.13*q),(.39-.09*q,.53+.17*q),(.23+.09*q,.86), (0,1)]
        if k%2==0: line.reverse()
        pts.append([(a*(x-l*i),b*(y-l*j*f),z) for i,j in line])
    return pts

def cornice():
    # Sections run from the frieze bed through to the roof walk.
    profile = [
      (2.433,0,0,0,0),(2.445,.031,0,0,0),(2.475,.031,0,0,0),
      (2.485,.011,0,0,0),(2.604,.011,.052,.085,.035),
      (2.618,.045,.082,.15,.068),(2.665,.045,.107,.21,.09),
      (2.675,.075,.13,.26,.14),(2.702,.075,.12,.27,.15),
      (2.73,.116,.19,.34,.22),(2.781,.116,.185,.39,.24),
      (2.795,.068,.105,.315,.16),(2.819,.068,.085,.283,.128),
      (2.831,-.008,0,.207,.046),(2.902,-.008,0,.155,0),
      (2.923,.022,0,.166,0),(2.956,.022,0,.128,0),
      (2.967,-.021,0,.067,0),(3.084,-.021,0,.025,.06),
      (3.204,-.021,0,.132,.102),(3.278,-.021,0,.186,.17),
      (3.351,-.021,0,.26,.214),(3.362,.021,0,.32,.26),
      (3.399,.021,0,.285,.275),(3.426,.057,0,.318,.315),
      (3.471,.057,0,.35,.265),(3.485,.043,0,.33,.246)]
    last=None
    for z,e,l,r,b in profile:
        ring=corners(X+e,Y+e,z,(l,r,0,b))
        if last:
            for k in range(4):
                j=(k+1)%4
                pts=[last[k][-1],last[j][0],ring[j][0],ring[k][-1]]
                arch.face(pts,wall(k) if abs(e-prev_e)<=1.55*(z-prev_z) else trim)
                for i in range(max(len(last[k]),len(ring[k]))-1):
                    p,q=last[k],ring[k]
                    a1,a2=(p[i],p[i+1]) if len(p)>1 else (p[0],p[0])
                    b1,b2=(q[i],q[i+1]) if len(q)>1 else (q[0],q[0])
                    arch.face([a1,a2,b2],chip)
                    arch.face([a1,b2,b1],chip)
        last=ring
        prev_e=e
        prev_z=z
    arch.face(sum(last,[]),deck)
    # The coping ends at the missing pieces. The break continues through
    # the parapet and exposes the roof, with ragged sloping returns.
    for k in range(4):
        w=half(k)+.043
        d=mod_depth(k)+.043
        gap0=(0,.355,0,.225)[k]
        gap1=(.403,0,.347,0)[k]
        last=None
        for z,l,r in [(3.485,0.,.102),(3.552,0.,.102),(3.56,-.012,.114),(3.59,-.012,.114),(3.60,-.002,.104)]:
            def end(wound,sign,depth):
                if not wound: return sign*(w-depth)
                return sign*(w-wound-.072*(z-3.485)/.115-.066*sin(46*z+k*6+depth*13))
            ring=[xyz(k,end(wound,sign,depth),d-depth,z) for wound,sign,depth in
                  ((gap0,-1,l),(gap1,1,l),(gap1,1,r),(gap0,-1,r))]
            if last:
                for i,uv in [(0,wall(k)),(1,chip),(2,wall(k)),(3,chip)]:
                    if (i==1 and not gap1) or (i==3 and not gap0): continue
                    j=(i+1)%4
                    arch.face([last[i],last[j],ring[j],ring[i]],uv)
            last=ring
        arch.face(ring,deck)
    # Low, flat lead-covered centre with a perimeter stone walk.
    a=rect(-1.207,1.207,-.434,.434,3.484)
    for e,z in [(0,3.499),(.015,3.513)]:
        b=rect(-1.207+e,1.207-e,-.434+e,.434-e,z)
        for i in range(4):
            j=(i+1)%4
            def upstand(p):
                return (336+local(p,i)[0]*190,1786+(p[2]-3.484)*195)
            arch.face([a[i],a[j],b[j],b[i]],deck if e else upstand)
        a=b
    arch.face(a,deck)

def shield(k,u):
    z=3.163
    d=mod_depth(k)-.021
    rings=[]
    n=12
    def circle(r,offset):
        return [xyz(k,u+r*cos(2*pi*i/n),d+offset,z+r*sin(2*pi*i/n)) for i in range(n)]
    def uv(p):
        a,l,b=local(p,k)
        scale=682 if l<d else 635
        return (1770+(a-u)*scale,1944+(b-z)*scale)
    for radius,h in [(.091,-.001),(.091,.016),(.074,.033)]:
        ring=circle(radius,h)
        if rings:
            prev = rings[-1]
            for i in range(n):
                j=(i+1)%n
                deco.face([prev[i],prev[j],ring[j],ring[i]],uv)
        rings.append(ring)
    deco.face(ring,uv)

def shields():
    for k in range(4):
        n=5 if k%2 else 11
        for i in range(n):
            if (i==n-1 and k in (0,2)) or (i==0 and k in (1,3)): continue
            shield(k,(i-(n-1)/2)*.27)

# Broken planes built up like a stone bas-relief. Each motif is an
# irregular, tapered fold without anatomical, heraldic or written detail.
def fold(k,u,z,w,h,angle,depth,lift,uv,rng,style=0):
    outline = [(-.47,-.3),(-.05,-.54),(.43,-.37),(.52,.17),(.07,.53),(-.38,.34)]
    if style==1:
        outline = [(-.35,-.45),(.32,-.51),(.49,-.12),(.14,.55),(-.36,.27),(-.46,.06)]
    a,b=cos(angle),sin(angle)
    def pos(x,y,d):
        return xyz(k,u+a*x*w-b*y*h,depth+d,z+b*x*w+a*y*h)
    base,crest=[],[]
    xx=rng.uniform(-.19,.19)
    for x,y in outline:
        x+=rng.uniform(-.073,.073)
        y+=rng.uniform(-.061,.061)
        base.append(pos(x,y,-.012))
        crest.append(pos(.63*x+xx,.76*y+.03, lift*rng.uniform(.52,.86)))
    for i in range(6):
        j=(i+1)%6
        deco.face([base[i],base[j],crest[j],crest[i]],uv)
        deco.face([crest[i],crest[j],pos(xx,.04,lift)],uv)

def relief(k,s,idx):
    u=s*1.046
    rng=random.Random(SEED+idx)
    flip=s*(1 if k==0 else -1)
    def tex(p):
        x,d,h = local(p,k)
        return (1108+168*idx+(x-u)*160,1849+(h-.41)*153)
    block(k,Y,u,.361,.807,.168,.102,.019,wall(k))
    block(k,Y,u,.46,.865,.066,.15,.014,wall(k))
    block(k,Y,u,1.02,.705,1.078,.024,.012,wall(k))
    block(k,Y+.02,u,1.005,.649,1.025,.014,0,tex)
    def stone(x,y,w,h,ang,lift,b=.025,style=0):
        fold(k,u+x*flip,.492+y,w,h,math.radians(ang*flip)+rng.uniform(-.11,.11),
             Y+b,lift,tex,rng,style)
    # The broad plinth, clustered low folds, a central sweep, and two
    # opposing fans give each relief a different broken outline.
    for i in range(5):
        stone(-.296+i*.147,.068,.208,rng.uniform(.123,.198),rng.randrange(-20,20),.097)
    for x,y,w,h,a in [(-.256,.245,.204,.328,-26),(-.294,.42,.148,.341,8),
                      (.239,.239,.238,.339,22),(.247,.417,.241,.314,53),
                      (-.128,.403,.234,.384,-41),(.06,.295,.274,.457,-33),
                      (.002,.611,.224,.431,38),(-.198,.627,.224,.28,42),
                      (.19,.596,.231,.254,-29)]:
        stone(x,y,w,h,a,.11)
    # A few large rising silhouettes behind the central mass.
    for i in range(3):
        stone(-.215+.05*i,.742+.062*i,.108,.346,46-8*i,.063,.025,1)
        stone(.221-.054*i,.705+.066*i,.118,.352,-52+8*i,.073,.022,1)
    for x,y,w,h,a in [(-.211,.172,.1,.352,-23),(.074,.188,.16,.353,38),
                      (-.06,.325,.167,.308,-45),(.256,.351,.13,.31,38),
                      (.04,.498,.171,.436,-44),(-.161,.51,.148,.244,34),
                      (-.044,.616,.171,.28,46),(.059,.736,.174,.241,7),
                      (-.02,.888,.129,.16,-17)]:
        stone(x,y,w,h,a,.084,.096,1)
    for i in range(4):
        stone(-.256+i*.157,.387+rng.uniform(-.068,.096),.121,.153,35,.069,.112)

def ornament():
    shields()
    rng=random.Random(1836)
    for k in (0,2):
        for s in (-1,1):
            relief(k,s,k+(s+1)//2)
            # Flat processional panels and the shallow spandrel fans
            u=s*1.086
            block(k,Y,u,2.046,.755,.428,.039,.017,wall(k))
            block(k,Y+.036,u,2.046,.691,.364,.011,0,wall(k))
            for i in range(3):
                fold(k,s*(.337+i*.049),2.305-i*.002,.063,.326-.045*i,
                     s*(-1.32+i*.18),Y+.008,.027,wall(k),rng,1)
            fold(k,s*.551,2.206,.117,.232,-s*.46,Y,.04,wall(k),rng,1)
    for k in (1,3):
        block(k,X,0,2.046,1.238,.428,.039,.017,wall(k))
        block(k,X+.036,0,2.046,1.17,.364,.011,0,wall(k))

def pavement():
    # Exact street boundary. The kerb is a continuous bevelled border.
    a=rect(-2.5,2.5,-2.5,2.5,0)
    base.face(a,road,DOWN)
    for w,z in [(2.5,.041),(2.486,.054),(2.368,.054),(2.353,.03)]:
        b=rect(-w,w,-w,w,z)
        for i in range(4):
            j=(i+1)%4
            if z==.041:
                uv=[(11,737),(1013,737),(1013,714),(11,714)]
            else: uv=road
            base.face([a[i],a[j],b[j],b[i]],uv)
        a=b
    base.face(a,road,UP)

def bollard(x,y):
    last=None
    n=8
    for r,z in [(.061,.029),(.061,.067),(.048,.078),(.042,.209),(.052,.219),(.052,.246),(.039,.262)]:
        ring=[(x+r*cos((i+.5)*pi*2/n),y+r*sin((i+.5)*pi*2/n),z) for i in range(n)]
        if last:
            for i in range(n):
                j=(i+1)%n
                base.face([last[i],last[j],ring[j],ring[i]],[(928+11*t,1740+v*918)
                           for t,v in [(i,prev),(i+1,prev),(i+1,z),(i,z)]])
        last=ring
        prev=z
    base.face(ring,lambda p:(972+(p[0]-x)*890,2010+(p[1]-y)*835))

def chain(a,b):
    x,y = a
    u,v = b
    l=hypot(x-u,y-v)
    dx,dy = (u-x)/l,(v-y)/l
    n=6
    # A fine three-sided metal strand reads continuously at game scale.
    prev=None
    for i in range(n+1):
        t=i/n
        z=.207-.092*4*t*(1-t)
        ring=[(x+(u-x)*t-.011*dy*cos(th),y+(v-y)*t+.011*dx*cos(th),z+.011*sin(th))
              for th in (pi*.5,pi*7/6,pi*11/6)]
        if prev:
            for j in range(3):
                k=(j+1)%3
                metal.face([prev[j],prev[k],ring[k],ring[j]],[(873+j*12,1750+(i-1)*46),
                    (885+j*12,1750+(i-1)*46),(885+j*12,1750+i*46),(873+j*12,1750+i*46)])
        prev=ring

def perimeter():
    points=[]
    for k in range(4):
        for i in range(6):
            points.append(xyz(k,(i-3)*.751,2.253,0)[:2])
    for i,p in enumerate(points):
        bollard(*p)
        chain(p,points[i-1])

def stone_fragment(x,y,r,h,rng):
    n=rng.choice([4,5,5,6])
    phase=rng.uniform(0,2*pi)
    cs,ss=cos(phase),sin(phase)
    skew=rng.uniform(.51,.92)
    sides=[rng.uniform(.73,1.14) for i in range(n)]
    lean=rng.uniform(-.22,.22)
    def pos(i,rad,z):
        th=(i+.5)*2*pi/n
        v=r*rad*skew*sin(th)
        u=r*(rad*cos(th)+lean*z)
        return x+cs*u-ss*v, y+ss*u+cs*v, .029+h*z
    bottom=[pos(i,q,0) for i,q in enumerate(sides)]
    belt=[pos(i,q*rng.uniform(.86,1.09),rng.uniform(.33,.71)) for i,q in enumerate(sides)]
    cap=[pos(i,q*rng.uniform(.5,.86),rng.uniform(.68,1)) for i,q in enumerate(sides)]
    a=rng.randrange(1880,1990)
    b=rng.randrange(1900,1982)
    def uv(p):
        return (a+214*(p[0]-x)-93*(p[1]-y),b+123*(p[1]-y)+211*(p[2]-.1))
    for j in range(n):
        i=(j+1)%n
        for p,q in [(bottom,belt),(belt,cap)]:
            debris.face([p[j],p[i],q[i],q[j]],uv)
    debris.face(cap,uv)

SCREE=[(1.596,-1.123,.395,.35,21), (1.85,-.565,.194,.44,10),
       (-1.623,1.004,.371,.389,16),(-1.57,-.968,.234,.285,8)]
def fragments():
    rng=random.Random(1810)
    for x,y,w,d,count in SCREE:
        rocks=[]
        for i in range(count):
            radius=(.185 if count>12 else .113)*(.87**i)+.024
            for _ in range(65):
                a=rng.uniform(-1,1)
                b=rng.uniform(-1,1)
                u=x+a*w
                v=y+b*d
                if abs(u)+radius>2.172 or abs(v)+radius>2.176: continue
                if abs(u)-radius<1.607 and abs(v)-radius<.862: continue
                if any(hypot(u-xx,v-yy)<(radius+rr)*.68 for xx,yy,rr in rocks): continue
                break
            else: continue
            rocks.append((u,v,radius))
            stone_fragment(u,v,radius,min(.199,radius*rng.uniform(.64,1.25)),rng)

def geometry():
    global arch,deco,base,metal,debris
    arch=Part('Arch','Stone')
    deco=Part('Arch_Reliefs','Stone')
    base=Part('Base','Paving')
    metal=Part('Base_Chains','Iron')
    debris=Part('Base_FallenStone','Stone')
    core()
    arches()
    cornice()
    ornament()
    pavement()
    perimeter()
    fragments()
    return [arch,deco,base,metal,debris]

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='NONE'
    bpy.context.scene.render.engine='CYCLES'

def material(name,tex=None,color=None):
    mat=bpy.data.materials.new(name)
    nodes=mat.node_tree.nodes
    bs=nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=.95 if name!='Iron' else .87
    bs.inputs['Metallic'].default_value=0
    if tex:
        im=nodes.new('ShaderNodeTexImage')
        im.location=(-405,300)
        im.image=tex
        mat.node_tree.links.new(im.outputs[0],bs.inputs['Base Color'])
    else:
        bs.inputs['Base Color'].default_value=color or (.5,.455,.376,1)
    return mat

def add_model(parts,img):
    materials={name:material(name,img) for name in ('Stone','Paving','Iron')}
    root=bpy.data.objects.new('Paris_ArcDeTriomphe',None)
    bpy.context.scene.collection.objects.link(root)
    for p in parts:
        p.build(root,materials)
    bpy.context.view_layer.update()
    return root

def preview_scene():
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    sc.cycles.samples=6
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=3
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=1
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=0
    sc.world=bpy.data.worlds.new('Winter sky')
    sky=sc.world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=(.756,.835,1,1)
    sky.inputs[1].default_value=.74
    def area(pos,power,size,col):
        data=bpy.data.lights.new('Cloud break','AREA')
        data.energy=power
        data.shape='DISK'
        data.size=size
        data.color=col
        source=bpy.data.objects.new('Cloud break',data)
        sc.collection.objects.link(source)
        source.location=pos
        source.rotation_euler=(Vector((0,0,1))-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    area((-4.3,-5.6,8.7),1230,5.9,(1,.937,.84))
    area((2,4.1,6.1),440,5,(.87,.916,1))
    cam=bpy.data.cameras.new('Review')
    cam.type='ORTHO'
    sc.camera=bpy.data.objects.new('Review',cam)
    sc.collection.objects.link(sc.camera)
    bpy.ops.mesh.primitive_plane_add(size=100,location=(0,0,-.001))
    ground=bpy.context.object
    ground_mat=material('Preview pavers',color=(.112,.112,.112,1))
    ground.data.materials.append(ground_mat)
    tree=ground_mat.node_tree
    n=tree.nodes.new
    pos=n('ShaderNodeTexCoord').outputs['Object']
    paving=n('ShaderNodeTexBrick')
    paving.inputs['Color1'].default_value=(.102,.105,.108,1)
    paving.inputs['Color2'].default_value=(.129,.132,.137,1)
    paving.inputs['Mortar'].default_value=(.062,.064,.067,1)
    paving.inputs['Mortar Size'].default_value=.003
    paving.inputs['Mortar Smooth'].default_value=.85
    paving.inputs['Scale'].default_value=1.
    paving.inputs['Brick Width'].default_value=.472
    paving.inputs['Row Height'].default_value=.304
    tree.links.new(pos,paving.inputs['Vector'])
    noise=n('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=22.
    noise.inputs['Detail'].default_value=4.
    tree.links.new(pos,noise.inputs['Vector'])
    mul=n('ShaderNodeMixRGB')
    mul.blend_type='MULTIPLY'
    mul.inputs[0].default_value=.38
    tree.links.new(paving.outputs[0],mul.inputs[1])
    tree.links.new(noise.outputs[0],mul.inputs[2])
    tree.links.new(mul.outputs[0],tree.nodes.get('Principled BSDF').inputs[0])
    return sc

def render(sc,path,elevation,azimuth,res,scale,aim):
    angle=math.radians(azimuth)
    alt=math.radians(elevation)
    loc=Vector((cos(alt)*sin(angle),-cos(alt)*cos(angle),sin(alt)))
    sc.camera.location=Vector(aim)+loc*18
    sc.camera.rotation_euler=(pi/2-alt,0,angle)
    sc.camera.data.ortho_scale=scale
    sc.render.resolution_x=res
    sc.render.resolution_y=res
    sc.render.filepath=str(HERE/path)
    bpy.ops.render.render(write_still=True)


# ---------------------------------------------------------------------------
# Albedo bake. Work in sRGB byte values so that the palette can be specified
# directly from the stone, lead, iron and pavement swatches. Large fields and
# capillary streaks are band-limited separately from the mineral grain.
def value_field(size,period_x,period_y,rng):
    nx,ny=size//period_x,size//period_y
    lattice=[rng.uniform(-1.,1.) for _ in range(nx*ny)]
    def fade(t):
        return t*t*(3-2*t)
    table=[(x//period_x,fade((x%period_x)/period_x)) for x in range(size)]
    rows=[]
    for row in range(ny):
        rows.append([mix(lattice[row*nx+j],lattice[row*nx+(j+1)%nx],w) for j,w in table])
    data=array('f')
    for y in range(size):
        j=y//period_y
        w=fade(y%period_y/period_y)
        data.extend(a+(b-a)*w for a,b in zip(rows[j],rows[(j+1)%ny]))
    return data

def fields():
    rng=random.Random(SEED)
    def layers(octaves):
        a=array('f',[0.])*262144
        for sx,sy,weight in octaves:
            b=value_field(512,sx,sy,rng)
            a=array('f',(x+y*weight for x,y in zip(a,b)))
        return a
    cloud=layers([(64,64,.64),(32,32,.51),(16,16,.35),(8,8,.23),(4,4,.17)])
    vertical=layers([(16,128,.5),(4,64,.52),(2,32,.45),(1,16,.18)])
    dust=layers([(4,4,.54),(2,2,.39),(1,1,.7)])
    return cloud,vertical,dust

def hash_tone(x,y):
    return TONES[(x*619+y*137)&8191]

TONES=[0]*8192
def joint(x):
    f=x%1
    return min(f,1-f)

def masonry(x,z,h=.115,w=.294):
    row=floor(z/h)
    u=x/w+.5*(row&1)
    dist=min(joint(z/h)*h,joint(u)*w)
    color=hash_tone(floor(u),row)*7.
    if dist<.014:
        color-=10*(1-dist/.014)+34*max(0,1-dist/.0047)
    return color

def carved(x,z,w,h,noise,grain):
    # Deliberately abstract, shallow relief. Two undulating incised borders
    # enclose irregular overlapping flutes and chisel marks.
    dx=w-abs(x)
    dy=h-abs(z)
    rim=min(dx,dy)
    if rim<.003: return -38
    if rim<.021: return -4-22*max(0,1-abs(rim-.013)*240)
    if rim<.032: return -34+20*((rim-.021)/.011)
    u=x+.019*sin(16*z+7*x)+.013*noise+.0025*grain
    f=z/h
    q=.44+.18*sin(x*53+noise)+.14*cos(x*96+f*.6)
    if f>q or f<-.73:
        return -51+noise*12+grain*4
    score=sin(u*84+f*3.1)+.7*cos(u*125-f*2)+.44*sin(f*12+10*noise)
    return -22+17*score-21*max(0,1-abs(f-q)*10)-20*max(0,1-abs(score+1)*4)

# A cross section of mouldings controls the density of run-off under each
# ledge. The centre of a smoke trail is allowed to drift as it rises.
def ledges(z):
    shade=0.
    for top,amp,reach in [(.12,15,.048),(.272,14,.05),(1.569,30,.087),
                         (1.63,12,.018),(2.442,43,.11),(2.612,23,.072),
                         (2.679,28,.05),(2.729,41,.025),(2.831,25,.058),
                         (2.927,21,.07),(3.36,34,.091),(3.429,28,.043),(3.56,29,.054)]:
        if top-reach<z<top:
            shade+=amp*(1-(top-z)/reach)**1.6
    return shade

def facade(x,z,k,n,v,g,shade):
    end=k%2
    u=abs(x)
    wid=Y if end else X
    r,level=(S,HS) if end else (R,H)
    a=z-level
    rad=hypot(u,max(a,0))-r
    # Pale buff high up, weathered grey-brown near the paving.
    c=204-73*max(0.,1-z*.53)**2-13*max(0,1-z/3.6)+12*n+6*g+6*v
    c-=shade*(1+v*.57)
    c-=max(0,.22-z)*134
    if z<2.435:
        c+=masonry(x+.0009*g,z+.0013*g+.0007*n)
        c-=18*max(0,1-abs(wid-u)/.045)
        if z<1.64:
            c-=max(0,1-z/1.42)*max(0,n+v*.8+.26)*42
        # Smudging around the springers and scorched smoke above the crown
        if rad<.185:
            c-=max(0,1-max(rad,0)/.17)*(33+16*n+10*v)
        if a>=-.002 and -.01<rad<(.092 if end else .147):
            t=rad*(1.595 if end else 1)
            angle=atan2(a,x)
            c=184+9*n+6*g+6*v
            if t<.021: c-=26
            if .032<t<.104: c-=13
            c-=27*max(0,1-abs(t-.099)/.01)
            c-=34*max(0,1-joint(angle*(16 if end else 28)/pi)*12)
        if 1.825<z<2.267:
            off=x if end else u-1.086
            if abs(off)<(.62 if end else .379):
                c=201+11*n+6*g+carved(off,z-2.046,.619 if end else .377,.214,n,g)
        if not end:
            if abs(u-1.046)<.36 and .47<z<1.565:
                c-=29+18*max(0,1-abs(u-1.046)/.36)
            if abs(u-1.046)<.439 and .29<z<.477:
                c-=18*max(0,1-abs(z-.419)*26)
            # A thin black wash drawn out of the intrados.
            if z>1.855 and u<.67:
                a=clamp((z-1.852)*2.5)
                b=clamp(1-abs((x if k==0 else -x)+.12+.074*n)/.58)
                c-=((65+22*v+21*n)*b**1.3)*a+10*max(0,v)
            if k==0 and x<-.54 and z<2.12:
                c-=burn(x+1.046,z,n,v)
        elif .32<u<.75 and z<1.6:
            c-=max(0,1-abs(z-HS+.064)/.065)*19
    elif 2.486<z<2.603:
        # A continuous frieze, interrupted only by joints.
        c+=carved((x+.2)% .4-.2,z-2.545,.206,.063,n,g)*.96
    elif 2.619<z<2.669:
        c-=42*clamp((joint((x+.04)/.08)-.282)*10)+8
    elif 2.969<z<3.35:
        dx=(x+.135)%.27-.135
        dz=z-3.163
        f=abs(dx)
        if f>.102:
            c-=11+36*max(0,1-abs(f-.108)/.009)
            if f>.118: c-=24*max(0,1-joint(dx/.011)*2)
        else:
            c-=15+33*clamp(1-(hypot(dx,dz+.013)-.084)/.034)
            c-=18*max(0,1-abs(abs(dz)-.137)*150)
        c-=max(0,v+.31)*18*clamp(.57-dz*4)
    else:
        c+=masonry(x,z,.292,.38)*.56
        if 2.819<z<2.91: c-=7
        if 3.47<z<3.554: c-=7
    # The exposed corners have a brown-grey halo spreading into the courses.
    if z>2.35 and ((k in (0,2) and x>0) or (k in (1,3) and x<0)):
        c-=clamp((u-wid+.51+.08*n)/.41)*clamp((z-2.35)*4)*(48+21*v+20*n)
    return c

def burn(x,z,n,v):
    d=hypot(x+.063*sin(z*4)+.055*n,(z-1.062)*.537)
    return 114*clamp((.493-d)*3.25+.18*n+.11*v)

def stone(c):
    warmth=clamp((c-55)/137)
    return c+10*warmth,c,c-17*warmth

def paving_tex(x,y,n,v,g):
    u,a=abs(x),abs(y)
    d=max(u,a)
    minor=min(u,a)
    m=(x if a>u else y)
    n1=n*11+g*9
    if d>2.341:
        c=159+8*n+7*g+hash_tone(floor(m/.3125),0)*6
        c-=37*clamp(1-joint(m/.3125)*32)
        c-=26*clamp(1-abs(d-2.357)*28)
        c-=17*clamp(1-abs(d-2.489)*101)
        return c+6,c,c-10
    if d>2.158:
        t=(m+.3755)/.751
        k=floor(t*5)
        c=119+hash_tone(k,6)*11+n1
        c-=47*clamp(1-joint(t*5)*14)+37*clamp((d-2.298)*24)
        c-=31*clamp(1-abs(d-2.181)*105)
        c-=44*clamp(1-hypot(joint(m/.751)*.751,d-2.253)/.106)
        return c+5,c,c-7
    # Coursed setts cut in rings around the centre of the Place.
    dist=hypot(x,y)+.0018*g
    angle=atan2(y,x)
    if dist<.34:
        c=113+n1+masonry(x,y,.093,.173)
    else:
        t=dist/.081
        ring=floor(t)
        steps=8*max(1,round((ring+.5)*.081*2*pi/(8*.139)))
        f=angle*(steps/(2*pi))+.5*(ring%2)+.03*n+.01*g
        i=floor(f)
        a1=joint(t)*.081
        a2=joint(f)*.139
        corner=min(a1,a2)-.004*max(0,1-max(a1,a2)/.014)
        c=110+hash_tone(i,ring)*16+n1
        c-=27*clamp(1-corner/.012)+26*clamp(1-corner/.0045)
        if ring in (23,24):
            c+=17
            if ring==23 and t<23.13: c-=18
            if ring==24 and t>24.87: c-=18
        elif ring in (22,25): c-=9
    # Soft contact stains at each foot, the covered crossing and the falls.
    b=max(.484-u,u-1.62,.245-a,a-.804,0)
    if b<.205: c-=46*(1-b/.205)**2
    c-=18*clamp((1.68-u)*4)*clamp((1.02-a)*4.)
    if u>1.03 and a>.058 and a<1.75:
        for sx,sy,w,h,num in SCREE:
            if abs(sx-x)<w*1.6 and abs(sy-y)<h*1.6:
                c-=(37+20*n)*clamp((1.48-hypot((sx-x)/w,(sy-y)/h))*.98)
    c-=23*clamp(1-(2.158-d)*26)
    return c+4,c,c-6

def roof_tex(x,y,n,v,g):
    u,a=abs(x),abs(y)
    gap=min(1.603-u,.79-a)
    dist=max(u-1.207,a-.434)
    if dist<0:
        # Low folded lead, with narrow raised standing seams and return flashings.
        t=(x+1.197)/.171
        line=joint(t)
        row=joint(y/.421)
        c=130+7.4*n+5*g+6*v+hash_tone(floor(t),floor(y/.421))*7
        c-=44*clamp(1-line*15)+19*clamp(1-line*6)
        c+=13*clamp(1-abs(line-.046)*38)
        c-=28*clamp(1-row*45)
        c-=32*max(0,1+dist/.071)
        if dist>-.026: c=88+8*n+5*g+16*clamp(1-abs(dist+.017)*152)
        c-=max(0,v+n-.16)*14
        return c-7,c,c+6
    c=184+12*n+6*g+6*v
    if gap<.106:
        t=(x if u-a<.813 else y)
        c+=15-19*max(0,1-abs(gap-.104)*110)-43*max(0,1-joint((t+.17)/.312)*34)
    else:
        c+=masonry(x+.0012*g,y+.002*g,.145,.28)
        c-=49*max(0,1-abs(gap-.106)*11)
        c-=46*max(0,1-dist*19)
        if .129<gap<.154: c-=35
        c-=12*max(0,n+v)
    if x*y<0:
        c-=71*clamp(1-hypot(u-1.506,a-.723)/.579+.09*n)
    return stone(c)

def coffer(u,v,n,g):
    a=joint(u)
    b=joint(v)
    p=min(a,b)
    c=161+9*n+6*g
    if p<.055: c-=18
    elif p<.111: c+=5
    elif p<.162: c-=44
    elif p<.204: c-=12
    else: c-=44+28*max(0,1-(p-.204)*12)
    return stone(c-33*max(0,1-hypot(.5-a,.5-b)*12))

def interior(x,y,n,v,g):
    if y<1632:
        if x<1424:
            # Ten courses around the half cylinder by nine across.
            return coffer((x-1224)/35.55+.5,(y-1228)/(12*pi),n,g)
        u=((x-1424)%312-156)/181
        z=(y-1225)/228
        end=False
    else:
        if x<1536:
            return coffer(((x-1024)%256-8)/39.55,(y-1640)/(12.2*pi),n,g)
        u=((x-1536)%256-8)/214-.525
        z=(y-1637)/141
        end=True
    c=160+12*n+6*v+5*g-49*clamp((.96-z)*1.21)
    c+=masonry(u+.001*g,z+.001*g)
    # Recessed plain panels along the inside of both passages.
    if end:
        d=min(.426-abs(u),.329-abs(z-.658))
    else:
        d=min(.175-abs(abs(u)-.513),.567-abs(z-.904))
    if d>0:
        c-=22+28*max(0,1-abs(d-.015)*112)
        if d<.007: c+=16
    c-=28*max(0.,v+.17)*clamp(1-z*.49)
    return stone(c)

def details(x,y,n,v,g):
    if x<672:
        return stone(169+12*n+6*g+5*v+masonry(x/190,y/180)*.52)
    if x<864:
        return stone(125+24*n+18*g+9*v)
    if x<920:
        return 40+8*n,46+9*n,43+9*n
    if x<1024:
        c=123+44*clamp((y-1740)/190)+11*n+6*g+9*v
        if 1920<y<1939: c-=59
        if y>1963: c+=6
        return stone(c)
    if x<1696:
        j=(x-1024)//168
        u=((x-1024)%168-84)/160
        z=(y-1849)/153+.41
        f=sin(51*u+14*z+n*4)+.64*cos(z*42+u*31-2*n)
        c=162+15*n+6*g+7*v+18*clamp(z-.52)
        c-=24*max(0,1-abs(f)*2.2)
        c-=32*max(0.,abs(u)*7-1.85)
        c+=7*f
        if j==0: c-=burn(u,z,n,v)
        return stone(c)
    if x<1844:
        r=hypot(x-1770,y-1944)
        c=207+9*n+5*g+4*v
        c-=51*clamp(1-abs(r-41)*.34)+33*clamp(1-abs(r-48)*.49)
        c-=32*clamp((r-50)/8)+23*clamp(1-r/42)
        return stone(c)
    return stone(156+21*n+9*v+13*g)

def distress(buf,grain):
    rng=random.Random(18131836)
    def dark(x,y,w):
        j=4*(int(y)*N+int(x))
        for i in range(j,j+3):
            buf[i]=max(16,int(buf[i]*(1-w)))
    def crack(x,y,th,r,w):
        steps=int(r)
        for i in range(steps):
            th+=rng.uniform(-.28,.28)
            x+=cos(th)
            y+=sin(th)
            dark(x,y,w*(1-.82*i/steps))
            if rng.random()<.07:
                dark(x+1,y,w*.24)
            if r>15 and i==steps//2:
                crack(x,y,th+.84,r*.46,w*.52)
    def impact(x,y,r):
        y0,x0=int(y),int(x)
        m=int(2.3*r)+1
        for i in range(y0-m,y0+m+1):
            for j in range(x0-m,x0+m+1):
                f=grain[(i%512)*512+(j%512)]
                d=hypot(j-x,i-y)/(r*(1+.24*f))
                if d<2.11:
                    dark(j,i,.22*(1-d/2.11)+.53*clamp(1.19-1.43*d)+.15*max(0,1-abs(d-.87)*5))
        if r>3.6:
            for j in range(4):
                crack(x,y,rng.random()*pi*2,rng.uniform(1.25,3.97)*r,.47)
        for j in range(6):
            th=rng.random()*2*pi
            a=r*rng.uniform(1.12,2.6)
            dark(x+cos(th)*a,y+sin(th)*a,rng.random()*.5)
    for k,u,z,r in [(0,.054,2.301,4.7),(0,1.493,.946,6.7),(0,1.42,1.024,2.8),
                    (0,1.47,.83,1.9),(0,1.415,2.354,7.4),(0,-1.37,2.096,3.9),
                    (0,-.74,2.874,2.8),(0,-.46,3.245,3.3),(0,-.632,.558,3.7),
                    (1,-.453,1.432,7.9),(1,-.411,1.361,3.3),(1,-.571,1.461,2.6),
                    (1,.494,.786,4.1),(1,.551,1.96,4.6),(1,-.283,2.38,3.2),
                    (2,-1.46,1.242,4.5),(2,.579,1.832,4),(2,1.089,2.218,6.3),
                    (2,-.249,2.383,3.3),(2,.468,3.264,5.3),(2,-.724,.39,2.8),
                    (3,.45,.452,7.4),(3,.392,.53,3.9),(3,-.223,2.068,4.6),
                    (3,.359,2.825,5.1)]:
        impact(WALL_C[k]+189*u,10+190*z,r)
    for k,u,z,angle,h in [(0,1.436,2.638,3.85,41),(0,1.362,3.358,3.9,42),
                            (1,-.684,2.519,5.3,38),(2,1.324,2.691,3.66,48),
                            (3,-.57,3.408,5.68,37),(0,-1.498,2.615,5.34,34)]:
        crack(WALL_C[k]+189*u,10+190*z,angle,h,.73)
    for u,z,r in [(1448,965,5),(1474,919,2.1),(1763,1084,3.6),(1302,823,4.3)]:
        impact(u,z,r)
    for x,y,th in [(1919,783,2.52),(1141,1112,5.5),(1106,1128,5.2)]:
        crack(x,y,th,59,.7)

def bake_atlas():
    print('Baking limestone, paving, lead and iron into one 2048 square atlas',flush=True)
    rng=random.Random(SEED)
    TONES[:]=[rng.uniform(-1,1) for _ in TONES]
    clouds,streaks,grain=fields()
    pixels=bytearray([255])*(N*N*4)
    for y in range(N):
        z=(y+.5-10)/190
        shade=ledges(z)
        start=(y&511)*512
        for x in range(N):
            j=start+(x&511)
            n,v,g=clouds[j],streaks[j],grain[j]
            if y<704:
                k=0 if x<672 else 2 if x<1344 else 1 if x<1696 else 3
                a,b,c=stone(facade((x+.5-WALL_C[k])/189,z,k,n,v,g,shade))
            elif x<1024 and y<1728:
                a,b,c=paving_tex((x+.5-512)/201,(y+.5-1216)/201,n,v,g)
            elif x>=1024 and y<1216:
                a,b,c=roof_tex((x+.5-1536)/293,(y+.5-960)/287,n,v,g)
            elif x>=1024 and y<1840:
                a,b,c=interior(x+.5,y+.5,n,v,g)
            else:
                a,b,c=details(x,y,n,v,g)
            t=(y*N+x)*4
            pixels[t]=int(clamp(a,22,239))
            pixels[t+1]=int(clamp(b,22,239))
            pixels[t+2]=int(clamp(c,22,239))
        if y%512==511: print('Baked',y+1,'rows',flush=True)
    distress(pixels,grain)
    img=bpy.data.images.new('Coursed limestone',width=N,height=N,alpha=False)
    lut=[x/255 for x in range(256)]
    img.pixels.foreach_set(array('f',map(lut.__getitem__,pixels)))
    img.update()
    img.filepath_raw=str(TEX)
    img.file_format='JPEG'
    img.save(quality=88)
    bpy.data.images.remove(img)
    return bpy.data.images.load(str(TEX),check_existing=False)

# ---------------------------------------------------------------------------
# Export and acceptance test in a second, factory-startup Blender process.
def export():
    bpy.ops.export_scene.gltf(
        filepath=str(GLB),export_format='GLB',
        export_yup=True,export_apply=True,export_materials='EXPORT',
        export_texcoords=True,export_normals=True,
        export_image_format='JPEG',export_jpeg_quality=88,export_keep_originals=False,
        export_cameras=False,export_lights=False,export_animations=False,
        export_skins=False,export_morph=False,export_extras=False,
        export_unused_images=False,export_unused_textures=False)
    share_texture()

def share_texture():
    """Fold Blender's per-material aliases of the same sampler and source.

    Only the JSON chunk changes. Offsets in bufferViews are relative to the
    start of the BIN payload, which is copied verbatim.
    """
    data=GLB.read_bytes()
    length=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+length])
    binary=data[20+length:]
    first=doc['textures'][0]
    assert all(t==first for t in doc['textures'])
    doc['textures']=[first]
    doc['images'][0]['name']='Paris_Limestone_2K'
    for m in doc['materials']:
        m['pbrMetallicRoughness']['baseColorTexture']['index']=0
    raw=json.dumps(doc,separators=(',',':')).encode('utf8')
    raw+=b' '*(-len(raw)%4)
    header=struct.pack('<4sIII4s',b'glTF',2,20+len(raw)+len(binary),len(raw),b'JSON')
    GLB.write_bytes(header+raw+binary)

def read_container():
    data=GLB.read_bytes()
    ident,version,size,ln,kind=struct.unpack_from('<4sIII4s',data,0)
    assert ident==b'glTF' and version==2 and kind==b'JSON'
    assert size==len(data) and size<6000000
    doc=json.loads(data[20:20+ln])
    bin_size,bin_type=struct.unpack_from('<I4s',data,20+ln)
    assert bin_type==b'BIN\x00' and bin_size+28+ln==size
    assert all('uri' not in b for b in doc['buffers'])
    assert len(doc['images'])==1
    for img in doc['images']:
        assert 'bufferView' in img and 'uri' not in img
        assert img['mimeType']=='image/jpeg'
        bv=doc['bufferViews'][img['bufferView']]
        begin=28+ln+bv.get('byteOffset',0)
        assert data[begin:begin+2]==b'\xff\xd8'
        assert begin+bv['byteLength']<=size
        print('Embedded JPEG, bufferView',img['bufferView'], 'no uri, bytes',bv['byteLength'])
    assert not doc.get('animations') and not doc.get('cameras')
    assert 'KHR_lights_punctual' not in doc.get('extensionsUsed',[])
    assert 1<=len(doc['materials'])<=5 and len(doc['textures'])==1
    for m in doc['materials']:
        pbr=m['pbrMetallicRoughness']
        assert pbr['baseColorTexture']['index']==0
        assert pbr.get('roughnessFactor',1)>.8
        assert m.get('emissiveFactor',[0,0,0])==[0,0,0]
    index_count=0
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            assert p.get('mode',4)==4
            assert 'TEXCOORD_0' in p['attributes'] and 'TEXCOORD_1' not in p['attributes']
            index_count+=doc['accessors'][p['indices']]['count']
    return size,index_count//3,bv['byteLength']

def verify():
    clear()
    size,raw_count,jpeg_size=read_container()
    bpy.ops.import_scene.gltf(filepath=str(GLB))
    bpy.context.view_layer.update()
    root=bpy.data.objects['Paris_ArcDeTriomphe']
    assert root.type=='EMPTY' and root.parent is None
    assert root.matrix_world.translation.length<1e-5
    print('RE-IMPORT CHECK, Blender',bpy.app.version_string)
    print(root.name,'parent None, ground centre')
    entries=['| Paris_ArcDeTriomphe | — | — | 0 |']
    total=0
    points=[]
    dims={}
    names=set()
    for ob in sorted(bpy.context.scene.objects,key=lambda ob:ob.name):
        if ob==root: continue
        assert ob.type=='MESH' and ob.name.startswith(('Arch','Base'))
        assert ob.parent==root and len(ob.data.uv_layers)==1
        mats=', '.join(m.name for m in ob.data.materials)
        names.update(m.name for m in ob.data.materials)
        count=len(ob.data.loop_triangles)
        total+=count
        assert all(t.area>1e-11 for t in ob.data.loop_triangles)
        uv=ob.data.uv_layers.active.data
        for tri in ob.data.loop_triangles:
            a,b,c=[uv[i].uv for i in tri.loops]
            assert abs((b.x-a.x)*(c.y-a.y)-(b.y-a.y)*(c.x-a.x))>1e-12
        print(ob.name,'parent',ob.parent.name,'triangles',count,'materials',mats)
        entries.append(f'| {ob.name} | {ob.parent.name} | {mats} | {count:,} |')
        pp=[]
        for vertex in ob.data.vertices:
            x,y,z=ob.matrix_world@vertex.co
            pp.append((x,z,-y))
        points.extend(pp)
        dims[ob.name]=[(min(col),max(col)) for col in zip(*pp)]
    assert names=={'Paving','Iron','Stone'}
    assert dims['Base_FallenStone'][1][1]<=.25
    bounds=[(round(min(col),6),round(max(col),6)) for col in zip(*points)]
    dimensions=[round(b-a,6) for a,b in bounds]
    print('glTF bounding box (x, height, z)',bounds,'size',dimensions)
    print('Materials',sorted(names))
    print('Total triangles',total,'index buffer count / 3',raw_count,'GLB bytes',size)
    print('Arch dimensions',dims['Arch'])
    assert raw_count==total and total<=15000
    for (a,b),(lo,hi) in zip(bounds,[(-2.5,2.5),(0,3.6),(-2.5,2.5)]):
        assert abs(a-lo)<.02 and abs(b-hi)<.02
    images=[i for i in bpy.data.images if i.type=='IMAGE']
    assert len(images)==1 and list(images[0].size)==[2048,2048]
    print('Image size',list(images[0].size))
    rows='\n'.join(entries)
    w,d=[b-a for a,b in (dims['Arch'][0],dims['Arch'][2])]
    NOTES.write_text(f"""# Arc de Triomphe

Original static landmark made with Blender {bpy.app.version_string}. The street is at zero and one Blender unit equals one game tile. The front faces glTF +Z.

## Verified export

A fresh factory-startup Blender process re-imported `arc_de_triomphe.glb`. The imported triangle count agrees with the GLB index buffers.

- **{total:,} triangles** ({100*total/15000:.1f}% of the 15,000 limit)
- **{size:,} bytes** ({size/1000000:.3f} MB) for the complete GLB
- **5 × 3.6 × 5** in glTF order (x, height, z)
- Bounds of x from −2.5 to 2.5, height from 0 to 3.6, z from −2.5 to 2.5
- Arch width and depth at the cornice are {w:.3f} × {d:.3f}. The highest fallen stone reaches {dims['Base_FallenStone'][1][1]:.3f} above the street.
- Root pivot at (0, 0, 0). No camera, light or animation in the GLB.

| Object | Parent | Material | Triangles |
| --- | --- | --- | ---: |
{rows}
| **Total** | | | **{total:,}** |

## Texture and simplifications

All three matte materials use the same embedded 2048 × 2048 base-colour JPEG ({jpeg_size:,} bytes, quality 88). The container has one image with a `bufferView` and no `uri`. The script bakes the colour directly into a measured UV atlas. Each mesh has one UV set. Repeated trim, shields and bollards reuse areas of the atlas.

The four large carvings are abstract faceted folds. The smaller reliefs, masonry, vault coffers, roof seams, cobbles and soot use painted depth in the colour map. Solid ribs cross the vaults. The chains are simplified to continuous sagging strands at game scale. The broken cornice and parapet are cut into the mesh. No flat-colour fallback was needed.

## Rebuild

Run from this folder with `/opt/homebrew/bin/blender -b --factory-startup --python build_arc_de_triomphe.py`. The script builds and checks the GLB before rendering both previews. The grey ground outside the 5 × 5 terrace is for the renders only.
""",encoding='utf8')
    print('All GLB checks passed.',flush=True)

def build():
    clear()
    parts=geometry()
    notes='\n'.join(f'- {p.name} · {p.mat} · {p.tris:,} triangles' for p in parts)
    NOTES.write_text('# Arc de Triomphe\n\nBuild in progress. Parent of the meshes is Paris_ArcDeTriomphe. '
                     'Planned footprint is 5 × 5 and height is 3.6.\n\n'+notes+
                     f'\n\n{sum(p.tris for p in parts):,} triangles before export. File checks pending.\n',encoding='utf8')
    img=bake_atlas()
    img.pack()
    img.name='Limestone and paving'
    add_model(parts,img)
    export()
    TEX.unlink()
    subprocess.run([bpy.app.binary_path,'-b','--factory-startup','--python-exit-code','1',
                    '--python',str(Path(__file__).resolve()),'--','--verify-glb'],
                   cwd=str(HERE),check=True)
    sc=preview_scene()
    render(sc,'preview.png',50,27,1080,7.54,(0,0,.59))
    render(sc,'preview-top.png',90,0,960,5.67,(0,0,0))

if __name__=='__main__':
    if '--verify-glb' in sys.argv: verify()
    else: build()
